"""Check zero-based and negative reduction axes in batch and interactive programs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess as sp
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FPP=ROOT/"fpp"
MODES=["debug","cpu"]+(["llvm","incremental","lto"]if "--m5"in sys.argv else [])
OPS=["sum","mean","min","max","argmin","argmax","norm","stddev","variance"]


def basic(d):
    for mode in MODES:
        exe=d/("test-"+mode)
        sp.run([FPP,"build",HERE/"axis.fplus","--"+mode,"-o",exe],check=True,timeout=180)
        for i,n in enumerate((1,2,4,7,8,13,15,16,17,32,128,255)):
            cols=3+2*i
            p=sp.run([exe,str(n),str(cols),"-1"if i%2 else"1"],capture_output=True,text=True,timeout=20)
            assert not p.returncode and p.stdout.split()==["axis-pass",str(n),str(cols)],(mode,n,p.stderr)
        for axis in ["-3","2","9223372036854775807","-9223372036854775808"]:
            p=sp.run([exe,"3","4",axis],capture_output=True,text=True,timeout=20)
            assert p.returncode>0 and "axis out of range" in p.stderr,p.stderr
        print("PASS",mode,"12 cases, 4 rejected runtime axes",flush=True)
    invalid=["mean(a,axis=2)","mean(a,axis=-3)","mean(a,axis=0,keepdims=2)",
             "mean(a,axis=1,keepdims=int_arg(1,0))","sum(a,axis=1,axis=1)",
             "mean(a,axis=1,0)","mean(a,axis=1,keepdims=1,0)","abs(a,axis=1)",
             'mean(a,axis="x")',"mean(2,axis=0)"]
    for line in invalid:
        src=d/"bad.fplus"
        src.write_text("a=ones(2,3)\nprint("+line+")\n")
        p=sp.run([FPP,"check",src],text=True,capture_output=True,timeout=90)
        assert p.returncode>0 and "[FPP" in p.stderr,(line,p.stderr)
    print("PASS rejected",len(invalid),"invalid expressions",flush=True)
    text="""a=dynamic(f64([[1,2],[3,4]]))
mean(a,axis=0)
sum(a,axis=-1,keepdims=1)
mean(a[:,0],axis=0)
max(a,axis=-2)
argmax(a,axis=1)
:quit
"""
    for engine in ["direct","native"]:
        p=sp.run([FPP,"repl"],cwd=d,env={**os.environ,"FPP_REPL_ENGINE":engine},
                 input=text,text=True,capture_output=True,timeout=200)
        assert p.returncode==0 and not p.stderr.strip(),(engine,p.stderr)
        assert list(map(float,p.stdout.split()))==[2,3,3,7,2,3,4,1,1],(engine,p.stdout)
    print("PASS direct and native interactive reductions",flush=True)


def differential(d):
    import numpy as np
    rng=np.random.default_rng(140311)
    source=d/"all.fplus"
    program=['data=csv64("input.csv")','axis=int_arg(1)']
    output=[]
    for precision in (32,64):
        name="data"+str(precision)
        program.append(f"{name}=reshape(f{precision}(data),2,3,4,5)")
        for k,op in enumerate(OPS):
            for keep in [0,1]:
                label=f"v{precision}_{k}_{keep}"
                output.append((precision,op,keep,label))
                program.append(f"{label}={op}({name},axis=axis,keepdims={keep})")
                program.append(f'print("{label}",'+",".join(f"dim({label},{i})"for i in range(3+keep))+")")
                program.append(f'save_csv("{label}.out",flatten({label}))')
    source.write_text("\n".join(program)+"\n")
    inputs=[rng.normal(size=(2,3,4,5))for _ in range(10)]
    for mode in MODES:
        exe=d/("full-"+mode)
        sp.run([FPP,"build",source,"--"+mode,"-o",exe],check=True,timeout=240)
        count=0;maximum=0
        for trial,values in enumerate(inputs):
            np.savetxt(d/"input.csv",values.reshape(24,5),delimiter=",",fmt="%.17g")
            dim=trial%4 if trial<4 else trial%4-4
            p=sp.run([exe,str(dim)],cwd=d,capture_output=True,text=True,timeout=20)
            assert not p.returncode,(mode,dim,p.stderr)
            dims={fields[0]:tuple(map(int,fields[1:]))for line in p.stdout.splitlines()if (fields:=line.split())}
            for precision,op,keep,label in output:
                dtype=np.float64 if precision==64 else np.float32
                data=values.astype(dtype)
                reference={"norm":np.linalg.norm,"variance":np.var,"stddev":np.std}.get(op,getattr(np,op,None))
                y=reference(data,axis=dim,keepdims=bool(keep))
                assert dims[label]==y.shape,(label,dims[label],y.shape)
                path=d/(label+".out")
                actual=np.loadtxt(path,delimiter=",").ravel()
                path.unlink()
                tol=5e-6 if precision==32 else 2e-12
                if op.startswith("arg"):tol=0
                assert np.allclose(actual,y.ravel(),atol=tol,rtol=tol),(label,dim,actual[:5],y.ravel()[:5])
                maximum=max(maximum,float(np.max(np.abs(actual-y.ravel()))))
                count+=y.size
        print("PASS",mode,count,"NumPy value comparisons, 360 shapes, maximum absolute error",maximum,flush=True)


if __name__=="__main__":
    with TemporaryDirectory(prefix="fpp axis ")as folder:
        basic(Path(folder))
        if "--numpy"in sys.argv:differential(Path(folder))
