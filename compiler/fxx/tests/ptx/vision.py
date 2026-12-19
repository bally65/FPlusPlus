"""Run the complete F++ classifier through a *host-only* CUDA driver fixture.

The IR still contains the real block indexing, guards and math. There is no
PTX or CUBIN execution in this test. Use examples/cuda/vision/device.sh to
run a native Driver API comparison separately on supported NVIDIA hardware.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess as sp
from tempfile import TemporaryDirectory

TESTS=Path(__file__).resolve().parent
ROOT=TESTS.parents[3]
DEMO=ROOT/"examples/cuda/vision"
FPP=ROOT/"fpp"
WIDTHS=[32,48,64,96,128,160,192,224,256,512]
ARCHES=(70,75,80,86,89,90,100,120)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def command(cmd,folder):
    p=sp.run(cmd,cwd=folder,capture_output=True,timeout=330)
    if p.returncode:raise RuntimeError((cmd,p.stderr[-1300:]))
    return p.stdout.decode("utf-8")


def check(condition,problem):
    if not condition:raise ValueError(problem)


def ptx(index,arch,file):
    source=DEMO/f"layer{index}.fplus"
    command([FPP,"ptx",source,"--target",f"sm_{arch}","-o",file],file.parent)
    asm=file.read_text()
    check(f".target sm_{arch}" in asm and ".visible .entry fplus(" in asm, "wrong PTX target")
    check("fma." not in asm and ".approx." not in asm and "st.global" in asm,"unexpected math flags")
    check(len(re.findall(r"\.param\s+\.u64\s+\.ptr",asm))==4,"kernel ABI")
    return sha(file.read_bytes())


def prepare(d):
    evidence={}
    objects=[]
    fc=os.getenv("FC","gfortran")
    cc=os.getenv("CC","clang")
    flags=["-std=f2018","-O2","-ffp-contract=off","-fno-fast-math","-fcheck=all","-ftrapv","-J",d]
    for i,n in enumerate([512,256,10],1):
        kernel=f"layer{i}"
        source=DEMO/(kernel+".fplus")
        emitted=command([FPP,"nvvm",source],d)
        check(emitted.count("define ptx_kernel void @fplus(")==1,kernel)
        check("icmp ult i64 %i, "+str(100*n)+"\n" in emitted,"guard")
        check("%shifted = fadd float %total, %bias" in emitted,"bias")
        check(("%active = call float" in emitted)==(i<3),"activation")
        raw,r1=re.subn(r'^target triple = .*\n|^declare i32 @llvm\.nvvm.*\n','',emitted,flags=re.M)
        raw,r2=re.subn(r'^  %(lane|block|size) = call i32 @llvm\.nvvm.*\n','',raw,flags=re.M)
        raw=raw.replace("define ptx_kernel void @fplus(",
                        f"define void @{kernel}_thread(i32 %lane, i32 %block, i32 %size, ")
        check((r1,r2)==(4,3) and "llvm.nvvm" not in raw,"unexpected device intrinsic")
        file=d/(kernel+".ll")
        target=d/(kernel+".o")
        file.write_text(raw)
        command([cc,"-Wno-override-module","-O3","-ffp-contract=off","-fno-fast-math","-c",file,"-o",target],d)
        objects.append(target)
        evidence[kernel]=dict(source=sha(source.read_bytes()),nvvm=sha(emitted.encode()),
                              host_ir=sha(file.read_bytes()),ptx_sm80=ptx(i,80,d/(kernel+".ptx")))
    # Check the native translation unit too. A real device run must omit
    # FPP_CPU_TRACE, omit the host fixture, and link to the installed libcuda.
    driver=DEMO.parent/"driver.f90"
    command([fc,*flags,"-c",driver,"-o",d/"driver.o"],d)
    command([fc,*flags,"-I",d,"-c",DEMO/"compare.F90","-o",d/"real-application.o"],d)
    command([fc,*flags,"-I",d,"-DFPP_CPU_TRACE",TESTS/"host_driver.f90",DEMO/"compare.F90",
             d/"driver.o",*objects,"-o",d/"verify"],d)
    return evidence


def verify(d,model,data,repeats,out):
    real=model is not None
    n=10000 if real else 1000
    info=dict(backend="host-only thread IR",gpu_execution=False,network=[784,512,256,10],
              unique_inputs=n,kind="MNIST" if real else "synthetic",batch=100,
              trials=repeats,hardware=platform.machine(),macos=platform.mac_ver()[0],
              kernels=prepare(d))
    args=[d/"verify",d]
    if real:
        args.extend([model,data])
        info["model_sha256"]=sha((model/"vision.bin").read_bytes())
        info["images_sha256"]=sha((data/"images").read_bytes())
        info["labels_sha256"]=sha((data/"labels").read_bytes())
    rows=[]
    totals=set()
    for run in range(repeats):
        p=sp.run(args,env={**os.environ,"FPP_CUDA_ROTATION":str(run)},cwd=d,
                 text=True,capture_output=True,timeout=300)
        if p.returncode:raise RuntimeError((run,p.stdout[:800],p.stderr[-1200:]))
        check(p.stdout.startswith("BACKEND host verification"),"unexpected backend")
        check("PASS optional hidden copies disabled" in p.stdout,"missing readback test")
        if not real:check("PASS 49 failure positions" in p.stdout,"missing cleanup cases")
        lines=p.stdout.splitlines()
        labels=next(s[8:]for s in lines if s.startswith("CLASSES "))
        check(len(labels)==n and set(labels)<=set("0123456789"),"invalid classes")
        digest=sha(labels.encode())
        records=[list(map(int,s.split()[1:]))for s in lines if s.startswith("SLICE ")]
        check(len(records)==10,"missing group")
        correct=0
        for i,(part,width,images,values,incorrect,hits) in enumerate(records):
            check(part==i+1 and width==WIDTHS[(i+run)%10], (part,width))
            check(not incorrect and images==n//10 and values==images*778 and 0<=hits<=images,"bad output")
            correct+=hits
            rows.append(dict(run=run+1,group=part,threads=width,images=images,compared_fp32=values,
                        different_bits=incorrect,correct_labels=hits if real else "",all_classes_sha256=digest))
        check(f"TOTAL {n} {n*778} {correct}" in lines,"run totals")
        totals.add((digest,correct))
        print("PASS host-only",run+1,n,"images",n*778,"FP32 outputs",digest,flush=True)
    check(len(totals)==1,"non-reproducible predictions")
    info["classes_sha256"],correct=totals.pop()
    info["correct"]=correct if real else None
    info["fp32_comparisons"]=n*778*repeats
    info["bit_mismatches"]=0
    if real:
        public=ROOT/"benchmarks/results/ai/heterogeneous/wide/trace/runs.csv"
        with public.open(newline="") as f:
            previous={s["labels_sha256"]for s in csv.DictReader(f)}
        info["matches_wide_m5_labels"]=previous=={info["classes_sha256"]}
    if out:
        out.mkdir(parents=True,exist_ok=False)
        (out/"result.json").write_text(json.dumps(info,indent=2)+"\n")
        with (out/"trials.csv").open("x",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            w.writeheader();w.writerows(rows)
    if real:print("correct",correct,"of",n,"same labels as M5",info["matches_wide_m5_labels"])
    else:print("PASS 49 failure positions, bounds, release order and single readback")
    print("PASS",info["fp32_comparisons"],"bit comparisons. No NVIDIA hardware result.")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--model",type=Path)
    ap.add_argument("--data",type=Path)
    ap.add_argument("--runs",type=int,default=1)
    ap.add_argument("--results",type=Path)
    ap.add_argument("--ptx",type=Path,help="create a new directory with layer sources for all eight targets")
    opt=ap.parse_args()
    if (opt.model is None)!=(opt.data is None) or not 1<=opt.runs<=10:ap.error("supply both paths and use 1 to 10 runs")
    if opt.ptx:
        opt.ptx.mkdir(exist_ok=False)
        for arch in ARCHES:
            for i in (1,2,3):
                path=opt.ptx.resolve()/f"{arch}_layer{i}.ptx"
                print("PTX",path.name,ptx(i,arch,path))
    with TemporaryDirectory(prefix="Fpp classifier ")as directory:
        verify(Path(directory),opt.model.resolve() if opt.model else None,opt.data.resolve() if opt.data else None,
               opt.runs,opt.results)
