#!/usr/bin/env python3
"""Increment 09 preflight (INCREMENT_09_CONSTRAINT_PREFLIGHT.md).

Replays the saved baselines with their original settings, measures every
result under the proposed comparison rules (contract.json), checks the
measurements on cases with known answers, and writes a folder that can check
itself later without solving again.

    PY scripts/increment09_preflight.py --out /absolute/new/folder
    PY scripts/increment09_preflight.py --verify /absolute/folder
    PY scripts/increment09_preflight.py --out /absolute/new/folder --remeasure /absolute/earlier/folder

--out refuses a folder that already exists. Each baseline solve runs in its
own process with a 180 s wall cap, at most 10 solves and 30 min in total;
a timeout is recorded, never retried. --verify re-hashes every file, checks
the case list, settings and budgets, reloads the saved geometry and recomputes
the geometry-only measurements, and reports source files that have changed
since the run ("stale"). It runs no baseline solve (only the tiny fixture
solves inside the known-answer checks, which it recomputes).
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import platform
import runpy
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from facade_copilot.cold_bend import cold_bend_screen  # noqa: E402
from facade_copilot.coverage import (coverage, coverage_refinement, fixed_corner_conflicts,  # noqa: E402
                                     self_intersections, winding_report)
from facade_copilot.node_geometry import beam_twist_deg  # noqa: E402
from facade_copilot.planarity import planarity_residuals, shape_state  # noqa: E402
from facade_copilot.planarize.tang_hybrid import (HybridConfig, circularity_residuals,  # noqa: E402
                                                  fairness_measures, grid_polylines, solve_hybrid)
from facade_copilot.workflow.export import _write_obj  # noqa: E402

SOLVE_CAP_S = 180.0
TOTAL_CAP_S = 1800.0
MAX_SOLVES = 10
COVER_LEVELS = 3
RHINO = ROOT / "tests/rhino"
EOC = RHINO / "2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
EXPLORATORY = ROOT / "runs/exploratory_2026-10-19"

# The remesh probe builds its settings inside the script; freeze both the
# values it passes and the solver defaults it relies on (HybridConfig at the
# baseline), and check them against the probe and solver sources in a folder.
HYBRID_DEFAULTS = dict(iters_main=60, iters_polish=140, w_fair=0.1, w_prox=0.01, w_outline=1.0, delta=0.001,
                       decay=0.85, tol=1e-11, circularity=True, edge_min=0.75, angle_min_deg=30.0,
                       fair_mode="tangential", w_fair_normal=0.0, w_prox_boundary=1.0, max_backtracks=8,
                       circ_ramp_iters=0, w_hard=100.0, reduction=0.15)
QR_EXPECT = dict(passed=dict(w_fair=1.0, w_prox=1.0, circularity=False), defaults=HYBRID_DEFAULTS,
                 iters_main=60, iters_polish=140)

# --- the case list --------------------------------------------------------------------------

PLANS = {
    "baseline": [
        dict(id="H1_amp00", family="H1", solves=1, params=dict(amp=0.0),
             expect=dict(w_prox=1.0, w_fair=0.01, iters_main=60, iters_polish=140, circularity=True, angle_min_deg=30.0, edge_min="0.3 x spacing")),
        dict(id="H1_amp05", family="H1", solves=1, params=dict(amp=0.05),
             expect=dict(w_prox=1.0, w_fair=0.01, iters_main=60, iters_polish=140, circularity=True, angle_min_deg=30.0, edge_min="0.3 x spacing")),
        dict(id="H1_amp15", family="H1", solves=1, params=dict(amp=0.15),
             expect=dict(w_prox=1.0, w_fair=0.01, iters_main=60, iters_polish=140, circularity=True, angle_min_deg=30.0, edge_min="0.3 x spacing")),
        dict(id="I08_A", family="I08", solves=1, params=dict(cell="A"),
             expect=dict(w_fair=1.0, w_prox=1.0, iters_main=60, iters_polish=140, circularity=False)),
        dict(id="I08_B", family="I08", solves=1, params=dict(cell="B"),
             expect=dict(w_fair=1.0, w_prox=1.0, iters_main=60, iters_polish=140, circularity=False)),
        dict(id="I08_C", family="I08", solves=1, params=dict(cell="C"),
             expect=dict(w_fair=1.0, w_prox=1.0, iters_main=60, iters_polish=140, circularity=True)),
        dict(id="I08_D", family="I08", solves=1, params=dict(cell="D"),
             expect=dict(w_fair=1.0, w_prox=1.0, iters_main=60, iters_polish=140, circularity=True)),
        dict(id="QR_uniform", family="QR", solves=1, params=dict(tag="QR_uniform"),
             expect=QR_EXPECT),
        dict(id="QR_uniform_dense", family="QR", solves=1, params=dict(tag="QR_uniform_dense"),
             expect=QR_EXPECT),
        dict(id="QR_principal_guided", family="QR", solves=0, params=dict(tag="QR_principal_guided"),
             note="4 triangles among its faces; the solver is quad-only (D6), so it cannot be replayed. "
                  "Recorded as not solvable, not replaced by a different remesh."),
        dict(id="QR_principal_g0_long", family="QR", solves=1, params=dict(tag="QR_principal_g0_long"),
             expect=QR_EXPECT,
             note="the principal-guided remesh that the 2026-10-19 session actually solved (all quads)"),
        dict(id="OPT_probe", family="OPT", solves=0,
             note="saved optimizer-comparison geometry, rescored; no new optimizer run"),
    ],
    # small and fast: used by tests/test_increment09_preflight.py
    "synthetic": [
        dict(id="SYN_lifted", family="SYN", solves=1, params=dict(reverse=False), expect=dict(iters_main=20, iters_polish=40, circularity=False, edge_min=0.1, angle_min_deg=51.0, w_prox=0.0, w_fair=0.0)),
        dict(id="SYN_lifted_reversed", family="SYN", solves=1, params=dict(reverse=True), expect=dict(iters_main=20, iters_polish=40, circularity=False, edge_min=0.1, angle_min_deg=51.0, w_prox=0.0, w_fair=0.0)),
    ],
}

# --- the proposed comparison rules ----------------------------------------------------------

CONTRACT = {
    "status": "proposed for new experiments; never applied to rewrite a historical verdict",
    "units": "mm for every stored coordinate and length; the solver works in metres",
    "panel_contracts": {
        "plain_pq": "flat four-sided panels; circularity rows OFF (HybridConfig(circularity=False)); "
                    "the legacy default circularity=True is not changed",
        "circular_pq": "flat panels whose corners lie on a circle; a stricter, separate contract",
        "cold_bent_screen": "reported only: corner warp against diagonal/52 (cold_bend.py); "
                            "a geometric screen, not a glass or stress approval",
    },
    "flat_panel_gate": {"value": 1e-10, "metric": "max normalised plane residual per quad after "
                        "lossless OBJ export and reload", "source": "ROADMAP.md numerical boundaries"},
    "vertex_roles": {
        "locked": "fixed_ids: coordinates eliminated from the solve",
        "sliding": "outline_ids: pulled onto a boundary curve (soft rows in the legacy solver; an exact "
                   "rule in P1)",
        "free": "everything else",
        "supports": "physical supports are a structural input; none are used by these geometry cases",
    },
    "shape_limits": {"edge_min_mm": 750.0, "edge_max_mm": 4000.0, "aspect_max": 3.0, "corner_deg_min": 30.0,
                     "source": "Increment 07/08 GATES (study values); H1 uses its own 0.3 x spacing edge "
                               "limit and 5% x spacing deviation, unchanged"},
    "deviation": "no approved project limit. The 50 mm (EXPLORE_CONTRACT) and 500 mm (Increment 07/08) "
                 "caps belong to different studies; both are reported where the original study used "
                 "them and neither becomes a default",
    "fairness": "3D turning and turning measured within the reference surface are both reported. Which "
                "one is a gate is declared per surface BEFORE a run (user decision 2026-10-25); the "
                "20 deg within-surface value is an assumed study gate from Increment 07",
    "surfaces": {
        "reference": "the original design surface, never changed: BaseSrf.3dm NURBS for the roof, the "
                     "analytic C2 hyperboloid for H1. Every departure and coverage number is measured to it",
        "edited_surface": "an optional deformed copy (P2 Shape mode) is a separate candidate surface; it "
                          "never replaces the reference as the measuring target",
        "panels": "the candidate mesh being judged",
        "region": "the part of the reference the panels should cover: the seed's footprint pulled onto "
                  "the reference (roof patches), the whole reference (full-roof remeshes), the control "
                  "surface (H1)",
    },
    "boundary_and_guides": {
        "outline_on_curve_mm": {"value": 1.0, "metric": "nearest distance from each sliding vertex to the "
                                "outline curve", "source": "assumed study value; P1 holds it as an exact rule"},
        "reference_edge_tol_param": {"value": 1e-6, "metric": "parameter distance at which a closest point "
                                     "counts as on the reference boundary (slide-off)",
                                     "source": "Increment 08 EDGE_TOL"},
        "guide_curves": "none in these cases; when used, the same 1 mm nearest-distance rule applies",
    },
    "conditioning": {
        "rule": "a residual cannot be resolved below about 2.2e-16 x (largest coordinate) / (panel size). "
                "Each case reports that floor and must keep it at least 100 times below the 1e-10 gate "
                "(floor <= 1e-12); otherwise coordinates are re-centred before judging",
        "source": "double-precision rounding; ROADMAP numerical boundaries",
    },
    "coverage": {
        "rule": "a region point is covered when the line through it along the region's normal crosses a "
                "panel within reach of the point and that panel is tilted at most 60 degrees from the "
                "region there; reach = the longest panel edge (quad edges, not the diagonals used to split "
                "quads into triangles)",
        "departure": "how far along that line the nearest such panel sits (flat panels on a curved surface "
                     "sit off it by their sag); max over nodes, p95 weighted by area",
        "gap": "an uncovered region point, sized by its whole distance to the nearest panel",
        "overhang": "a panel point whose nearest region point lies on the region's boundary (past the "
                    "edge), sized by its whole distance to the region",
        "covered_fraction": "area share of the region that is covered",
        "overlap_area_estimate": "panel area over the region minus covered region area (folds, double sheets)",
        "sampling": "exact point-to-triangle distances at sampled points; triangles split into a power of "
                    "two parts so halving h only adds points; h0 = median seed edge / 2, halved twice; the "
                    "change at the last halving is reported. Maxima are lower bounds, not certificates",
        "holes_and_trims": "points are taken only on the region mesh, so trimmed-away areas never count "
                           "as uncovered; a hole in the candidate shows as uncovered region points",
        "not_coverage": "a mesh area ratio, and the Increment 08 outline correspondence distance",
    },
    "other_reported": ["self-intersecting face pairs: an edge of one face crossing a triangle of another "
                       "face that shares no vertex with it; coplanar overlaps and crossings between "
                       "neighbouring faces are not detected, so 'none found' is not a full guarantee",
                       "face winding against the reference normals; a minority disagreeing is a fold",
                       "faces whose four corners are all fixed but not coplanar (a contradiction)",
                       "beam twist at nodes with averaged-normal node axes (deg)"],
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _conv(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return str(o)


def jsonable(obj):
    """obj exactly as it reads back from a saved JSON file."""
    return json.loads(json.dumps(obj, default=_conv))


def jdump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, default=_conv) + "\n")


def read_obj(path):
    V, F = [], []
    for line in Path(path).read_text().splitlines():
        if line.startswith("v "):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            F.append([int(x.split("/")[0]) - 1 for x in line.split()[1:]])
    return np.array(V, float), F


def quads(F):
    return np.array(F, np.intp) if F and all(len(f) == 4 for f in F) else None


# --- case runners (each runs in its own process) ---------------------------------------------

def _grid_region_from_seed(R, seed, ni, nj, s=4):
    """The intended region of a roof patch: the seed's footprint, each quad
    subdivided s x s bilinearly and pulled onto the reference surface."""
    S = seed.reshape(ni, nj, 3)
    t = np.linspace(0, 1, s + 1)
    rows = (ni - 1) * s + 1
    cols = (nj - 1) * s + 1
    P = np.zeros((rows, cols, 3))
    for i in range(ni - 1):
        for j in range(nj - 1):
            a, b, c, d = S[i, j], S[i + 1, j], S[i + 1, j + 1], S[i, j + 1]
            for p, u in enumerate(t):
                for q, v in enumerate(t):
                    P[i * s + p, j * s + q] = (1 - u) * (1 - v) * a + u * (1 - v) * b + u * v * c + (1 - u) * v * d
    P = P.reshape(-1, 3)
    uv = R.closest_uv(P)
    P = R(uv[:, 0], uv[:, 1])
    idx = np.arange(rows * cols).reshape(rows, cols)
    Fr = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    return P, Fr


def _nurbs_region(R, nu=241, nv=81):
    (u0, u1), (v0, v1) = R.domain
    U, W = np.meshgrid(np.linspace(u0, u1, nu), np.linspace(v0, v1, nv), indexing="ij")
    P = R(U.ravel(), W.ravel())
    idx = np.arange(nu * nv).reshape(nu, nv)
    Fr = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    return P, Fr


def run_h1(case, out):
    """Increment 07 gate H1, one perturbation, exactly as gate_h1 builds it."""
    import increment05_validation as iv
    from increment07_tang_hybrid import grid_faces, judge
    c = iv.CONTROLS["C2_hyperboloid_principal"]
    ni, nj = c["ni"], c["nj"]
    V = iv.param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj)) * 1000.0
    F = grid_faces(ni, nj)
    surf = iv.fine_surface(lambda U, W: c["fn"](U, W) * 1000.0, c["ulim"], c["vlim"], n=121)
    tri_n = np.cross(surf._B - surf._A, surf._C - surf._A)
    tri_n /= np.linalg.norm(tri_n, axis=1)[:, None]

    def project_m(Pm):
        T = surf.project_batch(Pm * 1000.0)
        _, t = surf._tree.query(T)
        return T * 1e-3, tri_n[t]

    dev_fn = lambda P: np.linalg.norm(surf.project_batch(P) - P, axis=1)
    pls = grid_polylines(ni, nj)
    E = iv.edges_of(F)
    spacing = float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))
    rng = np.random.default_rng(5)
    interior = np.array([i * nj + j for i in range(1, ni - 1) for j in range(1, nj - 1)])
    boundary = np.setdiff1d(np.arange(ni * nj), interior)
    Vs = V.copy()
    for amp in (0.0, 0.05, 0.15):           # same random draws, in the same order, as gate_h1
        Vs = V.copy()
        if amp:
            Vs[interior] += rng.normal(0, amp * spacing, (len(interior), 3))
            Vs[interior] = surf.project_batch(Vs[interior])
        if amp == case["params"]["amp"]:
            break
    cfg = HybridConfig(edge_min=0.3 * spacing * 1e-3, w_prox=1.0, w_fair=0.01)
    t0 = time.perf_counter()
    res = solve_hybrid(Vs * 1e-3, F, pls, project_m, cfg, fixed_ids=boundary)
    secs = time.perf_counter() - t0
    Vf = res.V * 1e3
    m, g = judge(Vf, F, V, pls, dev_fn, control_spacing_mm=spacing)
    _write_obj(out / "seed.obj", Vs, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", Vf, F, f"{case['id']} final (mm)")
    _write_obj(out / "region.obj", surf.V, surf.T, "C2 hyperboloid control surface (mm)")
    return dict(original=dict(measures=m, gates=g, passed=all(g.values())),
                solver=dict(stop=res.stop_reason, termination=res.termination, iterations=res.iterations,
                            seconds=round(secs, 2), winding_flipped=res.winding_flipped,
                            history=[h[:4] for h in res.history]),
                config=_cfg_dict(cfg), grid=[ni, nj], fixed_ids=boundary.tolist(), outline_ids=[],
                fairness_gate="3D turning (original H1 criterion)", spacing_mm=spacing,
                edge_min_mm=0.3 * spacing)


def run_i08(case, out):
    """Increment 08 repaired cell, through the original run_cell."""
    import increment08_boundary_2x2 as m8
    from increment07_tang_hybrid import roof_setup
    m8.OUT = out
    R, d, G, sub = roof_setup((10, 22), (0, 7))
    ni, nj = sub.shape
    seed = d.V[sub].reshape(-1, 3)
    cell = case["params"]["cell"]
    row = m8.run_cell(cell, m8.CELLS[cell], R, seed, ni, nj, "masked")
    shutil.copyfile(out / f"{row['tag']}_seed.obj", out / "seed.obj")
    shutil.copyfile(out / f"{row['tag']}_final.obj", out / "final.obj")
    Pr, Fr = _grid_region_from_seed(R, seed, ni, nj)
    _write_obj(out / "region.obj", Pr, Fr, "seed footprint on the reference surface (mm)")
    idx = np.arange(ni * nj).reshape(ni, nj)
    outline = idx[:, 0].tolist() if m8.CELLS[cell]["boundary"] == "outline" else []
    return dict(original=dict(measures=row["measures"], gates=row["gates"], passed=row["accepted"],
                              exported=row["exported"], coverage_legacy=row["coverage"]),
                solver=dict(stop=row["stop"], termination=row["termination"], iterations=row["iterations"],
                            seconds=row["seconds"], history=row["history"]),
                config=row["config"], grid=[ni, nj], fixed_ids=row["fixed_ids"], outline_ids=outline,
                fairness_gate="turning within the surface (Increment 08 experimental gate)")


def run_qr(case, out):
    """The recovered remesh probe, run unchanged on its recovered data."""
    from facade_copilot.explore.reference import NurbsReference
    tag = case["params"]["tag"]
    shutil.copyfile(EXPLORATORY / "quadremesh_recovered.json", out / "quadremesh_recovered.json")
    argv = sys.argv
    sys.argv = [str(ROOT / "scripts/exploratory/remesh_tang_probe.py"), str(out), tag]
    t0 = time.perf_counter()
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        sys.argv = argv
    secs = time.perf_counter() - t0
    summ = json.loads((out / f"{tag}_plainPQ_summary.json").read_text())
    shutil.copyfile(out / f"{tag}_plainPQ_seed.obj", out / "seed.obj")
    shutil.copyfile(out / f"{tag}_plainPQ_final.obj", out / "final.obj")
    R = NurbsReference.from_3dm(RHINO / "BaseSrf.3dm")
    Pr, Fr = _nurbs_region(R)
    _write_obj(out / "region.obj", Pr, Fr, "whole reference surface (mm)")
    return dict(original=dict(summary=summ, gates=summ["gates"], passed=summ["accepted"]),
                solver=dict(stop=summ["stop"], termination=summ["termination"], iterations=summ["iterations"],
                            seconds=round(secs, 2)),
                config=dict(w_fair=1.0, w_prox=1.0, circularity=False, note="as in remesh_tang_probe.py"),
                fixed_ids=None, outline_ids="all boundary vertices",
                fairness_gate="turning within the surface (probe's experimental gate)")


def _lifted_centre():
    V = np.array([[i, j, 0.0] for i in range(3) for j in range(3)])
    V[4] += [0.35, 0.3, 0.6]
    F = np.array([[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1] for i in range(2) for j in range(2)])
    return V, F


def _plane_projector():
    def proj(P):
        T = P.copy()
        T[:, 2] = 0.0
        return T, np.tile([0.0, 0.0, 1.0], (len(P), 1))
    return proj


def run_syn(case, out):
    V, F = _lifted_centre()
    if case["params"]["reverse"]:
        F = F[:, ::-1]
    cfg = HybridConfig(iters_main=20, iters_polish=40, circularity=False, edge_min=0.1, angle_min_deg=51.0,
                       w_prox=0.0, w_fair=0.0)
    fixed = [0, 1, 2, 3, 5, 6, 7, 8]
    t0 = time.perf_counter()
    res = solve_hybrid(V, F, grid_polylines(3, 3), _plane_projector(), cfg, fixed_ids=fixed)
    secs = time.perf_counter() - t0
    _write_obj(out / "seed.obj", V * 1e3, F, "synthetic seed (mm)")
    _write_obj(out / "final.obj", res.V * 1e3, F, "synthetic final (mm)")
    Vr = np.array([[i, j, 0.0] for i in range(3) for j in range(3)]) * 1e3
    _write_obj(out / "region.obj", Vr, F, "synthetic region (mm)")
    pl = planarity_residuals(res.V, F)["norm_max"]
    return dict(original=dict(measures=dict(planarity_norm_max=pl), gates=dict(planarity=pl <= 1e-10),
                              passed=bool(pl <= 1e-10)),
                solver=dict(stop=res.stop_reason, termination=res.termination, iterations=res.iterations,
                            seconds=round(secs, 3), winding_flipped=res.winding_flipped),
                config=_cfg_dict(cfg), grid=[3, 3], fixed_ids=fixed, outline_ids=[],
                fairness_gate="none (synthetic)", edge_min_mm=100.0)


def _cfg_dict(cfg):
    return {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in cfg.__dict__.items()}


RUNNERS = dict(H1=run_h1, I08=run_i08, QR=run_qr, SYN=run_syn)


def run_case_child(plan, case_id, case_dir):
    case = next(c for c in PLANS[plan] if c["id"] == case_id)
    out = Path(case_dir)
    rec = RUNNERS[case["family"]](case, out)
    rec.update(id=case_id, family=case["family"], status="completed")
    jdump(out / "case.json", rec)


# --- historical comparison -------------------------------------------------------------------

def _close(a, b, rel=1e-6, abs_=1e-9):
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str):
        return a == b
    try:
        return abs(float(a) - float(b)) <= max(abs_, rel * max(abs(float(a)), abs(float(b))))
    except (TypeError, ValueError):
        return a == b


def compare_history(case, rec, inputs):
    fam = case["family"]
    rows = []

    def add(key, recorded, replay, rel=1e-6, abs_=1e-9, note=""):
        rows.append(dict(key=key, recorded=recorded, replay=replay, match=_close(recorded, replay, rel, abs_),
                         note=note))

    if fam == "H1":
        h = json.loads((inputs / "results_H1.json").read_text())
        row = next(r for r in h["rows"] if r["perturbation"] == case["params"]["amp"])
        add("stop", row["stop"], rec["solver"]["stop"])
        add("iterations", row["iterations"], rec["solver"]["iterations"])
        add("passed", row["passed"], rec["original"]["passed"])
        for k in ("planarity_norm_max", "circularity_norm_max", "invalid", "turn_deg_max", "length_ratio_max",
                  "dev_mm_max"):
            # residuals near 1e-15 are rounding noise: compare at an absolute 1e-12
            add(k, row["measures"][k], rec["original"]["measures"][k], abs_=1e-12 if "norm" in k else 1e-6)
    elif fam == "I08":
        h = json.loads((inputs / "results_2x2.json").read_text())
        row = next(r for r in h["rows"] if r["cell"] == case["params"]["cell"])
        add("stop", row["stop"], rec["solver"]["stop"])
        add("termination", row["termination"], rec["solver"]["termination"])
        add("iterations", row["iterations"], rec["solver"]["iterations"])
        add("accepted", row["accepted"], rec["original"]["passed"])
        for k, v in row["gates"].items():
            add(f"gate:{k}", v, rec["original"]["gates"].get(k))
        for k in ("planarity_norm_max", "circularity_norm_max"):
            add(f"exported:{k}", row["exported"][k], rec["original"]["exported"][k])
        for k in ("invalid", "edge_min_mm", "edge_max_mm", "aspect_max", "dev_mm_max", "geodesic_turn_deg_max"):
            add(k, row["measures"][k], rec["original"]["measures"][k])
    elif fam == "QR":
        s = json.loads((inputs / "session_results.json").read_text())["remesh_plus_tang"].get(case["params"]["tag"])
        summ = rec["original"]["summary"]
        note = "session values were transcribed rounded to about 3 figures"
        if s is None:
            add("recorded", None, None, note="no recorded session values for this tag")
        else:
            add("iterations", s["iterations"], summ["iterations"])
            add("termination", s["termination"].split(" (")[0], summ["termination"])
            add("planarity_seed", s["planarity"][0], summ["planarity_seed"], rel=0.02, note=note)
            add("planarity_final_export", s["planarity"][1], summ["planarity_final_export"], rel=0.02, note=note)
            add("edge_min_mm", s["edges_mm"][0], summ["edge_mm"][0], rel=0.01, abs_=1.0, note=note)
            add("edge_max_mm", s["edges_mm"][1], summ["edge_mm"][1], rel=0.01, abs_=1.0, note=note)
            add("aspect_max", s["aspect_max"], summ["aspect_max"], rel=0.01, note=note)
            add("dev_mm_p95", s["dev_mm_p95_max"][0], summ["dev_mm_p95_max"][0], rel=0.01, abs_=1.0, note=note)
            add("dev_mm_max", s["dev_mm_p95_max"][1], summ["dev_mm_p95_max"][1], rel=0.01, abs_=1.0, note=note)
            add("area_kept", s["area_kept"], summ["area_kept_vs_roof"], rel=0.002, note=note)
            if "invalid_final" in s:
                add("invalid_final", s["invalid_final"], summ["invalid"])
    elif fam == "SYN":
        add("termination", "blocked by validity", rec["solver"]["termination"], note="known from test_tang_hybrid")
    return dict(rows=rows, reproduced=all(r["match"] for r in rows) if rows else None)


# --- measurements under the proposed rules ---------------------------------------------------

def _region_normals(Vr, Fr):
    from facade_copilot.coverage import triangulate
    T = triangulate(np.array(Fr, np.intp))
    n = np.cross(Vr[T[:, 1]] - Vr[T[:, 0]], Vr[T[:, 2]] - Vr[T[:, 0]])
    n /= np.linalg.norm(n, axis=1)[:, None]
    from scipy.spatial import cKDTree
    tree = cKDTree(Vr[T].mean(axis=1))
    return lambda P: n[tree.query(P)[1]]


def measure_case(case_dir, rec):
    """Geometry-only measurements under CONTRACT, from the saved files."""
    d = Path(case_dir)
    V, Fl = read_obj(d / "final.obj")
    Vs, _ = read_obj(d / "seed.obj")
    Vr, Frl = read_obj(d / "region.obj")
    F = quads(Fl)
    out = dict(geometry_files=["seed.obj", "final.obj", "region.obj"])
    if F is None:
        out["note"] = "non-quad faces: quad measurements skipped"
        return out
    pr = planarity_residuals(V, F)
    out["flat_panel"] = dict(norm_max_after_reload=pr["norm_max"], abs_max_mm=pr["abs_max"],
                             passes_flat_gate=bool(pr["norm_max"] <= CONTRACT["flat_panel_gate"]["value"]))
    out["circularity_norm_max"] = circularity_residuals(V, F)["norm_max"]
    diag = np.maximum(np.linalg.norm(V[F][:, 2] - V[F][:, 0], axis=1), np.linalg.norm(V[F][:, 3] - V[F][:, 1], axis=1))
    floor = 2.2e-16 * float(np.abs(V).max()) / float(diag.min())
    out["conditioning"] = dict(coord_max_mm=float(np.abs(V).max()), panel_diagonal_min_mm=float(diag.min()),
                               residual_floor=floor, ok=bool(floor <= 1e-12))
    oid = rec.get("outline_ids")
    if rec["family"] == "I08" and isinstance(oid, list) and oid:
        from facade_copilot.explore.reference import NurbsReference
        from increment07_tang_hybrid import roof_projectors
        inputs = d.parent.parent / "inputs"
        R = NurbsReference.from_3dm(inputs / "BaseSrf.3dm")
        Po, _ = roof_projectors(R)[1](V[oid] * 1e-3)
        dist = np.linalg.norm(Po * 1e3 - V[oid], axis=1)
        out["outline_on_curve_mm"] = dict(max=float(dist.max()), study_limit=1.0, within=bool(dist.max() <= 1.0),
                                          note="nearest point on the roof's v = 0 edge curve")
    lim = CONTRACT["shape_limits"]
    q0 = Vs[F]
    nref = sum(np.cross(q0[:, k], q0[:, (k + 1) % 4]) for k in range(4))
    nref /= np.linalg.norm(nref, axis=1)[:, None]
    emin = rec.get("edge_min_mm", lim["edge_min_mm"])
    ok, why = shape_state(V, F, nref, emin, lim["corner_deg_min"])
    out["valid"] = dict(n_invalid=int((~ok).sum()), why=why, edge_min_mm_used=emin)
    E = np.unique(np.sort(np.stack([F, np.roll(F, -1, axis=1)], 2).reshape(-1, 2), axis=1), axis=0)
    seed_edge = float(np.median(np.linalg.norm(Vs[E[:, 1]] - Vs[E[:, 0]], axis=1)))
    h0 = seed_edge / 2
    Fr = np.array(Frl, np.intp)
    out["coverage"] = dict(final=coverage_refinement(V, F, Vr, Fr, h0, COVER_LEVELS),
                           seed=coverage(Vs, F, Vr, Fr, h0 / 2 ** (COVER_LEVELS - 1)))
    out["self_intersecting_face_pairs"] = int(len(self_intersections(V, F)))
    normals = _region_normals(Vr, Fr)
    out["winding"] = winding_report(V, F, normals(V[F].mean(axis=1)))
    fx = rec.get("fixed_ids")
    out["fixed_corner_conflicts"] = fixed_corner_conflicts(V, F, fx) if fx else []
    if rec.get("grid"):
        pls = grid_polylines(*rec["grid"])
        fm = fairness_measures(V, pls, normals=normals(V))
        out["turning"] = dict(turn_3d_deg_max=fm["turn_deg_max"],
                              turn_within_surface_deg_max=fm.get("geodesic_turn_deg_max"),
                              source="grid polylines; surface normal = nearest region triangle")
    elif rec["family"] == "QR":
        s = rec["original"]["summary"]
        log = (d / "log.txt").read_text() if (d / "log.txt").exists() else ""
        line = lambda key: next((l.strip() for l in log.splitlines() if l.strip().startswith(key)), None)
        from facade_copilot.coverage import boundary_edges
        out["frozen_remesh"] = dict(
            boundary_vertex_ids=sorted(int(i) for i in np.unique(boundary_edges(F))),
            fixed_corners_line=line("corner vertices"), winding_line=line("winding:"),
            topology_line=line(f"{len(Vs)} vertices"),
            note="seed.obj is the remesh after the probe's own reorientation (all faces turned to agree "
                 "with the reference normal); boundary ids follow from its connectivity")
        out["turning"] = dict(turn_3d_deg_max=s["kink_3d_deg_max"], turn_within_surface_deg_max=s["geodesic_turn_deg_max"],
                              source="remesh probe's own polylines and measure()")
    out["cold_bent_screen"] = cold_bend_screen(V * 1e-3, F)
    _, tw = beam_twist_deg(V, F)
    out["beam_twist_deg"] = dict(max=float(tw.max()), p95=float(np.percentile(tw, 95)))
    out["fairness_gate_declared"] = rec.get("fairness_gate")
    return out


# --- known-answer checks ---------------------------------------------------------------------

def _flat_grid(n, L=10.0):
    x = np.linspace(0, L, n + 1)
    X, Y = np.meshgrid(x, x, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)]
    idx = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    return V, F


@functools.lru_cache(maxsize=1)
def diagnostics():
    """Fixtures with known outcomes for every measurement (spec §B).
    Deterministic, so computed once per process."""
    V, F = _flat_grid(10)
    h = 0.25
    up = np.tile([0.0, 0.0, 1.0], (len(F), 1))
    rows = []

    def row(name, expected, measured, ok):
        rows.append(dict(name=name, expected=expected, measured=measured, ok=bool(ok)))

    c = coverage(V, F, V, F, h)
    row("unchanged geometry", "both distances 0 (to rounding, 1e-12), covered 1",
        [c["candidate_to_region_max"], c["region_to_candidate_max"], c["covered_fraction"]],
        c["candidate_to_region_max"] < 1e-12 and c["region_to_candidate_max"] < 1e-12 and c["covered_fraction"] == 1)
    c = coverage(V + [0, 0, 0.3], F, V, F, h)
    row("rigid displacement, normal 0.3", "panels still over every point (covered 1, gap 0) but 0.3 off "
        "the surface (departure 0.3)", [c["departure_max"], c["gap_max"], c["covered_fraction"]],
        abs(c["departure_max"] - 0.3) < 1e-12 and c["gap_max"] < 1e-12 and c["covered_fraction"] == 1)
    c = coverage(V + [0.3, 0, 0], F, V, F, h)
    row("rigid displacement, tangential 0.3", "overhang 0.3 on one side, gap 0.3 on the other, no departure, "
        "covered 0.97", [c["overhang_max"], c["gap_max"], c["departure_max"], c["covered_fraction"]],
        abs(c["overhang_max"] - 0.3) < 1e-9 and abs(c["gap_max"] - 0.3) < 1e-9 and c["departure_max"] < 1e-12
        and abs(c["covered_fraction"] - 0.97) < 0.01)
    shrink = lambda s: np.c_[5 + s * (V[:, :2] - 5), V[:, 2:]]
    c = coverage(shrink(0.8), F, V, F, h)
    row("tangential shrinkage to 0.8", "panels inside the region (no overhang or departure), gap at the "
        "corners sqrt(2), covered 0.64", [c["candidate_to_region_max"], c["gap_max"], c["covered_fraction"]],
        c["candidate_to_region_max"] < 1e-12 and abs(c["gap_max"] - np.sqrt(2)) < 1e-9
        and abs(c["covered_fraction"] - 0.64) < 1e-9)
    keep = np.ones(len(F), bool)
    keep[[44, 45, 54, 55]] = False
    c_hole = coverage(V, F[keep], V, F, h)
    c_shr = coverage(shrink(np.sqrt(0.96)), F, V, F, h)
    row("omitted interior region (2 x 2 of 10 x 10)", "covered 0.96, farthest region point 1.0 (hole centre); "
        "a shrunken mesh of the same area is told apart by its gap pattern",
        dict(hole=[c_hole["gap_max"], c_hole["covered_fraction"], c_hole["candidate_area"]],
             same_area_shrink=[c_shr["gap_max"], c_shr["covered_fraction"], c_shr["candidate_area"]]),
        abs(c_hole["covered_fraction"] - 0.96) < 1e-9 and abs(c_hole["gap_max"] - 1.0) < 1e-9
        and abs(c_hole["candidate_area"] - c_shr["candidate_area"]) < 1e-9
        and abs(c_hole["gap_max"] - c_shr["gap_max"]) > 0.1)
    Vc = V.copy()
    Vc[F[0, 2]] = Vc[F[0, 1]]                              # collapse one quad's edge to a point
    ok, why = shape_state(Vc, F, up, 0.1, 30.0)
    row("collapsed quad", "that panel invalid (short edge)", dict(n_invalid=int((~ok).sum()), why=why),
        not ok[0] and why["short_edge"] >= 1)
    w_all = winding_report(V, F[:, ::-1], up)
    Fm = F.copy()
    Fm[0] = Fm[0, ::-1]
    w_one = winding_report(V, Fm, up)
    c = coverage(V, F[:, ::-1], V, F, h)
    row("reversed winding", "uniform reversal: a convention (0 disagreeing), coverage unchanged; "
        "one reversed face: 1 fold", dict(all=w_all, one=w_one, covered=c["covered_fraction"]),
        w_all["majority_reversed"] and w_all["disagreeing_with_majority"] == 0
        and w_one["disagreeing_with_majority"] == 1 and c["covered_fraction"] == 1)
    Vq = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0.2], [0, 1, 0.0]])
    Fq = np.array([[0, 1, 2, 3]])
    conf = fixed_corner_conflicts(Vq, Fq, [0, 1, 2, 3])
    res = solve_hybrid(Vq, Fq, [], lambda P: (P, np.tile([0.0, 0, 1], (len(P), 1))),
                       HybridConfig(iters_main=5, iters_polish=10, circularity=False, edge_min=0.1, w_prox=0.0,
                                    w_fair=0.0), fixed_ids=[0, 1, 2, 3])
    pl = planarity_residuals(res.V, Fq)["norm_max"]
    row("fixed noncoplanar corners", "flagged as a contradiction before solving; the solve cannot reach "
        "planarity, so the flat-panel gate rejects it", dict(conflicts=conf, solve_planarity=pl,
                                                             solve_stop=res.stop_reason),
        conf == [0] and pl > 1e-10)
    # sampling against a known continuous answer: a 12-facet cylinder against the cylinder itself.
    # Region-to-candidate maximum = sagitta r (1 - cos(pi/12)), reached mid-facet.
    r, nseg, H = 2.0, 12, 3.0
    th = np.linspace(0, 2 * np.pi, nseg + 1)[:-1]
    Vcyl = np.r_[np.c_[r * np.cos(th), r * np.sin(th), np.zeros(nseg)], np.c_[r * np.cos(th), r * np.sin(th), np.full(nseg, H)]]
    Fcyl = np.array([[k, (k + 1) % nseg, nseg + (k + 1) % nseg, nseg + k] for k in range(nseg)])
    m, nz = 180, 120                                       # near-square cells: no long slivers
    tf = np.linspace(0, 2 * np.pi, m + 1)[:-1]
    zs = np.linspace(0, H, nz + 1)
    Vf = np.vstack([np.c_[r * np.cos(tf), r * np.sin(tf), np.full(m, z)] for z in zs])
    Ff = np.array([[k * m + j, k * m + (j + 1) % m, (k + 1) * m + (j + 1) % m, (k + 1) * m + j]
                   for k in range(nz) for j in range(m)])
    ref = c_true = r * (1 - np.cos(np.pi / nseg))
    rf = coverage_refinement(Vcyl, Fcyl, Vf, Ff, 0.4, levels=3)
    vals = [lv["region_to_candidate_max"] for lv in rf["levels"]]
    covered = rf["final"]["covered_fraction"]
    fine_sag = r * (1 - np.cos(np.pi / m))                 # the fine region itself is faceted
    row("sampling vs a known answer (faceted cylinder)", f"region-to-candidate max -> sagitta {c_true:.6f} "
        f"(within the fine mesh's own sagitta {fine_sag:.1e}) as h shrinks; the sag is departure, so the "
        f"facets still cover the whole cylinder",
        dict(h=[lv["h"] for lv in rf["levels"]], values=vals, covered=covered,
             change_last=rf["change_last_refinement"]),
        abs(vals[-1] - ref) <= fine_sag + 1e-9 and abs(vals[-1] - ref) <= abs(vals[0] - ref) + 1e-12
        and covered > 0.999)
    # what coarse sampling misses: one missing 1 x 1 panel. Every region vertex still touches a panel,
    # so a sample of vertices alone sees no gap; the true farthest point is the hole centre, 0.5 away.
    keep = np.ones(len(F), bool)
    keep[44] = False
    rf = coverage_refinement(V, F[keep], V, F, 2.0, levels=4)
    vals = [lv["gap_max"] for lv in rf["levels"]]
    row("sampling refinement: one missing panel", "farthest gap grows towards 0.5 as h shrinks and reaches it "
        "once samples land on the hole centre; coarse values are lower bounds",
        dict(h=[lv["h"] for lv in rf["levels"]], values=vals),
        vals[0] < 0.5 - 1e-3 and all(b >= a - 1e-12 for a, b in zip(vals, vals[1:])) and abs(vals[-1] - 0.5) < 1e-9)
    return rows


def _minimum_change_flatten(V, F, free, iters=50):
    """Flatten the panels by moving only vertex `free` (and the face normals),
    taking at each step the smallest change that satisfies the linearised
    flatness rows -- no shape limits. Finite-difference Jacobian; tiny cases only."""
    nF = len(F)

    def res(x):
        W = V.copy()
        W[free] = x[:3]
        N = x[3:].reshape(nF, 3)
        r = [N[f] @ N[f] - 1 for f in range(nF)]
        r += [N[f] @ (W[F[f, k]] - W[F[f, (k + 1) % 4]]) for f in range(nF) for k in range(4)]
        return np.array(r)

    x = np.r_[V[free], np.tile([0.0, 0.0, 1.0], nF)]
    for _ in range(iters):
        r = res(x)
        if np.abs(r).max() < 1e-14:
            break
        J = np.stack([(res(x + e) - res(x - e)) / 2e-7 for e in np.eye(len(x)) * 1e-7], axis=1)
        x = x + np.linalg.lstsq(J, -r, rcond=None)[0]
    W = V.copy()
    W[free] = x[:3]
    return W


def feasible_bound_fixture():
    """The first P1 fixture: a case known to be feasible where a shape bound
    blocks the legacy step direction. Only the centre vertex is free; all four
    quads need it at z = 0, and the point (1, 1, 0) meets every rule with 90
    degree corners. The legacy solver heads straight down, keeps the sideways
    offset, crosses the 51 degree corner limit and stops. Even the smallest
    change that makes the panels flat (ignoring limits) breaks that limit, so
    the step itself must take the limits into account."""
    V, F = _lifted_centre()
    fixed = [0, 1, 2, 3, 5, 6, 7, 8]
    Vstar = V.copy()
    Vstar[4] = [1.0, 1.0, 0.0]
    nref = np.tile([0.0, 0, 1], (4, 1))
    ok_star, _ = shape_state(Vstar, F, nref, 0.1, 51.0)
    cfg = HybridConfig(iters_main=20, iters_polish=40, circularity=False, edge_min=0.1, angle_min_deg=51.0,
                       w_prox=0.0, w_fair=0.0)
    res = solve_hybrid(V, F, grid_polylines(3, 3), _plane_projector(), cfg, fixed_ids=fixed)
    ok_leg, why = shape_state(res.V, F, nref, 0.1, 51.0)
    Vline = _minimum_change_flatten(V, F, 4)              # flatness alone, smallest change, no limits
    ok_line, why_line = shape_state(Vline, F, nref, 0.1, 51.0)
    return dict(
        description=feasible_bound_fixture.__doc__.strip(),
        seed=V.tolist(), faces=F.tolist(), fixed_ids=fixed, angle_min_deg=51.0, edge_min=0.1,
        known_solution=dict(centre=[1.0, 1.0, 0.0], planarity=planarity_residuals(Vstar, F)["norm_max"],
                            all_valid=bool(ok_star.all())),
        minimum_change_endpoint=dict(
            centre=Vline[4].tolist(), all_valid=bool(ok_line.all()), why=why_line,
            meaning="Gauss-Newton with the smallest step that satisfies flatness, ignoring limits: it ends "
                    "with a corner below 51 degrees, so a solver must take the limits into the step"),
        legacy=dict(termination=res.termination, stop=res.stop_reason, iterations=res.iterations,
                    planarity=planarity_residuals(res.V, F)["norm_max"], all_valid=bool(ok_leg.all()),
                    centre=res.V[4].tolist()),
        p1_requirement="reach planarity <= 1e-10 with every panel valid, i.e. move the centre sideways "
                       "as well as down; the legacy solver may not")


# --- contact sheet ---------------------------------------------------------------------------

def contact_sheet(bundle, results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    cases = [r for r in results if (bundle / "cases" / r["id"] / "final.obj").exists()]
    n = max(1, len(cases))
    cols = 4
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 3.6 * rows), squeeze=False)
    for ax in axes.ravel():
        ax.axis("off")
    for ax, r in zip(axes.ravel(), cases):
        d = bundle / "cases" / r["id"]
        Vs, Fs = read_obj(d / "seed.obj")
        V, F = read_obj(d / "final.obj")
        c = Vs.mean(axis=0)
        _, _, vt = np.linalg.svd(Vs - c, full_matrices=False)    # view along the seed's thinnest direction
        P2 = lambda X: (X - c) @ vt[:2].T
        bad = np.zeros(len(F), bool)
        m = r.get("measured", {})
        Fq = quads(F)
        if Fq is not None and "valid" in m:
            q0 = Vs[Fq]
            nref = sum(np.cross(q0[:, k], q0[:, (k + 1) % 4]) for k in range(4))
            nref /= np.linalg.norm(nref, axis=1)[:, None]
            ok, _ = shape_state(V, Fq, nref, m["valid"]["edge_min_mm_used"], CONTRACT["shape_limits"]["corner_deg_min"])
            bad = ~ok
        ax.add_collection(PolyCollection([P2(Vs[f]) for f in F], facecolors="none", edgecolors="0.75", linewidths=0.5))
        ax.add_collection(PolyCollection([P2(V[f]) for f in F], facecolors=["#d9534f" if b else "#5cb85c" for b in bad], edgecolors="k", linewidths=0.3, alpha=0.6))
        ax.autoscale()
        ax.set_aspect("equal")
        orig = r.get("original_passed")
        ax.set_title(f"{r['id']}\n{r.get('termination', r['status'])}; original verdict "
                     f"{'PASS' if orig else 'FAIL' if orig is not None else '-'}; invalid {int(bad.sum())}",
                     fontsize=8)
    fig.suptitle("Increment 09 baseline replays: grey = seed, green/red = final panel valid/invalid (plan view "
                 "along the seed's thinnest direction)", fontsize=10)
    fig.tight_layout()
    fig.savefig(bundle / "contact_sheet.png", dpi=110)
    plt.close(fig)


# --- the optimizer probe (no solve) ----------------------------------------------------------

def rescore_optimizer_probe(inputs):
    r = json.loads((inputs / "results2.json").read_text())
    s = json.loads((inputs / "session_results.json").read_text())["optimizer_probe"]
    V0, V, F = np.array(r["seed_V"]), np.array(r["free_V"]), np.array(r["F"])
    q, q0 = V[F], V0[F]

    def ang(p):
        a = np.roll(p, 1, 1) - p
        b = np.roll(p, -1, 1) - p
        return np.degrees(np.arccos(np.clip((a * b).sum(2) / np.linalg.norm(a, axis=2) / np.linalg.norm(b, axis=2), -1, 1)))

    area = lambda p: 0.5 * np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1).sum()
    e = np.linalg.norm(np.roll(q, -1, axis=1) - q, axis=2)
    out = dict(
        geometry="results2.json free_V: 'outline free, stay on the surface' LM run, metres",
        planarity_norm_max=planarity_residuals(V, F)["norm_max"],
        corner_deg=[float(ang(q).min()), float(ang(q).max())],
        seed_corner_deg=[float(ang(q0).min()), float(ang(q0).max())],
        edge_min_m=float(e.min()), panels_with_edge_below_0p75m=int((e.min(axis=1) < 0.75).sum()), n_panels=len(F),
        area_ratio=float(area(q) / area(q0)),
        recorded_free=r["free"],
        session_collapse_claim=s["collapse"])
    out["matches_recorded_free"] = bool(
        _close(out["area_ratio"], r["free"]["area_ratio"]) and _close(out["corner_deg"][0], r["free"]["corner_angles_final"][0]))
    out["note"] = ("The session's '62/88 panels with an edge < 0.75 m' refers to the planarity-only runs, whose "
                   "geometry was not saved; it cannot be rechecked from saved data. The saved free-outline run "
                   "is rescored here instead. This is a rescoring, not a new optimizer benchmark.")
    return out


# --- building the folder ---------------------------------------------------------------------

SOURCE_GLOBS = ["src/facade_copilot/**/*.py", "scripts/increment05_validation.py", "scripts/increment07_tang_hybrid.py",
                "scripts/increment07_rescore.py", "scripts/increment08_boundary_2x2.py",
                "scripts/exploratory/remesh_tang_probe.py", "scripts/exploratory/optim_compare.py",
                "scripts/exploratory/optim_compare2.py", "scripts/increment09_preflight.py"]
INPUTS = {"baseline": [RHINO / "BaseSrf.3dm", EOC, EXPLORATORY / "quadremesh_recovered.json",
                       EXPLORATORY / "results2.json", EXPLORATORY / "session_results.json",
                       ROOT / "runs/increment07/results_H1.json", ROOT / "runs/increment08_repair1/results_2x2.json"],
          "synthetic": []}


def source_files():
    files = []
    for g in SOURCE_GLOBS:
        files += [p for p in sorted(ROOT.glob(g)) if "__pycache__" not in p.parts]
    return files


def environment():
    import importlib
    versions = {}
    for mod in ("numpy", "scipy", "rhino3dm", "matplotlib", "pytest"):
        try:
            versions[mod] = importlib.import_module(mod).__version__
        except Exception:                      # absent optional package: record that, do not fail
            versions[mod] = None
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(python=sys.version, platform=platform.platform(), interpreter=sys.executable, versions=versions,
                git_head=git("rev-parse", "HEAD"), git_status=git("status", "--porcelain", "--", "."))


def _solve(case, cdir, plan, cap):
    """Run one case in its own process with a wall cap; returns its status fields."""
    t0 = time.perf_counter()
    cmd = [sys.executable, str(Path(__file__).resolve()), "--run-case", case["id"], "--plan", plan,
           "--case-dir", str(cdir)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=cap)
        wall = time.perf_counter() - t0
        (cdir / "log.txt").write_text(p.stdout + ("\n--- stderr ---\n" + p.stderr if p.stderr else ""))
        if p.returncode != 0 or not (cdir / "case.json").exists():
            return dict(status="error", wall_s=round(wall, 2), stderr_tail=p.stderr[-2000:])
        return dict(status="completed", wall_s=round(wall, 2))
    except subprocess.TimeoutExpired as exc:
        wall = time.perf_counter() - t0
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        (cdir / "log.txt").write_text(out)
        return dict(status="timeout", wall_s=round(wall, 2), cap_s=cap)


def create(bundle: Path, plan: str, reuse: Path = None):
    """Build an evidence folder. With `reuse`, the solve outputs of an earlier
    folder are copied unchanged (no new solves) and only the measurements,
    known-answer checks and pictures are redone with the current code."""
    if bundle.exists():
        raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
    prior = None
    if reuse is not None:
        prior = json.loads((reuse / "results.json").read_text())
        if prior["plan"] != plan:
            raise SystemExit(f"{reuse} was made with plan {prior['plan']!r}, not {plan!r}")
    t_start = time.perf_counter()
    bundle.mkdir(parents=True)
    (bundle / "cases").mkdir()
    jdump(bundle / "environment.json", environment())
    jdump(bundle / "contract.json", CONTRACT)
    src_hash = {}
    for p in source_files():
        rel = p.relative_to(ROOT)
        dst = bundle / "source" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
        src_hash[str(rel)] = sha256(p)
    jdump(bundle / "source_sha256.json", src_hash)
    inputs = bundle / "inputs"
    inputs.mkdir()
    for p in INPUTS[plan]:
        shutil.copyfile(p, inputs / p.name)
    declared = dict(plan=plan, solve_cap_s=SOLVE_CAP_S, total_cap_s=TOTAL_CAP_S, max_solves=MAX_SOLVES,
                    cases=PLANS[plan])
    jdump(bundle / "plan.json", declared)
    assert sum(c["solves"] for c in PLANS[plan]) <= MAX_SOLVES
    reused = None
    if reuse is not None:
        old_src = json.loads((reuse / "source_sha256.json").read_text())
        reused = dict(folder=str(reuse), manifest_sha256=sha256(reuse / "manifest.json"),
                      source_changed_since=[k for k in sorted(set(old_src) | set(src_hash))
                                            if old_src.get(k) != src_hash.get(k)])
    results, used = [], 0.0
    for case in PLANS[plan]:
        cdir = bundle / "cases" / case["id"]
        entry = dict(id=case["id"], family=case["family"], planned_solves=case["solves"], note=case.get("note"))
        if case["family"] == "OPT":
            cdir.mkdir()
            entry.update(status="rescored", rescore=rescore_optimizer_probe(inputs))
            results.append(entry)
            continue
        if case["solves"] == 0:
            cdir.mkdir()
            entry.update(status="not solvable", reason=case.get("note"))
            results.append(entry)
            continue
        if prior is not None:
            shutil.copytree(reuse / "cases" / case["id"], cdir)
            old = next(c for c in prior["cases"] if c["id"] == case["id"])
            entry.update({k: old[k] for k in ("status", "wall_s", "cap_s", "stderr_tail") if k in old})
            entry["solve_reused"] = True
        else:
            cdir.mkdir()
            cap = min(SOLVE_CAP_S, TOTAL_CAP_S - used)
            if cap <= 0:
                entry.update(status="not run: total solve budget used up")
                results.append(entry)
                continue
            entry.update(_solve(case, cdir, plan, cap))
        used += entry.get("wall_s", 0.0)
        if entry["status"] == "completed":
            rec = json.loads((cdir / "case.json").read_text())
            entry.update(stop=rec["solver"]["stop"], termination=rec["solver"]["termination"],
                         iterations=rec["solver"]["iterations"], original_passed=rec["original"]["passed"],
                         history=compare_history(case, rec, inputs))
            entry["measured"] = measure_case(cdir, rec)
        results.append(entry)
    diag = diagnostics()
    fixture = feasible_bound_fixture()
    solved = sum(1 for r in results if r["status"] in ("completed", "timeout", "error"))
    summary = dict(plan=plan, solves_run=solved, solves_run_here=0 if prior is not None else solved,
                   solves_reused_from=reused, solve_wall_s=round(used, 1),
                   total_wall_s=round(time.perf_counter() - t_start, 1),
                   cases=results, diagnostics=diag, diagnostics_all_ok=all(d["ok"] for d in diag),
                   feasible_bound_fixture=fixture)
    jdump(bundle / "results.json", summary)
    try:
        contact_sheet(bundle, results)
    except Exception as exc:                  # a picture is evidence, not a gate: record why it is missing
        (bundle / "contact_sheet_error.txt").write_text(repr(exc))
    manifest = {str(p.relative_to(bundle)): sha256(p) for p in sorted(bundle.rglob("*")) if p.is_file()}
    jdump(bundle / "manifest.json", dict(files=manifest, created_by="scripts/increment09_preflight.py "
                                         + ("--remeasure" if prior is not None else "--out")))
    return summary


# --- checking a folder -----------------------------------------------------------------------

def recheck_case(case_dir, measured):
    """The geometry-only numbers --verify recomputes from the saved files:
    flatness after reload, invalid panels, self-intersections, and coverage
    at the recorded final sampling step (not every refinement level)."""
    d = Path(case_dir)
    V, Fl = read_obj(d / "final.obj")
    Vs, _ = read_obj(d / "seed.obj")
    Vr, Frl = read_obj(d / "region.obj")
    F = quads(Fl)
    if F is None:
        return {}
    q0 = Vs[F]
    nref = sum(np.cross(q0[:, k], q0[:, (k + 1) % 4]) for k in range(4))
    nref /= np.linalg.norm(nref, axis=1)[:, None]
    ok, _ = shape_state(V, F, nref, measured["valid"]["edge_min_mm_used"], CONTRACT["shape_limits"]["corner_deg_min"])
    fin = measured["coverage"]["final"]["final"]
    cov = coverage(V, F, Vr, np.array(Frl, np.intp), fin["h"], fin["reach"])
    return dict(flat_panel=dict(norm_max_after_reload=planarity_residuals(V, F)["norm_max"]),
                valid=dict(n_invalid=int((~ok).sum())), coverage=dict(final=dict(final=cov)),
                self_intersecting_face_pairs=int(len(self_intersections(V, F))))


SOLVED = ("completed", "timeout", "error")
FLAT_GATES = ("planarity", "planarity_after_export")


def _probe_call(path):
    """Keyword arguments of the probe's HybridConfig(...) call, from its source."""
    import ast
    if not path.exists():
        return None
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "HybridConfig":
            return {kw.arg: (kw.value.id if isinstance(kw.value, ast.Name) else ast.literal_eval(kw.value))
                    for kw in node.keywords}
    return None


