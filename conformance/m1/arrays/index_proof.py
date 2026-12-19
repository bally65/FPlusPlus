"""Verify conservative elision of negative-subscript normalization."""
import json
from pathlib import Path
import random
import subprocess as sp
import tempfile
import argparse

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[2]/"fpp"
SOURCE=HERE/"index_proof.fplus"


def inputs():
    rand=random.Random(3189)
    for n in (1,2,3,7,16,31,32,127):
        for pattern in [(-n,0,1),(-1,-n-1,-1),(0,n,1),(n-1,-n-1,-1),(0,n,0),(-n-1,0,1),
                        (n,n+3,1),(-(1<<63),0,1),((1<<63)-1,-1,-1),
                        (-(1<<63),(1<<63)-1,1),((1<<63)-1,-(1<<63),-1),
                        (-1,(1<<63)-1,1),(1,-(1<<63),-1),(0,-(1<<63),-(1<<63)),
                        (-n,(1<<63)-1,(1<<63)-1),(n-1,-(1<<63),-(1<<63))]:
            yield (n,*pattern)
        for _ in range(30):
            yield n,rand.randrange(-n-3,n+4),rand.randrange(-n-3,n+4),rand.choice([-17,-5,-2,-1,1,2,3,19])


def check(exe,args):
    p=sp.run([exe,*map(str,args)],capture_output=True,text=True,timeout=10)
    n,first,last,step=args
    err=""
    expect=[]
    try:
        x=list(range(n))
        for i in range(first,last,step):
            v=x[i]
            x[i]=v+1
            expect.append((i,v,v+1))
    except IndexError:
        err="tensor index out of bounds"
    except ValueError:
        err="zero step in range"
    if err:
        observed=[(int(a),float(b),float(c))for a,b,c in (s.split() for s in p.stdout.splitlines())]
        if p.returncode!=1 or err not in p.stderr or "Backtrace:" in p.stderr or observed!=expect:
            raise RuntimeError((args,err,p))
        return err
    lines=p.stdout.splitlines()
    actual=[(int(a),float(b),float(c))for a,b,c in (s.split() for s in lines[:-1])]
    if p.returncode or p.stderr or lines[-1]!="OK" or actual!=expect:
        raise RuntimeError((args,p,expect))
    return "ok"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes",nargs="+",default=["cpu"])
    p.add_argument("--json",type=Path)
    opts=p.parse_args()
    results={}
    with tempfile.TemporaryDirectory(prefix="fpp-index-") as tmp:
        host=sp.check_output([FPP,"emit",SOURCE,"--std=m1"],text=True).split("\ncontains\n")[0]
        adjusts=host.count("if(subscript<0)subscript=")
        bounds=host.count("if(subscript<0.or.subscript>=")
        if adjusts!=4 or bounds!=6:
            raise ValueError((adjusts,bounds))
        app=Path(tmp)/"test"
        for mode in opts.modes:
            sp.run([FPP,"build",SOURCE,"--std=m1","--"+mode,"-o",app],check=True,timeout=180)
            counts={}
            for args in inputs():
                kind=check(app,args)
                counts[kind]=counts.get(kind,0)+1
            results[mode]=counts
            print("PASS",mode,counts,flush=True)
    if opts.json:
        opts.json.write_text(json.dumps(results,indent=2)+"\n")
