"""Match actual Running CPU samples to accelerator events, with a serial control.

Only publish relative times for the host classification worker. The point samples
are observations, never intervals. In particular their profiler weights are not
durations of concurrent work.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

from overlap import load, merged

GUARD = 5000
MODES = ("concurrent", "serial")


def require(ok, error):
    if not ok:
        raise ValueError(error)


def read_csv(file):
    with file.open(newline="") as f:
        return list(csv.DictReader(f))


def write_csv(file, rows):
    with file.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def samples(path, pid):
    tree = ET.parse(path)
    refs = {x.get("id"): x for x in tree.iter() if x.get("id")}

    def ref(x):
        return refs[x.get("ref")] if x.get("ref") else x

    for row in tree.iter("row"):
        c = list(map(ref, row))
        require(c[0].tag == "sample-time" and c[6].tag in ("tagged-backtrace", "sentinel"), "unexpected schema")
        if c[6].tag == "sentinel":
            continue  # Missing stack. Never assign such a sample to our worker.
        if c[2].get("fmt") != f"classify ({pid})" or c[4].get("fmt") != "Running":
            continue
        if not c[1].get("fmt", "").startswith("Main Thread "):
            continue
        stack = [ref(frame).get("name", "") for frame in c[6].iter("frame")]
        if "fpp_v_cpu" not in stack or not any("_MOD_cpu_predict" in frame for frame in stack):
            continue
        yield int(c[0].text), int(c[3].text), int("cblas_sgemm" in stack)


def spans(s):
    return [tuple(map(int, row.split("-"))) for row in s.split("|") if row]


def inside(t, events, guard=0):
    return any(start + guard <= t < end - guard for start, end in events)


def mark(t, row):
    gpu = spans(row["gpu_intervals"])
    ane = spans(row["ane_intervals"])
    cpu = [(int(row["cpu_start"]), int(row["cpu_end"]))]
    require(inside(t, cpu), "not in worker call")
    g = inside(t, gpu)
    a = inside(t, ane)
    strict = (int(row["clock_difference_ns"]) <= 2000 and
              all(inside(t, events, GUARD) for events in (cpu, gpu, ane)))
    return dict(gpu=int(g), ane=int(a), both=int(g and a), interior=int(strict))


def interval_rows(public):
    result = defaultdict(list)
    for row in read_csv(public / "intervals.csv"):
        bucket = result[int(row["run"]), row["mode"]]
        require(int(row["frame"]) == len(bucket)+1, "missing frame")
        bucket.append(row)
    require(set(result) == {(run, m) for run in range(1,11) for m in MODES}, "missing sessions")
    for rows in result.values():
        require(len(rows) == 360, "wrong session length")
        require(all(int(x["cpu_end"]) <= int(y["cpu_start"]) for x,y in zip(rows, rows[1:])),
                "overlapping main thread windows")
    return result


def clock_origin(prefix, pid, rows):
    # Both profiler tables use the same Instruments clock. Reconstruct the
    # relative origin from the published GPU spans, then verify *every* edge.
    groups = defaultdict(list)
    for s,e,v in load(str(prefix), "metal-gpu-intervals"):
        if v[2]=="Compute" and v[7]=="Active" and v[10]==f"classify ({pid})" and "Compute Command" in v[6]:
            groups[v[15]].append((s,e))
    require(len(groups)==len(rows)+6, "incomplete Metal trace")
    groups = sorted(merged(r) for r in groups.values())[6:]
    zero = groups[0][0][0]-spans(rows[0]["gpu_intervals"])[0][0]
    for signals,row in zip(groups, rows, strict=True):
        require([(s-zero,e-zero) for s,e in signals] == spans(row["gpu_intervals"]), "wrong timeline")
    return zero


def extract(public, raw, cpu, out):
    dataset = []
    for (run,mode),frames in interval_rows(public).items():
        prefix = raw / f"r{run}-{MODES.index(mode)}"
        pid = int(prefix.with_suffix(".pid").read_text())
        zero = clock_origin(prefix, pid, frames)
        times = [int(row["cpu_start"]) for row in frames]
        points = samples(cpu / (prefix.name+"-time-profile.xml"), pid)
        for absolute,core,blas in points:
            t = absolute-zero
            i = bisect_right(times, t)-1
            if i < 0 or t >= int(frames[i]["cpu_end"]):
                continue
            dataset.append(dict(run=run, mode=mode, frame=i+1, relative_ns=t, core=core, sgemm=blas,
                                **mark(t, frames[i])))
    write_csv(out / "cpu_samples.csv", dataset)
    summary = verify(public, out, True)
    write_csv(out / "cpu_summary.csv", summary)


def verify(public, out, building=False):
    frames = interval_rows(public)
    observed = defaultdict(list)
    unique = set()
    for row in read_csv(out / "cpu_samples.csv"):
        key = (int(row["run"]), row["mode"])
        i = int(row["frame"])
        t = int(row["relative_ns"])
        require(key in frames and 1 <= i <= 360, "unknown frame")
        require((key,t) not in unique, "repeated sample")
        unique.add((key,t))
        require(row["sgemm"] in ("0","1") and 0 <= int(row["core"]) < 256, "metadata")
        for k,v in mark(t,frames[key][i-1]).items():
            require(int(row[k]) == v, f"incorrect overlap at {key} {i} {t}")
        observed[key].append(row)
    summary = []
    for (run,mode) in frames:
        points = observed[run,mode]
        require(points, "no samples for this session")
        selected = [p for p in points if int(p["both"])]
        strict = [p for p in points if int(p["interior"])]
        require(mode!="serial" or not selected, "unexpected serial overlap")
        summary.append(dict(run=run, mode=mode, cpu_samples=len(points), sampled_frames=len({p["frame"] for p in points}),
                            triple_points=len(selected), triple_frames=len({p["frame"] for p in selected}),
                            interior_points=len(strict), interior_frames=len({p["frame"] for p in strict}),
                            interior_sgemm=sum(int(p["sgemm"]) for p in strict)))
    if not building:
        expected = read_csv(out / "cpu_summary.csv")
        require(expected == [{k:str(v) for k,v in r.items()} for r in summary], "inconsistent summary")
    for m in MODES:
        records = [r for r in summary if r["mode"] == m]
        totals = {k:sum(row[k] for row in records) for k in list(records[0])[2:]}
        print(m, totals, "sessions with interior samples", sum(r["interior_points"]>0 for r in records))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("public", type=Path)
    ap.add_argument("--extract", nargs=3, type=Path, metavar=("PRIVATE_TRACES", "TIME_PROFILES", "NEW_OUTPUT"))
    args = ap.parse_args()
    if args.extract:
        raw, cpu, output = args.extract
        output.mkdir(exist_ok=False)
        extract(args.public, raw, cpu, output)
    else:
        verify(args.public, args.public)
