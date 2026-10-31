"""Increment 13, P5b: keep the whole mesh valid during the solve.

Spec: INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md (draft 2, frozen). The ten extracted meshes of P5a's public run are read,
never rebuilt. Mode B replays each original solve with the new solver and triangle_faces=None, and must reproduce its final.txt
byte for byte. Mode W fixes only the four corners and gives the solver the triangles. Each of the 20 solves runs once.

  python scripts/increment13_p5b.py --out runs/increment13_p5b_<date>
  python scripts/increment13_p5b.py --verify <folder>

Each solve runs in its own child process. P5a's checkpoint did not pass, and nothing here changes that.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import increment12_p5a as p5a  # noqa: E402
from increment12_p5a import cmp, fm, p1b, pf, planarity_residuals, ts  # noqa: E402
from facade_copilot.planarize.constrained import TRIANGLE_RATIO, solve_constrained, triangle_reference  # noqa: E402

REFERENCE = ROOT / "runs/increment12_p5a_20261030c"
REFERENCE_MANIFEST_SHA256 = "be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934"   # pinned before any run
MESHES = ("K_T1", "K_T2", "K_T3", "K_T4", "K_T5", "C_T2", "C_T3", "C_T4", "C_T5", "C_T6")
REFERENCE_FILES = ("solver_input.npz", "clean.json", "final.txt", "triangulation.npz")
STATUSES = ("REPRODUCED", "DIFFERS", "IMPOSSIBLE_SETUP", "SOLVED", "QUALIFYING_ONLY", "NOT_SOLVED", "TIMEOUT", "INTERRUPTED", "ERROR")
TARGETS = ("K_T1", "K_T2", "K_T4", "C_T4")     # a stated target, not a gate
_ARRAYS = ("V", "Q", "T", "UV", "tag_side", "tag_corner", "tag_run", "old", "origin_q", "origin_t")


def _case(mode, mesh):
    field, surface = mesh.split("_")
    return dict(id=f"{mode}_{mesh}", mode=mode, mesh=mesh, field=field, surface=surface)


PLANS = dict(public=[_case("B", m) for m in MESHES] + [_case("W", m) for m in MESHES],
             synthetic=[_case("B", "K_D0"), _case("W", "K_D0")])


def _reference_digests(reference, plan):
    return {m: {f: pf.sha256(reference / "cases" / m / f) for f in REFERENCE_FILES} for m in sorted({c["mesh"] for c in PLANS[plan]})}


def _plan_record(plan, reference, manifest_sha):
    return pf.jsonable(dict(plan=plan, cases=PLANS[plan], reference=reference.name, reference_manifest_sha256=manifest_sha, triangle_ratio=TRIANGLE_RATIO,
                            reference_files=_reference_digests(reference, plan), solve_slot_s=p5a.SLOTS["solve"], solve_allowance_s=p5a.SOLVE_ALLOWANCE_S,
                            targets=TARGETS, solver_config={c["surface"]: cmp._cfg(p5a.config(c["surface"])) for c in PLANS[plan]}))


def reference_problems(reference, plan, pinned):
    """Reasons the reference cannot be used: a changed manifest, or a file that no longer matches it."""
    bad = []
    if pf.sha256(reference / "manifest.json") != pinned:
        return [f"{reference.name}/manifest.json is not the pinned one"]
    listed = json.loads((reference / "manifest.json").read_text())["files"]
    for m in sorted({c["mesh"] for c in PLANS[plan]}):
        for f in REFERENCE_FILES:
            rel = f"cases/{m}/{f}"
            if rel not in listed or pf.sha256(reference / rel) != listed[rel]:
                bad.append(f"{rel} does not match the reference manifest")
    return bad


def start_problem(case, reference):
    """A mode's start: the reference's arrays and chains, with that mode's assignment. Pure, so --verify repeats it."""
    inp, chains = p5a.load_input(reference / "cases" / case["mesh"])
    out = {k: inp[k] for k in inp}
    if case["mode"] == "W":
        out["fixed"] = np.flatnonzero(inp["tag_corner"] >= 0)
        out["sliding"] = np.flatnonzero(inp["tag_side"] >= 0)
        out["side_of"] = inp["tag_side"][out["sliding"]]
        out["triangle_faces"] = inp["T"]
    return out, chains


