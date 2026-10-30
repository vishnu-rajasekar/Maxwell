"""Public test surfaces with known flat-quad answers (INCREMENT_10C_TEST_SURFACES.md, P1c).

Six analytic surfaces in metres, each a map S(u, v) with analytic derivatives,
a parameter domain and a projector onto the *extended* surface (never clamped
to the patch). T1-T5 carry a grid of exactly flat quads (translation surfaces:
parallelograms; surfaces of revolution: trapezoids; cylinder: rectangles);
T6 has no known answer. Also: the seeds (known grid disturbed, grid turned
30 degrees), the coverage regions, the per-surface limits and the diagonal
distance measure.
"""
from __future__ import annotations

import numpy as np

N_SIDE = 10                       # quads per side; 11 x 11 vertices
NOISE_SEED = 11
NOISE_FRACTION = 0.02             # of the undisturbed grid's median edge
TURN_DEG = 30.0
TURN_SHRINK = 0.98
REGION_SUB = 4                    # region cells per seed cell, in parameter space
GRAPH_TOL = 1e-12                 # m: graph projector stationarity
GRAPH_ITERS = 50
GRAPH_HALVINGS = 30
EPS = np.finfo(float).eps


class ProjectionError(ValueError):
    """A point the projector cannot place on the surface (axis, centre, or no local minimum)."""


def _unit(a):
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


class Surface:
    id = name = character = ""
    domain = (0.0, 1.0, 0.0, 1.0)
    known = True

    def S(self, u, v):
        raise NotImplementedError

    def derivs(self, u, v):
        """Su, Sv, Suu, Suv, Svv (each shaped like S)."""
        raise NotImplementedError

    def normal(self, u, v):
        Su, Sv = self.derivs(u, v)[:2]
        return _unit(np.cross(Su, Sv))

    def project(self, P):
        """(nearest points, unit normals) on the extended surface, row-wise."""
        raise NotImplementedError


