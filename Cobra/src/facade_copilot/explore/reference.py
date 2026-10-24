"""Reference surfaces for Explore: the design surface every method works on.

`NurbsReference` evaluates a non-rational tensor-product B-spline (for
example the designer's NURBS, read from a .3dm) exactly, with first and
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
    """Non-rational B-spline surface S(u, v) with control net C (nu, nv, 3)."""

    def __init__(self, ctrl, knots_u, knots_v, degree_u=3, degree_v=3, source="nurbs"):
        self.C = np.asarray(ctrl, dtype=np.float64)
        self.tu, self.tv = np.asarray(knots_u, float), np.asarray(knots_v, float)
        self.ku, self.kv = int(degree_u), int(degree_v)
        self.domain = ((self.tu[self.ku], self.tu[-self.ku - 1]), (self.tv[self.kv], self.tv[-self.kv - 1]))
        self.source = source
        self._mesh = None

    @classmethod
    def from_3dm(cls, path, object_index=0):
        import rhino3dm as r3
        g = r3.File3dm.Read(str(path)).Objects[object_index].Geometry
        s = g.Surfaces[0] if isinstance(g, r3.Brep) else g
        ns = s.ToNurbsSurface()
        if ns.IsRational:
            raise ValueError("rational NURBS references are not supported yet")
        nu, nv = ns.Points.CountU, ns.Points.CountV
        C = np.array([[[ns.Points[i, j].X, ns.Points[i, j].Y, ns.Points[i, j].Z] for j in range(nv)]
                      for i in range(nu)])
        # Rhino stores n + order - 2 knots; the B-spline convention has two more (repeat the ends)
        ku = [ns.KnotsU[i] for i in range(len(ns.KnotsU))]
        kv = [ns.KnotsV[i] for i in range(len(ns.KnotsV))]
        return cls(C, [ku[0]] + ku + [ku[-1]], [kv[0]] + kv + [kv[-1]], ns.OrderU - 1, ns.OrderV - 1,
                   source=f"NURBS {path}")

    # --- evaluation ----------------------------------------------------------------
    def _basis_spline(self, axis, nu):
        """Vector-valued B-spline whose coefficients are the identity: evaluating
        it gives all basis functions (or their derivatives) at once. Cached."""
        cache = self.__dict__.setdefault("_bcache", {})
        key = (axis, nu)
        if key not in cache:
            t, k = (self.tu, self.ku) if axis == 0 else (self.tv, self.kv)
            n = len(t) - k - 1
            b = BSpline(t, np.eye(n), k, extrapolate=False)
            cache[key] = b.derivative(nu) if nu else b
        return cache[key]

    def _eval(self, u, v, du=0, dv=0):
        u = np.clip(np.atleast_1d(np.asarray(u, float)), *self.domain[0])
        v = np.clip(np.atleast_1d(np.asarray(v, float)), *self.domain[1])
        Bu = np.nan_to_num(self._basis_spline(0, du)(u))
        Bv = np.nan_to_num(self._basis_spline(1, dv)(v))
        return np.einsum("ni,ijc,nj->nc", Bu, self.C, Bv)

    def __call__(self, u, v):
        return self._eval(u, v)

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
