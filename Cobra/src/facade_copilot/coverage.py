"""Sampled coverage, perimeter and overlap measures for comparing a candidate
panel mesh with the region it is meant to cover (INCREMENT_09 §B).

Every distance here is an exact point-to-triangle or point-to-segment
distance; only the choice of query points is sampled. A maximum over samples
is therefore a lower bound on the continuous maximum, approaching it as the
sampling step `h` shrinks -- callers report `h` and the change under
refinement, never a certificate.

The rule (one rule, used everywhere; see `coverage`):

    covered     a line through a region point, along the region's normal,
                crosses a panel triangle within `reach` of the point, and that
                triangle is tilted at most 60 degrees from the region there.
                `reach` defaults to the longest panel edge (quad edges, not
                the diagonals used to split quads into triangles).
    departure   how far along that line the nearest such panel sits (flat
                panels on a curved surface sit off it by their sag)
    gap         an uncovered region point; its size is its whole distance to
                the nearest panel
    overhang    a panel point whose nearest region point lies on the region's
                boundary (it is past the edge); its size is its whole
                distance to the region

A mesh area ratio is not coverage: a shrunken mesh and a mesh with a hole can
have the same area but different gaps and perimeters.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .planarize.surface_geometry import closest_point_on_triangles


def _dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def closest_points_on_segments(P, A, B):
    """Closest point on segment (A[i], B[i]) to P[i], row by row."""
    P, A, B = (np.asarray(x, float) for x in (P, A, B))
    d = B - A
    dd = _dot(d, d)
    t = np.where(dd > 0, _dot(P - A, d) / np.where(dd > 0, dd, 1.0), 0.0)
    return A + np.clip(t, 0.0, 1.0)[:, None] * d


class _Nearest:
    """Exact nearest distance from points to a set of primitives (triangles or
    segments). A primitive containing its own centroid, the nearest centroid
    bounds the answer, so only primitives with a centroid within that bound
    plus the largest primitive radius can be closer. Exact for any input; slow
    when a few primitives are much longer than the rest (long slivers widen
    every search), so build region meshes from near-square cells."""

    def __init__(self, prims):
        self.prims = [np.asarray(p, float) for p in prims]
        self.cent = sum(self.prims) / len(self.prims)
        self.rmax = float(max(np.linalg.norm(p - self.cent, axis=1).max() for p in self.prims)) if len(self.cent) else 0.0
        self.tree = cKDTree(self.cent)

    def _closest(self, P, idx):
        if len(self.prims) == 3:
            return closest_point_on_triangles(P, *(p[idx] for p in self.prims))
        return closest_points_on_segments(P, *(p[idx] for p in self.prims))

    def query(self, P, chunk=4096):
        """(distance, closest point, primitive index) for every point."""
        P = np.asarray(P, float)
        dist, idx, cp = np.empty(len(P)), np.empty(len(P), np.intp), np.empty_like(P)
        for s in range(0, len(P), chunk):
            Q = P[s:s + chunk]
            dc, _ = self.tree.query(Q)
            lists = self.tree.query_ball_point(Q, dc + self.rmax * (1 + 1e-9) + 1e-12)
            pi = np.repeat(np.arange(len(Q)), [len(x) for x in lists])
            ti = np.fromiter((t for x in lists for t in x), dtype=np.intp, count=len(pi))
            c = self._closest(Q[pi], ti)
            d = np.linalg.norm(c - Q[pi], axis=1)
            order = np.lexsort((d, pi))                      # per point, nearest first
            first = order[np.r_[True, pi[order][1:] != pi[order][:-1]]]
            dist[s:s + chunk], idx[s:s + chunk], cp[s:s + chunk] = d[first], ti[first], c[first]
        return dist, cp, idx

    def distance(self, P, chunk=4096):
        return self.query(P, chunk)[0]


def triangulate(F):
    """Quads (or triangles) to triangles, quads split along the 0-2 diagonal."""
    F = np.asarray(F, np.intp)
    if F.shape[1] == 3:
        return F
    return np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])


def sample_triangles(V, T, h):
    """Points on every triangle at step <= h. Returns (nodes, node_tri,
    centres, centre_tri, weights): lattice nodes (vertices and edges included;
    used for maxima) and the centres of the n^2 congruent sub-triangles with
    their areas (used for area-weighted fractions), each with the index of
    the triangle it lies on. Each triangle is split into a power-of-two
    number of parts, so halving h only adds nodes: maxima over nodes never
    decrease under refinement."""
    V = np.asarray(V, float)
    T = np.asarray(T, np.intp)
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    L = np.max([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)], axis=0)
    n = 2 ** np.ceil(np.log2(np.maximum(L / h, 1.0))).astype(int)
    area = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
    nodes, cents, wts, ntri, ctri = [], [], [], [], []
    for k in np.unique(n):
        sel = n == k
        tid = np.flatnonzero(sel)
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        keep = i + j <= k
        bu, bv = (i[keep] / k), (j[keep] / k)
        a, b, c = A[sel], B[sel], C[sel]
        nodes.append((a[:, None] + bu[None, :, None] * (b - a)[:, None] + bv[None, :, None] * (c - a)[:, None]).reshape(-1, 3))
        ntri.append(np.repeat(tid, len(bu)))
        # sub-triangle centres: "up" (i, j), (i+1, j), (i, j+1) and "down" (i+1, j), (i, j+1), (i+1, j+1)
        iu, ju = [x.ravel() for x in np.meshgrid(np.arange(k), np.arange(k), indexing="ij")]
        up = iu + ju <= k - 1
        dn = iu + ju <= k - 2
        cu = np.r_[(iu[up] + 1 / 3) / k, (iu[dn] + 2 / 3) / k]
        cv = np.r_[(ju[up] + 1 / 3) / k, (ju[dn] + 2 / 3) / k]
        cents.append((a[:, None] + cu[None, :, None] * (b - a)[:, None] + cv[None, :, None] * (c - a)[:, None]).reshape(-1, 3))
        wts.append(np.repeat(area[sel] / k ** 2, len(cu)))
        ctri.append(np.repeat(tid, len(cu)))
    return np.vstack(nodes), np.concatenate(ntri), np.vstack(cents), np.concatenate(ctri), np.concatenate(wts)


def boundary_edges(F):
    """Edges used by exactly one face (open boundary and hole loops)."""
    F = np.asarray(F, np.intp)
    m = F.shape[1]
    E = np.stack([F, np.roll(F, -1, axis=1)], axis=2).reshape(-1, 2)
    key = np.sort(E, axis=1)
    u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    return key[cnt[inv.ravel()] == 1]


def sample_segments(A, B, h):
    L = np.linalg.norm(B - A, axis=1)
    n = np.maximum(1, np.ceil(L / h).astype(int))
    t = np.concatenate([np.arange(k + 1) / k for k in n])
    rep = np.repeat(np.arange(len(A)), n + 1)
    return A[rep] + t[:, None] * (B - A)[rep]


def _normal_line_hits(P, D, near, reach, max_tilt_deg=60.0, chunk=4096):
    """For each point P[i], the smallest |t| at which the line P[i] + t D[i]
    crosses a triangle of `near` (edges included) with |t| <= reach and the
    triangle's normal within max_tilt_deg of D[i]; inf if none."""
    A, B, C = near.prims
    tn = np.cross(B - A, C - A)
    tn /= np.maximum(np.linalg.norm(tn, axis=1), 1e-300)[:, None]
    cos_max = np.cos(np.radians(max_tilt_deg))
    tmin = np.full(len(P), np.inf)
    for s in range(0, len(P), chunk):
        Q, Dq = P[s:s + chunk], D[s:s + chunk]
        lists = near.tree.query_ball_point(Q, reach + near.rmax * (1 + 1e-9) + 1e-12)
        pi = np.repeat(np.arange(len(Q)), [len(x) for x in lists])
        ti = np.fromiter((t for x in lists for t in x), dtype=np.intp, count=len(pi))
        if not len(pi):
            continue
        d, a = Dq[pi], A[ti]
        e1, e2 = B[ti] - a, C[ti] - a
        pv = np.cross(d, e2)
        det = _dot(e1, pv)
        ok = np.abs(det) > 1e-14 * np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1)
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = Q[pi] - a
        u = _dot(tv, pv) * inv
        qv = np.cross(tv, e1)
        v = _dot(d, qv) * inv
        t = _dot(e2, qv) * inv
        eps = 1e-12
        good = (ok & (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps) & (np.abs(t) <= reach)
                & (np.abs(_dot(tn[ti], d)) >= cos_max))
        best = np.full(len(Q), np.inf)
        np.minimum.at(best, pi[good], np.abs(t[good]))
        tmin[s:s + chunk] = best
    return tmin