def setup_problems(case, inp, chains):
    """Mode W's necessary checks: a failure proves the set-up impossible; a pass proves nothing."""
    s, L = p5a.surface(case["surface"]), p5a.limits(case["surface"])
    why = []
    p = inp["V"][inp["T"]]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    if len(area) and not (np.isfinite(area).all() and (area > 0).all()):
        why.append(f"{int((~(np.isfinite(area) & (area > 0))).sum())} triangles have zero or non-finite starting area")
    curves = [fm.side_curve(s, k) for k in range(4)]
    why += fm.setup_checks(inp["V"], inp["Q"].tolist(), inp["T"].tolist(), p5a._tags(inp), inp["fixed"], curves, L["edge_min"],
                           lambda q: planarity_residuals(inp["V"], np.array([q]))["norm_max"] <= p5a.FLAT_GATE)
    return why


def stage_solve(case, cdir, reference):
    inp, chains = start_problem(case, reference)
    name = case["surface"]
    t0 = time.perf_counter()
    stamps, hit = [], [False]

    def progress(it, *a):
        stamps.append(round(time.perf_counter() - t0, 3))
        hit[0] = stamps[-1] >= p5a.SLOTS["solve"]
        return not hit[0]

    res = solve_constrained(inp["V"], inp["Q"], chains, p5a.surface(name).project, p5a.config(name), outline_ids=inp["sliding"],
                            outline_project=p5a.outline_projector(name, inp["side_of"]), fixed_ids=inp["fixed"], progress=progress, accept=None,
                            triangle_faces=inp.get("triangle_faces"))
    secs = round(time.perf_counter() - t0, 2)
    np.savetxt(cdir / "final.txt", res.V, fmt="%.17g")
    pf.jdump(cdir / "solver.json", pf.jsonable(dict(p1b._solver_record(res, secs, stamps), deadline_hit=hit[0])))


def _save_start(cdir, case, inp, chains):
    np.savez(cdir / "start.npz", **inp)
    pf.jdump(cdir / "chains.json", pf.jsonable(chains))
    if case["mode"] == "W":
        n0, a0 = triangle_reference(inp["V"], inp["T"])
        np.savez(cdir / "triangle_rows.npz", n0=n0, a0=a0)


def flips(inp, V):
    T = inp["T"]
    start = np.cross(inp["V"][T[:, 1]] - inp["V"][T[:, 0]], inp["V"][T[:, 2]] - inp["V"][T[:, 0]])
    now = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    return int(((start * now).sum(axis=1) < 0).sum())


def run_case(case, cdir, plan, reference):
    rec = dict(id=case["id"], mode=case["mode"], mesh=case["mesh"], field=case["field"], surface=case["surface"], stages=[], rounds=[], status=None, why="")
    try:
        return _run(case, cdir, plan, reference, rec)
    except Exception as e:
        return p5a._fault(case, cdir, rec, e)


