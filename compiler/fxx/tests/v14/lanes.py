"""Bit comparison with an independent map and explicitly ordered lane accumulator."""
import hashlib
import math
import os
from pathlib import Path
import random
import struct
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DRIVER = HERE.parents[3] / "fpp"
OPTIONS = ["debug", "cpu"] + (["incremental", "lto", "llvm"] if "--m5" in sys.argv else [])
WIDTHS = [0, 1, 2, 4, 8, 16, 32]
SIZES = [1, 2, 3, 4, 5, 7, 8, 9, 13, 15, 16, 17, 31, 32, 33, 63, 64, 65, 255, 256, 257, 1025, 4099]


def f32(x):
    return struct.unpack("!f", struct.pack("!f", x))[0]


def reference(source, width, mean, precision):
    cast = f32 if precision == 32 else float
    values = [cast(cast(cast(v) * 0.75) + 0.125) for v in source]
    parts = [0.] * width
    stop = len(values) - len(values) % width
    for i in range(stop):
        j = i % width
        parts[j] = cast(parts[j] + values[i])
    result = 0.
    for p in parts:
        result = cast(result + p)
    for x in values[stop:]:
        result = cast(result + x)
    return cast(result / len(values)) if mean else result


def cases():
    for index, n in enumerate(SIZES):
        r = random.Random(18927 + index)
        yield [math.ldexp(r.uniform(-1, 1), r.randrange(-15, 26)) for _ in range(n)]
    for exp in [24, 54]:
        yield [2.**exp, 1., -2.**exp, 1.] * 17


def program(path):
    source = ["v=csv64('values.csv')"]
    for p in (32, 64):
        source.append(f"x{p}=f{p}(v)")
        for op in ("sum", "mean"):
            for w in WIDTHS:
                arg = f", lanes={w}" if w else ""
                source.append(f"print({op}(x{p}*f{p}(0.75)+f{p}(0.125){arg}))")
    path.write_text("\n".join(source) + "\n")


def checks(d):
    src = d / "checks.fplus"
    program(src)
    expected = []
    changes = {32: 0, 64: 0}
    for values in cases():
        rows = []
        for p in (32, 64):
            for mean in (False, True):
                ordered = reference(values, 1, mean, p)
                for width in WIDTHS:
                    value = reference(values, max(1, width), mean, p)
                    rows.append(("!d" if p == 64 else "!f", value))
                    if width == 8 and value != ordered:
                        changes[p] += 1
        expected.append(rows)
    for mode in OPTIONS:
        app = d / "fold"
        known = d / "known"
        sp.run([DRIVER, "build", HERE / "lanes.fplus", "--"+mode, "-o", known], check=True, timeout=180)
        for n in SIZES:
            probe = sp.run([known, str(n)], text=True, cwd=d, capture_output=True, timeout=10)
            assert probe.returncode == 0 and probe.stdout.split() == ["lanes-pass",str(n)], (mode, n, probe)
        built = sp.run([DRIVER, "build", src, "--"+mode, "--stats", "-o", app],
                       text=True, capture_output=True, timeout=240)
        assert built.returncode == 0 and "explicit lane reductions=20" in built.stderr, built.stderr
        assert "fused scalar tensor maps=56" in built.stderr, built.stderr
        total = 0
        signatures = hashlib.sha256()
        for values, answers in zip(cases(), expected, strict=True):
            (d / "values.csv").write_text("".join(f"{v:.17e}\n" for v in values))
            probe = sp.run([app], cwd=d, text=True, capture_output=True, timeout=20)
            assert probe.returncode == 0, probe
            for j, (text, (fmt, expected_value)) in enumerate(zip(probe.stdout.split(), answers, strict=True)):
                actual = struct.pack(fmt, float(text))
                wanted = struct.pack(fmt, expected_value)
                assert actual == wanted, (mode, len(values), j, text, expected_value)
                signatures.update(actual)
                total += 1
        print("PASS", mode, total, "ordered and lane results, 23 mutation, shape and tail cases",
              signatures.hexdigest(), flush=True)
    print("FP32 / FP64 differences with lanes=8 vs sequential for 50 cases each",
          changes[32], changes[64], flush=True)
    bad = ["sum(x,lanes=0)", "sum(x,lanes=-1)", "sum(x,lanes=3)", "sum(x,lanes=64)",
           "sum(x,lanes=int_arg(1,4))", "mean(x,lanes=2,3)", "max(x,lanes=2)",
           "sum(x,lanes=2,axis=0)", "sum(3,lanes=4)", "sum(x,lanes=4.0)"]
    for line in bad:
        src.write_text("x=ones(2,3)\nprint("+line+")\n")
        probe = sp.run([DRIVER, "check", src], text=True, capture_output=True, timeout=60)
        assert probe.returncode > 0 and "[FPP" in probe.stderr, (line, probe)
    print("PASS", len(bad), "invalid calls rejected")
    for engine in ["direct","native"]:
        script = "x=dynamic(f64([1e16,1,-1e16,1]))\nsum(x)\nsum(x,lanes=2)\nmean(x,lanes=2)\nsum(x,lanes=8)\n:quit\n"
        p = sp.run([DRIVER,"repl"], input=script, env={**os.environ,"FPP_REPL_ENGINE":engine},
                   text=True, capture_output=True, cwd=d, timeout=180)
        assert p.returncode == 0 and not p.stderr.strip(), p
        assert list(map(float,p.stdout.split())) == [1,2,.5,1], p
    print("PASS direct and native REPL")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="Fpp lanes ") as path:
        checks(Path(path))
