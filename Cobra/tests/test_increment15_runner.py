"""Increment 15 runner (scripts/increment15_torus.py) on a small synthetic fixture folder.

The synthetic torus (R = 4 m, r = 1.5 m) and grids are not the benchmark's, so no benchmark input reaches
Cobra here. The independent verifier's torus constants are switched to the synthetic torus for these tests."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import increment15_torus as run15  # noqa: E402
import increment15_verify as vf  # noqa: E402

R_T, r_T = 4.0, 1.5


def grid(m=24, n=12):
    u, v = np.meshgrid(np.arange(m) * 2 * np.pi / m, np.arange(n) * 2 * np.pi / n, indexing="ij")
    V = np.stack(((R_T + r_T * np.cos(v)) * np.cos(u), (R_T + r_T * np.cos(v)) * np.sin(u), r_T * np.sin(v)),
                 axis=-1).reshape(-1, 3)
    ids = np.arange(m * n).reshape(m, n)
    nx = np.roll(ids, -1, axis=0)
    F = np.stack((ids, nx, np.roll(nx, -1, axis=1), np.roll(ids, -1, axis=1)), axis=-1).reshape(-1, 4)
    return V, F


@pytest.fixture
def synthetic(tmp_path, monkeypatch):
    monkeypatch.setattr(vf, "R_MAJOR", R_T)
    monkeypatch.setattr(vf, "R_MINOR", r_T)
    fx = tmp_path / "fixtures"
    for sub in ("inputs", "witnesses", "layout"):
        (fx / sub).mkdir(parents=True)
    V, F = grid()
    W = V.copy()
    k = 40
    rho = np.hypot(V[k, 0], V[k, 1])                 # lift corner k 0.15 m outward along the torus normal
    W[k] += 0.15 * (V[k] - np.array([R_T * V[k, 0] / rho, R_T * V[k, 1] / rho, 0.0])) / r_T
    run15.write_obj(fx / "inputs/S0.obj", V, F, "aligned")
    run15.write_obj(fx / "inputs/S1.obj", W, F, "one corner lifted")
    run15.write_obj(fx / "witnesses/S1.obj", V, F, "witness")
    (fx / "layout/S1.json").write_text("{}\n")
    labels = dict(cases={"S0_c": dict(expected="feasible"), "S1_tight": dict(expected="infeasible")})
    (fx / "labels.json").write_text(json.dumps(labels) + "\n")
    files = {str(p.relative_to(fx)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(fx.rglob("*")) if p.is_file()}
    (fx / "manifest.json").write_text(json.dumps(dict(files=files)) + "\n")
    cases = [dict(id="S0_c", layout="S0", cap_over_h=0.02), dict(id="S1_tight", layout="S1", cap_over_h=0.002)]
    return fx, cases, tmp_path / "run"


class Opened:
    """Records every file path opened while active (an audit hook cannot be removed, so it checks a flag)."""
    active, paths = False, []

    @classmethod
    def hook(cls, event, args):
        if cls.active and event == "open" and isinstance(args[0], (str, bytes, Path)):
            cls.paths.append(str(args[0]))


sys.addaudithook(Opened.hook)


def opened_during(fn):
    Opened.paths, Opened.active = [], True
    try:
        fn()
    finally:
        Opened.active = False
    return list(Opened.paths)


def test_freezing_reads_only_the_manifest_and_inputs(synthetic):
    fx, cases, run = synthetic
    paths = opened_during(lambda: run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120))
    in_fixtures = sorted({p for p in paths if p.startswith(str(fx))})
    assert in_fixtures == sorted({str(fx / "manifest.json"), str(fx / "inputs/S0.obj"), str(fx / "inputs/S1.obj")})
    plan = json.loads((run / "plan.json").read_text())
    assert plan["labels_sha256"] == hashlib.sha256((fx / "labels.json").read_bytes()).hexdigest()
    assert "expected" not in json.dumps(plan["cases"])
    assert run15.plan_problems(run) == []


def test_a_case_opens_only_its_run_folder(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    (run / "cases/S0_c").mkdir()
    paths = opened_during(lambda: run15.run_case_child(run, "S0_c"))
    data = [p for p in paths if not p.endswith((".py", ".pyc", ".so", ".dylib")) and "site-packages" not in p]
    assert not [p for p in data if p.startswith(str(fx))]
    outside = [p for p in data if not p.startswith(str(run / "cases/S0_c") + "/")]
    assert set(outside) <= {str(run / "plan.json"), str(run / "inputs/S0.obj")}


def test_a_changed_input_or_plan_stops_the_run(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    p = run / "inputs/S1.obj"
    p.write_text(p.read_text() + "# touched\n")
    with pytest.raises(SystemExit, match="input S1 changed"):
        run15.run_all(run)


def test_run_seal_and_verify_end_to_end(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    rows = {r["id"]: r for r in run15.run_all(run)}
    assert rows["S0_c"]["cobra"] == "repair_found" and rows["S0_c"]["classification"] == "correct repair"
    assert rows["S1_tight"]["cobra"] == "ruled_out"
    assert rows["S1_tight"]["classification"] == "correct rejection with a certificate"
    assert rows["S1_tight"]["obstruction_faces_agree"]
    assert run15.verify(run)["ok"]
    with pytest.raises(SystemExit, match="sealed"):
        run15.run_all(run)
    # a result changed afterwards is caught
    p = run / "cases/S0_c/result.obj"
    p.write_text(p.read_text().replace("v ", "v  ", 1))
    assert not run15.verify(run)["ok"]


@pytest.mark.parametrize("expected,cobra,verified,certified,want", [
    ("feasible", "repair_found", True, False, "correct repair"),
    ("feasible", "repair_found", False, False, "false repair"),
    ("feasible", "no_repair_found", False, False, "missed feasible case"),
    ("feasible", "no_repair_found", True, False, "verified repair that Cobra did not claim"),
    ("feasible", "ruled_out", False, False, "rejection the verifier's certificate does not confirm"),
    ("feasible", "no_repair_found", False, True, "defect: the verifier's certificate rules out a witnessed case"),
    ("infeasible", "ruled_out", False, True, "correct rejection with a certificate"),
    ("infeasible", "no_repair_found", False, True, "certified infeasible; Cobra found no repair but missed the certificate"),
    ("infeasible", "repair_found", False, True, "false repair (the verifier's certificate rules the cap out)"),
    ("infeasible", "ruled_out", False, False, "defect: the label's certificate does not hold in this run"),
    ("infeasible", "repair_found", True, False, "defect: a verified repair on a case labelled infeasible"),
    ("open", "repair_found", True, False, "new verified repair"),
    ("open", "no_repair_found", True, False, "new verified repair that Cobra did not claim"),
    ("open", "no_repair_found", False, False, "still open"),
    ("open", "no_repair_found", False, True, "certified infeasible; Cobra found no repair but missed the certificate"),
    ("open", "ruled_out", False, True, "ruled out (new certificate)"),
    ("open", "contradiction", False, False, "defect: Cobra contradicted its own proof"),
    ("open", "repair_found", True, True, "defect: a verified repair under a cap the certificate rules out"),
])
def test_classification(expected, cobra, verified, certified, want):
    assert run15.classify(expected, cobra, verified, certified) == want


@pytest.mark.parametrize("expected,certified,want", [
    ("feasible", False, "missed feasible case (no result)"),
    ("feasible", True, "defect: the verifier's certificate rules out a witnessed case"),
    ("infeasible", True, "no result from Cobra; the verifier's certificate rules the cap out"),
    ("infeasible", False, "defect: the label's certificate does not hold in this run"),
    ("open", False, "still open (no result)"),
])
def test_classification_without_a_result(expected, certified, want):
    assert run15.classify(expected, None, False, certified, timed_out=True) == want


def test_a_result_the_verifier_rejects_early_is_recorded_not_a_crash(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    attempts = {}
    for case in cases:
        V, F = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
        d = run / "cases" / case["id"]
        d.mkdir()
        run15.write_obj(d / "result.obj", V, F[::-1], "faces reordered")      # topology check fails at once
        run15.jdump(d / "case.json", dict(id=case["id"], status="repair_found", obstruction=dict(faces=[]),
                                          solver=dict(stop="converged", iterations=0), checks={},
                                          seconds=dict(solve=0.0)))
        attempts[case["id"]] = dict(status="completed", wall_s=0.1,
                                    files={f.name: run15.sha256(f) for f in sorted(d.iterdir())})
    run15.jdump(run / "attempts.json", attempts)
    rows = {r["id"]: r for r in run15.seal(run)}
    for r in rows.values():
        assert r["verified"] is False and r["measured"] is False and r["verifier_failed"] == ["topology"]
        assert r["flatness"] is None and r["bad_faces"] is None
    assert rows["S0_c"]["classification"] == "false repair"
    assert rows["S1_tight"]["certified"]
    assert rows["S1_tight"]["classification"] == "false repair (the verifier's certificate rules the cap out)"
    assert run15.verify(run)["ok"]


def test_a_twisted_patch_is_the_faces_round_its_twisted_corners(synthetic):
    import shutil
    fx, cases, run = synthetic
    (fx / "layout/B9.json").write_text(json.dumps(dict(twisted_vertices=[40], H_m=0.5)) + "\n")
    (run / "inputs").mkdir(parents=True)
    shutil.copyfile(fx / "inputs/S1.obj", run / "inputs/B9.obj")
    plan = dict(fixtures=str(fx), layout_sha256={"layout/B9.json": run15.sha256(fx / "layout/B9.json")})
    patch = run15.patch_of(run, plan, "B9")
    V0, F = vf.read_obj(run / "inputs/B9.obj")
    assert sorted(patch["faces"].tolist()) == sorted(np.flatnonzero((F == 40).any(axis=1)).tolist())
    h = vf.median_edge(V0, F)
    W = V0.copy()
    W[40] += [0, 0, 0.01]
    L = run15.local_scores(W, F, V0, h, patch)
    assert L["faces"] == 4 and L["corners"] == 9 and L["max_move_over_h"] == pytest.approx(0.01 / h)
    # an untwisted corner of a patch face counts too
    other = int(next(v for v in F[patch["faces"][0]] if v != 40))
    W[other] += [0, 0, 0.05]
    L = run15.local_scores(W, F, V0, h, patch)
    assert L["max_move_m"] == pytest.approx(0.05) and L["max_move_vertex"] == other
    assert set(L["panels_to_torus"]) == {"8", "16"} and set(L["torus_to_panels"]) == {"256x64", "512x128"}
    (fx / "layout/B9.json").write_text(json.dumps(dict(twisted_vertices=[41], H_m=0.5)) + "\n")
    with pytest.raises(SystemExit, match="differs"):
        run15.patch_of(run, plan, "B9")



def _fake_attempts(run, cases, statuses):
    attempts = {}
    for case in cases:
        d = run / "cases" / case["id"]
        d.mkdir(exist_ok=True)
        if statuses[case["id"]] == "completed":
            V, F = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
            run15.write_obj(d / "result.obj", V, F, "the input itself")
            run15.jdump(d / "case.json", dict(id=case["id"], status="no_repair_found", obstruction=dict(faces=[]),
                                              solver=dict(stop="time limit", iterations=0), checks={},
                                              seconds=dict(solve=0.0)))
            attempts[case["id"]] = dict(status="completed", wall_s=0.1,
                                        files={f.name: run15.sha256(f) for f in sorted(d.iterdir())})
        elif statuses[case["id"]] is not None:
            attempts[case["id"]] = dict(status=statuses[case["id"]], wall_s=360.0)
    run15.jdump(run / "attempts.json", attempts)


def test_an_unfinished_run_is_neither_sealed_nor_verified_and_no_label_is_opened(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    _fake_attempts(run, cases, {"S0_c": "completed", "S1_tight": None})
    paths = []

    def try_seal():
        with pytest.raises(SystemExit, match="never attempted"):
            run15.seal(run)
    paths += opened_during(try_seal)
    run15.jdump(run / "manifest.json", dict(files={}))
    paths += opened_during(lambda: run15.verify(run))
    assert not run15.verify(run)["ok"]
    assert not [q for q in paths if q.endswith("labels.json") or "/layout/" in q]


def test_a_timed_out_case_keeps_the_verifiers_certificate(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    _fake_attempts(run, cases, {"S0_c": "completed", "S1_tight": "timeout"})
    rows = {r["id"]: r for r in run15.seal(run)}
    r = rows["S1_tight"]
    assert r["attempt"] == "timeout" and r["cobra"] is None and r["certified"] and r["certificate_faces"] > 0
    assert r["classification"] == "no result from Cobra; the verifier's certificate rules the cap out"
    assert json.loads((run / "cases/S1_tight/certificate.json").read_text())["obstructed"]
    assert run15.verify(run)["ok"]


def test_a_pair_that_differs_only_in_its_verified_outcome_is_flagged():
    base = dict(cap_over_h=0.25, cobra="repair_found", attempt="completed", certified=False, max_move_over_h=0.1,
                fit_over_h=0.1, flatness=1e-12, iterations=5)
    rows = [dict(base, layout="A15", verified=True, classification="new verified repair"),
            dict(base, layout="A75", verified=False, classification="false repair")]
    q = run15.reflection_pairs(rows)[0]
    assert q["asymmetric"] and "classification" in q["differing"] and "verified" in q["differing"]



# --- review A3 repairs ------------------------------------------------------------------------------

def test_a_changed_plan_stops_the_seal_before_any_label_is_opened(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    _fake_attempts(run, cases, {"S0_c": "completed", "S1_tight": "completed"})
    plan = json.loads((run / "plan.json").read_text())
    plan["cases"] = plan["cases"][:1]                      # plan.sha256 left as it was
    (run / "plan.json").write_text(json.dumps(plan))

    def try_seal():
        with pytest.raises(SystemExit, match="plan.json changed"):
            run15.seal(run)
    paths = opened_during(try_seal)
    assert not [q for q in paths if q.endswith("labels.json")]
    assert not run15.verify(run)["ok"]


def test_verification_stops_at_edited_labels(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    _fake_attempts(run, cases, {"S0_c": "completed", "S1_tight": "completed"})
    run15.seal(run)
    assert run15.verify(run)["ok"]
    lab = json.loads((run / "labels.json").read_text())
    lab["cases"]["S0_c"]["expected"] = "infeasible"
    (run / "labels.json").write_text(json.dumps(lab))
    man = json.loads((run / "manifest.json").read_text())
    man["files"]["labels.json"] = run15.sha256(run / "labels.json")
    (run / "manifest.json").write_text(json.dumps(man))
    r = run15.verify(run)
    assert not r["ok"] and r["errors"] == ["the saved labels.json differs from the one named in the frozen plan"]


def test_a_second_supervisor_is_refused(synthetic):
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    with run15.RunLock(run):
        with pytest.raises(SystemExit, match="another supervisor"):
            run15.run_all(run)
        with pytest.raises(SystemExit, match="another supervisor"):
            run15.seal(run)


def test_a_live_case_process_of_an_earlier_supervisor_is_not_recovered(synthetic):
    import os
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    (run / "cases/S0_c").mkdir()
    run15.jdump(run / "attempts.json", {"S0_c": dict(status="running", started="now", pid=os.getpid())})
    with pytest.raises(SystemExit, match="still running"):
        run15.run_all(run)
    assert json.loads((run / "attempts.json").read_text())["S0_c"]["status"] == "running"


def test_a_case_stopped_at_the_solve_limit_keeps_its_last_kept_iterate(synthetic):
    fx, cases, run = synthetic
    # the solver's own deadline is set after the limit, so the supervisor has to stop the process
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=0.25, kill_s=120, save_margin_s=-60)
    rows = {r["id"]: r for r in run15.run_all(run)}
    a = json.loads((run / "attempts.json").read_text())
    assert a["S0_c"]["status"] == "completed"              # already flat: done at once
    assert a["S1_tight"]["status"] == "stopped at the solve limit"
    assert 0.25 <= a["S1_tight"]["solve_wall_s"] <= 0.25 + 0.1   # stopped at the limit, not on a later poll
    r = rows["S1_tight"]
    assert r["cobra"] == "ruled_out" and r["classification"] == "correct rejection with a certificate"
    assert r["result_source"].startswith("rebuilt by the supervisor")
    assert run15.verify(run)["ok"]



# --- review A4 repair ------------------------------------------------------------------------------

def test_a_saved_result_counts_only_inside_the_limit(tmp_path):
    d = tmp_path / "case"
    d.mkdir()
    plan = dict(solve_limit_s=10.0)
    (d / "solve_start.json").write_text(json.dumps(dict(monotonic=100.0)))
    (d / "case.json").write_text(json.dumps(dict()))
    assert not run15.result_in_time(d, plan)                  # published but never marked complete
    (d / "case_done.json").write_text(json.dumps(dict(monotonic=109.9)))
    assert run15.result_in_time(d, plan)
    (d / "case_done.json").write_text(json.dumps(dict(monotonic=110.1)))
    assert not run15.result_in_time(d, plan)


def test_a_supervisor_that_fails_before_recording_the_process_cannot_be_replaced_while_it_runs(synthetic, monkeypatch):
    import time as _time
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases, torus=(R_T, r_T), solve_limit_s=20, kill_s=120)
    original = run15.save_ledger

    def failing(r, attempts):
        if any(a.get("status") == "running" and "pid" in a for a in attempts.values()):
            raise RuntimeError("injected: the supervisor fails before it records the case process")
        return original(r, attempts)

    with monkeypatch.context() as m:
        m.setattr(run15, "save_ledger", failing)
        with pytest.raises(RuntimeError, match="injected"):
            run15.run_all(run)
    ledger = json.loads((run / "attempts.json").read_text())
    assert ledger["S0_c"]["status"] == "running" and "pid" not in ledger["S0_c"]
    with pytest.raises(SystemExit, match="another supervisor"):       # its case process still holds the lock
        run15.run_all(run)
    for _ in range(600):                                              # wait for that process to finish
        try:
            with run15.RunLock(run):
                break
        except SystemExit:
            _time.sleep(0.1)
    rows = {r["id"]: r for r in run15.run_all(run)}
    a = json.loads((run / "attempts.json").read_text())
    assert a["S0_c"]["status"] == "interrupted" and a["S1_tight"]["status"] in run15.FINISHED
    assert rows["S0_c"]["cobra"] is None



# --- review A5 repair: the case process stops itself at the limit ---------------------------------------

def test_a_slow_supervisor_cannot_let_a_case_run_past_its_limit(synthetic, monkeypatch):
    import time as _time
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases[1:], torus=(R_T, r_T), solve_limit_s=0.25, kill_s=120, save_margin_s=-60)
    original = run15.save_ledger

    def slow(r, attempts):
        if any(a.get("status") == "running" and "pid" in a for a in attempts.values()):
            _time.sleep(1.5)                                  # the supervisor is stuck writing its ledger
        return original(r, attempts)

    monkeypatch.setattr(run15, "save_ledger", slow)
    rows = {r["id"]: r for r in run15.run_all(run)}
    a = json.loads((run / "attempts.json").read_text())["S1_tight"]
    assert a["status"] == "stopped at the solve limit" and a["returncode"] == -14 and a["stopped_by"] == "its own timer"
    assert not (run / "cases/S1_tight/case_done.json").exists()
    assert rows["S1_tight"]["result_source"].startswith("rebuilt by the supervisor")



def test_the_stop_timer_works_even_if_the_launcher_ignores_its_signal(synthetic, monkeypatch):
    import signal as _signal
    import time as _time
    fx, cases, run = synthetic
    run15.freeze(run, fx, cases[1:], torus=(R_T, r_T), solve_limit_s=0.25, kill_s=120, save_margin_s=-60)
    original = run15.save_ledger

    def slow(r, attempts):
        if any(a.get("status") == "running" and "pid" in a for a in attempts.values()):
            _time.sleep(1.5)                                  # the supervisor is stuck, so only the timer can stop it
        return original(r, attempts)

    monkeypatch.setattr(run15, "save_ledger", slow)
    old = _signal.signal(_signal.SIGALRM, _signal.SIG_IGN)   # inherited by the case process
    try:
        run15.run_all(run)
    finally:
        _signal.signal(_signal.SIGALRM, old)
    a = json.loads((run / "attempts.json").read_text())["S1_tight"]
    assert a["returncode"] == -14 and a["stopped_by"] == "its own timer"
    assert a["status"] == "stopped at the solve limit"