def _snapshot_defaults(path):
    """HybridConfig field defaults as written in a saved copy of the solver."""
    import dataclasses
    import importlib.util
    name = "_snapshot_tang_hybrid"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod                              # dataclasses look the module up while loading
    keep = sys.dont_write_bytecode
    sys.dont_write_bytecode = True                       # never add a __pycache__ to an evidence folder
    try:
        spec.loader.exec_module(mod)
        return {f.name: f.default for f in dataclasses.fields(mod.HybridConfig)}
    finally:
        sys.dont_write_bytecode = keep
        del sys.modules[name]


def _check_settings(case, rec, bundle):
    """Recorded effective settings against the plan's frozen expectations."""
    exp = case.get("expect") or {}
    bad = []
    cfg = rec.get("config") or {}
    if case["family"] == "QR":
        passed = exp["passed"]
        rec_cfg = {k: v for k, v in cfg.items() if k != "note"}
        if rec_cfg != passed:
            bad.append(f"recorded settings {rec_cfg} differ from the plan {passed}")
        probe = _probe_call(bundle / "source/scripts/exploratory/remesh_tang_probe.py")
        if probe is None:
            bad.append("the probe source in this folder has no HybridConfig(...) call")
        elif {k: (False if v == "CIRC" else v) for k, v in probe.items()} != passed:
            bad.append(f"the probe source passes {probe}, not the planned {passed} (CIRC is False: not circular)")
        if rec["original"]["summary"]["tag"].endswith("_circular"):
            bad.append("the run was circular; the plan is plain flat panels")
        defaults = _snapshot_defaults(bundle / "source/src/facade_copilot/planarize/tang_hybrid.py")
        diff = {k: (defaults.get(k), v) for k, v in exp["defaults"].items() if defaults.get(k) != v}
        if diff:
            bad.append(f"solver defaults in this folder's source differ from the plan: {diff}")
    else:
        for k, v in exp.items():
            if k == "edge_min" and v == "0.3 x spacing":
                v = 0.3 * rec.get("spacing_mm", float("nan")) * 1e-3
            if k not in cfg:
                bad.append(f"setting {k} not recorded")
            elif not _close(cfg[k], v, rel=1e-12, abs_=0.0):
                bad.append(f"setting {k} = {cfg[k]!r}, plan says {v!r}")
    budget = exp.get("iters_main", 60) + exp.get("iters_polish", 140)
    it = rec["solver"]["iterations"]
    if not (isinstance(it, int) and 1 <= it <= budget):
        bad.append(f"iterations {it} outside the planned budget 1..{budget}")
    hist = rec["solver"].get("history")
    if hist is not None and len(hist) not in (it - 1, it):
        bad.append(f"history has {len(hist)} entries for {it} iterations")
    return bad


