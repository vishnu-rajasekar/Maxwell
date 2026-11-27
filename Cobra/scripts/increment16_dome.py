#!/usr/bin/env python3
"""Increment 16 (INCREMENT_16_SUPPLIED_GRID_DEMO.md), part 3: freeze, run blind, seal and verify the 10 held-out cases.

    PY scripts/increment16_dome.py --freeze /absolute/new/run_folder --fixtures FIXTURE_FOLDER
    PY scripts/increment16_dome.py --run /absolute/run_folder
    PY scripts/increment16_dome.py --seal /absolute/run_folder
    PY scripts/increment16_dome.py --verify /absolute/run_folder [--audit-limit 3600]

--freeze reads only the fixture folder's manifest.json, cases.json and inputs/ (never labels.json, witnesses/ or
layout/), copies each case's surface.3dm and grid OBJ into the run folder and writes plan.json: the resolved command
line per case, the input hashes, the fixture manifest's hash (which covers the labels and witnesses), the
environment, the supervisor and check settings, and the hashes of every source file involved. --run refuses to
start if any of those hashes changed, runs each case once through scripts/cobra_assess.py (the same command the
Rhino script uses), writes the attempt ledger before each launch and never reruns. --seal and --verify refuse a
changed hash or an incomplete ledger before reading the labels; --seal then classifies each case against its
label; --verify recomputes every certificate, check, state and classification from the saved inputs and outputs.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import cobra_assess as ca  # noqa: E402
import increment15_torus as r15  # noqa: E402
import increment16_verify as dv  # noqa: E402

PLAN_VERSION = "increment16-plan-1"
SOURCES = ["src/facade_copilot/**/*.py", "scripts/cobra_assess.py", "scripts/increment16_verify.py",
           "scripts/increment15_verify.py", "scripts/increment15_torus.py", "scripts/increment16_dome.py"]
AUDIT_LIMIT_S = 3600.0


def source_hashes():
    out = {}
    for g in SOURCES:
        for p in sorted(ROOT.glob(g)):
            if "__pycache__" not in p.parts:
                out[str(p.relative_to(ROOT))] = r15.sha256(p)
    return out


def frozen_plan(run: Path):
    data = (run / "plan.json").read_bytes()
    if r15.sha256_bytes(data) != (run / "plan.sha256").read_text().strip():
        raise SystemExit("plan.json changed after it was frozen")
    return json.loads(data)


def freeze(run: Path, fixtures: Path):
    if run.exists():
        raise SystemExit(f"refusing to write into existing {run}")
    man = json.loads((fixtures / "manifest.json").read_text())
    cases = json.loads(r15.checked_bytes(fixtures / "cases.json", man["files"]["cases.json"], "cases.json"))
    run.mkdir(parents=True)
    plan_cases = []
    L = cases["limits"]
    for c in cases["cases"]:
        cdir = run / "cases" / c["id"] / "input"
        cdir.mkdir(parents=True)
        for src, name in ((f"inputs/surface.3dm", "surface.3dm"), (f"inputs/{c['layout']}.obj", "grid.obj")):
            data = r15.checked_bytes(fixtures / src, man["files"][src], src)
            (cdir / name).write_bytes(data)
        out = run / "cases" / c["id"] / "out"
        argv = ["--surface", str(cdir / "surface.3dm"), "--grid", str(cdir / "grid.obj"), "--units", L["units"],
                "--cap", f"{c['cap_over_h']!r}h", "--fit", L["fit"], "--edge-min", L["edge_min"],
                "--angle-min", L["angle_min"], "--flatness", L["flatness"], "--perimeter", L["perimeter"],
                "--out", str(out)]
        plan_cases.append(dict(id=c["id"], layout=c["layout"], cap_over_h=c["cap_over_h"], argv=argv,
                               inputs={n: r15.sha256(cdir / n) for n in ("surface.3dm", "grid.obj")}))
    plan = dict(version=PLAN_VERSION, fixtures=str(fixtures), fixture_manifest_sha256=r15.sha256(fixtures / "manifest.json"),
                labels_sha256=man["files"]["labels.json"],
                witnesses_sha256={k: v for k, v in man["files"].items() if k.startswith("witnesses/")},
                cases=plan_cases, python=sys.executable, command="scripts/cobra_assess.py",
                supervisor=dict(solve_limit_s=ca.SOLVE_LIMIT_S, save_margin_s=ca.SAVE_MARGIN_S, kill_s=ca.KILL_S,
                                check_limit_s=ca.CHECK_LIMIT_S, check_kill_s=ca.CHECK_KILL_S),
                check_work=dict(point_budget=dv.POINT_BUDGET, pair_budget=dv.PAIR_BUDGET, exact_budget=dv.EXACT_BUDGET,
                                panel_sub=[dv.PANEL_SUB0, dv.PANEL_SUB_MAX], patch_grid=[dv.PATCH_GRID0, dv.PATCH_HALVINGS],
                                allowance=[dv.ALLOW_RATIO, dv.ALLOW_FLOOR_M]),
                environment=r15.environment(), sources=source_hashes())
    data = (json.dumps(plan, indent=1, sort_keys=True, default=r15._conv) + "\n").encode()
    (run / "plan.json").write_bytes(data)
    (run / "plan.sha256").write_text(r15.sha256_bytes(data) + "\n")
    r15.save_ledger(run, {})
    return plan


def plan_problems(run: Path, plan):
    bad = []
    for c in plan["cases"]:
        for n, h in c["inputs"].items():
            if r15.sha256(run / "cases" / c["id"] / "input" / n) != h:
                bad.append(f"{c['id']}: input {n} changed")
    now = source_hashes()
    bad += [f"source {r} changed" for r, h in plan["sources"].items() if now.get(r) != h]
    bad += [f"source {r} added" for r in sorted(set(now) - set(plan["sources"]))]
    return bad


HELD = ("labels.json", "witnesses")


def hold_answers(fx: Path):
    """Move the labels and witnesses into a folder with a random name next to the fixture folder while the cases run.
    Its name is printed to this console only, never written where a case process is told to look. (This session
    cannot start the case processes in an operating-system sandbox, so this is the strongest separation available;
    no code path of the command reads either file.)"""
    hold = fx.parent / f".held-{secrets.token_hex(8)}"
    hold.mkdir()
    for name in HELD:
        if (fx / name).exists():
            os.replace(fx / name, hold / name)
    print(f"labels and witnesses are held at {hold} until the attempts end", flush=True)
    return hold


def restore_answers(fx: Path, hold: Path, plan):
    for name in HELD:
        if (hold / name).exists():
            os.replace(hold / name, fx / name)
    hold.rmdir()
    r15.checked_bytes(fx / "labels.json", plan["labels_sha256"], "labels.json")
    for rel, h in plan["witnesses_sha256"].items():
        r15.checked_bytes(fx / rel, h, rel)


def run_all(run: Path):
    with r15.RunLock(run):
        plan = frozen_plan(run)
        bad = plan_problems(run, plan)
        if bad:
            raise SystemExit("the frozen plan no longer matches: " + "; ".join(bad))
        attempts = json.loads((run / "attempts.json").read_text())
        fx = Path(plan["fixtures"])
        hold = hold_answers(fx)
        try:
            _run_cases(run, plan, attempts)
        finally:
            restore_answers(fx, hold, plan)


def _run_cases(run, plan, attempts):
        for c in plan["cases"]:
            if c["id"] in attempts:
                continue                                         # each case is attempted once, never rerun
            attempts[c["id"]] = dict(started=time.time(), status="started")
            r15.save_ledger(run, attempts)
            t0 = time.monotonic()
            with open(run / "cases" / c["id"] / "command_log.txt", "w") as log:
                rc = subprocess.run([plan["python"], str(ROOT / plan["command"]), *c["argv"]], stdout=log,
                                    stderr=subprocess.STDOUT).returncode
            out = run / "cases" / c["id"] / "out"
            rep = json.loads((out / "report.json").read_text()) if (out / "report.json").exists() else None
            files = {str(p.relative_to(out)): r15.sha256(p) for p in sorted(out.rglob("*"))
                     if p.is_file() and p.name != ".lock"} if out.exists() else {}
            attempts[c["id"]] = dict(attempts[c["id"]], status="attempted", returncode=rc,
                                     wall_s=round(time.monotonic() - t0, 3), files=files,
                                     attempt=None if rep is None else rep["attempt"]["status"],
                                     state=None if rep is None else rep["state"], rule=None if rep is None else rep["rule"])
            r15.save_ledger(run, attempts)
            print(c["id"], attempts[c["id"]]["attempt"], "|", attempts[c["id"]]["state"], flush=True)


def ledger_problems(run: Path, plan):
    attempts = json.loads((run / "attempts.json").read_text())
    bad = [f"{c['id']}: not attempted" for c in plan["cases"] if attempts.get(c["id"], {}).get("status") != "attempted"]
    for c in plan["cases"]:
        a = attempts.get(c["id"], {})
        out = run / "cases" / c["id"] / "out"
        for rel, h in a.get("files", {}).items():
            if not (out / rel).exists() or r15.sha256(out / rel) != h:
                bad.append(f"{c['id']}: output {rel} missing or changed")
    return bad, attempts


def classify(label, rule):
    """The benchmark reading of one case: its label against the state shown."""
    if rule in (1, 2):
        return "no result (error or stopped with nothing kept)"
    if rule in (3, 4, 5, 11):
        return "contradiction"
    if label == "feasible":
        return {6: "known repair verified", 7: "repair claimed but rejected", 8: "repair claimed, not verified",
                9: "false obstruction", 10: "obstruction claimed, not confirmed"}.get(rule, "known repair missed")
    if label == "infeasible":
        return {9: "obstruction certified", 10: "obstruction claimed, not confirmed"}.get(
            rule, "certified obstruction not reported")
    return {6: "open case: verified repair", 7: "open case: repair claimed but rejected",
            8: "open case: repair claimed, not verified", 9: "open case ruled out",
            10: "open case: obstruction claimed, not confirmed"}.get(rule, "open case: no qualifying repair found")


def evidence_problems(rep):
    """An auditable record names what is unavailable; anything else missing fails the record check."""
    bad = []
    if rep is None:
        return ["report.json missing"]
    for key in ("state", "rule", "attempt", "independent_certificate", "reference_match", "unavailable_evidence"):
        if key not in rep:
            bad.append(f"report lacks {key}")
    if rep.get("cobra") is None and "Cobra's record" not in rep.get("unavailable_evidence", []):
        bad.append("Cobra's record is missing without being declared unavailable")
    if rep.get("independent_check") is None and rep.get("reference_match", {}).get("approved") == "dome" \
            and rep.get("cobra") is not None and "independent check" not in rep.get("unavailable_evidence", []):
        bad.append("the independent check is missing without being declared unavailable")
    return bad


def build_row(c, label, attempt, cobra, cert, check, state, rule, h):
    """One results row. seal builds it from the report; verify builds it again from recomputed evidence."""
    chk = check or {}
    fit = chk.get("fit", {})
    flat = chk.get("flatness", {})
    return dict(id=c["id"], cap_over_h=c["cap_over_h"], label=label["label"], attempt=attempt["status"],
                stopped_by=attempt.get("stopped_by"), result_source=attempt.get("result_source"),
                cobra=None if cobra is None else cobra["status"], state=state, rule=rule,
                reading=classify(label["label"], rule), certificate_faces=cert["faces"],
                label_certificate_faces=label["certificate"]["faces"], check_verdict=chk.get("verdict"),
                check_failed=chk.get("failed"), check_unresolved=chk.get("unresolved_parts"),
                check_interrupted=chk.get("interrupted"),
                fit_largest_over_h=None if fit.get("largest_sample_m") is None else fit["largest_sample_m"] / (h / 1.0),
                fit_lower_over_h=fit.get("lower_over_h"), fit_upper_over_h=fit.get("upper_over_h"),
                flatness=flat.get("normalized_max"), warped_panels=None if not flat else len(flat.get("over", [])),
                move_over_h=None if "movement" not in chk else chk["movement"]["max"] / h,
                solve_s=(cobra or {}).get("seconds", {}).get("solve"),
                iterations=(cobra or {}).get("solver", {}).get("iterations"))


def reconstruct_attempt(out: Path, req, recorded):
    """The attempt's status from the files the case left (the launch time and stop cause come from the record)."""
    cdir = out / "case"
    names = {p.name for p in cdir.iterdir()} if cdir.exists() else set()
    if ca.result_in_time(cdir, req, recorded.get("launched", float("-inf"))):
        return "completed"
    if any(n.startswith(("incomplete_", "failed_rebuild_")) for n in names):
        return "error"
    if "solve_start.json" not in names:
        return "timeout" if (recorded.get("stopped_by") or "").startswith("launch watchdog (the") else "error"
    if (cdir / "case.json").exists() and json.loads((cdir / "case.json").read_text()).get("source", "").startswith("rebuilt"):
        return "stopped at the solve limit"
    if "case.json" not in names and "result.obj" not in names:
        return "stopped at the solve limit, nothing kept"
    return "unexplained"


