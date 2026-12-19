"""Produce a self-contained viewer from just the published, relative records."""
from pathlib import Path
import csv
import json
import sys

def spans(text):
    return [list(map(int,p.split("-"))) for p in text.split("|") if p]

def render(src,out):
    fields=["cpu_start","cpu_end","thread_cpu_ns","core_start","core_end",
            "ane_ns","gpu_ns","gpu_ane_ns","three_window_ns","adjusted_window_ns","clock_difference_ns"]
    data=[[[] for i in range(10)] for m in range(2)]
    with (src/"intervals.csv").open() as f:
        for row in csv.DictReader(f):
            run=data[int(row["mode"]=="serial")][int(row["run"])-1]
            assert int(row["frame"])==len(run)+1
            run.append([int(row[k]) for k in fields]+[spans(row["gpu_intervals"]),spans(row["ane_intervals"]),[]])
    assert all(len(r)==360 for mode in data for r in mode)
    with (src/"summary.csv").open() as f:
        totals=list(csv.DictReader(f))
    for mode,d in enumerate(data):
        for k,j in [("gpu_ane_frames",7),("three_window_frames",8),("adjusted_window_frames",9)]:
            assert sum(i[j]>0 for run in d for i in run)==int(totals[mode][k])
    points=src/"cpu_samples.csv"
    if points.exists():
        from cpu_samples import verify
        verify(src,src)
        with points.open() as f:
            for row in csv.DictReader(f):
                item=data[int(row["mode"]=="serial")][int(row["run"])-1][int(row["frame"])-1]
                item[13].append([int(row[k]) for k in ("relative_ns","core","sgemm","both","interior")])
    template=Path(__file__).with_name("viewer.template").read_text()
    with (src/"runs.csv").open() as f:
        runs=list(csv.DictReader(f))
    assert len(runs)==20
    counts={(r["cpu_rows"],r["metal_rows"],r["core_rows"]) for r in runs}
    if counts=={("1808","6144","2048")}:
        template=template.replace("2,832 張","1,808 張").replace("1,024 張","2,048 張")
        template=template.replace("784 → 128 → 64 → 10","784 → 512 → 256 → 10")
        template=template.replace("F++ · M5 裝置時間軸","F++ · M5 寬網路時間軸")
        template=template.replace("M5 / INSTRUMENTS","M5 / WIDE")
    else:
        assert counts=={("2832","6144","1024")}
    template=template.replace("__CPU_LOG__",json.dumps(points.exists()))
    out.write_text(template.replace("__FPP_DATA__",json.dumps(data,separators=(",",":"))))
    print(out.name,out.stat().st_size,"bytes with 20 sessions and 7200 batches")

if __name__=="__main__":
    render(Path(sys.argv[1]),Path(sys.argv[2]))