def _same(a, b, rel=1e-9):
    """Recursive equality of recorded and recomputed JSON-like values."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k], rel) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y, rel) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return _close(a, b, rel=rel, abs_=1e-15)
    return a == b


def verify(bundle: Path) -> dict:
    """Re-check an evidence folder without solving. Errors make it fail;
    flags list unresolved or not-reproduced results (scientific data, kept
    visible); warnings list stale sources and late additions."""
    errors, warnings, flags = [], [], []
    mf = bundle / "manifest.json"
    if not mf.exists():
        return dict(ok=False, errors=["manifest.json missing"], warnings=[], flags=[])
    files = json.loads(mf.read_text())["files"]
    for rel, h in files.items():
        p = bundle / rel
        if not p.exists():
            errors.append(f"missing file: {rel}")
        elif sha256(p) != h:
            errors.append(f"changed since the run (overwritten evidence): {rel}")
    present = {str(p.relative_to(bundle)) for p in bundle.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts} - {"manifest.json"}
    for rel in sorted(present - set(files)):
        warnings.append(f"file not in the manifest (added later): {rel}")
    if errors:
        return dict(ok=False, errors=errors, warnings=warnings, flags=flags)
    plan = json.loads((bundle / "plan.json").read_text())
    res = json.loads((bundle / "results.json").read_text())
    inputs = bundle / "inputs"
    planned = PLANS.get(plan["plan"], [])
    # the plan: same cases, settings and budgets as this script
    if not _same(plan["cases"], planned):
        errors.append("plan.json cases or their frozen settings differ from this script's plan")
    if (plan["solve_cap_s"], plan["total_cap_s"], plan["max_solves"]) != (SOLVE_CAP_S, TOTAL_CAP_S, MAX_SOLVES):
        errors.append("declared budgets differ from this script's budgets")
    # inventory: every planned case exactly once, status consistent with its plan
    got = [c["id"] for c in res["cases"]]
    for case in planned:
        n = got.count(case["id"])
        if n != 1:
            errors.append(f"case {'missing from' if n == 0 else 'repeated in'} results: {case['id']}")
    for cid in got:
        if cid not in [c["id"] for c in planned]:
            errors.append(f"case not in the plan: {cid}")
    solved = sum(1 for c in res["cases"] if c["status"] in SOLVED)
    if solved != res["solves_run"]:
        errors.append(f"solves_run {res['solves_run']} but {solved} cases were solved")
    if res["solves_run"] > plan["max_solves"]:
        errors.append(f"{res['solves_run']} solves exceed the declared {plan['max_solves']}")
    if res["solve_wall_s"] > plan["total_cap_s"] + 5:
        errors.append("total solve time exceeds the declared cap")
    for c in res["cases"]:
        case = next((x for x in planned if x["id"] == c["id"]), None)
        if case is None:
            continue
        if case["solves"] == 0 and c["status"] not in ("not solvable", "rescored"):
            errors.append(f"{c['id']}: planned with no solve but status is {c['status']!r}")
        if case["solves"] == 1 and c["status"] not in SOLVED + ("not run: total solve budget used up",):
            errors.append(f"{c['id']}: planned solve but status is {c['status']!r}")
        if c["status"] in ("timeout", "error", "not run: total solve budget used up", "not solvable"):
            flags.append(f"UNRESOLVED {c['id']}: {c['status']}" + (f" ({c.get('reason')})" if c.get("reason") else ""))
        if c.get("wall_s", 0) > plan["solve_cap_s"] + 5:
            errors.append(f"{c['id']}: wall time {c['wall_s']} s exceeds the per-solve cap")
        if c["status"] == "rescored":
            again = jsonable(rescore_optimizer_probe(inputs))
            if not _same(c["rescore"], again):
                errors.append(f"{c['id']}: the recorded rescoring does not recompute")
            continue
        if c["status"] != "completed":
            continue
        cdir = bundle / "cases" / c["id"]
        rec = json.loads((cdir / "case.json").read_text())
        for msg in _check_settings(case, rec, bundle):
            errors.append(f"{c['id']}: {msg}")
        if (c.get("stop"), c.get("termination"), c.get("iterations")) != (
                rec["solver"]["stop"], rec["solver"]["termination"], rec["solver"]["iterations"]):
            errors.append(f"{c['id']}: results.json and case.json disagree on how the solve ended")
        g = rec["original"]["gates"]
        if bool(rec["original"]["passed"]) != bool(all(g.values())) or c.get("original_passed") != rec["original"]["passed"]:
            errors.append(f"{c['id']}: recorded verdict disagrees with its own gates")
        # comparison with the historical run, recomputed
        hist = jsonable(compare_history(case, rec, inputs))
        if not _same(c.get("history"), hist):
            errors.append(f"{c['id']}: the recorded comparison with the original run does not recompute")
        elif hist["reproduced"] is False:
            flags.append(f"NOT REPRODUCED {c['id']}: " + ", ".join(r["key"] for r in hist["rows"] if not r["match"]))
        # geometry reloaded, measurements recomputed (no solve)
        try:
            again = recheck_case(cdir, c.get("measured", {}))
        except Exception as exc:
            errors.append(f"{c['id']}: geometry could not be reloaded and measured: {exc!r}")
            continue
        m = c.get("measured", {})
        for path in (("flat_panel", "norm_max_after_reload"), ("valid", "n_invalid"),
                     ("coverage", "final", "final", "covered_fraction"),
                     ("coverage", "final", "final", "region_to_candidate_max"),
                     ("coverage", "final", "final", "gap_max"), ("coverage", "final", "final", "departure_max"),
                     ("coverage", "final", "final", "departure_p95"),
                     ("coverage", "final", "final", "candidate_to_region_max"),
                     ("self_intersecting_face_pairs",)):
            a, b = m, again
            for k in path:
                a = a.get(k) if isinstance(a, dict) else None
                b = b.get(k) if isinstance(b, dict) else None
            if a is None and b is None:
                continue
            if not _close(a, b, rel=1e-9, abs_=1e-15):
                errors.append(f"{c['id']}: {'/'.join(path)} recorded {a} but recomputes to {b}")
        # the original verdict's geometry-only gates, recomputed from the reloaded panels
        pl = again.get("flat_panel", {}).get("norm_max_after_reload")
        for gate in FLAT_GATES:
            if gate in g and pl is not None and bool(pl <= 1e-10) != bool(g[gate]):
                errors.append(f"{c['id']}: reloaded flatness {pl:.3g} contradicts the recorded gate {gate}={g[gate]}")
        if "valid" in g:
            nv = again.get("valid", {}).get("n_invalid")
            if nv is not None and bool(nv == 0) != bool(g["valid"]):
                errors.append(f"{c['id']}: reloaded panels give {nv} invalid, contradicting the gate valid={g['valid']}")
    # known-answer checks and the first P1 fixture, recomputed
    diag = res.get("diagnostics") or []
    if not diag or not res.get("diagnostics_all_ok") or not all(d.get("ok") for d in diag):
        errors.append("known-answer checks missing or not all passing")
    elif not _same(diag, jsonable(diagnostics())):
        errors.append("the recorded known-answer checks do not recompute")
    fx = res.get("feasible_bound_fixture")
    if fx is None or not _same(fx, jsonable(feasible_bound_fixture())):
        errors.append("the recorded P1 fixture does not recompute")
    ru = res.get("solves_reused_from")
    if ru:
        src_folder = Path(ru["folder"])
        if not (src_folder / "manifest.json").exists():
            warnings.append(f"the folder the solves were reused from is gone: {src_folder}")
        elif sha256(src_folder / "manifest.json") != ru["manifest_sha256"]:
            errors.append(f"the folder the solves were reused from has changed: {src_folder}")
    # source files changed since the run
    src = json.loads((bundle / "source_sha256.json").read_text())
    stale = [rel for rel, h in src.items() if not (ROOT / rel).exists() or sha256(ROOT / rel) != h]
    for rel in stale:
        warnings.append(f"stale source: {rel} has changed since this run")
    return dict(ok=not errors, errors=errors, warnings=warnings, flags=flags, stale_sources=stale)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", help="new evidence folder (absolute path; must not exist)")
    g.add_argument("--verify", help="evidence folder to check")
    ap.add_argument("--remeasure", help="with --out: reuse this earlier folder's solves (no new solves) and "
                                        "redo only the measurements with the current code")
    g.add_argument("--run-case", help=argparse.SUPPRESS)
    ap.add_argument("--plan", default="baseline", choices=sorted(PLANS))
    ap.add_argument("--case-dir", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.run_case:
        run_case_child(a.plan, a.run_case, a.case_dir)
        return
    if a.out:
        if not os.path.isabs(a.out):
            ap.error("--out must be an absolute path")
        s = create(Path(a.out), a.plan, Path(a.remeasure) if a.remeasure else None)
        for c in s["cases"]:
            hist = c.get("history") or {}
            print(f"{c['id']:22s} {c['status']:14s} {str(c.get('termination', '')):22s} it={c.get('iterations', '-')!s:>4} "
                  f"original={'PASS' if c.get('original_passed') else 'FAIL' if 'original_passed' in c else '-':4s} "
                  f"reproduced={hist.get('reproduced')}")
        print(f"solves {s['solves_run']}, solve time {s['solve_wall_s']} s, diagnostics all ok: {s['diagnostics_all_ok']}")
        print(f"feasible-bound fixture: legacy {s['feasible_bound_fixture']['legacy']['termination']}, "
              f"known solution valid: {s['feasible_bound_fixture']['known_solution']['all_valid']}")
        return
    r = verify(Path(a.verify))
    for e in r["errors"]:
        print("ERROR  ", e)
    for w in r["warnings"]:
        print("WARNING", w)
    for f in r["flags"]:
        print("FLAG   ", f)
    print("VERIFY", "PASS" if r["ok"] else "FAIL", f"({len(r['flags'])} flags)" if r["flags"] else "")
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
