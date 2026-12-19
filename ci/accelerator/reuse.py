"""Measure three equivalent ways to submit the same 1,000-image workload on CUDA."""

import argparse
import base64
import hashlib
import json
import os
import runpy
import sys
import tempfile
import zlib
from pathlib import Path
from statistics import median

from check import DIGEST, HERE, HOST_DIGEST, execute, read_kit, require

ROOT = HERE.parents[1]
CUDA = ROOT / "examples/cuda"
SIGNATURES = {
    "driver.f90": "43f31694eade0ce379a41175d20cbbf4e4939ef72b9b023b2870c58503fb8723",
    "reuse.F90": "e7953161a6ee7b89be1b05d0dfe1bdbc69080d5840e57137222d7c60a1e811cb",
    "network.inc": HOST_DIGEST,
}
LABELS = ("split", "retained", "batch")
WIDTHS = (32, 48, 64, 96, 128, 160, 192, 224, 256, 512)
CLASSES = "a197d0adfccaf0627f0a8abd0282d39191ab76b265fde180478f43de458a993f"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(name):
    path = HERE / name
    if not path.is_file():
        path = CUDA / name if name == "driver.f90" else CUDA / "vision" / name
    require(sha(path.read_bytes()) == SIGNATURES[name], name)
    return path


def parse(log, trial, host=False):
    lines = log.splitlines()
    if host:
        require(
            lines[:2]
            == [
                "BACKEND host-only",
                "PASS 53 injected errors, cleanup precedence and negative ordinal",
            ],
            "host controls",
        )
        lines = lines[2:]
    else:
        require(lines[:1] == ["BACKEND CUDA Driver API"], "expected a CUDA run")
        lines = lines[1:]
    require(len(lines) == 6, "missing trial output")
    records = []
    for i in range(3):
        sample, classes = lines[2 * i : 2 * i + 2]
        require(
            classes.startswith("CLASSES ") and sha(classes[8:].encode()) == CLASSES,
            "class digest",
        )
        require(sample.startswith("RESULT "), "unexpected record")
        records.append(list(map(int, sample.split()[1:])))
    validate_trial(records, trial)
    return records


def validate_trial(records, trial):
    require(len(records) == 3 and 1 <= trial <= 30, "trial length or id")
    for pos, row in enumerate(records, 1):
        mode = (pos + trial - 2) % 3
        require(all(type(i) is int for i in row), "integer counters")
        require(
            row[:5]
            == [trial, pos, mode, WIDTHS[(trial - 1) % 10], 1 if mode == 2 else 10],
            "rotation or number of requests",
        )
        elapsed, inside, rate, values, errors = row[5:]
        require(
            elapsed >= inside > 0 and rate > 0 and values == 778000 and errors == 0,
            "clock or comparison",
        )


def summarize(data):
    require(
        data["source"] == DIGEST
        and data["files"] == SIGNATURES
        and data["classes_sha256"] == CLASSES,
        "inputs",
    )
    require(
        data["backend"] == "CUDA Driver API" and len(data["records"]) == 30,
        "native trials",
    )
    host = [[] for _ in range(3)]
    inner = []
    for trial, records in enumerate(data["records"], 1):
        validate_trial(records, trial)
        for row in records:
            _, _, mode, _, _, elapsed, body, rate, _, _ = row
            host[mode].append(1000 * elapsed / rate)
            if mode == 1:
                inner.append(1000 * body / rate)
    result = {}
    for name, times in zip(LABELS, host, strict=True):
        ratios = [a / b for a, b in zip(host[0], times, strict=True)]
        result[name] = {
            "median_ms": median(times),
            "paired_median": median(ratios),
            "minimum_ratio": min(ratios),
            "maximum_ratio": max(ratios),
            "faster_trials": sum(a > 1 for a in ratios),
        }
    result["inside_retained_ms"] = median(inner)
    return result


