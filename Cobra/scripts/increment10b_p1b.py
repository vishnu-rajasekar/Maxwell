#!/usr/bin/env python3
"""Increment 10b (P1b, INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md): hold every
side of the roof patch on its own fixed curve, and the blocking-limit rule.

    PY scripts/increment10b_p1b.py --out /absolute/new/folder
    PY scripts/increment10b_p1b.py --resume /absolute/folder
    PY scripts/increment10b_p1b.py --verify /absolute/folder

9 cases, each solved once in its own process. Every attempt is recorded
before launch; time is charged with a monotonic clock in the parent (the
child's setup, solve, export and original-gate judging), at most 900 s per
case and 8100 s in total across invocations. No retries: --resume reuses only
completed cases whose files still match their recorded hashes, records an
attempt that never finished as "interrupted" (charged the full 900 s cap,
since its end time is unknown) and never solves it again. The new end gates
(coverage, crossings, order, curve distance, the remeshes' length ratio) are
computed in the parent and not charged.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
import increment10_comparison as cmp  # noqa: E402
from facade_copilot.coverage import self_intersections  # noqa: E402
from facade_copilot.planarize.constrained import ConstrainedConfig, solve_constrained  # noqa: E402
from facade_copilot.planarize.tang_hybrid import grid_polylines  # noqa: E402
from facade_copilot.workflow.export import _write_obj  # noqa: E402

SOLVE_CAP_S = 900.0
TOTAL_CAP_S = 8100.0
SPLIT = 8                      # equal parts per seed edge on the side polylines
COVERED_MIN = 0.99
GAP_MAX_MM = 250.0
H_DIVISOR = 8                  # coverage gate sampling step: median seed edge / 8
ORDER_TOL_MM = 1e-3            # 1e-6 m
CURVE_TOL_MM = 1.0
RATIO_MAX = 1.5                # remeshes: the solver's edge-length ratio limit, now also a gate


def _case(cid, treatment, blocking, baseline, **params):
    return dict(id=cid, treatment=treatment, blocking=blocking, baseline=baseline, params=params)


PLAN = [
    _case("P1B_a_plain", "sides", False, "ROOF_outline_plain_new", circular=False),
    _case("P1B_a_circular", "sides", False, "ROOF_outline_circular_new", circular=True),
    _case("P1B_b_plain", "outline", True, "ROOF_outline_plain_new", circular=False),
    _case("P1B_b_circular", "outline", True, "ROOF_outline_circular_new", circular=True),
    _case("P1B_ab_plain", "sides", True, "ROOF_outline_plain_new", circular=False),
    _case("P1B_ab_circular", "sides", True, "ROOF_outline_circular_new", circular=True),
    _case("P1B_b_QR_uniform", "qr", True, "QR_uniform_new", tag="QR_uniform"),
    _case("P1B_b_QR_uniform_dense", "qr", True, "QR_uniform_dense_new", tag="QR_uniform_dense"),
    _case("P1B_b_QR_principal_g0_long", "qr", True, "QR_principal_g0_long_new", tag="QR_principal_g0_long"),
]
# small and fast (the P1 cylinder fixture), for tests of --verify
SYN_PLAN = [_case("SYN_sides_blocking", "syn_sides", True, None),
            _case("SYN_outline", "syn_outline", False, None)]
PLANS = {"p1b": PLAN, "synthetic": SYN_PLAN}
P1_FOLDER = ROOT / "runs/increment10_comparison_20261025a"


# --- the sides and their curves ----------------------------------------------------------------

def sides(ni, nj):
    """S0..S3 vertex ids in traversal order, and the four locked corners."""
    idx = np.arange(ni * nj).reshape(ni, nj)
    s = [idx[:, 0], idx[0, :], idx[-1, :], idx[:, -1]]
    corners = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
    return s, corners


def sliding(ni, nj):
    """The sliding vertices (corners removed) in solver order, and each one's side."""
    s, corners = sides(ni, nj)
    ids, side = [], []
    for k, ss in enumerate(s):
        keep = ss[~np.isin(ss, corners)]
        ids.append(keep)
        side.append(np.full(len(keep), k))
    return np.concatenate(ids), np.concatenate(side)


def side_polyline(ref, pts_mm):
    """A side curve: each seed edge split into SPLIT equal parts (endpoints once),
    each point moved to its nearest point on the reference (closest_uv, then
    evaluation), zero-length segments removed. Millimetres."""
    P = [pts_mm[k] + (j / SPLIT) * (pts_mm[k + 1] - pts_mm[k]) for k in range(len(pts_mm) - 1) for j in range(SPLIT)]
    P = np.array(P + [pts_mm[-1]])
    uv = ref.closest_uv(P)
    Q = ref(uv[:, 0], uv[:, 1])
    keep = np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 0]
    return Q[keep]


def poly_nearest(P, poly):
    """Nearest point of each P on a polyline: exact per segment; the smallest
    distance wins, equal distances go to the lower segment; the tangent is that
    segment's direction. Returns (points, tangents, arc-length positions)."""
    A, B = poly[:-1], poly[1:]
    D = B - A
    L = np.linalg.norm(D, axis=1)
    t = np.clip(np.einsum("psk,sk->ps", P[:, None, :] - A[None], D) / (L ** 2)[None], 0.0, 1.0)
    C = A[None] + t[..., None] * D[None]
    d = np.linalg.norm(C - P[:, None, :], axis=2)
    k = np.argmin(d, axis=1)                            # first minimum: lower segment index
    r = np.arange(len(P))
    cum = np.r_[0.0, np.cumsum(L)]
    return C[r, k], D[k] / L[k][:, None], cum[k] + t[r, k] * L[k]


