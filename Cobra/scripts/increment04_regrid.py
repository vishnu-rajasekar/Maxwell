#!/usr/bin/env python3
"""Increment 04 evidence (INCREMENT_04_CONJUGATE_REGRID.md):

    python scripts/increment04_regrid.py [--out runs/increment04]

1. Derived reference: bicubic spline through the 41 x 15 design grid, and its
   gap to the faceted design mesh and to the outline polyline.
2. Exact curvature on the spline: anticlastic fraction, principal-field
   coherence, misalignment of the design lines from the principal field,
   and conjugacy of the design directions.
3. Variant C: discrete conjugate reparameterization on the spline (fixed and
   sliding boundary), then the exact-planarity finisher; contract gates.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.conjugate_regrid import RegridConfig, SplineChart, grid_faces, reparameterize  # noqa: E402
from facade_copilot.curvature_grammar import structured_quad_grid  # noqa: E402
from facade_copilot.pattern_explorer import ordered_boundary_loop  # noqa: E402
from facade_copilot.planarity import ExactPlanarityConfig, planarity_residuals, planarize_exact  # noqa: E402
from facade_copilot.planarize.solver import envelope_error  # noqa: E402
from facade_copilot.planarize.surface_geometry import MeshSurface  # noqa: E402
from facade_copilot.workflow import from_3dm  # noqa: E402
from facade_copilot.workflow.contract import _off_outline, contract_gates, demo_contract  # noqa: E402
from facade_copilot.workflow.run import _boundary_segments  # noqa: E402

REF = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"


def curvature_on_spline(chart, X, density=4):
    ni, nj = X.shape[:2]
    from scipy.interpolate import RectBivariateSpline
    sp_ = [RectBivariateSpline(np.arange(ni), np.arange(nj), X[:, :, c], kx=3, ky=3, s=0) for c in range(3)]
    D = lambda u, v, a, b: np.stack([s.ev(u, v, dx=a, dy=b) for s in sp_], -1)
    nu, nv = density * (ni - 1) + 1, density * (nj - 1) + 1
    u, v = (x.ravel() for x in np.meshgrid(np.linspace(0, ni - 1, nu), np.linspace(0, nj - 1, nv), indexing="ij"))
    Su, Sv, Suu, Suv, Svv = D(u, v, 1, 0), D(u, v, 0, 1), D(u, v, 2, 0), D(u, v, 1, 1), D(u, v, 0, 2)
    N = np.cross(Su, Sv); N /= np.linalg.norm(N, axis=1)[:, None]
    E_, F_, G_ = (Su * Su).sum(1), (Su * Sv).sum(1), (Sv * Sv).sum(1)
    L_, M_, N_ = (Suu * N).sum(1), (Suv * N).sum(1), (Svv * N).sum(1)
    I = np.stack([np.stack([E_, F_], -1), np.stack([F_, G_], -1)], -2)
    II = np.stack([np.stack([L_, M_], -1), np.stack([M_, N_], -1)], -2)
    w, U = np.linalg.eig(np.linalg.solve(I, II)); w, U = w.real, U.real
    d1 = U[:, 0, 0, None] * Su + U[:, 1, 0, None] * Sv; d1 /= np.linalg.norm(d1, axis=1)[:, None]
    eu = Su / np.linalg.norm(Su, axis=1)[:, None]
    mis = np.degrees(np.arccos(np.clip(np.abs((d1 * eu).sum(1)), 0, 1))); mis = np.minimum(mis, 90 - mis)
    D1 = d1.reshape(nu, nv, 3)
    turn = np.r_[np.degrees(np.arccos(np.clip(np.abs((D1[1:] * D1[:-1]).sum(-1)), 0, 1))).ravel(),
                 np.degrees(np.arccos(np.clip(np.abs((D1[:, 1:] * D1[:, :-1]).sum(-1)), 0, 1))).ravel()]
    conj = np.abs(M_) / np.sqrt(np.abs(L_ * N_) + 1e-30)
    K = w[:, 0] * w[:, 1]
    return dict(anticlastic_fraction=float(np.mean(K < 0)), abs_k_max_per_m=float(np.abs(w).max()),
                sample_spacing_param=1.0 / density,
                principal_turn_deg=dict(mean=float(turn.mean()), p99=float(np.percentile(turn, 99))),
                design_line_misalignment_deg=dict(mean=float(mis.mean()), p90=float(np.percentile(mis, 90)),
                                                  max=float(mis.max())),
                design_conjugacy_ratio=dict(median=float(np.median(conj)), p90=float(np.percentile(conj, 90)),
                                            note="|II(Su,Sv)| / sqrt|II(Su,Su) II(Sv,Sv)|; 0 = conjugate"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/increment04")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()
    d = from_3dm(REF, mesh_layer=LAYER + "Mesh", diagonal_layer=LAYER + "Diagonals",
                 line_layers=(LAYER + "Main elements", LAYER + "Diagonals"))
    V0 = d.V * 1e-3
    surf = MeshSurface(d.target_V * 1e-3, d.target_T)
    segs = _boundary_segments(V0, d.F)
    G = structured_quad_grid(d.quad_mesh(1e-3))
    ni, nj = G.shape
    X = V0[G]
    chart = SplineChart(X)
    Fg = grid_faces(ni, nj)
    Vd = X.reshape(-1, 3)

    # 1. derived reference vs faceted design
    u, v = (x.ravel() for x in np.meshgrid(np.linspace(0, ni - 1, 161), np.linspace(0, nj - 1, 57), indexing="ij"))
    gap = envelope_error(chart(u, v), surf) * 1000
    ub = np.linspace(0, ni - 1, 401)
    reference = dict(
        kind="derived: bicubic spline interpolating the 41 x 15 design vertices",
        gap_to_faceted_mm=dict(max=float(gap.max()), p95=float(np.percentile(gap, 95)), median=float(np.median(gap))),
        spline_boundary_off_polyline_mm={side: float((_off_outline(chart(ub, 0 * ub + jv), segs) * 1000).max())
                                         for side, jv in (("j=0", 0.0), ("j=max", nj - 1.0))})
    print("reference:", reference, flush=True)

    # 2. curvature
    curv = curvature_on_spline(chart, X)
    print("curvature:", curv, flush=True)

    # 3. variant C
    UV0 = np.stack(np.meshgrid(np.arange(ni, dtype=float), np.arange(nj, dtype=float), indexing="ij"), -1)
    E = np.unique(np.sort(np.vstack([np.stack([Fg[:, k], Fg[:, (k + 1) % 4]], 1) for k in range(4)]), 1), axis=0)
    rows = []
    for bmode in ("fixed", "slide"):
        t0 = time.perf_counter()
        rr = reparameterize(chart, UV0, RegridConfig(boundary=bmode))
        on_s = contract_gates(rr.V, Fg, Vd, surf, segs, demo_contract())
        for fmode in ("fixed", "glide"):
            res = planarize_exact(rr.V, Fg, E, ordered_boundary_loop(Fg), surf, segs,
                                  ExactPlanarityConfig(boundary_mode=fmode))
            g = contract_gates(res.V, Fg, Vd, surf, segs, demo_contract())
            row = dict(variant="C_conjugate_reparam", chart_boundary=bmode, finisher_boundary=fmode,
                       regrid_stages=rr.stages, on_spline_before_finisher=dict(failed=on_s["failed"], measures=on_s["measures"]),
                       finisher=res.stop_reason, iterations=res.iterations, accepted=g["accepted"],
                       failed_gates=g["failed"], measures=g["measures"], seconds=round(time.perf_counter() - t0, 1))
            rows.append(row)
            m = g["measures"]
            print(f"C chart={bmode} finish={fmode}: on-S norm {on_s['measures']['planarity_norm_max']:.1e} "
                  f"(valid {on_s['measures']['n_invalid'] == 0}) -> {res.stop_reason} norm {m['planarity_norm_max']:.1e} "
                  f"invalid {m['n_invalid']} accepted {g['accepted']}", flush=True)

    summary = dict(schema="cobra.increment04/1", reference=reference, curvature=curv, candidates=rows,
                   n_accepted=sum(r["accepted"] for r in rows),
                   outcome=("accepted alternative found" if any(r["accepted"] for r in rows) else
                            "No accepted alternative was found within this bounded search."),
                   elapsed_s=round(time.perf_counter() - t_all, 1))
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=float) + "\n")
    print(summary["outcome"], summary["elapsed_s"], "s")


if __name__ == "__main__":
    main()
