"""
Geometry utilities: quad-mesh construction on a parametric test surface,
plus the surfaces themselves (used as the "surface envelope" the solver
must stay within).

Design note: for the Phase-1 milestone we need a mesh whose TOPOLOGY is
known-compatible (a regular quad grid) but whose GEOMETRY is not already
planar (because it sits on a curved surface). That is precisely the
non-trivial case the solver has to handle: push faces to planarity while
staying close to the surface.
"""
from __future__ import annotations
import numpy as np
from dataclasses import dataclass
from typing import Callable, List, Tuple


# ---------------------------------------------------------------------------
# Parametric test surfaces. Each returns (point, and optionally a closest-
# point projector). Swap these out for a NURBS/mesh surface later; the
# solver only needs `surface.project(point) -> closest_point`.
# ---------------------------------------------------------------------------

class ParametricSurface:
    """Base class: surfaces defined as z = f(x, y) over a rectangular domain."""

    def __init__(self, f: Callable[[np.ndarray, np.ndarray], np.ndarray],
                 fx: Callable[[np.ndarray, np.ndarray], np.ndarray],
                 fy: Callable[[np.ndarray, np.ndarray], np.ndarray],
                 xlim=(-1.0, 1.0), ylim=(-1.0, 1.0)):
        self.f, self.fx, self.fy = f, fx, fy
        self.xlim, self.ylim = xlim, ylim

    def eval(self, x, y):
        return np.stack([x, y, self.f(x, y)], axis=-1)

    def project(self, p: np.ndarray, iters: int = 8) -> np.ndarray:
        """Closest point on the surface to p, via a few Gauss-Newton steps
        in (x, y) minimizing |S(x,y) - p|^2. Good enough for mild curvature;
        replace with a robust closest-point routine (e.g. libigl AABB tree
        on a fine sample mesh) for arbitrary/trimmed surfaces."""
        x, y = float(p[0]), float(p[1])
        for _ in range(iters):
            z = self.f(x, y)
            zx, zy = self.fx(x, y), self.fy(x, y)
            r = np.array([x - p[0], y - p[1], z - p[2]])
            J = np.array([[1.0, 0.0], [0.0, 1.0], [zx, zy]])
            H = J.T @ J
            g = J.T @ r
            try:
                delta = np.linalg.solve(H + 1e-9 * np.eye(2), -g)
            except np.linalg.LinAlgError:
                break
            x += delta[0]
            y += delta[1]
        x = np.clip(x, *self.xlim)
        y = np.clip(y, *self.ylim)
        return np.array([x, y, self.f(x, y)])

    def _accepts_array_input(self) -> bool:
        """Whether f/fx/fy can be called on whole arrays at once.

        The constructor annotates them as vectorized, but `project` calls
        them with Python floats (see `float(p[0])` above), so a surface
        built from scalar-only callables (math.sin rather than np.sin) is
        perfectly usable through the documented scalar interface. Probe
        once and cache, rather than wrapping the batch loop in a broad
        try/except that would also swallow genuine numerical errors."""
        cached = getattr(self, "_array_input_ok", None)
        if cached is not None:
            return cached
        xm = 0.5 * (self.xlim[0] + self.xlim[1])
        ym = 0.5 * (self.ylim[0] + self.ylim[1])
        probe_x = np.array([xm, xm])
        probe_y = np.array([ym, ym])
        try:
            ok = all(np.shape(fn(probe_x, probe_y)) == (2,)
                     for fn in (self.f, self.fx, self.fy))
        except Exception:
            ok = False
        self._array_input_ok = bool(ok)
        return self._array_input_ok

    def project_batch(self, P: np.ndarray, iters: int = 8) -> np.ndarray:
        """Vectorized version of `project`: the same fixed-iteration
        Gauss-Newton scheme, run on all points at once via a closed-form
        2x2 solve instead of a Python loop + np.linalg.solve per point.
        Numerically verified identical to the per-point loop (see
        tests/test_vectorization_equivalence.py).

        Falls back to the per-point `project` loop when f/fx/fy only accept
        scalars -- the batch path is an optimization for surfaces whose
        callables happen to be numpy-vectorized, not a new requirement on
        how a ParametricSurface may be constructed."""
        if not self._accepts_array_input():
            return np.array([self.project(p, iters=iters) for p in P])

        x, y = P[:, 0].copy(), P[:, 1].copy()
        px, py, pz = P[:, 0], P[:, 1], P[:, 2]
        for _ in range(iters):
            z = self.f(x, y)
            zx, zy = self.fx(x, y), self.fy(x, y)
            rx, ry, rz = x - px, y - py, z - pz
            a = 1.0 + zx * zx + 1e-9
            b = zx * zy
            c = 1.0 + zy * zy + 1e-9
            gx = rx + zx * rz
            gy = ry + zy * rz
            det = a * c - b * b
            dx = -(c * gx - b * gy) / det
            dy = -(-b * gx + a * gy) / det
            x = x + dx
            y = y + dy
        x = np.clip(x, *self.xlim)
        y = np.clip(y, *self.ylim)
        return np.stack([x, y, self.f(x, y)], axis=-1)