def coverage(Vc, Fc, Vr, Fr, h, reach=None):
    """Bidirectional sampled comparison of a candidate mesh (Vc, Fc) with the
    intended region (Vr, Fr), at sampling step h (same units as coordinates).

    - A region point is **covered** when the line through it along the
      region's normal crosses a panel within `reach` (default: the longest
      panel edge) and that panel is tilted at most 60 degrees from the region
      there. The distance along the line to the nearest such panel is its
      **departure** -- flat panels on a curved surface sit off it by their
      sag, which is departure, not a gap.
    - An uncovered region point is a **gap**; its size is its distance to the
      nearest panel.
    - A panel point whose nearest region point lies on the region's boundary
      is **overhang** (past the edge); its size is its distance to the region.

    Holes and trims are whatever the region mesh contains: points are sampled
    only on its triangles, so a trimmed-away area is never "uncovered", and a
    hole in the candidate shows as uncovered region points (its rim is region
    boundary only if the region itself has a hole there)."""
    Fc_ = np.asarray(Fc, np.intp)
    Tc, Tr = triangulate(Fc_), triangulate(Fr)
    Vc, Vr = np.asarray(Vc, float), np.asarray(Vr, float)
    nrm_r = np.cross(Vr[Tr[:, 1]] - Vr[Tr[:, 0]], Vr[Tr[:, 2]] - Vr[Tr[:, 0]])
    nrm_r /= np.maximum(np.linalg.norm(nrm_r, axis=1), 1e-300)[:, None]
    if reach is None:                                   # longest panel edge, not a triangle diagonal
        reach = float(np.linalg.norm(Vc[np.roll(Fc_, -1, axis=1)] - Vc[Fc_], axis=2).max())
    near_r = _Nearest([Vr[Tr[:, k]] for k in range(3)])
    near_c = _Nearest([Vc[Tc[:, k]] for k in range(3)])
    nc, _, cc, _, wc = sample_triangles(Vc, Tc, h)
    nr, nr_t, cr, cr_t, wr = sample_triangles(Vr, Tr, h)
    # region side: covered by a panel along the normal line
    drn = near_c.distance(nr)
    dep_n = _normal_line_hits(nr, nrm_r[nr_t], near_c, reach)
    dep_c = _normal_line_hits(cr, nrm_r[cr_t], near_c, reach)
    cov_n, cov_c = np.isfinite(dep_n), np.isfinite(dep_c)
    # panel side: past the edge when the nearest region point is on the region's boundary
    br = boundary_edges(Fr)
    scale = float(np.linalg.norm(Vr.max(axis=0) - Vr.min(axis=0)))

    def past_edge(P):
        d, q, _ = near_r.query(P)
        if not len(br):
            return d, np.zeros(len(P), bool)
        on_rim = _Nearest([Vr[br[:, 0]], Vr[br[:, 1]]]).distance(q) <= 1e-9 * scale
        return d, on_rim & (d > 1e-9 * scale)

    dcn, out_n = past_edge(nc)
    _, out_c = past_edge(cc)
    gap_n = np.where(cov_n, 0.0, drn)
    ovh_n = np.where(out_n, dcn, 0.0)
    # perimeter: candidate boundary vs region boundary (both include hole loops)
    bc = boundary_edges(Fc_)
    per = dict(candidate_to_region_max=0.0, region_to_candidate_max=0.0)
    if len(bc) and len(br):
        sc = sample_segments(Vc[bc[:, 0]], Vc[bc[:, 1]], h)
        sr = sample_segments(Vr[br[:, 0]], Vr[br[:, 1]], h)
        per = dict(candidate_to_region_max=float(_Nearest([Vr[br[:, 0]], Vr[br[:, 1]]]).distance(sc).max()),
                   region_to_candidate_max=float(_Nearest([Vc[bc[:, 0]], Vc[bc[:, 1]]]).distance(sr).max()))
    covered_area = float(wr[cov_c].sum())
    return dict(
        h=float(h), reach=float(reach), max_tilt_deg=60.0,
        n_samples_candidate=int(len(nc) + len(cc)), n_samples_region=int(len(nr) + len(cr)),
        # maxima over lattice nodes (nested under refinement); fractions and p95 over area-weighted centres
        candidate_to_region_max=float(dcn.max()),
        region_to_candidate_max=float(drn.max()),
        departure_max=float(np.max(np.where(cov_n, dep_n, 0.0))),
        departure_p95=weighted_percentile(dep_c[cov_c], wr[cov_c], 95) if cov_c.any() else None,
        gap_max=float(gap_n.max()),
        overhang_max=float(ovh_n.max()),
        covered_fraction=covered_area / float(wr.sum()),
        uncovered_area=float(wr[~cov_c].sum()),
        overhang_area=float(wc[out_c].sum()),
        # panel area not past the edge beyond the region area it covers: double
        # cover by folds or overlapping sheets (an estimate at this h)
        overlap_area_estimate=float(max(0.0, wc[~out_c].sum() - covered_area)),
        candidate_area=float(wc.sum()), region_area=float(wr.sum()),
        perimeter=per)


