"""Recheck the curated host logs, the ten raw T4 trials, and both device traces offline."""

import hashlib
import json
import runpy
import subprocess as sp
import sys
from itertools import pairwise
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/results"
REV = "2340d07a2716a94ff91e56f6a7dc41ecc83b732d"
RUN = "https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/"
KIT = runpy.run_path(str(ROOT / "examples/cuda/vision/portable.py"))
JOBS = {
    "windows-11-arm": (155663552680, "Arm64", "AA64"),
    "windows-2025": (155663553012, "X64", "8664"),
    "ubuntu-24.04-arm": (155663553066, "aarch64", None),
    "ubuntu-24.04": (155663553009, "x86_64", None),
    "macos-15": (155663552960, "arm64", None),
    "macos-15-intel": (155663553085, "x86_64", None),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def cpu(records, revision=REV, prefix=RUN, jobs=JOBS):
    need(
        len(records) == 6 and {r["labels"][0] for r in records} == set(jobs),
        "platform set",
    )
    for row in records:
        (label,) = row["labels"]
        job, arch, pe = jobs[label]
        checks = row["checks"]
        need(
            row["head_sha"] == revision
            and row["id"] == job
            and row["html_url"] == prefix + str(job),
            label,
        )
        need(row["status"] == "completed" and row["conclusion"] == "success", label)
        if pe:
            need(
                any(
                    s.startswith("Windows OS " + arch + ",") and s.endswith(revision)
                    for s in checks
                ),
                label,
            )
            need(sum(s.startswith("PASS compiled ") for s in checks) == 10, label)
            for program in (
                "fpp",
                "fplus",
                "checks\\observations",
                "checks\\next",
                "checks\\stats",
            ):
                need(f"PASS PE {program}.exe {pe}" in checks, program)
            need(
                "PASS self-hosted compiler comparison and statistics sum 15" in checks,
                label,
            )
            need(
                "PASS UTF-8, diagnostics and architecture on Windows " + arch in checks,
                label,
            )
        elif label.startswith("ubuntu"):
            need(
                any(s.startswith("Linux ") and s.endswith(" " + arch) for s in checks),
                label,
            )
            need(
                "PASS source manifest " + revision in checks
                and "PASS portable Linux" in checks,
                label,
            )
            need(
                "PASS F++ bootstrap subset, identical source from three generations"
                in checks,
                label,
            )
            need("PASS offline evidence checks" in checks, label)
        else:
            need(
                arch in checks
                and any(s.startswith("PASS verified tool directory") for s in checks),
                label,
            )
            if arch == "arm64":
                need(
                    "PASS standalone seed, two regenerated translations match the supplied stage 0"
                    in checks,
                    label,
                )
            else:
                need(
                    "PASS macOS Intel CPU host and three x86-64 bootstrap stages"
                    in checks,
                    label,
                )
    print("PASS hosted Windows, Linux and macOS, x86-64 and ARM64 on each")


def replay_m5():
    raw = (RESULTS / "m5-1a59f21.json").read_bytes()
    need(
        hashlib.sha256(raw).hexdigest()
        == "7f843b84acbd64166e4f5bc12240d487403204ea5ebebc7927f4d72f50b94761",
        "fresh M5 snapshot",
    )
    data = json.loads(raw)
    rev = "1a59f2197210691ce689554ce4e6864a8e873607"
    need(data["source"] == rev and data["host"] == "Apple M5", "host")
    stages = data["stages"]
    names = [
        "boundary",
        "scopes",
        "cache",
        "core",
        "manuals",
        "differential",
        "generated",
        "coverage",
        "literals",
        "numerical",
        "release",
        "sanitizers",
    ]
    need(
        set(names) == set(stages) and all(stages[k]["status"] == "PASS" for k in names),
        "M5 stages",
    )
    core = stages["core"]["lines"]
    need(
        core[-1] == "38 passed, 0 failed"
        and len(set(core[:-1])) == 38
        and all(l.startswith("PASS ") for l in core[:-1]),
        "core",
    )
    need(
        "PASS 5000 positive and 5000 negative cases" in stages["generated"]["lines"],
        "grammar",
    )
    for host in ("cpu", "llvm"):
        need(
            any(
                s.startswith(host + " integers PASS 1152 assertions")
                for s in stages["differential"]["lines"]
            ),
            host,
        )
    cov = data["coverage"]
    for k, n, d in (
        ("line", "covered", "lines"),
        ("function", "called", "functions"),
        ("branch", "taken", "branches"),
    ):
        need(abs(100 * cov[n] / cov[d] - cov[k + "_percent"]) < 1e-9, k)
    host_ids = {
        "macos-15-intel": 155671628075,
        "windows-2025": 155671628321,
        "ubuntu-24.04-arm": 155671628322,
        "windows-11-arm": 155671628329,
        "ubuntu-24.04": 155671628350,
        "macos-15": 155671628399,
    }
    jobs = {name: (num, *JOBS[name][1:]) for name, num in host_ids.items()}
    cpu(
        data["hosts"],
        rev,
        "https://github.com/bally65/FPlusPlus/actions/runs/50451870171/job/",
        jobs,
    )
    for row in data["hosts"]:
        if row["labels"][0].startswith("ubuntu"):
            need("PASS 200698 guard controls" in row["checks"], "guard")
    print(
        "PASS fresh checkout, 12 M5 stages, 38 core suites, 10,000 generated cases and six hosted reruns"
    )


def stats(numbers):
    return {
        "count": len(numbers),
        "minimum_ms": min(numbers),
        "maximum_ms": max(numbers),
        "median_ms": median(numbers),
    }


def gpu(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    need(
        hashlib.sha256(raw).hexdigest()
        == "81d1500805b4e7acf4952ab11b5b789007d499408ab8ac0de1a29be389768c1a",
        "Colab output hash",
    )
    need(
        data["source"]
        == "e7eb27add97c2adff0d082238ca56c2460fc916135f3018804217ec57daeecf2",
        "PTX kit",
    )
    need(
        data["host_include_sha256"]
        == "b8a079b6adfbc086f342535b20db5095b5b7778c966c97cd2244d28db04ed8ef",
        "portable include",
    )
    info = data["metadata"]
    need(
        info["device"] == "Tesla T4"
        and info["target"] == "sm_75"
        and data["system"] == "Linux",
        "device",
    )
    path = ROOT / "compiler/fxx/results/ai/ptx/vision/modules.sha256"
    hashes = {n: h for h, n in (s.split() for s in path.read_text().splitlines())}
    need(
        info["kernel_hashes"]
        == {f"ptx/sm_75/layer{i}.ptx": hashes[f"75_layer{i}.ptx"] for i in range(1, 4)},
        "compiled F++ inputs",
    )
    need(
        len(data["runs"]) == info["trials"] == 10
        and info["unique_images"] == 1000
        and info["input_kind"] == "synthetic",
        "data scope",
    )
    calls = [
        row
        for i, log in enumerate(data["runs"])
        for row in KIT["parse_samples"](log, i)
    ]
    need(
        len(calls) == 100
        and sum(c["fp32_values"] for c in calls) == info["fp32_values"] == 7780000,
        "FP32 count",
    )
    need(
        info["bit_mismatches"] == 0 and info["classes_sha256"] == KIT["EXPECTED"],
        "comparison",
    )
    for name, first in [("first_call", True), ("remaining_calls", False)]:
        values = [c["host_ms"] for c in calls if (c["group"] == 1) == first]
        need(stats(values) == info[name], name)
        print(f"PASS {len(values)} complete calls, median {median(values):.6f} ms")
    widths = list(KIT["WIDTHS"])
    widths.insert(1, 128)  # an extra call skips both hidden layer transfers
    geometry = [[(n + w - 1) // w, w] for w in widths for n in (51200, 25600, 1000)]
    for kind in ("activities", "events"):
        trace = data[kind]
        need([r[:2] for r in trace] == geometry, kind + " launch grid")
        need(all(type(v) is int for r in trace for v in r), kind + " integer trace")
        if kind == "activities":
            need(
                trace[0][2] == 0 and all(b[2] >= a[3] for a, b in pairwise(trace)),
                "stream order",
            )
            times = [end - start for _, _, start, end in trace]
        else:
            times = [ns for _, _, ns in trace]
        need(all(t > 0 for t in times), kind + " positive times")
        sums = [sum(times[i : i + 3]) / 1000 for i in range(0, 33, 3)]
        print(
            f"PASS {len(times)} {kind}, median sum across three layers {median(sums):.3f} us"
        )
    print(
        "PASS 7,780,000 FP32 comparisons with zero differences and matching class digests"
    )


if __name__ == "__main__":
    cpu(json.loads((RESULTS / "platforms.json").read_bytes()))
    replay_m5()
    original = json.loads((RESULTS / "t4.json").read_bytes())
    gpu(original)
    replay = RESULTS / "t4-reuse.json"
    data = json.loads(replay.read_bytes())
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    need(
        hashlib.sha256(raw).hexdigest()
        == "d6edaa8cc0775d0f644bb8c9087f52e2ca84fc6ff93310d631cb69d71692e040",
        "retention output hash",
    )
    need(
        data["device"]["kernels"] == original["metadata"]["kernel_hashes"],
        "different CUDA inputs",
    )
    check = sp.check_output(
        [sys.executable, "-B", ROOT / "ci/accelerator/reuse.py", "--verify", replay],
        text=True,
    )
    summary = json.loads(check)
    for name in ("retained", "batch"):
        need(summary[name]["faster_trials"] == 30, "paired intervals")
        print("PASS", name, "30 trials", round(summary[name]["paired_median"], 3), "x")
    print("PASS 70,020,000 FP32 comparisons in the resource reuse experiment")