def _run(case, cdir, plan, reference, rec):
    def stop(status, why=""):
        rec.update(status=status, why=why)
        pf.jdump(cdir / "case.json", pf.jsonable(rec))
        return rec

    st = p5a.Stages(cdir)
    rec["stages"] = st.done_list
    inp, chains = start_problem(case, reference)
    if not (case["mode"] == "W" and setup_zero_area(inp)):     # a zero-area triangle has no row to save; the set-up check stops it
        _save_start(cdir, case, inp, chains)
    rec["assignment"] = assignment_report(case, reference)
    if case["mode"] == "W":
        why = setup_problems(case, inp, chains)
        if why:
            return stop("IMPOSSIBLE_SETUP", "; ".join(why))
    st.begin("solve")
    rc, t = p5a._run([sys.executable, str(Path(__file__).resolve()), "--stage", "--case", case["id"], "--plan", plan, "--case-dir", str(cdir), "--reference", str(reference)],
                     p5a.SOLVE_ALLOWANCE_S, cdir / "log.txt")
    if rc is None:
        st.end("solve", t, "timeout")
        return stop("TIMEOUT", "solve")
    if rc != 0:
        st.end("solve", t, "error", rc)
        return stop("ERROR", "solve: failed; see log.txt")
    solver = json.loads((cdir / "solver.json").read_text())
    if solver["deadline_hit"]:
        st.end("solve", t, "timeout", 0)
        return stop("TIMEOUT", "solve")
    st.end("solve", t, "ok", 0)
    rec["solver"] = dict(qualifying=solver["qualifying"], stop=solver["stop"], iterations=solver["iterations"])
    if case["mode"] == "B":
        same = (cdir / "final.txt").read_bytes() == (reference / "cases" / case["mesh"] / "final.txt").read_bytes()
        rec["byte_identical"] = same
        return stop("REPRODUCED" if same else "DIFFERS")
    V = p5a._txt(cdir / "final.txt")
    tri = p5a._load_tri(reference / "cases" / case["mesh"] / "triangulation.npz")
    m, g, cov = p5a.judge(case, inp, chains, V, tri)
    requal, rows = p5a.qualifying_recheck(case, inp, chains, V)
    rec.update(start=p5a.start_measures(inp), measures=m, gates=g, coverage=cov, solver_qualifying_recheck=requal, rows=rows, flipped_triangles=flips(inp, V))
    return stop(p5a.label_from(requal, g))


def assignment_report(case, reference):
    """Counts, and the vertices whose role differs from the reference's (every list is empty in mode B)."""
    now, _ = start_problem(case, reference)
    was, _ = p5a.load_input(reference / "cases" / case["mesh"])
    def ids(a, b):
        return sorted(set(np.asarray(a).tolist()) - set(np.asarray(b).tolist()))
    return dict(fixed=len(now["fixed"]), sliding=len(now["sliding"]), original_fixed=len(was["fixed"]), original_sliding=len(was["sliding"]),
                released_from_fixed=ids(was["fixed"], now["fixed"]), newly_fixed=ids(now["fixed"], was["fixed"]),
                newly_sliding=ids(now["sliding"], was["sliding"]), no_longer_sliding=ids(was["sliding"], now["sliding"]))


def setup_zero_area(inp):
    p = inp["V"][inp["T"]]
    a = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    return len(a) > 0 and not (np.isfinite(a).all() and (a > 0).all())


def _source_paths():
    return p5a._source_paths() + [ROOT / "scripts/increment13_p5b.py"]


def _summary(bundle, plan, attempts, reference):
    rows = []
    for c in PLANS[plan]:
        a = attempts.get(c["id"])
        e = dict(id=c["id"], mode=c["mode"], mesh=c["mesh"], status=a["status"] if a else "not attempted", charged_s=a["charged_s"] if a else 0.0)
        path = Path(bundle) / "cases" / c["id"] / "case.json"
        if a and path.exists():
            r = json.loads(path.read_text())
            e.update({k: r[k] for k in ("why", "byte_identical", "assignment", "gates", "solver", "solver_qualifying_recheck", "flipped_triangles") if k in r})
            if "measures" in r:
                e["flatness"] = r["measures"]["flatness"]
        if c["mode"] == "W":
            p = reference / "cases" / c["mesh"] / "case.json"
            e["p5a_status"] = json.loads(p.read_text())["status"]
        rows.append(pf.jsonable(e))
    bs = [r for r in rows if r["mode"] == "B"]
    return dict(plan=plan, cases=rows, charged_s=round(sum(a["charged_s"] for a in attempts.values()), 2),
                complete=all(c["id"] in attempts and attempts[c["id"]]["status"] not in ("running", "INTERRUPTED") for c in PLANS[plan]),
                baseline_reproduced=all(r["status"] == "REPRODUCED" for r in bs),
                targets_solved={m: next((r["status"] == "SOLVED" for r in rows if r["id"] == f"W_{m}"), None) for m in TARGETS if any(c["mesh"] == m for c in PLANS[plan])})


