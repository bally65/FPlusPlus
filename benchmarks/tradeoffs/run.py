"""Paired M5 builds and execution. Each observation has an independent app cache."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import platform
import random
import re
import shutil
import subprocess as sp
import tempfile
from time import monotonic_ns

from programs import ABSTRACTION, SPECIALIZATION, OBSERVATION, affine, versions

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FPP = ROOT / "fpp"
FC = os.environ.get("FC", "gfortran")


def require(value, message):
    if not value:
        raise ValueError(message)


def invoke(cmd, folder, env, rejection=False):
    start = monotonic_ns()
    p = sp.run(["/usr/bin/time", "-l", *cmd], cwd=folder, capture_output=True,
               text=True, env=env, timeout=420)
    elapsed = (monotonic_ns()-start)/1e6
    if rejection:
        require(p.returncode > 0 and "FPP_MAX_SPECIALIZATIONS" in p.stderr, p.stderr)
        return
    if p.returncode:
        raise RuntimeError((cmd, p.stdout[-600:], p.stderr[-1600:]))
    rss = int(re.search(r"(\d+)\s+maximum resident set size", p.stderr).group(1))
    return elapsed, rss, p.stdout, p.stderr


def numbers(group, trial):
    base = 17 * trial + 1
    if group == "versions":
        n, count = 64, 65536
        # Twice the sum is integral even before converting to FP64.
        doubled = sum((i+1) * (count*(base+i) + count*(count-1)//2) for i in range(64))
        return n, count, base, n, doubled / 2
    n = 32768 + trial
    count = 256 if group == "observe" else 96
    first = n*(n-1)/4 + base*n
    return n, count, base, first, first*count + n*count*(count-1)//2


def record(folder, front, group, trial, index, mode, name, obj, obj_ms):
    folder.mkdir()
    cache = folder / "cache"
    cache.mkdir()
    shutil.copytree(front, cache / "tools-v2", symlinks=True)
    app = folder / "unit.fplus"
    version = group == "versions"
    use_host = name == "native"
    source = versions(int(name)) if version else affine("tensor" if group == "observe" else name)
    app.write_text(source)
    n, count, base, first, expected = numbers(group, trial)
    args = [str(n), str(count), str(base), "1"]
    env = {**os.environ, "FPLUS_BUILD_DIR": str(cache), "LC_ALL": "C",
           "OMP_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"}
    for key in ("FPP_UNROLL", "FPLUS_MODULE_DIR", "FPLUS_PACKAGE_DIR",
                "FPLUS_LSP_OVERLAY", "FPLUS_STATS", "FPP_DENY_UNSAFE"):
        env.pop(key, None)
    if version:
        env["FPP_MAX_SPECIALIZATIONS"] = str(name)
    profile = group == "observe" and name in ("profile", "memory")
    table = folder / "report.tsv"
    build = warm = compile_rss = size = hits = report_bytes = report_lines = 0
    procedures = nodes = 0
    if group == "observe":
        cmd = [FPP, "profile" if profile else "run", app, "--cpu", "--deny-unsafe"]
        if name == "stats":
            cmd.append("--stats")
        if profile:
            cmd.extend(["-o", table])
            if name == "memory":
                cmd.append("--memory")
        wall, rss, result, log = invoke(cmd + ["--", *args], folder, env)
        if profile:
            # Normalize just the volatile source path when sizing the report.
            text = table.read_text().replace(str(app), "unit.fplus")
            lines = list(csv.DictReader(text.splitlines(), delimiter="\t"))
            hits = sum(int(row["hits"]) for row in lines)
            require(hits >= count, (hits, count))
            if name == "memory":
                require(max(int(row["process_peak_bytes"]) for row in lines) > 0, "missing memory")
            report_lines = len(lines)
            report_bytes = len(text.encode())
        elif name == "stats":
            stats = [s for s in log.splitlines() if s.startswith("fpp: ")]
            require(stats, "no stats output")
            report_bytes = sum(len(s.encode())+1 for s in stats)
            report_lines = len(stats)
    else:
        cmd = [FPP, "build", app, "--" + mode, "--cache", "--stats"]
        cmd.extend(["--link", obj] if use_host else ["--deny-unsafe"])
        cold = folder / "cold"
        hot = folder / "warm"
        build, compile_rss, _, log = invoke(cmd + ["-o", cold], folder, env)
        warm, _, _, repeat_log = invoke(cmd + ["-o", hot], folder, env)
        require("cache miss" in log and "cache hit" in repeat_log, (log, repeat_log))
        require(cold.read_bytes() == hot.read_bytes(), "cache copy differs")
        if group == "affine" and (name in ("materialized","tensor") or name.startswith("lane")):
            expected_maps = 0 if name == "materialized" else 4
            expected_lanes = 2 if name.startswith("lane") else 0
            require("fused scalar tensor maps="+str(expected_maps) in log, log)
            require("explicit lane reductions="+str(expected_lanes) in log, log)
        size = cold.stat().st_size
        procedures = int(re.search(r"\bprocedures=(\d+)", log).group(1))
        nodes = int(re.search(r"\bnodes=(\d+)", log).group(1))
        if version:
            require(procedures == int(name), (name, log))
            if mode == "cpu" and trial == 1 and int(name) > 1:
                invoke([FPP, "check", app], folder,
                       {**env, "FPP_MAX_SPECIALIZATIONS": str(int(name) - 1)}, True)
        wall, rss, result, _ = invoke([cold, *args], folder, env)
    label, setup, elapsed, initial, value = result.split()
    require(label == "result" and float(value) == expected and float(initial) == first, (result, first, expected))
    require(float(elapsed) > 0 and float(setup) >= 0, (setup, elapsed))
    return dict(trial=trial, order=index, group=group, backend=mode, variant=name, width=n,
                iterations=count, base=base, first=first, total=expected, sha256=hashlib.sha256(source.encode()).hexdigest(),
                source_bytes=len(source.encode()), procedures=procedures, nodes=nodes,
                artifact_bytes=size, cold_ms=build, hot_ms=warm, provider_ms=obj_ms if use_host else 0,
                compile_peak_bytes=compile_rss, wall_ms=wall, peak_bytes=rss, setup_us=float(setup)*1e6,
                elapsed_us=float(elapsed)*1e6, ns_per_element=float(elapsed)*1e9/(n*count),
                trace_rows=report_lines, trace_bytes=report_bytes, trace_hits=hits)


def main(dest, pilot):
    require(platform.system() == "Darwin", "uses the macOS time -l interface")
    dest.mkdir(parents=True, exist_ok=False)
    rng = random.Random(483135)
    variants = [("affine", mode, name) for mode in ("cpu", "llvm") for name in ABSTRACTION]
    variants += [("versions", mode, str(k)) for mode in ("cpu", "debug") for k in SPECIALIZATION]
    variants += [("observe", "cpu", name) for name in OBSERVATION]
    with tempfile.TemporaryDirectory(prefix="Fpp paired ") as state, (dest / "raw.csv").open("x", newline="") as output:
        tmp = Path(state)
        front = tmp / "compiler/tools-v2"
        invoke([FPP, "check", ROOT / "compiler/fxx/tests/v14/control.fplus"], tmp,
               {**os.environ, "FPLUS_BUILD_DIR": str(front.parent)})
        metadata = ["machine=" + platform.machine(), "macOS=" + platform.mac_ver()[0],
                    "condition=" + ("pilot" if pilot else "paired")]
        for compiler in (FC, "flang", FPP):
            metadata.append(sp.check_output([compiler, "--version"], text=True).splitlines()[0])
        for src in ("run.py", "programs.py", "plan.md", "affine.f90"):
            metadata.append(src + "=" + hashlib.sha256((HERE / src).read_bytes()).hexdigest())
        (dest / "environment.txt").write_text("\n".join(metadata)+"\n")
        writer = None
        for trial in ([0] if pilot else range(1, 11)):
            rng.shuffle(variants)
            obj = tmp / f"native_{trial}.o"
            duration, _, _, _ = invoke([FC, "-O3", "-std=f2018", "-fno-fast-math", "-ffp-contract=off",
                                        "-c", HERE / "affine.f90", "-o", obj], tmp, os.environ)
            for index, (group, mode, name) in enumerate(variants, 1):
                print("begin", trial, index, group, mode, name, flush=True)
                with tempfile.TemporaryDirectory(dir=tmp) as directory:
                    row = record(Path(directory) / "test", front, group, trial, index, mode, name, obj, duration)
                if writer is None:
                    writer = csv.DictWriter(output, fieldnames=list(row), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                output.flush()
            print("PASS", trial, len(variants), "variants with exact output", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--pilot", action="store_true")
    params = parser.parse_args()
    main(params.destination.resolve(), params.pilot)
