"""Run unmodified upstream structural tests with recorded F++ operations."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
REV="ef5b39f1190d54dca0d9a12646033d2d123afdd5"
STUBS="5f847a3858875c682ae901aa22b0413bf24be9da"
TARGETS={
    "creation_functions":["test_zeros","test_ones","test_zeros_like","test_ones_like"],
    "data_type_functions":["test_broadcast_arrays","test_broadcast_to",
         "TestBroadcastShapes::test_broadcast_shapes","TestBroadcastShapes::test_empty","TestBroadcastShapes::test_error"],
    "linalg":["test_matrix_transpose"],
    "manipulation_functions":["test_reshape","test_flip","test_concat","TestExpandDims::test_expand_dims",
        "TestExpandDims::test_expand_dims_tuples","test_moveaxis","test_squeeze","test_permute_dims",
        "test_repeat","test_roll","test_stack","test_tile","test_unstack"],
}


def git(root,*args):
    return sp.check_output(["git","-C",root,*args],text=True).strip()


def run(root,out,mode,size):
    for directory,revision in [(root,REV),(root/"array-api",STUBS)]:
        if git(directory,"rev-parse","HEAD")!=revision or git(directory,"status","--porcelain","--untracked-files=no"):
            raise ValueError("use the pinned, clean test suite and submodule")
    ids=[f"array_api_tests/test_{group}.py::{name}" for group,names in TARGETS.items() for name in names]
    with tempfile.TemporaryDirectory(prefix="array-fpp-") as tmp:
        work=Path(tmp)
        env={**os.environ, "PYTHONPATH":str(HERE),"PYTHONDONTWRITEBYTECODE":"1",
             "ARRAY_API_TESTS_MODULE":"fpp_shape_namespace","ARRAY_API_TESTS_VERSION":"2025.12",
             "FPP_ARRAY_TEST_WORK":tmp,"FPP_ARRAY_TEST_MODE":mode,"HYPOTHESIS_STORAGE_DIRECTORY":str(work/"hyp"),
             "ARRAY_API_TESTS_MAX_ARRAY_SIZE":"1024","PYTHONHASHSEED":"0"}
        for key in ["PYTEST_ADDOPTS","PYTEST_PLUGINS","ARRAY_API_TESTS_XFAIL_MARK"]:
            env.pop(key,None)
        # Inventory a separate collection run. No helper activity at collection
        # time can be counted as a test of a target operation.
        catalog=work/"catalog"
        catalog.mkdir()
        listing=sp.check_output([sys.executable,"-m","pytest","array_api_tests","--collect-only","-q",
                                  "-p","no:cacheprovider","--disable-warnings"],cwd=root,timeout=600,
                                  env={**env,"FPP_ARRAY_TEST_WORK":str(catalog)},text=True)
        tests=[s for s in listing.splitlines() if s.startswith("array_api_tests/test_") and "::" in s]
        if not (len(tests)==len(set(tests)) and set(ids)<=set(tests)):
            raise ValueError("inconsistent upstream test inventory")
        command=[sys.executable,"-m","pytest","-q","-p","no:cacheprovider","--hypothesis-derandomize",
                 "--hypothesis-max-examples="+str(size),"--hypothesis-disable-deadline","--tb=short",
                 "--json-report","--json-report-file="+str(work/"result.json"),*ids]
        p=sp.run(command,cwd=root,env=env,capture_output=True,text=True,timeout=1800)
        raw=json.loads((work/"result.json").read_bytes())
        passed=[t["nodeid"]for t in raw["tests"] if t["outcome"]=="passed"]
        if p.returncode or set(passed)!=set(ids) or len(raw["tests"])!=len(ids):
            print(p.stdout[:2400],p.stderr[-1600:])
            raise RuntimeError((mode,raw.get("summary")))
        calls=(work/"calls.jsonl").read_bytes()
        events=[json.loads(line)for line in calls.splitlines()]
        operations=Counter(e["op"] for e in events)
        if set(operations)!={"zeros","ones","broadcast","flip","matrix_transpose","reshape","concat","squeeze",
                             "expand_dims","moveaxis","permute_dims","repeat","roll","stack","tile","unstack"}:
            raise ValueError("one or more requested operations did not reach F++")
        bad=[e for e in events if e["returncode"]!=0]
        if not bad or any(e["op"]!="broadcast" or e["returncode"]!=1 for e in bad):
            raise ValueError("incorrect runtime error handling")
        digests={sha256(x.read_bytes()).hexdigest() for x in work.glob("*.fplus")}
        digests.add(sha256((HERE/"plan.fplus").read_bytes()).hexdigest())
        if any(e["program"] not in digests for e in events):
            raise ValueError("unidentified F++ kernel")
        warnings=Counter(x["category"]for x in raw.get("warnings",[]))
        if warnings:
            print("warnings",warnings, raw["warnings"][0]["message"][:200],flush=True)
        mapping=out/(mode+"-coverage.tsv")
        with mapping.open("w",newline="") as output_file:
            writer=csv.writer(output_file,delimiter="\t",lineterminator="\n")
            writer.writerow(["node","result","profile"])
            for node in tests:
                if node in passed:
                    writer.writerow([node,"pass","F++ structure and index mapping"])
                else:
                    writer.writerow([node,"not run","outside the selected structural profile"])
        summary={"collected":len(tests),"not_run":len(tests)-len(passed),
                 "coverage_sha256":sha256(mapping.read_bytes()).hexdigest(),"tests_commit":REV,"stubs_commit":STUBS,"version":"2025.12","mode":mode,
                 "scope":"shape, fill and index mapping. NumPy owns fixture generation, dtypes and payload storage",
                 "layout_sha256":sha256((HERE.parents[2]/"compiler/fxx/stdlib/layout.fplus").read_bytes()).hexdigest(),
                 "layout_rejections":sum(e.get("rejected",False) for e in events),
                 "examples_limit":size,"passed":passed,"calls":len(events),"operations":dict(operations),
                 "rejected_broadcast_calls":len(bad),"programs":len(digests),"warnings":dict(warnings),
                 "packages":{k:importlib.metadata.version(k) for k in
                    ("hypothesis","ndindex","numpy","pytest","pytest-json-report")},
                 "calls_sha256":sha256(calls).hexdigest(),
                 "adapter_sha256":sha256((HERE/"fpp_shape_namespace.py").read_bytes()).hexdigest()}
        (out/(mode+".jsonl")).write_bytes(calls)
        (out/(mode+".json")).write_text(json.dumps(summary,indent=2)+"\n")
        print("PASS",mode,len(passed),"upstream nodes,",len(events),"F++ runs",operations,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite",type=Path,help="array-api-tests checkout with submodule initialized")
    p.add_argument("out",type=Path)
    p.add_argument("--modes",nargs="+",choices=["cpu","llvm","debug"],default=["cpu"])
    p.add_argument("--examples",type=int,default=100)
    args=p.parse_args()
    args.out.mkdir()
    for option in args.modes:
        run(args.suite.resolve(),args.out.resolve(),option,args.examples)
