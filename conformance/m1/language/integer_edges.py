"""Independent, exact, all-width checks for the CPU integer lowering."""
import argparse
import itertools
import json
from pathlib import Path
import random
import subprocess as sp
import tempfile

FPP = Path(__file__).resolve().parents[3]/"fpp"
WIDTHS = (8, 16, 32, 64)
TYPES = [(s+str(w), w, s=="i") for s in "iu" for w in WIDTHS]


def bounds(w, signed):
    return (-(1<<(w-1)), (1<<(w-1))-1) if signed else (0, (1<<w)-1)


def check(exe, args, expected, error=None):
    p = sp.run([exe, *map(str, args)], capture_output=True, text=True, timeout=10)
    if error:
        if p.returncode != 1 or error not in p.stderr or "Backtrace:" in p.stderr:
            raise RuntimeError((args, error, p.returncode, p.stderr[-500:]))
    elif p.returncode or list(map(int, p.stdout.split())) != expected:
        raise RuntimeError((args, p.returncode, p.stderr[-240:], p.stdout[:200], expected[:18]))


def build(d, flags, code):
    source = d/"case.fplus"
    exe = d/"run"
    source.write_text(code)
    sp.run([FPP, "build", source, *flags, "-o", exe], check=True, timeout=240)
    return exe


def verify(d, mode):
    flags = ["--"+mode, "--stable-output"]
    rng = random.Random(192613)
    totals = dict(shifts=0, limits=0, conversions=0, rejects=0, conditional=0, mixed=0)
    conversions = []
    arithmetic = []
    outputs = []
    for tag, w, signed in TYPES:
        mask = (1<<w)-1
        lo, hi = bounds(w, signed)
        def signed_value(x):
            y = x & mask
            return y-(mask+1) if signed and y >> (w-1) else y
        numbers = sorted({lo, hi, lo+1, hi-1, 0, 1, 2, hi//2, *[rng.randint(lo, hi) for _ in range(29)]})
        lines = [f"x={tag}(text_arg(1))"]
        for n in range(w):
            # Both untyped and explicitly signed / unsigned constant counts.
            lines.append(f"print(shl(x,{n}),shr(x,i64({n})),ashr(x,u64({n})))")
        lines.extend(("n=int_arg(2,0)", "print(shl(x,n),shr(x,n),ashr(x,n))"))
        exe = build(d, flags, "\n".join(lines)+"\n")
        for x in numbers:
            dynamic = rng.randrange(w)
            ref = []
            for n in [*range(w), dynamic]:
                ref.extend((signed_value(x<<n), signed_value((x&mask)>>n), signed_value(x>>n)))
            check(exe, [x, dynamic], ref)
            totals["shifts"] += len(ref)
        for n in (-1, w, 2**63-1):
            check(exe, [hi, n], [], "shift count")
            totals["rejects"] += 1

        for tag2, w2, signed2 in TYPES:
            lo2, hi2 = bounds(w2, signed2)
            for x in sorted({lo, hi, 0, min(hi, hi2), max(lo, lo2), min(hi, hi2+1)}):
                conversions.append((f"{tag2}({tag}(text_arg(2)))", x, x if lo2 <= x <= hi2 else None))
            op = f"{tag}(1)+{tag2}(1)"
            if signed != signed2:
                source = d/"mixed.fplus"
                source.write_text(f"print({op})\n")
                p = sp.run([FPP, "check", source, "--diagnostics=json"], text=True, capture_output=True, timeout=20)
                if p.returncode != 1 or "signed and unsigned" not in json.loads(p.stderr)[0]["message"]:
                    raise RuntimeError((mode, op, p.stderr[-300:]))
                totals["mixed"] += 1
            else:
                # Each legal type pair must widen to max(width).
                arithmetic.append(f"print({tag}({hi})+{tag2}(0), {tag}(0)+{tag2}({hi2}))")
                outputs.extend((hi, hi2))
        arithmetic.append(f"print({tag}({lo}),{tag}({hi}))")
        outputs.extend((lo, hi))
    for num in (2**53-1, 2**53, 2**53+1, 2**63-1):
        arithmetic.append(f"print(i64({num}),u64({num}),i64({num})-1)")
        outputs.extend((num, num, num-1))
    exe = build(d, flags, "\n".join(arithmetic)+"\n")
    check(exe, [], outputs)
    totals["limits"] = len(outputs)

    # Test failed runtime narrowings, avoiding static literal folding.
    code = ["k=int_arg(1)"]
    for i,(expr,_,_) in enumerate(conversions):
        code.append(f"if k=={i}:\n    print({expr})")
    exe = build(d, flags, "\n".join(code)+"\n")
    for i, (_, num, value) in enumerate(conversions):
        check(exe, (i, num), [value], "overflow" if value is None else None)
        totals["conversions"] += 1
        totals["rejects"] += value is None

    code = ['k=int_arg(1)', 'assert 1 or shl(i32(1),32)', 'assert not (0 and shr(u64(1),-1))']
    problems = []
    for tag, w, signed in TYPES:
        lo, hi = bounds(w, signed)
        problems.extend([(f"{tag}({hi})+1", "overflow"), (f"{tag}({lo})-1", "overflow"),
                         (f"{tag}({hi})*2", "overflow"), (f"{tag}(1)//0", "division by zero"),
                         (f"{tag}(1)%0", "division by zero")])
        problems.extend((f"{op}({tag}(1),{n})", "shift count")
                        for op,n in itertools.product(("shl", "shr", "ashr"), (-1,w)))
        if signed:
            problems.append((f"{tag}({lo})//-1", "overflow"))
    for i, (expr, _) in enumerate(problems):
        code.append(f"if k=={i}:\n    print({expr})")
    exe = build(d, flags, "\n".join(code)+"\n")
    check(exe, [-1], [])
    for i, (_, message) in enumerate(problems):
        check(exe, [i], [], message)
        totals["rejects"] += 1
    # Conditional increment optimization must not trap on an untaken arm.
    source = """x=int_arg(1)
n=int_arg(2)
if n>0:
    x=x+1
print(x)
"""
    exe = build(d, flags, source)
    top = (1<<63)-1
    for x,n in itertools.product((-top-1, -1, 0, top-1, top), (-1,0,1)):
        check(exe, [x,n], [x+int(n>0)], "overflow" if x==top and n>0 else None)
        totals["conditional"] += 1
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", nargs="+", default=["cpu"])
    parser.add_argument("--json", type=Path)
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-integer-") as td:
        results = {}
        for backend in opts.modes:
            results[backend] = verify(Path(td), backend)
            print("PASS", backend, results[backend], flush=True)
    if opts.json:
        opts.json.write_text(json.dumps(results, indent=2)+"\n")
