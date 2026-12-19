"""Isolated gcov run for the production Fortran compiler, including .inc files."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import hashlib
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile

from properties import ROOT,COMPILER,HERE,corpus,env
UNITS=("tree","parser","lower","llvm","main")


def command(args,d):
    p=sp.run(args,cwd=d,text=True,capture_output=True,timeout=240)
    if p.returncode:
        raise RuntimeError((args,p.stdout[-600:],p.stderr[-1000:]))
    return p.stdout


def instrument(folder):
    fc=os.environ.get("FC","gfortran")
    version=command([fc,"-dumpversion"],folder).split(".")[0].strip()
    gcov=os.environ.get("GCOV")or shutil.which("gcov-"+version)or shutil.which("gcov")
    if not gcov:raise RuntimeError("missing gcov for GCC "+version)
    tool=command([gcov,"--version"],folder).splitlines()[0]
    if version+"." not in tool:
        raise ValueError(("use matching GCC and gcov major versions",version,tool))
    flags=["-std=f2018","-ffp-contract=off","-O0","--coverage"]
    for part in UNITS:
        command([fc,*flags,"-J",folder,"-c",COMPILER/("src/"+part+".f90"),"-o",part+".o"],folder)
    command([fc,*flags,*[part+".o"for part in UNITS],"-o","front"],folder)
    return folder/"front",gcov,dict(compiler=command([fc,"--version"],folder).splitlines()[0],gcov=tool,options=flags)


def exercise(front,folder,reports):
    settings=env()
    seen=set()
    def invoke(src,mode,more=None):
        file=ROOT/src
        output=folder/"host.f90"
        device=folder/"device.f90"
        for f in folder.glob("device.f90*"):f.unlink()
        if output.exists():output.unlink()
        options={**settings,**(more or {})}
        proc=sp.run([front,file,mode,output,device],cwd=folder,env=options,capture_output=True,timeout=90)
        if proc.returncode:
            raise RuntimeError((str(src),mode,proc.returncode,proc.stderr.decode(errors="replace")[-1300:]))
        relative=str(src) if not Path(src).is_absolute()else "temporary/"+Path(src).name
        reports.append(dict(source=relative,mode=mode,source_sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
        seen.add(relative)

    # Include the experimental profile in the same coverage denominator.
    # Negative cases are checked separately and do not count as successes.
    experimental={"FPP_M1":"1","FPP_BORROW_CHECK":"1","FPP_STABLE_OUTPUT":"1","FPP_ARRAY_PREVIEW":"1"}
    for part in ("language/cleanup","language/cleanup_fatal","feedback/sample_pi","feedback/reciprocals",
                 "feedback/hydrogen","feedback/solve","feedback/sum32","feedback/unicode","feedback/case_names","numeric/smoke","numeric/probe",
                 "matmul/rectangular","matmul/packed","arrays/array_ok","arrays/array_errors","arrays/slice_diff"):
        invoke("conformance/m1/"+part+".fplus","cpu",experimental)
    for part in ("borrow/valid","borrow/checked_range","language/cancel","language/loop_ownership","system/litmus"):
        invoke("conformance/m1/"+part+".fplus","cpu",{**experimental,"FPLUS_SYSTEM":"1"})
    invoke("benchmarks/matrix_i32/checked.fplus","cpu",{"FPP_GNU_SIGNED_LOWERING":"1"})
    for suite in ("v14","ai","system"):
        for file in sorted((COMPILER/"tests"/suite).glob("*.fplus")):
            if file.stem=="typed_helpers":continue
            mode="kernel"if "export(" in file.read_text() else "check"
            invoke(file.relative_to(ROOT),mode,{"FPLUS_SYSTEM":"1"} if suite=="system"else {})
    for file in sorted((COMPILER/"samples").glob("*.fplus")):
        invoke(file.relative_to(ROOT),"kernel"if "export(" in file.read_text() else "cpu")
    for name in ("json_roundtrip","json_inspect","runtime_data","test_expression","inspect","spacing","zeeman",
                 "science/main","science/test_linear","science/test_spectral","science/test_wave","interop/use_c",
                 "interop/use_cpp","interop/use_tensor","vision/train","qwen/main","workers/main","server/main","server/client",
                 "heterogeneous/classify","heterogeneous/power"):
        invoke("examples/"+name+".fplus","cpu",{"FPLUS_SYSTEM":"1"}if name.startswith(("server/","workers/","heterogeneous/"))else {})
    for name in ("bootstrap/seed","bootstrap/summary","bootstrap/migrate","lsp/main","migrate"):
        invoke("compiler/fxx/tools/"+name+".fplus","check")
    for name in ("header","shared"):
        invoke("examples/interop/library.fplus",name)
    for mode in ("split","adaptive","sme","sme_stride","object"):
        invoke("compiler/fxx/samples/dense.fplus",mode)
    for mode in ("auto","gpu"):
        invoke("compiler/fxx/samples/gpu.fplus",mode)
    for file in sorted((COMPILER/"tests/ptx").glob("*.fplus")):
        invoke(file.relative_to(ROOT),"nvvm")
    for layer in ("layer1","layer2","layer3"):
        invoke(f"examples/cuda/vision/{layer}.fplus","nvvm")
        invoke(f"examples/cuda/vision/{layer}.fplus","opencl")
    for file in sorted((ROOT/"benchmarks/language").glob("*.fplus")):
        invoke(file.relative_to(ROOT),"object")
    for file in ("map","map64"):
        invoke("compiler/fxx/samples/"+file+".fplus","ir")
    for mode in ("debugger","debugger_units","profile","profile_units","units"):
        invoke("examples/inspect.fplus",mode,{"FPLUS_STATS":"1"})
    for stem in ("tensors","generic","containers","results","text","tensor_paths"):
        invoke("compiler/fxx/tests/v14/"+stem+".fplus","units")
    invoke("compiler/fxx/tests/v14/sme_host.fplus","sme_host")
    for i,body in enumerate([
        'a=dynamic(f64([[1,2],[3,4]]))\nprint(sum(a,axis=-1,keepdims=1))\n',
        'a=counts("a b b".split())\nprint(a.get("a",7))\n',
        "x=i64(42)\nprint(x//5,x%7,x+x)\n",
        "u=f64(reshape(arange(12),3,4))\nprint(sum(u),u[1,1])\n",
        's="科學測試"\nprint(s[1:3],len(s),s+s)\n',
        't=dynamic(ones(3,2))\nt[2,1]=f32(3)\nprint(sum(t),t[:,1])\n',
        'a=list[i64]()\na.append(12)\nprint(a[0])\n'
    ]):
        file=folder/("interactive"+str(i)+".fplus")
        file.write_text(body)
        Path(str(file)+".info").write_text("0 0 1\n")
        invoke(file,"session",{"FPLUS_CELL":str(file)})
    # Exercise parsing of template bodies that the project did not call.
    file=folder/"template.fplus"
    file.write_text("def same(a,b):\n    return a\nprint(0)\n")
    invoke(file, "check")
    for kind in range(1,19):
        invoke(file, "audit", {"FPLUS_CHECK_WITNESS":f"1 {kind}"})
    invoke("compiler/fxx/tests/v14/fields.fplus","check",{"FPP_DENY_UNSAFE":"1"})
    invoke("compiler/fxx/tests/v14/lanes.fplus","cpu",{"FPLUS_STATS":"1"})
    more=folder/"panel.fplus"
    # Right operands of explicit SME are always ordinary input matrices.
    more.write_text("x=input(64,32)\nw=input(64,32)\nexport(transpose(x) @ w)\n")
    invoke(more,"sme")
    return len(seen)


def interactive(front, folder):
    # All these clients start the instrumented compiler from a private build
    # directory, including direct and native fallback session paths.
    # Keep the normal tool cache and locking code in the test path. This
    # private FC adapter selects the gcov binary only for the five-unit build.
    wrapper=folder/"instrumented-fc"
    wrapper.write_text("""#!/bin/sh
