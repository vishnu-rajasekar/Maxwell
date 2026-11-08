#!/usr/bin/env python3
"""Increment 10 (P1) comparison: the new solver against the old one on the
same seeds, budgets and gates (INCREMENT_10_P1_CONSTRAINED_SOLVER.md,
"Comparison with the old solver on the roof").

    PY scripts/increment10_comparison.py --out /absolute/new/folder
    PY scripts/increment10_comparison.py --verify /absolute/folder

14 solves (12 new solver, 2 legacy), each in its own process with a 900 s
wall cap, at most 3.5 h in total; a timeout is recorded, never retried. The
old solver's other results are the Increment 09 replays (folder g), read, not
rerun. Every result is exported to OBJ, reloaded and judged by the original
gates; the Increment 09 measurements (coverage both ways, crossings, winding,
cold-bent screen, beam twist) are added. --verify re-hashes the folder,
checks the plan, settings and budgets, and recomputes the geometry-only gates
from the reloaded panels. It runs no solve.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
from facade_copilot.planarity import planarity_residuals  # noqa: E402
from facade_copilot.planarize.constrained import ConstrainedConfig, solve_constrained  # noqa: E402
from facade_copilot.planarize.tang_hybrid import (HybridConfig, circularity_residuals,  # noqa: E402
                                                  grid_polylines, solve_hybrid)
from facade_copilot.workflow.export import _write_obj  # noqa: E402

SOLVE_CAP_S = 900.0
TOTAL_CAP_S = 3.5 * 3600
MAX_SOLVES = 14
P0_FOLDER = ROOT / "runs/increment09_preflight_20261025g"
PATCH = dict(cells_i=(10, 22), cells_j=(0, 7))
SKIRT = dict(cells_i=(9, 23), cells_j=(0, 8))
ROOF_LIMITS = dict(w_fair=1.0, departure_max=0.5, edge_min=0.75, edge_max=4.0, angle_min_deg=30.0, aspect_max=3.0,
                   length_ratio_max=1.5, turn_max_deg=20.0)


def _case(cid, solver, family, **params):
    return dict(id=cid, solver=solver, family=family, params=params)


PLAN = ([_case(f"H1_amp{int(a * 100):02d}_new", "new", "H1", amp=a) for a in (0.0, 0.05, 0.15)]
        + [_case(f"ROOF_{t}_{'circular' if c else 'plain'}_new", "new", "ROOF", treatment=t, circular=c)
           for t in ("outline", "slideoff", "skirt") for c in (False, True)]
        + [_case(f"ROOF_skirt_{'circular' if c else 'plain'}_legacy", "legacy", "ROOF", treatment="skirt", circular=c)
           for c in (False, True)]
        + [_case(f"{tag}_new", "new", "QR", tag=tag) for tag in ("QR_uniform", "QR_uniform_dense", "QR_principal_g0_long")])
assert len(PLAN) == MAX_SOLVES

# small and fast (the cylinder fixture), for tests of --verify
SYN_PLAN = [_case("SYN_cyl_new", "new", "SYN"), _case("SYN_cyl_legacy", "legacy", "SYN")]
PLANS = {"comparison": PLAN, "synthetic": SYN_PLAN}
SYN_CFG = dict(edge_min=0.5, edge_max=1.5, angle_min_deg=30.0, departure_max=0.03, departure_at_centres=False,
               w_fair=0.1)
# settings removed from ConstrainedConfig after the comparison ran; a record may still carry them
RETIRED_SETTINGS = {"max_target_halvings": "unused since P0 repair round 3; removed in P1 repair round 1"}
# settings added to ConstrainedConfig after the comparison ran, with the value that reproduces P1;
# a record without them is accepted only when the frozen plan expects exactly that value
ADDED_SETTINGS = {"blocking_limit": False,         # P1b (INCREMENT_10B); False is P1's step, bit-identical
                  "pin_near_bound_only": False}   # Increment 15; False is the earlier step, bit-identical


def _cfg(obj):
    return {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in dataclasses.asdict(obj).items()}


def _timed(fn):
    """Run a solve and record the wall time of each step through its progress callback."""
    stamps = []
    t0 = time.perf_counter()
    res = fn(lambda it, *a: stamps.append(round(time.perf_counter() - t0, 3)))
    return res, round(time.perf_counter() - t0, 2), stamps


# --- judging from the saved files (used by the run and again by --verify) ---------------------

_REF = {}


def _reference():
    from facade_copilot.explore.reference import NurbsReference
    if "R" not in _REF:
        _REF["R"] = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
    return _REF["R"]


def judge_roof(cdir, grid, circular):
    """Increment 08 gates on the reloaded final panels."""
    import increment08_boundary_2x2 as m8
    Ve, Fe = pf.read_obj(Path(cdir) / "final.obj")
    seed, _ = pf.read_obj(Path(cdir) / "seed.obj")
    Fe = np.array(Fe)
    m = m8.measure(_reference(), Ve, Fe, seed, grid_polylines(*grid))
    g = dict(planarity_after_export=planarity_residuals(Ve, Fe)["norm_max"] <= m8.GATES["planarity"],
             valid=m["invalid"] == 0,
             edges=m8.GATES["edge_min_mm"] <= m["edge_min_mm"] and m["edge_max_mm"] <= m8.GATES["edge_max_mm"],
             aspect=m["aspect_max"] <= m8.GATES["aspect"], length_ratio=m["length_ratio_max"] <= m8.GATES["length_ratio"],
             geodesic_turn=m["geodesic_turn_deg_max"] <= m8.GATES["geodesic_turn_deg"],
             deviation_cap_study=m["dev_mm_max"] <= m8.GATES["dev_cap_mm"])
    if circular:
        g["circularity_after_export"] = circularity_residuals(Ve, Fe)["norm_max"] <= m8.GATES["circularity"]
    return m, g


def judge_qr(cdir):
    """The remesh probe's gates on the reloaded final panels."""
    import increment08_boundary_2x2 as m8
    Ve, Fe = pf.read_obj(Path(cdir) / "final.obj")
    V0, _ = pf.read_obj(Path(cdir) / "seed.obj")
    Fe = np.array(Fe)
    pls, _ = _polylines(Fe, len(V0))
    m = m8.measure(_reference(), Ve, Fe, V0, pls)
    g = dict(planarity_after_export=planarity_residuals(Ve, Fe)["norm_max"] <= m8.GATES["planarity"],
             valid=m["invalid"] == 0,
             edges=m8.GATES["edge_min_mm"] <= m["edge_min_mm"] and m["edge_max_mm"] <= m8.GATES["edge_max_mm"],
             aspect=m["aspect_max"] <= m8.GATES["aspect"],
             deviation_cap_provisional=m["dev_mm_max"] <= m8.GATES["dev_cap_mm"],
             geodesic_turn_experimental=m["geodesic_turn_deg_max"] <= m8.GATES["geodesic_turn_deg"])
    return m, g


