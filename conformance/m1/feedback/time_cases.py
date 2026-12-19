"""Paired standalone CPU runs with the same inputs and bitwise output checks."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import random
import statistics
import subprocess as sp
import tempfile
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "e799cdbab7fac80f41afde01ade362c2b965f6a3"
SEED = 20261219
CASES = ("sample_pi", "reciprocals")
MODES = ("clang", "base_cpu", "base_llvm", "cpu", "llvm")


def output(command, **kwargs):
    return sp.check_output(list(map(str, command)), text=True, timeout=240, **kwargs).strip()


def identity(root):
    if output(["git", "-C", root, "status", "--porcelain", "--", "compiler", "fpp"]):
        raise ValueError("benchmark requires clean compiler sources")
    return output(["git", "-C", root, "rev-parse", "HEAD"])


def build(source, mode, destination, baseline, *, cache=False):
    if mode == "clang":
        command = ["clang", "-std=c17", "-O3", "-ffp-contract=off", HERE/(source+".c")]
    else:
        program = (baseline if mode.startswith("base_") else ROOT)/"fpp"
        command = [program, "build", HERE/(source+".fplus"), "--"+mode.split("_")[-1]]
        if cache:
            command += ["--cache"]
    before = perf_counter_ns()
    output([*command, "-o", destination])
    return perf_counter_ns()-before


def measure(exe, count):
    t = perf_counter_ns()
    data = output([exe, count]).split()
    wall = perf_counter_ns()-t
    kernel = float(data.pop())
    values = [*map(int, data[:-1]), float(data[-1]).hex()]
    if not (0 < kernel <= wall/1e9 + .001):
        raise ValueError("inconsistent timers")
    return {"values": values, "kernel_s": kernel, "wall_ns": wall}


def calculate(data):
    """Keep the second and penultimate order statistics as descriptive ranges."""
    rows = data["trials"]
    n = data["rounds"]
    if len(rows) != len(CASES)*n*len(MODES):
        raise ValueError("missing trials")
    rng = random.Random(SEED)
    result = {}
    for offset, case in enumerate(CASES):
        records = {}
        ref = None
        i = offset*n*len(MODES)
        for r in range(n):
            for mode in rng.sample(MODES, len(MODES)):
                row = rows[i]
                i += 1
                if (row["case"], row["trial"], row["mode"]) != (case, r, mode):
                    raise ValueError("trial order changed")
                ref = ref or row["values"]
                if row["values"] != ref or not (0 < row["kernel_s"] <= row["wall_ns"]/1e9+.001):
                    raise ValueError("output mismatch or invalid clock")
                records[r, mode] = row
        result[case] = {"values": ref}
        for mode in MODES:
            item = {}
            for clock in ("kernel_s", "wall_ns"):
                times = [records[r, mode][clock] for r in range(n)]
                item[clock] = statistics.median(times)
                if mode in ("cpu", "llvm"):
                    for base in ("clang", "base_"+mode):
                        ratios = sorted(records[r, base][clock]/times[r] for r in range(n))
                        item[base+"_over_"+clock] = [ratios[1], statistics.median(ratios), ratios[-2]]
            result[case][mode] = item
    for key, samples in data["solve_build_s"].items():
        if len(samples) != 7 or min(samples) <= 0:
            raise ValueError("solve build records")
        result["solve_"+key+"_s"] = statistics.median(samples)
    return result


def benchmark(args, d):
    base = args.baseline.resolve()
    if identity(base) != BASE or args.rounds < 7 or not (0 < args.samples <= 2**53):
        raise ValueError("check baseline, rounds or sample count")
    data = {"revision": identity(ROOT), "baseline": BASE, "seed": SEED, "samples": args.samples,
            "rounds": args.rounds, "toolchain": {}, "os": [platform.system(), platform.release(), platform.machine()],
            "trials": [], "solve_build_s": {k: [] for k in ("base_cpu","cpu","cache")}}
    if platform.system() == "Darwin":
        data["cpu"] = output(["sysctl", "-n", "machdep.cpu.brand_string"])
    for tool in ("clang", "gfortran", "flang"):
        data["toolchain"][tool] = output([tool, "--version"]).splitlines()[0]
    data["inputs"] = {file.name: hashlib.sha256(file.read_bytes()).hexdigest()
                      for file in sorted(HERE.iterdir()) if file.suffix in (".fplus", ".c")}
    rng = random.Random(SEED)
    for case in CASES:
        for mode in MODES:
            build(case, mode, d/mode, base)
        # One full warm-up per mode, checked but excluded from all summaries.
        warm = [measure(d/mode, args.samples)["values"] for mode in MODES]
        if any(values != warm[0] for values in warm):
            raise ValueError(warm)
        for trial in range(args.rounds):
            for mode in rng.sample(MODES, len(MODES)):
                sample = measure(d/mode, args.samples)
                if sample["values"] != warm[0]:
                    raise ValueError((trial, case, mode, sample))
                data["trials"].append({"case": case, "trial": trial, "mode": mode, **sample})
        print("PASS", case, warm[0], args.rounds, "paired rounds", flush=True)
    # The front ends are already built. Each uncached invocation recompiles
    # the application. Warm cache hits use the ordinary verified app cache.
    app = d/"solve"
    build("solve", "cpu", app, base, cache=True)
    for _ in range(7):
        for tag in rng.sample(list(data["solve_build_s"]), 3):
            ns = build("solve", "base_cpu" if tag == "base_cpu" else "cpu", app, base, cache=tag=="cache")
            if list(map(float, output([app]).split())) != [15., 0.]:
                raise ValueError("wrong solve result")
            data["solve_build_s"][tag].append(ns/1e9)
    data["summary"] = calculate(data)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, help="clean preview checkout at "+BASE)
    p.add_argument("--samples", type=int, default=50000000)
    p.add_argument("--rounds", type=int, default=15)
    p.add_argument("--json", type=Path, required=True)
    options = p.parse_args()
    if options.baseline:
        with tempfile.TemporaryDirectory(prefix="fpp-scalar-") as tmp:
            record = benchmark(options, Path(tmp))
            options.json.write_text(json.dumps(record, indent=2, allow_nan=False)+"\n")
    else:
        record = json.loads(options.json.read_text())
        if calculate(record) != record["summary"]:
            raise ValueError("summary mismatch")
        for name, digest in record["inputs"].items():
            if Path(name).name != name or hashlib.sha256((HERE/name).read_bytes()).hexdigest() != digest:
                raise ValueError("input mismatch")
    for case in CASES:
        table = record["summary"][case]
        print(case, {mode: round(table[mode]["kernel_s"], 6) for mode in MODES})
    print({k: round(v, 6) for k,v in record["summary"].items() if k.startswith("solve")})