def make_projector(edge0, polys, side_of):
    """outline_project for the solver: each sliding vertex (by its position in
    the list) goes to its own side's curve, never a nearer one. edge0 is the
    roof-edge projector (metres in, metres out); polys are millimetre polylines."""
    def proj(Pm):
        Po, To = np.empty_like(Pm), np.empty_like(Pm)
        m0 = side_of == 0
        if m0.any():
            Po[m0], To[m0] = edge0(Pm[m0])
        for k, poly in polys.items():
            m = side_of == k
            if m.any():
                C, T, _ = poly_nearest(Pm[m] * 1000.0, poly)
                Po[m], To[m] = C * 1e-3, T
        return Po, To
    return proj


# --- the gates added by P1b (computed in the parent, not charged) -----------------------------

def seed_h(V, F):
    """Median unique seed panel edge / H_DIVISOR (the coverage gate's sampling step)."""
    F = np.asarray(F, np.intp)
    E = np.unique(np.sort(np.stack([F, np.roll(F, -1, axis=1)], 2).reshape(-1, 2), axis=1), axis=0)
    return float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1))) / H_DIVISOR


def order_positions(case, V, ni, nj, ctx):
    """Each side's vertices (corners included) as positions along their own curve (mm)."""
    s, _ = sides(ni, nj)
    out = []
    for k, ss in enumerate(s):
        if k == 0:
            out.append(ctx["s0_position"](V[ss]))
        else:
            out.append(poly_nearest(V[ss], ctx["polys"][k])[2])
    return out


def end_gates(case, cdir, rec, ctx):
    V, Fl = pf.read_obj(Path(cdir) / "final.obj")
    Vs, _ = pf.read_obj(Path(cdir) / "seed.obj")
    Vr, Fr = pf.read_obj(Path(cdir) / "region.obj")
    F, Fr = np.array(Fl), np.array(Fr)
    h = seed_h(Vs, F)
    cov = pf.coverage_refinement(V, F, Vr, Fr, 4 * h, levels=3)
    fin = cov["final"]
    g = dict(coverage=bool(fin["covered_fraction"] >= COVERED_MIN and fin["gap_max"] <= GAP_MAX_MM),
             no_crossings=int(len(self_intersections(V, F))) == 0)
    vals = dict(h_mm=h, covered_fraction=fin["covered_fraction"], gap_max_mm=fin["gap_max"],
                crossings=int(len(self_intersections(V, F))))
    if case["treatment"] in ("sides", "syn_sides"):
        ni, nj = rec["grid"]
        pos = order_positions(case, V, ni, nj, ctx)
        steps = [float(np.diff(p).min()) for p in pos]
        ids, side_of = sliding(ni, nj)
        dist = np.empty(len(ids))
        for k in range(4):
            m = side_of == k
            if k == 0:
                dist[m] = ctx["s0_distance"](V[ids[m]])
            else:
                C, _, _ = poly_nearest(V[ids[m]], ctx["polys"][k])
                dist[m] = np.linalg.norm(C - V[ids[m]], axis=1)
        _, corners = sides(ni, nj)
        corner_dist = {}
        for k, ss in enumerate(sides(ni, nj)[0]):
            for c in (ss[0], ss[-1]):
                d = ctx["s0_distance"](V[[c]])[0] if k == 0 else \
                    float(np.linalg.norm(poly_nearest(V[[c]], ctx["polys"][k])[0][0] - V[c]))
                corner_dist[f"S{k}_{int(c)}"] = float(d)
        g.update(order=bool(min(steps) > ORDER_TOL_MM), curve_distance=bool(dist.max() <= CURVE_TOL_MM))
        vals.update(order_min_step_mm=min(steps), curve_distance_max_mm=float(dist.max()),
                    locked_corner_distance_mm=corner_dist)
    if case["treatment"] == "qr":
        g["length_ratio"] = bool(rec["original"]["measures"]["length_ratio_max"] <= RATIO_MAX)
        vals["length_ratio_max"] = rec["original"]["measures"]["length_ratio_max"]
    return dict(gates=g, values=vals, coverage=cov)


# --- context: the reference, the side curves and positions ------------------------------------

class CylRef:
    """The P1 fixture-2 cylinder as a 'reference' in millimetres, u = x, v = angle."""
    R = cmp.R_CYL * 1000.0

    def closest_uv(self, P):
        return np.c_[P[:, 0], np.arctan2(P[:, 1], P[:, 2])]

    def __call__(self, u, v):
        return np.c_[u, self.R * np.sin(v), self.R * np.cos(v)]


