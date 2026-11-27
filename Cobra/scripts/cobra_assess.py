#!/usr/bin/env python3
"""Can the designer keep this quad grid? The supervised supplied-grid command (Increment 16, part 2).

    PY scripts/cobra_assess.py --surface S.3dm --grid GRID.obj --units m|mm|cm --cap 0.02h --fit 0.15h \
        --edge-min 0.25h --angle-min 20 --flatness 1e-10 --perimeter fixed|free --out /absolute/new/folder

Both entry points (the blind run and the Rhino script) use this command. It reads exactly one untrimmed NURBS
surface (`.3dm`, model units equal to --units) and the exact grid record (strict OBJ, quads only); validates
the input rule; runs Cobra's assessment in a supervised process (the solve timer of 300 s from the solve-start
marker, a 2 s save margin, a 360 s launch watchdog, atomic checkpoints, the run lock inherited by the process,
the completion marker written after publication, rebuild from the checkpoint); then the independent certificate,
the surface match and, on the approved dome, the independent check in its own supervised process (600 s); then
the state from INCREMENT_16_SUPPLIED_GRID_DEMO.md's table. Lengths are given as a multiple of h ("0.02h") or in
the declared units. The solver works in metres (Cobra's tolerances are absolute lengths in metres): coordinates
are divided by the unit scale before the solve and multiplied back after, and the fixed vertices' stored bits are
restored from the input. Outputs: report.json, result.obj (the exact record, declared units), result.3dm (display).
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment15_torus as r15  # noqa: E402  (helpers only: hashes, atomic writes, the run lock, environment)
import increment15_verify as vf  # noqa: E402
import increment16_verify as dv  # noqa: E402

VERSION = "cobra-assess-1"
SOLVE_LIMIT_S, SAVE_MARGIN_S, KILL_S = 300.0, 2.0, 360.0
CHECK_LIMIT_S, CHECK_KILL_S = 600.0, 660.0
POLL_S = 0.01
UNITS = dict(m=1.0, cm=100.0, mm=1000.0)          # declared units per metre


class Refused(SystemExit):
    """The command will not run on this input; nothing was written."""


# --- small helpers ------------------------------------------------------------------------------------

def write_obj(path, V, F, title, units):
    with open(path, "w") as fh:
        fh.write(f"# {title}\n# units: {units}; coordinates printed with %.17g\n")
        for p in V:
            fh.write("v " + " ".join(format(float(c), ".17g") for c in p) + "\n")
        for f in F:
            fh.write("f " + " ".join(str(int(k) + 1) for k in f) + "\n")


def write_obj_atomic(path, V, F, title, units):
    tmp = Path(str(path) + ".partial")
    write_obj(tmp, V, F, title, units)
    os.replace(tmp, path)


def jwrite(path, obj):
    r15.write_atomic(Path(path), (json.dumps(obj, indent=1, sort_keys=True, default=r15._conv) + "\n").encode())


def parse_length(text, h, what):
    t = str(text).strip()
    try:
        x = float(t[:-1]) * h if t.endswith("h") else float(t)
    except ValueError:
        raise Refused(f"{what}: {text!r} is not a length (a number in the declared units, or a multiple of h such as 0.02h)")
    if not (math.isfinite(x) and x > 0):
        raise Refused(f"{what}: must be a finite positive length, got {text!r}")
    return x


def reference_from(data, scale):
    """Cobra's NurbsReference from the one loader's data, in metres (control points divided by the unit scale)."""
    from facade_copilot.explore.reference import NurbsReference
    H = data["H"]
    W = H[..., 3] if data["rational"] else None
    C = (H[..., :3] / H[..., 3:] if data["rational"] else H[..., :3]) / scale
    ku, kv = data["knots"]
    return NurbsReference(C, [ku[0]] + list(ku) + [ku[-1]], [kv[0]] + list(kv) + [kv[-1]], data["degrees"][0],
                          data["degrees"][1], source="cobra_assess", weights=W)


def raw_side(ref, V_m, F):
    """+1 / -1 if every exported triangle of the grid has its normal on the raw S_u x S_v side / the other side
    at its centroid's closest point; 0 if they disagree."""
    T = V_m[vf.triangles(F)]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    N = ref.closest_points(T.mean(axis=1))["normals"]
    d = np.einsum("ij,ij->i", n, N)
    return 1 if (d > 0).all() else (-1 if (d < 0).all() else 0)


