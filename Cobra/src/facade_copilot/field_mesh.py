"""From a direction field to a panel mesh (Increment 12, P5a): the Python side of the pipeline.

Directional designs the field, integrates it and extracts the mesh (the C++ drivers in
scripts/exploratory/p5a); this module holds every rule around those calls, as frozen in
INCREMENT_12_P5A_FIELD_TO_MESH.md: the triangulation (step 1), the field's constraints (step 2),
the fold count, seam check and stiffening update (step 3), boundary roles, placement and clean-up
(step 4), and the solver's input and set-up checks (step 5). Metres throughout.

Surfaces follow test_surfaces.Surface: S, derivs, normal, project and domain = (u0, u1, v0, v1).
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.spatial import cKDTree

GRID_EDGE = 0.6                 # triangulation edge (m)
LINE_POINTS = 201               # points on each parameter line measured for the grid counts
JITTER = 0.25                   # of the grid spacing
JITTER_SEED = 17
TIE = 1e-12                     # relative: equal diagonals
CLARITY_MIN = 0.05              # triangles below this get no curvature constraint
SIDE_SAMPLES = 2001             # points on each domain side curve
ZERO_AREA = 1e-12               # of the median |A|
SEAM_TOL = 1e-9
ROUNDS = 10                     # stiffening: rounds 0..ROUNDS, weights updated after 0..ROUNDS-1
STIFFEN = 10.0
WEIGHT_CAP = 1e6
TAG_TOL = 1e-9                  # of the triangulation's bounding-box diagonal
ANGLE_MIN_DEG = 30.0
SLIDE_MM = 1.0                  # sliding vertices may sit this far off their curve (gate)


class ParamError(ValueError):
    """Missing, wrongly sized or non-finite parametrisation functions."""


class BoundaryError(ValueError):
    """A mesher vertex or edge that cannot be given one side of the domain."""


class NoCorner(ValueError):
    """A domain corner that is not a vertex of the extracted mesh."""


class SplitError(ValueError):
    """A polygon with no ear to clip."""


class TopologyError(ValueError):
    """A face list that breaks the step-4 connection rules."""


class NoQuads(ValueError):
    """Nothing left for the solver."""


def _unit(a):
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


# --- step 1: the triangulation --------------------------------------------------------------------

@dataclass
class Triangulation:
    V: np.ndarray               # (n, 3) on the surface
    F: np.ndarray               # (m, 3), oriented with the surface normal
    UV: np.ndarray              # (n, 2)
    side: np.ndarray            # (n,) 0: v = v0, 1: u = u1, 2: v = v1, 3: u = u0, -1: interior; corners: -2
    corners: np.ndarray         # the four corner vertices, in the order (u0,v0), (u1,v0), (u1,v1), (u0,v1)
    edge: np.ndarray            # (k, 2) boundary chords, each a pair of vertices along its side
    edge_side: np.ndarray       # (k,) the side of each chord
    nu: int
    nv: int


def line_length(s, fixed, along):
    """3D length of a parameter line as a 201-point polyline. `along` is 'u' or 'v'; `fixed` the other value."""
    u0, u1, v0, v1 = s.domain
    if along == "u":
        P = s.S(np.linspace(u0, u1, LINE_POINTS), np.full(LINE_POINTS, fixed))
    else:
        P = s.S(np.full(LINE_POINTS, fixed), np.linspace(v0, v1, LINE_POINTS))
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def grid_counts(s, h=GRID_EDGE):
    u0, u1, v0, v1 = s.domain
    Lu = np.mean([line_length(s, v, "u") for v in (v0, (v0 + v1) / 2, v1)])
    Lv = np.mean([line_length(s, u, "v") for u in (u0, (u0 + u1) / 2, u1)])
    return int(np.ceil(Lu / h)) + 1, int(np.ceil(Lv / h)) + 1


def triangulation(s, h=GRID_EDGE):
    u0, u1, v0, v1 = s.domain
    nu, nv = grid_counts(s, h)
    du, dv = (u1 - u0) / (nu - 1), (v1 - v0) / (nv - 1)
    U = u0 + du * np.arange(nu)[:, None] * np.ones((1, nv))
    W = v0 + dv * np.arange(nv)[None, :] * np.ones((nu, 1))
    rng = np.random.default_rng(JITTER_SEED)
    for i in range(1, nu - 1):
        for j in range(1, nv - 1):
            d = rng.uniform(-JITTER, JITTER, 2)
            U[i, j] += d[0] * du
            W[i, j] += d[1] * dv
    for i in range(1, nu - 1):                          # v = v0, i increasing
        U[i, 0] += rng.uniform(-JITTER, JITTER) * du
    for j in range(1, nv - 1):                          # u = u1, j increasing
        W[nu - 1, j] += rng.uniform(-JITTER, JITTER) * dv
    for i in range(nu - 2, 0, -1):                      # v = v1, i decreasing
        U[i, nv - 1] += rng.uniform(-JITTER, JITTER) * du
    for j in range(nv - 2, 0, -1):                      # u = u0, j decreasing
        W[0, j] += rng.uniform(-JITTER, JITTER) * dv
    idx = np.arange(nu * nv).reshape(nu, nv)
    UV = np.c_[U.ravel(), W.ravel()]
    V = s.S(UV[:, 0], UV[:, 1])
    a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
    ac, bd = np.linalg.norm(V[c] - V[a], axis=1), np.linalg.norm(V[d] - V[b], axis=1)
    use_bd = bd < ac * (1.0 - TIE)                      # a tie goes to (i, j)-(i+1, j+1)
    T = np.empty((2 * len(a), 3), np.intp)
    T[0::2] = np.where(use_bd[:, None], np.c_[a, b, d], np.c_[a, b, c])
    T[1::2] = np.where(use_bd[:, None], np.c_[b, c, d], np.c_[a, c, d])
    cen = UV[T].mean(axis=1)
    n3 = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = (n3 * s.normal(cen[:, 0], cen[:, 1])).sum(axis=1) < 0
    T[flip] = T[flip][:, ::-1]
    side = np.full(nu * nv, -1)
    side[idx[:, 0]], side[idx[-1, :]], side[idx[:, -1]], side[idx[0, :]] = 0, 1, 2, 3
    corners = np.array([idx[0, 0], idx[-1, 0], idx[-1, -1], idx[0, -1]])
    side[corners] = -2
    runs = [idx[:, 0], idx[-1, :], idx[:, -1], idx[0, :]]
    edge = np.vstack([np.c_[r[:-1], r[1:]] for r in runs])
    edge_side = np.concatenate([np.full(len(r) - 1, k) for k, r in enumerate(runs)])
    return Triangulation(V, T, UV, side, corners, edge, edge_side, nu, nv)


def side_values(s, k):
    """The fixed parameter's index and value, and the running parameter's range, of domain side k."""
    u0, u1, v0, v1 = s.domain
    return {0: (1, v0, u0, u1), 1: (0, u1, v0, v1), 2: (1, v1, u0, u1), 3: (0, u0, v0, v1)}[k]


def side_uv(s, k, run):
    axis, value, _, _ = side_values(s, k)
    run = np.asarray(run, float)
    return np.c_[np.full(len(run), value), run] if axis == 0 else np.c_[run, np.full(len(run), value)]


def side_curve(s, k, n=SIDE_SAMPLES):
    """Domain side k mapped by S at n uniform values of its running parameter (metres)."""
    _, _, a, b = side_values(s, k)
    uv = side_uv(s, k, np.linspace(a, b, n))
    return s.S(uv[:, 0], uv[:, 1])


def poly_nearest(P, poly):
    """Nearest point on a polyline: the rule of increment10b_p1b.poly_nearest (lowest segment on a tie)."""
    A, B = poly[:-1], poly[1:]
    D = B - A
    L = np.linalg.norm(D, axis=1)
    t = np.clip(np.einsum("psk,sk->ps", P[:, None, :] - A[None], D) / (L ** 2)[None], 0.0, 1.0)
    C = A[None] + t[..., None] * D[None]
    k = np.argmin(np.linalg.norm(C - P[:, None, :], axis=2), axis=1)
    r = np.arange(len(P))
    return C[r, k], D[k] / L[k][:, None], np.r_[0.0, np.cumsum(L)][k] + t[r, k] * L[k]


# --- step 2: the field's constraints ----------------------------------------------------------------

def principal(s, u, v):
    """Principal curvatures and unit 3D directions at (u, v). The roof supplies its NURBS frame."""
    if hasattr(s, "principal"):
        return s.principal(u, v)
    Su, Sv, Suu, Suv, Svv = s.derivs(u, v)
    N = _unit(np.cross(Su, Sv))
    II = np.stack([np.stack([(Suu * N).sum(1), (Suv * N).sum(1)], -1),
                   np.stack([(Suv * N).sum(1), (Svv * N).sum(1)], -1)], -2)
    t1 = _unit(Su)
    t2 = np.cross(N, t1)
    B = np.stack([np.stack([(Su * t1).sum(1), (Su * t2).sum(1)], -1),
                  np.stack([(Sv * t1).sum(1), (Sv * t2).sum(1)], -1)], -2)
    Bi = np.linalg.inv(B)
    w, Q = np.linalg.eigh(np.einsum("nij,njk,nlk->nil", Bi, II, Bi))
    return (w[:, 0], w[:, 1], Q[:, 0, 0, None] * t1 + Q[:, 1, 0, None] * t2,
            Q[:, 0, 1, None] * t1 + Q[:, 1, 1, None] * t2)


def _in_plane(d, n):
    return _unit(d - (d * n).sum(axis=1, keepdims=True) * n)


def clarity(k1, k2):
    den = np.abs(k1) + np.abs(k2)
    return np.divide(np.abs(k1 - k2), den, out=np.zeros_like(den, dtype=float), where=den > 0)


def constraints(s, tri, kind):
    """(faces, vectors, weights) for the field. kind: K (the known net), C (curvature), B (C plus the sides).
    The sphere band's curvature directions are undefined everywhere, so its C case uses K's constraints."""
    if kind not in ("K", "C", "B"):
        raise ValueError(f"unknown field kind {kind}")
    T = tri.F
    cen = tri.UV[T].mean(axis=1)
    n = _unit(np.cross(tri.V[T[:, 1]] - tri.V[T[:, 0]], tri.V[T[:, 2]] - tri.V[T[:, 0]]))
    ids = np.arange(len(T))
    if kind == "K" or getattr(s, "id", "") == "T3":
        Su, Sv = s.derivs(cen[:, 0], cen[:, 1])[:2]
        vecs = [(ids, _in_plane(Su, n), np.ones(len(T))), (ids, _in_plane(Sv, n), np.ones(len(T)))]
    else:
        k1, k2, d1, d2 = principal(s, cen[:, 0], cen[:, 1])
        a = clarity(k1, k2)
        m = a >= CLARITY_MIN
        vecs = [(ids[m], _in_plane(d1[m], n[m]), a[m] ** 2), (ids[m], _in_plane(d2[m], n[m]), a[m] ** 2)]
    if kind == "B":
        vside = np.where(tri.side >= 0, tri.side, -1)
        corner_sides = {tri.corners[0]: (3, 0), tri.corners[1]: (0, 1), tri.corners[2]: (1, 2), tri.corners[3]: (2, 3)}
        centroid = tri.V[T].mean(axis=1)
        for k in range(4):
            touched = (vside[T] == k).any(axis=1) | np.array([any(k in corner_sides.get(v, ()) for v in t) for t in T])
            f = ids[touched]
            if not len(f):
                continue
            _, tang, _ = poly_nearest(centroid[f], side_curve(s, k))
            t_in = _in_plane(tang, n[f])
            vecs += [(f, t_in, np.ones(len(f))), (f, np.cross(n[f], t_in), np.ones(len(f)))]
    return np.concatenate([v[0] for v in vecs]), np.vstack([v[1] for v in vecs]), np.concatenate([v[2] for v in vecs])


# --- step 3: folds, seams, stiffening ----------------------------------------------------------------

def fold_count(corners):
    """corners: (m, 6), the (u, v) values at each triangle's three corners. The field's vectors are anticlockwise
    about the surface normal, so a correct map has positive area; the orientation is never taken from the data."""
    c = np.asarray(corners, float)
    if c.ndim != 2 or c.shape[1] != 6 or len(c) == 0:
        raise ParamError(f"expected (m, 6) corner functions, got {c.shape}")
    if not np.isfinite(c).all():
        raise ParamError("non-finite corner functions")
    A = 0.5 * ((c[:, 2] - c[:, 0]) * (c[:, 5] - c[:, 1]) - (c[:, 3] - c[:, 1]) * (c[:, 4] - c[:, 0]))
    folded = A < 0
    zero = ~folded & (A <= ZERO_AREA * np.median(np.abs(A)))
    return dict(area=A, folded=np.flatnonzero(folded), zero_area=np.flatnonzero(zero),
                score=int(folded.sum() + zero.sum()))


_QUARTERS = [np.array([[1, 0], [0, 1]]), np.array([[0, -1], [1, 0]]), np.array([[-1, 0], [0, -1]]), np.array([[0, 1], [-1, 0]])]


def interior_edges(F):
    """Each interior edge as (vertex a, vertex b, face f, face g)."""
    F = np.asarray(F, np.intp)
    faces = np.repeat(np.arange(len(F)), 3)
    e = np.stack([F, np.roll(F, -1, axis=1)], 2).reshape(-1, 2)
    key = np.sort(e, axis=1)
    order = np.lexsort((key[:, 1], key[:, 0]))
    key, faces = key[order], faces[order]
    same = (key[1:] == key[:-1]).all(axis=1)
    return np.c_[key[:-1][same], faces[:-1][same], faces[1:][same]]


def seam_check(F, corners, tol=SEAM_TOL):
    """Across every interior edge the two triangles' (u, v) must agree up to a quarter turn and one whole-number
    shift. Returns the edges (a, b, f, g) that fail."""
    F = np.asarray(F, np.intp)
    c = np.asarray(corners, float).reshape(-1, 3, 2)
    E = interior_edges(F)
    if not len(E):
        return E

    def at(face, vert):
        pos = np.argmax(F[face] == vert[:, None], axis=1)
        return c[face, pos]

    a_f, b_f, a_g, b_g = at(E[:, 2], E[:, 0]), at(E[:, 2], E[:, 1]), at(E[:, 3], E[:, 0]), at(E[:, 3], E[:, 1])
    good = np.zeros(len(E), bool)
    for R in _QUARTERS:
        t = a_g - a_f @ R.T
        same = np.abs(b_g - b_f @ R.T - t).max(axis=1) <= tol
        whole = np.abs(t - np.round(t)).max(axis=1) <= tol
        good |= same & whole
    return E[~good]


def affected_edges(F, face_edges, bad):
    """Edges of every folded or zero-area triangle and of every triangle sharing a vertex with one (no repeats)."""
    F = np.asarray(F, np.intp)
    bad = np.asarray(bad, np.intp)
    if not len(bad):
        return np.zeros(0, np.intp)
    verts = np.zeros(F.max() + 1, bool)
    verts[F[bad].ravel()] = True
    return np.unique(np.asarray(face_edges, np.intp)[verts[F].any(axis=1)].ravel())


def next_weights(w, F, face_edges, bad):
    out = np.array(w, float)
    e = affected_edges(F, face_edges, bad)
    out[e] = np.minimum(out[e] * STIFFEN, WEIGHT_CAP)
    return out


# --- step 4: boundary roles, placement, clean-up ------------------------------------------------------

@dataclass
class Tags:
    side: np.ndarray            # (n,) the vertex's side, -1 interior, -2 corner
    corner: np.ndarray          # (n,) index into the domain corners, -1 otherwise
    run: np.ndarray             # (n,) running parameter on the side (NaN otherwise)


CORNER_SIDES = ((3, 0), (0, 1), (1, 2), (2, 3))     # the two sides at each domain corner


def _segment_distance(P, A, B):
    D = B - A
    t = np.clip(np.einsum("pk,sk->ps", P, D) - np.einsum("sk,sk->s", A, D)[None], 0.0, None) / (D * D).sum(axis=1)[None]
    t = np.minimum(t, 1.0)
    C = A[None] + t[..., None] * D[None]
    return np.linalg.norm(C - P[:, None, :], axis=2), t


def tag_boundary(s, tri, Vm):
    """Boundary roles from the step-1 chords, before anything moves off them."""
    Vm = np.asarray(Vm, float)
    delta = TAG_TOL * float(np.linalg.norm(tri.V.max(axis=0) - tri.V.min(axis=0)))
    side = np.full(len(Vm), -1)
    corner = np.full(len(Vm), -1)
    run = np.full(len(Vm), np.nan)
    dc = np.linalg.norm(Vm[:, None, :] - tri.V[tri.corners][None], axis=2)
    for c in range(4):
        hit = np.flatnonzero(dc[:, c] <= delta)
        if len(hit) > 1:
            raise BoundaryError(f"{len(hit)} mesh vertices at domain corner {c}")
        if len(hit):
            side[hit], corner[hit] = -2, c
    rest = np.flatnonzero(side == -1)
    if len(rest):
        A, B = tri.V[tri.edge[:, 0]], tri.V[tri.edge[:, 1]]
        d, t = _segment_distance(Vm[rest], A, B)
        for r, v in enumerate(rest):
            near = np.flatnonzero(d[r] <= delta)
            if not len(near):
                continue
            sides = set(tri.edge_side[near].tolist())
            if len(sides) > 1:
                raise BoundaryError(f"mesh vertex {v} is on sides {sorted(sides)} and is not a corner")
            e = near[0]
            k = int(tri.edge_side[e])
            axis = 1 - side_values(s, k)[0]            # index of the running parameter in UV
            p, q = tri.UV[tri.edge[e], axis]
            side[v], run[v] = k, p + t[r, e] * (q - p)
    return Tags(side, corner, run)


def vertex_sides(tags, v):
    if tags.corner[v] >= 0:
        return set(CORNER_SIDES[tags.corner[v]])
    return {int(tags.side[v])} if tags.side[v] >= 0 else set()


def boundary_edges(faces):
    """Edges used by exactly one face (as sorted pairs)."""
    count = {}
    for f in faces:
        for a, b in zip(f, list(f[1:]) + [f[0]]):
            k = (min(a, b), max(a, b))
            count[k] = count.get(k, 0) + 1
    return sorted(k for k, n in count.items() if n == 1)


def restore_corners(s, tri, Vm, faces, tags):
    """A fixed response to one boundary pattern: for corners 0, 1, 2, 3 in turn, a missing corner with exactly one
    open edge joining its two sides gets a new vertex at the corner and the triangle (edge, corner), wound against
    the edge's face. Two or more such edges: BoundaryError. None: left for check_boundary (NoCorner). The test reads
    only the boundary's shape, so it does not establish why the corner is missing; whatever the cause, the unchanged
    checks then judge the result. Returns (positions, faces, tags, the corners restored)."""
    Vm, faces = np.array(Vm, float), [list(f) for f in faces]
    restored = []
    direction = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            direction[(min(a, b), max(a, b))] = (a, b)
    open_edges = boundary_edges(faces)                      # the mesher's own open edges, before any addition
    for c in range(4):
        if c in tags.corner[tags.corner >= 0]:
            continue
        pair = set(CORNER_SIDES[c])
        found = [k for k in open_edges if {int(tags.side[k[0]]), int(tags.side[k[1]])} == pair]
        if len(found) > 1:
            raise BoundaryError(f"{len(found)} open edges could close domain corner {c}")
        if found:
            a, b = direction[found[0]]
            new = len(Vm)
            Vm = np.vstack([Vm, tri.V[tri.corners[c]]])
            tags = Tags(np.r_[tags.side, -2], np.r_[tags.corner, c], np.r_[tags.run, np.nan])
            faces.append([b, a, new])
            restored.append(c)
    return Vm, faces, tags, restored


def check_boundary(tags, faces):
    """Every open edge must lie along one side, and all four corners must be mesh vertices."""
    if set(tags.corner[tags.corner >= 0].tolist()) != {0, 1, 2, 3}:
        missing = sorted({0, 1, 2, 3} - set(tags.corner[tags.corner >= 0].tolist()))
        raise NoCorner(f"domain corners {missing} are not mesh vertices")
    for a, b in boundary_edges(faces):
        if not vertex_sides(tags, a) & vertex_sides(tags, b):
            raise BoundaryError(f"open edge ({a}, {b}) does not lie along one side")


def _approx_uv(tri, P):
    """(u, v) of points on the step-1 triangles, by barycentric interpolation on the nearest of a few triangles."""
    cen = tri.V[tri.F].mean(axis=1)
    _, near = cKDTree(cen).query(P, k=min(16, len(cen)))
    near = np.atleast_2d(near)
    out = np.empty((len(P), 2))
    for i, (p, ids) in enumerate(zip(P, near)):
        best, bestd = None, np.inf
        for f in ids:
            a, b, c = tri.V[tri.F[f]]
            m = np.c_[b - a, c - a]
            w = np.linalg.lstsq(m, p - a, rcond=None)[0]
            bary = np.r_[1 - w.sum(), w]
            d = np.linalg.norm(p - (a + m @ w)) + np.maximum(-bary, 0).sum() * np.linalg.norm(b - a)
            if d < bestd:
                best, bestd = tri.UV[tri.F[f]].T @ bary, d
        out[i] = best
    return out


def place(s, tri, Vm, tags):
    """Corners at S of the domain corner, side vertices on their own side, the rest on the closest surface point.
    Returns (positions, UV). An interior vertex's UV is approximate and for reporting only: read off a nearby step-1
    triangle before the projection, and used by no gate."""
    Vm = np.asarray(Vm, float)
    P = np.empty_like(Vm)
    UV = np.empty((len(Vm), 2))
    for c in range(4):
        v = np.flatnonzero(tags.corner == c)
        UV[v] = tri.UV[tri.corners[c]]
    for k in range(4):
        v = np.flatnonzero(tags.side == k)
        UV[v] = side_uv(s, k, tags.run[v])
    tagged = tags.side != -1
    if tagged.any():
        P[tagged] = s.S(UV[tagged, 0], UV[tagged, 1])
    inner = np.flatnonzero(~tagged)
    if len(inner):
        P[inner] = s.project(Vm[inner])[0]
        UV[inner] = _approx_uv(tri, Vm[inner])
    return P, UV


def best_fit_normal(P):
    """Unit normal of the polygon's orthogonal least-squares plane (as planarity.py defines the best-fit plane),
    oriented so the polygon runs anticlockwise, with the plane's first axis and centre. None when the plane is not
    well defined: a straight polygon (second singular value below 1e-12 of the first), or a winding with no sign."""
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    _, S, Vt = np.linalg.svd(P - c, full_matrices=True)
    wind = np.cross(P - c, np.roll(P - c, -1, axis=0)).sum(axis=0)
    n = Vt[2]
    if S[1] <= 1e-12 * S[0] or wind @ n == 0:
        return None
    return (n if wind @ n > 0 else -n), Vt[0], c


def best_fit_2d(P):
    """Coordinates of polygon points in their best-fit plane, anticlockwise. NaNs when there is no plane, so every
    later floating test fails safe."""
    P = np.asarray(P, float)
    fit = best_fit_normal(P)
    if fit is None:
        return np.full((len(P), 2), np.nan)
    n, x, c = fit
    y = np.cross(n, x)
    return np.c_[(P - c) @ x, (P - c) @ y]


def _exact(v):
    return [Fraction(float(x)) for x in v]


def _orient(a, b, c, n):
    """The turn a -> b -> c seen along the plane normal n, in exact arithmetic on the stored numbers: n . ((b-a) x (c-a)).
    This is the 2D cross product in the best-fit plane with no rounding, so its sign needs no tolerance."""
    u = [q - p for p, q in zip(a, b)]
    v = [q - p for p, q in zip(a, c)]
    return (n[0] * (u[1] * v[2] - u[2] * v[1]) + n[1] * (u[2] * v[0] - u[0] * v[2]) + n[2] * (u[0] * v[1] - u[1] * v[0]))


def _cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _inside(p, a, b, c, n):
    """p in the triangle a, b, c or exactly on its boundary."""
    return _orient(a, b, p, n) >= 0 and _orient(b, c, p, n) >= 0 and _orient(c, a, p, n) >= 0


def ear_clip(face, V):
    """A polygon (with more than three sides) as triangles: start at the lowest vertex number, take the first ear
    going round, repeat. An ear must turn positively with no other vertex in it or on its boundary, so a vertex lying
    on a straight run of the polygon blocks the ear that would leave it stranded; the last three vertices are held to
    the same turn test. These tests are exact on the stored coordinates, with no tolerance: a shallow ear is an ear."""
    face = list(face)
    start = int(np.argmin(face))
    poly = face[start:] + face[:start]
    fit = best_fit_normal(np.asarray(V)[poly])
    if fit is None:
        raise SplitError(f"face {face} has no best-fit plane")
    n = _exact(fit[0])
    Q = {v: _exact(np.asarray(V)[v]) for v in poly}
    out = []
    while len(poly) > 3:
        for i in range(len(poly)):
            a, b, c = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
            if not _orient(Q[a], Q[b], Q[c], n) > 0:
                continue
            if any(_inside(Q[w], Q[a], Q[b], Q[c], n) for w in poly if w not in (a, b, c)):
                continue
            out.append([a, b, c])
            poly.pop(i)
            break
        else:
            raise SplitError(f"no ear to clip in face {face}")
    if not _orient(Q[poly[0]], Q[poly[1]], Q[poly[2]], n) > 0:
        raise SplitError(f"the last triangle of face {face} has no area")
    out.append(poly)
    return out


def quad_breaks(quad, V, limits):
    """The panel limits a quad breaks at the start (empty: it stays a quad)."""
    p = np.asarray(V)[list(quad)]
    e = np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)
    why = []
    if e.min() < limits["edge_min"] or e.max() > limits["edge_max"]:
        why.append("edge")
    a, b = np.roll(p, 1, axis=0) - p, np.roll(p, -1, axis=0) - p
    ang = np.degrees(np.arccos(np.clip((a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)), -1, 1)))
    if ang.min() < ANGLE_MIN_DEG:
        why.append("angle")
    if e.max() > limits["aspect_max"] * e.min():
        why.append("aspect")
    q = best_fit_2d(p)
    if not (_cross2(np.roll(q, -1, axis=0) - q, np.roll(q, -2, axis=0) - np.roll(q, -1, axis=0)) > 0).all():
        why.append("not convex")
    return why


def split_quad(quad, V):
    """Two triangles along the shorter diagonal; on a tie, the diagonal from the lowest-numbered vertex."""
    a, b, c, d = quad
    V = np.asarray(V)
    ac, bd = np.linalg.norm(V[c] - V[a]), np.linalg.norm(V[d] - V[b])
    if abs(ac - bd) <= TIE * max(ac, bd):
        use_ac = min(a, c) < min(b, d)
    else:
        use_ac = ac < bd
    return [[a, b, c], [a, c, d]] if use_ac else [[a, b, d], [b, c, d]]


def clean_faces(faces, V, limits):
    """Steps 4.4 and 4.5. Returns (quads, triangles, origin of each quad, origin of each triangle, counts)."""
    quads, tris, oq, ot = [], [], [], []
    counts = dict(ear_triangles=0, split_quads={})
    for i, f in enumerate(faces):
        f = [int(x) for x in f]
        if len(f) == 3:
            tris.append(f); ot.append(i)
        elif len(f) == 4:
            why = quad_breaks(f, V, limits)
            if why:
                for r in why:
                    counts["split_quads"][r] = counts["split_quads"].get(r, 0) + 1
                for t in split_quad(f, V):
                    tris.append(t); ot.append(i)
            else:
                quads.append(f); oq.append(i)
        elif len(f) > 4:
            for t in ear_clip(f, V):
                tris.append(t); ot.append(i)
                counts["ear_triangles"] += 1
        else:
            raise TopologyError(f"face {i} has {len(f)} sides")
    return quads, tris, oq, ot, counts


def check_topology(s, quads, tris, V):
    """Three or four distinct vertices, no repeated face, each edge used at most twice, facing the surface normal."""
    faces = [list(f) for f in quads] + [list(f) for f in tris]
    seen, edges = set(), {}
    V = np.asarray(V)
    for f in faces:
        if len(set(f)) != len(f) or len(f) not in (3, 4):
            raise TopologyError(f"bad face {f}")
        key = tuple(sorted(f))
        if key in seen:
            raise TopologyError(f"repeated face {f}")
        seen.add(key)
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            edges[k] = edges.get(k, 0) + 1
            if edges[k] > 2:
                raise TopologyError(f"edge {k} is used by more than two faces")
    cen = np.array([V[f].mean(axis=0) for f in faces])
    Ns = s.project(cen)[1]
    for f, ns in zip(faces, Ns):
        p = V[f]
        if np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0) @ ns <= 0:
            raise TopologyError(f"face {f} does not face the surface normal")
    if not quads:
        raise NoQuads("no quad remains after clean-up")


def irregular_vertices(faces, tags):
    """Interior vertices by number of faces, for the counts."""
    deg = {}
    for f in faces:
        for v in f:
            deg[int(v)] = deg.get(int(v), 0) + 1
    out = {}
    for v, d in deg.items():
        if tags.side[v] == -1 and d != 4:
            out[str(d)] = out.get(str(d), 0) + 1
    return out


# --- step 5: the solver's input --------------------------------------------------------------------

def compact(V, quads, tris, tags, UV):
    """Unused vertices removed; numbering by first use, quads first. Returns (V, quads, tris, tags, UV, old ids)."""
    order, new = [], {}
    for f in list(quads) + list(tris):
        for v in f:
            if v not in new:
                new[v] = len(order)
                order.append(v)
    old = np.array(order, np.intp)
    return (np.asarray(V)[old], np.array([[new[v] for v in f] for f in quads], np.intp).reshape(-1, 4),
            np.array([[new[v] for v in f] for f in tris], np.intp).reshape(-1, 3),
            Tags(tags.side[old], tags.corner[old], tags.run[old]), np.asarray(UV)[old], old)


def fixed_and_sliding(n, quads, tags):
    """Fixed: the corners and every vertex no quad uses. Sliding: every other side vertex, by side."""
    in_quad = np.zeros(n, bool)
    if len(quads):
        in_quad[np.asarray(quads).ravel()] = True
    fixed = np.flatnonzero((tags.corner >= 0) | ~in_quad)
    sliding = np.flatnonzero((tags.side >= 0) & in_quad)
    return fixed, sliding, tags.side[sliding]


def side_order(tags, k):
    """Side k's vertices in order of their running parameter, corner to corner, with the side's two corners."""
    v = np.flatnonzero(tags.side == k)
    v = v[np.argsort(tags.run[v])]
    at = [c for c in range(4) if k in CORNER_SIDES[c]]         # the two corners of side k, start first
    first, last = {0: (0, 1), 1: (1, 2), 2: (3, 2), 3: (0, 3)}[k]
    assert set((first, last)) == set(at)
    return np.r_[np.flatnonzero(tags.corner == first), v, np.flatnonzero(tags.corner == last)].astype(np.intp)


def chains(quads, tris, tags):
    """Quad-edge chains through interior vertices with exactly four faces, all quads, taking the opposite edge. A
    chain starts at its lowest-numbered end; a closed chain at its lowest vertex toward its lower neighbour, and it
    repeats its first two vertices so both closing triples are included. Fewer than three vertices: dropped."""
    faces_at, around = {}, {}
    for f in quads:
        for i, v in enumerate(f):
            faces_at[v] = faces_at.get(v, 0) + 1
            around.setdefault(v, {})[f[i - 1]] = f[(i + 1) % 4]     # going round v: previous neighbour -> next
    for f in tris:
        for v in f:
            faces_at[v] = faces_at.get(v, 0) + 100                  # any triangle disqualifies the vertex
    opposite = {}
    for v, ring in around.items():
        if faces_at[v] != 4 or tags.side[v] != -1 or len(ring) != 4:
            continue
        a = next(iter(ring))
        cycle = [a]
        while ring.get(cycle[-1]) is not None and ring[cycle[-1]] != a and len(cycle) < 5:
            cycle.append(ring[cycle[-1]])
        if len(cycle) == 4 and ring.get(cycle[-1]) == a:
            opposite[v] = {cycle[i]: cycle[(i + 2) % 4] for i in range(4)}
    edges = sorted({(min(a, b), max(a, b)) for f in quads for a, b in zip(f, list(f[1:]) + [f[0]])})
    seen, out = set(), []

    def walk(prev, here):
        path = []
        while here in opposite and prev in opposite[here]:
            nxt = opposite[here][prev]
            if (min(here, nxt), max(here, nxt)) in seen:
                return path, True
            seen.add((min(here, nxt), max(here, nxt)))
            path.append(nxt)
            prev, here = here, nxt
        return path, False

    for a, b in edges:
        if (a, b) in seen:
            continue
        seen.add((a, b))
        fwd, closed = walk(a, b)
        if closed:
            loop = [a, b] + fwd[:-1] if fwd and fwd[-1] == a else [a, b] + fwd
            s0 = int(np.argmin(loop))
            loop = loop[s0:] + loop[:s0]
            if loop[1] > loop[-1]:
                loop = [loop[0]] + loop[:0:-1]
            out.append(loop + loop[:2])
            continue
        back, _ = walk(b, a)
        path = back[::-1] + [a, b] + fwd
        if path[0] > path[-1]:
            path = path[::-1]
        if len(path) >= 3:
            out.append(path)
    return sorted(out, key=lambda p: (p[0], p[1]))


def setup_checks(V, quads, tris, tags, fixed, curves_m, e_min, flat_ok):
    """Necessary conditions only: a failure proves the set-up impossible, a pass proves nothing. Returns reasons."""
    why = []
    is_fixed = np.zeros(len(V), bool)
    is_fixed[fixed] = True
    quad_edges = {(min(a, b), max(a, b)) for f in quads for a, b in zip(f, list(f[1:]) + [f[0]])}
    for k in range(4):
        order = side_order(tags, k)
        pos = poly_nearest(np.asarray(V)[order], curves_m[k])[2]
        marks = np.flatnonzero(is_fixed[order])
        for i, j in zip(marks[:-1], marks[1:]):
            m = sum((min(a, b), max(a, b)) in quad_edges for a, b in zip(order[i:j], order[i + 1:j + 1]))
            inside = j - i - 1
            if m * e_min > (pos[j] - pos[i]) + 2 * inside * SLIDE_MM * 1e-3:
                why.append(f"side {k}: {m} quad edges of at least {e_min:.4f} m cannot fit in {pos[j] - pos[i]:.4f} m "
                           f"between fixed vertices {int(order[i])} and {int(order[j])}")
    for q in quads:
        if is_fixed[list(q)].all() and not flat_ok(q):
            why.append(f"quad {list(q)} has four fixed vertices and is not flat")
    return why


def faces_as_triangles(quads, tris):
    """The coverage adapter: each quad split along (v0, v2), triangles kept, with a map back to the faces."""
    T, origin = [], []
    for i, q in enumerate(quads):
        T += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        origin += [i, i]
    for i, t in enumerate(tris):
        T.append(list(t))
        origin.append(len(quads) + i)
    return np.array(T, np.intp).reshape(-1, 3), np.array(origin, np.intp)


def own_edges(quads, tris):
    """Unique edges of the panels themselves (no adapter diagonals), as sorted pairs."""
    E = {(min(a, b), max(a, b)) for f in list(quads) + list(tris) for a, b in zip(f, list(f[1:]) + [f[0]])}
    return np.array(sorted(E), np.intp).reshape(-1, 2)
