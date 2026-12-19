"""Compare typed for-loops and boundary conditions against exact Python integers."""
from hashlib import sha256
from itertools import islice
import os
from pathlib import Path
import random
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[3]/"fpp"
LOW=-(1<<63)
HIGH=(1<<63)-1


def cases():
    for a,b in ((LOW,HIGH),(HIGH,LOW),(LOW,LOW),(HIGH,HIGH),(LOW,LOW+1),
                (LOW+1,LOW),(HIGH,HIGH-1),(HIGH-1,HIGH),(-1,1),(1,-1),
                ((1<<53)-4,(1<<53)+7),(-(1<<53)+3,-(1<<53)-5)):
        for step in (1,-1,3,-7,HIGH,LOW):
            yield a,b,step,10
    gen=random.Random(128643)
    for _ in range(80):
        a=gen.choice((LOW+gen.randrange(512), HIGH-gen.randrange(512), gen.randrange(LOW,HIGH)))
        b=gen.choice((LOW+gen.randrange(512), HIGH-gen.randrange(512), gen.randrange(LOW,HIGH)))
        step=gen.choice((1,-1,gen.randrange(LOW,-1),gen.randrange(1,HIGH)))
        yield a,b,step,gen.randrange(1,20)


def verify(app,label):
    digest=sha256()
    count=0
    for a,b,step,limit in cases():
        expected=list(islice(range(a,b,step),limit))
        expected+=[expected[-1] if expected else -19,len(expected)]
        p=sp.run([app,str(a),str(b),str(step),str(limit)],timeout=5,text=True,capture_output=True)
        if p.returncode or list(map(int,p.stdout.split()))!=expected:
            raise ValueError((label,a,b,step,limit,expected,p))
        digest.update(repr(expected).encode())
        count+=1
    for args in [(0,1,0,1),(LOW-1,1,1,1),(1,HIGH+1,1,1),(1,2,"3.5",1)]:
        p=sp.run([app,*map(str,args)],text=True,capture_output=True,timeout=5)
        if p.returncode<=0 or p.stdout.strip():raise ValueError((label,args,p))
    print("PASS",label,count,"exact signed 64-bit ranges and four errors",digest.hexdigest(),flush=True)
    return digest.digest()


def main(d):
    sample=HERE/"range64.fplus"
    results=[]
    for mode in ["debug","cpu"]+(["llvm","incremental","lto"] if "--m5" in sys.argv else []):
        app=d/mode
        sp.run([FPP,"build",sample,"--"+mode,"-o",app],check=True,cwd=d,timeout=180)
        results.append(verify(app,mode))
    for n,source in enumerate([
        "for i: i32 in range(3):", "for i: i64 in range(0,1,0):", "for i: i64 in [1,2]:",
        "for i: i64 in range(1.5):", "for i: i64 in range(arg(1,4)):",
        "for i: i64 in range(u64(18446744073709551615)):", "for i: i64 in range(1,2,3,4):"
    ]):
        bad=d/f"invalid{n}.fplus"
        bad.write_text(source+"\n    print(i)\n")
        p=sp.run([FPP,"check",bad],capture_output=True,text=True,timeout=60)
        if p.returncode<=0 or "[FPP" not in p.stderr:raise RuntimeError((source,p))
    print("PASS seven rejected typed range declarations",flush=True)
    if "--seed" in sys.argv:
        exe=d/"selfhost"
        sp.run([FPP,"self","build",sample,"-o",exe],cwd=d,check=True,timeout=180)
        results.append(verify(exe,"self"))
    if len(set(results))!=1:raise ValueError("range output mismatch")


if __name__=="__main__":
    with TemporaryDirectory(prefix="Typed ranges ") as name:
        main(Path(name))