def create(bundle: Path, plan="public", reference=REFERENCE, pinned=REFERENCE_MANIFEST_SHA256):
    bad = reference_problems(reference, plan, pinned)
    if bad:
        raise SystemExit("refusing to run: " + "; ".join(bad))
    if bundle.exists():
        raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
    (bundle / "cases").mkdir(parents=True)
    pf.jdump(bundle / "environment.json", pf.environment())
    src = {}
    for p in _source_paths():
        rel = p.relative_to(ROOT)
        (bundle / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, bundle / "source" / rel)
        src[str(rel)] = pf.sha256(p)
    pf.jdump(bundle / "source_sha256.json", src)
    pf.jdump(bundle / "plan.json", _plan_record(plan, reference, pinned))
    attempts = {}
    pf.jdump(bundle / "attempts.json", attempts)
    for case in PLANS[plan]:
        cid = case["id"]
        cdir = bundle / "cases" / cid
        attempts[cid] = dict(status="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"), charged_s=0.0)
        pf.jdump(bundle / "attempts.json", attempts)
        cdir.mkdir(parents=True)
        rec = run_case(case, cdir, plan, reference)
        attempts[cid] = dict(status=rec["status"], started=attempts[cid]["started"], charged_s=p5a._charged(cdir, rec),
                             files={str(f.relative_to(cdir)): pf.sha256(f) for f in sorted(cdir.rglob("*")) if f.is_file()})
        pf.jdump(bundle / "attempts.json", attempts)
    summary = _summary(bundle, plan, attempts, reference)
    pf.jdump(bundle / "results.json", summary)
    man = {str(p.relative_to(bundle)): pf.sha256(p) for p in sorted(bundle.rglob("*")) if p.is_file() and p.name != "manifest.json"}
    pf.jdump(bundle / "manifest.json", dict(files=man, created_by="scripts/increment13_p5b.py"))
    return summary


# --- checking a finished folder ------------------------------------------------------------------------

def _fault_before_solve(rec):
    """A parent fault ended by _fault before any solve stage began: its one stage is the fallback it writes."""
    st = rec["stages"]
    return rec["status"] == "ERROR" and len(st) == 1 and st[0]["stage"] == "field"


def _check_stage(rec, cdir, errors, flags):
    cid, status, why = rec["id"], rec["status"], rec.get("why", "")
    st = rec["stages"]
    # on every path the log and the record tell the same story, and each recorded stage has one start and one end
    if not p5a._same_tree(p5a._stages_from_log(cdir), [{k: x.get(k) for k in ("stage", "status", "seconds", "rc")} for x in st]):
        errors.append(f"{cid}: stages.jsonl and the case record disagree")
    events = [json.loads(l) for l in (cdir / "stages.jsonl").read_text().splitlines()] if (cdir / "stages.jsonl").exists() else []
    if [(e["event"], e["stage"]) for e in events] != [(ev, x["stage"]) for x in st for ev in ("start", "end")]:
        errors.append(f"{cid}: stages.jsonl is not one {st[0]['stage'] if len(st) == 1 else 'stage'}'s start and end")
    attempt = [f for f in ("solver.json", "final.txt", "log.txt") if (cdir / f).exists()]
    if status == "IMPOSSIBLE_SETUP":
        if st or attempt:
            errors.append(f"{cid}: IMPOSSIBLE_SETUP, yet a solve is recorded")
        return
    if _fault_before_solve(rec):
        s = st[0]
        if s["status"] != "error" or s.get("rc") is not None or s["seconds"] != p5a.SLOTS["field"] or not why.startswith("field"):
            errors.append(f"{cid}: its stage ended '{s['status']}' with return code {s.get('rc')} in {s['seconds']} s, which is not how a parent fault before the solve ends")
        if attempt:
            errors.append(f"{cid}: a fault before the solve began, yet {attempt} are kept")
        claims = [k for k in ("solver", "byte_identical", "gates", "measures", "coverage", "rows", "solver_qualifying_recheck", "flipped_triangles", "start") if k in rec]
        if claims:
            errors.append(f"{cid}: a fault before the solve began, yet the record claims {claims}")
        return
    if len(st) != 1 or st[0]["stage"] != "solve":
        errors.append(f"{cid}: expected one solve stage, found {[s['stage'] for s in st]}")
        return
    s = st[0]
    if status == "ERROR" and not why.startswith("solve"):
        errors.append(f"{cid}: status ERROR ({why[:40]}) does not name its last stage (solve)")
    fits = dict(ok=s.get("rc") == 0, timeout=s.get("rc") in (None, 0), error=s.get("rc") != 0).get(s["status"], False)
    if not fits:
        errors.append(f"{cid}: solve ended '{s['status']}' with return code {s.get('rc')}")
    if (status == "TIMEOUT" and (s["status"] != "timeout" or why != "solve")) or (status in ("REPRODUCED", "DIFFERS") + p5a.GEOMETRIC and s["status"] != "ok"):
        errors.append(f"{cid}: status {status} does not fit its solve stage ({s['status']})")
    p5a._check_solve_time(cid, s, errors, flags)
    # the child returned normally: its record must exist, and fit how the stage ended
    returned = s.get("rc") == 0
    record = cdir / "solver.json"
    if returned and not (record.exists() and (cdir / "final.txt").exists()):
        errors.append(f"{cid}: a solve that returned has no solver.json or final.txt")
    if record.exists():
        hit = json.loads(record.read_text()).get("deadline_hit")
        if (s["status"] == "timeout") != bool(hit) and returned:
            errors.append(f"{cid}: solve ended '{s['status']}', but the solver's deadline record says {hit}")
        if s["status"] == "timeout" and not returned:
            errors.append(f"{cid}: an outer timeout cannot have left a solver record")