def context(case, seed_mm, ni, nj):
    """Everything the run and the checks need to place a vertex on its side."""
    fam = case["treatment"]
    if fam.startswith("syn"):
        ref = CylRef()
        edge0 = cmp._line_proj
        s0_pos = lambda P: P[:, 0].copy()                        # the theta = 0 ruling is the x axis
        s0_dist = lambda P: np.hypot(P[:, 1], P[:, 2] - CylRef.R)
    else:
        from increment07_tang_hybrid import roof_projectors
        ref = cmp._reference()
        edge0 = roof_projectors(ref)[1]
        (u0, u1), (v0, _) = ref.domain
        U = np.linspace(u0, u1, 20001)
        E = ref(U, np.full(len(U), v0))
        cum = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(E, axis=0), axis=1))]

        def s0_pos(P):
            Po, _ = edge0(P * 1e-3)
            return np.interp(ref.closest_uv(Po * 1e3)[:, 0], U, cum)

        def s0_dist(P):
            Po, _ = edge0(P * 1e-3)
            return np.linalg.norm(Po * 1e3 - P, axis=1)
    s, _ = sides(ni, nj)
    polys = {k: side_polyline(ref, seed_mm[s[k]]) for k in (1, 2, 3)}
    return dict(ref=ref, edge0=edge0, polys=polys, s0_position=s0_pos, s0_distance=s0_dist)


# --- the runs (each in its own process) -------------------------------------------------------

def run_roof(case, out):
    from increment07_tang_hybrid import grid_faces, roof_projectors
    circ, blk = case["params"]["circular"], case["blocking"]
    R, seed, ni, nj = cmp._roof_patch("outline")
    F, pls = grid_faces(ni, nj), grid_polylines(ni, nj)
    project_m, outline_m = roof_projectors(R)
    s, corners = sides(ni, nj)
    if case["treatment"] == "sides":
        ctx = context(case, seed, ni, nj)
        outline, side_of = sliding(ni, nj)
        oproj = make_projector(outline_m, ctx["polys"], side_of)
        pf.jdump(out / "curves.json", dict(polylines_mm={k: v for k, v in ctx["polys"].items()},
                                           sliding=outline, side_of=side_of, corners=corners))
    else:                                              # P1's outline held: roof edge only
        outline, oproj = s[0], outline_m
    cfg = ConstrainedConfig(**cmp.ROOF_LIMITS, circularity=circ, blocking_limit=blk)
    res, secs, stamps = cmp._timed(lambda pr: solve_constrained(seed * 1e-3, F, pls, project_m, cfg,
                                                                outline_ids=outline, outline_project=oproj,
                                                                fixed_ids=corners, progress=pr))
    _write_obj(out / "seed.obj", seed, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", res.V * 1e3, F, f"{case['id']} final (mm)")
    Pr, Fr = pf._grid_region_from_seed(R, seed, ni, nj)
    _write_obj(out / "region.obj", Pr, Fr, "seed footprint on the reference surface (mm)")
    m, g = cmp.judge_roof(out, [ni, nj], circ)
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload"),
                solver=_solver_record(res, secs, stamps), config=cmp._cfg(cfg), grid=[ni, nj],
                fixed_ids=corners.tolist(), outline_ids=np.asarray(outline).tolist())


def run_qr(case, out):
    cmp._solver_record = _solver_record           # the P1 runner, with this increment's step record
    try:
        return cmp.run_qr(dict(id=case["id"], solver="new", family="QR", params=dict(tag=case["params"]["tag"])),
                          out, extra_cfg=dict(blocking_limit=case["blocking"]))
    finally:
        cmp._solver_record = _P1_RECORD


def run_syn(case, out):
    V, Vs, F, corners, _, pls = cmp._cylinder()
    ni, nj = 6, 5
    seed = Vs * 1e3
    s, corners = sides(ni, nj)
    if case["treatment"] == "syn_sides":
        ctx = context(case, seed, ni, nj)
        outline, side_of = sliding(ni, nj)
        oproj = make_projector(cmp._line_proj, ctx["polys"], side_of)
        pf.jdump(out / "curves.json", dict(polylines_mm={k: v for k, v in ctx["polys"].items()},
                                           sliding=outline, side_of=side_of, corners=corners))
    else:
        outline, oproj = s[0], cmp._line_proj
    cfg = ConstrainedConfig(**cmp.SYN_CFG, blocking_limit=case["blocking"])
    res, secs, stamps = cmp._timed(lambda pr: solve_constrained(Vs, F, pls, cmp._cyl_proj, cfg, outline_ids=outline,
                                                                outline_project=oproj, fixed_ids=corners, progress=pr))
    _write_obj(out / "seed.obj", seed, F, f"{case['id']} seed (mm)")
    _write_obj(out / "final.obj", res.V * 1e3, F, f"{case['id']} final (mm)")
    Pr, Fr = _cyl_region()
    _write_obj(out / "region.obj", Pr, Fr, "the cylinder patch (mm)")
    m, g = cmp.judge_syn(out)
    return dict(original=dict(measures=m, gates=g, passed=all(g.values()), judged="after OBJ reload"),
                solver=_solver_record(res, secs, stamps), config=cmp._cfg(cfg), grid=[ni, nj],
                fixed_ids=corners.tolist(), outline_ids=np.asarray(outline).tolist())


def _cyl_region():
    """The P1 fixture-2 region (the same construction as increment10_comparison.run_syn)."""
    th = np.radians(np.linspace(0, 48, 49))
    xs = np.linspace(0, 5, 41)
    X, Th = np.meshgrid(xs, th, indexing="ij")
    Pr = np.c_[X.ravel(), cmp.R_CYL * np.sin(Th).ravel(), cmp.R_CYL * np.cos(Th).ravel()] * 1e3
    idx = np.arange(Pr.shape[0]).reshape(len(xs), len(th))
    Fr = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    return Pr, Fr


