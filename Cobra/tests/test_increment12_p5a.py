"""The P5a harness on its throwaway surface D0: the case runs once, and --verify refuses tampering even with refreshed
hashes. Uses the C++ drivers built by scripts/exploratory/p5a/build.sh; these tests skip if they are not built."""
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
import increment12_p5a as p5a  # noqa: E402
from facade_copilot import field_mesh as fm  # noqa: E402
from facade_copilot import test_surfaces as ts  # noqa: E402

BUILT = (p5a.BIN / "field_to_mesh").exists() and (p5a.BIN / "design_field").exists()
needs_drivers = pytest.mark.skipif(not BUILT, reason="the P5a drivers are not built (scripts/exploratory/p5a/build.sh)")


def _refresh(b):
    """Recompute the ledger's per-file digests and the manifest, so a failure proves a content check."""
    attempts = json.loads((b / "attempts.json").read_text())
    for cid, a in attempts.items():
        cdir = b / "cases" / cid
        if "files" in a:
            a["files"] = {str(f.relative_to(cdir)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(cdir.rglob("*")) if f.is_file()}
    (b / "attempts.json").write_text(json.dumps(attempts, indent=1) + "\n")
    man = {str(p.relative_to(b)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(b.rglob("*")) if p.is_file() and p.name != "manifest.json"}
    (b / "manifest.json").write_text(json.dumps(dict(files=man, created_by="test"), indent=1) + "\n")


def _errors(b):
    _refresh(b)
    r = p5a.verify(b)
    return r["ok"], " | ".join(r["errors"]), r["flags"]


# --- the plan --------------------------------------------------------------------------------------

def test_the_twelve_planned_cases():
    ids = [c["id"] for c in p5a.PLANS["public"]] + [c["id"] for c in p5a.PLANS["roof"]]
    assert ids == ["K_T1", "K_T2", "K_T3", "K_T4", "K_T5", "C_T2", "C_T3", "C_T4", "C_T5", "C_T6", "C_roof", "B_roof"]
    assert all(c["surface"] == "roof" for c in p5a.PLANS["roof"])
    assert not any(c["surface"] == "roof" for c in p5a.PLANS["public"])


def test_settings_match_the_frozen_plan():
    assert p5a.SLOTS == dict(field=120.0, integration=300.0, mesher=300.0, cleanup=60.0, solve=600.0)
    cfg = p5a.config("T1")
    L = ts.limits(ts.SURFACES["T1"])
    assert (cfg.w_fair, cfg.angle_min_deg, cfg.length_ratio_max, cfg.turn_max_deg, cfg.circularity, cfg.blocking_limit) == (1.0, 30.0, 1.5, 20.0, False, False)
    assert (cfg.edge_min, cfg.edge_max, cfg.departure_max, cfg.aspect_max) == (L["edge_min"], L["edge_max"], L["departure_max"], L["aspect_max"])
    assert p5a.ROOF_LIMITS == dict(edge_min=0.75, edge_max=4.0, departure_max=0.5, aspect_max=3.0) and p5a.ROOF_EDGE == 2.5
    assert p5a.target_edge("T4") == ts.median_edge(ts.known_grid(ts.SURFACES["T4"]), ts.faces())


def test_same_is_the_frozen_comparison_rule():
    assert p5a._same(np.array([1.0, 2.0]), np.array([1.0, 2.0 + 1e-13]))
    assert not p5a._same(np.array([1.0, 2.0]), np.array([1.0, 2.0 + 1e-9]))
    assert not p5a._same(np.array([1, 2]), np.array([1, 3]))
    assert not p5a._same(np.array([1.0]), np.array([1.0, 2.0]))
    assert not p5a._same(np.array([np.nan]), np.array([np.nan]))


def test_label_both_ways():
    assert p5a.label_from(True, dict(a=True)) == "SOLVED"
    assert p5a.label_from(True, dict(a=False)) == "QUALIFYING_ONLY"
    assert p5a.label_from(False, dict(a=True)) == "NOT_SOLVED"


def test_interrupted_case_charges_finished_stages_measured_and_only_the_running_one_in_full(tmp_path):
    (tmp_path / "stages.jsonl").write_text('{"event": "start", "stage": "field"}\n{"event": "end", "stage": "field", "status": "ok", "seconds": 5.0, "rc": 0}\n'
                                           '{"event": "start", "stage": "integration"}\n')
    assert p5a._charged(tmp_path) == 305.0
    with open(tmp_path / "stages.jsonl", "a") as f:
        f.write('{"event": "end", "stage": "integration", "status": "ok", "seconds": 7.0, "rc": null}\n')
    assert p5a._charged(tmp_path) == 12.0                      # nothing was running when it stopped
    (tmp_path / "stages.jsonl").unlink()
    assert p5a._charged(tmp_path) == 120.0


def test_a_timed_out_stage_counts_at_least_its_slot():
    rec = dict(stages=[dict(stage="field", status="ok", seconds=3.0), dict(stage="solve", status="timeout", seconds=599.5)])
    assert p5a._charged(None, rec) == 603.0


def _rec(status, why, *stages):
    return dict(id="X", status=status, why=why, stages=[dict(stage=a, status=b, seconds=1.0, rc=None) for a, b in stages])


@pytest.mark.parametrize("status,why,stages,needle", [
    ("TIMEOUT", "solve", [("field", "ok"), ("integration", "ok"), ("mesher", "ok"), ("cleanup", "ok")], "does not match its last stage"),
    ("SOLVED", "", [("field", "ok"), ("integration", "ok")], "last stage is integration"),
    ("FOLDS", "", [("field", "ok"), ("integration", "ok"), ("mesher", "ok")], "last stage is mesher"),
    ("NO_CORNER", "x", [("field", "ok"), ("integration", "ok"), ("mesher", "ok"), ("cleanup", "timeout")], "ended 'timeout'"),
    ("ERROR", "solve: x", [("field", "ok")], "does not name its last stage"),
    ("NOT_SOLVED", "", [("integration", "ok"), ("field", "ok"), ("solve", "ok")], "out of order"),
    ("NOT_SOLVED", "", [("field", "timeout"), ("integration", "ok"), ("solve", "ok")], "but the case went on"),
])
def test_stage_records_must_fit_the_status(tmp_path, status, why, stages, needle):
    errors = []
    p5a._check_stages(_rec(status, why, *stages), tmp_path, errors)
    assert any(needle in e for e in errors), errors


def test_a_stage_beyond_its_allowance_is_an_error(tmp_path):
    errors = []
    rec = _rec("FOLDS", "", ("field", "ok"), ("integration", "ok"))
    rec["stages"][1]["seconds"] = 331.0
    p5a._check_stages(rec, tmp_path, errors)
    assert any("above what is allowed" in e for e in errors)


# --- the drivers ------------------------------------------------------------------------------------

@needs_drivers
def test_field_vectors_lead_to_panel_edges_along_the_wanted_sheared_net(tmp_path):
    """Amendment 1: a net at 0 and 60 degrees on a flat plane gives panel edges at 0 and 60 degrees."""
    a, b = np.array([1.0, 0.0, 0.0]), np.array([np.cos(np.radians(60)), np.sin(np.radians(60)), 0.0])
    rng = np.random.default_rng(5)
    n, size = 31, 15.0
    X, Y = np.meshgrid(np.linspace(0, size, n), np.linspace(0, size, n), indexing="ij")
    d = size / (n - 1)
    X[1:-1, 1:-1] += rng.uniform(-0.25, 0.25, (n - 2, n - 2)) * d
    Y[1:-1, 1:-1] += rng.uniform(-0.25, 0.25, (n - 2, n - 2)) * d
    V = np.c_[X.ravel(), Y.ravel(), np.zeros(n * n)]
    i = np.arange(n * n).reshape(n, n)
    F = np.vstack([np.c_[i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()], np.c_[i[:-1, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()]])
    with open(tmp_path / "m.off", "w") as f:
        f.write(f"OFF\n{len(V)} {len(F)} 0\n")
        np.savetxt(f, V, fmt="%.17g")
        np.savetxt(f, np.c_[np.full(len(F), 3), F], fmt="%d")
    np.savetxt(tmp_path / "c.txt", np.c_[np.r_[np.arange(len(F)), np.arange(len(F))], np.r_[np.tile(a, (len(F), 1)), np.tile(b, (len(F), 1))], np.ones(2 * len(F))],
               fmt=["%d", "%.17g", "%.17g", "%.17g", "%.17g"])
    assert subprocess.run([str(p5a.BIN / "design_field"), str(tmp_path / "m.off"), str(tmp_path / "c.txt"), "1", "0", str(tmp_path)], capture_output=True).returncode == 0
    np.savetxt(tmp_path / "w.txt", np.ones(len(fm.own_edges([], F.tolist()))))
    assert subprocess.run([str(p5a.BIN / "field_to_mesh"), str(tmp_path / "m.off"), str(tmp_path / "raw.rawfield"), str(tmp_path / "w.txt"), str(3.0 / np.hypot(size, size)), str(tmp_path)],
                          capture_output=True).returncode == 0
    Vm = np.loadtxt(tmp_path / "mesh_vertices.txt")
    faces = [list(r[:k]) for r, k in zip(np.loadtxt(tmp_path / "mesh_faces.txt", dtype=int), np.loadtxt(tmp_path / "mesh_degrees.txt", dtype=int))]
    inner = (Vm[:, :2].min(axis=1) > 0.01) & (Vm[:, :2].max(axis=1) < size - 0.01)
    ang = []
    for f in faces:
        for p, q in zip(f, f[1:] + f[:1]):
            if inner[p] and inner[q]:
                ang.append(np.degrees(np.arctan2(*(Vm[q] - Vm[p])[1::-1])) % 180)
    ang = np.array(ang)
    assert len(ang) > 20
    off = np.minimum(np.abs(((ang + 90) % 180) - 90), np.abs(ang - 60))
    assert off.max() < 1e-6


@needs_drivers
def test_the_mesh_is_written_in_a_fixed_order(tmp_path):
    """Two runs of the driver agree byte for byte (the library's own order changes from run to run)."""
    s = p5a.surface("D0")
    tri = fm.triangulation(s)
    p5a._write_off(tmp_path / "m.off", tri)
    p5a._write_constraints(tmp_path / "c.txt", *fm.constraints(s, tri, "K"))
    subprocess.run([str(p5a.BIN / "design_field"), str(tmp_path / "m.off"), str(tmp_path / "c.txt"), "1", "0", str(tmp_path)], check=True, capture_output=True)
    np.savetxt(tmp_path / "w.txt", np.ones(len(fm.own_edges([], tri.F.tolist()))))
    ratio = p5a.target_edge("D0") / float(np.linalg.norm(tri.V.max(axis=0) - tri.V.min(axis=0)))
    runs = []
    for k in range(3):
        d = tmp_path / str(k)
        d.mkdir()
        subprocess.run([str(p5a.BIN / "field_to_mesh"), str(tmp_path / "m.off"), str(tmp_path / "raw.rawfield"), str(tmp_path / "w.txt"), repr(ratio), str(d)], check=True, capture_output=True)
        runs.append((d / "mesh_faces.txt").read_bytes())
    assert runs[0] == runs[1] == runs[2]


# --- a whole run and --verify ------------------------------------------------------------------------

@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    if not BUILT:
        pytest.skip("the P5a drivers are not built")
    b = tmp_path_factory.mktemp("p5a") / "syn"
    p5a.create(b, plan="synthetic")
    return b


@pytest.fixture
def copy(bundle, tmp_path):
    c = tmp_path / "copy"
    shutil.copytree(bundle, c)
    return c


CASE = "cases/K_D0"


@needs_drivers
def test_clean_run_verifies(bundle):
    r = p5a.verify(bundle)
    assert r["ok"], r["errors"]
    res = json.loads((bundle / "results.json").read_text())
    assert res["complete"] and res["cases"][0]["status"] in p5a.STATUSES and res["k_pipeline_passed"] is True


@needs_drivers
def test_refuses_to_write_into_an_existing_folder(bundle):
    with pytest.raises(SystemExit):
        p5a.create(bundle, plan="synthetic")


def _rebuild_results(b):
    plan = json.loads((b / "plan.json").read_text())["plan"]
    p5a.pf.jdump(b / "results.json", p5a._summary(b, plan, json.loads((b / "attempts.json").read_text())))


def _edit_json(path, fn):
    d = json.loads(path.read_text())
    fn(d)
    path.write_text(json.dumps(d, indent=1) + "\n")


def _rewrite_txt(path, fn):
    a = np.loadtxt(path, ndmin=2)
    a = fn(a)
    np.savetxt(path, a, fmt="%.17g")


@needs_drivers
def test_changed_constraints_are_refused(copy):
    _rewrite_txt(copy / CASE / "constraints.txt", lambda a: a * np.r_[1, 1, 1, 1, 2.0])
    ok, e, _ = _errors(copy)
    assert not ok and "constraints differ from the rule" in e


@needs_drivers
def test_a_rotated_raw_field_with_passing_scalars_is_refused(copy):
    """Change the directions, keep field_check.txt: the replay must notice."""
    path = copy / CASE / "raw.rawfield"
    head, *rows = path.read_text().splitlines()
    a = np.array([[float(x) for x in r.split()] for r in rows])
    c, sn = np.cos(0.05), np.sin(0.05)
    out = a.copy()
    out[:, 0::3], out[:, 1::3] = c * a[:, 0::3] - sn * a[:, 1::3], sn * a[:, 0::3] + c * a[:, 1::3]
    path.write_text(head + "\n" + "\n".join(" ".join(repr(float(x)) for x in r) for r in out) + "\n")
    ok, e, _ = _errors(copy)
    assert not ok and "raw.rawfield differs from the field replay" in e


@needs_drivers
def test_changed_round_weights_are_refused(copy):
    _rewrite_txt(copy / CASE / "rounds/r00/weights.txt", lambda a: a * 2.0)
    ok, e, _ = _errors(copy)
    assert not ok and "round 0's weights are not all 1" in e


@needs_drivers
def test_a_substituted_compressed_vector_is_refused(copy):
    _rewrite_txt(copy / CASE / "rounds/r00/n_vertex_function.txt", lambda a: a + 0.25)
    ok, e, _ = _errors(copy)
    assert not ok and "n_vertex_function.txt differs from the integration replay" in e


@needs_drivers
def test_a_substituted_map_is_refused(copy):
    path = copy / CASE / "rounds/r00/orig2cut.txt"
    lines = path.read_text().splitlines()
    r, c, v = lines[5].split()
    lines[5] = f"{r} {c} {float(v) + 1.0}"
    path.write_text("\n".join(lines) + "\n")
    ok, e, _ = _errors(copy)
    assert not ok and "orig2cut.txt differs from the mesher-input replay" in e


@needs_drivers
def test_changed_mesh_connections_are_refused(copy):
    path = copy / CASE / "rounds/r00/mesh_faces.txt"
    a = np.loadtxt(path, dtype=int, ndmin=2)
    a[[0, 1]] = a[[1, 0]]
    np.savetxt(path, a, fmt="%d")
    ok, e, _ = _errors(copy)
    assert not ok and "connections differ from the mesher replay" in e


@needs_drivers
def test_changed_corner_functions_are_refused(copy):
    _rewrite_txt(copy / CASE / "rounds/r00/corners.txt", lambda a: a + 1.0)
    ok, e, _ = _errors(copy)
    assert not ok and "corners.txt differs from the integration replay" in e


@needs_drivers
def test_a_missing_round_is_refused(copy):
    shutil.move(str(copy / CASE / "rounds/r00"), str(copy / CASE / "rounds/r01"))
    ok, e, _ = _errors(copy)
    assert not ok and "not numbered without a gap" in e


@needs_drivers
def test_changed_solver_input_is_refused(copy):
    p = copy / CASE / "solver_input.npz"
    z = dict(np.load(p))
    z["fixed"] = z["fixed"][1:]
    np.savez(p, **z)
    ok, e, _ = _errors(copy)
    assert not ok and "the solver input's fixed differs from the clean-up replay" in e


@needs_drivers
def test_a_moved_fixed_vertex_is_refused(copy):
    inp = np.load(copy / CASE / "solver_input.npz")
    v = int(inp["fixed"][0])
    def move(a):
        a[v, 0] += 0.005
        return a
    _rewrite_txt(copy / CASE / "final.txt", move)
    ok, e, _ = _errors(copy)
    assert not ok and "gates differ from the geometry" in e and "'fixed'" in e


@needs_drivers
def test_moved_interior_vertex_contradicts_qualification(copy):
    inp = np.load(copy / CASE / "solver_input.npz")
    free = np.setdiff1d(np.arange(len(inp["V"])), np.r_[inp["fixed"], inp["sliding"]])
    def move(a):
        a[free[0], 2] += 0.05
        return a
    _rewrite_txt(copy / CASE / "final.txt", move)
    ok, e, _ = _errors(copy)
    assert not ok and ("geometry says False" in e or "contradicts the geometry" in e)


@needs_drivers
def test_a_false_status_both_ways_is_refused(copy):
    status = json.loads((copy / CASE / "case.json").read_text())["status"]
    other = "NOT_SOLVED" if status == "SOLVED" else "SOLVED"
    for fn in (copy / CASE / "case.json",):
        _edit_json(fn, lambda d: d.update(status=other))
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status=other))
    _edit_json(copy / "results.json", lambda d: d["cases"][0].update(status=other))
    ok, e, _ = _errors(copy)
    assert not ok and "contradicts the geometry" in e


@needs_drivers
def test_a_ledger_that_contradicts_the_case_is_refused(copy):
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status="FOLDS"))
    ok, e, _ = _errors(copy)
    assert not ok and "the ledger says FOLDS" in e