def _h1_control():
    import increment05_validation as iv
    from increment07_tang_hybrid import grid_faces
    c = iv.CONTROLS["C2_hyperboloid_principal"]
    ni, nj = c["ni"], c["nj"]
    V = iv.param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj)) * 1000.0
    F = grid_faces(ni, nj)
    surf = iv.fine_surface(lambda U, W: c["fn"](U, W) * 1000.0, c["ulim"], c["vlim"], n=121)
    E = iv.edges_of(F)
    spacing = float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))
    return V, F, surf, spacing, ni, nj


def judge_h1(cdir):
    """The original H1 criteria (Increment 07 judge) on the reloaded final panels."""
    from increment07_tang_hybrid import judge
    V, F, surf, spacing, ni, nj = _h1_control()
    Ve, Fe = pf.read_obj(Path(cdir) / "final.obj")
    dev_fn = lambda P: np.linalg.norm(surf.project_batch(P) - P, axis=1)
    return judge(Ve, np.array(Fe), V, grid_polylines(ni, nj), dev_fn, control_spacing_mm=spacing)


R_CYL = 5.0


def _cylinder():
    """Fixture 2 of the P1 spec (also in tests/test_constrained_solver.py)."""
    X, T = np.meshgrid(np.arange(6.0), np.radians(np.arange(5) * 12.0), indexing="ij")
    V = np.c_[X.ravel(), R_CYL * np.sin(T).ravel(), R_CYL * np.cos(T).ravel()]
    idx = np.arange(30).reshape(6, 5)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    Vs = V.copy()
    interior = idx[1:-1, 1:-1].ravel()
    Vs[interior] += np.random.default_rng(7).normal(0, 0.05, (len(interior), 3))
    Vs[idx[1:-1, 0], 1] += 0.03
    corners = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
    return V, Vs, F, corners, idx[1:-1, 0], grid_polylines(6, 5)


def _cyl_proj(P):
    n = np.c_[np.zeros(len(P)), P[:, 1:] / np.linalg.norm(P[:, 1:], axis=1)[:, None]]
    return np.c_[P[:, 0], R_CYL * n[:, 1], R_CYL * n[:, 2]], n


def _line_proj(P):
    return np.c_[P[:, 0], np.zeros(len(P)), np.full(len(P), R_CYL)], np.tile([1.0, 0, 0], (len(P), 1))


def judge_syn(cdir):
    """Fixture 2's pass conditions on the reloaded final panels (mm on disk, metres here)."""
    from facade_copilot.planarity import shape_state
    Ve, Fe = pf.read_obj(Path(cdir) / "final.obj")
    V, F = Ve * 1e-3, np.array(Fe)
    T, n = _cyl_proj(V)
    nref = sum(np.cross(V[F][:, k], V[F][:, (k + 1) % 4]) for k in range(4))
    ok, _ = shape_state(V, F, nref, 0.5, 30.0)
    dep = float(np.abs(np.einsum("ij,ij->i", n, V - T)).max())
    m = dict(planarity_norm_max=planarity_residuals(V, F)["norm_max"], invalid=int((~ok).sum()), departure_m_max=dep)
    g = dict(planarity_after_export=m["planarity_norm_max"] <= 1e-10, valid=m["invalid"] == 0, departure=dep <= 0.03)
    return m, g


