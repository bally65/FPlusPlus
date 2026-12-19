"""Verify a pinned F++ CUDA kit and collect compact public synthetic GPU measurements."""

import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
import platform
import subprocess as sp
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
URL = "https://github.com/bally65/FPlusPlus/releases/download/v1.4.0-preview.12/FPlusPlus-CUDA-1.4.0.zip"
DIGEST = "e7eb27add97c2adff0d082238ca56c2460fc916135f3018804217ec57daeecf2"


HOST_DIGEST = "b8a079b6adfbc086f342535b20db5095b5b7778c966c97cd2244d28db04ed8ef"


def require(ok, error):
    if not ok:
        raise ValueError(error)


def execute(args, folder, timeout=120):
    p = sp.run(
        args,
        check=False,
        cwd=folder,
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        timeout=timeout,
    )
    if p.returncode:
        raise RuntimeError((str(args[0]), p.returncode, p.stdout[-900:]))
    return p.stdout


def read_kit(root, source):
    data = source.read_bytes() if source else urlopen(URL, timeout=40).read(1048576)
    require(hashlib.sha256(data).hexdigest() == DIGEST, "download checksum")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(root)
    home = root / "FPlusPlus-CUDA-1.4.0"
    spec = importlib.util.spec_from_file_location("release_kit", home / "run.py")
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    hashes = kit.check_sources(home)
    # Keep the release archive intact. Replace the assumed-shape c_sizeof
    # expression in the extracted copy with the reviewed portable host include.
    host = HERE / "network.inc"
    if not host.is_file():
        host = HERE.parents[1] / "examples/cuda/vision/network.inc"
    contents = host.read_bytes()
    require(kit.sha(contents) == HOST_DIGEST, "host portability fix checksum")
    (home / "vision/network.inc").write_bytes(contents)
    hashes["vision/network.inc"] = HOST_DIGEST
    return home, kit, hashes


def native_trace(path, kit, work, fc, activity=False):
    work.mkdir()
    (work / "vision").mkdir()
    driver = (path / "driver.f90").read_text()
    net = (path / "vision/network.inc").read_text()
    source = (path / "vision/compare.F90").read_text()
    extra = []
    if not activity:
        require(
            net.count("rc=launch(") == 1 and driver.count("\ncontains\n") == 1,
            "host ABI changed",
        )
        driver = driver.replace(
            "\ncontains\n", "\ncontains\n" + (HERE / "events.inc").read_text() + "\n"
        )
        net = net.replace("rc=launch(", "rc=timed_launch(")
    else:
        cuda = Path(os.environ.get("CUDA_HOME", "/usr/local/cuda")).resolve()
        header = next(
            (
                p
                for p in [
                    cuda / "extras/CUPTI/include",
                    cuda / "include",
                    cuda / "targets/x86_64-linux/include",
                ]
                if (p / "cupti.h").is_file()
            ),
            None,
        )
        lib = next(
            (
                p
                for p in [
                    cuda / "extras/CUPTI/lib64",
                    cuda / "lib64",
                    cuda / "targets/x86_64-linux/lib",
                ]
                if (p / "libcupti.so").is_file()
            ),
            None,
        )
        require(header and lib, "CUPTI headers or libraries unavailable")
        execute(
            [
                "cc",
                "-O2",
                "-std=c11",
                "-I",
                header,
                "-I",
                cuda / "include",
                "-c",
                HERE / "trace.c",
                "-o",
                "trace.o",
            ],
            work,
        )
        extra = ["trace.o", "-L", lib, "-lcupti", "-Wl,-rpath," + str(lib)]
        source = source.replace(
            "  implicit none\n",
            """  implicit none
  interface
    subroutine trace_begin() bind(c,name="fpp_trace_begin")
    end subroutine
    subroutine trace_end() bind(c,name="fpp_trace_end")
    end subroutine
  end interface
""",
            1,
        )
        source = source.replace(
            "  do t=1,10\n", "  call trace_begin()\n  do t=1,10\n", 1
        )
        source = source.replace(
            "  print '(a,3(1x,i0))',\"TOTAL\"",
            "  call trace_end()\n  print '(a,3(1x,i0))',\"TOTAL\"",
            1,
        )
        require(source.count("call trace_") == 2, "profile points not found")
    (work / "driver.f90").write_text(driver)
    (work / "vision/network.inc").write_text(net)
    (work / "compare.F90").write_text(source)
    execute(
        [
            fc,
            "-O3",
            "-std=f2018",
            "-fno-fast-math",
            "-ffp-contract=off",
            "-DFPP_CUDA_PROFILE",
            "-I.",
            "-J.",
            "-c",
            "driver.f90",
            "compare.F90",
        ],
        work,
    )
    return ["driver.o", "compare.o", *extra]


