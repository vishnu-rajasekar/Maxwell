"""Numerical planarity: the independent acceptance metric and a finisher
that drives a quad mesh to it.

Metric (EXPLORE_CONTRACT.md §1). For each quad panel, with corners p_k:

    c      = mean(p_k)                       centred coordinates q_k = p_k - c
    n      = right singular vector of [q_k] with the smallest singular value
             (the orthogonal least-squares best-fit plane)
    d_abs  = max_k |n . q_k|                 absolute residual, model length
    L      = max(|p2 - p0|, |p3 - p1|)       local scale: the longer diagonal
    d_norm = d_abs / L                       normalized residual

It shares no code with any solver, uses no solver variables (normals,
auxiliary lengths) and is evaluated on the geometry actually exported.
Centring before the SVD keeps the residual independent of where the model
sits in world coordinates, apart from the rounding of the coordinates
themselves (see tests/test_planarity.py).

Finisher (`planarize_exact`): sequential quadratic programming with
planarity as a HARD constraint. Each step solves

    min_y  1/2 |A y - b|^2   s.t.  J P y = -c(x)

where c is one scale-free coplanarity function per quad, P maps the free
degrees of freedom to vertex displacements (interior: 3; glide boundary:
1 along the outline tangent; fixed: 0) and the objective combines

  * point-to-plane distance to the reference surface (stay on the design),
  * smoothness of the displacement from the seed (no flattening bias: the
    seed's own shape, not a flat plate, is the zero-energy state),
  * a small damping towards the current iterate.

The step is limited to a trust radius; near convergence the iteration is
Newton on the constraints and converges quadratically, to residuals at the
rounding level of double precision. The finisher only proposes geometry;
acceptance is decided separately by `planarity_residuals` and the shape
gates.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


# --- the independent metric ---------------------------------------------------

# Acceptance tolerance on the normalized residual (EXPLORE_CONTRACT.md §2).
# The metric's rounding floor is ~eps * |x|max / L (tests/test_planarity.py),
# so the tolerance is valid only while |x|max / L <= MAX_COORD_RATIO; beyond
# that the model must be recentred before acceptance is claimed.
PLANARITY_TOL_NORM = 1e-10
MAX_COORD_RATIO = 1e5


def coordinate_ratio(V, F) -> float:
    """max |coordinate| / smallest panel scale: what sets the rounding floor."""
    V = np.asarray(V, dtype=np.float64)
    p = V[np.asarray(F, dtype=np.intp)]
    L = np.maximum(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), np.linalg.norm(p[:, 3] - p[:, 1], axis=1))
    return float(np.abs(V).max() / max(L.min(), 1e-300))

def planarity_residuals(V, F) -> dict:
    """Per-panel absolute and normalized best-fit-plane residuals (quads)."""
    V = np.asarray(V, dtype=np.float64)
    F = np.asarray(F, dtype=np.intp)
    if F.ndim != 2 or F.shape[1] != 4:
        raise ValueError("planarity_residuals expects quad faces (n, 4)")
    p = V[F]
    c = p.mean(axis=1)
    q = p - c[:, None, :]
    n = np.linalg.svd(q)[2][:, 2, :]
    d_abs = np.abs(np.einsum("ikj,ij->ik", q, n)).max(axis=1)
    L = np.maximum(np.linalg.norm(p[:, 2] - p[:, 0], axis=1),
                   np.linalg.norm(p[:, 3] - p[:, 1], axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        d_norm = np.where(L > 0, d_abs / L, np.inf)
    return dict(abs=d_abs, norm=d_norm, scale=L,
                abs_max=float(d_abs.max()), norm_max=float(d_norm.max()))


# --- constraint ------------------------------------------------------------------

def _coplanarity(V, F, scale):
    """c_f = det[p1-p0, p2-p0, p3-p0] / L_f^3 (L_f held fixed per step) and its
    Jacobian with respect to all vertex coordinates."""
    p = V[F]
    a, b, cc = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]
    s = scale ** 3
    r = np.einsum("ij,ij->i", a, np.cross(b, cc)) / s
    g1, g2, g3 = np.cross(b, cc), np.cross(cc, a), np.cross(a, b)
    G = np.stack([-(g1 + g2 + g3), g1, g2, g3], axis=1) / s[:, None, None]
    rows = np.repeat(np.arange(len(F)), 12)
    cols = (3 * F[:, :, None] + np.arange(3)).reshape(-1)
    J = sp.csr_matrix((G.reshape(-1), (rows, cols)), shape=(len(F), 3 * len(V)))
    return r, J


# --- boundary handling --------------------------------------------------------------

def _closest_on_segments(P, segs):
    P0, D = segs[:, 0], segs[:, 1] - segs[:, 0]
    den = np.maximum(np.einsum("ij,ij->i", D, D), 1e-300)
    t = np.clip(np.einsum("bsj,sj->bs", P[:, None, :] - P0[None], D) / den, 0, 1)
    proj = P0[None] + t[:, :, None] * D[None]
    d2 = np.einsum("bsj,bsj->bs", proj - P[:, None], proj - P[:, None])
    k = d2.argmin(axis=1)
    return proj[np.arange(len(P)), k], D[k] / np.sqrt(den[k])[:, None]


def smooth_outline_segments(V, boundary_loop, corners, samples_per_edge=32):
    """Glide path: a cubic spline through the boundary vertices of each side
    (corner to corner), sampled densely. Gliding on the raw polyline makes the
    constraint non-smooth at every vertex (the tangent flips across kinks),
    which stalls Newton; the spline passes through every original boundary
    vertex, so the seed lies on it exactly."""
    from scipy.interpolate import CubicSpline
    loop = list(map(int, boundary_loop))
    cs = [i for i, v in enumerate(loop) if v in set(map(int, corners))]
    if len(cs) < 2:
        cs = [0, len(loop) // 2]
    segs = []
    for a, b in zip(cs, cs[1:] + [cs[0] + len(loop)]):
        idx = [loop[i % len(loop)] for i in range(a, b + 1)]
        P = V[idx]
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        if len(P) < 3:
            Q = P
        else:
            spl = CubicSpline(t, P, bc_type="natural")
            Q = spl(np.linspace(0, t[-1], (len(P) - 1) * samples_per_edge + 1))
        segs.append(np.stack([Q[:-1], Q[1:]], axis=1))
    return np.concatenate(segs)


def outline_corners(V, boundary_loop, angle_deg=30.0):
    """Boundary vertices where the outline turns by more than `angle_deg`:
    they stay fixed under `glide` so the outline keeps its corners."""
    loop = np.asarray(boundary_loop, dtype=np.intp)
    P = V[loop]
    a = P - np.roll(P, 1, axis=0)
    b = np.roll(P, -1, axis=0) - P
    cos = np.einsum("ij,ij->i", a, b) / np.maximum(
        np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-300)
    return loop[cos < np.cos(np.radians(angle_deg))]


# --- the finisher ----------------------------------------------------------------------

@dataclass
class ExactPlanarityConfig:
    boundary_mode: str = "glide"         # glide | fixed
    w_surface: float = 1.0               # point-to-plane distance to the reference
    w_smooth: float = 1.0                # smoothness of the displacement from the seed
    w_damp: float = 1e-3                 # damping towards the current iterate
    trust_radius: float = 0.2            # max vertex step per iteration (model units)
    max_iters: int = 400
    tol_norm: float = 1e-12              # stop: normalized residual (metric above)
    stall_iters: int = 60                # stop: no progress for this many iterations
    reduction: float = 1.0               # per-step target: c -> (1 - reduction) c; <1 = gradual
    newton_below: float = 1e-6           # full Newton steps once norm_max is below this


@dataclass
class ExactPlanarityResult:
    V: np.ndarray
    converged: bool
    iterations: int
    stop_reason: str
    history: list = field(default_factory=list)   # (iteration, norm_max, max_step)


def _uniform_laplacian(nV, edges):
    E = np.asarray(edges, dtype=np.intp)
    W = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])),
                      shape=(nV, nV)).tocsr()
    deg = np.asarray(W.sum(axis=1)).ravel()
    L = sp.diags(deg) - W
    return sp.kron(L, sp.identity(3), format="csr")


def planarize_exact(V_seed, F, edges, boundary_loop, surface, boundary_segments,
                    config: Optional[ExactPlanarityConfig] = None,
                    fixed_extra=None, progress: Optional[Callable] = None,
                    cancel: Optional[Callable[[], bool]] = None) -> ExactPlanarityResult:
    cfg = config or ExactPlanarityConfig()
    if cfg.boundary_mode not in ("glide", "fixed"):
        raise ValueError("boundary_mode must be glide or fixed")
    V_seed = np.asarray(V_seed, dtype=np.float64)
    F = np.asarray(F, dtype=np.intp)
    nV = len(V_seed)
    loop = np.asarray(boundary_loop, dtype=np.intp)
    segs = np.asarray(boundary_segments, dtype=np.float64)
    fixed = set()
    glide = set()
    if cfg.boundary_mode == "fixed":
        fixed.update(map(int, loop))
    else:
        corner_list = outline_corners(V_seed, loop)
        corners = set(map(int, corner_list))
        fixed.update(corners)
        segs = smooth_outline_segments(V_seed, loop, corner_list)
        glide.update(int(v) for v in loop if int(v) not in corners)
    if fixed_extra is not None:
        fixed.update(map(int, fixed_extra))
        glide.difference_update(fixed)
    interior = [v for v in range(nV) if v not in fixed and v not in glide]
    glide = sorted(glide)

    Lap = _uniform_laplacian(nV, edges)
    lap_seed = Lap @ V_seed.ravel()
    # face scale from the seed, held fixed: the constraint stays scale-free
    p0 = V_seed[F]
    scale = np.maximum(np.linalg.norm(p0[:, 2] - p0[:, 0], axis=1),
                       np.linalg.norm(p0[:, 3] - p0[:, 1], axis=1))

    T = surface._centroids  # triangle normals of the reference, for point-to-plane
    tri_n = np.cross(surface._B - surface._A, surface._C - surface._A)
    tri_n /= np.maximum(np.linalg.norm(tri_n, axis=1), 1e-300)[:, None]

    V = V_seed.copy()
    hist = []
    best, stall = np.inf, 0
    reason = "max_iters"
    it = 0
    for it in range(1, cfg.max_iters + 1):
        if cancel is not None and cancel():
            reason = "cancelled"
            break
        # basis P: interior xyz, glide tangent
        rows, cols, vals = [], [], []
        k = 0
        for v in interior:
            for c in range(3):
                rows.append(3 * v + c); cols.append(k); vals.append(1.0); k += 1
        if glide:
            _, tang = _closest_on_segments(V[glide], segs)
            for v, t in zip(glide, tang):
                for c in range(3):
                    rows.append(3 * v + c); cols.append(k); vals.append(float(t[c]))
                k += 1
        P = sp.csr_matrix((vals, (rows, cols)), shape=(3 * nV, k))

        r, J = _coplanarity(V, F, scale)
        JP = (J @ P).tocsr()
        x = V.ravel()
        # objective rows
        tgt = surface.project_batch(V)
        _, tri = surface._tree.query(tgt)
        nrm = tri_n[tri]
        S = sp.csr_matrix((nrm.ravel(), (np.repeat(np.arange(nV), 3), np.arange(3 * nV))),
                          shape=(nV, 3 * nV))
        s_rhs = -np.einsum("ij,ij->i", V - tgt, nrm)
        Aobj = sp.vstack([np.sqrt(cfg.w_surface) * S @ P,
                          np.sqrt(cfg.w_smooth) * Lap @ P,
                          np.sqrt(cfg.w_damp) * sp.identity(3 * nV, format="csr") @ P], format="csr")
        bobj = np.concatenate([np.sqrt(cfg.w_surface) * s_rhs,
                               np.sqrt(cfg.w_smooth) * (lap_seed - Lap @ x),
                               np.zeros(3 * nV)])
        H = (Aobj.T @ Aobj).tocsc()
        g = Aobj.T @ bobj
        m = JP.shape[0]
        KKT = sp.bmat([[H, JP.T], [JP, None]], format="csc")
        cur = planarity_residuals(V, F)["norm_max"]
        frac = 1.0 if cur < cfg.newton_below else cfg.reduction
        sol = spla.spsolve(KKT, np.concatenate([g, -frac * r]))
        if not np.isfinite(sol).all():
            reason = "singular step"
            break
        dx = P @ sol[:k]
        step = np.linalg.norm(dx.reshape(-1, 3), axis=1).max()
        if step > cfg.trust_radius:
            dx *= cfg.trust_radius / step
            step = cfg.trust_radius
        V = (x + dx).reshape(-1, 3)
        if glide:   # stay exactly on the outline
            V[glide] = _closest_on_segments(V[glide], segs)[0]
        res = planarity_residuals(V, F)["norm_max"]
        hist.append((it, res, float(step)))
        if progress is not None:
            progress(it, res, float(step))
        if res < cfg.tol_norm:
            reason = "converged"
            break
        if res < best * 0.999:
            best, stall = res, 0
        else:
            stall += 1
            if stall >= cfg.stall_iters:
                reason = "stalled"
                break
    return ExactPlanarityResult(V, reason == "converged", it, reason, hist)


# --- validity-preserving finisher (Increment 05) ------------------------------------
#
# `planarize_exact` above has no in-solve protection for panel shape and
# returns its last iterate; on unsuitable starts it collapses panels
# (INCREMENT_05_METHOD_VALIDATION.md, correction 1). `planarize_safe` keeps
# the same KKT step (planarity as a hard linearised constraint) and adds:
#
#   * guard rows: edges shorter than `guard_margin * edge_min` and corners
#     outside [angle_min + 10, 180 - angle_min - 10] degrees are pulled back
#     towards the admissible range inside the step's objective;
#   * a validity-preserving line search: a step (halved up to 10 times) is
#     accepted only if EVERY panel stays valid (finite, convex, same
#     orientation as the seed, edges >= edge_min, corners in range) and the
#     planarity residual does not increase;
#   * the iterate therefore never leaves the valid set, so the result is the
#     best valid state reached. When no step can be accepted the solve stops
#     as `blocked` and reports the panels whose constraints block it.
#
# The seed must itself be valid; an invalid seed is reported, not repaired.

@dataclass
class SafeConfig(ExactPlanarityConfig):
    # Gradual planarity (Tang-style homotopy) lets surface attraction act before
    # planarity locks the mesh; selected on the G1 controls (INCREMENT_05, G1 run 3):
    # 15%-perturbed controls return within 0.7% of a spacing instead of 4-8%.
    reduction: float = 0.1
    w_smooth: float = 0.1
    max_iters: int = 600
    edge_min: Optional[float] = None       # model units; default 0.5 x shortest seed edge
    angle_min_deg: float = 30.0
    w_guard: float = 100.0
    guard_margin: float = 1.25
    max_backtracks: int = 10
    max_blocked: int = 12
    smooth_decay: float = 0.85         # displacement smoothness fades, as Tang's fairness does: anchored
    smooth_floor: float = 1e-3         # to the seed, a fixed weight would preserve a noisy seed's noise
    settle_step: float = 1e-4          # polish once planarity < newton_below AND steps < settle_step x median diagonal
    phase_a_max: int = 80              # ... or after this many attraction iterations
    nonmonotone_window: int = 10       # accept a VALID step if planarity <= slack x max of the last accepted values
    nonmonotone_slack: float = 1.05


def shape_state(V, F, Nref, edge_min, angle_min_deg):
    """Per-panel validity under the shape limits, plus the failing reason counts."""
    p = np.asarray(V, float)[F]
    finite = np.isfinite(p).all(axis=(1, 2))
    a = np.roll(p, 1, axis=1) - p
    b = np.roll(p, -1, axis=1) - p
    la, lb = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2)
    cosang = np.einsum("ikj,ikj->ik", a, b) / np.maximum(la * lb, 1e-300)
    ang = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
    turn = np.einsum("ikj,ij->ik", np.cross(-a, b), Nref)       # corner turn sign vs the seed normal
    convex = (turn > 0).all(axis=1)
    edges = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2)
    short = edges.min(axis=1) >= edge_min
    angles = (ang.min(axis=1) >= angle_min_deg) & (ang.max(axis=1) <= 180.0 - angle_min_deg)
    ok = finite & convex & short & angles
    return ok, dict(nonfinite=int((~finite).sum()), nonconvex_or_flipped=int((~convex).sum()),
                    short_edge=int((~short).sum()), corner_angle=int((~angles).sum()))


def _guard_rows(V, F, E, edge_min, angle_min_deg, margin):
    """Linearised guard rows (G dx = h) for near-active edge and angle limits."""
    rows, cols, vals, rhs = [], [], [], []
    r = 0
    d = V[E[:, 1]] - V[E[:, 0]]
    ln = np.linalg.norm(d, axis=1)
    for k in np.flatnonzero(ln < margin * edge_min):
        g = d[k] / max(ln[k], 1e-300)
        for c in range(3):
            rows += [r, r]; cols += [3 * E[k, 1] + c, 3 * E[k, 0] + c]; vals += [g[c], -g[c]]
        rhs.append(margin * edge_min - ln[k]); r += 1
    lo, hi = np.radians(angle_min_deg + 10.0), np.radians(180.0 - angle_min_deg - 10.0)
    p = V[F]
    for fi in range(len(F)):
        for kk in range(4):
            i0, ip, inx = F[fi, kk], F[fi, kk - 1], F[fi, (kk + 1) % 4]
            a, b = V[ip] - V[i0], V[inx] - V[i0]
            la, lb = np.linalg.norm(a), np.linalg.norm(b)
            if la < 1e-300 or lb < 1e-300:
                continue
            ah, bh = a / la, b / lb
            c = float(ah @ bh)
            th = np.arccos(np.clip(c, -1, 1))
            if lo <= th <= hi:
                continue
            target = np.cos(lo) if th < lo else np.cos(hi)
            ga, gb = (bh - c * ah) / la, (ah - c * bh) / lb
            for vtx, gv in ((ip, ga), (inx, gb), (i0, -(ga + gb))):
                for cc in range(3):
                    rows.append(r); cols.append(3 * vtx + cc); vals.append(gv[cc])
            rhs.append(target - c); r += 1
    G = sp.csr_matrix((vals, (rows, cols)), shape=(r, 3 * len(V)))
    return G, np.asarray(rhs, float)


def planarize_safe(V_seed, F, edges, boundary_loop, surface, boundary_segments,
                   config: Optional[SafeConfig] = None, fixed_extra=None,
                   progress: Optional[Callable] = None,
                   cancel: Optional[Callable[[], bool]] = None) -> ExactPlanarityResult:
    cfg = config or SafeConfig()
    V_seed = np.asarray(V_seed, dtype=np.float64)
    F = np.asarray(F, dtype=np.intp)
    E = np.asarray(edges, dtype=np.intp)
    nV = len(V_seed)
    loop = np.asarray(boundary_loop, dtype=np.intp)
    segs = np.asarray(boundary_segments, dtype=np.float64)
    fixed, glide = set(), set()
    if cfg.boundary_mode == "fixed":
        fixed.update(map(int, loop))
    elif cfg.boundary_mode == "glide":
        corner_list = outline_corners(V_seed, loop)
        fixed.update(map(int, corner_list))
        segs = smooth_outline_segments(V_seed, loop, corner_list)
        glide.update(int(v) for v in loop if int(v) not in fixed)
    elif cfg.boundary_mode == "free":
        pass                                  # only `fixed_extra` is held (e.g. a patch's real outline)
    else:
        raise ValueError("boundary_mode must be glide, fixed or free")
    if fixed_extra is not None:
        fixed.update(map(int, fixed_extra)); glide.difference_update(fixed)
    interior = [v for v in range(nV) if v not in fixed and v not in glide]
    glide = sorted(glide)

    p0 = V_seed[F]
    Nref = np.zeros((len(F), 3))
    for k in range(4):
        Nref += np.cross(p0[:, k], p0[:, (k + 1) % 4])
    Nref /= np.maximum(np.linalg.norm(Nref, axis=1), 1e-300)[:, None]
    seed_edges = np.linalg.norm(V_seed[E[:, 1]] - V_seed[E[:, 0]], axis=1)
    edge_min = cfg.edge_min if cfg.edge_min is not None else 0.5 * float(seed_edges.min())
    ok0, why0 = shape_state(V_seed, F, Nref, edge_min, cfg.angle_min_deg)
    if not ok0.all():
        return ExactPlanarityResult(V_seed.copy(), False, 0, f"seed invalid: {why0}", [])

    Lap = _uniform_laplacian(nV, E)
    lap_seed = Lap @ V_seed.ravel()
    scale = np.maximum(np.linalg.norm(p0[:, 2] - p0[:, 0], axis=1), np.linalg.norm(p0[:, 3] - p0[:, 1], axis=1))
    tri_n = np.cross(surface._B - surface._A, surface._C - surface._A)
    tri_n /= np.maximum(np.linalg.norm(tri_n, axis=1), 1e-300)[:, None]

    V = V_seed.copy()
    cur = planarity_residuals(V, F)["norm_max"]
    hist, blocked, best, stall = [], 0, cur, 0
    reason, it, blockers = "max_iters", 0, None
    frac_scale = 1.0
    med_scale = float(np.median(scale))
    last_step = np.inf
    window = [cur]
    V_best, best_cur = V.copy(), cur
    polishing = False
    for it in range(1, cfg.max_iters + 1):
        if cancel is not None and cancel():
            reason = "cancelled"; break
        polishing = polishing or (cur < cfg.newton_below and
                                  (last_step < cfg.settle_step * med_scale or it > cfg.phase_a_max))
        rows, cols, vals, k = [], [], [], 0
        for v in interior:
            for c in range(3):
                rows.append(3 * v + c); cols.append(k); vals.append(1.0); k += 1
        if glide:
            _, tang = _closest_on_segments(V[glide], segs)
            for v, t in zip(glide, tang):
                for c in range(3):
                    rows.append(3 * v + c); cols.append(k); vals.append(float(t[c]))
                k += 1
        P = sp.csr_matrix((vals, (rows, cols)), shape=(3 * nV, k))
        r, J = _coplanarity(V, F, scale)
        JP = (J @ P).tocsr()
        x = V.ravel()
        tgt = surface.project_batch(V)
        _, tri = surface._tree.query(tgt)
        nrm = tri_n[tri]
        S = sp.csr_matrix((nrm.ravel(), (np.repeat(np.arange(nV), 3), np.arange(3 * nV))), shape=(nV, 3 * nV))
        G, h = _guard_rows(V, F, E, edge_min, cfg.angle_min_deg, cfg.guard_margin)
        w_sm = cfg.w_smooth * max(cfg.smooth_decay ** (it - 1), cfg.smooth_floor)
        Aobj = sp.vstack([np.sqrt(cfg.w_surface) * S @ P, np.sqrt(w_sm) * Lap @ P,
                          np.sqrt(cfg.w_damp) * sp.identity(3 * nV, format="csr") @ P,
                          np.sqrt(cfg.w_guard) * G @ P], format="csr")
        bobj = np.concatenate([-np.sqrt(cfg.w_surface) * np.einsum("ij,ij->i", V - tgt, nrm),
                               np.sqrt(w_sm) * (lap_seed - Lap @ x), np.zeros(3 * nV),
                               np.sqrt(cfg.w_guard) * h])
        if polishing:
            # polish phase: minimum-norm Newton correction of the constraints only,
            # so the objective's tangential sliding cannot keep disturbing planarity
            Aobj = sp.identity(3 * nV, format="csr") @ P
            bobj = np.zeros(3 * nV)
        H = (Aobj.T @ Aobj).tocsc()
        gvec = Aobj.T @ bobj
        frac = (1.0 if cur < cfg.newton_below else cfg.reduction) * frac_scale
        KKT = sp.bmat([[H, JP.T], [JP, None]], format="csc")
        sol = spla.spsolve(KKT, np.concatenate([gvec, -frac * r]))
        if not np.isfinite(sol).all():
            reason = "singular step"; break
        dx = P @ sol[:k]
        step = np.linalg.norm(dx.reshape(-1, 3), axis=1).max()
        if step > cfg.trust_radius:
            dx *= cfg.trust_radius / step
        accepted = False
        trials = []
        t = 1.0
        for _ in range(cfg.max_backtracks + 1):
            Vt = (x + t * dx).reshape(-1, 3)
            if glide:
                Vt[glide] = _closest_on_segments(Vt[glide], segs)[0]
            okt, why = shape_state(Vt, F, Nref, edge_min, cfg.angle_min_deg)
            rt = planarity_residuals(Vt, F)["norm_max"]
            trials.append((t, Vt, okt.all(), rt))
            if okt.all() and rt <= cur * (1 + 1e-12):          # 1st choice: valid and monotone
                accepted = True; break
            if blockers is None or t == 1.0:
                blockers = dict(why_full_step=why, panels=np.flatnonzero(~okt).tolist()[:50])
            t *= 0.5
        if not accepted and not polishing:
            # 2nd choice (attraction phase only): the longest VALID step within the
            # non-monotone limit; validity stays a hard condition
            limit = cfg.nonmonotone_slack * max(window)
            for t_, Vt_, ok_, rt_ in trials:
                if ok_ and rt_ <= limit:
                    t, Vt, rt, accepted = t_, Vt_, rt_, True
                    break
        if accepted:
            V, cur = Vt, rt
            last_step = float(t * min(step, cfg.trust_radius))
            window = (window + [cur])[-cfg.nonmonotone_window:]
            if cur < best_cur:
                V_best, best_cur = V.copy(), cur
            blocked = 0
            frac_scale = min(1.0, frac_scale * 2.0)
        else:
            blocked += 1
            frac_scale = max(frac_scale * 0.5, 0.125)   # ask for less progress, within limits
        hist.append((it, cur, float(t * step) if accepted else 0.0))
        if progress is not None:
            progress(it, cur, float(t * step) if accepted else 0.0)
        if cur < cfg.tol_norm and polishing:
            reason = "converged"; break
        if blocked >= cfg.max_blocked:
            reason = "blocked"; break
        if cur < best * 0.999:
            best, stall = cur, 0
        else:
            stall += 1
            if stall >= cfg.stall_iters:
                reason = "stalled"; break
    # every accepted iterate is valid; return the best (least non-planar) one
    res = ExactPlanarityResult(V_best, reason == "converged", it, reason, hist)
    res.blockers = blockers if reason in ("blocked", "stalled") else None
    res.edge_min = edge_min
    return res
