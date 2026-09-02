"""
Guided-projection / Shape-Up style local-global solver.

Per iteration:
  1. LOCAL step: each constraint independently computes its closest
     feasible target for the vertices it touches (planarity -> best-fit
     plane point, proximity -> closest surface point, fairness -> neighbor
     average, edge-length -> rescaled edge, boundary/feature -> curve
     projection).
  2. GLOBAL step: solve one shared sparse linear system (prefactorized
     once) that reconciles all local targets in a joint least-squares
     sense, per coordinate (x, y, z independently, same matrix).

This is fundamentally different from alternating COMPAS planarization +
surface snapping: there, planarization is solved to completion, then the
result is snapped back to the surface (often destroying the planarity just
achieved), and the two never see each other's objective. Here every
constraint is a term in ONE energy solved jointly every step, so they
converge to a mutual compromise instead of fighting turn by turn.

Weight continuation: constraint weights can be ramped over iterations
(e.g. planarity weight increased gradually) to avoid getting stuck in a
poor local optimum from an aggressive start.
"""
from __future__ import annotations
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from collections import deque
from dataclasses import dataclass, field
from typing import List, Dict, Callable, Optional
import time

from .constraints import ConstraintTerm
from .surface_geometry import project_batch as _project_batch


@dataclass
class SolverConfig:
    max_iters: int = 200
    tol_planarity: float = 1e-5        # max face non-planarity to call it converged
    tol_step: float = 1e-7             # max vertex displacement between iters
    weight_schedule: Optional[Dict[str, Callable[[int], float]]] = None
    verbose: bool = True
    relaxation: float = 1.0   # >1.0 = over-relaxation (accelerates plain
                               # local-global, which otherwise only
                               # converges linearly, ~0.98/iter on the MVP
                               # test mesh). Ignored when use_anderson=True.
                               # Keep in (1.0, 1.9); values near/above 2
                               # typically diverge.
    use_anderson: bool = False   # opt-in: Anderson acceleration (Walker &
                                   # Ni 2011 Type-II, least-squares mixing)
                                   # in place of `relaxation`. Default OFF
                                   # so existing behavior/tests don't
                                   # silently change -- see TASKS.md Task 2.
                                   #
                                   # BENCHMARKED, NOT RECOMMENDED (see
                                   # scripts/bench_task2_convergence.py and
                                   # runs/task2_bench/result.json): on the
                                   # canonical 5x5/densify=1 saddle case,
                                   # 150 iterations, none of memory in
                                   # {3, 5} x beta in {0.5, 1.0} beat plain
                                   # relaxation by the pre-registered bar
                                   # (>=10% lower max planarity error while
                                   # not regressing envelope error by more
                                   # than 10%). memory=5, beta=0.5 came
                                   # closest (~4% lower planarity, ~25%
                                   # lower envelope simultaneously) but
                                   # also had a ~6x larger max_step than
                                   # plain at the same iteration, i.e. it
                                   # was less settled, not clearly further
                                   # along a better trajectory. This is an
                                   # available-but-unproven opt-in, not a
                                   # working speedup -- do not enable by
                                   # default or recommend without re-tuning
                                   # and re-benchmarking first.
    anderson_memory: int = 5      # number of previous iterates to mix over
    anderson_beta: float = 1.0    # mixing parameter (1.0 = standard AA)


@dataclass
class IterationRecord:
    iteration: int
    max_planarity_error: float
    mean_planarity_error: float
    max_envelope_error: float
    mean_envelope_error: float
    max_step: float
    energy: float
    elapsed_s: float


