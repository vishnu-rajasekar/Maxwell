"""Tang-style guided projection with planarity AND circularity as hard
constraints, polyline fairness as a soft energy, and only weak attraction to
the reference surface (INCREMENT_07_TANG_HYBRID.md).

Variables x = [V (3 nV), N (3 nF), C (3 nF)], in metres.

Hard (quadratic, linearised at x_n as Tang et al. 2014 do):
    n_f . n_f = 1
    n_f . (v_a - v_b) = 0                    every edge (a, b) of face f
    |v_a - c_f|^2 - |v_b - c_f|^2 = 0        consecutive corners (circularity)
Soft:
    fairness  v_{k-1} - 2 v_k + v_{k+1} = 0  along every grid polyline
    proximity n_s . (v - t) = 0              t = closest point on the reference
    outline   point-to-curve for vertices on the real outline
    damping   delta (x - x_n)
Step: min |H x - r|^2 + |K x - s|^2 + delta^2 |x - x_n|^2 (sparse normal equations).

After `iters_main` iterations the soft weights decay geometrically, so the
iteration becomes a regularised Newton method on the hard constraints and
can converge to rounding level. Every iterate is checked for panel validity.
The best valid polish iterate (least max(planarity, circularity) residual)
is returned when one exists. Otherwise the last geometry is returned as a
failed diagnostic and may be invalid. The solver proposes geometry;
acceptance is decided elsewhere by independent metrics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


# --- independent metrics -------------------------------------------------------------

def circularity_residuals(V, F) -> dict:
    """Per quad: circle through v0, v1, v2 (centre in their plane), distance of
    v3 from that circle, normalised by the longer diagonal."""
    V = np.asarray(V, float); F = np.asarray(F, np.intp)
    p = V[F]
    a, b, c = p[:, 0], p[:, 1], p[:, 2]
    ab, ac = b - a, c - a
    n = np.cross(ab, ac)
    nn = np.einsum("ij,ij->i", n, n)
    cc = a + (np.cross(n, ab) * np.einsum("ij,ij->i", ac, ac)[:, None]
              + np.cross(ac, n) * np.einsum("ij,ij->i", ab, ab)[:, None]) / np.maximum(2 * nn, 1e-300)[:, None]
    R = np.linalg.norm(a - cc, axis=1)
    d = np.abs(np.linalg.norm(p[:, 3] - cc, axis=1) - R)
    L = np.maximum(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), np.linalg.norm(p[:, 3] - p[:, 1], axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        norm = np.where((L > 0) & (nn > 0), d / L, np.inf)
    return dict(abs=d, norm=norm, norm_max=float(norm.max()), center=cc, radius=R)


def fairness_measures(V, polylines, normals=None) -> dict:
    """Max turning angle (deg) between consecutive edges and max ratio of
    adjacent edge lengths, over all polylines (lists of vertex ids). With
    `normals` (unit surface normals per vertex), also the GEODESIC turning:
    the angle between the two edges projected on the tangent plane at the
    middle vertex -- the in-surface kink, without the surface's own bending."""
    turns, ratios, gturns = [], [], []
    for pl in polylines:
        P = V[np.asarray(pl)]
        e = np.diff(P, axis=0)
        le = np.linalg.norm(e, axis=1)
        if len(e) < 2:
            continue
        cosang = np.einsum("ij,ij->i", e[:-1], e[1:]) / np.maximum(le[:-1] * le[1:], 1e-300)
        turns.append(np.degrees(np.arccos(np.clip(cosang, -1, 1))))
        ratios.append(np.maximum(le[1:] / np.maximum(le[:-1], 1e-300), le[:-1] / np.maximum(le[1:], 1e-300)))
        if normals is not None:
            nm = normals[np.asarray(pl)[1:-1]]
            ea = e[:-1] - np.einsum("ij,ij->i", e[:-1], nm)[:, None] * nm
            eb = e[1:] - np.einsum("ij,ij->i", e[1:], nm)[:, None] * nm
            cg = np.einsum("ij,ij->i", ea, eb) / np.maximum(np.linalg.norm(ea, axis=1) * np.linalg.norm(eb, axis=1), 1e-300)
            gturns.append(np.degrees(np.arccos(np.clip(cg, -1, 1))))
    t = np.concatenate(turns) if turns else np.zeros(1)
    r = np.concatenate(ratios) if ratios else np.ones(1)
    out = dict(turn_deg_max=float(t.max()), turn_deg_p95=float(np.percentile(t, 95)),
               length_ratio_max=float(r.max()), length_ratio_p95=float(np.percentile(r, 95)))
    if gturns:
        g = np.concatenate(gturns)
        out.update(geodesic_turn_deg_max=float(g.max()), geodesic_turn_deg_p95=float(np.percentile(g, 95)))
    return out