def run_syn(case, out):
    V, Vs, F, corners, outline, pls = _cylinder()
    if case["solver"] == "new":
        cfg = ConstrainedConfig(**SYN_CFG)
        res, secs, stamps = _timed(lambda pr: solve_constrained(Vs, F, pls, _cyl_proj, cfg, outline_ids=outline,
                                                                outline_project=_line_proj, fixed_ids=corners,
                                                                progress=pr))
        rec_solver, cfg_rec = _solver_record(res, secs, stamps), _cfg(cfg)
    else:
        cfg = HybridConfig(w_fair=0.1, w_prox=1.0, circularity=False, edge_min=0.5)
        res, secs, stamps = _timed(lambda pr: solve_hybrid(Vs, F, pls, _cyl_proj, cfg, outline_ids=outline,
                                                           outline_project=_line_proj, fixed_ids=corners, progress=pr))
        rec_solver = dict(stop=res.stop_reason, termination=res.termination, iterations=res.iterations,
                          seconds=secs, step_times=stamps)
        cfg_rec = {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in cfg.__dict__.items()}
    _write_obj(out / "seed.obj", Vs * 1e3, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", res.V * 1e3, F, f"{case['id']} final (mm)")
    th = np.radians(np.linspace(0, 48, 49))
    xs = np.linspace(0, 5, 41)
    X, Th = np.meshgrid(xs, th, indexing="ij")
    Pr = np.c_[X.ravel(), R_CYL * np.sin(Th).ravel(), R_CYL * np.cos(Th).ravel()] * 1e3
    idx = np.arange(Pr.shape[0]).reshape(len(xs), len(th))
    Fr = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    _write_obj(out / "region.obj", Pr, Fr, "the cylinder patch (mm)")
    m, g = judge_syn(out)
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload"),
                solver=rec_solver, config=cfg_rec, grid=[6, 5], fixed_ids=corners.tolist(),
                outline_ids=outline.tolist(), edge_min_mm=500.0, fairness_gate="none (fixture)")


def expected_config(case, rec):
    """The frozen effective settings for this case."""
    fam, circ = case["family"], bool(case["params"].get("circular", False))
    if case["solver"] == "new":
        if fam == "H1":
            cfg = ConstrainedConfig(edge_min=0.3 * rec.get("spacing_mm", float("nan")) * 1e-3, angle_min_deg=30.0,
                                    w_prox=1.0, w_fair=0.01, circularity=True)
        elif fam == "SYN":
            cfg = ConstrainedConfig(**SYN_CFG)
        else:
            cfg = ConstrainedConfig(**ROOF_LIMITS, circularity=circ)
        return pf.jsonable(_cfg(cfg))
    if fam == "SYN":
        cfg = HybridConfig(w_fair=0.1, w_prox=1.0, circularity=False, edge_min=0.5)
    else:                                          # the old solver on the skirt (cells i 9-23, j 0-8)
        cfg = HybridConfig(w_fair=1.0, w_prox=1.0, circularity=circ)
        idx = np.arange(15 * 9).reshape(15, 9)
        cfg.boundary_ids = np.unique(np.r_[idx[0, :], idx[-1, :], idx[:, -1], idx[:, 0]])
    return pf.jsonable({k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in cfg.__dict__.items()})


def judge_case(case, cdir, rec):
    fam = case["family"]
    if fam == "H1":
        return judge_h1(cdir)
    if fam == "ROOF":
        return judge_roof(cdir, rec["grid"], bool(case["params"]["circular"]))
    if fam == "QR":
        return judge_qr(cdir)
    return judge_syn(cdir)


# --- H1 positive controls --------------------------------------------------------------------

def run_h1(case, out):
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
    for amp in (0.0, 0.05, 0.15):                 # the same random draws, in the same order, as gate_h1
        Vs = V.copy()
        if amp:
            Vs[interior] += rng.normal(0, amp * spacing, (len(interior), 3))
            Vs[interior] = surf.project_batch(Vs[interior])
        if amp == case["params"]["amp"]:
            break
    cfg = ConstrainedConfig(edge_min=0.3 * spacing * 1e-3, angle_min_deg=30.0, w_prox=1.0, w_fair=0.01,
                            circularity=True)
    res, secs, stamps = _timed(lambda pr: solve_constrained(Vs * 1e-3, F, pls, project_m, cfg, fixed_ids=boundary,
                                                            progress=pr))
    Vf = res.V * 1e3
    _write_obj(out / "seed.obj", Vs, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", Vf, F, f"{case['id']} final (mm)")
    _write_obj(out / "region.obj", surf.V, surf.T, "C2 hyperboloid control surface (mm)")
    m, g = judge_h1(out)
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload"),
                solver=_solver_record(res, secs, stamps), config=_cfg(cfg), grid=[ni, nj],
                fixed_ids=boundary.tolist(), outline_ids=[], spacing_mm=spacing, edge_min_mm=0.3 * spacing,
                fairness_gate="3D turning (original H1 criterion)")


# --- the roof patch --------------------------------------------------------------------------

def _roof_patch(treatment):
    from increment07_tang_hybrid import roof_setup
    cells = SKIRT if treatment == "skirt" else PATCH
    R, d, G, sub = roof_setup(cells["cells_i"], cells["cells_j"])
    ni, nj = sub.shape
    seed = d.V[sub].reshape(-1, 3)
    return R, seed, ni, nj


def _inner(ni, nj):
    """Vertex ids of the inner patch of a skirt (ring on i = 0, i = -1, j = -1 removed)."""
    idx = np.arange(ni * nj).reshape(ni, nj)
    return idx[1:-1, :-1].ravel(), (ni - 2, nj - 1)


