"""Test each placement with the same 10,000 held-out images and checkpoint."""
from pathlib import Path
import argparse
import os
import tempfile
import csv
import hashlib
import json
import random
import statistics
import subprocess as sp
import time
import sys

HERE=Path(__file__).resolve().parent
# width of fixed Core ML model, GPU rows, Core ML rows, serial, threshold / 1000
PLANS={
    "cpu":(1024,0,0,0,-1),
    "metal":(1024,10000,0,0,-1),
    "core512":(512,0,10000,0,-1),
    "core1024":(1024,0,10000,0,-1),
    "core2048":(2048,0,10000,0,-1),
    "metal-guard":(1024,10000,0,0,50),
    "cpu-metal":(1024,7168,0,0,50),
    "cpu-metal-core512":(512,7680,512,0,50),
    "cpu-metal-core1024":(1024,6144,1024,0,50),
    "sequential":(1024,6144,1024,1,50),
    "auto512":(512,-1,0,0,50),
    "auto1024":(1024,-1,0,0,50),
    "cached1024":(1024,-1,0,0,50),
}
SINGLE=list(PLANS)[:5]
SUSTAINED={key:PLANS[key] for key in SINGLE}
SUSTAINED.update({
    "dual-6656":(512,6656,0,0,50),
    "dual-7168":(512,7168,0,0,50),
    "fixed-512":(512,6656,512,0,50),
    "fixed-512-raw":(512,6656,512,0,-1),
    "auto512":(512,-1,0,0,50),
    "cached512":(512,-1,0,0,50),
})


def run(built,data,method,rounds,tr,reference,truth):
    width,gpu,core,serial,guard=PLANS[method]
    model=built/f"ml{width}"
    binary=built/"classify"
    args=[binary,model,data,str(gpu),str(core),str(rounds),"1",str(guard),"0",str(serial)]
    env={k:v for k,v in os.environ.items() if k!="FPP_CACHE_DIR"}
    unmeasured_prime=0
    with tempfile.TemporaryDirectory() as d:
        if method.startswith("cached"):
            env["FPP_CACHE_DIR"]=d
            before=time.perf_counter_ns()
            sp.run([binary,model,data,"-1","0","1","0",str(guard)],check=True,
                   text=True,capture_output=True,env=env,timeout=130)
            unmeasured_prime=time.perf_counter_ns()-before
        start=time.perf_counter_ns()
        result=sp.run(args,text=True,capture_output=True,timeout=130,env=env)
        wall=time.perf_counter_ns()-start
    if result.returncode:
        raise RuntimeError((method,tr,result.returncode,result.stderr[:500]))
    fields={}
    probes=[]
    for line in result.stdout.splitlines():
        tag,*values=line.split()
        if tag=="probe":
            probes.append(list(map(int,values)))
        else:
            fields[tag]=values
    predicted=fields["classes"][0]
    assert len(predicted)==len(reference)==10000 and predicted.isascii() and predicted.isdigit()
    count=sum(x!=y for x,y in zip(predicted,reference))
    got=sum((int(x)==y)for x,y in zip(predicted,truth))
    block,g,a,trials,elapsed,cpu_nj,thermal_start,thermal_end=map(int,fields["measured"])
    assert trials==rounds and block==width and elapsed>0
    selection=int(fields.get("selection",[0])[0])
    if gpu==-1:
        assert selection>0 and (probes or "cached" in fields)
        assert any(r[0]==g and r[1]==a and r[4]==0 for r in probes) or "cached" in fields
    elif gpu!=g or core!=a:
        raise ValueError("wrong placement")
    return dict(trial=tr,method=method,runs=rounds,gpu=g,core=a,cpu=10000-g-a,
                ns=elapsed,cpu_nj=cpu_nj,wall_ns=wall,selection_ns=selection,validation=probes,
                cache_hit="cached" in fields,prime_wall_ns=unmeasured_prime,
                reset="thermal-fallback" in fields,before=thermal_start,after=thermal_end,
                rechecked=int(fields["rechecked"][0]),correct=got,differences=count,
                prediction_sha256=hashlib.sha256(predicted.encode()).hexdigest())


