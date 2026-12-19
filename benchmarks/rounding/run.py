"""Compare F++ rounding on M5 against MPFR. Read a pinned Rattle source file as data only."""

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import random
import re
import struct
import subprocess as sp
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import gmpy2 as g

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REV = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
FILE = "rattle/examples/rounding/src/lib.rt"
SHA = "eb8b3d8ad2e308600ff378dbbbf10dc7ae68c1338cf754c73f2f83378c47d5a6"
NAMES = ("exp2", "ln", "log10", "ln_1p", "sinh", "asinh", "acosh", "acos", "atan")
OPS = (g.exp2, g.log, g.log10, g.log1p, g.sinh, g.asinh, g.acosh, g.acos, g.atan)
DIRECT = {"ln", "log10", "sinh", "acos", "atan"}
DOMAINS = (
    (-124, 125),
    None,
    None,
    (-0.999, 64),
    (-80, 80),
    (-8192, 8192),
    (1, 1024),
    (-1, 1),
    (-8192, 8192),
)
SEED = 140031
WIDTH = 512
RANDOM = 4096


def need(condition, message):
    if not condition:
        raise ValueError(message)


def bits(value):
    need(math.isfinite(value), "expected finite result")
    return int.from_bytes(struct.pack(">f", value), "big")


def number(u):
    return struct.unpack(">f", u.to_bytes(4, "big"))[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_cases(local):
    if local:
        raw = (local / FILE).read_bytes()
    else:
        with urlopen(
            f"https://raw.githubusercontent.com/anthropics/rattle/{REV}/{FILE}",
            timeout=30,
        ) as response:
            raw = response.read(65536)
    need(sha(raw) == SHA, "unexpected text of the pinned example")
    cases = {}
    for fragment in raw.decode().split("pub fn ")[1:]:
        name = fragment.split("(", 1)[0]
        for x, y in re.findall(r"mend\(x, y, (0x[\da-f_]+), (0x[\da-f_]+)\)", fragment):
            key = NAMES.index(name), int(x, 16)
            need(key not in cases, "duplicate case")
            cases[key] = int(y, 16)
    need(len(cases) == 31, "expected 31 public examples")
    return cases


def inputs(cases):
    seen = set(cases)
    samples = [("boundary", i, u) for i, u in cases]
    for i, u in cases:
        for step in range(-WIDTH, WIDTH + 1):
            if (i, u + step) not in seen:
                samples.append(("neighbors", i, u + step))
                seen.add((i, u + step))
    rng = random.Random(SEED)
    for i, domain in enumerate(DOMAINS):
        count = 0
        while count < RANDOM:
            u = (
                bits(rng.uniform(*domain))
                if domain
                else rng.randrange(0x00800000, 0x7F800000)
            )
            if (i, u) in seen:
                continue
            seen.add((i, u))
            samples.append(("random", i, u))
            count += 1
    return samples


def references(samples, cases):
    values = []
    with g.context(g.ieee(32)):
        for group, i, u in samples:
            x = g.mpfr(number(u))
            y = OPS[i](x)
            expected = bits(float(y))
            need(y.precision == 24 and bits(float(x)) == u, "MPFR binary32 context")
            if group == "boundary":
                need(
                    expected == cases[i, u],
                    ("reference differs from published value", NAMES[i], hex(u)),
                )
            values.append(expected)
    # Cross-check the finite sample with a second precision before narrowing.
    with g.context(precision=256):
        for (_, i, u), expected in zip(samples, values, strict=True):
            y = OPS[i](g.mpfr(number(u)))
            with g.context(g.ieee(32)):
                need(
                    bits(float(g.mpfr(y, 24))) == expected,
                    "inconsistent MPFR reference",
                )
    return values


def summarize(samples, ref, raw):
    data = [bits(float(v)) for v in raw.split()]
    need(len(data) == 6 * len(samples), "incomplete F++ output")
    summary = {}
    for idx, ((group, i, u), expected) in enumerate(zip(samples, ref, strict=True)):
        x, a, b, c, guarded, flag = data[6 * idx : 6 * idx + 6]
        need(
            flag in (bits(0), bits(1)) and guarded == (c if flag else b),
            "guard branch mismatch",
        )
        need(x == u, "input bit pattern changed in decimal transport")
        name = NAMES[i]
        row = summary.setdefault(group, {}).setdefault(
            name,
            {
                "method": "intrinsic" if name in DIRECT else "composition",
                "count": 0,
                "regular_miss": 0,
                "fp64_miss": 0,
                "wide_miss": 0,
                "guarded_miss": 0,
                "wide_calls": 0,
                "regular_max_ulp": 0,
                "fp64_max_ulp": 0,
                "wide_max_ulp": 0,
                "guarded_max_ulp": 0,
            },
        )
        row["count"] += 1
        row["wide_calls"] += int(bool(flag))
        for label, got in [
            ("regular", a),
            ("fp64", b),
            ("wide", c),
            ("guarded", guarded),
        ]:
            need((expected >> 31) == (got >> 31), "unexpected change of sign")
            row[label + "_miss"] += int(expected != got)
            row[label + "_max_ulp"] = max(row[label + "_max_ulp"], abs(expected - got))
    for group, rows in summary.items():
        print(
            group,
            sum(r["count"] for r in rows.values()),
            "misses",
            *(
                sum(r[label + "_miss"] for r in rows.values())
                for label in ("regular", "fp64", "wide", "guarded")
            ),
        )
    return {
        "output_sha256": sha(b"".join(u.to_bytes(4, "big") for u in data)),
        "groups": summary,
    }


def held_out(samples):
    # Separate seed and distribution. Deduplicate against all previous inputs.
    seen = {(i, u) for _, i, u in samples}
    rng = random.Random(805041)
    for i in range(len(NAMES)):
        test = []
        while len(test) < 65536:
            u = rng.getrandbits(32)
            x = number(u)
            if not math.isfinite(x) or x == 0 or (i, u) in seen:
                continue
            if not (
                -125 <= x <= 126,
                x > 0,
                x > 0,
                x > -1,
                abs(x) < 87,
                True,
                x >= 1,
                abs(x) <= 1,
                True,
            )[i]:
                continue
            seen.add((i, u))
            test.append(("held_out", i, u))
        yield test


def timing(folder, env, lib, label, option, inputs_path, length):
    target = folder / (label + "time")
    sp.run(
        [
            ROOT / "fpp",
            "build",
            HERE / "latency.fplus",
            option,
            "--link",
            lib,
            "-o",
            target,
        ],
        env=env,
        cwd=folder,
        check=True,
        timeout=240,
    )
    records = []
    labels = ("regular", "fp64", "wide", "guarded")
    checks = {}
    for trial in range(12):
        raw = sp.check_output(
            [target, inputs_path, str(trial % 4)], text=True, cwd=folder, timeout=60
        ).split()
        need(len(raw) == 40, "missing timed result")
        for step in range(8):
            n, mode, size, elapsed, check = raw[step * 5 : step * 5 + 5]
            index = int(mode)
            need(
                int(n) == step and (step + trial) % 4 == index and int(size) == length,
                "order",
            )
            need(
                float(elapsed) > 0 and math.isfinite(float(check)),
                "invalid clock or result",
            )
            need(
                checks.setdefault(index, float(check)) == float(check),
                "unstable timing control",
            )
            if step >= 4:
                records.append(
                    [
                        label,
                        trial + 1,
                        step - 3,
                        labels[index],
                        length,
                        float(elapsed),
                        float(check),
                    ]
                )
    need(checks[2] == checks[3], "guarded timing checksum")
    medians = {
        name: median(1e9 * r[5] / length for r in records if r[3] == name)
        for name in labels
    }
    print(label, "ns/item", medians, flush=True)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    parser.add_argument(
        "--rattle", type=Path, help="local checkout instead of fetching the pinned file"
    )
    args = parser.parse_args()
    cases = read_cases(args.rattle)
    samples = inputs(cases)
    ref = references(samples, cases)
    args.out.mkdir()
    source = HERE / "evaluate.fplus"
    adapter = HERE / "wide.f90"
    report = {
        "rattle_commit": REV,
        "rounding_source_sha256": SHA,
        "rattle_binary_run": False,
        "correction_constants_checked": len(cases),
        "seed": SEED,
        "window": WIDTH,
        "random_per_function": RANDOM,
        "total": len(samples),
        "gmpy2": g.version(),
        "oracle": g.mpfr_version(),
        "host": platform.system(),
        "os_version": platform.mac_ver()[0],
        "architecture": platform.machine(),
        "programs": {
            f.name: sha(f.read_bytes())
            for f in (source, adapter, HERE / "robust.fplus", HERE / "latency.fplus")
        },
        "reference_sha256": sha(b"".join(u.to_bytes(4, "big") for u in ref)),
        "toolchains": {},
        "backends": {},
    }
    if platform.system() == "Darwin":
        report["cpu"] = sp.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
    for exe in ("gfortran", "flang"):
        report["toolchains"][exe] = sp.check_output(
            [exe, "--version"], text=True
        ).splitlines()[0]
    print(
        "MPFR agreed with all 31 target constants. Testing",
        len(samples),
        "distinct function-input pairs.",
        flush=True,
    )
    with TemporaryDirectory(prefix="fpp-rounding-") as folder:
        d = Path(folder).resolve()
        env = {**os.environ, "FPLUS_BUILD_DIR": str(d / "cache")}
        lib = d / ("wide.dylib" if platform.system() == "Darwin" else "wide.so")
        sp.run(
            [
                "gfortran",
                "-std=f2018",
                "-O3",
                "-fno-fast-math",
                "-ffp-contract=off",
                "-fPIC",
                "-dynamiclib" if platform.system() == "Darwin" else "-shared",
                adapter,
                "-o",
                lib,
            ],
            cwd=d,
            check=True,
        )
        data = "".join(f"{i + 1} {number(u):.17g}\n" for _, i, u in samples).encode()
        report["input_sha256"] = sha(data)
        (args.out / "inputs.txt").write_bytes(data)
        (args.out / "reference.txt").write_text(
            "".join(
                f"{group} {NAMES[i]} {u:08x} {answer:08x}\n"
                for (group, i, u), answer in zip(samples, ref, strict=True)
            )
        )
        timings = []
        csv_input = d / "speed.csv"
        csv_input.write_bytes(data.replace(b" ", b","))
        for label, option in [("GNU", "--cpu"), ("LLVM", "--llvm")]:
            target = d / label
            sp.run(
                [ROOT / "fpp", "build", source, option, "--link", lib, "-o", target],
                env=env,
                cwd=d,
                check=True,
                timeout=240,
            )
            raw = sp.check_output(
                [target, (args.out / "inputs.txt").resolve()], cwd=d, timeout=180
            )
            (args.out / f"{label}.txt").write_bytes(raw)
            print(label, flush=True)
            report["backends"][label] = summarize(samples, ref, raw)
            timings.extend(timing(d, env, lib, label, option, csv_input, len(samples)))
        with (args.out / "timings.csv").open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(
                ["backend", "trial", "order", "method", "items", "seconds", "checksum"]
            )
            writer.writerows(timings)
        report["held_out"] = {"seed": 805041, "per_function": 65536, "groups": {}}
        for part in held_out(samples):
            name = NAMES[part[0][1]]
            print("Held-out", name, flush=True)
            truth = references(part, {})
            values = "".join(f"{i + 1} {number(u):.17g}\n" for _, i, u in part).encode()
            record = {
                "input_sha256": sha(values),
                "reference_sha256": sha(b"".join(u.to_bytes(4, "big") for u in truth)),
            }
            (d / "hold.txt").write_bytes(values)
            for backend in ("GNU", "LLVM"):
                out = sp.check_output([d / backend, d / "hold.txt"], cwd=d, timeout=180)
                parsed = summarize(part, truth, out)
                record[backend] = {
                    "output_sha256": parsed["output_sha256"],
                    **parsed["groups"]["held_out"][name],
                }
            report["held_out"]["groups"][name] = record
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