def binding_problems(run: Path, plan, c):
    """The staged inputs and resolved limits inside the case's out folder must be the frozen ones."""
    out = run / "cases" / c["id"] / "out"
    bad = []
    for n in ("surface.3dm", "grid.obj"):
        if r15.sha256(out / "inputs" / n) != c["inputs"][n]:
            bad.append(f"{c['id']}: the staged {n} is not the frozen input")
    req = json.loads((out / "request.json").read_text())
    a = c["argv"]
    want_cap = float(a[a.index("--cap") + 1][:-1]) * req["h"]
    if req["limits"]["cap"] != want_cap or req["units"] != a[a.index("--units") + 1]:
        bad.append(f"{c['id']}: the resolved cap or units differ from the frozen command line")
    if any(req[k] != plan["supervisor"][k] for k in plan["supervisor"]):
        bad.append(f"{c['id']}: the supervisor settings differ from the frozen ones")
    return bad


def _labels(plan):
    fx = Path(plan["fixtures"])
    if not (fx / "labels.json").exists():
        raise SystemExit(f"{fx / 'labels.json'} is missing")
    labels = json.loads(r15.checked_bytes(fx / "labels.json", plan["labels_sha256"], "labels.json"))["cases"]
    for rel, h in plan["witnesses_sha256"].items():
        r15.checked_bytes(fx / rel, h, rel)
    return labels


