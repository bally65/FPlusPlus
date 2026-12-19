"""Run the experimental CPU suite. The extended M5 tier uses local pinned corpora."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def main():
    if not __debug__:
        raise SystemExit("the conformance suite requires assertions")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path,help="new private report directory")
    p.add_argument("--m5",action="store_true",help="include GNU, LLVM, debug, separate and LTO builds on an Apple M5")
    p.add_argument("--api",type=Path,help="clean array-api-tests checkout with its pinned specification submodule")
    p.add_argument("--json-suite",type=Path,help="clean JSONTestSuite checkout")
    p.add_argument("--mpfr-python",type=Path,default=sys.executable)
    p.add_argument("--science-python",type=Path,default=sys.executable)
    p.add_argument("--api-python",type=Path,default=sys.executable)
    options=p.parse_args()
    out=options.out.resolve()
    chip=platform.machine()
    if options.m5:
        chip=sp.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip()
        if not chip.startswith("Apple M5") or platform.machine()!="arm64":
            p.error("use the CPU tier on a different machine")
        if options.api is None or options.json_suite is None:
            p.error("the M5 tier requires both pinned checkouts")
    out.mkdir(parents=True,exist_ok=False)
    records={"tier":"m5" if options.m5 else "cpu","processor":chip,"system":platform.system(),
             "input_manifest":hashlib.sha256((ROOT/"MANIFEST.sha256").read_bytes()).hexdigest(),"tests":[]}
    index=out/"verification.json"
    with tempfile.TemporaryDirectory(prefix="m1-check-")as td:
        environment={**os.environ,"FPLUS_BUILD_DIR":td,"PYTHONDONTWRITEBYTECODE":"1","FPP_FRONT_CHECKS":"1"}
        for key in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_LSP_OVERLAY","PYTHONOPTIMIZE"):
            environment.pop(key,None)
        def step(name,*args):
            before=time.monotonic_ns()
            with (out/(name+".log")).open("wb") as log:
                completed=sp.run(list(map(str,args)),stdout=log,stderr=sp.STDOUT,
                                 env=environment,cwd=ROOT,timeout=3600)
            passed=completed.returncode==0
            item={"id":name,"ok":passed,"exit":completed.returncode,"elapsed_ns":time.monotonic_ns()-before}
            records["tests"].append(item)
            index.write_text(json.dumps(records,indent=2)+"\n")
            print("PASS" if passed else "FAIL",name,flush=True)
            if not passed:
                print((out/(name+".log")).read_text(errors="replace")[-850:],flush=True)
        def check(name,script,*args,python=sys.executable):
            step(name,python,"-B",HERE/script,*args)
        full=["cpu","llvm","debug","incremental","lto"] if options.m5 else ["cpu"]
        numeric=full[:4]
        step("doctor",ROOT/"fpp","doctor")
        step("bootstrap",ROOT/"fpp","self","verify")
        for name,script in [("quick","compiler/fxx/samples/quick"),("spacing","examples/spacing"),
                            ("observations","examples/observations")]:
            argv=["--","examples/observations.json"] if name=="observations" else []
            step(name,ROOT/"fpp","run",script+".fplus","--cpu","--deny-unsafe",*argv)
        check("grammar","language/grammar.py","--json",out/"grammar.json")
        check("feedback","feedback/verify.py","--modes",*numeric,"--json",out/"feedback.json",
              *(["--scipy"] if options.m5 else []),python=options.science_python)
        check("diagnostics","feedback/diagnostics.py",*full)
        check("integers","language/integer_edges.py","--modes",*numeric,"--json",out/"integers.json")
        check("range","language/unit_range.py",*full)
        check("index-proof","arrays/index_proof.py","--modes",*full,"--json",out/"index-proof.json")
        check("ownership","borrow/verify.py","--modes",*full,"--json",out/"borrow.json")
        check("cleanup","language/verify_cleanup.py","--modes",*full,"--rounds","128","--json",out/"cleanup.json")
        check("ordering","system/check.py","--modes",*full,"--rounds","10000","--json",out/"ordering.json")
        check("matrix","matmul/differential.py","--modes",*full,"--json",out/"matmul_diff.json")
        check("session","matmul/session.py")
        check("matrix-replay","matmul/replay.py")
        check("ieee-controls","numeric/controls.py",*full)
        step("real-shapes",ROOT/"fpp","run",HERE/"arrays/array_ok.fplus","--std=m1","--cpu")
        for backend in full:
            step("layout-"+backend,ROOT/"fpp","run",HERE/"arrays/layout_contract.fplus","--std=m1","--deny-unsafe","--"+backend)
        step("packed",ROOT/"fpp","run",HERE/"matmul/packed.fplus","--cpu")
        if options.m5:
            check("arithmetic","language/checked_diff.py",out/"signed")
            check("ieee","numeric/mpfr_check.py","--random","2048","--modes",*full,"--json",out/"ieee.json",
                  python=options.mpfr_python)
            check("shape-matrix","arrays/verify.py",out/"shapes")
            check("array-upstream","arrays/official.py",options.api.resolve(),out/"official-array",
                  "--modes","cpu","llvm","--examples","100",python=options.api_python)
            for key,option in [("syntax","--syntax"),("object","--strict-object")]:
                check("json-"+key,"library/json_suite.py",options.json_suite.resolve(),out/("json-"+key),option)
            check("library","library/verify.py","--modes","cpu","llvm","--out",out/"library")
            step("provider",ROOT/"fpp","run",HERE/"library/openssl_checks.fplus","--services","--cpu")
            step("thread-sanitizer",HERE/"system/sanitize.sh")
    failed=[r["id"] for r in records["tests"] if not r["ok"]]
    if failed:
        raise SystemExit("Failures in "+", ".join(failed))
    print("PASS",len(records["tests"]),"M1 stages")


if __name__=="__main__":
    main()
