"""Increment 09 preflight: measurements with known answers, the first P1
fixture, and every failure path of the evidence-folder check (--verify)."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
from facade_copilot.coverage import coverage, coverage_refinement, self_intersections  # noqa: E402
from facade_copilot.node_geometry import beam_twist_deg  # noqa: E402


def test_every_known_answer_check_passes():
    rows = pf.diagnostics()
    assert len(rows) == 10
    failed = [r["name"] for r in rows if not r["ok"]]
    assert not failed, failed


def test_maxima_never_drop_under_refinement():
    """Nested sampling: a finer step only adds points."""
    V, F = pf._flat_grid(10)
    keep = np.ones(len(F), bool)
    keep[[12, 13, 57]] = False
    vals = [lv["region_to_candidate_max"] for lv in coverage_refinement(V, F[keep], V, F, 3.0, 5)["levels"]]
    assert all(b >= a for a, b in zip(vals, vals[1:]))


def test_area_ratio_is_not_coverage():
    """Same panel area, different coverage pattern: shrunken versus holed."""
    V, F = pf._flat_grid(10)
    keep = np.ones(len(F), bool)
    keep[[44, 45, 54, 55]] = False
    s = np.sqrt(0.96)
    Vs = np.c_[5 + s * (V[:, :2] - 5), V[:, 2:]]
    hole, shr = coverage(V, F[keep], V, F, 0.25), coverage(Vs, F, V, F, 0.25)
    assert abs(hole["candidate_area"] - shr["candidate_area"]) < 1e-9
    assert hole["perimeter"]["candidate_to_region_max"] > 3.9         # the hole's own edge is far from the outline
    assert shr["perimeter"]["candidate_to_region_max"] < 0.2


def test_folded_sheet_is_reported_as_self_intersecting():
    V, F = pf._flat_grid(4)
    W = V.copy()
    W[:, 2] = 0.5 * (W[:, 0] - 5)
    assert len(self_intersections(V, F)) == 0
    assert len(self_intersections(np.vstack([V, W]), np.vstack([F, F + len(V)]))) > 0


def test_beam_twist_is_zero_on_a_cylinder_grid_and_positive_on_a_saddle():
    th = np.linspace(0, np.pi, 7)
    z = np.linspace(0, 3, 5)
    T, Z = np.meshgrid(th, z, indexing="ij")
    Vc = np.c_[np.cos(T).ravel(), np.sin(T).ravel(), Z.ravel()]
    idx = np.arange(7 * 5).reshape(7, 5)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    assert beam_twist_deg(Vc, F)[1].max() < 1e-6                     # curvature-line grid: no twist
    X, Y = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(-1, 1, 5), indexing="ij")
    R = np.array([[np.cos(0.5), -np.sin(0.5)], [np.sin(0.5), np.cos(0.5)]])
    XY = np.c_[X.ravel(), Y.ravel()] @ R.T                           # a grid not along curvature lines
    Vs = np.c_[XY, XY[:, 0] ** 2 - XY[:, 1] ** 2]
    assert beam_twist_deg(Vs, F)[1].max() > 1.0


def test_first_p1_fixture_is_feasible_but_blocks_the_legacy_solver():
    fx = pf.feasible_bound_fixture()
    assert fx["known_solution"]["all_valid"] and fx["known_solution"]["planarity"] < 1e-14
    assert not fx["minimum_change_endpoint"]["all_valid"]             # ignoring the limits leads out of bounds
    assert fx["legacy"]["termination"] == "blocked by validity"
    assert fx["legacy"]["planarity"] > 1e-10


# --- the evidence folder ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def synthetic_bundle(tmp_path_factory):
    out = tmp_path_factory.mktemp("pf") / "bundle"
    pf.create(out, "synthetic")
    return out


def _copy(src, tmp_path):
    dst = tmp_path / "b"
    shutil.copytree(src, dst)
    return dst


def _remanifest(b):
    """Rewrite the manifest after an edit, as if the folder had been made that
    way: tests the checks that do not rely on file hashes."""
    files = {str(p.relative_to(b)): pf.sha256(p) for p in sorted(b.rglob("*")) if p.is_file()
             and p.name != "manifest.json"}
    pf.jdump(b / "manifest.json", dict(files=files))


def test_fresh_folder_verifies(synthetic_bundle):
    r = pf.verify(synthetic_bundle)
    assert r["ok"], r["errors"]
    res = json.loads((synthetic_bundle / "results.json").read_text())
    assert res["solves_run"] == 2 and res["diagnostics_all_ok"]
    assert all(c["history"]["reproduced"] for c in res["cases"])
    assert (synthetic_bundle / "contact_sheet.png").exists()


def test_create_refuses_an_existing_folder(synthetic_bundle):
    with pytest.raises(SystemExit, match="refusing"):
        pf.create(synthetic_bundle, "synthetic")


def test_changed_file_is_reported_as_overwritten(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    p = b / "cases" / "SYN_lifted" / "final.obj"
    p.write_text(p.read_text() + "\n# edited\n")
    r = pf.verify(b)
    assert not r["ok"] and any("overwritten" in e for e in r["errors"])


def test_missing_file_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    (b / "cases" / "SYN_lifted_reversed" / "seed.obj").unlink()
    r = pf.verify(b)
    assert not r["ok"] and any("missing file" in e for e in r["errors"])


def test_missing_planned_case_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    res = json.loads((b / "results.json").read_text())
    res["cases"] = [c for c in res["cases"] if c["id"] != "SYN_lifted_reversed"]
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    r = pf.verify(b)
    assert not r["ok"] and any("case missing" in e for e in r["errors"])


def test_changed_budget_is_reported(synthetic_bundle, monkeypatch):
    monkeypatch.setattr(pf, "SOLVE_CAP_S", 60.0)
    r = pf.verify(synthetic_bundle)
    assert not r["ok"] and any("budgets differ" in e for e in r["errors"])


def test_verdict_contradicting_its_gates_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    p = b / "cases" / "SYN_lifted" / "case.json"
    rec = json.loads(p.read_text())
    rec["original"]["passed"] = True                                  # its planarity gate is False
    pf.jdump(p, rec)
    _remanifest(b)
    r = pf.verify(b)
    assert not r["ok"] and any("disagrees with its own gates" in e for e in r["errors"])


def test_recorded_measurement_that_does_not_recompute_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    res = json.loads((b / "results.json").read_text())
    res["cases"][0]["measured"]["valid"]["n_invalid"] += 3
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    r = pf.verify(b)
    assert not r["ok"] and any("recomputes to" in e for e in r["errors"])


def test_changed_source_is_reported_as_stale(synthetic_bundle, tmp_path, monkeypatch):
    fake_root = tmp_path / "root"
    shutil.copytree(synthetic_bundle / "source", fake_root)
    p = fake_root / "src" / "facade_copilot" / "planarity.py"
    p.write_text(p.read_text() + "\n# changed after the run\n")
    monkeypatch.setattr(pf, "ROOT", fake_root)
    r = pf.verify(synthetic_bundle)
    assert r["ok"]                                                    # stale is a warning, not a failure
    assert r["stale_sources"] == ["src/facade_copilot/planarity.py"]


def test_remeasure_reuses_solves_and_detects_a_changed_source_folder(synthetic_bundle, tmp_path):
    src = _copy(synthetic_bundle, tmp_path)
    out = tmp_path / "remeasured"
    s = pf.create(out, "synthetic", reuse=src)
    assert s["solves_run_here"] == 0 and s["solves_run"] == 2
    assert s["solves_reused_from"]["folder"] == str(src)
    assert pf.verify(out)["ok"]
    a = (src / "cases" / "SYN_lifted" / "final.obj").read_text()
    assert (out / "cases" / "SYN_lifted" / "final.obj").read_text() == a      # geometry copied unchanged
    m = src / "manifest.json"
    m.write_text(m.read_text().replace("{", "{ ", 1))
    r = pf.verify(out)
    assert not r["ok"] and any("reused from has changed" in e for e in r["errors"])


# --- review round 1: the checks must recompute, not just look present ------------------------

def _edit_case(b, cid, fn_case=None, fn_entry=None):
    p = b / "cases" / cid / "case.json"
    rec = json.loads(p.read_text())
    if fn_case:
        fn_case(rec)
    pf.jdump(p, rec)
    res = json.loads((b / "results.json").read_text())
    entry = next(c for c in res["cases"] if c["id"] == cid)
    if fn_entry:
        fn_entry(entry, rec)
    pf.jdump(b / "results.json", res)
    _remanifest(b)


def test_invented_settings_are_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    _edit_case(b, "SYN_lifted", lambda r: r.update(config={"not_a_solver_setting": True}))
    r = pf.verify(b)
    assert not r["ok"] and any("not recorded" in e for e in r["errors"])
    b2 = _copy(synthetic_bundle, tmp_path / "x")
    _edit_case(b2, "SYN_lifted", lambda r: r["config"].update(angle_min_deg=30.0))
    assert any("plan says" in e for e in pf.verify(b2)["errors"])


def test_impossible_iteration_count_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)

    def bump(entry, rec):
        entry["iterations"] = rec["solver"]["iterations"]
    _edit_case(b, "SYN_lifted", lambda r: r["solver"].update(iterations=999999), bump)
    r = pf.verify(b)
    assert not r["ok"] and any("outside the planned budget" in e for e in r["errors"])


def test_failed_known_answer_check_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    res = json.loads((b / "results.json").read_text())
    res["diagnostics"][0]["ok"] = False
    res["diagnostics_all_ok"] = False
    pf.jdump(b / "results.json", res)
    _remanifest(b)
    r = pf.verify(b)
    assert not r["ok"] and any("known-answer checks" in e for e in r["errors"])


def test_a_flatness_gate_contradicting_the_geometry_is_reported(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)

    def lie(rec):                                     # the final mesh is 0.04 out of flat
        rec["original"]["gates"]["planarity"] = True
        rec["original"]["passed"] = True

    _edit_case(b, "SYN_lifted", lie, lambda entry, rec: entry.update(original_passed=True))
    r = pf.verify(b)
    assert not r["ok"] and any("contradicts the recorded gate planarity" in e for e in r["errors"])


def test_a_result_that_does_not_reproduce_is_flagged_not_hidden(synthetic_bundle, tmp_path):
    b = _copy(synthetic_bundle, tmp_path)
    case = next(c for c in pf.PLANS["synthetic"] if c["id"] == "SYN_lifted")

    def other(entry, rec):
        entry["termination"] = rec["solver"]["termination"]
        entry["history"] = pf.jsonable(pf.compare_history(case, rec, b / "inputs"))
    _edit_case(b, "SYN_lifted", lambda r: r["solver"].update(termination="max_iters"), other)
    r = pf.verify(b)
    assert r["ok"], r["errors"]
    assert any(f.startswith("NOT REPRODUCED SYN_lifted") for f in r["flags"])


def test_departure_percentile_is_weighted_by_area():
    """Codex's counterexample: 100 units of area at departure 0, 1 unit at 1."""
    V = np.array([[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0], [20, 0, 0], [21, 0, 0], [21, 1, 0], [20, 1, 0]], float)
    F = np.array([[0, 1, 2, 3], [4, 5, 6, 7]])
    C = V.copy()
    C[4:, 2] = 1
    assert coverage(C, F, V, F, 20)["departure_p95"] == 0.0


