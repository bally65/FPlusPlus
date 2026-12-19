"""Content validation, shadowing, budgets and independent cache repair."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"


def check(folder):
    cache=folder/"cache"
    cache.mkdir()
    env={**os.environ,"FPLUS_BUILD_DIR":str(cache)}
    front=Path(os.environ.get("FPLUS_BUILD_DIR",ROOT/"compiler/fxx/build/v1"))/"tools-v2"
    if front.is_dir():shutil.copytree(front,cache/"tools-v2",symlinks=True)
    app=folder/"company & test"
    app.mkdir()
    src=app/"main.fplus"
    tool=app/"libm.fplus"
    def run(status,expect,*args,opt=(),changes=None,executable=None):
        mode="build" if executable else "run"
        target=["-o",executable] if executable else ["--",*args]
        cmd=[FPP,mode,src,"--incremental","--cache","--stats","-j","3",*opt,*target]
        p=sp.run(cmd,text=True,env={**env,**(changes or {})},capture_output=True,timeout=240)
        if isinstance(expect,str):
            assert p.returncode>0 and expect in p.stderr,(p.returncode,p.stderr[-1400:])
        else:
            assert p.returncode==0 and f"project cache {status}" in p.stderr,(status,p.returncode,p.stderr[-1200:])
            data=sp.check_output([executable,*args]) if executable else p.stdout
            assert int(data)==expect,(data,expect)
        return p.stderr
    def body(n):return f"def step(x: i64) -> i64:\n    return x+{n}\n"
    src.write_text("from libm import step\nprint(step(int_arg(1,40)))\n")
    tool.write_text(body(2))
    run("miss",42)
    run("hit",52,"50")
    run("hit",77,"75",executable=folder/"binary")
    stamp=tool.stat()
    tool.write_text(body(3))
    os.utime(tool,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
    run("miss",43)
    run("hit",43)
    run("","FPP_MAX_NODES",changes={"FPP_MAX_NODES":"1"})
    tool.write_text("def step(x: i64) -> i64:\n    return undefined\n")
    err=run("","undefined variable")
    assert str(tool)+":2:" in err,err
    tool.write_text(body(3))
    run("hit",43)
    for p in (cache/"projects").iterdir():
        if p.suffix!=".sha256":
            p.write_bytes(b"modified")
    run("miss",43)
    run("hit",43)
    target=folder/"outside.fplus"
    tool.rename(target)
    tool.symlink_to(target)
    run("bypass",43)
    target.write_text(body(6))
    run("bypass",46)
    tool.unlink()
    run("","module not found")
    print("PASS live args, equal-size equal-mtime edit, budget, error location, damage, symlink and removal",flush=True)
    src.write_text('from json import json_quote\nassert json_quote("x")==chr(34)+"x"+chr(34)\nprint(i64(8))\n')
    run("miss",8)
    run("hit",8)
    shadow=app/"json.fplus"
    shadow.write_text("def broken(what: i64) -> i64:\n    return what\n")
    run("","no function json_quote")
    shadow.unlink()
    run("hit",8)
    print("PASS added and removed standard library shadow",flush=True)
    demos=ROOT/"examples/local_packages"
    catalog=folder/"catalog"
    for unit in ["geometry","units"]:
        sp.run([FPP,"pack",demos/unit,"--registry",catalog],env=env,check=True)
    for name in ["fpp.pkg","fpp.lock"]:
        shutil.copy2(demos/"app"/name,app/name)
    src.write_text("from geometry import diagonal\nprint(i64(diagonal(3000,4000)))\n")
    sp.run([FPP,"vendor",app,"--registry",catalog],env=env,check=True)
    catalog.rename(folder/"offline")
    options=["--offline","--locked"]
    run("miss",5,opt=options)
    run("hit",5,opt=options)
    packet=next((app/".fpp/store").glob("*.fpk"))
    data=packet.read_bytes()
    packet.write_bytes(data[:-3])
    run("","checksum mismatch",opt=options)
    packet.write_bytes(data)
    run("hit",5,opt=options)
    print("PASS lock and vendored content checked even on project hit")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="project with spaces ")as tmp:
        check(Path(tmp))
