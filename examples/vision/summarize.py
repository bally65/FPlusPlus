"""Compare each seed to the fastest tested torch method for that phase."""
from pathlib import Path
from statistics import median
from collections import Counter
import csv
import json
import random
import sys


def write(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k:round(v,8) if isinstance(v,float) else v for k,v in row.items()})


def bounds(values,rng):
    m=sorted(median(rng.choices(values,k=len(values))) for _ in range(4000))
    return m[99],m[3899]


def main(d):
    rng=random.Random(53729)
    config=json.loads((d/"config.json").read_text())
    rows=[json.loads(line) for line in (d/"measurements.jsonl").read_text().splitlines()]
    records={(r["method"],r["trial"]):r for r in rows}
    methods=config["methods"]
    torch=[m for m in methods if m.startswith("pt")]
    trials=list(range(1,config["trials"]+1))
    assert len(records)==len(rows)==len(methods)*len(trials)
    within=[]
    baselines={}
    infer={}
    for i in trials:
        batch=[records[m,i] for m in torch]
        baselines[i]=min(batch,key=lambda row:row["train"][1])
        infer[i]=min(batch,key=lambda row:row["infer"][1])
    for method in methods:
        for i in trials:
            record=records[method,i]
            ref=baselines[i]
            dt=ref["train"][1]/record["train"][1]
            di=infer[i]["infer"][1]/record["infer"][1]
            test_loss,correct=record["test"]
            delta=(correct-ref["test"][1])/100
            gap=test_loss-ref["test"][0]
            validation=record["epochs"][-1][2]
            quality=validation<=.12 and correct>=9700 and delta>=-.20 and gap<=.01
            within.append(dict(method=method,trial=i,fastest_train=ref["method"],
                fastest_infer=infer[i]["method"],step_ratio=dt,infer_ratio=di,
                steps_s=record["train"][0]/record["train"][1],
                images_s=record["infer"][0]/record["infer"][1],valid_loss=validation,
                test_loss=test_loss,test_pct=correct/100,gap_pp=delta,loss_diff=gap,
                different_classes=record["different_classes_vs_gnu"],
                replay_errors=record.get("torch_replay_errors",""),
                same_checkpoint=record.get("same_snapshot_as_gnu",""),
                peak_rss=record["rss"],peak_footprint=record["footprint"],process_s=record["wall_ns"]/1e9,
                quality=int(quality)))
    write(d/"pairs.csv",within)
    table=[]
    for m in methods:
        selected=[r for r in within if r["method"]==m]
        def vals(k):return [r[k] for r in selected]
        tm=median(vals("step_ratio"))
        lo,hi=bounds(vals("step_ratio"),rng)
        im=median(vals("infer_ratio"))
        il,ih=bounds(vals("infer_ratio"),rng)
        ok=sum(vals("quality"))
        table.append(dict(method=m,trials=len(trials),median_steps=median(vals("steps_s")),
            step_ratio=tm,lo=lo,hi=hi,worst_step_ratio=min(vals("step_ratio")),
            median_images=median(vals("images_s")),inference_ratio=im,infer_lo=il,infer_hi=ih,
            min_pct=min(vals("test_pct")),median_pct=median(vals("test_pct")),max_pct=max(vals("test_pct")),
            worst_gap_pp=min(vals("gap_pp")),max_loss_gap=max(vals("loss_diff")),
            passed_quality=ok,peak_rss=max(vals("peak_rss")),peak_footprint=max(vals("peak_footprint")),
            replay_errors=sum(vals("replay_errors")) if m not in torch else "",
            checkpoints_equal=sum(vals("same_checkpoint")) if m not in torch else "",
            b05=int(tm>=.9 and ok==len(trials) and len(trials)>=10) if m not in torch else ""))
    write(d/"summary.csv",table)
    print(Counter(b["method"] for b in baselines.values()))
    print((d/"summary.csv").read_text(),end="")


if __name__=="__main__":
    main(Path(sys.argv[1]))
