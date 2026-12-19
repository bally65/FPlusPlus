#!/usr/bin/env python3
"""Compare identical interactive programs in interpreted and native execution."""
import os,subprocess as sp,tempfile,hashlib,sys
from pathlib import Path
root=Path(__file__).resolve().parents[4]
code="""\
a=i64(-43)
b=u64(18446744073709551615)
a+1
a//3
a%3
shl(a,2)
shr(b,47)
bit_not(u32(1))
u8(250)+u8(4)
popcount(a)
1842
i8(-7)
i16(-303)
u64(str(b))
b//3
f64(1)/f64(10)
1.5 * f64(0.5)
f32(0.1)
print("numbers",a,b)
s="台灣🙂"
s
s[1]
s[::-1]
s+str(a)
byte_len(s)
hex(bytes(s))
l=list[u64]()
l.append(b)
l.append(u64(90))
l[-1]
l.remove(0)
l[0]
:undo
l[0]
counts=dict[str,i64]()
counts[s]=a
counts[s]
counts[s]=a-100
counts[s]
lookup=set[str]()
lookup.add(s)
has(lookup,s)
key_at(lookup,0)
:undo
len(lookup)
:vars
:type b
g=arange(7)
a-2
g[2]
a+4
:reset
def make(x: i64) -> Result[i64]:
    if x<0:
        return err("negative")
    return ok(x+1)

v = make(-1)
v.error
v.value
:type v
v = make(7)
v.value
:undo
v.error
:reset
import json as j
doc=j.json_parse('{"x":[1,2,3]}')
j.json_encode(doc).text
:reset
def inc(x: i64) -> i64:
    return x+1

fn1=inc
fn1(5)
:type fn1
:quit
"""
def once(d,engine):
    r=sp.run([root/'fpp','repl'],input=code.encode(),cwd=d,env={**os.environ,"FPP_REPL_ENGINE":engine},
             capture_output=True,timeout=240)
    log=r.stderr.decode()
    assert r.returncode==0 and log.count('value of failed Result')==1,(r,log)
    # Both engines must report the user frame exactly once without
    # leaking the compiler's STOP line, addresses or native backtrace.
    expected=['F++ value of failed Result at line 6','  in main at interactive.fplus:6']
    assert log.splitlines()==expected,(engine,log)
    assert b'18446744073709551615'in r.stdout and '台灣🙂'.encode() in r.stdout
    return r.stdout

with tempfile.TemporaryDirectory()as d:
    cpu=once(d,'native')
    fast=once(d,'auto')
    if cpu!=fast:
        import difflib
        print("".join(difflib.unified_diff(cpu.decode().splitlines(True),fast.decode().splitlines(True))))
        sys.exit(1)
    print("PASS",len(cpu.splitlines()),"interactive output lines matched to the byte",hashlib.sha256(cpu).hexdigest())
