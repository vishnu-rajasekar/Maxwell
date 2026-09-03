"""Geometry screening metrics for deliberately non-planar glass panels.

These functions do not constitute a glass design check.  Cold-bent glass is
system dependent: pane build-up, support stiffness, edge restraint, duration
and temperature all affect stress and stability.  The metrics here provide a
reproducible first filter before nonlinear shell analysis and physical tests.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .panel_quality import BuildLimits, panel_quality


@dataclass(frozen=True)
class ColdBendLimits:
    """Geometric limits used by the exploratory screen.

    ``diagonal_divisor`` defaults to 52 to reproduce the d/52 deformation
    tested for one mechanically retained IGU system.  It is a comparison
    proxy, not a generally applicable allowable deformation.
    """

    diagonal_divisor: float = 52.0
    max_aspect: float = 3.0
    min_edge_mm: float = 750.0
    require_convex: bool = True


def corner_warp_mm(V: np.ndarray, F: np.ndarray,
                   units_per_m: float = 1000.0) -> np.ndarray:
    """Maximum corner-to-opposite-three-corner plane distance per quad.

    Unlike best-fit RMS planarity, this is the imposed corner displacement a
    nominally flat pane must accommodate.  Degenerate opposite-corner planes
    return infinity so collapsed panels cannot look artificially favourable.
    """
    p = np.asarray(V, dtype=float)[np.asarray(F, dtype=np.intp)]
    if p.ndim != 3 or p.shape[1:] != (4, 3):
        raise ValueError("F must index quadrilateral faces")
    result = np.zeros(len(p), dtype=float)
    degenerate = np.zeros(len(p), dtype=bool)
    for corner in range(4):
        q = p[:, corner]
        a = p[:, (corner + 1) % 4]
        b = p[:, (corner + 2) % 4]
        c = p[:, (corner + 3) % 4]
        normal = np.cross(b - a, c - a)
        norm = np.linalg.norm(normal, axis=1)
        degenerate |= norm <= 1e-15
        distance = np.abs(np.einsum("ij,ij->i", q - a, normal))
        distance = np.divide(distance, norm, out=np.zeros_like(distance),
                             where=norm > 1e-15)
        result = np.maximum(result, distance)
    result[degenerate] = np.inf
    return result * float(units_per_m)


def panel_diagonal_mm(V: np.ndarray, F: np.ndarray,
                      units_per_m: float = 1000.0) -> np.ndarray:
    """Longer of the two corner-to-corner diagonals for each quad."""
    p = np.asarray(V, dtype=float)[np.asarray(F, dtype=np.intp)]
    if p.ndim != 3 or p.shape[1:] != (4, 3):
        raise ValueError("F must index quadrilateral faces")
    return np.maximum(np.linalg.norm(p[:, 0] - p[:, 2], axis=1),
                      np.linalg.norm(p[:, 1] - p[:, 3], axis=1)) * units_per_m


def cold_bend_screen(V: np.ndarray, F: np.ndarray,
                     limits: ColdBendLimits = ColdBendLimits()) -> dict:
    """Return separate bend-compatibility and panel-shape screening metrics."""
    warp = corner_warp_mm(V, F)
    diagonal = panel_diagonal_mm(V, F)
    bend_limit = diagonal / limits.diagonal_divisor
    shape_limits = BuildLimits(
        max_rms_mm=float("inf"), max_aspect=limits.max_aspect,
        min_edge_mm=limits.min_edge_mm, require_convex=limits.require_convex)
    quality = panel_quality(V, F, shape_limits)
    compatible = warp <= bend_limit
    return {
        "corner_warp_mm_mean": float(np.mean(warp)),
        "corner_warp_mm_p95": float(np.percentile(warp, 95)),
        "corner_warp_mm_max": float(np.max(warp)),
        "cold_bend_limit_mm_mean": float(np.mean(bend_limit)),
        "cold_bend_compatible_fraction": float(np.mean(compatible)),
        "n_cold_bend_compatible": int(np.sum(compatible)),
        "shape_valid_fraction": float(np.mean(quality.buildable)),
        "n_non_convex": int(np.sum(quality.non_convex)),
        "aspect_max": float(np.max(quality.aspect)),
        "min_edge_mm": float(np.min(quality.min_edge_mm)),
    }


def interpolate_relaxation(raw_vertices: np.ndarray,
                           planarized_vertices: np.ndarray,
                           alpha: float) -> np.ndarray:
    """Stop part-way along a guided-projection trajectory (0=raw, 1=end)."""
    if not 0.0 <= float(alpha) <= 1.0:
        raise ValueError("alpha must lie in [0, 1]")
    raw = np.asarray(raw_vertices, dtype=float)
    target = np.asarray(planarized_vertices, dtype=float)
    if raw.shape != target.shape:
        raise ValueError("raw and planarized vertices must have equal shape")
    return raw + float(alpha) * (target - raw)
