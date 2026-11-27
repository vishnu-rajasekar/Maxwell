"""Reference surfaces for Explore: the design surface every method works on.

`NurbsReference` evaluates a tensor-product NURBS, rational or not (for
example the designer's NURBS, read from a .3dm), exactly, with first and
second derivatives, so curvature and curve directions come from the real
surface rather than from a faceted mesh. Curvature quantities are computed
in an orthonormal tangent frame; directions are reported as unordered line
fields and as chart (u, v) coefficients, which is what the network
integrators need.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import BSpline

from ..planarize.surface_geometry import MeshSurface


def cox_de_boor(t, k, x, nu=0, side="right"):
    """One derivative order of cox_de_boor_all."""
    return cox_de_boor_all(t, k, x, nu, side)[nu]


def cox_de_boor_all(t, k, x, max_nu=2, side="right"):
    """All degree-k B-spline basis functions on knots t (or their nu-th derivatives) at x: (len(x), n).
    One-sided at a knot: the piece to the right of x (side="right") or to the left ("left"), and the inside
    piece at either end of the domain. Repeated knots are fine (SciPy refuses some of these derivatives);
    derivatives above the degree are zero. Recurrences: Cox-de Boor for the values,
    D^d N_{j,p} = p (D^{d-1} N_{j,p-1} / (t_{j+p} - t_j) - D^{d-1} N_{j+1,p-1} / (t_{j+p+1} - t_{j+1})), 0/0 = 0."""
    t = np.asarray(t, float)
    x = np.atleast_1d(np.asarray(x, float))
    n = len(t) - k - 1
    i = np.searchsorted(t, x, side="right" if side == "right" else "left") - 1
    i = np.clip(i, k, n - 1)
    # an empty span can only be chosen at the ends; step inwards to the nearest non-empty one
    for _ in range(k + 1):
        empty = t[i] == t[i + 1]
        if not empty.any():
            break
        i = np.where(empty & (i > k), i - 1, np.where(empty, i + 1, i))
    N = np.zeros((len(x), len(t) - 1))
    N[np.arange(len(x)), i] = 1.0
    tables = [N]
    for q in range(1, k + 1):
        prev, m = tables[-1], len(t) - q - 1
        new = np.zeros((len(x), m))
        for j in range(m):
            d1, d2 = t[j + q] - t[j], t[j + q + 1] - t[j + 1]
            if d1 > 0:
                new[:, j] += (x - t[j]) / d1 * prev[:, j]
            if d2 > 0:
                new[:, j] += (t[j + q + 1] - x) / d2 * prev[:, j + 1]
        tables.append(new)

    def der(d, q):
        if d == 0:
            return tables[q]
        lower, m = der(d - 1, q - 1), len(t) - q - 1
        out = np.zeros((len(x), m))
        for j in range(m):
            d1, d2 = t[j + q] - t[j], t[j + q + 1] - t[j + 1]
            if d1 > 0:
                out[:, j] += q * lower[:, j] / d1
            if d2 > 0:
                out[:, j] -= q * lower[:, j + 1] / d2
        return out

    return [der(d, k)[:, :n] if d <= k else np.zeros((len(x), n)) for d in range(max_nu + 1)]


def _interior_multiplicity(t, k):
    inner = np.asarray(t, float)[k + 1:-k - 1]
    if not len(inner):
        return 0
    _, counts = np.unique(inner, return_counts=True)
    return int(counts.max())


def _basis(knots, k, x, nu=0):
    n = len(knots) - k - 1
    out = np.empty((len(x), n))
    for i in range(n):
        c = np.zeros(n); c[i] = 1.0
        b = BSpline(knots, c, k, extrapolate=False)
        out[:, i] = (b.derivative(nu) if nu else b)(x)
    return np.nan_to_num(out)


@dataclass
class SurfaceFrame:
    P: np.ndarray       # points (n, 3)
    Su: np.ndarray
    Sv: np.ndarray
    N: np.ndarray       # unit normal
    k1: np.ndarray      # k_min
    k2: np.ndarray      # k_max
    d1: np.ndarray      # unit 3D principal direction of k1 (line field)
    d2: np.ndarray
    II: np.ndarray      # (n, 2, 2) second fundamental form in (u, v)

    @property
    def K(self):
        return self.k1 * self.k2


class NurbsReference:
    """NURBS surface S(u, v) with control net C (nu, nv, 3) and, for a rational surface, weights W (nu, nv).
    Without weights the evaluation is the plain B-spline one, exactly as before rational support was added."""

    def __init__(self, ctrl, knots_u, knots_v, degree_u=3, degree_v=3, source="nurbs", weights=None):
        self.C = np.asarray(ctrl, dtype=np.float64)
        self.W = None if weights is None else np.asarray(weights, dtype=np.float64)
        if self.W is not None:
            self.Cw = self.C * self.W[..., None]              # homogeneous control points
        self.tu, self.tv = np.asarray(knots_u, float), np.asarray(knots_v, float)
        self.ku, self.kv = int(degree_u), int(degree_v)
        self.domain = ((self.tu[self.ku], self.tu[-self.ku - 1]), (self.tv[self.kv], self.tv[-self.kv - 1]))
        # rational surfaces, and directions with an interior knot repeated degree times or more (SciPy refuses
        # their second derivative), use the one-sided recurrence; other plain B-splines keep SciPy (unchanged)
        self._own = tuple(self.W is not None or _interior_multiplicity(t, k) >= k
                          for t, k in ((self.tu, self.ku), (self.tv, self.kv)))
        self.source = source
        self._mesh = None

    @classmethod
    def from_3dm(cls, path, object_index=0):
        import rhino3dm as r3
        g = r3.File3dm.Read(str(path)).Objects[object_index].Geometry
        s = g.Surfaces[0] if isinstance(g, r3.Brep) else g
        ns = s.ToNurbsSurface()
        nu, nv = ns.Points.CountU, ns.Points.CountV
        # rhino3dm returns control points in homogeneous form (x w, y w, z w, w)
        H = np.array([[[ns.Points[i, j].X, ns.Points[i, j].Y, ns.Points[i, j].Z, ns.Points[i, j].W]
                       for j in range(nv)] for i in range(nu)])
        W = H[..., 3] if ns.IsRational else None
        C = H[..., :3] / H[..., 3:] if ns.IsRational else H[..., :3]
        # Rhino stores n + order - 2 knots; the B-spline convention has two more (repeat the ends)
        ku = [ns.KnotsU[i] for i in range(len(ns.KnotsU))]
        kv = [ns.KnotsV[i] for i in range(len(ns.KnotsV))]
        return cls(C, [ku[0]] + ku + [ku[-1]], [kv[0]] + kv + [kv[-1]], ns.OrderU - 1, ns.OrderV - 1,
                   source=f"NURBS {path}", weights=W)

    # --- evaluation ----------------------------------------------------------------
    def _basis_spline(self, axis, nu):
        """Vector-valued B-spline whose coefficients are the identity: evaluating
        it gives all basis functions (or their derivatives) at once. Cached."""
        cache = self.__dict__.setdefault("_bcache", {})
        key = (axis, nu)
        if key not in cache:
            t, k = (self.tu, self.ku) if axis == 0 else (self.tv, self.kv)
            n = len(t) - k - 1
            if self._own[axis]:
                cache[key] = lambda x, t=t, k=k, nu=nu: cox_de_boor(t, k, x, nu)
            elif nu > k:                                     # e.g. the second derivative of a straight (degree 1) direction
                cache[key] = lambda x, n=n: np.zeros((len(np.atleast_1d(x)), n))
            else:
                b = BSpline(t, np.eye(n), k, extrapolate=False)
                cache[key] = b.derivative(nu) if nu else b
        return cache[key]

    def _eval(self, u, v, du=0, dv=0):
        u = np.clip(np.atleast_1d(np.asarray(u, float)), *self.domain[0])
        v = np.clip(np.atleast_1d(np.asarray(v, float)), *self.domain[1])
        if self.W is not None:
            return self._eval_rational(u, v, du, dv)
        Bu = np.nan_to_num(self._basis_spline(0, du)(u))
        Bv = np.nan_to_num(self._basis_spline(1, dv)(v))
        return np.einsum("ni,ijc,nj->nc", Bu, self.C, Bv)

    def _homogeneous(self, u, v, du, dv):
        """(A, w): derivative (du, dv) of the weighted points and of the weight function."""
        Bu = np.nan_to_num(self._basis_spline(0, du)(u))
        Bv = np.nan_to_num(self._basis_spline(1, dv)(v))
        return np.einsum("ni,ijc,nj->nc", Bu, self.Cw, Bv), np.einsum("ni,ij,nj->n", Bu, self.W, Bv)[:, None]

    def _eval_rational(self, u, v, du, dv):
        """S = A / w and its derivatives up to second order, by the quotient rule."""
        if du + dv > 2:
            raise ValueError("derivatives above second order are not needed")
        A, w = self._homogeneous(u, v, 0, 0)
        S = A / w
        if du == dv == 0:
            return S
        Au, wu = self._homogeneous(u, v, 1, 0)
        Av, wv = self._homogeneous(u, v, 0, 1)
        Su, Sv = (Au - wu * S) / w, (Av - wv * S) / w
        if (du, dv) == (1, 0):
            return Su
        if (du, dv) == (0, 1):
            return Sv
        Ad, wd = self._homogeneous(u, v, du, dv)
        if (du, dv) == (2, 0):
            return (Ad - 2 * wu * Su - wd * S) / w
        if (du, dv) == (0, 2):
            return (Ad - 2 * wv * Sv - wd * S) / w
        return (Ad - wu * Sv - wv * Su - wd * S) / w          # (1, 1)

    def __call__(self, u, v):
        return self._eval(u, v)

    def _span_points(self, axis):
        """2 k + 1 Chebyshev points (ends included) in every non-empty knot span of one direction: a polynomial of
        degree 2 k on a span that is small at all of them is small on the whole span."""
        t, k = (self.tu, self.ku) if axis == 0 else (self.tv, self.kv)
        lo, hi = self.domain[axis]
        brk = np.unique(t[(t >= lo) & (t <= hi)])
        m = 2 * k + 1
        c = 0.5 * (1 - np.cos(np.pi * np.arange(m) / (m - 1)))
        return np.concatenate([a + (b - a) * c for a, b in zip(brk[:-1], brk[1:])])

    def parametric_kinks(self, tol=1e-9):
        """Interior knots (direction, value) of multiplicity >= the degree where the first derivative across the
        knot line jumps. Times w^2 the jump is a polynomial of degree at most 2 k on every span of the other
        direction, so it is checked at 2 k + 1 points per span (_span_points); a jump above tol relative to the
        derivative's size refuses the surface for projection."""
        out = []
        for axis, (t, k) in enumerate(((self.tu, self.ku), (self.tv, self.kv))):
            inner = t[k + 1:-k - 1]
            vals, counts = np.unique(inner, return_counts=True)
            other = self._span_points(1 - axis)
            to, ko = (self.tv, self.kv) if axis == 0 else (self.tu, self.ku)
            O = cox_de_boor(to, ko, other, 0)
            Cw = self.Cw if self.W is not None else self.C
            W = self.W if self.W is not None else np.ones(self.C.shape[:2])
            for val in vals[counts >= k]:
                d = []
                for side in ("left", "right"):
                    B0, B1 = cox_de_boor_all(t, k, np.full(len(other), val), 1, side)
                    sub = "ni,ijc,nj->nc" if axis == 0 else "nj,ijc,ni->nc"
                    subw = "ni,ij,nj->n" if axis == 0 else "nj,ij,ni->n"
                    A, w = np.einsum(sub, B0, Cw, O), np.einsum(subw, B0, W, O)[:, None]
                    A1, w1 = np.einsum(sub, B1, Cw, O), np.einsum(subw, B1, W, O)[:, None]
                    d.append((A1 - w1 * (A / w)) / w)
                size = np.maximum(np.linalg.norm(d[0], axis=1), np.linalg.norm(d[1], axis=1))
                jump = np.linalg.norm(d[0] - d[1], axis=1)
                if not (jump <= tol * np.maximum(size, 1e-300)).all():
                    out.append(("u" if axis == 0 else "v", float(val)))
        return out

    def frame(self, u, v) -> SurfaceFrame:
        P = self._eval(u, v)
        Su, Sv = self._eval(u, v, 1, 0), self._eval(u, v, 0, 1)
        Suu, Suv, Svv = self._eval(u, v, 2, 0), self._eval(u, v, 1, 1), self._eval(u, v, 0, 2)
        N = np.cross(Su, Sv); N /= np.linalg.norm(N, axis=1)[:, None]
        II = np.stack([np.stack([(Suu * N).sum(1), (Suv * N).sum(1)], -1),
                       np.stack([(Suv * N).sum(1), (Svv * N).sum(1)], -1)], -2)
        t1 = Su / np.linalg.norm(Su, axis=1)[:, None]; t2 = np.cross(N, t1)
        B = np.stack([np.stack([(Su * t1).sum(1), (Su * t2).sum(1)], -1),
                      np.stack([(Sv * t1).sum(1), (Sv * t2).sum(1)], -1)], -2)
        Bi = np.linalg.inv(B)
        IIt = np.einsum("nij,njk,nlk->nil", Bi, II, Bi)       # in the orthonormal frame (t1, t2)
        w, Q = np.linalg.eigh(IIt)
        d1 = Q[:, 0, 0, None] * t1 + Q[:, 1, 0, None] * t2
        d2 = Q[:, 0, 1, None] * t1 + Q[:, 1, 1, None] * t2
        return SurfaceFrame(P, Su, Sv, N, w[:, 0], w[:, 1], d1, d2, II)

    def to_chart(self, Su, Sv, d):
        """Chart coefficients (a, b) with a Su + b Sv = d (d tangent)."""
        G = np.stack([np.stack([(Su * Su).sum(1), (Su * Sv).sum(1)], -1),
                      np.stack([(Su * Sv).sum(1), (Sv * Sv).sum(1)], -1)], -2)
        rhs = np.stack([(d * Su).sum(1), (d * Sv).sum(1)], -1)
        return np.linalg.solve(G, rhs[..., None])[..., 0]

    # --- projection --------------------------------------------------------------------
    def mesh(self, nu=301, nv=121) -> MeshSurface:
        """Fine triangulation for closest-point queries (and its chart coordinates)."""
        if self._mesh is None or self._mesh[0] != (nu, nv):
            U, W = np.meshgrid(np.linspace(*self.domain[0], nu), np.linspace(*self.domain[1], nv), indexing="ij")
            P = self(U.ravel(), W.ravel())
            idx = np.arange(nu * nv).reshape(nu, nv)
            a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
            T = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
            self._mesh = ((nu, nv), MeshSurface(P, T), np.stack([U.ravel(), W.ravel()], 1))
        return self._mesh[1]

    def closest_uv(self, X, iters=8):
        """Chart parameters of the closest surface points (seed from the fine
        mesh, then Newton on (S - X) . S_u = (S - X) . S_v = 0)."""
        X = np.atleast_2d(np.asarray(X, float))
        self.mesh()
        _, _, UV = self._mesh
        surf = self._mesh[1]
        _, idx = surf._tree.query(surf.project_batch(X))
        tri = surf.T[idx]
        uv = UV[tri].mean(axis=1)
        for _ in range(iters):
            P = self(uv[:, 0], uv[:, 1])
            Su, Sv = self._eval(uv[:, 0], uv[:, 1], 1, 0), self._eval(uv[:, 0], uv[:, 1], 0, 1)
            r = P - X
            g = np.stack([(r * Su).sum(1), (r * Sv).sum(1)], -1)
            H = np.stack([np.stack([(Su * Su).sum(1), (Su * Sv).sum(1)], -1),
                          np.stack([(Su * Sv).sum(1), (Sv * Sv).sum(1)], -1)], -2)
            uv = uv - np.linalg.solve(H, g[..., None])[..., 0]
            uv[:, 0] = np.clip(uv[:, 0], *self.domain[0]); uv[:, 1] = np.clip(uv[:, 1], *self.domain[1])
        return uv

    def distance(self, X):
        uv = self.closest_uv(X)
        return np.linalg.norm(self(uv[:, 0], uv[:, 1]) - np.atleast_2d(X), axis=1)

    # --- checked local projection (Increment 16) ---------------------------------------------------
    PROJ_REL, PROJ_ABS, PROJ_ITERS, NORMAL_MIN, PD_MIN = 1e-10, 1e-12, 60, 1e-12, 1e-12

    @staticmethod
    def _contract(Bu, C, Bv):
        """sum_ij Bu[n, i] C[i, j, ...] Bv[n, j] by a matrix product (much faster than a three-way einsum)."""
        n, nu = Bu.shape
        tmp = (Bu @ C.reshape(nu, -1)).reshape((n,) + C.shape[1:])
        return np.einsum("nj...,nj->n...", tmp, Bv)

    def _point(self, u, v):
        """S only (no derivatives), for the step tests."""
        u = np.clip(np.atleast_1d(np.asarray(u, float)), *self.domain[0])
        v = np.clip(np.atleast_1d(np.asarray(v, float)), *self.domain[1])
        Bu = cox_de_boor_all(self.tu, self.ku, u, 0)[0] if self._own[0] else np.nan_to_num(self._basis_spline(0, 0)(u))
        Bv = cox_de_boor_all(self.tv, self.kv, v, 0)[0] if self._own[1] else np.nan_to_num(self._basis_spline(1, 0)(v))
        if self.W is None:
            return self._contract(Bu, self.C, Bv)
        return self._contract(Bu, self.Cw, Bv) / self._contract(Bu, self.W, Bv)[:, None]

    def _all(self, u, v, sides=("right", "right")):
        """S and its first and second derivatives (S, Su, Sv, Suu, Suv, Svv), from one basis evaluation per
        direction; `sides` picks the piece used at a knot in each direction (a left-hand piece always uses the
        one-sided recurrence)."""
        u = np.clip(np.atleast_1d(np.asarray(u, float)), *self.domain[0])
        v = np.clip(np.atleast_1d(np.asarray(v, float)), *self.domain[1])
        own_u, own_v = self._own[0] or sides[0] == "left", self._own[1] or sides[1] == "left"
        Bu = cox_de_boor_all(self.tu, self.ku, u, 2, sides[0]) if own_u else [np.nan_to_num(self._basis_spline(0, d)(u)) for d in range(3)]
        Bv = cox_de_boor_all(self.tv, self.kv, v, 2, sides[1]) if own_v else [np.nan_to_num(self._basis_spline(1, d)(v)) for d in range(3)]
        pairs = ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2))
        if self.W is None:
            return tuple(self._contract(Bu[a], self.C, Bv[b]) for a, b in pairs)
        A = {ab: self._contract(Bu[ab[0]], self.Cw, Bv[ab[1]]) for ab in pairs}
        w = {ab: self._contract(Bu[ab[0]], self.W, Bv[ab[1]])[:, None] for ab in pairs}
        S = A[0, 0] / w[0, 0]
        Su = (A[1, 0] - w[1, 0] * S) / w[0, 0]
        Sv = (A[0, 1] - w[0, 1] * S) / w[0, 0]
        Suu = (A[2, 0] - 2 * w[1, 0] * Su - w[2, 0] * S) / w[0, 0]
        Svv = (A[0, 2] - 2 * w[0, 1] * Sv - w[0, 2] * S) / w[0, 0]
        Suv = (A[1, 1] - w[1, 0] * Sv - w[0, 1] * Su - w[1, 1] * S) / w[0, 0]
        return S, Su, Sv, Suu, Suv, Svv

    def closed_directions(self):
        """Per direction: does the surface close on itself there (S and its derivative across the seam agree at
        both ends, on 2 k + 1 points per span of the other direction)? A closed direction wraps around in the
        projection instead of having two edges."""
        if self.__dict__.get("_closed") is None:
            out = []
            L = float(np.abs(self.C).max()) or 1.0
            for axis in (0, 1):
                o = self._span_points(1 - axis)
                lo, hi = self.domain[axis]
                a = (np.full_like(o, lo), o) if axis == 0 else (o, np.full_like(o, lo))
                b = (np.full_like(o, hi), o) if axis == 0 else (o, np.full_like(o, hi))
                Sa, Sb = self._all(*a), self._all(*b)
                d = 1 + axis
                same = np.abs(Sa[0] - Sb[0]).max() <= 1e-12 * L
                smooth = np.linalg.norm(Sa[d] - Sb[d], axis=1).max() <= 1e-9 * np.linalg.norm(Sa[d], axis=1).max()
                out.append(bool(same and smooth))
            self._closed = tuple(out)
        return self._closed

    def unsupported(self):
        """Why this surface cannot be projected onto in this increment (an empty list if it can). The user narrowed
        milestone 2 on 2026-11-27 to surfaces with no seam and no inner knot repeated degree times or more."""
        out = []
        for axis, (t, k) in enumerate(((self.tu, self.ku), (self.tv, self.kv))):
            name = "u" if axis == 0 else "v"
            if _interior_multiplicity(t, k) >= k:
                out.append(f"an inner knot in {name} is repeated {_interior_multiplicity(t, k)} times (degree {k})")
        for axis, closed in enumerate(self.closed_directions()):
            if closed:
                out.append(f"the surface closes on itself in {'u' if axis == 0 else 'v'} (a seam)")
        return out

    def _wrap(self, uv):
        """Keep parameters inside the domain (no direction wraps: closed surfaces are not supported)."""
        out = uv.copy()
        for axis in (0, 1):
            out[:, axis] = np.clip(out[:, axis], *self.domain[axis])
        return out

    def _on_knot(self, x, axis):
        """Points lying on an inner knot of a direction whose second derivative can jump there (degree - multiplicity
        < 2), to within 1e-12 of the domain length."""
        t, k = (self.tu, self.ku) if axis == 0 else (self.tv, self.kv)
        lo, hi = self.domain[axis]
        vals, counts = np.unique(t[k + 1:-k - 1], return_counts=True)
        vals = vals[k - counts < 2]
        if not len(vals):
            return np.zeros(len(x), bool)
        return (np.abs(x[:, None] - vals[None, :]) <= 1e-12 * (hi - lo)).any(axis=1)

    def _slack(self, X, d):
        """Rounding in a computed distance: a few units in the last place of the coordinates involved."""
        return 16 * np.finfo(float).eps * (np.abs(X).max(axis=1) + d + float(np.abs(self.C).max()))

    def _newton_interior(self, X, uv):
        """Damped Newton on |S - X|^2 / 2 from the seeds: a step is kept only if it does not increase the distance
        by more than rounding (halved up to 30 times otherwise), so each point stays in its seed's basin; near the
        minimum the distance no longer changes in double precision, and the Newton steps still drive the gradient
        to zero."""
        uv = self._wrap(uv)
        dist = np.linalg.norm(self._point(uv[:, 0], uv[:, 1]) - X, axis=1)
        active = np.arange(len(X))
        for _ in range(self.PROJ_ITERS):
            if not len(active):
                break
            S, Su, Sv, Suu, Suv, Svv = self._all(uv[active, 0], uv[active, 1])
            r = S - X[active]
            g = np.stack([(r * Su).sum(1), (r * Sv).sum(1)], -1)
            JJ = np.stack([np.stack([(Su * Su).sum(1), (Su * Sv).sum(1)], -1),
                           np.stack([(Su * Sv).sum(1), (Sv * Sv).sum(1)], -1)], -2)
            Hs = JJ + np.stack([np.stack([(r * Suu).sum(1), (r * Suv).sum(1)], -1),
                                np.stack([(r * Suv).sum(1), (r * Svv).sum(1)], -1)], -2)
            det = Hs[:, 0, 0] * Hs[:, 1, 1] - Hs[:, 0, 1] ** 2
            H = np.where(((Hs[:, 0, 0] > 0) & (det > 0))[:, None, None], Hs, JJ)
            with np.errstate(all="ignore"):
                step = np.linalg.solve(H + 1e-300 * np.eye(2), g[..., None])[..., 0]
            step = np.where(np.isfinite(step), step, 0.0)
            t = np.ones(len(active))
            todo = np.arange(len(active))
            new = uv[active].copy()
            nd = dist[active].copy()
            for _h in range(30):
                trial = self._wrap(uv[active[todo]] - t[todo, None] * step[todo])
                d = np.linalg.norm(self._point(trial[:, 0], trial[:, 1]) - X[active[todo]], axis=1)
                ok = d <= dist[active[todo]] + self._slack(X[active[todo]], dist[active[todo]])
                new[todo[ok]], nd[todo[ok]] = trial[ok], d[ok]
                todo = todo[~ok]
                if not len(todo):
                    break
                t[todo] /= 2
            moved = np.any(new != uv[active], axis=1)
            uv[active], dist[active] = new, nd
            active = active[moved]
        return uv

    def _newton_edge(self, X, t, fixed_axis, value):
        """Damped 1-D Newton along the edge where coordinate `fixed_axis` equals `value`."""
        lo, hi = self.domain[1 - fixed_axis]
        t = np.clip(t.copy(), lo, hi)
        pack = (lambda tt: (np.full_like(tt, value), tt)) if fixed_axis == 0 else (lambda tt: (tt, np.full_like(tt, value)))
        dist = np.linalg.norm(self._point(*pack(t)) - X, axis=1)
        active = np.arange(len(X))
        for _ in range(self.PROJ_ITERS):
            if not len(active):
                break
            S, Su, Sv, Suu, Suv, Svv = self._all(*pack(t[active]))
            St, Stt = (Sv, Svv) if fixed_axis == 0 else (Su, Suu)
            r = S - X[active]
            g = (r * St).sum(1)
            H = (St * St).sum(1) + (r * Stt).sum(1)
            H = np.where(H > 0, H, (St * St).sum(1))
            with np.errstate(all="ignore"):
                step = np.where(H > 0, g / H, 0.0)
            new, nd = t[active].copy(), dist[active].copy()
            todo, lam = np.arange(len(active)), np.ones(len(active))
            for _h in range(30):
                trial = np.clip(t[active[todo]] - lam[todo] * step[todo], lo, hi)
                d = np.linalg.norm(self._point(*pack(trial)) - X[active[todo]], axis=1)
                ok = d <= dist[active[todo]] + self._slack(X[active[todo]], dist[active[todo]])
                new[todo[ok]], nd[todo[ok]] = trial[ok], d[ok]
                todo = todo[~ok]
                if not len(todo):
                    break
                lam[todo] /= 2
            moved = new != t[active]
            t[active], dist[active] = new, nd
            active = active[moved]
        return t

    def _qualifies(self, X, uv):
        """Evidence that each candidate is a strict local minimum of the distance on the domain, with
        tau = |S_t| (1e-10 |r| + 1e-12 L) (L the control net's size, so it scales with the units):
        - a free direction (inside, or closed): |r . S_t| <= tau;
        - on an edge of a bounded direction: either the derivative into the domain exceeds tau (a strict boundary
          minimum in that direction), or it is within tau and the direction is treated as free;
        - second order: the Hessian of |r|^2 / 2 restricted to the free directions is positive definite (its
          smallest eigenvalue above 1e-12 (|S_u|^2 + |S_v|^2)); a corner with both directions strict needs none.
          On a knot where the second derivative can jump, this must hold with the pieces on both sides.
        Non-finite values and zero-length tangents never qualify."""
        (u0, u1), (v0, v1) = self.domain
        closed = (False, False)
        S, Su, Sv, Suu, Suv, Svv = self._all(uv[:, 0], uv[:, 1])
        r = S - X
        L = float(np.abs(self.C).max()) or 1.0
        rn = np.linalg.norm(r, axis=1)
        nu, nv = np.linalg.norm(Su, axis=1), np.linalg.norm(Sv, axis=1)
        gu, gv = (r * Su).sum(1), (r * Sv).sum(1)
        tu = nu * (self.PROJ_REL * rn + self.PROJ_ABS * L)
        tv = nv * (self.PROJ_REL * rn + self.PROJ_ABS * L)

        def direction(x, lo, hi, g, tau, is_closed):
            at_lo, at_hi = (x <= lo) & (not is_closed), (x >= hi) & (not is_closed)
            strict = (at_lo & (g > tau)) | (at_hi & (g < -tau))
            free = ~strict & (np.abs(g) <= tau)
            return strict, free

        su, fu = direction(uv[:, 0], u0, u1, gu, tu, closed[0])
        sv, fv = direction(uv[:, 1], v0, v1, gv, tv, closed[1])
        floor = self.PD_MIN * (nu ** 2 + nv ** 2)

        def second_order(Su, Sv, Suu, Suv, Svv):
            Huu = (Su * Su).sum(1) + (r * Suu).sum(1)
            Hvv = (Sv * Sv).sum(1) + (r * Svv).sum(1)
            Huv = (Su * Sv).sum(1) + (r * Suv).sum(1)
            tr, det = Huu + Hvv, Huu * Hvv - Huv ** 2
            lam = 0.5 * (tr - np.sqrt(np.maximum(tr * tr - 4 * det, 0.0)))
            good = np.where(fu & fv, lam > floor,
                            np.where(fu & sv, Huu > floor, np.where(su & fv, Hvv > floor, su & sv)))
            return good & np.isfinite(lam)

        second = second_order(Su, Sv, Suu, Suv, Svv)
        on_u, on_v = self._on_knot(uv[:, 0], 0), self._on_knot(uv[:, 1], 1)
        if (on_u | on_v).any():                       # the pieces on the other side(s) of the knot must agree
            idx = np.flatnonzero(on_u | on_v)
            for sides in (("left", "right"), ("right", "left"), ("left", "left")):
                need = (on_u[idx] if sides[0] == "left" else True) & (on_v[idx] if sides[1] == "left" else True)
                if not np.any(need):
                    continue
                j = idx[need]
                _, Su2, Sv2, Suu2, Suv2, Svv2 = self._all(uv[j, 0], uv[j, 1], sides)
                r_j = r[j]
                Huu = (Su2 * Su2).sum(1) + (r_j * Suu2).sum(1)
                Hvv = (Sv2 * Sv2).sum(1) + (r_j * Svv2).sum(1)
                Huv = (Su2 * Sv2).sum(1) + (r_j * Suv2).sum(1)
                tr, det = Huu + Hvv, Huu * Hvv - Huv ** 2
                lam = 0.5 * (tr - np.sqrt(np.maximum(tr * tr - 4 * det, 0.0)))
                fl, f_u, f_v, s_u, s_v = floor[j], fu[j], fv[j], su[j], sv[j]
                good = np.where(f_u & f_v, lam > fl, np.where(f_u & s_v, Huu > fl, np.where(s_u & f_v, Hvv > fl, s_u & s_v)))
                second[j] &= good & np.isfinite(lam)
        ok = (su | fu) & (sv | fv) & second & (nu > 0) & (nv > 0)
        ok &= np.isfinite(rn) & np.isfinite(gu) & np.isfinite(gv)
        return ok, rn

    def closest_points(self, X):
        """Checked local projection: seed from the fine mesh, damped Newton inside the domain, damped 1-D Newton
        along each of the four edges, and the four corners; the nearest candidate with evidence of a strict local
        minimum (_qualifies) wins. Returns dict(uv, points, normals, distance). Raises ProjectionError for an
        unsupported surface (a seam, or an inner knot repeated degree times or more), if a point has no
        qualifying candidate, or if the normal is degenerate there (a zero or non-finite tangent, or
        |S_u x S_v| < 1e-12 |S_u| |S_v|). A different part of the surface can still be closer: this is a local
        projection."""
        if self.__dict__.get("_unsupported") is None:
            self._unsupported = self.unsupported()
        if self._unsupported:
            raise ProjectionError("surface not supported: " + "; ".join(self._unsupported))
        X = np.atleast_2d(np.asarray(X, float))
        (u0, u1), (v0, v1) = self.domain
        closed = (False, False)
        seed = self.closest_uv(X, iters=0)
        cands = [self._newton_interior(X, seed)]
        for axis, value in ((0, u0), (0, u1), (1, v0), (1, v1)):
            if closed[axis]:
                continue
            t = self._newton_edge(X, seed[:, 1 - axis], axis, value)
            cands.append(np.stack([np.full_like(t, value), t], 1) if axis == 0 else np.stack([t, np.full_like(t, value)], 1))
        for cu in ((u0, u1) if not closed[0] else ()):
            for cv in ((v0, v1) if not closed[1] else ()):
                cands.append(np.tile([cu, cv], (len(X), 1)))
        best_uv = np.full((len(X), 2), np.nan)
        best_d = np.full(len(X), np.inf)
        for uv in cands:
            ok, d = self._qualifies(X, uv)
            take = ok & (d < best_d)
            best_uv[take], best_d[take] = uv[take], d[take]
        bad = np.flatnonzero(~np.isfinite(best_d))
        if len(bad):
            raise ProjectionError(f"{len(bad)} points have no candidate shown to be a local minimum "
                                  f"(first: {bad[:5].tolist()})")
        P, Su, Sv = self._all(best_uv[:, 0], best_uv[:, 1])[:3]
        N = np.cross(Su, Sv)
        nn = np.linalg.norm(N, axis=1)
        tan = np.linalg.norm(Su, axis=1) * np.linalg.norm(Sv, axis=1)
        degenerate = np.flatnonzero(~(np.isfinite(nn) & (tan > 0) & (nn >= self.NORMAL_MIN * tan)))
        if len(degenerate):
            raise ProjectionError(f"{len(degenerate)} points project where the normal is degenerate "
                                  f"(first: {degenerate[:5].tolist()})")
        return dict(uv=best_uv, points=P, normals=N / nn[:, None], distance=best_d)

    def project(self, X):
        """(closest points, unit normals S_u x S_v) for the solver's surface_project: the checked local projection."""
        r = self.closest_points(X)
        return r["points"], r["normals"]


class ProjectionError(ValueError):
    """No reliable closest point (no locally optimal candidate, a degenerate normal, or a parametric kink)."""
