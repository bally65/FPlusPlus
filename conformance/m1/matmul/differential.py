"""Exercise guarded and original loop paths against unbounded integer arithmetic."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[2]/"fpp"
SOURCE=HERE/"rectangular.fplus"
MAX=(1<<31)-1
MIN=-MAX-1
SEED=598297


def checked(x):
    if not MIN<=x<=MAX:
        raise OverflowError
    return x


def oracle(style,m,k,n,a,b,c):
    c=c.copy()
    try:
        if style==0:
            for i in range(m):
                for j in range(n):
                    value=0
                    for l in range(k):
                        value=checked(value+checked(a[i*k+l]*b[l*n+j]))
                    c[i*n+j]=value
        else:
            for i in range(m):
                for l in range(k):
                    x=a[i*k+l]
                    for j in range(n):
                        c[i*n+j]=checked(c[i*n+j]+checked(x*b[l*n+j]))
    except OverflowError:
        return "integer overflow"
    except IndexError:
        return "collection index out of bounds"
    return c


def vectors():
    rng=random.Random(SEED)
    for n in [0,1,2,7,8,15,16,17,31,32,33,47,48,49,63,64,65,95,96,97]:
        for k in [0,1,2,3,7]:
            m=rng.randrange(0,7)
            def rand(size):
                return [rng.randint(-127,127) for _ in range(size+rng.randrange(3))]
            yield m,k,n,rand(m*k),rand(k*n),rand(m*n)
    # Include zero-trip loops, exact lower bound, overflow despite
    # cancellation, shortened inputs and nonzero initial output.
    for values in [
        (1,1,1,[MIN],[1],[0]), (1,1,1,[MIN],[-1],[0]),
        (1,2,1,[MAX,MAX],[1,-1],[0]), (1,2,1,[MAX,MAX],[2,-2],[0]),
        (1,3,1,[MAX,1,-1],[1,1,1],[0]), (1,3,1,[MIN,-1,1],[1,1,1],[0]),
        (1,1,1,[MAX],[1],[1]), (1,1,1,[MIN],[1],[-1]),
        (1,1,1,[0],[MAX],[MIN]), (1,1,1,[0],[MIN],[MAX]),
        (1,1,1,[1],[1],[]), (1,1,1,[1],[],[1]), (1,1,1,[],[1],[1]),
        (1,2,0,[],[],[]), (1,0,3,[],[],[1,2,3]),
        (-3,1,7,[],[],[42]), (2,-1,3,[],[],[42]*6),
        (1,2,3,[1,2],[1,2,3,4,5],[1,2,3]),
    ]:
        yield values
    for _ in range(48):
        m,k,n=[rng.randint(1,6) for _ in range(3)]
        def fields(size):
            return [rng.choice([0,1,-1,MIN,MAX,rng.randint(-60000,60000)]) for _ in range(size)]
        yield m,k,n,fields(m*k),fields(n*k),fields(m*n)


def invoke(exe,values):
    args=[exe,*map(str,values[:4]),*(" ".join(map(str,v)) for v in values[4:])]
    p=sp.run(args,capture_output=True,text=True,timeout=15)
    return (p.returncode,p.stdout,p.stderr)


def env(turn_off):
    return dict(os.environ,FPP_DISABLE_I32_LOOPS=str(int(turn_off)))


def generate(src,off=False):
    code=sp.check_output([FPP,"emit",src,"--cpu"],env=env(off),text=True,timeout=90)
    return code.count("if(.not.fpp_i32_product(")


def check_patterns(folder):
    text=SOURCE.read_text()
    if generate(SOURCE)!=2 or generate(SOURCE,True)!=0:
        raise RuntimeError("positive/disabled matcher")
    bad={
        "aliased-output":text.replace("c[i*cols+j]","a[i*cols+j]"),
        "wrong-stride":text.replace("a[i*inner+k]","a[i*cols+k]"),
        "different-operation":text.replace("out+a[","out-a[").replace("+left*b[","-left*b["),
        "nonunit-step":text.replace("in range(inner):","in range(0,inner,2):"),
        "offset":text.replace("in range(rows):","in range(1,rows):"),
        "extra-effect":text.replace("            for k:","            print(i)\n            for k:").replace(
            "            left=a[","            print(i)\n            left=a["),
        "transposed-b":text.replace("b[k*cols+j]","b[j*inner+k]"),
        "post-loop-value":text.replace("if style==0:", "out=i32(0)\nleft=i32(0)\nif style==0:")+"\nprint(out,left)\n",
    }
    for key,program in bad.items():
        src=folder/(key+".fplus")
        src.write_text(program)
        if generate(src)!=0:
            raise RuntimeError(key)
    return list(bad)


def verify(folder,mode):
    bins=[]
    for off in (False,True):
        exe=folder/("ordinary" if off else "guarded")
        sp.run([FPP,"build",SOURCE,"--"+mode,"-o",exe],env=env(off),check=True,timeout=240)
        bins.append(exe)
    counts=Counter()
    for v in vectors():
        for style in (0,1):
            values=(style,*v)
            want=oracle(*values)
            pair=[invoke(exe,values) for exe in bins]
            code,out,err=pair[0]
            if pair[0]!=pair[1]:
                raise RuntimeError(("enabled differs from disabled",mode,values,pair))
            if isinstance(want,str):
                if code!=1 or want not in err or "at line " not in err or "Backtrace:" in err:
                    raise RuntimeError(("error",mode,values,want,pair))
                counts[want]+=1
            else:
                if code or list(map(int,out.split()))!=want or err:
                    raise RuntimeError(("values",mode,values,want,pair))
                counts["ok"]+=1
                counts["cells"]+=len(want)
    return dict(counts)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes",nargs="+",default=["cpu"])
    p.add_argument("--json",type=Path)
    opts=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-imat-") as td:
        folder=Path(td)
        results={"excluded":check_patterns(folder)}
        print("PASS",len(results["excluded"]),"non-equivalent loop nests excluded",flush=True)
        for backend in opts.modes:
            results[backend]=verify(folder,backend)
            print("PASS",backend,results[backend],flush=True)
    if opts.json:
        opts.json.write_text(json.dumps(results,indent=2)+"\n")
