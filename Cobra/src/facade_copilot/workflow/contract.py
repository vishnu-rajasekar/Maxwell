"""Explore acceptance contract: the gates an accepted generated alternative
must pass (EXPLORE_CONTRACT.md). Each gate is separate, so a failure names
its cause; there is no weighted score.

`demo_contract()` holds DEMONSTRATION values, every one labelled `assumed`.
They are not project requirements; the decisions still open are listed in
EXPLORE_CONTRACT.md §7.
"""
from __future__ import annotations

import numpy as np

from ..panel_quality import BuildLimits, panel_quality
from ..planarity import MAX_COORD_RATIO, PLANARITY_TOL_NORM, coordinate_ratio, planarity_residuals
from ..planarize.solver import envelope_error
from .evaluate import geometric_validity


def demo_contract() -> dict:
    """Lengths in mm. `source` marks every value; none is user-approved."""
    v = lambda value, why: dict(value=value, source="assumed", note=why)
    return dict(
        planarity_norm_max=dict(value=PLANARITY_TOL_NORM, source="derived",
                                note="normalized best-fit-plane residual; EXPLORE_CONTRACT.md §2"),
        max_coord_ratio=dict(value=MAX_COORD_RATIO, source="derived",
                             note="|x|max / smallest panel diagonal; beyond it, recentre first"),
        min_edge_mm=v(750.0, "demo preset fabrication limit"),
        max_aspect=v(3.0, "demo preset fabrication limit (panel_quality aspect)"),
        max_edge_mm=v(4000.0, "panel-size placeholder; the supplied design's longest edge is 3,837 mm"),
        min_corner_angle_deg=v(30.0, "anti-sliver placeholder"),
        max_surface_deviation_mm=v(50.0, "placeholder; no project tolerance supplied"),
        max_boundary_off_outline_mm=v(10.0, "placeholder; outline = supplied boundary polyline"),
    )


def _corner_angles_deg(p):
    a = np.roll(p, 1, axis=1) - p
    b = np.roll(p, -1, axis=1) - p
    cos = np.einsum("ikj,ikj->ik", a, b) / np.maximum(
        np.linalg.norm(a, axis=2) * np.linalg.norm(b, axis=2), 1e-300)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def _off_outline(B, segs):
    P0, D = segs[:, 0], segs[:, 1] - segs[:, 0]
    den = np.maximum(np.einsum("ij,ij->i", D, D), 1e-300)
    t = np.clip(np.einsum("bsj,sj->bs", B[:, None, :] - P0[None], D) / den, 0, 1)
    proj = P0[None] + t[:, :, None] * D[None]
    return np.sqrt(np.einsum("bsj,bsj->bs", proj - B[:, None], proj - B[:, None]).min(axis=1))


def contract_gates(V_m, F, V_seed_m, surface, outline_segments_m, contract: dict,
                   boundary=None) -> dict:
    """Geometry gates for one candidate (coordinates in metres). Structural
    response is evaluated separately on the same geometry; without supplied
    structural limits it is reported, never claimed feasible."""
    from ..pattern_explorer import ordered_boundary_loop
    V_m = np.asarray(V_m, dtype=np.float64)
    F = np.asarray(F, dtype=np.intp)
    lim = {k: c["value"] for k, c in contract.items()}
    pr = planarity_residuals(V_m, F)
    geo = geometric_validity(V_m, F, np.asarray(V_seed_m, dtype=np.float64))
    p = V_m[F]
    edges_mm = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2) * 1000.0
    q = panel_quality(V_m, F, BuildLimits(max_rms_mm=np.inf, max_aspect=np.inf, min_edge_mm=0.0,
                                          require_convex=False), units_per_m=1000.0)
    ang = _corner_angles_deg(p)
    dev_mm = envelope_error(V_m, surface) * 1000.0
    bnd = ordered_boundary_loop(F) if boundary is None else np.asarray(boundary, dtype=np.intp)
    off_mm = _off_outline(V_m[bnd], np.asarray(outline_segments_m, float)) * 1000.0
    ratio = coordinate_ratio(V_m, F)

    per_panel = dict(
        planarity=np.isfinite(pr["norm"]) & (pr["norm"] <= lim["planarity_norm_max"]),
        valid=geo["valid"],
        min_edge=edges_mm.min(axis=1) >= lim["min_edge_mm"],
        aspect=np.asarray(q.aspect) <= lim["max_aspect"],
        max_edge=edges_mm.max(axis=1) <= lim["max_edge_mm"],
        corner_angle=ang.min(axis=1) >= lim["min_corner_angle_deg"],
    )
    gates = {k: bool(v.all()) for k, v in per_panel.items()}
    gates["coordinate_ratio"] = ratio <= lim["max_coord_ratio"]
    gates["surface_deviation"] = bool(np.isfinite(dev_mm).all() and dev_mm.max() <= lim["max_surface_deviation_mm"])
    gates["boundary"] = bool(off_mm.max() <= lim["max_boundary_off_outline_mm"])
    failed = [k for k, ok in gates.items() if not ok]
    measures = dict(
        planarity_norm_max=pr["norm_max"], planarity_abs_max_mm=pr["abs_max"] * 1000.0,
        coord_ratio=ratio, n_invalid=geo["n_invalid"],
        min_edge_mm=float(edges_mm.min()), max_edge_mm=float(edges_mm.max()),
        max_aspect=float(np.max(q.aspect)), min_corner_angle_deg=float(ang.min()),
        surface_deviation_mm_max=float(dev_mm.max()), surface_deviation_mm_p95=float(np.percentile(dev_mm, 95)),
        boundary_off_outline_mm_max=float(off_mm.max()),
        n_fail_by_gate={k: int((~v).sum()) for k, v in per_panel.items()})
    return dict(accepted=not failed, gates=gates, failed=failed, measures=measures,
                per_panel=dict(planarity_abs=pr["abs"], planarity_norm=pr["norm"], scale=pr["scale"],
                               **{k: v for k, v in per_panel.items()}))
