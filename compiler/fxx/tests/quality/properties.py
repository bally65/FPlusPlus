"""Conformance fuzzing against bounded grammar, an integer oracle and known errors."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import time

from generate import valid,invalid,expression

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
COMPILER=ROOT/"compiler/fxx"
FPP=ROOT/"fpp"
BATCH=32


def env():
    result={**os.environ,"FPLUS_DIAGNOSTICS":"json","FPLUS_RUNTIME":str(COMPILER/"src/runtime"),
            "FPLUS_STDLIB":str(COMPILER/"stdlib"),"FPP_MAX_NODES":"150000","FPP_MAX_STEPS":"100000",
            "LC_ALL":"C","GFORTRAN_ERROR_BACKTRACE":"0"}
    for key in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_CELL","FPLUS_LSP_OVERLAY","FPLUS_SYSTEM"):
        result.pop(key,None)
    return result


def checked_front(d):
    files=[COMPILER/f"src/{p}.f90"for p in ("tree","parser","lower","llvm","main")]
    output=d/"checked"
    sp.run([os.environ.get("FC","gfortran"),"-std=f2018","-O0","-fcheck=all","-ftrapv","-ffp-contract=off",
            "-J",d,*files,"-o",output],check=True,cwd=d,timeout=240)
    return output


def evaluate(front,d,source,options,negative):
    src=d/"case.fplus"
    src.write_text(source)
    cmd=[front,src,"check",d/"host.f90",d/"device.f90"]
    result=sp.run(cmd,cwd=d,env=options,stdin=sp.DEVNULL,capture_output=True,timeout=10)
    if not negative:
        if result.returncode or result.stderr.strip():raise ValueError(("valid source rejected",result.stderr[-900:]))
        if not (d/"host.f90").is_file():raise ValueError("no translation")
        return "accepted"
    if result.returncode!=1:
        raise ValueError(("expected controlled compile error",result.returncode,result.stderr[-900:]))
    rows=json.loads(result.stderr.decode("utf8"))
    if not isinstance(rows,list)or not rows:raise ValueError("missing diagnostic")
    answer=rows[0]
    if answer.get("severity")!="error"or answer.get("file")!=str(src)or not answer.get("message"):
        raise ValueError(("unexpected diagnostic",answer))
    if not re.fullmatch(r"FPP[0-9]{4}",answer.get("code","")):raise ValueError(answer)
    if not (1<=answer["line"]<=len(source.splitlines()) and answer["byte_column"]>=1):
        raise ValueError(("bad source position",answer))
    return answer["code"]


def corpus(front,d,first,n):
    start=time.monotonic_ns()
    counts=Counter()
    sha=hashlib.sha256()
    unique=set()
    settings=env()
    for seed in range(first,first+n):
        category,broken=invalid(seed)
        for tag,source in [("accepted",valid(seed)),(category,broken)]:
            mark=hashlib.sha256(source.encode()).digest()
            unique.add(mark)
            sha.update(mark)
            try:
                code=evaluate(front,d,source,settings,tag!="accepted")
            except Exception:
                print("CASE",seed,tag,"source follows",flush=True)
                print(source,flush=True)
                raise
            counts[tag+"_"+code]+=1
        if (seed-first+1)%500==0:print("checked",(seed-first+1)*2,"inputs",flush=True)
    return dict(first=first,seeds=n,positive=n,negative=n,distinct=len(unique),checks=dict(counts),
                source_sha256=sha.hexdigest(),elapsed_ns=time.monotonic_ns()-start)


def executable_source(offset):
    declarations=[];programs=[];calls=[]
    for i in range(offset,offset+BATCH):
        # Reuse generated bodies, with runtime-dependent input to prevent
        # the native optimizer from evaluating the entire test at compile time.
        lines=valid(i).splitlines()
        k=next(k for k,line in enumerate(lines)if line.startswith("x=i64("))
        declarations.extend(lines[:k])
        body=lines[k:-1]
        body[0]+="+noise"
        programs.append(f"def exercise{i}(noise: i64) -> i64:")
        programs.extend("    "+line for line in body)
        programs.append("    return 1")
        calls.append(f"assert exercise{i}(delta)==1")
    code=declarations+programs+["delta=int_arg(1,0)"]+calls+['print("ok")']
    return "\n".join(code)+"\n"


def differential(folder,modes,n,first):
    results=[]
    for trial in range(n):
        origin=first+trial*BATCH
        text=executable_source(origin)
        source=folder/"batch.fplus"
        source.write_text(text)
        for mode in modes:
            binary=folder/f"batch-{mode}"
            start=time.monotonic_ns()
            p=sp.run([FPP,"build",source,"--"+mode,"-o",binary],text=True,capture_output=True,
                     stdin=sp.DEVNULL,timeout=300)
            if p.returncode:raise RuntimeError((trial,mode,origin,p.stderr[-1800:]))
            good=sp.run([binary,"0"],capture_output=True,text=True,timeout=15)
            if good.returncode or good.stdout.strip()!="ok":
                raise RuntimeError((trial,mode,origin,good.stdout[-500:],good.stderr[-800:]))
            results.append(dict(trial=trial+1,seed=origin,engine=mode,programs=BATCH,success=1,
                                elapsed_ns=time.monotonic_ns()-start,source_sha256=hashlib.sha256(text.encode()).hexdigest()))
        print("PASS executable batch",trial+1,"seeds",origin,"through",origin+BATCH-1,flush=True)
    return results


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("dest",type=Path)
    ap.add_argument("--front",type=Path)
    ap.add_argument("--first",type=int,default=42000)
    ap.add_argument("--seeds",type=int,default=5000)
    ap.add_argument("--batches",type=int,default=10)
    ap.add_argument("--m5",action="store_true")
    a=ap.parse_args()
    if min(a.first,a.batches,a.seeds)<0:ap.error("negative count")
    a.dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="FPP checked ")as temp:
        d=Path(temp)
        if a.seeds:
            front=a.front.resolve()if a.front else checked_front(d)
            record=corpus(front,d,a.first,a.seeds)
            (a.dest/"grammar.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
            print("PASS",a.seeds,"positive and",a.seeds,"negative cases",flush=True)
        if a.batches:
            modes=["debug","cpu","incremental","lto"]+(["llvm"]if a.m5 else [])
            rows=differential(d,modes,a.batches,a.first+100000)
            with (a.dest/"properties.csv").open("x",newline="")as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
                w.writeheader();w.writerows(rows)


if __name__=="__main__":main()
