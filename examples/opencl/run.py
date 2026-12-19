"""Regenerate the fixed affine kernels, compile alternative targets or test a real GPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess as sp
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
VISION=ROOT/"examples/cuda/vision"
REUSE="e7953161a6ee7b89be1b05d0dfe1bdbc69080d5840e57137222d7c60a1e811cb"
CLASSES="a197d0adfccaf0627f0a8abd0282d39191ab76b265fde180478f43de458a993f"
WIDTHS=[32,48,64,96,128,160,192,224,256,512]
SEED=421575


def sha(data):
    return hashlib.sha256(data).hexdigest()


def output(*args,directory):
    return sp.check_output(list(map(str,args)),cwd=directory,text=True,timeout=240)


def generate(d):
    fixture=(VISION/"reuse.F90").read_bytes()
    if sha(fixture)!=REUSE:
        raise ValueError("review the shared synthetic reference first")
    # Retain just the original initialization, CPU reference and bit comparator.
    source=fixture.decode().split("  integer(c_int) function run_requests()",1)[0]
    source=source.replace("  use fpp_cuda, only: infer_mnist\n","")
    if source.count("\ncontains\n")!=1:
        raise ValueError("unexpected input module structure")
    source=source.replace("\ncontains\n","\n  target :: x,w1,w2,w3,b1,b2,b3,h1,h2,scores\ncontains\n")
    (d/"inputs.f90").write_text(source+"end module\n")
    files={}
    for i in range(1,4):
        code=VISION/f"layer{i}.fplus"
        kernel=d/f"layer{i}.cl"
        output(ROOT/"fpp","opencl",code,"--deny-unsafe","-o",kernel,directory=d)
        if "#pragma OPENCL FP_CONTRACT OFF" not in kernel.read_text():
            raise ValueError("missing FP mode")
        files[code.name]=sha(code.read_bytes())
        files[kernel.name]=sha(kernel.read_bytes())
    for name in ("map","matrix64","affine64"):
        result=sp.run([ROOT/"fpp","opencl",ROOT/("compiler/fxx/tests/ptx/"+name+".fplus")],
                      capture_output=True,text=True,timeout=90)
        if result.returncode!=1 or "[FPP1801]" not in result.stderr:
            raise ValueError((name,result.stderr))
    return files


def targets(d):
    llvm=Path(os.environ.get("LLVM_BIN","/opt/homebrew/opt/llvm/bin"))
    results={"gpu_execution":False,
             "clang":output(llvm/"clang","--version",directory=d).splitlines()[0],
             "validator":output("spirv-val","--version",directory=d).splitlines()[0],"objects":[]}
    for i in range(1,4):
        src=f"layer{i}.cl"
        base=[llvm/"clang","-Werror","-x","cl","-cl-std=CL1.2","-ffp-contract=off","-O2","-c",src]
        output(*base,"-target","spirv64-unknown-unknown","-o","module.spv",directory=d)
        output("spirv-val","module.spv",directory=d)
        text=output("spirv-dis","module.spv",directory=d)
        if not all(x in text for x in ('OpEntryPoint Kernel %fplus "fplus"','OpExecutionMode %fplus ContractionOff')):
            raise ValueError("missing entry or explicit rounding contract")
        output(*base,"--target=amdgcn-amd-amdhsa","-mcpu=gfx1100","-nogpulib","-o","amd.o",directory=d)
        report=output(llvm/"llvm-readobj","-h","amd.o",directory=d)
        symbols=output(llvm/"llvm-nm","amd.o",directory=d)
        if "EF_AMDGPU_MACH_AMDGCN_GFX1100" not in report or " T fplus" not in symbols:
            raise ValueError("wrong AMD compilation target")
        results["objects"].append({"source":src,"spirv_sha256":sha((d/"module.spv").read_bytes()),
            "amd_gfx1100_sha256":sha((d/"amd.o").read_bytes()),
            "amd_undefined":[s.split()[-1] for s in symbols.splitlines() if " U " in s]})
    return results


def schedule():
    widths=WIDTHS.copy()
    random.Random(SEED).shuffle(widths)
    # Balanced first positions within the fixed ten paired blocks.
    for i,w in enumerate(widths):
        for mode in (("queued","blocking") if i%2 else ("blocking","queued")):
            yield w,mode


def measure(d):
    fc=os.environ.get("FC","gfortran")
    libs=["-framework","OpenCL"] if platform.system()=="Darwin" else ["-lOpenCL"]
    output(fc,"-std=f2018","-O3","-fno-fast-math","-ffp-contract=off","-fcheck=bounds",
           HERE/"api.f90","inputs.f90",HERE/"validate.f90",*libs,"-o","measure",directory=d)
    samples=[]
    for width,mode in schedule():
        start=time.perf_counter_ns()
        log=output(d/"measure",".",width,mode,directory=d).splitlines()
        wall=time.perf_counter_ns()-start
        if len(log)!=38 or log[5]!="DIFF 0 0 0" or not log[-1].startswith("CLASSES "):
            raise RuntimeError(log[:7])
        if sha(log[-1][8:].encode())!=CLASSES:
            raise RuntimeError("classification differs")
        device={k:v.strip() for k,v in (line.split(" ",1) for line in log[:4])}
        if samples and device!=samples[0]["device"]:
            raise RuntimeError("device changed")
        limits=list(map(int,log[4].split()[1:]))
        if len(limits)!=6 or limits[0]!=width or min(limits)<1:
            raise ValueError("invalid work group limits")
        host=list(map(int,log[6].split()[1:]))
        events=[list(map(int,line.split()[1:]))for line in log[7:-1]]
        if (len(host)!=6 or host[5]!=int(mode=="blocking") or host[0]!=min(limits) or host[1]<=0 or min(host[2:])<0 or host[4]<=sum(host[2:4]) or
            [r[:2] for r in events]!=[[b,l] for b in range(1,11)for l in (1,2,3)] or
            any(not 0<=r[2]<r[3] for r in events)):
            raise ValueError("invalid event data")
        samples.append({"device":device,"mode":mode,"requested":width,"limits":limits[1:],"work_group":host[0],"rate":host[1],"setup_ticks":host[2],
                        "parameters_ticks":host[3],"end_to_end_ticks":host[4],"process_ns":wall,
                        "events_ns":events,"fp32":778000,"mismatches":[0,0,0],"classes_sha256":CLASSES})
        print("PASS",device["GPU"],mode,width,"->",host[0],"778000 values, 30 GPU events",flush=True)
    return {"compiler":output(fc,"--version",directory=d).splitlines()[0],"records":samples}


def summarize(data):
    rows=data["records"]
    if [(r["requested"],r["mode"]) for r in rows]!=list(schedule()):
        raise ValueError("schedule")
    for row in rows:
        if row["work_group"]!=min(row["requested"],*row["limits"]) or row["work_group"]<=0:
            raise ValueError("unreported change to requested width")
        if row["fp32"]!=778000 or row["mismatches"]!=[0]*3 or row["classes_sha256"]!=CLASSES:
            raise ValueError("comparison")
        if row["rate"]<=0 or not row["device"]["GPU"] or row["device"]!=rows[0]["device"]:
            raise ValueError("observation")
        if [e[:2]for e in row["events_ns"]]!=[[b,l]for b in range(1,11)for l in (1,2,3)]:
            raise ValueError("event order")
        if any(len(e)!=4 or not 0<=e[2]<e[3] for e in row["events_ns"]):
            raise ValueError("event span")
        if not (0<row["setup_ticks"]<=row["end_to_end_ticks"] and row["parameters_ticks"]>=0 and
                row["process_ns"]>=1e9*row["end_to_end_ticks"]/row["rate"]):
            raise ValueError("invalid clocks")
    result={"values":sum(r["fp32"]for r in rows),"events":sum(len(r["events_ns"])for r in rows)}
    elapsed=[]
    for mode in ("blocking","queued"):
        chosen=[r for r in rows if r["mode"]==mode]
        def median(key):
            return statistics.median(r[key]*1000/r["rate"] for r in chosen)
        device=[sum(e[3]-e[2] for e in r["events_ns"])/1e6 for r in chosen]
        result[mode]={"adjusted":sum(r["requested"]!=r["work_group"]for r in chosen),
                      "setup_ms":median("setup_ticks"),"params_submit_ms":median("parameters_ticks"),
                      "event_sum_ms":statistics.median(device),"end_to_end_ms":median("end_to_end_ticks"),
                      "full_process_ms":statistics.median(r["process_ns"]/1e6 for r in chosen)}
        elapsed.append([r["end_to_end_ticks"]/r["rate"]for r in chosen])
    paired=sorted(x/y for x,y in zip(*elapsed))
    result["blocking_over_queued"]=[min(paired),paired[1],statistics.median(paired),paired[-2],max(paired)]
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gpu",action="store_true",help="require a physical GPU selected through OpenCL")
    p.add_argument("--compile-targets",action="store_true",help="LLVM and SPIRV-Tools are required")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if not (args.gpu or args.compile_targets):
        data=json.loads(args.out.read_bytes())
        if summarize(data)!=data["summary"]:
            raise ValueError("changed OpenCL summary")
    else:
        with tempfile.TemporaryDirectory(prefix="fpp-opencl-") as tmp:
            folder=Path(tmp)
            data={"kernels":generate(folder),"reference":REUSE}
            if args.compile_targets:
                data["cross"]=targets(folder)
            if args.gpu:
                data.update(measure(folder))
                data["summary"]=summarize(data)
        with args.out.open("x") as out:
            json.dump(data,out,indent=2)
            out.write("\n")
    print(data.get("summary","compile only"))
