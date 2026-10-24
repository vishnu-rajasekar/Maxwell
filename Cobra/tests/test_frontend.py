"""Shared frontend core (workflow/frontend.py): Analyze vs Explore, study
browsing, the isolated export policy, and the bake plan's exact outlines."""
import json

import numpy as np
import pytest

from facade_copilot.planarity import planarity_residuals
from facade_copilot.workflow.export import validate_bundle
from facade_copilot.workflow.frontend import bake_plan, run_study
from facade_copilot.workflow.studies import StudyCache

FAST = json.dumps({"search": {"planarize_iters": 3, "boundary_modes": ["fixed"], "bracing": ["retain"]}})


def _grid(n=3, size=6000.0, rise=400.0):
    xs = np.linspace(-size / 2, size / 2, n + 1)
    V = np.array([[x, y, rise * (x / xs[-1]) * (y / xs[-1])] for y in xs for x in xs])
    faces, lines, w = [], [], n + 1
    for j in range(n):
        for i in range(n):
            a, b, c, d = j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i
            faces += [[a, b, c], [a, c, d]]
            lines.append((V[a], V[c]))
    return V, faces, lines


def test_analyze_scores_only_the_supplied_design():
    V, f, l = _grid()
    out = run_study(V, f, l, settings=json.dumps({"search": {"bracing": ["retain"]}}), mode="analyze",
                    cache=StudyCache(2))
    assert [c.candidate_id for c in out["result"].candidates] == ["baseline"]


def test_explore_adds_alternatives_and_modes_are_separate_studies():
    V, f, l = _grid()
    cache = StudyCache(4)
    a = run_study(V, f, l, settings=FAST, mode="analyze", cache=cache)
    e = run_study(V, f, l, settings=FAST, mode="explore", cache=cache)
    assert a["study_id"] != e["study_id"]
    assert len(e["result"].candidates) > len(a["result"].candidates)
    assert run_study(V, f, l, settings=FAST, mode="explore", cache=cache, compute=False)["study_id"] == e["study_id"]
    assert cache.computations == 2


def test_browse_without_compute_reports_not_computed():
    V, f, l = _grid()
    out = run_study(V, f, l, settings=FAST, mode="explore", cache=StudyCache(2), compute=False)
    assert out["status"] == "not_computed" and out["result"] is None


def test_frontend_uses_the_isolated_export_policy(tmp_path):
    cache = StudyCache(4)
    A = run_study(*_grid(rise=400.0), settings=FAST, mode="explore", export_root=str(tmp_path), cache=cache)
    B = run_study(*_grid(rise=900.0), settings=FAST, mode="explore", export_root=str(tmp_path), cache=cache)
    A2 = run_study(*_grid(rise=400.0), settings=FAST, mode="explore", export_root=str(tmp_path), cache=cache,
                   compute=False)
    assert A["bundle"] != B["bundle"] and A2["bundle"] == A["bundle"] and A2["bundle_action"] == "reused"
    assert validate_bundle(A2["bundle"], A["signature"]) == (True, "ok")


def test_bake_plan_outlines_are_exact_float64():
    V, f, l = _grid()
    out = run_study(V + 7e4, f, [(a + 7e4, b + 7e4) for a, b in l], settings=FAST, mode="explore",
                    cache=StudyCache(2))
    res = out["result"]
    plan = bake_plan(res, out["study_id"])
    assert {p["candidate_id"] for p in plan} == {c.candidate_id for c in res.candidates}
    for p, c in zip(plan, res.candidates):
        P = np.array([o["points"][:4] for o in p["outlines"]]).reshape(-1, 3)
        Fq = np.arange(len(P)).reshape(-1, 4)
        assert np.array_equal(P, c.V_model[res.design.F].reshape(-1, 3))      # no rounding on the way
        assert planarity_residuals(P, Fq)["norm_max"] == pytest.approx(p["planarity_norm_max"], rel=1e-12)
        assert all(o["points"][0] == o["points"][-1] for o in p["outlines"])  # closed