_P1_RECORD = cmp._solver_record
STEP_KEYS = ("step", "blocker", "t0", "w_used", "pending_add", "pending_remove", "carry", "step_length")


def _solver_record(res, secs, stamps):
    r = _P1_RECORD(res, secs, stamps)
    r.pop("last_step", None)                      # its per-step lists go to steps below instead
    steps = [{k: h.get(k) for k in STEP_KEYS} for h in res.history]
    r.update(blocking_events=[dict(step=h["step"], blocker=h["blocker"], t0=h["t0"]) for h in steps
                              if h["blocker"] is not None],
             blocking_rejected=res.blocking_rejected, restoration_episodes=res.restoration_episodes,
             steps=steps)
    return r


RUNNERS = dict(sides=run_roof, outline=run_roof, qr=run_qr, syn_sides=run_syn, syn_outline=run_syn)


def run_case_child(plan, case_id, case_dir):
    case = next(c for c in PLANS[plan] if c["id"] == case_id)
    _inputs_match_live(case_dir)
    rec = RUNNERS[case["treatment"]](case, Path(case_dir))
    rec.update(id=case_id, treatment=case["treatment"], blocking=case["blocking"], status="completed")
    pf.jdump(Path(case_dir) / "case.json", rec)


# --- settings expected for each case ---------------------------------------------------------

def expected_config(case):
    if case["treatment"].startswith("syn"):
        cfg = ConstrainedConfig(**cmp.SYN_CFG, blocking_limit=case["blocking"])
    else:
        cfg = ConstrainedConfig(**cmp.ROOF_LIMITS, circularity=bool(case["params"].get("circular", False)),
                                blocking_limit=case["blocking"])
    return pf.jsonable(cmp._cfg(cfg))


def _case_context(case, cdir):
    """The side curves and positions rebuilt from the saved seed (for the gates)."""
    if case["treatment"] not in ("sides", "syn_sides"):
        return None
    Vs, _ = pf.read_obj(Path(cdir) / "seed.obj")
    ni, nj = (6, 5) if case["treatment"].startswith("syn") else (13, 8)
    return context(case, Vs, ni, nj)


def _restoration_case(case):
    """The P1 helper's view of a case, to replay the solver limits at the final geometry."""
    if case["treatment"].startswith("syn"):
        return dict(id=case["id"], solver="new", family="SYN", params={})
    if case["treatment"] == "qr":
        return dict(id=case["id"], solver="new", family="QR", params=dict(tag=case["params"]["tag"]))
    return dict(id=case["id"], solver="new", family="ROOF", params=dict(treatment="outline",
                                                                       circular=case["params"]["circular"]))


# --- the geometry inputs, saved with the run ------------------------------------------------

RHINO = ROOT / "tests/rhino"
INPUTS = {"p1b": {"BaseSrf.3dm": RHINO / "BaseSrf.3dm",
                  "2026.05.14 EOC BBX Grid-shell arched right edge.3dm":
                      RHINO / "2026.05.14 EOC BBX Grid-shell arched right edge.3dm",
                  "quadremesh_recovered.json": ROOT / "runs/exploratory_2026-10-19/quadremesh_recovered.json"},
          "synthetic": {}}                         # the cylinder is built in code
P0_INPUTS = ROOT / "runs/increment09_preflight_20261025g/inputs"


def capture_inputs(bundle, files, attached_note=None):
    """Copy each input into bundle/inputs and record its SHA-256 and where it came from.
    attached_note: set when the copies are added to a folder after its run."""
    d = Path(bundle) / "inputs"
    d.mkdir(exist_ok=True)
    rec = dict(files={}, attached_after_run=attached_note is not None)
    if attached_note is not None:
        rec["note"] = attached_note
    for name, src in files.items():
        shutil.copyfile(src, d / name)
        rec["files"][name] = dict(sha256=pf.sha256(d / name), copied_from=str(Path(src).relative_to(ROOT)))
    pf.jdump(d / "inputs.json", rec)
    return rec


def check_inputs(bundle, plan):
    """Errors and warnings for the saved inputs: every planned input present, each copy
    matching its recorded hash, and the live file the run read (or reads now) the same."""
    errors, warnings = [], []
    want = INPUTS.get(plan, {})
    p = Path(bundle) / "inputs" / "inputs.json"
    if not p.exists():
        if want:
            errors.append("the geometry inputs were not saved with the run (no inputs/inputs.json)")
        return errors, warnings, None
    rec = json.loads(p.read_text())
    if set(rec["files"]) != set(want):
        errors.append(f"saved inputs {sorted(rec['files'])} differ from the plan's {sorted(want)}")
    for name, r in rec["files"].items():
        cp = Path(bundle) / "inputs" / name
        if not cp.exists() or pf.sha256(cp) != r["sha256"]:
            errors.append(f"input copy {name} is missing or differs from its recorded hash")
        elif name in want and (not want[name].exists() or pf.sha256(want[name]) != r["sha256"]):
            warnings.append(f"the live input {name} has changed since it was saved; checks use the saved copy")
    if rec.get("attached_after_run"):
        warnings.append(f"inputs attached after the run: {rec.get('note', '')}")
    return errors, warnings, Path(bundle) / "inputs"


