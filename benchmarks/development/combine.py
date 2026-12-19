"""Independently recompute the paired ratios and sensitivity from recorded clock events."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import random
from statistics import geometric_mean, median

HERE = Path(__file__).resolve().parent
EXT = {"fpp": "fplus", "python": "py", "go": "go"}


def check(condition, item):
    if not condition:
        raise ValueError(f"inconsistent record: {item}")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def read(directory):
    prior = "0" * 64
    raw = []
    for line in (directory / "steps.jsonl").read_text().splitlines():
        row = json.loads(line)
        check(row["previous"] == prior, "prior")
        prior = row.pop("checksum")
        body = json.dumps(row, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        check(sha256(body.encode()).hexdigest() == prior, "checksum")
        raw.append(row)
    setup = raw[0]
    result = json.loads((directory / "results/result.json").read_text())
    check(result["twenty_inputs_rechecked"] and result["timing_signature"] == prior, "replay")
    for name, expected in setup["controller"].items():
        check(digest(HERE / name) == expected, name)
    for name in ("order", "cases"):
        check(digest(directory / (name + ".json")) == setup[name], name)
    order = json.loads((directory / "order.json").read_text())
    check(len(order) == 36 and len(raw) == 1 + result["programs"] + result["attempts"], "length")
    programs = table(directory / "results/programs.csv")
    times = {}
    start = None
    i = 0
    last = 0
    positions = {}
    for event in raw[1:]:
        expected = order[i]
        check(all(event[k] == v for k, v in expected.items()), expected)
        check(event["monotonic_ns"] > last, "non-monotonic time")
        last = event["monotonic_ns"]
        if event["event"] == "start":
            check(start is None, "overlap")
            start = last
            continue
        check(event["event"] == "attempt" and start is not None, "attempt")
        check(start < event["submitted_ns"] < last, "submit")
        check(last - start == event["elapsed_ns"], "elapsed")
        check(digest(directory / "drafts" / event["draft"]) == event["source_sha256"], "draft")
        if not event["passed"]:
            continue
        name, lang = event["task"], event["language"]
        check(digest(directory / "accepted" / name / ("main." + EXT[lang])) == event["source_sha256"], name)
        check(event["ran"] == 10 and event["bad"] == 0, "test")
        seconds = (last - start) / 1e9
        check(float(programs[i]["total_seconds"]) == seconds, "program seconds")
        check(lang not in times.setdefault(name, {}), "repeated language")
        times[name][lang] = seconds
        if lang == "fpp":
            positions[name] = event["position"]
        start = None
        i += 1
    check(i == 36 and start is None, "unfinished")
    check(Counter(positions.values()) == {1: 4, 2: 4, 3: 4}, "order balance")
    values = []
    for row in table(directory / "results/tasks.csv"):
        name = row["task"]
        t = times.pop(name)
        ratios = {k: t["fpp"] / t[k] for k in ("python", "go")}
        ratios["faster"] = max(ratios.values())
        for k, v in ratios.items():
            check(math.isclose(v, float(row["vs_" + k]), rel_tol=1e-13), name)
        values.append(dict(task=name, area=row["area"], position=positions[name], **ratios))
    check(not times and len(values) == 12, "unpaired")
    return values


def analyze(r1, r2):
    combined = r1 + r2
    check(len(set(p["task"] for p in combined)) == 24, "repeated task")
    rows = []
    for label, records in (("first", r1), ("second", r2), ("pooled", combined)):
        for k in ("python", "go", "faster"):
            rng = random.Random(491027)
            values = [p[k] for p in records]
            # Preserve the planned contribution of each round to the pooled sample.
            groups = [values[:12], values[12:]] if len(records) == 24 else [values]
            b = sorted(median([x for g in groups for x in rng.choices(g, k=len(g))])
                       for _ in range(10000))
            leave_out = [median(values[:i] + values[i+1:]) for i in range(len(values))]
            rows.append(dict(round=label, comparison=k, n=len(records),
                             median=median(values), geometric_mean=geometric_mean(values),
                             low=b[249], high=b[9749], worst=max(values),
                             tasks_within_110=sum(x <= 1.1 for x in values),
                             median_pass=int(median(values) <= 1.1),
                             leave_one_min=min(leave_out), leave_one_max=max(leave_out)))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    options = ap.parse_args()
    cohorts = [read(HERE / name) for name in ("round1", "round2")]
    rows = analyze(*cohorts)
    with options.out.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("PASS 72 sources and clocks, 24 paired tasks, stratified bootstrap and leave-one-out")
