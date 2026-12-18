"""Zeeman response from actual tabulated g and symmetry controls. Not an ab initio atom."""

import numpy as np
import pandas as pd
from scipy.linalg import eigvalsh

from model import (
    ATOMS,
    FIELDS,
    MU,
    RX,
    RY,
    RZ,
    Model,
    R,
    combine,
    direction,
    metrics,
    pair,
    subset,
    table,
    zeeman,
)


def simulate():
    rows = []
    summary = []
    anchors = []
    errors = []
    pooldata = []
    markers = []
    traj = []
    W, B, theta = (
        pd.read_csv(R / "locked.csv").iloc[0][["W", "B", "tilt"]].astype(float)
    )
    for sym in ATOMS:
        d = table(sym)
        for idx, row in d.dropna(subset=["lande"]).iterrows():
            for m in range(-row.J, row.J + 1):
                rows.append((sym, idx, row.J, row.parity, m, row.energy, row.lande))
        levels = subset(sym)
        anchors.append(levels)
        par = levels.parity.iloc[0]
        ev = levels.energy.values
        other = d[(d.J.isin([1, 3])) & (d.parity == par)].energy.values
        nearest = np.min(abs(other[None, :] - ev[:, None]), axis=1)
        for b in (0.1, 1.0, 10.0, B):
            shifts = MU * b * levels.lande.values
            markers.append(
                [
                    sym,
                    b,
                    ev[0],
                    ev[-1],
                    np.median(np.diff(ev)),
                    np.median(nearest),
                    np.median(shifts),
                    np.mean(shifts >= nearest),
                ]
            )
        model = Model(sym, 1000)
        T = np.kron(np.eye(48), RY)
        for b, angle in [(0, 0), (10, theta), (B, 0), (B, theta)]:
            H = model.matrix(W, b, angle)
            Hrev = model.matrix(W, -b, angle)
            d0, mix, x, y, z = model.arrays
            bx, by, bz = direction(b, angle)
            exact = d0 + W * mix + MU * (bx * x + 1j * by * y + bz * z)
            herm = abs(H - H.conj().T).max()
            asm = abs(H - exact).max()
            tr = abs(T @ H.conj() @ T.T - Hrev).max()
            reverse = abs(eigvalsh(H) - eigvalsh(Hrev)).max()
            D2 = []
            for t in [np.eye(5), RX, RY, RZ]:
                U = np.kron(np.eye(48), t) @ T
                D2.append(np.linalg.norm(U @ H.conj() @ U.T - H) / np.linalg.norm(H))
            assert herm < 1.0e-9 and asm < 1.0e-8 and reverse < 1.0e-7 and tr < 1.0e-9
            assert min(D2) < 1.0e-10 if b == 0 or angle == 0 else min(D2) > 1.0e-7
            errors.append([sym, b, angle, herm, asm, tr, reverse, min(D2), *D2])
            if b == 0:
                grouped = np.sort(np.concatenate(model.blocks(W)))
                assert max(abs(grouped - eigvalsh(H))) < 1.0e-7
        # Check that a single external field without either anisotropy is just a rotation.
        for b in [0.0, 0.1, 1.0, 10.0, B]:
            vals = np.sort(
                (
                    ev[:, None]
                    + MU * b * levels.lande.values[:, None] * np.arange(-2, 3)[None, :]
                ).ravel()
            )
            for a in [0.0, theta, 75.0]:
                assert np.allclose(
                    vals, model.energy(0.0, b, a) + ev.mean(), atol=1.0e-7, rtol=0.0
                )
        # Representative spectrum, not selected by agreement with the target.
        for ang in [0.0, theta]:
            for b in [0.0, *FIELDS]:
                eig = model.energy(W, b, ang) + ev.mean()
                for rank, v in enumerate(eig):
                    pooldata.append([sym, 1000, W, ang, b, rank + 1, v])
            for b in np.linspace(0, 1800, 121):
                eig = model.energy(W, b, ang) + ev.mean()
                for rank in range(113, 127):
                    traj.append([sym, ang, b, rank + 1, eig[rank]])
    a = pd.DataFrame(rows, columns=["atom", "id", "J", "parity", "m", "E0", "g"])
    for b in [0.0, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0]:
        col = f"B{b:g}"
        a[col] = zeeman(a.E0.values, a.g.values, a.m.values, b)
        assert np.allclose(
            a.groupby(["atom", "id"])[col].mean(),
            a.groupby(["atom", "id"]).E0.first(),
            atol=1.0e-7,
            rtol=0.0,
        )
        for sym in ATOMS:
            joint = a[a.atom == sym]
            ks = []
            for _, g in joint.groupby(["J", "parity", "m"]):
                if len(g) < 10:
                    continue
                z = np.unique(g[col])
                ks.append(pair(np.sort(z)))
            result = combine(ks)
            summary.append(
                dict(
                    atom=sym,
                    B=b,
                    sectors=len(ks),
                    levels=joint.id.nunique(),
                    sublevels=len(joint),
                    **metrics(result, 22),
                )
            )
    a.to_csv(R / "zeeman.csv", index=False)
    pd.concat(anchors).to_csv(R / "anchors.csv", index=False)
    pd.DataFrame(
        pooldata, columns=["atom", "seed", "W", "tilt", "B", "rank", "energy"]
    ).to_csv(R / "spectrum.csv", index=False)
    pd.DataFrame(traj, columns=["atom", "tilt", "B", "rank", "energy"]).to_csv(
        R / "trajectory.csv", index=False
    )
    e = pd.DataFrame(
        errors,
        columns=[
            "atom",
            "B",
            "tilt",
            "hermitian",
            "assembly",
            "reverse_time",
            "spectrum_B_minusB",
            "min_D2",
            "id_T",
            "Rx_T",
            "Ry_T",
            "Rz_T",
        ],
    )
    e.to_csv(R / "symmetry.csv", index=False)
    diag = pd.DataFrame(
        markers,
        columns=[
            "atom",
            "B",
            "e_low",
            "e_high",
            "median_gap",
            "median_nearest_other_J",
            "median_adjacent_zeeman",
            "fraction_shift_larger",
        ],
    )
    diag.to_csv(R / "validity.csv", index=False)
    t = pd.DataFrame(summary)
    t.to_csv(R / "isolated.csv", index=False)
    print(t[t.B.isin([0, 1, 10])].round(5).to_string(index=False))
    print(diag.round(4).to_string(index=False))
    print(
        "PASS: F++ vs analytic linear shifts, centroids, assembly, D2 resolution, field-only rotation, Hermiticity, TR covariance and field reversal"
    )


if __name__ == "__main__":
    simulate()