def grid_polylines(ni, nj):
    idx = np.arange(ni * nj).reshape(ni, nj)
    return [idx[:, j] for j in range(nj)] + [idx[i, :] for i in range(ni)]


# --- solver --------------------------------------------------------------------------------

@dataclass
class HybridConfig:
    iters_main: int = 60
    iters_polish: int = 140
    w_fair: float = 0.1
    w_prox: float = 0.01
    w_outline: float = 1.0
    delta: float = 1e-3
    decay: float = 0.85
    tol: float = 1e-11                     # stop when planarity and circularity norms are below
    circularity: bool = True
    edge_min: float = 0.75                 # validity during the solve (metres)
    angle_min_deg: float = 30.0
    fair_mode: str = "tangential"         # tangential (feature-preserving second differences) | full; neither preserves area
    w_fair_normal: float = 0.0            # optional normal-direction smoothness on top of tangential fairness
    w_prox_boundary: float = 1.0          # surface attraction for patch-boundary vertices (anchoring)
    boundary_ids: Optional[object] = None # patch boundary vertex ids (default: none)
    max_backtracks: int = 8               # validity-preserving line search on every step
    circ_ramp_iters: int = 0              # >0: circularity rows ramp from ~0 to full weight over these main
                                          # iterations (soft-to-hard homotopy; lets the net slide tangentially
                                          # towards an orthogonal, curvature-line layout)
    w_hard: float = 100.0                 # weight of the hard rows relative to the soft energies (Tang: soft
                                          # energies are small regularisers; equal weights give a compromise)
    reduction: float = 0.15               # main phase: each step asks to remove this fraction of every hard
                                          # residual (homotopy); 1.0 in the polish. Lets the layout turn
                                          # towards a curvature-line net without demanding invalid panels


@dataclass
class HybridResult:
    V: np.ndarray
    converged: bool
    iterations: int
    stop_reason: str
    history: list = field(default_factory=list)   # (it, planarity, circularity, valid)
    termination: str = ""                          # why the loop ended, kept when stop_reason is
                                                   # replaced by "no valid polished iterate"
    winding_flipped: bool = False                  # seed wound against the surface normal: the
                                                   # validity reference was flipped to match it
    winding_disagreeing: int = 0                   # seed faces wound against the majority (invalid)


def _init_normals_centres(V, F, Nsurf=None):
    p = V[F]
    c0 = p.mean(axis=1)
    n = np.linalg.svd(p - c0[:, None])[2][:, 2]
    if Nsurf is not None:
        n *= np.sign(np.einsum("ij,ij->i", n, Nsurf))[:, None]
    # circle centre: least-squares circle of the projected corners, lifted
    u = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
    u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(n, u)
    C = np.empty_like(c0)
    for f in range(len(F)):
        q = p[f] - c0[f]
        x, y = q @ u[f], q @ w[f]
        A = np.stack([2 * x, 2 * y, np.ones(4)], 1)
        sol = np.linalg.lstsq(A, x * x + y * y, rcond=None)[0]
        C[f] = c0[f] + sol[0] * u[f] + sol[1] * w[f]
    return n, C


