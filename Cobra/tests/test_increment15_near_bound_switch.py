"""Increment 15: the opt-in switch pin_near_bound_only (INCREMENT_15_NEAR_BOUND_SWITCH.md)."""
import numpy as np
import pytest

import facade_copilot.planarize.constrained as C
from test_constrained_solver import CFG2, R0, _limits_now, check2, cyl_proj, cylinder, line_proj


def test_default_is_off():
    assert C.ConstrainedConfig().pin_near_bound_only is False


def _solve2(rounds, blocking, switch, seed=7, noise=0.05):
    _, Vs, F, corners, outline, pls = cylinder(seed, noise)
    cfg = C.ConstrainedConfig(**{**CFG2.__dict__, "max_active_rounds": rounds, "blocking_limit": blocking,
                                 "pin_near_bound_only": switch})
    return C.solve_constrained(Vs, F, pls, cyl_proj, cfg, outline_ids=outline, outline_project=line_proj,
                               fixed_ids=corners), F, outline


def test_explicit_off_is_bit_identical_to_the_default():
    a, _, _ = _solve2(50, False, False)
    _, Vs, F, corners, outline, pls = cylinder(7, 0.05)
    b = C.solve_constrained(Vs, F, pls, cyl_proj, C.ConstrainedConfig(**{**CFG2.__dict__, "max_active_rounds": 50}),
                            outline_ids=outline, outline_project=line_proj, fixed_ids=corners)
    assert np.array_equal(a.V, b.V) and a.iterations == b.iterations


@pytest.mark.parametrize("blocking", [False, True])
def test_switch_on_converges_and_qualifies_on_the_cylinder_fixture(blocking):
    res, F, outline = _solve2(50, blocking, True)
    c = check2(res.V, F, outline)
    assert res.stop_reason == "converged" and res.qualifying
    assert c["flat"] <= 1e-10 and c["outline"] <= 1e-9 and c["valid"]


def test_switch_on_cylinder_restoration_ends_with_every_limit_held():
    """The departure-limit scenario of test_reprojection_on_a_fixed_curved_reference...: with the switch on the
    solve must still end feasible, with no limit broken (it may need fewer restoration episodes)."""
    V, _, F, corners, _, pls = cylinder()
    idx = np.arange(30).reshape(6, 5)
    inner = np.isin(np.arange(30), idx[1:-1, 1:-1].ravel())
    rng = np.random.default_rng(11)
    th, r = np.arctan2(V[:, 1], V[:, 2]), np.full(30, R0)
    th[inner] += rng.normal(0, 0.012, inner.sum())
    r[inner] += 0.0099
    Vs = np.c_[V[:, 0] + np.where(inner, rng.normal(0, 0.05, 30), 0.0), r * np.sin(th), r * np.cos(th)]
    cfg = C.ConstrainedConfig(edge_min=0.5, edge_max=1.5, angle_min_deg=30, departure_max=0.01, departure_at_centres=False,
                              w_fair=0.1, pin_near_bound_only=True)
    res = C.solve_constrained(Vs, F, pls, cyl_proj, cfg, fixed_ids=corners)
    assert res.stop_reason == "converged" and res.qualifying
    assert int((_limits_now(res.V, F, pls, cfg) < -cfg.limit_slack).sum()) == 0