def projector(ref, side):
    def project(P):
        pts, N = ref.project(P)
        return pts, side * N
    return project


# --- preparing a run (parent) ------------------------------------------------------------------------

def prepare(args):
    """Validate everything and return the request: refused inputs raise Refused before anything is written."""
    from facade_copilot.explore.reference import ProjectionError
    if args.units not in UNITS:
        raise Refused(f"--units must be one of {sorted(UNITS)}")
    s = UNITS[args.units]
    try:
        data = dv.read_nurbs(args.surface)
    except dv.RecordError as e:
        raise Refused(str(e))
    if data["units"] != args.units:
        raise Refused(f"the surface file's model units are {data['units']!r}, but --units is {args.units!r}")
    try:
        V0, F = dv.read_obj_strict(args.grid)
    except (dv.RecordError, OSError) as e:
        raise Refused(str(e))
    topo = dv.topology_open(F)
    if not topo["passed"]:
        raise Refused(f"the grid is not a single open disc of quads: {topo}")
    h = vf.median_edge(V0, F)
    if not (math.isfinite(h) and h > 0):
        raise Refused("the grid's median edge length is not positive")
    try:
        angle = float(args.angle_min)
        eps = float(args.flatness)
    except ValueError:
        raise Refused("--angle-min and --flatness must be numbers")
    lim = dict(cap=parse_length(args.cap, h, "--cap"), fit=parse_length(args.fit, h, "--fit"),
               edge_min=parse_length(args.edge_min, h, "--edge-min"), angle_min_deg=angle, flat_eps=eps,
               guard=1e-8 * h)
    vlim = dv.Limits(cap_ratio=lim["cap"] / h, fit_ratio=lim["fit"] / h, edge_min_ratio=lim["edge_min"] / h,
                     angle_min=angle, eps_flat=eps, fixed_perimeter=args.perimeter == "fixed")
    if vlim.problems():
        raise Refused("; ".join(vlim.problems()))
    ref = reference_from(data, s)
    why = ref.unsupported()
    if why:
        raise Refused("the surface is not supported in this increment: " + "; ".join(why))
    try:
        side = raw_side(ref, V0 / s, F)
    except ProjectionError as e:
        raise Refused(f"the grid could not be projected onto the surface: {e}")
    if side == 0:
        raise Refused("the grid's panels do not all face the same side of the surface")
    panels = dv.panels(V0, F, h, vlim, outputs=False)
    if not panels["convex_passed"]:
        raise Refused(f"the grid has non-convex or degenerate panels: {panels['nonconvex_or_degenerate_faces'][:20]}")
    contacts = vf.contacts(V0, F, h)
    if not contacts["passed"]:
        raise Refused(f"the grid's panels touch or cross: {contacts['face_pairs'][:10]}")
    fixed = dv.boundary_vertices(F).tolist() if args.perimeter == "fixed" else []
    return dict(version=VERSION, units=args.units, scale=s, h=h, limits=lim, limits_ratio=vars(vlim) | {},
                perimeter=args.perimeter, fixed_ids=fixed, side=side, input_breaches=dict(
                    angle_faces=panels["angle_faces"], short_edges=panels["short_edges"]),
                solve_limit_s=args.solve_limit_s, save_margin_s=args.save_margin_s, kill_s=args.kill_s,
                check_limit_s=args.check_limit_s, check_kill_s=args.check_kill_s,
                check_work=dict(point_budget=dv.POINT_BUDGET, pair_budget=dv.PAIR_BUDGET, exact_budget=dv.EXACT_BUDGET,
                                panel_sub=[dv.PANEL_SUB0, dv.PANEL_SUB_MAX], patch_grid=[dv.PATCH_GRID0, dv.PATCH_HALVINGS],
                                allowance=[dv.ALLOW_RATIO, dv.ALLOW_FLOOR_M]))


def stage(out: Path, args, request):
    out.mkdir(parents=True)
    (out / "inputs").mkdir()
    (out / "case").mkdir()
    for src, name in ((args.surface, "surface.3dm"), (args.grid, "grid.obj")):
        (out / "inputs" / name).write_bytes(Path(src).read_bytes())
    request["inputs"] = {n: r15.sha256(out / "inputs" / n) for n in ("surface.3dm", "grid.obj")}
    request["argv"] = sys.argv
    request["environment"] = r15.environment()
    request["sources"] = {str(p.relative_to(ROOT)): r15.sha256(p) for p in sorted((ROOT / "src").rglob("*.py"))
                          if "__pycache__" not in p.parts}
    for name in ("cobra_assess.py", "increment16_verify.py", "increment15_verify.py", "increment15_torus.py"):
        request["sources"][f"scripts/{name}"] = r15.sha256(ROOT / "scripts" / name)
    jwrite(out / "request.json", request)


