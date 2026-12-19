"""Matched-throughput CPU energy estimates, ten randomized paired blocks."""
from pathlib import Path
import argparse
import csv
import random
import sys
import subprocess as sp
from statistics import median
import hashlib

HERE=Path(__file__).resolve().parent
METHODS=["cpu","llvm","fp32","packed"]


def summarize(rows,d):
    rng=random.Random(5301)
    trials=sorted(set(int(r["trial"]) for r in rows))
    table={(int(r["trial"]),r["method"]):r for r in rows}
    for t in trials:
        block=[table[t,method] for method in METHODS]
        if len({(int(r["total"]),int(r["hits"])) for r in block})!=1:
            raise ValueError("quality mismatch")
    with (d/"summary.csv").open("w",newline="") as log:
        writer=csv.writer(log,lineterminator="\n")
        writer.writerow("method,trials,median_microjoules_per_image,median_images_s,energy_ratio,lo,hi,worst_energy_ratio,worst_rate_gap,late_batches".split(","))
        for method in METHODS:
            values=[table[t,method] for t in trials]
            best=[min((table[t,m] for m in METHODS[2:]),key=lambda row: int(row["cpu_nj"])) for t in trials]
            ratios=[int(r["cpu_nj"])/int(b["cpu_nj"]) for r,b in zip(values,best)]
            pct=[abs(int(b["elapsed_ns"])/int(r["elapsed_ns"])-1) for r,b in zip(values,best)]
            boot=sorted(median(rng.choices(ratios,k=len(ratios))) for _ in range(4000))
            writer.writerow([method,len(values),round(median(int(r["cpu_nj"])/int(r["total"])/1e3 for r in values),6),
                round(median(1e9*int(r["total"])/int(r["elapsed_ns"]) for r in values),1),
                *[round(value,6) for value in (median(ratios),boot[99],boot[3899],max(ratios),max(pct))],
                sum(int(r["late"]) for r in values)])
    print((d/"summary.csv").read_text(),end="")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--data",type=Path)
    parser.add_argument("--model",type=Path)
    parser.add_argument("--summary-only",action="store_true")
    parser.add_argument("--sweeps",type=int,default=150)
    parser.add_argument("--period-ns",type=int,default=10000000)
    args=parser.parse_args()
    target=args.output
    if not args.summary_only:
        if args.model is None or args.data is None or args.sweeps<1 or args.period_ns<0:
            parser.error("supply --data and --model, check sweep count and period")
        target.mkdir(parents=True,exist_ok=False)
        digest=hashlib.sha256(args.model.read_bytes()).hexdigest()
        rng=random.Random(15925)
        with (target/"samples.csv").open("x",newline="") as file:
            w=csv.writer(file,lineterminator="\n")
            w.writerow("trial,method,total,hits,elapsed_ns,cpu_nj,late,period_ns,checkpoint_sha256".split(","))
            for trial in range(1,11):
                for method in rng.sample(METHODS,len(METHODS)):
                    argv=[args.data,"0",args.model,str(args.sweeps),str(args.period_ns)]
                    if method in METHODS[:2]:
                        cmd=[HERE/"build"/method,*argv]
                    else:
                        cmd=[sys.executable,HERE/"torch_infer.py",*argv,method]
                    output=sp.check_output(cmd,text=True,timeout=120)
                    tag,total,hits,elapsed,nj,late=output.split()
                    if tag!="energy" or int(total)!=args.sweeps*10000 or int(nj)<=0:
                        raise RuntimeError(output)
                    w.writerow([trial,method,total,hits,elapsed,nj,late,args.period_ns,digest])
                    file.flush()
                    print(trial,method,nj,"nJ",late,"late",flush=True)
    with (target/"samples.csv").open() as file:
        rows=list(csv.DictReader(file))
    assert len(rows)==40 and len(set(r["checkpoint_sha256"] for r in rows))==1
    summarize(rows,target)


if __name__=="__main__":
    main()
