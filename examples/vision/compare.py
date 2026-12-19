"""M5 MNIST comparison. Trial zero is never a reported measurement."""
from pathlib import Path
import argparse
import importlib.metadata
import os
import json
import subprocess as sp
import sys
import hashlib
import time
import re
import platform
import random
import shutil
import tempfile
from prepare import BATCH,EPOCHS,TRAIN,TEST,VAL,REPEATS,SHAPES
from checkpoint import replay

HERE=Path(__file__).resolve().parent
TORCH={
    "pt1": ["--threads","1","--foreach"],
    "pt4": ["--threads","4","--foreach"],
    "pt-packed": ["--threads","1","--packed","--foreach"],
    "pt-fused": ["--threads","1","--fused","--packed"],
    "pt-compile": ["--threads","1","--compiled","--foreach"],
    "pt-mps": ["--threads","4","--device","mps"],
}
FPP=["cpu","llvm"]


def parse(text):
    values={}
    epochs=[]
    for line in text.strip().splitlines():
        key,*items=line.split()
        if key not in ("initial","epoch","train","infer","test"):
            raise ValueError("malformed training output")
        if key=="epoch":
            epochs.append(list(map(float,items)))
        else:
            values[key]=list(map(float,items))
    assert len(epochs)==EPOCHS and values["train"][0]==TRAIN*EPOCHS//BATCH
    assert [e[0] for e in epochs]==list(range(1,1+EPOCHS))
    assert values["infer"][0]==TEST*REPEATS
    assert abs(sum(e[1] for e in epochs)-values["train"][1])<1e-6
    assert all(e[1]>0 and 0<=e[2]<=100 and 0<=e[3]<=VAL for e in epochs)
    assert 0<=values["test"][1]<=TEST and values["infer"][1]>0
    return {**values,"epochs":epochs}


def measure(method,data,trial,bin_dir,d):
    out=d/f"{method}-{trial}.fad"
    if method in FPP:
        cmd=[bin_dir/f"train-{method}",data,str(trial),str(EPOCHS),str(BATCH),out]
    else:
        cmd=[sys.executable,HERE/"torch_reference.py",data,str(trial),*TORCH[method],"--snapshot",out]
    start=time.perf_counter_ns()
    p=sp.run(["/usr/bin/time","-l",*cmd],text=True,capture_output=True,timeout=450,
             env={**os.environ,"LC_ALL":"C","PYTORCH_ENABLE_MPS_FALLBACK":"0"})
    elapsed=time.perf_counter_ns()-start
    if p.returncode:
        raise ValueError((method,p.returncode,p.stdout[-1000:],p.stderr[:1800]))
    result=parse(p.stdout)
    classes=Path(str(out)+".classes").read_bytes()
    assert len(classes)==TEST and all(48<=x<=57 for x in classes)
    labels=(data/"labels").read_bytes()[-TEST:]
    assert sum((x-48)==y for x,y in zip(classes,labels))==result["test"][1]
    result.update(trial=trial,method=method,wall_ns=elapsed,classes_sha256=hashlib.sha256(classes).hexdigest())
    for key,field in (("rss","maximum resident set size"),("footprint","peak memory footprint")):
        result[key]=int(re.search(r"(\d+)\s+"+field,p.stderr)[1])
    if method in FPP:
        result["checkpoint_sha256"]=hashlib.sha256(out.read_bytes()).hexdigest()
    return result,classes


def main():
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--built",type=Path)
    p.add_argument("--methods",nargs="+",choices=FPP+list(TORCH),
                   default=FPP+["pt1","pt4","pt-packed","pt-fused","pt-compile","pt-mps"])
    p.add_argument("--trials",type=int,default=10)
    p.add_argument("--seed",type=int,default=84651)
    p.add_argument("--pilot",action="store_true")
    args=p.parse_args()
    if "cpu" not in args.methods or len(args.methods)!=len(set(args.methods)):
        p.error("include cpu once, no duplicates")
    args.out.mkdir(parents=True,exist_ok=False)
    rng=random.Random(args.seed)
    config=dict(methods=args.methods,seed=args.seed,trials=0 if args.pilot else args.trials,
                python=platform.python_version(),torch=importlib.metadata.version("torch"),
                numpy=importlib.metadata.version("numpy"),torch_flags=TORCH,shapes=SHAPES,
                epochs=EPOCHS,batch=BATCH,train=TRAIN,validation=VAL,test=TEST,repeats=REPEATS)
    (args.out/"config.json").write_text(json.dumps(config,indent=2)+"\n")
    shutil.copyfile(args.data/"digests.json",args.out/"digests.json")
    digests=json.loads((args.data/"digests.json").read_text())
    for name,expected in digests.items():
        if hashlib.sha256((args.data/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("mutated data")
    with tempfile.TemporaryDirectory() as temp,(args.out/"measurements.jsonl").open("x") as log:
        d=Path(temp)
        if not args.built:
            for method in FPP:
                if method in args.methods:
                    sp.run([HERE.parents[1]/"fpp","build",HERE/"train.fplus","--autodiff",
                            "--"+method,"-o",d/f"train-{method}"],check=True)
        trials=[0] if args.pilot else range(1,args.trials+1)
        for trial in trials:
            methods=list(args.methods)
            rng.shuffle(methods)
            rows={}
            classes={}
            for method in methods:
                result,pred=measure(method,args.data,trial,args.built or d,d)
                rows[method]=result
                classes[method]=pred
                print(trial,method,"train",round(result["train"][1],6),"test",result["test"][1],
                      "infer",round(result["infer"][1],6),flush=True)
            for method,row in rows.items():
                if abs(row["initial"][0]-rows["cpu"]["initial"][0])>1e-5:
                    raise ValueError(("unequal initial loss",method,row["initial"][0]))
                row["different_classes_vs_gnu"]=sum(a!=b for a,b in zip(classes[method],classes["cpu"]))
                if method in FPP:
                    row["torch_replay_errors"]=replay(d/f"{method}-{trial}.fad",args.data)
                    row["same_snapshot_as_gnu"]=row["checkpoint_sha256"]==rows["cpu"]["checkpoint_sha256"]
                print(json.dumps(row,separators=(",",":"),allow_nan=False),file=log,flush=True)


if __name__=="__main__":
    main()