def weighted_percentile(values, weights, q):
    """The q-th percentile of `values` when each carries `weights` (here, the
    area a sample point stands for): the smallest value at or below which q%
    of the total weight lies."""
    v = np.asarray(values, float)
    w = np.asarray(weights, float)
    order = np.argsort(v)
    cum = np.cumsum(w[order])
    return float(v[order][np.searchsorted(cum, q / 100.0 * cum[-1], side="left")])


def coverage_refinement(Vc, Fc, Vr, Fr, h0, levels=3, reach=None):
    """coverage() at h0, h0/2, ...; the change between the last two levels is
    the reported sampling sensitivity."""
    rows = [coverage(Vc, Fc, Vr, Fr, h0 / 2 ** k, reach) for k in range(levels)]
    keys = ("candidate_to_region_max", "region_to_candidate_max", "gap_max", "departure_max", "covered_fraction")
    change = {k: abs(rows[-1][k] - rows[-2][k]) for k in keys} if len(rows) > 1 else {}
    return dict(levels=rows, final=rows[-1], change_last_refinement=change)


def _segment_hits_triangle(P0, P1, A, B, C, eps=1e-12):
    """Row-wise: does segment P0-P1 cross triangle ABC (Moller-Trumbore)?
    Coplanar overlaps are not detected."""
    d = P1 - P0
    e1, e2 = B - A, C - A
    pv = np.cross(d, e2)
    det = _dot(e1, pv)
    ok = np.abs(det) > eps * np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.maximum(np.linalg.norm(d, axis=1), 1e-300)
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    tv = P0 - A
    u = _dot(tv, pv) * inv
    qv = np.cross(tv, e1)
    v = _dot(d, qv) * inv
    t = _dot(e2, qv) * inv
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)


