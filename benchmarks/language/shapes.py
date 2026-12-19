#!/usr/bin/env python3
"""Measure one program path with static or runtime shapes on identical data."""
from pathlib import Path
import csv
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import time

root=Path(__file__).resolve().parents[2]
out=Path(sys.argv[1]).resolve()
out.mkdir()
bin_dir=out/"build"
bin_dir.mkdir()
rows=[]
template="""n = {n}
loops = int_arg(2)
a = arange(n,n) / f32(n*n)
b = ones(n,n) / f32(n)
acc = f64(0)
t0 = monotime()
for it in range(loops):
    a = relu(a @ b + 0.125)
    acc = acc + f64(a[0,0])
elapsed = monotime() - t0
assert isfinite(acc)
print(elapsed, acc)
save_csv(3,a)
"""
env=dict(os.environ,OMP_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
def build(size,backend):
    label=f"{size}-{backend}"
    src=bin_dir/(label+".fplus")
    binary=bin_dir/label
    src.write_text(template.format(n="int_arg(1)" if size=="dynamic"else size))
    t=time.perf_counter_ns()
    subprocess.run([root/"fpp","build",src,"--"+backend,"-o",binary],check=True,cwd=root,env=env)
    return binary,(time.perf_counter_ns()-t)/1e6

builds={("dynamic",mode):build("dynamic",mode)for mode in ("cpu","llvm")}
with (out/"raw.csv").open("w")as log:
    writer=csv.writer(log,lineterminator="\n")
    writer.writerow(["size","round","source","backend","iterations","kernel_us","wall_ms","build_ms","program_bytes","rss_bytes","sha256","checksum"])
    for n,iters in ((32,2000),(64,1000),(128,200),(256,40)):
        variants=[("dynamic","cpu"),("dynamic","llvm"),(n,"cpu"),(n,"llvm"),(n,"sme")]
        for mode in ("cpu","llvm","sme"):builds[n,mode]=build(n,mode)
        seen=None
        for j in range(1,11):
            order=variants[j%len(variants):]+variants[:j%len(variants)]
            for size,mode in order:
                path,buildms=builds[size,mode]
                csvpath=bin_dir/"data.csv"
                start=time.perf_counter_ns()
                p=subprocess.run(["/usr/bin/time","-l",path,str(n),str(iters),csvpath],
                    text=True,capture_output=True,check=True,cwd=root,env=env)
                wall=(time.perf_counter_ns()-start)/1e6
                rss=int(re.search(r"(\d+)\s+maximum resident set size",p.stderr).group(1))
                sec,digest=map(float,p.stdout.split())
                # Compare decoded numbers instead of differences in Fortran CSV formatting.
                values=[float(v) for line in csvpath.read_text().splitlines() for v in line.split(',')]
                if len(values)!=n*n:raise ValueError("wrong size")
                sha=hashlib.sha256(" ".join(map(float.hex,values)).encode()).hexdigest()
                if seen is None:seen=(sha,digest)
                if (sha,digest)!=seen:raise ValueError((n,size,mode,seen,(sha,digest)))
                csvpath.unlink()
                row=[n,j,"dynamic" if size=="dynamic"else "static",mode,iters,1e6*sec/iters,wall,buildms,
                     path.stat().st_size,rss,sha,digest]
                writer.writerow(row)
                log.flush()
                rows.append(row)
        print("PASS",n,flush=True)
with (out/"summary.csv").open("w")as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["n","source","backend","trials","median_us","lo_us","hi_us","max_rss","program_bytes"])
    for key in sorted({(a[0],a[2],a[3])for a in rows}):
        group=[r for r in rows if (r[0],r[2],r[3])==key]
        times=sorted(a[5]for a in group)
        w.writerow([*key,len(group),statistics.median(times),times[1],times[-2],max(a[9]for a in group),group[0][8]])
