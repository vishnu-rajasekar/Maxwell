"""Increment 10 comparison script: its plan and the helpers that shape each case."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import increment10_comparison as cmp  # noqa: E402
from facade_copilot.planarize.tang_hybrid import grid_polylines  # noqa: E402


def test_plan_is_the_frozen_fourteen_solves():
    assert len(cmp.PLAN) == cmp.MAX_SOLVES == 14
    assert sum(c["solver"] == "new" for c in cmp.PLAN) == 12 and sum(c["solver"] == "legacy" for c in cmp.PLAN) == 2
    assert cmp.SOLVE_CAP_S == 900.0 and cmp.TOTAL_CAP_S == 3.5 * 3600
    assert cmp.ROOF_LIMITS == dict(w_fair=1.0, departure_max=0.5, edge_min=0.75, edge_max=4.0, angle_min_deg=30.0,
                                   aspect_max=3.0, length_ratio_max=1.5, turn_max_deg=20.0)


def test_skirt_inner_patch_drops_the_ring_on_three_sides():
    keep, (ni, nj) = cmp._inner(15, 9)                 # the skirt is cells i 9-23, j 0-8
    assert (ni, nj) == (13, 8)                          # the Increment 08 patch
    idx = np.arange(15 * 9).reshape(15, 9)
    assert keep.tolist() == idx[1:-1, :-1].ravel().tolist()


def test_remesh_polylines_match_grid_lines_on_a_regular_grid():
    ni, nj = 5, 4
    idx = np.arange(ni * nj).reshape(ni, nj)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    pls, bnd = cmp._polylines(F, ni * nj)
    canon = lambda p: tuple(p) if p[0] < p[-1] else tuple(p[::-1])
    assert {canon(list(p)) for p in pls} == {canon(list(p)) for p in grid_polylines(ni, nj)}
    assert set(bnd.tolist()) == set(np.r_[idx[0], idx[-1], idx[:, 0], idx[:, -1]].tolist())


def test_old_solver_results_are_mapped_to_the_matching_new_cases():
    assert cmp.LEGACY_FROM_P0["ROOF_outline_plain_new"] == "I08_A"
    assert cmp.LEGACY_FROM_P0["ROOF_slideoff_circular_new"] == "I08_D"
    assert set(cmp.LEGACY_FROM_P0) <= {c["id"] for c in cmp.PLAN}


# --- review R1: --verify must recompute, not trust (a small synthetic folder) ---------------

import json  # noqa: E402
import shutil  # noqa: E402

import pytest  # noqa: E402

import increment09_preflight as pf  # noqa: E402


@pytest.fixture(scope="module")
def syn_bundle(tmp_path_factory):
    out = tmp_path_factory.mktemp("cmp") / "bundle"
    cmp.create(out, plan="synthetic")
    return out


def _copy(src, tmp_path):
    dst = tmp_path / "b"
    shutil.copytree(src, dst)
    return dst


def _remanifest(b):
    files = {str(p.relative_to(b)): pf.sha256(p) for p in sorted(b.rglob("*"))
             if p.is_file() and p.name != "manifest.json"}
    pf.jdump(b / "manifest.json", dict(files=files))


def _edit(b, cid, fn_case=None, fn_results=None):
    p = b / "cases" / cid / "case.json"
    rec = json.loads(p.read_text())
    if fn_case:
        fn_case(rec)
    pf.jdump(p, rec)
    res = json.loads((b / "results.json").read_text())
    if fn_results:
        fn_results(res)
    pf.jdump(b / "results.json", res)
    _remanifest(b)


def test_fresh_synthetic_folder_verifies(syn_bundle):
    r = cmp.verify(syn_bundle)
    assert r["ok"], r["errors"]
    res = json.loads((syn_bundle / "results.json").read_text())
    assert res["solves_run"] == 2 and res["cases"][0]["original_passed"]


def test_changed_settings_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    _edit(b, "SYN_cyl_new", lambda r: r["config"].update(w_fair=123.0))
    assert any("settings differ" in e for e in cmp.verify(b)["errors"])


def test_a_setting_added_after_the_run_is_accepted_only_at_its_p1_value(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    _edit(b, "SYN_cyl_new", lambda r: r["config"].pop("blocking_limit"))     # a record saved before P1b
    r = cmp.verify(b)
    assert not any("settings differ" in e for e in r["errors"]), r["errors"]
    _edit(b, "SYN_cyl_new", lambda r: r["config"].update(blocking_limit=True))
    assert any("settings differ" in e for e in cmp.verify(b)["errors"])


def test_changed_budget_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    _edit(b, "SYN_cyl_new", lambda r: r["config"].update(iters_polish=440))
    assert any("settings differ" in e for e in cmp.verify(b)["errors"])


def test_a_verdict_that_disagrees_with_the_summary_or_the_geometry_is_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)

    def lie(rec):
        rec["original"]["gates"]["departure"] = False
        rec["original"]["passed"] = False
    _edit(b, "SYN_cyl_new", lie)                     # the summary still says it passed
    errs = cmp.verify(b)["errors"]
    assert any("disagree" in e for e in errs) and any("recompute differently" in e for e in errs)


def test_misreported_coverage_and_solve_count_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)

    def lie(res):
        res["cases"][0]["measured"]["coverage"]["final"]["final"]["covered_fraction"] = 0.123
        res["solves_run"] = 999
    _edit(b, "SYN_cyl_new", fn_results=lie)
    errs = cmp.verify(b)["errors"]
    assert any("covered_fraction" in e for e in errs) and any("solves_run" in e for e in errs)


def test_misreported_measures_in_the_case_record_are_caught(syn_bundle, tmp_path):
    b = _copy(syn_bundle, tmp_path)
    _edit(b, "SYN_cyl_new", lambda r: r["original"]["measures"].update(departure_m_max=123456789.0))
    assert any("recorded measures do not recompute" in e for e in cmp.verify(b)["errors"])


@pytest.mark.parametrize("key", ["candidate_to_region_max", "region_to_candidate_max", "overhang_max",
                                 "uncovered_area", "overhang_area", "overlap_area_estimate"])
def test_each_misreported_coverage_value_is_caught(syn_bundle, tmp_path, key):
    b = _copy(syn_bundle, tmp_path)

    def lie(res):
        res["cases"][0]["measured"]["coverage"]["final"]["final"][key] = 123456789.0
    _edit(b, "SYN_cyl_new", fn_results=lie)
    assert any("recorded coverage does not recompute" in e and key in e for e in cmp.verify(b)["errors"])
