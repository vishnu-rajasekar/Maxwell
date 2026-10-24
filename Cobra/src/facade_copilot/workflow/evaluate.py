"""Scoring one candidate on its actual geometry.

Three separate reports -- fabrication (per panel), structure (frame
analysis), deviation (from the design) -- plus geometric validity. They are
kept separate on purpose: nothing is folded into a weighted score, and
feasibility is a set of declared gates (see `feasibility`).
"""
from __future__ import annotations

import numpy as np

from ..cold_bend import corner_warp_mm, panel_diagonal_mm
from ..panel_quality import BuildLimits, panel_quality
from ..planarize.solver import envelope_error
from ..statics import FrameModel, mechanism_check
from .inputs import FabricationLimits, StructuralInputs


# --- geometry ----------------------------------------------------------------

def _newell(p):
    n = np.zeros((p.shape[0], 3))
    for k in range(p.shape[1]):
        n += np.cross(p[:, k], p[:, (k + 1) % p.shape[1]])
    return n


def geometric_validity(V_m: np.ndarray, F: np.ndarray, V0_m: np.ndarray) -> dict:
    """Per-panel validity against the supplied (baseline) geometry: finite,
    distinct corners, non-degenerate area, same orientation as the design,
    every corner convex. 3D self-intersection between panels is NOT checked."""
    p = V_m[F]
    finite = np.isfinite(p).all(axis=(1, 2))
    n0 = _newell(V0_m[F])
    n = _newell(np.where(np.isfinite(p), p, 0.0))
    area = 0.5 * np.linalg.norm(n, axis=1)
    area0 = 0.5 * np.linalg.norm(n0, axis=1)
    edges = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2)
    distinct = edges.min(axis=1) > 1e-9 * np.maximum(np.sqrt(area0), 1e-12)
    nondegenerate = area > 1e-6 * area0
    oriented = np.einsum("ij,ij->i", n, n0) > 0
    ref = n0 / np.maximum(np.linalg.norm(n0, axis=1), 1e-300)[:, None]
    turns = np.stack([np.einsum("ij,ij->i", np.cross(p[:, k] - p[:, k - 1],
                                                     p[:, (k + 1) % 4] - p[:, k]), ref)
                      for k in range(4)], axis=1)
    convex = (turns > 0).all(axis=1)
    ok = finite & distinct & nondegenerate & oriented & convex
    return dict(valid=ok, finite=finite, distinct=distinct, nondegenerate=nondegenerate,
                oriented=oriented, convex=convex,
                all_valid=bool(ok.all()), n_invalid=int((~ok).sum()),
                self_intersection="not checked")


# --- fabrication -----------------------------------------------------------------

def best_fit_plane(p: np.ndarray):
    """Centroid, in-plane axes (u, v) and normal per panel; the normal is
    oriented with the panel's Newell normal so outlines are never mirrored."""
    c = p.mean(axis=1)
    _, _, vt = np.linalg.svd(p - c[:, None, :])
    u, n = vt[:, 0, :], vt[:, 2, :]
    flip = np.einsum("ij,ij->i", n, _newell(p)) < 0
    n[flip] *= -1
    v = np.cross(n, u)
    return c, u, v, n


def fabrication_report(V_m: np.ndarray, F: np.ndarray, limits: FabricationLimits) -> dict:
    """Per-panel measures and pass/fail with reasons. Lengths in mm."""
    p = V_m[F]
    c, u, v, n = best_fit_plane(p)
    dist_mm = np.abs(np.einsum("ikj,ij->ik", p - c[:, None, :], n)) * 1000.0
    rms_mm = np.sqrt((dist_mm ** 2).mean(axis=1))
    max_mm = dist_mm.max(axis=1)
    warp_mm = corner_warp_mm(V_m, F, units_per_m=1000.0)
    diag_mm = panel_diagonal_mm(V_m, F, units_per_m=1000.0)
    q = panel_quality(V_m, F, BuildLimits(max_rms_mm=np.inf, max_aspect=np.inf,
                                          min_edge_mm=0.0, require_convex=False),
                      units_per_m=1000.0)
    edges_mm = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2) * 1000.0
    max_edge_mm = edges_mm.max(axis=1)

    if limits.flatness_metric == "rms":
        flat_value, flat_limit = rms_mm, np.full(len(F), limits.max_flatness_mm)
    elif limits.flatness_metric == "max_distance":
        flat_value, flat_limit = max_mm, np.full(len(F), limits.max_flatness_mm)
    else:
        flat_value, flat_limit = warp_mm, diag_mm / limits.cold_bend_divisor
    checks = {
        "flatness": np.isfinite(flat_value) & (flat_value <= flat_limit),
        "aspect": q.aspect <= limits.max_aspect,
        "min_edge": q.min_edge_mm >= limits.min_edge_mm,
        "max_edge": (max_edge_mm <= limits.max_edge_mm) if limits.max_edge_mm is not None
                    else np.ones(len(F), bool),
        "convex": (~q.non_convex) if limits.require_convex else np.ones(len(F), bool),
    }
    passed = np.logical_and.reduce(list(checks.values()))
    reasons = [[k for k, ok in checks.items() if not ok[i]] for i in range(len(F))]
    return dict(
        rms_mm=rms_mm, max_distance_mm=max_mm, corner_warp_mm=warp_mm, diagonal_mm=diag_mm,
        aspect=q.aspect, min_edge_mm=q.min_edge_mm, max_edge_mm=max_edge_mm,
        non_convex=q.non_convex, flatness_value=flat_value, flatness_limit=flat_limit,
        checks=checks, passed=passed, reasons=reasons,
        n_pass=int(passed.sum()), n_panels=int(len(F)),
        n_fail_by_check={k: int((~v).sum()) for k, v in checks.items()})