# --- the solve (child process) -----------------------------------------------------------------------

def load_case(out: Path):
    req = json.loads((out / "request.json").read_text())
    for n, hsh in req["inputs"].items():
        if r15.sha256(out / "inputs" / n) != hsh:
            raise SystemExit(f"inputs/{n} changed after the request was written")
    data = dv.read_nurbs(out / "inputs" / "surface.3dm")
    V0, F = dv.read_obj_strict(out / "inputs" / "grid.obj")
    return req, data, V0, F


def grid_limits_m(req):
    from facade_copilot.planarize.assess import GridLimits
    s, L = req["scale"], req["limits"]
    return GridLimits(move_max=L["cap"] / s, departure_max=L["fit"] / s, edge_min=L["edge_min"] / s,
                      angle_min_deg=L["angle_min_deg"], flat_eps=L["flat_eps"], guard=L["guard"] / s)


def to_units(V_m, V0, req):
    """Metres back to the declared units, with the fixed vertices' stored bits restored from the input."""
    if V_m is None:
        return None
    V = np.asarray(V_m, float) * req["scale"]
    if req["fixed_ids"]:
        i = np.asarray(req["fixed_ids"], np.intp)
        V[i] = V0[i]
    return V


def save_checkpoint(cdir: Path, rec, V0, req):
    empty = np.zeros((0, 3))
    buf = io.BytesIO()
    conv = lambda X: empty if X is None else to_units(X, V0, req)
    np.savez(buf, V=conv(rec["V"]), best=conv(rec["best"]), best_feasible=conv(rec["best_feasible"]),
             iterations=np.array(rec["iterations"]), qualifying=np.array(bool(rec["qualifying"])))
    r15.write_atomic(cdir / "checkpoint.npz", buf.getvalue())


def run_solve_child(out: Path, fail_after_publish=False):
    """Opens only request.json and inputs/; writes only case/."""
    from facade_copilot.planarize.assess import assess_supplied_grid
    t0 = time.perf_counter()
    req, data, V0, F = load_case(out)
    s = req["scale"]
    ref = reference_from(data, s)
    project = projector(ref, req["side"])
    lim = grid_limits_m(req)
    cdir = out / "case"
    V0_m = V0 / s
    setup = time.perf_counter() - t0
    start = time.monotonic()
    signal.signal(signal.SIGALRM, signal.SIG_DFL)            # the kernel ends this process at the limit
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    signal.setitimer(signal.ITIMER_REAL, max(1e-3, start + req["solve_limit_s"] - time.monotonic()))
    r15.write_atomic(cdir / "solve_start.json", json.dumps(dict(monotonic=start, wall=time.time(), setup_s=setup)).encode())
    deadline = time.perf_counter() + (start + req["solve_limit_s"] - req["save_margin_s"] - time.monotonic())
    a = assess_supplied_grid(V0_m, F, project, lim, time_limit_s=req["solve_limit_s"] - req["save_margin_s"],
                             deadline=deadline, on_keep=lambda rec: save_checkpoint(cdir, rec, V0, req),
                             fixed_ids=req["fixed_ids"] or None)
    V = to_units(a.V, V0, req)
    bf = to_units(a.best_feasible, V0, req)
    write_obj_atomic(cdir / "result.obj", V, F, f"Cobra's returned grid ({a.status})", req["units"])
    if bf is not None:
        write_obj_atomic(cdir / "best_feasible.obj", bf, F, "best feasible iterate (not qualifying)", req["units"])
    jwrite(cdir / "case.json", dict(status=a.status, obstruction=a.obstruction, solver=a.solver, checks=a.checks,
                                    seconds=dict(a.seconds, setup=setup), limits_m=a.limits,
                                    source="published by the case process"))
    if fail_after_publish:                                   # tests only: an error between publication and marker
        raise RuntimeError("forced failure after publication")
    r15.write_atomic(cdir / "case_done.json", json.dumps(dict(monotonic=time.monotonic())).encode())
    signal.setitimer(signal.ITIMER_REAL, 0)


