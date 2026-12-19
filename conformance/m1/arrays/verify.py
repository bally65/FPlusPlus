"""Check M1 real array semantics, legacy behavior and mixed cache transitions."""

import argparse
import collections
import csv
import hashlib
import json
import os
import random
import re
import subprocess as sp
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = {
    "GNU": "--cpu",
    "LLVM": "--llvm",
    "checked": "--debug",
    "incremental": "--incremental",
    "LTO": "--lto",
}
ERRORS = (
    ["tensor index out of bounds"] * 4
    + ["zero step in tensor slice"] * 2
    + [
        "invalid tensor dimension",
        "tensor broadcast mismatch",
        "matmul inner dimensions differ",
        "reshape changes element count",
    ]
    + ["empty reduction has no extremum"] * 6
    + ["tensor index out of bounds"] * 5
    + [
        "tensor axis out of range",
        "reduction axis out of range",
        "tensor element limit",
        "empty specialized operand",
        "empty specialized operand",
        "matmul inner dimensions differ",
        "only one inferred reshape dimension is allowed",
        "cannot infer a reshape dimension from a zero product",
        "reshape changes element count",
        "reshape changes element count",
    ]
)
SEED = 20261219


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def corpus():
    src = []
    expected = []
    rng = random.Random(SEED)
    for index in range(4096):
        n = index % 65
        edge = [-(2**63), -n - 1, -n, -1, 0, 1, n - 1, n, n + 1, 2**63 - 1]
        if index % 2 == 0:
            start, stop, step = rng.choice(edge), rng.choice(edge), rng.choice(edge)
        else:
            start, stop, step = (
                rng.randint(-85, 85),
                rng.randint(-85, 85),
                rng.randint(-12, 12),
            )
        if step == 0:
            step = 1
        src.append(f"{n} {start} {stop} {step}\n")
        values = list(range(n))[start:stop:step]
        expected.extend([len(values), *values])
    return "".join(src), expected


