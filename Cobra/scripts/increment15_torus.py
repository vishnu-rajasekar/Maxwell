#!/usr/bin/env python3
"""Increment 15 (INCREMENT_15_ROTATED_TORUS.md), parts 2 and 3: freeze the run plan, run Cobra blind, verify.

    PY scripts/increment15_torus.py --freeze /absolute/new/run_folder --fixtures FIXTURE_FOLDER
    PY scripts/increment15_torus.py --run /absolute/run_folder
    PY scripts/increment15_torus.py --verify /absolute/run_folder

--freeze reads only the fixture folder's manifest.json and inputs/<layout>.obj (never witnesses/, layout/ or
labels.json; their hashes come from the manifest), copies the inputs into the run folder and writes plan.json:
cases, caps, limits, solver settings, time limits, input hashes and the hashes of every Cobra source file and
script involved. --run refuses to start if any of those hashes has changed. Each case runs once, in its own
process, which opens only the run folder's plan.json and its own input copy; an attempt ledger is written
before each launch and nothing is ever rerun. After every case has been attempted the parent verifies each
result independently (scripts/increment15_verify.py, on the reloaded OBJ), then reads labels.json, checks
its hash against the plan, and classifies the outcomes. --verify recomputes everything from the saved files.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment15_verify as vf  # noqa: E402

PLAN_VERSION = "increment15-plan-1"
SOLVE_LIMIT_S = 300.0              # each case's solve limit: the case process is stopped this long after its solve starts
SAVE_MARGIN_S = 2.0                # the solver's own deadline comes this much earlier, so it can save its result in time
KILL_S = 360.0                     # outer watchdog from launch (a case whose solve never starts is a "timeout")
POLL_S = 0.01                     # only while waiting for a case's solve to start
RESULT_STATUSES = ("completed", "stopped at the solve limit")         # an attempt that left a result
FINISHED = RESULT_STATUSES + ("stopped at the solve limit, nothing kept", "timeout", "error", "interrupted")
FIT_RATIO, EDGE_MIN_RATIO, ANGLE_MIN_DEG, FLAT_EPS = 0.15, 0.25, 20.0, 1e-10
GUARD_RATIO = 1e-8
SOURCE_GLOBS = ["src/facade_copilot/**/*.py", "scripts/increment15_torus.py", "scripts/increment15_verify.py",
                "scripts/increment15_fixtures.py"]


# --- small helpers --------------------------------------------------------------------------------

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def write_atomic(path, data: bytes):
    """Write a file so that it either appears whole or not at all (a stopped process leaves no half file)."""
    tmp = Path(str(path) + ".partial")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def checked_bytes(path, want, what):
    """The file's bytes, read once, if their hash is the one the plan names; otherwise SystemExit."""
    data = Path(path).read_bytes()
    if sha256_bytes(data) != want:
        raise SystemExit(f"{what} differs from the one named in the frozen plan")
    return data


def save_ledger(run: Path, attempts):
    """The attempt ledger, written whole or not at all."""
    write_atomic(run / "attempts.json", (json.dumps(attempts, indent=1, sort_keys=True, default=_conv) + "\n").encode())


class RunLock:
    """One supervisor per run folder, held through every launch and the seal. Each case process inherits the
    lock and holds it until it exits, so while any case process is alive no other supervisor can start."""
    def __init__(self, run: Path):
        self.path = run / ".lock"

    def __enter__(self):
        self.fh = open(self.path, "a+")
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.fh.close()
            raise SystemExit("another supervisor is working on this run folder")
        return self

    def __exit__(self, *exc):
        # close only: an explicit unlock would also release the lock a live case process inherited (the lock
        # belongs to the shared open file); it is released when the last holder closes it
        self.fh.close()


def process_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:          # it exists but belongs to someone else
        return True
    return True


def jdump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=True, default=_conv) + "\n")


