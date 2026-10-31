"""P5b's whole-mesh solve: the additive triangle row, and the harness on a throwaway reference. Uses the P5a drivers."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import increment12_p5a as p5a  # noqa: E402
import increment13_p5b as p5b  # noqa: E402
from facade_copilot.planarize.constrained import ConstrainedConfig, Problem, TRIANGLE_RATIO, triangle_reference  # noqa: E402

BUILT = (p5a.BIN / "field_to_mesh").exists()
needs_drivers = pytest.mark.skipif(not BUILT, reason="the P5a drivers are not built")

V0 = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0.1], [0, 2, 0.1], [3, 1, 0.2]], float)
Q = np.array([[0, 1, 2, 3]])
T = np.array([[1, 4, 2]])
CFG = ConstrainedConfig(edge_min=0.1)


def _problem(tris):
    pb = Problem(V0, Q, [], CFG, nref=np.array([[0.0, 0.0, 1.0]]), triangle_faces=tris)
    return pb, np.concatenate([V0.ravel(), np.array([0.0, 0.0, 1.0])])


def test_off_adds_nothing_and_on_appends_one_row_per_triangle_after_the_others():
    off, x = _problem(None)
    on, _ = _problem(T)
    Goff, goff = off.lim(x)
    Gon, gon = on.lim(x)
    assert len(gon) == len(goff) + 1
    assert np.array_equal(gon[:len(goff)], goff)
    assert (Gon[:len(goff)] != Goff).nnz == 0
    assert gon[-1] == pytest.approx(1 - TRIANGLE_RATIO)


def test_the_triangle_rows_jacobian_matches_central_differences():
    on, x = _problem(T)
    rng = np.random.default_rng(3)
    x = x + np.r_[rng.normal(0, 0.05, 15), 0, 0, 0]
    G, g = on.lim(x)
    row = G[len(g) - 1].toarray().ravel()
    for i in range(len(x)):
        d = np.zeros(len(x))
        d[i] = 1e-6
        est = (on.lim(x + d)[1][-1] - on.lim(x - d)[1][-1]) / 2e-6
        assert row[i] == pytest.approx(est, abs=1e-7)


def test_the_row_falls_as_a_triangle_shrinks_and_goes_negative_when_it_flips():
    on, x = _problem(T)
    y = x.copy()
    y[3 * 4] = 2.0 + 0.05                                    # vertex 4 pulled nearly onto the edge (1, 2)
    assert on.lim(y)[1][-1] < 0
    y[3 * 4] = 1.0                                           # through the edge: flipped
    assert on.lim(y)[1][-1] < -TRIANGLE_RATIO


def test_n0_and_a0_are_the_start_and_stay_fixed():
    on, x = _problem(T)
    n0, a0 = triangle_reference(V0, T)
    assert np.array_equal(on.tri_n0, n0) and np.array_equal(on.tri_a0, a0)
    on.lim(x * 1.5)
    assert np.array_equal(on.tri_n0, n0)


def test_a_small_positive_triangle_may_grow_past_the_final_gate_and_a_zero_one_has_no_row():
    small = np.array([[0, 0, 0], [1e-6, 0, 0], [0, 1e-6, 0]], float)
    n0, a0 = triangle_reference(small, [[0, 1, 2]])
    assert a0[0] == pytest.approx(5e-13)
    grown = small * 2
    e, f = grown[1] - grown[0], grown[2] - grown[0]
    assert np.cross(e, f) @ n0[0] / (2 * a0[0]) - TRIANGLE_RATIO > 0 and 0.5 * np.linalg.norm(np.cross(e, f)) > 1e-12
    with pytest.raises(ValueError, match="no limit row"):
        triangle_reference(np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0]], float), [[0, 1, 2]])


# --- the harness ---------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    if not BUILT:
        pytest.skip("the P5a drivers are not built")
    b = tmp_path_factory.mktemp("ref") / "ref"
    p5a.create(b, plan="synthetic")
    return b


@pytest.fixture(scope="module")
def pin(reference):
    return p5a.pf.sha256(reference / "manifest.json")


@pytest.fixture(scope="module")
def bundle(reference, pin, tmp_path_factory):
    b = tmp_path_factory.mktemp("p5b") / "syn"
    p5b.create(b, plan="synthetic", reference=reference, pinned=pin)
    return b


@pytest.fixture
def copy(bundle, tmp_path):
    c = tmp_path / "copy"
    shutil.copytree(bundle, c)
    return c


def _refresh(b):
    attempts = json.loads((b / "attempts.json").read_text())
    for cid, a in attempts.items():
        cdir = b / "cases" / cid
        if "files" in a:
            a["files"] = {str(f.relative_to(cdir)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(cdir.rglob("*")) if f.is_file()}
    (b / "attempts.json").write_text(json.dumps(attempts, indent=1) + "\n")
    man = {str(p.relative_to(b)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(b.rglob("*")) if p.is_file() and p.name != "manifest.json"}
    (b / "manifest.json").write_text(json.dumps(dict(files=man, created_by="test"), indent=1) + "\n")


def _errors(b, reference, pin):
    _refresh(b)
    r = p5b.verify(b, reference=reference, pinned=pin)
    return r["ok"], " | ".join(r["errors"])


def _edit_json(path, fn):
    d = json.loads(path.read_text())
    fn(d)
    path.write_text(json.dumps(d, indent=1) + "\n")


def _rebuild(b, reference):
    p5a.pf.jdump(b / "results.json", p5b._summary(b, "synthetic", json.loads((b / "attempts.json").read_text()), reference))


W, B = "cases/W_K_D0", "cases/B_K_D0"


def test_the_twenty_planned_solves():
    assert [c["id"] for c in p5b.PLANS["public"]][:2] == ["B_K_T1", "B_K_T2"] and len(p5b.PLANS["public"]) == 20
    assert {c["mode"] for c in p5b.PLANS["public"]} == {"B", "W"}
    assert not any("roof" in c["id"] for c in p5b.PLANS["public"])


@needs_drivers
def test_the_baseline_replay_reproduces_the_reference_byte_for_byte(bundle, reference, pin):
    res = json.loads((bundle / "results.json").read_text())
    assert res["baseline_reproduced"] and res["complete"]
    assert (bundle / B / "final.txt").read_bytes() == (reference / "cases/K_D0/final.txt").read_bytes()
    r = p5b.verify(bundle, reference=reference, pinned=pin)
    assert r["ok"], r["errors"]


@needs_drivers
def test_w_fixes_only_the_corners_and_slides_every_side_vertex(reference):
    inp, chains = p5b.start_problem(p5b._case("W", "K_D0"), reference)
    assert sorted(inp["tag_corner"][inp["fixed"]].tolist()) == [0, 1, 2, 3] and len(inp["fixed"]) == 4
    assert set(inp["sliding"].tolist()) == set(np.flatnonzero(inp["tag_side"] >= 0).tolist())
    assert np.array_equal(inp["triangle_faces"], inp["T"])
    b, _ = p5b.start_problem(p5b._case("B", "K_D0"), reference)
    assert "triangle_faces" not in b
    for k in p5b._ARRAYS:
        assert np.array_equal(inp[k], b[k], equal_nan=inp[k].dtype.kind == "f")


@needs_drivers
def test_the_reference_is_refused_if_changed(reference, pin, tmp_path):
    bad = tmp_path / "r"
    shutil.copytree(reference, bad)
    (bad / "cases/K_D0/final.txt").write_text("0 0 0\n")
    assert any("does not match the reference manifest" in e for e in p5b.reference_problems(bad, "synthetic", pin))
    assert any("not the pinned one" in e for e in p5b.reference_problems(bad, "synthetic", "0" * 64))
    with pytest.raises(SystemExit, match="refusing to run"):
        p5b.create(tmp_path / "x", plan="synthetic", reference=bad, pinned=pin)


@needs_drivers
def test_a_false_byte_match_is_refused(copy, reference, pin):
    p = copy / B / "final.txt"
    p.write_text(p.read_text() + "\n")
    ok, e = _errors(copy, reference, pin)
    assert not ok and "byte comparison says False" in e


@needs_drivers
def test_a_changed_assignment_is_refused(copy, reference, pin):
    p = copy / W / "start.npz"
    z = dict(np.load(p))
    z["fixed"] = z["fixed"][1:]
    np.savez(p, **z)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "start's fixed differs" in e


@needs_drivers
def test_a_changed_triangle_list_is_refused(copy, reference, pin):
    p = copy / W / "start.npz"
    z = dict(np.load(p))
    z["triangle_faces"] = z["triangle_faces"][1:]
    np.savez(p, **z)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "start's triangle_faces differs" in e


@needs_drivers
def test_changed_triangle_rows_are_refused(copy, reference, pin):
    p = copy / W / "triangle_rows.npz"
    z = dict(np.load(p))
    z["a0"] = z["a0"] * 2
    np.savez(p, **z)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "saved triangle rows differ" in e


@needs_drivers
def test_changed_w_claims_are_refused(copy, reference, pin):
    _edit_json(copy / W / "case.json", lambda d: (d["gates"].update(triangle_facing=not d["gates"]["triangle_facing"]), d.update(flipped_triangles=-1)))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "recorded gates differ" in e and "recorded flips differ" in e


@needs_drivers
def test_a_false_w_status_is_refused(copy, reference, pin):
    status = json.loads((copy / W / "case.json").read_text())["status"]
    other = "NOT_SOLVED" if status == "SOLVED" else "SOLVED"
    _edit_json(copy / W / "case.json", lambda d: d.update(status=other))
    _edit_json(copy / "attempts.json", lambda d: d["W_K_D0"].update(status=other))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "contradicts the geometry" in e


@needs_drivers
def test_a_false_summary_is_refused(copy, reference, pin):
    _edit_json(copy / "results.json", lambda d: d.update(baseline_reproduced=False))
    ok, e = _errors(copy, reference, pin)
    assert not ok and "results.json differs" in e


@needs_drivers
def test_changed_settings_are_refused(copy, reference, pin):
    _edit_json(copy / "plan.json", lambda d: d.update(triangle_ratio=0.5))
    ok, e = _errors(copy, reference, pin)
    assert not ok and "differ from the frozen ones" in e


@needs_drivers
def test_a_stale_hash_is_refused(copy, reference, pin):
    p = copy / W / "final.txt"
    p.write_text(p.read_text() + "\n")
    r = p5b.verify(copy, reference=reference, pinned=pin)
    assert not r["ok"] and any("hash mismatch" in e for e in r["errors"])


# --- what implementation review 1 found ------------------------------------------------------------------

@needs_drivers
def test_a_missing_solver_record_is_refused(copy, reference, pin):
    (copy / W / "solver.json").unlink()
    ok, e = _errors(copy, reference, pin)
    assert not ok and "has no solver.json or final.txt" in e


@needs_drivers
def test_an_error_label_cannot_hide_a_bad_baseline_final_or_a_false_byte_claim(copy, reference, pin):
    _edit_json(copy / B / "case.json", lambda d: d.update(status="ERROR", why="solve: controlled fault"))
    _edit_json(copy / "attempts.json", lambda d: d["B_K_D0"].update(status="ERROR"))
    (copy / B / "final.txt").write_text("0 0 0\n")
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "final mesh does not match" in e


@needs_drivers
def test_a_baseline_error_with_a_false_byte_claim_is_refused(copy, reference, pin):
    _edit_json(copy / B / "case.json", lambda d: d.update(status="ERROR", why="solve: controlled fault", byte_identical=False))
    _edit_json(copy / "attempts.json", lambda d: d["B_K_D0"].update(status="ERROR"))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "byte_identical is False" in e


@needs_drivers
def test_an_error_that_names_the_wrong_stage_is_refused(copy, reference, pin):
    _edit_json(copy / B / "case.json", lambda d: d.update(status="ERROR", why="something unrelated"))
    _edit_json(copy / "attempts.json", lambda d: d["B_K_D0"].update(status="ERROR"))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "does not name its last stage" in e


@needs_drivers
def test_an_extra_stage_event_is_refused(copy, reference, pin):
    p = copy / W / "stages.jsonl"
    p.write_text('{"event": "start", "stage": "solve"}\n' + p.read_text())
    ok, e = _errors(copy, reference, pin)
    assert not ok and "not one solve's start and end" in e


@needs_drivers
def test_a_false_timeout_is_refused(copy, reference, pin):
    def on_case(d):
        d.update(status="TIMEOUT", why="solve")
        d["stages"][0].update(status="timeout")
    _edit_json(copy / W / "case.json", on_case)
    path = copy / W / "stages.jsonl"
    events = [json.loads(l) for l in path.read_text().splitlines()]
    events[1]["status"] = "timeout"
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    _edit_json(copy / "attempts.json", lambda d: d["W_K_D0"].update(status="TIMEOUT", charged_s=600.0))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "deadline record says False" in e


@needs_drivers
def test_a_false_assignment_report_is_refused(copy, reference, pin):
    _edit_json(copy / W / "case.json", lambda d: d["assignment"].update(fixed=999))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "assignment report differs" in e


@needs_drivers
def test_the_assignment_report_lists_changed_vertices(reference):
    w = p5b.assignment_report(p5b._case("W", "K_D0"), reference)
    b = p5b.assignment_report(p5b._case("B", "K_D0"), reference)
    assert w["fixed"] == 4 and set(w["released_from_fixed"]) and not w["newly_fixed"]
    assert not any(b[k] for k in ("released_from_fixed", "newly_fixed", "newly_sliding", "no_longer_sliding"))


@needs_drivers
def test_a_case_record_that_names_another_mode_is_refused(copy, reference, pin):
    _edit_json(copy / W / "case.json", lambda d: d.update(mode="B", id="B_K_D0"))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "names a different case" in e


# --- what implementation review 2 found ------------------------------------------------------------------

@needs_drivers
def test_a_fault_label_cannot_hide_a_log_that_records_a_finished_solve(copy, reference, pin):
    def on_case(d):
        d.update(status="ERROR", why="field: fabricated parent fault", stages=[dict(stage="field", status="error", seconds=p5a.SLOTS["field"], rc=None)])
    _edit_json(copy / W / "case.json", on_case)
    _edit_json(copy / "attempts.json", lambda d: d["W_K_D0"].update(status="ERROR", charged_s=p5a.SLOTS["field"]))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "stages.jsonl and the case record disagree" in e and "not one field's start and end" in e and "yet ['solver.json'" in e


@needs_drivers
def test_a_fault_before_the_solve_cannot_keep_the_solves_claims_even_with_a_matching_log(copy, reference, pin):
    def on_case(d):
        d.update(status="ERROR", why="field: fabricated parent fault", stages=[dict(stage="field", status="error", seconds=p5a.SLOTS["field"], rc=None)])
    _edit_json(copy / W / "case.json", on_case)
    (copy / W / "stages.jsonl").write_text('{"event": "start", "stage": "field"}\n'
                                           + json.dumps(dict(event="end", stage="field", status="error", seconds=p5a.SLOTS["field"], rc=None)) + "\n")
    _edit_json(copy / "attempts.json", lambda d: d["W_K_D0"].update(status="ERROR", charged_s=p5a.SLOTS["field"]))
    _rebuild(copy, reference)
    ok, e = _errors(copy, reference, pin)
    assert not ok and "stages.jsonl" not in e and "yet ['solver.json'" in e and "the record claims" in e


def _real_faults(tmp_path, monkeypatch, reference, pin, target, fault):
    b = tmp_path / "faulted"
    real = getattr(p5b, target)
    monkeypatch.setattr(p5b, target, fault)
    p5b.create(b, plan="synthetic", reference=reference, pinned=pin)
    monkeypatch.setattr(p5b, target, real)
    return b


@needs_drivers
def test_a_real_fault_before_any_start_output_verifies_as_an_honest_stop(tmp_path, monkeypatch, reference, pin):
    def boom(*a):
        raise RuntimeError("controlled fault")
    b = _real_faults(tmp_path, monkeypatch, reference, pin, "_save_start", boom)
    for c in (W, B):
        rec = json.loads((b / c / "case.json").read_text())
        assert rec["status"] == "ERROR" and rec["why"].startswith("field") and not (b / c / "start.npz").exists()
        assert p5a._charged(b / c, rec) == p5a.SLOTS["field"]
    r = p5b.verify(b, reference=reference, pinned=pin)
    assert r["ok"], r["errors"]


@needs_drivers
def test_a_real_fault_part_way_through_the_start_output_verifies_and_checks_what_it_kept(tmp_path, monkeypatch, reference, pin):
    real = p5b._save_start
    def half(cdir, case, inp, chains):
        np.savez(cdir / "start.npz", **inp)
        raise RuntimeError("controlled fault")
    b = _real_faults(tmp_path, monkeypatch, reference, pin, "_save_start", half)
    assert real is p5b._save_start
    r = p5b.verify(b, reference=reference, pinned=pin)
    assert r["ok"], r["errors"]
    z = dict(np.load(b / W / "start.npz"))
    z["fixed"] = z["fixed"][1:]
    np.savez(b / W / "start.npz", **z)
    ok, e = _errors(b, reference, pin)
    assert not ok and "start's fixed differs" in e


@needs_drivers
def test_an_attempted_solve_still_needs_its_saved_start(copy, reference, pin):
    (copy / W / "start.npz").unlink()
    ok, e = _errors(copy, reference, pin)
    assert not ok and "start.npz is required" in e


@needs_drivers
def test_an_attempted_solve_still_needs_its_saved_chains(copy, reference, pin):
    (copy / W / "chains.json").unlink()
    ok, e = _errors(copy, reference, pin)
    assert not ok and "chains.json is required" in e


@needs_drivers
def test_a_real_outer_timeout_verifies_and_is_charged_as_measured(tmp_path, monkeypatch, reference, pin):
    real = p5a._run
    budget = 1.0
    monkeypatch.setattr(p5a, "SOLVE_ALLOWANCE_S", budget)
    monkeypatch.setattr(p5a, "_run", lambda cmd, cap, log: real([sys.executable, "-c", "import time; time.sleep(60)"], cap, log))
    b = tmp_path / "timed_out"
    p5b.create(b, plan="synthetic", reference=reference, pinned=pin)
    monkeypatch.setattr(p5a, "_run", real)
    for c in (W, B):
        rec = json.loads((b / c / "case.json").read_text())
        s = rec["stages"][0]
        assert rec["status"] == "TIMEOUT" and s["status"] == "timeout" and s["rc"] is None and s["seconds"] >= budget
        assert not (b / c / "solver.json").exists() and not (b / c / "final.txt").exists()
    r = p5b.verify(b, reference=reference, pinned=pin)
    assert r["ok"], r["errors"]
    assert sum("s budget; the parent's timeout and clean-up took" in f for f in r["flags"]) == 2
