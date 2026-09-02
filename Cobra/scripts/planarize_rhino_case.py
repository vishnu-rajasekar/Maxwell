#!/usr/bin/env python3
"""
Run the planarizer against the real Rhino design-intent gridshell and
report the result in fabrication terms.

Why this case is the right test: the delivered mesh is triangulated, with
one bracing diagonal per quad, because the quads are NOT flat enough to
glaze. Recovering the quad grid (see facade_copilot.rhino_io) and asking
how flat it can be made is therefore not an abstract metric -- every quad
brought inside glazing tolerance is a diagonal member that does not need
to exist, and a flat glass panel instead of two triangular ones.

Geometry is converted to METRES for the solve. The constraint weights were
tuned on a unit-scale analytic surface, and several terms (edge_length,
fairness, proximity) act in model units, so running at the file's native
millimetres would silently change their relative strength.

Usage:
    python scripts/planarize_rhino_case.py [--iters 400] [--out runs/rhino_case/result.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.rhino_io import load_quad_mesh
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh
from facade_copilot.planarize.solver import (GuidedProjectionSolver, SolverConfig,
                                             face_planarity_error, envelope_error)
from facade_copilot.planarize.constraints import build_constraints

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
MM_PER_M = 1000.0

# Tuned on this case by sweeping proximity against the planarity ramp. The
# solver converges linearly (~0.98/iter), so iteration count dominates the
# result far more than the weights do: 200 iterations leaves panels at
# ~18mm RMS, 4000 reaches ~2.4mm. Iterations are cheap since Task 2b.
WEIGHTS = dict(planarity=1.0, proximity=10.0, fairness=0.02,
               edge_length=0.02, aspect_ratio=0.01, boundary=8.0, feature=10.0)
PLANARITY_RAMP = 400.0      # planarity weight climbs 1 -> 1 + RAMP
PLANARITY_RAMP_ITERS = 500  # ...over this many iterations

# Flat-glass tolerances a fabricator would recognise, as absolute RMS
# out-of-plane deviation of a panel's corners, in mm.
TOLERANCES_MM = (2.0, 5.0, 10.0, 20.0)


def panel_stats(V, F):
    """Absolute (mm) and normalized out-of-plane deviation per quad."""
    pts = V[F]
    c = pts.mean(axis=1, keepdims=True)
    cen = pts - c
    _, _, Vt = np.linalg.svd(cen)
    normal = Vt[:, 2, :]
    d = np.einsum("nij,nj->ni", cen, normal)
    rms = np.sqrt(np.mean(d ** 2, axis=1))
    diag = np.linalg.norm(pts[:, 0] - pts[:, 2], axis=1) + 1e-12
    return rms, rms / diag


def report(label, V_m, F, surface, out=None):
    rms_m, norm = panel_stats(V_m, F)
    rms_mm = rms_m * MM_PER_M
    env_mm = envelope_error(V_m, surface) * MM_PER_M
    print(f"\n{label}")
    print(f"  panel out-of-plane (mm RMS): mean={rms_mm.mean():7.2f}  "
          f"p95={np.percentile(rms_mm, 95):7.2f}  max={rms_mm.max():7.2f}")
    print(f"  normalized (solver metric) : mean={norm.mean():.5f}  max={norm.max():.5f}")
    print(f"  envelope deviation (mm)    : mean={env_mm.mean():7.2f}  max={env_mm.max():7.2f}")
    print("  panels within tolerance:")
    within = {}
    for t in TOLERANCES_MM:
        n = int((rms_mm <= t).sum())
        within[t] = n
        print(f"    <= {t:5.1f} mm : {n:4d} / {len(rms_mm):4d}  ({100*n/len(rms_mm):5.1f}%)")
    if out is not None:
        out.update({
            f"{label}_rms_mm_mean": float(rms_mm.mean()),
            f"{label}_rms_mm_p95": float(np.percentile(rms_mm, 95)),
            f"{label}_rms_mm_max": float(rms_mm.max()),
            f"{label}_normalized_max": float(norm.max()),
            f"{label}_envelope_mm_mean": float(env_mm.mean()),
            f"{label}_envelope_mm_max": float(env_mm.max()),
            f"{label}_within_tolerance": {str(k): v for k, v in within.items()},
        })
    return rms_mm, env_mm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT_3DM))
    ap.add_argument("--iters", type=int, default=4000)
    ap.add_argument("--out", default="runs/rhino_case/result.json")
    args = ap.parse_args()

    rec = load_quad_mesh(args.file)
    print(f"loaded: {rec.summary()}")
    if not rec.fully_recovered:
        print(f"WARNING: {rec.leftover_triangles} triangles were not merged into "
              "quads -- the quad recovery is incomplete for this file.")

    # metres
    V_m = rec.mesh.V / MM_PER_M
    mesh = QuadMesh(V=V_m.copy(), F=rec.mesh.F, boundary=rec.mesh.boundary,
                    feature=rec.mesh.feature, edges=rec.mesh.edges)
    surface = MeshSurface(rec.target_vertices / MM_PER_M, rec.target_triangles)

    # hold the boundary on the design outline, not a parameter rectangle
    from facade_copilot.rhino_io import boundary_loop_edges
    be = boundary_loop_edges(rec.mesh.F)
    boundary_segments = np.stack([V_m[be[:, 0]], V_m[be[:, 1]]], axis=1)
    print(f"boundary: {len(mesh.boundary)} vertices on {len(be)} outline segments")

    out = {"file": Path(args.file).name, "units": rec.units,
           "n_vertices": int(mesh.n_vertices()), "n_quads": int(mesh.n_faces()),
           "n_native_quads": rec.n_native_quads, "n_merged_quads": rec.n_merged_quads,
           "iters": args.iters}

    report("design_intent", V_m, mesh.F, surface, out)

    terms = build_constraints(mesh, surface, WEIGHTS,
                              boundary_segments=boundary_segments)
    cfg = SolverConfig(
        max_iters=args.iters, verbose=False, tol_planarity=1e-7, tol_step=1e-12,
        weight_schedule={"planarity": lambda it: 1.0 + min(1.0, it / PLANARITY_RAMP_ITERS) * PLANARITY_RAMP},
    )
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)
    t0 = time.perf_counter()
    V_out = solver.solve(V_m.copy())
    elapsed = time.perf_counter() - t0
    print(f"\nsolved {len(solver.history)} iterations in {elapsed:.2f}s "
          f"({elapsed / max(1, len(solver.history)) * 1e3:.1f} ms/iter)")
    out["solve_seconds"] = round(elapsed, 3)
    out["solve_iterations"] = len(solver.history)

    rms_after, env_after = report("planarized", V_out, mesh.F, surface, out)
    rms_before, _ = panel_stats(V_m, mesh.F)
    rms_before_mm = rms_before * MM_PER_M

    print("\n--- fabrication read-out ---")
    for t in TOLERANCES_MM:
        b = int((rms_before_mm <= t).sum())
        a = int((rms_after <= t).sum())
        print(f"  panels flat to {t:5.1f} mm: {b:4d} -> {a:4d}  "
              f"(diagonals removable: {a - b:+d})")
    out["diagonals_present"] = rec.n_merged_quads
    out["max_vertex_move_mm"] = float(
        np.linalg.norm(V_out - V_m, axis=1).max() * MM_PER_M)
    print(f"\n  largest vertex movement from design intent: "
          f"{out['max_vertex_move_mm']:.1f} mm")

    dest = ROOT / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nwrote {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