# --- structure ------------------------------------------------------------------

def members_for(edges: np.ndarray, diagonals: np.ndarray, bracing: str):
    """Member connectivity and roles. Bracing `retain` keeps the supplied
    diagonals between the same vertex pairs (connectivity is by vertex index,
    so it survives any repositioning); `remove` drops them."""
    if bracing == "retain" and len(diagonals):
        M = np.vstack([edges, diagonals]).astype(np.intp)
        roles = ["main"] * len(edges) + ["diagonal"] * len(diagonals)
    else:
        M = np.asarray(edges, dtype=np.intp)
        roles = ["main"] * len(edges)
    return M, roles


def resolve_supports(spec, V_model: np.ndarray, boundary: np.ndarray) -> np.ndarray:
    if spec.kind == "boundary":
        return np.asarray(boundary, dtype=np.intp)
    if spec.kind == "indices":
        idx = np.asarray(spec.indices, dtype=np.intp)
        if idx.size == 0 or idx.min() < 0 or idx.max() >= len(V_model):
            raise ValueError("support indices empty or out of range")
        return np.unique(idx)
    from scipy.spatial import cKDTree
    pts = np.asarray(spec.points, float).reshape(-1, 3)
    if not len(pts):
        raise ValueError("support kind 'points' needs at least one point")
    d, i = cKDTree(V_model).query(pts)
    bad = np.flatnonzero(d > spec.tolerance)
    if len(bad):
        raise ValueError(f"{len(bad)} support point(s) are farther than {spec.tolerance} "
                         f"model units from any vertex (nearest {d[bad].min():.3g})")
    return np.unique(i.astype(np.intp))


def structural_report(V_m: np.ndarray, members: np.ndarray, structure: StructuralInputs,
                      supports: np.ndarray, check_truss: bool = True) -> dict:
    """Frame analysis on the candidate's actual geometry.

    status:
      * ``ok`` -- the rigid-jointed frame solve succeeded with finite results;
      * ``frame_solve_failed`` -- the frame stiffness system is singular or
        produced non-finite displacements (a mechanism of the FRAME model).
    Separately, ``truss_mechanisms`` counts mechanisms of the PIN-JOINTED
    idealisation (mechanism_check). That is a property of a truss model, not
    a stability certificate for the frame, and a nonzero count is expected
    for an unbraced quad grid.
    """
    frame = FrameModel(V_m, members, structure.section)
    load = frame.area_load(structure.area_load_pa)
    if structure.self_weight:
        load = load + frame.self_weight_load()
    out = dict(n_members=int(len(members)), n_supports=int(len(supports)),
               mass_kg=float(frame.total_mass()),
               applied_vertical_load_kN=float(-load[:, 2].sum() / 1e3))
    try:
        res = frame.solve(supports, load, fix_rotations=(structure.supports.restraint == "fixed"))
        finite = np.isfinite(res.displacements).all() and np.isfinite(res.axial_forces).all()
        if not finite:
            raise RuntimeError("non-finite displacements")
        reaction_z = float(res.reactions[:, 2].sum() / 1e3)
        out.update(status="ok", max_deflection_mm=float(res.max_displacement * 1000.0),
                   max_deflection_node=int(res.max_displacement_node),
                   strain_energy_J=float(res.strain_energy),
                   max_axial_kN=float(np.abs(res.axial_forces).max() / 1e3),
                   axial_kN=res.axial_forces / 1e3,
                   reaction_vertical_kN=reaction_z,
                   equilibrium_residual_kN=float(abs(reaction_z - out["applied_vertical_load_kN"])))
    except (RuntimeError, ValueError, np.linalg.LinAlgError) as exc:
        out.update(status="frame_solve_failed", failure=str(exc)[:300],
                   max_deflection_mm=None, strain_energy_J=None, max_axial_kN=None, axial_kN=None)
    if check_truss:
        chk = mechanism_check(V_m, members, supports)
        out.update(truss_mechanisms=int(chk["n_mechanisms"]),
                   truss_mechanisms_note="pin-jointed idealisation only; not a frame-stability certificate")
    return out


