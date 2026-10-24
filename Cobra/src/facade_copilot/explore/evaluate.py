"""The one independent evaluator for every Explore proposal, and the
pre-registered scenario rankings (INCREMENT_06_PLUGGABLE_EXPLORE.md)."""
from __future__ import annotations

import numpy as np

from ..panel_quality import BuildLimits, panel_quality
from ..planarity import PLANARITY_TOL_NORM, SafeConfig, planarity_residuals, planarize_safe, shape_state
from ..planarize.surface_geometry import MeshSurface

LIMITS = dict(planarity_norm=PLANARITY_TOL_NORM, min_edge_mm=750.0, max_edge_mm=4000.0, max_aspect=3.0,
              min_corner_deg=30.0, max_sampled_dev_mm=50.0, max_sampled_dev_offsurface_mm=500.0, min_coverage=0.90)


def _edges(F):
    return np.unique(np.sort(np.vstack([np.stack([F[:, k], F[:, (k + 1) % 4]], 1) for k in range(4)]), 1), axis=0)


def _boundary_loop(F):
    from ..pattern_explorer import ordered_boundary_loop
    return ordered_boundary_loop(F)


def finish(p, ctx, max_iters=600):
    """Finish a proposal to numerical planarity with the validated safe
    finisher (metres internally). Outline vertices given by the method stay fixed."""
    ref = ctx.reference
    msurf = ref.mesh()
    surf_m = MeshSurface(msurf.V * 1e-3, msurf.T)
    V_m = p.V * 1e-3
    F = p.F
    res = planarize_safe(V_m, F, _edges(F), np.zeros(0, int), surf_m, np.zeros((1, 2, 3)),   # free mode: no loop needed
                         SafeConfig(boundary_mode="free", edge_min=LIMITS["min_edge_mm"] * 1e-3,
                                    angle_min_deg=LIMITS["min_corner_deg"], max_iters=max_iters),
                         fixed_extra=p.fixed if p.fixed is not None and len(p.fixed) else None)
    p.V = res.V * 1e3
    p.finisher = dict(stop=res.stop_reason, iterations=res.iterations, converged=bool(res.converged),
                      blockers=getattr(res, "blockers", None))
    return p


def _sample_points(V, F):
    q = V[F]
    return np.vstack([V, 0.5 * (q + np.roll(q, -1, axis=1)).reshape(-1, 3), q.mean(axis=1)])


def _window_area(ref, window, n=80):
    u0, u1, v0, v1 = window
    U, W = np.meshgrid(np.linspace(u0, u1, n), np.linspace(v0, v1, n), indexing="ij")
    fr = ref.frame(U.ravel(), W.ravel())
    dA = np.linalg.norm(np.cross(fr.Su, fr.Sv), axis=1)
    return float(dA.mean() * (u1 - u0) * (v1 - v0))


def _panel_area(V, F):
    q = V[F]
    return 0.5 * np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), axis=1)


def _seg_dist(P, A, B):
    D = B - A
    t = np.clip(np.einsum("psj,sj->ps", P[:, None] - A[None], D) / np.maximum((D * D).sum(1), 1e-300), 0, 1)
    X = A[None] + t[..., None] * D[None]
    return np.sqrt(((X - P[:, None]) ** 2).sum(-1)).min(1)


