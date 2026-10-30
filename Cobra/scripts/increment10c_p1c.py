#!/usr/bin/env python3
"""Increment 10c (P1c, INCREMENT_10C_TEST_SURFACES.md): the frozen P1 solver on six
public test surfaces, five with a known flat-quad answer.

    PY scripts/increment10c_p1c.py --out /absolute/new/folder
    PY scripts/increment10c_p1c.py --resume /absolute/folder
    PY scripts/increment10c_p1c.py --verify /absolute/folder

24 cases (6 surfaces x 2 seeds x blocking off/on), each solved once in its own
process with a fixed 300 s timeout that earlier charges never shorten. Before
any solve, the known flat grid of every (k) case on T1-T5 is checked against
that case's own problem (a zero-step solve, the rows built from the disturbed
seed, and every gate after export); a failure stops the run. Every attempt is
recorded before launch; the parent charges each case its measured time. No
retries: --resume reuses completed cases whose files still match, records an
attempt that never finished as "interrupted" (charged 300 s) and never solves
it again. The added gates, labels and measures are computed in the parent and
not charged. Everything here is generated in code; no private inputs.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
import increment10_comparison as cmp  # noqa: E402
import increment10b_p1b as p1b  # noqa: E402
from facade_copilot import test_surfaces as ts  # noqa: E402
from facade_copilot.coverage import self_intersections  # noqa: E402
from facade_copilot.planarity import planarity_residuals, shape_state  # noqa: E402
from facade_copilot.planarize.constrained import (ConstrainedConfig, Problem, initial_normals,  # noqa: E402
                                                  solve_constrained)
from facade_copilot.planarize.tang_hybrid import fairness_measures, grid_polylines  # noqa: E402
from facade_copilot.workflow.export import _write_obj  # noqa: E402

SOLVE_CAP_S = 300.0            # every case's timeout, never shortened
ALLOWANCE_S = 330.0            # declared per-case charge allowance (timeout + overhead); more is flagged
SPLIT = 8
COVERED_MIN = 0.99
GAP_MAX_MM = 250.0
H_DIVISOR = 8
ORDER_TOL_MM = 1e-3
CURVE_TOL_MM = 1.0
FLAT_GATE = 1e-10
RATIO_MAX = 1.5
TURN_MAX_DEG = 20.0
ANGLE_MIN_DEG = 30.0
W_FAIR = 1.0
DIAG_DISCREPANCY = 1e-9        # diagonal distance above this on a valid panel passing the flatness gate is disclosed
LOCK_TOL_MM = 1e-9             # locked corners: the export is lossless, so they must come back unmoved
N = ts.N_SIDE + 1
F = ts.faces()
PLS = grid_polylines(N, N)


def _case(T, kind, blocking):
    return dict(id=f"{T}_{kind}_{'on' if blocking else 'off'}", surface=T, seed=kind, blocking=blocking)


PLAN = [_case(T, k, b) for T in ("T1", "T2", "T3", "T4", "T5", "T6") for k in ("k", "r") for b in (False, True)]
SYN_PLAN = [_case("T4", "k", False), _case("T4", "k", True)]      # small and fast, for the tests of --verify
PLANS = {"p1c": PLAN, "synthetic": SYN_PLAN}


def has_known_answer(case):
    return case["seed"] == "k" and ts.SURFACES[case["surface"]].known


# --- settings ------------------------------------------------------------------------------

def config(case, steps=True):
    """The frozen solver settings for a case (unrounded per-surface limits)."""
    L = ts.limits(ts.SURFACES[case["surface"]])
    extra = {} if steps else dict(iters_main=0, iters_polish=0)
    return ConstrainedConfig(w_fair=W_FAIR, angle_min_deg=ANGLE_MIN_DEG, length_ratio_max=RATIO_MAX,
                             turn_max_deg=TURN_MAX_DEG, circularity=False, blocking_limit=case["blocking"], **L, **extra)


def expected_config(case):
    return pf.jsonable(cmp._cfg(config(case)))


# --- sides, curves and the region ------------------------------------------------------------

def side_curve(s, pts):
    """P1b's side_polyline construction with this surface's projector (metres)."""
    P = [pts[k] + (j / SPLIT) * (pts[k + 1] - pts[k]) for k in range(len(pts) - 1) for j in range(SPLIT)]
    Q = s.project(np.array(P + [pts[-1]]))[0]
    keep = np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 0]
    return Q[keep]


def context(s, seed_m):
    """The four side curves (mm), the sliding assignment and the outline projector (metres in and out)."""
    sides, corners = p1b.sides(N, N)
    ids, side_of = p1b.sliding(N, N)
    polys = {k: side_curve(s, seed_m[sides[k]]) * 1e3 for k in range(4)}

    def edge0(Pm):                                     # S0 through its own curve, like the other sides
        C, T, _ = p1b.poly_nearest(Pm * 1e3, polys[0])
        return C * 1e-3, T
    oproj = p1b.make_projector(edge0, {k: polys[k] for k in (1, 2, 3)}, side_of)
    return dict(polys=polys, sides=sides, corners=corners, sliding=ids, side_of=side_of, oproj=oproj)


# --- the solver's own rows at a geometry (harness code; the solver is unchanged) ----------------

def rows_at(case, ref_seed, V):
    """Exact, outline and limit rows at V with fresh targets, from a Problem built exactly as the
    solve of `case` builds it from `ref_seed` (its reference normals, scales and outline ids)."""
    s, cfg = ts.SURFACES[case["surface"]], config(case)
    ctx = context(s, ref_seed)
    N0, flipped = initial_normals(ref_seed, F, s.project(ref_seed)[1][F].mean(axis=1))
    Fw = F[:, ::-1] if flipped else F
    if flipped:
        N0, _ = initial_normals(ref_seed, Fw, s.project(ref_seed)[1][Fw].mean(axis=1))
    pb = Problem(ref_seed, Fw, PLS, cfg, ctx["sliding"], nref=N0.copy())
    Nv, _ = initial_normals(V, Fw, N0)                 # V's own panel normals, on the seed's side
    x = np.concatenate([V.ravel(), Nv.ravel()])
    T, Ns = s.project(V)
    act = np.ones(len(V), bool)
    ps = s.project(pb.sample_points(V))
    smp = (ps[0], ps[1], np.ones(len(ps[0]), bool))
    Po, To = ctx["oproj"](V[pb.outline_ids])
    a = np.cross(To, Ns[pb.outline_ids])
    a /= np.linalg.norm(a, axis=1)[:, None]
    _, c = pb.eq(x, (Po, (a, Ns[pb.outline_ids])))
    _, g = pb.lim(x, (T, Ns, act), smp, Ns)
    core = float(np.abs(c[:pb.n_eq_core]).max())
    out = float(np.abs(c[pb.n_eq_core:]).max()) if len(c) > pb.n_eq_core else 0.0
    return dict(core=core, outline=out, min_limit=float(g.min()), broken=int((g < -cfg.limit_slack).sum()),
                ok=bool(core <= cfg.tol_feasible and out <= cfg.tol_feasible and g.min() >= -cfg.limit_slack),
                winding_flipped=bool(flipped))


# --- gates on reloaded geometry ----------------------------------------------------------------

class MeshError(ValueError):
    """A saved panel mesh without the frozen grid's faces or with non-finite vertices."""


