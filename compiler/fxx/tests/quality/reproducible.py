"""Compare whole executables from two independent, differently named paths.

By default no data or external model library is needed. With --bridges, use
the three prebuilt example libraries and the associated telemetry library
from an existing examples directory. Files in the caller's tree are read only.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import platform
import shutil
import subprocess as sp
import tempfile

ROOT=Path(__file__).resolve().parents[4]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def source_copy(d):
    d.mkdir()
    for name in ("fpp","compiler/fxx/fpp"):
        dst=d/name
        dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(ROOT/name,dst)
    for name in ("compiler/fxx/src","compiler/fxx/stdlib"):
        shutil.copytree(ROOT/name,d/name,ignore=shutil.ignore_patterns("__pycache__","*.mod","*.o"))
    for path in ("examples/observations.fplus","examples/observations.json",
                 "examples/vision/train.fplus","examples/science/vibration.fplus",
                 "benchmarks/scientific/driver.fplus","compiler/fxx/tests/v14/science.fplus",
                 "examples/qwen/main.fplus","examples/qwen/mlx/model.fplus",
                 "examples/heterogeneous/classify.fplus","examples/heterogeneous/power.fplus",
                 "examples/heterogeneous/bridge.fplus","examples/heterogeneous/policy.fplus"):
        shutil.copy2(ROOT/path,d/Path(path).name)


def generate(d,m5,libraries):
    source_copy(d)
    env={**os.environ,"FPLUS_BUILD_DIR":str(d/"separate compiler cache")}
    for key in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_LSP_OVERLAY","FPLUS_CELL"):
        env.pop(key,None)
    if platform.system()=="Darwin":
        env.setdefault("MACOSX_DEPLOYMENT_TARGET",".".join(platform.mac_ver()[0].split(".")[:2]))
    records={}
    def build(label,src,*options,links=()):
        args=[d/"fpp","build",d/src,*options]
        for link in links:
            args.extend(["--link",d/link])
        output=d/label
        sp.run([*args,"-o",output],env=env,cwd=d,timeout=360,check=True)
        raw=output.read_bytes()
        check(raw and all(token not in raw for token in (os.fsencode(d.parent.name),b"/job.",b"/Users/",b"/private/var/")),
              f"private build location in {label}")
        records[label]=(len(raw),hashlib.sha256(raw).hexdigest())
    for mode in (["cpu","llvm"] if m5 else ["cpu"]):
        build("observations-"+mode,"observations.fplus","--"+mode,"--deny-unsafe")
        text=sp.check_output([d/("observations-"+mode),d/"observations.json"],env=env,cwd=d,timeout=30).decode()
        check("北站" in text and "南站" in text and "9007199254740999" in text,"observation output")
        build("train-"+mode,"train.fplus","--"+mode,"--autodiff" if m5 else "--portable-ad")
        if m5:
            build("science-"+mode,"driver.fplus","--"+mode,"--science","--accelerate")
        else:
            build("science-"+mode,"science.fplus","--"+mode,"--science")
    if libraries:
        for folder,name in (("qwen","libfpp_mlx.dylib"),("qwen","libfpp_qwen.dylib"),
                            ("heterogeneous","libvision.dylib"),("heterogeneous","libtelemetry.dylib")):
            shutil.copy2(libraries/folder/"build"/name,d/name)
        build("qwen","main.fplus","--cpu",links=["libfpp_qwen.dylib"])
        build("qwen-bf16","model.fplus","--cpu",links=["libfpp_mlx.dylib"])
        build("classify","classify.fplus","--system","--cpu",links=["libvision.dylib"])
        build("power","power.fplus","--system","--cpu",links=["libvision.dylib","libtelemetry.dylib"])
    return records


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--m5",action="store_true")
    ap.add_argument("--bridges",type=Path,help="existing examples directory with the four trusted libraries")
    ap.add_argument("--csv",type=Path)
    opt=ap.parse_args()
    if opt.bridges and not opt.m5:
        ap.error("--bridges requires --m5")
    with tempfile.TemporaryDirectory(prefix="Fpp-identity-")as tmp:
        a=generate(Path(tmp)/"short",opt.m5,opt.bridges)
        b=generate(Path(tmp)/"另一個 來源和建置位置",opt.m5,opt.bridges)
        check(a.keys()==b.keys(),"build set")
        if opt.csv:
            with opt.csv.open("x",newline="")as dest:
                writer=csv.writer(dest,lineterminator="\n")
                writer.writerow(["program","bytes_1","bytes_2","sha256_1","sha256_2","identical"])
                for item,(size,sha) in a.items():
                    writer.writerow([item,size,b[item][0],sha,b[item][1],int(a[item]==b[item])])
        for item in a:
            check(a[item]==b[item],("different files",item))
            print("PASS",item,a[item][0],a[item][1])
        print("PASS",len(a),"pairs built independently without private job paths")