def evaluate(p, ctx):
    V, F = p.V, p.F
    out = dict(id=p.id, method=p.method, variant=p.variant, panel_system=p.panel_system,
               structure_system=p.structure_system, n_panels=int(len(F)), finisher=p.finisher,
               params=p.params, notes=p.notes)
    if len(F) == 0:
        out.update(accepted=False, failed=["no_panels"])
        return out
    pr = planarity_residuals(V, F)
    q0 = (p.seed_V if p.seed_V is not None else V)[F]
    Nref = np.zeros((len(F), 3))
    for k in range(4):
        Nref += np.cross(q0[:, k], q0[:, (k + 1) % 4])
    Nref /= np.maximum(np.linalg.norm(Nref, axis=1), 1e-300)[:, None]
    ok_shape, why = shape_state(V, F, Nref, LIMITS["min_edge_mm"], LIMITS["min_corner_deg"])
    q = V[F]
    edges = np.linalg.norm(np.roll(q, -1, axis=1) - q, axis=2)
    asp = np.asarray(panel_quality(V * 1e-3, F, BuildLimits(max_rms_mm=np.inf, max_aspect=np.inf, min_edge_mm=0.0,
                                                            require_convex=False), units_per_m=1000.0).aspect)
    dev = ctx.reference.distance(_sample_points(V, F))
    cov = float(_panel_area(V, F).sum() / _window_area(ctx.reference, ctx.window))
    gates = dict(planarity=bool(pr["norm_max"] <= LIMITS["planarity_norm"]),
                 valid_shape=bool(ok_shape.all()),
                 max_edge=bool(edges.max() <= LIMITS["max_edge_mm"]),
                 aspect=bool(asp.max() <= LIMITS["max_aspect"]),
                 sampled_deviation=bool(dev.max() <= LIMITS["max_sampled_dev_mm"]))
    if p.panel_system == "flat_circular_quad":
        from ..planarize.tang_hybrid import circularity_residuals
        cr = circularity_residuals(V, F)["norm_max"]
        gates["circularity"] = bool(cr <= LIMITS["planarity_norm"])
        # off-surface nodes are accepted for this panel system: deviation is capped loosely
        gates["sampled_deviation"] = bool(dev.max() <= LIMITS["max_sampled_dev_offsurface_mm"])
    failed = [k for k, v in gates.items() if not v]
    # design similarity: angle between panel edges and the nearest design line direction (S_u or S_v)
    uvm = ctx.reference.closest_uv(0.5 * (q + np.roll(q, -1, axis=1)).reshape(-1, 3))
    fr = ctx.reference.frame(uvm[:, 0], uvm[:, 1])
    ed = (np.roll(q, -1, axis=1) - q).reshape(-1, 3); ed /= np.linalg.norm(ed, axis=1)[:, None]
    su = fr.Su / np.linalg.norm(fr.Su, axis=1)[:, None]; sv = fr.Sv / np.linalg.norm(fr.Sv, axis=1)[:, None]
    ang = np.degrees(np.arccos(np.clip(np.maximum(np.abs((ed * su).sum(1)), np.abs((ed * sv).sum(1))), 0, 1)))
    out.update(
        accepted=not failed, failed=failed, gates=gates,
        measures=dict(planarity_norm_max=pr["norm_max"], invalid_panels=int((~ok_shape).sum()), invalid_why=why,
                      min_edge_mm=float(edges.min()), max_edge_mm=float(edges.max()),
                      max_aspect=float(asp.max()), sampled_dev_mm_max=float(dev.max()),
                      sampled_dev_mm_p95=float(np.percentile(dev, 95)), coverage=cov,
                      needs_trim_panels=bool(cov < LIMITS["min_coverage"]),
                      outline_followed=bool(p.fixed is not None and len(p.fixed) > 0),
                      edge_length_cv=float(edges.std() / edges.mean()),
                      angle_to_design_lines_deg_mean=float(ang.mean())))
    if p.structure_system == "separate_network" and p.structure_V is not None:
        A, B = p.structure_V[p.structure_E[:, 0]], p.structure_V[p.structure_E[:, 1]]
        br = _seg_dist(V, A, B)
        out["measures"].update(bracket_mm_max=float(br.max()), bracket_mm_p95=float(np.percentile(br, 95)))
    return out


SCENARIOS = {
    "S1_flat_glass_new_grid": dict(filter=lambda r: r["structure_system"] == "panel_network",
                                   key=lambda m: (m["sampled_dev_mm_p95"], -m["coverage"])),
    "S2_keep_supplied_laths": dict(filter=lambda r: r["structure_system"] == "separate_network",
                                   key=lambda m: (m.get("bracket_mm_p95", np.inf), m["sampled_dev_mm_p95"])),
    "S4_planar_circular_fair_offsurface": dict(filter=lambda r: r["panel_system"] == "flat_circular_quad",
                                               key=lambda m: (m["sampled_dev_mm_p95"], m["edge_length_cv"])),
    "S3_keep_design_line_character": dict(filter=lambda r: r["structure_system"] == "panel_network",
                                          key=lambda m: (m["angle_to_design_lines_deg_mean"], m["sampled_dev_mm_p95"])),
}


def rank(results):
    out = {}
    for name, sc in SCENARIOS.items():
        cands = [r for r in results if r.get("accepted") and sc["filter"](r)]
        ranked = sorted(cands, key=lambda r: sc["key"](r["measures"]))
        out[name] = dict(winner=ranked[0]["id"] if ranked else None,
                         order=[r["id"] for r in ranked],
                         outcome=("winner: " + ranked[0]["id"]) if ranked else
                         "no solution within this bounded search",
                         blocking={r["id"]: r["failed"] for r in results if sc["filter"](r) and not r.get("accepted")})
    return out