def load_grid(path):
    """A saved seed or final OBJ (mm) in metres, refused unless its faces are exactly the frozen
    faces in order and its 121 vertices are finite."""
    V, Fl = pf.read_obj(path)
    Fa = np.array(Fl)
    if Fa.shape != F.shape or not np.array_equal(Fa, F):
        raise MeshError(f"{Path(path).name}: its faces differ from the frozen 10 x 10 grid")
    if V.shape != (N * N, 3) or not np.isfinite(V).all():
        raise MeshError(f"{Path(path).name}: expected {N * N} finite vertices")
    return V * 1e-3


def reference_normals(s, ref_seed):
    """The seed's panel normals as the solver builds them (validity is judged against these)."""
    return initial_normals(ref_seed, F, s.project(ref_seed)[1][F].mean(axis=1))[0]

def judge(case, V, ref_seed):
    """The original gates at V (metres), validity against ref_seed's reference normals."""
    s = ts.SURFACES[case["surface"]]
    L = ts.limits(s)
    ok, why = shape_state(V, F, reference_normals(s, ref_seed), L["edge_min"], ANGLE_MIN_DEG)
    E = ts.unique_edges(F)
    le = np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)
    fm = fairness_measures(V, PLS, normals=s.project(V)[1])
    m = dict(flatness=float(planarity_residuals(V, F)["norm_max"]), invalid=int((~ok).sum()), invalid_reasons=why,
             edge_min=float(le.min()), edge_max=float(le.max()), aspect_max=ts.panel_aspect(V, F),
             length_ratio_max=fm["length_ratio_max"], turn_within_surface_deg_max=fm["geodesic_turn_deg_max"],
             turn_3d_deg_max=fm["turn_deg_max"], departure_max=ts.departure(s, V, F))
    g = dict(flatness=m["flatness"] <= FLAT_GATE, valid=m["invalid"] == 0,
             edges=bool(L["edge_min"] <= m["edge_min"] and m["edge_max"] <= L["edge_max"]),
             aspect=m["aspect_max"] <= L["aspect_max"], length_ratio=m["length_ratio_max"] <= RATIO_MAX,
             turning=m["turn_within_surface_deg_max"] <= TURN_MAX_DEG, departure=m["departure_max"] <= L["departure_max"])
    return m, {k: bool(v) for k, v in g.items()}


