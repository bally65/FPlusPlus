#!/usr/bin/env python3
"""Report paired FP32 matrix comparisons. No kernel or numeric reference uses Python."""
import csv
import math
import re
import statistics
import sys
from pathlib import Path
from collections import defaultdict

root=Path(sys.argv[1])
config=(root/'system.txt').read_text()
trials,maximum=map(int,re.search(r'trials=(\d+) maximum=(\d+)',config).groups())
seven='FPP_COMPARE_SME7=1' in config
if trials<10:raise ValueError('full reports require ten or more trials')
warm=defaultdict(dict)
first={}
orders=defaultdict(set)
prep={}
with (root/'raw.csv').open()as f:
    for row in csv.DictReader(f):
        n=int(row['order'])
        trial=int(row['trial'])
        method=row['method']
        group=n,method,trial
        rnd=int(row['round'])
        x=float(row['microseconds'])
        if not (0<=x and math.isfinite(x) and 1<=trial<=trials and int(row['checked_values'])==n*n):
            raise ValueError(row)
        prep[n,trial]=float(row['transpose_us'])
        orders[n].add(method)
        if rnd:
            if x<=0 or rnd in warm[group]:raise ValueError(group)
            warm[group][rnd]=x
        elif group in first:raise ValueError(group)
        else:first[group]=x

errors={}
with (root/'error.csv').open()as f:
    for row in csv.DictReader(f):
        key=int(row['order']),row['method'],int(row['data'])
        if key in errors:raise ValueError(key)
        if not all(math.isfinite(float(row[k])) for k in ('relative_frobenius_sample','max_absolute','max_normalized')):
            raise ValueError(row)
        errors[key]=row
def series(n,method):
    v=[]
    for trial in range(1,trials+1):
        key=n,method,trial
        if set(warm[key])!=set(range(1,4 if n<=1024 else 2)):raise ValueError(key)
        v.append(statistics.median(warm[key].values()))
    return v
def pct(x):
    x=sorted(x)
    return [statistics.median(x),x[1],x[-2]]
def relative(base,candidate):
    return [x/y for x,y in zip(base,candidate)]
def row_format(values):
    return [f"{v:.8g}"if type(v)is float else v for v in values]
def geom(x):
    return statistics.geometric_mean(x)
base_methods={'Accelerate','Apple-Strassen','Apple-Winograd','FPP-SME','SME-inputT'}
full_methods=base_methods.union({'FPP-ordered','FPP-Strassen','FPP-Winograd','FPP-scaled-S','FPP-scaled-W','Clang-tile','GCC-tile'})
if seven:
    base_methods=full_methods={'FPP-SME','Accelerate','Apple-Strassen','Apple-Winograd','SME-Strassen','SME-Winograd'}
summary=[]
ratios=defaultdict(list)
with (root/'paired.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['order','method','trials','first_measured_us','median_us','lo_us','hi_us','gflop_equivalent_per_s',
                'relative_to_apple','ratio_lo','ratio_hi','relative_to_strict','vs_apple_input1_count','vs_apple_input2_count',
                'fp64_max_input1','fp64_max_input2','projection_data','workspace_note'])
    for n,observed in sorted(orders.items()):
        full=n<=maximum and not seven
        if observed!=(full_methods if full else base_methods):raise ValueError((n,observed))
        apple=series(n,'Accelerate')
        strict=series(n,'FPP-ordered')if full else None
        detail={'order':n,'transpose_once_us':statistics.median(prep[n,i]for i in range(1,trials+1))}
        for m in sorted(observed):
            v=series(n,m)
            med=statistics.median(v)
            gflop=2*n**3/(med*1000)
            r=relative(apple,v)
            ratios[m].append(r)
            gain=statistics.median(relative(strict,v)) if strict else ''
            other=[errors[n,m,dataset]for dataset in (1,2)]
            c1=[int(r['vs_accelerate'])for r in other]
            c2=[float(r['max_absolute'])for r in other]
            detail[m]=med
            if m=='FPP-SME':
                detail['relative'],detail['low'],detail['high']=pct(r)
                detail['vs_strict']=gain
                detail['different_from_apple']=sum(c1)
                detail['compared']=2*n*n
            space='inline'
            if m.startswith('Apple-'):space='three reusable quadrants and BLAS'
            elif m.startswith('FPP-scaled-'):space='three quadrants and two scaled matrices per call'
            elif m in ('SME-Strassen','SME-Winograd'):space='three reusable quadrants with SME subkernels'
            elif m in ('FPP-Strassen','FPP-Winograd'):space='three quadrants per call'
            elif m in ('FPP-SME','SME-inputT'):space='panels included; inputT preparation reported separately'
            elif m=='Accelerate':space='vendor internal'
            w.writerow(row_format([n,m,trials,statistics.median(first[n,m,q]for q in range(1,trials+1)),
                       *pct(v),gflop,*pct(r),gain,*c1,*c2,'dyadic with 3 sign vectors',space]))
        summary.append(detail)
if not summary:raise ValueError('no matrix observations')
with (root/'dimensions.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n')
    w.writeheader()
    for rec in summary:w.writerow(rec)
with (root/'relative.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['method','sizes','geomean_median','lo','hi'])
    for name,v in sorted(ratios.items()):
        w.writerow(row_format([name,len(v),*pct([geom(values)for values in zip(*v)])]))
with (root/'memory.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['order','trial','whole_process_max_rss_bytes','footprint_bytes'])
    for n in sorted(orders):
        for trial in range(1,trials+1):
            log=(root/f'order-{n}-{trial}.log').read_text()
            values=[int(re.search(r'(\d+)\s+'+name,log).group(1))for name in ('maximum resident set size','peak memory footprint')]
            w.writerow([n,trial,*values])
print('size, SME us, Accelerate us, vs Accelerate, vs ordered, bit differences from Apple')
for rec in summary:
    print(f"{rec['order']:4d} {rec['FPP-SME']:11.3f} {rec['Accelerate']:11.3f} {rec['relative']:.3f}",
          round(rec['vs_strict'],3) if rec['vs_strict'] else '-',rec['different_from_apple'])
print('SME difference count',sum(r['different_from_apple']for r in summary),'of',sum(r['compared']for r in summary))
