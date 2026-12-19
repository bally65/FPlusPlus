"""Package only the committed, manifested public tree and build its native front end."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import subprocess as sp
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/release"))
from inventory import encode, inventory, load_archive
from validate import inspect


def git(*args):
    return sp.check_output(["git","-C",ROOT,*args])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(output,revision):
    prefix="FPlusPlus-m1-experimental-"+revision[:12]+"/"
    with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_STORED) as archive:
        for line in git("ls-tree","-r","-z","--full-tree",revision).split(b"\0"):
            if not line:
                continue
            head,name=line.split(b"\t",1)
            mode,kind,_=head.split()
            path=name.decode("utf-8")
            source=ROOT/path
            if mode not in (b"100644",b"100755") or kind!=b"blob" or source.is_symlink():
                raise ValueError("expected regular files")
            if not source.resolve().is_relative_to(ROOT) or not stat.S_ISREG(source.stat().st_mode):
                raise ValueError("invalid source member")
            item=zipfile.ZipInfo(prefix+path,(1980,1,1,0,0,0))
            item.create_system=3
            item.external_attr=int(mode,8)<<16
            archive.writestr(item,source.read_bytes())
    _,files=load_archive(output)
    if files["MANIFEST.sha256"]!=git("show",revision+":MANIFEST.sha256"):
        raise ValueError("wrong manifest for source commit")
    return len(files)


def native(out,revision,epoch):
    env={**os.environ,"LC_ALL":"C","SOURCE_DATE_EPOCH":str(epoch),"FPP_STABLE_OUTPUT":"1",
         "FPP_ARRAY_PREVIEW":"1","FPP_M1":"1","FPP_BORROW_CHECK":"1","FPLUS_SYSTEM":"0",
         "FPLUS_RUNTIME":str(ROOT/"compiler/fxx/src/runtime"),"FPLUS_STDLIB":str(ROOT/"compiler/fxx/stdlib")}
    for key in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_LSP_OVERLAY","FPLUS_DIAGNOSTICS"):
        env.pop(key,None)
    platform_id=platform.system().lower()+"-"+platform.machine()
    app=out/("fplus-"+platform_id)
    fc=os.environ.get("FC","gfortran")
    flags=["-std=f2018","-O2","-ffp-contract=off","-fno-fast-math"]
    with tempfile.TemporaryDirectory(prefix="m1-build-") as td:
        d=Path(td)
        src=ROOT/"compiler/fxx/src"
        command=[fc,*flags,"-J",d,"tree.f90","parser.f90","lower.f90","llvm.f90","main.f90","-o",app]
        sp.run(command,cwd=src,env=env,check=True,timeout=240)
        for case in ["numeric/smoke","arrays/array_ok","feedback/hydrogen"]:
            source=ROOT/("conformance/m1/"+case+".fplus")
            sp.run([app,source,"cpu","app.f90","device"],cwd=d,env=env,check=True,timeout=60)
            sp.run([fc,*flags,"-frounding-math","-fsignaling-nans","app.f90","-o","app"],cwd=d,
                   env=env,check=True,timeout=90)
            result=sp.check_output([d/"app"],cwd=d,env=env,text=True,timeout=20).split()
            if case=="feedback/hydrogen":
                if result[0]!="400" or abs(float(result[1])+.49876237631345)>1e-12:
                    raise ValueError("hydrogen result")
            elif result[0]!=("IEEE-OK" if case=="numeric/smoke" else "ARRAY-OK"):
                raise ValueError((case,result))
        failure=sp.run([app,ROOT/"conformance/m1/borrow/escaped.fplus","check","a","b"],cwd=d,env=env,
                       capture_output=True,text=True,timeout=30)
        if failure.returncode!=1 or "[FPP1601]" not in failure.stderr:
            raise ValueError("escape was not diagnosed")
    info={"target":platform_id,"language":"Fortran 2018","flags":flags,"source":revision,
          "compiler":sp.check_output([fc,"--version"],text=True).splitlines()[0],
          "frontend_sha256":sha(app),"source_epoch":epoch,
          "checks":["IEEE","real arrays","hydrogen 1s","rejected escaped borrow"]}
    return app,info


def build(out,revision):
    if git("rev-parse","HEAD").decode().strip()!=revision or git("status","--porcelain","--untracked-files=no"):
        raise ValueError("use the requested clean revision")
    out.mkdir(parents=True,exist_ok=False)
    epoch=int(git("show","-s","--format=%ct",revision))
    zip_path=out/"FPlusPlus-m1-experimental.zip"
    count=package(zip_path,revision)
    spdx=inventory(zip_path,epoch)
    inspect(spdx,zip_path)
    (out/"source.spdx.json").write_bytes(encode(spdx))
    app,info=native(out,revision,epoch)
    info["files"]=count
    info["source_sha256"]=sha(zip_path)
    info["spdx_sha256"]=sha(out/"source.spdx.json")
    (out/"build.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")
    checksums="".join(sha(p)+"  "+p.name+"\n" for p in sorted(out.iterdir()))
    (out/"SHA256SUMS").write_text(checksums)
    print(checksums,end="")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--revision",default=os.environ.get("GITHUB_SHA"))
    args=p.parse_args()
    build(args.out.resolve(),args.revision or git("rev-parse","HEAD").decode().strip())
