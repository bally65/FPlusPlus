"""Compare verified compiler cache startup with the prior flat directory."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import random
import statistics
import subprocess as sp
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
N=30
CANDIDATES=("prior-check","current-check","syntax-check","prior-run","current-run")
INPUT="print(4+3)\n"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def summarize(folder):
    with (folder/"trials.csv").open() as log:
        rows=list(csv.DictReader(log))
    data={(int(s["trial"]),s["mode"]):s for s in rows}
    if len(data)!=len(rows) or len(rows)!=N*len(CANDIDATES):
        raise ValueError("expected 30 runs per method")
    for i in range(1,N+1):
        group=[data[i,c] for c in CANDIDATES]
        if sorted(int(row["position"])for row in group)!=list(range(1,len(group)+1)):
            raise ValueError("missing position")
        for k in ("run","check"):
            outputs={r["sha256"] for r in group if r["mode"].endswith(k)}
            if len(outputs)!=1:
                raise ValueError("different answers between modes")
    result=[]
    for name in CANDIDATES:
        reference="prior-"+name.split("-")[-1]
        def series(method):
            return [int(data[i,method]["elapsed_ns"]) for i in range(1,N+1)]
        times=series(name)
        if min(times)<=0:
            raise ValueError("invalid wall time")
        ratios=[old/new for old,new in zip(series(reference),times)]
        result.append([name,N,statistics.median(times)/1e6,sorted(times)[1]/1e6,sorted(times)[-2]/1e6,
                       max(times)/1e6,statistics.median(ratios),sorted(ratios)[1],sorted(ratios)[-2]])
    return result


def measure(prior,dest):
    prior=prior.resolve()
    dest.mkdir()
    programs={"prior":prior/"fpp","current":ROOT/"fpp"}
    setup={"program":INPUT,"count":N,"seed":87121,
           "drivers":{k:sha((p.parent/"compiler/fxx/fpp").read_bytes())for k,p in programs.items()},
           "source":sha(Path(__file__).read_bytes())}
    (dest/"setup.json").write_text(json.dumps(setup,indent=2)+"\n")
    rng=random.Random(setup["seed"])
    with tempfile.TemporaryDirectory(prefix="Fpp cli ")as directory:
        d=Path(directory)
        src=d/"tiny.fplus"
        src.write_text(INPUT)
        def sample(name,stats=False):
            version,cmd=name.split("-")
            prefix="current" if version=="syntax" else version
            args=[programs[prefix],cmd,src,"--cpu"]
            if cmd=="run" or version=="syntax":
                args.append("--cache")
            if stats:
                args.append("--stats")
            config={**os.environ,"FPLUS_BUILD_DIR":str(d/prefix),"LC_ALL":"C"}
            start=time.perf_counter_ns()
            proc=sp.run(args,env=config,cwd=d,capture_output=True,timeout=240,check=True)
            elapsed=time.perf_counter_ns()-start
            if cmd=="check" and proc.stdout!=b"OK\n":
                raise ValueError(proc.stdout)
            if cmd=="run" and float(proc.stdout)!=7:
                raise ValueError(proc.stdout)
            if stats:
                if cmd=="run" and b"cache hit" not in proc.stderr:
                    raise ValueError(proc.stderr)
                if version=="syntax" and b"syntax hit" not in proc.stderr:
                    raise ValueError(proc.stderr)
            return elapsed,sha(proc.stdout)
        for name in CANDIDATES:
            sample(name)
            sample(name,stats=True)
        with (dest/"trials.csv").open("x",newline="")as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["trial","position","mode","elapsed_ns","sha256"])
            for i in range(1,N+1):
                for j,name in enumerate(rng.sample(CANDIDATES,len(CANDIDATES)),1):
                    writer.writerow([i,j,name,*sample(name)])
                f.flush()
    with (dest/"summary.csv").open("x",newline="")as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["mode","count","median_ms","order2_ms","order29_ms","max_ms",
                         "paired_speed","speed_order2","speed_order29"])
        writer.writerows(summarize(dest))
    print((dest/"summary.csv").read_text())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior",type=Path,help="unmodified preview 11 source directory")
    parser.add_argument("output",type=Path,help="new directory")
    opt=parser.parse_args()
    measure(opt.prior,opt.output)
