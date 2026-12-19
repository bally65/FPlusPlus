#!/usr/bin/env python3
"""Independent FP64 checks and timing. No Python dependency in the F++ application."""
from pathlib import Path
import csv, hashlib, os, platform, shutil, statistics, subprocess, sys, tempfile, time
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
import scipy
from scipy import fft, sparse, linalg
from scipy.sparse.linalg import cg

src = Path(__file__).resolve().parent
cases = {"fft":32,"bluestein":8,"spmv":48,"cg":3,"dense":6,"wave":1}
problem = {"fft":"1024 complex","bluestein":"1009 complex","spmv":"4095 x 4095","cg":"127 x 127","dense":"80 x 80","wave":"31 x 2048"}
tol = {"fft":1e-10,"bluestein":1e-10,"spmv":1e-13,"cg":1e-8,"dense":1e-11,"wave":1e-11}

def fixtures(folder):
    rng=np.random.default_rng(927461)
    a=rng.normal(size=(80,80))+np.diag(np.full(80,35.0))
    a[[0,79]]=a[[79,0]]
    vals={"power": rng.normal(size=(1024,2)), "prime": rng.normal(size=(1009,2)),
          "spmv": rng.normal(size=4095), "b":rng.normal(size=127),
          "dense":a,"rhs":rng.normal(size=80)}
    for key,x in vals.items():
        np.savetxt(folder/(key+".csv"),x,fmt="%.17g",delimiter=",")
    return vals

def poisson(n):
    return sparse.diags([-1.,2.,-1.],[-1,0,1],shape=(n,n),format="csr",dtype=np.float64)

