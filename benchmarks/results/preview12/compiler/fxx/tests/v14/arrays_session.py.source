"""Native/direct parity for shape changes, mixed snapshots and recovery."""
from pathlib import Path
import tempfile,subprocess as sp,os,hashlib,difflib
ROOT=Path(__file__).resolve().parents[4]

commands="""\
a=arange(3,4)
b=a[::-1,1:4:2]
b
a[2,3]
a[i64(1),2]
a[i64(1),1:]
c=a+ones(3,1)
sum(c)
mean(c)
a@ones(4,3)
[1.0,2.0,3.0]@[0.25,0.5,2.0]
x=dynamic(a)
x[0,1]=f32(-1.5)
x[0,1]
x[:,::-1]
x[2,6]
x[0,1]
x[0,0]=f32(99)
:undo
x[0,0]
q=quantize_i4(x,3)
hex(q)
qlinear_i4(ones(2,4),q)
w=dequantize_i4(q,2)
w
h=pack_f16(w)
unpack_f16(h,2)
scale=i64(3)
r=arange(scale,4)
r[1,2]
r @ ones(4,1)
sum(r+2)
len(r)
dim(r,1)
size(r)
f64(r)
r[1:3:1,3::-1]
d=reshape(arange(24),2,2,2,3)
d[1,1,1,2]
d[0,1,:,:]
:reset
struct Pair:
    cost: f64
    title: str

struct Item:
    outer: Pair
    numbers: list[i64]
    tensor: tensor[f32,2]

numbers=list[i64]()
numbers.append(14)
p=Pair(f64(-0.995),"紀錄")
obj=Item(p,numbers,dynamic([[1,2,3],[5,7,11]]))
obj.outer.cost
obj.outer.title
obj.tensor[1,2]
obj.numbers[0]
another=obj
another.outer.title
tmp=another.tensor
tmp[0,0]=f32(5)
another.tensor[0,0]
:undo
tmp[0,0]
z=another.numbers
z.append(100)
len(z)
len(obj.numbers)
:vars
:type another.tensor
:reset
z=ones(2,2)
z
:quit
"""

def run(d,engine):
    child=sp.run([ROOT/"fpp","repl"],cwd=d,env={**os.environ,"FPP_REPL_ENGINE":engine},
                 input=commands.encode(),capture_output=True,timeout=240)
    err=child.stderr.decode()
    unexpected=[l for l in err.splitlines() if "F++ " in l or "STOP" in l or "FPP" in l or "error:" in l]
    assert child.returncode==0 and len(unexpected)==2 and "tensor index out of bounds" in err, (engine,err[-2600:])
    assert b"11.0" in child.stdout and "紀錄".encode() in child.stdout
    return child.stdout

with tempfile.TemporaryDirectory()as name:
    fast=run(name,"direct")
    base=run(name,"native")
    if base!=fast:
        print("".join(difflib.unified_diff(base.decode().splitlines(True),fast.decode().splitlines(True))))
        raise AssertionError("REPL array mismatch")
    print("PASS",len(base.splitlines()),"array/record transcript lines matched",hashlib.sha256(fast).hexdigest())

switch="""\
:engine
:engine direct
:engine
grid=dynamic(arange(5))
grid[1]
:engine native
:engine
grid[1]=f32(42)
grid[1]
:engine direct
:history
grid[1]
:undo
grid[1]
:engine auto
:engine
:quit
"""
with tempfile.TemporaryDirectory()as d:
    state=sp.run([ROOT/"fpp","repl"],cwd=d,text=True,capture_output=True,
                 env={**os.environ,"FPP_REPL_ENGINE":"auto"},timeout=45,input=switch)
    lines=[s.strip() for s in state.stdout.splitlines()]
    assert state.returncode==0 and not state.stderr,state
    assert lines[0:2]==["auto","direct"] and lines[3]=="native" and lines[-1]=="auto",lines
    assert [float(lines[j]) for j in (2,4,7,8)]==[1,42,42,1]
    assert lines[5:7]==["1  grid=dynamic(arange(5))","2  grid[1]=f32(42)"]
    print("PASS direct/native/direct switch, history and undo")
