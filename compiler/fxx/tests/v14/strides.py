"""Cross-check flattened and matrix slices against a row-major integer oracle."""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
import subprocess as sp
import sys

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
MODES=["debug","cpu"]+(["llvm","incremental","lto"] if "--m5" in sys.argv else [])
SIZES=[(1,1,1),(2,3,4),(3,2,1),(4,1,3),(1,3,4),(5,9,3),
       (16,7,11),(31,8,5),(32,9,7),(33,17,3),(9,11,129),(512,4,2)]
TERMS=["x[:,0,0]", "x[a-1,:,c-1]", "x[0,0,::-1]", "x[::step,0,c-1]",
       "x[::-1,0,::step]", "x[0,::step,::-1]", "x[::-1,::-1,c-1]",
       "x[0:a:2,b-1,0:c:3]", "x[:,-1:,0]", "x[::-1,::step,::-1]"]


def program():
    src=[
        "a=int_arg(1)", "b=int_arg(2)", "c=int_arg(3)", "step=int_arg(4)",
        "x=reshape(f64(arange(a*b*c)),a,b,c)",
    ]
    for i,expr in enumerate(TERMS):
        src.append(f'save_csv("s{i}",flatten({expr}))')
    src+=['v=x[:,:,c-1]', 'q=x[::-1,::-1,0]', 'r=x[:,:,0:1]',
          'save_csv("equal",v+q)', 'save_csv("subtract",v-q)',
          'save_csv("maximum",max(v,q))', 'save_csv("bias",v+v[:1,:])',
          'save_csv("column",v+v[:,:1])','save_csv("mixed",v+f32(q))',
          'save_csv("promote",flatten(x+r))',
          'v[0,0]=f64(-999)', 'assert x[0,0,c-1]==f64(c-1)']
    return "\n".join(src)+"\n"


def oracle(a,b,c,step):
    A=range(a);B=range(b);C=range(c)
    def linear(i,j,k):return (i*b+j)*c+k
    windows=[(A,[0],[0]), ([a-1],B,[c-1]), ([0],[0],C[::-1]), (A[::step],[0],[c-1]),
             (A[::-1],[0],C[::step]), ([0],B[::step],C[::-1]), (A[::-1],B[::-1],[c-1]),
             (A[::2],[b-1],C[::3]), (A,B[-1:],[0]), (A[::-1],B[::step],C[::-1])]
    result={f"s{k}":[linear(*pos) for pos in product(*window)] for k,window in enumerate(windows)}
    def v(i,j):return linear(i,j,c-1)
    def q(i,j):return linear(a-1-i,b-1-j,0)
    result["equal"]=[v(i,j)+q(i,j) for i,j in product(A,B)]
    result["subtract"]=[v(i,j)-q(i,j) for i,j in product(A,B)]
    result["maximum"]=[max(v(i,j),q(i,j)) for i,j in product(A,B)]
    result["bias"]=[v(i,j)+v(0,j) for i,j in product(A,B)]
    result["column"]=[v(i,j)+v(i,0) for i,j in product(A,B)]
    result["mixed"]=result["equal"]
    result["promote"]=[linear(i,j,k)+linear(i,j,0) for i,j,k in product(A,B,C)]
    return result


def check(d):
    source=d/"walk.fplus"
    source.write_text(program())
    for mode in MODES:
        app=d/mode
        sp.run([FPP,"build",source,"--"+mode,"-o",app],cwd=d,check=True,timeout=210)
        count=0
        for (a,b,c),step in product(SIZES,[1,3,-1,-3,2**63-1,-(2**63)]):
            args=list(map(str,(a,b,c,step)))
            p=sp.run([app,*args],cwd=d,timeout=15,text=True,capture_output=True)
            if p.returncode:raise ValueError((mode,args,p.stderr[-700:]))
            for name,expected in oracle(a,b,c,step).items():
                output=d/name
                actual=list(map(float,output.read_text().replace(","," ").split()))
                output.unlink()
                if actual!=expected:raise ValueError((mode,args,name,actual[:6],expected[:6]))
                count+=len(actual)
        p=sp.run([app,"4","3","2","0"],cwd=d,timeout=15,capture_output=True)
        if p.returncode<=0 or b"zero step" not in p.stderr:raise ValueError((mode,p))
        for name in ("s0","s1","s2"):
            (d/name).unlink(missing_ok=True)
        print("PASS",mode,len(SIZES)*6,"walks,",count,"exact outputs and zero-step rejection",flush=True)


if __name__=="__main__":
    with TemporaryDirectory(prefix="F++ strided ")as name:
        check(Path(name))
