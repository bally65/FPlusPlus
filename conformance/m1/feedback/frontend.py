"""Fortran front-end cold and warm builds. No application time is included."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess as sp
import tempfile
from time import perf_counter_ns

ROOT=Path(__file__).resolve().parents[3]
FPP=ROOT/"fpp"
SEED=33022


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def driver(d,jobs,**changes):
    env={**os.environ,"FPLUS_BUILD_DIR":str(d),"FPP_FRONT_CHECKS":"0","FPP_FRONT_JOBS":jobs,**changes}
    start=perf_counter_ns()
    p=sp.run([FPP,"compiler-path"],text=True,capture_output=True,timeout=180,cwd=d.parent,env=env)
    return p,perf_counter_ns()-start


def schedule(count):
    rng=random.Random(SEED)
    first=["1","3"]*(count//2)
    rng.shuffle(first)
    for i,job in enumerate(first):
        for field in [job,"3" if job=="1" else "1"]:
            yield i,field


def measure(folder,count):
    report={"seed":SEED,"rounds":count,"system":platform.system(),"machine":platform.machine(),
            "source":digest(ROOT/"compiler/fxx/src/tool_cache.sh"),
            "fc":sp.check_output([os.environ.get("FC","gfortran"),"--version"],text=True).splitlines()[0],
            "trials":[]}
    for trial,jobs in schedule(count):
        d=folder/f"private {trial} {jobs}"
        child,cold=driver(d,jobs)
        if child.returncode:
            raise ValueError(child.stderr[-1000:])
        front=Path(child.stdout.strip())
        warm_child,warm=driver(d,jobs)
        if warm_child.returncode or warm_child.stdout!=child.stdout:
            raise ValueError("warm cache identity")
        generated=folder/"emitted.f90"
        env={**os.environ,"FPLUS_STDLIB":str(ROOT/"compiler/fxx/stdlib"),"FPLUS_RUNTIME":str(ROOT/"compiler/fxx/src/runtime")}
        sp.run([front,ROOT/"examples/science/hydrogen_dense.fplus","cpu",generated,folder/"device"],
               cwd=folder,env=env,check=True,timeout=90)
        report["trials"].append({"trial":trial,"jobs":jobs,"cold_ns":cold,"warm_ns":warm,
            "native_sha256":digest(front),"fortran_sha256":digest(generated)})
        print("PASS",trial+1,jobs,round(cold/1e6,3),round(warm/1e6,3),flush=True)
    return report


def calculate(r):
    n=r["rounds"]
    if n<2 or n%2 or r["seed"]!=SEED or r["source"]!=digest(ROOT/"compiler/fxx/src/tool_cache.sh"):
        raise ValueError("protocol or source changed")
    if [(s["trial"],s["jobs"])for s in r["trials"]]!=list(schedule(n)):
        raise ValueError("incorrect ordering")
    for field in ["native_sha256","fortran_sha256"]:
        if len({x[field] for x in r["trials"]})!=1:
            raise ValueError("different build product "+field)
    cost={(x["trial"],x["jobs"]):x for x in r["trials"]}
    ratios=sorted(cost[i,"1"]["cold_ns"]/cost[i,"3"]["cold_ns"]for i in range(n))
    out={"median_speedup":statistics.median(ratios),"min_speedup":ratios[0],"max_speedup":ratios[-1]}
    for jobs in ("1","3"):
        for key in ("cold_ns","warm_ns"):
            times=[cost[i,jobs][key]for i in range(n)]
            if min(times)<=0:
                raise ValueError("invalid clock")
            out[f"{jobs}_{key}"]=statistics.median(times)
    return out


def controls(folder):
    # A failed child must not publish a partial executable or digest.
    provider=shutil.which(os.environ.get("FC","gfortran"))
    if not provider:
        raise RuntimeError("GNU Fortran required")
    wrapper=folder/"test compiler"
    wrapper.write_text("""#!/bin/sh
set -eu
compile=0
for word in "$@"; do
  if [ "$word" = "-c" ]; then compile=1; fi
  case "$word" in
    */lower.f90)
      if [ "$compile" = 1 ];then
        printf 'call\\n' >>"$FRONT_LOG"
        if [ "$FRONT_FAIL" = 1 ];then echo 'injected lower build failure' >&2;exit 13;fi
      fi;;
  esac
done
exec "$FRONT_FC" "$@"
""")
    wrapper.chmod(0o700)
    cache=folder/"shared"
    log=folder/"count"
    options=dict(FC=str(wrapper),FRONT_FC=provider,FRONT_LOG=str(log))
    bad,_=driver(cache,"3",FRONT_FAIL="1",**options)
    if bad.returncode==0 or "injected lower build failure" not in bad.stderr or list(cache.rglob("fplus*")):
        raise ValueError(("partial build published",bad.stderr))
    invalid,_=driver(cache,"9")
    if invalid.returncode!=2 or "FPP_FRONT_JOBS" not in invalid.stderr:
        raise ValueError("invalid mode accepted")
    def run(_):
        proc,_elapsed=driver(cache,"3",FRONT_FAIL="0",**options)
        if proc.returncode:
            raise ValueError(proc.stderr)
        return proc.stdout
    with ThreadPoolExecutor(max_workers=6)as threads:
        paths=list(threads.map(run,range(6)))
    if len(set(paths))!=1 or log.read_text().splitlines()!=["call","call"]:
        raise ValueError("more than one successful parallel build")
    app=Path(paths[0].strip())
    auto,_=driver(folder/"automatic","auto")
    if auto.returncode or digest(app)!=digest(Path(auto.stdout.strip())):
        raise ValueError("automatic selection changed compiler output")
    print("PASS failed worker left no executable, invalid setting rejected, six callers shared one retry and auto matched")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json",type=Path)
    p.add_argument("--rounds",type=int,default=10)
    p.add_argument("--controls",action="store_true")
    p.add_argument("--replay",type=Path)
    a=p.parse_args()
    if a.replay:
        result=json.loads(a.replay.read_bytes())
        if calculate(result)!=result["summary"]:
            raise ValueError("summary drift")
        print(result["summary"])
    else:
        with tempfile.TemporaryDirectory(prefix="fpp-build-") as td:
            if a.controls:
                controls(Path(td))
            if a.json:
                result=measure(Path(td),a.rounds)
                result["summary"]=calculate(result)
                with a.json.open("x")as f:
                    json.dump(result,f,indent=2)
                    f.write("\n")
                print(result["summary"])
            elif not a.controls:
                p.error("select --json, --controls or --replay")