_END_GATES = {}


def end_gates(case, V, ref_seed, Vr_mm, Fr):
    """Coverage, crossings, order and curve distance (P1b's, all four sides alike). Results are
    kept for identical inputs (keyed by a hash of every input array), so one process never
    measures the same geometry twice; any changed input is measured afresh."""
    key = hashlib.sha256(b"".join(np.ascontiguousarray(x, dtype=float).tobytes() for x in (V, ref_seed, Vr_mm, Fr))
                         + case["surface"].encode()).hexdigest()
    if key not in _END_GATES:
        _END_GATES[key] = _end_gates(case, V, ref_seed, Vr_mm, Fr)
    return copy.deepcopy(_END_GATES[key])


def _end_gates(case, V, ref_seed, Vr_mm, Fr):
    s = ts.SURFACES[case["surface"]]
    ctx = context(s, ref_seed)
    Vmm = V * 1e3
    h = p1b.seed_h(ref_seed * 1e3, F)
    cov = pf.coverage_refinement(Vmm, F, Vr_mm, Fr, 4 * h, levels=3)
    fin = cov["final"]
    nx = int(len(self_intersections(Vmm, F)))
    pos = [p1b.poly_nearest(Vmm[ss], ctx["polys"][k])[2] for k, ss in enumerate(ctx["sides"])]
    steps = [float(np.diff(p).min()) for p in pos]
    dist = np.empty(len(ctx["sliding"]))
    for k in range(4):
        m = ctx["side_of"] == k
        C, _, _ = p1b.poly_nearest(Vmm[ctx["sliding"][m]], ctx["polys"][k])
        dist[m] = np.linalg.norm(C - Vmm[ctx["sliding"][m]], axis=1)
    corner = {f"S{k}_{int(c)}": float(np.linalg.norm(p1b.poly_nearest(Vmm[[c]], ctx["polys"][k])[0][0] - Vmm[c]))
              for k, ss in enumerate(ctx["sides"]) for c in (ss[0], ss[-1])}
    moved = float(np.linalg.norm(V[ctx["corners"]] - ref_seed[ctx["corners"]], axis=1).max()) * 1e3
    g = dict(coverage=bool(fin["covered_fraction"] >= COVERED_MIN and fin["gap_max"] <= GAP_MAX_MM),
             no_crossings=nx == 0, order=bool(min(steps) > ORDER_TOL_MM), curve_distance=bool(dist.max() <= CURVE_TOL_MM),
             locked_corners=bool(moved <= LOCK_TOL_MM))
    vals = dict(h_mm=h, covered_fraction=fin["covered_fraction"], gap_max_mm=fin["gap_max"], crossings=nx,
                order_min_step_mm=min(steps), curve_distance_max_mm=float(dist.max()), locked_corner_distance_mm=corner,
                locked_corner_displacement_mm=moved)
    return dict(gates=g, values=vals, coverage=cov)


def measures(case, V, ref_seed):
    """Reported, not gated: per-panel diagonal distance with each panel's validity mark (against the
    seed's reference normals), the discrepancies on valid flat panels, distance to the known grid."""
    s = ts.SURFACES[case["surface"]]
    valid, _ = shape_state(V, F, reference_normals(s, ref_seed), ts.limits(s)["edge_min"], ANGLE_MIN_DEG)
    d = ts.diagonal_distance(V, F)
    flat = planarity_residuals(V, F)["norm"] <= FLAT_GATE
    out = dict(diagonal=[None if not np.isfinite(x) else float(x) for x in d],
               diagonal_max=None if not np.isfinite(d).any() else float(np.nanmax(d)),
               valid=[bool(x) for x in valid], invalid_panels=[int(i) for i in np.flatnonzero(~valid)],
               degenerate_panels=[int(i) for i in np.flatnonzero(~np.isfinite(d))],
               diagonal_discrepancies=[int(i) for i in np.flatnonzero(flat & valid & np.isfinite(d)
                                                                       & (np.nan_to_num(d) > DIAG_DISCREPANCY))])
    if has_known_answer(case):
        out["known_grid_distance_max_m"] = float(np.linalg.norm(V - ts.known_grid(ts.SURFACES[case["surface"]]), axis=1).max())
    return out


# --- the known-answer check (before any comparison solve) ---------------------------------------

