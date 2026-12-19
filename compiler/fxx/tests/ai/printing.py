"""Printing inside a callable must not split the containing output line."""
from pathlib import Path
import sys
import tempfile
import subprocess as sp

root=Path(__file__).resolve().parents[2]
fpp=root/"fpp"
modes=sys.argv[1:] or ["cpu","debug"]
expected=["enter 3","enter 4","inner 4 5","begin 6 end","old 2","legacy 4",
          "many "+" ".join(map(str,range(1,18)))]
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    for mode in modes:
        out=t/("demo-"+mode)
        sp.run([fpp,"build",Path(__file__).with_name("call_output.fplus"),"--"+mode,"-o",out],check=True)
        for _ in range(10):
            lines=sp.check_output([out],text=True).strip().splitlines()
            assert [" ".join(line.split()) for line in lines]==expected
        print("PASS",mode,"10 nested print runs")
    long=t/"many.fplus"
    long.write_text("print("+",".join(map(str,range(520)))+")\n")
    result=sp.check_output([fpp,"run",long,"--cpu"],text=True)
    assert list(map(int,result.split()))==list(range(520))
    negative=t/"export.fplus"
    negative.write_text("def invalid(n: i32) -> i32:\n    export(n)\n    return n\nprint(invalid(5))\n")
    bad=sp.run([fpp,"check",negative],text=True,capture_output=True)
    assert bad.returncode>0 and "export must be at top level" in bad.stderr
    print("PASS 520 arguments, private export rejected")
