"""Compile and evaluate project submissions. Use only trusted local programs."""
from pathlib import Path
from time import perf_counter_ns
import ast
import math
import os
import re
import subprocess as sp
import sys

from cases import INT_TASKS

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FPP=ROOT/"fpp"
LANGUAGES={"fpp":"fplus","python":"py","go":"go"}


def environment():
    return {**os.environ,"GOPROXY":"off","GOTOOLCHAIN":"local","PYTHONDONTWRITEBYTECODE":"1",
            "OPENBLAS_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}


def invoke(cmd,folder,timeout):
    begin=perf_counter_ns()
    try:
        r=sp.run(cmd,text=True,stdin=sp.DEVNULL,env=environment(),capture_output=True,cwd=folder,timeout=timeout)
        return r.returncode,r.stdout,r.stderr,perf_counter_ns()-begin
    except sp.TimeoutExpired:
        return 124,"","time limit",perf_counter_ns()-begin


def compiler(language,src,folder):
    target=folder/"candidate"
    if language=="fpp":return [FPP,"build",src,"--debug","-o",target],[target]
    if language=="go":return ["go","build","-o",target,src],[target]
    if language=="python":return [],[sys.executable,src]
    raise ValueError("unknown language")


def close(name,obtained,expected):
    if len(expected)!=len(obtained):return False
    try:nums=list(map(float,obtained))
    except ValueError:return False
    if not all(map(math.isfinite,nums)):return False
    if name in INT_TASKS:return all(x==y for x,y in zip(expected,nums))
    return all(abs(x-y)<=1.e-8+1.e-10*abs(x)for x,y in zip(expected,nums))


def evaluate(task,language,src,folder,index,samples,phase):
    folder.mkdir(exist_ok=False)
    build,cmd=compiler(language,src.resolve(),folder.resolve())
    elapsed=0
    if build:
        code,_,msg,elapsed=invoke(build,folder,180)
        if code:
            return dict(passed=False,reason="compile",bad=0,ran=0,compile_ns=elapsed,run_ns=0),msg[-1600:]
    results={};bad=0;ran=0;runtime=0;message="";reason="pass"
    for row in samples:
        if row["task"]!=task or row["phase"]!=phase:continue
        f=(index/task/phase/(str(row["case"])+".txt")).resolve()
        code,out,err,ns=invoke([*cmd,f],folder,15)
        runtime+=ns
        ran+=1
        if code or not close(task,out.split(),row["expected"]):
            bad+=1
            if not message:
                reason="runtime" if code else "output"
                message=("%s case %d, status %d, expected %r, got %s\n"%(phase,row["case"],code,row["expected"],out[:400]))+err[-1100:]
        if code==124:break
    if not bad and ran!=10:raise RuntimeError("incomplete case set")
    return dict(passed=bad==0,reason=reason,bad=bad,ran=ran,compile_ns=elapsed,run_ns=runtime),message


def details(language,src):
    text=src.read_text()
    code=text
    marker="#"
    if language=="go":
        code=sp.check_output(["gofmt",src],text=True,env=environment())
        modules=sp.check_output(["go","list","-f","{{join .Imports \" \"}}",src.resolve()],text=True,
                                cwd=src.parent,env=environment()).split()
        marker="//"
    elif language=="python":
        modules=[]
        for node in ast.walk(ast.parse(text)):
            if isinstance(node,ast.Import):
                modules.extend(p.name.split(".")[0]for p in node.names)
            elif isinstance(node,ast.ImportFrom) and node.module:
                modules.append(node.module.split(".")[0])
    else:
        modules=re.findall(r"^(?:from|import)\s+(\w+)",text,re.M)
    def count(s):return sum(bool(line.strip())and not line.lstrip().startswith(marker)for line in s.splitlines())
    need=sorted(set(modules))
    external=[m for m in need if language=="python" and m not in sys.stdlib_module_names or
              language=="go" and "." in m.split("/")[0] or
              language=="fpp" and not (ROOT/"compiler/fxx/stdlib"/(m+".fplus")).exists()]
    return dict(raw_lines=count(text),formatted_lines=count(code),source_bytes=len(text.encode()),
                module_count=len(need),direct_modules=" ".join(need),third_party_count=len(external),external=" ".join(external))