def rebuild_from_checkpoint(out: Path, req, data, V0, F, why):
    """The case process left no valid result: its last kept iterate, from the checkpoint, judged with Cobra's own
    status rule and end checks. Returns False if nothing was kept."""
    from facade_copilot.planarize.assess import end_checks, status_from
    from facade_copilot.planarize.obstruction import movement_obstruction
    cdir = out / "case"
    ck = cdir / "checkpoint.npz"
    if not ck.exists():
        return False
    z = np.load(ck)
    s = req["scale"]
    qualifying = bool(z["qualifying"])
    V = z["best"] if qualifying else z["V"]
    bf = z["best_feasible"] if len(z["best_feasible"]) else None
    lim = grid_limits_m(req)
    project = projector(reference_from(data, s), req["side"])
    fixed = req["fixed_ids"] or None
    obst = movement_obstruction(V0 / s, F, lim.move_max, lim.flat_eps, lim.guard)
    V_m = V / s
    if fixed:
        V_m[fixed] = V0[fixed] / s
    checks = end_checks(V_m, F, V0 / s, project, lim, fixed)
    checks["fixed_ok"] = bool(dv.same_bits(V[fixed], V0[fixed])) if fixed else True    # judged on stored bits
    status = status_from(obst["obstructed"], qualifying, checks["passed"])
    write_obj_atomic(cdir / "result.obj", V, F, f"Cobra's last kept grid ({status}, rebuilt)", req["units"])
    if bf is not None:
        write_obj_atomic(cdir / "best_feasible.obj", bf, F, "best feasible iterate (not qualifying)", req["units"])
    jwrite(cdir / "case.json", dict(status=status, obstruction=obst, checks=checks,
                                    solver=dict(stop=why, iterations=int(z["iterations"]), qualifying=qualifying,
                                                time_limit_s=req["solve_limit_s"]),
                                    source="rebuilt by the supervisor from the checkpoint"))
    return True


PUBLISHED = ("case.json", "case_done.json", "result.obj", "best_feasible.obj")


def result_in_time(cdir: Path, req, launched):
    """The case's own publication counts only if its completion marker, written after publishing, is earlier than
    both deadlines: the solve timer (from the solve-start marker) and the launch watchdog (from the launch)."""
    need = ("case.json", "case_done.json", "solve_start.json", "result.obj")
    if not all((cdir / n).exists() for n in need):
        return False
    start = json.loads((cdir / "solve_start.json").read_text())["monotonic"]
    done = json.loads((cdir / "case_done.json").read_text())["monotonic"]
    return done <= min(start + req["solve_limit_s"], launched + req["kill_s"])


def set_aside(cdir: Path, prefix):
    """Move every file of an ineligible publication out of the normal result path (kept for the record)."""
    moved = []
    for name in PUBLISHED:
        if (cdir / name).exists():
            os.replace(cdir / name, cdir / (prefix + name))
            moved.append(prefix + name)
    return moved