@needs_drivers
def test_an_undercharged_case_is_refused(copy):
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(charged_s=1.0))
    ok, e, _ = _errors(copy)
    assert not ok and "charged 1.0 s" in e


@needs_drivers
def test_changed_settings_are_refused(copy):
    _edit_json(copy / "plan.json", lambda d: d["gates"].update(flat=1e-3))
    ok, e, _ = _errors(copy)
    assert not ok and "differ from the frozen ones" in e


@needs_drivers
def test_changed_saved_source_is_refused(copy):
    p = copy / "source/scripts/increment12_p5a.py"
    p.write_text(p.read_text() + "\n# changed\n")
    ok, e, _ = _errors(copy)
    assert not ok and "differs from its recorded digest" in e


@needs_drivers
def test_a_stale_hash_is_refused(copy):
    p = copy / CASE / "final.txt"
    p.write_text(p.read_text() + "\n")
    r = p5a.verify(copy)
    assert not r["ok"] and any("hash mismatch" in x for x in r["errors"])


@needs_drivers
def test_interrupted_accounting_and_flag(copy):
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status="INTERRUPTED", charged_s=1.0, charge_note=p5a.INTERRUPTED_NOTE))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "interrupted but charged 1.0 s" in e
    charge = p5a._charged(copy / CASE)
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(charged_s=charge))
    _rebuild_results(copy)
    ok, e, flags = _errors(copy)
    assert ok, e
    assert "INTERRUPTED K_D0" in flags


