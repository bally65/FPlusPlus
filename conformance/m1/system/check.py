"""Compare observed task results to exhaustive sequentially consistent order sets."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[2]/"fpp"


def allowed(d):
    app=d/"model"
    sp.run([os.environ.get("FC","gfortran"),"-std=f2018","-fcheck=all","-ftrapv",
            HERE/"orders.f90","-o",app],check=True,timeout=120)
    lines=sp.check_output([app],text=True,timeout=5).splitlines()
    model={}
    for line in lines:
        name,total,mask,*hist=line.split()
        model[name]={"schedules":int(total),"mask":int(mask),"counts":list(map(int,hist))}
    if set(model)!={"SB","MP","IRIW"} or sum(t["schedules"]for t in model.values())!=192:
        raise ValueError("incomplete model")
    return model


def observe(exe,count,model):
    raw=sp.run([exe,str(count)],text=True,capture_output=True,timeout=240)
    if raw.returncode!=0 or raw.stderr:
        raise ValueError((raw.returncode,raw.stderr[-500:]))
    hist=list(map(int,raw.stdout.split()))
    if len(hist)!=24:
        raise ValueError(hist)
    groups={"SB":hist[:4],"MP":hist[4:8],"IRIW":hist[8:]}
    for name,values in groups.items():
        if sum(values)!=count or min(values)<0:
            raise ValueError("lost trial")
        if any(n and not ((1<<i)&model[name]["mask"]) for i,n in enumerate(values)):
            raise ValueError((name,values))
    return groups


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes",nargs="+",default=["cpu"])
    p.add_argument("--rounds",type=int,default=2000)
    p.add_argument("--json",type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-order-") as temp:
        d=Path(temp)
        data={"os":platform.system(),"arch":platform.machine(),"rounds":args.rounds,
              "oracle":allowed(d),"histograms":{}}
        for mode in args.modes:
            exe=d/mode
            sp.run([FPP,"build",HERE/"litmus.fplus","--std=m1","--system","--"+mode,"-o",exe],
                   check=True,timeout=240)
            data["histograms"][mode]=observe(exe,args.rounds,data["oracle"])
        if args.json:
            args.json.write_text(json.dumps(data,indent=2)+"\n")
        print("M1_ORDER",json.dumps(data,separators=(",",":")),flush=True)
