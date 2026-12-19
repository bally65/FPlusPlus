"""Use the production compiler once, then use only the previous F++ seed and FC."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import statistics
import subprocess as sp
import tempfile
import time

ROOT=Path(__file__).resolve().parents[4]
SEED=ROOT/"compiler/fxx/tools/bootstrap/seed.fplus"
RUNTIME=SEED.with_name("runtime.f90")
FPP=ROOT/"fpp"
FC=os.environ.get("BOOT_FC","gfortran")
FLAGS=["-std=f2018","-ffree-line-length-none","-ffp-contract=off","-frecursive","-fcheck=all","-ftrapv"]

CORPUS=[
    ("""def fib(n: i64) -> i64:
    if n<2:
        return n
    return fib(n-1)+fib(n-2)

assert fib(15)==610
print(fib(12))
""","144"),
    ("""def even(n: i64) -> i64:
    if n==0:
        return 1
    return odd(n-1)
def odd(n: i64) -> i64:
    if n==0:
        return 0
    return even(n-1)
assert even(28)==1 and odd(41)==1
print(odd(42))
""","0"),
    ("""def reverse(s: str) -> str:
    t=""
    i=len(s)
    while i>0:
        i=i-1
        t=t+s[i]
    return t

word="aa#bb ' 123 " # a quoted hash is text
assert len(word)==12
assert word[-1]==" "
assert reverse(reverse(word))==word
assert word!=word[:-1]
assert find(word,"bb")==3
assert word[:2]==word[:2]
print(reverse(word[2:8]))
""","' bb#"),
    ("""i=i64(0)
acc=i64(0)
while i<10:
    i=i+1
    if i%2==0:
        continue
    elif i==9:
        break
    else:
        j=i64(0)
        while j<i:
            acc=acc+j
            j=j+1
print(acc)
""","34"),
    ("""def dot(n: i64) -> f64:
    k=i64(0)
    total=f64(0)
    while k<n:
        total=total+f64(k)*f64(k)/2.0
        k=k+1
    return total

assert dot(9)==102.0
assert 1+2*3==7 and 10-3-2==5
assert (1+2)*3==9 or 0==1
print("ok")
""","ok"),
    ("""value=chr(65)+chr(66)+str(2)
assert ord(value[1])==66
assert value[1:99]=="B2"
assert value[3:]==""
assert value[2:1]==""
print(value)
""","AB2"),
    ("""i=i64(-50)
count=i64(0)
while i<=50:
    j=i64(-13)
    while j<=13:
        if j!=0:
            q=i//j
            r=i%j
            assert q*j+r==i
            if j>0:
                assert r>=0 and r<j
            else:
                assert r<=0 and r>j
            count=count+1
        j=j+1
    i=i+1
assert i64(-7)//i64(3)==-3
assert i64(7)%i64(-3)==-2
print(count)
""","2626"),
    ("""def number(s: str) -> i64:
    if len(s)==0 or s[0]=="0":
        return 0
    elif len(s)>1 and s[1]=="9":
        return 9
    elif len(s)>2 and s[2]=="7":
        return 7
    else:
        assert len(s)>0
    return 4
assert number("")==0
assert number("1")==4
assert number("19")==9
assert number("127")==7
assert not (number("11")==9 or number("007")==7)
print("short")
""","short"),
    ("""def first(n: i64) -> i64:
    if n==0:
        return 12
    return i64(90)//n
n=i64(0)
while n<5 and (n==0 or first(n)>5):
    n=n+1
assert i64(3)/i64(2)==1.5
assert i64(1)==1 or i64(4)//i64(0)>0
print(first(n))
""","18"),
    ("""def measure(n: i64) -> i64:
    z=i64(1)
    if n>0:
        z=z+n
        if n==4:
            z=z*2
        elif n==5:
            z=z*3
    elif n<0:
        z=z-n
    return z
print(measure(4)+measure(5)+measure(-6))
""","35"),
    ("""limit=i64(23)
value=i64(0)
last=i64(-1)
for last: i64 in range(1,limit,3):
    value=value+i64(last)
    limit=i64(0)
for last: i64 in range(limit):
    assert 0