def run_roof(case, out):
    import increment08_boundary_2x2 as m8
    from increment07_tang_hybrid import grid_faces, roof_projectors
    t, circ = case["params"]["treatment"], case["params"]["circular"]
    R, seed, ni, nj = _roof_patch(t)
    F = grid_faces(ni, nj)
    pls = grid_polylines(ni, nj)
    idx = np.arange(ni * nj).reshape(ni, nj)
    project_m, outline_m = roof_projectors(R)
    kw = {}
    if t in ("outline", "skirt"):
        fixed = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
        outline = idx[:, 0]
        kw = dict(outline_ids=outline, outline_project=outline_m)
    else:                                          # slide-off
        fixed = np.array([idx[0, -1], idx[-1, -1]])
        outline = np.zeros(0, int)
        project_m = m8.slideoff_projector(R)
    if case["solver"] == "new":
        cfg = ConstrainedConfig(**ROOF_LIMITS, circularity=circ)
        res, secs, stamps = _timed(lambda pr: solve_constrained(seed * 1e-3, F, pls, project_m, cfg, fixed_ids=fixed,
                                                                progress=pr, **kw))
        rec_solver = _solver_record(res, secs, stamps)
        Vf = res.V * 1e3
    else:                                          # Increment 08 cell A/C settings on the extended patch
        cfg = HybridConfig(w_fair=1.0, w_prox=1.0, circularity=circ)
        cfg.boundary_ids = np.unique(np.r_[idx[0, :], idx[-1, :], idx[:, -1], idx[:, 0]])
        res, secs, stamps = _timed(lambda pr: solve_hybrid(seed * 1e-3, F, pls, project_m, cfg, fixed_ids=fixed,
                                                           progress=pr, **kw))
        rec_solver = dict(stop=res.stop_reason, termination=res.termination, iterations=res.iterations,
                          seconds=secs, step_times=stamps)
        Vf = res.V * 1e3
    if t == "skirt":                               # judge the inner patch only
        keep, (ni, nj) = _inner(ni, nj)
        seed, Vf = seed[keep], Vf[keep]
        F = grid_faces(ni, nj)
        pls = grid_polylines(ni, nj)
        idx = np.arange(ni * nj).reshape(ni, nj)
        outline = idx[:, 0]
        fixed_judge = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
    else:
        fixed_judge = fixed
    _write_obj(out / "seed.obj", seed, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", Vf, F, f"{case['id']} final (mm)")
    Pr, Fr = pf._grid_region_from_seed(R, seed, ni, nj)
    _write_obj(out / "region.obj", Pr, Fr, "seed footprint on the reference surface (mm)")
    m, g = judge_roof(out, [ni, nj], circ)
    Ve, _ = pf.read_obj(out / "final.obj")
    cfg_rec = _cfg(cfg) if case["solver"] == "new" else {k: (v.tolist() if hasattr(v, "tolist") else v)
                                                           for k, v in cfg.__dict__.items()}
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload",
                              coverage_legacy=m8.coverage(R, Ve, outline) if len(outline) else None),
                solver=rec_solver, config=cfg_rec, grid=[ni, nj], fixed_ids=fixed_judge.tolist(),
                outline_ids=outline.tolist(), treatment=t, edge_min_mm=750.0,
                fairness_gate="turning within the surface <= 20 deg (declared)")


# --- the remeshes ----------------------------------------------------------------------------

def _polylines(F, nV):
    """Edge chains continued straight through regular vertices, exactly as
    scripts/exploratory/remesh_tang_probe.py builds them."""
    E = defaultdict(list)
    for fi, f in enumerate(F):
        for k in range(4):
            a, b = f[k], f[(k + 1) % 4]
            E[(min(a, b), max(a, b))].append(fi)
    bnd = np.unique(np.array([e for e, fs in E.items() if len(fs) == 1]).ravel())
    nbr = defaultdict(set)
    for a, b in E:
        nbr[a].add(b)
        nbr[b].add(a)
    val = np.array([len(nbr[i]) for i in range(nV)])
    isb = np.zeros(nV, bool)
    isb[bnd] = True

    def opposite(u, v):
        e0 = (min(u, v), max(u, v))
        if isb[v]:
            if not isb[u] or val[v] != 3:
                return None
            cand = [w for w in nbr[v] if w != u and isb[w] and len(E[(min(v, w), max(v, w))]) == 1]
            return cand[0] if len(cand) == 1 else None
        if val[v] != 4:
            return None
        fs = set(E[e0])
        for w in nbr[v]:
            if w != u and not (set(E[(min(v, w), max(v, w))]) & fs):
                return w
        return None

    used, pls = set(), []
    for (a, b) in E:
        if (a, b) in used:
            continue
        chain = [a, b]
        used.add((a, b))
        for direction in (0, 1):
            while True:
                u, v = (chain[-2], chain[-1]) if direction == 0 else (chain[1], chain[0])
                w = opposite(u, v)
                if w is None or (min(v, w), max(v, w)) in used:
                    break
                used.add((min(v, w), max(v, w)))
                if direction == 0:
                    chain.append(w)
                else:
                    chain.insert(0, w)
        if len(chain) >= 3:
            pls.append(np.array(chain))
    return pls, bnd