@needs_drivers
def test_resume_runs_only_unattempted_cases(copy, monkeypatch):
    (copy / "manifest.json").unlink()
    (copy / "results.json").unlink()
    calls = []
    monkeypatch.setattr(p5a, "run_case", lambda *a: calls.append(a))
    summary = p5a.create(copy, resume=True)
    assert calls == [] and summary["complete"]


# --- what implementation review 1 found: contradictions the first verifier accepted -----------------

@needs_drivers
def test_a_false_stop_with_summary_and_pipeline_label_is_refused(copy):
    _edit_json(copy / CASE / "case.json", lambda d: d.update(status="TIMEOUT", why="solve"))
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status="TIMEOUT"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "does not match its last stage" in e


@needs_drivers
def test_missing_evidence_is_refused_not_skipped(copy):
    (copy / CASE / "triangulation.npz").unlink()
    ok, e, _ = _errors(copy)
    assert not ok and "triangulation.npz is required" in e


@needs_drivers
def test_missing_mesher_maps_and_outputs_are_refused(copy):
    for f in ("orig2cut.txt", "exact_orig2cut.txt", "integer_vars.txt", "mesh_vertices.txt", "mesh_degrees.txt", "mesh_faces.txt"):
        (copy / CASE / "rounds/r00" / f).unlink()
    ok, e, _ = _errors(copy)
    assert not ok and "is required after a fold-free round" in e