def known_answer_check(case, workdir):
    """The exact flat grid against the case's own problem: zero-step solve, rows from the disturbed
    seed, and every gate after OBJ export and reload."""
    s = ts.SURFACES[case["surface"]]
    K, V0 = ts.known_grid(s), ts.seed(s, "k")
    ctx = context(s, V0)
    r0 = solve_constrained(K, F, PLS, s.project, config(case, steps=False), outline_ids=ctx["sliding"],
                           outline_project=ctx["oproj"], fixed_ids=ctx["corners"])
    rf = solve_constrained(K, F, PLS, s.project, config(case), outline_ids=ctx["sliding"],
                           outline_project=ctx["oproj"], fixed_ids=ctx["corners"])
    rows = rows_at(case, V0, K)
    d = Path(workdir)
    d.mkdir(parents=True, exist_ok=True)
    _write_obj(d / "exact.obj", K * 1e3, F, f"{case['id']} exact flat grid (mm)")
    Ve = load_grid(d / "exact.obj")
    Vr, Fr = ts.region(s, "k")
    m, g = judge(case, Ve, V0)
    eg = end_gates(case, Ve, V0, Vr * 1e3, Fr)
    rec = dict(zero_step=dict(qualifying=bool(r0.qualifying), iterations=int(r0.iterations)),
               full_config_at_start=dict(stop=rf.stop_reason, iterations=int(rf.iterations)),
               rows=rows, measures=m, gates=g, end_gates=eg["gates"], end_values=eg["values"])
    rec["passed"] = bool(r0.qualifying and rows["ok"] and all(g.values()) and all(eg["gates"].values()))
    return pf.jsonable(rec)


# --- the run (each case in its own process) -------------------------------------------------------

def run_case_child(plan, case_id, case_dir):
    case = next(c for c in PLANS[plan] if c["id"] == case_id)
    out = Path(case_dir)
    s = ts.SURFACES[case["surface"]]
    V0 = ts.seed(s, case["seed"])
    ctx = context(s, V0)
    cfg = config(case)
    res, secs, stamps = cmp._timed(lambda pr: solve_constrained(V0, F, PLS, s.project, cfg, outline_ids=ctx["sliding"],
                                                                outline_project=ctx["oproj"], fixed_ids=ctx["corners"],
                                                                progress=pr))
    _write_obj(out / "seed.obj", V0 * 1e3, F, f"{case_id} seed (mm)")
    _write_obj(out / "final.obj", res.V * 1e3, F, f"{case_id} final (mm)")
    Vr, Fr = ts.region(s, case["seed"])
    _write_obj(out / "region.obj", Vr * 1e3, Fr, "the seed's parameter outline on the surface (mm)")
    pf.jdump(out / "curves.json", dict(polylines_mm=ctx["polys"], sliding=ctx["sliding"], side_of=ctx["side_of"],
                                       corners=ctx["corners"]))
    m, g = judge(case, load_grid(out / "final.obj"), load_grid(out / "seed.obj"))
    rec = dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload"),
               solver=p1b._solver_record(res, secs, stamps), config=cmp._cfg(cfg), grid=[N, N],
               fixed_ids=ctx["corners"].tolist(), outline_ids=ctx["sliding"].tolist(),
               id=case_id, surface=case["surface"], seed=case["seed"], blocking=case["blocking"], status="completed")
    pf.jdump(out / "case.json", rec)


# --- summary, labels and the ledger -----------------------------------------------------------

STATUSES = p1b.STATUSES
INTERRUPTED_NOTE = "end time unknown: charged the full 300 s timeout (a conservative charge, not a measurement)"


def label(case, status, passes_all):
    if not has_known_answer(case):
        return None
    if status == "completed" and not passes_all:
        return "missed a verified feasible case"
    if status == "timeout":
        return "ran out of time on a verified feasible case"
    return None


def _record_fields(rec):
    return dict(stop=rec["solver"]["stop"], iterations=rec["solver"]["iterations"],
                solver_qualifying=rec["solver"]["qualifying"], original_passed=rec["original"]["passed"],
                original_failed=[k for k, v in rec["original"]["gates"].items() if not v],
                blocking_events=len(rec["solver"]["blocking_events"]))