def run_qr(case, out, extra_cfg=None):
    import increment08_boundary_2x2 as m8
    from facade_copilot.explore.reference import NurbsReference
    R = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
    data = json.loads((ROOT / "runs/exploratory_2026-10-19/quadremesh_recovered.json").read_text())["meshes"]
    d = data[case["params"]["tag"]]
    V0 = np.array(d["V"], float)
    F = np.array(d["F"], int)
    pls, bnd = _polylines(F, len(V0))
    (u0, u1), (v0, v1) = R.domain

    def project_m(Pm):
        uv = R.closest_uv(Pm * 1000.0)
        fr = R.frame(uv[:, 0], uv[:, 1])
        return fr.P * 1e-3, fr.N

    def edge_closest(Pmm, axis, value):
        uv = R.closest_uv(Pmm)
        uv[:, axis] = value
        free = 1 - axis
        for _ in range(8):
            P = R(uv[:, 0], uv[:, 1])
            d1 = R._eval(uv[:, 0], uv[:, 1], *((1, 0) if free == 0 else (0, 1)))
            d2 = R._eval(uv[:, 0], uv[:, 1], *((2, 0) if free == 0 else (0, 2)))
            r = P - Pmm
            gg = (r * d1).sum(1)
            hh = (d1 * d1).sum(1) + (r * d2).sum(1)
            uv[:, free] = np.clip(uv[:, free] - gg / np.where(np.abs(hh) > 1e-12, hh, 1e-12), *R.domain[free])
        P = R(uv[:, 0], uv[:, 1])
        d1 = R._eval(uv[:, 0], uv[:, 1], *((1, 0) if free == 0 else (0, 1)))
        return P, d1 / np.linalg.norm(d1, axis=1)[:, None]

    def outline_m(Pm):
        Pmm = Pm * 1000.0
        best = None
        for ax, val_ in ((0, u0), (0, u1), (1, v0), (1, v1)):
            P, T = edge_closest(Pmm, ax, val_)
            dd = np.linalg.norm(P - Pmm, axis=1)
            if best is None:
                best = [P, T, dd]
            else:
                m_ = dd < best[2]
                best[0][m_], best[1][m_], best[2][m_] = P[m_], T[m_], dd[m_]
        return best[0] * 1e-3, best[1]

    Cn = R(np.array([u0, u1, u0, u1]), np.array([v0, v0, v1, v1]))
    fixed = np.array([bnd[np.argmin(np.linalg.norm(V0[bnd] - c, axis=1))] for c in Cn])
    cfg = ConstrainedConfig(**ROOF_LIMITS, circularity=False, **(extra_cfg or {}))
    res, secs, stamps = _timed(lambda pr: solve_constrained(V0 * 1e-3, F, pls, project_m, cfg, outline_ids=bnd,
                                                            outline_project=outline_m, fixed_ids=fixed, progress=pr))
    Vf = res.V * 1e3
    Fo = F[:, ::-1] if res.winding_flipped else F      # seed and final written with the reference-side winding
    _write_obj(out / "seed.obj", V0, Fo, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", Vf, Fo, f"{case['id']} final (mm)")
    Pr, Fr = pf._nurbs_region(R)
    _write_obj(out / "region.obj", Pr, Fr, "whole reference surface (mm)")
    m, g = judge_qr(out)
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload (probe gates)"),
                solver=_solver_record(res, secs, stamps), config=_cfg(cfg), grid=None, fixed_ids=fixed.tolist(),
                outline_ids="all boundary vertices", edge_min_mm=750.0,
                fairness_gate="turning within the surface <= 20 deg (declared)")


def _solver_record(res, secs, stamps):
    last = res.history[-1] if res.history else {}
    return dict(stop=res.stop_reason, termination=res.stop_reason, iterations=res.iterations, seconds=secs,
                qualifying=res.qualifying, restoration=res.restoration, note=res.note,
                winding_flipped=res.winding_flipped, dropped_sliding=res.dropped_sliding,
                last_step={k: v for k, v in last.items()}, step_times=stamps,
                shortfall_max=max((h["shortfall"] for h in res.history), default=0.0),
                row_residual_max=max((h["row_residual"] for h in res.history), default=0.0),
                fallbacks=sum(1 for h in res.history if h.get("fallback")))


RUNNERS = dict(H1=run_h1, ROOF=run_roof, QR=run_qr, SYN=run_syn)


def run_case_child(plan, case_id, case_dir):
    case = next(c for c in PLANS[plan] if c["id"] == case_id)
    rec = RUNNERS[case["family"]](case, Path(case_dir))
    rec.update(id=case_id, family=case["family"], solver_kind=case["solver"], status="completed")
    pf.jdump(Path(case_dir) / "case.json", rec)


# --- the old solver's results, from the Increment 09 folder ----------------------------------

LEGACY_FROM_P0 = {"ROOF_outline_plain_new": "I08_A", "ROOF_slideoff_plain_new": "I08_B",
                  "ROOF_outline_circular_new": "I08_C", "ROOF_slideoff_circular_new": "I08_D",
                  "QR_uniform_new": "QR_uniform", "QR_uniform_dense_new": "QR_uniform_dense",
                  "QR_principal_g0_long_new": "QR_principal_g0_long"}


def legacy_counterpart(cid):
    if cid not in LEGACY_FROM_P0 or not (P0_FOLDER / "results.json").exists():
        return None
    p0 = json.loads((P0_FOLDER / "results.json").read_text())
    c = next((x for x in p0["cases"] if x["id"] == LEGACY_FROM_P0[cid]), None)
    if c is None:
        return None
    m = c.get("measured", {})
    cov = m.get("coverage", {}).get("final", {}).get("final", {})
    return dict(source=f"{P0_FOLDER.name}/{c['id']}", termination=c.get("termination"), iterations=c.get("iterations"),
                original_passed=c.get("original_passed"), flatness=m.get("flat_panel", {}).get("norm_max_after_reload"),
                invalid=m.get("valid", {}).get("n_invalid"), covered_fraction=cov.get("covered_fraction"),
                gap_max_mm=cov.get("gap_max"))