def host_test(work, fc):
    v = runpy.run_path(str(ROOT / "compiler/fxx/tests/ptx/vision.py"))
    v["prepare"](work)
    for name in SIGNATURES:
        source(name)
    cmd = [
        fc,
        "-std=f2018",
        "-O2",
        "-ffp-contract=off",
        "-fno-fast-math",
        "-fcheck=all",
        "-ftrapv",
        "-J",
        work,
        "-I",
        work,
        "-DFPP_CPU_TRACE",
        v["TESTS"] / "host_driver.f90",
        source("reuse.F90"),
        work / "driver.o",
        *[work / f"layer{i}.o" for i in range(1, 4)],
        "-o",
        work / "probe",
    ]
    execute(cmd, work)
    for trial in (1, 2, 30):
        log = execute([work / "probe", work, str(trial)], work)
        parse(log, trial, host=True)
        try:
            parse(log, trial)
        except ValueError:
            continue
        raise ValueError("host output accepted as device data")
    print(
        "PASS host fixture, three call orders, cleanup at 53 failure points and rejection of host timings"
    )


def native(work, archive, fc):
    require(sys.platform == "linux", "requires a visible Linux CUDA device")
    root, kit, hashes = read_kit(work, archive)
    for name in SIGNATURES:
        source(name)
    gpu = execute(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,compute_cap",
            "--format=csv,noheader",
        ],
        work,
    ).splitlines()[0]
    print("GPU", gpu, flush=True)
    driver = next(
        (
            Path(s.split("=>")[-1].strip())
            for s in execute(["ldconfig", "-p"], work).splitlines()
            if s.strip().startswith("libcuda.so.1 ")
        ),
        None,
    )
    if driver and driver.is_file():
        (work / "libcuda.so").symlink_to(driver)
    # Keep all PTX and inputs identical across the three submission paths.
    (root / "driver.f90").write_bytes(source("driver.f90").read_bytes())
    for label, src in [
        ("info", root / "vision/device_info.f90"),
        ("probe", source("reuse.F90")),
    ]:
        execute(
            [
                fc,
                "-std=f2018",
                "-O3",
                "-ffp-contract=off",
                "-fno-fast-math",
                "-I",
                root,
                "-J",
                work,
                root / "driver.f90",
                src,
                "-L",
                work,
                "-lcuda",
                "-o",
                work / label,
            ],
            work,
        )
    meta = kit.parse_device(execute([work / "info"], work))
    target = meta["target"]
    meta.update(
        compiler=execute([fc, "--version"], work).splitlines()[0],
        kernels={
            n: h for n, h in hashes.items() if n.startswith("ptx/" + target + "/")
        },
    )
    records = []
    for trial in range(1, 31):
        log = execute(
            [work / "probe", root / "ptx" / target, str(trial)], work, timeout=25
        )
        records.append(parse(log, trial))
        if trial % 5 == 0:
            print("Checked", trial, "of 30", flush=True)
    data = {
        "backend": "CUDA Driver API",
        "source": DIGEST,
        "files": SIGNATURES,
        "gpu": gpu,
        "classes_sha256": CLASSES,
        "device": meta,
        "records": records,
    }
    print("PASS 90 measured workloads, 70,020,000 FP32 values and all class digests")
    print(json.dumps(summarize(data)), flush=True)
    blob = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    print("RECORD_SHA256", sha(blob))
    encoded = base64.b64encode(zlib.compress(blob, 9)).decode()
    print("FPP14_BEGIN")
    for offset in range(0, len(encoded), 100):
        print(encoded[offset : offset + 100])
    print("FPP14_END", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--host", action="store_true")
    group.add_argument("--device", action="store_true")
    group.add_argument("--verify", type=Path)
    ap.add_argument("--kit", type=Path)
    args = ap.parse_args()
    if args.verify:
        print(json.dumps(summarize(json.loads(args.verify.read_bytes())), indent=2))
        return
    fc = os.environ.get("FC", "gfortran")
    with tempfile.TemporaryDirectory(prefix="fpp-context-") as d:
        work = Path(d).resolve()
        if args.host:
            host_test(work, fc)
        else:
            native(work, args.kit, fc)


if __name__ == "__main__":
    main()
