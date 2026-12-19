#!/usr/bin/env python3
"""Summarize independent executable invocations. Python does not run the kernels."""
import collections
import csv
import math
from pathlib import Path
import statistics
import sys

p=Path(sys.argv[1])
rows=list(csv.DictReader((p/"raw.csv").open()))
warm=collections.defaultdict(list)
first=collections.defaultdict(dict)
errors=collections.defaultdict(list)
cases={}
for row in rows:
    k=row["case"],row["implementation"]
    trial=int(row["trial"])
    cases.setdefault(k[0],set()).add(k[1])
    us=float(row["microseconds"])
    if not math.isfinite(us) or us<0: raise ValueError(row)
    if int(row["nonbinary"]):
        errors[k].append(row)
        continue
    if int(row["mismatches"]): raise ValueError(row)
    if int(row["round"])==0:
        first[k][trial]=us
    else:
        warm[k,trial].append(us)
if len(cases)!=9 or len(rows)!=10*9*sum(len(x) for x in cases.values()): raise ValueError("incomplete run")
def stats(v):
    if len(v)!=10:raise ValueError("need 10 trials")
    a=sorted(v)
    return statistics.median(a),a[1],a[-2]
times={}
with (p/"measurements.csv").open("w") as fh:
    writer=csv.writer(fh,lineterminator="\n")
    writer.writerow(["case","compiler","n","cold_us","warm_us","lower_us","upper_us","other_mismatches","other_elements","max_abs"])
    for case,implementations in cases.items():
        for imp in sorted(implementations):
            k=(case,imp)
            if len(first[k])!=10 or len(errors[k])!=10:raise ValueError(k)
            samples=[warm[k,i] for i in range(1,11)]
            if any(len(x)!=7 for x in samples):raise ValueError(k)
            med=list(map(statistics.median,samples))
            times[k]=med
            mm=sum(int(x['mismatches']) for x in errors[k])
            if imp!="Accelerate" and mm:raise ValueError(k)
            writer.writerow([*k,10,statistics.median(first[k].values()),*stats(med),
                             mm,sum(int(x['elements']) for x in errors[k]),
                             max(float(x['max_abs'])for x in errors[k])])
def compare_to(filename,prefixes):
    fp=["F++GNU","F++LLVM"]
    ratios={k:[[] for _ in range(10)]for k in fp}
    header=['case','fastest_cpp','cpp_us','accelerate_us'] if filename=='comparison.csv' else ['case','fastest_reference','reference_us','accelerate_us']
    for c in fp:header+=[c+'_us',c+'_relative',c+'_lo',c+'_hi']
    with (p/filename).open('w')as fh:
        writer=csv.writer(fh,lineterminator="\n")
        writer.writerow(header)
        for case,impl in cases.items():
            cpp=min((statistics.median(times[case,c]),c) for c in impl if c.startswith(prefixes))[1]
            row=[case,cpp,statistics.median(times[case,cpp]),
                 statistics.median(times[case,'Accelerate']) if 'Accelerate' in impl else '']
            for c in fp:
                ratio=[x/y for x,y in zip(times[case,cpp],times[case,c])]
                for j,x in enumerate(ratio):ratios[c][j].append(x)
                row.extend([statistics.median(times[case,c]),*stats(ratio)])
            writer.writerow(row)
            print(f"{case:12} {cpp:11}  GNU {row[5]:.3f}x     LLVM {row[9]:.3f}x")
        row=['geomean','','','']
        for c in fp:
            row.extend(['',*stats([statistics.geometric_mean(x)for x in ratios[c]])])
        writer.writerow(row)
        print(f"paired geometric mean       GNU {row[5]:.3f}x     LLVM {row[9]:.3f}x")

compare_to('comparison.csv',('GCC','Clang'))
if all(any(k.startswith("Rust") for k in group)for group in cases.values()):
    compare_to('rust.csv',('Rust',))
    compare_to('strongest.csv',('Clang','GCC','Rust'))
print("Correctness comparisons include all individual elements and both data families.")
