"""Exercise i32 checkpoints across native and direct REPL evaluations."""
import os
from pathlib import Path
import subprocess as sp
import tempfile

FPP=Path(__file__).resolve().parents[3]/"fpp"
program="""\
a=list[i32]()
a.append(i32(-2147483648))
a.append(i32(2147483647))
a[-1]
:engine native
a[0]
a.remove(0)
a[0]
:engine direct
a[0]
d=dict[str,i32]()
d["負"]=i32(-2147483648)
d["正"]=i32(2147483647)
d["負"]
:engine native
d["正"]
d.remove("負")
len(d)
:engine direct
d["正"]
a[0]
:quit
"""
with tempfile.TemporaryDirectory(prefix="repl-integers-") as d:
    result=sp.run([FPP,"repl"],input=program,cwd=d,text=True,capture_output=True,
                  env={**os.environ,"FPP_REPL_ENGINE":"direct"},timeout=120)
    lines=[line.strip() for line in result.stdout.splitlines()]
    low,high="-2147483648","2147483647"
    expected=[high,low,high,high,low,high,"1",high,high]
    if result.returncode or result.stderr or lines!=expected:
        raise ValueError((result.stderr[-600:],lines))
    print("PASS packed i32 list and dictionary checkpoints across four REPL engine transitions")
