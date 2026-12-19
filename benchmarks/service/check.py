#!/usr/bin/env python3
"""Reconstruct each nearest-rank quantile from the raw little-endian int64 file."""
from pathlib import Path
import csv,gzip,sys,math,statistics,struct
def inspect(path):
    rows=list(csv.DictReader((path/'runs.csv').open()))
    total=0; errors=0
    with gzip.open(path/'latencies.i64le.gz','rb') as f:
        for row in rows:
            n=int(row['Requests']);total+=n;errors+=int(row['Failures'])
            data=sorted(struct.unpack(f"<{n}q",f.read(8*n)))
            assert data[0]>0
            for k,p in [('P50',500),('P99',990),('P999',999),('Worst',1000)]:
                assert math.isclose(data[(n*p+999)//1000-1]/1000,float(row[k]),abs_tol=1e-6),(k,row)
        assert not f.read(1)
    report=list(csv.DictReader((path/'summary.csv').open()))
    for r in report:
        match=[x for x in rows if x['Clients']==r['clients']and x['case']==r['case']]
        def items(which,metric):
            return {int(x['trial']):float(x[metric])for x in match if x['method']==which}
        for key,ref,out in [('RPS','fastest_server','paired_rps'),('P99','best_p99_server','paired_p99')]:
            vals=items(r['method'],key)
            assert len(vals)==int(r['n'])
            guides=[(statistics.median(items(m,key).values()),m)for m in ('go','rust')]
            name=(max(guides)if key=='RPS'else min(guides))[1]
            assert name==r[ref]
            v=items(name,key)
            paired=[x/v[i]for i,x in vals.items()]
            assert math.isclose(statistics.median(paired),float(r[out]),rel_tol=1e-12)
    print(path.name,"PASS",len(rows),"programs",total,"requests",errors,"failed")
    assert errors==0
if __name__=="__main__":
    for directory in sys.argv[1:]:inspect(Path(directory))
