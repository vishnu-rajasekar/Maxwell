#!/usr/bin/env python3
"""Increment 08 (INCREMENT_08_BOUNDARY_2X2.md): boundary x circularity, 2x2.

    python scripts/increment08_boundary_2x2.py [--cells A,B,C,D] [--out DIR] [--slideoff masked|legacy]
        ->  runs/increment08_repair1/  (default)

Same design-layout seed on the H2b patch in every cell; only circularity and
the outline treatment (attraction vs Piker-style slide-off) change.

runs/increment08/ is the original evidence, produced before repair round 1 by
a slide-off projector that kept a proximity row with zero current residual
(a restraint on normal motion). Do not overwrite it.
"""
import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from facade_copilot.panel_quality import BuildLimits, panel_quality  # noqa: E402
from facade_copilot.planarity import planarity_residuals, shape_state  # noqa: E402
from facade_copilot.planarize.tang_hybrid import (HybridConfig, circularity_residuals,  # noqa: E402
                                                  fairness_measures, grid_polylines, solve_hybrid)
from facade_copilot.workflow.export import _write_obj  # noqa: E402
from increment07_rescore import read_obj  # noqa: E402
from increment07_tang_hybrid import grid_faces, roof_projectors, roof_setup  # noqa: E402

OUT = ROOT / "runs/increment08_repair1"
GATES = dict(planarity=1e-10, circularity=1e-10, edge_min_mm=750.0, edge_max_mm=4000.0, aspect=3.0,
             corner_deg=30.0, geodesic_turn_deg=20.0, length_ratio=1.5, dev_cap_mm=500.0)
CELLS = {"A": dict(circular=False, boundary="outline"), "B": dict(circular=False, boundary="slideoff"),
         "C": dict(circular=True, boundary="outline"), "D": dict(circular=True, boundary="slideoff")}
EDGE_TOL = 1e-6          # parameter units: a closest point this near the domain edge is "on the boundary"


def on_reference_boundary(R, uv):
    (u0, u1), (v0, v1) = R.domain
    return ((uv[:, 0] <= u0 + EDGE_TOL) | (uv[:, 0] >= u1 - EDGE_TOL)
            | (uv[:, 1] <= v0 + EDGE_TOL) | (uv[:, 1] >= v1 - EDGE_TOL))


def slideoff_projector_legacy(R):
    """The pre-repair slide-off projector that produced runs/increment08/: on the
    boundary the target is the vertex itself, but the proximity row stays active
    (zero current residual, so it still restrains normal motion). Kept only to
    reproduce that evidence: --slideoff legacy."""
    def project_m(Pm):
        uv = R.closest_uv(Pm * 1000.0)
        fr = R.frame(uv[:, 0], uv[:, 1])
        T = fr.P * 1e-3
        off = on_reference_boundary(R, uv)
        T[off] = Pm[off]
        return T, fr.N
    return project_m


def slideoff_projector(R):
    """Piker's SlideOff: attraction to the closest reference point, except where
    that point lies on the reference boundary; there the proximity row is
    switched off through the solver's `active` mask (weight zero). The surface
    normal is still returned for fairness."""
    def project_m(Pm):
        uv = R.closest_uv(Pm * 1000.0)
        fr = R.frame(uv[:, 0], uv[:, 1])
        return fr.P * 1e-3, fr.N, ~on_reference_boundary(R, uv)
    return project_m