assert last==22
print(value)
""","92"),
    ("""def border(n: i64) -> i64:
    value=i64(0)
    for i in range(n,-1,-2):
        if i==3:
            continue
        if i==1:
            break
        for j in range(0,i):
            value=value+1
    return value

assert border(9)==21
print(border(7))
""","12"),
    ("""def lookup_index(n: i64) -> i64:
    for j in range(n):
        if j==7:
            return i64(j)
    return -1

assert lookup_index(3)==-1
assert lookup_index(8)==7
print("range")
""","range"),
    ("""x="臺北🍎e"+chr(769)
assert len(x)==5 and byte_len(x)==13
assert x[0]=="臺" and x[-1]==chr(769)
assert ord(x[2])==127822
assert x[1:3]=="北🍎"
assert find(x,"🍎")==2
assert find(x,"不存在")==-1
assert x[9:12]==""
assert x[-10:-8]==""
assert x[2:1]==""
print(x)
""","臺北🍎e\u0301"),
    ("""s="a""b # c"
assert len(s)==7
assert s[1]==chr(34)
print(s)
""",'a"b # c'),
    ("""count=i64(0)
lo=i64(9223372036854775806)
hi=i64(9223372036854775807)
for i: i64 in range(lo,hi,7):
    count=count+1
assert count==1
print(count)
""","1"),
    ("""def norm2(x: f64, y: f64) -> f64:
    return sqrt(x*x+y*y)

a=f64(1.25e+02)
b=f64(1.0e-3)
assert abs(a*b-f64(0.125))<f64(1e-14)
assert norm2(f64(3),f64(4))==f64(5)
assert cos(f64(0))==f64(1) and sin(f64(0))==f64(0)
assert tanh(f64(0))==f64(0)
assert abs(log(exp(f64(1)))-f64(1))<f64(1e-12)
assert max(f64(-1),f64(2))==f64(2)
assert min(i64(-4),i64(-7))==i64(-7)
print("math")
""","math"),
    ("""v=i64(-9223372036854775808)
assert v+i64(9223372036854775807)==-1
n=i64(0)
for k: i64 in range(v+3,v,-1):
    n=n+1
assert n==3
print(v)
""","-9223372036854775808"),
    ("""value="🙂台灣"
w=chr(1114111)
assert len(w)==1 and ord(w)==1114111
assert find(value[1:],"灣")==1
assert len(value[-999:999])==3
assert value[:-99]==""
assert byte_len(value)==10
print(value)
""","🙂台灣"),
    ("""from balance import calculate
