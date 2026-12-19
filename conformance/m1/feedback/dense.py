"""Measure the separate dense hydrogen reconstruction. No reference code was supplied."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import math
import os
import random
import statistics
import subprocess as sp
import tempfile
from time import perf_counter_ns

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SOURCE=ROOT/"examples/science/hydrogen_dense.fplus"
PAIR=SOURCE.with_name("hydrogen_pair.fplus")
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


def grids(source):
    return (100,200,400,800,1024) if source==PAIR else (64,100,200,400,800,1024)


def reference(n,index=0):
    import numpy as np
    from scipy.linalg import eigh_tridiagonal
    h=40./(n+1)
    d=1./h**2-1./(np.arange(1,n+1)*h)
    off=np.full(n-1,-.5/h**2)
    return float(eigh_tridiagonal(d,off,select="i",select_range=(index,index),eigvals_only=True)[0])


def schedule():
    rng=random.Random(SEED)
    for j in range(10):
        for name in rng.sample(MODES,len(MODES)):
            yield j,name


def cold_schedule():
    rng=random.Random(SEED+1)
    for j in range(5):
        for mode in rng.sample(["gnu","llvm"],2):
            yield j,mode


def cold_builds(d,source,env,expected):
    # A new compiler directory per trial excludes both front-end and application hits.
    rows=[]
    for trial,mode in cold_schedule():
        build=d/f"empty-{trial}-{mode}"
        local={**env,"FPLUS_BUILD_DIR":str(build),"FPP_FRONT_JOBS":"auto"}
        exe=d/"first"
        exe.unlink(missing_ok=True)
        if build.exists():
            raise ValueError("expected a fresh compiler directory")
        flag="--cpu" if mode=="gnu" else "--llvm"
        args=[ROOT/"fpp","build",source,flag,"--std=m1","--deny-unsafe","--stats","--cache","-o",exe]
        start=perf_counter_ns()
        result=command(args,local)
        ns=perf_counter_ns()-start
        if "fpp: cache miss" not in result.stderr or not build.is_dir():
            raise ValueError("unexpected warm compiler or cache hit")
        values=[float(v).hex() for v in command([exe,400],local).stdout.split()]
        if values!=expected:
            raise ValueError("unexpected cold build output")
        rows.append({"round":trial,"mode":mode,"build_ns":ns,"values":values})
        print("PASS fresh compiler and application",trial+1,mode,flush=True)
    return rows


def cold_summary(data):
    rows=data["fresh_builds"]
    for (trial,mode),row in zip(cold_schedule(),rows,strict=True):
        if (trial,mode)!=(row["round"],row["mode"]) or row["build_ns"]<=0 or row["values"]!=data["answers"]["400"]:
            raise ValueError("cold build order, timer or output")
    return {m:statistics.median(r["build_ns"] for r in rows if r["mode"]==m)/1e6
            for m in ["gnu","llvm"]}


def replay(data,source=SOURCE):
    if (sha256(source.read_bytes()).hexdigest()!=data["source_sha256"] or
            len(source.read_text().splitlines())!=data["source_lines"]):
        raise ValueError("different input")
    if data["baseline"]!=PREVIEW or data["seed"]!=SEED:
        raise ValueError("protocol")
    sizes=set(map(str,grids(source)))
    if set(data["answers"])!=sizes or set(data["scipy_Ha"])!=sizes:
        raise ValueError("grid inventory")
    if source==PAIR and set(data["scipy_2s_Ha"])!=sizes:
        raise ValueError("excited-state inventory")
    if source==PAIR and cold_summary(data)!=data["fresh_build_ms"]:
        raise ValueError("cold build summary")
    reported=data["samples"]
    truth=data["answers"]["400"]
    for (trial,mode),r in zip(schedule(),reported,strict=True):
        if [r["round"],r["mode"],r["values"]]!=[trial,mode,truth]:
            raise ValueError("schedule or numerical mismatch")
        if min(r["build_ns"],r["run_ns"])<=0 or r["cache_hit"]!=mode.startswith("cached"):
            raise ValueError("timer or cache")
    for n,record in data["answers"].items():
        values=[float.fromhex(x) for x in record]
        if not (len(values)==(22 if source==PAIR else 10) and all(map(math.isfinite,values)) and
                values[0]==int(n) and 0<=values[3]<1e-11 and
                abs(values[2]-data["scipy_Ha"][n])<2e-11 and abs(values[9]-1)<1e-12):
            raise ValueError("invalid physical fixture")
        if source==PAIR and not (abs(values[10]-data["scipy_2s_Ha"][n])<2e-11 and
                values[2]<values[10]<0 and 0<=values[11]<1e-11 and abs(values[13]-1)<1e-12 and
                abs(values[18])<1e-11 and all(.99<=v<=1+1e-12 for v in values[19:21]) and
                values[21]==values[10]-values[2]):
            raise ValueError("invalid radial state pair")
    return {mode:{key:statistics.median(row[key]for row in reported if row["mode"]==mode)/1e6
                 for key in ("build_ns","run_ns")}for mode in MODES}


def run(base,d,source=SOURCE):
    if git(base,"rev-parse","HEAD")!=PREVIEW:
        raise ValueError("wrong baseline checkout")
    for root in [base,ROOT]:
        if git(root,"status","--porcelain","--","compiler","fpp"):
            raise ValueError("build from a clean compiler checkout")
    sizes=grids(source)
    env={**os.environ,"FPLUS_BUILD_DIR":str(d/"cache")}
    env.pop("FPP_FRONT_CHECKS",None)
    env.pop("FPP_FRONT_JOBS",None)
    data={"seed":SEED,"baseline":PREVIEW,"candidate":git(ROOT,"rev-parse","HEAD"),
          "source_sha256":sha256(source.read_bytes()).hexdigest(),"source_lines":len(source.read_text().splitlines()),
          "scipy_Ha":{str(n):reference(n) for n in sizes},"answers":{},"samples":[],"warmup":{}}
    if source==PAIR:
        data["scipy_2s_Ha"]={str(n):reference(n,1) for n in sizes}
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
        p=command([compiler,"build",source,*options,"-o",exe],env)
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
    if source==PAIR:
        data["fresh_builds"]=cold_builds(d,source,env,data["answers"]["400"])
        data["fresh_build_ms"]=cold_summary(data)
    data["summary_ms"]={mode:{"compile":row["build_ns"],"execute":row["run_ns"]}
                        for mode,row in replay(data,source).items()}
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path)
    p.add_argument("--pair",action="store_true",help="check both 1s and 2s in the 190-line reconstruction")
    p.add_argument("--json",type=Path,required=True)
    opt=p.parse_args()
    source=PAIR if opt.pair else SOURCE
    if opt.baseline:
        with tempfile.TemporaryDirectory(prefix="fpp-atom-") as td:
            result=run(opt.baseline.resolve(),Path(td),source)
        with opt.json.open("x") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    else:
        result=json.loads(opt.json.read_bytes())
    summary={mode:{"compile":row["build_ns"],"execute":row["run_ns"]}
             for mode,row in replay(result,source).items()}
    if result["summary_ms"]!=summary:
        raise ValueError("changed summary")
    if source==PAIR:
        print("Fresh compiler and application (ms)",result["fresh_build_ms"])
    print(json.dumps(summary,indent=2))
