#!/usr/bin/env python3
"""End-to-end M5 CLI timings. Each trial uses its own empty build directory."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess as sp
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
CLI=ROOT/"fpp"
APP=ROOT/"examples/json_inspect.fplus"
DATA=ROOT/"examples/profile.json"
out=Path(sys.argv[1]).resolve()
out.mkdir()
rows=[]

def measure(cmd,stage,mode,env,outfile=None,cache=None):
    start=time.perf_counter_ns()
    result=sp.run(["/usr/bin/time","-l",*cmd],cwd=ROOT,capture_output=True,env=env,timeout=180)
    elapsed=(time.perf_counter_ns()-start)/1e6
    text=result.stderr.decode()
    if result.returncode or cache and f"cache {cache} " not in text:
        raise RuntimeError((stage,text[:1500]))
    rss=int(re.search(r"(\d+)\s+maximum resident set size",text).group(1))
    size=outfile.stat().st_size if outfile else 0
    digest=hashlib.sha256((outfile.read_bytes() if outfile else result.stdout)).hexdigest()
    if stage in ("run","run_repeat"):
        values=[json.loads(row)for row in result.stdout.splitlines()]
        if len(values)!=12 or values[10]['value']!="9007199254740993" or values[-1]["kind"]!="null":
            raise ValueError(values)
    graph=re.search(r"files=(\d+) lines=(\d+) nodes=(\d+) live=(\d+) materialized=(\d+)",text)
    rows.append([trial,mode,stage,elapsed,rss,size,digest,*(graph.groups()if graph else [""]*5)])
    return digest

for trial in range(1,11):
    with tempfile.TemporaryDirectory(prefix="fpp-timing-")as tmp:
        d=Path(tmp)
        env=dict(os.environ,FPLUS_BUILD_DIR=str(d/"cpu-build"),OMP_NUM_THREADS="1")
        measure([CLI,"check",APP,"--stats"],"empty_frontend","check",env)
        measure([CLI,"check",APP,"--stats"],"warm_frontend","check",env)
        modes=["cpu","llvm","debug"]
        k=(trial-1)%len(modes)
        outputs=set()
        for mode in modes[k:]+modes[:k]:
            binary=d/mode
            command=[CLI,"build",APP,"--"+mode,"--cache","--stats","-o",binary]
            first=measure(command,"miss",mode,env,binary,"miss")
            second=measure(command,"hit",mode,env,binary,"hit")
            if first!=second:raise RuntimeError("different artifact on cache hit")
            outputs.add(measure([binary,DATA],"run",mode,env))
            outputs.add(measure([binary,DATA],"run_repeat",mode,env))
        if len(outputs)!=1:raise RuntimeError("backend mismatch")
    print("PASS",trial,flush=True)
with (out/"builds.csv").open("w") as stream:
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(("trial","mode","stage","wall_ms","time_l_rss_bytes","file_bytes","sha256","files","lines","nodes","live","materialized"))
    writer.writerows(rows)
with (out/"summary.csv").open("w")as stream:
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(("mode","stage","median_ms","lo_ms","hi_ms","max_rss_bytes","median_file_bytes"))
    for mode,stage in sorted(set((r[1],r[2])for r in rows)):
        group=[r for r in rows if r[1:3]==[mode,stage]]
        times=sorted(r[3]for r in group)
        if len(times)!=10:raise ValueError(mode)
        writer.writerow([mode,stage,statistics.median(times),times[1],times[8],max(r[4]for r in group),statistics.median(r[5]for r in group)])
