"""Source breakpoints in the actual translated project with no edits to its code."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess as sp
import time
from build import FPP,PROFILE,digest


def inspect(project,work,inputs,reference,cache,out,count):
    unit=work/"fpp/unit000.fplus"
    if digest(unit)!=digest(project/"fpp/unit000.fplus"):raise ValueError("unexpected modification")
    if digest(work/"fpp/fpp.lock")!=json.loads((work/"environment.json").read_text())["lock_digest"]:
        raise ValueError("wrong project lock")
    lines=unit.read_text().splitlines()
    line=lines.index("    answer[0]=vf")+1
    focus="unit000.fplus:"+str(line)
    if cache.exists() or count<1:raise ValueError("use a new cache and positive count")
    env={**os.environ,**PROFILE,"FPLUS_BUILD_DIR":str(cache.resolve())}
    cmd=[FPP,"debug","main.fplus","--focus",focus,"--incremental","--stats","--locked","--offline","--jobs","4"]
    arg="bt\np vopz\np vf\np answer\nclear\ncontinue\n"
    out.mkdir(parents=True,exist_ok=False)
    with (out/"debug.csv").open("x",newline="") as log:
        w=csv.writer(log,lineterminator="\n")
        w.writerow(["seed","cold","elapsed_ns","compiled","reused","rows","answer0","sha256"])
        for idx in range(count):
            seed=idx+1
            file=inputs/f"test{seed}.csv"
            t0=time.perf_counter_ns()
            result=sp.run(cmd+["--",file.resolve()],text=True,input=arg,env=env,cwd=unit.parent,capture_output=True,timeout=1800)
            elapsed=time.perf_counter_ns()-t0
            if result.returncode:
                raise RuntimeError((result.returncode,result.stderr[-1400:]))
            text=result.stderr
            marker="breakpoint "+focus
            if marker not in text:raise ValueError("no breakpoint")
            trace=text[text.index(marker):]
            if trace.count("stopped ")!=1:raise ValueError("breakpoint not cleared")
            for phrase in ("stopped "+focus+" depth 2","in xc_0000 at "+focus,"in verify_0 at unit000.fplus:",
                           "in main at main.fplus:","vopz = ","vf = ","answer = shape 5","breakpoints cleared"):
                if phrase not in trace:raise ValueError((phrase,trace[-500:]))
            computed=float(re.search(r"vf = (\S+)",trace)[1])
            actual=float(re.search(r"vopz = (\S+)",trace)[1])
            with file.open()as data:
                arg0=float(data.readline().split(",")[0])
            size=len(result.stdout.splitlines())
            ref=reference/f"test{seed}-fpp.txt"
            if actual!=arg0 or computed!=float(result.stdout.splitlines()[0].split()[1]):
                raise ValueError("breakpoint values disagree with program")
            if result.stdout!=ref.read_text():raise ValueError("debug output differs from release")
            compiled,reused=map(int,re.search(r"compiled=(\d+) reused=(\d+)",text).groups())
            if idx>0 and compiled:raise ValueError("unexpected debug recompile")
            checksum=hashlib.sha256(result.stdout.encode()).hexdigest()
            if idx==0:
                (out/"trace.txt").write_text(trace.rstrip()+"\n")
                warnings=[s.strip()for s in text.splitlines() if "Warning:" in s]
                if warnings:(out/"warnings.txt").write_text("\n".join(warnings)+"\n")
            w.writerow([seed,int(idx==0),elapsed,compiled,reused,size,computed,checksum])
            log.flush()
            print("PASS",seed,focus,"rows",size,"compiled",compiled,"reused",reused,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for name in ("project","work","inputs","reference","cache","out"):
        ap.add_argument(name,type=Path)
    ap.add_argument("--count",type=int,default=10)
    inspect(**vars(ap.parse_args()))
