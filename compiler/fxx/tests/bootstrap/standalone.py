"""Independently rebuild the scalar compiler, then check two real programs."""
from pathlib import Path
import argparse
import hashlib
import math
import os
import random
import shutil
import statistics
import subprocess as sp
import tempfile

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
SOURCE=ROOT/"compiler/fxx/tools/bootstrap"
FC=os.environ.get("FC","gfortran")


def call(folder,*cmd,ok=True,private=False):
    env={k:v for k,v in os.environ.items() if not k.startswith(("FPLUS","FPP_"))} if private else os.environ.copy()
    if private:
        env["FC"]=shutil.which(FC) or FC
        env["GFORTRAN_ERROR_BACKTRACE"]="0"
    r=sp.run(cmd,cwd=folder,env=env,stdin=sp.DEVNULL,capture_output=True,timeout=180)
    if r.returncode<0 or ok!=(r.returncode==0):
        raise RuntimeError((cmd,r.returncode,r.stdout[-200:],r.stderr[-400:]))
    return r.stdout


def check_summary(d,apps,trials):
    digest=hashlib.sha256()
    input_file=d/"資料 with spaces.txt"
    for i in range(trials):
        gen=random.Random(1000547+i)
        values=[gen.randrange(-1000000,1000000)for _ in range(1+gen.randrange(160))]
        if i==0:values=[0]
        if i==1:values=[-1,-1,1,1]
        lines=["  # 觀測 🍎", "", *(str(v) if j%3 else "  "+format(v,"+d")+"  "for j,v in enumerate(values))]
        input_file.write_text(("\r\n"if i%2 else "\n").join(lines))
        outputs=[call(d,app,input_file,private=True)for app in apps]
        if any(b!=outputs[0] for b in outputs[1:]):
            raise ValueError((i,"summary variant mismatch",outputs))
        fields=outputs[0].decode().strip().splitlines()
        expected=[f"count={len(values)}",f"min={min(values)}",f"max={max(values)}",f"sum={sum(values)}"]
        if fields[:4]!=expected or len(fields)!=8:
            raise ValueError((i,fields,expected))
        mean,dev=float(fields[5]),float(fields[7])
        if not math.isclose(statistics.mean(values),mean,abs_tol=1e-8,rel_tol=1e-12):
            raise ValueError(("mean",values,mean))
        if not math.isclose(statistics.pstdev(values),dev,abs_tol=1e-8,rel_tol=1e-12):
            raise ValueError(("stdev",values,dev))
        digest.update(outputs[0])
    # Broken UTF-8 must be rejected before indexing. Do not accept a prefix
    # when a numeric field has a comma, exponent or trailing token.
    for raw in [b"",b"# only\n",b"2\n1,\n",b"2e1",b"5 1",b"+",b"9\n\xff",b"\xc0\x80",b"\xed\xa0\x80",
                b"\xf0\x90",b"\xf4\x90\x80\x80",b"9223372036854775807\n1\n",b"-9223372036854775809"]:
        input_file.write_bytes(raw)
        for app in apps[:2]:
            if call(d,app,input_file,ok=False,private=True).strip():
                raise ValueError("partial output for broken input")
    print("PASS",trials,"datasets, three programs and independent statistics, 13 invalid inputs",digest.hexdigest(),flush=True)


def check_migration(d,apps,trials):
    digest=hashlib.sha256()
    original=d/"原始檔.fplus"
    results=d/"新檔.fplus"
    for trial in range(trials):
        gen=random.Random(971693+trial)
        decimal=gen.choice([".625","0.995","1.0E-016","1.212e+01","1.",str(gen.randint(1,999))+"e-5"])
        gap=" "*gen.randrange(4)
        value="f64"+gap+"("+gap+"-"+gap+decimal+gap+")"
        keep=("# 任意文字 "+value+"\nword=\""+value+"\"\nquote='a''"+value+"'\n"
              "metric="+value+" # "+value+"\n"
              "x=f64(-1.2+0.25)\nobj.f64(-0.75)\nname_f64(-2.0)\n"
              "i=f64(-27)\nwrong=f64(-1e+)\n")
        original.write_text(keep)
        for mode in ("0","1"):
            token="(-f64("+decimal+"))" if mode=="0" else "f64(f32(-"+decimal+"))"
            expected=keep.replace("metric="+value,"metric="+token)
            for app in apps:
                call(d,app,original,results,mode,private=True)
                if results.read_bytes()!=expected.encode() or original.read_bytes()!=keep.encode():
                    raise ValueError((trial,mode,app,results.read_text(),expected))
                digest.update(results.read_bytes())
                results.unlink()
    print("PASS",trials*2,"rewrites compared across both compilers and the original migration program",
          digest.hexdigest(),flush=True)