def _conv(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def source_files():
    out = []
    for g in SOURCE_GLOBS:
        out += [p for p in sorted(ROOT.glob(g)) if "__pycache__" not in p.parts]
    return out


def environment():
    import importlib
    versions = {}
    for mod in ("numpy", "scipy", "rhino3dm", "matplotlib"):
        try:
            versions[mod] = importlib.import_module(mod).__version__
        except Exception:
            versions[mod] = None
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(python=sys.version, platform=platform.platform(), interpreter=sys.executable, versions=versions,
                git_head=git("rev-parse", "HEAD"), git_status=git("status", "--porcelain", "--", "."))


def write_obj(path, V, F, title):
    with open(path, "w") as fh:
        fh.write(f"# {title}\n# units: metres; coordinates printed with %.17g\n")
        for p in V:
            fh.write("v " + " ".join(format(float(c), ".17g") for c in p) + "\n")
        for f in F:
            fh.write("f " + " ".join(str(int(k) + 1) for k in f) + "\n")


def torus_projector(R, r):
    def project(P):
        P = np.asarray(P, float)
        rho = np.hypot(P[:, 0], P[:, 1])
        core = np.column_stack((R * P[:, 0] / rho, R * P[:, 1] / rho, np.zeros(len(P))))
        d = P - core
        n = d / np.linalg.norm(d, axis=1)[:, None]
        return core + r * n, n
    return project


# --- freezing the plan ----------------------------------------------------------------------------

def benchmark_cases():
    import increment15_fixtures as fx
    return [dict(id=c["id"], layout=c["layout"], cap_over_h=c["cap_over_h"]) for c in fx.cases()]


def freeze(run: Path, fixtures: Path, cases=None, torus=(6.0, 2.0), solve_limit_s=SOLVE_LIMIT_S, kill_s=KILL_S,
           save_margin_s=SAVE_MARGIN_S):
    """Write the run folder and its plan. Reads only fixtures/manifest.json and fixtures/inputs/*.obj."""
    if run.exists():
        raise SystemExit(f"refusing to write into existing {run}: choose a new folder")
    cases = benchmark_cases() if cases is None else cases
    manifest = json.loads((fixtures / "manifest.json").read_text())["files"]
    (run / "inputs").mkdir(parents=True)
    (run / "cases").mkdir()
    inputs = {}
    for layout in sorted({c["layout"] for c in cases}):
        rel = f"inputs/{layout}.obj"
        src = fixtures / rel
        if sha256(src) != manifest.get(rel):
            raise SystemExit(f"{rel} does not match the fixture manifest")
        shutil.copyfile(src, run / rel)
        V, F = vf.read_obj(run / rel)
        inputs[layout] = dict(sha256=manifest[rel], h_m=vf.median_edge(V, F), vertices=len(V), faces=len(F))
    planned = []
    for c in cases:
        h = inputs[c["layout"]]["h_m"]
        planned.append(dict(c, h_m=h, cap_m=c["cap_over_h"] * h, departure_max_m=FIT_RATIO * h,
                            edge_min_m=EDGE_MIN_RATIO * h, guard_m=GUARD_RATIO * h))
    src = {str(p.relative_to(ROOT)): sha256(p) for p in source_files()}
    plan = dict(version=PLAN_VERSION, fixtures=str(fixtures), fixture_manifest_sha256=sha256(fixtures / "manifest.json"),
                labels_sha256=manifest.get("labels.json"),
                layout_sha256={k: v for k, v in manifest.items()
                               if k in {f"layout/{c['layout']}.json" for c in cases} and k.startswith("layout/B")},
                torus=dict(R_m=torus[0], r_m=torus[1]),
                reference="exact closest point and normal on the torus; no reference mesh, witness or other start",
                limits=dict(flat_eps=FLAT_EPS, departure_over_h=FIT_RATIO, edge_min_over_h=EDGE_MIN_RATIO,
                            angle_min_deg=ANGLE_MIN_DEG, angle_max_deg=180 - ANGLE_MIN_DEG, guard_over_h=GUARD_RATIO),
                solver=dict(path="facade_copilot.planarize.assess.assess_supplied_grid -> solve_constrained",
                            settings="ConstrainedConfig defaults except departure_max, edge_min, angle_min_deg, "
                                     "move_max and flat_gate from the case's limits", attempts=1),
                solve_limit_s=solve_limit_s, save_margin_s=save_margin_s, kill_s=kill_s,
                time_rule=("the case process records when its solve starts (monotonic clock) and arms a kernel timer "
                           "that ends it solve_limit_s later; the supervisor also stops it then; the solver's own "
                           "deadline is save_margin_s earlier so it can save its result; it keeps only iterates "
                           "finished and judged before that deadline and saves each one, so a stopped process still "
                           "leaves its last kept iterate; a saved result counts only if the completion marker, "
                           "written after the result is published, is inside the limit; kill_s from launch is an "
                           "outer watchdog"),
                inputs=inputs, cases=planned, sources=src,
                verifier=dict(version=vf.VERSION, sha256=sha256(vf.__file__)), environment=environment())
    jdump(run / "plan.json", plan)
    (run / "plan.sha256").write_text(sha256(run / "plan.json") + "\n")
    save_ledger(run, {})
    return plan


def plan_problems(run: Path):
    """Why the frozen plan no longer matches what is on disk (empty if it still does)."""
    plan = json.loads((run / "plan.json").read_text())
    bad = []
    if (run / "plan.sha256").read_text().strip() != sha256(run / "plan.json"):
        bad.append("plan.json changed after it was frozen")
    for layout, rec in plan["inputs"].items():
        if sha256(run / "inputs" / f"{layout}.obj") != rec["sha256"]:
            bad.append(f"input {layout} changed")
    for rel, h in plan["sources"].items():
        if not (ROOT / rel).exists() or sha256(ROOT / rel) != h:
            bad.append(f"source {rel} changed since the plan was frozen")
    now = {str(p.relative_to(ROOT)) for p in source_files()}
    bad += [f"source {rel} added since the plan was frozen" for rel in sorted(now - set(plan["sources"]))]
    return bad


# --- one case (child process) ---------------------------------------------------------------------

def case_limits(plan, case):
    from facade_copilot.planarize.assess import GridLimits
    return GridLimits(move_max=case["cap_m"], departure_max=case["departure_max_m"], edge_min=case["edge_min_m"],
                      angle_min_deg=plan["limits"]["angle_min_deg"], flat_eps=plan["limits"]["flat_eps"],
                      guard=case["guard_m"])


def save_checkpoint(cdir: Path, rec):
    """The solver's kept state, written whole or not at all."""
    import io
    empty = np.zeros((0, 3))
    buf = io.BytesIO()
    np.savez(buf, V=rec["V"], best=empty if rec["best"] is None else rec["best"],
             best_feasible=empty if rec["best_feasible"] is None else rec["best_feasible"],
             iterations=np.array(rec["iterations"]), qualifying=np.array(bool(rec["qualifying"])))
    write_atomic(cdir / "checkpoint.npz", buf.getvalue())


def run_case_child(run: Path, case_id: str):
    """Opens only run/plan.json and run/inputs/<layout>.obj; writes only run/cases/<id>/."""
    from facade_copilot.planarize.assess import assess_supplied_grid
    t0 = time.perf_counter()
    plan = json.loads((run / "plan.json").read_text())
    case = next(c for c in plan["cases"] if c["id"] == case_id)
    V0, F = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
    lim = case_limits(plan, case)
    cdir = run / "cases" / case_id
    setup = time.perf_counter() - t0
    # the solve starts now; the parent stops this process solve_limit_s after this moment (time.monotonic is
    # one clock for all processes on this machine)
    start = time.monotonic()
    # the kernel ends this process at the limit (SIGALRM's default action), even inside a long native
    # calculation and whatever the supervisor is doing; the action and mask are set here, not inherited
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    signal.setitimer(signal.ITIMER_REAL, max(1e-3, start + plan["solve_limit_s"] - time.monotonic()))
    write_atomic(cdir / "solve_start.json", json.dumps(dict(monotonic=start, wall=time.time(), setup_s=setup)).encode())
    deadline = time.perf_counter() + (start + plan["solve_limit_s"] - plan["save_margin_s"] - time.monotonic())
    a = assess_supplied_grid(V0, F, torus_projector(plan["torus"]["R_m"], plan["torus"]["r_m"]), lim,
                             time_limit_s=plan["solve_limit_s"] - plan["save_margin_s"], deadline=deadline,
                             on_keep=lambda rec: save_checkpoint(cdir, rec))
    write_case(cdir, case_id, F, a.V, a.best_feasible, dict(
        id=case_id, status=a.status, obstruction=dict(a.obstruction), solver=a.solver, checks=a.checks,
        seconds=dict(a.seconds, setup=setup), limits=a.limits, source="the case process"))
    # the result is published; only now is its completion recorded (a late marker means it does not count)
    write_atomic(cdir / "case_done.json", json.dumps(dict(monotonic=time.monotonic())).encode())
    signal.setitimer(signal.ITIMER_REAL, 0)


def write_case(cdir, case_id, F, V, best_feasible, record):
    buf = []
    for name, P, title in (("result.obj", V, f"{case_id}: Cobra's returned mesh ({record['status']})"),
                           ("best_feasible.obj", best_feasible, f"{case_id}: best feasible iterate (not qualifying)")):
        if P is None:
            continue
        tmp = cdir / (name + ".partial")
        write_obj(tmp, P, F, title)
        buf.append((tmp, cdir / name))
    for tmp, final in buf:
        os.replace(tmp, final)
    write_atomic(cdir / "case.json", (json.dumps(record, indent=1, sort_keys=True, default=_conv) + "\n").encode())


def assemble_from_checkpoint(run: Path, plan, case):
    """The case process was stopped at the solve limit: its result is the last iterate it kept, read from its
    checkpoint, judged with Cobra's own status rule and end checks (the same code the process would have run).
    Returns False if nothing was kept."""
    from facade_copilot.planarize.assess import end_checks, status_from
    from facade_copilot.planarize.obstruction import movement_obstruction
    cdir = run / "cases" / case["id"]
    ck = cdir / "checkpoint.npz"
    if not ck.exists():
        return False
    z = np.load(ck)
    V0, F = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
    lim = case_limits(plan, case)
    project = torus_projector(plan["torus"]["R_m"], plan["torus"]["r_m"])
    qualifying = bool(z["qualifying"])
    V = z["best"] if qualifying else z["V"]
    best_feasible = z["best_feasible"] if len(z["best_feasible"]) else None
    obst = movement_obstruction(V0, F, lim.move_max, lim.flat_eps, lim.guard)
    checks = end_checks(V, F, V0, project, lim)
    status = status_from(obst["obstructed"], qualifying, checks["passed"])
    start = json.loads((cdir / "solve_start.json").read_text())
    write_case(cdir, case["id"], F, V, best_feasible, dict(
        id=case["id"], status=status, obstruction=obst, checks=checks, limits=case_limits(plan, case).__dict__,
        solver=dict(stop="solve limit: the process was stopped", iterations=int(z["iterations"]),
                    qualifying=qualifying, time_limit_s=plan["solve_limit_s"]),
        seconds=dict(setup=start["setup_s"], solve=plan["solve_limit_s"]),
        source="rebuilt by the supervisor from the checkpoint after the process was stopped"))
    return True


# --- the run --------------------------------------------------------------------------------------

def result_in_time(cdir: Path, plan):
    """A case's own saved result counts only if its completion marker, written after the result was
    published, records a time within solve_limit_s of its solve start."""
    need = ("case.json", "case_done.json", "solve_start.json")
    if not all((cdir / n).exists() for n in need):
        return False
    start = json.loads((cdir / "solve_start.json").read_text())["monotonic"]
    done = json.loads((cdir / "case_done.json").read_text())["monotonic"]
    return done <= start + plan["solve_limit_s"]


def launch(run: Path, plan, cid, attempts, lock_fd=None):
    """Run one case in its own process (which inherits the run lock) and stop it exactly solve_limit_s after its
    solve starts, or kill_s after launch if its solve never starts."""
    cdir = run / "cases" / cid
    case = next(c for c in plan["cases"] if c["id"] == cid)
    t0 = time.monotonic()
    marker = cdir / "solve_start.json"
    with open(cdir / "log.txt", "w") as log:
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--run-case", cid, "--case-run",
                                 str(run)], stdout=log, stderr=subprocess.STDOUT,
                                pass_fds=() if lock_fd is None else (lock_fd,))
        attempts[cid]["pid"] = proc.pid
        save_ledger(run, attempts)
        stopped, solve_start = None, None
        while proc.poll() is None and solve_start is None:        # wait for the solve to start
            if marker.exists():
                solve_start = json.loads(marker.read_text())["monotonic"]
            elif time.monotonic() - t0 >= plan["kill_s"]:
                proc.kill()
                stopped = "watchdog"
            else:
                time.sleep(POLL_S)
        if proc.poll() is None and solve_start is not None:
            end = min(solve_start + plan["solve_limit_s"], t0 + plan["kill_s"])
            try:
                proc.wait(timeout=max(0.0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                stopped = "solve limit"
        rc = proc.wait()
        ended = time.monotonic()
    if solve_start is None and marker.exists():
        solve_start = json.loads(marker.read_text())["monotonic"]
    in_time = result_in_time(cdir, plan)
    self_stopped = rc == -signal.SIGALRM                  # the case process's own timer ended it at the limit
    if in_time:
        status = "completed"                   # published and marked inside the limit (even if stopped just after)
    elif solve_start is not None and (stopped == "solve limit" or self_stopped or (cdir / "case.json").exists()):
        for name in ("case.json", "case_done.json"):     # saved after the limit: kept for the record, not used
            if (cdir / name).exists():
                os.replace(cdir / name, cdir / name.replace(".json", "_after_limit.json"))
        status = ("stopped at the solve limit" if assemble_from_checkpoint(run, plan, case)
                  else "stopped at the solve limit, nothing kept")
    elif self_stopped:                         # its own timer ended it before it recorded the solve start
        status = "stopped at the solve limit, nothing kept"
    elif stopped == "watchdog":
        status = "timeout"
    else:
        status = "error"
    a = dict(status=status, started=attempts[cid]["started"], pid=attempts[cid]["pid"], wall_s=round(ended - t0, 3),
             returncode=rc, stopped_by=("its own timer" if self_stopped else stopped),
             solve_wall_s=None if solve_start is None else round(ended - solve_start, 3))
    if status in RESULT_STATUSES:
        a["files"] = {f.name: sha256(f) for f in sorted(cdir.iterdir()) if f.is_file() and not f.name.endswith(".partial")}
    return a


def run_all(run: Path):
    with RunLock(run) as lock:
        bad = plan_problems(run)
        if bad:
            raise SystemExit("the frozen plan no longer matches: " + "; ".join(bad))
        if (run / "manifest.json").exists():
            raise SystemExit("this run is sealed; nothing is ever rerun")
        plan = json.loads((run / "plan.json").read_text())
        attempts = json.loads((run / "attempts.json").read_text())
        for case in plan["cases"]:
            cid = case["id"]
            if cid in attempts:
                if attempts[cid]["status"] == "running":
                    pid = attempts[cid].get("pid")
                    if pid is not None and process_alive(pid):
                        raise SystemExit(f"{cid}: the case process {pid} of an earlier supervisor is still running")
                    attempts[cid].update(status="interrupted", note="the attempt never finished; it is not rerun")
                    save_ledger(run, attempts)
                continue
            cdir = run / "cases" / cid
            cdir.mkdir()
            attempts[cid] = dict(status="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"))
            save_ledger(run, attempts)
            attempts[cid] = launch(run, plan, cid, attempts, lock.fh.fileno())
            save_ledger(run, attempts)
            print(f"{cid:11s} {attempts[cid]['status']:28s} {attempts[cid]['wall_s']:8.1f} s", flush=True)
        return seal(run, locked=True)


# --- judging and sealing --------------------------------------------------------------------------

PATCH_MARGIN_CELLS = 1         # a twisted patch's surface region reaches one grid cell past the twist's support


def patch_of(run: Path, plan, layout):
    """A twisted layout's affected patch, read (after every attempt) from the fixture's layout file, whose
    hash the plan recorded: the faces with any twisted corner, and the surface region within one cell past
    the twist's support (arc coordinates x = 8u, y = 2v round the outer equator). None for other layouts."""
    rel = f"layout/{layout}.json"
    want = plan.get("layout_sha256", {}).get(rel)
    if want is None:
        return None
    lay = json.loads(checked_bytes(Path(plan["fixtures"]) / rel, want, rel))
    V0, F = vf.read_obj(run / "inputs" / f"{layout}.obj")
    twisted = np.zeros(len(V0), bool)
    twisted[lay["twisted_vertices"]] = True
    faces = np.flatnonzero(twisted[F].any(axis=1))
    H = lay["H_m"]
    reach = (4 + PATCH_MARGIN_CELLS) * H

    def keep(u, v):
        x = 8 * np.angle(np.exp(1j * u))
        y = 2 * np.angle(np.exp(1j * v))
        return np.hypot(x, y) <= reach
    return dict(faces=faces, vertices=np.unique(F[faces]), twisted_vertices=np.flatnonzero(twisted), keep=keep,
                reach_m=reach)


def local_scores(V, F, V0, h, patch):
    """Scores over a twisted patch only: its faces' flatness, shape (short edges included), fit to the torus
    at each density with where it peaks, and winding; movement over every corner of those faces; and the
    distance from the torus region to the (whole) mesh at each density."""
    faces = patch["faces"]
    Fp = F[faces]
    fl = vf.flatness(V, Fp)
    sh = vf.shape(V, Fp, h)
    p2t = {}
    for n in vf.SUBDIVISIONS:
        d, k = vf.fit_panels_to_torus(V, Fp, n)
        p2t[str(n)] = dict(max_m=d, max_over_h=d / h, face=int(faces[k]))
    t2p = {}
    for nu, nv in vf.TORUS_GRIDS:
        d, uv = vf.fit_torus_to_panels(V, F, nu, nv, keep=patch["keep"])
        t2p[f"{nu}x{nv}"] = dict(max_m=d, max_over_h=d / h, uv=uv)
    vs = patch["vertices"]
    mv = np.linalg.norm(V[vs] - V0[vs], axis=1)
    return dict(faces=int(len(Fp)), corners=int(len(vs)), flatness=fl["normalized_max"], flatness_abs_m=fl["abs_max_m"],
                flat_failing=len(fl["failing_faces"]),
                shape_failing=len(sh["nonconvex_or_degenerate_faces"]) + len(sh["angle_faces"]),
                short_edges=len(sh["short_edges"]), flipped=len(vf.orientation(V, Fp)["flipped_faces"]),
                max_move_m=float(mv.max()), max_move_over_h=float(mv.max() / h), max_move_vertex=int(vs[np.argmax(mv)]),
                panels_to_torus=p2t, torus_to_panels=t2p,
                panels_to_torus_over_h=max(x["max_over_h"] for x in p2t.values()),
                torus_to_panels_over_h=max(x["max_over_h"] for x in t2p.values()), region_reach_m=patch["reach_m"])


def verify_case(run: Path, case, plan, patch=None):
    """The independent check of Cobra's returned mesh, read back from its OBJ, and the verifier's own
    certificate at the case's cap."""
    cdir = run / "cases" / case["id"]
    V0, F0 = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
    t = time.perf_counter()
    V, F = vf.read_obj(cdir / "result.obj")
    rec = vf.check(V, F, V0, F0, case["cap_m"], case["h_m"])
    if patch is not None and rec["topology"]["passed"]:
        rec["local"] = local_scores(V, F, V0, case["h_m"], patch)
    rec["seconds"] = time.perf_counter() - t
    return rec


def input_certificate(run: Path, case):
    """The verifier's own certificate for a case: the supplied grid and the cap only, so every case has one,
    whatever happened to Cobra's attempt."""
    V0, F0 = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
    return vf.certificate(V0, F0, case["cap_m"], case["h_m"])


def classify(expected, cobra, verified, certified, timed_out=False):
    """`verified`: the independent verifier passes Cobra's returned mesh. `certified`: the verifier's own
    certificate rules the cap out. The verdict comes from these two; Cobra's claim is kept visible in it."""
    if cobra == "contradiction":
        return "defect: Cobra contradicted its own proof"
    if timed_out or cobra is None:
        if certified:
            if expected == "feasible":
                return "defect: the verifier's certificate rules out a witnessed case"
            return "no result from Cobra; the verifier's certificate rules the cap out"
        return {"feasible": "missed feasible case (no result)",
                "infeasible": "defect: the label's certificate does not hold in this run",
                "open": "still open (no result)"}[expected]
    if verified:
        if certified:
            return "defect: a verified repair under a cap the certificate rules out"
        if expected == "infeasible":
            return "defect: a verified repair on a case labelled infeasible"
        claimed = cobra == "repair_found"
        if expected == "feasible":
            return "correct repair" if claimed else "verified repair that Cobra did not claim"
        return "new verified repair" if claimed else "new verified repair that Cobra did not claim"
    if certified:
        if expected == "feasible":
            return "defect: the verifier's certificate rules out a witnessed case"
        return {"ruled_out": "correct rejection with a certificate" if expected == "infeasible"
                else "ruled out (new certificate)",
                "no_repair_found": "certified infeasible; Cobra found no repair but missed the certificate",
                "repair_found": "false repair (the verifier's certificate rules the cap out)"}[cobra]
    if expected == "infeasible":
        return "defect: the label's certificate does not hold in this run"
    return {"repair_found": "false repair", "ruled_out": "rejection the verifier's certificate does not confirm",
            "no_repair_found": "missed feasible case" if expected == "feasible" else "still open"}[cobra]


def _g(d, *keys, default=None):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def summarise(run: Path, plan, labels, attempts, verifications, certificates):
    rows = []
    for case in plan["cases"]:
        cid = case["id"]
        a = attempts.get(cid, {})
        exp = labels[cid]["expected"]
        cert = certificates[cid]
        row = dict(id=cid, layout=case["layout"], cap_over_h=case["cap_over_h"], cap_m=case["cap_m"], h_m=case["h_m"],
                   expected=exp, attempt=a.get("status", "not attempted"), wall_s=a.get("wall_s"),
                   certified=bool(cert["obstructed"]), certificate_faces=len(cert["faces"]),
                   certificate_worst_face=cert["worst_face"], certificate_margin_over_h=cert["worst_margin_over_h"])
        if a.get("status") in RESULT_STATUSES:
            c = json.loads((run / "cases" / cid / "case.json").read_text())
            v = verifications[cid]
            mv = _g(v, "movement", "max_m")
            row.update(cobra=c["status"], verified=bool(v["passed"]),
                       verifier_failed=v.get("failed", ["topology"] if not v["topology"]["passed"] else []),
                       topology_passed=bool(v["topology"]["passed"]),
                       measured=bool(v["topology"]["passed"]),
                       cobra_obstructing_faces=len(c["obstruction"]["faces"]),
                       verifier_obstructing_faces=len(cert["faces"]),
                       obstruction_faces_agree=c["obstruction"]["faces"] == cert["faces"],
                       flatness=_g(v, "flatness", "normalized_max"), flatness_abs_m=_g(v, "flatness", "abs_max_m"),
                       max_move_m=mv, max_move_over_h=None if mv is None else mv / case["h_m"],
                       cap_excess_m=None if mv is None else max(0.0, mv - case["cap_m"]),
                       cap_excess_over_h=None if mv is None else max(0.0, mv - case["cap_m"]) / case["h_m"],
                       fit_over_h=_g(v, "fit", "max_over_h"), fit_m=_g(v, "fit", "max_m"),
                       fit_unresolved=_g(v, "fit", "unresolved"),
                       bad_faces=None if not v["topology"]["passed"] else dict(
                           flatness=len(v["flatness"]["failing_faces"]),
                           shape=len(v["shape"]["nonconvex_or_degenerate_faces"]) + len(v["shape"]["angle_faces"]),
                           short_edges=len(v["shape"]["short_edges"]), flipped=len(v["orientation"]["flipped_faces"]),
                           contacts=len(v["contacts"]["face_pairs"])),
                       local=v.get("local"), stop=c["solver"]["stop"], iterations=c["solver"]["iterations"],
                       seconds=c["seconds"], result_source=c.get("source"), verify_s=v["seconds"])
            row["classification"] = classify(exp, c["status"], bool(v["passed"]), bool(cert["obstructed"]))
        else:
            row.update(cobra=None, classification=classify(exp, None, False, bool(cert["obstructed"]), timed_out=True))
        rows.append(row)
    return rows


REFLECTION_PAIRS = (("A15", "A75"), ("A30", "A60"))


def reflection_pairs(rows):
    """The specification's reflection-related sweep layouts, side by side for each cap. A pair is flagged when
    Cobra's statuses, the attempt outcomes, the independent classifications, verifications or certificates
    differ, or when the largest move or fit differ by more than 1e-6 h; each flag is explained in the write-up."""
    by = {(r["layout"], r["cap_over_h"]): r for r in rows}
    out = []
    for a, b in REFLECTION_PAIRS:
        for cap in sorted({r["cap_over_h"] for r in rows if r["layout"] == a}):
            ra, rb = by.get((a, cap)), by.get((b, cap))
            if ra is None or rb is None:
                continue
            keys = ("max_move_over_h", "flatness", "fit_over_h", "iterations")
            diff = {k: (ra.get(k), rb.get(k)) for k in keys}
            num = [k for k in ("max_move_over_h", "fit_over_h") if ra.get(k) is not None and rb.get(k) is not None
                   and abs(ra[k] - rb[k]) > 1e-6]
            st = dict(cobra=[ra.get("cobra"), rb.get("cobra")], attempt=[ra["attempt"], rb["attempt"]],
                      classification=[ra["classification"], rb["classification"]],
                      verified=[ra.get("verified"), rb.get("verified")], certified=[ra["certified"], rb["certified"]])
            differ = [k for k, (x, y) in st.items() if x != y] + num
            out.append(dict(pair=[a, b], cap_over_h=cap, status=st["cobra"], attempt=st["attempt"],
                            classification=st["classification"], verified=st["verified"], certified=st["certified"],
                            values=diff, asymmetric=bool(differ), differing=differ))
    return out


def patches(run, plan):
    return {c["layout"]: patch_of(run, plan, c["layout"]) for c in plan["cases"]}


def ledger_problems(plan, attempts):
    return [f"{c['id']}: never attempted" if c["id"] not in attempts else f"{c['id']}: attempt not finished"
            for c in plan["cases"] if attempts.get(c["id"], {}).get("status") not in FINISHED]


def frozen_plan(run: Path):
    """The plan, parsed from the very bytes whose hash matches plan.sha256; otherwise SystemExit."""
    data = (run / "plan.json").read_bytes()
    if sha256_bytes(data) != (run / "plan.sha256").read_text().strip():
        raise SystemExit("plan.json changed after it was frozen")
    return json.loads(data)


def seal(run: Path, locked=False):
    if not locked:
        with RunLock(run):
            return seal(run, locked=True)
    plan = frozen_plan(run)
    attempts = json.loads((run / "attempts.json").read_text())
    open_cases = ledger_problems(plan, attempts)
    if open_cases:
        raise SystemExit("not every case has a finished attempt, so nothing about expected outcomes is read: "
                         + "; ".join(open_cases))
    # only now, after every attempt, are the expected outcomes and the twisted-patch lists read
    label_bytes = checked_bytes(Path(plan["fixtures"]) / "labels.json", plan["labels_sha256"], "labels.json")
    pt = patches(run, plan)
    verifications, certificates = {}, {}
    for case in plan["cases"]:
        cdir = run / "cases" / case["id"]
        cdir.mkdir(exist_ok=True)
        certificates[case["id"]] = input_certificate(run, case)
        jdump(cdir / "certificate.json", certificates[case["id"]])
        if attempts[case["id"]]["status"] in RESULT_STATUSES:
            verifications[case["id"]] = verify_case(run, case, plan, pt[case["layout"]])
            jdump(cdir / "verification.json", verifications[case["id"]])
    write_atomic(run / "labels.json", label_bytes)
    labels = json.loads(label_bytes)["cases"]
    rows = summarise(run, plan, labels, attempts, verifications, certificates)
    pairs = reflection_pairs(rows)
    jdump(run / "results.json", dict(cases=rows, reflection_pairs=pairs,
                                     complete=all(c["id"] in attempts and attempts[c["id"]]["status"] != "running"
                                                  for c in plan["cases"])))
    (run / "results.md").write_text(results_table(rows, pairs))
    try:
        write_previews(run, plan, rows)
    except Exception as exc:                     # a preview failure never hides the numbers
        (run / "preview_error.txt").write_text(repr(exc) + "\n")
    manifest = {str(p.relative_to(run)): sha256(p) for p in sorted(run.rglob("*"))
                if p.is_file() and p.name != "manifest.json" and not p.name.startswith(".")
                and not p.name.endswith(".partial")}
    jdump(run / "manifest.json", dict(files=manifest, created_by="scripts/increment15_torus.py"))
    print(results_table(rows, pairs))
    return rows


def _f(x, fmt):
    return "—" if x is None else format(x, fmt)


def results_table(rows, pairs=()):
    out = ["| Case | Cap (h) | Expected | Cobra | Verified | Certified | Classification | Flatness | Largest move (h) | "
           "Over cap (h) | Fit (h) | Bad faces | Stop | Iter. | Solve s |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r.get("cobra") is None:
            out.append(f"| {r['id']} | {r['cap_over_h']} | {r['expected']} | — ({r['attempt']}) | — | — | "
                       f"{r['classification']} | — | — | — | — | — | — | — | — |")
            continue
        bad = "topology failed" if r["bad_faces"] is None else (
            ", ".join(f"{k} {v}" for k, v in r["bad_faces"].items() if v) or "none")
        out.append(f"| {r['id']} | {r['cap_over_h']} | {r['expected']} | {r['cobra']} | {'yes' if r['verified'] else 'no'} | "
                   f"{'yes' if r['certified'] else 'no'} | {r['classification']} | {_f(r['flatness'], '.2e')} | "
                   f"{_f(r['max_move_over_h'], '.4f')} | {_f(r['cap_excess_over_h'], '.4f')} | {_f(r['fit_over_h'], '.4f')} | "
                   f"{bad} | {r['stop']} | {r['iterations']} | {r['seconds']['solve']:.1f} |")
    local = [r for r in rows if r.get("local")]
    if local:
        out += ["", "Twisted patches only (faces with a twisted corner and all their corners; surface region one "
                "cell past the twist):", "",
                "| Case | Faces | Flatness | Not flat | Bad shape | Short edges | Flipped | Largest move (h; m) | "
                "Panels to torus, 8 / 16 (h) | Torus to panels, 256x64 / 512x128 (h) |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        for r in local:
            L = r["local"]
            p8, p16 = (L["panels_to_torus"][k]["max_over_h"] for k in ("8", "16"))
            t1, t2 = (L["torus_to_panels"][k]["max_over_h"] for k in ("256x64", "512x128"))
            out.append(f"| {r['id']} | {L['faces']} | {L['flatness']:.2e} | {L['flat_failing']} | {L['shape_failing']} | "
                       f"{L['short_edges']} | {L['flipped']} | {L['max_move_over_h']:.4f}; {L['max_move_m']:.4f} | "
                       f"{p8:.4f} / {p16:.4f} | {t1:.4f} / {t2:.4f} |")
    if pairs:
        out += ["", "Reflection pairs (the specification asks for any asymmetry to be explained):", "",
                "| Pair | Cap (h) | Cobra statuses | Classifications | Asymmetric | What differs |",
                "|---|---|---|---|---|---|"]
        for q in pairs:
            out.append(f"| {q['pair'][0]} / {q['pair'][1]} | {q['cap_over_h']} | {q['status'][0]} / {q['status'][1]} | "
                       f"{q['classification'][0]} / {q['classification'][1]} | {'yes' if q['asymmetric'] else 'no'} | "
                       f"{', '.join(q['differing']) or '—'} |")
    return "\n".join(out) + "\n"


def write_previews(run, plan, rows):
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    import rhino3dm as r3

    done = [r for r in rows if r.get("cobra") is not None]
    if not done:
        return
    cols = 5
    nrow = -(-len(done) // cols)
    fig = plt.figure(figsize=(4 * cols, 4.2 * nrow), facecolor="white")
    fig.suptitle("Increment 15: Cobra's returned meshes. Grey: flat to 1e-10 and valid. Orange: not flat. "
                 "Red: invalid panel or over the cap.", fontsize=13, weight="bold")
    model = r3.File3dm()
    model.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    for n, r in enumerate(done):
        V0, F = vf.read_obj(run / "inputs" / f"{r['layout']}.obj")
        V, Fr = vf.read_obj(run / "cases" / r["id"] / "result.obj")
        v = json.loads((run / "cases" / r["id"] / "verification.json").read_text())
        colour = np.tile([0.78, 0.78, 0.78, 1.0], (len(Fr), 1))
        bad = set()
        if v["topology"]["passed"]:
            colour[v["flatness"]["failing_faces"]] = [0.95, 0.6, 0.2, 1.0]
            bad = set(v["shape"]["nonconvex_or_degenerate_faces"]) | set(v["shape"]["angle_faces"]) | \
                set(v["orientation"]["flipped_faces"])
            over = set(v["movement"]["over_cap"])
            bad |= {f for f in range(len(Fr)) if over & set(Fr[f].tolist())}
        else:
            bad = set(range(len(Fr)))
        if bad:
            colour[sorted(bad)] = [0.85, 0.15, 0.15, 1.0]
        ax = fig.add_subplot(nrow, cols, n + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(V[Fr], facecolors=colour, edgecolors="#444444", linewidths=0.1))
        lim = plan["torus"]["R_m"] + plan["torus"]["r_m"] + 0.5
        ax.set_xlim(-lim, lim), ax.set_ylim(-lim, lim), ax.set_zlim(-lim, lim)
        ax.set_box_aspect((1, 1, 1), zoom=1.4)
        ax.view_init(elev=35, azim=-35)
        ax.set_axis_off()
        ax.set_title(f"{r['id']} (cap {r['cap_over_h']}h)\nexpected {r['expected']}; Cobra {r['cobra']}\n"
                     f"{r['classification']}", fontsize=9)
        dx, dy = 20.0 * (n % cols), -20.0 * (n // cols)
        for name, P, FF, rgb in ((f"{r['id']} input", V0, F, (90, 90, 90)),
                                 (f"{r['id']} Cobra result", V, Fr, (30, 110, 160))):
            layer = r3.Layer()
            layer.Name = name
            layer.Color = (*rgb, 255)
            li = model.Layers.Add(layer)
            mesh = r3.Mesh()
            for x, y, z in P:
                mesh.Vertices.Add(float(x + dx), float(y + dy), float(z))
            for a, b, c, d in FF:
                mesh.Faces.AddFace(int(a), int(b), int(c), int(d))
            mesh.Normals.ComputeNormals()
            attrs = r3.ObjectAttributes()
            attrs.LayerIndex = li
            attrs.Name = name
            model.Objects.AddMesh(mesh, attrs)
        if bad:
            layer = r3.Layer()
            layer.Name = f"{r['id']} invalid or over-cap panels"
            layer.Color = (210, 40, 40, 255)
            li = model.Layers.Add(layer)
            for f in sorted(bad):
                pl = r3.Polyline()
                for i in list(Fr[f]) + [Fr[f][0]]:
                    pl.Add(float(V[i, 0] + dx), float(V[i, 1] + dy), float(V[i, 2]))
                attrs = r3.ObjectAttributes()
                attrs.LayerIndex = li
                model.Objects.AddPolyline(pl, attrs)
    fig.savefig(run / "preview_results.png", dpi=100)
    plt.close(fig)
    assert model.Write(str(run / "results.3dm"), 8)
    (run / "results.3dm.note.txt").write_text("Visual file: rhino3dm stores mesh corners in single precision. "
                                              "The OBJ files are the numerical evidence.\n")


# --- checking a finished run ----------------------------------------------------------------------

def verify(run: Path):
    errors, warnings = [], []
    try:
        plan = frozen_plan(run)
    except SystemExit as exc:
        return dict(ok=False, errors=[str(exc)], warnings=warnings)
    open_cases = ledger_problems(plan, json.loads((run / "attempts.json").read_text()))
    if open_cases:                     # nothing about expected outcomes is opened for an unfinished run
        return dict(ok=False, errors=open_cases, warnings=warnings)
    try:
        label_bytes = checked_bytes(run / "labels.json", plan["labels_sha256"], "the saved labels.json")
        pt = patches(run, plan)
    except SystemExit as exc:          # stop before using anything whose hash does not match
        return dict(ok=False, errors=[str(exc)], warnings=warnings)
    files = json.loads((run / "manifest.json").read_text())["files"]
    for rel, h in files.items():
        if not (run / rel).exists():
            errors.append(f"missing {rel}")
        elif sha256(run / rel) != h:
            errors.append(f"changed since the run: {rel}")
    if errors:
        return dict(ok=False, errors=errors, warnings=warnings)
    for layout, rec in plan["inputs"].items():
        if sha256(run / "inputs" / f"{layout}.obj") != rec["sha256"]:
            errors.append(f"input {layout} differs from the plan")
    attempts = json.loads((run / "attempts.json").read_text())
    for case in plan["cases"]:
        a = attempts.get(case["id"])
        if a is None or a["status"] == "running":
            errors.append(f"{case['id']}: never attempted or never finished")
        elif a["status"] in RESULT_STATUSES:
            cdir = run / "cases" / case["id"]
            for f, h in a["files"].items():
                if sha256(cdir / f) != h:
                    errors.append(f"{case['id']}: {f} changed after the attempt")
    verifications, certificates = {}, {}
    for case in plan["cases"]:
        cert = json.loads(json.dumps(input_certificate(run, case), default=_conv))
        if cert != json.loads((run / "cases" / case["id"] / "certificate.json").read_text()):
            errors.append(f"{case['id']}: the certificate recomputes differently")
        certificates[case["id"]] = cert
        if attempts.get(case["id"], {}).get("status") in RESULT_STATUSES:
            now = json.loads(json.dumps(verify_case(run, case, plan, pt[case["layout"]]), default=_conv))
            saved = json.loads((run / "cases" / case["id"] / "verification.json").read_text())
            for k in now:
                if k != "seconds" and now[k] != saved.get(k):
                    errors.append(f"{case['id']}: verification '{k}' recomputes differently")
            verifications[case["id"]] = now
    labels = json.loads(label_bytes)["cases"]
    rows = json.loads(json.dumps(summarise(run, plan, labels, attempts, verifications, certificates), default=_conv))
    saved = json.loads((run / "results.json").read_text())
    strip = lambda rs: [{k: v for k, v in r.items() if k != "verify_s"} for r in rs]
    if strip(rows) != strip(saved["cases"]):
        errors.append("results.json does not recompute from the saved files")
    if json.loads(json.dumps(reflection_pairs(rows), default=_conv)) != saved.get("reflection_pairs"):
        errors.append("the reflection-pair comparison does not recompute")
    stale = [rel for rel, h in plan["sources"].items() if not (ROOT / rel).exists() or sha256(ROOT / rel) != h]
    warnings += [f"source {rel} has changed since this run" for rel in stale]
    return dict(ok=not errors, errors=errors, warnings=warnings, cases=len(plan["cases"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freeze", type=Path)
    ap.add_argument("--fixtures", type=Path)
    ap.add_argument("--run", type=Path)
    ap.add_argument("--verify", type=Path)
    ap.add_argument("--run-case")
    ap.add_argument("--case-run", type=Path)
    a = ap.parse_args(argv)
    if a.run_case:
        run_case_child(a.case_run, a.run_case)
        return 0
    if a.freeze:
        if not a.freeze.is_absolute() or not a.fixtures:
            raise SystemExit("--freeze needs an absolute new folder and --fixtures")
        plan = freeze(a.freeze, a.fixtures.resolve())
        print(f"frozen: {len(plan['cases'])} cases; plan sha256 {sha256(a.freeze / 'plan.json')}")
        return 0
    if a.run:
        run_all(a.run)
        return 0
    if a.verify:
        r = verify(a.verify)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
