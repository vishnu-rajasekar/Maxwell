#!/usr/bin/env python3
"""Increment 15 (INCREMENT_15_ROTATED_TORUS.md): the independent verifier.

Checks a closed quad mesh on the ring torus R = 6 m, r = 2 m against the
verification contract of ROTATED_TORUS_BENCHMARK.md. It imports only NumPy and
SciPy, never facade_copilot, and is meant to be run on meshes read back from
OBJ files, so it shares no code with the solver it checks.

    PY scripts/increment15_verify.py check MESH.obj --input INPUT.obj --cap-ratio 0.25
    PY scripts/increment15_verify.py certificate INPUT.obj --cap-ratio 0.02
    PY scripts/increment15_verify.py describe INPUT.obj

All lengths are metres. h is the median length of the INPUT's unique edges.
"""
from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

VERSION = "increment15-verify-1"
R_MAJOR, R_MINOR = 6.0, 2.0
EPS_FLAT = 1e-10                 # largest corner distance to the best-fit plane / larger diagonal
FIT_RATIO = 0.15                 # two-way sampled departure limit, in h
EDGE_MIN_RATIO = 0.25            # every edge at least this many h
ANGLE_MIN, ANGLE_MAX = 20.0, 160.0
CONTACT_TOL_RATIO = 1e-9         # nonadjacent faces closer than this many h touch
SHARED_ZONE_RATIO = 1e-6         # faces that share a corner or edge may touch only this close (in h) to it
TRIM_FRACTION = 2.0 ** -20       # an edge leaving a shared corner is trimmed by this exact fraction of its length
EPS64 = float(np.finfo(float).eps)
ERR_FACTOR = 1024.0              # rounding allowance on a double-precision contact test, in units of eps
PARALLEL_SIN = 1e-7              # edges closer to parallel than this use the end-to-segment bound below
DEGENERATE_DET = 1e-6            # a segment this close to parallel with a triangle's plane is decided exactly
AREA_MIN_RATIO = 1e-12           # projected face area below this many h^2 is degenerate
CERT_GUARD_RATIO = 1e-8          # numerical guard on the strict certificate inequality, in h
FIT_NEAR_RATIO = 0.005           # a fit maximum this close to the limit is refined
SUBDIVISIONS = (8, 16)
SUBDIVISION_REFINED = 32
TORUS_GRIDS = ((256, 64), (512, 128))
TORUS_GRID_REFINED = (1024, 256)
CHUNK = 1 << 15


# --- reading --------------------------------------------------------------------------------------

def read_obj(path):
    V, F = [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("v "):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("f "):
                F.append([int(x.split("/")[0]) - 1 for x in line.split()[1:]])
    lengths = {len(f) for f in F}
    if lengths != {4}:
        raise ValueError(f"{path}: expected only quads, found face sizes {sorted(lengths)}")
    return np.array(V, dtype=np.float64), np.array(F, dtype=np.int64)


def unique_edges(F):
    e = np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)])
    return np.unique(np.sort(e, axis=1), axis=0)


def median_edge(V, F):
    E = unique_edges(F)
    return float(np.median(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)))


def _dot(a, b):
    return np.einsum("...i,...i->...", a, b)


# --- the torus ------------------------------------------------------------------------------------

def torus_point(u, v):
    u, v = np.asarray(u, float), np.asarray(v, float)
    return np.stack(((R_MAJOR + R_MINOR * np.cos(v)) * np.cos(u),
                     (R_MAJOR + R_MINOR * np.cos(v)) * np.sin(u), R_MINOR * np.sin(v)), axis=-1)


def torus_distance(P):
    """Exact distance from each point to the torus surface."""
    P = np.asarray(P, float)
    rho = np.hypot(P[..., 0], P[..., 1])
    return np.abs(np.hypot(rho - R_MAJOR, P[..., 2]) - R_MINOR)


def outward(P):
    """Unit direction from the torus core circle to each point (the outward normal of the
    torus through that point's nearest surface point)."""
    P = np.asarray(P, float)
    rho = np.hypot(P[..., 0], P[..., 1])
    core = np.stack((R_MAJOR * P[..., 0] / rho, R_MAJOR * P[..., 1] / rho, np.zeros_like(rho)), axis=-1)
    d = P - core
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def torus_parameters(P):
    """(u, v) of each point's nearest torus point."""
    rho = np.hypot(P[..., 0], P[..., 1])
    return np.arctan2(P[..., 1], P[..., 0]), np.arctan2(P[..., 2], rho - R_MAJOR)


# --- topology -------------------------------------------------------------------------------------

def pinched_vertices(F):
    """Vertices whose faces do not form one ring: faces around a vertex are joined when they share an edge
    at that vertex; a closed manifold has exactly one group per vertex. Two groups meeting at one corner
    (a pinch) pass the edge and Euler checks, so this is checked on its own."""
    groups = {}
    for fi, f in enumerate(F.tolist()):
        for k in range(4):
            v = f[k]
            groups.setdefault(v, []).append((fi, f[(k - 1) % 4], f[(k + 1) % 4]))
    pinched = []
    for v, items in groups.items():
        parent = {fi: fi for fi, _, _ in items}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        by_neighbour = {}
        for fi, a, b in items:
            for w in (a, b):
                if w in by_neighbour:
                    ra, rb = find(by_neighbour[w]), find(fi)
                    if ra != rb:
                        parent[ra] = rb
                else:
                    by_neighbour[w] = fi
        if len({find(fi) for fi, _, _ in items}) != 1:
            pinched.append(int(v))
    return sorted(pinched)