def closest_point_on_triangles(P: np.ndarray, A: np.ndarray, B: np.ndarray,
                               C: np.ndarray) -> np.ndarray:
    """Closest point on each triangle (A, B, C) to the matching point in P.

    Vectorized barycentric region test (Ericson, *Real-Time Collision
    Detection* 5.1.5): handles the vertex, edge and face regions exactly,
    so this is a true closest-point query rather than a projection onto
    the triangle's plane that may land outside the triangle.
    All inputs (n, 3); returns (n, 3).
    """
    ab, ac, ap = B - A, C - A, P - A
    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)

    bp = P - B
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)

    cp = P - C
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)

    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-30, 1e-30, denom)

    # interior (face region) by default
    v = vb / denom
    w = vc / denom
    result = A + v[:, None] * ab + w[:, None] * ac

    def _put(mask, pts):
        if mask.any():
            result[mask] = pts[mask]

    # edge AB
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    t = np.divide(d1, d1 - d3, out=np.zeros_like(d1), where=(d1 - d3) != 0)
    _put(m, A + t[:, None] * ab)
    # edge AC
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    t = np.divide(d2, d2 - d6, out=np.zeros_like(d2), where=(d2 - d6) != 0)
    _put(m, A + t[:, None] * ac)
    # edge BC
    den = (d4 - d3) + (d5 - d6)
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = np.divide(d4 - d3, den, out=np.zeros_like(d4), where=den != 0)
    _put(m, B + t[:, None] * (C - B))
    # vertex regions
    _put((d1 <= 0) & (d2 <= 0), A)
    _put((d3 >= 0) & (d4 <= d3), B)
    _put((d6 >= 0) & (d5 <= d6), C)
    return result