def capture(path, kit, root, fc, arch, activity=False):
    work = root / ("activities" if activity else "events")
    inputs = native_trace(path, kit, work, fc, activity)
    execute([fc, *inputs, "-lcuda", "-o", "measure"], work)
    result = execute([work / "measure", path / "ptx" / arch], work)
    observed = [s for s in result.splitlines() if s.startswith("GPU_")]
    clean = "\n".join(s for s in result.splitlines() if not s.startswith("GPU_"))
    kit.parse_samples(clean, 0)
    require(
        not any(line.startswith("GPU_DROPPED") for line in observed), "lost GPU records"
    )
    fields = [list(map(int, line.split()[1:])) for line in observed]
    widths = list(kit.WIDTHS)
    widths.insert(1, 128)
    expected = [
        ((outputs + t - 1) // t, t) for t in widths for outputs in (51200, 25600, 1000)
    ]
    if activity:
        fields.sort(key=lambda x: x[2])
        base = fields[0][2] if fields else 0
        fields = [[x, y, start - base, end - base] for x, y, start, end in fields]
        require(
            all(0 <= start < end for x, y, start, end in fields),
            "invalid device intervals",
        )
    else:
        require(all(ns > 0 for x, y, ns in fields), "invalid event times")
    require(
        [tuple(x[:2]) for x in fields] == expected,
        "expected 33 GPU launches with the original geometry",
    )
    return fields


def collect(root, archive, compile_only):
    path, kit, hashes = read_kit(root, archive)
    fc = os.getenv("FC", "gfortran")
    if compile_only:
        native_trace(path, kit, root / "probe", fc)
        kit.compile_sources(path, root, fc)
        print(
            "PASS CUDA event profiler and portable driver compiled without linking a GPU"
        )
        return
    require(sys.platform == "linux", "Linux CUDA host required")
    os.environ.pop("FPP_CUDA_ROTATION", None)
    fields = execute(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,compute_cap",
            "--format=csv,noheader",
        ],
        root,
    )
    print("GPU", fields.splitlines()[0], flush=True)
    ld = execute(["ldconfig", "-p"], root)
    paths = [
        Path(s.split("=>")[-1].strip())
        for s in ld.splitlines()
        if s.strip().startswith("libcuda.so.1 ")
    ]
    if paths and paths[0].is_file():
        (root / "libcuda.so").symlink_to(paths[0])
        os.environ["LIBRARY_PATH"] = (
            str(root) + ":" + os.environ.get("LIBRARY_PATH", "")
        )
    out = root / "report"
    out.mkdir()
    kit.compile_sources(path, root, fc)
    # The original runner, rules and PTX stay byte-identical for these ten processes.
    try:
        kit.native_run(path, root, out, fc, hashes)
    except Exception:
        for log in sorted(out.glob("*.log"))[-1:]:
            print(log.name, log.read_text(errors="replace")[-1000:], flush=True)
        raise
    meta = json.loads((out / "result.json").read_text())
    print(
        "Native",
        meta["device"],
        meta["target"],
        meta["fp32_values"],
        "FP32 values",
        flush=True,
    )
    runs = []
    for rotation in range(10):
        raw = (out / f"run-{rotation + 1:02}.log").read_text()
        kit.parse_samples(raw, rotation)
        runs.append(raw)
    result = {
        "version": 1,
        "source": DIGEST,
        "host_include_sha256": HOST_DIGEST,
        "system": platform.system(),
        "gpu": fields.splitlines()[0],
        "metadata": meta,
        "runs": runs,
        "events": [],
        "activities": [],
    }
    for activity, name in [(False, "events"), (True, "activities")]:
        try:
            result[name] = capture(path, kit, root, fc, meta["target"], activity)
            print(name, "PASS", len(result[name]), flush=True)
        except (RuntimeError, ValueError, OSError, sp.SubprocessError) as exc:
            print(name, "unavailable", str(exc)[:600], flush=True)
    blob = json.dumps(result, separators=(",", ":"), sort_keys=True).encode()
    print(
        "Host median ms",
        meta["first_call"]["median_ms"],
        meta["remaining_calls"]["median_ms"],
        flush=True,
    )
    print("RECORD_SHA256", hashlib.sha256(blob).hexdigest(), flush=True)
    encoded = base64.b64encode(zlib.compress(blob, 9)).decode()
    print("FPP14_BEGIN")
    for offset in range(0, len(encoded), 100):
        print(encoded[offset : offset + 100])
    print("FPP14_END", flush=True)
    require(result["events"] or result["activities"], "no native timing records")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kit", type=Path)
    ap.add_argument("--compile-only", action="store_true")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp14-") as d:
        collect(Path(d).resolve(), args.kit, args.compile_only)


if __name__ == "__main__":
    main()
