"""Native output tensor ABI, checked shape declarations and late errors."""
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
SRC=ROOT/"examples/interop"


def suite(d):
    obj=d/"adapter.o"
    sp.run([os.environ.get("FC","gfortran"),"-std=f2018","-O2","-J",d,"-c",SRC/"native_tensor.f90","-o",obj],check=True)
    for i,opts in enumerate([["--debug"],["--cpu"],["--incremental","-j","3"],["--lto"]]+([["--llvm"]]if "--m5"in sys.argv else [])):
        binary=d/f"bin{i}"
        sp.run([FPP,"build",SRC/"use_tensor.fplus",*opts,"--link",obj,"-o",binary],check=True,timeout=150)
        for n in (5,8,9,10,16,32,129,300,4096,16383):
            fields=sp.check_output([binary,str(n),"4"],text=True,timeout=10).split()
            assert fields[:3]==["tensors",str(n),"4"] and float(fields[3])==6,fields
        p=sp.run([binary,"13","20"],text=True,capture_output=True,timeout=10)
        assert p.returncode>0 and "native tensor call failed with status 72" in p.stderr,p.stderr
        print("PASS",*opts,"10 FP32/64 cases and status propagation",flush=True)
    for decl,msg in [
        ('(x: tensor[f64,2]) -> tensor[f64,2]',"needs like"),
        ('(x: tensor[f64,2]) -> tensor[f64,2] like y',"unknown result shape"),
        ('(x: tensor[f64,2]) -> tensor[f32,2] like x',"matching rank and precision"),
        ('(x: tensor[f32,1]) -> tensor[f32,2] like x',"matching rank and precision"),
        ('(x: f32) -> tensor[f32,1] like x',"matching rank and precision"),
    ]:
        bad=d/"bad.fplus"
        bad.write_text('unsafe extern def f'+decl+' = "test_bad"\nprint(0)\n')
        p=sp.run([FPP,"check",bad],capture_output=True,text=True)
        assert p.returncode>0 and msg in p.stderr,p.stderr
    print("PASS 5 rejected external signatures")


with tempfile.TemporaryDirectory(prefix="fpp native tensors ") as tmp:
    suite(Path(tmp))