class Graph(Surface):
    """z = h(x, y); parameters (x, y). The projector is a local nearest point (Newton on
    the gradient of half the squared distance, with a rounding-aware step test and a
    local-minimum check at the end)."""

    def S(self, u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        return np.stack([u, v, self.h(u, v)], -1)

    def derivs(self, u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        z, o = np.zeros_like(u), np.ones_like(u)
        hx, hy = self.hx(u, v), self.hy(u, v)
        hxx, hxy, hyy = self.hxx(u, v), self.hxy(u, v), self.hyy(u, v)
        return (np.stack([o, z, hx], -1), np.stack([z, o, hy], -1), np.stack([z, z, hxx], -1),
                np.stack([z, z, hxy], -1), np.stack([z, z, hyy], -1))

    def project(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        if not np.isfinite(P).all():
            raise ProjectionError("non-finite point")
        w = P[:, :2].copy()

        def d2(w, p):
            return ((w - p[:, :2]) ** 2).sum(1) + (self.h(w[:, 0], w[:, 1]) - p[:, 2]) ** 2

        done = np.zeros(len(P), bool)
        for _ in range(GRAPH_ITERS + 1):
            x, y = w[:, 0], w[:, 1]
            z = self.h(x, y) - P[:, 2]
            dh = np.c_[self.hx(x, y), self.hy(x, y)]
            g = (w - P[:, :2]) + z[:, None] * dh
            H = np.eye(2)[None] + dh[:, :, None] * dh[:, None, :] + z[:, None, None] * np.stack(
                [np.c_[self.hxx(x, y), self.hxy(x, y)], np.c_[self.hxy(x, y), self.hyy(x, y)]], 1)
            lam = np.linalg.eigvalsh(H)
            conv = np.abs(g).max(1) <= GRAPH_TOL
            if (conv & (lam[:, 0] <= 0)).any():
                raise ProjectionError("a stationary point of the distance that is not a local minimum")
            done = conv
            if done.all():
                break
            m = ~done
            shift = np.where(lam[m, 0] > 1e-9, 0.0, 1e-9 - lam[m, 0] + 1e-3)
            dw = np.linalg.solve(H[m] + shift[:, None, None] * np.eye(2)[None], g[m][:, :, None])[:, :, 0]
            p, w0 = P[m], w[m]
            base = d2(w0, p)
            a = np.ones(m.sum())
            acc = np.zeros(m.sum(), bool)
            trial = w0.copy()
            for _ in range(GRAPH_HALVINGS + 1):
                t = w0 - a[:, None] * dw
                ok = ~acc & (d2(t, p) <= base + 4 * EPS * np.maximum(1.0, base))
                trial[ok], acc = t[ok], acc | ok
                if acc.all():
                    break
                a = np.where(acc, a, 0.5 * a)
            if not acc.all():
                raise ProjectionError("no acceptable step within 30 halvings")
            w[m] = trial
        else:
            raise ProjectionError(f"no convergence in {GRAPH_ITERS} iterations")
        return self.S(w[:, 0], w[:, 1]), self.normal(w[:, 0], w[:, 1])


class TranslationDome(Graph):
    id, name, character = "T1", "translation dome", "dome-like"
    domain = (-12.0, 12.0, -9.0, 9.0)
    h = staticmethod(lambda x, y: 0.02 * x * x + 0.03 * y * y)
    hx = staticmethod(lambda x, y: 0.04 * x)
    hy = staticmethod(lambda x, y: 0.06 * y)
    hxx = staticmethod(lambda x, y: np.full_like(x, 0.04))
    hxy = staticmethod(lambda x, y: np.zeros_like(x))
    hyy = staticmethod(lambda x, y: np.full_like(x, 0.06))


class TranslationSaddle(Graph):
    id, name, character = "T2", "translation saddle", "saddle-like"
    domain = (-12.0, 12.0, -12.0, 12.0)
    h = staticmethod(lambda x, y: (x * x - y * y) / 40)
    hx = staticmethod(lambda x, y: x / 20)
    hy = staticmethod(lambda x, y: -y / 20)
    hxx = staticmethod(lambda x, y: np.full_like(x, 1 / 20))
    hxy = staticmethod(lambda x, y: np.zeros_like(x))
    hyy = staticmethod(lambda x, y: np.full_like(x, -1 / 20))


class TightFreeform(Graph):
    id, name, character = "T6", "tight freeform", "mixed; smallest bend radius about 10.7 m"
    domain = (-10.0, 10.0, -10.0, 10.0)
    known = False
    h = staticmethod(lambda x, y: 1.5 * np.sin(x / 4) * np.cos(y / 5))
    hx = staticmethod(lambda x, y: 0.375 * np.cos(x / 4) * np.cos(y / 5))
    hy = staticmethod(lambda x, y: -0.3 * np.sin(x / 4) * np.sin(y / 5))
    hxx = staticmethod(lambda x, y: -0.09375 * np.sin(x / 4) * np.cos(y / 5))
    hxy = staticmethod(lambda x, y: -0.075 * np.cos(x / 4) * np.sin(y / 5))
    hyy = staticmethod(lambda x, y: -0.06 * np.sin(x / 4) * np.cos(y / 5))


class SphereBand(Surface):
    id, name, character = "T3", "sphere band", "dome, equal curvature in every direction"
    R = 20.0
    domain = (np.radians(40.0), np.radians(80.0), 0.0, np.radians(50.0))

    def S(self, t, p):
        t, p = np.broadcast_arrays(np.asarray(t, float), np.asarray(p, float))
        return self.R * np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], -1)

    def derivs(self, t, p):
        t, p = np.broadcast_arrays(np.asarray(t, float), np.asarray(p, float))
        st, ct, sp_, cp = np.sin(t), np.cos(t), np.sin(p), np.cos(p)
        z, R = np.zeros_like(t), self.R
        return (R * np.stack([ct * cp, ct * sp_, -st], -1), R * np.stack([-st * sp_, st * cp, z], -1),
                R * np.stack([-st * cp, -st * sp_, -ct], -1), R * np.stack([-ct * sp_, ct * cp, z], -1),
                R * np.stack([-st * cp, -st * sp_, z], -1))

    def project(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        r = np.linalg.norm(P, axis=1)
        if not np.isfinite(P).all() or (r < 1e-9).any():
            raise ProjectionError("a point at the sphere's centre")
        N = P / r[:, None]
        return self.R * N, N


class Cylinder(Surface):
    id, name, character = "T4", "cylinder", "single-curved"
    R = 8.0
    domain = (0.0, 20.0, np.radians(-45.0), np.radians(45.0))

    def S(self, x, t):
        x, t = np.broadcast_arrays(np.asarray(x, float), np.asarray(t, float))
        return np.stack([x, self.R * np.sin(t), self.R * np.cos(t)], -1)

    def derivs(self, x, t):
        x, t = np.broadcast_arrays(np.asarray(x, float), np.asarray(t, float))
        z, o, R = np.zeros_like(x), np.ones_like(x), self.R
        return (np.stack([o, z, z], -1), np.stack([z, R * np.cos(t), -R * np.sin(t)], -1), np.stack([z, z, z], -1),
                np.stack([z, z, z], -1), np.stack([z, -R * np.sin(t), -R * np.cos(t)], -1))

    def project(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        r = np.hypot(P[:, 1], P[:, 2])
        if not np.isfinite(P).all() or (r < 1e-9).any():
            raise ProjectionError("a point on the cylinder's axis")
        N = np.c_[np.zeros(len(P)), P[:, 1] / r, P[:, 2] / r]
        return np.c_[P[:, 0], self.R * N[:, 1], self.R * N[:, 2]], N


class TorusPatch(Surface):
    id, name, character = "T5", "torus patch", "dome outside, saddle inside"
    R, r = 15.0, 6.0
    domain = (0.0, np.pi, 0.0, np.radians(60.0))

    def S(self, f, t):
        f, t = np.broadcast_arrays(np.asarray(f, float), np.asarray(t, float))
        rho = self.R + self.r * np.cos(f)
        return np.stack([rho * np.cos(t), rho * np.sin(t), self.r * np.sin(f)], -1)

    def derivs(self, f, t):
        f, t = np.broadcast_arrays(np.asarray(f, float), np.asarray(t, float))
        r, z = self.r, np.zeros_like(f)
        rho = self.R + r * np.cos(f)
        sf, cf, st, ct = np.sin(f), np.cos(f), np.sin(t), np.cos(t)
        return (np.stack([-r * sf * ct, -r * sf * st, r * cf], -1), np.stack([-rho * st, rho * ct, z], -1),
                np.stack([-r * cf * ct, -r * cf * st, -r * sf], -1), np.stack([r * sf * st, -r * sf * ct, z], -1),
                np.stack([-rho * ct, -rho * st, z], -1))

    def project(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        rho = np.hypot(P[:, 0], P[:, 1])
        if not np.isfinite(P).all() or (rho < 1e-9).any():
            raise ProjectionError("a point on the torus's axis")
        C = self.R * np.c_[P[:, 0] / rho, P[:, 1] / rho, np.zeros(len(P))]
        D = P - C
        d = np.linalg.norm(D, axis=1)
        if (d < 1e-9).any():
            raise ProjectionError("a point on the tube's core circle")
        U = D / d[:, None]
        return C + self.r * U, -U                      # S_u x S_v points into the tube


SURFACES = {s.id: s for s in (TranslationDome(), TranslationSaddle(), SphereBand(), Cylinder(), TorusPatch(),
                              TightFreeform())}


# --- grids, seeds and regions --------------------------------------------------------------

def faces(n=N_SIDE + 1):
    """Face (i, j) = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)], vertex (i, j) = n*i + j, row order."""
    idx = np.arange(n * n).reshape(n, n)
    return np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]


def unique_edges(F):
    F = np.asarray(F, np.intp)
    return np.unique(np.sort(np.stack([F, np.roll(F, -1, axis=1)], 2).reshape(-1, 2), axis=1), axis=0)


def median_edge(V, F):
    E = unique_edges(F)
    return float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))


def turned_frame(s):
    """Centre, metric factors (|S_u|, |S_v| at the centre) and side L of the turned square."""
    u0, u1, v0, v1 = s.domain
    uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
    Su, Sv = s.derivs(np.array(uc), np.array(vc))[:2]
    su, sv = float(np.linalg.norm(Su)), float(np.linalg.norm(Sv))
    a = np.radians(TURN_DEG)
    L = TURN_SHRINK * min((u1 - u0) * su, (v1 - v0) * sv) / (np.cos(a) + np.sin(a))
    return uc, vc, su, sv, L


def param_grid(s, kind, n):
    """(n, n, 2) parameters: the whole domain ('k') or the turned square ('r'), equal steps."""
    I, J = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n), indexing="ij")
    if kind == "k":
        u0, u1, v0, v1 = s.domain
        return np.stack([u0 + (u1 - u0) * I, v0 + (v1 - v0) * J], -1)
    uc, vc, su, sv, L = turned_frame(s)
    a = np.radians(TURN_DEG)
    x, y = (I - 0.5) * L, (J - 0.5) * L
    return np.stack([uc + (np.cos(a) * x - np.sin(a) * y) / su, vc + (np.sin(a) * x + np.cos(a) * y) / sv], -1)


