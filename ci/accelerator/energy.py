"""Capture FP32 equality, end-to-end latency, NVML counters and CUDA traces."""
import argparse
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import sys
import tempfile
import zlib

from check import DIGEST, HERE, capture, execute, read_kit, require
from reuse import CLASSES, SIGNATURES, source

PTX = [
    "308d6b27e667477318f5ba7b240da0347d5bc2b9e38c95c353087e1a2ef74105",
    "eb17e0aea8e6693ec35b185b4dedc85b07f72cd7bd99b2b3cbd1ed466c850acd",
    "07a2805b0555fddbba3f1b20e5271c151e91a9318d55fa85e5d3ad4ab10682f1",
]
METHODS = ["split","retained","batch"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def collect_lines(text):
    lines=text.splitlines()
    require(len(lines)==164,"incomplete run")
    samples=[]
    for i in range(0,len(lines),2):
        fields=lines[i].split()
        require(fields[0]=="ENERGY" and len(fields)==16,"invalid record")
        require(lines[i+1].startswith("CLASSES ") and sha(lines[i+1][8:].encode())==CLASSES,"class sequence")
        data=list(map(int,fields[1:]))
        if not i:
            start,initial=data[6],data[10]
        data[6]-=start
        data[7]-=start
        if initial>=0 and min(data[10:12])>=0:
            data[10]-=initial
            data[11]-=initial
        samples.append(data)
    return samples


def verify(data,require_traces=True):
    require(data["source"]==DIGEST and data["files"]==SIGNATURES,"host identity")
    require(data["ptx_sha256"]==PTX and data["device"]["target"]=="sm_75","kernel identity")
    require(data["classes_sha256"]==CLASSES and data["precision"]=="binary32","precision")
    require("T4" in data["device"]["device"] and data["device"]["driver_api_version"]>=11000,"T4 identity")
    require(data["energy_source_sha256"]==sha((HERE/"energy.F90").read_bytes()),"Fortran source")
    require(len(data["raw"])==82,"expected warm-up and 81 requests")
    last=0
    result={}
    for j,record in enumerate(data["raw"]):
        require(len(record)==15 and all(type(v)is int for v in record),"record schema")
        trial,slot,mode,width,rep,calls,begin,end,inside,rate,e0,e1,p0,p1,errors=record
        if j==0:
            require(record[:6]==[0,1,2,64,1,1],"warm-up")
        else:
            i=(j-1)//9
            pos=(j-1)//3%3
            expected_mode=(pos+i//3)%3
            require(record[:6]==[i+1,pos+1,expected_mode,(64,128,256)[i%3],(j-1)%3+1,
                                 (10,10,1)[expected_mode]],"schedule")
        require(last<=begin<end and rate>0 and 0<inside<=end-begin and errors==0,"timing or comparison")
        require(e0==e1==-1 or 0<=e0<=e1,"energy counter")
        require(all(p==-1 or 0<p<=300000 for p in (p0,p1)),"power counter")
        last=end
    for idx,name in enumerate(METHODS):
        selected=[r for r in data["raw"][1:] if r[2]==idx]
        require(len(selected)==27,"submission count")
        duration=[(row[7]-row[6])/row[9] for row in selected]
        energy=[(row[11]-row[10])/1000 for row in selected if 0<=row[10]<row[11]]
        result[name]={"runs":len(duration),"median_ms_per_1000":median(duration)*1000,
                      "throughput_items_s":len(duration)*1000/sum(duration),
                      "positive_energy_deltas":len(energy),"median_board_j_per_1000":None,
                      "board_j_per_1000":None,"mean_board_w":None}
        if len(energy)==len(duration):
            result[name].update(median_board_j_per_1000=median(energy),
                                board_j_per_1000=sum(energy)/len(energy),
                                mean_board_w=sum(energy)/sum(duration))
    widths=[32,128,48,64,96,128,160,192,224,256,512]
    shapes=[[(n+w-1)//w,w] for w in widths for n in (51200,25600,1000)]
    for name in ("events","activities"):
        records=data[name]
        if not require_traces and not records:
            continue
        require([r[:2] for r in records]==shapes,name+" geometry")
        for r in records:
            require((len(r)==3 and r[2]>0) if name=="events" else (len(r)==4 and 0<=r[2]<r[3]),name)
    return result


def driver_library(soname,symbol):
    # A GPU container can mount the driver via the dynamic loader's search
    # path without putting it in the host cache. Resolve the actual symbol.
    class Info(ctypes.Structure):
        _fields_=[("path",ctypes.c_char_p),("base",ctypes.c_void_p),
                  ("symbol",ctypes.c_char_p),("address",ctypes.c_void_p)]
    info=Info()
    fn=ctypes.CDLL(None).dladdr
    fn.argtypes=[ctypes.c_void_p,ctypes.POINTER(Info)]
    fn.restype=ctypes.c_int
    provider=ctypes.CDLL(soname)
    require(fn(ctypes.cast(getattr(provider,symbol),ctypes.c_void_p),ctypes.byref(info))>0 and info.path,
            "cannot locate "+soname)
    source_path=Path(os.fsdecode(info.path)).resolve(strict=True)
    require(source_path.is_file() and "stubs" not in source_path.parts,"invalid driver library")
    return source_path


def collect(work,kit_file,compile_only):
    home,kit,hashes=read_kit(work,kit_file)
    for name in SIGNATURES:
        source(name)
    require([hashes["ptx/sm_75/layer"+str(i)+".ptx"] for i in range(1,4)]==PTX,"release PTX")
    (home/"driver.f90").write_bytes(source("driver.f90").read_bytes())
    code=source("reuse.F90").read_text()
    require(code.count("\nprogram compare_contexts\n")==1,"reuse source changed")
    (work/"reuse_work.F90").write_text(code.split("\nprogram compare_contexts\n")[0]+"\n")
    fc=os.getenv("FC","gfortran")
    if not compile_only:
        require(sys.platform=="linux","a Linux T4 is required")
        device=execute(["nvidia-smi","--query-gpu=name,driver_version,compute_cap","--format=csv,noheader"],work)
        require(len(device.splitlines())==1 and "T4" in device,"select one T4")
        print("GPU",device.strip(),flush=True)
        for filename,symbol in (("libcuda","cuInit"),("libnvidia-ml","nvmlInit_v2")):
            installed=driver_library(filename+".so.1",symbol)
            (work/(filename+".so")).symlink_to(installed)
            print("Driver",filename,installed.name,flush=True)
        os.environ["LIBRARY_PATH"]=str(work)+":"+os.environ.get("LIBRARY_PATH","")
    kit.compile_sources(home,work,fc)
    cmd=[fc,"-O3","-std=f2018","-ffp-contract=off","-fno-fast-math","-J",work,"-I",home,
         "-c",work/"reuse_work.F90",HERE/"energy.F90"]
    execute(cmd,work)
    if compile_only:
        print("PASS compiled the telemetry host and checked the three target PTX hashes. No GPU was used.")
        return
    execute([fc,"driver.o","info.o","-lcuda","-o","info"],work)
    meta=kit.parse_device(execute([work/"info"],work))
    require(meta["target"]=="sm_75" and "T4" in meta["device"],"wrong accelerator")
    toolkit=execute(["/usr/local/cuda/bin/nvcc","--version"],work).splitlines()[-1] if Path("/usr/local/cuda/bin/nvcc").exists() else "unavailable"
    result={"toolkit":toolkit,"source":DIGEST,"files":SIGNATURES,"ptx_sha256":PTX,"classes_sha256":CLASSES,
            "gpu":device.strip(),"device":meta,"compiler":execute([fc,"--version"],work).splitlines()[0],
            "energy_source_sha256":sha((HERE/"energy.F90").read_bytes()),"precision":"binary32"}
    for trace,activity in [("events",False),("activities",True)]:
        try:
            result[trace]=capture(home,kit,work,fc,meta["target"],activity)
            print("PASS",trace,len(result[trace]),flush=True)
        except Exception as exc:
            result[trace]=[]
            print("Trace unavailable",trace,str(exc)[:280],flush=True)
    execute([fc,"driver.o","reuse_work.o","energy.o","-lcuda","-lnvidia-ml","-o","energy"],work)
    raw=execute([work/"energy",home/"ptx/sm_75"],work,timeout=230)
    result["raw"]=collect_lines(raw)
    print("PASS energy workload",json.dumps(verify(result,False),sort_keys=True),flush=True)
    blob=json.dumps(result,separators=(",",":"),sort_keys=True).encode()
    encoded=base64.b64encode(zlib.compress(blob,9)).decode()
    print("RECORD_SHA256",sha(blob))
    print("FPP14_BEGIN")
    for idx in range(0,len(encoded),100):
        print(encoded[idx:idx+100])
    print("FPP14_END",flush=True)
    verify(result)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kit",type=Path)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--device",action="store_true")
    group.add_argument("--compile-only",action="store_true")
    group.add_argument("--verify",type=Path)
    args=ap.parse_args()
    if args.verify:
        print(json.dumps(verify(json.loads(args.verify.read_bytes())),indent=2))
    else:
        with tempfile.TemporaryDirectory(prefix="fpp-energy-") as tmp:
            collect(Path(tmp).resolve(),args.kit,args.compile_only)
