"""Increment 10c (P1c) harness: plan, known-answer check, ledger and budget policy, and
--verify against tampering. Uses the small synthetic plan (T4, known grid, blocking off/on)."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import increment10c_p1c as p1c  # noqa: E402
from facade_copilot import test_surfaces as ts  # noqa: E402


def _read(p):
    return json.loads(Path(p).read_text())


def _write(p, d):
    Path(p).write_text(json.dumps(d, indent=2))


def _digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _refresh(b, cid=None):
    """Recompute the hashes after a deliberate edit, so only the content checks can catch it."""
    if cid:
        a = _read(b / "attempts.json")
        d = b / "cases" / cid
        a[cid]["files"] = {f.name: _digest(f) for f in sorted(d.iterdir()) if f.is_file()}
        _write(b / "attempts.json", a)
    m = _read(b / "manifest.json")
    m["files"] = {rel: _digest(b / rel) for rel in m["files"]}
    _write(b / "manifest.json", m)


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    b = tmp_path_factory.mktemp("p1c") / "syn"
    p1c.create(b, plan="synthetic")
    return b


@pytest.fixture
def copy(bundle, tmp_path):
    c = tmp_path / "copy"
    shutil.copytree(bundle, c)
    return c


def _errors(b):
    r = p1c.verify(b)
    return r["ok"], " | ".join(r["errors"]), r["flags"]


def test_the_plan_is_24_cases_in_the_frozen_order():
    ids = [c["id"] for c in p1c.PLAN]
    assert len(ids) == 24 and ids[:4] == ["T1_k_off", "T1_k_on", "T1_r_off", "T1_r_on"] and ids[-1] == "T6_r_on"
    assert sum(p1c.has_known_answer(c) for c in p1c.PLAN) == 10


def test_settings_are_frozen_plain_flat_with_unrounded_limits():
    for c in p1c.PLAN:
        cfg = p1c.config(c)
        L = ts.limits(ts.SURFACES[c["surface"]])
        assert (cfg.edge_min, cfg.edge_max, cfg.departure_max, cfg.aspect_max) == \
            (L["edge_min"], L["edge_max"], L["departure_max"], L["aspect_max"])
        assert not cfg.circularity and cfg.w_fair == 1.0 and cfg.turn_max_deg == 20.0 and cfg.length_ratio_max == 1.5
        assert cfg.iters_main + cfg.iters_polish == 200 and cfg.blocking_limit == c["blocking"]


@pytest.mark.parametrize("T", ["T1", "T2", "T3", "T5"])
def test_known_answer_passes_its_own_case(T, tmp_path):
    rec = p1c.known_answer_check(p1c._case(T, "k", False), tmp_path / T)
    assert rec["passed"] and rec["zero_step"]["qualifying"] and rec["rows"]["ok"]
    assert all(rec["gates"].values()) and all(rec["end_gates"].values())


def test_the_rows_check_uses_the_disturbed_seed_reference(monkeypatch):
    case = p1c._case("T4", "k", False)
    s = ts.SURFACES["T4"]
    K, V0 = ts.known_grid(s), ts.seed(s, "k")
    built = []
    real = p1c.Problem

    def spy(V, *a, **k):
        built.append(np.array(V))
        return real(V, *a, **k)
    monkeypatch.setattr(p1c, "Problem", spy)
    p1c.rows_at(case, V0, K)
    assert np.array_equal(built[0], V0)


def test_synthetic_run_verifies(bundle):
    ok, err, flags = _errors(bundle)
    assert ok, err
    res = _read(bundle / "results.json")
    assert res["complete"] and all(c["status"] == "completed" for c in res["cases"])
    assert all(a["cap_s"] == p1c.SOLVE_CAP_S for a in _read(bundle / "attempts.json").values())
    for c in res["cases"]:
        assert len(c["measures"]["diagonal"]) == 100 and "known_grid_distance_max_m" in c["measures"]


def _move_vertex(f, k, dx):
    lines = f.read_text().splitlines()
    i = [n for n, l in enumerate(lines) if l.startswith("v ")][k]
    x, y, z = map(float, lines[i].split()[1:4])
    lines[i] = f"v {x + dx} {y} {z}"
    f.write_text("\n".join(lines) + "\n")


def test_tampered_final_geometry_is_caught(copy):
    cid = "T4_k_off"
    _move_vertex(copy / "cases" / cid / "final.obj", 60, 50.0)       # an interior vertex, 50 mm
    _refresh(copy, cid)
    ok, err, _ = _errors(copy)
    assert not ok and "recompute" in err and "solver-qualifying" in err


def test_a_final_without_its_faces_is_refused(copy):                  # review R1
    cid = "T4_k_off"
    f = copy / "cases" / cid / "final.obj"
    f.write_text("\n".join(l for l in f.read_text().splitlines() if not l.startswith("f ")) + "\n")
    _refresh(copy, cid)
    ok, err, _ = _errors(copy)
    assert not ok and "faces differ" in err


def test_a_moved_locked_corner_is_refused(copy):                      # review R2
    cid = "T4_k_off"
    _move_vertex(copy / "cases" / cid / "final.obj", 0, 5.0)
    _refresh(copy, cid)
    ok, err, _ = _errors(copy)
    assert not ok and "locked corner moved" in err


def test_a_false_qualification_label_in_both_copies_is_refused(copy):  # review R3
    cid = "T4_k_off"
    rec = _read(copy / "cases" / cid / "case.json")
    rec["solver"]["qualifying"] = False
    _write(copy / "cases" / cid / "case.json", rec)
    res = _read(copy / "results.json")
    res["cases"][0]["solver_qualifying"] = False
    _write(copy / "results.json", res)
    _refresh(copy, cid)
    ok, err, _ = _errors(copy)
    assert not ok and "not solver-qualifying, but the returned geometry qualifies" in err


def test_an_undercharged_interruption_is_refused(copy, monkeypatch):  # review R4
    a = _read(copy / "attempts.json")
    res = _read(copy / "results.json")
    a["T4_k_on"] = dict(status="interrupted", started=a["T4_k_on"]["started"], charged_s=1.0,
                        cap_s=p1c.SOLVE_CAP_S, charge_note=p1c.INTERRUPTED_NOTE)
    res["cases"][1] = dict(res["cases"][1], status="interrupted", charged_s=1.0, charge_note=p1c.INTERRUPTED_NOTE,
                           label=None)
    res["charged_s"] = round(sum(x["charged_s"] for x in a.values()), 2)
    res["complete"] = False
    _write(copy / "attempts.json", a)
    _write(copy / "results.json", res)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and "interrupted but charged 1.0 s" in err
    _reopen(copy, {"T4_k_off", "T4_k_on"})
    _write(copy / "attempts.json", a)
    monkeypatch.setattr(p1c.subprocess, "run", lambda *x, **k: pytest.fail("a launch was attempted"))
    before = {f: _digest(f) for f in copy.rglob("*") if f.is_file()}
    with pytest.raises(SystemExit, match="damaged"):
        p1c.create(copy, resume=True)
    assert before == {f: _digest(f) for f in copy.rglob("*") if f.is_file()}


def test_diagonal_values_carry_each_panels_validity_mark():           # review R5
    case = p1c._case("T4", "k", False)
    s = ts.SURFACES["T4"]
    V0 = ts.seed(s, "k")
    V = ts.known_grid(s).copy()
    V[60] = V[60] + 3.0 * s.normal(*ts.param_grid(s, "k", 11).reshape(-1, 2)[60])   # fold the panels around vertex 60
    V[60, 0] += 4.0
    m = p1c.measures(case, V, V0)
    assert len(m["valid"]) == 100 and 0 < len(m["invalid_panels"]) < 100
    assert m["invalid_panels"] == [i for i, v in enumerate(m["valid"]) if not v]
    assert not set(m["diagonal_discrepancies"]) & set(m["invalid_panels"])


def test_a_flipped_validity_mark_is_refused(copy):
    res = _read(copy / "results.json")
    res["cases"][0]["measures"]["valid"][5] = False
    _write(copy / "results.json", res)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and "measures" in err


@pytest.mark.parametrize("field,value,needle", [
    ("label", "missed a verified feasible case", "label"),
    ("passes_all_gates", False, "passes_all_gates"),
])
def test_tampered_summary_fields_are_caught(copy, field, value, needle):
    res = _read(copy / "results.json")
    res["cases"][0][field] = value
    _write(copy / "results.json", res)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and needle in err


def test_a_tampered_diagonal_value_is_caught(copy):
    res = _read(copy / "results.json")
    res["cases"][0]["measures"]["diagonal"][7] = 0.123
    _write(copy / "results.json", res)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and "measures" in err


def test_tampered_limits_and_known_answer_are_caught(copy):
    plan = _read(copy / "plan.json")
    plan["limits"]["T4"]["departure_max"] = 0.2
    _write(copy / "plan.json", plan)
    ka = _read(copy / "known_answer.json")
    ka["T4_k_off"]["rows"]["min_limit"] = 0.5
    _write(copy / "known_answer.json", ka)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and "plan.json" in err and "known-answer" in err


def test_a_changed_seed_is_caught(copy):
    cid = "T4_k_on"
    f = copy / "cases" / cid / "seed.obj"
    f.write_text(f.read_text().replace("v ", "v 1", 1))
    _refresh(copy, cid)
    ok, err, _ = _errors(copy)
    assert not ok and "seed" in err


def test_a_different_timeout_in_the_ledger_is_caught(copy):
    a = _read(copy / "attempts.json")
    a["T4_k_on"]["cap_s"] = 250.0
    _write(copy / "attempts.json", a)
    _refresh(copy)
    ok, err, _ = _errors(copy)
    assert not ok and "timeout other than" in err


def test_a_charge_over_the_allowance_is_flagged_not_hidden(copy):
    a = _read(copy / "attempts.json")
    res = _read(copy / "results.json")
    a["T4_k_on"]["charged_s"] = 400.0
    res["cases"][1]["charged_s"] = 400.0
    res["charged_s"] = round(sum(x["charged_s"] for x in a.values()), 2)
    _write(copy / "attempts.json", a)
    _write(copy / "results.json", res)
    _refresh(copy)
    ok, err, flags = _errors(copy)
    assert ok, err
    assert any("OVER ALLOWANCE T4_k_on" in f for f in flags)


# --- budget policy, resume and stopping (no solve time spent) ---------------------------------

def _reopen(copy, keep):
    """An unfinished folder: only `keep` attempts left, no manifest or results."""
    (copy / "manifest.json").unlink()
    (copy / "results.json").unlink()
    a = {k: v for k, v in _read(copy / "attempts.json").items() if k in keep}
    _write(copy / "attempts.json", a)
    for d in (copy / "cases").iterdir():
        if d.name not in keep:
            shutil.rmtree(d)
    return a


def test_earlier_charges_never_shorten_a_slot_and_nothing_is_retried(copy, monkeypatch):
    a = _reopen(copy, {"T4_k_off"})
    a["T4_k_off"].update(status="timeout", charged_s=299.0)
    a["T4_k_off"].pop("files", None)
    _write(copy / "attempts.json", a)
    shutil.rmtree(copy / "cases" / "T4_k_off")
    (copy / "cases" / "T4_k_off").mkdir()
    launches = []

    def fake_run(cmd, **kw):
        launches.append((cmd[cmd.index("--run-case") + 1], kw["timeout"]))
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(p1c.subprocess, "run", fake_run)
    s = p1c.create(copy, resume=True)
    assert launches == [("T4_k_on", p1c.SOLVE_CAP_S)]
    assert [c["status"] for c in s["cases"]] == ["timeout", "timeout"]
    assert [c["label"] for c in s["cases"]] == ["ran out of time on a verified feasible case"] * 2
    ok, err, flags = _errors(copy)
    assert ok, err
    assert "TIMEOUT T4_k_off" in flags and "TIMEOUT T4_k_on" in flags


def test_an_overrunning_child_times_out_at_the_fixed_slot(tmp_path, monkeypatch):
    monkeypatch.setattr(p1c, "SOLVE_CAP_S", 0.2)          # far below a child's start-up time
    b = tmp_path / "t"
    s = p1c.create(b, plan="synthetic")
    att = _read(b / "attempts.json")
    assert [c["status"] for c in s["cases"]] == ["timeout", "timeout"]
    assert all(x["cap_s"] == 0.2 for x in att.values())
    ok, err, _ = _errors(b)
    assert ok, err


def test_an_interrupted_attempt_is_charged_the_slot_and_never_solved_again(copy, monkeypatch):
    a = _reopen(copy, {"T4_k_off", "T4_k_on"})
    a["T4_k_on"] = dict(status="running", started=a["T4_k_on"]["started"], charged_s=0.0, cap_s=p1c.SOLVE_CAP_S)
    _write(copy / "attempts.json", a)
    monkeypatch.setattr(p1c.subprocess, "run", lambda *x, **k: pytest.fail("a launch was attempted"))
    s = p1c.create(copy, resume=True)
    c = s["cases"][1]
    assert c["status"] == "interrupted" and c["charged_s"] == p1c.SOLVE_CAP_S and "charge_note" in c
    assert not s["complete"]


def test_a_failed_known_answer_check_stops_the_run_before_any_solve(tmp_path, monkeypatch):
    real = p1c.known_answer_check
    monkeypatch.setattr(p1c, "known_answer_check", lambda c, d: dict(real(c, d), passed=False))
    real_run = subprocess.run

    def trap(cmd, *x, **k):                               # other subprocesses (git, for the environment) pass
        if "--run-case" in cmd:
            pytest.fail("a solve was launched")
        return real_run(cmd, *x, **k)
    monkeypatch.setattr(p1c.subprocess, "run", trap)
    b = tmp_path / "unfair"
    with pytest.raises(SystemExit, match="unfair"):
        p1c.create(b, plan="synthetic")
    assert _read(b / "attempts.json") == {}
    assert "known-answer check failed" in _read(b / "results.json")["note"]