def topology(F, F_input=None):
    F = np.asarray(F, np.int64)
    nV_used = len(np.unique(F))
    directed = np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)])
    E = unique_edges(F)
    key = lambda a, b: a * (F.max() + 1) + b
    dkeys, dcounts = np.unique(key(directed[:, 0], directed[:, 1]), return_counts=True)
    ukeys, ucounts = np.unique(key(*np.sort(directed, axis=1).T), return_counts=True)
    repeated_directed = int((dcounts > 1).sum())       # an edge used twice in the same direction
    boundary = int((ucounts == 1).sum())
    nonmanifold = int((ucounts > 2).sum())
    repeated_vertex = int(sum(len(set(f)) != 4 for f in F.tolist()))
    duplicate = len(F) - len({tuple(sorted(f)) for f in F.tolist()})
    # connected pieces through shared edges (union-find on faces)
    parent = list(range(len(F)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    owner = {}
    for fi, f in enumerate(F.tolist()):
        for k in range(4):
            e = tuple(sorted((f[k], f[(k + 1) % 4])))
            if e in owner:
                ra, rb = find(owner[e]), find(fi)
                if ra != rb:
                    parent[ra] = rb
            else:
                owner[e] = fi
    pieces = len({find(i) for i in range(len(F))})
    euler = nV_used - len(E) + len(F)
    pinched = pinched_vertices(F)
    rec = dict(vertices_used=nV_used, faces=len(F), edges=len(E), euler=int(euler), pieces=pieces,
               boundary_edges=boundary, nonmanifold_edges=nonmanifold, same_direction_edges=repeated_directed,
               repeated_vertex_faces=repeated_vertex, duplicate_faces=duplicate, pinched_vertices=pinched)
    ok = (boundary == 0 and nonmanifold == 0 and repeated_directed == 0 and repeated_vertex == 0
          and duplicate == 0 and pieces == 1 and euler == 0 and not pinched)
    if F_input is not None:
        rec["faces_identical_to_input"] = bool(np.array_equal(F, np.asarray(F_input, np.int64)))
        ok = ok and rec["faces_identical_to_input"]
    rec["passed"] = bool(ok)
    return rec


# --- per-face geometry ----------------------------------------------------------------------------

def best_fit(V, F):
    p = V[F]
    c = p.mean(axis=1)
    q = p - c[:, None, :]
    _, s, vt = np.linalg.svd(q)
    return c, vt[:, 2, :], s, q


def newell(V, F):
    p = V[F]
    return sum(np.cross(p[:, k], p[:, (k + 1) % 4]) for k in range(4)) / 2.0


def diagonals(V, F):
    p = V[F]
    return np.maximum(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), np.linalg.norm(p[:, 3] - p[:, 1], axis=1))


def flatness(V, F):
    c, n, _, q = best_fit(V, F)
    d_abs = np.abs(np.einsum("fkj,fj->fk", q, n)).max(axis=1)
    norm = d_abs / diagonals(V, F)
    w = int(np.argmax(norm))
    return dict(normalized_max=float(norm.max()), abs_max_m=float(d_abs.max()), worst_face=w,
                failing_faces=np.flatnonzero(norm > EPS_FLAT).tolist(), passed=bool(norm.max() <= EPS_FLAT))


def orientation(V, F):
    nw = newell(V, F)
    dots = _dot(nw, outward(V[F].mean(axis=1)))
    bad = np.flatnonzero(dots <= 0)
    return dict(flipped_faces=bad.tolist(), passed=bool(len(bad) == 0))


def corner_angles(V, F):
    p = V[F]
    out = np.empty((len(F), 4))
    for k in range(4):
        a, b = p[:, (k - 1) % 4] - p[:, k], p[:, (k + 1) % 4] - p[:, k]
        c = _dot(a, b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1))
        out[:, k] = np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))
    return out


def shape(V, F, h):
    """Convex and nondegenerate in the best-fit plane, corner angles, short edges."""
    p = V[F]
    _, n, _, _ = best_fit(V, F)
    nw = newell(V, F)
    n = np.where((_dot(n, nw) < 0)[:, None], -n, n)        # the plane normal on the face's own winding side
    turns = np.stack([_dot(np.cross(p[:, k] - p[:, (k - 1) % 4], p[:, (k + 1) % 4] - p[:, k]), n)
                      for k in range(4)], axis=1)
    area = np.abs(_dot(nw, n))
    convex = (turns > 0).all(axis=1) & (area > AREA_MIN_RATIO * h * h)
    ang = corner_angles(V, F)
    angle_ok = (ang >= ANGLE_MIN).all(axis=1) & (ang <= ANGLE_MAX).all(axis=1)
    E = unique_edges(F)
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    short = np.flatnonzero(L < EDGE_MIN_RATIO * h)
    return dict(nonconvex_or_degenerate_faces=np.flatnonzero(~convex).tolist(),
                angle_faces=np.flatnonzero(~angle_ok).tolist(), angle_min=float(ang.min()), angle_max=float(ang.max()),
                short_edges=E[short].tolist(), edge_min_over_h=float(L.min() / h), edge_max_over_h=float(L.max() / h),
                passed=bool(convex.all() and angle_ok.all() and len(short) == 0))


# --- distances ------------------------------------------------------------------------------------

def triangles(F):
    """Each quad split along corners 0-2: (0, 1, 2) and (0, 2, 3); triangle t belongs to face t // 2."""
    return np.stack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]], axis=1).reshape(-1, 3)


