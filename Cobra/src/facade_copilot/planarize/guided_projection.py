"""
Guided projection (Tang, Sun, Gomes, Wallner, Pottmann 2014, "Form-finding
with Polyhedral Meshes Made Simple").

Why this exists alongside the local-global solver in solver.py
--------------------------------------------------------------
solver.py projects every face onto its best-fit plane and reconciles the
results in one weighted least-squares step. Planarity is therefore a SOFT
term competing with edge-length, aspect and fairness terms. On this
project's reference gridshell that competition was won by planarity in the
worst way: with the planarity weight ramped to 400 against shape weights of
0.01-0.02, the solver bought flatness by collapsing panel edges, because a
sliver is very nearly planar. Panels reached 2.4mm out-of-plane while the
worst aspect ratio went from 2.67 to 88.

Tang et al. restructure the problem so that cannot happen:

  * Face NORMALS become variables alongside vertex positions. Planarity is
    then the quadratic constraint n_k . (v_i - v_j) = 0 for each edge of
    face k, plus the unit constraint n_k . n_k = 1. Both are at most
    quadratic, so they linearize exactly and cheaply.
  * Those are HARD constraints, satisfied to machine precision, not terms
    in a weighted sum.
  * Fairness is NOT minimized. It is a Tikhonov regularizer that selects
    WHICH point of the constraint manifold the iteration converges to. The
    paper is explicit: "we do not try to find a minimum of the fairness
    energy but use it only for regularization."

So planarity and grid quality stop competing: planarity says where the
solution must lie, fairness says where on that set to land. Convergence is
a regularized Newton method and takes ~10 iterations rather than thousands.

Each round solves
    (H^T H + K^T K + eps^2 I) x = H^T r + K^T s + eps^2 x*
with H the linearized hard constraints, K the soft/fairness rows, and x*
the previous iterate (paper eq. 3, eps = 0.001).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from .surface_geometry import QuadMesh, project_batch


@dataclass
class GPConfig:
    """Weights follow the paper's own table (its Fig. 9): hard constraints
    at 1, proximity soft at ~0.1, fairness decaying over iterations."""
    max_iters: int = 30
    epsilon: float = 1e-3            # Tikhonov term, paper's eps
    w_planarity: float = 1.0
    w_unit_normal: float = 1.0
    w_boundary: float = 1.0          # hard: boundary glides on its curve
    w_proximity: float = 0.5         # soft: stay near the reference surface
    eps_fair: float = 0.5            # fairness regularizer, iteration 0
    fair_decay: float = 0.9          # eps_fair * decay**iteration
    w_edge_length: float = 0.0       # HARD: l_e^2 = |v_a - v_b|^2 (paper 3.5)
    w_edge_target: float = 0.0       # SOFT: hold l_e near its design value
    tol_planarity: float = 1e-9
    verbose: bool = False


@dataclass
class GPRecord:
    iteration: int
    max_planarity: float        # max |n.(vi-vj)| over faces, model units
    mean_planarity: float
    max_step: float
    fair_weight: float


class GuidedProjection:
    def __init__(self, mesh: QuadMesh, surface=None, config: Optional[GPConfig] = None,
                 boundary_segments: Optional[np.ndarray] = None,
                 fixed: Optional[np.ndarray] = None):
        self.mesh = mesh
        self.surface = surface
        self.cfg = config or GPConfig()
        self.boundary_segments = (None if boundary_segments is None
                                  else np.asarray(boundary_segments, dtype=float))
        self.nV = int(mesh.V.shape[0])
        self.nF = int(mesh.F.shape[0])
        self.nE = int(mesh.edges.shape[0])
        self.use_edges = (self.cfg.w_edge_length > 0.0)
        self.nX = 3 * self.nV + 3 * self.nF + (self.nE if self.use_edges else 0)
        self.fixed = (np.zeros(0, dtype=np.intp) if fixed is None
                      else np.asarray(fixed, dtype=np.intp))
        self.history: List[GPRecord] = []
        self._neighbors = self._vertex_neighbors()
        self._fair_rows = self._build_fairness_rows()

    # -- indexing ---------------------------------------------------------

    def _vi(self, i):  # vertex i's three columns
        return 3 * i, 3 * i + 1, 3 * i + 2

    def _ni(self, k):  # face k's normal columns
        base = 3 * self.nV + 3 * k
        return base, base + 1, base + 2

    def _li(self, e):  # edge e's length variable
        return 3 * self.nV + 3 * self.nF + e

    # -- topology ---------------------------------------------------------

    def _vertex_neighbors(self) -> List[List[int]]:
        adj = [set() for _ in range(self.nV)]
        for f in self.mesh.F:
            m = len(f)
            for i in range(m):
                a, b = int(f[i]), int(f[(i + 1) % m])
                adj[a].add(b)
                adj[b].add(a)
        return [sorted(s) for s in adj]

    def _opposite_pairs(self, v: int, nbrs: Sequence[int]) -> Optional[Tuple]:
        """For a valence-4 vertex of a quad mesh, split its neighbours into
        the two OPPOSITE pairs (the two grid directions through v).

        Two neighbours are adjacent around v when they share a face with v,
        and opposite when they do not. The paper's valence-4 fairness energy
        is a second difference along each grid direction, which only means
        anything with the pairing done this way -- it is what keeps mesh
        polylines straight rather than merely averaging the star.
        """
        shares = {n: set() for n in nbrs}
        for f in self.mesh.F:
            fl = [int(x) for x in f]
            if v not in fl:
                continue
            for n in nbrs:
                if n in fl:
                    shares[n].add(tuple(sorted(fl)))
        a = nbrs[0]
        opp = [n for n in nbrs[1:] if not (shares[a] & shares[n])]
        if len(opp) != 1:
            return None
        b = opp[0]
        rest = [n for n in nbrs if n not in (a, b)]
        if len(rest) != 2:
            return None
        return (a, b), (rest[0], rest[1])

    # -- soft rows (K, s): fairness ---------------------------------------

    def _build_fairness_rows(self):
        """Rows of the fairness energy ||Kx - s||^2. Purely topological, so
        built once. Interior vertices only: fairing a boundary vertex would
        drag it off the curve it is meant to glide along."""
        boundary = set(int(b) for b in self.mesh.boundary.tolist())
        rows = []
        for v in range(self.nV):
            if v in boundary:
                continue
            nbrs = self._neighbors[v]
            if len(nbrs) == 4:
                pairs = self._opposite_pairs(v, nbrs)
                if pairs is not None:
                    for (p, q) in pairs:
                        # v - (w_p + w_q)/2
                        rows.append(((v, 1.0), (p, -0.5), (q, -0.5)))
                    continue
            if len(nbrs) >= 2:
                w = -1.0 / len(nbrs)
                rows.append(((v, 1.0), *[(n, w) for n in nbrs]))
        return rows

    def _fairness_matrix(self, weight: float):
        if weight <= 0 or not self._fair_rows:
            return sp.csr_matrix((0, self.nX)), np.zeros(0)
        I, J, D = [], [], []
        r = 0
        for row in self._fair_rows:
            for c in range(3):                      # x, y, z independently
                for (v, coef) in row:
                    I.append(r)
                    J.append(3 * v + c)
                    D.append(weight * coef)
                r += 1
        K = sp.coo_matrix((D, (I, J)), shape=(r, self.nX)).tocsr()
        return K, np.zeros(r)

    # -- soft rows: proximity to the reference surface ---------------------

    def _proximity_matrix(self, X: np.ndarray):
        """Linearized as point-to-TANGENT-PLANE, per the paper: one linear
        row per vertex, n.(v - p) = 0 with p the closest surface point.
        A plain point-to-point pull would over-constrain the vertex, fixing
        it where it currently projects instead of letting it slide along the
        surface -- and sliding is exactly the freedom planarization needs."""
        w = self.cfg.w_proximity
        if self.surface is None or w <= 0:
            return sp.csr_matrix((0, self.nX)), np.zeros(0)
        V = X[:3 * self.nV].reshape(self.nV, 3)
        free = np.setdiff1d(np.arange(self.nV), self.mesh.boundary)
        if self.fixed.size:
            free = np.setdiff1d(free, self.fixed)
        if not len(free):
            return sp.csr_matrix((0, self.nX)), np.zeros(0)
        P = project_batch(self.surface, V[free])
        N = self._surface_normals(V[free], P)
        I, J, D, s = [], [], [], []
        for r, (vi, p, n) in enumerate(zip(free, P, N)):
            for c in range(3):
                I.append(r)
                J.append(3 * int(vi) + c)
                D.append(w * n[c])
            s.append(w * float(np.dot(n, p)))
        K = sp.coo_matrix((D, (I, J)), shape=(len(free), self.nX)).tocsr()
        return K, np.asarray(s)

    def _edge_target_matrix(self):
        """Soft pull of each edge length toward its DESIGN value. This is
        what preserves the architect's grid: it is a target, not a bound, so
        the solver may still redistribute lengths where planarity demands
        it -- but paying for that redistribution stops a collapse from being
        free."""
        w = self.cfg.w_edge_target
        if w <= 0 or not self.use_edges:
            return sp.csr_matrix((0, self.nX)), np.zeros(0)
        I, J, D = [], [], []
        for e in range(self.nE):
            I.append(e); J.append(self._li(e)); D.append(w)
        K = sp.coo_matrix((D, (I, J)), shape=(self.nE, self.nX)).tocsr()
        return K, w * self._edge_targets

    def _surface_normals(self, V: np.ndarray, P: np.ndarray) -> np.ndarray:
        """Unit normal of the reference surface at each projected point.
        Estimated by finite differences of the projection map, which works
        for any surface exposing project()/project_batch -- no analytic
        derivative required, so MeshSurface is supported unchanged."""
        d = V - P
        norm = np.linalg.norm(d, axis=1)
        good = norm > 1e-9
        N = np.zeros_like(d)
        N[good] = d[good] / norm[good, None]
        if (~good).any():
            # vertex already on the surface: probe a small offset to recover
            # the normal direction rather than leaving a zero row
            eps = max(1e-4, 1e-6 * float(np.abs(P).max() + 1.0))
            idx = np.where(~good)[0]
            probe = P[idx] + eps * np.array([0.0, 0.0, 1.0])
            back = project_batch(self.surface, probe)
            dd = probe - back
            nn = np.linalg.norm(dd, axis=1)
            ok = nn > 1e-12
            N[idx[ok]] = dd[ok] / nn[ok, None]
            N[idx[~ok]] = np.array([0.0, 0.0, 1.0])
        return N

    # -- hard rows (H, r) --------------------------------------------------

    def _hard_rows(self, X: np.ndarray):
        cfg = self.cfg
        V = X[:3 * self.nV].reshape(self.nV, 3)
        Nrm = X[3 * self.nV:3 * self.nV + 3 * self.nF].reshape(self.nF, 3)
        I, J, D, r = [], [], [], []
        row = 0

        # 1. unit normals: n.n = 1  ->  2 n_prev . n = n_prev.n_prev + 1
        w = cfg.w_unit_normal
        if w > 0:
            for k in range(self.nF):
                n = Nrm[k]
                cols = self._ni(k)
                for c in range(3):
                    I.append(row); J.append(cols[c]); D.append(w * 2.0 * n[c])
                r.append(w * (float(n @ n) + 1.0))
                row += 1

        # 2. planarity: n_k . (v_i - v_j) = 0 for every edge of face k.
        #    Bilinear, so the linearization's right-hand side is exactly the
        #    current residual (the gradient contracted with x_n is 2*phi).
        w = cfg.w_planarity
        if w > 0:
            for k, f in enumerate(self.mesh.F):
                fl = [int(x) for x in f]
                m = len(fl)
                n = Nrm[k]
                ncols = self._ni(k)
                for e in range(m):
                    a, b = fl[e], fl[(e + 1) % m]
                    dv = V[a] - V[b]
                    for c in range(3):
                        I.append(row); J.append(ncols[c]); D.append(w * dv[c])
                        I.append(row); J.append(3 * a + c); D.append(w * n[c])
                        I.append(row); J.append(3 * b + c); D.append(-w * n[c])
                    r.append(w * float(n @ dv))
                    row += 1

        # 3. boundary glides on its curve: linearized as "v lies on the
        #    tangent line", two rows per vertex using directions across it.
        w = cfg.w_boundary
        if w > 0 and self.boundary_segments is not None and len(self.mesh.boundary):
            P0 = self.boundary_segments[:, 0, :]
            P1 = self.boundary_segments[:, 1, :]
            Dv = P1 - P0
            denom = np.maximum(np.einsum("ij,ij->i", Dv, Dv), 1e-30)
            for vi in self.mesh.boundary:
                v = V[int(vi)]
                t = np.clip(np.einsum("sj,sj->s", v[None, :] - P0, Dv) / denom,
                            0.0, 1.0)
                proj = P0 + t[:, None] * Dv
                d2 = np.einsum("sj,sj->s", proj - v, proj - v)
                s_i = int(np.argmin(d2))
                q, tangent = proj[s_i], Dv[s_i]
                tangent = tangent / max(np.linalg.norm(tangent), 1e-12)
                for u in self._perp_basis(tangent):
                    for c in range(3):
                        I.append(row); J.append(3 * int(vi) + c); D.append(w * u[c])
                    r.append(w * float(u @ q))
                    row += 1

        # 4. edge lengths as variables (paper 3.5): l_e^2 = |v_a - v_b|^2.
        #    Introducing them is what makes it possible to CONSTRAIN length
        #    at all. Without it nothing stops the solver buying planarity by
        #    collapsing an edge, since a sliver is very nearly planar -- the
        #    failure mode this project hit twice.
        w = cfg.w_edge_length
        if w > 0 and self.use_edges:
            L = X[3 * self.nV + 3 * self.nF:]
            for e, (a, b) in enumerate(self.mesh.edges):
                a, b = int(a), int(b)
                dv = V[a] - V[b]
                le = L[e]
                col = self._li(e)
                I.append(row); J.append(col); D.append(w * 2.0 * le)
                for c in range(3):
                    I.append(row); J.append(3 * a + c); D.append(-w * 2.0 * dv[c])
                    I.append(row); J.append(3 * b + c); D.append(w * 2.0 * dv[c])
                r.append(w * (le * le - float(dv @ dv)))
                row += 1

        # 5. explicitly fixed vertices, anchored to where they STARTED. (They
        #    used to target the current iterate, so "fixed" only damped each
        #    step and drift accumulated: 1.4 m over 25 iterations on the
        #    reference gridshell.) solve() also reinstates them exactly after
        #    each step, so they cannot drift at all.
        if self.fixed.size:
            anchor = getattr(self, "_fixed_anchor", None)
            for vi in self.fixed:
                target = V[int(vi)] if anchor is None else anchor[int(vi)]
                for c in range(3):
                    I.append(row); J.append(3 * int(vi) + c); D.append(1.0)
                    r.append(float(target[c]))
                    row += 1

        H = sp.coo_matrix((D, (I, J)), shape=(row, self.nX)).tocsr()
        return H, np.asarray(r)

    @staticmethod
    def _perp_basis(t: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        a = np.array([0.0, 0.0, 1.0])
        if abs(float(t @ a)) > 0.9:
            a = np.array([0.0, 1.0, 0.0])
        u1 = np.cross(t, a)
        u1 /= max(np.linalg.norm(u1), 1e-12)
        u2 = np.cross(t, u1)
        u2 /= max(np.linalg.norm(u2), 1e-12)
        return u1, u2

    # -- initialization ----------------------------------------------------

    def _initial_normals(self, V: np.ndarray) -> np.ndarray:
        p = V[self.mesh.F]
        cen = p - p.mean(axis=1, keepdims=True)
        _, _, Vt = np.linalg.svd(cen)
        n = Vt[:, 2, :]
        # orient consistently: agree with the Newell normal of the face
        newell = np.zeros_like(n)
        m = self.mesh.F.shape[1]
        for e in range(m):
            a = p[:, e, :]
            b = p[:, (e + 1) % m, :]
            newell += np.cross(a, b)
        flip = np.einsum("ij,ij->i", n, newell) < 0
        n[flip] *= -1.0
        return n

    # -- main loop ---------------------------------------------------------

    def planarity_residual(self, V: np.ndarray, Nrm: np.ndarray) -> np.ndarray:
        res = []
        m = self.mesh.F.shape[1]
        for k, f in enumerate(self.mesh.F):
            fl = [int(x) for x in f]
            n = Nrm[k]
            res.append(max(abs(float(n @ (V[fl[e]] - V[fl[(e + 1) % m]])))
                           for e in range(m)))
        return np.asarray(res)

    def solve(self, V0: Optional[np.ndarray] = None,
              record_iterates: bool = False) -> np.ndarray:
        """Run the guided projection. With `record_iterates`, the vertex
        positions after every iteration are kept in `self.iterates`, with
        index 0 the starting geometry. Recording stores copies and does not
        change the numerics, so iterate k equals a run truncated at
        max_iters=k (pinned by a test)."""
        self.history = []
        self.iterates = []
        V = (self.mesh.V if V0 is None else np.asarray(V0, dtype=float)).copy()
        parts = [V.ravel(), self._initial_normals(V).ravel()]
        if self.use_edges:
            E = self.mesh.edges
            self._edge_targets = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
            parts.append(self._edge_targets.copy())
        X = np.concatenate(parts)
        self._fixed_anchor = V.copy() if self.fixed.size else None
        if record_iterates:
            self.iterates.append(V.copy())
        eps = self.cfg.epsilon
        Ieps = sp.identity(self.nX, format="csr") * (eps ** 2)

        for it in range(self.cfg.max_iters):
            fair_w = self.cfg.eps_fair * (self.cfg.fair_decay ** it)
            H, r = self._hard_rows(X)
            Kf, sf = self._fairness_matrix(fair_w)
            Kp, sp_ = self._proximity_matrix(X)
            Kl, sl = self._edge_target_matrix()
            K = sp.vstack([Kf, Kp, Kl], format="csr")
            s = np.concatenate([sf, sp_, sl])

            A = (H.T @ H + K.T @ K + Ieps).tocsc()
            b = H.T @ r + (K.T @ s if K.shape[0] else 0.0) + (eps ** 2) * X
            X_new = spla.spsolve(A, b)
            if not np.isfinite(X_new).all():
                raise RuntimeError(
                    f"guided projection diverged at iteration {it}: the "
                    "normal equations became singular")

            if self.fixed.size:
                for vi in self.fixed:
                    X_new[3 * int(vi):3 * int(vi) + 3] = self._fixed_anchor[int(vi)]
            step = float(np.abs(X_new[:3 * self.nV] - X[:3 * self.nV]).max())
            X = X_new
            Vc = X[:3 * self.nV].reshape(self.nV, 3)
            Nc = X[3 * self.nV:3 * self.nV + 3 * self.nF].reshape(self.nF, 3)
            Nc = Nc / np.maximum(np.linalg.norm(Nc, axis=1), 1e-12)[:, None]
            X[3 * self.nV:3 * self.nV + 3 * self.nF] = Nc.ravel()

            if record_iterates:
                self.iterates.append(Vc.copy())
            pres = self.planarity_residual(Vc, Nc)
            rec = GPRecord(it, float(pres.max()), float(pres.mean()), step, fair_w)
            self.history.append(rec)
            if self.cfg.verbose:
                print(f"[gp {it:3d}] planarity max={rec.max_planarity:.3e} "
                      f"mean={rec.mean_planarity:.3e} step={step:.3e} "
                      f"fair={fair_w:.4f}")
            if rec.max_planarity < self.cfg.tol_planarity and step < self.cfg.tol_planarity:
                break

        return X[:3 * self.nV].reshape(self.nV, 3)