def _summary_entry(case, a, bundle):
    status = a["status"] if a else "not attempted"
    entry = dict(id=case["id"], surface=case["surface"], seed=case["seed"], blocking=case["blocking"], status=status,
                 charged_s=a["charged_s"] if a else 0.0, cap_s=a.get("cap_s") if a else None)
    if a and status == "interrupted":
        entry["charge_note"] = INTERRUPTED_NOTE
    s = ts.SURFACES[case["surface"]]
    V0 = ts.seed(s, case["seed"])
    sm, sg = judge(case, V0, V0)
    entry["seed_values"] = dict(measures=sm, gates=sg, broken_limit_rows=rows_at(case, V0, V0)["broken"])
    passes_all = False
    if status == "completed":
        cdir = Path(bundle) / "cases" / case["id"]
        rec = json.loads((cdir / "case.json").read_text())
        Vf, Vs = load_grid(cdir / "final.obj"), load_grid(cdir / "seed.obj")
        Vr, Fr = pf.read_obj(cdir / "region.obj")
        eg = end_gates(case, Vf, Vs, Vr, np.array(Fr))
        passes_all = bool(rec["original"]["passed"] and all(eg["gates"].values()))
        fr = rows_at(case, Vs, Vf)
        # the solver's qualification, checked against the geometry: feasible rows at fresh targets,
        # flat to the gate, and the locked corners unmoved
        requal = bool(fr["ok"] and planarity_residuals(Vf, F)["norm_max"] <= FLAT_GATE and eg["gates"]["locked_corners"])
        entry.update(_record_fields(rec), end_gates=eg["gates"], end_values=eg["values"], coverage=eg["coverage"],
                     passes_all_gates=passes_all, final_broken_limits=fr["broken"], solver_qualifying_recheck=requal,
                     measures=measures(case, Vf, Vs))
    entry["label"] = label(case, status, passes_all)
    return pf.jsonable(entry)


def _interrupted_accounting(attempts):
    """Interrupted attempts must carry the full conservative charge and its note."""
    return [f"{cid}: interrupted but charged {a['charged_s']} s" + ("" if a.get("charge_note") == INTERRUPTED_NOTE
                                                                  else " without the conservative-charge note")
            for cid, a in attempts.items() if a.get("status") == "interrupted"
            and (a["charged_s"] != SOLVE_CAP_S or a.get("charge_note") != INTERRUPTED_NOTE)]


def _complete(planned, attempts):
    return all(c["id"] in attempts and attempts[c["id"]]["status"] in ("completed", "timeout", "error") for c in planned)


def _plan_record(plan):
    return pf.jsonable(dict(plan=plan, cases=PLANS[plan], solve_cap_s=SOLVE_CAP_S, allowance_s=ALLOWANCE_S,
                            limits={T: ts.limits(ts.SURFACES[T]) for T in sorted({c["surface"] for c in PLANS[plan]})},
                            gates=_gate_constants()))


def _gate_constants():
    return dict(covered_min=COVERED_MIN, gap_max_mm=GAP_MAX_MM, h_divisor=H_DIVISOR, order_tol_mm=ORDER_TOL_MM,
                curve_tol_mm=CURVE_TOL_MM, flat_gate=FLAT_GATE, ratio_max=RATIO_MAX, turn_max_deg=TURN_MAX_DEG,
                angle_min_deg=ANGLE_MIN_DEG, w_fair=W_FAIR, diag_discrepancy=DIAG_DISCREPANCY)


