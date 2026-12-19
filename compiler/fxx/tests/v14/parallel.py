"""Test bounded concurrent module compilation, job errors and invalidation."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess as sp
import tempfile
from concurrent.futures import ThreadPoolExecutor

FPP=Path(__file__).resolve().parents[4]/"fpp"


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(root):
    cache=root/"job cache"
    cache.mkdir()
    src=root/"main.fplus"
    lines=[]
    for i in range(8):
        lines.append(f"import u{i} as m{i}")
        (root/f"u{i}.fplus").write_text(f"def eval{i}(x: i64) -> i64:\n    return x+{i}\n")
    lines.append("print("+"+".join(f"m{i}.eval{i}(i64(2))" for i in range(8))+")")
    src.write_text("\n".join(lines)+"\n")
    base={**os.environ,"FPLUS_BUILD_DIR":str(cache)}
    front=Path(os.environ.get("FPLUS_BUILD_DIR",FPP.parent/"compiler/fxx/build/v1"))/"tools-v2"
    if front.is_dir():shutil.copytree(front,cache/"tools-v2",symlinks=True)
    def build(label,flags,stats,expect,env=base):
        exe=root/label
        result=sp.run([FPP,"build",src,*flags,"--stats","-o",exe],capture_output=True,text=True,env=env,timeout=240)
        assert stats in result.stderr,(label,result.stderr[-1400:])
        if expect is None:
            assert result.returncode>0 and not exe.exists(),(label,result.stderr)
            return
        assert result.returncode==0,(label,result.stderr[-1500:])
        assert int(sp.check_output([exe]))==expect
        return digest(exe)
    for i,bad in enumerate(["0","-1","65","1+2","NaN","2.0","", "0x2"]):
        build(f"invalid{i}",["--incremental","--jobs",bad],"--jobs",None)
    build("missing",["--jobs","2"],"requires --incremental",None)
    wrapper=root/"compiler with spaces"
    wrapper.write_text('#!/bin/sh\ncase " $* " in *" main.f90.part5.f90 "*) exit 1;; esac\nexec "$REAL_FC" "$@"\n')
    wrapper.chmod(0o700)
    flags=["--incremental","--jobs","4"]
    build("interrupted",flags,"concurrent compilation failed",None,
          {**base,"FC":str(wrapper),"REAL_FC":shutil.which(os.environ.get("FC","gfortran"))})
    assert not list((cache/"modules").glob("*.part*.o"))
    assert not list(cache.glob("job.*"))
    print("PASS rejected job settings, failed batch, no partial object publication",flush=True)
    a=build("parallel",flags,"jobs=4 pending=9",44)
    b=build("serial",["--incremental","-j","1"],"compiled=0 reused=10",44)
    assert a==b
    src0=root/"u2.fplus"
    src0.write_text(src0.read_text().replace("x+2","x+8"))
    c=build("one",flags,"compiled=1 reused=9",50)
    assert a!=c
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=list(pool.map(lambda i:build(f"reuse{i}",flags,"compiled=0 reused=10",50),range(3)))
    assert all(item==c for item in result)
    with tempfile.TemporaryDirectory(prefix="fpp serial")as other:
        shutil.copytree(cache/"tools-v2",Path(other)/"tools-v2",symlinks=True)
        serial=build("independent",["--incremental"],"compiled=10 reused=0",50,{**base,"FPLUS_BUILD_DIR":other})
        assert serial==c
    print("PASS deterministic serial and parallel builds, isolated edit and three simultaneous consumers",flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="parallel 模組 ") as d:
        exercise(Path(d))