set -eu
compiler=0
out=''
while_out=0
for word in "$@";do
    if test "$while_out" = 1;then out=$word;while_out=0;fi
    case "$word" in
        */src/tree.f90) compiler=1;;
        -o) while_out=1;;
    esac
done
if test "$compiler" = 1;then
    test -n "$out"
    cp -p "$GCOV_FRONT" "$out"
    exit 0
fi
exec "$GCOV_FC" "$@"
""")
    wrapper.chmod(0o700)
    options={**os.environ,"FPLUS_BUILD_DIR":str(folder),"GCOV_FRONT":str(front),
             "FC":str(wrapper),"GCOV_FC":os.environ.get("FC","gfortran")}
    exe=Path(sp.check_output([ROOT/"fpp","compiler-path"],cwd=folder,env=options,text=True).rstrip("\n"))
    if exe.read_bytes()!=front.read_bytes():
        raise RuntimeError("Unexpected coverage compiler")
    probes=[]
    for name in ("v14/arrays_session.py", "v14/repl_compare.py", "quality/safe_source.py"):
        script=COMPILER/"tests"/name
        proc=sp.run([sys.executable,script],cwd=folder,env=options,text=True,capture_output=True,timeout=480)
        if proc.returncode:
            raise RuntimeError((name,proc.stdout[-450:],proc.stderr[-650:]))
        if exe.read_bytes()!=front.read_bytes():
            raise RuntimeError("The client replaced the instrumented executable")
        probes.append(dict(client=name,sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                           passed=proc.stdout.count("PASS")))
        print("PASS instrumented",name,flush=True)
    return probes


def extract(folder,gcov):
    support=defaultdict(dict)
    for part in UNITS:
        command([gcov,"-j","-b","-c",part+".gcno"],folder)
        file=folder/(part+".gcov.json.gz")
        with gzip.open(file,"rt")as stream:payload=json.load(stream)
        for data in payload["files"]:
            src=Path(data["file"])
            if not src.is_absolute():src=Path(payload.get("current_working_directory",str(folder)))/src
            if not src.exists() and (COMPILER/"src"/src.name).is_file():src=COMPILER/"src"/src.name
            src=src.resolve()
            if not src.is_relative_to((COMPILER/"src").resolve()):continue
            entry=support[str(src.relative_to(ROOT))]
            lines=entry.setdefault("lines",defaultdict(int))
            functions=entry.setdefault("functions",defaultdict(int))
            for line in data["lines"]:
                if line["line_number"]<=0:continue
                lines[line["line_number"]]+=line["count"]
                for b in line.get("branches",[]):
                    entry["branch"]=entry.get("branch",0)+1
                    entry["taken"]=entry.get("taken",0)+int(b["count"]>0)
            for func in data.get("functions",[]):
                functions[func["name"]]+=func["execution_count"]
    rows=[]
    for name,row in sorted(support.items()):
        line=row["lines"];func=row["functions"]
        missed=sorted(n for n,count in line.items()if count==0)
        rows.append(dict(path=name,lines=len(line),covered=len(line)-len(missed),functions=len(func),
            called=sum(n>0 for n in func.values()),branches=row.get("branch",0),taken=row.get("taken",0),
            missed_lines=" ".join(map(str,missed))))
    if not rows:raise ValueError("gcov did not report compiler source")
    return rows


def table(path,rows):
    with path.open("x",newline="")as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(output):
    if not __debug__:raise ValueError("run Python with assertions enabled")
    rules=json.loads((HERE/"policy.json").read_text())["instrumented_frontend"]
    output.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="FPP coverage ")as name:
        work=Path(name).resolve()
        front,gcov,report=instrument(work)
        programs=[]
        templates=exercise(front,work,programs)
        table(output/"corpus.csv",programs)
        print("exercised",templates,"sources",len(programs),"translations",flush=True)
        subset=corpus(front,work,13000,110)
        print("generated cases",subset["distinct"],flush=True)
        probes=interactive(front,work)
        table(output/'clients.csv',probes)
        rows=extract(work,gcov)
    table(output/"files.csv",rows)
    stats={key:sum(r[key]for r in rows)for key in ["lines","covered","functions","called","branches","taken"]}
    if min(stats["lines"],stats["functions"],stats["branches"])<1:raise ValueError("incomplete coverage report")
    report.update(stats)
    report.update(source_files=len(rows),programs=templates,translations=len(programs),generated=subset["distinct"],
                  line_percent=100*stats["covered"]/stats["lines"],function_percent=100*stats["called"]/stats["functions"],
                  branch_percent=100*stats["taken"]/stats["branches"],rules=rules)
    report["passed"]=(report["line_percent"]>=rules["minimum_executable_line_percent"] and
       report["function_percent"]>=rules["minimum_function_percent"] and
       report["branch_percent"]>=rules["minimum_taken_branch_percent"] and
       report["source_files"]>=rules["minimum_distinct_translation_files"] and
       report["programs"]>=rules["minimum_successful_programs"])
    (output/"coverage.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report,flush=True)
    if not report["passed"]:raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
