"""Replay the original ratio calculation and check the full-output evidence."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"benchmarks/matrix_i32"))
import report
import run

# Each tuple pins the raw scheduled processes, full-output aggregate and
# host description, in that order. The old control retains its own pins.
ROUNDS = {
    "round3": (
        "81a16621e3ea83c14afa1d59c760a5752137485b0200002fc3599d849123df78",
        "08fa2602ef1ee55f0ec692dc2d450cf3a927fba0de1b29700d040202aa8fda03",
        "661f8d1b307ce97c39d7b877be43905a8e4342eb197157be510945d92569864a"),
    "round2": (
        "5c624ecda991c118a8edad6c1fd294a48c8217711273dc307b56f46ef9cadb2b",
        "08fa2602ef1ee55f0ec692dc2d450cf3a927fba0de1b29700d040202aa8fda03",
        "6ac4fbe9fb0385477146439c712920411ab36547bca03440ba71fb68c69e2ffa"),
    "round1": (
        "ced126f6cb2f52a812f4f9cd07b782415471d892611f790e911b0f59ba2656d0",
        "08fa2602ef1ee55f0ec692dc2d450cf3a927fba0de1b29700d040202aa8fda03",
        "881302114ac54f063ef0ae76395f786ca7acec23c0310219763fbb9bd506a87d"),
}


def replay(name, write=False):
    directory = ROOT/"benchmarks/results/m1"/name
    for file, digest in zip(("epyc.jsonl","cells.json","setup.json"), ROUNDS[name], strict=True):
        run.need(sha256((directory/file).read_bytes()).hexdigest()==digest, name+" "+file)
    machine = json.loads((directory/"setup.json").read_text())["machine"]
    run.need(machine["seed"]==run.SEED and {int(n):r for n,r in machine["reps"].items()}==run.REPS, "parameters")
    cells = json.loads((directory/"cells.json").read_text())
    run.need(len(cells)==20, "full-output coverage")
    total = 0
    for n in (17,*run.REPS):
        block = [c for c in cells if c["n"]==n]
        run.need({(c["language"],c["order"]) for c in block}==set(run.CONFIGS[:-1]), "configurations")
        run.need(len({c["bytes_sha256"] for c in block})==1, "output mismatch")
        for c in block:
            run.need(c["mismatches"]==0 and c["cells"]==n*n and c["checksum"]==run.expected(n), "values")
            total += c["cells"]
    # Share the exact baseline report implementation, with independent pins.
    old_dir,old_sha = report.DIR,report.SHA
    try:
        report.DIR,report.SHA = directory,ROUNDS[name][0]
        summary = report.calculate()
    finally:
        report.DIR,report.SHA = old_dir,old_sha
    output = directory/"summary.csv"
    if write:
        output.write_text(summary)
    run.need(output.read_text()==summary, "published ratios changed")
    print("PASS", name, "200 processes,", total, "compared cells")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    options=p.parse_args()
    for key in sorted(ROUNDS):
        replay(key,options.write)
