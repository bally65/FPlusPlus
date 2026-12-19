"""Verify the opt-in native boundary on direct, imported and cached sources."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import subprocess as sp
import sys

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"


def test(d):
    app=d/"entry.fplus"
    mod=d/"adapter.fplus"
    cache=d/"cache"
    cache.mkdir()
    old=Path(os.environ.get("FPLUS_BUILD_DIR",ROOT/"compiler/fxx/build/v1"))/"tools-v2"
    if old.is_dir():shutil.copytree(old,cache/"tools-v2",symlinks=True)
    def call(*args,expected=None):
        r=sp.run([FPP,*args],env={**os.environ,"FPLUS_BUILD_DIR":str(cache)},capture_output=True,text=True,timeout=180)
        if expected:
            assert r.returncode>0 and expected in r.stderr,(args,r)
        else:assert r.returncode==0,(args,r)
        return r
    def reject(file,line):
        p=call("check",app,"--deny-unsafe","--diagnostics=json",expected="FPP1404")
        row=json.loads(p.stderr)[0]
        assert Path(row["file"]).resolve()==file.resolve() and row["line"]==line,row
        assert row["byte_column"]>=1
    app.write_text('label="unsafe extern def and ""unsafe_bytes("" inside quotes"\n'
                   'unsafe_bytes_label="x" # unsafe export not_code\n'
                   'print(len(unsafe_bytes_label))\n')
    assert int(call("run",app,"--deny-unsafe").stdout)==1
    app.write_text('def unused(x):\n    return unsafe_bytes (x,1)\nprint(0)\n')
    reject(app,2)
    app.write_text('def f(x: i32) -> i32:\n    return x\nunsafe export f = "f"\n')
    reject(app,3)
    declaration='unsafe extern def get_abs(x: f64) -> f64 = "fabs"\n'
    app.write_text(declaration+'print(get_abs(-2))\n')
    reject(app,1)
    flags=["--incremental","--cache","--stats"]
    assert float(call("run",app,*flags).stdout)==2
    assert "project cache hit" in call("run",app,*flags).stderr
    call("run",app,*flags,"--deny-unsafe",expected="FPP1404")
    assert "project cache hit" in call("run",app,*flags).stderr
    mod.write_text(declaration)
    app.write_text('import adapter as op\nprint(op.get_abs(-3))\n')
    reject(mod,1)
    assert float(call("run",app,"--cpu").stdout)==3
    shim=d/"bridge.fplus"
    shim.write_text("from adapter import get_abs\ndef value() -> f64:\n    return get_abs(-9)\n")
    app.write_text("from bridge import value\nprint(value())\n")
    reject(mod,1)
    print("PASS source location, strings, comments, unused body, direct and transitive imports, separate cache keys")
    fake=d/"file.o"
    fake.write_bytes(b"not a library")
    app.write_text("print(0)\n")
    call("build",app,"--deny-unsafe","--link",fake,"-o",d/"block",expected="conflicts with --link")
    assert not (d/"block").exists()
    pkg=d/"src"
    pkg.mkdir()
    (pkg/"fpp.pkg").write_text("package native_source 1.2.3\nlicense MIT\nmodule helper\n")
    shutil.copyfile(ROOT/"LICENSE",pkg/"LICENSE")
    (pkg/"helper.fplus").write_text(declaration)
    (d/"fpp.pkg").write_text("package application 1.0.0\nlicense MIT\nrequire native_source ^1.0.0\n")
    app.write_text("from helper import get_abs\nprint(get_abs(-7))\n")
    call("pack",pkg,"--registry",d/"catalog")
    call("lock",d,"--registry",d/"catalog")
    opt=["--locked","--offline",*flags]
    assert float(call("run",app,*opt).stdout)==7
    assert "project cache hit" in call("run",app,*opt).stderr
    call("run",app,*opt,"--deny-unsafe",expected="FPP1404")
    call("check",app,*opt[:2],"--deny-unsafe",expected="FPP1404")
    print("PASS explicit link refusal, locked package check and cache separation")
    for program in ["examples/inspect.fplus","examples/json_roundtrip.fplus","compiler/fxx/tests/v14/tensor_paths.fplus",
                    "compiler/fxx/tools/bootstrap/seed.fplus"]:
        call("check",ROOT/program,"--deny-unsafe")
    print("PASS verified ordinary, JSON, tensor and bootstrap programs")


with TemporaryDirectory(prefix="FPP safe source ")as d:
    test(Path(d))
