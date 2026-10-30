"""Increment 10b (P1b) harness: the side curves and their gates, the frozen plan,
attempt accounting, and --verify on a small synthetic folder."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
import increment10b_p1b as p1b  # noqa: E402
from facade_copilot.coverage import coverage_refinement  # noqa: E402
from facade_copilot.workflow.export import _write_obj  # noqa: E402


def test_plan_is_the_frozen_nine_solves():
    assert [c["id"] for c in p1b.PLAN] == [
        "P1B_a_plain", "P1B_a_circular", "P1B_b_plain", "P1B_b_circular", "P1B_ab_plain", "P1B_ab_circular",
        "P1B_b_QR_uniform", "P1B_b_QR_uniform_dense", "P1B_b_QR_principal_g0_long"]
    assert [c["blocking"] for c in p1b.PLAN] == [False, False, True, True, True, True, True, True, True]
    assert [c["treatment"] for c in p1b.PLAN[:6]] == ["sides", "sides", "outline", "outline", "sides", "sides"]
    assert (p1b.SOLVE_CAP_S, p1b.TOTAL_CAP_S) == (900.0, 8100.0)
    assert (p1b.COVERED_MIN, p1b.GAP_MAX_MM, p1b.H_DIVISOR, p1b.CURVE_TOL_MM, p1b.RATIO_MAX) == (0.99, 250.0, 8, 1.0, 1.5)
    assert p1b.expected_config(p1b.PLAN[2])["blocking_limit"] is True
    assert p1b.expected_config(p1b.PLAN[0])["blocking_limit"] is False


def test_sides_and_sliding_order():
    s, corners = p1b.sides(4, 3)
    idx = np.arange(12).reshape(4, 3)
    assert [x.tolist() for x in s] == [idx[:, 0].tolist(), idx[0].tolist(), idx[-1].tolist(), idx[:, -1].tolist()]
    ids, side = p1b.sliding(4, 3)
    assert ids.tolist() == [3, 6, 1, 10, 5, 8]            # S0, S1, S2, S3 in traversal order, corners removed
    assert side.tolist() == [0, 0, 1, 2, 3, 3]
    assert not np.isin(ids, corners).any()


def test_nearest_point_on_a_polyline_and_the_tie_rule():
    poly = np.array([[-1.0, 1, 0], [0, 0, 0], [1, 1, 0]])
    C, T, s = p1b.poly_nearest(np.array([[0.0, 1, 0], [2.0, 2, 0]]), poly)
    assert np.allclose(C[0], [-0.5, 0.5, 0]) and np.allclose(T[0], np.array([1, -1, 0]) / np.sqrt(2))  # tie: lower
    assert np.allclose(C[1], [1, 1, 0]) and np.isclose(s[1], 2 * np.sqrt(2))


def test_a_vertex_nearer_another_side_is_still_projected_onto_its_own():
    polys = {1: np.array([[0.0, 0, 0], [1000, 0, 0]]), 2: np.array([[0.0, 10, 0], [1000, 10, 0]])}
    edge0 = lambda P: (P * 0, np.tile([1.0, 0, 0], (len(P), 1)))
    proj = p1b.make_projector(edge0, polys, np.array([1, 2]))
    P = np.array([[0.5, 0.009, 0.0], [0.5, 0.001, 0.0]])   # metres: the first is nearer side 2, the second side 1
    Po, To = proj(P)
    assert np.allclose(Po * 1e3, [[500, 0, 0], [500, 10, 0]])
    assert np.allclose(To, [[1, 0, 0], [1, 0, 0]])


# --- a small synthetic folder (the P1 cylinder) ------------------------------------------------

@pytest.fixture(scope="module")
def syn_bundle(tmp_path_factory):
    out = tmp_path_factory.mktemp("p1b") / "bundle"
    p1b.create(out, plan="synthetic")
    return out


def _copy(src, tmp_path):
    dst = tmp_path / "b"
    shutil.copytree(src, dst)
    return dst


def _remanifest(b):
    files = {str(p.relative_to(b)): pf.sha256(p) for p in sorted(b.rglob("*"))
             if p.is_file() and p.name != "manifest.json"}
    pf.jdump(b / "manifest.json", dict(files=files))


def _rehash_case(b, cid):
    att = json.loads((b / "attempts.json").read_text())
    cdir = b / "cases" / cid
    att[cid]["files"] = {f.name: pf.sha256(f) for f in sorted(cdir.iterdir()) if f.is_file()}
    pf.jdump(b / "attempts.json", att)


def _move(b, cid, vid, delta_mm):
    """Move one final vertex and rewrite final.obj (mm)."""
    V, F = pf.read_obj(b / "cases" / cid / "final.obj")
    V = V.copy()
    V[vid] += delta_mm
    _write_obj(b / "cases" / cid / "final.obj", V, np.array(F), "tampered")
    return V


def _gates(b, cid):
    case = next(c for c in p1b.SYN_PLAN if c["id"] == cid)
    cdir = b / "cases" / cid
    rec = json.loads((cdir / "case.json").read_text())
    return p1b.end_gates(case, cdir, rec, p1b._case_context(case, cdir))


def test_fresh_synthetic_folder_verifies(syn_bundle):
    r = p1b.verify(syn_bundle)
    assert r["ok"], r["errors"]
    assert r["flags"] == []
    res = json.loads((syn_bundle / "results.json").read_text())
    assert res["complete"] and [c["status"] for c in res["cases"]] == ["completed", "completed"]
    sides = res["cases"][0]
    assert set(sides["end_gates"]) == {"coverage", "no_crossings", "order", "curve_distance"}
    assert set(sides["end_values"]["locked_corner_distance_mm"]) and sides["blocking_events"] >= 1
    rec = json.loads((syn_bundle / "cases" / "SYN_sides_blocking" / "case.json").read_text())
    assert {"w_used", "pending_add", "pending_remove", "carry"} <= set(rec["solver"]["steps"][0])
    saved = json.loads((syn_bundle / "cases" / "SYN_sides_blocking" / "curves.json").read_text())
    assert saved["sliding"] == p1b.sliding(6, 5)[0].tolist()


def test_order_gate_fails_on_a_swap(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    V, F = pf.read_obj(b / "cases" / "SYN_sides_blocking" / "final.obj")
    V = V.copy()
    s1 = p1b.sides(6, 5)[0][1]                             # idx[0, :]; swap two sliding vertices
    V[[s1[1], s1[2]]] = V[[s1[2], s1[1]]]
    _write_obj(b / "cases" / "SYN_sides_blocking" / "final.obj", V, np.array(F), "swapped")
    eg = _gates(b, "SYN_sides_blocking")
    assert eg["gates"]["order"] is False and eg["values"]["order_min_step_mm"] < 0
    assert eg["gates"]["curve_distance"] is True           # both still lie on their curve


def test_curve_distance_gate_fails_when_a_sliding_vertex_leaves_its_curve(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    s2 = p1b.sides(6, 5)[0][2]
    _move(b, "SYN_sides_blocking", s2[2], np.array([2.0, 0, 0]))   # S2 is x = 5 m: off by 2 mm along x
    eg = _gates(b, "SYN_sides_blocking")
    assert eg["gates"]["curve_distance"] is False and eg["values"]["curve_distance_max_mm"] > 1.9


def test_moved_geometry_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    _move(b, "SYN_sides_blocking", 7, np.array([0, 0, 5.0]))
    r = p1b.verify(b)
    assert not r["ok"] and any("final.obj" in e for e in r["errors"])
    _rehash_case(b, "SYN_sides_blocking")
    _remanifest(b)
    r = p1b.verify(b)                                      # hashes consistent: the gates and measures still differ
    assert not r["ok"] and any("recompute" in e for e in r["errors"])


def test_a_coarser_sampling_step_is_caught_even_when_self_consistent(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    res = json.loads((b / "results.json").read_text())
    c = res["cases"][1]
    cdir = b / "cases" / c["id"]
    V, F = pf.read_obj(cdir / "final.obj")
    Vs, _ = pf.read_obj(cdir / "seed.obj")
    Vr, Fr = pf.read_obj(cdir / "region.obj")
    h = p1b.seed_h(Vs, np.array(F)) * 2                    # twice the frozen step, everything recomputed from it
    cov = coverage_refinement(V, np.array(F), Vr, np.array(Fr), 4 * h, levels=3)
    c["coverage"] = pf.jsonable(cov)
    c["end_values"].update(h_mm=h, covered_fraction=cov["final"]["covered_fraction"],
                           gap_max_mm=cov["final"]["gap_max"])
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    r = p1b.verify(b)
    assert not r["ok"] and any("median seed edge" in e for e in r["errors"])


def test_changed_side_curve_or_assignment_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    p = b / "cases" / "SYN_sides_blocking" / "curves.json"
    cur = json.loads(p.read_text())
    cur["polylines_mm"]["2"][3][0] += 5.0
    cur["side_of"][3], cur["side_of"][4] = cur["side_of"][4], cur["side_of"][3]   # S0 | S1 boundary
    pf.jdump(p, cur)
    _rehash_case(b, "SYN_sides_blocking")
    _remanifest(b)
    r = p1b.verify(b)
    assert any("side curve 2" in e for e in r["errors"]) and any("assignment" in e for e in r["errors"])


def test_changed_settings_charge_and_budget_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    p = b / "cases" / "SYN_outline" / "case.json"
    rec = json.loads(p.read_text())
    rec["config"]["blocking_limit"] = True
    pf.jdump(p, rec)
    att = json.loads((b / "attempts.json").read_text())
    att["SYN_outline"]["charged_s"] = 1000.0
    pf.jdump(b / "attempts.json", att)
    _rehash_case(b, "SYN_outline")
    plan = json.loads((b / "plan.json").read_text())
    plan["total_cap_s"] = 99999.0
    pf.jdump(b / "plan.json", plan)
    _remanifest(b)
    r = p1b.verify(b)
    joined = " | ".join(r["errors"])
    assert "settings differ" in joined and "caps" in joined and "budgets differ" in joined and "disagree" in joined


def test_a_false_restoration_label_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    res = json.loads((b / "results.json").read_text())
    res["cases"][0]["final_broken_limits"] = 3
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    r = p1b.verify(b)
    assert any("final broken limits" in e for e in r["errors"])


def test_resume_keeps_an_interrupted_attempt_and_never_solves_it_again(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    (b / "results.json").unlink()
    att = json.loads((b / "attempts.json").read_text())
    att["SYN_sides_blocking"] = dict(status="running", started="then", charged_s=0.0)
    del att["SYN_outline"]
    pf.jdump(b / "attempts.json", att)
    shutil.rmtree(b / "cases" / "SYN_outline")
    before = (b / "cases" / "SYN_sides_blocking" / "case.json").read_bytes()
    s = p1b.create(b, resume=True)
    assert [c["status"] for c in s["cases"]] == ["interrupted", "completed"]
    assert not s["complete"] and s["charged_s"] >= p1b.SOLVE_CAP_S
    assert (b / "cases" / "SYN_sides_blocking" / "case.json").read_bytes() == before   # not solved again
    r = p1b.verify(b)
    assert r["ok"], r["errors"]
    assert r["flags"] == ["INTERRUPTED SYN_sides_blocking"]


def test_resume_refuses_completed_files_that_changed(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    _move(b, "SYN_outline", 3, np.array([1.0, 0, 0]))
    with pytest.raises(SystemExit, match="recorded hashes"):
        p1b.create(b, resume=True)


# --- review R1: the outcome list and the run records are checked against each other -----------

def _edit_results(b, fn):
    res = json.loads((b / "results.json").read_text())
    fn(res)
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    return p1b.verify(b)


def test_missing_or_extra_outcomes_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    r = _edit_results(b, lambda res: res.update(cases=[]))
    assert not r["ok"] and any("not the planned cases" in e for e in r["errors"])
    r = _edit_results(b, lambda res: res.update(cases=json.loads((syn_bundle / "results.json").read_text())["cases"][:1]))
    assert not r["ok"] and any("not the planned cases" in e for e in r["errors"])
    full = json.loads((syn_bundle / "results.json").read_text())["cases"]
    r = _edit_results(b, lambda res: res.update(cases=full + [dict(full[0], id="EXTRA")]))
    assert not r["ok"] and any("not the planned cases" in e for e in r["errors"])


def test_inconsistent_statuses_completeness_and_summary_fields_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    r = _edit_results(b, lambda res: res["cases"][0].update(status="error"))       # ledger says completed
    assert not r["ok"] and any("the ledger completed" in e for e in r["errors"])
    b = _copy(syn_bundle, tmp_path / "2")
    r = _edit_results(b, lambda res: res.update(complete=False))
    assert not r["ok"] and any("complete=False" in e for e in r["errors"])
    b = _copy(syn_bundle, tmp_path / "3")
    r = _edit_results(b, lambda res: res["cases"][1].update(iterations=7, stop="converged"))
    assert not r["ok"] and any("summary disagrees" in e for e in r["errors"])
    b = _copy(syn_bundle, tmp_path / "4")
    att = json.loads((b / "attempts.json").read_text())
    att["SYN_outline"]["charged_s"] = -1.0                  # ledger and summary agree, but the charge is invalid
    pf.jdump(b / "attempts.json", att)
    total = round(sum(x["charged_s"] for x in att.values()), 2)
    r = _edit_results(b, lambda res: (res["cases"][1].update(charged_s=-1.0), res.update(charged_s=total)))
    assert not r["ok"] and any("ledger is missing or damaged" in e for e in r["errors"])


# --- review R2: a missing or incomplete ledger never permits a repeat solve --------------------

class _Launched(Exception):
    pass


def _no_launch(monkeypatch):
    def boom(*a, **k):
        raise _Launched("a child solve was launched")
    monkeypatch.setattr(p1b.subprocess, "run", boom)


def test_resume_refuses_a_missing_ledger_without_launching(syn_bundle, tmp_path, monkeypatch):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    (b / "attempts.json").unlink()
    _no_launch(monkeypatch)
    with pytest.raises(SystemExit, match="ledger .* missing or unreadable"):
        p1b.create(b, resume=True)


def test_resume_refuses_a_missing_entry_whose_case_files_remain(syn_bundle, tmp_path, monkeypatch):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    att = json.loads((b / "attempts.json").read_text())
    del att["SYN_outline"]                                  # its case folder is still there
    pf.jdump(b / "attempts.json", att)
    _no_launch(monkeypatch)
    with pytest.raises(SystemExit, match="without an attempt record"):
        p1b.create(b, resume=True)


def test_resume_refuses_a_damaged_ledger(syn_bundle, tmp_path, monkeypatch):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    (b / "attempts.json").write_text("{not json")
    _no_launch(monkeypatch)
    with pytest.raises(SystemExit, match="missing or unreadable"):
        p1b.create(b, resume=True)


def test_an_interrupted_attempt_carries_its_charge_note(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    att = json.loads((b / "attempts.json").read_text())
    att["SYN_outline"] = dict(status="running", started="then", charged_s=0.0)
    pf.jdump(b / "attempts.json", att)
    s = p1b.create(b, resume=True)
    assert s["cases"][1]["status"] == "interrupted" and "conservative" in s["cases"][1]["charge_note"]
    assert "conservative" in json.loads((b / "attempts.json").read_text())["SYN_outline"]["charge_note"]


# --- review R4: the geometry inputs are saved with the run and checked -------------------------

def _fake_inputs(tmp_path, monkeypatch):
    live = tmp_path / "live"
    live.mkdir()
    (live / "a.json").write_text('{"x": 1}')
    (live / "b.3dm").write_bytes(b"\x00\x01")
    monkeypatch.setattr(p1b, "ROOT", tmp_path)
    monkeypatch.setitem(p1b.INPUTS, "fake", {"a.json": live / "a.json", "b.3dm": live / "b.3dm"})
    return live


def test_saved_inputs_are_checked_against_their_hashes(tmp_path, monkeypatch):
    live = _fake_inputs(tmp_path, monkeypatch)
    b = tmp_path / "bundle"
    b.mkdir()
    rec = p1b.capture_inputs(b, p1b.INPUTS["fake"])
    assert rec["files"]["a.json"]["copied_from"] == "live/a.json" and not rec["attached_after_run"]
    assert p1b.check_inputs(b, "fake")[:2] == ([], [])
    (live / "a.json").write_text('{"x": 2}')                # the live file changes: copies still rule
    e, w, _ = p1b.check_inputs(b, "fake")
    assert e == [] and any("live input a.json has changed" in x for x in w)
    with pytest.raises(SystemExit, match="changed after it was saved"):
        p1b._inputs_match_live(b / "cases" / "X")           # a child refuses to read a changed input
    (b / "inputs" / "b.3dm").write_bytes(b"\x00\x02")      # a changed copy is an error
    e, _, _ = p1b.check_inputs(b, "fake")
    assert any("b.3dm is missing or differs" in x for x in e)


def test_a_run_without_saved_inputs_is_caught(tmp_path, monkeypatch):
    _fake_inputs(tmp_path, monkeypatch)
    e, _, _ = p1b.check_inputs(tmp_path / "nothing", "fake")
    assert any("not saved" in x for x in e)
    assert p1b.check_inputs(tmp_path / "nothing", "synthetic")[0] == []   # no external inputs to save


def test_inputs_attached_after_the_run_are_labelled(tmp_path, monkeypatch):
    _fake_inputs(tmp_path, monkeypatch)
    b = tmp_path / "bundle"
    b.mkdir()
    p1b.capture_inputs(b, p1b.INPUTS["fake"], attached_note="added later")
    _, w, _ = p1b.check_inputs(b, "fake")
    assert any("attached after the run: added later" in x for x in w)


def test_the_synthetic_seed_is_rebuilt_and_checked(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    p = b / "cases" / "SYN_outline" / "seed.obj"
    V, F = pf.read_obj(p)
    V = V.copy()
    V[12] += 3.0
    _write_obj(p, V, np.array(F), "tampered seed")
    _rehash_case(b, "SYN_outline")
    _remanifest(b)
    r = p1b.verify(b)
    assert any("saved seed does not match" in e for e in r["errors"])


# --- review R1/R2, round 2: the case record's status and every charge are checked -------------

def test_a_case_record_status_that_contradicts_the_ledger_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    p = b / "cases" / "SYN_sides_blocking" / "case.json"
    rec = json.loads(p.read_text())
    rec["status"] = "error"                                # ledger and summary still say completed
    pf.jdump(p, rec)
    _rehash_case(b, "SYN_sides_blocking")
    _remanifest(b)
    r = p1b.verify(b)
    assert not r["ok"] and any("the case record says" in e for e in r["errors"])


@pytest.mark.parametrize("bad", [float("nan"), -1.0, float("inf")])
def test_an_invalid_total_charge_is_caught(syn_bundle, tmp_path, bad):
    b = _copy(syn_bundle, tmp_path)
    r = _edit_results(b, lambda res: res.update(charged_s=bad))
    assert not r["ok"] and any("negative or not a number" in e for e in r["errors"])


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf"), True])
def test_resume_refuses_invalid_ledger_charges_without_launching(syn_bundle, tmp_path, monkeypatch, bad):
    b = _copy(syn_bundle, tmp_path)
    (b / "manifest.json").unlink()
    att = json.loads((b / "attempts.json").read_text())
    att["SYN_sides_blocking"]["charged_s"] = bad           # the next case is left unattempted
    del att["SYN_outline"]
    shutil.rmtree(b / "cases" / "SYN_outline")
    pf.jdump(b / "attempts.json", att)
    _no_launch(monkeypatch)
    with pytest.raises(SystemExit, match="damaged"):
        p1b.create(b, resume=True)
