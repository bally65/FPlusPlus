"""Ten independent processes with complete controller updates for both variants."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import subprocess as sp
import time

from energy_report import main as report


def sample(build,data,output,gpu_rows,period,count):
    output.mkdir(parents=True,exist_ok=False)
    binary=(build/"power").resolve()
    packets=[]
    split=None
    with (output/"processes.csv").open("x",newline="")as stream:
        w=csv.writer(stream,lineterminator="\n")
        w.writerow(["trial","first","start_utc","wall_ns","controller_sha256"])
        for number in range(1,count+1):
            first="metal"if number%2 else"mixed"
            start=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
            now=time.perf_counter_ns()
            print("BEGIN",number,first,start,flush=True)
            command=[binary,(build/"ml2048").resolve(),data.resolve(),"1",str(period),str(gpu_rows),str(number-1)]
            proc=sp.run(command,env={**os.environ,"GFORTRAN_UNBUFFERED_ALL":"1"},
                        text=True,capture_output=True,timeout=360)
            elapsed=time.perf_counter_ns()-now
            raw=output/f"trial-{number:02}.log"
            raw.write_text(proc.stdout)
            if proc.returncode:
                raise RuntimeError((number,proc.returncode,proc.stderr[-500:]))
            lines=[s for s in proc.stdout.splitlines()if s.strip()]
            if len(lines)!=4 or lines[-1].split()!=["verified","1"]:
                raise ValueError("incomplete two-window trial")
            if not lines[0].startswith("split ") or list(map(int,lines[0].split()[1:]))!=[7952-gpu_rows,gpu_rows,2048]:
                raise ValueError("different device allocation")
            if split is None:split=lines[0]
            for slot,line in enumerate(lines[1:3],1):
                fields=line.split()
                if fields[:4]!=["window",str(number),str(slot),str((number+slot)%2)]:
                    raise ValueError((number,slot,"pair mismatch"))
                if int(fields[5])<0 or int(fields[5])>int(fields[4]):raise ValueError("invalid overrun count")
                packets.append(line)
            w.writerow([number,first,start,elapsed,hashlib.sha256(raw.read_bytes()).hexdigest()])
            stream.flush()
            print("PASS pair",number,flush=True)
    combined=output/"controller.log"
    combined.write_text("\n".join([split,*packets,"verified "+str(count)])+"\n")
    report(combined,output)
    stats=json.loads((output/"energy.json").read_text())
    with (output/"energy-pairs.csv").open()as f:
        pairs=list(csv.DictReader(f))
    failures=sum(float(row["system_ratio"])>1.1 for row in pairs)
    stats.update(independent_processes=count,period_ns=period,over_110pct=failures,
                 interval_within_limit=stats["hi"]<=1.10,
                 all_pairs_within_limit=failures==0,
                 executable_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    (output/"energy.json").write_text(json.dumps(stats,indent=2)+"\n")
    print("exceeded 110 percent",failures,"of",count,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("build","data","output"):parser.add_argument(name,type=Path)
    parser.add_argument("--gpu-rows",type=int,default=7952)
    parser.add_argument("--period",type=int,default=10_000_000)
    parser.add_argument("--count",type=int,default=10)
    args=parser.parse_args()
    if not 1<=args.count<=50:parser.error("expected 1 to 50 runs")
    sample(**vars(args))