def wave():
    n=31
    steps=2048
    dt=1/64
    dx=1/(n+1)
    a=poisson(n)
    u=np.sin(np.pi*dx*(1+np.arange(n)))
    v=np.zeros(n)
    acc=-(a@u)/(dx*dx)
    e0=-.5*dx*(u@acc)
    omega=2*np.sin(np.pi*dx/2)/dx
    y0=u[n//2]
    q=np.empty((steps,4))
    for j in range(steps):
        e=.5*dx*(v@v-u@acc)
        q[j]=j*dt,u[n//2],y0*np.cos(omega*(j*dt)),e/e0-1
        v=v+.5*dt*acc
        u=u+dt*v
        acc=-(a@u)/(dx*dx)
        v=v+.5*dt*acc
    spectrum=np.abs(fft.fft(q[:,1]))**2/steps
    freq=np.argmax(spectrum[:steps//2+1])/(steps*dt)
    return q,(np.max(np.abs(q[:,3])),np.max(np.abs(q[:,1]-q[:,2])),freq)

def standard(x):
    f=x["power"].copy().view(np.complex128).reshape(-1)
    g=x["prime"].copy().view(np.complex128).reshape(-1)
    a=poisson(len(x["b"]))
    p=poisson(len(x["spmv"]))
    def conjugate():
        y,status=cg(a,x["b"],atol=0.,rtol=1e-10,maxiter=3*len(x["b"]))
        assert status==0
        return y,np.linalg.norm(x["b"]-a@y)
    def dense():
        y=linalg.solve(x['dense'],x['rhs'],assume_a='gen')
        return y,np.linalg.norm(x["dense"]@y-x["rhs"])
    return {"fft":lambda:(fft.fft(f),None),"bluestein":lambda:(fft.fft(g),None),
            "spmv":lambda:(p@x['spmv'],None),"cg":conjugate,"dense":dense,"wave":wave}

def reference(x):
    outputs={}
    times={}
    for key,call in standard(x).items():
        value,diag=call()
        n=cases[key]
        start=time.perf_counter_ns()
        for _ in range(n):
            value,diag=call()
        times[key]=(time.perf_counter_ns()-start)*.001/n
        if key=="wave": assert diag[2]==.5
        if key=="cg": assert diag <= np.linalg.norm(x['b'])*1.e-10
        if np.iscomplexobj(value): value=value.view(np.float64).reshape(-1,2)
        outputs[key]=value
    return outputs,times

def measured(exe,tmp,base,ref,repeat=1):
    with tempfile.TemporaryDirectory(dir=tmp) as wd:
        path=Path(wd)
        for name in tmp.glob("*.csv"): shutil.copy(name,path)
        rec=subprocess.run([str(exe),str(repeat)],cwd=path,text=True,capture_output=True)
        if rec.returncode: raise RuntimeError(rec.stdout+rec.stderr)
        rows={};setup={}
        for line in rec.stdout.splitlines():
            key,elapsed,iters,guard=line.split()
            n=int(iters)
            if key.startswith("prepare_"):
                setup[key]=1.e6*float(elapsed)
                continue
            assert key not in rows and n==cases[key]*repeat and np.isfinite(float(guard))
            a=np.loadtxt(path/(key+".out"),delimiter=",")
            assert a.shape==ref[key].shape
            err=float(np.max(np.abs(a-ref[key])))
            assert err <= tol[key],(key,err,tol[key])
            if key=="dense": assert np.linalg.norm(base["dense"]@a-base["rhs"]) < 1e-11
            if key=="cg": assert np.linalg.norm(poisson(127)@a-base["b"]) <= 1e-10*np.linalg.norm(base["b"])
            digest=hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
            rows[key]=(1.e6*float(elapsed)/n,err,digest)
        assert set(rows)==set(cases)
        assert set(setup)=={"prepare_power","prepare_prime"}
        return rows,setup

def system_text(cmd):
    p=subprocess.run(cmd,text=True,capture_output=True)
    return p.stdout.strip().splitlines()[0] if p.returncode==0 and p.stdout else "unavailable"

def run():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--fpp",default=os.getenv("FPP","fpp"))
    parser.add_argument("--runs",type=int,default=10)
    parser.add_argument("--repeat",type=int,default=3)
    args=parser.parse_args()
    assert args.runs>=1 and args.repeat>=1
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    compiler=Path(shutil.which(args.fpp) or args.fpp).resolve()
    assert compiler.is_file(),compiler
    desc={
        "platform":platform.platform(),"CPU":system_text(["sysctl","-n","machdep.cpu.brand_string"]),
        "machine":platform.machine(),"python":platform.python_version(),
        "NumPy":np.__version__,"SciPy":scipy.__version__,
        "fpp":system_text([str(compiler),"--version"]),
        "gfortran":system_text(["gfortran","--version"]),"Flang":system_text(["flang","--version"]),
        "runs":args.runs,"F++ repeat":args.repeat,
        "thread_limits":"OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, VECLIB_MAXIMUM_THREADS, MKL_NUM_THREADS = 1"
    }
    (out/"machine.txt").write_text("".join(f"{k} = {v}\n" for k,v in desc.items()))
    with tempfile.TemporaryDirectory() as t:
        build=Path(t)
        for mode in ["cpu","llvm","debug"]:
            subprocess.run([str(compiler),"build","compare.fplus","--"+mode,"-o",str(build/mode)],cwd=src,check=True)
        data=build/"data";data.mkdir()
        x=fixtures(data)
        ref,_=reference(x)
        measured(build/"debug",data,x,ref)
        raw=[];planning=[]
        with (out/"raw.csv").open('w') as f:
            write=csv.writer(f)
            write.writerow("run mode case microseconds max_abs_difference sha256_fp64".split())
            for i in range(args.runs):
                order=["cpu","llvm","scipy"]
                if i%2: order.reverse()
                order=order[i//2%3:]+order[:i//2%3]
                for mode in order:
                    if mode=="scipy":
                        outref,times=reference(x)
                        values={k:(times[k],float(np.max(np.abs(outref[k]-ref[k]))),
                                   hashlib.sha256(outref[k].tobytes()).hexdigest())for k in cases}
                    else:
                        values,setup=measured(build/mode,data,x,ref,args.repeat)
                        planning.append((i+1,mode,setup["prepare_power"],setup["prepare_prime"]))
                    for k,(us,error,digest) in values.items():
                        assert us>0 and np.isfinite(us)
                        raw.append((mode,k,us,error,digest))
                        write.writerow((i+1,mode,k,us,error,digest))
                    print(f"{i+1:2} {mode:5}", " ".join(f"{a}={b[0]:.3f}" for a,b in values.items()),flush=True)
                    f.flush()
    with (out/"plans.csv").open("w") as f:
        writer=csv.writer(f)
        writer.writerow(["run","mode","fft_setup_us","bluestein_setup_us"])
        writer.writerows(planning)
    with (out/"summary.csv").open("w") as f:
        write=csv.writer(f)
        write.writerow("case size cpu_us llvm_us scipy_us cpu_vs_scipy llvm_vs_scipy max_abs_diff stable_cpu stable_llvm cross_backend_same_bits".split())
        for key in cases:
            median=[statistics.median(r[2] for r in raw if r[:2]==(mode,key)) for mode in ("cpu","llvm","scipy")]
            hashes=[set(r[-1] for r in raw if r[:2]==(mode,key)) for mode in ("cpu","llvm")]
            vals=[r[3] for r in raw if r[1]==key and r[0]!="scipy"]
            write.writerow([key,problem[key],*median,median[-1]/median[0],median[-1]/median[1],max(vals),
                            *[int(len(h)==1) for h in hashes],int(len(hashes[0]|hashes[1])==1)])
    print((out/"summary.csv").read_text())

if __name__=="__main__":
    run()