class MeshSurface:
    """A target surface given as a triangle mesh rather than z = f(x, y).

    Implements the same `.project()` / `.project_batch()` interface the
    solver already relies on (see ParametricSurface), so nothing
    downstream needs to know the difference -- this is the additive path
    TASKS.md Task 3 asks for, not a change to ParametricSurface.

    `.project()` is a real closest-point query: a KD-tree over triangle
    centroids supplies candidates, then each candidate is solved exactly
    with `closest_point_on_triangles`. The Newton iteration
    ParametricSurface uses only works for analytic height fields and
    cannot be applied to arbitrary geometry.

    `n_candidates` trades accuracy for speed. The centroid nearest to a
    query point does not always belong to the closest triangle -- long
    thin triangles are the usual counterexample -- so several candidates
    are tested. Raise it if `max_projection_gap` (a diagnostic on this
    class) shows disagreement against a brute-force check.
    """

    def __init__(self, V: np.ndarray, triangles: np.ndarray,
                 n_candidates: int = 24):
        from scipy.spatial import cKDTree

        self.V = np.asarray(V, dtype=float)
        self.T = np.asarray(triangles, dtype=np.intp)
        if self.T.ndim != 2 or self.T.shape[1] != 3:
            raise ValueError("triangles must be (t, 3) vertex indices")
        if not len(self.T):
            raise ValueError("MeshSurface needs at least one triangle")
        self.n_candidates = int(n_candidates)

        self._A = self.V[self.T[:, 0]]
        self._B = self.V[self.T[:, 1]]
        self._C = self.V[self.T[:, 2]]
        self._centroids = (self._A + self._B + self._C) / 3.0
        self._tree = cKDTree(self._centroids)

        lo, hi = self.V.min(axis=0), self.V.max(axis=0)
        # present for interface compatibility; the mesh path uses
        # boundary_curve_targets rather than the rectangular-domain logic
        self.xlim = (float(lo[0]), float(hi[0]))
        self.ylim = (float(lo[1]), float(hi[1]))

    def eval(self, x, y):
        raise NotImplementedError(
            "MeshSurface is not a height field, so eval(x, y) is undefined: a "
            "vertical line through (x, y) may miss the surface or cross it "
            "several times. Use project()/project_batch(), and "
            "boundary_curve_targets() for boundary handling.")

    def project(self, p: np.ndarray, iters: int = 0) -> np.ndarray:
        """`iters` is accepted and ignored, so this is interface-compatible
        with ParametricSurface.project; the query here is exact, not
        iterative."""
        return self.project_batch(np.asarray(p, dtype=float)[None, :])[0]

    def project_batch(self, P: np.ndarray) -> np.ndarray:
        P = np.asarray(P, dtype=float)
        if P.ndim != 2 or P.shape[1] != 3:
            raise ValueError("project_batch expects (n, 3) points")
        k = min(self.n_candidates, len(self.T))
        _, idx = self._tree.query(P, k=k)
        idx = np.atleast_2d(idx.T).T if k > 1 else idx.reshape(-1, 1)

        n = len(P)
        best = np.empty((n, 3))
        best_d = np.full(n, np.inf)
        rep = np.repeat(P, 1, axis=0)
        for j in range(idx.shape[1]):
            tri = idx[:, j]
            cand = closest_point_on_triangles(rep, self._A[tri], self._B[tri],
                                              self._C[tri])
            d = np.einsum("ij,ij->i", cand - P, cand - P)
            better = d < best_d
            best_d = np.where(better, d, best_d)
            best[better] = cand[better]
        return best

    def max_projection_gap(self, P: np.ndarray) -> float:
        """Largest distance by which the candidate-limited projection differs
        from a brute-force search over every triangle. A nonzero value means
        `n_candidates` is too low for this mesh. O(len(P) * len(T)) -- a
        diagnostic for tests, not for the solver loop."""
        P = np.asarray(P, dtype=float)
        fast = self.project_batch(P)
        exact = np.empty_like(P)
        for i, p in enumerate(P):
            pts = closest_point_on_triangles(
                np.repeat(p[None, :], len(self.T), axis=0), self._A, self._B, self._C)
            exact[i] = pts[np.argmin(np.einsum("ij,ij->i", pts - p, pts - p))]
        return float(np.linalg.norm(fast - exact, axis=1).max())


def project_batch(surface, P: np.ndarray) -> np.ndarray:
    """Call surface.project_batch if the surface implements the fast path
    (e.g. ParametricSurface above); otherwise fall back to one
    surface.project(p) call per point. This keeps the documented
    .project()/.eval() interface (see pipeline.py's run_pipeline
    docstring, and Task 3's planned MeshSurface) sufficient on its own --
    project_batch is an opt-in speedup, not a new hard requirement on
    every surface implementation."""
    fn = getattr(surface, "project_batch", None)
    if fn is not None:
        return fn(P)
    return np.array([surface.project(p) for p in P])