def _verify_case(bundle, case, a, reference, errors, flags):
    cid, cdir = case["id"], Path(bundle) / "cases" / case["id"]
    if a["status"] == "INTERRUPTED":
        flags.append(f"INTERRUPTED {cid}")
        return
    rec = json.loads((cdir / "case.json").read_text())
    if rec["status"] != a["status"]:
        errors.append(f"{cid}: the ledger says {a['status']}, the case says {rec['status']}")
    if rec["status"] not in STATUSES:
        errors.append(f"{cid}: unknown status {rec['status']}")
    if case["mode"] == "B" and rec["status"] in p5a.GEOMETRIC + ("IMPOSSIBLE_SETUP",) or case["mode"] == "W" and rec["status"] in ("REPRODUCED", "DIFFERS"):
        errors.append(f"{cid}: status {rec['status']} does not belong to mode {case['mode']}")
    now = {str(f.relative_to(cdir)): pf.sha256(f) for f in cdir.rglob("*") if f.is_file()}
    if now != a.get("files"):
        errors.append(f"{cid}: its files no longer match the ledger")
    if abs(p5a._charged(cdir, rec) - a["charged_s"]) > 0.011:
        errors.append(f"{cid}: charged {a['charged_s']} s, its stages add to {p5a._charged(cdir, rec)} s")
    if any(rec.get(k) != case[k] for k in ("id", "mode", "mesh", "field", "surface")):
        errors.append(f"{cid}: the case record names a different case")
    _check_stage(rec, cdir, errors, flags)
    inp, chains = start_problem(case, reference)
    if "assignment" in rec and not p5a._same_tree(rec["assignment"], assignment_report(case, reference)):
        errors.append(f"{cid}: the assignment report differs from the rule")
    before_solve = _fault_before_solve(rec)                    # setup stopped part way: what it kept is checked, what it never wrote is not asked for
    if "assignment" not in rec and not before_solve:
        errors.append(f"{cid}: no assignment report")
    if (cdir / "start.npz").exists():
        z = np.load(cdir / "start.npz")
        if set(z.files) != set(inp):
            errors.append(f"{cid}: the saved start's fields differ from the rule")
        for k, v in inp.items():
            if k in z.files and not p5a._exactly(np.asarray(v), z[k]):
                errors.append(f"{cid}: the saved start's {k} differs from the reference and the mode's rule")
    elif not (before_solve or (case["mode"] == "W" and setup_zero_area(inp))):
        errors.append(f"{cid}: start.npz is required and is missing")
    if (cdir / "chains.json").exists():
        if json.loads((cdir / "chains.json").read_text()) != pf.jsonable(chains):
            errors.append(f"{cid}: the saved chains differ from the reference")
    elif (cdir / "start.npz").exists() and not before_solve:
        errors.append(f"{cid}: chains.json is required and is missing")
    if case["mode"] == "W":
        why = setup_problems(case, inp, chains)
        if bool(why) != (rec["status"] == "IMPOSSIBLE_SETUP") and not (before_solve and why):   # the fault came before the check could stop it
            errors.append(f"{cid}: the set-up checks say {why or 'pass'}, the case says {rec['status']}")
        if (cdir / "triangle_rows.npz").exists():
            n0, a0 = triangle_reference(inp["V"], inp["T"])
            z = np.load(cdir / "triangle_rows.npz")
            if not (np.array_equal(z["n0"], n0) and np.array_equal(z["a0"], a0)):
                errors.append(f"{cid}: the saved triangle rows differ from the start")
    if (cdir / "solver.json").exists():
        p5a._check_solver(case, cdir, rec, errors, start=inp)
        v = json.loads((cdir / "solver.json").read_text())
        if "solver" in rec and any(v.get(k) != rec["solver"].get(k) for k in ("qualifying", "stop", "iterations")):
            errors.append(f"{cid}: the case record's solver summary differs from solver.json")
    final = cdir / "final.txt"
    if rec["status"] in ("REPRODUCED", "DIFFERS") + p5a.GEOMETRIC and not final.exists():
        errors.append(f"{cid}: status {rec['status']} without a final mesh")
        return
    if not final.exists():
        return
    V = p5a._txt(final)                                        # any kept final, whatever the status says
    if V.shape != inp["V"].shape or not np.isfinite(V).all():
        errors.append(f"{cid}: the final mesh does not match the start's vertices")
        return
    if case["mode"] == "B":
        same = final.read_bytes() == (reference / "cases" / case["mesh"] / "final.txt").read_bytes()
        if "byte_identical" in rec and same != rec["byte_identical"]:
            errors.append(f"{cid}: the record says byte_identical is {rec['byte_identical']}, byte comparison says {same}")
        if rec["status"] in ("REPRODUCED", "DIFFERS") and ("byte_identical" not in rec or (rec["status"] == "REPRODUCED") != same):
            errors.append(f"{cid}: the record says {rec['status']}, byte comparison says {same}")
        return
    if rec["status"] not in p5a.GEOMETRIC and not any(k in rec for k in ("gates", "measures", "coverage", "rows")):
        return
    tri = p5a._load_tri(reference / "cases" / case["mesh"] / "triangulation.npz")
    m, g, cov = p5a.judge(case, inp, chains, V, tri)
    requal, rows = p5a.qualifying_recheck(case, inp, chains, V)
    if g != rec.get("gates"):
        errors.append(f"{cid}: the recorded gates differ from the geometry: {sorted(k for k in g if g[k] != (rec.get('gates') or {}).get(k))}")
    bad = sorted(k for k in m if not p5a._same_tree(m[k], (rec.get("measures") or {}).get(k, "absent")))
    if bad:
        errors.append(f"{cid}: the recorded measures differ from the geometry: {bad}")
    for name, value, saved in (("coverage", cov, rec.get("coverage")), ("fresh rows", rows, rec.get("rows")), ("start", p5a.start_measures(inp), rec.get("start"))):
        if not p5a._same_tree(value, saved):
            errors.append(f"{cid}: the recorded {name} differs from the geometry")
    if requal != rec.get("solver_qualifying_recheck"):
        errors.append(f"{cid}: the record says solver-qualifying is {rec.get('solver_qualifying_recheck')}, the geometry says {requal}")
    if flips(inp, V) != rec.get("flipped_triangles"):
        errors.append(f"{cid}: the recorded flips differ from the geometry")
    if rec["status"] in p5a.GEOMETRIC and p5a.label_from(requal, g) != rec["status"]:
        errors.append(f"{cid}: status {rec['status']} contradicts the geometry ({p5a.label_from(requal, g)})")


