"""Run one accepted case and one negative or failure case per shipped module."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def run(backend,out):
    cases=json.loads((HERE/"contracts.json").read_text())
    modules=sorted((ROOT/"compiler/fxx/stdlib").glob("*.fplus"))
    if [c["module"] for c in cases]!=[m.stem for m in modules]:
        raise ValueError("module set or order has changed")
    errors=[]
    rows=[]
    for module,case in zip(modules,cases):
        for side in ("positive","negative"):
            row=dict(module=module.stem,case=side,source_sha256=sha256(module.read_bytes()).hexdigest())
            rows.append(row)
            if "--accelerate" in case["flags"] and platform.system()!="Darwin":
                row.update(status="unavailable",reason="requires Apple Accelerate")
                continue
            with tempfile.TemporaryDirectory(prefix="fpp-stdlib-") as d:
                program=Path(d)/"main.fplus"
                program.write_text(case[side])
                result=sp.run([ROOT/"fpp","run",program,"--"+backend,*case["flags"]],
                              cwd=d,capture_output=True,text=True,timeout=240)
                expected=case["expected_error"] if side=="negative" else ""
                if expected:
                    ok=result.returncode==1 and expected in result.stderr and "Backtrace:" not in result.stderr
                    if module.stem=="autodiff":
                        ok=ok and result.stderr.strip()==expected
                else:
                    ok=result.returncode==0 and result.stdout.strip()==("PASS" if side=="positive" else "CONTROL")
                row.update(status="pass" if ok else "fail",exit=result.returncode)
                if not ok:
                    reason=(module.stem,side,result.returncode,result.stdout[:110],result.stderr[-400:])
                    errors.append(reason)
                    print(reason,flush=True)
        print(backend,module.stem,rows[-2]["status"],rows[-1]["status"],flush=True)
    if out:
        (out/(backend+".json")).write_text(json.dumps(rows,indent=2)+"\n")
    return len(errors)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes",nargs="+",default=["cpu"])
    p.add_argument("--out",type=Path)
    opts=p.parse_args()
    if opts.out:
        opts.out.mkdir()
    failures=sum(run(mode,opts.out) for mode in opts.modes)
    if failures:
        raise SystemExit(f"{failures} failing module cases")
