"""Independent disorder realizations. Locked grid, left-out heights and size checks."""

import multiprocessing as mp
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from model import (
    ANGLES,
    ATOMS,
    FIELDS,
    TEST,
    Model,
    R,
    central,
    combine,
    metrics,
    pair,
    zeta,
)

LOCK = pd.read_csv(R / "locked.csv").set_index("label")


def fixed(label):
    return tuple(float(LOCK.loc[label, k]) for k in ("W", "B", "tilt"))


w0, b0, a0 = fixed("joint")


def job(task):
    sym, seed, n = task
    h = Model(sym, seed, n)
    params = {"best": (w0, b0, a0), "same_plane": (w0, b0, 0)}
    if n == 48:
        params.update(
            {
                "weak": fixed("under10"),
                "best_plane": fixed("plane"),
                "species": fixed(sym),
            }
        )
        for i, row in pd.read_csv(R / "joint.csv").iloc[1:5].iterrows():
            params[f"neighbor{i + 1}"] = (row.W, row.B, row.tilt)
        for b in FIELDS:
            for a in (0.0, a0):
                params[f"B{b:g}a{a:g}"] = (w0, b, a)
        for a in ANGLES:
            params[f"tilt{a:g}"] = (w0, b0, a)
    unique = {q: h.spectrum(*q) for q in set(params.values())}
    blocks = h.blocks(w0)
    bysector = [pair(central(v)) for v in blocks]
    params["resolved_zero"] = (w0, 0.0, 0.0)
    unique[params["resolved_zero"]] = combine(bysector)
    return [(key, q, *unique[q]) for key, q in params.items()]


def bootstrap(rng, x):
    y = np.asarray(x)
    samples = rng.integers(0, len(y), size=(5000, len(y)))
    return np.quantile(y[samples].mean(axis=1), [0.025, 0.975])


def run():
    rng = np.random.default_rng(10609)
    draws = []
    whole = []
    groups = []
    diffs = []
    curves = []
    with mp.get_context("spawn").Pool(6) as pool:
        for n in (48, 32, 64):
            for sym in ATOMS:
                count = 96 if n == 48 else 40
                samples = pool.map(job, [(sym, 1000 + i, n) for i in range(count)])
                data = defaultdict(list)
                params = {}
                for i, lst in enumerate(samples):
                    for name, q, r1, r2 in lst:
                        data[name].append((r1, r2))
                        params[name] = q
                        draws.append(
                            [
                                sym,
                                n,
                                1000 + i,
                                name,
                                *q,
                                len(r1),
                                np.mean(r1),
                                np.mean(r2),
                                np.mean(r1 < 0.1),
                            ]
                        )
                for key, vals in data.items():
                    r = combine(vals)
                    single = np.array([np.mean(v[0]) for v in vals])
                    lo, hi = bootstrap(rng, single)
                    for p in TEST:
                        target = zeta(p)
                        whole.append(
                            dict(
                                atom=sym,
                                size=n,
                                case=key,
                                W=params[key][0],
                                B=params[key][1],
                                tilt=params[key][2],
                                height=p,
                                replicas=count,
                                lo=lo,
                                hi=hi,
                                ks1=ks_2samp(r[0], target[0], method="asymp").statistic,
                                **metrics(r, p),
                            )
                        )
                    if key in ("best", "same_plane", "resolved_zero", "weak"):
                        for xx in np.linspace(0, 1, 101):
                            curves.append(
                                [sym, n, key, xx, *[np.mean(v <= xx) for v in r]]
                            )
                    if n == 48 and key in (
                        "best",
                        "same_plane",
                        "neighbor2",
                        "neighbor3",
                        "neighbor4",
                        "neighbor5",
                        "species",
                    ):
                        for k in range(12):
                            q = combine(vals[8 * k : 8 * k + 8])
                            groups.append(
                                [
                                    sym,
                                    n,
                                    key,
                                    k,
                                    metrics(q, 22)["score"],
                                    metrics(q, 12)["score"],
                                ]
                            )
                for b in FIELDS if n == 48 else [b0]:
                    tilted = data[f"B{b:g}a{a0:g}"] if n == 48 else data["best"]
                    plane = data[f"B{b:g}a0"] if n == 48 else data["same_plane"]
                    delta = [
                        np.mean(u[0]) - np.mean(v[0]) for u, v in zip(tilted, plane)
                    ]
                    diffs.append(
                        [
                            sym,
                            n,
                            b,
                            a0,
                            np.mean(delta),
                            *bootstrap(rng, delta),
                            sum(np.array(delta) > 0),
                            count,
                        ]
                    )
                print(sym, n, count, flush=True)
    for p in (21, 22, 12):
        q = zeta(p)
        for xx in np.linspace(0, 1, 101):
            curves.append(["zeta", 0, str(p), xx, *[np.mean(v <= xx) for v in q]])
    summary = pd.DataFrame(whole)
    summary.to_csv(R / "validation.csv", index=False)
    pd.DataFrame(
        draws,
        columns=[
            "atom",
            "size",
            "seed",
            "case",
            "W",
            "B",
            "tilt",
            "n",
            "r1",
            "r2",
            "near",
        ],
    ).to_csv(R / "runs.csv", index=False)
    pd.DataFrame(
        groups, columns=["atom", "size", "case", "batch", "score22", "score12"]
    ).to_csv(R / "replication.csv", index=False)
    pd.DataFrame(
        diffs,
        columns=[
            "atom",
            "size",
            "B",
            "tilt",
            "delta",
            "lower",
            "upper",
            "positive",
            "replicas",
        ],
    ).to_csv(R / "paired.csv", index=False)
    pd.DataFrame(
        curves, columns=["atom", "size", "case", "x", "r1_cdf", "r2_cdf"]
    ).to_csv(R / "cdfs.csv", index=False)
    print(
        summary.query(
            'size==48 and height==22 and case in ["best","same_plane","resolved_zero","weak","neighbor2","species"]'
        )
        .round(5)
        .to_string(index=False)
    )


if __name__ == "__main__":
    run()