def verify(bundle: Path, reference=None, pinned=REFERENCE_MANIFEST_SHA256) -> dict:
    bundle = Path(bundle)
    errors, flags = [], []
    if not (bundle / "manifest.json").exists():
        return dict(ok=False, errors=["no manifest: the run did not finish"], flags=flags)
    man = json.loads((bundle / "manifest.json").read_text())["files"]
    now = {str(p.relative_to(bundle)) for p in bundle.rglob("*") if p.is_file() and p.name != "manifest.json"}
    errors += [f"{f}: {'not in the manifest' if f in now else 'listed in the manifest but missing'}" for f in sorted(now ^ set(man))]
    errors += [f"{f}: hash mismatch" for f in sorted(now & set(man)) if pf.sha256(bundle / f) != man[f]]
    try:
        plan = json.loads((bundle / "plan.json").read_text())
        name = plan["plan"]
        src = json.loads((bundle / "source_sha256.json").read_text())
        attempts = json.loads((bundle / "attempts.json").read_text())
        results = json.loads((bundle / "results.json").read_text())
    except (OSError, ValueError, KeyError) as e:
        return dict(ok=False, errors=errors + [f"a required record cannot be read: {e}"], flags=flags)
    if name not in PLANS:
        return dict(ok=False, errors=errors + [f"unknown plan {name}"], flags=flags)
    reference = reference or REFERENCE
    errors += reference_problems(reference, name, pinned)
    if errors and any("reference manifest" in e or "pinned" in e for e in errors):
        return dict(ok=False, errors=errors, flags=flags)
    if plan != _plan_record(name, reference, pinned):
        errors.append("the plan and settings differ from the frozen ones, or from the reference's digests")
    for rel, h in src.items():
        if not (bundle / "source" / rel).exists() or pf.sha256(bundle / "source" / rel) != h:
            errors.append(f"source/{rel}: differs from its recorded digest")
    current = {str(p.relative_to(ROOT)) for p in _source_paths()}
    differs = sorted(r for r in set(src) | current if r not in src or r not in current or pf.sha256(ROOT / r) != src[r])
    if differs:
        errors.append(f"the sources differ from the current reviewed files: {differs[:6]}")
    if set(attempts) - {c["id"] for c in PLANS[name]}:
        errors.append("the ledger names cases outside the plan")
    for case in PLANS[name]:
        a = attempts.get(case["id"])
        if a is None or a["status"] == "running":
            flags.append(f"NOT ATTEMPTED {case['id']}")
            continue
        try:
            _verify_case(bundle, case, a, reference, errors, flags)
        except Exception as e:
            errors.append(f"{case['id']}: could not be checked: {type(e).__name__}: {e}")
    try:
        if not p5a._same_tree(_summary(bundle, name, attempts, reference), results):
            errors.append("results.json differs from the summary rebuilt from the checked records")
    except Exception as e:
        errors.append(f"results.json could not be rebuilt: {type(e).__name__}: {e}")
    return dict(ok=not errors, errors=errors, flags=flags)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--plan", default="public", choices=sorted(PLANS))
    ap.add_argument("--verify")
    ap.add_argument("--stage", action="store_true")
    ap.add_argument("--case")
    ap.add_argument("--case-dir")
    ap.add_argument("--reference")
    a = ap.parse_args()
    if a.stage:
        stage_solve(next(c for c in PLANS[a.plan] if c["id"] == a.case), Path(a.case_dir), Path(a.reference))
    elif a.verify:
        r = verify(Path(a.verify))
        print("VERIFY", "PASS" if r["ok"] else "FAIL")
        for e in r["errors"]:
            print("  ERROR", e)
        for f in r["flags"]:
            print("  FLAG", f)
        sys.exit(0 if r["ok"] else 1)
    else:
        if not a.out:
            ap.error("--out is required")
        s = create(Path(a.out), plan=a.plan)
        for r in s["cases"]:
            print(r["id"], r["status"], r["charged_s"], r.get("flatness", ""), r.get("flipped_triangles", ""), r.get("why", "")[:100])


if __name__ == "__main__":
    main()
