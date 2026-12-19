"""Add output-only instrumentation to untimed copies, then compare every element."""

import argparse
import json
import subprocess as sp
import tempfile
from array import array
from hashlib import sha256
from pathlib import Path

FPP = "f4396b1baca4a88f3a77ce303f470a3f0a3e8c7208e34866b404ee4f21a472cf"
RATTLE = "10201602153113f4edef9ef16755018d03ab32041288b5d04c56231039ae4450"


def prepare(source, dest):
    raw = source.read_bytes()
    digest = sha256(raw).hexdigest()
    code = raw.decode()
    if digest == FPP:
        code += "\nfor q: i64 in range(count):\n    print(c[q])\n"
    elif digest == RATTLE:
        anchor = "    let mut checksum: i64 = 0;"
        if code.count(anchor) != 1:
            raise ValueError("Rattle placement")
        code = code.replace(
            anchor,
            """    for q in 0..n * n {
        println!("{}", c[q]);
    }
"""
            + anchor,
        )
    else:
        raise ValueError("unexpected matrix program")
    with dest.open("x", encoding="utf-8") as f:
        f.write(code)


def run(reference, entries, folder):
    if array("i").itemsize != 4:
        raise ValueError("32-bit host integer required")
    for n in (17, 128, 256, 512, 1024):
        path = folder / f"{n}.raw"
        sp.run([reference, str(n), path], cwd=folder, timeout=120, check=True)
        expected = path.read_bytes()
        if len(expected) != 4 * n * n:
            raise ValueError("unavailable oracle")
        want = sum(array("i", expected))
        for lang, binary in entries:
            for mode in ("naive", "reordered"):
                lines = sp.check_output(
                    [binary, mode, str(n), "1"], cwd=folder, timeout=180
                ).splitlines()
                if lang == "fpp":
                    if len(lines) != n * n + 2 or lines[1].split() != [
                        b"checksum",
                        str(want).encode(),
                    ]:
                        raise ValueError("invalid F++ output")
                    cells = lines[2:]
                else:
                    if len(lines) != n * n + 1 or not lines[-1].endswith(
                        ("checksum=" + str(want)).encode()
                    ):
                        raise ValueError("invalid Rattle output")
                    cells = lines[:-1]
                numbers = array("i", map(int, cells))
                if numbers.tobytes() != expected:
                    truth = array("i", expected)
                    first = next(i for i, v in enumerate(numbers) if truth[i] != v)
                    raise ValueError(
                        (n, lang, mode, first, truth[first], numbers[first])
                    )
                print(
                    "M1_CELLS",
                    json.dumps(
                        {
                            "language": lang,
                            "order": mode,
                            "n": n,
                            "bytes_sha256": sha256(expected).hexdigest(),
                            "checksum": want,
                            "cells": len(numbers),
                            "mismatches": 0,
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prepare", type=Path, nargs=2)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--fpp", type=Path)
    ap.add_argument("--rattle", type=Path)
    args = ap.parse_args()
    if args.prepare:
        prepare(*args.prepare)
    else:
        programs = [("fpp", args.fpp.resolve())]
        if args.rattle:
            programs.append(("rattle", args.rattle.resolve()))
        with tempfile.TemporaryDirectory(prefix="i32-cells-") as temp:
            run(args.reference.resolve(), programs, Path(temp).resolve())
