#!/usr/bin/env python3
"""Bounded route comparison for the Explore acceptance contract
(EXPLORE_CONTRACT.md §5).

    python scripts/explore_exact_planarity.py [--out runs/explore_benchmark]

Every route reuses an existing seed generator; each seed is finished by
`planarity.planarize_exact` (hard planarity) and then judged ONLY by the
independent metric and the contract's shape gates. Nothing here changes a
limit to make a candidate pass.

Routes (all on the reference gridshell, demo preset, all limits ASSUMED):
  R0 supplied grid                       glide, fixed
  R1 orientation search (rotate in UV)   -30, -15, +15, +30 deg, glide
  R2 curvature grammar (regenerated)     16 topologies, glide
  R3 integrated principal pattern        glide, fixed
  R4 Tang guided projection (25 it) -> finisher   glide, fixed
  R5 parallel-edge (trapezoidal) net fitted to the design, both grid
     directions: planar BY CONSTRUCTION (v[i+1,j] - v[i,j] = lam[i,j] e[i]),
     then the finisher in fixed mode as a polish. Added in this increment;
     the only new generator.
Budget: 28 geometric candidates, <= 400 finisher iterations each.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.curvature_grammar import (coarse_seed_from_grid, curvature_guided_grammar_seeds,  # noqa: E402
                                              estimate_principal_field, field_alignment,
                                              integrated_principal_pattern, oval_densify, relax_on_surface)
from facade_copilot.pattern_explorer import (PatternSearchConfig, harmonic_disk_parameterization,  # noqa: E402
                                             ordered_boundary_loop, planarize_mesh, rotate_grid_on_surface)
from facade_copilot.planarity import (MAX_COORD_RATIO, PLANARITY_TOL_NORM, ExactPlanarityConfig,  # noqa: E402
                                      coordinate_ratio, planarity_residuals, planarize_exact)
from facade_copilot.planarize.surface_geometry import MeshSurface  # noqa: E402
from facade_copilot.workflow import from_3dm  # noqa: E402
from facade_copilot.workflow.contract import contract_gates, demo_contract  # noqa: E402
from facade_copilot.workflow.run import _boundary_segments  # noqa: E402

REF = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"


def edges_of(F):
    return np.array(sorted({(min(int(a), int(b)), max(int(a), int(b)))
                            for f in F for a, b in zip(f, np.roll(f, -1))}), dtype=np.intp)


def parallel_edge_net(X, iters=200):
    """Least-squares fit of a parallel-edge net to grid points X (ni, nj, 3):
    every i-edge in row i is parallel to one direction e_i, so every quad has
    two parallel sides and is planar by construction. Alternating linear
    least squares: e fixed -> (v0_j, lam_ij) per column; (v0, lam) fixed -> e."""
    ni, nj, _ = X.shape
    e = (X[1:] - X[:-1]).mean(axis=1)
    e /= np.linalg.norm(e, axis=1)[:, None]
    for _ in range(iters):
        A = np.zeros((ni * 3, 3 + ni - 1))
        for i in range(ni):
            A[3 * i:3 * i + 3, :3] = np.eye(3)
            for k in range(i):
                A[3 * i:3 * i + 3, 3 + k] = e[k]
        sol = np.linalg.lstsq(A, X.transpose(0, 2, 1).reshape(ni * 3, nj), rcond=None)[0]
        v0, lam = sol[:3].T, sol[3:]
        M = np.zeros((ni * nj, ni - 1))
        for i in range(ni):
            for k in range(i):
                M[i * nj:(i + 1) * nj, k] = lam[k]
        e = np.linalg.lstsq(M, (X - v0[None]).reshape(ni * nj, 3), rcond=None)[0]
        e /= np.linalg.norm(e, axis=1)[:, None]
    return v0[None] + np.concatenate([np.zeros((1, nj, 3)), np.cumsum(lam[:, :, None] * e[:, None, :], axis=0)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/explore_benchmark")
    ap.add_argument("--quick", action="store_true", help="R0 only (smoke run)")
    ap.add_argument("--only", default=None, help="comma-separated route prefixes to run, e.g. R5")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()

    d = from_3dm(REF, mesh_layer=LAYER + "Mesh", diagonal_layer=LAYER + "Diagonals",
                 line_layers=(LAYER + "Main elements", LAYER + "Diagonals"))
    s = 1e-3                                          # mm -> m internally
    V0, F0 = d.V * s, d.F
    surf = MeshSurface(d.target_V * s, d.target_T)
    segs = _boundary_segments(V0, F0)
    contract = demo_contract()
    mesh0 = d.quad_mesh(s)

    seeds = [("R0_supplied", "glide", V0, F0), ("R0_supplied", "fixed", V0, F0)]
    if not args.quick:
        par = harmonic_disk_parameterization(mesh0)
        for ang in (-30.0, -15.0, 15.0, 30.0):
            m = rotate_grid_on_surface(mesh0, ang, par)
            seeds.append((f"R1_rotate_{ang:+.0f}", "glide", m.V, m.F))
        field = estimate_principal_field(V0, F0, rings=2)
        from facade_copilot.rhino_io import boundary_loop_edges
        be = boundary_loop_edges(F0)
        bsegs = np.stack([V0[be[:, 0]], V0[be[:, 1]]], axis=1)
        for k, topo in enumerate(curvature_guided_grammar_seeds(coarse_seed_from_grid(mesh0, 7, 5), field, 7, 5,
                                                                max_seeds=16)):
            dense = relax_on_surface(oval_densify(topo, 560), surf, bsegs, iterations=35, field=field,
                                     field_weight=.35)
            seeds.append((f"R2_grammar_{k:02d}", "glide", dense.V, dense.F))
        pm, alpha = integrated_principal_pattern(mesh0, field)
        Vp = surf.project_batch(pm.V)
        seeds += [(f"R3_principal_a{alpha:.3f}", "glide", Vp, pm.F), (f"R3_principal_a{alpha:.3f}", "fixed", Vp, pm.F)]
        for mode in ("glide", "fixed"):
            _, Vt = planarize_mesh(mesh0, surf, segs, 1.0, PatternSearchConfig(planarize_iters=25), boundary_mode=mode)
            seeds.append((f"R4_tang25_then_exact", mode, Vt, F0))
        from facade_copilot.curvature_grammar import structured_quad_grid
        G = structured_quad_grid(mesh0)
        for tag, GG in (("i", G), ("j", G.T)):
            Vn = V0.copy()
            Vn[GG] = parallel_edge_net(V0[GG])
            seeds.append((f"R5_parallel_edge_{tag}", "fixed", Vn, F0))
    if args.only:
        keep = tuple(args.only.split(","))
        seeds = [x for x in seeds if x[0].startswith(keep)]

    rows = []
    for name, mode, Vs, F in seeds:
        F = np.asarray(F, dtype=np.intp)
        t0 = time.perf_counter()
        res = planarize_exact(Vs, F, edges_of(F), ordered_boundary_loop(F), surf, segs,
                              ExactPlanarityConfig(boundary_mode=mode, max_iters=400))
        # orientation reference: the design wherever the topology is the design's
        same = F.shape == F0.shape and np.array_equal(F, F0)
        g = contract_gates(res.V, F, V0 if same else Vs, surf, segs, contract)
        seed_pr = planarity_residuals(Vs, F)
        row = dict(route=name, boundary_mode=mode, n_panels=int(len(F)), finisher=res.stop_reason,
                   iterations=res.iterations, seconds=round(time.perf_counter() - t0, 2),
                   seed_norm_max=seed_pr["norm_max"], seed_norm_median=float(np.median(seed_pr["norm"])),
                   accepted=g["accepted"], failed_gates=g["failed"], measures=g["measures"])
        rows.append(row)
        print(f"{name:26s} {mode:5s} {res.stop_reason:9s} it={res.iterations:3d} "
              f"norm={g['measures']['planarity_norm_max']:.1e} accepted={g['accepted']} failed={g['failed']}",
              flush=True)

    summary = dict(
        schema="cobra.explore_benchmark/1", source=str(REF.relative_to(ROOT)), contract=contract,
        tolerance=dict(planarity_norm=PLANARITY_TOL_NORM, max_coord_ratio=MAX_COORD_RATIO,
                       coord_ratio_reference=coordinate_ratio(V0, F0)),
        n_candidates=len(rows), n_accepted=sum(r["accepted"] for r in rows),
        outcome=("accepted alternative found" if any(r["accepted"] for r in rows)
                 else "No accepted alternative was found within this bounded search."),
        elapsed_s=round(time.perf_counter() - t_all, 1), candidates=rows)
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=float) + "\n")
    print(summary["outcome"], f"({summary['elapsed_s']} s)")


if __name__ == "__main__":
    main()
