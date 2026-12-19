"""Publish only relative timings, counts, matching classes and uncertainty."""
from pathlib import Path
import csv
import sys
import json
from collections import Counter
import statistics
from overlap import reduce


def collect(raw,public):
    public.mkdir(parents=True,exist_ok=False)
    rows=[]
    checks=set()
    with (public/"intervals.csv").open("x",newline="") as output:
        writer=None
        for i in range(1,11):
            for mode in (0,1):
                p=raw/f"r{i}-{mode}"
                reduce(p)
                info=json.loads(p.with_suffix(".json").read_text())
                checks.add(info["labels_sha256"])
                label="serial" if mode else "concurrent"
                assert info["frames"]==360 and info["metal_rows"]==6144 and info["core_rows"] in (1024,2048)
                rows.append(dict(run=i,mode=label,**info))
                with p.with_suffix(".csv").open() as source:
                    frames=list(csv.DictReader(source))
                if len(frames)!=info["frames"]:
                    raise ValueError("frame count")
                for f in frames:
                    frame=dict(run=i,mode=label,**f)
                    if writer is None:
                        writer=csv.DictWriter(output,fieldnames=list(frame),lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(frame)
    assert len({(row["core_rows"],row["cpu_rows"],row["batch_rows"]) for row in rows})==1
    if len(checks)!=1:
        raise ValueError("output mismatch")
    with (public/"runs.csv").open("x",newline="")as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summarize(public)


def summarize(public):
    with (public/"runs.csv").open() as f:
        rows=list(csv.DictReader(f))
    with (public/"intervals.csv").open() as f:
        events=list(csv.DictReader(f))
    covered=Counter((r["mode"],r["run"]) for r in events)
    assert len(rows)==20 and len(events)==7200
    assert set(covered.values())=={360} and len(covered)==20
    assert len(set(r["labels_sha256"]for r in rows))==1
    output=[]
    for name in ("concurrent","serial"):
        group=[r for r in rows if r["mode"]==name]
        assert len(group)==10
        actual=[r for r in events if r["mode"]==name]
        summary=dict(mode=name,runs=len(group),frames=len(actual))
        for key in ("ane","gpu","gpu_ane","three_window","adjusted_window"):
            ns=sum(int(r[key+"_ns"]) for r in actual)
            count=sum(int(r[key+"_ns"])>0 for r in actual)
            assert sum(int(r[key+"_ns"]) for r in group)==ns
            assert sum(int(r[key+"_frames"]) for r in group)==count
            summary[key+"_ns"]=ns
            summary[key+"_frames"]=count
        summary["runs_with_overlap"]=sum(int(r["gpu_ane_frames"])>0 for r in group)
        summary["runs_with_adjusted_window"]=sum(int(r["adjusted_window_frames"])>0 for r in group)
        summary["missing_ane"]=sum(int(r["frames_without_ane"])for r in group)
        summary["clock_difference_over_2us"]=sum(int(r["clock_difference_ns"])>2000 for r in actual)
        output.append(summary)
    with (public/"summary.csv").open("w",newline="")as out:
        writer=csv.DictWriter(out,fieldnames=list(output[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    print((public/"summary.csv").read_text(),end="")


if __name__=="__main__":
    if len(sys.argv)==3:
        collect(Path(sys.argv[1]),Path(sys.argv[2]))
    elif len(sys.argv)==2:
        summarize(Path(sys.argv[1]))
    else:
        sys.exit("supply [private-prefix-dir] result-dir")
