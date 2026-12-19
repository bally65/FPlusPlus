"""Exact bit and flag checks for the experimental CPU profile against MPFR."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import struct
import subprocess as sp
import tempfile
import gmpy2 as g

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[2]/"fpp"
ROUND=(g.RoundToNearest,g.RoundDown,g.RoundUp,g.RoundToZero)
SEED=781264


def bits(x,w):
    return int.from_bytes(struct.pack(">f" if w==32 else ">d",float(x)),"big")


def number(x,w):
    return struct.unpack(">f" if w==32 else ">d",x.to_bytes(w//8,"big"))[0]


def vectors(n):
    rng=random.Random(SEED)
    for w,p,eb in [(32,23,8),(64,52,11)]:
        sign=1<<(w-1)
        tiny=1<<p
        inf=((1<<eb)-1)<<p
        one=bits(1,w)
        half=bits(.5,w)
        two=bits(2,w)
        qnan=inf+(1<<(p-1))+11
        max_finite=inf-1
        special=[(0,0,0),(0,sign,sign),(sign,sign,sign),(one,0,0),(sign+one,0,sign),
                 (one,sign,one),(one,one,one+sign),(one,bits(3,w),sign+two),
                 (one+1,one-2,sign+one),(one,bits(2.**(-p-1),w),one),
                 (one+sign,bits(2.**(-p-1),w)+sign,one),(two,half,sign+one),
                 (tiny,half,1),(tiny,3,sign+1),(1,1,1),(1,half,0),(1,3,0),
                 (tiny-1,one,1),(tiny+1,one,sign+tiny),(sign+1,two,0),
                 (max_finite,two,max_finite+sign),(max_finite,max_finite,one),
                 (max_finite+sign,max_finite,sign),(inf,inf,sign+inf),(inf+sign,inf,inf),
                 (0,inf,one),(inf,0,one),(inf,one,0),(qnan,one,0),(one,qnan,one)]
        if w==64:
            special.extend((bits(x,w),one,one) for x in
                [1.+2.**-24, 2.**-150, 2.**-149, 2.**-126, 2.**-126-2.**-150, 2.**128, -(2.**128)])
        def finite():
            x=rng.getrandbits(w)
            while x%(sign)>=inf:
                x=rng.getrandbits(w)
            return x
        triples=special+[(finite(),finite(),finite()) for _ in range(n)]
        for a,b,c in triples:
            for op in range(1,8):
                for mode in range(4):
                    yield w,op,mode,a,b,c


def reference(w,op,mode,a,b,c):
    # Inputs are exactly representable in binary64. Install the target
    # precision and exponent limits before performing a single operation.
    x,y,z=(number(t,w) for t in (a,b,c))
    if math.isnan(x) or (op<6 and math.isnan(y)) or (op==5 and math.isnan(z)):
        # MPFR has a single NaN. Our inputs here are quiet NaNs.
        return None,0
    target=32 if op==7 else w
    with g.context(g.ieee(target)) as ctx:
        ctx.round=ROUND[mode]
        if op==7:
            ctx.clear_flags()
            out=g.mpfr(x)
        else:
            l,r,t=map(g.mpfr,(x,y,z))
            ctx.clear_flags()
            if op==1:
                out=l+r
            elif op==2:
                out=l-r
            elif op==3:
                out=l*r
            elif op==4:
                out=l/r
            elif op==5:
                out=g.fma(l,r,t)
            elif op==6:
                out=g.sqrt(l)
            else:
                raise ValueError(op)
        # MPFR may set underflow on an exact subnormal after subnormalization.
        # The IEEE underflow status flag also requires inexactness.
        flags=(int(ctx.invalid)|int(ctx.divzero)<<1|int(ctx.overflow)<<2|
               int(ctx.underflow and ctx.inexact)<<3|int(ctx.inexact)<<4)
        return (None if g.is_nan(out) else bits(out,w)),flags


def compare(binary, inputs, cases, truth):
    result=sp.run([binary,inputs],text=True,capture_output=True,timeout=180)
    if result.returncode or result.stderr:
        raise ValueError((result.returncode,result.stderr[-800:]))
    outputs=result.stdout.splitlines()
    counts=Counter()
    mismatches=[]
    hist=Counter()
    digest=sha256()
    for i,(row,target,line) in enumerate(zip(cases,truth,outputs,strict=True)):
        w,op,mode,a,b,c=row
        observed,flags,nearest,original=map(int,line.split())
        expected,status=target
        def matches(x,y):
            return math.isnan(number(x,w)) if y is None else x==y
        want_nearest=truth[i-mode][0]
        problems=[]
        if original!=a:
            problems.append("input")
        if not matches(observed,expected):
            problems.append("value")
        if flags!=status:
            problems.append("flags")
        if not matches(nearest,want_nearest):
            problems.append("ordinary")
        hist[flags]+=1
        if problems:
            counts.update(problems)
            if len(mismatches)<12:
                mismatches.append([problems,row,expected,status,want_nearest,observed,flags,nearest])
        # Preserve signs of zero and infinity. Only NaN payloads are abstract.
        digest.update(f"{observed if not math.isnan(number(observed,w)) else 'NaN'} {flags} ".encode())
        digest.update(f"{nearest if not math.isnan(number(nearest,w)) else 'NaN'} {original}\n".encode())
    return {"total":len(outputs),"issues":dict(counts),"examples":mismatches,"flags":dict(hist),
            "canonical_sha256":digest.hexdigest(),"stdout_sha256":sha256(result.stdout.encode()).hexdigest()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes",nargs="+",default=["cpu","llvm"])
    p.add_argument("--random",type=int,default=512)
    p.add_argument("--json",type=Path)
    args=p.parse_args()
    samples=list(vectors(args.random))
    truth=[reference(*row) for row in samples]
    with tempfile.TemporaryDirectory(prefix="fp-mpfr-")as tmp:
        folder=Path(tmp)
        inputs=folder/"samples"
        inputs.write_text("".join(" ".join(map(str,row))+"\n" for row in samples))
        data={"seed":SEED,"random_triples_per_width":args.random,"gmpy2":g.version(),"mpfr":g.mpfr_version(),
              "input_sha256":sha256(inputs.read_bytes()).hexdigest(),"modes":{}}
        for mode in args.modes:
            binary=folder/mode
            sp.run([FPP,"build",HERE/"probe.fplus","--std=m1","--deny-unsafe","--"+mode,"-o",binary],
                   check=True,timeout=240)
            stats=compare(binary,inputs,samples,truth)
            data["modes"][mode]=stats
            print(mode,stats["total"],"vectors. Differences",stats["issues"],stats["examples"][:2],flush=True)
    if args.json:
        args.json.write_text(json.dumps(data,indent=2)+"\n")
    if any(s["issues"] for s in data["modes"].values()):
        raise SystemExit(1)
