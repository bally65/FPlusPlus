"""Summarize alternating complete controller windows, including every miss."""
from pathlib import Path
import argparse
import csv
import json
from statistics import median
import random


def write(path,records):
    with path.open("w",newline="")as out:
        w=csv.DictWriter(out,fieldnames=list(records[0]),lineterminator="\n")
        w.writeheader()
        for row in records:
            w.writerow({k:round(x,9) if isinstance(x,float) else x for k,x in row.items()})


def main(log,destination):
    rows=[]
    count=0
    allocation=[1808,6144,2048]
    for line in log.read_text().splitlines():
        if line.startswith("split "):
            allocation=list(map(int,line.split()[1:]))
            if len(allocation)!=3 or sum(allocation)!=10000:
                raise ValueError("unexpected allocation")
        elif line.startswith("verified"):
            count=int(line.split()[1])
        elif line.startswith("window "):
            trial,slot,mode,batches,late,ns,cpu,ticks,load,iticks,inp,start,end,checksum=map(int,line.split()[1:])
            if (trial,slot)!=(1+len(rows)//2,1+len(rows)%2) or mode!=(trial+slot)%2:
                raise ValueError("unexpected pairing or order")
            if min(ns,load,inp,ticks,iticks,cpu,batches)<=0 or min(late,start,end)<0:
                raise ValueError("invalid power window")
            seconds=ns/1e9
            n=batches*10000
            estimated=(load/ticks)*seconds/1000
            came_in=(inp/iticks)*seconds/1000
            rows.append(dict(trial=trial,slot=slot,variant="mixed" if mode else "metal",
                     sweeps=batches,late=late,ns=ns,cpu_nj=cpu,load_ticks=ticks,
                     load_delta=load,input_ticks=iticks,input_delta=inp,
                     thermal_start=start,thermal_end=end,label_sum=checksum,images_s=n/seconds,
                     average_w=load/ticks/1000,estimated_j=estimated,
                     system_uj_image=1e6*estimated/n,input_uj_image=1e6*came_in/n,cpu_uj_image=cpu/n/1000))
    if count<1 or len(rows)!=2*count or len({r["label_sum"]for r in rows})!=1:
        raise ValueError("incomplete record or classification mismatch")
    pairs=[]
    for idx in range(count):
        a,b=sorted(rows[2*idx:2*idx+2],key=lambda r:r["variant"]=="mixed")
        assert a["variant"]=="metal" and b["variant"]=="mixed"
        pairs.append(dict(trial=idx+1,system_ratio=b["system_uj_image"]/a["system_uj_image"],
                     input_ratio=b["input_uj_image"]/a["input_uj_image"],
                     rate_ratio=b["images_s"]/a["images_s"],estimated_j_delta=b["estimated_j"]-a["estimated_j"]))
    values=[r["system_ratio"] for r in pairs]
    rng=random.Random(17623)
    samples=sorted(median(rng.choices(values,k=count))for _ in range(4000))
    rates=max(abs(r["rate_ratio"]-1)for r in pairs)
    # The keys refer to the Mac's aggregate telemetry. Do not interpret
    # them as directly measured energy per process, GPU, ANE or wall socket.
    summary=dict(split=allocation,pairs=count,windows=len(rows),system_mixed_vs_metal=median(values),lo=samples[99],hi=samples[3899],
                 worst_pair=max(values),best_pair=min(values),max_throughput_gap=rates,
                 max_temperature_state=max(max(r["thermal_start"],r["thermal_end"]) for r in rows),
                 min_samples=min(r["load_ticks"]for r in rows),max_samples=max(r["load_ticks"] for r in rows),
                 within_10pct=median(values)<=1.1 and rates<=.01 and count>=10)
    for name in ["metal","mixed"]:
        subset=[r for r in rows if r["variant"]==name]
        summary[name]=dict(median_w=median(r["average_w"] for r in subset),
                           task_uj=median(r["system_uj_image"] for r in subset),
                           cpu_uj=median(r["cpu_uj_image"] for r in subset),
                           median_images_s=median(r["images_s"]for r in subset),
                           late=sum(r["late"]for r in subset),sweeps=sum(r["sweeps"]for r in subset))
    destination.mkdir(parents=True,exist_ok=True)
    write(destination/"windows.csv",rows)
    write(destination/"energy-pairs.csv",pairs)
    text=json.dumps(summary,indent=2)+"\n"
    (destination/"energy.json").write_text(text)
    print(text,end="")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("log",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    main(args.log,args.out)
