"""Regressions for indexed scopes, aliases, collision chains and expansion."""
from pathlib import Path
import argparse
import os
import subprocess as sp
import tempfile

ROOT=Path(__file__).resolve().parents[4]
A="zbrjgglmp"
B="zqoghhftd"


def code(text,unit):
    for c in text:
        unit=(unit*131+ord(c))&0x7fffffff
    return unit^(unit>>15)


def generated(root):
    for i in range(12):
        statements=[f"def {name}(x: i64) -> i64:\n    return x+{i*4+k}\n"
                    for k,name in enumerate([A,B])]
        statements.extend(f"def id{k}(x: i64) -> i64:\n    return x+{k+i}\n"for k in range(28))
        (root/f"unit{i}.fplus").write_text("".join(statements))
    check=[]
    lines=[f"import unit0 as {A}",f"import unit1 as {B}"]
    check.append(f"assert {A}.{B}(i64(100))==101 and {B}.{A}(i64(100))==104")
    for i in range(2,12):
        for j in range(28):
            lines.append(f"from unit{i} import id{j} as f{i}_{j}")
            check.append(f"assert f{i}_{j}(i64(100))=={100+i+j}")
    lines += [f"from unit2 import {A} as left",f"from unit3 import {B} as right",
              "assert left(i64(100))==108 and right(i64(100))==113"]
    lines+=check
    return "\n".join(lines+['print("modules")'])+"\n"


def scope_test():
    parts=[f"""def {A}(x: i64) -> i64:
    return x-10
def {B}(x: i64) -> i64:
    return x+10
def choose(n: i64) -> i64:
    if n==0:
        scratch=i64(5)
        return scratch
    elif n<0:
        scratch=n*2
    else:
        scratch=n*3
    return scratch
def wrap(n):
    shadow=n+1
    return shadow*2
assert {A}(i64(9))==-1 and {B}(i64(9))==19
assert choose(i64(-3))==-6 and choose(i64(3))==9 and choose(i64(0))==5
shadow=i64(19)
assert wrap(i64(3))==8
assert shadow==19
{A}_v=i64(17)
{B}_v=i64(43)
"""]
    for i in range(1200):
        parts.append(f"local{i}=i64({i})+{A}_v\n")
    for i in reversed(range(1200)):
        parts.append(f"assert local{i}=={i+17}\n")
    parts.append(f"""for counter in range(int_arg(1,3)):
    temp={A}_v+i64(counter)
    {B}_v={B}_v+temp
assert {A}_v==17 and {B}_v==97
if int_arg(1,3)==3:
    {A}_v=i64(7)
    joined={A}_v+{B}_v
else:
    joined={B}_v
    {A}_v=i64(1)
assert joined==104 and {A}_v==7
print("scopes")
""")
    return "".join(parts)


def run(root,debug):
    assert A!=B and all(code(A,i)==code(B,i)for i in [0,1,2,3,100])
    assert code(A+"_v",0)==code(B+"_v",0)
    entry=root/"main.fplus"
    bad=[f"if int_arg(1,0):\n    {A}=i64(2)\nprint({A})\n",
         "for k in range(int_arg(1,3)):\n    gone=i64(k)\nprint(gone)\n",
         "def secret(x: i64) -> i64:\n    temp=x+1\n    return temp\nprint(temp)\n",
         f"from unit1 import {A}\nfrom unit2 import {A}\nprint({A}(i64(1)))\n",
         f"import unit1 as {A}\nimport unit2 as {A}\nprint(1)\n"]
    for label,source in [("modules",generated(root)),("scopes",scope_test())]:
        entry.write_text(source)
        if debug:
            env={**os.environ,"FPLUS_STDLIB":str(ROOT/"compiler/fxx/stdlib"),
                 "FPLUS_RUNTIME":str(ROOT/"compiler/fxx/src/runtime")}
            p=sp.run([debug,entry,"check",root/"main.f90",root/"device"],env=env,capture_output=True,text=True,timeout=120)
            assert p.returncode==0,(label,p.stderr[-1200:])
        p=sp.run([ROOT/"fpp","run",entry,"--cpu"],capture_output=True,text=True,timeout=240)
        assert p.returncode==0 and p.stdout.strip()==label,(label,p.returncode,p.stdout,p.stderr[-1000:])
        print("PASS",label,"with deliberate name collisions",flush=True)
    for n,source in enumerate(bad):
        entry.write_text(source)
        p=sp.run([ROOT/"fpp","check",entry],capture_output=True,text=True,timeout=60)
        assert p.returncode>0 and ("undefined variable" in p.stderr or "duplicate" in p.stderr),(n,p.stderr)
    print("PASS",len(bad),"scope and alias rejections",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--debug-front",type=Path)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="F++ names ")as tmp:
        run(Path(tmp),args.debug_front)
