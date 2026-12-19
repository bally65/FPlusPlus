"""Rebuilt acceptance cases. No externally supplied source or timings are used."""
import argparse
import json
import math
from pathlib import Path
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FPP = ROOT / "fpp"


def run(*args, ok=0):
    p = sp.run(list(map(str, args)), capture_output=True, text=True, timeout=200)
    if p.returncode != ok:
        raise RuntimeError((Path(args[0]).name, p.returncode, p.stdout[-600:], p.stderr[-1200:]))
    return p.stdout if not ok else p.stderr


def check_diagnostic(src, code, line, col, text):
    args = [FPP, "check", src]
    d, = json.loads(run(*args, "--diagnostics=json", ok=1))
    assert (d["code"], d["line"], d["byte_column"]) == (code, line, col), d
    assert text in d["message"], d
    err = run(*args, ok=1).splitlines()
    assert err[-1] == " "*(col-1)+"^", err
    return [code, line, col, d["message"]]


def ref_pi(n, seed):
    state = seed
    mask = (1 << 64)-1

    def draw():
        nonlocal state
        state ^= (state << 13) & mask
        state ^= state >> 7
        state ^= (state << 17) & mask
        return state >> 38
    inside = sum(draw()**2 + draw()**2 < 2**52 for _ in range(n))
    signed = state - (1 << 64) if state >> 63 else state
    return inside, signed, 4.*inside/n


def verify(directory, backends, scipy):
    report = {"source": "independent reconstructions", "modes": backends}
    report["range_hint"] = check_diagnostic(HERE/"range_hint.fplus", "FPP1201", 3, 10,
                                           "for i: i64 in range(...)")
    report["matmul_error"] = check_diagnostic(HERE/"matmul_error.fplus", "FPP1000", 3, 7, "dimensions")
    invalid = directory/"bad.fplus"
    for source, message in [
        ("a=i64(3)\nb=f64(4)\nc = a + b\nprint(c)", "incompatible types"),
        ("if int_arg(1,1):\n    x=3\nprint(x)", "undefined"),
        ((HERE/"solve.fplus").read_text().replace("solution.x[", "solution.value["), "ok, x, steps, residual, message")]:
        invalid.write_text(source+"\n")
        err = run(FPP, "check", invalid, ok=1)
        assert message in err and "^" in err, err
    fixed = directory/"fixed.fplus"
    fixed.write_text((HERE/"range_hint.fplus").read_text().replace("i in range", "i: i64 in range"))
    assert list(map(int, run(FPP, "run", fixed, "--cpu", "--", 5).split())) == list(range(4))

    # A format test with no clock in the result and no approximate decimal inputs.
    output = directory/"print.fplus"
    output.write_text("""x = f64(3.14149888)
y = f64(-0.0)
print(x, "pi", y, f32(0.25), i64(-9223372036854775808), u64(18446744073709551615))
print(f64([1,0,-2,3]))
print(f32(reshape(arange(6),2,3)))
print(f64(zeros(int_arg(1,2),3)))
print(1, 2, 3)
""")
    report["formats"] = {}
    energies = {}
    for mode in backends:
        flags = ["--"+mode, "--stable-output"]
        stream = run(FPP, "run", output, *flags)
        assert stream.split()[1] == "pi" and float(stream.split()[0]) == 3.14149888, stream
        assert len(stream.splitlines()) == 7, stream
        report["formats"][mode] = stream
        for name in ["hydrogen", "sample_pi", "case_names", "unicode", "sum32", "solve",
                     "reciprocals", "overflow"]:
            exe = directory/name
            run(FPP, "build", HERE/(name+".fplus"), *flags, "-o", exe)
            if name == "overflow":
                msg = run(exe, ok=1)
                assert "integer overflow at line 4" in msg and "in power at overflow.fplus:4" in msg, msg
                assert "in main at overflow.fplus:7" in msg and len(msg.splitlines()) == 3, msg
                assert run(exe, 20).split() == [str(8**20)]
                result = msg.splitlines()
            elif name == "hydrogen":
                values = {n: float(run(exe, n).split()[1]) for n in (100, 200, 400, 800, 1600)}
                errors = [abs(values[n]+.5) for n in values]
                order = [math.log(errors[i]/errors[i+1], 2) for i in range(4)]
                assert min(order) > 1.88 and max(order) <= 2.01, order
                energies = values
                result = {"energies_Ha": values, "orders": order}
            elif name == "sample_pi":
                result = []
                for n, seed in [(1, 1), (2, 11), (37, 123), (50001, 9938221), (131071, 2**63-1)]:
                    hit, state, pi, _ = run(exe, n, seed).split()
                    got = int(hit), int(state), float(pi)
                    assert got == ref_pi(n, seed), got
                    result.append([n, seed, got[0], got[1], got[2].hex()])
            elif name == "reciprocals":
                got = float(run(exe, 100001).split()[0])
                ref = 0.
                for j in range(1, 100002):
                    ref += 1./(j*j)
                assert got == ref, (got.hex(), ref.hex())
                result = got.hex()
            elif name == "sum32":
                result = list(map(float, run(exe).split()))
                assert result == [16769024., 16773120., 16773120., 16773120.], result
            elif name == "solve":
                result = list(map(float, run(exe).split()))
                assert result == [15., 0.], result
            elif name == "case_names":
                result = list(map(int, run(exe).split()))
                assert result == list(range(1, 9))
            else:
                result = run(exe).split()
                assert result == ["碳氫氧", "15", "3", "9"], result
            assert report.setdefault(name, result) == result, (mode, name, result)
        print("PASS", mode, "10 cases, additional diagnostic, stream and boundary checks", flush=True)
    assert len(set(report["formats"].values())) == 1
    host = run(FPP, "emit", HERE/"sample_pi.fplus", "--cpu").split("\ncontains\n",1)[0]
    assert "checked_i(9," not in host and "checked_i(10," not in host
    assert "fpp_taken" in host and host.count("=shiftl(") == 4 and host.count("=shiftr(") == 4
    host = run(FPP, "emit", HERE/"sum32.fplus", "--cpu").split("\ncontains\n",1)[0]
    assert host.count("call tensor_allocate(") == 1 and "x4(i),8)" in host
    if scipy:
        import numpy as np
        import scipy as sci
        import scipy.linalg
        report["scipy"] = {"version": sci.__version__, "numpy": np.__version__, "references": {}}
        for n, energy in energies.items():
            h = 40./(n+1)
            diag = 1./h**2-1./(np.arange(1, n+1)*h)
            off = np.full(n-1, -.5/h**2)
            match = float(scipy.linalg.eigh_tridiagonal(
                diag, off, select="i", select_range=(0, 0), eigvals_only=True)[0])
            report["scipy"]["references"][n] = {"e0": match, "abs_error": abs(energy-match)}
            assert abs(energy-match) < 2e-12
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modes", nargs="+", default=["cpu"], choices=["cpu", "llvm", "debug", "incremental"])
    ap.add_argument("--scipy", action="store_true")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-feedback-") as folder:
        data = verify(Path(folder), args.modes, args.scipy)
    if args.json:
        args.json.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n")
