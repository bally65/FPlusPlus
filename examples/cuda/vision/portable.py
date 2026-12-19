"""Check the portable F++ CUDA kit or run it on a visible NVIDIA device."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TARGETS = (70, 75, 80, 86, 89, 90, 100, 120)
WIDTHS = (32, 48, 64, 96, 128, 160, 192, 224, 256, 512)
EXPECTED = "a197d0adfccaf0627f0a8abd0282d39191ab76b265fde180478f43de458a993f"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files():
    names = {"README.md", "run.py", "LICENSE", "THIRD_PARTY_NOTICES.md", "driver.f90",
             "vision/network.inc", "vision/compare.F90", "vision/device_info.f90"}
    for i in range(1, 4):
        names.add(f"vision/layer{i}.fplus")
        names.update(f"ptx/sm_{arch}/layer{i}.ptx" for arch in TARGETS)
    return names


def check_sources(root):
    names = files()
    hashes = {}
    for line in (root / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        need(name in names and name not in hashes, "unexpected manifest entry")
        path = root / name
        need(path.resolve() == path and path.is_file(), "a plain kit file is required")
        data = path.read_bytes()
        need(sha(data) == digest, "kit checksum mismatch for " + name)
        hashes[name] = digest
        if name.endswith(".ptx"):
            target = path.parent.name
            need((".target " + target).encode() in data and b".visible .entry fplus(" in data,
                 "PTX target or function mismatch")
    need(set(hashes) == names, "incomplete kit")
    return hashes


def parse_device(text):
    lines = text.splitlines()
    need(len(lines) == 3 and lines[0].startswith("DRIVER_API ") and lines[1].startswith("TARGET ")
         and lines[2].startswith("DEVICE "), "missing device information")
    device, target, driver = lines[2][7:].strip(), lines[1][7:].strip(), int(lines[0][11:])
    need(device and driver > 0, "missing CUDA device")
    need(target in {f"sm_{n}" for n in TARGETS}, "no exact PTX target for " + target)
    return {"device": device, "target": target, "driver_api_version": driver}


def parse_samples(text, rotation, *, native=True):
    need(rotation in range(10), "unexpected rotation")
    lines = text.splitlines()
    header = "BACKEND CUDA Driver API" if native else "BACKEND host verification of NVVM thread IR (CUDA device absent)"
    need(lines and lines[0] == header and sum(s.startswith("BACKEND ") for s in lines) == 1,
         "unexpected backend")
    classes = [s[8:] for s in lines if s.startswith("CLASSES ")]
    need(len(classes) == 1 and len(classes[0]) == 1000 and sha(classes[0].encode()) == EXPECTED,
         "synthetic class digest")
    need([s for s in lines if s.startswith("TOTAL ")] == ["TOTAL 1000 778000 0"], "unexpected total")
    need(lines.count("PASS optional hidden copies disabled") == 1, "missing compact readback check")
    slices = [list(map(int, s.split()[1:])) for s in lines if s.startswith("SLICE ")]
    clocks = [list(map(int, s.split()[1:])) for s in lines if s.startswith("HOST_CLOCK ")]
    need(len(slices) == len(clocks) == 10, "missing group or timer")
    records = []
    for j, (sample, clock) in enumerate(zip(slices, clocks)):
        width = WIDTHS[(j + rotation) % len(WIDTHS)]
        need(sample == [j + 1, width, 100, 77800, 0, 0], "unexpected group or FP32 mismatch")
        need(len(clock) == 3 and clock[0] == j + 1 and min(clock[1:]) > 0, "invalid system clock")
        records.append(dict(trial=rotation + 1, group=j + 1, threads=width, ticks=clock[1], rate=clock[2],
                            host_ms=clock[1] * 1000 / clock[2], images=100, fp32_values=77800))
    return records


def compile_sources(root, folder, fc):
    flags = [fc, "-O3", "-std=f2018", "-fno-fast-math", "-ffp-contract=off", "-J", str(folder),
             "-I", str(root), "-DFPP_CUDA_PROFILE"]
    for name, target in (("driver.f90", "driver.o"), ("vision/device_info.f90", "info.o"),
                         ("vision/compare.F90", "compare.o")):
        sp.run([*flags, "-c", root / name, "-o", folder / target], cwd=folder, timeout=150, check=True)


def native_run(root, build, output, fc, hashes):
    need(sys.platform.startswith("linux"), "native mode needs Linux and an installed NVIDIA driver")
    for name, inputs in (("info", ["info.o"]), ("check", ["driver.o", "compare.o"])):
        sp.run([fc, *inputs, "-lcuda", "-o", build / name], cwd=build, timeout=60, check=True)
    def run(args, log, env=None):
        with (output / log).open("xb") as result:
            sp.run(args, cwd=build, env=env, stdout=result, stderr=sp.STDOUT, timeout=600, check=True)
        return (output / log).read_text()
    meta = parse_device(run([build / "info"], "device.log"))
    folder = root / "ptx" / meta["target"]
    meta.update(kernel_hashes={name: value for name, value in hashes.items()
                               if name.startswith("ptx/" + meta["target"] + "/")},
                input_kind="synthetic", architecture=platform.machine(), unique_images=1000,
                clock="host wall time for a complete infer_mnist call with hidden layers read back",
                compiler=sp.check_output([fc, "--version"], text=True, timeout=10).splitlines()[0])
    records = []
    for rotation in range(10):
        report = run([build / "check", folder], f"run-{rotation+1:02}.log",
                     {**os.environ, "FPP_CUDA_ROTATION": str(rotation)})
        records.extend(parse_samples(report, rotation))
    with (output / "calls.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    meta.update(trials=10, fp32_values=sum(x["fp32_values"] for x in records), bit_mismatches=0,
                classes_sha256=EXPECTED)
    for key, first in (("first_call", True), ("remaining_calls", False)):
        values = sorted(r["host_ms"] for r in records if (r["group"] == 1) == first)
        meta[key] = dict(count=len(values), minimum_ms=values[0], maximum_ms=values[-1],
                         median_ms=statistics.median(values))
    (output / "result.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("PASS ten native CUDA Driver API runs, 7,780,000 FP32 values and stable class digest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="check files and compile only, no device needed")
    action.add_argument("--device", type=Path, help="run hardware validation and write to a new directory")
    args = parser.parse_args()
    hashes = check_sources(HERE)
    fc = os.environ.get("FC", "gfortran")
    with TemporaryDirectory(prefix="Fpp CUDA ") as temp:
        build = Path(temp)
        compile_sources(HERE, build, fc)
        if args.check:
            print("PASS 24 PTX files and three Fortran translation units. No GPU was used.")
            return
        output = args.device.resolve()
        output.mkdir()
        native_run(HERE, build, output, fc, hashes)


if __name__ == "__main__":
    main()
