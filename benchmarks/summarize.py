"""Validate every measured round and print the median of three launch medians."""

import csv
import math
import sys
from pathlib import Path
from statistics import median

CASES = {
    "dense1024": (1024, 1024),
    "square512": (512, 512),
    "rect768": (768, 1024),
    "grid": (1024, 2048),
}
METHODS = ("auto", "cpp_same", "cpp_one", "cpp_four", "gpu", "blas", "forced_three")


def read_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def checked(rows, key, expected):
    table = {key(r): r for r in rows}
    if set(table) != expected or len(table) != len(rows):
        raise ValueError("Unexpected, repeated or missing rows")
    return table


def ms(row, column="us"):
    value = float(row[column])
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Invalid duration {value}")
    return value / 1000 if column == "us" else value


def summarize(folder):
    print(
        "ms per call | "
        + " | ".join(METHODS)
        + " | cpp_four / auto | BLAS rounds with differences"
    )
    total = 0
    for name, (m, n) in CASES.items():
        medians = {method: [] for method in METHODS}
        different = 0
        expected = {(i, method) for i in range(1, 22) for method in METHODS}
        for launch in range(1, 4):
            path = folder / f"{name}-{launch}.csv"
            rows = checked(
                read_rows(path), lambda r: (int(r["round"]), r["method"]), expected
            )
            for (_, method), row in rows.items():
                bad = int(row["mismatches"])
                if not 0 <= bad <= m * n or (method != "blas" and bad):
                    raise ValueError(f"{path} {method} bit mismatches {bad}")
                different += int(bad != 0)
            for method in METHODS:
                medians[method].append(
                    median(ms(rows[i, method]) for i in range(1, 22))
                )
            total += 21 * m * n
        values = {key: median(samples) for key, samples in medians.items()}
        ratio = values["cpp_four"] / values["auto"]
        print(
            " | ".join(
                [
                    name,
                    *(f"{t:.3f}" for t in values.values()),
                    f"{ratio:.2f}x",
                    f"{different}/63",
                ]
            )
        )
    print(f"Auto vs ordered CPU reference: {total:,} FP32 elements, 0 bit mismatches.")
    phases = ("cold", "warm")
    cache = checked(
        read_rows(folder / "cache.csv"),
        lambda r: (int(r["pair"]), r["phase"]),
        {(i, p) for i in range(1, 4) for p in phases},
    )
    cold, warm = (
        median(ms(cache[i, p], "wall_ms") for i in range(1, 4)) for p in phases
    )
    print(
        f"Launch median: {cold:.3f} ms cold, {warm:.3f} ms warm ({1 - warm / cold:.2%} reduction)."
    )


if __name__ == "__main__":
    summarize(
        Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "results"
    )