from labels import show
print(show(calculate(9)))
""","結果 19"),
]
INVALID=[
    "print(unbound)\n",
    "a=3\nb=a+\"x\"\n",
    "def square(a: i64) -> i64:\n    return a*a\nprint(square(\"no\"))\n",
    "def bad(a: i64) -> i64:\n    return \"no\"\n",
    "def bad(a: str) -> str:\n    a=\"no\"\n    return a\n",
    "def bad(a: i64, a: i64) -> str:\n    return \"bad\"\n",
    "def a(n: i64) -> i64:\n    return 1\ndef a(n: i64) -> i64:\n    return 2\n",
    "if 1:\n  print(1)\n",
    "break\n",
    "a=1\nelif a:\n    print(a)\n",
    "a=1\nb=(a+3\n",
    "bad;print=2\n",
    "x=1\ny=x[0]\n",
    'x="cut\n',
    'x=4\nx="s"\n',
    "if 1:\nprint(2)\n",
    "if 1:\n    print(1)\nelse:\n    print(2)\nelse:\n    print(3)\n",
    "x=1\nx=unknown(x)\n",
    "if 0:\n    hidden=1\nprint(hidden)\n",
    "while 0:\n    z=1\nprint(z)\n",
    "if 0:\n    z=1\nelse:\n    print(z)\n",
    "def partial(n: i64) -> i64:\n    if n>0:\n        return n\nprint(partial(0))\n",
    "def empty() -> i64:\n    print(1)\n",
    "if 1:\n    q=3\nq=0.5\n",
    "v=1%2.0\n",
    "x=2.0//1.0\n",
    "x=\"A\"-1\n",
    "continue\n",
    "for i in range():\n    print(i)\n",
    "for i in range(1,3,0):\n    print(i)\n",
    "for i in range(1,2,3,4):\n    print(i)\n",
    "for i in range(0.5):\n    print(i)\n",
    'for i in range("word"):\n    print(i)\n',
    "for i in range(0):\n    print(i)\nprint(i)\n",
    "for i in range(5):\nprint(2)\n",
    'name="abc"\nfor name in range(3):\n    print(name)\n',
    "v=i64(9223372036854775808)\n",
    "v=i64(-9223372036854775809)\n",
    "a=1.2.3\n",
    "a=2e-\n",
    "a=3.0e+1b\n",
    'print(sqrt("x"))\n',
    'for n: i32 in range(1,4):\n    print(n)\n',
    "from missing import ghost\nprint(ghost(3))\n",
    "from balance import missing\nprint(2)\n",
    "from balance import calculate,calculate\nprint(2)\n",
    "from balance import calculate\nprint(private_double(2))\n",
    "from balance import calculate\nprint(calculate(2.0))\n",
    "from balance import calculate\nfrom repeat_name import calculate\nprint(1)\n",
    "from cycle import operation\nprint(1)\n",
    "from active import action\nprint(2)\n",
    "print(1)\nfrom balance import calculate\nprint(2)\n",
    "from ../balance import calculate\nprint(1)\n",
    "from balance import calculate,\nprint(1)\n",
]


RUNTIME_ERRORS=[
    ('v=i64(-9223372036854775808)\nprint(abs(v))\n',"integer overflow"),
    ('print(i64("23,67"))\n',"expected integer argument"),
    ('s="台灣"\nprint(s[2])\n',"string index"),
    ('print(chr(55296))\n',"invalid Unicode scalar"),
    ('step=i64(0)\nfor i in range(1,8,step):\n    print(i)\n',"zero step in range"),
    ("n=i64(4000000000)\nprint(n*n)\n","integer overflow"),
    ("n=i64(0)\nprint(i64(3)//n)\n","integer division by zero"),
    ('s="abc"\nprint(s[4])\n',"string index"),
    ("n=i64(3)\nassert n==4\n","assertion at line 2"),
    ('s="abc"\nprint(ord(s))\n',"expected one Unicode scalar"),
]


def command(argv,folder,*,isolated=False,success=True):
    env=os.environ.copy()
    if isolated:
        env={k:v for k,v in env.items() if k in ("TMPDIR","LANG","LC_ALL","DYLD_LIBRARY_PATH")}
        env.update(PATH="/no-child-toolchain",GFORTRAN_ERROR_BACKTRACE="0")
    t0=time.perf_counter_ns()
    p=sp.run(argv,cwd=folder,capture_output=True,text=True,timeout=300,env=env)
    elapsed=(time.perf_counter_ns()-t0)/1e6
    if (p.returncode==0)!=success or p.returncode<0:
        raise RuntimeError((argv,p.returncode,p.stdout[-1800:],p.stderr[-2300:]))
    return p.stdout.strip(),elapsed


def compile_fortran(src,binary,root,opt):
    return command([FC,*FLAGS,opt,"-I",root,src,root/"runtime.o","-o",binary],binary.parent)[1]


def bootstrap(d,rep,source,check_examples,verbose):
    work=d/str(rep)
    work.mkdir()
    stage1=work/"stage1"
    _,t0=command([FPP,"build",source,"--cpu","-o",stage1],work)
    previous=stage1
    products=[]
    stages=[stage1]
    times=[t0]
    for stage in (1,2,3):
        location=work/f"environment-{stage}"
        location.mkdir()
        local=location/"compiler.fplus"
        shutil.copyfile(source,local)
        shutil.copyfile(source.with_name("scanner.fplus"),location/"scanner.fplus")
        generated=location/"compiler.f90"
        _,ms=command([previous,local,generated],location,isolated=True)
        body=generated.read_bytes()
        digest=hashlib.sha256(body).hexdigest()
        if verbose:
            print(f"stage {stage} emitted {len(body)} bytes {digest} in {ms:.3f} ms",flush=True)
        assert b"recursive function g_expression(" in body and b"function g_compile_program(" in body
        if products:
            assert body==products[0],(stage,digest)
        assert body==SEED.with_name("stage0.f90").read_bytes(), "checked-in starter and fresh source disagree"
        products.append(body)
        times.append(ms)
        if stage<3:
            previous=location/f"stage{stage+1}"
            compile_fortran(generated,previous,d,"-O0" if stage==1 else "-O2")
            stages.append(previous)
    if check_examples:
        (work/"balance.fplus").write_text("def private_double(n: i64) -> i64:\n    return n*2\n"
                                          "def calculate(n: i64) -> i64:\n    return private_double(n)+1\n")
        (work/"labels.fplus").write_text('def show(n: i64) -> str:\n    return "結果 "+str(n)\n')
        (work/"repeat_name.fplus").write_text("def calculate(n: i64) -> i64:\n    return n\n")
        (work/"cycle.fplus").write_text("from cycle import operation\ndef operation() -> i64:\n    return 1\n")
        (work/"active.fplus").write_text("def action() -> i64:\n    return 1\nprint(123)\n")
        for n,(sample,expected) in enumerate(CORPUS):
            case=work/f"case{n}.fplus"
            case.write_text(sample)
            reference,_=command([FPP,"run",case,"--cpu"],work)
            assert reference==expected,(n,reference,expected)
            outputs=[]
            for i,compiler in enumerate(stages):
                target=work/f"case{n}-{i}.f90"
                command([compiler,case,target],work,isolated=True)
                outputs.append(target.read_bytes())
            assert outputs[0]==outputs[1]==outputs[2]
            binary=work/f"test{n}"
            compile_fortran(target,binary,d,"-O2")
            actual,_=command([binary],work,isolated=True)
            assert actual==reference,(n,actual,reference)
        for i,wrong in enumerate(INVALID):
            case=work/f"bad{i}.fplus"
            case.write_text(wrong)
            target=work/"should-not-exist.f90"
            for compiler in stages:
                command([compiler,case,target],work,isolated=True,success=False)
                assert not target.exists(),(i,wrong)
        for i,(program,message) in enumerate(RUNTIME_ERRORS):
            case=work/f"error{i}.fplus"
            case.write_text(program)
            target=work/f"error{i}.f90"
            command([previous,case,target],work,isolated=True)
            binary=work/f"fail{i}"
            compile_fortran(target,binary,d,"-O2")
            failure=sp.run([binary],cwd=work,text=True,capture_output=True,timeout=15)
            assert failure.returncode>0 and message in failure.stderr,(i,failure)
        print("PASS",len(RUNTIME_ERRORS),"runtime faults trapped by a third-generation program",flush=True)
        print(f"PASS {len(CORPUS)} runnable examples against production and {len(INVALID)} invalid sources in 3 stages",flush=True)
    return digest,times


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--runs",type=int,default=1)
    ap.add_argument("--keep",type=Path,help="use a new output directory, retaining all stages")
    args=ap.parse_args()
    if args.runs<1:ap.error("expected at least one run")
    with tempfile.TemporaryDirectory(prefix="fpp bootstrap ")as tmp:
        d=args.keep.resolve() if args.keep else Path(tmp)/"work"
        d.mkdir()
        command([FC,*FLAGS,"-O2","-c",RUNTIME,"-o","runtime.o"],d)
        trials=[]
        seen=set()
        print("seed source sha256",hashlib.sha256(SEED.read_bytes()).hexdigest(),flush=True)
        print("scanner source sha256",hashlib.sha256(SEED.with_name("scanner.fplus").read_bytes()).hexdigest(),flush=True)
        for r in range(1,args.runs+1):
            digest,times=bootstrap(d,r,SEED,r==1,r==1)
            seen.add(digest)
            trials.append(times)
            print("trial",r,"driver and 3 translations ms"," ".join(f"{v:.3f}" for v in times),flush=True)
        assert len(seen)==1
        print("median_ms"," ".join(f"{statistics.median(v):.3f}" for v in zip(*trials)))
        print("PASS identical source in",args.runs,"bootstrap chains of 3 generations",digest)


if __name__=="__main__":
    main()