# --- building and checking the folder --------------------------------------------------------

def _measure(cdir, rec):
    """The Increment 09 measurements. For remeshes the P0 code reads the turning
    numbers from the probe's own summary; here they come from the same
    measure() the gates use, under the key it expects."""
    if rec["family"] == "QR" and "summary" not in rec["original"]:
        rec = dict(rec, original=dict(rec["original"], summary=rec["original"]["measures"]))
    return pf.measure_case(cdir, rec)


def create(bundle: Path, resume: bool = False, plan: str = "comparison"):
    """Build the folder. With `resume`, finish a folder whose run stopped before
    its results and manifest were written: cases with a saved case.json are
    kept as they are (not solved again); the rest are solved."""
    if resume:
        if not bundle.exists() or (bundle / "manifest.json").exists():
            raise SystemExit(f"--resume needs an unfinished folder without a manifest: {bundle}")
        stored = json.loads((bundle / "plan.json").read_text()).get("plan", "comparison")
        return _run_cases(bundle, time.perf_counter(), resumed=True, plan=stored)
    if bundle.exists():
        raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
    t_start = time.perf_counter()
    bundle.mkdir(parents=True)
    (bundle / "cases").mkdir()
    pf.jdump(bundle / "environment.json", pf.environment())
    src = {}
    for p in pf.source_files() + [ROOT / "scripts/increment10_comparison.py"]:
        rel = p.relative_to(ROOT)
        (bundle / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, bundle / "source" / rel)
        src[str(rel)] = pf.sha256(p)
    pf.jdump(bundle / "source_sha256.json", src)
    pf.jdump(bundle / "plan.json", dict(plan=plan, cases=PLANS[plan], solve_cap_s=SOLVE_CAP_S, total_cap_s=TOTAL_CAP_S,
                                        max_solves=MAX_SOLVES, roof_limits=ROOF_LIMITS))
    return _run_cases(bundle, t_start, resumed=False, plan=plan)


def _finish(entry, cdir, case):
    rec = json.loads((cdir / "case.json").read_text())
    entry.update(stop=rec["solver"]["stop"], iterations=rec["solver"]["iterations"],
                 qualifying_label=rec["solver"].get("qualifying"), original_passed=rec["original"]["passed"],
                 failed_gates=[k for k, v in rec["original"]["gates"].items() if not v],
                 legacy=legacy_counterpart(case["id"]))
    entry["measured"] = _measure(cdir, rec)


def _run_cases(bundle, t_start, resumed, plan="comparison"):
    results, used = [], 0.0
    for case in PLANS[plan]:
        cdir = bundle / "cases" / case["id"]
        entry = dict(id=case["id"], solver=case["solver"], family=case["family"])
        if resumed and (cdir / "case.json").exists():
            rec = json.loads((cdir / "case.json").read_text())
            # the parent's wall time was lost with the crash; the solver's own time is recorded
            entry.update(status="completed", wall_s=rec["solver"]["seconds"], kept_from_interrupted_run=True)
            used += entry["wall_s"]
            _finish(entry, cdir, case)
            results.append(entry)
            continue
        if cdir.exists():                         # an unfinished case directory: keep it aside, solve again
            cdir.rename(cdir.with_name(cdir.name + ".incomplete"))
        cdir.mkdir()
        cap = min(SOLVE_CAP_S, TOTAL_CAP_S - used)
        if cap <= 0:
            entry.update(status="not run: total solve budget used up")
            results.append(entry)
            continue
        t0 = time.perf_counter()
        try:
            p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--run-case", case["id"],
                                "--plan", plan, "--case-dir", str(cdir)], capture_output=True, text=True, timeout=cap)
            (cdir / "log.txt").write_text(p.stdout + ("\n--- stderr ---\n" + p.stderr if p.stderr else ""))
            ok = p.returncode == 0 and (cdir / "case.json").exists()
            entry.update(status="completed" if ok else "error", stderr_tail=None if ok else p.stderr[-2000:])
        except subprocess.TimeoutExpired:
            entry.update(status="timeout", cap_s=cap)
        entry["wall_s"] = round(time.perf_counter() - t0, 2)
        used += entry["wall_s"]
        if entry["status"] == "completed":
            _finish(entry, cdir, case)
        results.append(entry)
    summary = dict(resumed_after_measurement_crash=resumed,
                   solves_run=sum(1 for r in results if r["status"] in ("completed", "timeout", "error")),
                   solve_wall_s=round(used, 1), total_wall_s=round(time.perf_counter() - t_start, 1), cases=results)
    pf.jdump(bundle / "results.json", summary)
    try:
        pf.contact_sheet(bundle, results)
    except Exception as exc:                  # a picture is evidence, not a gate: record why it is missing
        (bundle / "contact_sheet_error.txt").write_text(repr(exc))
    manifest = {str(p.relative_to(bundle)): pf.sha256(p) for p in sorted(bundle.rglob("*")) if p.is_file()}
    pf.jdump(bundle / "manifest.json", dict(files=manifest, created_by="scripts/increment10_comparison.py --out"))
    return summary