def execute(d, env, *args):
    return sp.run(args, env=env, cwd=d, capture_output=True, timeout=240, check=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="new output folder")
    args = ap.parse_args()
    root = HERE.parents[2]
    actual = sp.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip()

    args.out.mkdir()
    source, truth = corpus()
    rows = []

    def record(mode, kind, case, ok, observation):
        rows.append([mode, kind, case, "pass" if ok else "fail", observation])
        if not ok:
            print("FAIL", rows[-1], flush=True)

    with tempfile.TemporaryDirectory(prefix="Fpp.shape.") as td:
        d = Path(td).resolve()
        fpp = root / "fpp"
        env = {
            **os.environ,
            "FPLUS_BUILD_DIR": str(d / "cache"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }

        def run(*cmd):
            return execute(d, env, *cmd)

        inputs = d / "slices.txt"
        inputs.write_text(source)
        for name, opt in MODES.items():
            for stem in ("array_ok", "array_errors", "slice_diff"):
                exe = d / stem
                if exe.exists():
                    exe.unlink()
                proc = run(
                    fpp,
                    "build",
                    HERE / (stem + ".fplus"),
                    opt,
                    "--std=m1",
                    "--deny-unsafe",
                    "-o",
                    exe,
                )
                if proc.returncode:
                    raise RuntimeError(
                        (name, stem, proc.stderr.decode(errors="replace")[-900:])
                    )
                if stem == "array_ok":
                    for n in (2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33, 64):
                        p = run(exe, str(n))
                        record(
                            name,
                            "accepted",
                            str(n),
                            p.returncode == 0
                            and p.stdout.split() == [b"ARRAY-OK", str(n).encode()],
                            "positive shape assertions",
                        )
                elif stem == "array_errors":
                    for index, error in enumerate(ERRORS, 1):
                        p = run(exe, str(index))
                        match = re.search(
                            r"F\+\+ (.*) at line (\d+)",
                            p.stderr.decode(errors="replace"),
                        )
                        valid = (
                            p.returncode > 0 and match is not None and match[1] == error
                        )
                        record(
                            name,
                            "expected diagnostic",
                            str(index),
                            valid,
                            match[0] if match else "exit " + str(p.returncode),
                        )
                else:
                    p = run(exe, inputs)
                    got = [int(x) for x in p.stdout.split()]
                    if p.returncode != 0:
                        print(p.stderr[:300])
                    if got != truth:
                        print(
                            "First mismatch",
                            next(
                                (
                                    i
                                    for i, (x, y) in enumerate(
                                        zip(truth, got, strict=False)
                                    )
                                    if x != y
                                ),
                                len(got),
                            ),
                            flush=True,
                        )
                    record(
                        name,
                        "Python slicing",
                        "4096",
                        p.returncode == 0 and got == truth,
                        digest(" ".join(map(str, got)).encode()),
                    )
            print(
                name,
                "completed 14 shapes, 31 rejection paths and 4096 slices",
                flush=True,
            )
        probes = json.loads((HERE / "migration.json").read_text())
        for label, program, argv in probes:
            f = d / (label + ".fplus")
            f.write_text(program)
            need_default = label in ("broadcast", "reverse")
            for name in ("GNU", "LLVM", "checked"):
                for extended in [False, True]:
                    extra = ["--std=m1"] if extended else ["--std=1.4"]
                    p = run(
                        fpp, "run", f, MODES[name], "--deny-unsafe", *extra, "--", *argv
                    )
                    ok = (
                        (p.returncode == 0 and p.stdout.strip() == b"OK")
                        if extended or need_default
                        else p.returncode > 0
                        and (b"FPP" in p.stderr or b"F++ " in p.stderr)
                    )
                    record(
                        name,
                        "preview" if extended else "unchanged default",
                        label,
                        ok,
                        "accepted" if p.returncode == 0 else "rejected",
                    )
        file = d / "runtime.fplus"
        file.write_text('n=int_arg(1)\nx=arange(n)\nassert x[-1]==3\nprint("OK")\n')
        for mode, options in [
            ("cached", ["--cpu", "--cache"]),
            ("project cache", ["--incremental", "--cache"]),
        ]:
            for j, extended in enumerate([True, True, False, True, False, False]):
                p = run(
                    fpp,
                    "run",
                    file,
                    *options,
                    *(["--array-preview"] if extended else []),
                    "--deny-unsafe",
                    "--",
                    "4",
                )
                ok = (
                    p.returncode == 0 and p.stdout.strip() == b"OK"
                    if extended
                    else p.returncode > 0 and b"tensor index out of bounds" in p.stderr
                )
                record(
                    mode,
                    "cache transition",
                    str(j),
                    ok,
                    "preview" if extended else "default",
                )
        for j, code in enumerate(
            [
                "print(len(zeros(())))",
                "print(ones(())[-1])",
                "print(arange(3)[-4])",
                "print(zeros(-1,3))",
                "print(zeros(4)[::0])",
            ]
        ):
            file.write_text(code + "\n")
            p = run(fpp, "run", file, "--array-preview", "--cpu", "--deny-unsafe")
            record(
                "GNU",
                "invalid shape expression",
                code,
                p.returncode > 0 and (b"FPP" in p.stderr or b"F++ " in p.stderr),
                "rejected" if p.returncode else "unexpected success",
            )
        p = run(fpp, "build", file, "--array-preview", "--gpu", "-o", d / "forbidden")
        record(
            "GPU",
            "explicit unsupported mode",
            "--gpu",
            p.returncode == 2 and b"supports CPU" in p.stderr,
            "explicit refusal",
        )
    with (args.out / "cases.tsv").open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["configuration", "group", "case", "status", "observed"])
        w.writerows(rows)
    stats = collections.Counter(r[3] for r in rows)
    meta = {
        "source": actual,
        "seed": SEED,
        "modes": MODES,
        "input_sha256": digest(source.encode()),
        "python_output_sha256": digest(" ".join(map(str, truth)).encode()),
        "slice_cases_per_mode": 4096,
        "values_compared_per_mode": len(truth) - 4096,
        "positive_assertions_per_shape": sum(
            l.startswith("assert ")
            for l in (HERE / "array_ok.fplus").read_text().splitlines()
        ),
        "cases": len(rows),
        "counts": dict(stats),
        "programs": {
            f.name: digest(f.read_bytes())
            for f in [
                Path(__file__),
                HERE / "array_errors.fplus",
                HERE / "array_ok.fplus",
                HERE / "slice_diff.fplus",
                HERE / "migration.json",
            ]
        },
    }
    (args.out / "summary.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("total", stats, flush=True)
    if stats["fail"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