def supervise_solve(out: Path, req, data, V0, F, lock_fd=None, extra=()):
    """Run the solve in its own process and record exactly what stopped it: its own solve timer, the
    supervisor at the solve limit, the launch watchdog, an error, or nothing (it finished)."""
    cdir = out / "case"
    marker = cdir / "solve_start.json"
    t0 = time.monotonic()
    with open(cdir / "log.txt", "w") as log:
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--child-solve", str(out), *extra],
                                stdout=log, stderr=subprocess.STDOUT, pass_fds=() if lock_fd is None else (lock_fd,))
        stopped, solve_start = None, None
        while proc.poll() is None and solve_start is None:
            if marker.exists():
                solve_start = json.loads(marker.read_text())["monotonic"]
            elif time.monotonic() - t0 >= req["kill_s"]:
                proc.kill()
                stopped = "launch watchdog (the solve never started)"
            else:
                time.sleep(POLL_S)
        if proc.poll() is None and solve_start is not None:
            by_timer, by_watchdog = solve_start + req["solve_limit_s"], t0 + req["kill_s"]
            end = min(by_timer, by_watchdog)
            try:
                proc.wait(timeout=max(0.0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                stopped = ("the supervisor at the solve limit" if by_timer <= by_watchdog
                           else f"launch watchdog after {round(by_watchdog - solve_start, 3)} s of solve")
        rc = proc.wait()
        ended = time.monotonic()
    if solve_start is None and marker.exists():
        solve_start = json.loads(marker.read_text())["monotonic"]
    self_timer = rc == -signal.SIGALRM
    rec = dict(returncode=rc, signal=-rc if rc < 0 else None, wall_s=round(ended - t0, 3), launched=t0,
               solve_wall_s=None if solve_start is None else round(ended - solve_start, 3),
               stopped_by="its own solve timer" if self_timer else stopped)
    if result_in_time(cdir, req, t0):
        rec.update(status="completed", result_source="published by the case process")
    elif self_timer or (stopped or "").startswith(("the supervisor", "launch watchdog after")):
        rec["set_aside"] = set_aside(cdir, "after_limit_")     # published too late: kept for the record, not used
        try:
            ok = rebuild_from_checkpoint(out, req, data, V0, F, f"stopped: {rec['stopped_by']}")
        except Exception as e:                               # a recovery that fails is an error, never a result
            set_aside(cdir, "failed_rebuild_")
            rec.update(status="error", result_source=None, recovery_error=repr(e),
                       checkpoint_kept="case/checkpoint.npz" if (cdir / "checkpoint.npz").exists() else None)
        else:
            rec.update(status="stopped at the solve limit" if ok else "stopped at the solve limit, nothing kept",
                       result_source="rebuilt from the checkpoint" if ok else None)
    elif stopped and stopped.startswith("launch watchdog (the solve never started)"):
        rec.update(status="timeout", result_source=None, set_aside=set_aside(cdir, "after_limit_"))
    else:                                                    # an error: never counted as a limit stop
        rec["set_aside"] = set_aside(cdir, "incomplete_")
        rec.update(status="error", result_source=None,
                   checkpoint_kept="case/checkpoint.npz" if (cdir / "checkpoint.npz").exists() else None,
                   log_tail=(cdir / "log.txt").read_text()[-2000:])
    rec["files"] = {f.name: r15.sha256(f) for f in sorted(cdir.iterdir()) if f.is_file() and not f.name.endswith(".partial")}
    return rec


# --- the independent check (its own process) -------------------------------------------------------

CHECK_SAVE_MARGIN_S = 2.0


def run_check_child(out: Path):
    """The independent dome check of case/result.obj against the input, with the declared limits. Its hard timer
    fires at the check limit (counted from check_start.json); its own fit deadline is 2 s earlier, so a check
    that finishes in time can still save its record; check_done.json is written after check.json."""
    req, data, V0, F = load_case(out)
    match = json.loads((out / "match.json").read_text())
    start = time.monotonic()
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    signal.setitimer(signal.ITIMER_REAL, req["check_limit_s"])
    r15.write_atomic(out / "check_start.json", json.dumps(dict(monotonic=start)).encode())
    deadline = time.perf_counter() + (start + req["check_limit_s"] - CHECK_SAVE_MARGIN_S - time.monotonic())
    V, F2 = dv.read_obj_strict(out / "case" / "result.obj")
    lim = dv.Limits(**{k: v for k, v in req["limits_ratio"].items()})
    rec = dv.check(V, F2, V0, F, lim, units=req["units"], h=req["h"], cap=req["limits"]["cap"],
                   shift_m=match["reference_shift_m"], deadline=deadline,
                   progress=lambda r: jwrite(out / "check_partial.json", r))
    rec["seconds"] = time.monotonic() - start
    jwrite(out / "check.json", rec)
    r15.write_atomic(out / "check_done.json", json.dumps(dict(monotonic=time.monotonic())).encode())
    signal.setitimer(signal.ITIMER_REAL, 0)


def judge_check_files(out: Path, req, process):
    """The check's record from its files alone (used by the command and again by replay): a finished record counts
    only if check_done.json is no later than the check limit after check_start.json; otherwise only the parts
    completed by that moment are kept, the rest are unresolved, and the stop cause comes from `process`."""
    start = json.loads((out / "check_start.json").read_text())["monotonic"] if (out / "check_start.json").exists() else None
    limit_at = None if start is None else start + req["check_limit_s"]
    done = json.loads((out / "check_done.json").read_text())["monotonic"] if (out / "check_done.json").exists() else None
    timing = dict(started=start, done=done, limit_at=limit_at)
    if done is not None and limit_at is not None and done <= limit_at and (out / "check.json").exists():
        rec = json.loads((out / "check.json").read_text())
        rec.update(process=process, timing=timing, interrupted=False)
        return rec
    src = out / ("check.json" if (out / "check.json").exists() else "check_partial.json")
    rec = json.loads(src.read_text()) if src.exists() and start is not None else {}
    rec.update(interrupted=True, passed=False, process=process, timing=timing,
               reason=process.get("stopped_by") or "the check did not finish")
    rec["verdict"], rec["failed"], kept = dv.verdict_from_parts(rec, limit_at)
    for name in dv.PARTS:                                        # parts finished after the limit are not used
        if name in rec and name not in kept:
            rec["after_limit_" + name] = rec.pop(name)
    rec["completed"] = kept
    rec["unfinished"] = [n for n in dv.PARTS if n not in kept]
    rec["unresolved_parts"] = [n for n in rec["unfinished"]] + (
        ["fit"] if "fit" in kept and rec["fit"].get("verdict") == "unresolved" else [])
    return rec


def supervise_check(out: Path, req, lock_fd=None):
    """Run the check in its own process. The supervisor stops it at the check limit after its start marker, or at
    the check watchdog after launch if it never starts; the stop cause is recorded as it happened."""
    t0 = time.monotonic()
    marker = out / "check_start.json"
    stopped = None
    with open(out / "check_log.txt", "w") as log:
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--child-check", str(out)],
                                stdout=log, stderr=subprocess.STDOUT, pass_fds=() if lock_fd is None else (lock_fd,))
        start = None
        while proc.poll() is None and start is None:
            if marker.exists():
                start = json.loads(marker.read_text())["monotonic"]
            elif time.monotonic() - t0 >= req["check_kill_s"]:
                proc.kill()
                stopped = "the check watchdog (the check never started)"
            else:
                time.sleep(POLL_S)
        if proc.poll() is None and start is not None:
            end = min(start + req["check_limit_s"] + 1.0, t0 + req["check_kill_s"])
            try:
                proc.wait(timeout=max(0.0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                stopped = "the supervisor at the check limit"
        rc = proc.wait()
    by = ("its own check timer" if rc == -signal.SIGALRM else stopped or
          (f"another signal ({-rc})" if rc < 0 else (None if rc == 0 else f"an error (exit {rc})")))
    process = dict(returncode=rc, wall_s=round(time.monotonic() - t0, 3), stopped_by=by,
                   log_tail=(out / "check_log.txt").read_text()[-2000:] if rc != 0 else "")
    return judge_check_files(out, req, process)


# --- the state --------------------------------------------------------------------------------------

def decide_state(attempt, cobra, cert, check):
    """The state from the plan's 13 rules, first match wins. cobra: case.json or None; cert: the independent
    certificate; check: the independent check's record, or None when not available."""
    status = None if cobra is None else cobra["status"]
    verdict = "not available" if check is None else check.get("verdict", "unresolved")
    if attempt["status"] == "error":
        return 1, "Error"
    if attempt["status"] in ("timeout", "stopped at the solve limit, nothing kept"):
        return 2, "Stopped, nothing kept"
    if status == "contradiction":
        return 3, "Contradiction (Cobra's own)"
    if cert["obstructed"] and verdict == "pass":
        return 4, "Contradiction (the independent checks disagree)"
    if status == "repair_found":
        if cert["obstructed"]:
            return 5, "Contradiction: a repair under a cap that cannot have one"
        if verdict == "pass":
            return 6, "Verified repair"
        if verdict == "fail":
            return 7, "Repair claimed by Cobra, rejected by the independent check"
        return 8, f"Repair claimed by Cobra, not verified ({verdict})"
    if cert["obstructed"]:
        return 9, "The limits rule out a repair"
    if status == "ruled_out":
        return 10, "Obstruction claimed by Cobra, not confirmed"
    if verdict == "pass":
        return 11, "Contradiction: Cobra rejected a grid the independent check accepts"
    if verdict == "fail":
        return 12, "The search found no qualifying repair"
    return 13, "The search found no qualifying repair (Cobra's own record)"


def cobra_misses(cobra):
    """What Cobra's own end checks measured as missed, or the solver's reason when they passed."""
    ch = cobra.get("checks", {}) if cobra else {}
    names = dict(flat_ok="flatness", move_ok="movement", fit_ok="fit (panels to surface)", panels_ok="panel shape",
                 winding_ok="winding", fixed_ok="fixed perimeter")
    missed = [v for k, v in names.items() if ch.get(k) is False]
    if missed:
        return dict(missed=missed)
    return dict(missed=[], note="Cobra's end checks found no miss; the solver did not mark the grid as qualifying",
                solver_stop=(cobra or {}).get("solver", {}).get("stop"))


# --- the display file ------------------------------------------------------------------------------

def write_display(path, req, V0, F, V, report):
    import rhino3dm as r3
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = {"m": r3.UnitSystem.Meters, "mm": r3.UnitSystem.Millimeters,
                                  "cm": r3.UnitSystem.Centimeters}[req["units"]]
    layers = {}

    def layer(name):
        if name not in layers:
            L = r3.Layer()
            L.Name = name
            layers[name] = m.Layers.Add(L)
        a = r3.ObjectAttributes()
        a.LayerIndex = layers[name]
        return a

    def mesh(Vx, faces):
        msh = r3.Mesh()
        for p in Vx:
            msh.Vertices.Add(*map(float, p))
        for f in faces:
            msh.Faces.AddFace(*map(int, F[f]))
        msh.Normals.ComputeNormals()
        return msh

    every = range(len(F))
    m.Objects.AddMesh(mesh(V0, every), layer("Cobra input"))
    if V is not None:
        m.Objects.AddMesh(mesh(V, every), layer("Cobra result"))
    cert = report["independent_certificate"]
    if cert["faces"]:
        m.Objects.AddMesh(mesh(V0, cert["faces"]), layer("Cobra obstructing panels"))
    chk = report.get("independent_check") or {}
    shown = V if V is not None else V0
    marks = dict(winding=chk.get("winding", {}).get("flipped_faces", []),
                 convexity=chk.get("panels", {}).get("nonconvex_or_degenerate_faces", []),
                 angle=chk.get("panels", {}).get("angle_faces", []),
                 flatness=chk.get("flatness", {}).get("over", []),
                 contact=sorted({f for pair in chk.get("contacts", {}).get("face_pairs", []) for f in pair}))
    for name, faces in marks.items():
        if faces:
            m.Objects.AddMesh(mesh(shown, faces), layer(f"Cobra miss: {name}"))
    for e in chk.get("panels", {}).get("short_edges", []):
        m.Objects.AddLine(r3.Point3d(*map(float, shown[e[0]])), r3.Point3d(*map(float, shown[e[1]])), layer("Cobra miss: edge"))
    for name, key in (("movement", "over_cap"), ("perimeter", "moved")):
        for v in chk.get(name, {}).get(key, []):
            m.Objects.AddPoint(r3.Point3d(*map(float, shown[v])), layer(f"Cobra miss: {name}"))
    fit = chk.get("fit", {})
    if fit.get("verdict") == "fail" and "patch_to_panels" in fit:
        s = req["scale"]
        p2p = fit["patch_to_panels"]
        Q = dv.patch_point(p2p["worst_theta"], p2p["worst_rho_m"]) * s
        a = layer("Cobra miss: fit")
        a.Name = f"surface point {p2p['largest_sample_m'] * s:.6g} {req['units']} from the panels"
        m.Objects.AddPoint(r3.Point3d(*map(float, Q)), a)
        T = shown[vf.triangles(F)]                           # a line to the nearest panel point, with its length
        near = vf.closest_point_on_triangle(np.tile(Q, (len(T), 1)), T[:, 0], T[:, 1], T[:, 2])
        k = int(np.argmin(np.linalg.norm(near - Q, axis=1)))
        ln = layer("Cobra miss: fit")
        ln.Name = f"to the nearest panel point: {np.linalg.norm(near[k] - Q):.6g} {req['units']}"
        m.Objects.AddLine(r3.Point3d(*map(float, Q)), r3.Point3d(*map(float, near[k])), ln)
        f2 = fit["panels_to_patch"]
        T = shown[vf.triangles(F)[f2["worst_triangle"]]]
        P = np.asarray(f2["worst_barycentric"]) @ T
        b = layer("Cobra miss: fit")
        b.Name = f"panel point {f2['largest_sample_m'] * s:.6g} {req['units']} from the surface"
        m.Objects.AddPoint(r3.Point3d(*map(float, P)), b)
    top = shown.max(axis=0)
    m.Objects.AddTextDot(f"{report['state']} | Cobra: {report['cobra_status']}", r3.Point3d(*map(float, top)),
                         layer("Cobra report"))
    assert m.Write(str(path), 8)


# --- the whole command -----------------------------------------------------------------------------

def assess(args):
    out = Path(args.out)
    if not out.is_absolute():
        raise Refused("--out needs an absolute path")
    if out.exists():
        raise Refused(f"{out} already exists; the command writes only into a new folder")
    request = prepare(args)
    stage(out, args, request)
    req, data, V0, F = load_case(out)
    t = {}
    with r15.RunLock(out) as lock:
        t0 = time.perf_counter()
        attempt = supervise_solve(out, req, data, V0, F, lock.fh.fileno(), extra=args.child_extra)
        t["solve_and_rebuild_s"] = time.perf_counter() - t0
        cobra = json.loads((out / "case" / "case.json").read_text()) if (out / "case" / "case.json").exists() else None
        h, L = req["h"], req["limits"]
        cert = dv.certificate(V0, F, L["cap"], h, L["flat_eps"], 1e-8)
        name, match = dv.match_reference(out / "inputs" / "surface.3dm", req["units"])
        jwrite(out / "match.json", dict(match, approved=name))
        check = None
        t1 = time.perf_counter()
        if name == "dome" and cobra is not None and (out / "case" / "result.obj").exists():
            check = supervise_check(out, req, lock.fh.fileno())
        t["check_s"] = time.perf_counter() - t1
        number, state = decide_state(attempt, cobra, cert, check)
        V = dv.read_obj_strict(out / "case" / "result.obj")[0] if (out / "case" / "result.obj").exists() else None
        unavailable = [n for n, ok in (("Cobra's record", cobra is not None), ("result grid", V is not None),
                                       ("independent check", check is not None)) if not ok]
        report = dict(version=VERSION, state=state, rule=number, cobra_status=None if cobra is None else cobra["status"],
                      attempt=attempt, cobra=cobra, cobra_misses=cobra_misses(cobra) if number == 13 else None,
                      independent_certificate=cert, reference_match=dict(match, approved=name),
                      independent_check=check, check_available=check is not None, units=req["units"], h=h,
                      limits=L, perimeter=req["perimeter"], side=req["side"], input_breaches=req["input_breaches"],
                      seconds=t, unavailable_evidence=unavailable,
                      fixed_bits_unchanged=None if V is None or not req["fixed_ids"] else
                      bool(dv.same_bits(V[req["fixed_ids"]], V0[req["fixed_ids"]])))
        jwrite(out / "report.json", report)
        try:
            write_display(out / "result.3dm", req, V0, F, V, report)
        except Exception as e:                               # the display never changes the record
            report["display_error"] = repr(e)
            jwrite(out / "report.json", report)
        files = {str(p.relative_to(out)): r15.sha256(p) for p in sorted(out.rglob("*"))
                 if p.is_file() and p.name not in (".lock", "manifest.json") and not p.name.endswith(".partial")}
        jwrite(out / "manifest.json", dict(files=files))
    return report


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--surface")
    ap.add_argument("--grid")
    ap.add_argument("--units")
    ap.add_argument("--cap")
    ap.add_argument("--fit")
    ap.add_argument("--edge-min")
    ap.add_argument("--angle-min")
    ap.add_argument("--flatness")
    ap.add_argument("--perimeter", choices=("fixed", "free"))
    ap.add_argument("--out")
    ap.add_argument("--child-solve", help=argparse.SUPPRESS)
    ap.add_argument("--child-check", help=argparse.SUPPRESS)
    ap.add_argument("--fail-after-publish", action="store_true", help=argparse.SUPPRESS)
    return ap


def main(argv=None, limits=None):
    """limits: tests only (solve, margin, watchdog, check, check kill), the command line cannot change them."""
    a = build_parser().parse_args(argv)
    if a.child_solve:
        return run_solve_child(Path(a.child_solve), fail_after_publish=a.fail_after_publish) or 0
    if a.child_check:
        return run_check_child(Path(a.child_check)) or 0
    missing = [n for n in ("surface", "grid", "units", "cap", "fit", "edge_min", "angle_min", "flatness", "perimeter",
                           "out") if getattr(a, n) is None]
    if missing:
        print("missing: " + ", ".join("--" + n.replace("_", "-") for n in missing), file=sys.stderr)
        return 2
    lim = limits or (SOLVE_LIMIT_S, SAVE_MARGIN_S, KILL_S, CHECK_LIMIT_S, CHECK_KILL_S)
    a.solve_limit_s, a.save_margin_s, a.kill_s, a.check_limit_s, a.check_kill_s = lim
    a.child_extra = ("--fail-after-publish",) if a.fail_after_publish else ()
    try:
        report = assess(a)
    except Refused as e:
        print(f"refused: {e.code}", file=sys.stderr)
        return 2
    print(json.dumps(dict(state=report["state"], rule=report["rule"], cobra=report["cobra_status"],
                          out=a.out), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