class GuidedProjectionSolver:
    def __init__(self, mesh, surface, constraints: List[ConstraintTerm], config: SolverConfig):
        self.mesh = mesh
        self.surface = surface
        self.constraints = constraints
        self.config = config
        self.n = mesh.n_vertices()
        self._assemble_selector_matrices()
        self.history: List[IterationRecord] = []

    # -- assembly ------------------------------------------------------

    def _assemble_selector_matrices(self):
        """Build S_i (sparse, rows_i x n) once per constraint; these never
        change since they only depend on mesh topology, not geometry."""
        self._S = []
        for term in self.constraints:
            blocks = []
            for row in term.rows:
                k = len(row)
                S = sp.lil_matrix((k, self.n))
                for r, v in enumerate(row):
                    S[r, v] = 1.0
                blocks.append(S.tocsr())
            self._S.append(blocks)

    def _current_weight(self, term: ConstraintTerm, it: int) -> float:
        if self.config.weight_schedule and term.name in self.config.weight_schedule:
            return self.config.weight_schedule[term.name](it)
        return term.weight

    def _build_global_matrix(self, it: int) -> sp.csr_matrix:
        A = sp.lil_matrix((self.n, self.n))
        for term, blocks in zip(self.constraints, self._S):
            w = self._current_weight(term, it)
            if w <= 0:
                continue
            for S in blocks:
                A += w * (S.T @ S)
        A = A.tocsr()
        # tiny regularization for numerical safety (keeps matrix SPD even
        # if some vertex is under-constrained at low iteration weights)
        A = A + 1e-10 * sp.eye(self.n)
        return A

    # -- main loop -------------------------------------------------------

    def solve(self, V0: np.ndarray) -> np.ndarray:
        V = V0.copy()
        cfg = self.config

        # Anderson acceleration history (only used if cfg.use_anderson).
        # Bounded deques of the last (anderson_memory + 1) flattened
        # iterates/residuals of the fixed-point map g(V) = Vraw.
        aa_x_hist: deque = deque(maxlen=cfg.anderson_memory + 1)
        aa_r_hist: deque = deque(maxlen=cfg.anderson_memory + 1)

        # Weights can change under continuation, so rebuild + refactorize
        # the matrix whenever the schedule says weights moved. For the MVP
        # we rebuild every iteration (still cheap at this mesh size); for
        # larger meshes, cache-by-weight-signature or freeze weights after
        # a warmup phase and factorize once.
        for it in range(cfg.max_iters):
            t0 = time.time()
            A = self._build_global_matrix(it)
            solve_fn = spla.factorized(A.tocsc())

            bx = np.zeros(self.n)
            by = np.zeros(self.n)
            bz = np.zeros(self.n)
            energy = 0.0

            for term, blocks in zip(self.constraints, self._S):
                w = self._current_weight(term, it)
                if w <= 0:
                    continue
                targets = term.local_targets(V)
                for S, row, tgt in zip(blocks, term.rows, targets):
                    pts = V[row]
                    energy += w * float(np.sum((pts - tgt) ** 2))
                    bx += w * (S.T @ tgt[:, 0])
                    by += w * (S.T @ tgt[:, 1])
                    bz += w * (S.T @ tgt[:, 2])

            Vraw = np.empty_like(V)
            Vraw[:, 0] = solve_fn(bx)
            Vraw[:, 1] = solve_fn(by)
            Vraw[:, 2] = solve_fn(bz)

            if cfg.use_anderson:
                x_k = V.reshape(-1)
                g_k = Vraw.reshape(-1)
                r_k = g_k - x_k

                aa_x_hist.append(x_k)
                aa_r_hist.append(r_k)

                if len(aa_r_hist) >= 2:
                    dF = np.stack([aa_r_hist[i] - aa_r_hist[i - 1]
                                    for i in range(1, len(aa_r_hist))], axis=1)
                    dX = np.stack([aa_x_hist[i] - aa_x_hist[i - 1]
                                    for i in range(1, len(aa_x_hist))], axis=1)
                    gamma, *_ = np.linalg.lstsq(dF, r_k, rcond=None)
                    beta = cfg.anderson_beta
                    x_new = x_k + beta * r_k - (dX + beta * dF) @ gamma
                else:
                    x_new = g_k  # cold start: first step is a plain fixed-point step
                Vnew = x_new.reshape(self.n, 3)
            else:
                omega = cfg.relaxation
                Vnew = V + omega * (Vraw - V) if omega != 1.0 else Vraw

            max_step = float(np.max(np.linalg.norm(Vnew - V, axis=1)))
            V = Vnew

            planarity_err = face_planarity_error(V, self.mesh.F)
            envelope_err = envelope_error(V, self.surface)

            rec = IterationRecord(
                iteration=it,
                max_planarity_error=float(planarity_err.max()),
                mean_planarity_error=float(planarity_err.mean()),
                max_envelope_error=float(envelope_err.max()),
                mean_envelope_error=float(envelope_err.mean()),
                max_step=max_step,
                energy=energy,
                elapsed_s=time.time() - t0,
            )
            self.history.append(rec)
            if cfg.verbose and (it % 10 == 0 or it == cfg.max_iters - 1):
                print(f"[it {it:4d}] planarity(max)={rec.max_planarity_error:.3e} "
                      f"envelope(max)={rec.max_envelope_error:.3e} "
                      f"step={rec.max_step:.3e} energy={rec.energy:.4e}")

            if rec.max_planarity_error < cfg.tol_planarity and max_step < cfg.tol_step:
                if cfg.verbose:
                    print(f"Converged at iteration {it}.")
                break

        return V

    def converged(self) -> bool:
        if not self.history:
            return False
        last = self.history[-1]
        return (last.max_planarity_error < self.config.tol_planarity and
                last.max_step < self.config.tol_step)


# ---------------------------------------------------------------------------
# Error metrics (also used by visualize.py / report.py)
# ---------------------------------------------------------------------------

def face_planarity_error(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    """Per-face planarity deviation: RMS distance of the 4 vertices to
    their best-fit plane, normalized by a representative edge length so
    the metric is roughly scale-invariant. Vectorized via a batched SVD
    (numerically verified identical to the old per-face loop -- see
    scratchpad/verify_vectorization.py from the Task 2 speedup)."""
    pts = V[F]                                    # (n_faces, 4, 3)
    c = pts.mean(axis=1, keepdims=True)
    centered = pts - c
    _, _, Vt = np.linalg.svd(centered)             # Vt: (n_faces, 3, 3)
    normal = Vt[:, 2, :]                            # least-significant singular vector
    dist = np.einsum('nij,nj->ni', centered, normal)
    scale = np.linalg.norm(pts[:, 0, :] - pts[:, 2, :], axis=1) + 1e-12
    return np.sqrt(np.mean(dist ** 2, axis=1)) / scale


def envelope_error(V: np.ndarray, surface) -> np.ndarray:
    """Per-vertex distance to the reference surface (the 'permitted
    surface envelope' deviation). Vectorized via the project_batch helper
    (fast path if the surface implements .project_batch, otherwise falls
    back to one .project() call per vertex -- see
    surface_geometry.project_batch), so surfaces implementing only the
    documented .project()/.eval() interface still work."""
    proj = _project_batch(surface, V)
    return np.linalg.norm(V - proj, axis=1)
