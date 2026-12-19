"""Recalculate the public accuracy totals and balanced timing medians without MPFR or a network."""

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "results/rounding"
METHODS = ("regular", "fp64", "wide", "guarded")


def need(condition, label):
    if not condition:
        raise ValueError(label)


def counts(name, rows, expected):
    need(len(rows) == 9, "function count")
    total = [
        sum(x[k] for x in rows.values())
        for k in (
            "count",
            "regular_miss",
            "fp64_miss",
            "wide_miss",
            "guarded_miss",
            "wide_calls",
        )
    ]
    need(total == expected, name)
    for row in rows.values():
        for method in METHODS:
            misses = row[method + "_miss"]
            need(
                0 <= misses <= row["count"]
                and row[method + "_max_ulp"] == int(misses > 0),
                "distance",
            )
    print("PASS", name, *total)


def main():
    p = json.loads((DATA / "m5.json").read_bytes())
    need(
        p["rattle_binary_run"] is False and p["correction_constants_checked"] == 31,
        "source comparison",
    )
    for filename, h in p["programs"].items():
        need(hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == h, filename)
    need(p["backends"]["GNU"] == p["backends"]["LLVM"], "F++ output digests")
    regular = p["backends"]["GNU"]["groups"]
    counts("boundary", regular["boundary"], [31, 25, 31, 0, 0, 31])
    counts("neighbors", regular["neighbors"], [31744, 122, 0, 0, 0, 16])
    counts("random", regular["random"], [36864, 68, 0, 0, 0, 0])
    held = {}
    for name, record in p["held_out"]["groups"].items():
        need(record["GNU"] == record["LLVM"], name)
        held[name] = record["GNU"]
    counts("held_out", held, [589824, 26492, 0, 0, 0, 0])
    samples = {(backend, mode): [] for backend in ("GNU", "LLVM") for mode in METHODS}
    for file in ("first.csv", "replay.csv"):
        with (DATA / file).open() as stream:
            trial = list(csv.DictReader(stream))
        need(len(trial) == 96, "missing timing row")
        seen = set()
        for row in trial:
            backend, mode = row["backend"], row["method"]
            n, pos = int(row["trial"]), int(row["order"])
            need(
                1 <= n <= 12 and 1 <= pos <= 4 and METHODS[(n + pos - 2) % 4] == mode,
                "rotation",
            )
            key = backend, n, mode
            need(
                key not in seen and int(row["items"]) == p["total"] == 68639, "pairing"
            )
            seen.add(key)
            elapsed = float(row["seconds"])
            need(
                math.isfinite(elapsed)
                and elapsed > 0
                and math.isfinite(float(row["checksum"])),
                "timer",
            )
            samples[backend, mode].append(1e9 * elapsed / p["total"])
        for backend in ("GNU", "LLVM"):
            for n in range(1, 13):
                pair = [
                    float(r["checksum"])
                    for r in trial
                    if r["backend"] == backend
                    and int(r["trial"]) == n
                    and r["method"] in ("wide", "guarded")
                ]
                need(len(pair) == 2 and pair[0] == pair[1], "timing checksum")
    for key, values in samples.items():
        need(len(values) == 24, "unbalanced timing")
        print(*key, round(median(values), 3), "ns/item")


if __name__ == "__main__":
    main()
