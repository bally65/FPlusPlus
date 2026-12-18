import multiprocessing as mp

import numpy as np
import pandas as pd

from model import ATOMS, GRID, TRAIN, Model, R, combine, metrics


def sample(args):
    atom, seed = args
    model = Model(atom, seed)
    vals = [model.spectrum(*point) for point in GRID]
    return np.stack([v[0] for v in vals]), np.stack([v[1] for v in vals])


def run():
    rec = []
    with mp.get_context("spawn").Pool(6) as pool:
        for sym in ATOMS:
            samples = pool.map(sample, [(sym, i) for i in range(16)])
            for j, (w, b, a) in enumerate(GRID):
                all_data = combine([(r[j], q[j]) for r, q in samples])
                rec.append(dict(atom=sym, W=w, B=b, tilt=a, **metrics(all_data, TRAIN)))
            print("finished", sym, len(samples) * len(GRID), flush=True)
    raw = pd.DataFrame(rec)
    raw.to_csv(R / "scan.csv", index=False)
    grid = (
        raw.groupby(["W", "B", "tilt"], as_index=False)[
            ["score", "r1", "r2", "near", "w1", "w2"]
        ]
        .mean()
        .sort_values(["score", "W", "B", "tilt"])
    )
    grid.to_csv(R / "joint.csv", index=False)
    winners = []
    for label, x in [
        ("joint", grid),
        ("under10", grid[grid.B <= 10]),
        ("plane", grid[grid.tilt == 0]),
    ] + [(s, raw[raw.atom == s].sort_values("score")) for s in ATOMS]:
        winners.append(
            dict(
                label=label,
                **{
                    k: float(x.iloc[0][k])
                    for k in ["W", "B", "tilt", "score", "r1", "r2"]
                },
            )
        )
    pd.DataFrame(winners).to_csv(R / "locked.csv", index=False)
    print(pd.DataFrame(winners).round(6).to_string(index=False))


if __name__ == "__main__":
    run()