def seal(run: Path):
    plan = frozen_plan(run)
    bad, attempts = ledger_problems(run, plan)
    bad += plan_problems(run, plan)
    if bad:
        raise SystemExit("refusing to seal: " + "; ".join(bad))
    for c in plan["cases"]:
        bad += binding_problems(run, plan, c)
    if bad:
        raise SystemExit("refusing to seal: " + "; ".join(bad))
    labels = _labels(plan)
    rows = []
    for c in plan["cases"]:
        rep = json.loads((run / "cases" / c["id"] / "out" / "report.json").read_text())
        row = build_row(c, labels[c["id"]], rep["attempt"], rep.get("cobra"), rep["independent_certificate"],
                        rep.get("independent_check"), rep["state"], rep["rule"], rep["h"])
        row["evidence_problems"] = evidence_problems(rep)
        rows.append(row)
    results = dict(rows=rows, complete=True, record_ok=not any(r["evidence_problems"] for r in rows),
                   certificate_lists_agree=all(r["certificate_faces"] == r["label_certificate_faces"] for r in rows))
    ca.jwrite(run / "results.json", results)
    files = {str(q.relative_to(run)): r15.sha256(q) for q in sorted(run.rglob("*"))
             if q.is_file() and q.name not in (".lock", "manifest.json")}
    ca.jwrite(run / "manifest.json", dict(files=files))
    return results