# --- deviation ----------------------------------------------------------------------

def deviation_report(V_m, V0_m, boundary, boundary_segments_m, surface) -> dict:
    surf_mm = envelope_error(V_m, surface) * 1000.0
    move_mm = np.linalg.norm(V_m - V0_m, axis=1) * 1000.0
    P0, P1 = boundary_segments_m[:, 0], boundary_segments_m[:, 1]
    D = P1 - P0
    den = np.maximum(np.einsum("ij,ij->i", D, D), 1e-300)
    B = V_m[boundary]
    t = np.clip(np.einsum("bsj,sj->bs", B[:, None, :] - P0[None], D) / den, 0, 1)
    proj = P0[None] + t[:, :, None] * D[None]
    bd_mm = np.sqrt(np.einsum("bsj,bsj->bs", proj - B[:, None], proj - B[:, None]).min(1)) * 1000.0
    return dict(surface_mm_mean=float(surf_mm.mean()), surface_mm_p95=float(np.percentile(surf_mm, 95)),
                surface_mm_max=float(surf_mm.max()),
                boundary_off_outline_mm_max=float(bd_mm.max()),
                boundary_move_mm_max=float(move_mm[boundary].max()),
                grid_move_mm_mean=float(move_mm.mean()), grid_move_mm_max=float(move_mm.max()))


# --- feasibility -------------------------------------------------------------------

def feasibility(geometry: dict, fabrication: dict, structure: dict, deviation: dict,
                structural_inputs: StructuralInputs, deviation_limits) -> dict:
    """Declared gates. A candidate is recommendable only if every gate that
    applies passes. Gates without a supplied limit report `not_assessed` and
    never count as a pass for that criterion's feasibility claim.

    An unassessed DEVIATION gate blocks feasibility (listed in `unassessed`,
    not `failures`): a candidate could otherwise reach flat panels by leaving
    the design. An unassessed structural limit does not block geometric
    feasibility; it is reported and `structural_feasibility_claimed` is False."""
    gates = {}
    gates["results_finite"] = "pass" if geometry["finite"].all() else "fail"
    gates["geometry_valid"] = "pass" if geometry["all_valid"] else "fail"
    gates["fabrication"] = "pass" if fabrication["n_pass"] == fabrication["n_panels"] else "fail"
    gates["structural_solve"] = "pass" if structure["status"] == "ok" else "fail"
    lim = structural_inputs.max_deflection_mm
    if lim is None:
        gates["structural_limits"] = "not_assessed"
    elif structure["status"] != "ok":
        gates["structural_limits"] = "fail"
    else:
        gates["structural_limits"] = "pass" if structure["max_deflection_mm"] <= lim else "fail"
    for key, lim, value in (("surface_deviation", deviation_limits.max_surface_mm, deviation["surface_mm_max"]),
                            ("boundary_deviation", deviation_limits.max_boundary_mm,
                             deviation["boundary_off_outline_mm_max"])):
        gates[key] = "not_assessed" if lim is None else ("pass" if np.isfinite(value) and value <= lim else "fail")
    failures = [k for k, v in gates.items() if v == "fail"]
    unassessed = [k for k in DEVIATION_GATES if gates[k] == "not_assessed"]
    feasible = not failures and not unassessed
    return dict(gates=gates, feasible=bool(feasible), failures=failures, unassessed=unassessed,
                structural_feasibility_claimed=(gates["structural_limits"] == "pass"))


DEVIATION_GATES = ("surface_deviation", "boundary_deviation")


def blocking_text(gates: dict) -> str:
    """Why a candidate is not feasible, naming failed and undeclared gates apart."""
    return ", ".join(list(gates["failures"])
                     + [f"{k} (no limit declared)" for k in gates.get("unassessed", [])])