def solve_hybrid(V0, F, polylines, surface_project, config: HybridConfig = None,
                 outline_ids=None, outline_project=None, fixed_ids=None,
                 progress: Optional[Callable] = None) -> HybridResult:
    """surface_project(P) -> (closest points T, unit normals Ns) or (T, Ns, active), where
    the optional boolean mask `active` switches the proximity row off (weight zero, including
    any w_prox_boundary override) for vertices where it is False; Ns is still used by the
    fairness and outline rows. outline_project(P) -> (closest points, unit tangents) for the
    outline vertices."""
    from ..planarity import planarity_residuals, shape_state
    cfg = config or HybridConfig()
    V0 = np.asarray(V0, float); F = np.asarray(F, np.intp)
    nV, nF = len(V0), len(F)
    iV, iN, iC = 0, 3 * nV, 3 * nV + 3 * nF
    nX = 3 * nV + 6 * nF
    T0, Ns0 = surface_project(V0)[:2]
    N0, C0 = _init_normals_centres(V0, F, Ns0[F].mean(axis=1))
    X = np.concatenate([V0.ravel(), N0.ravel(), C0.ravel()])
    p0 = V0[F]
    L = np.maximum(np.linalg.norm(p0[:, 2] - p0[:, 0], axis=1), np.linalg.norm(p0[:, 3] - p0[:, 1], axis=1))
    # validity reference: shape_state tests WINDING against Nref, but N0 is signed to the
    # surface normal. A seed wound against the surface would be all invalid, which turns
    # the monotone validity guard off. Orient Nref to the majority face winding (Newell);
    # faces disagreeing with that majority stay invalid, so a fold remains visible.
    newell = sum(np.cross(p0[:, k], p0[:, (k + 1) % 4]) for k in range(4))
    agree = np.einsum("ij,ij->i", newell, N0) > 0
    winding_flipped = bool(2 * agree.sum() < nF)
    Nref = -N0 if winding_flipped else N0.copy()
    winding_disagreeing = int(agree.sum()) if winding_flipped else int(nF - agree.sum())
    outline_ids = np.zeros(0, int) if outline_ids is None else np.asarray(outline_ids, int)
    fixed_ids = np.zeros(0, int) if fixed_ids is None else np.asarray(fixed_ids, int)
    free = np.ones(nX, bool)
    for v in fixed_ids:
        free[3 * v:3 * v + 3] = False
    fcols = np.flatnonzero(free)
    Pfree = sp.csr_matrix((np.ones(len(fcols)), (fcols, np.arange(len(fcols)))), shape=(nX, len(fcols)))
    # fairness matrix (constant, linear)
    fr, fc, fv = [], [], []
    r = 0
    for pl in polylines:
        pl = np.asarray(pl)
        for k in range(1, len(pl) - 1):
            for c in range(3):
                fr += [r, r, r]; fc += [3 * pl[k - 1] + c, 3 * pl[k] + c, 3 * pl[k + 1] + c]; fv += [1.0, -2.0, 1.0]
                r += 1
    Kf = sp.csr_matrix((fv, (fr, fc)), shape=(r, nX))
    triples = [(int(pl[k - 1]), int(pl[k]), int(pl[k + 1])) for pl in polylines for k in range(1, len(pl) - 1)]
    edges = [(f, F[f, k], F[f, (k + 1) % 4]) for f in range(nF) for k in range(4)]
    pairs = [(f, F[f, k], F[f, k + 1]) for f in range(nF) for k in range(3)]

    def hard(X, alpha=1.0, circ_w=1.0):
        V = X[:3 * nV].reshape(nV, 3); N = X[iN:iC].reshape(nF, 3); C = X[iC:].reshape(nF, 3)
        rows, cols, vals, rhs = [], [], [], []
        k = 0
        for f in range(nF):                                  # unit normals
            n = N[f]
            for c in range(3):
                rows.append(k); cols.append(iN + 3 * f + c); vals.append(2 * n[c])
            rhs.append(2 * n @ n - alpha * (n @ n - 1.0)); k += 1
        for f, a, b in edges:                                # planarity (scaled by 1/L)
            n = N[f]; d = V[a] - V[b]; s = 1.0 / L[f]
            for c in range(3):
                rows += [k, k, k]; cols += [iN + 3 * f + c, 3 * a + c, 3 * b + c]
                vals += [s * d[c], s * n[c], -s * n[c]]
            rhs.append(s * (2 * (n @ d) - alpha * (n @ d))); k += 1
        if cfg.circularity:                                  # circularity (scaled by 1/L^2)
            for f, a, b in pairs:
                va, vb, cf = V[a], V[b], C[f]; s = circ_w / L[f] ** 2
                ga, gb, gc = 2 * (va - cf), -2 * (vb - cf), -2 * (va - vb)
                phi = (va - cf) @ (va - cf) - (vb - cf) @ (vb - cf)
                for c in range(3):
                    rows += [k, k, k]; cols += [3 * a + c, 3 * b + c, iC + 3 * f + c]
                    vals += [s * ga[c], s * gb[c], s * gc[c]]
                xn = ga @ va + gb @ vb + gc @ cf
                rhs.append(s * (xn - alpha * phi)); k += 1
            for f in range(nF):                              # centre in the face plane: n . (c - v_0) = 0
                n, cf, a0 = N[f], C[f], int(F[f, 0]); d = cf - V[a0]; s = 1.0 / L[f]
                for c in range(3):
                    rows += [k, k, k]; cols += [iN + 3 * f + c, iC + 3 * f + c, 3 * a0 + c]
                    vals += [s * d[c], s * n[c], -s * n[c]]
                phi = n @ d
                rhs.append(s * (2 * phi - alpha * phi)); k += 1
        return sp.csr_matrix((vals, (rows, cols)), shape=(k, nX)), np.asarray(rhs)

    def n_invalid(V):
        ok, _ = shape_state(V, F, Nref, cfg.edge_min, cfg.angle_min_deg)
        return int((~ok).sum())

    def valid(V):
        return n_invalid(V) == 0

    def score(V):
        pl = planarity_residuals(V, F)["norm_max"]
        ci = circularity_residuals(V, F)["norm_max"] if cfg.circularity else 0.0
        return pl, ci

    V = X[:3 * nV].reshape(nV, 3).copy()
    last_score = score(V)
    best = (np.inf, V.copy())
    hist = []
    reason = "max_iters"
    total = cfg.iters_main + cfg.iters_polish
    it = 0
    for it in range(1, total + 1):
        w_scale = 1.0 if it <= cfg.iters_main else cfg.decay ** (it - cfg.iters_main)
        gradual = it <= cfg.iters_main and max(last_score) > 1e-4      # homotopy only while residuals are large
        circ_w = 1.0
        if cfg.circ_ramp_iters and it <= cfg.iters_main:
            circ_w = min(1.0, (it / cfg.circ_ramp_iters) ** 2)
        H, rh = hard(X, cfg.reduction if gradual else 1.0, circ_w)
        H, rh = cfg.w_hard * H, cfg.w_hard * rh
        V = X[:3 * nV].reshape(nV, 3)
        proj = surface_project(V)
        T, Ns = proj[0], proj[1]
        active = None
        if len(proj) > 2:
            active = np.asarray(proj[2])
            if active.dtype != bool or active.shape != (nV,):
                raise ValueError(f"surface_project mask must be a bool array of shape ({nV},), "
                                 f"got dtype {active.dtype} and shape {active.shape}")
        blocks, rhs = [H], [rh]
        wf = np.sqrt(cfg.w_fair * w_scale)
        if cfg.fair_mode == "full":
            blocks.append(wf * Kf); rhs.append(np.zeros(Kf.shape[0]))
        else:
            # tangential fairness: second differences projected on the surface tangent
            # plane at the middle vertex (Tang 2014, "feature preserving tangential fairness")
            t1 = np.cross(Ns, np.where(np.abs(Ns[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
            t1 /= np.linalg.norm(t1, axis=1)[:, None]; t2 = np.cross(Ns, t1)
            for tv, wv in ((t1, wf), (t2, wf), (Ns, np.sqrt(cfg.w_fair_normal * w_scale))):
                if wv == 0:
                    continue
                rr, cc, vv = [], [], []
                for k_, (a0, a1, a2) in enumerate(triples):
                    for c in range(3):
                        rr += [k_, k_, k_]; cc += [3 * a0 + c, 3 * a1 + c, 3 * a2 + c]
                        vv += [tv[a1, c], -2 * tv[a1, c], tv[a1, c]]
                Kt = sp.csr_matrix((vv, (rr, cc)), shape=(len(triples), nX))
                blocks.append(wv * Kt); rhs.append(np.zeros(len(triples)))
        wvec = np.full(nV, np.sqrt(cfg.w_prox * w_scale))
        if cfg.boundary_ids is not None:
            wvec[np.asarray(cfg.boundary_ids, int)] = np.sqrt(cfg.w_prox_boundary * max(w_scale, 1e-4))
        if active is not None:
            wvec[~active] = 0.0
        Sp = sp.csr_matrix(((Ns * wvec[:, None]).ravel(), (np.repeat(np.arange(nV), 3), np.arange(3 * nV))),
                           shape=(nV, nX))
        blocks.append(Sp); rhs.append(wvec * np.einsum("ij,ij->i", Ns, T))
        if len(outline_ids) and outline_project is not None:
            Po, To = outline_project(V[outline_ids])
            # two directions across the tangent
            a = np.cross(To, Ns[outline_ids]); a /= np.linalg.norm(a, axis=1)[:, None]
            b = Ns[outline_ids]
            wo = np.sqrt(cfg.w_outline * max(w_scale, 1e-2))
            for dirs in (a, b):
                M = sp.csr_matrix((dirs.ravel(), (np.repeat(np.arange(len(outline_ids)), 3),
                                                  (3 * outline_ids[:, None] + np.arange(3)).ravel())),
                                  shape=(len(outline_ids), nX))
                blocks.append(wo * M); rhs.append(wo * np.einsum("ij,ij->i", dirs, Po))
        if w_scale < 1e-3:
            # final stage: hard constraints ONLY. Faded soft rows left in the least
            # squares would hold the hard residual at ~ (soft weight)^2
            blocks, rhs = blocks[:1], rhs[:1]
        A = sp.vstack(blocks, format="csr")
        b = np.concatenate(rhs)
        # increment form with fixed vertices eliminated: the solve's rounding error
        # then scales with the residual, not with |x| (quadratic convergence to
        # rounding level); penalty rows for fixed vertices are not used
        Af = (A @ Pfree).tocsr()
        res_vec = b - A @ X
        d2 = cfg.delta ** 2
        if w_scale < 1e-3:
            # final stage: undamped minimum-norm Gauss-Newton step (LSQR). With the
            # soft energies gone the system is underdetermined and damped LM only
            # shrinks small-singular-value residual components by d2/(s^2+d2) per step
            AAt = (Af @ Af.T).tocsc()
            eps = 1e-14 * float(abs(AAt.diagonal()).max())     # redundant rows make A A^T singular
            dxf = Af.T @ spla.spsolve(AAt + eps * sp.identity(AAt.shape[0], format="csc"), res_vec)
        else:
            dxf = spla.spsolve((Af.T @ Af + d2 * sp.identity(Af.shape[1])).tocsc(), Af.T @ res_vec)
        Xn = X + Pfree @ dxf
        if not np.isfinite(Xn).all():
            reason = "singular step"; break
        # validity-preserving line search: never accept an iterate with an invalid panel
        step = Xn - X
        t = 1.0
        ok = False
        bad_now = n_invalid(X[:3 * nV].reshape(nV, 3))
        for _ in range(cfg.max_backtracks + 1):
            Xt = X + t * step
            # validity is monotone: never more invalid panels than now (a seed with
            # slivers can be repaired; a failed diagnostic return can remain invalid)
            if n_invalid(Xt[:3 * nV].reshape(nV, 3)) <= bad_now:
                ok = True; break
            t *= 0.5
        if not ok:
            reason = "blocked by validity"; break
        Xn = Xt
        # normals renormalised (as Tang's implementation does between steps)
        Nn = Xn[iN:iC].reshape(nF, 3)
        Xn[iN:iC] = (Nn / np.maximum(np.linalg.norm(Nn, axis=1), 1e-300)[:, None]).ravel()
        X = Xn
        V = X[:3 * nV].reshape(nV, 3)
        pl, ci = score(V)
        ok = valid(V)
        last_score = (pl, ci)
        hist.append((it, pl, ci, ok))
        if progress:
            progress(it, pl, ci, ok)
        if ok and it > cfg.iters_main and max(pl, ci) < best[0]:
            best = (max(pl, ci), V.copy())
        if ok and it > cfg.iters_main and pl < cfg.tol and ci < cfg.tol:
            reason = "converged"; break
    Vout = best[1] if np.isfinite(best[0]) else V.copy()
    termination = reason
    if not np.isfinite(best[0]):
        reason = "no valid polished iterate" if reason != "singular step" else reason
    return HybridResult(Vout, reason == "converged", it, reason, hist, termination,
                        winding_flipped, winding_disagreeing)
