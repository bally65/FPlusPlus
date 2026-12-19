"""Alternate verified per-file and batch module restoration on a real Libxc port."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import struct
import os
import re
import shutil
import statistics
import subprocess as sp
import tempfile
import time
from build import FPP, PROFILE, FLAGS, CXX, build_cpp, digest, check_tree


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fp64(blob):
    labels=set()
    result={}
    for raw in blob.splitlines():
        if not raw.strip():
            continue
        tag,*values=raw.split()
        require(tag.startswith(b"k") and tag[1:].isdigit() and tag not in labels, "invalid label")
        labels.add(tag)
        for j,field in enumerate(values):
            value=float(field)
            require(math.isfinite(value),"nonfinite value in domain trial")
            result[tag,j]=struct.pack("<d",value)
    require(len(labels)==2115 and len(result)==28444,"incomplete result set")
    return result


def bit_digest(mapping):
    return hashlib.sha256(b"".join(mapping[k]for k in sorted(mapping))).hexdigest()


def summary(folder):
    with (folder / "trials.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    index = {(r["phase"],int(r["trial"]),int(r["batch"])):r for r in rows}
    require(len(index) == len(rows) == 40, "ten pairs per phase")
    report = []
    for phase, changed in (("unchanged",0),("edit",1)):
        scalar, grouped = [], []
        for trial in range(1,11):
            a,b = (index[phase,trial,i] for i in (0,1))
            require(a["object_sha"]==b["object_sha"] and a["text_sha"]==b["text_sha"],"different artifacts")
            require(a["reference"]==a["fp64"]==b["reference"]==b["fp64"],"C++ bits")
            require(a["affected_values"]==b["affected_values"] and a["affected_functions"]==b["affected_functions"],
                    "inconsistent dependent counts")
            require((int(a["affected_values"])>1)==bool(changed) and
                    (int(a["affected_functions"])>1)==bool(changed),"dependency propagation")
            require(a["source_sha"]==b["source_sha"] and a["keys_sha"]==b["keys_sha"],"cache key mismatch")
            for item in (a,b):
                require(int(item["compiled"])==changed and int(item["reused"])==114-changed,"unit counts")
                require(int(item["values"])==28444 and int(item["elapsed_ns"])>0,"output or clock")
                require(int(item["sequence"])==1+((trial-1+int(item["batch"]))%2),"order")
            scalar.append(int(a["elapsed_ns"])/1e9)
            grouped.append(int(b["elapsed_ns"])/1e9)
        gains=[x/y for x,y in zip(scalar,grouped)]
        for label,data in (("single_s",scalar),("batch_s",grouped),("ratio",gains)):
            ordered=sorted(data)
            report.append([phase,label,statistics.median(data),ordered[1],ordered[8],ordered[0],ordered[9]])
    return report


def run(project,dest,scratch):
    project=project.resolve()
    check_tree(project)
    meta=project/"MANIFEST.sha256"
    for row in meta.read_text().splitlines():
        checksum,name=row.split("  ",1)
        require(digest(project/name)==checksum,name)
    app=scratch/"app"
    app.mkdir()
    for file in (project/"fpp").glob("*.fplus"):
        if file.name!="primitives.fplus":
            shutil.copy2(file,app/file.name)
    for file in ("fpp.lock","fpp.pkg"):
        shutil.copy2(project/"demo"/file,app/file)
    shutil.copytree(project/"demo/store",app/".fpp/store")
    reference=(project/"demo/expected.txt").read_bytes()
    baseline=fp64(reference)
    expected=reference.split()
    require(len(expected)==28444+2115 and expected[0]==b"k0","unexpected input")
    original=(app/"unit000.fplus").read_bytes()
    require(b"    answer[0]=vf\n" in original,"edit target")
    dest.mkdir()
    flags=["--locked","--offline","--incremental","--jobs","4","--stats"]
    env={**os.environ,**PROFILE,"LC_ALL":"C","TZ":"UTC","SOURCE_DATE_EPOCH":"1704067200"}
    # Build the corresponding C++ program for every edit outside the F++ timing window.
    shutil.copytree(project/"cpp",scratch/"cpp")
    cpp_unit=scratch/"cpp/unit000.cpp"
    cpp_original=cpp_unit.read_bytes()
    require(b"  out[0] = f;" in cpp_original,"reference target")
    references={}
    for i in range(11):
        delta=i/8
        changed=cpp_original if not i else cpp_original.replace(
            b"  out[0] = f;",f"  out[0] = f + {delta};".encode(),1)
        cpp_unit.write_bytes(changed)
        cpp,compiled,_,names=build_cpp(scratch,scratch/"oracle",str(i),env,4)
        require(compiled==(1 if i else 112) and (not i or names=="unit000.cpp"),"C++ unit selection")
        references[delta]=fp64(sp.check_output([cpp,project/"demo/test101.csv"],timeout=90))
        require(set(references[delta])==set(baseline),"reference IDs")
        diff=[key for key in baseline if baseline[key]!=references[delta][key]]
        require(bool(diff)==bool(i),"reference mismatch")
        print("reference",i,"affected",len(diff),"values in",len({q[0]for q in diff}),"functions",flush=True)
    cache=scratch/"base"
    def config(directory,mode):
        return {**env,"FPLUS_BUILD_DIR":str(directory),"FPP_BATCH_UNITS":str(mode)}
    for role in ("fplus","fpp-package"):
        sp.run([FPP,"compiler-path",role],cwd=app,env=config(cache,1),check=True,stdout=sp.DEVNULL)
    src=FPP.parent/"compiler/fxx/src"
    inputs=[Path(__file__),FPP.parent/"compiler/fxx/fpp",*(src/f for f in
            ("units.sh","build_cache.sh","tool_cache.sh","packages/cli.f90","packages/unit_cache.inc"))]
    inputs.append(Path(__file__).with_name("build.py"))
    before={str(p.relative_to(FPP.parent)):digest(p) for p in inputs}
    config_file=dict(trials=10,cpp_flags=FLAGS,cpp=sp.check_output([CXX,"--version"],text=True).splitlines()[0],flags=flags,limits=PROFILE,tool_inputs=before,project_sha=digest(meta),
                     reference_sha=digest(project/"demo/expected.txt"),
                     compiler=sp.check_output([env.get("FC","gfortran"),"--version"],text=True).splitlines()[0])
    (dest/"setup.json").write_text(json.dumps(config_file,indent=2)+"\n")

    def compile_one(phase,trial,sequence,batch,folder,delta):
        unit=app/"unit000.fplus"
        out=scratch/"evaluate"
        if out.exists():
            out.unlink()
        start=time.perf_counter_ns()
        result=sp.run([FPP,"build","main.fplus",*flags,"-o",out],cwd=app,env=config(folder,batch),
                      capture_output=True,text=True,timeout=1200)
        elapsed=time.perf_counter_ns()-start
        log=result.stderr
        if result.returncode:
            raise RuntimeError(log[-1500:])
        count=re.search(r"compiled=(\d+) reused=(\d+)",log)
        expected_count={"initial":114,"unchanged":0,"edit":1}[phase]
        require(count and tuple(map(int,count.groups()))==(expected_count,114-expected_count),log[-1400:])
        keys=re.findall(r"fpp: module (?:hit|build) (\S+\.o [0-9a-f]{64})",log)
        require(len(set(keys))==len(keys)==114,"cache keys")
        if phase=="edit":
            require(re.findall(r"fpp: module build (\S+)",log)==["part2.o"],"invalidation target")
        if batch:
            count2=re.search(r"indexed=(\d+) restored=(\d+)",log)
            require(count2 and int(count2[1])==112 and int(count2[2])==max(0,112-expected_count),"batch summary")
        else:
            require("fpp: indexed=" not in log,"wrong cache path")
        output=sp.check_output([out,project/"demo/test101.csv"],cwd=app,timeout=90)
        fields=output.split()
        observed=fp64(output)
        oracle=references[delta]
        require(observed==oracle,"result differs from corresponding C++ reference")
        affected={key for key in baseline if baseline[key]!=observed[key]}
        require(float(fields[1])==float(expected[1])+delta,"unexpected edited result")
        if not delta:
            require(output==reference,"output differs from baseline")
        print(phase,trial,sequence,batch,round(elapsed/1e9,4),flush=True)
        return dict(phase=phase,trial=trial,sequence=sequence,batch=batch,elapsed_ns=elapsed,
                    compiled=expected_count,reused=114-expected_count,values=28444,object_sha=digest(out),
                    text_sha=hashlib.sha256(output).hexdigest(),source_sha=digest(unit),
                    keys_sha=hashlib.sha256("\n".join(keys).encode()).hexdigest(),
                    underflow=int("Wunderflow" in log),affected_values=len(affected),
                    affected_functions=len({key[0]for key in affected}),
                    reference=bit_digest(oracle),fp64=bit_digest(observed))

    base=compile_one("initial",0,0,1,cache,0)
    (dest/"initial.json").write_text(json.dumps(base,indent=2)+"\n")
    with (dest/"trials.csv").open("x",newline="") as log:
        w=csv.DictWriter(log,fieldnames=list(base),lineterminator="\n")
        w.writeheader()
        for trial in range(1,11):
            for phase in ("unchanged","edit"):
                delta=trial/8 if phase=="edit" else 0
                data=original if not delta else original.replace(b"    answer[0]=vf\n",
                        f"    answer[0]=vf+f64({delta})\n".encode(),1)
                (app/"unit000.fplus").write_bytes(data)
                for seq,batch in enumerate(((0,1) if trial%2 else (1,0)),1):
                    require(before=={str(p.relative_to(FPP.parent)):digest(p) for p in inputs},"tools changed")
                    with tempfile.TemporaryDirectory(dir=scratch)as new:
                        copy=Path(new)/"cache"
                        shutil.copytree(cache,copy)
                        row=compile_one(phase,trial,seq,batch,copy,delta)
                        w.writerow(row)
                        log.flush()
    report=summary(dest)
    with (dest/"summary.csv").open("x",newline="")as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["phase","metric","median","order2","order9","minimum","maximum"])
        w.writerows(report)
    print("PASS 40 verified builds, 1,137,760 FP64 results and 20 paired binary comparisons",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="Fpp paired cache ") as work:
        run(a.project,a.output.resolve(),Path(work))