def closest_point_on_triangle(p, a, b, c):
    """Closest point on triangle abc to p, row by row (Ericson, Real-Time Collision Detection, 5.1.5)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    bp = p - b
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    cp = p - c
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    with np.errstate(divide="ignore", invalid="ignore"):
        t_ab = np.where(d1 - d3 != 0, d1 / (d1 - d3), 0.0)
        t_ac = np.where(d2 - d6 != 0, d2 / (d2 - d6), 0.0)
        t_bc = np.where((d4 - d3) + (d5 - d6) != 0, (d4 - d3) / ((d4 - d3) + (d5 - d6)), 0.0)
        den = va + vb + vc
        v_in = np.where(den != 0, vb / den, 0.0)
        w_in = np.where(den != 0, vc / den, 0.0)
    conds = [(d1 <= 0) & (d2 <= 0), (d3 >= 0) & (d4 <= d3), (vc <= 0) & (d1 >= 0) & (d3 <= 0),
             (d6 >= 0) & (d5 <= d6), (vb <= 0) & (d2 >= 0) & (d6 <= 0),
             (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)]
    choices = [a, b, a + t_ab[:, None] * ab, c, a + t_ac[:, None] * ac, b + t_bc[:, None] * (c - b)]
    out = a + v_in[:, None] * ab + w_in[:, None] * ac
    for cond, ch in zip(reversed(conds), reversed(choices)):    # earlier regions take priority
        out = np.where(cond[:, None], ch, out)
    return out


def point_triangle_distance(p, a, b, c):
    return np.linalg.norm(p - closest_point_on_triangle(p, a, b, c), axis=1)


def _point_segment_closest(x, p, q):
    """Closest point to x on segment pq, row by row (a zero-length segment gives p)."""
    d = q - p
    dd = _dot(d, d)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(dd > 0, np.clip(_dot(x - p, d) / dd, 0.0, 1.0), 0.0)
    return p + t[:, None] * d


def _segment_pair(p1, q1, p2, q2):
    """(c1, c2, distance) for the closest points of segments p1q1 and p2q2, row by row. The candidates are
    the interior solution and the four end-to-segment solutions; the smallest distance wins. The interior
    solution uses cross products, n = d1 x d2, so nearly parallel edges keep their precision (the textbook
    a e - b^2 loses it), and its distance is |r . n| / |n|."""
    d1, d2, r = q1 - p1, q2 - p2, p2 - p1
    n = np.cross(d1, d2)
    nn = _dot(n, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        s = _dot(np.cross(r, d2), n) / nn
        t = _dot(np.cross(r, d1), n) / nn
        inside = (nn > 0) & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
        s, t = np.where(inside, s, 0.0), np.where(inside, t, 0.0)
        d_in = np.where(inside, np.abs(_dot(r, n)) / np.sqrt(np.where(nn > 0, nn, 1.0)), np.inf)
    cands = [(p1 + s[:, None] * d1, p2 + t[:, None] * d2, d_in)]
    for a, b, c1_on_1 in ((p1, (p2, q2), True), (q1, (p2, q2), True), (p2, (p1, q1), False), (q2, (p1, q1), False)):
        c = _point_segment_closest(a, *b)
        c1, c2 = (a, c) if c1_on_1 else (c, a)
        cands.append((c1, c2, np.linalg.norm(c1 - c2, axis=1)))
    D = np.stack([c[2] for c in cands])
    k = np.argmin(D, axis=0)
    rows = np.arange(len(p1))
    C1 = np.stack([c[0] for c in cands])[k, rows]
    C2 = np.stack([c[1] for c in cands])[k, rows]
    return C1, C2, D[k, rows]


def segment_segment_closest(p1, q1, p2, q2):
    """Closest points (c1 on p1q1, c2 on p2q2) between two segments, row by row."""
    c1, c2, _ = _segment_pair(p1, q1, p2, q2)
    return c1, c2


def segment_segment_distance(p1, q1, p2, q2):
    """Distance between segments p1q1 and p2q2, row by row."""
    return _segment_pair(p1, q1, p2, q2)[2]


def segment_triangle_hit(p, q, a, b, c):
    """(hit, t): does segment pq meet triangle abc (Moller-Trumbore, ends and borders included), and where
    (p + t (q - p))? Parallel segments return False; a touching coplanar pair is caught by the distance test
    (faces that share no corner) or by the orientation and shape checks (neighbouring faces)."""
    e1, e2, d = b - a, c - a, q - p
    hv = np.cross(d, e2)
    det = _dot(e1, hv)
    scale = np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.linalg.norm(d, axis=1)
    ok = np.abs(det) > 1e-14 * scale
    with np.errstate(divide="ignore", invalid="ignore"):
        inv = np.where(ok, 1.0 / det, 0.0)
        s = p - a
        u = inv * _dot(s, hv)
        qv = np.cross(s, e1)
        v = inv * _dot(d, qv)
        t = inv * _dot(e2, qv)
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1), t


def segment_hits_triangle(p, q, a, b, c):
    return segment_triangle_hit(p, q, a, b, c)[0]


# --- exact arithmetic, for contact tests too close to call in double precision -----------------------
# Every float is an exact rational, so these decide the stored coordinates exactly.

def _Q(p):
    return tuple(Fraction(float(c)) for c in p)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def exact_point_segment_sq(x, p, q):
    d = _sub(q, p)
    dd = _dot3(d, d)
    t = Fraction(0) if dd == 0 else min(max(_dot3(_sub(x, p), d) / dd, Fraction(0)), Fraction(1))
    w = _sub(x, _add(p, _mul(d, t)))
    return _dot3(w, w)


def exact_segment_segment_sq(p1, q1, p2, q2):
    """Squared distance between two segments: the smaller of the interior stationary point (if it lies in
    both segments) and the four end-to-segment distances, which is exact for a convex quadratic on [0,1]^2."""
    best = min(exact_point_segment_sq(p1, p2, q2), exact_point_segment_sq(q1, p2, q2),
               exact_point_segment_sq(p2, p1, q1), exact_point_segment_sq(q2, p1, q1))
    d1, d2, r = _sub(q1, p1), _sub(q2, p2), _sub(p2, p1)
    n = _cross3(d1, d2)
    nn = _dot3(n, n)
    if nn != 0:
        s_ = _dot3(_cross3(r, d2), n) / nn
        t_ = _dot3(_cross3(r, d1), n) / nn
        if 0 <= s_ <= 1 and 0 <= t_ <= 1:
            w = _sub(_add(p1, _mul(d1, s_)), _add(p2, _mul(d2, t_)))
            best = min(best, _dot3(w, w))
    return best


def exact_point_triangle_sq(x, a, b, c):
    """Squared distance from x to triangle abc (Ericson's regions, in exact arithmetic)."""
    ab, ac = _sub(b, a), _sub(c, a)
    if _dot3(_cross3(ab, ac), _cross3(ab, ac)) == 0:        # a degenerate triangle is its edges
        return min(exact_point_segment_sq(x, a, b), exact_point_segment_sq(x, b, c), exact_point_segment_sq(x, c, a))
    sq = lambda w: _dot3(w, w)
    ap = _sub(x, a)
    d1, d2 = _dot3(ab, ap), _dot3(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return sq(ap)
    bp = _sub(x, b)
    d3, d4 = _dot3(ab, bp), _dot3(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return sq(bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return sq(_sub(x, _add(a, _mul(ab, d1 / (d1 - d3)))))
    cp = _sub(x, c)
    d5, d6 = _dot3(ab, cp), _dot3(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return sq(cp)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return sq(_sub(x, _add(a, _mul(ac, d2 / (d2 - d6)))))
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        return sq(_sub(x, _add(b, _mul(_sub(c, b), (d4 - d3) / ((d4 - d3) + (d5 - d6))))))
    den = va + vb + vc
    return sq(_sub(x, _add(a, _add(_mul(ab, vb / den), _mul(ac, vc / den)))))


def _orient(a, b, c, d):
    return _dot3(_cross3(_sub(b, a), _sub(c, a)), _sub(d, a))


def exact_segment_crossing(p, q, a, b, c):
    """Where segment pq crosses triangle abc (ends and borders included), or None. A segment lying in the
    triangle's plane has no crossing point here; the distance tests decide that case."""
    o1, o2 = _orient(a, b, c, p), _orient(a, b, c, q)
    if (o1 == 0 and o2 == 0) or (o1 > 0 and o2 > 0) or (o1 < 0 and o2 < 0):
        return None
    s1, s2, s3 = _orient(p, q, a, b), _orient(p, q, b, c), _orient(p, q, c, a)
    if (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0):
        return _add(p, _mul(_sub(q, p), o1 / (o1 - o2)))
    return None


def _exact_crossing_away(p, q, a, b, c, S1=None, S2=None, zone2=None):
    """Exact: does segment pq cross triangle abc (away from the segment S1-S2 by more than sqrt(zone2), if
    given)?"""
    hit = exact_segment_crossing(_Q(p), _Q(q), _Q(a), _Q(b), _Q(c))
    if hit is None:
        return False
    return S1 is None or exact_point_segment_sq(hit, _Q(S1), _Q(S2)) > zone2


def _exact_point_tri_within(x, a, b, c, tol2):
    return exact_point_triangle_sq(_Q(x), _Q(a), _Q(b), _Q(c)) <= tol2


def _exact_seg_seg_within(p1, q1, p2, q2, tol2):
    return exact_segment_segment_sq(_Q(p1), _Q(q1), _Q(p2), _Q(q2)) <= tol2


def _exact_trimmed_within(a1, b1, s01, s11, a2, b2, s02, s12, tol2):
    """Exact: are the trimmed edges a1 + [s01, s11](b1 - a1) and a2 + [s02, s12](b2 - a2) within sqrt(tol2)?
    The trimmed ends are rebuilt in exact arithmetic from the original corners."""
    A1, B1, A2, B2 = _Q(a1), _Q(b1), _Q(a2), _Q(b2)
    d1, d2 = _sub(B1, A1), _sub(B2, A2)
    f = lambda x: Fraction(float(x))
    return exact_segment_segment_sq(_add(A1, _mul(d1, f(s01))), _add(A1, _mul(d1, f(s11))),
                                    _add(A2, _mul(d2, f(s02))), _add(A2, _mul(d2, f(s12)))) <= tol2


def _exact_away(x, S1, S2, zone2):
    return exact_point_segment_sq(_Q(x), _Q(S1), _Q(S2)) > zone2


# --- double-precision screens with a rounding allowance --------------------------------------------

def _seg_tri_screen(p, q, a, b, c):
    """(hit, point, uncertain, flat) for segment pq against triangle abc. `point` is where the segment
    meets the triangle's plane (clipped to the segment); `flat` marks a segment nearly in that plane (its
    crossing point is then meaningless); `uncertain` marks those and any crossing too close to an edge, a
    corner or an end to call in double."""
    e1, e2, d = b - a, c - a, q - p
    hv = np.cross(d, e2)
    det = _dot(e1, hv)
    scale = np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.linalg.norm(d, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = np.abs(det) / scale
        inv = np.where(det != 0, 1.0 / det, 0.0)
        s_ = p - a
        u = inv * _dot(s_, hv)
        qv = np.cross(s_, e1)
        v = inv * _dot(d, qv)
        t = inv * _dot(e2, qv)
        margin = 4 * ERR_FACTOR * EPS64 / np.where(rel > 0, rel, 1.0)
    flat = ~(rel > DEGENERATE_DET)
    hit = ~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)
    near = lambda z: np.abs(z) <= margin
    uncertain = flat | ((near(u) | near(v) | near(1 - u - v) | near(t) | near(1 - t))
                        & (u >= -margin) & (v >= -margin) & (u + v <= 1 + margin)
                        & (t >= -margin) & (t <= 1 + margin))
    tc = np.where(np.isfinite(t), np.clip(t, 0.0, 1.0), 0.0)
    return hit, p + tc[:, None] * d, uncertain, flat


def _point_tri_screen(x, a, b, c):
    """(distance, rounding allowance) for point to triangle."""
    d = point_triangle_distance(x, a, b, c)
    ab, ac = b - a, c - a
    per = np.linalg.norm(ab, axis=1) + np.linalg.norm(ac, axis=1) + np.linalg.norm(c - b, axis=1)
    area2 = np.linalg.norm(np.cross(ab, ac), axis=1)
    with np.errstate(divide="ignore"):
        cond = np.where(area2 > 0, 1 + per * per / area2, np.inf)
    return d, ERR_FACTOR * EPS64 * (np.linalg.norm(x - a, axis=1) + per) * cond


def _seg_seg_screen(p1, q1, p2, q2):
    """(distance, rounding allowance) for segment to segment. For edges closer to parallel than PARALLEL_SIN
    the distance used is the smallest end-to-segment distance less 2 (L1 + L2) sin(angle): along nearly
    parallel edges the gap cannot shrink faster than that, so a pair clearly apart by this measure is apart."""
    d1, d2, r = q1 - p1, q2 - p2, p2 - p1
    L1, L2 = np.linalg.norm(d1, axis=1), np.linalg.norm(d2, axis=1)
    nn = np.linalg.norm(np.cross(d1, d2), axis=1)
    base = ERR_FACTOR * EPS64 * (L1 + L2 + np.linalg.norm(r, axis=1))
    ends = np.minimum.reduce([np.linalg.norm(p1 - _point_segment_closest(p1, p2, q2), axis=1),
                              np.linalg.norm(q1 - _point_segment_closest(q1, p2, q2), axis=1),
                              np.linalg.norm(p2 - _point_segment_closest(p2, p1, q1), axis=1),
                              np.linalg.norm(q2 - _point_segment_closest(q2, p1, q1), axis=1)])
    with np.errstate(divide="ignore", invalid="ignore"):
        sin_up = np.where(L1 * L2 > 0, nn / (L1 * L2), 0.0) + ERR_FACTOR * EPS64
        parallel = nn <= PARALLEL_SIN * L1 * L2
        d_full = segment_segment_distance(p1, q1, p2, q2)
        err_full = base * (1 + np.where(nn > 0, L1 * L2 / nn, np.inf))
    d = np.where(parallel, ends, d_full)
    err = np.where(parallel, base + 2 * (L1 + L2) * sin_up, err_full)
    return d, err


def _decide(d, err, tol):
    """(certainly within tol, uncertain) for a distance with its rounding allowance."""
    return d + err <= tol, (d - err <= tol) & (d + err > tol)


def triangle_pair_distance(A, B):
    """Distance between triangles A[i] and B[i] (each (n, 3, 3)) in double precision; 0 if they cross.
    Reported only; contact decisions use the screens and the exact tests."""
    hit = np.zeros(len(A), bool)
    for X, Y in ((A, B), (B, A)):
        for k in range(3):
            hit |= segment_hits_triangle(X[:, k], X[:, (k + 1) % 3], Y[:, 0], Y[:, 1], Y[:, 2])
    d = np.full(len(A), np.inf)
    for X, Y in ((A, B), (B, A)):
        for k in range(3):
            d = np.minimum(d, point_triangle_distance(X[:, k], Y[:, 0], Y[:, 1], Y[:, 2]))
    for i in range(3):
        for j in range(3):
            d = np.minimum(d, segment_segment_distance(A[:, i], A[:, (i + 1) % 3], B[:, j], B[:, (j + 1) % 3]))
    return np.where(hit, 0.0, d)


def _far_contacts(A, B, tol):
    """(contact, exact_count) for triangle pairs from faces sharing no corner: each test is decided in double
    when its rounding allowance allows, otherwise that test alone is redone exactly."""
    sure = np.zeros(len(A), bool)
    tol2 = Fraction(tol) ** 2
    todo = []
    for X, Y in ((A, B), (B, A)):
        for k in range(3):
            p, q = X[:, k], X[:, (k + 1) % 3]
            hit, _, unc, _ = _seg_tri_screen(p, q, Y[:, 0], Y[:, 1], Y[:, 2])
            sure |= hit & ~unc
            todo += [(r, lambda r=r, p=p, q=q, Y=Y: _exact_crossing_away(p[r], q[r], *Y[r]))
                     for r in np.flatnonzero(unc)]
            yes, unc = _decide(*_point_tri_screen(X[:, k], Y[:, 0], Y[:, 1], Y[:, 2]), tol)
            sure |= yes
            todo += [(r, lambda r=r, x=X[:, k], Y=Y: _exact_point_tri_within(x[r], *Y[r], tol2))
                     for r in np.flatnonzero(unc)]
    for i in range(3):
        for j in range(3):
            p1, q1, p2, q2 = A[:, i], A[:, (i + 1) % 3], B[:, j], B[:, (j + 1) % 3]
            yes, unc = _decide(*_seg_seg_screen(p1, q1, p2, q2), tol)
            sure |= yes
            todo += [(r, lambda r=r, p1=p1, q1=q1, p2=p2, q2=q2: _exact_seg_seg_within(p1[r], q1[r], p2[r], q2[r], tol2))
                     for r in np.flatnonzero(unc)]
    n = 0
    for r, test in todo:
        if not sure[r]:
            n += 1
            sure[r] = test()
    return sure, n


def _centroid_radius(Tp):
    c = Tp.mean(axis=1)
    return c, float(np.linalg.norm(Tp - c[:, None, :], axis=2).max())


def _trim(V, i, j, shared):
    """Edge i-j of each row with the exact fraction TRIM_FRACTION of its length cut off at any end that is a
    shared corner: (trimmed start, trimmed end, s0, s1). The trim is a rational fraction of the original edge,
    so the exact check can rebuild it from the original corners."""
    p, q = V[i], V[j]
    s0 = np.where((i[:, None] == shared).any(axis=1), TRIM_FRACTION, 0.0)
    s1 = np.where((j[:, None] == shared).any(axis=1), 1.0 - TRIM_FRACTION, 1.0)
    d = q - p
    return p + s0[:, None] * d, p + s1[:, None] * d, s0, s1


def _neighbour_contacts(V, TA, TB, shared, S1, S2, edge_shared, tol, zone):
    """Triangles TA[i] and TB[i] (vertex indices) come from two different faces that share one corner, or one
    edge that is an indexed edge of both faces (`shared`: the shared corner ids, a corner repeated when there
    is one; S1-S2 the shared part, a point when S1 = S2). Outside a zone of `zone` round the shared part they
    must not touch: (a) no edge of one crosses the other triangle, (b) no unshared corner of one lies within
    tol of the other triangle, (c) no edge of one comes within tol of an edge of the other, where edges
    leaving a shared corner are first trimmed by the exact fraction TRIM_FRACTION of their length (the shared
    edge itself excepted). For convex
    faces this also catches a coplanar overlap: it leaves the shared corner along a direction inside both
    faces, and that ray leaves one face through a corner or an edge of the other. Each test is decided in
    double precision when its rounding allowance allows, otherwise that test alone is redone in exact
    arithmetic. Returns (contact, exact_count)."""
    A, B = V[TA], V[TB]
    dist_shared = lambda P: segment_segment_distance(P, P, S1, S2)
    sure = np.zeros(len(TA), bool)
    tol2, zone2 = Fraction(tol) ** 2, Fraction(zone) ** 2
    todo = []
    for X, Y, IX, IY in ((A, B, TA, TB), (B, A, TB, TA)):
        for k in range(3):
            p, q = X[:, k], X[:, (k + 1) % 3]
            hit, pt, unc, flat = _seg_tri_screen(p, q, Y[:, 0], Y[:, 1], Y[:, 2])                 # (a)
            ds = dist_shared(pt)                         # where the segment meets the plane
            # a segment whose two ends are both corners of the other triangle is one of its edges: it lies in
            # that triangle and cannot cross it (the exact test would say the same)
            own = (IX[:, k:k + 1] == IY).any(axis=1) & (IX[:, (k + 1) % 3:(k + 1) % 3 + 1] == IY).any(axis=1)
            sure |= hit & ~unc & ~own & (ds > 2 * zone)
            redo = ~own & (flat | (unc & (ds > zone / 2)) | (hit & ~unc & (ds > zone / 2) & (ds <= 2 * zone)))
            todo += [(r, lambda r=r, p=p, q=q, Y=Y: _exact_crossing_away(p[r], q[r], *Y[r], S1[r], S2[r], zone2))
                     for r in np.flatnonzero(redo)]
            unshared = ~(IX[:, k:k + 1] == shared).any(axis=1)
            x = X[:, k]
            yes, unc = _decide(*_point_tri_screen(x, Y[:, 0], Y[:, 1], Y[:, 2]), tol)          # (b)
            dc = dist_shared(x)
            sure |= unshared & yes & (dc > 2 * zone)
            redo = unshared & (yes | unc) & (dc > zone / 2) & ~(yes & (dc > 2 * zone))
            todo += [(r, lambda r=r, x=x, Y=Y: _exact_point_tri_within(x[r], *Y[r], tol2)
                      and _exact_away(x[r], S1[r], S2[r], zone2)) for r in np.flatnonzero(redo)]
    for i in range(3):
        for j in range(3):
            ia, ib = TA[:, i], TA[:, (i + 1) % 3]
            ja, jb = TB[:, j], TB[:, (j + 1) % 3]
            same = ((ia == ja) & (ib == jb)) | ((ia == jb) & (ib == ja))
            p1, q1, s01, s11 = _trim(V, ia, ib, shared)
            p2, q2, s02, s12 = _trim(V, ja, jb, shared)
            use = ~(same & edge_shared)
            yes, unc = _decide(*_seg_seg_screen(p1, q1, p2, q2), tol)                         # (c)
            sure |= use & yes
            todo += [(r, lambda r=r, ia=ia, ib=ib, ja=ja, jb=jb, s01=s01, s11=s11, s02=s02, s12=s12:
                      _exact_trimmed_within(V[ia[r]], V[ib[r]], s01[r], s11[r], V[ja[r]], V[jb[r]], s02[r], s12[r], tol2))
                     for r in np.flatnonzero(use & unc)]
    n = 0
    for r, test in todo:
        if not sure[r]:
            n += 1
            sure[r] = test()
    return sure, n


def contacts(V, F, h):
    """Faces that touch where they should not. Two faces sharing no corner must stay more than the contact
    tolerance apart and must not cross. Two different faces may share one corner or one edge that is an
    indexed edge of both; outside a zone of SHARED_ZONE_RATIO h round it they must not touch (crossing,
    overlapping in one plane, or coming within the tolerance at a corner or along an edge). Two shared
    corners that are not an edge of both faces, or more than two, are always wrong. Each test is first done
    in double precision with a rounding allowance; any test too close to call is redone in exact rational
    arithmetic on the stored coordinates. Candidates: triangle centroids within
    2 x (largest centroid-to-corner distance) + tol, which no meeting pair can exceed."""
    T = triangles(F)
    Tp = V[T]
    c, rad = _centroid_radius(Tp)
    tol = CONTACT_TOL_RATIO * h
    pairs = cKDTree(c).query_pairs(2 * rad + tol, output_type="ndarray")
    pairs = pairs[pairs[:, 0] // 2 != pairs[:, 1] // 2]           # a face's own two triangles: shape checks
    fa, fb = pairs[:, 0] // 2, pairs[:, 1] // 2
    eq = F[fa][:, :, None] == F[fb][:, None, :]
    share = eq.any(axis=(1, 2))
    bad = []
    dmin = np.inf
    exact = 0
    far = pairs[~share]
    for s in range(0, len(far), CHUNK):
        pr = far[s:s + CHUNK]
        A, B = Tp[pr[:, 0]], Tp[pr[:, 1]]
        d = triangle_pair_distance(A, B)
        dmin = min(dmin, float(d.min())) if len(d) else dmin
        sure, n_exact = _far_contacts(A, B, tol)
        exact += n_exact
        bad += [tuple(sorted((int(a // 2), int(b // 2)))) for (a, b), x in zip(pr, sure) if x]
    near, near_eq, near_fa, near_fb = pairs[share], eq[share], fa[share], fb[share]
    for s in range(0, len(near), CHUNK):
        pr, e = near[s:s + CHUNK], near_eq[s:s + CHUNK]
        f0, f1 = near_fa[s:s + CHUNK], near_fb[s:s + CHUNK]
        rows, cols = e.any(axis=2), e.any(axis=1)                      # shared corners of face a, of face b
        count = rows.sum(axis=1)
        first = np.argmax(rows, axis=1)
        last = 3 - np.argmax(rows[:, ::-1], axis=1)
        b_first = np.argmax(cols, axis=1)
        b_last = 3 - np.argmax(cols[:, ::-1], axis=1)
        # two shared corners are a shared edge only if they are neighbours in both faces
        edge_shared = (count == 2) & np.isin((last - first) % 4, (1, 3)) & np.isin((b_last - b_first) % 4, (1, 3))
        wrong_share = (count > 2) | ((count == 2) & ~edge_shared)
        shared = np.stack((F[f0, first], F[f0, last]), axis=1)
        S1, S2 = V[shared[:, 0]], V[shared[:, 1]]
        hit, n_exact = _neighbour_contacts(V, T[pr[:, 0]], T[pr[:, 1]], shared, S1, S2, edge_shared, tol,
                                           SHARED_ZONE_RATIO * h)
        exact += n_exact
        hit = wrong_share | hit
        bad += [tuple(sorted((int(a // 2), int(b // 2)))) for (a, b), x in zip(pr, hit) if x]
    bad = sorted(set(bad))
    return dict(face_pairs=[list(p) for p in bad], pairs_checked=int(len(far)), neighbour_pairs_checked=int(len(near)),
                exact_rechecks=exact, nearest_nonadjacent_over_h=None if not np.isfinite(dmin) else dmin / h,
                passed=not bad)


# --- fit to the torus -----------------------------------------------------------------------------

def barycentric(n):
    w = [(i / n, j / n, (n - i - j) / n) for i in range(n + 1) for j in range(n + 1 - i)]
    return np.array(w)


def fit_panels_to_torus(V, F, n):
    """Largest exact distance to the torus over barycentric samples of both triangles of every face."""
    T = triangles(F)
    W = barycentric(n)
    best, where = -1.0, None
    for s in range(0, len(T), 512):
        Tp = V[T[s:s + 512]]
        P = np.einsum("sk,tkj->tsj", W, Tp)
        d = torus_distance(P)
        i = np.unravel_index(int(np.argmax(d)), d.shape)
        if d[i] > best:
            best, where = float(d[i]), int((s + i[0]) // 2)
    return best, where


def fit_torus_to_panels(V, F, nu, nv, keep=None):
    """Largest distance from torus samples on a uniform (u, v) grid to the nearest panel triangle (of the
    whole mesh). keep(u, v) -> bool mask limits the samples to a region (for a local score)."""
    u, v = np.meshgrid(np.arange(nu) * 2 * np.pi / nu, np.arange(nv) * 2 * np.pi / nv, indexing="ij")
    u, v = u.ravel(), v.ravel()
    if keep is not None:
        m = np.asarray(keep(u, v), bool)
        u, v = u[m], v[m]
    S = torus_point(u, v)
    uv = np.column_stack((u, v))
    T = triangles(F)
    Tp = V[T]
    c, rad = _centroid_radius(Tp)
    tree = cKDTree(c)
    d0, _ = tree.query(S)
    best, where = -1.0, None
    for s in range(0, len(S), 4096):
        P = S[s:s + 4096]
        lists = tree.query_ball_point(P, d0[s:s + 4096] + rad + 1e-12)
        rows = np.repeat(np.arange(len(P)), [len(x) for x in lists])
        cols = np.concatenate([np.asarray(x, np.int64) for x in lists])
        d = point_triangle_distance(P[rows], Tp[cols, 0], Tp[cols, 1], Tp[cols, 2])
        m = np.full(len(P), np.inf)
        np.minimum.at(m, rows, d)
        i = int(np.argmax(m))
        if m[i] > best:
            best, where = float(m[i]), [float(x) for x in uv[s + i]]
    return best, where


def fit(V, F, h, refine=True):
    lim = FIT_RATIO * h
    rec = dict(limit_m=lim, panels_to_torus={}, torus_to_panels={})
    for n in SUBDIVISIONS:
        d, f = fit_panels_to_torus(V, F, n)
        rec["panels_to_torus"][str(n)] = dict(max_m=d, max_over_h=d / h, face=f)
    for nu, nv in TORUS_GRIDS:
        d, uv = fit_torus_to_panels(V, F, nu, nv)
        rec["torus_to_panels"][f"{nu}x{nv}"] = dict(max_m=d, max_over_h=d / h, uv=uv)
    finest = [rec["panels_to_torus"][str(SUBDIVISIONS[-1])]["max_m"],
              rec["torus_to_panels"]["%dx%d" % TORUS_GRIDS[-1]]["max_m"]]
    near = any(abs(x - lim) <= FIT_NEAR_RATIO * h for x in finest)
    rec["refined"] = False
    if near and refine:
        d, f = fit_panels_to_torus(V, F, SUBDIVISION_REFINED)
        rec["panels_to_torus"][str(SUBDIVISION_REFINED)] = dict(max_m=d, max_over_h=d / h, face=f)
        d2, uv = fit_torus_to_panels(V, F, *TORUS_GRID_REFINED)
        rec["torus_to_panels"]["%dx%d" % TORUS_GRID_REFINED] = dict(max_m=d2, max_over_h=d2 / h, uv=uv)
        finest = [d, d2]
        rec["refined"] = True
    all_max = max([x["max_m"] for x in rec["panels_to_torus"].values()]
                  + [x["max_m"] for x in rec["torus_to_panels"].values()])
    rec["max_m"], rec["max_over_h"] = all_max, all_max / h
    unresolved = any(abs(x - lim) <= FIT_NEAR_RATIO * h for x in finest)
    rec["unresolved"] = bool(unresolved)
    rec["passed"] = bool(all_max <= lim and not unresolved)
    return rec


# --- movement and the obstruction certificate -------------------------------------------------------

def movement(V, V0, cap):
    d = np.linalg.norm(np.asarray(V) - np.asarray(V0), axis=1)
    i = int(np.argmax(d))
    return dict(max_m=float(d[i]), vertex=i, cap_m=cap, over_cap=np.flatnonzero(d > cap).tolist(),
                passed=bool(d[i] <= cap))


def certificate(V0, F, cap, h):
    """Faces f with r0 > d + eps (D0 + 2 d) + guard: no repair that moves every corner at most d and
    leaves the face flat to eps can exist (ROTATED_TORUS_BENCHMARK.md, contract item 5)."""
    _, _, s, _ = best_fit(V0, F)
    r0 = s[:, 2] / 2.0
    D0 = diagonals(V0, F)
    rhs = cap + EPS_FLAT * (D0 + 2 * cap) + CERT_GUARD_RATIO * h
    margin = r0 - rhs
    faces = np.flatnonzero(margin > 0)
    w = int(np.argmax(margin))
    return dict(cap_m=cap, cap_over_h=cap / h, obstructed=bool(len(faces)), faces=faces.tolist(),
                worst_face=w, worst_margin_m=float(margin[w]), worst_margin_over_h=float(margin[w] / h),
                lower_bound_m=float(r0.max()), lower_bound_over_h=float(r0.max() / h))


# --- layout description ---------------------------------------------------------------------------

def _family_lines(F, first, second):
    """Follow edges corner `first` -> corner `second` of each face; returns the closed vertex chains.
    Each vertex is corner 0 of exactly one face in these lattices."""
    nxt = {}
    for f in F.tolist():
        nxt[f[first]] = f[second]
    seen, lines = set(), []
    for start in sorted(nxt):
        if start in seen:
            continue
        chain, a = [], start
        while a not in seen:
            seen.add(a)
            chain.append(a)
            a = nxt[a]
        lines.append(chain)
    return lines


def _winding(V, chain):
    u, v = torus_parameters(V[chain + chain[:1]])
    du = np.angle(np.exp(1j * np.diff(u)))
    dv = np.angle(np.exp(1j * np.diff(v)))
    return int(round(du.sum() / (2 * np.pi))), int(round(dv.sum() / (2 * np.pi)))


def describe(V, F):
    h = median_edge(V, F)
    rec = dict(h_m=h, vertices=len(V), faces=len(F))
    for name, (a, b) in (("family_1", (0, 1)), ("family_2", (0, 3))):
        e = V[F[:, b]] - V[F[:, a]]
        mid = (V[F[:, b]] + V[F[:, a]]) / 2
        u, v = torus_parameters(mid)
        tu = np.stack((-np.sin(u), np.cos(u), np.zeros_like(u)), axis=1)
        tv = np.stack((-np.sin(v) * np.cos(u), -np.sin(v) * np.sin(u), np.cos(v)), axis=1)
        ang = np.degrees(np.arctan2(_dot(e, tv), _dot(e, tu)))
        lines = _family_lines(F, a, b)
        windings = sorted({_winding(V, ch) for ch in lines})
        L = np.linalg.norm(e, axis=1)
        rec[name] = dict(angle_to_parallel_deg=_stats(ang), length_m=_stats(L), length_over_h=_stats(L / h),
                         closed_lines=len(lines), line_lengths=sorted({len(ch) for ch in lines}),
                         windings_u_v=[list(w) for w in windings])
    ang = corner_angles(V, F)
    # the angle between the two families' forward directions (corner 0 -> 1 and corner 0 -> 3) at every corner:
    # corners 0 and 2 see it directly, corners 1 and 3 see its supplement
    crossing = np.column_stack((ang[:, 0], 180.0 - ang[:, 1], ang[:, 2], 180.0 - ang[:, 3]))
    rec["crossing_angle_deg"] = _stats(crossing.ravel())
    rec["corner_angle_deg"] = _stats(ang.ravel())
    return rec


def _stats(x):
    x = np.asarray(x, float)
    return dict(min=float(x.min()), p5=float(np.percentile(x, 5)), p50=float(np.percentile(x, 50)),
                p95=float(np.percentile(x, 95)), max=float(x.max()))


# --- the whole check ------------------------------------------------------------------------------

def check(V, F, V_input, F_input, cap, h=None, require_flat=True):
    """Every contract item for one mesh against its input. `cap` in metres (None skips movement).
    require_flat=False checks an input as an input: topology, orientation, panel shape and contacts
    are required; flatness, fit and movement are recorded only."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    h = median_edge(V_input, F_input) if h is None else h
    rec = dict(verifier=VERSION, h_m=h)
    rec["topology"] = topology(F, F_input)
    if not rec["topology"]["passed"]:
        rec["passed"] = False
        return rec
    rec["orientation"] = orientation(V, F)
    rec["shape"] = shape(V, F, h)
    rec["contacts"] = contacts(V, F, h)
    rec["flatness"] = flatness(V, F)
    rec["fit"] = fit(V, F, h)
    if cap is not None:
        rec["movement"] = movement(V, V_input, cap)
    parts = ["topology", "orientation", "shape", "contacts"]
    if require_flat:                       # a result; an input only needs measures 1-4 (fit etc. recorded)
        parts += ["fit", "flatness"]
        if cap is not None:
            parts.append("movement")
    rec["failed"] = [p for p in parts if not rec[p]["passed"]]
    rec["passed"] = not rec["failed"]
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("mesh")
    c.add_argument("--input", required=True)
    c.add_argument("--cap-ratio", type=float, required=True, help="movement cap in h")
    c.add_argument("--as-input", action="store_true", help="check an input: flatness and movement not required")
    k = sub.add_parser("certificate")
    k.add_argument("input")
    k.add_argument("--cap-ratio", type=float, required=True)
    d = sub.add_parser("describe")
    d.add_argument("input")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        V, F = read_obj(a.mesh)
        V0, F0 = read_obj(a.input)
        h = median_edge(V0, F0)
        out = check(V, F, V0, F0, a.cap_ratio * h, h, require_flat=not a.as_input)
    elif a.cmd == "certificate":
        V0, F0 = read_obj(a.input)
        h = median_edge(V0, F0)
        out = certificate(V0, F0, a.cap_ratio * h, h)
    else:
        out = describe(*read_obj(a.input))
    json.dump(out, sys.stdout, indent=1)
    print()
    return 0 if out.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())
