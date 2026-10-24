"""Curve networks from direction fields, on a NURBS chart window.

Given two tangent line fields (as chart coefficients), find scalar
functions phi, psi on the window such that

    d psi (e1) = 0,  d psi (n2) = 1 / h     (family-1 curves = level sets of psi)
    d phi (e2) = 0,  d phi (n1) = 1 / h     (family-2 curves = level sets of phi)

by sparse least squares on a sample grid (n1, n2: unit 3D directions across
the families, so consecutive integer levels are about h apart). The quad
network is the lattice of integer levels; its vertices lie ON the surface.
A fold check (sign of the Jacobian of (phi, psi)) is reported, never hidden.
This is the integration step of Zadravec, Schiftner & Wallner (2010),
without singularities.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.interpolate import LinearNDInterpolator


def _solve_level_function(A, B, NA, NB, du, dv, h, w_density=0.03, w_smooth=1e-3, anchor=0, dirichlet=None):
    """Solve for f on an (m, n) node grid: rows A f_u + B f_v = 0 (along the
    field) and NA f_u + NB f_v = 1/h (across), per cell (arrays (m-1, n-1)).
    Every row is normalised (chart coefficients differ by orders of magnitude
    between u and v), and a small graph Laplacian removes the checkerboard
    null mode of the cell-averaged difference stencil."""
    m, n = A.shape[0] + 1, A.shape[1] + 1
    idx = np.arange(m * n).reshape(m, n)
    c00, c10, c01, c11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    nc = len(c00)

    def rows(a, b, rhs, weight):
        a, b, rhs = a.ravel() / du, b.ravel() / dv, np.broadcast_to(rhs, a.shape).ravel().astype(float)
        nrm = np.maximum(np.hypot(a, b), 1e-300)
        a, b, rhs = a / nrm * weight, b / nrm * weight, rhs / nrm * weight
        r = np.repeat(np.arange(nc), 4)
        cols = np.stack([c00, c10, c01, c11], 1).ravel()
        vals = 0.5 * np.stack([-a - b, a - b, -a + b, a + b], 1).ravel()
        return sp.csr_matrix((vals, (r, cols)), shape=(nc, m * n)), rhs

    M1, r1 = rows(A, B, 0.0, 1.0)
    M2, r2 = rows(NA, NB, 1.0 / h, w_density)
    # graph Laplacian over node-grid edges (scaled like the gradient rows)
    E = np.vstack([np.stack([idx[:-1, :].ravel(), idx[1:, :].ravel()], 1), np.stack([idx[:, :-1].ravel(), idx[:, 1:].ravel()], 1)])
    D = sp.csr_matrix((np.r_[np.ones(len(E)), -np.ones(len(E))], (np.r_[np.arange(len(E)), np.arange(len(E))], np.r_[E[:, 0], E[:, 1]])),
                      shape=(len(E), m * n))
    scale_grad = float(np.median(np.abs(M2.data))) if M2.nnz else 1.0
    M3 = D * (w_smooth * scale_grad)
    if dirichlet is None:
        Mn = sp.csr_matrix(([1.0], ([0], [anchor])), shape=(1, m * n))
        rn = np.zeros(1)
    else:   # nodes held at level 0 (an outline that must be a lattice line)
        nodes = np.asarray(dirichlet, int)
        wd = 10.0 * float(np.max(np.abs(M1.data))) if M1.nnz else 10.0
        Mn = sp.csr_matrix((np.full(len(nodes), wd), (np.arange(len(nodes)), nodes)), shape=(len(nodes), m * n))
        rn = np.zeros(len(nodes))
    M = sp.vstack([M1, M2, M3, Mn], format="csr")
    rhs = np.concatenate([r1, r2, np.zeros(len(E)), rn])
    f = spla.spsolve((M.T @ M).tocsc(), M.T @ rhs)
    return f.reshape(m, n)


def integrate_network(ref, window, field_fn, h, samples=(97, 49), psi_zero_side=None):
    """field_fn(frame, U, W) -> (e1c, e2c): chart coefficient arrays (k, 2) of the
    two line fields at the given points, consistently oriented. Returns a dict
    with phi, psi on the node grid, the node grid itself and fold statistics."""
    u0, u1, v0, v1 = window
    m, n = samples
    U, W = np.meshgrid(np.linspace(u0, u1, m), np.linspace(v0, v1, n), indexing="ij")
    du, dv = (u1 - u0) / (m - 1), (v1 - v0) / (n - 1)
    Uc, Wc = 0.5 * (U[:-1, :-1] + U[1:, 1:]), 0.5 * (W[:-1, :-1] + W[1:, 1:])
    fr = ref.frame(Uc.ravel(), Wc.ravel())
    e1c, e2c = field_fn(fr, Uc.ravel(), Wc.ravel(), shape=Uc.shape)
    # unit 3D directions across each family: the other field, normalised
    def unit3d(c):
        d = c[:, :1] * fr.Su + c[:, 1:] * fr.Sv
        return d / np.linalg.norm(d, axis=1)[:, None]
    t1, t2 = unit3d(e1c), unit3d(e2c)
    n1c = ref.to_chart(fr.Su, fr.Sv, t1)      # crossing family-2 curves: moving along family 1
    n2c = ref.to_chart(fr.Su, fr.Sv, t2)
    shp = Uc.shape
    idx = np.arange(m * n).reshape(m, n)
    psi = _solve_level_function(e1c[:, 0].reshape(shp), e1c[:, 1].reshape(shp),
                                n2c[:, 0].reshape(shp), n2c[:, 1].reshape(shp), du, dv, h,
                                dirichlet=idx[:, 0] if psi_zero_side == "v0" else None)
    phi = _solve_level_function(e2c[:, 0].reshape(shp), e2c[:, 1].reshape(shp),
                                n1c[:, 0].reshape(shp), n1c[:, 1].reshape(shp), du, dv, h)
    # fold check: Jacobian of (phi, psi) w.r.t. (u, v) per cell
    pu = (phi[1:, :-1] - phi[:-1, :-1] + phi[1:, 1:] - phi[:-1, 1:]) / (2 * du)
    pv = (phi[:-1, 1:] - phi[:-1, :-1] + phi[1:, 1:] - phi[1:, :-1]) / (2 * dv)
    su = (psi[1:, :-1] - psi[:-1, :-1] + psi[1:, 1:] - psi[:-1, 1:]) / (2 * du)
    sv = (psi[:-1, 1:] - psi[:-1, :-1] + psi[1:, 1:] - psi[1:, :-1]) / (2 * dv)
    jac = pu * sv - pv * su
    sign = np.sign(np.median(jac))
    folds = float(np.mean(jac * sign <= 0))
    cos_fields = np.abs((t1 * t2).sum(1))
    return dict(U=U, W=W, phi=phi, psi=psi, fold_fraction=folds,
                min_field_angle_deg=float(np.degrees(np.arccos(np.clip(cos_fields.max(), 0, 1)))),
                p05_field_angle_deg=float(np.percentile(np.degrees(np.arccos(np.clip(cos_fields, 0, 1))), 5)))


def extract_lattice(ref, net, psi_zero_side=None):
    """Integer-level lattice of (phi, psi) -> quad mesh ON the surface (mm).
    `psi_zero_side` ('v0' etc.): shift psi so that this window side is the
    level psi = 0, i.e. a family-1 curve runs exactly along it."""
    U, W, phi, psi = net["U"], net["W"], net["phi"].copy(), net["psi"].copy()
    if psi_zero_side == "v0":
        psi[:, 0] = 0.0          # held at level 0 in the solve; remove the residual rounding
    phi -= np.floor(phi.min())
    psi_shift = 0.0 if psi_zero_side else np.floor(psi.min())
    psi -= psi_shift
    pts = np.stack([phi.ravel(), psi.ravel()], 1)
    interp = LinearNDInterpolator(pts, np.stack([U.ravel(), W.ravel()], 1))
    ks = np.arange(np.ceil(phi.min()), np.floor(phi.max()) + 1)
    ls = np.arange(np.ceil(psi.min() - 1e-9), np.floor(psi.max() + 1e-9) + 1)
    K, Lg = np.meshgrid(ks, ls, indexing="ij")
    uv = interp(K.ravel(), Lg.ravel()).reshape(len(ks), len(ls), 2)
    ok = np.isfinite(uv).all(axis=2)
    ids = -np.ones(ok.shape, int)
    ids[ok] = np.arange(ok.sum())
    UV = uv[ok]
    V = ref(UV[:, 0], UV[:, 1])
    F = []
    for a in range(len(ks) - 1):
        for b in range(len(ls) - 1):
            q = [ids[a, b], ids[a + 1, b], ids[a + 1, b + 1], ids[a, b + 1]]
            if min(q) >= 0:
                F.append(q)
    F = np.array(F, dtype=np.intp).reshape(-1, 4)
    used = np.unique(F)
    remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
    on_v0 = np.isclose(UV[used, 1], W.min(), atol=1e-6 * (W.max() - W.min()) + 1e-9)
    return V[used], remap[F], UV[used], np.flatnonzero(on_v0)


def structured_lattice(ref, net, psi_zero_side=None):
    """The integer-level lattice as a STRUCTURED grid: the largest full
    rectangle of lattice points inside the window (so fairness polylines are
    well defined). Returns (V (ni*nj, 3) mm, ni, nj, uv) or None."""
    U, W, phi, psi = net["U"], net["W"], net["phi"].copy(), net["psi"].copy()
    if psi_zero_side == "v0":
        psi[:, 0] = 0.0
    phi -= np.floor(phi.min())
    if not psi_zero_side:
        psi -= np.floor(psi.min())
    interp = LinearNDInterpolator(np.stack([phi.ravel(), psi.ravel()], 1), np.stack([U.ravel(), W.ravel()], 1))
    ks = np.arange(np.ceil(phi.min()), np.floor(phi.max()) + 1)
    ls = np.arange(np.ceil(psi.min() - 1e-9), np.floor(psi.max() + 1e-9) + 1)
    K, Lg = np.meshgrid(ks, ls, indexing="ij")
    uv = interp(K.ravel(), Lg.ravel()).reshape(len(ks), len(ls), 2)
    ok = np.isfinite(uv).all(axis=2)
    # largest all-True rectangle (histogram method)
    best, h = (0, None), np.zeros(ok.shape[1], int)
    for i in range(ok.shape[0]):
        h = np.where(ok[i], h + 1, 0)
        stack = []
        for j in range(len(h) + 1):
            cur = h[j] if j < len(h) else 0
            start = j
            while stack and stack[-1][1] >= cur:
                start, hh = stack.pop()
                area = hh * (j - start)
                if hh >= 2 and j - start >= 2 and area > best[0]:
                    best = (area, (i - hh + 1, i + 1, start, j))
            stack.append((start, cur))
    if best[1] is None:
        return None
    i0, i1, j0, j1 = best[1]
    sub = uv[i0:i1, j0:j1]
    ni, nj = sub.shape[:2]
    UV = sub.reshape(-1, 2)
    return ref(UV[:, 0], UV[:, 1]), ni, nj, UV


# --- curvature-line tracing (streamlines) ---------------------------------------------

def _principal_dir_chart(ref, u, v, family, prev=None):
    """Unit-3D principal direction of `family` (0: closer to S_u at the seed,
    tracked by continuity through `prev`) as chart coefficients."""
    fr = ref.frame(np.atleast_1d(u), np.atleast_1d(v))
    d = np.stack([fr.d1[0], fr.d2[0]])
    if prev is None:
        su = fr.Su[0] / np.linalg.norm(fr.Su[0])
        k = int(np.argmax(np.abs(d @ su))) if family == 0 else int(np.argmin(np.abs(d @ su)))
        t = d[k]
    else:
        k = int(np.argmax(np.abs(d @ prev)))
        t = d[k] * (1 if d[k] @ prev >= 0 else -1)
    c = ref.to_chart(fr.Su, fr.Sv, t[None])[0]
    return t, c


def trace_line(ref, window, uv0, family, ds=150.0, max_len=2.0e5, sign=1.0, across=None):
    """Trace a curvature line from uv0 (RK2 in the chart, ds mm steps in 3D)
    until it leaves the window. `across`: 3D tangent of the transversal the
    seed lies on; the line takes the principal direction most perpendicular to
    it (consistent family labelling; never "closer to S_u" per seed)."""
    u0, u1, v0, v1 = window
    pts = [np.asarray(uv0, float)]
    if across is not None:
        fr = ref.frame(np.atleast_1d(uv0[0]), np.atleast_1d(uv0[1]))
        d = np.stack([fr.d1[0], fr.d2[0]])
        t0 = d[int(np.argmin(np.abs(d @ across)))]
        t_prev, c = _principal_dir_chart(ref, *uv0, family, prev=t0)
    else:
        t_prev, c = _principal_dir_chart(ref, *uv0, family)
    t_prev, c = sign * t_prev, sign * c
    s = 0.0
    while s < max_len:
        p = pts[-1]
        mid = p + 0.5 * ds * c
        t_mid, c_mid = _principal_dir_chart(ref, *mid, family, prev=t_prev)
        q = p + ds * c_mid
        if not (u0 <= q[0] <= u1 and v0 <= q[1] <= v1):
            break
        pts.append(q)
        t_prev, c = _principal_dir_chart(ref, *q, family, prev=t_mid)
        s += ds
    return np.array(pts)


def _through(ref, window, uv0, family, ds, across=None):
    a = trace_line(ref, window, uv0, family, ds, sign=1.0, across=across)
    b = trace_line(ref, window, uv0, family, ds, sign=-1.0, across=across)
    return np.vstack([b[::-1], a[1:]])


def _tangent_at(ref, line, uv):
    P = ref(line[:, 0], line[:, 1])
    k = int(np.argmin(np.linalg.norm(line - uv, axis=1)))
    k = min(max(k, 1), len(line) - 2)
    t = P[k + 1] - P[k - 1]
    return t / np.linalg.norm(t)


def _arc_points(ref, line, h):
    """Points along a chart polyline at 3D arc-length spacing h, both directions from its middle."""
    P = ref(line[:, 0], line[:, 1])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    mid = s[len(s) // 2]
    targets = np.r_[np.arange(mid, s[0] - 1e-9, -h)[::-1], np.arange(mid + h, s[-1] + 1e-9, h)]
    return np.stack([np.interp(targets, s, line[:, 0]), np.interp(targets, s, line[:, 1])], 1)


def _intersect(A, B):
    """First intersection of chart polylines A and B (or None)."""
    for i in range(len(A) - 1):
        p, r = A[i], A[i + 1] - A[i]
        q = B[:-1]; sv = B[1:] - B[:-1]
        den = r[0] * sv[:, 1] - r[1] * sv[:, 0]
        ok = np.abs(den) > 1e-15
        qp = q - p
        t = np.where(ok, (qp[:, 0] * sv[:, 1] - qp[:, 1] * sv[:, 0]) / np.where(ok, den, 1), -1)
        w = np.where(ok, (qp[:, 0] * r[1] - qp[:, 1] * r[0]) / np.where(ok, den, 1), -1)
        hit = np.flatnonzero(ok & (t >= 0) & (t <= 1) & (w >= 0) & (w <= 1))
        if len(hit):
            return p + t[hit[0]] * r
    return None


def traced_principal_grid(ref, window, h, ds=150.0):
    """Structured curvature-line grid: family-1 and family-2 lines seeded at
    spacing h along the two central transversals, intersected pairwise; the
    largest full rectangle of intersections is returned as (V mm, ni, nj, uv)."""
    u0, u1, v0, v1 = window
    c = np.array([0.5 * (u0 + u1), 0.5 * (v0 + v1)])
    l1 = _through(ref, window, c, 0, ds)          # family-1 line through the centre
    t1c = _tangent_at(ref, l1, c)
    l2 = _through(ref, window, c, 1, ds, across=t1c)   # family-2 line: the principal direction across l1
    seeds2 = _arc_points(ref, l1, h)              # family-2 lines cross family 1: seeded along l1
    seeds1 = _arc_points(ref, l2, h)
    fam1 = [_through(ref, window, s, 0, ds, across=_tangent_at(ref, l2, s)) for s in seeds1]
    fam2 = [_through(ref, window, s, 1, ds, across=_tangent_at(ref, l1, s)) for s in seeds2]
    grid = np.full((len(fam2), len(fam1), 2), np.nan)
    for i, b in enumerate(fam2):
        for j, a in enumerate(fam1):
            x = _intersect(a, b)
            if x is not None:
                grid[i, j] = x
    ok = np.isfinite(grid).all(axis=2)
    best, hgt = (0, None), np.zeros(ok.shape[1], int)
    for i in range(ok.shape[0]):
        hgt = np.where(ok[i], hgt + 1, 0)
        stack = []
        for j in range(len(hgt) + 1):
            cur = hgt[j] if j < len(hgt) else 0
            start = j
            while stack and stack[-1][1] >= cur:
                start, hh = stack.pop()
                if hh >= 2 and j - start >= 2 and hh * (j - start) > best[0]:
                    best = (hh * (j - start), (i - hh + 1, i + 1, start, j))
            stack.append((start, cur))
    if best[1] is None:
        return None
    i0, i1, j0, j1 = best[1]
    sub = grid[i0:i1, j0:j1]
    UV = sub.reshape(-1, 2)
    return ref(UV[:, 0], UV[:, 1]), sub.shape[0], sub.shape[1], UV
