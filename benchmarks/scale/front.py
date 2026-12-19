"""Alternate two native front ends. Require identical generated source trees."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess as sp
import sys
from statistics import median
import tempfile
import time

from build import PROFILE,check_tree,digest


def emit(binary,src,dest,environment):
    dest.mkdir()
    cmd=[str(binary.resolve()),str(src),"units",str(dest/"main.f90"),str(dest/"device")]
    if sys.platform=="darwin":
        cmd=["/usr/bin/time","-l",*cmd]
    before=time.perf_counter_ns()
    proc=sp.run(cmd,env=environment,capture_output=True,text=True,timeout=300)
    elapsed=time.perf_counter_ns()-before
    if proc.returncode:
        raise RuntimeError((binary,proc.returncode,proc.stderr[-1500:]))
    peak=re.search(r"(\d+) +maximum resident set size",proc.stderr)
    match=re.search(r"files=(\d+) lines=(\d+) nodes=(\d+) live=(\d+) materialized=(\d+) procedures=(\d+)",proc.stderr)
    if not match:raise ValueError("missing front end report")
    sha=hashlib.sha256()
    files=sorted(dest.glob("*.f90"))
    for file in files:
        sha.update(file.name.encode()+b"\0"+bytes.fromhex(digest(file)))
    if not files:raise ValueError("no generated units")
    return dict(elapsed_ns=elapsed,peak_bytes=int(peak[1])if peak else "",
                sources=int(match[1]),lines=int(match[2]),nodes=int(match[3]),live=int(match[4]),
                materialized=int(match[5]),procedures=int(match[6]),emitted=len(files),
                identical_tree_sha256=sha.hexdigest())


def compare(project,before,after,output,runs):
    if runs<1:raise ValueError("no trials")
    check_tree(project)
    output.mkdir(parents=True,exist_ok=False)
    compiler=Path(__file__).resolve().parents[2]/"compiler/fxx"
    env={**os.environ,**PROFILE,"FPLUS_STATS":"1","FPLUS_STDLIB":str(compiler/"stdlib"),
         "FPLUS_RUNTIME":str(compiler/"src/runtime")}
    for key in ("FPLUS_MODULE_DIR","FPLUS_LSP_OVERLAY","FPLUS_PACKAGE_DIR"):
        env.pop(key,None)
    entries=[("before",before),("after",after)]
    checks=set();ratios=[];terms={name:[]for name,_ in entries}
    with (output/"front.csv").open("x",newline="")as log:
        writer=None
        for trial in range(1,runs+1):
            for slot,(label,binary)in enumerate(entries if trial%2 else reversed(entries),1):
                with tempfile.TemporaryDirectory(prefix="fpp-front-")as folder:
                    row=emit(binary,project.resolve()/"fpp/main.fplus",Path(folder)/"out",env)
                checks.add(row["identical_tree_sha256"])
                if len(checks)!=1:raise ValueError("generated output changed")
                terms[label].append(row)
                combined=dict(trial=trial,slot=slot,version=label,**row)
                if writer is None:
                    writer=csv.DictWriter(log,fieldnames=list(combined),lineterminator="\n")
                    writer.writeheader()
                writer.writerow(combined)
                log.flush()
            ratio=terms["before"][-1]["elapsed_ns"]/terms["after"][-1]["elapsed_ns"]
            ratios.append(ratio)
            print("trial",trial,"before/after",round(ratio,4),flush=True)
    summary=dict(trials=runs,first_version="before",median_ratio=median(ratios),minimum=min(ratios),
                 same_tree=checks.pop(),flags=PROFILE)
    if runs==10:
        summary.update(order2=sorted(ratios)[1],order9=sorted(ratios)[8])
    for tag,exe in entries:
        rows=terms[tag]
        sizes=[r["peak_bytes"]for r in rows if r["peak_bytes"]]
        summary[tag]=dict(binary_sha256=digest(exe),median_s=median(r["elapsed_ns"]for r in rows)/1.e9,
                          maximum_bytes=max(sizes) if sizes else None)
    (output/"front.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("project","before","after","output"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--runs",type=int,default=10)
    compare(**vars(parser.parse_args()))