def known_grid(s):
    """The undisturbed (k) grid, (121, 3): for T1-T5 the exact flat grid."""
    UV = param_grid(s, "k", N_SIDE + 1)
    return s.S(UV[..., 0], UV[..., 1]).reshape(-1, 3)


def seed(s, kind):
    """(k): the known grid with interior vertices moved by noise and projected back; (r): the turned grid."""
    if kind == "r":
        UV = param_grid(s, "r", N_SIDE + 1)
        return s.S(UV[..., 0], UV[..., 1]).reshape(-1, 3)
    V = known_grid(s).copy()
    n = N_SIDE + 1
    inner = np.array([n * i + j for i in range(1, n - 1) for j in range(1, n - 1)])
    Z = np.random.default_rng(NOISE_SEED).standard_normal((len(inner), 3))
    V[inner] = s.project(V[inner] + Z * NOISE_FRACTION * median_edge(known_grid(s), faces()))[0]
    return V


def region(s, kind):
    """The intended area: the seed's parameter outline, each cell 4 x 4 in parameter space, mapped by S."""
    n = N_SIDE * REGION_SUB + 1
    UV = param_grid(s, kind, n)
    return s.S(UV[..., 0], UV[..., 1]).reshape(-1, 3), faces(n)


# --- limits and measures -------------------------------------------------------------------