def measure(R, V, F, seed, pls):
    q0 = seed[F]
    Nref = np.zeros((len(F), 3))
    for k in range(4):
        Nref += np.cross(q0[:, k], q0[:, (k + 1) % 4])
    Nref /= np.linalg.norm(Nref, axis=1)[:, None]
    ok, why = shape_state(V, F, Nref, GATES["edge_min_mm"], GATES["corner_deg"])
    q = V[F]
    e = np.linalg.norm(np.roll(q, -1, axis=1) - q, axis=2)
    asp = np.asarray(panel_quality(V * 1e-3, F, BuildLimits(max_rms_mm=np.inf, max_aspect=np.inf, min_edge_mm=0.0,
                                                            require_convex=False), units_per_m=1000.0).aspect)
    uvV = R.closest_uv(V)
    fm = fairness_measures(V, pls, normals=R.frame(uvV[:, 0], uvV[:, 1]).N)
    S = np.vstack([V, 0.5 * (q + np.roll(q, -1, axis=1)).reshape(-1, 3), q.mean(axis=1)])
    uv = R.closest_uv(S)
    d = np.linalg.norm(R(uv[:, 0], uv[:, 1]) - S, axis=1)
    off = on_reference_boundary(R, uv)
    dev_in = d[~off] if (~off).any() else np.zeros(1)
    area = float(sum(0.5 * np.linalg.norm(np.cross(p[2] - p[0], p[3] - p[1])) for p in q))
    return dict(planarity_norm_max=planarity_residuals(V, F)["norm_max"],
                circularity_norm_max=circularity_residuals(V, F)["norm_max"],
                invalid=int((~ok).sum()), invalid_why=why, edge_min_mm=float(e.min()), edge_max_mm=float(e.max()),
                aspect_max=float(asp.max()), dev_mm_max=float(dev_in.max()), dev_mm_p95=float(np.percentile(dev_in, 95)),
                overhang_samples=int(off.sum()), overhang_mm_max=float(d[off].max()) if off.any() else 0.0,
                area_m2=area * 1e-6, kink_3d_deg_max=fm["turn_deg_max"], **fm)


COVERAGE_DEFINITION = (
    "outline_gap_mm_max / outline_overhang_mm_max / outline_row_on_edge_mm_max are CORRESPONDENCE "
    "distances: for each outline-row vertex, take the u of its closest reference-surface point, then "
    "measure to the edge point (u, v=0). This is not the nearest distance to the outline curve (it can "
    "exceed it), and a vertex-only measure does not establish continuous coverage.")


def coverage(R, V, outline_row):
    """Outline row of the mesh against the v = 0 edge: gap (row inside the roof)
    and overhang (row beyond the edge), in mm. Correspondence distance, not the
    nearest distance to the outline: see COVERAGE_DEFINITION."""
    P = V[outline_row]
    uv = R.closest_uv(P)
    C = R(uv[:, 0], np.full(len(uv), R.domain[1][0]))
    d = np.linalg.norm(P - C, axis=1)
    inside = uv[:, 1] > R.domain[1][0] + EDGE_TOL
    return dict(outline_gap_mm_max=float(d[inside].max()) if inside.any() else 0.0,
                outline_overhang_mm_max=float(d[~inside].max()) if (~inside).any() else 0.0,
                outline_row_on_edge_mm_max=float(d.max()))


