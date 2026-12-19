"""Independent numerical checks. Only the portable Fortran implementation is loaded."""
from pathlib import Path
import ctypes as c
import hashlib
import math
import struct
import os
import sys
import subprocess as sp
import tempfile

for key in ("OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

SRC=Path(__file__).resolve().parents[2]/"compiler/fxx/src"
CINT=c.c_int
SIZE=c.c_size_t
DATA=np.ctypeslib.ndpointer(dtype=np.float64,flags=("C_CONTIGUOUS","ALIGNED"))
SIZES=[*range(1,19),23,29,31,32,33,47,63,64,65,79,80,81,95,120,127,128,129]
STREAMS=range(10)


def eliminate(matrix,rhs):
    # Ordinary single-pivot elimination, keeping FP64 operation order.
    a=matrix.copy();b=rhs.copy()
    swaps=0
    n=b.size
    for k in range(n):
        p=k+int(np.argmax(np.abs(a[k:,k])))
        if p!=k:
            a[[k,p],k:]=a[[p,k],k:]
            b[[k,p]]=b[[p,k]]
            swaps+=1
        ratio=a[k+1:,k]/a[k,k]
        a[k+1:,k+1:]-=ratio[:,None]*a[k,k+1:]
        b[k+1:]-=ratio*b[k]
    for i in reversed(range(n)):
        w=b[i]
        for j in range(i+1,n):
            w-=a[i,j]*b[j]
        b[i]=w/a[i,i]
    return b,swaps


def invoke(lib,native,args):
    fn=getattr(lib,native)
    fn.argtypes=args
    fn.restype=CINT
    return fn


def extra_cases(lib,factor):
    residual=lib.fpp_band_residual64
    residual.argtypes=[DATA,SIZE,DATA,SIZE,DATA,SIZE]
    residual.restype=c.c_double
    cases=0
    digest=hashlib.sha256()
    for seed in range(10):
        gen=np.random.default_rng(982140+seed)
        for n in (1,2,3,7,8,9,31,32,63,127,128,257,511,512,513,1023,4095):
            diag=gen.uniform(0.8,1.9,n)
            lower=gen.uniform(-0.1,0.1,n)
            lower[0]=0
            rhs=gen.normal(size=n)
            factors=np.stack([diag,lower])
            result=np.full(n,np.nan)
            solved=list(map(float,rhs))
            for j in range(1,n):
                solved[j]-=float(lower[j])*solved[j-1]
            solved[-1]*=float(diag[-1])
            for j in reversed(range(n-1)):
                solved[j]=solved[j]*float(diag[j])-float(lower[j+1])*solved[j+1]
            if factor(factors,2*n,rhs,n,result,n)!=0 or result.tobytes()!=np.array(solved).tobytes():
                raise ValueError(("factor mismatch",seed,n))
            digest.update(result.tobytes())
            for size in (1,n):
                bands=gen.normal(size=(3,size))
                ax=np.broadcast_to(bands[1],(n,))*result
                ax[1:]+=np.broadcast_to(bands[0],(n,))[1:]*result[:-1]
                ax[:-1]+=np.broadcast_to(bands[2],(n,))[:-1]*result[1:]
                error=ax-rhs
                actual=residual(bands,bands.size,result,n,rhs,n)
                magnitude=math.ldexp(0.5,math.frexp(max(map(abs,error)))[1])
                total=0.
                for entry in error:
                    term=float(entry)/magnitude
                    total+=term*term
                expected=magnitude*math.sqrt(total)
                if actual!=expected:raise ValueError(("residual mismatch",seed,n,size,expected,actual))
                cases+=1
                digest.update(struct.pack("d",actual))
    one=np.array([0.,1.,0.])
    zeros=np.zeros(5)
    def test(b,x,y):return residual(b,b.size,x,len(x),y,len(y))
    for val in (0.,2.**-1074,2.**-1023,2.**-1022,2.**-640,2.**510,2.**1022,2.**1023):
        x=zeros.copy();x[2]=-val
        if test(one,x,zeros)!=val:raise ValueError(("scale",val))
    if test(one,np.full(5,2.**1023),zeros)!=-1:raise ValueError("overflow")
    for val in (math.nan,math.inf,-math.inf):
        for index in range(10):
            fac=np.ones(10)
            fac[index]=val
            if factor(fac,10,zeros,5,np.zeros(5),5)!=4:raise ValueError("invalid factor")
        x=zeros.copy();x[0]=val
        if test(one,x,zeros)!=-1 or test(one,zeros,x)!=-1:raise ValueError("nonfinite residual")
        if factor(np.ones(10),10,x,5,np.zeros(5),5)!=2:raise ValueError("nonfinite solution")
    for val in (0.,-0.,-1.,-2.**-1074):
        fac=np.ones(10);fac[3]=val
        if factor(fac,10,zeros,5,np.zeros(5),5)!=4:raise ValueError("nonpositive pivot")
    if test(one,zeros,zeros[:4])!=-1 or test(one[:2],zeros,zeros)!=-1:
        raise ValueError("residual extent")
    print("PASS 170 LDL solves,",cases,"exact residuals and 54 numerical or shape edge cases",digest.hexdigest(),flush=True)
    return digest.digest()


def verify(d,mode):
    library=d/("library-"+mode+(".dylib"if sys.platform=="darwin"else".so"))
    flags=["-O0","-fcheck=all","-ftrapv"] if mode=="checked"else["-O3"]
    sp.run([os.environ.get("FC","gfortran"),"-std=f2018","-fPIC","-fno-fast-math","-ffp-contract=off",
            "-frecursive",*flags,"-dynamiclib" if sys.platform=="darwin"else"-shared","-J",d,
            "-I",SRC/"runtime","-I",SRC/"numerics",SRC/"numerics"/("science_binary64.f90" if mode=="bits"else"science.f90"),"-o",library],check=True)
    lib=c.CDLL(str(library))
    binary=[DATA,SIZE,DATA,SIZE,DATA,SIZE]
    solve=invoke(lib,"fpp_dense64",binary)
    apply=invoke(lib,"fpp_band64",binary)
    factor=invoke(lib,"fpp_ldlt64",binary)
    digest=hashlib.sha256()
    count=finite=swaps=worst=0
    for trial in STREAMS:
        rng=np.random.default_rng(160719+trial)
        for n in SIZES:
            a=rng.normal(size=(n,n))
            if trial%2:
                a+=np.eye(n)*n
                a=a[rng.permutation(n)]
            b=rng.normal(size=n)
            before=a.tobytes()+b.tobytes()
            reference,steps=eliminate(a,b)
            y=np.full(n,np.nan)
            rc=solve(a,n*n,b,n,y,n)
            if rc or not np.array_equal(y.view(np.uint64),reference.view(np.uint64)):
                raise ValueError((trial,n,rc,np.max(abs(y-reference))))
            if a.tobytes()+b.tobytes()!=before:raise ValueError("changed input")
            residual=np.linalg.norm(a@y-b,np.inf)/(np.linalg.norm(a,np.inf)*np.linalg.norm(y,np.inf)+np.linalg.norm(b,np.inf))
            if not np.isfinite(residual) or residual>2.e-13:raise ValueError(("backward error",trial,n,residual))
            worst=max(worst,float(residual))
            count+=1;finite+=y.size;swaps+=steps
            digest.update(y.tobytes())
            # Unstructured, nonsymmetric variable bands with ignored endpoints.
            data=rng.normal(size=(3,n))
            prod=np.zeros_like(y)
            expected=data[1]*b
            expected[1:]+=data[0,1:]*b[:-1]
            expected[:-1]+=data[2,:-1]*b[1:]
            if apply(data,data.size,b,n,prod,n) or not np.array_equal(prod,expected):
                raise ValueError(("banded product",trial,n))
            digest.update(prod.tobytes())
    a=np.eye(5);x=np.arange(5,dtype=np.float64);y=np.full(5,1.0)
    guards=0
    for expr,code in [(lambda:solve(a,24,x,5,y,5),1),(lambda:solve(a,25,x,5,y,4),1),
                      (lambda:solve(a,25,x,0,y,5),1),(lambda:solve(a,25,x,2**33,y,2**33),1),
                      (lambda:apply(a,25,x,5,y,5),1),(lambda:apply(a,3,x,5,y,4),1),
                      (lambda:factor(a,7,x,5,y,5),1),(lambda:factor(np.zeros(10),10,x,5,y,5),4)]:
        if expr()!=code or not np.all(y==1):raise ValueError("invalid shape wrote to output")
        guards+=1
    for bad in [np.nan,np.inf,-np.inf]:
        a[2,2]=bad
        if solve(a,25,x,5,y,5)!=2:raise ValueError("nonfinite matrix accepted")
        a[2,2]=1.0
        x[2]=bad
        if solve(a,25,x,5,y,5)!=2:raise ValueError("nonfinite right-hand side accepted")
        x[2]=2.0
        guards+=2
    for row in range(5):
        singular=a.copy()
        singular[row,:]=0.
        if solve(singular,25,x,5,y,5)!=4:raise ValueError(("singular pivot",row))
        guards+=1
    print("PASS",mode,count,"systems and bands",finite,"exact solution elements",swaps,"swaps",
          guards,"guards","maximum backward error",worst,digest.hexdigest(),flush=True)
    return digest.hexdigest(),extra_cases(lib,factor)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="F++ panel checks ")as temp:
        results=[verify(Path(temp),mode)for mode in ["checked","release","bits"]]
        if len(set(results))!=1:raise ValueError("checked and optimized builds differ")
