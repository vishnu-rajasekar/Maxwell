"""Discrete conjugate reparameterization of a structured quad patch
(INCREMENT_04_CONJUGATE_REGRID.md, amendment A1).

A planar quad whose corners lie on a smooth surface is the discrete form of a
conjugate net. So instead of moving vertices freely in 3D (which, from a
non-conjugate layout, folds the mesh), the vertices are kept ON a smooth
reference S(u, v) and only their chart positions (u, v) move, until the
on-surface quads are nearly planar. `planarity.planarize_exact` then closes
the small remaining residual with moves off S.

S is a DERIVED surface: the bicubic spline interpolating the supplied
structured grid. The grid's own indices are the chart, so the supplied
layout is the starting point and "design intent" is the zero-displacement
state of the smoothness term.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.interpolate import RectBivariateSpline
from scipy.optimize import least_squares


class SplineChart:
    """S(u, v): bicubic interpolating spline through grid points X (ni, nj, 3);
    u in [0, ni-1], v in [0, nj-1]."""

    def __init__(self, X):
        X = np.asarray(X, dtype=np.float64)
        self.ni, self.nj = X.shape[:2]
        iu, iv = np.arange(self.ni, dtype=float), np.arange(self.nj, dtype=float)
        self._s = [RectBivariateSpline(iu, iv, X[:, :, c], kx=3, ky=3, s=0) for c in range(3)]

    def __call__(self, u, v):
        return np.stack([s.ev(u, v) for s in self._s], axis=-1)

    def sample_mesh(self, nu=161, nv=57):
        """Fine triangulation of S, for closest-point deviation measures."""
        u, v = np.meshgrid(np.linspace(0, self.ni - 1, nu), np.linspace(0, self.nj - 1, nv), indexing="ij")
        P = self(u.ravel(), v.ravel())
        idx = np.arange(nu * nv).reshape(nu, nv)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
        return P, np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


def grid_faces(ni, nj):
    idx = np.arange(ni * nj).reshape(ni, nj)
    return np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)


@dataclass
class RegridConfig:
    boundary: str = "slide"                 # slide | fixed (in the chart; corners always fixed)
    smooth_schedule: tuple = (1.0, 0.1, 0.01, 0.001)
    w_barrier: float = 10.0
    min_edge_ratio: float = 0.6             # chart edge >= ratio * its starting length (barrier)
    max_nfev: int = 200


@dataclass
class RegridResult:
    UV: np.ndarray                          # (ni, nj, 2)
    V: np.ndarray                           # (ni*nj, 3) on S
    F: np.ndarray
    stages: list = field(default_factory=list)


def _coplanarity(P, F, scale):
    p = P[F]
    a, b, c = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]
    return np.einsum("ij,ij->i", a, np.cross(b, c)) / scale ** 3


def reparameterize(chart: SplineChart, UV0, config: RegridConfig = None) -> RegridResult:
    cfg = config or RegridConfig()
    UV0 = np.asarray(UV0, dtype=np.float64)
    ni, nj = UV0.shape[:2]
    F = grid_faces(ni, nj)
    I, J = np.meshgrid(np.arange(ni), np.arange(nj), indexing="ij")
    corner = ((I == 0) | (I == ni - 1)) & ((J == 0) | (J == nj - 1))
    side_i = ((I == 0) | (I == ni - 1)) & ~corner      # u fixed, v slides
    side_j = ((J == 0) | (J == nj - 1)) & ~corner      # v fixed, u slides
    free_u = ~corner & ~side_i
    free_v = ~corner & ~side_j
    if cfg.boundary == "fixed":
        free_u &= ~side_j
        free_v &= ~side_i
    mu, mv = free_u.ravel(), free_v.ravel()
    nu_, nv_ = int(mu.sum()), int(mv.sum())

    P0 = chart(UV0[..., 0].ravel(), UV0[..., 1].ravel())
    p0 = P0[F]
    scale = np.maximum(np.linalg.norm(p0[:, 2] - p0[:, 0], axis=1), np.linalg.norm(p0[:, 3] - p0[:, 1], axis=1))
    E = np.vstack([np.stack([F[:, k], F[:, (k + 1) % 4]], 1) for k in range(4)])
    E = np.unique(np.sort(E, axis=1), axis=0)
    flat0 = UV0.reshape(-1, 2)
    len0 = np.linalg.norm(flat0[E[:, 0]] - flat0[E[:, 1]], axis=1)
    # uniform graph Laplacian over interior vertices (chart displacement smoothness)
    n = ni * nj
    W = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    Lap = (sp.diags(np.asarray(W.sum(1)).ravel()) - W).tocsr()

    def unpack(x):
        UV = flat0.copy()
        UV[mu, 0] = x[:nu_]
        UV[mv, 1] = x[nu_:]
        return UV

    # sparsity: every residual touches the uv of a few vertices
    cols_u = -np.ones(n, int); cols_u[mu] = np.arange(nu_)
    cols_v = -np.ones(n, int); cols_v[mv] = nu_ + np.arange(nv_)

    def vcols(verts):
        c = [cols_u[verts], cols_v[verts]]
        c = np.concatenate(c)
        return c[c >= 0]

    rows = []
    for f in F:
        rows.append(vcols(f))
    lap_nb = [np.r_[k, Lap.indices[Lap.indptr[k]:Lap.indptr[k + 1]]] for k in range(n)]
    for k in range(n):
        rows.append(vcols(lap_nb[k]))           # u-smooth
    for k in range(n):
        rows.append(vcols(lap_nb[k]))           # v-smooth
    for e in E:
        rows.append(vcols(e))
    nx = nu_ + nv_
    S = sp.lil_matrix((len(rows), nx), dtype=bool)
    for r, c in enumerate(rows):
        S[r, c] = True
    S = S.tocsr()

    def residuals(x, w_s):
        UV = unpack(x)
        P = chart(UV[:, 0], UV[:, 1])
        r_p = _coplanarity(P, F, scale)
        d = UV - flat0
        r_s = np.sqrt(w_s) * (Lap @ d)
        ln = np.linalg.norm(UV[E[:, 0]] - UV[E[:, 1]], axis=1)
        r_b = np.sqrt(cfg.w_barrier) * np.maximum(0.0, cfg.min_edge_ratio - ln / len0)
        return np.concatenate([r_p, r_s[:, 0], r_s[:, 1], r_b])

    x = np.r_[flat0[mu, 0], flat0[mv, 1]]
    lo = np.r_[np.zeros(nu_), np.zeros(nv_)]
    hi = np.r_[np.full(nu_, ni - 1.0), np.full(nv_, nj - 1.0)]
    stages = []
    for w_s in cfg.smooth_schedule:
        sol = least_squares(residuals, x, args=(w_s,), jac_sparsity=S, bounds=(lo, hi),
                            method="trf", x_scale="jac", max_nfev=cfg.max_nfev)
        x = sol.x
        UV = unpack(x)
        P = chart(UV[:, 0], UV[:, 1])
        stages.append(dict(w_smooth=w_s, coplanarity_max=float(np.abs(_coplanarity(P, F, scale)).max()),
                           nfev=int(sol.nfev), status=int(sol.status)))
    UV = unpack(x)
    return RegridResult(UV.reshape(ni, nj, 2), chart(UV[:, 0], UV[:, 1]), F, stages)
