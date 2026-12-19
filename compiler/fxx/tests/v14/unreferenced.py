"""Unused template diagnosis, dead blocks, side-effect isolation and first use."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import json
import subprocess as sp
FPP=Path(__file__).resolve().parents[2]/"fpp"

def check(path,passed,code=None,needle=None,at=None,extra=()):
    proc=sp.run([FPP,"check",path,"--diagnostics=json",*extra],capture_output=True,text=True,timeout=30)
    if passed:
        assert proc.returncode==0 and json.loads(proc.stdout)==[] and not proc.stderr,proc
    else:
        assert proc.returncode==1 and not proc.stdout,proc
        result=json.loads(proc.stderr)
        assert len(result)==1 and result[0]["severity"]=="error",result
        issue=result[0]
        if code:assert issue["code"]==code,issue
        if needle:assert needle in issue["message"],issue
        if at:assert issue["line"]==at,issue
        assert issue["byte_column"]>0
        return issue

with TemporaryDirectory(prefix="fplus inline 測試 ")as folder:
    base=Path(folder)
    p=base/"program check.fplus"
    hidden=base/"hidden.fplus"
    should_not_exist=base/"side-effects"
    bad=[
        ("def f(z):\n    return z+lost\nprint(1)", "FPP1101","lost",2),
        ("def f(z):\n    return lerpp(z,1)\nprint(1)","FPP1102","lerpp",2),
        ("def f(z):\n    x=z+1\nprint(1)",None,"missing return",2),
        ("def f(z):\n    return (z+1\nprint(1)",None,"expected )",2),
        ("def good(x):\n    return x\n\ndef f(y):\n    return good(y,y)",None,"wrong argument count",5),
        ("def f(z):\n    return z\n    q=misspelled\nprint(1)","FPP1101","misspelled",3),
        ("def f(z: i32) -> i32:\n    return z\n    p=unseen", "FPP1101","unseen",3),
        ("for k in range(0):\n    print(unknown)\nprint(1)","FPP1101","unknown",2),
        ("def f(z):\n    break\n    return z",None,"outside",2),
        ("def f(z):\n    return 'zero'+i32(1)",None,None,2),
        ("def f(z):\n    return z\n\ndef dead(v):\n    return v+oops\nprint(f(1))","FPP1101","oops",5),
        ("def f(z):\n    if z:\n        return z\n    else:\n        return z\n    q=hidden_name", "FPP1101","hidden_name",6),
    ]
    for prog,code,message,row in bad:
        p.write_text(prog+"\n")
        check(p,False,code,message,row)
    hidden.write_text("def helper(x):\n    return x + typo\n\ndef public(x):\n    return x+1\n")
    p.write_text("from hidden import public\nprint(public(1))\n")
    issue=check(p,False,"FPP1101","typo",2)
    assert Path(issue["file"]).name==hidden.name
    check(p,True,extra=("--used-only",))
    print("PASS 13 unreachable or unused errors, JSON file positions and legacy check")
    p.write_text("""struct Value:
    cost: f32
def scalar(x):
    return sqrt(x*x+1)
def total(v):
    return sum(v)
def projection(x,w):
    return x@w
def replace(x):
    return x+"!"
def int_index(values,idx):
    return values[idx]
def numbers(items):
    items.append(i64(3))
    return len(items)
def first(obj):
    return obj.cost
def const():
    return 7
def echo(value):
    print("no output",value)
    write_text("DESTINATION","hidden")
    return value
def glb(x):
    return x+some_value
def unrelated(x: i32) -> i32:
    return x
some_value=4
print(unrelated(0))
""".replace("DESTINATION",str(should_not_exist)))
    check(p,True)
    assert not should_not_exist.exists()
    p.write_text("def tail(v):\n    return v[0,1,2,3,4]\n\ndef witness() -> f32:\n    return tail(ones(2,2,3,4,5))\n")
    check(p,True)
    p.write_text("def useful(x):\n    return x+1\nprint(useful('x'))\n")
    check(p,False)
    p.write_text("\n".join(f"def old_{i}(x):\n    return x+{i}" for i in range(600))+"\n")
    check(p,True)
    print("PASS 10 representative declarations, explicit rank-5 call, real use rechecked, 600 templates")
