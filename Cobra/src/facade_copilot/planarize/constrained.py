"""A flat-panel solver that keeps every rule to the end (INCREMENT_10, P1).

Unknowns x = [V (3 nV), N (3 nF), C (3 nF, circular contract only)], metres;
locked vertices are removed from the step.

Exact rules (equalities, linearised every step):
    n_f . n_f - 1 = 0                         unit face normals
    n_f . (v_a - v_b) / L_f = 0               every edge of every quad (flatness)
    circle rows as in tang_hybrid             circular contract only
    a . (v_i - p_i) / l_min = 0, two rows     sliding vertices stay on their curve
Limits (g(x) >= 0, linearised every step; solved slightly inside the
official values so a limit met exactly still passes the independent check):
    edge length, corner angle, no folded corner, declared surface departure,
    movement from the start (Increment 15, optional)
Nice to have (least squares): tangential fairness, soft surface pull when no
departure limit is declared, damping.

Each step minimises the nice-to-have terms subject to the exact rules and the
active limits (an active set: release limits whose multiplier pulls the
wrong way, add limits the step would break). A step is accepted only if no
limit that held is broken afterwards (by limit, not by count) and a merit
value does not grow. Dependent or conflicting exact rows (the four flatness
rows of a quad are always dependent) are handled by first finding the
achievable part of the requested change (a damped least-squares "normal
step") and then meeting exactly that; what could not be achieved is recorded
as the shortfall, never reported as "impossible". Limits broken now are
repaired as heavily weighted rows rather than hard ones (INCREMENT_10, "The
step (authoritative)"). The legacy solver (tang_hybrid.solve_hybrid) is
unchanged.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from ..coverage import fixed_corner_conflicts
from ..planarity import planarity_residuals

MARGIN = 1e-5          # relative inset of every length/ratio/departure limit inside its official value
ANGLE_MARGIN = 1e-3    # degrees, for corner-angle and turning limits
TRIANGLE_RATIO = 0.1   # P5b: along its starting normal, a triangle may not shrink below this share of its starting area
# both exceed what the 1e-6 acceptance slack on a scaled limit row can lose (about 1e-6 relative,
# or 1e-6 / sin(angle) radians), so a limit the solver holds also passes the independent check


@dataclass
class ConstrainedConfig:
    iters_main: int = 60
    iters_polish: int = 140
    w_fair: float = 0.1
    w_prox: float = 0.01                    # soft surface pull, only when departure_max is None
    departure_max: Optional[float] = None   # metres; a declared limit becomes two limit rows per vertex
    edge_min: float = 0.75
    edge_max: Optional[float] = None
    aspect_max: Optional[float] = None       # per panel, pairwise edge rows
    length_ratio_max: Optional[float] = None  # consecutive edges along each polyline
    turn_max_deg: Optional[float] = None     # turning within the surface at polyline vertices
    departure_at_centres: bool = True        # departure rows also at panel centres and edge midpoints
    angle_min_deg: float = 30.0
    circularity: bool = False
    fold_margin: float = 0.05
    delta: float = 1e-3
    decay: float = 0.85
    reduction: float = 0.15                 # main phase: share of the exact-rule residual each step targets
    reduction_until: float = 1e-4           # ... while the largest exact residual exceeds this
    tol_exact: float = 1e-11
    tol_outline: float = 1e-9
    tol_feasible: float = 1e-9             # exact rows for a "feasible iterate"
    flat_gate: float = 1e-10               # independent flat-panel residual for a "qualifying iterate"
    limit_slack: float = 1e-6
    active_margin: float = 0.05
    max_active_rounds: int = 50
    max_backtracks: int = 12
    restoration_weight: float = 1e8         # weight of broken limits' repair rows (near-hard, but can compromise)
    ls_reg: float = 1e-14                   # damping of the step's least squares, relative to max|M|^2
    kkt_reg: float = 1e-12                  # eps I in the KKT constraint block, relative to max|M|^2
    release_tol: float = 1e-8               # release a limit when its multiplier < -tol x max |multiplier|
    kkt_consistency: float = 1e-8
    restoration_patience: int = 10
    blocking_limit: bool = False            # P1b: stop the step where the first limit outside the working
                                            # set would reach its bound (INCREMENT_10B, "(b)")
    move_max: Optional[float] = None        # metres; Increment 15: no vertex may end farther than this from
                                            # where it started (one limit row per vertex, appended last)


@dataclass
class ConstrainedResult:
    V: np.ndarray
    converged: bool
    iterations: int
    stop_reason: str
    qualifying: bool                               # feasible + independent flatness + caller's gates
    restoration: str
    history: list = field(default_factory=list)   # one dict per accepted step
    note: str = ""
    winding_flipped: bool = False
    best_feasible: Optional[np.ndarray] = None     # best feasible iterate, reported, never "qualifying"
    dropped_sliding: list = field(default_factory=list)  # (vertex, distance to its curve): locked, so not sliding
    restoration_episodes: list = field(default_factory=list)  # one per stretch of steps with broken limits
    blocking_rejected: Optional[dict] = None       # P1b: a rejected step's blocker and the unchanged carry list


class Problem:
    """Rows and Jacobians for one solve; separate so tests can check every
    Jacobian against finite differences."""

    def __init__(self, V0, F, polylines, cfg: ConstrainedConfig, outline_ids=None, nref=None, triangle_faces=None):
        self.cfg = cfg
        self.triangles = None
        if triangle_faces is not None:
            self.triangles = np.asarray(triangle_faces, np.intp).reshape(-1, 3)
            self.tri_n0, self.tri_a0 = triangle_reference(V0, self.triangles)
        self.F = F = np.asarray(F, np.intp)
        self.nV, self.nF = len(V0), len(F)
        self.iN = 3 * self.nV
        self.iC = self.iN + 3 * self.nF
        self.nX = self.iC + (3 * self.nF if cfg.circularity else 0)
        p0 = np.asarray(V0, float)[F]
        self.L = np.maximum(np.linalg.norm(p0[:, 2] - p0[:, 0], axis=1), np.linalg.norm(p0[:, 3] - p0[:, 1], axis=1))
        self.fe = np.repeat(np.arange(self.nF), 4)
        self.ea, self.eb = F.ravel(), np.roll(F, -1, axis=1).ravel()
        self.cv, self.cp, self.cn = F.ravel(), np.roll(F, 1, axis=1).ravel(), np.roll(F, -1, axis=1).ravel()
        self.cf = np.repeat(np.arange(self.nF), 4)
        self.edges = np.unique(np.sort(np.c_[self.ea, self.eb], axis=1), axis=0)
        trip = [(int(pl[k - 1]), int(pl[k]), int(pl[k + 1])) for pl in polylines for k in range(1, len(pl) - 1)]
        self.tri = np.array(trip, np.intp).reshape(-1, 3)
        self.outline_ids = np.zeros(0, np.intp) if outline_ids is None else np.asarray(outline_ids, np.intp)
        self.lmin = cfg.edge_min * (1 + MARGIN)
        self.lmax = None if cfg.edge_max is None else cfg.edge_max * (1 - MARGIN)
        amin = np.radians(cfg.angle_min_deg + ANGLE_MARGIN)
        self.cmin, self.cmax = np.cos(amin), np.cos(np.pi - amin)
        self.dmax = None if cfg.departure_max is None else cfg.departure_max * (1 - MARGIN)
        self.amax = None if cfg.aspect_max is None else cfg.aspect_max * (1 - MARGIN)
        self.rmax = None if cfg.length_ratio_max is None else cfg.length_ratio_max * (1 - MARGIN)
        self.cturn = None if cfg.turn_max_deg is None else np.cos(np.radians(cfg.turn_max_deg - ANGLE_MARGIN))
        # departure sample points: centres (1/4 of each corner) and edge midpoints (1/2 of each end)
        self.mid_edges = self.edges
        pairs = [(i, j) for i in range(4) for j in range(4) if i != j]
        self.asp_i = np.array([p[0] for p in pairs])
        self.asp_j = np.array([p[1] for p in pairs])
        self.nref = nref                                   # each panel's own seed side (unit normals)
        self.V0 = np.asarray(V0, float).copy()             # starting corners, for the movement cap
        self.mmax = None if cfg.move_max is None else cfg.move_max * (1 - MARGIN)
        self.n_eq_core = 5 * self.nF + (4 * self.nF if cfg.circularity else 0)

    def split(self, x):
        V = x[:self.iN].reshape(self.nV, 3)
        N = x[self.iN:self.iC].reshape(self.nF, 3)
        C = x[self.iC:].reshape(self.nF, 3) if self.cfg.circularity else None
        return V, N, C

    @staticmethod
    def _sp(rows, cols, vals, shape):
        return sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=shape)

    def eq(self, x, outline=None):
        """(A, c): exact rows c(x) = 0 and their Jacobian. `outline` = (P, (a, b)):
        nearest outline points and the two directions across the curve."""
        V, N, C = self.split(x)
        iN, iC, nF = self.iN, self.iC, self.nF
        R, Cc, Vv, res = [], [], [], []
        r0 = 0
        k = np.arange(nF)
        R.append(np.repeat(r0 + k, 3)); Cc.append((iN + 3 * k[:, None] + np.arange(3)).ravel())
        Vv.append((2 * N).ravel()); res.append(np.einsum("ij,ij->i", N, N) - 1.0)
        r0 += nF
        fe, ea, eb = self.fe, self.ea, self.eb
        d = V[ea] - V[eb]
        n = N[fe]
        s = 1.0 / self.L[fe]
        m = len(fe)
        rr = np.repeat(r0 + np.arange(m), 3)
        R += [rr] * 3
        Cc += [(iN + 3 * fe[:, None] + np.arange(3)).ravel(), (3 * ea[:, None] + np.arange(3)).ravel(),
               (3 * eb[:, None] + np.arange(3)).ravel()]
        Vv += [(d * s[:, None]).ravel(), (n * s[:, None]).ravel(), (-n * s[:, None]).ravel()]
        res.append(np.einsum("ij,ij->i", n, d) * s)
        r0 += m
        if self.cfg.circularity:
            # |v_a - c|^2 - |v_b - c|^2 = 0 for consecutive corners (3 per face), / L^2
            F = self.F
            fa = np.repeat(k, 3)
            a_, b_ = F[:, :3].ravel(), F[:, 1:].ravel()
            va, vb, cf = V[a_], V[b_], C[fa]
            s2 = 1.0 / self.L[fa] ** 2
            rr = np.repeat(r0 + np.arange(len(fa)), 3)
            R += [rr] * 3
            Cc += [(3 * a_[:, None] + np.arange(3)).ravel(), (3 * b_[:, None] + np.arange(3)).ravel(),
                   (iC + 3 * fa[:, None] + np.arange(3)).ravel()]
            Vv += [(2 * (va - cf) * s2[:, None]).ravel(), (-2 * (vb - cf) * s2[:, None]).ravel(),
                   (-2 * (va - vb) * s2[:, None]).ravel()]
            res.append((np.einsum("ij,ij->i", va - cf, va - cf) - np.einsum("ij,ij->i", vb - cf, vb - cf)) * s2)
            r0 += len(fa)
            # the centre lies in the panel plane: n . (c - v_0) / L = 0
            a0 = F[:, 0]
            dd = C - V[a0]
            s1 = 1.0 / self.L
            rr = np.repeat(r0 + k, 3)
            R += [rr] * 3
            Cc += [(iN + 3 * k[:, None] + np.arange(3)).ravel(), (iC + 3 * k[:, None] + np.arange(3)).ravel(),
                   (3 * a0[:, None] + np.arange(3)).ravel()]
            Vv += [(dd * s1[:, None]).ravel(), (N * s1[:, None]).ravel(), (-N * s1[:, None]).ravel()]
            res.append(np.einsum("ij,ij->i", N, dd) * s1)
            r0 += nF
        if len(self.outline_ids) and outline is not None:
            Po, dirs = outline
            oi = self.outline_ids
            for D in dirs:
                rr = np.repeat(r0 + np.arange(len(oi)), 3)
                R.append(rr); Cc.append((3 * oi[:, None] + np.arange(3)).ravel()); Vv.append((D / self.lmin).ravel())
                res.append(np.einsum("ij,ij->i", D, V[oi] - Po) / self.lmin)
                r0 += len(oi)
        return self._sp(R, Cc, Vv, (r0, self.nX)), np.concatenate(res)

    def sample_points(self, V):
        """Panel centres and edge midpoints, where departure is also limited."""
        return np.vstack([V[self.F].mean(axis=1), 0.5 * (V[self.mid_edges[:, 0]] + V[self.mid_edges[:, 1]])])

    def lim(self, x, departure=None, samples=None, turn_normals=None):
        """(G, g): limit rows g(x) >= 0 and their Jacobian. `departure` =
        (T, Ns, active) at the vertices; `samples` the same at the panel
        centres and edge midpoints; `turn_normals` the surface normal at each
        vertex (for turning within the surface)."""
        V, _, _ = self.split(x)
        R, Cc, Vv, g = [], [], [], []
        r0 = [0]

        def add(vals, vidx, grads):
            rr = np.repeat(r0[0] + np.arange(len(vals)), 3)
            for vi, gr in zip(vidx, grads):
                R.append(rr); Cc.append((3 * vi[:, None] + np.arange(3)).ravel()); Vv.append(gr.ravel())
            g.append(vals)
            r0[0] += len(vals)

        E = self.edges
        e = V[E[:, 1]] - V[E[:, 0]]
        le = np.linalg.norm(e, axis=1)
        u = e / np.maximum(le, 1e-300)[:, None]
        sc = self.lmin
        add((le - self.lmin) / sc, [E[:, 1], E[:, 0]], [u / sc, -u / sc])
        if self.lmax is not None:
            add((self.lmax - le) / sc, [E[:, 1], E[:, 0]], [-u / sc, u / sc])
        cv, cp, cn = self.cv, self.cp, self.cn
        a = V[cp] - V[cv]
        b = V[cn] - V[cv]
        la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
        lab = np.maximum(la * lb, 1e-300)
        c = np.einsum("ij,ij->i", a, b) / lab
        dca = b / lab[:, None] - c[:, None] * a / np.maximum(la ** 2, 1e-300)[:, None]
        dcb = a / lab[:, None] - c[:, None] * b / np.maximum(lb ** 2, 1e-300)[:, None]
        add(self.cmin - c, [cp, cn, cv], [-dca, -dcb, dca + dcb])
        add(c - self.cmax, [cp, cn, cv], [dca, dcb, -(dca + dcb)])
        # corner turn ((-a) x b) . n_ref / (|a||b|): u = v - prev, b = next - v
        nr = self.nref[self.cf]
        uu = -a
        t = np.einsum("ij,ij->i", np.cross(uu, b), nr) / lab
        dtu = np.cross(b, nr) / lab[:, None] - t[:, None] * uu / np.maximum(la ** 2, 1e-300)[:, None]
        dtb = np.cross(nr, uu) / lab[:, None] - t[:, None] * b / np.maximum(lb ** 2, 1e-300)[:, None]
        add(t - self.cfg.fold_margin, [cv, cp, cn], [dtu - dtb, -dtu, dtb])
        if self.dmax is not None and departure is not None:
            T, Ns, act = departure
            idx = np.flatnonzero(act)
            h = np.einsum("ij,ij->i", Ns[idx], V[idx] - T[idx])
            add((self.dmax - h) / self.dmax, [idx], [-Ns[idx] / self.dmax])
            add((self.dmax + h) / self.dmax, [idx], [Ns[idx] / self.dmax])
            if samples is not None:
                Ts, Nss, acts = samples
                P = self.sample_points(V)
                nC = self.nF
                ks = np.flatnonzero(acts)
                h = np.einsum("ij,ij->i", Nss[ks], P[ks] - Ts[ks])
                # each sample is a weighted sum of vertices: centres 1/4 x 4 corners, midpoints 1/2 x 2 ends
                kc, km = ks[ks < nC], ks[ks >= nC] - nC
                for sign in (-1.0, 1.0):
                    vals = (self.dmax + sign * h) / self.dmax
                    hc, hm = vals[ks < nC], vals[ks >= nC]
                    gc = sign * Nss[kc] / self.dmax
                    gm = sign * Nss[km + nC] / self.dmax
                    if len(kc):
                        add(hc, [self.F[kc, k] for k in range(4)], [0.25 * gc] * 4)
                    if len(km):
                        add(hm, [self.mid_edges[km, 0], self.mid_edges[km, 1]], [0.5 * gm] * 2)
        if self.amax is not None:
            # a_max |e_j| - |e_i| >= 0 for every ordered pair of a panel's edges
            Fa, Fb = self.F, np.roll(self.F, -1, axis=1)
            ev = V[Fb] - V[Fa]
            el = np.linalg.norm(ev, axis=2)
            eu = ev / np.maximum(el, 1e-300)[:, :, None]
            i, j = self.asp_i, self.asp_j
            f = np.repeat(np.arange(self.nF), len(i))
            ii, jj = np.tile(i, self.nF), np.tile(j, self.nF)
            vals = (self.amax * el[f, jj] - el[f, ii]) / sc
            add(vals, [Fb[f, jj], Fa[f, jj], Fb[f, ii], Fa[f, ii]],
                [self.amax * eu[f, jj] / sc, -self.amax * eu[f, jj] / sc, -eu[f, ii] / sc, eu[f, ii] / sc])
        tri = self.tri
        if len(tri) and (self.rmax is not None or (self.cturn is not None and turn_normals is not None)):
            p0, p1, p2 = V[tri[:, 0]], V[tri[:, 1]], V[tri[:, 2]]
            if self.rmax is not None:
                e1, e2 = p1 - p0, p2 - p1
                l1, l2 = np.linalg.norm(e1, axis=1), np.linalg.norm(e2, axis=1)
                u1, u2 = e1 / np.maximum(l1, 1e-300)[:, None], e2 / np.maximum(l2, 1e-300)[:, None]
                r = self.rmax
                add((r * l1 - l2) / sc, [tri[:, 1], tri[:, 0], tri[:, 2]],
                    [(r * u1 + u2) / sc, -r * u1 / sc, -u2 / sc])
                add((r * l2 - l1) / sc, [tri[:, 2], tri[:, 1], tri[:, 0]],
                    [r * u2 / sc, (-r * u2 - u1) / sc, u1 / sc])
            if self.cturn is not None and turn_normals is not None:
                n = turn_normals[tri[:, 1]]
                proj = lambda w: w - np.einsum("ij,ij->i", w, n)[:, None] * n
                a, b = proj(p1 - p0), proj(p2 - p1)
                la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
                # an edge that projects to (almost) nothing has no direction on the surface: skip
                # that vertex's row this step (the independent end check still measures it)
                ok = (la > 1e-9 * self.lmin) & (lb > 1e-9 * self.lmin)
                tri, a, b, la, lb = tri[ok], a[ok], b[ok], la[ok], lb[ok]
                lab = np.maximum(la * lb, 1e-300)
                c = np.einsum("ij,ij->i", a, b) / lab
                dca = b / lab[:, None] - c[:, None] * a / np.maximum(la ** 2, 1e-300)[:, None]
                dcb = a / lab[:, None] - c[:, None] * b / np.maximum(lb ** 2, 1e-300)[:, None]
                # a = P(v1 - v0), b = P(v2 - v1); dc/da, dc/db already lie in the tangent plane
                add(c - self.cturn, [tri[:, 0], tri[:, 1], tri[:, 2]], [-dca, dca - dcb, dcb])
        if self.triangles is not None and len(self.triangles):
            # ((b - a) x (c - a)) . n0 / (2 A0) - ratio >= 0, with n0 and A0 fixed at the start
            ta, tb, tc = self.triangles.T
            e, f = V[tb] - V[ta], V[tc] - V[ta]
            s = (2.0 * self.tri_a0)[:, None]
            n0 = self.tri_n0
            add(np.einsum("ij,ij->i", np.cross(e, f), n0) / s[:, 0] - TRIANGLE_RATIO, [ta, tb, tc],
                [np.cross(V[tb] - V[tc], n0) / s, np.cross(f, n0) / s, np.cross(n0, e) / s])
        if self.mmax is not None:
            # Increment 15 movement cap: (m^2 - |v - v0|^2) / m^2 >= 0 for every vertex. Appended after every
            # other limit, so without a cap the rows and their order are exactly as before.
            dv = V - self.V0
            m2 = self.mmax ** 2
            allv = np.arange(self.nV)
            add((m2 - np.einsum("ij,ij->i", dv, dv)) / m2, [allv], [-2.0 * dv / m2])
        return self._sp(R, Cc, Vv, (r0[0], self.nX)), np.concatenate(g)

    def soft(self, x, Ns, T, act, w_scale):
        """(K, s): nice-to-have rows, K dx ~ s."""
        V, _, _ = self.split(x)
        cfg, nX = self.cfg, self.nX
        blocks, rhs = [], []
        wf = np.sqrt(cfg.w_fair * w_scale)
        tri = self.tri
        if wf > 0 and len(tri):
            t1 = np.cross(Ns, np.where(np.abs(Ns[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
            t1 /= np.linalg.norm(t1, axis=1)[:, None]
            t2 = np.cross(Ns, t1)
            k = np.arange(len(tri))
            rr = np.repeat(k, 9)
            cc = np.concatenate([(3 * tri[:, j:j + 1] + np.arange(3)) for j in range(3)], axis=1).ravel()
            for tv in (t1, t2):
                w = tv[tri[:, 1]]
                K = sp.csr_matrix((np.concatenate([w, -2 * w, w], axis=1).ravel(), (rr, cc)), shape=(len(tri), nX))
                cur = np.einsum("ij,ij->i", V[tri[:, 0]] - 2 * V[tri[:, 1]] + V[tri[:, 2]], w)
                blocks.append(wf * K); rhs.append(-wf * cur)
        if self.dmax is None and cfg.w_prox > 0:
            wp = np.sqrt(cfg.w_prox * w_scale) * act.astype(float)
            K = sp.csr_matrix(((Ns * wp[:, None]).ravel(), (np.repeat(np.arange(self.nV), 3), np.arange(3 * self.nV))),
                              shape=(self.nV, nX))
            blocks.append(K); rhs.append(-wp * np.einsum("ij,ij->i", Ns, V - T))
        if not blocks:
            return sp.csr_matrix((0, nX)), np.zeros(0)
        return sp.vstack(blocks, format="csr"), np.concatenate(rhs)


def initial_normals(V, F, Nsurf):
    """Unit Newell normal per panel (its own winding side) and whether most
    panels are wound against the reference normals."""
    p = np.asarray(V, float)[F]
    newell = sum(np.cross(p[:, k], p[:, (k + 1) % 4]) for k in range(4))
    flipped = bool(2 * (np.einsum("ij,ij->i", newell, Nsurf) > 0).sum() < len(F))
    return newell / np.maximum(np.linalg.norm(newell, axis=1), 1e-300)[:, None], flipped


def initial_centres(V, F, N):
    """Least-squares circle centre of each quad's corners, in the panel plane."""
    p = np.asarray(V, float)[F]
    c0 = p.mean(axis=1)
    u = np.cross(N, np.where(np.abs(N[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
    u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(N, u)
    C = np.empty_like(c0)
    for f in range(len(F)):
        q = p[f] - c0[f]
        xx, yy = q @ u[f], q @ w[f]
        sol = np.linalg.lstsq(np.stack([2 * xx, 2 * yy, np.ones(4)], 1), xx * xx + yy * yy, rcond=None)[0]
        C[f] = c0[f] + sol[0] * u[f] + sol[1] * w[f]
    return C


def blocking_candidate(g, Gdx, w_used, slack):
    """P1b blocking rule: among limits clearly away from their bound (g >= slack),
    outside the working set that produced the step, that the step would lower,
    the one reaching its bound first along the step (linear prediction).
    Returns (row, t0), or (None, 1.0) if none would be reached before t = 1.
    Ties go to the lower row index."""
    cand = np.flatnonzero((g >= slack) & (Gdx < 0))
    cand = cand[~np.isin(cand, np.asarray(w_used, np.intp))]
    if not len(cand):
        return None, 1.0
    ti = (g[cand] + 0.5 * slack) / (-Gdx[cand])
    k = int(np.argmin(ti))                                # first of equal minima: lower row index
    return (int(cand[k]), float(ti[k])) if ti[k] < 1.0 else (None, 1.0)


def carry_after(carry, blocker, accepted):
    """The working-set carry list after a step: an accepted step's blocker joins
    it (whatever length the halving accepted); a rejected step adds nothing."""
    return sorted(set(carry) | {blocker}) if accepted and blocker is not None else sorted(carry)


def damped_least_squares(M, r, eps, guard=None):
    """argmin ||M d - r||^2 + eps ||d||^2, solved through the augmented system
    [[I, M], [M^T, -eps I]] [r - M d; d] = [r; 0] with SuperLU: deterministic
    (a direct solve), and it never forms M^T M or M M^T, so rows that depend on
    others are not divided by tiny numbers."""
    m, n = M.shape
    K = sp.bmat([[sp.identity(m), M], [M.T, -eps * sp.identity(n)]], format="csc")
    rhs = np.r_[r, np.zeros(n)]
    if guard is not None:                      # Increment 15/16: checked once every argument is built, so no
        guard()                                # solve starts after the deadline
    out = spla.spsolve(K, rhs)[m:]
    if guard is not None:
        guard()
    return out


def triangle_reference(V0, T):
    """Each triangle's unit normal and area at the start, which its limit row keeps fixed (P5b). A zero or non-finite
    area cannot give a row."""
    p = np.asarray(V0, float)[np.asarray(T, np.intp)]
    c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = 0.5 * np.linalg.norm(c, axis=1)
    if len(area) and not (np.isfinite(area).all() and (area > 0).all()):
        raise ValueError("a triangle with zero or non-finite starting area has no limit row")
    return c / np.maximum(2.0 * area, 1e-300)[:, None], area


class _TimeUp(Exception):
    """Increment 15: raised by the solve's deadline guard; caught once, in solve_constrained."""


def _solve_constrained(V0, F, polylines, surface_project, config, outline_ids, outline_project, fixed_ids, progress,
                       accept, triangle_faces, deadline, on_keep, state) -> ConstrainedResult:
    """The body of solve_constrained (see there); the deadline signal propagates out of it."""
    cfg = config or ConstrainedConfig()
    V0 = np.asarray(V0, float)
    F = np.asarray(F, np.intp)
    fixed_ids = np.zeros(0, np.intp) if fixed_ids is None else np.asarray(fixed_ids, np.intp)
    nV = len(V0)
    conflicts = fixed_corner_conflicts(V0, F, fixed_ids) if len(fixed_ids) else []
    if conflicts:
        return ConstrainedResult(V0.copy(), False, 0, "contradictory locked corners", False, "not needed",
                                 note=f"panels {conflicts} have four locked corners that are not coplanar")
    # Increment 15: `deadline` (a time.perf_counter() value) ends the solve. guard() is called before and after
    # every surface projection, every row build, every sparse calculation and every callback; once the deadline
    # has passed it raises _TimeUp, which is caught once, in solve_constrained: the solve then returns the last
    # kept iterate (recorded in `state` at every keep point) and reports "time limit" with the number of kept
    # steps. With no deadline guard() does nothing and every step is exactly as before.
    late = lambda: deadline is not None and time.perf_counter() >= deadline

    def guard():
        if late():
            raise _TimeUp

    def proj(Q):
        guard()
        out = surface_project(Q)
        guard()
        return out

    N0, flipped = initial_normals(V0, F, proj(V0)[1][F].mean(axis=1))
    if flipped:
        # a mesh wound against the surface throughout is a convention, not a fold: solve it
        # turned round, so it follows exactly the same arithmetic as the forward mesh
        F = F[:, ::-1]
        N0, _ = initial_normals(V0, F, proj(V0)[1][F].mean(axis=1))   # bit-identical to forward
    state["flipped"] = flipped
    dropped = []
    if outline_ids is not None and len(fixed_ids):
        oi = np.asarray(outline_ids, np.intp)
        dropped = sorted(set(oi.tolist()) & set(fixed_ids.tolist()))
        outline_ids = np.array([i for i in oi if i not in set(dropped)], np.intp)
    pb = Problem(V0, F, polylines, cfg, outline_ids, nref=N0.copy(), triangle_faces=triangle_faces)
    parts = [V0.ravel(), N0.ravel()]
    if cfg.circularity:
        parts.append(initial_centres(V0, F, N0).ravel())
    x = np.concatenate(parts)
    free = np.ones(pb.nX, bool)
    for v in fixed_ids:
        free[3 * v:3 * v + 3] = False
    fcols = np.flatnonzero(free)
    P = sp.csr_matrix((np.ones(len(fcols)), (fcols, np.arange(len(fcols)))), shape=(pb.nX, len(fcols)))

    def targets(x):
        V = x[:pb.iN].reshape(nV, 3)
        pr = proj(V)
        T, Ns = pr[0], pr[1]
        act = np.asarray(pr[2], bool) if len(pr) > 2 else np.ones(nV, bool)
        smp = None
        if pb.dmax is not None and cfg.departure_at_centres:
            ps = proj(pb.sample_points(V))
            smp = (ps[0], ps[1], np.asarray(ps[2], bool) if len(ps) > 2 else np.ones(len(ps[0]), bool))
        ot = None
        if len(pb.outline_ids) and outline_project is not None:
            guard()
            Po, To = outline_project(V[pb.outline_ids])
            guard()
            Nso = Ns[pb.outline_ids]
            a = np.cross(To, Nso)
            a /= np.linalg.norm(a, axis=1)[:, None]
            ot = (Po, (a, Nso))
        return T, Ns, act, ot, smp

    def evaluate(x, tg):
        T, Ns, act, ot, smp = tg
        guard()
        A, c = pb.eq(x, ot)
        guard()
        G, g = pb.lim(x, (T, Ns, act) if pb.dmax is not None else None, smp, Ns)
        guard()
        return A, c, G, g

    def renorm(x):
        x = x.copy()
        N = x[pb.iN:pb.iC].reshape(pb.nF, 3)
        x[pb.iN:pb.iC] = (N / np.maximum(np.linalg.norm(N, axis=1), 1e-300)[:, None]).ravel()
        return x

    def residuals(c):
        core = float(np.abs(c[:pb.n_eq_core]).max())
        out = float(np.abs(c[pb.n_eq_core:]).max()) if len(c) > pb.n_eq_core else 0.0
        return core, out

    def qp(x, alpha, w_scale, active0, tg):
        guard()
        T, Ns, act, ot, _ = tg
        A, c, G, g = evaluate(x, tg)
        K, s = pb.soft(x, Ns, T, act, w_scale)
        guard()
        Af, Gf, Kf = (A @ P).tocsr(), (G @ P).tocsr(), (K @ P).tocsr()
        n = Af.shape[1]
        # broken limits are repaired as heavily weighted least-squares rows ("elastic"
        # restoration): they pull towards their bound but never override the exact rules or a
        # limit that holds, which stay hard
        B = np.flatnonzero(g < -cfg.limit_slack)
        wb = np.sqrt(cfg.restoration_weight)
        Kb = sp.vstack([Kf, wb * Gf[B]], format="csr") if len(B) else Kf
        sb = np.r_[s, -wb * g[B]] if len(B) else s
        Q = (Kb.T @ Kb + cfg.delta ** 2 * sp.identity(n)).tocsc()
        q = -(Kb.T @ sb)
        # start from held limits at their bound (and the last step's set if still near it);
        # nearly-active limits join only if the step would break them
        held_now = g >= -cfg.limit_slack
        at = held_now & (g <= cfg.limit_slack)
        W = set(np.flatnonzero(at).tolist()) | {i for i in active0 if i < len(g) and held_now[i]
                                                 and g[i] < cfg.active_margin}
        dx, short, kkt_res, row_res, fallback = None, 0.0, 0.0, 0.0, False
        w_used = []
        for _ in range(cfg.max_active_rounds):
            guard()
            Wl = sorted(W)
            w_used = Wl                                     # the working set of this (latest) solve
            M = sp.vstack([Af, Gf[Wl]], format="csr") if Wl else Af
            r = np.r_[-alpha * c, -g[Wl]] if Wl else -alpha * c
            # normal step: the smallest change that achieves as much of the requested rule and limit
            # progress as the linearised rows allow (they may be more rows than unknowns, or dependent)
            # damped least squares through the augmented system (deterministic; never divides
            # dependent rows by tiny numbers)
            scale = max(1.0, float(abs(M).max()) ** 2)
            dn = damped_least_squares(M, r, cfg.ls_reg * scale, guard=guard)
            guard()
            if not np.isfinite(dn).all():
                return None, sorted(W), dict(shortfall=np.inf)
            b = M @ dn                                      # achievable targets: always consistent
            short = float(np.abs(b - r).max() / max(1.0, float(np.abs(r).max())))
            # second part: the best nice-to-have step that meets the achievable targets b, from the
            # (regularised) KKT system [[Q, -M^T], [M, eps I]]; its small leftover row error
            # M dx - b (eps times the multipliers) is then removed by one damped least-squares
            # correction, so the rows hold to rounding
            KKT = sp.bmat([[Q, -M.T], [M, cfg.kkt_reg * scale * sp.identity(M.shape[0])]], format="csc")
            rhs = np.r_[-q, b]
            guard()
            sol = spla.spsolve(KKT, rhs)
            guard()
            if not np.isfinite(sol).all():
                dx, nu, kkt_res, fallback = dn, np.zeros(M.shape[0]), np.inf, True
            else:
                dx, nu = sol[:n], sol[n:]
                kkt_res = float(np.abs(KKT @ sol - rhs).max() / max(1.0, float(np.abs(rhs).max())))
                guard()
                corr = damped_least_squares(M, b - M @ dx, cfg.ls_reg * scale, guard=guard)
                guard()
                dx = dx + corr
                fallback = False
            row_res = float(np.abs(M @ dx - b).max() / max(1.0, float(np.abs(b).max())))
            if row_res > cfg.kkt_consistency:               # dn meets b to rounding by construction
                dx, fallback = dn, True
                row_res = float(np.abs(M @ dx - b).max() / max(1.0, float(np.abs(b).max())))
            mu = nu[Af.shape[0]:]
            # a limit pulling the wrong way is released -- unless it is broken now: those stay
            # until repaired
            free_mu = list(zip(mu, Wl))
            if free_mu and min(free_mu)[0] < -cfg.release_tol * max(1.0, float(np.abs(mu).max())):
                W.discard(min(free_mu)[1])
                continue
            pred = g + Gf @ dx
            viol = [i for i in np.flatnonzero((pred < -1e-10) & held_now) if i not in W]
            if not viol:
                break
            W.add(int(min(viol, key=lambda i: pred[i])))     # the limit this step would break most
        info = dict(shortfall=short, kkt_residual=kkt_res, row_residual=row_res, fallback=bool(fallback))
        if cfg.blocking_limit:
            # W_used produced dx; additions or releases after the last solve are pending
            info.update(w_used=list(w_used), pending_add=sorted(set(W) - set(w_used)),
                        pending_remove=sorted(set(w_used) - set(W)))
        return P @ dx, sorted(W), info

    # restoration runs in episodes: one starts whenever the limits, measured against the
    # current targets, are broken (at the seed, or after re-projection moved a target)
    episodes, ep = [], None

    def track(step, gnow):
        nonlocal ep
        broken = float(np.clip(-gnow, 0, None).sum())
        if gnow.min() < -cfg.limit_slack:
            if ep is None:
                ep = dict(start=step, best=broken, stale=0, stalled=False)
            elif broken < ep["best"] * (1 - 1e-9):
                ep["best"], ep["stale"] = broken, 0
            else:
                ep["stale"] += 1
                ep["stalled"] |= ep["stale"] >= cfg.restoration_patience
        elif ep is not None:
            episodes.append(dict(start=ep["start"], end=step, result="succeeded", stalled=ep["stalled"]))
            ep = None

    hist, best, best_feas = [], None, None
    rejected = None                                       # P1b: the blocker of a rejected final step
    reason, note = "max_iters", ""
    active, lin = [], 0.0

    def judge(V, fl, ct, gt, core, out):
        """Label an iterate feasible / qualifying, retain the best of each, and say
        whether it meets the convergence test."""
        nonlocal best, best_feas
        guard()
        merit_now = float(0.5 * (ct @ ct) + 0.5 * np.square(np.clip(-gt, 0, None)).sum())
        feasible = core <= cfg.tol_feasible and out <= cfg.tol_feasible and gt.min() >= -cfg.limit_slack
        qualifies = feasible and fl <= cfg.flat_gate
        if qualifies and accept is not None:
            guard()                                        # no acceptance check starts after the deadline
            qualifies = bool(accept(V.copy()))
        guard()                                            # judged after the deadline: nothing is kept
        if feasible and (best_feas is None or (fl, merit_now) < best_feas[:2]):
            best_feas = (fl, merit_now, V.copy())
        if qualifies and (best is None or (fl, merit_now) < best[:2]):
            best = (fl, merit_now, V.copy())
        return qualifies, qualifies and core <= cfg.tol_exact and out <= cfg.tol_outline

    g_kept, x_kept = None, x                               # Increment 15: the kept iterate and its limits

    def keep_record(steps):
        state.update(V_kept=x[:pb.iN].reshape(nV, 3).copy(), best=best, best_feas=best_feas, steps=steps, hist=hist)
        if on_keep is not None:
            payload = dict(V=x[:pb.iN].reshape(nV, 3).copy(), best=None if best is None else best[2].copy(),
                           best_feasible=None if best_feas is None else best_feas[2].copy(), iterations=steps,
                           qualifying=best is not None)
            guard()                                        # Increment 16: no save starts after the deadline
            on_keep(payload)
        guard()                                            # a save that ends after the deadline stops the solve

    it, done0, gl = 0, False, None
    # the seed is iterate 0: it is judged like every other iterate, and a seed that
    # already meets the convergence test is returned at once
    tg = targets(x)
    _, c, _, g = evaluate(x, tg)
    V = x[:pb.iN].reshape(nV, 3)
    core0, out0 = residuals(c)
    _, done0 = judge(V.copy(), planarity_residuals(V, F)["norm_max"], c, g, core0, out0)
    g_kept = g
    keep_record(0)
    for it in (range(1, cfg.iters_main + cfg.iters_polish + 1) if not done0 else ()):
        guard()
        polish = it > cfg.iters_main
        w_scale = cfg.decay ** (it - cfg.iters_main) if polish else 1.0
        tg = targets(x)
        _, c, _, g = evaluate(x, tg)
        track(it - 1, g)                               # the limits as these targets measure them
        alpha = cfg.reduction if (not polish and np.abs(c).max() > cfg.reduction_until) else 1.0
        dx, active, lin = qp(x, alpha, w_scale, active, tg)
        if dx is None:
            reason = "singular step"
            break
        held = g >= -cfg.limit_slack
        merit0 = 0.5 * (c @ c) + 0.5 * float(np.square(np.clip(-g, 0, None)).sum())
        t, ok = 1.0, False
        blocker, t0 = None, 1.0
        if cfg.blocking_limit:
            # candidates: limits clearly away from their bound, outside the set that produced dx,
            # that the step would lower; each would reach its bound at t_i (linear prediction)
            _, _, Gs, _ = evaluate(x, tg)
            blocker, t0 = blocking_candidate(g, Gs @ dx, lin["w_used"], cfg.limit_slack)
            t = t0
        trials = []                                    # blocking rule on: why each refused trial failed
        for _ in range(cfg.max_backtracks + 1):
            guard()
            xt = renorm(x + t * dx)
            _, ct, _, gt = evaluate(xt, tg)
            merit = 0.5 * (ct @ ct) + 0.5 * float(np.square(np.clip(-gt, 0, None)).sum())
            held_ok = gt[held] >= -cfg.limit_slack
            merit_ok = merit <= merit0 * (1 + 1e-9) + 1e-30
            if held_ok.all() and merit_ok:
                ok = True
                break
            if cfg.blocking_limit:
                broken = np.flatnonzero(held)[~held_ok]
                trials.append(dict(t=t, merit_ok=bool(merit_ok),
                                   held_broken=[(int(i), float(g[i]), float(gt[i])) for i in broken]))
            t *= 0.5
        if not ok:
            reason = "no acceptable step"
            if cfg.blocking_limit:
                rejected = dict(step=it, blocker=blocker, t0=t0, post_update=list(active),
                                carry=carry_after(active, blocker, False), trials=trials)
            break
        guard()                                        # a step finished after the deadline is not kept
        active = carry_after(active, blocker, True) if cfg.blocking_limit else active
        x = xt
        V = x[:pb.iN].reshape(nV, 3)
        fl = planarity_residuals(V, F)["norm_max"]
        _, ct, _, gt = evaluate(x, targets(x))          # residuals at the new targets
        core, out = residuals(ct)
        gmin = float(gt.min())
        qualifies, done = judge(V, fl, ct, gt, core, out)
        x_kept, g_kept = x, gt                         # judged in time: this step is kept
        hist.append(dict(step=it, flatness=fl, exact=core, outline=out, min_limit=gmin, active=len(active),
                         step_length=t, **lin))
        if cfg.blocking_limit:
            hist[-1].update(blocker=blocker, t0=t0, carry=list(active), trials=trials)
        keep_record(len(hist))
        if progress is not None and progress(it, fl, out, gmin) is False:
            reason = "cancelled"
            break
        guard()                                        # callbacks that end after the deadline stop the solve
        if done:
            reason = "converged"
            break
    if done0:
        reason = "converged"
    _, _, _, gl = evaluate(x, targets(x))            # the limits where the solve ended
    track(it, gl)
    if ep is not None:                                     # still broken when the solve ended
        episodes.append(dict(start=ep["start"], end=it, result="failed", stalled=ep["stalled"],
                             broken=int((gl < -cfg.limit_slack).sum())))
    if not episodes:
        restoration = "not needed"
    elif episodes[-1]["result"] == "failed":
        restoration = f"failed ({episodes[-1]['broken']} limits still broken)"
    else:
        restoration = f"succeeded at step {episodes[-1]['end']}" + (
            " after a stall" if any(e["stalled"] for e in episodes) else "")
    if len(episodes) > 1:
        restoration += f" ({len(episodes)} episodes)"
    if best is not None:
        Vout = best[2]
    else:
        Vout = x[:pb.iN].reshape(nV, 3).copy()
        if reason == "cancelled":
            note = "no qualifying iterate"
    gone = []
    if dropped and outline_project is not None:
        guard()
        Pd = outline_project(V0[dropped])[0]
        guard()
        gone = [(int(v), float(d)) for v, d in zip(dropped, np.linalg.norm(Pd - V0[dropped], axis=1))]
    return ConstrainedResult(Vout, reason == "converged", it, reason, best is not None, restoration, hist, note,
                             flipped, None if best_feas is None else best_feas[2], gone, episodes, rejected)


def solve_constrained(V0, F, polylines, surface_project, config: ConstrainedConfig = None,
                      outline_ids=None, outline_project=None, fixed_ids=None,
                      progress: Optional[Callable] = None,
                      accept: Optional[Callable] = None, triangle_faces=None,
                      deadline: Optional[float] = None, on_keep: Optional[Callable] = None) -> ConstrainedResult:
    """triangle_faces: (P5b) triangles sharing the mesh's vertices, each given one limit row so it cannot flip relative to
    its starting normal; None adds nothing and leaves every step as it was.
    accept(V) -> bool: the caller's final-only gates (aspect, fairness,
    coverage, ...); an iterate qualifies only if it also passes them.
    surface_project(P) -> (T, Ns) or (T, Ns, active): nearest reference
    points and unit normals; `active` False switches off the departure rows
    (or the soft pull) for that vertex (slide-off). outline_project(P) ->
    (nearest points, unit tangents) for the sliding vertices. progress(step,
    flatness, outline residual, smallest limit) may return False to cancel. deadline: a time.perf_counter()
    value (Increment 15); the solve stops at it and keeps only iterates finished and judged before it, and
    `iterations` is then the number of kept steps. on_keep(record): called with the kept state (current,
    best qualifying and best feasible corners, kept steps) whenever an iterate is kept, so a caller can save
    it and still have it if the process is stopped from outside."""
    state = {}
    try:
        res = _solve_constrained(V0, F, polylines, surface_project, config, outline_ids, outline_project, fixed_ids,
                                 progress, accept, triangle_faces, deadline, on_keep, state)
        if deadline is not None and time.perf_counter() >= deadline:
            raise _TimeUp                      # through the return: an answer completed after the deadline is not kept
        return res
    except _TimeUp:
        best, best_feas = state.get("best"), state.get("best_feas")
        V = best[2] if best is not None else state.get("V_kept", np.asarray(V0, float)).copy()
        return ConstrainedResult(V, False, state.get("steps", 0), "time limit", best is not None,
                                 "not assessed: the deadline passed", list(state.get("hist", [])), "",
                                 bool(state.get("flipped", False)), None if best_feas is None else best_feas[2])
