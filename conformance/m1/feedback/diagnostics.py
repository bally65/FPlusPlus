"""Validate source byte offsets, visual carets and clean runtime stacks."""
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile

FPP=Path(__file__).resolve().parents[3]/"fpp"

help_text=sp.check_output([FPP,"--help"],text=True,timeout=60).splitlines()
for option in ("--features","--std=1.4|--std=m1","--stable-output"):
    if sum(line.lstrip().startswith(option+" ") for line in help_text)!=1:
        raise ValueError(("missing or duplicated help entry",option))

with tempfile.TemporaryDirectory(prefix="fpp-diag-") as d:
    path=Path(d)/"fault.fplus"
    for profile in ("--std=1.4","--std=m1"):
        for init in ("zeros(2)","f64(ones(2))"):
            path.write_text(f"x={init}\nx[0]=7\n")
            p=sp.run([FPP,"check",path,profile,"--diagnostics=json"],capture_output=True,text=True,timeout=60)
            if p.returncode!=1:
                raise RuntimeError(p)
            item,=json.loads(p.stderr)
            if (item["code"],item["line"],item["byte_column"])!=("FPP1000",2,2) or "dynamic(...)" not in item["message"]:
                raise ValueError(item)
            path.write_text(f"x=dynamic({init})\nx[0]=7\nassert x[0]==7\n")
            sp.run([FPP,"run",path,profile,"--cpu"],check=True,timeout=120)
    print("PASS separate CLI profile options and checked fixed-array write hints")
    for label,width in [("ASCII",5),("氫",2),("氫🙂",4),("e\u0301",1)]:
        prefix='print("'+label+'", a '
        path.write_text('a=zeros(3,2)\nb=zeros(4,3)\n'+prefix+'@ b)\n')
        for structured in (False,True):
            args=["--diagnostics=json"] if structured else []
            p=sp.run([FPP,"check",path,*args],capture_output=True,text=True,timeout=60)
            if p.returncode!=1:
                raise RuntimeError(p)
            if structured:
                item,=json.loads(p.stderr)
                if item["line"]!=3 or item["byte_column"]!=len(prefix.encode())+1:
                    raise ValueError(item)
            else:
                if p.stderr.splitlines()[-1]!=" "*(len(prefix)-len(label)+width)+"^":
                    raise ValueError(p.stderr)
    for backend in sys.argv[1:] or ["cpu"]:
        for source,args,reason,line in [
            ("x=arange(3)\nprint(x[arg(1)])",["3"],"index out of bounds",2),
            ("for j in range(arg(1)):\n    print(j)",["1.5"],"range requires exact integers",1),
            ("for j: i64 in range(0,3,int_arg(1)):\n    print(j)",["0"],"zero step in range",1),
            ("x=arg(1)\nassert x>0",["-1"],"assertion failed",2)]:
            path.write_text(source+"\n")
            exe=path.with_suffix("")
            sp.run([FPP,"build",path,"--"+backend,"-o",exe],check=True,timeout=120)
            p=sp.run([exe,*args],text=True,capture_output=True,timeout=10)
            expect=[f"F++ {reason} at line {line}",f"  in main at fault.fplus:{line}"]
            if p.returncode!=1 or p.stderr.splitlines()!=expect:
                raise ValueError((backend,expect,p))
        print("PASS",backend,"four exact checked failures and four display/byte locations")