@needs_drivers
def test_a_removed_source_entry_is_refused(copy):
    (copy / "source/scripts/increment12_p5a.py").unlink()
    _edit_json(copy / "source_sha256.json", lambda d: d.pop("scripts/increment12_p5a.py"))
    ok, e, _ = _errors(copy)
    assert not ok and "sources differ from the current reviewed files" in e


@needs_drivers
def test_false_summary_values_are_refused(copy):
    _edit_json(copy / "results.json", lambda d: (d["cases"][0]["counts"].update(quads=999999), d["cases"][0].update(round_scores=[999]), d.update(k_pipeline_passed=False)))
    ok, e, _ = _errors(copy)
    assert not ok and "results.json differs" in e


@needs_drivers
@pytest.mark.parametrize("edit,needle", [
    (lambda d: d.update(start=dict(d["start"], flatness_max=42.0)), "starting measures"),
    (lambda d: d["singularities"].update(interior=[[1, 0.25]]), "singular points differ"),
    (lambda d: d["rows"].update(core=1.0), "fresh rows"),
    (lambda d: d["rounds"][0].update(folded_ids=[3]), "recorded fold count"),
    (lambda d: d["solver"].update(iterations=1), "solver iterations differs"),
    (lambda d: d["coverage"]["final"].update(covered_fraction=0.5), "recorded coverage"),
    (lambda d: d["measures"]["invalid_reasons"].update(short_edge=9), "recorded measures differ"),
    (lambda d: d["counts"].update(quads=1), "counts differ from the clean-up replay"),
])
def test_diagnostics_are_checked_against_the_evidence(copy, edit, needle):
    _edit_json(copy / CASE / "case.json", edit)
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and needle in e


@needs_drivers
def test_a_changed_field_check_is_refused(copy):
    p = copy / CASE / "field_check.txt"
    p.write_text(p.read_text().replace("roots_converged 1", "roots_converged 0"))
    ok, e, _ = _errors(copy)
    assert not ok and "failed field check" in e


@needs_drivers
def test_a_fractional_matching_is_refused(copy):
    p = copy / CASE / "rounds/r00/matching.txt"
    lines = p.read_text().splitlines()
    lines[0] = lines[0].strip() + ".0000000000001"
    p.write_text("\n".join(lines) + "\n")
    ok, e, _ = _errors(copy)
    assert not ok and "could not be checked" in e


@needs_drivers
def test_changed_clean_up_steps_are_refused(copy):
    p = copy / CASE / "clean_steps.npz"
    z = dict(np.load(p))
    z["placed_positions"] = z["placed_positions"] + 1e-3
    np.savez(p, **z)
    ok, e, _ = _errors(copy)
    assert not ok and "clean-up step placed_positions differs" in e


@needs_drivers
def test_a_damaged_ledger_stops_a_resume_before_anything_runs(copy, monkeypatch):
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"]["files"].update({"final.txt": "not-a-valid-digest"}))
    (copy / "manifest.json").unlink()
    (copy / "results.json").unlink()
    monkeypatch.setattr(p5a, "run_case", lambda *a: pytest.fail("a case was launched"))
    with pytest.raises(SystemExit, match="no longer match the ledger"):
        p5a.create(copy, resume=True)


@needs_drivers
def test_a_changed_plan_stops_a_resume(copy):
    _edit_json(copy / "plan.json", lambda d: d["gates"].update(flat=1.0))
    (copy / "manifest.json").unlink()
    with pytest.raises(SystemExit, match="plan and settings differ"):
        p5a.create(copy, resume=True)


@needs_drivers
def test_historical_mode_is_labelled_and_still_checks_integrity(copy):
    _edit_json(copy / "source_sha256.json", lambda d: d.update({"scripts/increment12_p5a.py": d["scripts/increment12_p5a.py"]}))
    r = p5a.verify(copy, historical=True)
    assert r["ok"] and any("HISTORICAL MODE" in f for f in r["flags"])
    p = copy / CASE / "rounds/r00/corners.txt"
    p.write_text(p.read_text() + "\n")
    r = p5a.verify(copy, historical=True)
    assert not r["ok"] and any("hash mismatch" in e for e in r["errors"])


