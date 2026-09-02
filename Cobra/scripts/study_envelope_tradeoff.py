#!/usr/bin/env python3
"""
Map the fabrication/design-intent trade-off on the real gridshell:
how flat can the panels get, for a given tolerance on drifting off the
architect's surface?

These two goals genuinely oppose each other. Flattening a quad means
moving its corners, and the design surface is doubly curved, so corners
that stay exactly on the surface cannot generally be coplanar. The
proximity weight sets where the solver lands between them; this script
sweeps it and reports both axes so the operating point is chosen from a
curve rather than from one guessed weight.

Output (runs/rhino_case/envelope_tradeoff.json) is the fabrication half of
the trade-off study. The statics half -- what removing the now-unnecessary
bracing diagonals costs in stiffness -- is a separate axis; see
facade_copilot.statics.

Usage:
    python scripts/study_envelope_tradeoff.py [--iters 2000]
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.rhino_io import load_quad_mesh, boundary_loop_edges
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh
from facade_copilot.planarize.solver import (GuidedProjectionSolver, SolverConfig,
                                             envelope_error)
from facade_copilot.planarize.constraints import build_constraints

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
MM = 1000.0
PROXIMITY_SWEEP = (1.0, 3.0, 10.0, 40.0, 150.0, 600.0)
TOLERANCES_MM = (2.0, 5.0, 10.0, 20.0)


def panel_rms_mm(V, F):
    pts = V[F]
    cen = pts - pts.mean(axis=1, keepdims=True)
    _, _, Vt = np.linalg.svd(cen)
    d = np.einsum("nij,nj->ni", cen, Vt[:, 2, :])
    return np.sqrt(np.mean(d ** 2, axis=1)) * MM


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT_3DM))
    ap.add_argument("--iters", type=int, default=2000)
    ap.add_argument("--out", default="runs/rhino_case/envelope_tradeoff.json")
    args = ap.parse_args()

    rec = load_quad_mesh(args.file)
    V_m = rec.mesh.V / MM
    mesh = QuadMesh(V=V_m.copy(), F=rec.mesh.F, boundary=rec.mesh.boundary,
                    feature=rec.mesh.feature, edges=rec.mesh.edges)
    surface = MeshSurface(rec.target_vertices / MM, rec.target_triangles)
    be = boundary_loop_edges(rec.mesh.F)
    segments = np.stack([V_m[be[:, 0]], V_m[be[:, 1]]], axis=1)

    base = panel_rms_mm(V_m, mesh.F)
    print(f"{rec.summary()}\ndesign intent: panel rms mean={base.mean():.2f} "
          f"p95={np.percentile(base, 95):.2f} max={base.max():.2f} mm\n")

    hdr = (f"{'prox':>7}{'rms_mean':>10}{'rms_p95':>9}{'rms_max':>9}"
           f"{'env_mean':>10}{'env_max':>9}" +
           "".join(f"{'<=' + str(int(t)) + 'mm':>9}" for t in TOLERANCES_MM) +
           f"{'secs':>8}")
    print(hdr)
    print("-" * len(hdr))

    rows = []
    for prox in PROXIMITY_SWEEP:
        w = dict(planarity=1.0, proximity=prox, fairness=0.02, edge_length=0.02,
                 aspect_ratio=0.01, boundary=8.0, feature=10.0)
        terms = build_constraints(mesh, surface, w, boundary_segments=segments)
        cfg = SolverConfig(
            max_iters=args.iters, verbose=False, tol_planarity=1e-7, tol_step=1e-12,
            weight_schedule={"planarity": lambda it: 1.0 + min(1.0, it / 500.0) * 400.0})
        t0 = time.perf_counter()
        V = GuidedProjectionSolver(mesh, surface, terms, cfg).solve(V_m.copy())
        secs = time.perf_counter() - t0

        rms = panel_rms_mm(V, mesh.F)
        env = envelope_error(V, surface) * MM
        within = {str(int(t)): int((rms <= t).sum()) for t in TOLERANCES_MM}
        rows.append(dict(
            proximity=prox, iters=args.iters,
            rms_mm_mean=float(rms.mean()), rms_mm_p95=float(np.percentile(rms, 95)),
            rms_mm_max=float(rms.max()),
            envelope_mm_mean=float(env.mean()), envelope_mm_max=float(env.max()),
            within_tolerance=within, seconds=round(secs, 1)))
        print(f"{prox:7.1f}{rms.mean():10.2f}{np.percentile(rms,95):9.2f}{rms.max():9.2f}"
              f"{env.mean():10.2f}{env.max():9.1f}" +
              "".join(f"{within[str(int(t))]:9d}" for t in TOLERANCES_MM) +
              f"{secs:8.1f}")

    payload = dict(
        file=Path(args.file).name, n_quads=int(mesh.n_faces()),
        n_diagonals=rec.n_merged_quads, iters=args.iters,
        design_intent=dict(rms_mm_mean=float(base.mean()),
                            rms_mm_p95=float(np.percentile(base, 95)),
                            rms_mm_max=float(base.max()),
                            within_tolerance={str(int(t)): int((base <= t).sum())
                                              for t in TOLERANCES_MM}),
        sweep=rows,
        note=("Higher proximity weight holds the design surface harder and "
              "yields flatter-but-less-faithful vs less-flat-but-faithful. "
              "Panel rms is the fabrication axis (flat glass, and one bracing "
              "diagonal saved per panel brought inside tolerance); envelope is "
              "deviation from the architect's surface."),
    )
    dest = ROOT / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"\nwrote {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
