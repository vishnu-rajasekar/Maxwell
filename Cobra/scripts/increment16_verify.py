#!/usr/bin/env python3
"""Increment 16 (INCREMENT_16_SUPPLIED_GRID_DEMO.md): the independent verifier for the held-out dome patch.

The patch: z = rho^2 / (2 c), c = 10 m, 6 m <= rho <= 16 m, 0 <= theta <= 90 degrees, upper normal (-x/c, -y/c, 1).
Imports only NumPy, SciPy and the surface-independent pieces of scripts/increment15_verify.py (best-fit planes,
corner angles, contacts with the exact fallback, triangle distances). Never facade_copilot. Every limit is passed
in (Limits); Increment 15's built-in limit constants are not used for decisions.

    PY scripts/increment16_verify.py check MESH.obj --input INPUT.obj --cap 0.02h [--units m|mm|cm]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_verify as vf  # noqa: E402

VERSION = "increment16-verify-1"
C_PAR, RHO0, RHO1, TH0, TH1 = 10.0, 6.0, 16.0, 0.0, math.pi / 2       # metres, radians
UNIT_SCALE = {"m": 1.0, "cm": 100.0, "mm": 1000.0}                     # declared units per metre
ALLOW_RATIO = 1e-9               # numerical allowance on every fit bound, in h (double rounding here is ~1e-15 m)
ALLOW_FLOOR_M = 1e-12            # and at least this, in metres, whatever h is
PANEL_SUB0, PANEL_SUB_MAX = 16, 1024     # barycentric samples per triangle edge: first level, deepest refinement
PATCH_GRID0, PATCH_HALVINGS = 128, 6     # patch cells per direction at first; a straddling cell is halved this often
CHUNK = 256


@dataclass(frozen=True)
class Limits:
    """Declared limits. Ratios are in h (the input's median unique edge length). Corner angles must lie in
    [angle_min, 180 - angle_min] degrees, the same symmetric range the solver and Cobra's end checks use."""
    cap_ratio: float | None = None
    fit_ratio: float = 0.15
    edge_min_ratio: float = 0.25
    angle_min: float = 20.0
    eps_flat: float = 1e-10
    guard_ratio: float = 1e-8
    fixed_perimeter: bool = True

    @property
    def angle_max(self):
        return 180.0 - self.angle_min

    def problems(self):
        out = []
        for name in ("fit_ratio", "edge_min_ratio", "eps_flat"):
            x = getattr(self, name)
            if not (isinstance(x, (int, float)) and math.isfinite(x) and x > 0):
                out.append(f"{name} must be a finite positive number, got {x!r}")
        if not (math.isfinite(self.angle_min) and 0 < self.angle_min < 90):
            out.append(f"angle_min must lie strictly between 0 and 90 degrees, got {self.angle_min!r}")
        if not (math.isfinite(self.guard_ratio) and self.guard_ratio >= 0):
            out.append(f"guard_ratio must be finite and not negative, got {self.guard_ratio!r}")
        if self.cap_ratio is not None and not (math.isfinite(self.cap_ratio) and self.cap_ratio > 0):
            out.append(f"cap_ratio must be a finite positive number, got {self.cap_ratio!r}")
        return out


class RecordError(ValueError):
    """The grid record is malformed; no geometry was computed."""


# --- the record -----------------------------------------------------------------------------------

_V = re.compile(r"^v(\s+\S+){3}\s*$")
_F = re.compile(r"^f(\s+[0-9]+){4}\s*$")


def read_obj_strict(path):
    """Only 'v x y z' (three finite numbers), 'f a b c d' (four positive integers, no slashes), comments and blank
    lines. Anything else is refused with its line number."""
    V, F = [], []
    with open(path) as fh:
        for n, line in enumerate(fh, 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if _V.match(s):
                try:
                    xyz = [float(t) for t in s.split()[1:]]
                except ValueError:
                    raise RecordError(f"{path}:{n}: a vertex coordinate is not a number") from None
                if not all(math.isfinite(t) for t in xyz):
                    raise RecordError(f"{path}:{n}: a vertex coordinate is not finite")
                V.append(xyz)
            elif _F.match(s):
                idx = [int(t) for t in s.split()[1:]]
                if min(idx) < 1:
                    raise RecordError(f"{path}:{n}: face indices start at 1")
                F.append([i - 1 for i in idx])
            else:
                raise RecordError(f"{path}:{n}: not a plain vertex or four-corner face line: {s[:40]!r}")
    V, F = np.array(V, dtype=np.float64).reshape(-1, 3), np.array(F, dtype=np.int64).reshape(-1, 4)
    problems = record_problems(V, F)
    if problems:
        raise RecordError(f"{path}: " + "; ".join(problems))
    return V, F


def record_problems(V, F):
    """What is wrong with the arrays before any geometry: shape, finiteness, index range, unused vertices."""
    V, F = np.asarray(V), np.asarray(F)
    out = []
    if V.ndim != 2 or V.shape[1] != 3 or len(V) == 0:
        out.append(f"coordinates must be N x 3, got {V.shape}")
    elif not np.isfinite(V).all():
        out.append("coordinates are not all finite")
    if F.ndim != 2 or F.shape[1] != 4 or len(F) == 0:
        out.append(f"faces must be a non-empty M x 4 array, got {F.shape}")
        return out
    if not np.issubdtype(F.dtype, np.integer):
        out.append("face indices are not integers")
        return out
    if F.min() < 0 or (V.ndim == 2 and F.max() >= len(V)):
        out.append("a face index is out of range")
        return out
    if V.ndim == 2 and len(np.unique(F)) != len(V):
        out.append(f"{len(V) - len(np.unique(F))} vertices are not used by any face")
    return out


def same_bits(a, b):
    """Stored bits identical (so -0.0 and +0.0 differ, and NaN payloads count)."""
    a, b = np.ascontiguousarray(a, np.float64), np.ascontiguousarray(b, np.float64)
    return a.shape == b.shape and np.array_equal(a.view(np.uint64), b.view(np.uint64))


# --- the patch --------------------------------------------------------------------------------------

def patch_point(theta, rho):
    theta, rho = np.broadcast_arrays(np.asarray(theta, float), np.asarray(rho, float))
    return np.stack((rho * np.cos(theta), rho * np.sin(theta), rho * rho / (2 * C_PAR)), axis=-1)


def patch_normal(theta, rho):
    """Unit normal on the upper (concave, +z) side."""
    P = patch_point(theta, rho)
    n = np.stack((-P[..., 0] / C_PAR, -P[..., 1] / C_PAR, np.ones_like(P[..., 0])), axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def meridian_arc(r0, r1):
    """Arc length of the profile z = rho^2 / 2c between radii r0 <= r1."""
    s = lambda r: 0.5 * r * np.sqrt(1 + (r / C_PAR) ** 2) + 0.5 * C_PAR * np.arcsinh(r / C_PAR)
    return s(np.asarray(r1, float)) - s(np.asarray(r0, float))


def _roots_on(z, a, lo=RHO0, hi=RHO1, steps=64):            # 10 m / 2^64 is far below one ulp
    """Every sign change in [lo, hi] of h(rho) = rho^3 / (2 c^2) + rho (1 - z / c) - a, row by row, by bisection.
    h' = 3 rho^2 / (2 c^2) + (1 - z / c) has at most one positive zero, so [lo, hi] splits into at most two
    pieces on which h is monotone, each with at most one root. Returns (2 roots, valid mask)."""
    A, B = 1.0 / (2 * C_PAR * C_PAR), 1.0 - z / C_PAR
    h = lambda r: (A * r * r + B) * r - a
    with np.errstate(invalid="ignore"):
        rc = np.where(B < 0, np.sqrt(np.maximum(-B / (3 * A), 0.0)), lo)
    rc = np.clip(rc, lo, hi)
    out, ok = [], []
    for L, H in ((np.full_like(a, lo), rc), (rc, np.full_like(a, hi))):
        hL, hH = h(L), h(H)
        has = (hL <= 0) & (hH >= 0) | (hL >= 0) & (hH <= 0)
        has &= H > L
        up = hL <= hH
        l, u = L.copy(), H.copy()
        for _ in range(steps):
            m = 0.5 * (l + u)
            hm = h(m)
            go_right = np.where(up, hm < 0, hm > 0)
            l, u = np.where(go_right, m, l), np.where(go_right, u, m)
        out.append(0.5 * (l + u))
        ok.append(has)
    return np.stack(out), np.stack(ok)


def patch_closest(P):
    """(distance, theta, rho) of the nearest point of the bounded patch. For every rho the best angle maximises
    cos(theta - phi) over [0, 90 deg]; along that meridian the squared distance is smallest where
    h(rho) = rho^3 / (2 c^2) + rho (1 - z / c) - a changes sign from - to + (a = rho_P cos(theta - phi)), or at an
    end. Every candidate is evaluated as an actual patch point in Cartesian coordinates, and the distance is the
    norm of the coordinate difference, so no nearly equal squares are subtracted. Ties are allowed."""
    P = np.atleast_2d(np.asarray(P, float))
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    rp = np.hypot(x, y)
    phi = np.arctan2(y, x)
    inside = (phi >= TH0) & (phi <= TH1)
    c0, c1 = np.cos(TH0 - phi), np.cos(TH1 - phi)
    th = np.where(inside, phi, np.where(c0 >= c1, TH0, TH1))
    a = rp * np.cos(th - phi)
    roots, ok = _roots_on(z, a)
    cands = np.vstack([roots, np.full_like(a, RHO0)[None], np.full_like(a, RHO1)[None]])
    valid = np.vstack([ok, np.ones((2,) + a.shape, bool)])
    Q = patch_point(th[None, :], cands)                                  # (4, n, 3)
    d = np.linalg.norm(Q - P[None], axis=-1)
    d = np.where(valid, d, np.inf)
    best = np.argmin(d, axis=0)
    idx = np.arange(len(a))
    return d[best, idx], th, cands[best, idx]


def extended_outside(P, margin=1e-9):
    """Diagnostic only: does the nearest point of the extended paraboloid fall outside the patch (by more than
    `margin`, in metres or radians)?"""
    P = np.atleast_2d(np.asarray(P, float))
    rp, z = np.hypot(P[:, 0], P[:, 1]), P[:, 2]
    phi = np.arctan2(P[:, 1], P[:, 0])
    roots, ok = _roots_on(z, rp, 0.0, 4 * RHO1 + rp.max())
    Q = np.stack([roots, (roots * roots) / (2 * C_PAR)], -1)
    d = np.where(ok, np.hypot(Q[..., 0] - rp, Q[..., 1] - z), np.inf)
    r = roots[np.argmin(d, axis=0), np.arange(len(rp))]
    return (r < RHO0 - margin) | (r > RHO1 + margin) | (phi < TH0 - margin) | (phi > TH1 + margin)


# --- fit with a guaranteed bound -----------------------------------------------------------------

EPS64 = float(np.finfo(float).eps)
PATCH_ERR_M = 1e-12          # error of patch_closest for points within c/2 = 5 m of the patch (Part 1, item 2)
FIT_LIMIT_MAX_M = 1.0        # the dome check is offered for fit limits up to 1 m, well inside that 5 m range
POINT_BUDGET = 1 << 19       # query points per batch
PAIR_BUDGET = 1 << 21        # point-triangle pairs per batch
EXACT_BUDGET = 20000         # exact rational recomputations per fit check; beyond it the check is unresolved
WIDE_FACTOR = 64.0           # a triangle interval wider than this many rounding units is recomputed exactly
COVER_ROUND = 1 + 1e-12      # rounding factor on every sampling cover bound (R / n, the cell bound)


class Budget:
    """The fit check's limits on work: a deadline and a count of exact recomputations."""

    def __init__(self, deadline=None, exact=EXACT_BUDGET):
        self.deadline, self.exact = deadline, exact

    def tick(self):
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise VerifyTimeout("the fit check reached its time limit")

    def spend_exact(self, n):
        self.exact -= n
        if self.exact < 0:
            raise VerifyTimeout("the fit check used up its budget of exact recomputations")


class VerifyTimeout(RuntimeError):
    """The fit check reached its time limit; the verdict is unresolved."""


def _circumradius(T):
    a = np.linalg.norm(T[:, 1] - T[:, 2], axis=1)
    b = np.linalg.norm(T[:, 0] - T[:, 2], axis=1)
    c = np.linalg.norm(T[:, 0] - T[:, 1], axis=1)
    area = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        R = a * b * c / (4 * area)
    longest = np.maximum.reduce([a, b, c])
    return np.where(np.isfinite(R) & (area > 0), np.minimum(R, longest), longest)


def triangle_interval(p, a, b, c, budget=None):
    """(lower, upper, exact_used) for the distance from each point p to its triangle abc, row by row.
    upper: the distance to Ericson's nearest point q (a point of the triangle up to rounding), plus rounding.
    lower: for any unit vector m, every point x of the triangle has m.(p - x) >= min over the corners of
    m.(p - v), and that minimum is at most the distance; with m the unit vector from q to p the bound equals the
    distance when q is right. A wide interval (an ill-conditioned query, such as a very thin triangle) is
    recomputed in exact rational arithmetic."""
    q = vf.closest_point_on_triangle(p, a, b, c)
    r = p - q
    up = np.linalg.norm(r, axis=1)
    scale = np.max(np.stack([np.linalg.norm(p - v, axis=1) for v in (a, b, c)]), axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = r / up[:, None]
        low = np.min(np.stack([np.einsum("ij,ij->i", m, p - v) for v in (a, b, c)]), axis=0)
    rnd = 8 * EPS64 * (scale + np.linalg.norm(q, axis=1) + np.linalg.norm(p, axis=1))
    lo = np.where(up > 0, np.maximum(low - rnd, 0.0), 0.0)
    hi = up + rnd
    wide = np.flatnonzero(~(hi - lo <= WIDE_FACTOR * rnd))
    if budget is not None:
        budget.spend_exact(len(wide))
    for i in wide:
        d = math.sqrt(float(vf.exact_point_triangle_sq(vf._Q(p[i]), vf._Q(a[i]), vf._Q(b[i]), vf._Q(c[i]))))
        lo[i], hi[i] = d * (1 - 4 * EPS64), d * (1 + 4 * EPS64)
    return lo, hi, len(wide)


def panel_distance(Pts, T, tree, rad, budget=None):
    """(lower, upper) for the distance from each point to the nearest triangle. The nearest triangle's centroid
    lies within (distance to the nearest centroid) + (the largest centroid-to-corner distance); the search radius
    adds 1e-9 of that plus 1e-12 m for rounding, so the candidate set always contains it."""
    d0, _ = tree.query(Pts)
    R = (d0 + rad) * (1 + 1e-9) + 1e-12
    counts = np.asarray(tree.query_ball_point(Pts, R, return_length=True))   # pairs are counted before collected
    L = np.full(len(Pts), np.inf)
    U = np.full(len(Pts), np.inf)
    n_exact, start = 0, 0
    while start < len(Pts):                                      # at most PAIR_BUDGET pairs at a time (or one point)
        if budget is not None:
            budget.tick()
        cum = np.cumsum(counts[start:])
        end = start + max(1, int(np.searchsorted(cum, PAIR_BUDGET, side="right")))
        lists = tree.query_ball_point(Pts[start:end], R[start:end])
        rows_all = start + np.repeat(np.arange(end - start), [len(x) for x in lists])
        cols_all = np.concatenate([np.asarray(x, np.int64) for x in lists])
        for p0 in range(0, len(rows_all), PAIR_BUDGET):          # one point's long list is split as well
            if budget is not None:
                budget.tick()
            rows, cols = rows_all[p0:p0 + PAIR_BUDGET], cols_all[p0:p0 + PAIR_BUDGET]
            lo, hi, k = triangle_interval(Pts[rows], T[cols, 0], T[cols, 1], T[cols, 2], budget)
            np.minimum.at(L, rows, lo)
            np.minimum.at(U, rows, hi)
            n_exact += k
        start = end
    return L, U, n_exact


def _panel_distance_batched(P, T, tree, rad, budget):
    L, U, n = np.empty(len(P)), np.empty(len(P)), 0
    for s in range(0, len(P), POINT_BUDGET // 8):
        budget.tick()
        l, u, k = panel_distance(P[s:s + POINT_BUDGET // 8], T, tree, rad, budget)
        L[s:s + len(l)], U[s:s + len(u)], n = l, u, n + k
    return L, U, n


def barycentric_chunks(n, size):
    """The barycentric grid with n per edge (the same values, in the same order, as increment15_verify.barycentric),
    generated in pieces of at most `size` points."""
    size = max(1, int(size))
    rows, count = [], 0
    for i in range(n + 1):
        j_all = np.arange(n - i + 1)
        for j0 in range(0, len(j_all), size):                    # a row longer than `size` is split as well
            j = j_all[j0:j0 + size]
            if rows and count + len(j) > size:
                yield np.concatenate(rows)
                rows, count = [], 0
            rows.append(np.stack([np.full(len(j), i / n), j / n, (n - i - j) / n], axis=1))
            count += len(j)
    if rows:
        yield np.concatenate(rows)


def panels_to_patch(V, F, limit, allow, n0=PANEL_SUB0, n_max=PANEL_SUB_MAX, deadline=None, budget=None):
    """The largest distance from the panels (both triangles of each face, split 0-2) to the patch lies in
    [lower, upper]. Every point of a triangle is within (its circumradius) / n of a sample of the barycentric
    grid with n per edge, and distance to a fixed set changes by at most the distance moved; a triangle is
    resampled (n doubled) only while its own interval straddles the limit. Batches hold at most POINT_BUDGET
    query points."""
    budget = budget if budget is not None else Budget(deadline)
    T = V[vf.triangles(F)]
    R = _circumradius(T) * COVER_ROUND
    lower = np.zeros(len(T))
    upper = np.full(len(T), np.inf)
    where = np.zeros((len(T), 3))
    todo = np.arange(len(T))
    n = n0
    while len(todo):
        budget.tick()                                            # before a refinement level is started
        nb = (n + 1) * (n + 2) // 2
        per = max(1, POINT_BUDGET // nb)
        for s in range(0, len(todo), per):
            ids = todo[s:s + per]
            dm = np.full(len(ids), -np.inf)
            wbest = np.zeros((len(ids), 3))
            for Wc in barycentric_chunks(n, max(1, POINT_BUDGET // len(ids))):   # weights generated in pieces
                budget.tick()
                P = np.einsum("sk,tkj->tsj", Wc, T[ids]).reshape(-1, 3)
                d = patch_closest(P)[0].reshape(len(ids), -1)
                j = np.argmax(d, axis=1)
                val = d[np.arange(len(ids)), j]
                up = val > dm
                dm[up], wbest[up] = val[up], Wc[j[up]]
            better = dm - PATCH_ERR_M > lower[ids]
            where[ids[better]] = wbest[better]
            lower[ids] = np.maximum(lower[ids], dm - PATCH_ERR_M)
            upper[ids] = dm + R[ids] / n
        straddle = (lower[todo] - allow <= limit) & (upper[todo] + allow > limit)
        todo = todo[straddle | ~np.isfinite(upper[todo])]
        if n * 2 > n_max:
            break
        n *= 2
    t = int(np.argmax(lower))
    return dict(lower_m=float(lower.max()) - allow, upper_m=float(upper.max()) + allow, largest_sample_m=float(lower.max()),
                worst_face=t // 2, worst_triangle=t, worst_barycentric=where[t].tolist(),
                undecided_triangles=int(len(todo)), finite=bool(np.isfinite(lower).all() and np.isfinite(upper).all()))


def cell_bound(r0, dt, dr):
    """Every point of the (theta, rho) cell [t0, t0 + dt] x [r0, r0 + dr] is within this distance of one of its
    corners: from the point go along its ring to the nearer corner angle (at most (r0 + dr) dt / 2), then along
    the meridian to the nearer corner radius (at most half the cell's meridian arc)."""
    return 0.5 * ((r0 + dr) * dt + meridian_arc(r0, r0 + dr))


def patch_to_panels(V, F, limit, allow, n0=PATCH_GRID0, halvings=PATCH_HALVINGS, deadline=None, budget=None):
    """The largest distance from the patch to the panels lies in [lower, upper]. The patch is sampled on an
    n0 x n0 grid of (theta, rho) cells including its edges and corners; each sample's distance is an interval
    [lo, up]; a cell's maximum lies in [max corner lo, max corner up + cell bound]; a straddling cell is halved,
    at most `halvings` times."""
    budget = budget if budget is not None else Budget(deadline)
    T = V[vf.triangles(F)]
    c, rad = vf._centroid_radius(T)
    tree = cKDTree(c)
    th = np.linspace(TH0, TH1, n0 + 1)
    rh = np.linspace(RHO0, RHO1, n0 + 1)
    TT, RR = np.meshgrid(th, rh, indexing="ij")
    lo, up, n_exact = _panel_distance_batched(patch_point(TT, RR).reshape(-1, 3), T, tree, rad, budget)
    lo, up = lo.reshape(n0 + 1, n0 + 1), up.reshape(n0 + 1, n0 + 1)
    k = int(np.argmax(lo))
    lower, where = float(lo.ravel()[k]), (float(TT.ravel()[k]), float(RR.ravel()[k]))
    finite = bool(np.isfinite(up).all())
    t0, r0 = TT[:-1, :-1].ravel(), RR[:-1, :-1].ravel()
    dt = np.full(t0.shape, th[1] - th[0])
    dr = np.full(t0.shape, rh[1] - rh[0])
    corners = lambda A: np.max(np.stack([A[:-1, :-1], A[1:, :-1], A[:-1, 1:], A[1:, 1:]]), axis=0).ravel()
    m_lo, m_up = corners(lo), corners(up)
    state = dict(lower=lower, where=where, finite=finite, upper=lower, undecided=0, n_exact=n_exact)
    step = max(1, POINT_BUDGET // 9)                             # cells per chunk (nine samples each)
    offs = [(a, b) for a in range(3) for b in range(3)]

    def visit(t0, r0, dt, dr, m_lo, m_up, level):
        """Decide these cells; refine the straddling ones depth first, at most `step` of them at a time, so no more
        than (halvings + 1) chunks of cells are held at once."""
        budget.tick()
        bound = m_up + cell_bound(r0, dt, dr) * COVER_ROUND
        straddle = (m_lo - allow <= limit) & (bound + allow > limit)
        if (~straddle).any():
            state["upper"] = max(state["upper"], float(bound[~straddle].max()))
        if not straddle.any():
            return
        if level == halvings:
            state["undecided"] += int(straddle.sum())
            state["upper"] = max(state["upper"], float(bound[straddle].max()))
            return
        idx = np.flatnonzero(straddle)
        for c0 in range(0, len(idx), step):
            budget.tick()                                        # before a chunk of the next level is allocated
            k = idx[c0:c0 + step]
            t0c, r0c, dtc, drc = t0[k], r0[k], dt[k] / 2, dr[k] / 2
            Pt = np.stack([t0c + a * dtc for a, b in offs], axis=1)
            Pr = np.stack([r0c + b * drc for a, b in offs], axis=1)
            l9, u9, ne = _panel_distance_batched(patch_point(Pt, Pr).reshape(-1, 3), T, tree, rad, budget)
            state["n_exact"] += ne
            l9, u9 = l9.reshape(len(k), 3, 3), u9.reshape(len(k), 3, 3)
            state["finite"] = state["finite"] and bool(np.isfinite(u9).all())
            j = int(np.argmax(l9))
            if l9.ravel()[j] > state["lower"]:
                state["lower"], state["where"] = float(l9.ravel()[j]), (float(Pt.ravel()[j]), float(Pr.ravel()[j]))
            q = lambda A, i, jj: np.max(np.stack([A[:, i, jj], A[:, i + 1, jj], A[:, i, jj + 1], A[:, i + 1, jj + 1]]), axis=0)
            kids = [(i, jj) for i in range(2) for jj in range(2)]
            visit(np.concatenate([t0c + i * dtc for i, jj in kids]), np.concatenate([r0c + jj * drc for i, jj in kids]),
                  np.tile(dtc, 4), np.tile(drc, 4), np.concatenate([q(l9, i, jj) for i, jj in kids]),
                  np.concatenate([q(u9, i, jj) for i, jj in kids]), level + 1)

    visit(t0, r0, dt, dr, m_lo, m_up, 0)
    lower, where, finite, upper, undecided, n_exact = (state[k] for k in ("lower", "where", "finite", "upper",
                                                                          "undecided", "n_exact"))
    return dict(lower_m=lower - allow, upper_m=max(upper, lower) + allow, largest_sample_m=lower,
                worst_theta=where[0], worst_rho_m=where[1], undecided_cells=undecided, exact_triangle_queries=n_exact,
                finite=finite)


def fit(V_m, F, h_m, fit_ratio, panel=(PANEL_SUB0, PANEL_SUB_MAX), patch=(PATCH_GRID0, PATCH_HALVINGS),
        shift_m=0.0, deadline=None):
    """Two-way fit in metres against the analytic patch. `shift_m` bounds how far the loaded reference can be from
    the analytic patch (from the control-net match); it is added to the allowance in both directions. Pass:
    upper <= limit; fail: lower > limit; otherwise, or if any value is not finite, or the limit is above 1 m, or
    the time limit is reached: unresolved."""
    lim = fit_ratio * h_m
    numerical = ALLOW_RATIO * h_m + ALLOW_FLOOR_M
    allow = numerical + shift_m
    base = dict(limit_m=lim, allowance_m=allow, numerical_allowance_m=numerical, reference_shift_m=shift_m,
                lower_m=None, upper_m=None, largest_sample_m=None)
    if lim > FIT_LIMIT_MAX_M:
        return dict(base, verdict="unresolved", passed=False,
                    reason=f"fit limit {lim:.3g} m is above the {FIT_LIMIT_MAX_M} m the dome check supports")
    budget = Budget(deadline)
    try:
        a = panels_to_patch(V_m, F, lim, allow, *panel, budget=budget)
        b = patch_to_panels(V_m, F, lim, allow, *patch, budget=budget)
    except VerifyTimeout as e:            # no bound is available: lower, upper and largest sample stay None
        return dict(base, verdict="unresolved", passed=False, reason=str(e), interrupted=True)
    lower, upper = max(a["lower_m"], b["lower_m"]), max(a["upper_m"], b["upper_m"])
    finite = a["finite"] and b["finite"] and math.isfinite(lower) and math.isfinite(upper)
    verdict = "unresolved" if not finite else ("pass" if upper <= lim else ("fail" if lower > lim else "unresolved"))
    return dict(base, panels_to_patch=a, patch_to_panels=b, lower_m=lower, upper_m=upper,
                largest_sample_m=max(a["largest_sample_m"], b["largest_sample_m"]),
                lower_over_h=lower / h_m, upper_over_h=upper / h_m, verdict=verdict, passed=verdict == "pass")


# --- topology, winding, shape, certificate, perimeter --------------------------------------------------

def topology_open(F, F_input=None):
    """An open disc: quads, no repeated vertex in a face, no duplicate faces, interior edges shared by two faces in
    opposite directions, one piece, one boundary loop, one ring or fan of faces round every vertex, Euler 1."""
    F = np.asarray(F, np.int64)
    directed = np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)])
    M = int(F.max()) + 1
    _, dcount = np.unique(directed[:, 0] * M + directed[:, 1], return_counts=True)
    und = np.sort(directed, axis=1)
    uk, first, ucount = np.unique(und[:, 0] * M + und[:, 1], return_index=True, return_counts=True)
    E = und[first]
    boundary = E[ucount == 1]
    rec = dict(faces=len(F), edges=len(E), boundary_edges=len(boundary), nonmanifold_edges=int((ucount > 2).sum()),
               same_direction_edges=int((dcount > 1).sum()),
               repeated_vertex_faces=int(sum(len(set(f)) != 4 for f in F.tolist())),
               duplicate_faces=len(F) - len({tuple(sorted(f)) for f in F.tolist()}),
               pinched_vertices=vf.pinched_vertices(F), pieces=vf.topology(F)["pieces"],
               euler=int(len(np.unique(F)) - len(E) + len(F)))
    adj = {}
    for a, b in boundary.tolist():
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen, loops = set(), 0
    for start in adj:
        if start in seen:
            continue
        loops += 1
        stack = [start]
        while stack:
            v = stack.pop()
            if v not in seen:
                seen.add(v)
                stack += adj[v]
    rec["boundary_loops"] = loops
    rec["boundary_degree_ok"] = bool(adj) and all(len(n) == 2 for n in adj.values())
    ok = (rec["nonmanifold_edges"] == 0 and rec["same_direction_edges"] == 0 and rec["repeated_vertex_faces"] == 0
          and rec["duplicate_faces"] == 0 and not rec["pinched_vertices"] and rec["euler"] == 1 and loops == 1
          and rec["boundary_degree_ok"] and rec["pieces"] == 1)
    if F_input is not None:
        rec["faces_identical_to_input"] = bool(np.array_equal(F, np.asarray(F_input, np.int64)))
        ok = ok and rec["faces_identical_to_input"]
    rec["passed"] = bool(ok)
    return rec


def _triangle_side(V_m, F):
    T = V_m[vf.triangles(F)]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    _, th, rho = patch_closest(T.mean(axis=1))
    return np.einsum("ij,ij->i", n, patch_normal(th, rho))


def input_side(V_m, F):
    """+1 if every exported triangle of the input faces the upper normal, -1 if every one faces the lower side,
    0 if they disagree (such an input is refused)."""
    s = _triangle_side(V_m, F)
    return 1 if (s > 0).all() else (-1 if (s < 0).all() else 0)


def winding(V_m, F, side=1):
    """Both exported triangles of every face are on the input's side (+1 upper, -1 lower) of the patch normal at
    their centroid's nearest point."""
    bad = np.flatnonzero(side * _triangle_side(V_m, F) <= 0)
    return dict(side=side, flipped_triangles=bad.tolist(), flipped_faces=sorted(set((bad // 2).tolist())),
                passed=bool(side in (1, -1) and not len(bad)))


def best_fit_local(V, F):
    """(centroid, unit normal, singular values, centred corners) per quad, measured from the quad's own first corner:
    differences of nearby coordinates are exact, so a panel far from the origin is not made to look warped by the
    rounding of a world-space centroid (review 6: an exactly flat quad near z = 2^30 m was certified as
    obstructing)."""
    p = np.asarray(V, float)[np.asarray(F, np.intp)]
    rel = p - p[:, :1, :]
    m = rel.mean(axis=1, keepdims=True)
    q = rel - m
    _, sv, vt = np.linalg.svd(q)
    return (p[:, 0] + m[:, 0]), vt[:, 2, :], sv, q


def panels(V, F, h, lim: Limits, outputs=True):
    """Convex, non-degenerate panels (always) and, for outputs, the declared angle and edge limits."""
    p = V[F]
    _, n, _, _ = best_fit_local(V, F)
    nw = vf.newell(V - V[F[:, 0]].mean(axis=0), F)          # Newell's sum on coordinates near the origin
    n = np.where((np.einsum("ij,ij->i", n, nw) < 0)[:, None], -n, n)
    turns = np.stack([np.einsum("ij,ij->i", np.cross(p[:, k] - p[:, (k - 1) % 4], p[:, (k + 1) % 4] - p[:, k]), n)
                      for k in range(4)], axis=1)
    area = np.abs(np.einsum("ij,ij->i", nw, n))
    convex = (turns > 0).all(axis=1) & (area > vf.AREA_MIN_RATIO * h * h)
    ang = vf.corner_angles(V, F)
    angle_ok = (ang >= lim.angle_min).all(axis=1) & (ang <= lim.angle_max).all(axis=1)
    E = vf.unique_edges(F)
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    short = np.flatnonzero(L < lim.edge_min_ratio * h)
    rec = dict(nonconvex_or_degenerate_faces=np.flatnonzero(~convex).tolist(), angle_faces=np.flatnonzero(~angle_ok).tolist(),
               angle_min=float(ang.min()), angle_max=float(ang.max()), short_edges=E[short].tolist(),
               edge_min_over_h=float(L.min() / h), edge_max_over_h=float(L.max() / h),
               angle_limits=[lim.angle_min, lim.angle_max], edge_min_ratio=lim.edge_min_ratio)
    rec["convex_passed"] = bool(convex.all())
    rec["limits_passed"] = bool(angle_ok.all() and not len(short))
    rec["passed"] = rec["convex_passed"] and (rec["limits_passed"] or not outputs)
    return rec


def flatness(V, F, eps):
    c, n, _, q = best_fit_local(V, F)
    d = np.abs(np.einsum("fkj,fj->fk", q, n)).max(axis=1) / vf.diagonals(V, F)
    w = int(np.argmax(d))
    return dict(normalized_max=float(d[w]), worst_face=w, over=np.flatnonzero(d > eps).tolist(), eps=eps,
                passed=bool(d[w] <= eps))


def certificate(V0, F, cap, h, eps, guard_ratio):
    """Faces with r0 > cap + eps (D0 + 2 cap) + guard: no repair moving every corner at most `cap` and leaving the
    face flat to eps exists. For each such face the necessary cap floor (r0 - eps D0) / (1 + 2 eps) and its gap
    to the declared cap are reported."""
    _, _, s, _ = best_fit_local(V0, F)
    r0 = s[:, 2] / 2.0
    D0 = vf.diagonals(V0, F)
    guard = guard_ratio * h
    margin = r0 - (cap + eps * (D0 + 2 * cap) + guard)
    # rounding in r0 (an SVD of corner differences) and in the right-hand side: a few hundred units in the last
    # place of the panel's size; a face inside that band is not certified
    err = 256 * EPS64 * (D0 + cap)
    faces = np.flatnonzero(margin > err)
    floor = (r0 - eps * D0) / (1 + 2 * eps)
    w = int(np.argmax(margin))
    return dict(cap=cap, cap_over_h=cap / h, guard=guard, rounding_band_max=float(err.max()),
                uncertain_faces=np.flatnonzero((margin > -err) & (margin <= err)).tolist(),
                obstructed=bool(len(faces)), faces=faces.tolist(),
                floors=[float(floor[f]) for f in faces], gaps=[float(floor[f] - cap) for f in faces],
                worst_face=w, worst_margin_over_h=float(margin[w] / h), lower_bound_over_h=float(r0.max() / h))


def boundary_vertices(F):
    F = np.asarray(F, np.int64)
    und = np.sort(np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1)
    uk, cnt = np.unique(und, axis=0, return_counts=True)
    return np.unique(uk[cnt == 1])


def perimeter(V, V_input, F_input):
    b = boundary_vertices(F_input)
    Vb = np.ascontiguousarray(V[b], np.float64).view(np.uint64)
    Ib = np.ascontiguousarray(V_input[b], np.float64).view(np.uint64)
    moved = b[np.any(Vb != Ib, axis=1)]
    return dict(boundary_vertices=len(b), moved=moved.tolist(), passed=not len(moved))


def movement(V, V0, cap):
    d = np.linalg.norm(V - V0, axis=1)
    i = int(np.argmax(d))
    return dict(max=float(d[i]), vertex=i, cap=cap, over_cap=np.flatnonzero(d > cap).tolist(), passed=bool(d[i] <= cap))


# --- which surface is this? ---------------------------------------------------------------------------

SQ = math.sqrt(0.5)


def approved_nets():
    """The NURBS representation the independent check accepts, in metres: u is the angle about z, v the profile.
    Knots are in Rhino's form (count + degree - 1 values). Only the dome is approved (the user narrowed the
    milestone on 2026-11-27: no torus fallback, no seams, no repeated inner knots)."""
    prof = [(6.0, 1.8), (11.0, 4.8), (16.0, 12.8)]                     # the dome's quadratic Bezier profile
    ang = [((1.0, 0.0), 1.0), ((1.0, 1.0), SQ), ((0.0, 1.0), 1.0)]      # a quarter circle
    dome = dict(degrees=(2, 2), knots=([0, 0, 1, 1], [0, 0, 1, 1]),
                C=np.array([[(r * X, r * Y, z) for r, z in prof] for (X, Y), _ in ang]),
                W=np.array([[w] * 3 for _, w in ang]))
    return dict(dome=dome)


def read_nurbs(path):
    """The one surface of a .3dm file, as data: refuses a file with anything but exactly one object, which must be a
    NURBS surface or a one-face brep whose face is untrimmed."""
    import rhino3dm as r3
    m = r3.File3dm.Read(str(path))
    if m is None:
        raise RecordError(f"{path}: not a readable .3dm file")
    if len(m.Objects) != 1:
        raise RecordError(f"{path}: expected exactly one object, found {len(m.Objects)}")
    g = m.Objects[0].Geometry
    if isinstance(g, r3.Brep):
        if len(g.Faces) != 1:
            raise RecordError(f"{path}: the brep has {len(g.Faces)} faces; only a single untrimmed face is supported")
        if not g.IsSurface:                       # true only for one face that is its untrimmed underlying surface
            raise RecordError(f"{path}: the brep face is trimmed; trimmed surfaces are not supported")
        g = g.Faces[0].UnderlyingSurface()
    if not isinstance(g, r3.Surface):
        raise RecordError(f"{path}: the object is not a surface")
    ns = g.ToNurbsSurface()
    nu, nv = ns.Points.CountU, ns.Points.CountV
    H = np.array([[[ns.Points[i, j].X, ns.Points[i, j].Y, ns.Points[i, j].Z, ns.Points[i, j].W] for j in range(nv)]
                  for i in range(nu)])
    units = {r3.UnitSystem.Meters: "m", r3.UnitSystem.Millimeters: "mm", r3.UnitSystem.Centimeters: "cm"}.get(
        m.Settings.ModelUnitSystem)
    return dict(degrees=(ns.OrderU - 1, ns.OrderV - 1), counts=(nu, nv), rational=bool(ns.IsRational),
                knots=([ns.KnotsU[i] for i in range(len(ns.KnotsU))], [ns.KnotsV[i] for i in range(len(ns.KnotsV))]),
                H=H, units=units, nurbs=ns)


def _unit_knots(k):
    k = np.asarray(k, float)
    return (k - k[0]) / (k[-1] - k[0]) if k[-1] > k[0] else None


def knot_pattern(k):
    """The multiplicity of each distinct knot value, in order: compared exactly, before any tolerance is applied
    to the values themselves (splitting a repeated knot by 2e-12 changes the spline's pieces)."""
    _, counts = np.unique(np.asarray(k, float), return_counts=True)
    return tuple(int(c) for c in counts)


REPRESENTATION_ERR_M = 1e-15      # the approved nets' own rounding (e.g. 1.8 m is not exact in binary)
SHIFT_MAX_M = 1e-9                 # largest accepted control-point difference from the approved net


def match_reference(path, units, tol_ratio=1e-12, data=None):
    """('dome' | None, record). The loaded surface must have the approved representation's degrees, control-net size
    and units; the same knot multiplicity pattern exactly, and knot values equal after the affine map onto [0, 1]
    (to 1e-12); weights equal to a relative 1e-12; and Cartesian control points within 1e-9 m (times the unit scale)
    of the approved ones. With the pattern equal the pieces correspond one to one at the same local parameter; there
    both surfaces are convex combinations of their control points, with coefficients that differ by at most
    2 w / (1 - w) in total for a relative weight difference w. So the loaded surface lies within (largest
    control-point difference) + 2 w / (1 - w) (control-net diameter) + the approved net's own rounding + the
    rounding of the stored coordinates and unit conversion of the analytic surface. That bound is returned as
    reference_shift_m and added to the fit allowance in both directions. The 41 x 41 sampled distance to the
    analytic surface is a diagnostic only (a knot inserted between sample rows can hide a bump)."""
    d = read_nurbs(path) if data is None else data
    s = UNIT_SCALE.get(units)
    rec = dict(file_units=d["units"], declared_units=units, degrees=d["degrees"], counts=d["counts"])
    if s is None or d["units"] != units:
        rec["reason"] = f"units: file {d['units']!r}, declared {units!r}"
        return None, rec
    W = d["H"][..., 3]
    C = d["H"][..., :3] / W[..., None]
    for name, net in approved_nets().items():
        why = []
        if tuple(d["degrees"]) != net["degrees"] or tuple(d["counts"]) != net["C"].shape[:2]:
            why.append("degrees or control-net size differ")
        else:
            for k, ka in zip(d["knots"], net["knots"]):
                ku = _unit_knots(k)
                kb = np.asarray(ka, float) / ka[-1]
                if knot_pattern(k) != knot_pattern(ka):
                    why.append("knot multiplicities differ")
                elif ku is None or len(ku) != len(kb) or np.abs(ku - kb).max() > tol_ratio:
                    why.append("knots differ")
            omega = float(np.abs(W / net["W"] - 1).max())
            if not omega <= tol_ratio:
                why.append("weights differ")
            shift = float(np.linalg.norm(C - s * net["C"], axis=-1).max()) / s if not why else None
            if shift is not None and not shift <= SHIFT_MAX_M:
                why.append(f"control points differ by {shift:.3g} m")
        rec[name] = why or "matches"
        if not why:
            diameter = float(np.linalg.norm(net["C"].reshape(-1, 3).max(0) - net["C"].reshape(-1, 3).min(0)))
            rec["control_point_shift_m"] = shift
            rec["weight_difference"] = omega
            stored = 8 * EPS64 * float(np.abs(net["C"]).max())          # stored coordinates and unit conversion
            rec["reference_shift_m"] = shift + 2 * omega / (1 - omega) * diameter + REPRESENTATION_ERR_M + stored
            rec["sampled_diagnostic_m"] = sampled_distance(d["nurbs"], name, s)
            return name, rec
    rec["reason"] = "no approved representation matches"
    return None, rec


def sampled_distance(ns, name, scale, n=41):
    """Diagnostic: the largest distance, in metres, from a 41 x 41 parameter sample of the NURBS to the analytic
    bounded dome patch."""
    du, dw = ns.Domain(0), ns.Domain(1)
    P = np.array([[ns.PointAt(a, b).X, ns.PointAt(a, b).Y, ns.PointAt(a, b).Z]
                  for a in np.linspace(du.T0, du.T1, n) for b in np.linspace(dw.T0, dw.T1, n)]) / scale
    return float(patch_closest(P)[0].max())


# --- the whole check -----------------------------------------------------------------------------

def check_input(V, F, units="m", lim: Limits = Limits()):
    """The input rule: a sound record and topology, one winding, convex non-degenerate panels, no contacts. Angle
    and edge limits are reported but do not refuse an input."""
    problems = record_problems(V, F)
    if problems:
        return dict(verifier=VERSION, record=problems, passed=False, failed=["record"])
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    s = UNIT_SCALE[units]
    h = vf.median_edge(V, F)
    rec = dict(verifier=VERSION, units=units, h=h, record=[])
    rec["topology"] = topology_open(F)
    if not rec["topology"]["passed"]:
        rec.update(failed=["topology"], passed=False)
        return rec
    side = input_side(V / s, F)
    rec["winding"] = winding(V / s, F, side if side else 1)
    rec["winding"]["consistent"] = side != 0
    rec["panels"] = panels(V, F, h, lim, outputs=False)
    rec["contacts"] = vf.contacts(V, F, h)
    rec["failed"] = [p for p in ("winding", "panels", "contacts") if not rec[p]["passed"]]
    rec["passed"] = not rec["failed"]
    return rec


def check(V, F, V_input, F_input, lim: Limits, units="m", h=None, cap=None,
          panel=(PANEL_SUB0, PANEL_SUB_MAX), patch=(PATCH_GRID0, PATCH_HALVINGS), shift_m=0.0, deadline=None,
          progress=None):
    """An output against its input and the declared limits. Lengths in the declared units; distances to the patch
    are computed in metres (the coordinates divided by the unit scale); the perimeter is compared on stored bits.
    shift_m: the loaded reference's distance bound from the analytic patch (match_reference); deadline: a
    time.perf_counter() value after which the fit check stops as unresolved."""
    if lim.problems():
        raise ValueError("; ".join(lim.problems()))
    problems = record_problems(V, F) + record_problems(V_input, F_input)
    if problems:
        return dict(verifier=VERSION, record=problems, passed=False, failed=["record"], verdict="fail")
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    V_input, F_input = np.asarray(V_input, float), np.asarray(F_input, np.int64)
    s = UNIT_SCALE[units]
    h = vf.median_edge(V_input, F_input) if h is None else h
    if not (math.isfinite(h) and h > 0):
        raise ValueError(f"h must be finite and positive, got {h!r}")
    cap = (lim.cap_ratio * h if lim.cap_ratio is not None else None) if cap is None else cap
    if cap is not None and not (math.isfinite(cap) and cap > 0):
        raise ValueError(f"the cap must be a finite positive length, got {cap!r}")
    rec = dict(verifier=VERSION, units=units, h=h, limits=asdict(lim), record=[])
    rec["topology"] = topology_open(F, F_input)
    if len(V) != len(V_input) or not rec["topology"]["passed"]:
        rec["topology"]["same_vertex_count"] = len(V) == len(V_input)
        rec["topology"]["passed"] = False
        rec.update(failed=["topology"], passed=False, verdict="fail", unresolved_parts=[], completed=["topology"])
        return rec
    side = input_side(V_input / s, F_input)
    # the quick, definite parts first and the fit last; `progress(rec)` is called after each part, so a check
    # stopped by its time limit still leaves every part it finished
    steps = [("winding", lambda: winding(V / s, F, side)), ("panels", lambda: panels(V, F, h, lim)),
             ("flatness", lambda: flatness(V, F, lim.eps_flat))]
    if cap is not None:
        steps.append(("movement", lambda: movement(V, V_input, cap)))
    if lim.fixed_perimeter:
        steps.append(("perimeter", lambda: perimeter(V, V_input, F_input)))
    steps += [("contacts", lambda: vf.contacts(V, F, h)),
              ("fit", lambda: fit(V / s, F, h / s, lim.fit_ratio, panel, patch, shift_m=shift_m, deadline=deadline))]
    parts = ["topology"]
    rec["completed"] = ["topology"]
    rec["completed_at"] = dict(topology=time.monotonic())        # one clock for every process on this machine
    if progress is not None:
        progress(rec)
    for name, run in steps:
        rec[name] = run()
        parts.append(name)
        rec["completed"].append(name)
        rec["completed_at"][name] = time.monotonic()
        if progress is not None:
            progress(rec)
    rec["outside_diagnostic"] = int(extended_outside(V / s).sum())
    rec["unresolved_parts"] = ["fit"] if rec["fit"].get("verdict") == "unresolved" else []
    rec["failed"] = [p for p in parts if not rec[p]["passed"] and p not in rec["unresolved_parts"]]
    rec["unresolved"] = bool(rec["unresolved_parts"])
    rec["verdict"] = "fail" if rec["failed"] else ("unresolved" if rec["unresolved"] else "pass")
    rec["passed"] = rec["verdict"] == "pass"
    return rec


PARTS = ("topology", "winding", "panels", "flatness", "movement", "perimeter", "contacts", "fit")


def verdict_from_parts(rec, deadline=None):
    """(verdict, failed parts, parts kept) of a check that may have stopped early. Only parts completed by the
    deadline (a time.monotonic() value, if given) are kept. 'fail' if a kept part definitely failed (an undecided
    fit is not a failure), otherwise 'unresolved' if a part is missing or the fit was undecided, otherwise 'pass'."""
    at = rec.get("completed_at", {})
    kept = [n for n in PARTS if n in rec and (deadline is None or at.get(n, float("inf")) <= deadline)]
    failed = [n for n in kept if not rec[n].get("passed") and not (n == "fit" and rec[n].get("verdict") == "unresolved")]
    if failed:
        return "fail", failed, kept
    complete = "fit" in kept and rec["fit"].get("verdict") == "pass" and not rec.get("interrupted")
    return ("pass" if complete else "unresolved"), [], kept


def parse_length(text, h):
    """'0.02h' -> 0.02 h; '0.5' -> 0.5 (declared units)."""
    t = str(text).strip()
    return float(t[:-1]) * h if t.endswith("h") else float(t)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("mesh")
    c.add_argument("--input", required=True)
    c.add_argument("--cap", required=True, help="a length in the declared units, or a multiple of h such as 0.02h")
    c.add_argument("--units", default="m", choices=sorted(UNIT_SCALE))
    a = ap.parse_args(argv)
    V, F = read_obj_strict(a.mesh)
    V0, F0 = read_obj_strict(a.input)
    h = vf.median_edge(V0, F0)
    out = check(V, F, V0, F0, Limits(), units=a.units, h=h, cap=parse_length(a.cap, h))
    json.dump(out, sys.stdout, indent=1, default=float)
    print()
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
