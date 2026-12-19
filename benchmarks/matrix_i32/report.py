"""Validate the public records and recalculate all paired interval and cost columns."""

import csv
import hashlib
import io
import json
import statistics
import sys
from pathlib import Path

import run

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "results/matrix_i32"
SHA = "a08a01afd909a5f9a2f2e0dfa609b0c3b70bed299090ca1d5b4ae5d59a39302e"


def calculate():
    data = (DIR / "epyc.jsonl").read_bytes()
    run.need(hashlib.sha256(data).hexdigest() == SHA, "benchmark data")
    records = [json.loads(l) for l in data.splitlines()]
    run.summarize(records)
    group = {(r["n"], r["variant"], r["language"], r["trial"]): r for r in records}
    run.need(len(group) == 200, "uniqueness")
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "n",
            "variant",
            "language",
            "processes",
            "repetitions",
            "kernel_ms",
            "process_wall_ms",
            "peak_rss_mib",
            "paired_speedup",
            "lower",
            "upper",
            "slowest_ratio",
            "fastest_ratio",
            "paired_time_cost",
            "wall_speedup",
            "rss_cost",
            "threshold",
        ]
    )
    median = statistics.median
    for n in run.REPS:
        for variant in ("naive", "reordered", "packed"):
            for lang in ("rattle", "fpp"):
                if lang == "rattle" and variant == "packed":
                    continue
                selected = [group[n, variant, lang, i] for i in range(1, 11)]
                head = [
                    n,
                    variant,
                    lang,
                    len(selected),
                    run.REPS[n],
                    round(median(r["median_ms"] for r in selected), 6),
                    round(median(r["wall_ns"] for r in selected) / 1e6, 6),
                    round(median(r["rss_kib"] for r in selected) / 1024, 4),
                ]
                if variant == "packed" or lang == "rattle":
                    w.writerow(
                        head
                        + [""] * 8
                        + ["separate" if variant == "packed" else "reference"]
                    )
                    continue

                def ratios(key, reverse=False, cases=selected):
                    values = []
                    for row in cases:
                        reference = group[
                            row["n"], row["variant"], "rattle", row["trial"]
                        ]
                        a, b = reference[key], row[key]
                        values.append(b / a if reverse else a / b)
                    return sorted(values)

                k = ratios("median_ms")
                measured = [
                    median(k),
                    k[1],
                    k[-2],
                    min(k),
                    max(k),
                    median(ratios("median_ms", True)),
                    median(ratios("wall_ns")),
                    median(ratios("rss_kib", True)),
                ]
                grade = (
                    "strong"
                    if k[1] >= 1.25
                    else "noninferior"
                    if k[1] >= 0.97
                    else "below"
                )
                w.writerow([*head, *(round(v, 6) for v in measured), grade])
    return out.getvalue()


if __name__ == "__main__":
    summary = calculate()
    if sys.argv[1:] == ["--print"]:
        print(summary, end="")
    elif sys.argv[1:] == ["--write"]:
        (DIR / "summary.csv").write_text(summary)
    elif not sys.argv[1:]:
        run.need(
            (DIR / "summary.csv").read_text() == summary, "published table changed"
        )
        print(
            "PASS 200 process records, eight matched configurations and four separate packing runs"
        )
    else:
        raise SystemExit("expected --print, --write or no option")