def summarize(dest):
    rows=[json.loads(x)for x in (dest/"measurements.jsonl").read_text().splitlines()]
    config=json.loads((dest/"configuration.json").read_text())
    by={(x["trial"],x["method"]):x for x in rows}
    trials=range(1,config["trials"]+1)
    assert len(rows)==len(by)==len(trials)*len(config["plans"])
    rng=random.Random(36753)
    ratios=[]
    table=[]
    for name in config["plans"]:
        part=[by[t,name]for t in trials]
        speeds=[]
        with_setup=[]
        for r in part:
            t=r["trial"]
            baseline=min((by[t,m] for m in SINGLE if by[t,m]["differences"]==0),key=lambda a:a["ns"])
            speed=baseline["ns"]/r["ns"]
            speeds.append(speed)
            with_setup.append(baseline["ns"]/(r["ns"]+r["selection_ns"]))
            ratios.append(dict(method=name,trial=t,fastest=baseline["method"],relative=round(speed,6),
                with_selection=round(with_setup[-1],6),serial_ratio=round(by[t,"sequential"]["ns"]/r["ns"],6) if (t,"sequential") in by else ""))
        median=statistics.median
        bootstrap=sorted(median(rng.choices(speeds,k=len(trials))) for _ in range(4000))
        wrong=sum(r["differences"] for r in part)
        table.append(dict(method=name,trials=len(trials),differences=wrong,
            cache_hits=sum(r["cache_hit"] for r in part),
            frames_reassigned=sum(r["reset"] for r in part),
            three_devices=sum(min(r["gpu"],r["core"],r["cpu"])>0 for r in part),
            batch_us=round(median(r["ns"]/r["runs"]/1000 for r in part),3),
            cold_ms=round(median(r["wall_ns"]/1e6 for r in part),3),
            selection_ms=round(median(r["selection_ns"]/1e6 for r in part),3),
            ratio=round(median(speeds),6),lower=round(bootstrap[99],6),upper=round(bootstrap[3899],6),
            worst=round(min(speeds),6),with_selection=round(median(with_setup),6),
            passes=int(not wrong and not any(r["reset"]for r in part) and len(part)>=10
                       and median(speeds)>=1.1 and name not in SINGLE and name!="sequential")))
    for name,records in [("ratios.csv",ratios),("summary.csv",table)]:
        with (dest/name).open("w",newline="")as f:
            writer=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    print((dest/"summary.csv").read_text(),end="")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--built",type=Path,default=HERE/"build")
    parser.add_argument("--data",type=Path)
    parser.add_argument("--checkpoint",type=Path)
    parser.add_argument("--trials",type=int,default=10)
    parser.add_argument("--repeats",type=int,default=240)
    parser.add_argument("--seed",type=int,default=162719)
    parser.add_argument("--summary-only",action="store_true")
    parser.add_argument("--sustained",action="store_true")
    parser.add_argument("--wide",action="store_true")
    parser.add_argument("--offload",action="store_true")
    args=parser.parse_args()
    if args.sustained:
        PLANS.clear()
        PLANS.update(SUSTAINED)
    if args.wide:
        PLANS.update({"wide-fixed512":(512,7168,512,0,50),"wide-fixed1024":(1024,6656,1024,0,50),
            "wide-fixed2048":(2048,6144,2048,0,50),"wide-dual":(2048,7680,0,0,50),
            "wide-auto2048":(2048,-1,0,0,50),"cached2048":(2048,-1,0,0,50)})
    if args.offload:
        if not args.wide:
            parser.error("use --offload with --wide")
        PLANS.clear()
        PLANS.update({key:SUSTAINED[key] for key in SINGLE})
        PLANS.update({"offload":(2048,7952,2048,0,50),"three":(2048,6144,2048,0,50)})
    if args.summary_only:
        return summarize(args.out)
    if not args.checkpoint or not args.data:
        parser.error("supply --data and --checkpoint")
    reference=Path(str(args.checkpoint)+".classes").read_text()
    truth=(args.data/"labels").read_bytes()[-10000:]
    sha=hashlib.sha256(args.checkpoint.read_bytes()).hexdigest()
    config=dict(checkpoint_sha256=sha,plans=PLANS,trials=args.trials,repeats=args.repeats,seed=args.seed)
    for width in (512,1024,2048):
        src=args.built/f"ml{width}"
        meta=json.loads((src/"layout.json").read_text())
        if sha!=meta["checkpoint_sha256"] or meta["blob_sha256"]!=hashlib.sha256((src/"vision.bin").read_bytes()).hexdigest():
            raise ValueError("checkpoint mismatch")
        if args.wide != (meta.get("h1",128)==512):
            raise ValueError("check --wide against the exported model")
        config[str(width)]=meta
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"configuration.json").write_text(json.dumps(config,indent=2)+"\n")
    rng=random.Random(args.seed)
    with (args.out/"measurements.jsonl").open("x")as log:
        for t in range(1,args.trials+1):
            for name in rng.sample(list(PLANS),len(PLANS)):
                r=run(args.built,args.data,name,args.repeats,t,reference,truth)
                print(json.dumps(r,separators=(",",":")),file=log,flush=True)
                print(t,name,r["gpu"],r["core"],r["differences"],round(r["ns"]/r["runs"]/1e3,2),flush=True)
    summarize(args.out)


if __name__=="__main__":
    main()