def test_coverage_rule_boundaries():
    V, F = pf._flat_grid(4)                                           # 10 x 10, panels 2.5 wide
    far = coverage(V + [0, 0, 3.0], F, V, F, 0.5)                     # beyond reach (longest edge 2.5)
    assert far["reach"] == 2.5 and far["covered_fraction"] == 0 and abs(far["gap_max"] - 3.0) < 1e-12
    near = coverage(V + [0, 0, 2.0], F, V, F, 0.5)                    # within reach
    assert near["covered_fraction"] == 1 and abs(near["departure_max"] - 2.0) < 1e-12
    # reach is the longest panel edge, not the diagonal used to split the quad (review round 2)
    U = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0.0]])
    Fu = np.array([[0, 1, 2, 3]])
    c = coverage(U + [0, 0, 1.2], Fu, U, Fu, 0.1)
    assert c["reach"] == 1.0 and c["covered_fraction"] == 0


@pytest.mark.parametrize("tilt, covers", [(50.0, True), (59.0, True), (61.0, False), (70.0, False)])
def test_panels_tilted_beyond_60_degrees_never_cover(tilt, covers):
    """A finite panel rising at `tilt` degrees over a narrow region strip: it
    covers the strip below 60 degrees and never above (review round 2: the
    previous distance-ratio rule let a 70 degree panel cover)."""
    h = np.tan(np.radians(tilt))
    P = np.array([[0, 0, 0.1], [1, 0, 0.1 + h], [1, 1, 0.1 + h], [0, 1, 0.1]])
    R = np.array([[0, 0.2, 0], [0.01, 0.2, 0], [0.01, 0.8, 0], [0, 0.8, 0]])
    F = np.array([[0, 1, 2, 3]])
    c = coverage(P, F, R, F, 0.1, reach=10.0)
    assert (c["covered_fraction"] == 1.0) is covers and (c["covered_fraction"] == 0.0) is not covers