def saddle_surface(scale=0.35, xlim=(-1.0, 1.0), ylim=(-1.0, 1.0)) -> ParametricSurface:
    """z = scale*sin(pi*x/2)*cos(pi*y/2) -- a genuinely doubly-curved,
    NON-ruled, non-separable surface (anticlastic region in the middle).

    NOTE: quadric saddles like z = a*(x^2 - y^2) are deliberately NOT used
    here. That surface is a hyperbolic paraboloid, a doubly-*ruled*
    quadric -- an axis-aligned grid on it is planar to machine precision
    from the start (this is exactly why hypar shells are used for cheap
    planar-panel cladding in practice). Using it as the solver's stress
    test would silently validate nothing. Any function of the form
    f(x,y) = g(x) + h(y) (separable) or a quadric with a straight-line
    ruling aligned to the sampling grid has the same problem -- avoid
    both when adding test surfaces later."""
    f = lambda x, y: scale * np.sin(np.pi * x / 2) * np.cos(np.pi * y / 2)
    fx = lambda x, y: scale * (np.pi / 2) * np.cos(np.pi * x / 2) * np.cos(np.pi * y / 2)
    fy = lambda x, y: -scale * (np.pi / 2) * np.sin(np.pi * x / 2) * np.sin(np.pi * y / 2)
    return ParametricSurface(f, fx, fy, xlim, ylim)


def dome_surface(scale=0.45, xlim=(-1.0, 1.0), ylim=(-1.0, 1.0)) -> ParametricSurface:
    """z = scale*cos(pi*x/2)*cos(pi*y/2) -- doubly-curved synclastic dome,
    non-separable (product, not sum, of x- and y- profiles) so grid quads
    are genuinely non-planar."""
    f = lambda x, y: scale * np.cos(np.pi * x / 2) * np.cos(np.pi * y / 2)
    fx = lambda x, y: -scale * (np.pi / 2) * np.sin(np.pi * x / 2) * np.cos(np.pi * y / 2)
    fy = lambda x, y: -scale * (np.pi / 2) * np.cos(np.pi * x / 2) * np.sin(np.pi * y / 2)
    return ParametricSurface(f, fx, fy, xlim, ylim)


# ---------------------------------------------------------------------------
# Quad mesh
# ---------------------------------------------------------------------------

@dataclass
class QuadMesh:
    V: np.ndarray            # (n, 3) vertex positions
    F: np.ndarray            # (m, 4) face vertex indices, CCW
    boundary: np.ndarray     # indices of boundary vertices
    feature: np.ndarray      # indices of "feature" vertices (e.g. a crease curve)
    edges: np.ndarray        # (e, 2) unique undirected edges

    def n_vertices(self):
        return self.V.shape[0]

    def n_faces(self):
        return self.F.shape[0]


def build_grid_mesh(surface: ParametricSurface, nu: int = 12, nv: int = 12,
                     feature_row: int | None = None) -> QuadMesh:
    """Regular (nu x nv) quad grid sampled on `surface`. This is the
    'known-compatible topology' used for the Phase-1 milestone.

    feature_row: optional row index (0..nv-1) marked as a feature polyline
    (e.g. a ridge/valley curve the solver must respect), to exercise the
    feature-constraint code path.
    """
    xs = np.linspace(*surface.xlim, nu)
    ys = np.linspace(*surface.ylim, nv)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    V = surface.eval(X, Y).reshape(-1, 3)

    def idx(i, j):
        return i * nv + j

    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append([idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)])
    F = np.array(faces, dtype=int)

    boundary = set()
    for i in range(nu):
        boundary.add(idx(i, 0))
        boundary.add(idx(i, nv - 1))
    for j in range(nv):
        boundary.add(idx(0, j))
        boundary.add(idx(nu - 1, j))
    boundary = np.array(sorted(boundary), dtype=int)

    if feature_row is not None:
        feature = np.array([idx(i, feature_row) for i in range(nu)], dtype=int)
    else:
        feature = np.array([], dtype=int)

    edge_set = set()
    for f in F:
        for k in range(4):
            a, b = f[k], f[(k + 1) % 4]
            edge_set.add((min(a, b), max(a, b)))
    edges = np.array(sorted(edge_set), dtype=int)

    return QuadMesh(V=V, F=F, boundary=boundary, feature=feature, edges=edges)


def vertex_neighbors(mesh: QuadMesh) -> List[List[int]]:
    n = mesh.n_vertices()
    adj = [set() for _ in range(n)]
    for a, b in mesh.edges:
        adj[a].add(b)
        adj[b].add(a)
    return [sorted(s) for s in adj]
