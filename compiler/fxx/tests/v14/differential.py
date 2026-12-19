#!/usr/bin/env python3
"""Deterministic external oracles. Python is confined to test data and comparison."""
from itertools import product
from pathlib import Path
import argparse
import hashlib
import json
import math
import random
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[4]
DRIVER = ROOT / "fpp"
SEED = 20261218

class DecimalText(str):
    pass

def flatten(value, pointer=""):
    children = ()
    if isinstance(value, dict):
        kind, scalar = "object", str(len(value))
        children = value.items()
    elif isinstance(value, list):
        kind, scalar = "array", str(len(value))
        children = enumerate(value)
    elif isinstance(value, DecimalText):
        kind, scalar = "number", str(value)
    elif isinstance(value, str):
        kind, scalar = "string", value
    elif value is None:
        kind, scalar = "null", "null"
    else:
        kind, scalar = "boolean", str(value).lower()
    yield {"pointer":pointer, "kind":kind, "value":scalar}
    for key, item in children:
        escaped = str(key).replace("~","~0").replace("/","~1")
        yield from flatten(item, pointer+"/"+escaped)

def inputs(n):
    rng = random.Random(SEED)
    alphabet = " 😀中台語éÆßΔ[]\"'\\/\t\n\x00\x01~\r\u0301\u2028"
    def text():
        return "".join(rng.choice(alphabet)for _ in range(rng.randrange(14)))
    def node(level):
        kind=rng.randrange(7 if level else 5)
        if kind==0:return None
        if kind==1:return bool(rng.randrange(2))
        if kind==2:return rng.randrange(-10**35,10**35)
        if kind==3:return rng.uniform(-1.0e125,1.0e125)
        if kind==4:return text()
        if kind==5:return [node(level-1)for _ in range(rng.randrange(5))]
        return {text():node(level-1) for _ in range(rng.randrange(5))}
    for i in range(n):
        sample=node(5)
        if i%3==0:sample=[sample,node(3),{text():node(2)}]
        value=json.dumps(sample,ensure_ascii=i%2==0,indent=2 if i%7==0 else None)
        yield " \n"+value+"\t\r\n",True
        if i%5==0:yield value+" #",False
    for text in ["-0.0E+008","12345678901234567890123456789012345678901234567890",
                 "1e999",'{"":0,"/":1,"~":2}',"["*255+"false"+"]"*255]:
        yield text,True
    for text in [""," ", "{","[", "Null", "01", "1.", "+1", "-.3", "1e", "1e+", "--1", "n", "NULL",
                 "truex", "false,", "[1,]", "[,1]", "[1,,2]", "[1 2]", '{"a":}', '{"k":1,}', '{"a" 3}',
                 '{"a":1,"a":2}', '{"a":1,"\\u0061":2}', '{"a":1 "b":2}', '"\\x20"', '"\\u0z42"',
                 '"\\ud800"', '"\\udc00"', '"\\uD800\\u0000"', '"x\x01y"', '"x\n"', '"', "NaN", "Infinity",
                 "null false","["*257+"0"+"]"*257]:
        yield text,False

def tensor_cases(dynamic=False):
    rng=random.Random(SEED+1)
    def arity(dims):return ",".join(map(str,dims))
    def axes(dims):return product(*(range(n)for n in dims))
    def linear(index,dims):
        v=0
        for j,n in zip(index,dims):v=v*n+j
        return v
    def build(dims):
        size=str(math.prod(dims))
        source="reshape(arange("+size+"),"+arity(dims)+")"
        return "dynamic("+source+")" if dynamic else source
    for sample in range(36):
        rank=rng.randint(1,6)
        dims=tuple(rng.randrange(1,4)for _ in range(rank))
        rdims=tuple(rng.choice([1,i])for i in dims[rng.randrange(rank):])
        yield "a = "+build(dims)
        yield "b = "+build(rdims)
        yield "out = flatten((a+2*b) * 3 - b)"
        exp=[]
        for ix in axes(dims):
            jx=tuple(i if n!=1 else 0 for i,n in zip(ix[-len(rdims):],rdims))
            exp.append(3*linear(ix,dims)+5*linear(jx,rdims))
        yield "assert out == ["+arity(exp)+"]"
        if rank>=2:
            yield "v = flatten(transpose(a)+ones("+arity((*dims[:-2],dims[-1],dims[-2]))+"))"
            exp=[linear((*ix[:-2],ix[-1],ix[-2]),dims)+1 for ix in axes((*dims[:-2],dims[-1],dims[-2]))]
            yield "assert v == ["+arity(exp)+"]"
        ix=tuple(rng.randrange(n)for n in dims)
        yield "assert a["+arity(ix)+"] == "+str(linear(ix,dims))
    for _ in range(32):
        m,k,n=rng.randint(1,5),rng.randint(1,6),rng.choice([1,2,3,4,7,16,17,23])
        batches=rng.randint(1,3)
        lhs=(batches,1,m,k);rhs=(1,2,k,n)
        yield "a = "+build(lhs)
        yield "b = "+build(rhs)
        yield "out = flatten(a@b)"
        for _ in range(3):
            w,h,i,j=rng.randrange(batches),rng.randrange(2),rng.randrange(m),rng.randrange(n)
            target=sum(linear((w,0,i,d),lhs)*linear((0,h,d,j),rhs)for d in range(k))
            index=linear((w,h,i,j),(batches,2,m,n))
            yield f"assert out[{index}] == {target}"
    for _ in range(48):
        a=rng.randint(1,111)
        step=rng.choice([-9,-3,-2,-1,1,2,3,5])
        expected=list(range(a))[::step]
        expr = f"arange(i64({a}))[::i64({step})]" if dynamic else f"arange({a})[::{step}]"
        yield f"assert {expr} == [{arity(expected)}]"

