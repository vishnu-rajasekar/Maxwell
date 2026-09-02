"""
The four evaluation metrics used to Pareto-rank topology variants:
load path, panel planarity, surface-fit
deviation, and panel skewness. Computed per-candidate so the (future) ML
surrogate has a clean, consistent regression target.
"""
from __future__ import annotations
import numpy as np
from dataclasses import dataclass
from .planarize.surface_geometry import QuadMesh
from .planarize.solver import face_planarity_error, envelope_error


@dataclass
class CandidateMetrics:
    load_path: float
    planarity_max: float
    planarity_mean: float
    envelope_max: float
    envelope_mean: float
    skewness_max: float
    skewness_mean: float
    planarizer_converged: bool
    planarizer_iterations: int


def panel_skewness(mesh: QuadMesh) -> np.ndarray:
    """Per-face skewness: max absolute deviation of the four interior
    angles from 90 degrees, in degrees. 0 = perfect rectangle."""
    errs = np.zeros(len(mesh.F))
    for k, face in enumerate(mesh.F):
        pts = mesh.V[face]
        angles = []
        for i in range(4):
            p_prev, p_curr, p_next = pts[i - 1], pts[i], pts[(i + 1) % 4]
            v1 = p_prev - p_curr
            v2 = p_next - p_curr
            cos_a = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-12)
            angles.append(np.degrees(np.arccos(np.clip(cos_a, -1.0, 1.0))))
        errs[k] = max(abs(a - 90.0) for a in angles)
    return errs


def compute_candidate_metrics(mesh: QuadMesh, surface, load_path: float,
                               planarizer_converged: bool, planarizer_iterations: int) -> CandidateMetrics:
    """`mesh` is the final (post-planarization) geometry, used for the
    planarity/envelope/skewness metrics below. `load_path` is passed in
    rather than recomputed here because it must reflect the actual
    pre-planarization FDM equilibrium solve (see pipeline.py) -- recomputing
    it from the flattened `mesh` would reapply the force density to
    geometry the FDM system never actually solved on."""
    plan = face_planarity_error(mesh.V, mesh.F)
    env = envelope_error(mesh.V, surface)
    skew = panel_skewness(mesh)

    return CandidateMetrics(
        load_path=load_path,
        planarity_max=float(plan.max()), planarity_mean=float(plan.mean()),
        envelope_max=float(env.max()), envelope_mean=float(env.mean()),
        skewness_max=float(skew.max()), skewness_mean=float(skew.mean()),
        planarizer_converged=planarizer_converged,
        planarizer_iterations=planarizer_iterations,
    )


def is_pareto_efficient(metric_rows: np.ndarray) -> np.ndarray:
    """Standard Pareto-front mask over an (n, k) array where every column
    is to be MINIMIZED (pass negated columns for anything to maximize).
    Returns a boolean mask, True = non-dominated (on the front)."""
    n = metric_rows.shape[0]
    is_efficient = np.ones(n, dtype=bool)
    for i in range(n):
        if not is_efficient[i]:
            continue
        dominates = np.all(metric_rows <= metric_rows[i], axis=1) & np.any(
            metric_rows < metric_rows[i], axis=1)
        if np.any(dominates):
            is_efficient[i] = False
    return is_efficient
