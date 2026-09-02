"""
Guided-projection / Shape-Up style local-global solver.

Per iteration:
  1. LOCAL step: each constraint independently computes its closest
     feasible target for the vertices it touches (planarity -> best-fit
     plane point, proximity -> closest surface point, fairness -> neighbor
     average, edge-length -> rescaled edge, boundary/feature -> curve
     projection).
  2. GLOBAL step: reconcile all local targets in a joint least-squares
     sense, per coordinate (x, y, z independently, same system).

     That system is DIAGONAL, which is what makes the global step cheap.
     Every constraint addresses its vertices through a selector with
     exactly one nonzero per row (see ConstraintTerm.rows), so each
     S.T @ S is diagonal and so is their weighted sum. The global step is
     therefore an elementwise division: each vertex moves to the
     weighted average of every target that references it. No matrix
     assembly and no factorization -- see _build_global_diagonal, and
     test_solver_diagonal_equivalence.py which pins the property.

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
        """Precompute the per-term vertex-index map and diagonal weight,
        once. Both depend only on mesh topology, not geometry, so neither
        changes across iterations or under weight continuation.

        Replaces the explicit per-block sparse selector matrices S_i. Each
        S_i had exactly one nonzero per row, so it was only ever a gather
        (S @ x == x[row]) and a scatter (S.T @ y == scatter y into row) --
        both of which numpy does directly on the flattened index array,
        without materializing the matrix.
        """
        self._flat_rows: List[np.ndarray] = []
        self._diag_counts: List[np.ndarray] = []
        for term in self.constraints:
            self._check_selector_contract(term)
            if len(term.rows):
                flat = np.concatenate([np.asarray(r, dtype=np.intp).ravel()
                                       for r in term.rows])
            else:
                flat = np.zeros(0, dtype=np.intp)
            self._flat_rows.append(flat)
            # diagonal of sum_blocks(S.T @ S): how many local rows across
            # this whole term reference each vertex
            self._diag_counts.append(
                np.bincount(flat, minlength=self.n).astype(float))

    def _check_selector_contract(self, term: ConstraintTerm) -> None:
        """Reject any constraint whose rows are not pure selectors.

        The diagonal global step is valid only under that contract (see the
        module docstring). Enforcing it here, at the boundary where the
        solver first interprets `rows`, means a constraint that breaks the
        assumption fails loudly at construction rather than being silently
        misread as a selector and producing a wrong global step.
        """
        if not getattr(term, "selector_rows", True):
            raise NotImplementedError(
                f"Constraint '{term.name}' declares selector_rows=False, but the "
                "global step assumes pure selector rows (one nonzero per row), "
                "which is what makes the normal matrix diagonal. Supporting "
                "weighted or differencing rows requires restoring an explicit "
                "sparse assembly and linear solve in _build_global_diagonal/solve."
            )
        for row in term.rows:
            arr = np.asarray(row)
            if arr.ndim != 1:
                raise ValueError(
                    f"Constraint '{term.name}' has a {arr.ndim}-D row; selector "
                    "rows must be 1-D arrays of vertex indices.")
            if not np.issubdtype(arr.dtype, np.integer):
                raise ValueError(
                    f"Constraint '{term.name}' has rows of dtype {arr.dtype}; "
                    "selector rows must be integer vertex indices. Non-integer "
                    "entries suggest per-entry weights, which the diagonal "
                    "global step cannot represent.")
            if arr.size and (arr.min() < 0 or arr.max() >= self.n):
                raise ValueError(
                    f"Constraint '{term.name}' references vertex index outside "
                    f"[0, {self.n}).")

    def _current_weight(self, term: ConstraintTerm, it: int) -> float:
        if self.config.weight_schedule and term.name in self.config.weight_schedule:
            return self.config.weight_schedule[term.name](it)
        return term.weight

    def _build_global_diagonal(self, it: int) -> np.ndarray:
        """The diagonal of the global least-squares system at iteration
        `it`. See the module docstring for why it is diagonal."""
        # tiny regularization for numerical safety (keeps the system
        # nonsingular even if some vertex is under-constrained at low
        # iteration weights)
        diag = np.full(self.n, 1e-10)
        for term, counts in zip(self.constraints, self._diag_counts):
            w = self._current_weight(term, it)
            if w <= 0:
                continue
            diag += w * counts
        return diag

    def _build_global_matrix(self, it: int) -> sp.csr_matrix:
        """Explicit sparse form of the global system. Retained because it
        states the least-squares problem the diagonal path solves, and the
        equivalence test compares against it; `solve` does not use it."""
        return sp.diags(self._build_global_diagonal(it)).tocsr()

    # -- main loop -------------------------------------------------------

    def solve(self, V0: np.ndarray) -> np.ndarray:
        V = V0.copy()
        cfg = self.config

        # Anderson acceleration history (only used if cfg.use_anderson).
        # Bounded deques of the last (anderson_memory + 1) flattened
        # iterates/residuals of the fixed-point map g(V) = Vraw.
        aa_x_hist: deque = deque(maxlen=cfg.anderson_memory + 1)
        aa_r_hist: deque = deque(maxlen=cfg.anderson_memory + 1)

        # Weights can change under continuation, so the diagonal is rebuilt
        # every iteration. That is now a handful of vector operations
        # (see _build_global_diagonal), so there is nothing left to cache
        # or freeze -- the previous rebuild-and-refactorize per iteration
        # was the solver's dominant cost.
        for it in range(cfg.max_iters):
            t0 = time.time()
            diag = self._build_global_diagonal(it)

            b = np.zeros((self.n, 3))
            energy = 0.0

            for term, flat in zip(self.constraints, self._flat_rows):
                w = self._current_weight(term, it)
                if w <= 0 or flat.size == 0:
                    continue
                # local_targets returns one array per block; stack them so
                # the scatter below is a single vectorized operation rather
                # than one sparse matvec per block
                tgt = np.concatenate(term.local_targets(V), axis=0)
                energy += w * float(np.sum((V[flat] - tgt) ** 2))
                for c in range(3):
                    b[:, c] += w * np.bincount(flat, weights=tgt[:, c],
                                               minlength=self.n)

            # diagonal system -> elementwise division, no factorization
            Vraw = b / diag[:, None]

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
