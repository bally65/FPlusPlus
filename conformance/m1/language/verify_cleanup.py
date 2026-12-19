"""Check the exact cleanup order, propagated errors and cooperative cancellation."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
FPP = HERE.parents[2]/"fpp"


def build_and_run(d, program, mode, expected, count=None, fatal=False):
    flags = ["--std=m1", "--"+mode]
    if program in ("cancel","loop_ownership"):
        flags.append("--system")
    exe = d/"test"
    sp.run([FPP,"build",HERE/(program+".fplus"),*flags,"-o",exe],check=True,timeout=180)
    result = sp.run([exe]+([] if count is None else [str(count)]),capture_output=True,text=True,timeout=120)
    got = [line.strip() for line in result.stdout.splitlines()]
    if result.returncode != int(fatal) or got != expected:
        raise RuntimeError((program, mode, result.returncode, got, result.stderr[-500:]))
    if fatal:
        if "failed to close" not in result.stderr or "in run at cleanup_fatal.fplus:10" not in result.stderr:
            raise RuntimeError(result.stderr)
    elif result.stderr:
        raise RuntimeError(result.stderr)
    return got


def verify(d, mode, rounds):
    fail_msg = "deferred call failed at line 43 release failure"
    sequence = "6 7 1 3 2 1 4 2 1 5 2 7 1 8 10 21 11 32 12 9 88 90".split()
    sequence.extend([fail_msg, "88", "90", "primary | "+fail_msg])
    return {"ordering":build_and_run(d,"cleanup",mode,sequence),
            "failure":build_and_run(d,"cleanup_fatal",mode,["last-cleanup"],fatal=True),
            "owners":build_and_run(d,"loop_ownership",mode,["LOOP-OK"]),
            "cooperative_cancel":build_and_run(d,"cancel",mode,[f"CANCEL-OK  {rounds}"],rounds)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes", nargs="+", default=["cpu"])
    p.add_argument("--rounds", type=int, default=32)
    p.add_argument("--json", type=Path)
    opts=p.parse_args()
    results={}
    if opts.rounds<1:
        raise ValueError("positive cancellation count required")
    with tempfile.TemporaryDirectory(prefix="cleanup-") as tmp:
        legacy=sp.run([FPP,"check",HERE/"cleanup.fplus","--std=1.4"],capture_output=True,text=True,timeout=60)
        if legacy.returncode != 1 or "outer block" not in legacy.stderr:
            raise RuntimeError("legacy grammar changed")
        for backend in opts.modes:
            results[backend]=verify(Path(tmp),backend,opts.rounds)
            print("PASS",backend,"LIFO, return, break, continue, try, failed cleanup and",
                  opts.rounds,"cooperative cancellations",flush=True)
    if opts.json:
        opts.json.write_text(json.dumps(results,indent=2)+"\n")
