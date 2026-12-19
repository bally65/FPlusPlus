"""Interleave independent model processes. No network or downloaded code."""
from pathlib import Path
import argparse
import importlib.metadata
import json
import os
import random
import re
import subprocess as sp
import sys
import time
from cases import snapshot, PROMPTS, PINS

HERE = Path(__file__).resolve().parent
METHODS = {
    "mlx": [sys.executable, str(HERE/"reference.py")],
    "native": [str(HERE/"build/qwen")],
    "split": [str(HERE/"build/qwen")],
    "bf16": [str(HERE/"build/qwen-bf16")],
}


def run(method, model, prompt, limit):
    cmd = METHODS[method] + [str(model), prompt, str(limit)]
    if method != "mlx":
        cmd += ["1" if method in ("split", "bf16") else "0", "0"]
    start = time.perf_counter_ns()
    p = sp.run(["/usr/bin/time", "-l", *cmd], capture_output=True, text=True,
               timeout=240, env={**os.environ, "LC_ALL": "C",
                                "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    full = time.perf_counter_ns()-start
    if p.returncode:
        raise RuntimeError((method, p.returncode, p.stderr[:1500], p.stdout[-500:]))
    data = {line.split()[0]: list(map(int, line.split()[1:]))
            for line in p.stdout.splitlines() if line.strip()}
    layers, n, m = data["shape"]
    if n != len(data["prompt"]) or m != len(data["output"]) or m > limit:
        raise ValueError("bad model framing")
    if m < limit and data["output"][-1] not in (151643, 151645):
        raise ValueError("unexpected generation stop")
    if min(data["timing_ns"]) < 0 or data["timing_ns"][2] == 0:
        raise ValueError("invalid timing")
    for key, field in [("rss", "maximum resident set size"),
                       ("footprint", "peak memory footprint")]:
        data[key] = int(re.search(r"(\d+)\s+"+field, p.stderr)[1])
    return dict(method=method, wall_ns=full, **data)


def divergence(a, b):
    for i, (x, y) in enumerate(zip(a,b), 1):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b)) + 1
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--limit", type=int, default=96)
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=["mlx", "native", "split"])
    parser.add_argument("--models", nargs="+", choices=PINS, default=list(PINS))
    parser.add_argument("--prompts", nargs="+", choices=PROMPTS, default=list(PROMPTS))
    parser.add_argument("--seed", type=int, default=347871)
    args = parser.parse_args()
    if "mlx" not in args.methods or len(set(args.methods)) != len(args.methods):
        parser.error("include one MLX reference and use distinct methods")
    if args.trials < 1 or not 1 <= args.limit <= 4096:
        parser.error("check trials and token limit")
    args.output.mkdir(parents=True,exist_ok=False)
    models = {s: snapshot(s) for s in args.models}
    rng = random.Random(args.seed)
    settings = {k: v for k, v in vars(args).items() if k != "output"}
    settings.update({pkg: importlib.metadata.version(pkg) for pkg in ("mlx", "mlx-lm", "transformers")})
    settings.update(python=sys.version.split()[0], pins=PINS)
    (args.output/"config.json").write_text(json.dumps(settings, indent=2)+"\n")
    with (args.output/"measurements.jsonl").open("x") as log:
        for trial in range(1,args.trials+1):
            tasks = [(size,name) for size in models for name in args.prompts]
            rng.shuffle(tasks)
            for size,name in tasks:
                methods = list(args.methods)
                rng.shuffle(methods)
                rows = [run(method, models[size], PROMPTS[name], args.limit) for method in methods]
                ref = next(r for r in rows if r["method"] == "mlx")
                labels = []
                for row in rows:
                    if row["prompt"] != ref["prompt"]:
                        raise RuntimeError(("input mismatch", name, size, row["method"]))
                    delta = divergence(row["output"], ref["output"])
                    row.update(trial=trial, size=size, case=name, first_difference=delta)
                    pre, dec = row["timing_ns"][2:]
                    pt = len(row["prompt"])*1e9/pre
                    dt = (len(row["output"])-1)*1e9/dec if dec else 0
                    labels.append(f"{row['method']} {pt:.0f}/{dt:.1f} diff={delta}")
                    print(json.dumps(row, separators=(",",":")),file=log,flush=True)
                print(trial,size,name,*labels,flush=True)


if __name__ == "__main__":
    main()