def exercise(d,trials):
    kit=d/"only F++ sources"
    call(d,FPP,"self","kit",kit)
    if {p.name for p in kit.iterdir()}!={"LICENSE","KIT.md","runtime.f90","stage0.f90","seed.fplus","scanner.fplus","self.sh",
                                        "summary.fplus","migrate.fplus"}:
        raise ValueError("unexpected kit content")
    cli=kit/"self.sh"
    stages=call(kit,cli,"verify",private=True)
    if b"PASS standalone" not in stages:raise ValueError(stages)
    call(kit,cli,"check","summary.fplus",private=True)
    emit=d/"complete.f90"
    call(kit,cli,"emit","summary.fplus","-o",emit,private=True)
    emitted=d/"emitted"
    call(d,FC,"-std=f2018","-O2","-ffree-line-length-none","-ffp-contract=off","-fno-fast-math",
         "-frecursive","-fcheck=all","-ftrapv",emit,"-o",emitted)
    app=d/"self"
    call(kit,cli,"build","summary.fplus","-o",app,private=True)
    native=d/"native"
    call(d,FPP,"build",kit/"summary.fplus","--cpu","--deny-unsafe","-o",native)
    data=d/"smoke.txt"
    data.write_text("1\n5\n7\n")
    if call(kit,cli,"run","summary.fplus","--",data,private=True)!=call(d,app,data):
        raise ValueError("run did not match build")
    check_summary(d,[app,emitted,native],trials)
    prog=d/"convert"
    check=d/"reference"
    other=d/"independent"
    call(kit,cli,"build","migrate.fplus","-o",prog,private=True)
    call(d,FPP,"build",kit/"migrate.fplus","--cpu","--deny-unsafe","-o",other)
    call(d,FPP,"build",SOURCE.parent/"migrate.fplus","--cpu","--deny-unsafe","-o",check)
    check_migration(d,[prog,other,check],trials)
    case=d/"in.fplus"
    case.write_text('print(f64(-0.995))\n')
    for i,opt in enumerate([[],["--preserve-1.3"]]):
        written=d/f"migrated-{i}.fplus"
        call(d,FPP,"migrate",case,"-o",written,"--self",*opt)
        expected=[-0.995,-0.99500000476837158][i]
        if float(call(d,FPP,"run",written,"--cpu"))!=expected:
            raise ValueError("wrong rounding")
    before=app.read_bytes()
    call(kit,cli,"build","summary.fplus","-o",app,ok=False,private=True)
    if app.read_bytes()!=before:raise ValueError("original overwritten")
    case.write_text("print(not_defined)\n")
    call(kit,cli,"build",case,"-o",d/"wrong",ok=False,private=True)
    if (d/"wrong").exists():raise ValueError("invalid program produced a file")
    # A harmless extra comment in the portable starter is sufficient to
    # demonstrate that a mismatch is rejected, even when it compiles.
    with (kit/"stage0.f90").open("a")as f:f.write("! deliberate difference\n")
    call(kit,cli,"verify",ok=False,private=True)
    print("PASS source-only rebuild, emit, run, native build, migration, refused overwrite, invalid source and mismatched starter")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--trials",type=int,default=10)
    args=parser.parse_args()
    if not 1<=args.trials<=1000:parser.error("trials must be in 1..1000")
    with tempfile.TemporaryDirectory(prefix="F++ standalone ")as name:
        exercise(Path(name),args.trials)