@needs_drivers
def test_a_real_failed_field_solve_stops_with_field_error(tmp_path):
    """Constraint weights of NaN: the solve gives no finite answer, and the driver says so instead of writing a field."""
    s = p5a.surface("D0")
    tri = fm.triangulation(s)
    p5a._write_off(tmp_path / "m.off", tri)
    f, v, w = fm.constraints(s, tri, "K")
    p5a._write_constraints(tmp_path / "c.txt", f, v, w * np.nan)
    r = subprocess.run([str(p5a.BIN / "design_field"), str(tmp_path / "m.off"), str(tmp_path / "c.txt"), "1", "0", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 10 and "FIELD_ERROR" in r.stdout and not (tmp_path / "raw.rawfield").exists()


def _fake_bin(tmp_path, monkeypatch, design=None, mesh=None):
    """Stand-in drivers, so failures and timeouts are tested without a long numerical case."""
    d = tmp_path / "bin"
    d.mkdir()
    for name, body in (("design_field", design), ("field_to_mesh", mesh)):
        p = d / name
        p.write_text("#!/bin/sh\n" + (body or "exit 0") + "\n")
        p.chmod(0o755)
    monkeypatch.setattr(p5a, "BIN", d)


def _case_dir(tmp_path):
    c = tmp_path / "case"
    c.mkdir()
    return c


CASE_D0 = dict(id="K_D0", field="K", surface="D0")


def test_a_failed_root_conversion_is_a_field_error(tmp_path, monkeypatch):
    _fake_bin(tmp_path, monkeypatch, design='echo "FIELD_ERROR the root conversion did not converge"; exit 10')
    c = _case_dir(tmp_path)
    rec = p5a.run_case(CASE_D0, c, "synthetic")
    assert rec["status"] == "FIELD_ERROR" and "did not converge" in rec["why"]
    assert rec["stages"][-1]["status"] == "error" and rec["stages"][-1]["rc"] == 10
    errors = []
    p5a._check_stages(rec, c, errors)
    assert not [e for e in errors if "is required" not in e], errors


def test_a_field_stage_past_its_slot_is_killed_and_charged_in_full(tmp_path, monkeypatch):
    _fake_bin(tmp_path, monkeypatch, design="sleep 30")
    monkeypatch.setitem(p5a.SLOTS, "field", 4.0)
    rec = p5a.run_case(CASE_D0, _case_dir(tmp_path), "synthetic")
    assert rec["status"] == "TIMEOUT" and rec["why"] == "field"
    assert p5a._charged(None, rec) >= 4.0


def test_a_driver_crash_in_integration_is_a_recorded_error(tmp_path, monkeypatch):
    design = 'cd "$5" && printf "residual 1e-15\\nroots_converged 1\\nsmallest_root 1\\n" > field_check.txt && echo "4 1" > raw.rawfield'
    _fake_bin(tmp_path, monkeypatch, design=design, mesh="exit 3")
    rec = p5a.run_case(CASE_D0, _case_dir(tmp_path), "synthetic")
    assert rec["status"] == "ERROR" and rec["why"].startswith("integration") and rec["stages"][-1]["rc"] == 3


def test_a_parent_fault_becomes_a_recorded_stop(tmp_path, monkeypatch):
    b = tmp_path / "b"
    def boom(*a):
        raise RuntimeError("parent fault")
    monkeypatch.setattr(p5a, "run_case", boom)
    monkeypatch.setitem(p5a.PLANS, "synthetic", [CASE_D0])
    s = p5a.create(b, plan="synthetic")
    assert s["cases"][0]["status"] == "ERROR" and "parent fault" in s["cases"][0]["why"]


# --- what implementation review 2 found ---------------------------------------------------------------

def _drop_stage(b, names):
    """Remove stage entries from both records and bring the charge and summary into line, as a careful editor would."""
    cdir = b / CASE
    _edit_json(cdir / "case.json", lambda d: d.update(stages=[s for s in d["stages"] if s["stage"] not in names]))
    events = [json.loads(l) for l in (cdir / "stages.jsonl").read_text().splitlines()]
    (cdir / "stages.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events if e["stage"] not in names))
    rec = json.loads((cdir / "case.json").read_text())
    _edit_json(b / "attempts.json", lambda d: d["K_D0"].update(status=rec["status"], charged_s=p5a._charged(cdir, rec)))
    _rebuild_results(b)


@needs_drivers
def test_a_false_clean_up_stop_with_a_good_solve_kept_is_refused(copy):
    _edit_json(copy / CASE / "case.json", lambda d: d.update(status="SPLIT_ERROR", why="no ear"))
    _drop_stage(copy, ("solve",))
    ok, e, _ = _errors(copy)
    assert not ok and "clean-up does not stop, the case says SPLIT_ERROR" in e and "no solve stage is recorded" in e


@needs_drivers
def test_a_removed_mesher_stage_is_refused(copy):
    _drop_stage(copy, ("mesher",))
    ok, e, _ = _errors(copy)
    assert not ok and "a kept round with no mesher stage" in e


@needs_drivers
def test_a_fractional_count_in_a_summary_is_refused(copy):
    _edit_json(copy / "results.json", lambda d: d["cases"][0]["counts"].update(quads=d["cases"][0]["counts"]["quads"] + 1e-11))
    ok, e, _ = _errors(copy)
    assert not ok and "results.json differs" in e


@needs_drivers
def test_whole_numbers_saved_as_floats_are_refused(copy):
    p = copy / CASE / "triangulation.npz"
    z = dict(np.load(p))
    z["side"] = z["side"].astype(float)
    z["side"][0] += 1e-13
    z["nu"] = z["nu"] + 0.25
    np.savez(p, **z)
    ok, e, _ = _errors(copy)
    assert not ok and "triangulation's side differs" in e and "triangulation's nu differs" in e


@needs_drivers
def test_an_empty_program_list_is_refused(copy):
    (copy / "programs.json").write_text("{}\n")
    ok, e, _ = _errors(copy)
    assert not ok and "programs.json must list exactly" in e


@needs_drivers
def test_contradictory_preparation_data_is_refused(copy):
    _edit_json(copy / CASE / "prepare.json", lambda d: d.update(vertices=999999, triangles=123, nu=999, nv=999, target_edge=1000.0))
    ok, e, _ = _errors(copy)
    assert not ok and "prepare.json differs" in e


@needs_drivers
def test_consistent_zero_charges_are_refused(copy):
    cdir = copy / CASE
    def zero(d):
        for s in d["stages"]:
            s["seconds"] = 0.0
        for r in d["rounds"]:
            r["seconds"] = 0.0
    _edit_json(cdir / "case.json", zero)
    events = [json.loads(l) for l in (cdir / "stages.jsonl").read_text().splitlines()]
    (cdir / "stages.jsonl").write_text("".join(json.dumps(dict(e, seconds=0.0) if e["event"] == "end" else e) + "\n" for e in events))
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(charged_s=0.0))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "impossible time" in e and "the solver took" in e


@needs_drivers
def test_contradictory_solver_records_are_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(seconds=999999.0, iterations=999999, stop="fabricated stop"))
    _edit_json(copy / CASE / "case.json", lambda d: d["solver"].update(iterations=999999, stop="fabricated stop"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "stop reason is not one it can give" in e and "outside its settings" in e and "the solver took" in e


@needs_drivers
def test_a_resume_with_a_file_and_its_ledger_entry_removed_is_refused(copy, monkeypatch):
    (copy / CASE / "final.txt").unlink()
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"]["files"].pop("final.txt"))
    (copy / "manifest.json").unlink()
    (copy / "results.json").unlink()
    monkeypatch.setattr(p5a, "run_case", lambda *a: pytest.fail("a case was launched"))
    with pytest.raises(SystemExit, match="final.txt is required"):
        p5a.create(copy, resume=True)


def test_a_fault_after_a_stage_started_charges_that_stage_and_keeps_the_rounds(tmp_path):
    c = _case_dir(tmp_path)
    (c / "stages.jsonl").write_text('{"event": "start", "stage": "field"}\n{"event": "end", "stage": "field", "status": "ok", "seconds": 5.0, "rc": 0}\n'
                                    '{"event": "start", "stage": "integration"}\n')
    rec = p5a._fault(CASE_D0, c, dict(id="K_D0", field="K", surface="D0", rounds=[dict(round=0)], stages=[]), RuntimeError("late fault"))
    assert rec["status"] == "ERROR" and rec["why"].startswith("integration") and rec["rounds"] == [dict(round=0)]
    assert p5a._charged(c, rec) == 305.0 and rec["stages"][-1]["status"] == "error"
    errors = []
    p5a._check_stages(rec, c, errors)
    assert not [e for e in errors if "is required" not in e and "rounds' times" not in e], errors


def test_a_fault_before_any_stage_verifies_as_an_honest_stop(tmp_path, monkeypatch):
    b = tmp_path / "b"
    def boom(*a):
        raise RuntimeError("parent fault")
    monkeypatch.setattr(p5a, "run_case", boom)
    p5a.create(b, plan="synthetic")
    r = p5a.verify(b)
    assert r["ok"], r["errors"]
    assert json.loads((b / "attempts.json").read_text())["K_D0"]["charged_s"] == p5a.SLOTS["field"]


def test_a_stage_past_its_slot_within_its_allowance_is_flagged(tmp_path):
    errors, flags = [], []
    rec = _rec("FOLDS", "", ("field", "ok"), ("integration", "ok"))
    rec["stages"][1]["seconds"] = 320.0
    p5a._check_stages(rec, tmp_path, errors, flags)
    assert any("past its 300.0 s slot" in f for f in flags)
    assert not any("above what is allowed" in e for e in errors)


# --- what implementation review 3 found --------------------------------------------------------------

@needs_drivers
def test_a_max_iters_stop_before_the_budget_is_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(stop="max_iters", termination="max_iters"))
    _edit_json(copy / CASE / "case.json", lambda d: d["solver"].update(stop="max_iters"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "does not fit" in e


@needs_drivers
def test_nan_step_times_are_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(step_times=[float("nan")] * len(d["step_times"])))
    ok, e, _ = _errors(copy)
    assert not ok and "not finite and non-negative" in e


@needs_drivers
def test_an_error_label_cannot_hide_an_invalid_final_mesh(copy):
    _edit_json(copy / CASE / "case.json", lambda d: d.update(status="ERROR", why="solve: controlled fault"))
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status="ERROR"))
    (copy / CASE / "final.txt").write_text("0 0 0\n")
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "final mesh does not match" in e


@needs_drivers
def test_an_error_label_cannot_hide_changed_judged_claims(copy):
    _edit_json(copy / CASE / "case.json", lambda d: (d.update(status="ERROR", why="solve: controlled fault"), d["gates"].update(flatness=not d["gates"]["flatness"])))
    _edit_json(copy / "attempts.json", lambda d: d["K_D0"].update(status="ERROR"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "gates differ from the geometry" in e


def _rc_edit(b, stage, rc):
    def on_case(d):
        next(s for s in d["stages"] if s["stage"] == stage)["rc"] = rc
    _edit_json(b / CASE / "case.json", on_case)
    path = b / CASE / "stages.jsonl"
    events = [json.loads(l) for l in path.read_text().splitlines()]
    next(e for e in events if e["event"] == "end" and e["stage"] == stage)["rc"] = rc
    path.write_text("".join(json.dumps(e) + "\n" for e in events))


@needs_drivers
@pytest.mark.parametrize("stage,rc", [("field", 10), ("mesher", 13), ("integration", 3), ("cleanup", 1), ("solve", 1)])
def test_return_codes_that_contradict_a_good_stage_are_refused(copy, stage, rc):
    _rc_edit(copy, stage, rc)
    ok, e, _ = _errors(copy)
    assert not ok and "ended 'ok' with return code" in e


@needs_drivers
def test_a_round_marker_that_contradicts_the_functions_is_refused(copy):
    (copy / CASE / "rounds/r00/integrated.done").write_text("folded 500 zero_area 600\n")
    ok, e, _ = _errors(copy)
    assert not ok and "marker differs from its recomputed fold count" in e


@needs_drivers
def test_a_real_parent_fault_after_integration_starts_verifies_as_an_honest_stop(tmp_path, monkeypatch):
    b = tmp_path / "b"
    begin = p5a.Stages.begin
    def fail_at_integration(self, name):
        begin(self, name)
        if name == "integration":
            raise RuntimeError("controlled fault")
    monkeypatch.setattr(p5a.Stages, "begin", fail_at_integration)
    s = p5a.create(b, plan="synthetic")
    assert s["cases"][0]["status"] == "ERROR" and s["cases"][0]["why"].startswith("integration")
    monkeypatch.setattr(p5a.Stages, "begin", begin)
    r = p5a.verify(b)
    assert r["ok"], r["errors"]
    rec = json.loads((b / CASE / "case.json").read_text())
    assert p5a._charged(b / CASE, rec) >= p5a.SLOTS["integration"]
    assert (b / CASE / "rounds/r00/weights.txt").exists() and not (b / CASE / "rounds/r01").exists()    # no retry
    _rewrite_txt(b / CASE / "rounds/r00/weights.txt", lambda a: a * 3.0)
    ok, e, _ = _errors(b)
    assert not ok and "unfinished round's weights" in e


# --- what P5b's implementation review 1 found in the shared checks -------------------------------------

@needs_drivers
def test_converged_without_a_qualifying_iterate_is_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(qualifying=False))
    _edit_json(copy / CASE / "case.json", lambda d: d["solver"].update(qualifying=False))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "non-qualifying record" in e


@needs_drivers
def test_a_cancelled_stop_long_before_the_deadline_is_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(stop="cancelled", termination="cancelled", deadline_hit=True))
    _edit_json(copy / CASE / "case.json", lambda d: d["solver"].update(stop="cancelled"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "does not fit its last step time" in e


def _solver_errors(tmp_path, **v):
    (tmp_path / "solver.json").write_text(json.dumps(v))
    errors = []
    p5a._check_solver(dict(id="K_D0", surface="D0"), tmp_path, dict(stages=[]), errors)
    return errors


@pytest.mark.parametrize("stop", ["no acceptable step", "singular step"])
def test_a_rejected_step_on_the_very_last_iteration_is_legal(tmp_path, stop):
    budget = p5a.config("D0").iters_main + p5a.config("D0").iters_polish
    n = budget - 1
    errors = _solver_errors(tmp_path, stop=stop, termination=stop, iterations=budget, qualifying=False, seconds=1.0, deadline_hit=False,
                            step_times=[0.001 * i for i in range(n)], steps=[dict(step=i + 1) for i in range(n)])
    assert errors == []


@needs_drivers
def test_a_parent_fault_folder_with_a_contradictory_marker_or_no_weights_is_refused(tmp_path, monkeypatch, bundle):
    b = tmp_path / "b"
    begin = p5a.Stages.begin
    def fail_at_integration(self, name):
        begin(self, name)
        if name == "integration":
            raise RuntimeError("controlled fault")
    monkeypatch.setattr(p5a.Stages, "begin", fail_at_integration)
    p5a.create(b, plan="synthetic")
    monkeypatch.setattr(p5a.Stages, "begin", begin)
    assert p5a.verify(b)["ok"]
    good = bundle / CASE / "rounds/r00/corners.txt"
    r00 = b / CASE / "rounds/r00"
    shutil.copyfile(good, r00 / "corners.txt")
    (r00 / "integrated.done").write_text("folded 500 zero_area 600\n")
    ok, e, _ = _errors(b)
    assert not ok and "unfinished round's marker differs" in e
    (r00 / "corners.txt").unlink()
    (r00 / "integrated.done").unlink()
    (r00 / "weights.txt").unlink()
    ok, e, _ = _errors(b)
    assert not ok and "unfinished round has no weights" in e


@needs_drivers
def test_a_case_record_that_names_another_case_is_refused(copy):
    _edit_json(copy / CASE / "case.json", lambda d: d.update(surface="T1"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "names a different case" in e


# --- what P5b's implementation review 2 found in the shared checks -------------------------------------

@needs_drivers
def test_a_locked_corner_stop_with_a_solve_history_is_refused(copy):
    _edit_json(copy / CASE / "solver.json", lambda d: d.update(stop="contradictory locked corners", termination="contradictory locked corners"))
    _edit_json(copy / CASE / "case.json", lambda d: d["solver"].update(stop="contradictory locked corners"))
    _rebuild_results(copy)
    ok, e, _ = _errors(copy)
    assert not ok and "happens before any iteration" in e and "locked corners conflict" in e


LOCKED = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0.5], [0, 1, 0]], float)


def _locked_start():
    return dict(V=LOCKED, Q=np.array([[0, 1, 2, 3]]), fixed=np.arange(4))


def _early_return_record():
    """What the real solver and the real record builder give for four locked corners that are not coplanar."""
    res = p5a.solve_constrained(LOCKED, np.array([[0, 1, 2, 3]]), [], None, p5a.config("D0"), fixed_ids=np.arange(4))
    assert res.stop_reason == "contradictory locked corners"
    return res, dict(p5a.p1b._solver_record(res, 0.01, []), deadline_hit=False)


def test_the_real_locked_corner_early_return_is_legal(tmp_path):
    res, v = _early_return_record()
    (tmp_path / "solver.json").write_text(json.dumps(p5a.pf.jsonable(v)))
    np.savetxt(tmp_path / "final.txt", res.V, fmt="%.17g")
    errors = []
    p5a._check_solver(dict(id="X", surface="D0"), tmp_path, dict(stages=[]), errors, start=_locked_start())
    assert errors == []


def test_a_locked_corner_stop_without_a_conflict_or_with_a_moved_mesh_is_refused(tmp_path):
    res, v = _early_return_record()
    (tmp_path / "solver.json").write_text(json.dumps(p5a.pf.jsonable(v)))
    np.savetxt(tmp_path / "final.txt", res.V + 0.1, fmt="%.17g")
    errors = []
    p5a._check_solver(dict(id="X", surface="D0"), tmp_path, dict(stages=[]), errors, start=_locked_start())
    assert any("final mesh differs" in e for e in errors)
    errors = []
    p5a._check_solver(dict(id="X", surface="D0"), tmp_path, dict(stages=[]), errors, start=dict(_locked_start(), fixed=np.arange(3)))
    assert any("locked corners conflict" in e for e in errors)


def test_a_conflict_in_the_start_with_any_other_stop_is_refused(tmp_path):
    (tmp_path / "solver.json").write_text(json.dumps(dict(stop="max_iters", termination="max_iters", iterations=0, qualifying=False, seconds=1.0,
                                                          deadline_hit=False, step_times=[], steps=[])))
    errors = []
    p5a._check_solver(dict(id="X", surface="D0"), tmp_path, dict(stages=[]), errors, start=_locked_start())
    assert any("locked corners conflict" in e for e in errors)


def _fault_folder(tmp_path, monkeypatch):
    """A real parent fault just after integration starts: round 0 holds its weights and nothing else."""
    b = tmp_path / "b"
    begin = p5a.Stages.begin
    def fail_at_integration(self, name):
        begin(self, name)
        if name == "integration":
            raise RuntimeError("controlled fault")
    monkeypatch.setattr(p5a.Stages, "begin", fail_at_integration)
    p5a.create(b, plan="synthetic")
    monkeypatch.setattr(p5a.Stages, "begin", begin)
    assert p5a.verify(b)["ok"]
    return b


def _relabel(b, why, stage_status, rc):
    """Rewrite the fault's last stage and status as an integration error, in the case record, the log and the ledger."""
    def on_case(d):
        d.update(status="INTEGRATION_ERROR", why=why)
        d["stages"][-1].update(status=stage_status, rc=rc)
    _edit_json(b / CASE / "case.json", on_case)
    path = b / CASE / "stages.jsonl"
    events = [json.loads(l) for l in path.read_text().splitlines()]
    events[-1].update(status=stage_status, rc=rc)
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    _edit_json(b / "attempts.json", lambda d: d[CASE.split("/")[-1]].update(status="INTEGRATION_ERROR"))
    _rebuild_results(b)


@needs_drivers
def test_the_integration_error_label_cannot_hide_a_contradictory_marker(tmp_path, monkeypatch, bundle):
    b = _fault_folder(tmp_path, monkeypatch)
    r00 = b / CASE / "rounds/r00"
    shutil.copyfile(bundle / CASE / "rounds/r00/corners.txt", r00 / "corners.txt")
    (r00 / "integrated.done").write_text("folded 500 zero_area 600\n")
    _relabel(b, "anything", "error", None)
    ok, e, _ = _errors(b)
    assert not ok and "unfinished round's marker differs" in e and "needs exit 12 and no marker" in e


@needs_drivers
def test_an_integration_error_with_good_functions_and_a_true_marker_is_refused(tmp_path, monkeypatch, bundle):
    b = _fault_folder(tmp_path, monkeypatch)
    r00 = b / CASE / "rounds/r00"
    shutil.copyfile(bundle / CASE / "rounds/r00/corners.txt", r00 / "corners.txt")
    shutil.copyfile(bundle / CASE / "rounds/r00/integrated.done", r00 / "integrated.done")
    _relabel(b, "anything", "ok", None)
    ok, e, _ = _errors(b)
    assert not ok and "functions that cannot be fold-checked" in e


@needs_drivers
def test_an_honest_driver_stop_with_exit_12_verifies(tmp_path, monkeypatch):
    b = _fault_folder(tmp_path, monkeypatch)
    why = "INTEGRATION_ERROR integrate returned false\n"
    (b / CASE / "rounds/r00/log.txt").write_text(why)
    (b / CASE / "rounds/r00/corners.txt").write_text("")
    _relabel(b, why, "error", 12)
    ok, e, _ = _errors(b)
    assert ok, e


def _exit_12_folder(tmp_path, monkeypatch, bundle, reason, corners):
    """A driver stop with this reason and these kept functions: "none" keeps no file, "empty" an empty one, "good" the
    complete finite functions, "nan" the same with one non-finite value, "short" all but the last row."""
    b = _fault_folder(tmp_path, monkeypatch)
    r00 = b / CASE / "rounds/r00"
    why = f"INTEGRATION_ERROR {reason}\n"
    (r00 / "log.txt").write_text(why)
    good = np.loadtxt(bundle / CASE / "rounds/r00/corners.txt", ndmin=2)
    if corners == "empty":
        (r00 / "corners.txt").write_text("")
    elif corners == "good":
        np.savetxt(r00 / "corners.txt", good, fmt="%.17g")
    elif corners == "nan":
        good[0, 0] = np.nan
        np.savetxt(r00 / "corners.txt", good, fmt="%.17g")
    elif corners == "short":
        np.savetxt(r00 / "corners.txt", good[:-1], fmt="%.17g")
    _relabel(b, why, "error", 12)
    return b


@needs_drivers
@pytest.mark.parametrize("reason,corners", [
    ("cannot read the field", "none"),
    ("weights file too short", "none"),
    ("integrate returned false", "empty"),
    ("integrate returned false", "good"),
    ("integrate returned false", "nan"),
    ("non-finite functions", "nan"),
])
def test_each_exit_12_reason_verifies_with_what_the_driver_must_have_kept(tmp_path, monkeypatch, bundle, reason, corners):
    ok, e, _ = _errors(_exit_12_folder(tmp_path, monkeypatch, bundle, reason, corners))
    assert ok, e


@needs_drivers
@pytest.mark.parametrize("reason,corners,says", [
    ("cannot read the field", "good", "stops before any functions exist"),
    ("weights file too short", "empty", "stops before any functions exist"),
    ("integrate returned false", "none", "none were kept"),
    ("integrate returned false", "short", "complete functions or an empty file"),
    ("non-finite functions", "good", "all finite"),
    ("non-finite functions", "none", "none were kept"),
    ("non-finite functions", "empty", "needs complete functions"),
    ("something the driver never says", "none", "not a reason the driver gives"),
])
def test_an_exit_12_reason_that_contradicts_the_kept_functions_is_refused(tmp_path, monkeypatch, bundle, reason, corners, says):
    ok, e, _ = _errors(_exit_12_folder(tmp_path, monkeypatch, bundle, reason, corners))
    assert not ok and says in e


@needs_drivers
def test_functions_that_cannot_be_checked_give_an_honest_integration_error(tmp_path, monkeypatch, bundle):
    b = _fault_folder(tmp_path, monkeypatch)
    r00 = b / CASE / "rounds/r00"
    good = np.loadtxt(bundle / CASE / "rounds/r00/corners.txt", ndmin=2)
    np.savetxt(r00 / "corners.txt", good[:-1], fmt="%.17g")
    (r00 / "integrated.done").write_text("folded 0 zero_area 0\n")
    why = f"{len(good) - 1} rows of functions for {len(good)} triangles"
    assert p5a._function_problem(good[:-1], len(good)) == why
    _relabel(b, why, "ok", None)
    ok, e, _ = _errors(b)
    assert ok, e
    _relabel(b, "another reason", "ok", None)
    ok, e, _ = _errors(b)
    assert not ok and "reason differs from what is wrong" in e


def _solve_stage(**kw):
    return dict(dict(stage="solve", status="timeout", seconds=p5a.SOLVE_ALLOWANCE_S, rc=None), **kw)


def test_a_solve_timed_out_from_outside_may_run_past_its_budget_and_the_extra_is_reported():
    errors, flags = [], []
    p5a._check_solve_time("X", _solve_stage(seconds=p5a.SOLVE_ALLOWANCE_S + 0.018), errors, flags)
    assert errors == [] and any("0.018 s more" in f for f in flags)


def test_a_solve_timed_out_from_outside_before_its_budget_ran_out_is_refused():
    errors = []
    p5a._check_solve_time("X", _solve_stage(seconds=5.0), errors)
    assert any("before its" in e for e in errors)


@pytest.mark.parametrize("stage", [dict(status="ok", rc=0), dict(status="error", rc=1), dict(status="timeout", rc=0)])
def test_a_child_that_returned_after_its_budget_is_still_refused(stage):
    errors = []
    p5a._check_solve_time("X", _solve_stage(seconds=p5a.SOLVE_ALLOWANCE_S + 0.018, **stage), errors)
    assert any("above what is allowed" in e for e in errors)


def test_an_outer_timeout_needs_no_solver_record_and_cannot_leave_one(tmp_path):
    rec = _rec("TIMEOUT", "solve", ("field", "ok"), ("integration", "ok"), ("mesher", "ok"), ("cleanup", "ok"))
    rec["stages"].append(_solve_stage())
    errors = []
    p5a._check_stages(rec, tmp_path, errors)
    assert not any("solver.json" in e or "solver record" in e for e in errors), errors
    (tmp_path / "solver.json").write_text("{}")
    errors = []
    p5a._check_stages(rec, tmp_path, errors)
    assert any("cannot have left a solver record" in e for e in errors)
