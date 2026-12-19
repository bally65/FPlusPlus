#!/usr/bin/env python3
from pathlib import Path
import csv,sys,statistics,collections
d=Path(sys.argv[1])
records=collections.defaultdict(dict)
for row in csv.DictReader((d/'raw.csv').open()):
    key=int(row['n']),int(row['cols'])
    k=int(row['trial']),int(row['mode']),row['method']
    assert k not in records[key]
    assert int(row["checked"])==key[0]*key[1]
    if k[1]==1:assert float(row['max_abs_diff'])==0
    records[key][k]=row
with (d/'summary.csv').open('w') as f:
    out=csv.writer(f)
    out.writerow("n columns method trials median_us accelerate_us speedup_median min max exact_different_bits nonbinary_different_bits nonbinary_total max_abs_diff peak_normalized".split())
    for (n,c),rec in records.items():
        trials=sorted({r[0] for r in rec})
        guarded=any(r[2]=="FPP-certified" for r in rec)
        assert len(rec)==len(trials)*(8+int(guarded))
        def values(key,mode,method,conv=float):
            return [conv(rec[t,mode,method][key]) for t in trials]
        base=values("us",1,"Accelerate")
        for method in ["FPP-GNU","FPP-LLVM","FPP-check+GNU"]+(["FPP-certified"] if guarded else []):
            us=values("us",1,method)
            ratios=[a/b for a,b in zip(base,us)]
            tail=["",0,"",""] if method=="FPP-certified" else [sum(values("different_bits",2,method,int)),len(us)*n*c,
                        max(values("max_abs_diff",2,method)),max(values("max_abs_diff_over_peak",2,method))]
            out.writerow([n,c,method,len(us),statistics.median(us),statistics.median(base),
                        statistics.median(ratios),min(ratios),max(ratios),
                        sum(values("different_bits",1,method,int)),*tail])
            print(f"{n}x{c} {method}: {statistics.median(ratios):.3f} x [{min(ratios):.3f}, {max(ratios):.3f}]")
