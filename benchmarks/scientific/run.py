"""Measure FP64 end-to-end library calls under the protocol in plan.md."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess as sp
from statistics import median,geometric_mean
import sys
import tempfile
import time

ENV={k:"1" for k in ("VECLIB_MAXIMUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS")}
os.environ.update(ENV)
os.environ.setdefault("MACOSX_DEPLOYMENT_TARGET",platform.mac_ver()[0].rsplit(".",1)[0])
import numpy as np
import scipy
from scipy import fft,linalg,sparse
from scipy.sparse.linalg import cg
from scipy.linalg.lapack import dpttrf,dpttrs

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FPP=ROOT/"fpp"
CASES=["mm","fft","prime","spmv","cg","spd","dense","wave"]
TOL=dict(mm=2.e-11,fft=1.e-10,prime=1.e-10,spmv=1.e-13,cg=1.e-8,spd=1.e-8,dense=1.e-11,wave=1.e-11)
SHAPE=dict(mm=(256,256),fft=(1024,2),prime=(1009,2),spmv=(4095,),cg=(127,),spd=(127,),dense=(80,),wave=(2048,4))
CHOICE=dict(mm="apple",fft="apple",prime="apple",spmv="band",cg="band",spd="ldlt",dense="rows",wave="verlet")
GROUPS=dict(matrix=["mm"],fourier=["fft","prime"],sparse=["spmv"],solvers=["cg","spd","dense"],simulation=["wave"])
FPP_METHODS={"mm_apple","mm_ordered","fft_apple","fft_portable","prime_apple","prime_portable",
    "spmv_csr","spmv_band","cg_csr","cg_band","dense_portable","dense_rows","dense_apple",
    "spd_ldlt","spd_apple","wave_portable","wave_verlet"}
NATIVE={"mm_blas","fft_fftw","fft_estimate","fft_vdsp","prime_fftw","prime_estimate",
    "spmv_csr","spmv_sparse","spmv_stencil","cg_csr","cg_stencil",
    "spd_lapack","spd_native","dense_lapack","dense_native","wave_native"}


def dataset(seed):
    rng=np.random.default_rng(seed)
    a=rng.normal(size=(80,80))+np.diag(np.full(80,35.0))
    a[[0,79]]=a[[79,0]]
    return {"power":rng.normal(size=(1024,2)),"prime":rng.normal(size=(1009,2)),
            "spmv":rng.normal(size=4095),"b":rng.normal(size=127),"dense":a,
            "rhs":rng.normal(size=80),"m1":rng.normal(size=(256,256)),"m2":rng.normal(size=(256,256))}


def poisson(n):
    return sparse.diags([-1.,2.,-1.],[-1,0,1],shape=(n,n),format="csr",dtype=np.float64)


def simulate():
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
    q=np.empty((steps,4))
    y0=u[n//2]
    for j in range(steps):
        e=.5*dx*(v@v-u@acc)
        q[j]=j*dt,u[n//2],y0*np.cos(omega*(j*dt)),e/e0-1
        v=v+.5*dt*acc
        u=u+dt*v
        acc=-(a@u)/(dx*dx)
        v=v+.5*dt*acc
    power=np.abs(fft.fft(q[:,1]))**2/steps
    if np.argmax(power[:steps//2+1])!=16 or np.max(np.abs(q[:,3]))>=.001:
        raise ValueError("incorrect reference simulation")
    return q


def science(x):
    b=x["b"]
    p=poisson(len(b))
    matrix=poisson(len(x["spmv"]))
    a=x["dense"]
    level=np.full(len(b),2.)
    off=np.full(len(b)-1,-1.)
    t=time.perf_counter_ns()
    d,e,code=dpttrf(level,off)
    setup=(time.perf_counter_ns()-t)/1.e9
    if code!=0:raise ValueError("DPTTRF")
    power=x["power"].view(np.complex128).reshape(-1)
    prime=x["prime"].view(np.complex128).reshape(-1)
    def iterative():
        y,info=cg(p,b,atol=0.,rtol=1.e-10,maxiter=3*len(b))
        if info!=0 or np.linalg.norm(p@y-b)>1.e-10*np.linalg.norm(b):raise ValueError("CG")
        return y
    def positive():
        y,info=dpttrs(d,e,b.copy().reshape(-1,1),overwrite_b=1)
        y=y.reshape(-1)
        if info!=0 or np.linalg.norm(p@y-b)>1.e-10*np.linalg.norm(b):raise ValueError("DPTTRS")
        return y
    def dense():
        y=linalg.solve(a,x["rhs"],assume_a="gen")
        if np.linalg.norm(a@y-x["rhs"])>1.e-10:raise ValueError("DGESV")
        return y
    jobs=dict(fft=lambda:fft.fft(power).view(np.float64).reshape(-1,2),
              prime=lambda:fft.fft(prime).view(np.float64).reshape(-1,2),
              spmv=lambda:matrix@x["spmv"],spd=positive,cg=iterative,dense=dense,wave=simulate,
              mm=lambda:x["m1"]@x["m2"])
    return jobs,setup


def scipy_process(repeats):
    data={k:np.loadtxt(k+".csv",delimiter=",") for k in dataset(0)}
    jobs,setup=science(data)
    print("setup_spd",setup)
    inner=dict(fft=64,prime=16,spmv=64,cg=1,spd=32,dense=8,wave=1,mm=4)
    for case,fn in jobs.items():
        t=time.perf_counter_ns()
        result=fn()
        first=(time.perf_counter_ns()-t)/1.e9
        n=repeats*inner[case]
        checksum=0.
        t=time.perf_counter_ns()
        for i in range(n):
            result=fn()
            checksum+=float(result.flat[0])
        print(case+"_scipy",first,(time.perf_counter_ns()-t)/1.e9,n,checksum)
        np.savetxt(case+"_scipy.out",result,fmt="%.17g",delimiter=",")


def build(directory,fftw,engines):
    directory.mkdir(parents=True,exist_ok=False)
    tool=directory/"driver.fplus"
    shutil.copy2(HERE/"driver.fplus",tool)
    shutil.copy2(ROOT/"examples/science/vibration.fplus",directory/"vibration.fplus")
    flags=["-O3","-fno-fast-math","-ffp-contract=off","-mcpu=native"]
    fc=os.environ.get("FC","gfortran")
    cxx=os.environ.get("CXX","clang++")
    sp.run([fc,"-std=f2018","-frecursive",*flags,"-c",HERE/"reference.f90","-J",directory,"-o",directory/"ref.o"],check=True)
    lib=fftw/"lib/libfftw3.a"
    if not lib.is_file():raise ValueError("supply --fftw PREFIX containing include/fftw3.h and lib/libfftw3.a")
    sp.run([cxx,"-std=c++17",*flags,"-I",fftw/"include","-c",HERE/"reference.cpp","-o",directory/"cpp.o"],check=True)
    sp.run([fc,directory/"ref.o",directory/"cpp.o",lib,"-lc++","-framework","Accelerate","-o",directory/"native"],check=True)
    for mode in engines:
        sp.run([FPP,"build",tool,"--"+mode,"--science","--accelerate","-o",directory/mode],check=True,timeout=300)
    print("BUILT",*engines,flush=True)


def table(path,records):
    if not records:raise ValueError("empty results")
    with path.open("w",newline="")as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def calculate(trial,seed,folder,directory,mode,repeats,ref):
    folder.mkdir()
    for p in folder.parent.glob("*.csv"):
        os.link(p,folder/p.name)
    command=[directory/mode,str(repeats)]
    if mode=="scipy":command=[sys.executable,Path(__file__).resolve(),"worker",str(repeats)]
    t0=time.perf_counter_ns()
    proc=sp.run(command,cwd=folder,text=True,capture_output=True,timeout=300)
    wall=(time.perf_counter_ns()-t0)/1.e9
    if proc.returncode:raise RuntimeError((mode,proc.stdout[-700:],proc.stderr[-1000:]))
    rows=[];plans=[]
    # List-directed output may wrap a record across lines with Flang.
    tokens=iter(proc.stdout.split())
    for key in tokens:
        values=[next(tokens)for _ in range(1 if key.startswith("setup_") else 4)]
        if key.startswith("setup_"):
            plans.append(dict(trial=trial,engine=mode,name=key[6:],setup_s=float(values[0])))
            continue
        tag,method=key.split("_",1)
        first,elapsed,count,checksum=map(float,values)
        if min(elapsed,count)<=0 or not all(map(math.isfinite,[first,elapsed,count,checksum])):
            raise ValueError((mode,key,values))
        y=np.loadtxt(folder/(key+".out"),delimiter=",").reshape(SHAPE[tag])
        delta=float(np.abs(y-ref[tag]).max())
        valid=math.isfinite(delta) and delta<=TOL[tag]
        rows.append(dict(trial=trial,seed=seed,case=tag,engine=mode,method=method,first_us=first*1.e6,
                     each_us=elapsed*1.e6/count,repetitions=int(count),checksum=checksum,max_abs=delta,
                     count=y.size,verified=int(valid),sha256=hashlib.sha256(y.tobytes()).hexdigest()))
    expected=FPP_METHODS if mode not in ("native","scipy") else NATIVE if mode=="native" else {c+"_scipy"for c in CASES}
    found=[r["case"]+"_"+r["method"]for r in rows]
    if len(found)!=len(expected) or set(found)!=expected:raise ValueError((mode,expected.symmetric_difference(found)))
    return rows,plans,dict(trial=trial,engine=mode,wall_s=wall)


def scores(all_rows,engines,output):
    totals=[];paired=[]
    for t in sorted({r["trial"]for r in all_rows}):
        for detail in ("general","stencil"):
            for mode in engines:
                ratios={}
                for case in CASES:
                    rows=[r for r in all_rows if r["trial"]==t and r["case"]==case and r["verified"]]
                    eligible=[r for r in rows if r["engine"] in ("native","scipy") and
                              (detail=="stencil" or r["method"]!="stencil")]
                    fastest=min(eligible,key=lambda r:r["each_us"])
                    selected=next(r for r in rows if r["engine"]==mode and r["method"]==CHOICE[case])
                    ratios[case]=fastest["each_us"]/selected["each_us"]
                    paired.append(dict(trial=t,comparison=detail,engine=mode,case=case,reference=fastest["engine"]+"-"+fastest["method"],
                        candidate=CHOICE[case],reference_us=fastest["each_us"],candidate_us=selected["each_us"],ratio=ratios[case]))
                groups={k:geometric_mean(ratios[tag]for tag in names)for k,names in GROUPS.items()}
                totals.append(dict(trial=t,comparison=detail,engine=mode,**groups,overall=geometric_mean(groups.values())))
    table(output/"paired.csv",paired)
    table(output/"groups.csv",totals)
    summary=[]
    for detail in ("general","stencil"):
        for mode in engines:
            samples=[r for r in totals if r["comparison"]==detail and r["engine"]==mode]
            for name in [*GROUPS,"overall"]:
                values=sorted(r[name]for r in samples)
                lo,hi=(values[1],values[8]) if len(values)==10 else ("","")
                summary.append(dict(comparison=detail,engine=mode,group=name,trials=len(values),median=median(values),
                                    order2=lo,order9=hi,worst=min(values),best=max(values)))
                print(detail,mode,name,round(median(values),4),flush=True)
    table(output/"summary.csv",summary)


def run(build_dir,out,engines,fftw,runs,repeats,start):
    out.mkdir(parents=True,exist_ok=False)
    rows=[];plans=[];wall=[];hashes=[]
    meta=dict(platform=platform.platform(),chip=sp.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip(),
              environment=ENV,versions={key:sp.check_output([key,"--version"],text=True).splitlines()[0]for key in
                                        ["gfortran","clang++","flang"]},python=platform.python_version(),numpy=np.__version__,
              scipy=scipy.__version__,fftw=hashlib.sha256((fftw/"lib/libfftw3.a").read_bytes()).hexdigest(),
              engines=engines,runs=runs,repeat=repeats,start=start,comparisons=CHOICE,limits=TOL,
              executables={exe:hashlib.sha256((build_dir/exe).read_bytes()).hexdigest()for exe in ["native",*engines]},
              sources={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                       for name in ["driver.fplus","reference.f90","reference.cpp","run.py","plan.md"]})
    (out/"environment.json").write_text(json.dumps(meta,indent=2)+"\n")
    for trial in range(1,runs+1):
        seed=start+trial-1
        x=dataset(seed)
        for name,y in x.items():
            hashes.append(dict(seed=seed,name=name,count=y.size,sha256=hashlib.sha256(y.tobytes()).hexdigest()))
        table(out/"inputs.csv",hashes)
        jobs,_=science(x)
        ref={key:fn()for key,fn in jobs.items()}
        order=["native","scipy",*engines]
        random.Random(731+(trial-1)//2).shuffle(order)
        if trial%2==0:order.reverse()
        with tempfile.TemporaryDirectory(prefix="fpp science ")as temp:
            folder=Path(temp)
            for k,v in x.items():np.savetxt(folder/(k+".csv"),v,fmt="%.17g",delimiter=",")
            for mode in order:
                data,setup,elapsed=calculate(trial,seed,folder/mode,build_dir,mode,repeats,ref)
                rows.extend(data);plans.extend(setup);wall.append(elapsed)
                table(out/"raw.csv",rows)
                table(out/"setup.csv",plans)
                table(out/"process.csv",wall)
                invalid=[r for r in data if not r["verified"]]
                print(trial,mode,"outputs",sum(r["count"]for r in data),"invalid",len(invalid),flush=True)
                if invalid:raise ValueError(invalid)
    if "cpu" in engines and "llvm" in engines:
        def outputs(engine):
            return {(r["trial"],r["case"],r["method"]):r["sha256"]for r in rows if r["engine"]==engine}
        left,right=outputs("cpu"),outputs("llvm")
        delta=[key for key in left if left[key]!=right[key]]
        print("matching GNU/LLVM arrays",len(left)-len(delta),"/",len(left),flush=True)
        if delta:raise ValueError(("cross-backend differences",delta))
    scores(rows,engines,out)


def main():
    if sys.argv[1:2]==["worker"]:
        scipy_process(int(sys.argv[2]))
        return
    ap=argparse.ArgumentParser()
    ap.add_argument("build_dir",type=Path)
    ap.add_argument("output",type=Path,nargs="?")
    ap.add_argument("--fftw",type=Path,required=True)
    ap.add_argument("--modes",default="cpu,llvm")
    ap.add_argument("--runs",type=int,default=10)
    ap.add_argument("--repeat",type=int,default=96)
    ap.add_argument("--start",type=int,default=930001)
    ap.add_argument("--built",action="store_true")
    args=ap.parse_args()
    engines=args.modes.split(",")
    if any(m not in {"cpu","llvm","debug"} for m in engines)or min(args.runs,args.repeat)<1 or args.repeat>10000:
        ap.error("invalid mode or repetitions")
    build_dir=args.build_dir.resolve()
    if not args.built:build(build_dir,args.fftw.resolve(),engines)
    if args.output:
        run(build_dir,args.output.resolve(),engines,args.fftw.resolve(),args.runs,args.repeat,args.start)


if __name__=="__main__":
    main()
