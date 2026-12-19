"""Run a preregistered single-CPU comparison or recheck its log records offline."""

import argparse
import functools
import json
import math
import os
import random
import statistics
import subprocess as sp
import tempfile
import time
from pathlib import Path

REPS = {128: 7, 256: 5, 512: 3, 1024: 3}
PAIRS = 10
SEED = 140091
CONFIGS = [
    (language, order)
    for language in ("rattle", "fpp")
    for order in ("naive", "reordered")
] + [("fpp", "packed")]


def need(ok, label):
    if not ok:
        raise ValueError(label)


@functools.cache
def expected(n):
    state = 42
    columns = [0] * n
    for _ in range(n):
        for i in range(n):
            state = (1103515245 * state + 12345) % 2147483648
            columns[i] += (state >> 16) % 1000
    total = 0
    for col in columns:
        row = 0
        for _ in range(n):
            state = (1103515245 * state + 12345) % 2147483648
            row += (state >> 16) % 1000
        total += col * row
    return total


def schedule():
    rng = random.Random(SEED)
    tasks = [(n, i) for n in REPS for i in range(1, PAIRS + 1)]
    rng.shuffle(tasks)
    for k, (n, i) in enumerate(tasks, 1):
        configs = CONFIGS.copy()
        rng.shuffle(configs)
        for j, (language, variant) in enumerate(configs, 1):
            yield {
                "block": k,
                "trial": i,
                "position": j,
                "n": n,
                "reps": REPS[n],
                "language": language,
                "variant": variant,
            }


def parse(text, task):
    n, reps = task["n"], task["reps"]
    if task["language"] == "rattle":
        fields = text.strip().split()
        need(fields and fields[0] == "RESULT", "Rattle header")
        obs = dict(x.split("=", 1) for x in fields[1:])
        need(
            obs["variant"] == task["variant"]
            and obs["threads"] == "1"
            and obs["lang"] == "rattle-rust-dialect",
            "Rattle variant",
        )
        need(int(obs["n"]) == n and int(obs["reps"]) == reps, "Rattle arguments")
        result = {
            "median_ms": float(obs["median_ms"]),
            "min_ms": float(obs["min_ms"]),
            "checksum": int(obs["checksum"]),
        }
    else:
        fields = text.strip().split()
        need(
            len(fields) == 2 * reps + 2
            and fields[0:-2:2] == ["time"] * reps
            and fields[-2] == "checksum",
            "F++ result shape",
        )
        times = [float(v) * 1000 for v in fields[1:-2:2]]
        need(all(math.isfinite(t) and t > 0 for t in times), "timing")
        result = {
            "median_ms": statistics.median(times),
            "min_ms": min(times),
            "checksum": int(fields[-1]),
        }
    need(0 < result["min_ms"] <= result["median_ms"] < 300000, "timer")
    need(result["checksum"] == expected(n), "checksum")
    return result


def thermal():
    values = []
    for path in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
        try:
            values.append(int(path.read_text().strip()))
        except (OSError, ValueError):
            continue
    return values


def measure(targets):
    cpu = min(os.sched_getaffinity(0))
    machine = next(
        s.split(":", 1)[1].strip()
        for s in Path("/proc/cpuinfo").read_text().splitlines()
        if s.startswith("model name")
    )
    print(
        "FPP_MACHINE",
        json.dumps({"cpu": machine, "logical_cpu": cpu, "seed": SEED, "reps": REPS}),
        flush=True,
    )
    output = []
    with tempfile.TemporaryDirectory(prefix="fpp-int-") as folder:
        rss = Path(folder) / "usage"
        for task in schedule():
            row = {**task, "load": os.getloadavg()[0], "thermal_mC": thermal()}
            args = [
                "/usr/bin/time",
                "-f",
                "%M",
                "-o",
                rss,
                "taskset",
                "-c",
                str(cpu),
                targets[task["language"]],
                task["variant"],
                str(task["n"]),
                str(task["reps"]),
            ]
            start = time.monotonic_ns()
            try:
                result = sp.run(
                    args,
                    cwd=folder,
                    text=True,
                    capture_output=True,
                    check=True,
                    timeout=300,
                )
                row["wall_ns"] = time.monotonic_ns() - start
                row["rss_kib"] = int(rss.read_text().strip())
                row.update(parse(result.stdout, task))
                row["success"] = True
            except (ValueError, KeyError, OSError, sp.SubprocessError) as exc:
                row["success"] = False
                row["failure"] = type(exc).__name__
                if isinstance(exc, sp.CalledProcessError):
                    row["exit_code"] = exc.returncode
            print("FPP_I32", json.dumps(row, separators=(",", ":")), flush=True)
            output.append(row)
    return output


def summarize(rows):
    failed = 0
    order = {}
    for expected_task, row in zip(schedule(), rows, strict=True):
        need(all(row[k] == v for k, v in expected_task.items()), "changed schedule")
        if not row["success"]:
            failed += 1
            continue
        n = row["n"]
        need(
            row["checksum"] == expected(n)
            and row["rss_kib"] > 0
            and row["wall_ns"] >= 1_000_000_000,
            "process",
        )
        need(0 < row["min_ms"] <= row["median_ms"] < 300000, "timing")
        order[n, row["trial"], row["variant"], row["language"]] = row
    print("Recorded", len(rows), "failures", failed, flush=True)
    for n in REPS:
        for variant in ("naive", "reordered", "packed"):
            methods = ["fpp"] if variant == "packed" else ["rattle", "fpp"]
            sets = [
                [order.get((n, i, variant, language)) for i in range(1, PAIRS + 1)]
                for language in methods
            ]
            if any(x is None for group in sets for x in group):
                print(n, variant, "incomplete")
                continue
            metrics = {}
            for key in ("median_ms", "wall_ns", "rss_kib"):
                lists = [[r[key] for r in group] for group in sets]
                results = [round(statistics.median(t), 6) for t in lists]
                if len(lists) == 2:
                    ratios = sorted(a / b for a, b in zip(*lists, strict=True))
                    results.extend(
                        round(x, 6)
                        for x in (
                            statistics.median(ratios),
                            ratios[1],
                            ratios[-2],
                            ratios[0],
                            ratios[-1],
                        )
                    )
                metrics[key] = results
            print("FPP_SUMMARY", n, variant, json.dumps(metrics))
    need(failed == 0, "one or more failed measurements")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path)
    parser.add_argument("--fpp", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    if args.replay:
        rows = [json.loads(s) for s in args.replay.read_text().splitlines()]
    else:
        if not args.rattle or not args.fpp:
            parser.error("pass both executables or a replay")
        rows = measure({"fpp": args.fpp.resolve(), "rattle": args.rattle.resolve()})
    summarize(rows)


if __name__ == "__main__":
    main()
