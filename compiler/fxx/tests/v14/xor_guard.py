#!/usr/bin/env python3
"""Check the exactness predicate and full results against independent Python products."""
from pathlib import Path
from fractions import Fraction as Q
from tempfile import TemporaryDirectory
import csv, math, random, struct, subprocess, sys

source=Path(__file__).resolve().with_suffix(".fplus")
compiler=source.parents[4]/"fpp"

def packed(x):
    return struct.pack(">d",float(x))

def make(n):
    rng=random.Random(48371+n)
    cases=[]
    for j in range(24):
        cols=7
        a=[rng.randrange(-128,129)*2.**(-13+j%8) for _ in range(n)]
        b=[[rng.randrange(-128,129)*2.**(-4-j%7) for _ in range(cols)] for i in range(n)]
        if j==0: a=[0.]*n
        if j==1: b=[[0.]*cols for _ in a]
        if j==2:
            a[0]=math.ldexp(1.,680)
            b[0][0]=math.ldexp(1.,-720)
        if j==3: b[-1][-1]=math.ldexp(1.,-980)
        if j==4: a[0]=-0.
        if j==5: b[0][0]=-0.
        if j in [6,7]: b[-1][-1]=0.1
        left=[[a[i^k]for k in range(n)]for i in range(n)]
        if n>1 and j in [8,9]: left[n-1][n-1]=left[n-1][n-1]+1.
        eligible=not(2<=j<=7 or (n>1 and j in [8,9]))
        if n==1 and j==6: b[-1][-1]=math.pi
        cases.append((left,b,eligible))
    return cases

def run(mode):
    with TemporaryDirectory() as folder:
        d=Path(folder)
        app=d/"driver"
        subprocess.run([compiler,"build",source,"--"+mode,"-o",app],check=True)
        total=approved=passed=0
        for n in (1,2,4,8,16,32):
            f=d/f"{n}.csv";out=d/f"{n}.out"
            cases=make(n)
            with f.open("w")as s:
                wr=csv.writer(s)
                for a,b,_ in cases:
                    for x,y in zip(a,b):wr.writerow(x+y)
            subprocess.run([app,f,str(n),out],check=True)
            with out.open()as fp:rows=list(csv.reader(fp))
            assert len(rows)==len(cases)*n
            for case,(a,b,expected)in enumerate(cases):
                r=rows[case*n:(case+1)*n]
                accept=bool(float(r[0][0]))
                assert accept==expected,(mode,n,case,accept,expected)
                passed+=1
                for x,y in zip(a,r):
                    assert len(y)==len(b[0])+1 and float(y[0])==int(accept)
                    for col,value in zip(zip(*b),map(float,y[1:])):
                        actual=0.
                        for u,v in zip(x,col): actual=actual+u*v
                        assert packed(actual)==packed(value),(mode,n,case,actual,value)
                        if accept:
                            assert sum(Q(u)*Q(v) for u,v in zip(x,col))==Q(value)
                            approved+=1
                        total+=1
        print(mode,passed,"matrices",total,"ordered bits",approved,"exact rationals",flush=True)

if __name__=="__main__":
    for mode in sys.argv[1:] or ["debug","cpu","llvm"]: run(mode)
