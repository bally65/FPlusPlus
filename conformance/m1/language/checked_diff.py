"""Compare all signed integer pairs with unbounded arithmetic."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import random
import re
import subprocess as sp
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIDTHS = (8, 16, 32, 64)
SEED = 614061
MODES = ("cpu", "llvm", "debug")
SAMPLES = 1024


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def cases():
    r = random.Random(SEED)
    lines = ["f=read_text(text_arg(1)).split()", "k=i64(0)"]
    inputs = []
    expected = []
    for left, right in itertools.product(WIDTHS, repeat=2):
        name = f"t{left}x{right}"
        lines.extend(
            [
                f"for {name}: i64 in range({SAMPLES}):",
                f"    x{name}=i{left}(i64(f[k]))",
                f"    y{name}=i{right}(i64(f[k+1]))",
                "    k=k+2",
                f"    print(i64(x{name}+y{name}), i64(x{name}-y{name}), i64(x{name}*y{name}))",
            ]
        )
        bound = 2 ** (max(left, right) - 1)
        max_a = 2 ** (left - 1)
        max_b = 2 ** (right - 1)
        n = 0
        for a, b in [
            (0, 0),
            (-max_a, 0),
            (max_a - 1, 0),
            (0, max_b - 1),
            (1, -1),
            (-1, 1),
        ] + ([(2**53 + 1, 1)] if left == 64 else []):
            if all(-bound <= v < bound for v in (a + b, a - b, a * b)):
                inputs.append(f"{a} {b}\n")
                expected.extend([a + b, a - b, a * b])
                n += 1
        limit = math.isqrt(bound - 1)
        while n < SAMPLES:
            a = r.randint(-min(limit, max_a - 1), min(limit, max_a - 1))
            b = r.randint(-min(limit, max_b - 1), min(limit, max_b - 1))
            if not all(-bound <= v < bound for v in (a + b, a - b, a * b)):
                continue
            inputs.append(f"{a} {b}\n")
            expected.extend([a + b, a - b, a * b])
            n += 1
    lines.append("assert k==len(f)")
    return "\n".join(lines) + "\n", "".join(inputs), expected


def trap_cases():
    src = ["mode=int_arg(1)", "x=int_arg(2)", "y=int_arg(3)"]
    args = []
    for w in WIDTHS:
        limit = 2 ** (w - 1)
        for symbol, a, b in [
            ("+", limit - 1, 1),
            ("+", -limit, -1),
            ("-", -limit, 1),
            ("-", limit - 1, -1),
            ("*", -limit, -1),
            ("*", limit - 1, 2),
            ("*", -limit, 2),
        ]:
            src.append(("if " if not args else "elif ") + f"mode=={len(args) + 1}:")
            src.append(f"    print(i{w}(x){symbol}i{w}(y))")
            args.append((str(len(args) + 1), str(a), str(b), len(src)))
    return "\n".join(src) + "\n", args


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    origin = HERE.parents[2]
    args.out.mkdir()
    text, raw, expected = cases()
    errors, exceptions = trap_cases()
    records = []
    with tempfile.TemporaryDirectory(prefix="F++-arithmetic-") as folder:
        work = Path(folder).resolve()
        (work / "positive.fplus").write_text(text)
        (work / "negative.fplus").write_text(errors)
        (work / "pairs").write_text(raw)
        for edition in ("1.4", "m1"):
            env = {**os.environ, "FPLUS_BUILD_DIR": str(work / "tools")}
            for mode in MODES:
                for group in ("positive", "negative"):
                    exe = work / (group + edition + mode)
                    sp.run(
                        [
                            origin / "fpp",
                            "build",
                            work / (group + ".fplus"),
                            "--" + mode,
                            "--deny-unsafe",
                            "--std="+edition,
                            "-o",
                            exe,
                        ],
                        cwd=work,
                        env=env,
                        check=True,
                        timeout=180,
                    )
                    if group == "positive":
                        out = sp.check_output(
                            [exe, work / "pairs"], timeout=90, cwd=work, text=True
                        )
                        values = [int(x) for x in out.split()]
                        need(
                            values == expected, (edition, mode, "integer differential")
                        )
                        records.append(
                            [
                                edition,
                                mode,
                                group,
                                len(expected),
                                sha(" ".join(map(str, values)).encode()),
                            ]
                        )
                    else:
                        observation = []
                        for index, a, b, line in exceptions:
                            p = sp.run(
                                [exe, index, a, b],
                                cwd=work,
                                capture_output=True,
                                check=False,
                                timeout=10,
                            )
                            match = re.search(
                                rb"F\+\+ integer overflow at line (\d+)", p.stderr
                            )
                            need(
                                p.returncode > 0 and match and int(match[1]) == line,
                                (edition, mode, index, a, b, line, p.stderr[:130]),
                            )
                            observation.append(f"{index} {line}")
                        records.append(
                            [
                                edition,
                                mode,
                                group,
                                len(observation),
                                sha("\n".join(observation).encode()),
                            ]
                        )
                print(
                    "PASS",
                    edition,
                    mode,
                    len(expected),
                    "arithmetic outputs",
                    len(exceptions),
                    "overflow locations",
                    flush=True,
                )
    with (args.out / "results.tsv").open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["edition", "mode", "test", "count", "digest"])
        w.writerows(records)
    report = {
        "commit": sp.check_output(["git", "-C", origin, "rev-parse", "HEAD"], text=True).strip(),
        "seed": SEED,
        "cases_per_width_pair": SAMPLES,
        "widths": WIDTHS,
        "modes": MODES,
        "raw_sha256": sha(raw.encode()),
        "driver_sha256": sha(Path(__file__).read_bytes()),
    }
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