def self_intersections(V, F):
    """Pairs of faces sharing no vertex whose triangles cross (edge through
    triangle, either way round). Returns an (k, 2) array of face pairs."""
    V = np.asarray(V, float)
    F = np.asarray(F, np.intp)
    tri_face = np.r_[np.arange(len(F)), np.arange(len(F))] if F.shape[1] == 4 else np.arange(len(F))
    T = triangulate(F)
    P = V[T]
    cen = P.mean(axis=1)
    rad = np.linalg.norm(P - cen[:, None], axis=2).max(axis=1)
    pairs = cKDTree(cen).query_pairs(2 * float(rad.max()) + 1e-12, output_type="ndarray")
    if not len(pairs):
        return np.zeros((0, 2), np.intp)
    i, j = pairs[:, 0], pairs[:, 1]
    fi, fj = tri_face[i], tri_face[j]
    share = np.array([bool(set(F[a]) & set(F[b])) for a, b in zip(fi, fj)])
    close = np.linalg.norm(cen[i] - cen[j], axis=1) <= rad[i] + rad[j]
    i, j = i[~share & close], j[~share & close]
    hit = np.zeros(len(i), bool)
    for s, t in ((i, j), (j, i)):
        for k in range(3):
            hit |= _segment_hits_triangle(P[s, k], P[s, (k + 1) % 3], P[t, 0], P[t, 1], P[t, 2])
    fp = np.sort(np.stack([tri_face[i[hit]], tri_face[j[hit]]], axis=1), axis=1)
    return np.unique(fp, axis=0) if len(fp) else np.zeros((0, 2), np.intp)


def winding_report(V, F, normals):
    """Faces wound with / against reference normals (one per face), by the
    Newell normal. A uniform reversal is a convention; a minority disagreeing
    with the rest is a fold."""
    p = np.asarray(V, float)[np.asarray(F, np.intp)]
    m = p.shape[1]
    newell = sum(np.cross(p[:, k], p[:, (k + 1) % m]) for k in range(m))
    agree = _dot(newell, np.asarray(normals, float)) > 0
    flipped = bool(2 * agree.sum() < len(F))
    return dict(n_faces=int(len(F)), agree_with_reference=int(agree.sum()),
                majority_reversed=flipped,
                disagreeing_with_majority=int(agree.sum()) if flipped else int(len(F) - agree.sum()))


def fixed_corner_conflicts(V, F, fixed_ids, tol=1e-10):
    """Faces whose every corner is fixed but not coplanar: a planarity
    constraint no solver can meet. A sufficient check for contradiction only;
    an empty result does not prove the constraints are compatible."""
    from .planarity import planarity_residuals
    fixed = np.zeros(len(V), bool)
    fixed[np.asarray(fixed_ids, np.intp)] = True
    F = np.asarray(F, np.intp)
    all_fixed = fixed[F].all(axis=1)
    if not all_fixed.any():
        return []
    norm = planarity_residuals(np.asarray(V, float), F[all_fixed])["norm"]
    return [int(f) for f, r in zip(np.flatnonzero(all_fixed), norm) if not r <= tol]