def integers():
    rng=random.Random(SEED+2)
    for width in (8,16,32,64):
        limit=1<<(width-1)
        def lit(n):return f"i{width}({n})"
        def low(n):return (n+limit)%(2*limit)-limit
        for _ in range(28):
            x=rng.randrange(-limit,limit);y=rng.randrange(-limit,limit)or 1
            s=rng.randrange(width)
            if x==-limit and y==-1:y=1
            for op,value in (("bit_and",x&y),("bit_or",x|y),("bit_xor",x^y),("idiv",x//y),("mod",x%y)):
                yield f"assert {op}({lit(x)},{lit(y)}) == {lit(value)}"
            for op,value in (("shr",low((x%(2*limit))>>s)),("ashr",x>>s),("shl",low(x<<s))):
                yield f"assert {op}({lit(x)},{s}) == {lit(value)}"
    for _ in range(256):
        val=format(rng.random()*10**rng.randint(-250,250),".17e")
        yield f"assert f64(-{val}) == -f64({val})"

def build(src,out,mode):
    sp.run([DRIVER,"build",src,"--"+mode,"-o",out],check=True,cwd=ROOT)

def run(mode,tmp,samples):
    cli=tmp/"inspect"
    build(ROOT/"examples/json_inspect.fplus",cli,mode)
    encoder=tmp/"encode"
    build(ROOT/"examples/json_roundtrip.fplus",encoder,mode)
    file=tmp/"檔案.json"
    good=bad=pointers=0
    corpus=hashlib.sha256()
    for case,(text,valid) in enumerate(inputs(samples)):
        file.write_bytes(text.encode("utf-8"))
        corpus.update(text.encode("utf-8")+b"\xff")
        ans=sp.run([cli,file],capture_output=True,timeout=5)
        lines=ans.stdout.decode("utf-8").split("\n")
        actual=[json.loads(a)for a in lines if a.strip()]
        if valid:
            data=json.loads(text,parse_int=DecimalText,parse_float=DecimalText)
            expected=list(flatten(data))
            if ans.returncode or actual!=expected:
                raise AssertionError((mode,case,text[:320],actual[:2],expected[:2],ans.stderr[:250]))
            encoded=sp.run([encoder,file],capture_output=True,timeout=8,check=True)
            parsed=json.loads(encoded.stdout.decode("utf-8"),parse_int=DecimalText,parse_float=DecimalText)
            if list(flatten(parsed))!=expected:
                raise AssertionError(("roundtrip",mode,case,encoded.stdout[:160]))
            good+=1;pointers+=len(actual)
        else:
            if not (ans.returncode>0 and len(actual)==1 and actual[0].get("error") and
                    0<=actual[0]["offset"]<=len(text.encode("utf-8"))):
                raise AssertionError((mode,case,text[:320],actual[:2],ans.stderr[:250]))
            bad+=1
    print(mode,"JSON PASS",good,"accepted and serialized",bad,"rejected",pointers,"pointers",corpus.hexdigest(),flush=True)
    for label,cases in [("arrays",tensor_cases()),("runtime",tensor_cases(True)),("integers",integers())]:
        statements=list(cases)
        src=tmp/(label+".fplus")
        # Keep individual compilation units small enough to isolate a failure.
        stride=128 if label=="integers" else len(statements)
        for lo in range(0,len(statements),stride):
            src.write_text("\n".join(statements[lo:lo+stride])+"\n")
            build(src,tmp/"test",mode)
            sp.run([tmp/"test"],check=True,timeout=12)
        print(mode,label,"PASS",sum(s.startswith("assert ")for s in statements),"assertions",
              hashlib.sha256("\n".join(statements).encode()).hexdigest(),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--samples",type=int,default=240)
    parser.add_argument("--m5",action="store_true")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="fplus-differential-") as td:
        for mode in (["cpu","llvm"]if args.m5 else ["cpu"]):
            run(mode,Path(td),args.samples)
