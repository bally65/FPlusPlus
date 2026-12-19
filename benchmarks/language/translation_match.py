"""Compare the nine numerical kernels using two toolchains on the same host."""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SOURCES={"map":"compiler/fxx/samples/map.fplus",
         **{k:f"compiler/fxx/bench/v1/{k}.fplus" for k in ("dot","gemm32","gemm64")},
         **{k:f"benchmarks/language/{k}.fplus" for k in ("map64","gemm_tail","batch","bias","permute")}}


def sha(body):
    return hashlib.sha256(body).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prior",type=Path)
    p.add_argument("out",type=Path)
    opt=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="Fpp comparison ")as tmp,opt.out.open("x",newline="")as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["kernel","source","input_sha256","format","bytes","prior_sha256","current_sha256","same"])
        folder=Path(tmp)
        errors=[]
        for label,path in SOURCES.items():
            original=(opt.prior/path).read_bytes()
            if original!=(ROOT/path).read_bytes():
                raise ValueError(f"different source for {label}")
            for mode,ext in (("kernel","f90"),("object","o")):
                outputs=[]
                for version,base in (("prior",opt.prior.resolve()),("current",ROOT)):
                    cache=folder/version
                    target=folder/(version+"."+label+"."+ext)
                    sp.run([base/"fpp",mode,base/path,"-o",target],cwd=folder,timeout=300,check=True,
                           env={**os.environ,"FPLUS_BUILD_DIR":str(cache)})
                    outputs.append(target.read_bytes())
                same=bool(outputs[0]) and outputs[0]==outputs[1]
                writer.writerow([label,path,sha(original),ext,len(outputs[0]),*map(sha,outputs),int(same)])
                f.flush()
                if not same:
                    errors.append((label,ext))
        if errors:
            raise ValueError(("different translations",errors))
        print("PASS nine GNU kernel sources and nine LLVM objects unchanged")


if __name__=="__main__":
    main()