def _inputs_match_live(case_dir):
    """Child guard: the files about to be read are the ones saved in the folder."""
    p = Path(case_dir).parent.parent / "inputs" / "inputs.json"
    if not p.exists():
        return
    for name, r in json.loads(p.read_text())["files"].items():
        live = ROOT / r["copied_from"]
        if pf.sha256(live) != r["sha256"]:
            raise SystemExit(f"input {name} changed after it was saved with this run")


def rebuild_seed(case, inputs):
    """The seed each case starts from, rebuilt from the saved inputs (mm)."""
    if case["treatment"].startswith("syn"):
        return cmp._cylinder()[1] * 1e3
    if case["treatment"] == "qr":
        d = json.loads((inputs / "quadremesh_recovered.json").read_text())["meshes"][case["params"]["tag"]]
        return np.array(d["V"], float)
    from increment07_tang_hybrid import roof_setup
    _, d, _, sub = roof_setup(cmp.PATCH["cells_i"], cmp.PATCH["cells_j"], rhino_dir=inputs)
    return d.V[sub].reshape(-1, 3)


# --- creating, resuming and checking the folder ----------------------------------------------

STATUSES = ("running", "completed", "timeout", "error", "interrupted")
INTERRUPTED_NOTE = "end time unknown: charged the full per-case cap (a conservative charge, not a measurement)"


def _attempts(bundle, required=True):
    """The attempt ledger. A missing or damaged ledger never counts as 'nothing attempted'."""
    p = Path(bundle) / "attempts.json"
    try:
        att = json.loads(p.read_text())
    except (OSError, ValueError):
        if required:
            raise SystemExit(f"the attempt ledger {p} is missing or unreadable: refusing to continue")
        return None
    if not isinstance(att, dict) or any(not isinstance(a, dict) or a.get("status") not in STATUSES
                                        or not _valid_charge(a.get("charged_s"))
                                        for a in att.values()):
        if required:
            raise SystemExit(f"the attempt ledger {p} is damaged: refusing to continue")
        return None
    return att


