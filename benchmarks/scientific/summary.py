"""Recompute every group and interval from the recorded timings."""
from pathlib import Path
from statistics import median,geometric_mean
import csv
import argparse
import json
import math
import hashlib


def read(path):
    with path.open()as f:return list(csv.DictReader(f))


def write(path,rows):
    with path.open("w",newline="")as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def collect(d):
    meta=json.loads((d/"environment.json").read_text())
    raw=read(d/"raw.csv");ratios=read(d/"paired.csv");groups=read(d/"groups.csv")
    runs=int(meta["runs"])
    if runs!=10:raise ValueError("requires ten trials")
    if meta["start"]<=927499:raise ValueError("not independent validation inputs")
    assert len(raw)==58*runs and len(groups)==4*runs and len(ratios)==32*runs
    assert set(meta["engines"])=={"cpu","llvm"}
    assert len(read(d/"process.csv"))==4*runs
    assert len(read(d/"inputs.csv"))==8*runs
    expected=set(range(1,11))
    sources={(int(r["trial"]),r["case"],r["engine"],r["method"]):r for r in raw}
    assert len(sources)==len(raw)
    pairs={(int(r["trial"]),r["case"],r["engine"],r["comparison"]):r for r in ratios}
    assert len(pairs)==len(ratios)
    names=dict(matrix=["mm"],fourier=["fft","prime"],sparse=["spmv"],solvers=["cg","spd","dense"],simulation=["wave"])
    totals=equal=0
    for key,r in sources.items():
        trial,task,engine,method=key
        assert int(r["seed"])==meta["start"]+trial-1
        assert int(r["verified"])==1 and 0<=float(r["max_abs"])<=meta["limits"][task]
        assert float(r["each_us"])>0 and int(r["count"])>0
        assert math.isfinite(float(r["checksum"]))
        if engine in ("cpu","llvm"):totals+=int(r["count"])
        if engine=="cpu":
            peer=sources[trial,task,"llvm",method]
            assert peer["sha256"]==r["sha256"]
            equal+=int(r["count"])
    def checked(key):
        r=pairs[key]
        trial,task,engine,comparison=key
        ref=min(float(q["each_us"])for (n,t,e,v),q in sources.items()
                if n==trial and t==task and e in ("native","scipy")and (v!="stencil" or comparison=="stencil"))
        assert r["candidate"]==meta["comparisons"][task]
        ours=float(sources[trial,task,engine,r["candidate"]]["each_us"])
        value=ref/ours
        assert math.isclose(float(r["ratio"]),value,rel_tol=2.e-15)
        return value
    for point in groups:
        t=int(point["trial"]);eng=point["engine"];which=point["comparison"]
        values=[]
        for name,tasks in names.items():
            geo=geometric_mean(checked((t,task,eng,which))for task in tasks)
            assert math.isclose(geo,float(point[name]),rel_tol=3.e-15)
            values.append(geo)
        assert math.isclose(geometric_mean(values),float(point["overall"]),rel_tol=3.e-15)
    stat=[]
    for task,engine,method in sorted({k[1:] for k in sources}):
        rows=[sources[t,task,engine,method]for t in sorted(expected)]
        speed=sorted(float(r["each_us"])for r in rows)
        first=sorted(float(r["first_us"])for r in rows)
        stat.append(dict(case=task,engine=engine,method=method,median_us=median(speed),order2=speed[1],order9=speed[8],
                         minimum=speed[0],maximum=speed[9],median_first_us=median(first),first2=first[1],first9=first[8],
                         max_abs=max(float(r["max_abs"])for r in rows)))
    write(d/"methods.csv",stat)
    info=dict(verified_implementations=len(raw),fpp_values=totals,matching_values_per_backend=equal,
              maximum_error=max(float(r["max_abs"])for r in raw if r["engine"]in ("cpu","llvm")))
    for detail in ("general","stencil"):
        for engine in ("cpu","llvm"):
            subset=[r for r in groups if r["engine"]==engine and r["comparison"]==detail]
            assert {int(r["trial"])for r in subset}==expected
            vals={name:median(float(r[name])for r in subset)for name in [*names,"overall"]}
            faster=[k for k in names if vals[k]>=1.1]
            per_row=[float(r["overall"])>=.9 and sum(float(r[k])>=1.1 for k in names)>=2 for r in subset]
            info[detail+"_"+engine]=dict(medians=vals,at_least_ten_percent=faster,passed=vals["overall"]>=.9 and len(faster)>=2,
                                          both_in_same_trial=sum(per_row))
    (d/"verification.json").write_text(json.dumps(info,indent=2)+"\n")
    print(json.dumps(info,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    collect(parser.parse_args().data)
