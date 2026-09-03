#!/usr/bin/env python3
"""
Planarity is not a sufficient objective on its own.

A quad with one edge collapsed to near zero is a sliver, and a sliver is
almost exactly planar -- so a solver rewarded only for flatness will buy
flatness by destroying panels. That is what happened on the first run of
this case: panel out-of-plane fell from 21.9 mm to 2.4 mm while the worst
aspect ratio went from 2.67 to 88, the shortest edge from 1073 mm to
33 mm, and 48 quads turned non-convex. The flatness number looked like
success and the mesh was unbuildable.

This sweep therefore reports SHAPE alongside flatness, and scores panels
as buildable only if they pass both. It varies the shape-preserving
weights (edge_length, aspect_ratio, fairness) against the planarity ramp
to find where genuine flatness is bought without wrecking the grid.

Usage:
    python scripts/study_panel_quality.py [--iters 2000]
"""
import argparse, json, sys, time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.rhino_io import load_quad_mesh, boundary_loop_edges
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh
from facade_copilot.planarize.solver import (GuidedProjectionSolver, SolverConfig,
                                             envelope_error)
from facade_copilot.planarize.constraints import build_constraints
from facade_copilot.panel_quality import panel_quality, BuildLimits

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
MM = 1000.0

# (edge_length, aspect_ratio, fairness, planarity_ramp, proximity)
CONFIGS = [
    ("baseline (as first run)", 0.02, 0.01, 0.02, 400.0, 10.0),
    ("shape x25",               0.5,  0.5,  0.05, 400.0, 10.0),
    ("shape x100",              2.0,  2.0,  0.10, 400.0, 10.0),
    ("shape x100, ramp 100",    2.0,  2.0,  0.10, 100.0, 10.0),
    ("shape x250, ramp 100",    5.0,  5.0,  0.20, 100.0, 10.0),
    ("shape x500, ramp 50",    10.0, 10.0,  0.20,  50.0, 10.0),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT_3DM))
    ap.add_argument("--iters", type=int, default=2000)
    ap.add_argument("--out", default="runs/rhino_case/panel_quality.json")
    args = ap.parse_args()

    rec = load_quad_mesh(args.file)
    V_m = rec.mesh.V / MM
    mesh = QuadMesh(V=V_m.copy(), F=rec.mesh.F, boundary=rec.mesh.boundary,
                    feature=rec.mesh.feature, edges=rec.mesh.edges)
    surface = MeshSurface(rec.target_vertices / MM, rec.target_triangles)
    be = boundary_loop_edges(rec.mesh.F)
    segments = np.stack([V_m[be[:, 0]], V_m[be[:, 1]]], axis=1)
    limits = BuildLimits()

    base = panel_quality(V_m, mesh.F, limits)
    print(f"{rec.summary()}\nlimits: {limits}\n")
    print(f"{'config':26s}{'flat_mm':>9}{'p95':>8}{'aspect':>8}{'asp_p95':>9}"
          f"{'min_edge':>10}{'nonconv':>9}{'BUILDABLE':>11}{'env_max':>9}{'secs':>7}")
    print("-" * 106)
    print(f"{'DESIGN INTENT':26s}{base.rms_mm.mean():9.2f}"
          f"{np.percentile(base.rms_mm,95):8.2f}{base.aspect.max():8.2f}"
          f"{np.percentile(base.aspect,95):9.2f}{base.min_edge_mm.min():10.0f}"
          f"{int(base.non_convex.sum()):9d}{int(base.buildable.sum()):8d}/{len(mesh.F):<3d}"
          f"{0.0:9.1f}{0.0:7.1f}")

    rows = [dict(config="design intent", **base.as_dict())]
    for name, el, ar, fair, ramp, prox in CONFIGS:
        w = dict(planarity=1.0, proximity=prox, fairness=fair, edge_length=el,
                 aspect_ratio=ar, boundary=8.0, feature=10.0)
        terms = build_constraints(mesh, surface, w, boundary_segments=segments)
        cfg = SolverConfig(
            max_iters=args.iters, verbose=False, tol_planarity=1e-7, tol_step=1e-12,
            weight_schedule={"planarity": lambda it, r=ramp: 1.0 + min(1.0, it/500.0)*r})
        t0 = time.perf_counter()
        V = GuidedProjectionSolver(mesh, surface, terms, cfg).solve(V_m.copy())
        secs = time.perf_counter() - t0
        q = panel_quality(V, mesh.F, limits)
        env = envelope_error(V, surface) * MM
        print(f"{name:26s}{q.rms_mm.mean():9.2f}{np.percentile(q.rms_mm,95):8.2f}"
              f"{q.aspect.max():8.2f}{np.percentile(q.aspect,95):9.2f}"
              f"{q.min_edge_mm.min():10.0f}{int(q.non_convex.sum()):9d}"
              f"{int(q.buildable.sum()):8d}/{len(mesh.F):<3d}{env.max():9.1f}{secs:7.1f}")
        rows.append(dict(config=name, edge_length=el, aspect_ratio=ar, fairness=fair,
                         planarity_ramp=ramp, proximity=prox,
                         envelope_mm_max=float(env.max()), seconds=round(secs, 1),
                         **q.as_dict()))
        np.save(ROOT / f"runs/rhino_case/V_{name.replace(' ','_').replace(',','')}.npy", V)

    dest = ROOT / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(dict(file=Path(args.file).name, iters=args.iters,
                                    limits=limits.as_dict(), results=rows), indent=2) + "\n")
    print(f"\nwrote {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
