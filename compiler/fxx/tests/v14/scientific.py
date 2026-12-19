"""Run scalar residual and tensor ownership checks across the native backends."""
from pathlib import Path
import os
import sys
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FPP=ROOT/"fpp"
M5="--m5" in sys.argv
MODES=[["--debug"],["--cpu"],["--incremental","--jobs","3"],["--lto"]]+([["--llvm"]] if M5 else [])


def run(prefix,src,opts,inputs,tag,modes):
    for i,mode in enumerate(modes):
        output=prefix/(src.stem+str(i))
        sp.run([FPP,"build",src,*opts,*mode,"-o",output],check=True,timeout=240)
        for args in inputs:
            r=sp.run([output,*map(str,args)],capture_output=True,text=True,timeout=30)
            expect=[tag,*map(str,args)]
            if r.returncode or r.stdout.strip().split()!=expect:
                raise RuntimeError((src.name,mode,args,r.returncode,r.stdout[:220],r.stderr[-500:]))
        print("PASS",src.name,*mode,len(inputs),"cases",flush=True)


with tempfile.TemporaryDirectory(prefix="fpp-science-")as td:
    directory=Path(td)
    run(directory,HERE/"tensor_paths.fplus",[],[(r,c)for r in [1,2,3,7,8,9,15,16,17,24,25,32,65,127]for c in (2,5,17,47)],
        "path-ok",MODES)
    run(directory,HERE/"science.fplus",["--science"],[(i,)for i in [1,2,3,4,5,7,8,9,11,15,16,17,30,31,32,33,63,79,80,81,127,255]],
        "science-ok",MODES)
    if M5:
        run(directory,HERE/"apple-science.fplus",["--science","--accelerate"],[(i,)for i in
            [1,2,3,4,5,7,8,9,10,13,16,17,31,32,33,64,65,101,127,128,251,256,257,511,512,1009,1023,1024,2048]],
            "apple-ok",MODES)
        run(directory,HERE/"peak.fplus",["--accelerate"],[(i,)for i in
            [1,2,3,4,5,7,8,9,10,13,16,17,31,32,33,64,65,101,127,128,251,256,257,511,512,1009,1023,1024,2048,4096]],
            "peak-ok",MODES)
