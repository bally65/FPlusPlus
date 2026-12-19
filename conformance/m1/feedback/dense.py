"""Measure the separate dense hydrogen reconstruction. No reference code was supplied."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import os
import random
import statistics
import subprocess as sp
import tempfile
from time import perf_counter_ns

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SOURCE=ROOT/"examples/science/hydrogen_dense.fplus"
PREVIEW="e799cdbab7fac80f41afde01ade362c2b965f6a3"
SEED=141705
MODES=("preview-gnu","preview-llvm","m1-gnu","m1-llvm","cached-gnu","cached-llvm")


def command(args,env):
    p=sp.run(list(map(str,args)),capture_output=True,text=True,timeout=300,env=env)
    if p.returncode:
        raise RuntimeError((args,p.returncode,p.stderr[-500:]))
    return p


def git(root,*args):
    return sp.check_output(["git","-C",root,*args],text=True).strip()


def reference(n):
    import numpy as np
    from scipy.linalg import eigh_tridiagonal
    h=40./(n+1)
    d=1./h**2-1./(np.arange(1,n+1)*h)
    off=np.full(n-1,-.5/h**2)
    return float(eigh_tridiagonal(d,off,select="i",select_range=(0,0),eigvals_only=True)[0])


def schedule():
    rng=random.Random(SEED)
    for j in range(10):
        for name in rng.sample(MODES,len(MODES)):
            yield j,name


def replay(data):
    if sha256(SOURCE.read_bytes()).hexdigest()!=data["source_sha256"]:
        raise ValueError("different input")
    if data["baseline"]!=PREVIEW or data["seed"]!=SEED:
        raise ValueError("protocol")
    reported=data["samples"]
    truth=data["answers"]["400"]
    for (trial,mode),r in zip(schedule(),reported,strict=True):
        if [r["round"],r["mode"],r["values"]]!=[trial,mode,truth]:
            raise ValueError("schedule or numerical mismatch")
        if min(r["build_ns"],r["run_ns"])<=0 or r["cache_hit"]!=mode.startswith("cached"):
            raise ValueError("timer or cache")
    for n,record in data["answers"].items():
        values=[float.fromhex(x) for x in record]
        if not (len(values)==10 and values[0]==int(n) and values[3]<1e-11 and
                abs(values[2]-data["scipy_Ha"][n])<2e-11 and abs(values[9]-1)<1e-12):
            raise ValueError("invalid physical fixture")
    return {mode:{key:statistics.median(row[key]for row in reported if row["mode"]==mode)/1e6
                 for key in ("build_ns","run_ns")}for mode in MODES}


def run(base,d):
    if git(base,"rev-parse","HEAD")!=PREVIEW:
        raise ValueError("wrong baseline checkout")
    for root in [base,ROOT]:
        if git(root,"status","--porcelain","--","compiler","fpp"):
            raise ValueError("build from a clean compiler checkout")
    sizes=(64,100,200,400,800,1024)
    env={**os.environ,"FPLUS_BUILD_DIR":str(d/"cache")}
    env.pop("FPP_FRONT_CHECKS",None)
    data={"seed":SEED,"baseline":PREVIEW,"candidate":git(ROOT,"rev-parse","HEAD"),
          "source_sha256":sha256(SOURCE.read_bytes()).hexdigest(),"source_lines":len(SOURCE.read_text().splitlines()),
          "scipy_Ha":{str(n):reference(n) for n in sizes},"answers":{},"samples":[],"warmup":{}}
    # Build the drivers separately. This prevents the application benchmark
    # from conflating a compiler rebuild with an ordinary source build.
    for label,root in [("preview",base),("m1",ROOT)]:
        start=perf_counter_ns()
        command([root/"fpp","compiler-path"],env)
        data["warmup"][label+"_frontend_ns"]=perf_counter_ns()-start
    for trial,mode in [(-1,m)for m in MODES]+list(schedule()):
        kind,provider=mode.split("-")
        compiler=(base if kind=="preview" else ROOT)/"fpp"
        exe=d/mode
        if exe.exists():
            exe.unlink()
        options=["--llvm" if provider=="llvm" else "--cpu","--deny-unsafe","--stats"]
        if kind!="preview":
            options.append("--std=m1")
        if kind=="cached":
            options.append("--cache")
        start=perf_counter_ns()
        p=command([compiler,"build",SOURCE,*options,"-o",exe],env)
        build=perf_counter_ns()-start
        hit="fpp: cache hit" in p.stderr
        if trial==-1 and kind=="cached":
            if "fpp: cache miss" not in p.stderr:
                raise ValueError("warm-up should fill an empty cache")
            data["warmup"][mode+"_first_build_ns"]=build
        for n in (sizes if trial<0 and kind=="m1" else [400]):
            start=perf_counter_ns()
            raw=command([exe,n],env)
            elapsed=perf_counter_ns()-start
            values=[float(v).hex() for v in raw.stdout.split()]
            if data["answers"].setdefault(str(n),values)!=values:
                raise ValueError((mode,n,values,data["answers"][str(n)]))
            if trial>=0:
                data["samples"].append({"round":trial,"mode":mode,"build_ns":build,
                    "cache_hit":hit,"run_ns":elapsed,"values":values})
        if trial>=0 and len(data["samples"])%6==0:
            print("PASS dense application builds",trial+1,"/ 10",flush=True)
    data["summary_ms"]={mode:{"compile":row["build_ns"],"execute":row["run_ns"]}
                        for mode,row in replay(data).items()}
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path)
    p.add_argument("--json",type=Path,required=True)
    opt=p.parse_args()
    if opt.baseline:
        with tempfile.TemporaryDirectory(prefix="fpp-atom-") as td:
            result=run(opt.baseline.resolve(),Path(td))
        with opt.json.open("x") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    else:
        result=json.loads(opt.json.read_bytes())
    summary={mode:{"compile":row["build_ns"],"execute":row["run_ns"]}
             for mode,row in replay(result).items()}
    if result["summary_ms"]!=summary:
        raise ValueError("changed summary")
    print(json.dumps(summary,indent=2))