def create(bundle: Path, plan="p1c", resume=False):
    if resume:
        if not bundle.exists() or (bundle / "manifest.json").exists():
            raise SystemExit(f"--resume needs an unfinished folder without a manifest: {bundle}")
        plan = json.loads((bundle / "plan.json").read_text())["plan"]
        attempts = p1b._attempts(bundle)
        if set(attempts) - {c["id"] for c in PLANS[plan]}:
            raise SystemExit("the attempt ledger names cases outside the plan: refusing to continue")
        orphans = sorted(p.name for p in (bundle / "cases").iterdir() if p.is_dir() and p.name not in attempts)
        if orphans:
            raise SystemExit(f"case folders without an attempt record {orphans}: the ledger is incomplete; "
                             "refusing to treat them as unattempted")
        bad = _interrupted_accounting(attempts)
        if bad:
            raise SystemExit(f"the attempt ledger is damaged ({'; '.join(bad)}): refusing to continue")
        ka = json.loads((bundle / "known_answer.json").read_text())
        if not all(r["passed"] for r in ka.values()):
            raise SystemExit("this folder's known-answer check failed: the setup is unfair; no solve is run")
    else:
        if bundle.exists():
            raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
        bundle.mkdir(parents=True)
        (bundle / "cases").mkdir()
        pf.jdump(bundle / "environment.json", pf.environment())
        src = {}
        for p in pf.source_files() + [ROOT / f"scripts/{n}" for n in
                                      ("increment10_comparison.py", "increment10b_p1b.py", "increment10c_p1c.py")]:
            rel = p.relative_to(ROOT)
            (bundle / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, bundle / "source" / rel)
            src[str(rel)] = pf.sha256(p)
        pf.jdump(bundle / "source_sha256.json", src)
        pf.jdump(bundle / "plan.json", _plan_record(plan))
        # the known answers first: a failure means the setup is unfair, and nothing is solved
        ka = {c["id"]: known_answer_check(c, bundle / "known_answer" / c["id"]) for c in PLANS[plan] if has_known_answer(c)}
        pf.jdump(bundle / "known_answer.json", ka)
        pf.jdump(bundle / "attempts.json", {})
        attempts = {}
        if not all(r["passed"] for r in ka.values()):
            failed = [k for k, r in ka.items() if not r["passed"]]
            _seal(bundle, plan, attempts, note=f"known-answer check failed for {failed}: setup unfair; no solve run")
            raise SystemExit(f"known-answer check failed for {failed}: the setup is unfair; no solve was run")
    for case in PLANS[plan]:
        cid = case["id"]
        cdir = bundle / "cases" / cid
        a = attempts.get(cid)
        if a is not None:
            if a["status"] == "running":
                a.update(status="interrupted", charged_s=SOLVE_CAP_S, charge_note=INTERRUPTED_NOTE)
                pf.jdump(bundle / "attempts.json", attempts)
            elif a["status"] == "completed":
                files = a.get("files") or {}
                if not files or any(not (cdir / f).exists() or pf.sha256(cdir / f) != h for f, h in files.items()):
                    raise SystemExit(f"{cid}: completed files no longer match their recorded hashes")
            continue                                       # never solved again
        attempts[cid] = dict(status="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"), charged_s=0.0,
                             cap_s=SOLVE_CAP_S)
        pf.jdump(bundle / "attempts.json", attempts)
        cdir.mkdir(parents=True)
        t0 = time.perf_counter()
        try:
            p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--run-case", cid, "--plan", plan,
                                "--case-dir", str(cdir)], capture_output=True, text=True, timeout=SOLVE_CAP_S)
            (cdir / "log.txt").write_text(p.stdout + ("\n--- stderr ---\n" + p.stderr if p.stderr else ""))
            status = "completed" if p.returncode == 0 and (cdir / "case.json").exists() else "error"
        except subprocess.TimeoutExpired:
            status = "timeout"
        a = dict(status=status, started=attempts[cid]["started"], charged_s=round(time.perf_counter() - t0, 2),
                 cap_s=SOLVE_CAP_S)
        if status == "completed":
            a["files"] = {f.name: pf.sha256(f) for f in sorted(cdir.iterdir()) if f.is_file()}
        attempts[cid] = a
        pf.jdump(bundle / "attempts.json", attempts)
    return _seal(bundle, plan, attempts)