def run_cell(name, spec, R, seed, ni, nj, slideoff="masked"):
    F = grid_faces(ni, nj)
    pls = grid_polylines(ni, nj)
    idx = np.arange(ni * nj).reshape(ni, nj)
    outline_row = idx[:, 0]
    cfg = HybridConfig(w_fair=1.0, w_prox=1.0, circularity=spec["circular"])
    cfg.boundary_ids = np.unique(np.r_[idx[0, :], idx[-1, :], idx[:, -1]])       # non-outline sides
    project_m, outline_m = roof_projectors(R)
    if spec["boundary"] == "outline":
        cfg.boundary_ids = np.unique(np.r_[cfg.boundary_ids, outline_row])
        fixed = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
        kw = dict(outline_ids=outline_row, outline_project=outline_m)
    else:
        project_m = slideoff_projector(R) if slideoff == "masked" else slideoff_projector_legacy(R)
        fixed = np.array([idx[0, -1], idx[-1, -1]])
        kw = {}
    t0 = time.perf_counter()
    res = solve_hybrid(seed * 1e-3, F, pls, project_m, cfg, fixed_ids=fixed, **kw)
    secs = time.perf_counter() - t0
    Vf = res.V * 1e3
    tag = f"cell{name}_{'circular' if spec['circular'] else 'plainPQ'}_{spec['boundary']}"
    _write_obj(OUT / f"{tag}_seed.obj", seed, F, tag + " seed (mm)")
    _write_obj(OUT / f"{tag}_final.obj", Vf, F, tag + " final (mm)")
    Ve, Fe = read_obj(OUT / f"{tag}_final.obj")
    m, m0 = measure(R, Vf, F, seed, pls), measure(R, seed, F, seed, pls)
    exported = dict(planarity_norm_max=planarity_residuals(Ve, Fe)["norm_max"],
                    circularity_norm_max=circularity_residuals(Ve, Fe)["norm_max"])
    g = dict(planarity_after_export=exported["planarity_norm_max"] <= GATES["planarity"], valid=m["invalid"] == 0,
             edges=GATES["edge_min_mm"] <= m["edge_min_mm"] and m["edge_max_mm"] <= GATES["edge_max_mm"],
             aspect=m["aspect_max"] <= GATES["aspect"], length_ratio=m["length_ratio_max"] <= GATES["length_ratio"],
             geodesic_turn_experimental=m["geodesic_turn_deg_max"] <= GATES["geodesic_turn_deg"],
             deviation_cap_provisional=m["dev_mm_max"] <= GATES["dev_cap_mm"])
    if spec["circular"]:
        g["circularity_after_export"] = exported["circularity_norm_max"] <= GATES["circularity"]
    cov, cov0 = coverage(R, Vf, outline_row), coverage(R, seed, outline_row)
    accepted = all(g.values())
    try:
        from increment05_validation import render
        bad = np.zeros(len(F), bool)
        render(OUT / f"{tag}.png", [("seed", seed * 1e-3, F, bad), ("final", Vf * 1e-3, F, bad)],
               f"{tag}: {res.stop_reason}; plan {m['planarity_norm_max']:.0e} circ {m['circularity_norm_max']:.0e}; "
               f"accepted={accepted}")
    except Exception as exc:   # images are evidence, not a gate
        print("render failed:", exc)
    print(f"{name} {tag:30s} {res.stop_reason:22s} ({res.termination}) it={res.iterations:3d} {secs:5.0f}s plan={exported['planarity_norm_max']:.1e} "
          f"circ={exported['circularity_norm_max']:.1e} inv={m['invalid']} edges={m['edge_min_mm']:.0f}-{m['edge_max_mm']:.0f} "
          f"asp={m['aspect_max']:.2f} ratio={m['length_ratio_max']:.2f} geod={m['geodesic_turn_deg_max']:.1f} "
          f"kink={m['kink_3d_deg_max']:.1f} dev={m['dev_mm_p95']:.0f}/{m['dev_mm_max']:.0f} "
          f"overhang={m['overhang_mm_max']:.0f} gap={cov['outline_gap_mm_max']:.0f} accepted={accepted} "
          f"failed={[k for k, v in g.items() if not v]}", flush=True)
    config = {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in dataclasses.asdict(cfg).items()}
    return dict(cell=name, tag=tag, **spec, slideoff_variant=slideoff if spec["boundary"] == "slideoff" else None,
                config=config, stop=res.stop_reason, termination=res.termination,
                iterations=res.iterations, seconds=round(secs, 1),
                measures=m, seed_measures=m0, exported=exported, coverage=cov, seed_coverage=cov0, gates=g,
                accepted=accepted, fixed_ids=fixed.tolist(), history=[h[:3] for h in res.history])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="A,B,C,D")
    ap.add_argument("--out", default=None, help="evidence directory (default runs/increment08_repair1)")
    ap.add_argument("--slideoff", choices=("masked", "legacy"), default="masked",
                    help="legacy = the pre-repair projector (reproduces runs/increment08/); requires --out")
    ap.add_argument("--overwrite", action="store_true", help="allow replacing an existing results_2x2.json")
    args = ap.parse_args()
    global OUT
    if args.slideoff == "legacy" and not args.out:
        ap.error("--slideoff legacy requires an explicit --out (it must not write into the repaired evidence)")
    if args.out:
        OUT = Path(args.out).resolve()
    if (OUT / "results_2x2.json").exists() and not args.overwrite:
        ap.error(f"{OUT} already holds results_2x2.json; choose another --out or pass --overwrite")
    OUT.mkdir(parents=True, exist_ok=True)
    R, d, G, sub = roof_setup((10, 22), (0, 7))
    ni, nj = sub.shape
    seed = d.V[sub].reshape(-1, 3)
    rows = [run_cell(c, CELLS[c], R, seed, ni, nj, args.slideoff) for c in args.cells.split(",")]
    res = dict(spec="INCREMENT_08_BOUNDARY_2X2.md", patch=dict(cells_i=[10, 22], cells_j=[0, 7], ni=ni, nj=nj),
               gates=GATES, slideoff_variant=args.slideoff, metric_definitions=dict(coverage=COVERAGE_DEFINITION),
               rows=rows, n_accepted=sum(r["accepted"] for r in rows))
    (OUT / "results_2x2.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist")
                                                     else (bool(o) if isinstance(o, np.bool_) else str(o))) + "\n")
    print("accepted", res["n_accepted"], "of", len(rows))


if __name__ == "__main__":
    main()