def verify(run: Path, audit_limit_s=AUDIT_LIMIT_S):
    """Recompute every case from its saved inputs and outputs and compare the whole sealed row, the report and the
    ledger with the recomputation."""
    errors, warnings, audits = [], [], {}
    try:
        plan = frozen_plan(run)
    except SystemExit as e:
        return dict(ok=False, errors=[str(e)])
    bad, attempts = ledger_problems(run, plan)
    if bad:
        return dict(ok=False, errors=bad)
    man = json.loads((run / "manifest.json").read_text())["files"]
    for rel, h in man.items():
        if not (run / rel).exists() or r15.sha256(run / rel) != h:
            errors.append(f"changed since the seal: {rel}")
    for c in plan["cases"]:
        errors += binding_problems(run, plan, c)
    if errors:
        return dict(ok=False, errors=errors)
    try:
        labels = _labels(plan)
    except (SystemExit, OSError) as e:
        return dict(ok=False, errors=[f"labels or witnesses: {e}"])
    warnings += [f"source {r} has changed since this run" for r, h in plan["sources"].items()
                 if source_hashes().get(r) != h]
    sealed = {r["id"]: r for r in json.loads((run / "results.json").read_text())["rows"]}
    for c in plan["cases"]:
        out = run / "cases" / c["id"] / "out"
        rep = json.loads((out / "report.json").read_text())
        req = json.loads((out / "request.json").read_text())
        V0, F = dv.read_obj_strict(out / "inputs" / "grid.obj")
        h, L = req["h"], req["limits"]
        status = reconstruct_attempt(out, req, rep["attempt"])
        if status != rep["attempt"]["status"]:
            errors.append(f"{c['id']}: the files show attempt '{status}', the report says '{rep['attempt']['status']}'")
        attempt = dict(rep["attempt"], status=status)
        cobra = json.loads((out / "case" / "case.json").read_text()) if (out / "case" / "case.json").exists() else None
        if (cobra is None) != (rep.get("cobra") is None) or (cobra and cobra["status"] != rep["cobra"]["status"]):
            errors.append(f"{c['id']}: Cobra's saved record differs from the report")
        cert = dv.certificate(V0, F, L["cap"], h, L["flat_eps"], 1e-8)
        name, match = dv.match_reference(out / "inputs" / "surface.3dm", req["units"])
        if name != rep["reference_match"]["approved"]:
            errors.append(f"{c['id']}: the surface match differs on recomputation")
        recorded = rep.get("independent_check")
        check = None
        if recorded is not None:
            if recorded.get("interrupted"):
                check = ca.judge_check_files(out, req, recorded.get("process", {}))
                for k in ("verdict", "failed", "completed"):
                    if check.get(k) != recorded.get(k):
                        errors.append(f"{c['id']}: the interrupted check's {k} differs when judged from its files")
                V, F2 = dv.read_obj_strict(out / "case" / "result.obj")
                t0 = time.perf_counter()
                audit = dv.check(V, F2, V0, F, dv.Limits(**req["limits_ratio"]), units=req["units"], h=h, cap=L["cap"],
                                 shift_m=match["reference_shift_m"], deadline=t0 + audit_limit_s)
                audits[c["id"]] = dict(verdict=audit["verdict"], failed=audit.get("failed"),
                                       seconds=time.perf_counter() - t0)
                for part in check.get("completed", []):
                    if part in audit and audit[part]["passed"] != check[part]["passed"] and part != "fit":
                        errors.append(f"{c['id']}: completed part {part} differs on recomputation")
            else:
                V, F2 = dv.read_obj_strict(out / "case" / "result.obj")
                check = dv.check(V, F2, V0, F, dv.Limits(**req["limits_ratio"]), units=req["units"], h=h, cap=L["cap"],
                                 shift_m=match["reference_shift_m"])
                check["interrupted"] = False
        elif name == "dome" and cobra is not None:
            errors.append(f"{c['id']}: the dome case has no independent check")
        rule, state = ca.decide_state(attempt, cobra, cert, check)
        if (rule, state) != (rep["rule"], rep["state"]):
            errors.append(f"{c['id']}: recomputed state {rule} '{state}', report {rep['rule']} '{rep['state']}'")
        a = attempts[c["id"]]
        if (a.get("attempt"), a.get("state"), a.get("rule")) != (rep["attempt"]["status"], rep["state"], rep["rule"]):
            errors.append(f"{c['id']}: the ledger differs from the report")
        row = build_row(c, labels[c["id"]], attempt, cobra, cert, check, state, rule, h)
        row["evidence_problems"] = evidence_problems(rep)
        for k, v in row.items():
            if sealed[c["id"]].get(k) != v:
                errors.append(f"{c['id']}: sealed {k} {sealed[c['id']].get(k)!r} differs from recomputed {v!r}")
    return dict(ok=not errors, errors=errors, warnings=warnings, audits=audits)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freeze", type=Path)
    ap.add_argument("--fixtures", type=Path)
    ap.add_argument("--run", type=Path)
    ap.add_argument("--seal", type=Path)
    ap.add_argument("--verify", type=Path)
    ap.add_argument("--audit-limit", type=float, default=AUDIT_LIMIT_S)
    a = ap.parse_args(argv)
    for p in (a.freeze, a.run, a.seal, a.verify):
        if p is not None and not p.is_absolute():
            raise SystemExit("run folders need absolute paths")
    if a.freeze:
        freeze(a.freeze, a.fixtures)
        print("frozen", a.freeze)
    elif a.run:
        run_all(a.run)
    elif a.seal:
        r = seal(a.seal)
        for row in r["rows"]:
            print(f"{row['id']:10s} {row['label']:10s} {row['state']:60s} {row['reading']}")
        print("record ok:", r["record_ok"], "certificate lists agree:", r["certificate_lists_agree"])
    elif a.verify:
        r = verify(a.verify, a.audit_limit)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