def _valid_charge(x):
    """A charge is a real, finite, nonnegative number of seconds (not a bool, not NaN)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and bool(np.isfinite(x)) and x >= 0


def _summary_entry(case, a, bundle):
    entry = dict(id=case["id"], treatment=case["treatment"], blocking=case["blocking"], baseline=case["baseline"],
                 status=a["status"] if a else "not attempted", charged_s=a["charged_s"] if a else 0.0)
    if a and a["status"] == "interrupted":
        entry["charge_note"] = INTERRUPTED_NOTE
    if entry["status"] == "completed":
        cdir = Path(bundle) / "cases" / case["id"]
        rec = json.loads((cdir / "case.json").read_text())
        eg = end_gates(case, cdir, rec, _case_context(case, cdir))
        entry.update(_record_fields(rec), end_gates=eg["gates"], end_values=eg["values"], coverage=eg["coverage"],
                     p1b_pass=bool(rec["original"]["passed"] and all(eg["gates"].values())),
                     final_broken_limits=cmp.final_broken_limits(_restoration_case(case), cdir))
    return entry


def _record_fields(rec):
    """The summary fields copied from a case record (checked again by --verify)."""
    return dict(stop=rec["solver"]["stop"], iterations=rec["solver"]["iterations"],
                solver_qualifying=rec["solver"]["qualifying"], original_passed=rec["original"]["passed"],
                original_failed=[k for k, v in rec["original"]["gates"].items() if not v],
                blocking_events=len(rec["solver"]["blocking_events"]))


def _complete(planned, attempts):
    """Every planned case has an outcome; an interrupted or never-attempted case leaves it incomplete."""
    return all(c["id"] in attempts and attempts[c["id"]]["status"] in ("completed", "timeout", "error")
               for c in planned)


def create(bundle: Path, plan="p1b", resume=False):
    if resume:
        if not bundle.exists() or (bundle / "manifest.json").exists():
            raise SystemExit(f"--resume needs an unfinished folder without a manifest: {bundle}")
        plan = json.loads((bundle / "plan.json").read_text())["plan"]
        attempts = _attempts(bundle)
        planned_ids = {c["id"] for c in PLANS[plan]}
        if set(attempts) - planned_ids:
            raise SystemExit("the attempt ledger names cases outside the plan: refusing to continue")
        orphans = sorted(p.name for p in (bundle / "cases").iterdir() if p.is_dir() and p.name not in attempts)
        if orphans:
            raise SystemExit(f"case folders without an attempt record {orphans}: the ledger is incomplete; "
                             "refusing to treat them as unattempted")
        if INPUTS[plan]:
            err, _, _ = check_inputs(bundle, plan)
            if err:
                raise SystemExit("; ".join(err))
    else:
        if bundle.exists():
            raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
        bundle.mkdir(parents=True)
        (bundle / "cases").mkdir()
        pf.jdump(bundle / "environment.json", pf.environment())
        src = {}
        for p in pf.source_files() + [ROOT / "scripts/increment10_comparison.py", ROOT / "scripts/increment10b_p1b.py"]:
            rel = p.relative_to(ROOT)
            (bundle / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, bundle / "source" / rel)
            src[str(rel)] = pf.sha256(p)
        pf.jdump(bundle / "source_sha256.json", src)
        if INPUTS[plan]:
            capture_inputs(bundle, INPUTS[plan])
        pf.jdump(bundle / "plan.json", dict(plan=plan, cases=PLANS[plan], solve_cap_s=SOLVE_CAP_S,
                                            total_cap_s=TOTAL_CAP_S, roof_limits=cmp.ROOF_LIMITS,
                                            gates=dict(covered_min=COVERED_MIN, gap_max_mm=GAP_MAX_MM,
                                                       h_divisor=H_DIVISOR, order_tol_mm=ORDER_TOL_MM,
                                                       curve_tol_mm=CURVE_TOL_MM, ratio_max=RATIO_MAX)))
        pf.jdump(bundle / "attempts.json", {})
        attempts = {}
    for case in PLANS[plan]:
        cid = case["id"]
        cdir = bundle / "cases" / cid
        a = attempts.get(cid)
        if a is not None:
            if a["status"] == "running":                  # the parent stopped before this case ended
                a.update(status="interrupted", charged_s=SOLVE_CAP_S, charge_note=INTERRUPTED_NOTE)
                pf.jdump(bundle / "attempts.json", attempts)
            elif a["status"] == "completed":
                files = a.get("files") or {}
                if not files or any(not (cdir / f).exists() or pf.sha256(cdir / f) != h for f, h in files.items()):
                    raise SystemExit(f"{cid}: completed files no longer match their recorded hashes")
            continue                                       # never solved again
        used = sum(x["charged_s"] for x in attempts.values())
        cap = min(SOLVE_CAP_S, TOTAL_CAP_S - used)
        if cap <= 0:
            continue                                       # left unattempted: the milestone is incomplete
        # the attempt is recorded before its folder exists, so a folder without a record means a damaged ledger
        attempts[cid] = dict(status="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"), charged_s=0.0)
        pf.jdump(bundle / "attempts.json", attempts)
        cdir.mkdir(parents=True)
        t0 = time.perf_counter()
        try:
            p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--run-case", cid, "--plan", plan,
                                "--case-dir", str(cdir)], capture_output=True, text=True, timeout=cap)
            (cdir / "log.txt").write_text(p.stdout + ("\n--- stderr ---\n" + p.stderr if p.stderr else ""))
            status = "completed" if p.returncode == 0 and (cdir / "case.json").exists() else "error"
        except subprocess.TimeoutExpired:
            status = "timeout"
        a = dict(status=status, started=attempts[cid]["started"], charged_s=round(time.perf_counter() - t0, 2))
        if status == "completed":
            a["files"] = {f.name: pf.sha256(f) for f in sorted(cdir.iterdir()) if f.is_file()}
        attempts[cid] = a
        pf.jdump(bundle / "attempts.json", attempts)
    # results: the original gates (from the child) and the new end gates (here, not charged)
    results = [_summary_entry(case, attempts.get(case["id"]), bundle) for case in PLANS[plan]]
    summary = dict(plan=plan, cases=results, charged_s=round(sum(x["charged_s"] for x in attempts.values()), 2),
                   complete=_complete(PLANS[plan], attempts))
    pf.jdump(bundle / "results.json", summary)
    manifest = {str(p.relative_to(bundle)): pf.sha256(p) for p in sorted(bundle.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts}
    pf.jdump(bundle / "manifest.json", dict(files=manifest, created_by="scripts/increment10b_p1b.py"))
    return summary


def attach_inputs(bundle: Path):
    """For a folder whose run did not save its inputs (the first P1b run): add checked
    copies beside it without touching the sealed run files or their manifest."""
    plan = json.loads((bundle / "plan.json").read_text())["plan"]
    if (bundle / "inputs" / "inputs.json").exists():
        raise SystemExit("this folder already has saved inputs")
    p0 = {f: pf.sha256(P0_INPUTS / f) for f in INPUTS[plan] if (P0_INPUTS / f).exists()}
    live = {f: pf.sha256(src) for f, src in INPUTS[plan].items()}
    if p0.keys() != live.keys() or p0 != live:
        raise SystemExit("the live inputs differ from the P0 copies: they cannot stand in for what the run read")
    note = (f"added {time.strftime('%Y-%m-%d')} after the run, which read the live files; each copy's "
            f"SHA-256 equals the accepted P0 input copy in {P0_INPUTS.relative_to(ROOT)} (P1b review R4)")
    return capture_inputs(bundle, INPUTS[plan], attached_note=note)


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
    attempts = _attempts(bundle, required=False)
    if attempts is None:
        return dict(ok=False, errors=["the attempt ledger is missing or damaged"], warnings=warnings, flags=flags)
    planned = PLANS.get(plan["plan"], [])
    if not pf._same(plan["cases"], planned) or plan["roof_limits"] != cmp.ROOF_LIMITS or res.get("plan") != plan["plan"]:
        errors.append("plan.json differs from this script's plan")
    if (plan["solve_cap_s"], plan["total_cap_s"]) != (SOLVE_CAP_S, TOTAL_CAP_S):
        errors.append("declared budgets differ from this script's budgets")
    if plan["gates"] != dict(covered_min=COVERED_MIN, gap_max_mm=GAP_MAX_MM, h_divisor=H_DIVISOR,
                             order_tol_mm=ORDER_TOL_MM, curve_tol_mm=CURVE_TOL_MM, ratio_max=RATIO_MAX):
        errors.append("declared gate thresholds differ from this script's")
    # the saved inputs; every later check reads the saved copies, not the live files
    e_in, w_in, inputs = check_inputs(bundle, plan["plan"])
    errors += e_in
    warnings += w_in
    saved_ref = None
    if inputs is not None and "BaseSrf.3dm" in INPUTS.get(plan["plan"], {}) and not e_in:
        from facade_copilot.explore.reference import NurbsReference
        saved_ref = cmp._REF.get("R")
        cmp._REF["R"] = NurbsReference.from_3dm(inputs / "BaseSrf.3dm")
    try:
        _verify_cases(bundle, planned, res, attempts, inputs if not e_in else None, errors, flags)
    finally:
        if saved_ref is not None or "R" in cmp._REF:
            cmp._REF.pop("R", None)
            if saved_ref is not None:
                cmp._REF["R"] = saved_ref
    src = json.loads((bundle / "source_sha256.json").read_text())
    stale = [rel for rel, h in src.items() if not (ROOT / rel).exists() or pf.sha256(ROOT / rel) != h]
    for rel in stale:
        warnings.append(f"stale source: {rel} has changed since this run")
    return dict(ok=not errors, errors=errors, warnings=warnings, flags=flags, stale_sources=stale)


def _verify_cases(bundle, planned, res, attempts, inputs, errors, flags):
    # the outcome list: exactly the planned cases, in order
    ids = [c["id"] for c in planned]
    if [c.get("id") for c in res.get("cases", [])] != ids:
        errors.append(f"results list {[c.get('id') for c in res.get('cases', [])]}, not the planned cases {ids}")
        return
    if set(attempts) - set(ids):
        errors.append("attempts recorded for cases outside the plan")
    # charges and statuses, cross-checked between the ledger, the summary and the case folders
    charges = [a["charged_s"] for a in attempts.values()]
    if not all(_valid_charge(x) for x in charges + [res.get("charged_s")] + [c.get("charged_s") for c in res["cases"]]):
        errors.append("a charge is negative or not a number")
        return
    total = float(sum(charges))
    if total > TOTAL_CAP_S + 5 or any(x > SOLVE_CAP_S + 5 for x in charges):
        errors.append("charged time exceeds the declared caps")
    if abs(total - res["charged_s"]) > 0.05:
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
        for k in ("treatment", "blocking", "baseline"):
            if c.get(k) != case[k]:
                errors.append(f"{case['id']}: results give {k}={c.get(k)}, the plan {case[k]}")
        if a is None:
            flags.append(f"UNATTEMPTED {case['id']}: the milestone is incomplete")
        elif want != "completed":
            flags.append(f"{want.upper()} {case['id']}")
        cdir = bundle / "cases" / case["id"]
        if want == "running":
            errors.append(f"{case['id']}: still marked running in a finished folder")
        if want != "completed":
            continue
        if not a.get("files") or not (cdir / "case.json").exists():
            errors.append(f"{case['id']}: completed without its file record or case.json")
            continue
        _verify_case(bundle, case, c, a, cdir, inputs, errors)


def _verify_case(bundle, case, c, a, cdir, inputs, errors):
    rec = json.loads((cdir / "case.json").read_text())
    if rec.get("status") != a["status"] or rec.get("id") != case["id"]:
        errors.append(f"{c['id']}: the case record says {rec.get('id')}/{rec.get('status')}, the ledger and results "
                      f"{case['id']}/{a['status']}")
    for f, h in a["files"].items():
        if not (cdir / f).exists() or pf.sha256(cdir / f) != h:
            errors.append(f"{c['id']}: {f} differs from its completion record")
    if pf.jsonable(_record_fields(rec)) != pf.jsonable({k: c.get(k) for k in _record_fields(rec)}):
        errors.append(f"{c['id']}: the summary disagrees with its case record")
    # the seed, rebuilt from the saved inputs
    Vs, Fs = pf.read_obj(cdir / "seed.obj")
    if inputs is not None or case["treatment"].startswith("syn"):
        S = rebuild_seed(case, inputs)
        if S.shape != Vs.shape or np.abs(S - Vs).max() > 1e-6 * max(1.0, float(np.abs(S).max())):
            errors.append(f"{c['id']}: the saved seed does not match the one rebuilt from the saved inputs")
    # settings
    got = dict(rec["config"])
    if not pf._same(pf.jsonable(got), expected_config(case)):
        errors.append(f"{c['id']}: settings differ from the frozen plan")
    budget = got.get("iters_main", 60) + got.get("iters_polish", 140)
    if not 0 <= rec["solver"]["iterations"] <= 200 or budget != 200:
        errors.append(f"{c['id']}: iterations or budget outside the frozen 200 steps")
    # the original gates and measures, recomputed
    if case["treatment"] == "qr":
        m2, g2 = cmp.judge_qr(cdir)
    elif case["treatment"].startswith("syn"):
        m2, g2 = cmp.judge_syn(cdir)
    else:
        m2, g2 = cmp.judge_roof(cdir, rec["grid"], case["params"]["circular"])
    if pf.jsonable(g2) != pf.jsonable(rec["original"]["gates"]):
        errors.append(f"{c['id']}: the original gates recompute differently")
    if bool(rec["original"]["passed"]) != all(g2.values()):
        errors.append(f"{c['id']}: the recorded original verdict disagrees with its gates")
    bad = cmp._differs(pf.jsonable(rec["original"]["measures"]), pf.jsonable(m2))
    if bad:
        errors.append(f"{c['id']}: recorded measures do not recompute: {bad[:3]}")
    # the sampling step, derived independently from the seed
    h = seed_h(Vs, Fs)
    levels = [lv["h"] for lv in c["coverage"]["levels"]]
    if len(levels) != 3 or not all(pf._close(a_, b_, rel=1e-12, abs_=0) for a_, b_ in zip(levels, [4 * h, 2 * h, h])):
        errors.append(f"{c['id']}: coverage sampled at {levels}, not h = median seed edge / {H_DIVISOR} = {h}")
    # the region and the side curves, rebuilt from their frozen constructions
    if case["treatment"] in ("sides", "outline"):
        Pr, _ = pf._grid_region_from_seed(cmp._reference(), Vs, 13, 8)
    elif case["treatment"] == "qr":
        Pr, _ = pf._nurbs_region(cmp._reference())
    else:
        Pr, _ = _cyl_region()
    Vr, _ = pf.read_obj(cdir / "region.obj")
    if Pr.shape != Vr.shape or np.abs(Pr - Vr).max() > 1e-6:
        errors.append(f"{c['id']}: the saved region does not match its construction")
    ctx = _case_context(case, cdir)
    if ctx is not None:
        saved = json.loads((cdir / "curves.json").read_text())
        ni, nj = rec["grid"]
        ids, side_of = sliding(ni, nj)
        for k in (1, 2, 3):
            if np.abs(np.array(saved["polylines_mm"][str(k)]) - ctx["polys"][k]).max() > 1e-6:
                errors.append(f"{c['id']}: side curve {k} does not match its construction")
        if saved["sliding"] != ids.tolist() or saved["side_of"] != side_of.tolist():
            errors.append(f"{c['id']}: the vertex-to-side assignment does not match")
    # the new end gates, recomputed
    eg = end_gates(case, cdir, rec, ctx)
    if pf.jsonable(eg["gates"]) != pf.jsonable(c["end_gates"]):
        errors.append(f"{c['id']}: the P1b gates recompute differently")
    bad = cmp._differs(pf.jsonable(c["end_values"]), pf.jsonable(eg["values"])) + \
        cmp._differs(pf.jsonable(c["coverage"]), pf.jsonable(eg["coverage"]))
    if bad:
        errors.append(f"{c['id']}: recorded P1b values do not recompute: {bad[:3]}")
    if c["p1b_pass"] != bool(rec["original"]["passed"] and all(eg["gates"].values())):
        errors.append(f"{c['id']}: the P1b verdict disagrees with its gates")
    # the restoration label against a fresh replay of the solver limits
    nb = cmp.final_broken_limits(_restoration_case(case), cdir)
    if nb != c.get("final_broken_limits"):
        errors.append(f"{c['id']}: final broken limits recorded {c.get('final_broken_limits')}, now {nb}")
    lab = rec["solver"].get("restoration", "")
    if nb is not None and nb > 0 and not lab.startswith("failed"):
        errors.append(f"{c['id']}: restoration label '{lab}' but the final geometry breaks {nb} limits")


def rescore_p1(p1_folder: Path) -> dict:
    """The matched P1 baselines under this increment's end gates (coverage and
    crossings; length ratio for the remeshes). Their recorded P1 verdicts are
    not changed: this only reads P1's folder."""
    out = {}
    for case in PLAN:
        if case["id"].startswith("P1B_a_") or case["baseline"] in out:
            continue                                   # each baseline once; (a) baselines equal (b)'s
        cdir = Path(p1_folder) / "cases" / case["baseline"]
        rec = json.loads((cdir / "case.json").read_text())
        view = dict(case, treatment="qr" if case["treatment"] == "qr" else "outline")
        eg = end_gates(view, cdir, rec, None)
        out[case["baseline"]] = dict(gates=eg["gates"], values=eg["values"], p1_original_passed=rec["original"]["passed"],
                                     final_sha256=pf.sha256(cdir / "final.obj"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out")
    g.add_argument("--resume")
    g.add_argument("--verify")
    g.add_argument("--attach-inputs", help="a finished folder whose run did not save its inputs: add checked copies")
    g.add_argument("--rescore-p1", help="a P1 comparison folder: print its baselines under the P1b end gates")
    g.add_argument("--run-case", help=argparse.SUPPRESS)
    ap.add_argument("--plan", default="p1b", choices=sorted(PLANS))
    ap.add_argument("--case-dir", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.run_case:
        run_case_child(a.plan, a.run_case, a.case_dir)
        return
    if a.attach_inputs:
        print(json.dumps(attach_inputs(Path(a.attach_inputs)), indent=1))
        return
    if a.rescore_p1:
        print(json.dumps(pf.jsonable(rescore_p1(Path(a.rescore_p1))), indent=1))
        return
    if a.out or a.resume:
        target = a.out or a.resume
        if not os.path.isabs(target):
            ap.error("the folder must be an absolute path")
        s = create(Path(target), plan=a.plan, resume=bool(a.resume))
        for c in s["cases"]:
            print(f"{c['id']:30s} {c['status']:12s} {str(c.get('stop', '')):20s} it={c.get('iterations', '-')!s:>4} "
                  f"charged={c['charged_s']:>7}s original={'PASS' if c.get('original_passed') else 'FAIL'} "
                  f"P1b={'PASS' if c.get('p1b_pass') else 'FAIL'} end={c.get('end_gates')} "
                  f"blocking={c.get('blocking_events')}")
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
