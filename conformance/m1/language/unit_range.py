"""Zero-origin induction must preserve traps, negative stops and signed limits."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

FPP=Path(__file__).resolve().parents[3]/"fpp"
HIGH=(1<<63)-1
LOW=-(1<<63)
source="""n=int_arg(1)
for i: i64 in range(n):
    print(i,i+1)
    if i==3:
        break
for k: i64 in range(n,n-1,-1):
    print(k+1)
"""

with tempfile.TemporaryDirectory(prefix="range-") as tmp:
    p=Path(tmp)/"bounds.fplus"
    # Use a guard so the general descending loop does not evaluate LOW-1.
    p.write_text(source.replace("for k:", "if n>i64(-9223372036854775808):\n    for k:").replace(
        "    print(k+1)", "        print(k+1)"))
    app=p.with_suffix("")
    for mode in sys.argv[1:] or ("cpu",):
        sp.run([FPP,"build",p,"--"+mode,"-o",app],check=True,timeout=180)
        for n in (LOW,LOW+1,-20,-1,0,1,2,3,4,5,1000000,2**53+1,HIGH-1,HIGH):
            proc=sp.run([app,str(n)],capture_output=True,text=True,timeout=10)
            expect=[x for j in range(max(0,min(n,4))) for x in (j,j+1)]
            if LOW<n<HIGH:
                expect.append(n+1)
            if list(map(int,proc.stdout.split()))!=expect or proc.returncode!=int(n==HIGH):
                raise ValueError((mode,n,proc,expect))
            if n==HIGH and "integer overflow at line 8" not in proc.stderr:
                raise ValueError((mode,proc.stderr))
        print("PASS",mode,"14 unit ranges and a general descending-loop overflow")