def final_broken_limits(case, cdir):
    """How many solver limits the saved final geometry breaks, measured as the
    new solver measures them (targets projected at the final vertices). Used to
    check the recorded restoration label; None where the solve's full setup
    cannot be rebuilt from the saved files (the skirt's removed ring)."""
    from facade_copilot.planarize.constrained import Problem, initial_centres, initial_normals
    fam = case["family"]
    if case["solver"] != "new" or fam == "H1" or case["params"].get("treatment") == "skirt":
        return None
    seed, Fs = pf.read_obj(Path(cdir) / "seed.obj")
    Vf, _ = pf.read_obj(Path(cdir) / "final.obj")
    F = np.array(Fs)
    if fam == "SYN":
        seed, Vf, project, pls = seed * 1e-3, Vf * 1e-3, _cyl_proj, grid_polylines(6, 5)
        cfg = ConstrainedConfig(**SYN_CFG)
    else:
        import increment08_boundary_2x2 as m8
        from increment07_tang_hybrid import roof_projectors
        R = _reference()
        seed, Vf = seed * 1e-3, Vf * 1e-3
        project = roof_projectors(R)[0]
        if case["params"].get("treatment") == "slideoff":
            project = m8.slideoff_projector(R)
        pls = grid_polylines(13, 8) if fam == "ROOF" else _polylines(F, len(seed))[0]
        cfg = ConstrainedConfig(**ROOF_LIMITS, circularity=bool(case["params"].get("circular", False)))
    nref, _ = initial_normals(seed, F, project(seed)[1][F].mean(axis=1))
    pb = Problem(seed, F, pls, cfg, nref=nref)
    Nf, _ = initial_normals(Vf, F, project(Vf)[1][F].mean(axis=1))
    parts = [Vf.ravel(), Nf.ravel()] + ([initial_centres(Vf, F, Nf).ravel()] if cfg.circularity else [])
    pr = project(Vf)
    act = np.asarray(pr[2], bool) if len(pr) > 2 else np.ones(len(Vf), bool)
    Ps = pb.sample_points(Vf)
    ps = project(Ps)
    acts = np.asarray(ps[2], bool) if len(ps) > 2 else np.ones(len(Ps), bool)
    _, g = pb.lim(np.concatenate(parts), (pr[0], pr[1], act), (ps[0], ps[1], acts) if cfg.departure_at_centres else None,
                  pr[1])
    return int((g < -cfg.limit_slack).sum())


def _differs(rec, now, rel=1e-9, abs_=1e-12, path=""):
    """Paths where two JSON-like records disagree (numbers within rel/abs; None
    only matches None; missing keys are differences)."""
    out = []
    if isinstance(rec, dict) and isinstance(now, dict):
        for k in sorted(set(rec) | set(now)):
            if k not in rec or k not in now:
                out.append(f"{path}/{k} missing on one side")
            else:
                out += _differs(rec[k], now[k], rel, abs_, f"{path}/{k}")
    elif isinstance(rec, list) and isinstance(now, list):
        if len(rec) != len(now):
            out.append(f"{path} length {len(rec)} vs {len(now)}")
        else:
            for i, (a, b) in enumerate(zip(rec, now)):
                out += _differs(a, b, rel, abs_, f"{path}[{i}]")
    elif isinstance(rec, (int, float)) and isinstance(now, (int, float)) and not isinstance(rec, bool):
        if not pf._close(rec, now, rel=rel, abs_=abs_):
            out.append(f"{path} recorded {rec} now {now}")
    elif rec != now:
        out.append(f"{path} recorded {rec!r} now {now!r}")
    return out


