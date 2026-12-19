"""Check the numbered language grammar, associated implementations and witnesses."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
FPP=ROOT/"fpp"


def run(d):
    spec=(ROOT/"spec/m1/grammar.ebnf").read_text()
    ids=re.findall(r"^\(\* (G[0-9]+) \*\) (\w+) = (.+) ;$",spec,re.M)
    cases=json.loads((HERE/"productions.json").read_text())
    if len(ids)!=len(cases) or len(ids)!=len(set(n for _,n,_ in ids)):
        raise ValueError("incomplete or duplicate productions")
    profile=json.loads(sp.check_output([FPP,"--features"]))
    if profile["spec"] not in spec:
        raise ValueError("different standard selected")
    (d/"tiny.fplus").write_text("def twice(x: i64) -> i64:\n    return x+x\n")
    (d/"broken.fplus").write_text("def twice(x: i64) -> i64:\n    return x+x\nprint(1)\n")
    seen=set()
    failures=[]
    reports=[]
    for (code,name,body),case in zip(ids,cases):
        if (case["id"],case["production"])!=(code,name) or code in seen:
            raise ValueError(("rule identity",code))
        if not (ROOT/case["implementation"]).is_file():
            raise ValueError(case["implementation"])
        seen.add(code)
        for direction in ("accept","reject"):
            path=d/(code+".fplus")
            path.write_text(case[direction])
            mode=case["profile"]
            if mode=="kernel":
                command=[FPP,"kernel",path]
            else:
                command=[FPP,"check",path,profile["profiles"][mode]["option"],"--diagnostics=json"]
            result=sp.run(command,cwd=d,capture_output=True,text=True,timeout=90)
            expected=int(direction=="reject")
            err=result.stderr.strip()
            if mode!="kernel" and result.returncode==1:
                diag,=json.loads(err)
                if not re.fullmatch("FPP[0-9]{4}",diag["code"]) or diag["line"]<1 or diag["byte_column"]<1:
                    raise ValueError(diag)
                err=diag["code"]
            elif mode=="kernel" and result.returncode==1:
                code_match=re.search(r"\[(FPP[0-9]{4})\]",err)
                err=code_match[1] if code_match else err
            if result.returncode!=expected or (expected and not re.fullmatch("FPP[0-9]{4}",err)):
                failures.append((code,name,direction,result.returncode,result.stderr[:200]))
            reports.append([code,name,direction,mode,sha256(path.read_bytes()).hexdigest(),err if expected else ""])
    if failures:
        raise RuntimeError(failures)
    return reports


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json",type=Path)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-grammar-")as folder:
        rows=run(Path(folder))
    print("PASS",len(rows)//2,"productions with individual accepted and rejected inputs")
    if args.json:
        args.json.write_text(json.dumps(rows,indent=2)+"\n")
