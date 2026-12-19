"""Reject mixed probes, invalid modes and raw signed carrier conversions."""
from pathlib import Path
import json
import subprocess as sp
import sys
import tempfile

FPP=Path(__file__).resolve().parents[3]/"fpp"
invalid=[
    "fp_bits(3)", "fp_bits(i32(1))", "fp_from_bits(i64(2))",
    "fp_from_bits(u8(1))", "fp_bits(f64([1,2]))",
    "fp_probe(4,f64(1),f32(2),f64(3))",
    "fma(f64(0),f64(0))", "fma(f64(1),f64(2),f32(0))",
    "fp_probe(4,f32(0),f32(0))",
]

with tempfile.TemporaryDirectory(prefix="probe-controls-") as d:
    p=Path(d)/"invalid.fplus"
    for x in invalid:
        p.write_text(f"print({x})\n")
        run=sp.run([FPP,"check",p,"--std=m1","--diagnostics=json"],text=True,capture_output=True,timeout=90)
        if run.returncode!=1 or json.loads(run.stderr)[0]["code"]!="FPP1701":
            raise ValueError((x,run.stderr))
    p.write_text("""a=f64(1)
op=i32(int_arg(1))
mode=i32(int_arg(2))
result=fp_probe(op,a,a,a,mode)
print(result.flags)
""")
    for backend in sys.argv[1:] or ["cpu"]:
        app=p.with_suffix("")
        sp.run([FPP,"build",p,"--std=m1","--"+backend,"-o",app],check=True,timeout=240)
        for op,mode,reason in [(0,0,"operation"),(8,0,"operation"),(1,-1,"rounding mode"),(1,4,"rounding mode")]:
            run=sp.run([app,str(op),str(mode)],capture_output=True,text=True,timeout=20)
            if run.returncode!=1 or run.stderr.splitlines()!=[
                "F++ unknown IEEE "+reason+" at line 4","  in main at invalid.fplus:4"]:
                raise ValueError((op,mode,run.stderr))
        print("PASS",backend,len(invalid),"invalid declarations and four rejected IEEE settings")
