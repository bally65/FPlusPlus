"""Check syntax memoization and module reuse against live compiler results."""
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import shutil
import subprocess as sp

ROOT=Path(__file__).resolve().parents[4]
CLI=ROOT/"fpp"


def require(value,message):
    if not value:
        raise ValueError(message)


def exercise(d):
    cache=d/"cache"
    bank=Path(os.environ.get("FPLUS_BUILD_DIR",ROOT/"compiler/fxx/build/v1"))/"tools-v2"
    if bank.is_dir():
        shutil.copytree(bank,cache/"tools-v2",symlinks=True)
    env={**os.environ,"FPLUS_BUILD_DIR":str(cache)}
    source=d/"entry.fplus"
    def call(*args,fail=None,**extra):
        p=sp.run([CLI,*args],cwd=d,env={**env,**extra},capture_output=True,text=True,timeout=240)
        if fail is not None:
            require(p.returncode>0 and fail in p.stderr,(args,fail,p.returncode,p.stderr[-500:]))
        else:
            require(p.returncode==0,(args,p.returncode,p.stderr[-500:]))
        return p

    lib=d/"library.fplus"
    lib.write_text("def add(x: i64) -> i64:\n    return x+1\n")
    source.write_text("from library import add\nprint(add(i64(2)))\n")
    syntax=("check",source,"--cache","--stats","--deny-unsafe")
    def verify(expected):
        p=call(*syntax)
        key=re.search(r"syntax "+expected+r" ([0-9a-f]{64})",p.stderr)
        require(key and p.stdout=="OK\n",p.stderr[-500:])
        return key[1]
    before=verify("miss")
    require(verify("hit")==before,"expected reuse")
    require("syntax " not in call("check",source,"--stats").stderr,"cache was implicit")
    require(json.loads(call("check",source,"--cache","--diagnostics=json").stdout)==[],"JSON response")
    proof=next(cache.glob("tools-v2/*/syntax/"+before+".ok"))
    proof.write_text("truncated")
    require(verify("miss")==before,"receipt repair")
    victim=d/"another-file"
    victim.write_text("intact")
    proof.unlink()
    proof.symlink_to(victim)
    call(*syntax,fail="unexpected syntax receipt")
    require(victim.read_text()=="intact","other file changed")
    proof.unlink()
    verify("miss")
    stamp=lib.stat()
    original=lib.read_text()
    lib.write_text(original.replace("x+1","x+2"))
    os.utime(lib,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
    require(verify("miss")!=before,"stale import")
    require(int(call("run",source,"--cpu").stdout)==4,"wrong project result")
    lib.write_text(original+"def invalid(x: i64) -> i64:\n    return missing\n")
    call(*syntax,fail="undefined variable")
    lib.write_text('unsafe extern def native(y: f64) -> f64 = "fabs"\n'+original)
    call(*syntax,fail="FPP1404")
    lib.write_text(original)
    require(verify("hit")==before,"restoring previous source should reuse")
    call(*syntax,fail="FPP_MAX_NODES",FPP_MAX_NODES="1")
    call("check",source,"--cache","--debug",fail="debug requires")
    print("PASS cached syntax, same-time import, JSON, safety, budgets, diagnostics and receipts",flush=True)

    files=[]
    for number in range(12):
        unit=d/f"unit{number}.fplus"
        unit.write_text(f"def plus{number}(x: i64) -> i64:\n    return x+{number}\n")
        files.append(unit)
    imports="".join(f"import unit{i} as u{i}\n" for i in range(len(files)))
    expression="+".join(f"u{i}.plus{i}(i64(1))" for i in range(len(files)))
    source.write_text(imports+"print("+expression+")\n")

    def compile_case(mode,compiled,answer,suffix):
        exe=d/("executable"+str(suffix))
        p=call("build",source,"--incremental","--jobs","4","--stats","-o",exe,FPP_BATCH_UNITS=mode)
        require(f"compiled={compiled} reused={14-compiled}" in p.stderr,p.stderr[-560:])
        require(("indexed=12" in p.stderr)==(mode!="0"),"mode mismatch")
        require(int(sp.check_output([exe]))==answer,"incorrect sum")
        keys=dict(re.findall(r"fpp: module (?:hit|build) (\S+\.o) ([a-f0-9]{64})",p.stderr))
        require(len(keys)==14,"missing keys")
        return keys,hashlib.sha256(exe.read_bytes()).hexdigest()

    call("build",source,"--incremental","-o",d/"bad",fail="FPP_BATCH_UNITS",FPP_BATCH_UNITS="invalid")
    first=compile_case("0",14,78,"serial")
    require(compile_case("1",0,78,"batch")==first,"incompatible batches")
    require(compile_case("auto",0,78,"auto")==first,"automatic grouping")
    part="part2.o"
    object_file=cache/"modules"/(first[0][part]+"."+part)
    marker=Path(str(object_file)+".sha256")
    for i,damage in enumerate(("digest","data","absent","zero"),1):
        if damage=="digest":
            marker.write_text("0"*64+"\n")
        elif damage=="data":
            object_file.write_bytes(b"broken")
        elif damage=="absent":
            marker.unlink()
        else:
            object_file.write_bytes(b"")
        require(compile_case("1",1,78,f"repair-{i}")==first,damage)
    files[2].write_text(files[2].read_text().replace("x+2","x+3"))
    revision=compile_case("1",1,79,"new")
    require(first[1]!=revision[1],"unexpected identical binaries")
    with ThreadPoolExecutor(max_workers=3)as pool:
        checked=list(pool.map(lambda i:compile_case(("1","0","auto")[i],0,79,f"repeat-{i}"),range(3)))
    require(all(r==revision for r in checked),"different results from concurrent readers")
    print("PASS 14 units, 4 repairs, 1 edit and 3 simultaneous readers with identical program bytes",flush=True)

    helper=Path(call("compiler-path","fpp-package").stdout.strip())
    for command,args,text in [
        ("unit-index",[d/"main","x"*64],"part1.o\n"),
        ("unit-index",[d/"main","0"*64],"../file.o\n"),
        ("unit-index",[d/"main","0"*64],"part-1.o\n"),
        ("unit-restore",[cache/"modules",d],"../file.o "+"0"*64+"\n"),
        ("unit-restore",[cache/"modules",d],"part1.o xxx\n")]:
        p=sp.run([helper,command,*args],text=True,capture_output=True,input=text,timeout=20)
        require(p.returncode>0 and "fpp package error" in p.stderr,(command,p.stderr))
    print("PASS five rejected internal module records")


if __name__=="__main__":
    with TemporaryDirectory(prefix="Fpp 檢查 [a] ")as t:
        exercise(Path(t))