def _seal(bundle, plan, attempts, note=None):
    results = [_summary_entry(case, attempts.get(case["id"]), bundle) for case in PLANS[plan]]
    summary = dict(plan=plan, cases=results, charged_s=round(sum(x["charged_s"] for x in attempts.values()), 2),
                   complete=_complete(PLANS[plan], attempts))
    if note:
        summary["note"] = note
    pf.jdump(bundle / "results.json", summary)
    manifest = {str(p.relative_to(bundle)): pf.sha256(p) for p in sorted(bundle.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts}
    pf.jdump(bundle / "manifest.json", dict(files=manifest, created_by="scripts/increment10c_p1c.py"))
    return summary


# --- checking a finished folder ------------------------------------------------------------------

def verify(bundle: Path) -> dict:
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
    attempts = p1b._attempts(bundle, required=False)
    if attempts is None:
        return dict(ok=False, errors=["the attempt ledger is missing or damaged"], warnings=warnings, flags=flags)
    name = plan.get("plan")
    planned = PLANS.get(name, [])
    if name not in PLANS or pf.jsonable(plan) != _plan_record(name):
        errors.append("plan.json (cases, budget, limits or gate constants) differs from this script's plan")
    if res.get("plan") != name:
        errors.append("results.json names a different plan")
    # the known answers, recomputed
    ka = json.loads((bundle / "known_answer.json").read_text())
    want_ids = [c["id"] for c in planned if has_known_answer(c)]
    if sorted(ka) != sorted(want_ids):
        errors.append(f"known-answer checks recorded for {sorted(ka)}, expected {sorted(want_ids)}")
    with tempfile.TemporaryDirectory() as tmp:
        for c in planned:
            if c["id"] not in ka:
                continue
            now = known_answer_check(c, Path(tmp) / c["id"])
            bad = cmp._differs(ka[c["id"]], now)
            if bad:
                errors.append(f"{c['id']}: the known-answer check recomputes differently: {bad[:3]}")
            if not now["passed"]:
                errors.append(f"{c['id']}: the known answer fails its own case: the setup is unfair")
    if ka and not all(r["passed"] for r in ka.values()) and any(a["status"] != "running" for a in attempts.values()):
        errors.append("solves were run although a known-answer check failed")
    _verify_cases(bundle, planned, res, attempts, errors, flags)
    src = json.loads((bundle / "source_sha256.json").read_text())
    stale = [rel for rel, h in src.items() if not (ROOT / rel).exists() or pf.sha256(ROOT / rel) != h]
    warnings += [f"stale source: {rel} has changed since this run" for rel in stale]
    return dict(ok=not errors, errors=errors, warnings=warnings, flags=flags, stale_sources=stale)


def _verify_cases(bundle, planned, res, attempts, errors, flags):
    ids = [c["id"] for c in planned]
    if [c.get("id") for c in res.get("cases", [])] != ids:
        errors.append(f"results list {[c.get('id') for c in res.get('cases', [])]}, not the planned cases {ids}")
        return
    if set(attempts) - set(ids):
        errors.append("attempts recorded for cases outside the plan")
    charges = [a["charged_s"] for a in attempts.values()]
    if not all(p1b._valid_charge(x) for x in charges + [res.get("charged_s")] + [c.get("charged_s") for c in res["cases"]]):
        errors.append("a charge is negative or not a number")
        return
    if any(a.get("cap_s") != SOLVE_CAP_S for a in attempts.values()):
        errors.append(f"an attempt was launched with a timeout other than the fixed {SOLVE_CAP_S} s")
    errors += _interrupted_accounting(attempts)
    for cid, a in attempts.items():
        if a["charged_s"] > ALLOWANCE_S:
            flags.append(f"OVER ALLOWANCE {cid}: charged {a['charged_s']} s > {ALLOWANCE_S} s")
    if abs(float(sum(charges)) - res["charged_s"]) > 0.05:
        errors.append("results.json and attempts.json disagree on the charge")
    if res.get("complete") != _complete(planned, attempts):
        errors.append(f"results say complete={res.get('complete')}, but the ledger gives {_complete(planned, attempts)}")
    for case, c in zip(planned, res["cases"]):
        a = attempts.get(case["id"])
        want = a["status"] if a else "not attempted"
        if c["status"] != want:
            errors.append(f"{case['id']}: results say {c['status']}, the ledger {want}")
            continue
        if c["charged_s"] != (a["charged_s"] if a else 0.0):
            errors.append(f"{case['id']}: results charge {c['charged_s']} s, the ledger {a['charged_s'] if a else 0.0} s")
        for k in ("surface", "seed", "blocking"):
            if c.get(k) != case[k]:
                errors.append(f"{case['id']}: results give {k}={c.get(k)}, the plan {case[k]}")
        if a is None:
            flags.append(f"UNATTEMPTED {case['id']}: the milestone is incomplete")
        elif want != "completed":
            flags.append(f"{want.upper()} {case['id']}")
        if want == "running":
            errors.append(f"{case['id']}: still marked running in a finished folder")
        if want == "interrupted" and c.get("charge_note") != INTERRUPTED_NOTE:
            errors.append(f"{case['id']}: interrupted without the conservative-charge note in the results")
        if want != "completed":
            if c.get("label") != label(case, want, False):
                errors.append(f"{case['id']}: label {c.get('label')!r}, expected {label(case, want, False)!r}")
            continue
        cdir = bundle / "cases" / case["id"]
        if not a.get("files") or not (cdir / "case.json").exists():
            errors.append(f"{case['id']}: completed without its file record or case.json")
            continue
        _verify_case(bundle, case, c, a, cdir, errors)


def _verify_case(bundle, case, c, a, cdir, errors):
    cid = case["id"]
    rec = json.loads((cdir / "case.json").read_text())
    if rec.get("status") != a["status"] or rec.get("id") != cid:
        errors.append(f"{cid}: the case record says {rec.get('id')}/{rec.get('status')}, the ledger {cid}/{a['status']}")
    for f, h in a["files"].items():
        if not (cdir / f).exists() or pf.sha256(cdir / f) != h:
            errors.append(f"{cid}: {f} differs from its completion record")
    if pf.jsonable(_record_fields(rec)) != pf.jsonable({k: c.get(k) for k in _record_fields(rec)}):
        errors.append(f"{cid}: the summary disagrees with its case record")
    s = ts.SURFACES[case["surface"]]
    try:
        Vs, Vf = load_grid(cdir / "seed.obj"), load_grid(cdir / "final.obj")
    except MeshError as e:
        errors.append(f"{cid}: {e}")
        return
    if np.abs(ts.seed(s, case["seed"]) - Vs).max() * 1e3 > 1e-6:
        errors.append(f"{cid}: the saved seed does not match the one rebuilt from code")
    ctx = context(s, Vs)
    if rec.get("fixed_ids") != ctx["corners"].tolist() or rec.get("outline_ids") != ctx["sliding"].tolist():
        errors.append(f"{cid}: the recorded locked or sliding vertices differ from their construction")
    moved = float(np.linalg.norm(Vf[ctx["corners"]] - Vs[ctx["corners"]], axis=1).max()) * 1e3
    if moved > LOCK_TOL_MM:
        errors.append(f"{cid}: a locked corner moved {moved:.3g} mm from the seed; the solver cannot produce that")
    if not pf._same(pf.jsonable(dict(rec["config"])), expected_config(case)):
        errors.append(f"{cid}: settings differ from the frozen plan")
    if not 0 <= rec["solver"]["iterations"] <= 200:
        errors.append(f"{cid}: iterations outside the frozen 200 steps")
    m2, g2 = judge(case, Vf, Vs)
    if pf.jsonable(g2) != pf.jsonable(rec["original"]["gates"]) or bool(rec["original"]["passed"]) != all(g2.values()):
        errors.append(f"{cid}: the original gates or verdict recompute differently")
    bad = cmp._differs(pf.jsonable(rec["original"]["measures"]), pf.jsonable(m2))
    if bad:
        errors.append(f"{cid}: recorded measures do not recompute: {bad[:3]}")
    Pr, Fr = ts.region(s, case["seed"])
    Vr, Fr_saved = pf.read_obj(cdir / "region.obj")
    if Pr.shape != Vr.shape or np.abs(Pr * 1e3 - Vr).max() > 1e-6 or not np.array_equal(np.array(Fr_saved), Fr):
        errors.append(f"{cid}: the saved region does not match its construction")
    saved = json.loads((cdir / "curves.json").read_text())
    for k in range(4):
        if np.abs(np.array(saved["polylines_mm"][str(k)]) - ctx["polys"][k]).max() > 1e-6:
            errors.append(f"{cid}: side curve {k} does not match its construction")
    if saved["sliding"] != ctx["sliding"].tolist() or saved["side_of"] != ctx["side_of"].tolist() \
            or saved["corners"] != ctx["corners"].tolist():
        errors.append(f"{cid}: the vertex-to-side assignment or the locked corners do not match")
    now = _summary_entry(case, a, bundle)
    for k in ("end_gates", "end_values", "coverage", "passes_all_gates", "final_broken_limits", "measures", "label",
              "seed_values", "solver_qualifying_recheck"):
        bad = cmp._differs(pf.jsonable(c.get(k)), pf.jsonable(now.get(k)))
        if bad:
            errors.append(f"{cid}: recorded {k} does not recompute: {bad[:3]}")
    if rec["solver"]["qualifying"] and not now["solver_qualifying_recheck"]:
        errors.append(f"{cid}: the record says solver-qualifying, but the geometry is not (flatness, fresh-target "
                      "rows or locked corners)")
    elif now["solver_qualifying_recheck"] and not rec["solver"]["qualifying"]:
        errors.append(f"{cid}: the record says not solver-qualifying, but the returned geometry qualifies")
    lab = rec["solver"].get("restoration", "")
    if now["final_broken_limits"] > 0 and not lab.startswith("failed"):
        errors.append(f"{cid}: restoration label '{lab}' but the final geometry breaks {now['final_broken_limits']} limits")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out")
    g.add_argument("--resume")
    g.add_argument("--verify")
    g.add_argument("--run-case", help=argparse.SUPPRESS)
    ap.add_argument("--plan", default="p1c", choices=sorted(PLANS))
    ap.add_argument("--case-dir", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.run_case:
        run_case_child(a.plan, a.run_case, a.case_dir)
        return
    if a.out or a.resume:
        target = a.out or a.resume
        if not os.path.isabs(target):
            ap.error("the folder must be an absolute path")
        s = create(Path(target), plan=a.plan, resume=bool(a.resume))
        for c in s["cases"]:
            print(f"{c['id']:10s} {c['status']:10s} {str(c.get('stop', '')):20s} it={c.get('iterations', '-')!s:>4} "
                  f"charged={c['charged_s']:>7}s solver-qualifying={c.get('solver_qualifying')} "
                  f"all-gates={c.get('passes_all_gates')} failed={c.get('original_failed')} "
                  f"end={c.get('end_gates')} label={c.get('label')}")
        print(f"charged {s['charged_s']} s; complete: {s['complete']}")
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