def verify(bundle: Path) -> dict:
    """Re-check a comparison folder without solving: file hashes, the frozen plan,
    settings and budgets, the summary against each case record, the original gates
    and the coverage numbers recomputed from the saved geometry, and the solve
    count. Errors fail it; flags list unresolved cases and derived corrections."""
    errors, warnings, flags = [], [], []
    files = json.loads((bundle / "manifest.json").read_text())["files"]
    for rel, h in files.items():
        p = bundle / rel
        if not p.exists():
            errors.append(f"missing file: {rel}")
        elif pf.sha256(p) != h:
            errors.append(f"changed since the run (overwritten evidence): {rel}")
    if errors:
        return dict(ok=False, errors=errors, warnings=warnings, flags=flags)
    plan = json.loads((bundle / "plan.json").read_text())
    res = json.loads((bundle / "results.json").read_text())
    planned = PLANS.get(plan.get("plan", "comparison"), [])
    if not pf._same(plan["cases"], planned) or plan["roof_limits"] != ROOF_LIMITS:
        errors.append("plan.json differs from this script's plan")
    if (plan["solve_cap_s"], plan["total_cap_s"], plan["max_solves"]) != (SOLVE_CAP_S, TOTAL_CAP_S, MAX_SOLVES):
        errors.append("declared budgets differ from this script's budgets")
    if [c["id"] for c in res["cases"]] != [c["id"] for c in planned]:
        errors.append("results do not list exactly the planned cases in order")
    solved = sum(1 for c in res["cases"] if c["status"] in ("completed", "timeout", "error"))
    if res["solves_run"] != solved or solved > MAX_SOLVES:
        errors.append(f"solves_run is {res['solves_run']} but {solved} cases were solved (at most {MAX_SOLVES})")
    if res["solve_wall_s"] > TOTAL_CAP_S + 5:
        errors.append("total solve time exceeds the declared cap")
    for c in res["cases"]:
        if c.get("wall_s", 0) > SOLVE_CAP_S + 5:
            errors.append(f"{c['id']}: wall time exceeds the per-solve cap")
        if c["status"] != "completed":
            flags.append(f"UNRESOLVED {c['id']}: {c['status']}")
            continue
        cdir = bundle / "cases" / c["id"]
        rec = json.loads((cdir / "case.json").read_text())
        case = next(x for x in planned if x["id"] == c["id"])
        # frozen settings and budget
        exp = expected_config(case, rec)
        got = {k: v for k, v in rec["config"].items() if k not in RETIRED_SETTINGS}
        if case["solver"] == "new":
            for k, v in ADDED_SETTINGS.items():
                if k not in got and exp.get(k) == v:
                    got[k] = v
        for k in sorted(set(rec["config"]) & set(RETIRED_SETTINGS)):
            warnings.append(f"{c['id']}: record carries the retired setting {k} ({RETIRED_SETTINGS[k]})")
        if not pf._same(got, exp):
            diff = {k: (got.get(k), exp.get(k)) for k in sorted(set(got) | set(exp)) if not pf._same(got.get(k), exp.get(k))}
            errors.append(f"{c['id']}: settings differ from the frozen plan: {diff}")
        budget = exp.get("iters_main", 60) + exp.get("iters_polish", 140)
        if not 0 <= rec["solver"]["iterations"] <= budget:     # 0: a seed that already meets every rule
            errors.append(f"{c['id']}: {rec['solver']['iterations']} iterations outside the frozen budget {budget}")
        # the summary agrees with the case record
        g = rec["original"]["gates"]
        if bool(rec["original"]["passed"]) != bool(all(g.values())):
            errors.append(f"{c['id']}: recorded verdict disagrees with its gates")
        summ = dict(stop=rec["solver"]["stop"], iterations=rec["solver"]["iterations"],
                    original_passed=rec["original"]["passed"], failed_gates=[k for k, v in g.items() if not v])
        if any(c.get(k) != v for k, v in summ.items()):
            errors.append(f"{c['id']}: results.json and case.json disagree")
        # the original gates, recomputed from the reloaded geometry
        m_again, g_again = judge_case(case, cdir, rec)
        if pf.jsonable(g_again) != pf.jsonable(g):
            errors.append(f"{c['id']}: the original gates recompute differently: recorded {g}, now {g_again}")
        bad = _differs(pf.jsonable(rec["original"]["measures"]), pf.jsonable(m_again))
        if bad:
            errors.append(f"{c['id']}: recorded measures do not recompute: {bad}")
        # coverage and the other measurements, recomputed at the recorded final step
        again = pf.recheck_case(cdir, c.get("measured", {}))
        m = c.get("measured", {})
        for path in (("flat_panel", "norm_max_after_reload"), ("valid", "n_invalid"), ("self_intersecting_face_pairs",)):
            a, b = m, again
            for k in path:
                a = a.get(k) if isinstance(a, dict) else None
                b = b.get(k) if isinstance(b, dict) else None
            if (a is None) != (b is None) or (a is not None and not pf._close(a, b, rel=1e-9, abs_=1e-15)):
                errors.append(f"{c['id']}: {'/'.join(path)} recorded {a} but recomputes to {b}")
        # the whole coverage result at the recorded final sampling step: both directions,
        # overhang, areas and perimeter
        cov_rec = m.get("coverage", {}).get("final", {}).get("final")
        cov_now = again.get("coverage", {}).get("final", {}).get("final")
        bad = _differs(pf.jsonable(cov_rec), pf.jsonable(cov_now))
        if bad:
            errors.append(f"{c['id']}: recorded coverage does not recompute: {bad}")
        # the restoration label, against the final geometry (a derived correction, never an edit)
        if case["solver"] == "new":
            nb = final_broken_limits(case, cdir)
            lab = rec["solver"].get("restoration", "")
            if nb is not None and nb > 0 and not lab.startswith("failed"):
                flags.append(f"LABEL {c['id']}: the record says restoration '{lab}', but the final geometry breaks "
                             f"{nb} solver limits (corrected label: failed ({nb} limits still broken))")
    src = json.loads((bundle / "source_sha256.json").read_text())
    stale = [rel for rel, h in src.items() if not (ROOT / rel).exists() or pf.sha256(ROOT / rel) != h]
    for rel in stale:
        warnings.append(f"stale source: {rel} has changed since this run")
    return dict(ok=not errors, errors=errors, warnings=warnings, flags=flags, stale_sources=stale)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out")
    g.add_argument("--verify")
    g.add_argument("--resume", help="finish an interrupted folder (no manifest yet) without re-solving its "
                                    "completed cases")
    g.add_argument("--run-case", help=argparse.SUPPRESS)
    ap.add_argument("--plan", default="comparison", choices=sorted(PLANS))
    ap.add_argument("--case-dir", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.run_case:
        run_case_child(a.plan, a.run_case, a.case_dir)
        return
    if a.out or a.resume:
        target = a.out or a.resume
        if not os.path.isabs(target):
            ap.error("the folder must be an absolute path")
        s = create(Path(target), resume=bool(a.resume), plan=a.plan)
        for c in s["cases"]:
            print(f"{c['id']:32s} {c['status']:10s} {str(c.get('stop', '')):22s} it={c.get('iterations', '-')!s:>4} "
                  f"wall={c.get('wall_s', '-')!s:>7}s original={'PASS' if c.get('original_passed') else 'FAIL'} "
                  f"failed={c.get('failed_gates')}")
        print(f"solves {s['solves_run']}, solve time {s['solve_wall_s']} s")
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