# --- review round 2: the remesh cases' settings ----------------------------------------------

def _qr_folder(tmp_path):
    b = tmp_path / "qr"
    for rel in ("scripts/exploratory/remesh_tang_probe.py", "src/facade_copilot/planarize/tang_hybrid.py"):
        (b / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, b / "source" / rel)
    case = next(c for c in pf.PLANS["baseline"] if c["id"] == "QR_uniform")
    rec = dict(config=dict(w_fair=1.0, w_prox=1.0, circularity=False, note="as in remesh_tang_probe.py"),
               original=dict(summary=dict(tag="QR_uniform_plainPQ")), solver=dict(iterations=5))
    return b, case, rec


def test_remesh_settings_checked_against_record_probe_and_solver_defaults(tmp_path):
    b, case, rec = _qr_folder(tmp_path)
    assert pf._check_settings(case, rec, b) == []
    rec["config"] = {"not_a_solver_setting": True}                   # Codex's counterexample
    assert any("differ from the plan" in m for m in pf._check_settings(case, rec, b))


def test_remesh_settings_changed_in_the_saved_sources_are_reported(tmp_path):
    b, case, rec = _qr_folder(tmp_path)
    probe = b / "source/scripts/exploratory/remesh_tang_probe.py"
    probe.write_text(probe.read_text().replace("HybridConfig(w_fair=1.0,", "HybridConfig(w_fair=0.5,"))
    assert any("the probe source passes" in m for m in pf._check_settings(case, rec, b))
    b2, case, rec = _qr_folder(tmp_path / "x")
    solver = b2 / "source/src/facade_copilot/planarize/tang_hybrid.py"
    solver.write_text(solver.read_text().replace("max_backtracks: int = 8", "max_backtracks: int = 3"))
    assert any("solver defaults" in m for m in pf._check_settings(case, rec, b2))


def test_settings_check_leaves_no_bytecode_in_the_folder(tmp_path):
    b, case, rec = _qr_folder(tmp_path)
    pf._check_settings(case, rec, b)
    assert not list(b.rglob("__pycache__"))
