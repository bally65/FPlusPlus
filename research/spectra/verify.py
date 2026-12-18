import numpy as np
import pandas as pd

from model import ATOMS, Model, R, central, direction, ratios, zeta
from validate import fixed


def verify():
    raw = pd.read_csv(R / "scan.csv")
    assert len(raw) == 840 and not raw.duplicated(["atom", "B", "W", "tilt"]).any()
    grp = raw.groupby(["W", "B", "tilt"]).score.mean()
    assert len(grp) == 420
    assert tuple(grp.idxmin()) == fixed("joint")
    assert tuple(grp[grp.index.get_level_values(1) <= 10].idxmin()) == fixed("under10")
    validate = pd.read_csv(R / "validation.csv")
    runs = pd.read_csv(R / "runs.csv")
    assert min(runs.seed) >= 1000
    for (a, n, k), q in runs.groupby(["atom", "size", "case"]):
        assert len(q) == q.seed.nunique() == (96 if n == 48 else 40)
        v = validate[
            (validate.atom == a) & (validate["size"] == n) & (validate.case == k)
        ]
        assert (
            len(v) == 2
            and np.allclose(v.r1, q.r1.mean())
            and np.allclose(v.r2, q.r2.mean())
        )
        assert np.allclose(v.score, (v.w1 + v.w2) / 2)
    # Verify independent sample #1000 against held spectrum dump and scores.
    levels = pd.read_csv(R / "spectrum.csv")
    W, B, tilt = fixed("joint")
    for a in ATOMS:
        h = Model(a, 1000)
        for angle in [0.0, tilt]:
            e = levels[
                (levels.atom == a) & (levels.B == B) & (levels.tilt == angle)
            ].energy.to_numpy()
            assert len(e) == 240
            for k in (1, 2):
                r = ratios(central(e), k)
                assert np.allclose(r, h.spectrum(W, B, angle)[k - 1], atol=1e-8)
    # Check angular identities with a formula independent of the F++ implementation.
    for s in range(25):
        theta = s * 3.0
        x, y, z = direction(1.0, theta)
        assert abs(x * x + y * y + z * z - 1) < 1.0e-14 and abs(2 * x - z) < 1.0e-14
        assert bool(min(map(abs, [x, y, z])) < 1.0e-11) == (s == 0)
    for p in [12, 21, 22]:
        a, b = zeta(p)
        assert len(a) == 9998 and len(b) == 9996
        print(
            "10^" + str(p),
            "r1",
            a.mean(),
            "r2",
            b.mean(),
            "fraction<0.1",
            np.mean(a < 0.1),
        )
    print(
        "PASS 420 parameter triples per atom, held-out scores, seed separation, spectra, first and second ratios, 25 directions"
    )


if __name__ == "__main__":
    verify()
