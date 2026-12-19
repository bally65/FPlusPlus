"""Measure only the verified whole-project hit path on the same program."""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import re
import shutil
from statistics import median
import subprocess as sp
import time
from build import FPP,PROFILE,digest


def test(project,work,inputs,out,cache):
    out.mkdir(parents=True,exist_ok=False)
    cache.mkdir(parents=True,exist_ok=False)
    if digest(work/"fpp/unit000.fplus")!=digest(project/"fpp/unit000.fplus"):raise ValueError("active source edit")
    if digest(work/"fpp/main.fplus")!=digest(project/"fpp/main.fplus"):raise ValueError("entry changed")
    env={**os.environ,**PROFILE,"FPLUS_BUILD_DIR":str(cache.resolve())}
    q=out/"probe"
    command=[FPP,"build","main.fplus","--jobs","4","--stats","--incremental","--cache","--locked","--offline","-o",q.resolve()]
    hits=[]
    with (out/"reuse.csv").open("x",newline="")as f:
        fields="trial hit build_s bytes sha256 reference_equal".split()
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n")
        w.writeheader()
        for trial in range(11):
            start=time.perf_counter_ns()
            p=sp.run(command,env=env,capture_output=True,text=True,cwd=work/"fpp",timeout=1800)
            elapsed=(time.perf_counter_ns()-start)/1.e9
            if p.returncode:raise RuntimeError((p.returncode,p.stderr[-1500:]))
            hit="project cache hit" in p.stderr
            if hit!=(trial>0) or (not hit and "project cache miss"not in p.stderr):
                raise ValueError((trial,p.stderr[-800:]))
            seed=trial or 1
            actual=sp.check_output([q.resolve(),inputs.resolve()/f"test{seed}.csv"],timeout=90)
            baseline=(work/"stress"/f"test{seed}-fpp.txt").read_bytes()
            if actual!=baseline:raise ValueError("cache result disagrees with uncached build")
            if trial>0:hits.append(elapsed)
            w.writerow(dict(trial=trial,hit=int(hit),build_s=elapsed,bytes=q.stat().st_size,sha256=digest(q),reference_equal=1))
            f.flush()
            print(trial,"hit"if hit else"miss",round(elapsed,5),"s, identical output",flush=True)
            q.unlink()
    hits.sort()
    print("median_seconds",median(hits),"order2",hits[1],"order9",hits[8])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ["project","work","inputs","out","cache"]:
        parser.add_argument(name,type=Path)
    test(**vars(parser.parse_args()))
