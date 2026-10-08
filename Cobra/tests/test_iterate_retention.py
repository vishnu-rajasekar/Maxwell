"""Increment 02: valid-iterate retention -- fixtures and decision rules."""
import numpy as np
import pytest

from facade_copilot.experiments import implicit_saddle as ex
from facade_copilot.experiments import iterate_retention as ir


@pytest.fixture(scope="module")
def grid():
    g = np.linspace(-1, 1, 41)
    X, Y = np.meshgrid(g, g, indexing="ij")
    x, y = X.ravel(), Y.ravel()
    return x, y, ex.S_point(x, y)


# --- fixtures ----------------------------------------------------------------

def test_c1_is_exactly_increment_01(grid):
    x, y, _ = grid
    a1, a2 = ir.case_field("C1_inc01", x, y)
    b1, b2 = ex.supplied_field(x, y)
    assert np.array_equal(a1, b1) and np.array_equal(a2, b2)


@pytest.mark.parametrize("case", list(ir.CASES))
def test_case_is_a_valid_nontrivial_fixture(case, grid):
    x, y, P = grid
    D1, D2 = ir.case_field(case, x, y)
    assert ex.conjugacy_residual(P, D1, D2).stats()["rms"] >= 1e-3           # nontrivial defect
    assert ex.line_angle_deg(D1, D2).min() >= ex.DEPENDENT_ANGLE_DEG           # families separated
    th1, th2 = ir.CASES[case](x, y)
    assert np.std(np.broadcast_to(th1, x.shape)) + np.std(np.broadcast_to(th2, x.shape)) > 1e-3  # not global


def test_cases_are_distinct(grid):
    x, y, _ = grid
    fields = {k: ir.case_field(k, x, y)[0] for k in ir.CASES}
    keys = list(fields)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            assert ex.line_angle_deg(fields[keys[i]], fields[keys[j]]).mean() > 1.0


# --- retention rule ------------------------------------------------------------

T = 1e-8


def test_retains_first_qualifying_iterate():
    flat = [1e-3, 1e-9, 1e-12, 1e-15]
    assert ir.retain_first_qualifying(flat, [True] * 4, T) == 1


def test_skips_invalid_flat_and_valid_nonflat_iterates():
    flat = [1e-12, 1e-3, 1e-12, 1e-9]
    valid = [False, True, False, True]
    assert ir.retain_first_qualifying(flat, valid, T) == 3


def test_iterate_zero_can_qualify():
    assert ir.retain_first_qualifying([1e-16, 1e-3], [True, False], T) == 0


def test_reports_none_when_nothing_qualifies():
    assert ir.retain_first_qualifying([1e-12, 1e-3], [False, True], T) is None


def test_retained_mesh_is_never_replaced_by_a_later_better_one():
    """'Retain once found': a later, even flatter valid iterate does not
    displace the first qualifying one."""
    assert ir.retain_first_qualifying([1e-3, 9e-9, 1e-16], [True, True, True], T) == 1


# --- per-case rule: unaccepted sides carry deceptively better scores -----------

def _m(accepted, it, surf, intent):
    return dict(accepted=accepted, retained_iteration=it, surface_dev=surf, intent_dev=intent)


GOOD = dict(it=20, surf=1e-3, intent=10.0)
DECEPTIVE = dict(it=1, surf=1e-12, intent=0.01)   # looks better, but not accepted


def test_case_only_field_accepted():
    o = ir.case_outcome(_m(False, **DECEPTIVE), _m(True, **GOOD), 0.1)
    assert o["outcome"] == "field_better"
    assert o["convergence_winner"] == "field" and o["surface_fidelity_winner"] == "field"


def test_case_only_direct_accepted():
    o = ir.case_outcome(_m(True, **GOOD), _m(False, **DECEPTIVE), 0.1)
    assert o["outcome"] == "direct_better"
    assert o["surface_fidelity_winner"] == "direct" and o["intent_retention_winner"] == "direct"


def test_case_neither_accepted():
    o = ir.case_outcome(_m(False, **DECEPTIVE), _m(False, **DECEPTIVE), 0.1)
    assert o["outcome"] == "neither"
    assert o["convergence_winner"] == "neither" and o["surface_fidelity_winner"] == "neither"


def test_case_both_accepted_compares_scores():
    o = ir.case_outcome(_m(True, 20, 1e-3, 5.0), _m(True, 10, 1e-6, 5.0), 0.1)
    assert o["outcome"] == "field_better"
    assert o["convergence_winner"] == "field" and o["surface_fidelity_winner"] == "field"
    assert o["intent_retention_winner"] == "tie"


def test_case_both_accepted_tie():
    o = ir.case_outcome(_m(True, 20, 1e-3, 5.0), _m(True, 21, 1.05e-3, 5.2), 0.1)
    assert o["outcome"] == "both_accepted_tie"


def test_case_both_accepted_split_credits_neither():
    o = ir.case_outcome(_m(True, 30, 1e-6, 5.0), _m(True, 10, 1e-3, 5.0), 0.1)
    assert o["convergence_winner"] == "field" and o["surface_fidelity_winner"] == "direct"
    assert o["outcome"] == "both_accepted_split"


# --- aggregate rule ---------------------------------------------------------------

def _agg(outs, comp=None):
    outs = {k: {"outcome": v} for k, v in outs.items()}
    return ir.aggregate_verdict(outs, comp or {k: True for k in outs})


def test_aggregate_needs_strict_majority():
    assert _agg({"a": "field_better", "b": "field_better", "c": "neither"})["retention_field_adds_value"]
    assert not _agg({"a": "field_better", "b": "neither"})["retention_field_adds_value"]   # 1 of 2 is not a majority


def test_aggregate_vetoed_by_any_direct_better():
    v = _agg({"a": "field_better", "b": "field_better", "c": "field_better", "d": "direct_better"})
    assert not v["retention_field_adds_value"]


def test_aggregate_ignores_excluded_cases():
    v = _agg({"a": "field_better", "b": "direct_better"}, {"a": True, "b": False})
    assert v["retention_field_adds_value"] and v["excluded_cases"] == ["b"]


def test_aggregate_never_authorizes_facade_work():
    v = _agg({"a": "field_better"})
    assert v["facade_work_authorized"] is False
    assert not _agg({}, {})["retention_field_adds_value"]
