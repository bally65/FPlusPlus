"""NIST-anchored integer J=2 model. Units of energy are wavenumbers E/(h c)."""

import ctypes as ct
import functools as ft
import os
import sys
from pathlib import Path

if sys.flags.optimize:
    raise RuntimeError("Run with Python assertions enabled.")
from itertools import product

import numpy as np
import pandas as pd
from scipy.linalg import eigvalsh
from scipy.stats import wasserstein_distance

os.chdir(Path(__file__).resolve().parent)
D = Path("data")
R = Path("build/results")
R.mkdir(parents=True, exist_ok=True)
MU = 0.46686447719
ATOMS = ("Ce", "Th")
FIELDS = (0.1, 1.0, 3.0, 10.0, 30.0, 60.0, 100.0, 200.0, 400.0, 800.0, 1600.0, 3200.0)
WIDTHS = (25.0, 75.0, 150.0, 300.0, 600.0)
ANGLES = (0.0, 10.0, 20.0, 30.0, 45.0, 60.0, 75.0)
GRID = list(product(WIDTHS, FIELDS, ANGLES))
TRAIN = 21
TEST = (22, 12)


@ft.lru_cache(None)
def kernel(key):
    lib = ct.CDLL(str(Path("build", key + ".dylib").resolve()))
    f = lib.fplus
    f.restype = None
    f.argtypes = [np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")] * {
        "field": 6,
        "phase": 3,
        "gap": 3,
        "zeeman": 5,
    }[key]
    return f


