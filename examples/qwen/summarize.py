"""Reconstruct all paired ratios from the public token and timing records."""
from pathlib import Path
import csv
import collections
import math
import json
import random
import statistics as stats
import sys
from run import divergence


def interval(values,rng):
    boots=sorted(stats.median(rng.choices(values,k=len(values))) for _ in range(4000))
    return stats.median(values),boots[99],boots[3899]


def save(path,rows):
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k:round(v,7) if isinstance(v,float) else v for k,v in row.items()})


def tps(row,slot):
    n=row["shape"][slot+1]-slot
    if n<1 or row["timing_ns"][slot+2]<=0:
        raise ValueError("empty timing interval")
    return 1.e9*n/row["timing_ns"][slot+2]


def main(root):
    rng=random.Random(913107)
    setup=json.loads((root/"config.json").read_text())
    n=setup["trials"]
    methods=setup["methods"]
    samples={}
    for line in (root/"measurements.jsonl").read_text().splitlines():
        r=json.loads(line)
        key=(r["size"],r["case"],r["method"],r["trial"])
        if key in samples:
            raise ValueError("duplicate observation")
        assert len(r["prompt"])==r["shape"][1] and len(r["output"])==r["shape"][2]
        assert r["shape"][0]==(36 if key[0]=="8" else 28)
        assert r["shape"][2]==setup["limit"] or r["output"][-1] in (151643,151645)
        samples[key]=r
    assert len(samples)==len(methods)*len(setup["models"])*len(setup["prompts"])*n
    rows=[]
    for model in setup["models"]:
        for case in setup["prompts"]:
            def get(method):
                return [samples[model,case,method,k] for k in range(1,n+1)]
            ref=get("mlx")
            for method in methods:
                items=get(method)
                errs=[]
                for r,b in zip(items,ref):
                    if r["prompt"]!=b["prompt"]:
                        raise ValueError("different prompt")
                    diff=divergence(r["output"],b["output"])
                    assert diff==r["first_difference"]
                    errs.append(diff)
                line=dict(model=model,case=case,method=method,trials=n,
                          exact=errs.count(0),first_difference=min((d for d in errs if d),default=0),
                          distinct_outputs=len({tuple(r["output"]) for r in items}),
                          input_tokens=len(ref[0]["prompt"]),min_output=min(len(r["output"]) for r in items),
                          max_output=max(len(r["output"]) for r in items))
                for slot,label in enumerate(("prompt","decode")):
                    actual=[tps(r,slot) for r in items]
                    ratios=[a/tps(b,slot) for a,b in zip(actual,ref)]
                    mid,lo,hi=interval(ratios,rng)
                    line.update({label+"_tps":stats.median(actual),label+"_ratio":mid,
                                 label+"_lo":lo,label+"_hi":hi,label+"_slowest_ratio":min(ratios)})
                for key in ("footprint","rss"):
                    peaks=[r[key]/b[key] for r,b in zip(items,ref)]
                    line.update({key+"_peak":max(r[key] for r in items),
                                 key+"_peak_ratio":max(r[key] for r in items)/max(b[key] for b in ref),
                                 key+"_max_pair":max(peaks)})
                for j,k in enumerate(["tokenize","load_warm","ttft","decode"]):
                    line[k+"_ms"]=stats.median(r["timing_ns"][j] for r in items)/1e6
                line["process_ms"]=stats.median(r["wall_ns"] for r in items)/1e6
                # Raw ratios for divergent rows are included for diagnosis only.
                line["comparable"]=int(not any(errs) and method in ("mlx","bf16"))
                rows.append(line)
    save(root/"cases.csv",rows)
    totals=[]
    # Keep all 18 matched cases together when resampling a round.
    blocks=[rng.choices(range(n),k=n) for _ in range(4000)]
    for method in methods:
        part=[r for r in rows if r["method"]==method]
        n_ok=sum(r["exact"] for r in part)
        total=sum(r["trials"] for r in part)
        out=dict(method=method,cases=len(part),exact=n_ok,total=total)
        for label in ("prompt","decode"):
            values=[r[label+"_ratio"] for r in part]
            out[label+"_geomean"]=stats.geometric_mean(values)
            slot=0 if label=="prompt" else 1
            pairs=[[tps(samples[r["model"],r["case"],method,t],slot)/
                    tps(samples[r["model"],r["case"],"mlx",t],slot) for t in range(1,n+1)]
                   for r in part]
            means=sorted(stats.geometric_mean(stats.median(p[j] for j in block) for p in pairs)
                        for block in blocks)
            out[label+"_geomean_lo"]=means[99]
            out[label+"_geomean_hi"]=means[3899]
            out[label+"_min"]=min(values)
            out[label+"_max"]=max(values)
            out[label+"_ci_lowest"]=min(r[label+"_lo"] for r in part)
        for key in ("footprint","rss"):
            out[key+"_max"]=max(r[key+"_peak_ratio"] for r in part)
            out[key+"_max_pair"]=max(r[key+"_max_pair"] for r in part)
        out["eligible"]=int(n>=10 and method=="bf16" and n_ok==total)
        out["thresholds"]=int(out["eligible"] and min(out["prompt_min"],out["decode_min"])>=.9
                              and max(out["prompt_geomean"],out["decode_geomean"])>=1.1
                              and max(out["footprint_max"],out["rss_max"])<=1.1)
        totals.append(out)
    save(root/"summary.csv",totals)
    print((root/"summary.csv").read_text(),end="")


if __name__=="__main__":
    main(Path(sys.argv[1]))