def sample_points(V, F):
    """Panel centres (mean of the corners) and the midpoints of the unique edges."""
    E = unique_edges(F)
    return np.vstack([V[F].mean(axis=1), 0.5 * (V[E[:, 0]] + V[E[:, 1]])])


def departure(s, V, F):
    """Largest full distance to the surface at vertices, panel centres and edge midpoints (m)."""
    P = np.vstack([V, sample_points(V, F)])
    return float(np.linalg.norm(s.project(P)[0] - P, axis=1).max())


def panel_aspect(V, F):
    e = np.linalg.norm(V[np.roll(F, -1, axis=1)] - V[F], axis=2)
    return float((e.max(axis=1) / e.min(axis=1)).max())


def limits(s):
    """Per-surface limits from the (k) grid before noise (T6: its parameter grid), unrounded."""
    V, F = known_grid(s), faces()
    E = unique_edges(F)
    le = np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)
    dep = max(0.05, 1.5 * departure(s, V, F)) if s.known else 0.10
    return dict(edge_min=0.75 * float(le.min()), edge_max=1.5 * float(le.max()), departure_max=float(dep),
                aspect_max=max(3.0, 1.25 * panel_aspect(V, F)))


def diagonal_distance(V, F, min_diag=1e-12):
    """Per panel: shortest distance between the two diagonals as finite segments, divided by
    their mean length. NaN marks a degenerate panel (a diagonal shorter than min_diag, or a
    non-finite coordinate). Clamped segment-segment closest points (handles parallel ones)."""
    p = np.asarray(V, float)[np.asarray(F, np.intp)]
    out = np.full(len(p), np.nan)
    for k, (a, b, c, d) in enumerate(p):
        if not np.isfinite(p[k]).all():
            continue
        u, w = c - a, d - b
        lu, lw = np.linalg.norm(u), np.linalg.norm(w)
        if lu < min_diag or lw < min_diag:
            continue
        out[k] = _segment_distance(a, u, b, w) / (0.5 * (lu + lw))
    return out


def _segment_distance(p, u, q, w):
    """Distance between segments p + s u and q + t w, s, t in [0, 1]."""
    r = p - q
    A, B, C, D, E = u @ u, u @ w, w @ w, u @ r, w @ r
    den = A * C - B * B
    s = np.clip((B * E - C * D) / den, 0.0, 1.0) if den > 1e-14 * A * C else 0.0
    t = (B * s + E) / C
    if t < 0.0:
        t, s = 0.0, np.clip(-D / A, 0.0, 1.0)
    elif t > 1.0:
        t, s = 1.0, np.clip((B - D) / A, 0.0, 1.0)
    return float(np.linalg.norm(r + s * u - t * w))
