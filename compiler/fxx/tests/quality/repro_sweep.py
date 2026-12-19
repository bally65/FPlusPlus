"""Repeat the two-root build with real application libraries, recording every program."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import csv
import hashlib
import json
import platform
import subprocess as sp
import tempfile

from reproducible import ROOT, generate, check


def trial(k, libs):
    with tempfile.TemporaryDirectory(prefix=f"Fpp-identity-{k:02}-") as tmp:
        left=generate(Path(tmp)/"short",True,libs)
        right=generate(Path(tmp)/"中文 另一個來源與建置位置",True,libs)
        check(set(left)==set(right) and len(left)==10,"ten applications needed")
        return [(k,name,left[name][0],right[name][0],left[name][1],right[name][1],
                 int(left[name]==right[name]))for name in sorted(left)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("libraries",type=Path,help="examples root with the four local bridge libraries")
    parser.add_argument("output",type=Path)
    parser.add_argument("--jobs",type=int,choices=(1,2),default=1)
    args=parser.parse_args()
    libs=args.libraries.resolve()
    files=[libs/area/"build"/file for area,file in
           (("qwen","libfpp_mlx.dylib"),("qwen","libfpp_qwen.dylib"),
            ("heterogeneous","libvision.dylib"),("heterogeneous","libtelemetry.dylib"))]
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    def inputs():
        return {p.name:digest(p)for p in files}
    src=["compiler/fxx/fpp","compiler/fxx/src/runtime/tensor.inc","compiler/fxx/src/tool_cache.sh",
         "compiler/fxx/tests/quality/reproducible.py","compiler/fxx/tests/quality/repro_sweep.py"]
    def sources():
        return {k:digest(ROOT/k)for k in src}
    args.output.mkdir()
    metadata=dict(libraries=inputs(),source=sources(),pairs=10,jobs=args.jobs,
                  system=platform.mac_ver()[0],arch=platform.machine(),
                  compilers=[sp.check_output([cmd,"--version"],text=True).splitlines()[0]
                             for cmd in ("gfortran","flang")])
    (args.output/"setup.json").write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\n")
    results={}
    failures=0
    with (args.output/"trials.csv").open("x",newline="")as log,ThreadPoolExecutor(max_workers=args.jobs)as executor:
        w=csv.writer(log,lineterminator="\n")
        w.writerow(["trial","program","bytes_1","bytes_2","sha256_1","sha256_2","identical"])
        for i,rows in enumerate(executor.map(lambda k:trial(k,libs), range(1,11)),1):
            w.writerows(rows)
            log.flush()
            for item in rows:
                results.setdefault(item[1],set()).update(item[4:6])
                failures+=1-item[6]
            print("completed",i,"pairs with differences so far",failures,flush=True)
    check(inputs()==metadata["libraries"] and sources()==metadata["source"],
          "inputs changed during measurements")
    variants={s:len(v)for s,v in results.items()}
    print("distinct whole executables by application",variants,flush=True)
    check(not failures and len(results)==10 and set(variants.values())=={1},"inconsistent binary files")
    print("PASS 100 pairs, 200 applications, 20 independent build roots, zero output file differences")


if __name__=="__main__":
    main()