def pad(x, size):
    a = np.ascontiguousarray(x, dtype=np.float64).ravel()
    v = np.zeros(((len(a) + size - 1) // size) * size)
    v[: len(a)] = a
    return v


def ratios(v, step=1):
    v = np.asarray(v, float)
    d = v[step:] - v[:-step]
    assert np.all(d > 0) and len(d) > step
    left = pad(d[:-step], 4096)
    r = pad(d[step:], 4096)
    y = np.zeros_like(left)
    op = kernel("gap")
    for i in range(0, len(left), 4096):
        op(left[i : i + 4096], r[i : i + 4096], y[i : i + 4096])
    out = y[: len(d) - step].copy()
    assert np.allclose(
        out,
        np.minimum(d[:-step], d[step:]) / np.maximum(d[:-step], d[step:]),
        rtol=0.0,
        atol=1e-13,
    )
    return out


def pair(v):
    return ratios(v, 1), ratios(v, 2)


def central(v):
    i = len(v) // 5
    return v[i : len(v) - i]


@ft.lru_cache(None)
def zeta(p):
    v = np.loadtxt(D / ("zeros" + {12: "3", 21: "4", 22: "5"}[p] + ".txt"), skiprows=9)
    assert len(v) == 10000 and min(np.diff(v)) > 0
    return pair(v)


def metrics(r, p):
    a, b = r
    x, y = zeta(p)
    w1 = wasserstein_distance(a, x)
    w2 = wasserstein_distance(b, y)
    return {
        "r1": a.mean(),
        "r2": b.mean(),
        "near": (a < 0.1).mean(),
        "n1": len(a),
        "n2": len(b),
        "w1": w1,
        "w2": w2,
        "score": (w1 + w2) / 2,
    }


def combine(pairs):
    return tuple(np.concatenate(g) for g in zip(*pairs))


def table(sym):
    x = pd.read_csv(D / (sym + "_g.tsv"), sep="\t", dtype=str, keep_default_na=False)
    limit = float(x.loc[x.Term == "Limit", "Level (cm-1)"].iloc[0])
    x["energy"] = pd.to_numeric(x["Level (cm-1)"], errors="coerce")
    x["lande"] = pd.to_numeric(x.Lande, errors="coerce")
    x["parity"] = np.where(x.Term.str.contains("*", regex=False), "odd", "even")
    mask = (
        x.J.str.fullmatch(r"\d+")
        & (x.Prefix == "")
        & (x.Suffix == "")
        & (x.energy >= 0)
        & (x.energy < limit)
    )
    x = x[mask].copy()
    x["J"] = x.J.astype(int)
    assert (x["g"].astype(int) == 2 * x.J + 1).all()
    x.loc[x.J == 0, "lande"] = 0.0
    x["atom"] = sym
    return (
        x[
            [
                "atom",
                "J",
                "parity",
                "energy",
                "lande",
                "Configuration",
                "Term",
                "Reference",
            ]
        ]
        .sort_values("energy")
        .reset_index(drop=True)
    )


@ft.lru_cache(None)
def subset(sym, count=48):
    d = table(sym)
    parity = "even" if sym == "Ce" else "odd"
    q = (
        d[(d.J == 2) & (d.parity == parity)]
        .dropna(subset=["lande"])
        .reset_index(drop=True)
    )
    a = (len(q) - count) // 2
    assert a >= 0
    return q.iloc[a : a + count].copy()


def zeeman(e, g, m, b):
    args = [pad(z, 4096) for z in (e, g, m)]
    out = np.zeros_like(args[0])
    assert len(e) == len(m) == len(g)
    for i in range(0, len(out), 4096):
        kernel("zeeman")(
            *[x[i : i + 4096] for x in args],
            np.array([b], np.float64),
            out[i : i + 4096],
        )
    assert np.allclose(out[: len(e)], e + MU * b * m * g, atol=1.0e-10, rtol=0.0)
    return out[: len(e)]


def spin():
    # m=-2,-1,...,2. hbar=1.
    m = np.arange(-2.0, 3.0)
    p = np.diag(np.sqrt(6 - m[:-1] * (m[:-1] + 1)), -1)
    x = (p + p.T) * 0.5
    y = (p - p.T) / 2j
    z = np.diag(m)
    assert np.allclose(x @ y - y @ x, 1j * z) and np.allclose(
        x @ x + y @ y + z @ z, 6 * np.eye(5)
    )
    q = 3 * z @ z - 6 * np.eye(5)
    r = (x @ x - y @ y).real
    q /= np.sqrt(np.trace(q @ q) / 5)
    r /= np.sqrt(np.trace(r @ r) / 5)
    return x, y, z, q, r


X, Y, Z, Q0, Q2 = spin()
RX = np.fliplr(np.eye(5))
RZ = np.diag([1.0, -1.0, 1.0, -1.0, 1.0])
RY = RX @ RZ


@ft.lru_cache(None)
def base(sym, count):
    levels = subset(sym, count)
    g = levels.lande.values
    e = levels.energy.values
    # Remove a common scalar, which cannot change ratios.
    h0 = np.kron(np.diag(e - e.mean()), np.eye(5))
    g = np.diag(g)
    return h0, np.kron(g, X), np.kron(g, Y.imag), np.kron(g, Z)


def draw(n, seed, sym):
    rng = np.random.default_rng([991373, seed, ATOMS.index(sym), n])

    def matrix():
        q = rng.normal(size=(n, n))
        return 0.5 * (
            q + q.T
        )  # off-diagonal sd=1/sqrt(2), includes the 1/sqrt(2) prefactor

    return np.kron(matrix(), Q0) + np.kron(matrix(), Q2)


def direction(B, theta):
    a = np.deg2rad(theta)
    return np.array([np.cos(a) / np.sqrt(5), np.sin(a), 2 * np.cos(a) / np.sqrt(5)]) * B


class Model:
    def __init__(self, sym, seed, n=48):
        self.sym = sym
        self.n = n
        self.size = 5 * n
        h, x, y, z = base(sym, n)
        v = draw(n, seed, sym)
        self.arrays = (h, v, x, y, z)
        self.h, self.v, self.x, self.y, self.z = [pad(m, 65536) for m in self.arrays]
        self.real = np.empty_like(self.h)
        self.imag = np.empty_like(self.h)
        self.fr = kernel("field")
        self.fi = kernel("phase")

    def matrix(self, w, b, theta):
        bx, by, bz = direction(b, theta)
        c = np.array([w, bx, bz])
        d = np.array([by])
        N = self.size
        for i in range(0, len(self.h), 65536):
            sl = slice(i, i + 65536)
            self.fr(self.h[sl], self.v[sl], self.x[sl], self.z[sl], c, self.real[sl])
            if by:
                self.fi(self.y[sl], d, self.imag[sl])
        a = self.real[: N * N].reshape(N, N)
        return a + 1j * self.imag[: N * N].reshape(N, N) if by else a.copy()

    def energy(self, w, b, theta):
        return eigvalsh(
            self.matrix(w, b, theta), check_finite=False, driver="evr", overwrite_a=True
        )

    def spectrum(self, w, b, theta):
        assert b != 0 and w > 0
        return pair(central(self.energy(w, b, theta)))

    def blocks(self, w):
        h = self.matrix(w, 0, 0)
        groups = []
        for x, z in product((-1, 1), repeat=2):
            proj = (np.eye(5) + x * RX) @ (np.eye(5) + z * RZ) / 4
            val, U = np.linalg.eigh(proj)
            W = np.kron(np.eye(self.n), U[:, val > 0.5])
            a = W.T @ h @ W
            groups.append(eigvalsh(a, check_finite=False))
        assert sorted(map(len, groups)) == [self.n] * 3 + [2 * self.n]
        return groups
