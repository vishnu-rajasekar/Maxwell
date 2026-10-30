"""Increment 10b (P1b), change (b): the blocking-limit rule. Tests frozen in
INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md before the comparison."""
import numpy as np
import pytest

import facade_copilot.planarize.constrained as C
from test_constrained_solver import CFG2, LOCK1, CFG1, check2, cyl_proj, cylinder, lifted, line_proj, plane_proj
from facade_copilot.planarize.tang_hybrid import grid_polylines

SLACK = 1e-6


def _solve2(rounds, blocking, seed=7, noise=0.05):
    _, Vs, F, corners, outline, pls = cylinder(seed, noise)
    cfg = C.ConstrainedConfig(**{**CFG2.__dict__, "max_active_rounds": rounds, "blocking_limit": blocking})
    return C.solve_constrained(Vs, F, pls, cyl_proj, cfg, outline_ids=outline, outline_project=line_proj,
                               fixed_ids=corners), F, outline


@pytest.mark.parametrize("rounds", [1, 2])
def test_rule_turns_the_capped_working_set_stall_into_a_qualifying_solve(rounds):
    off, F, outline = _solve2(rounds, False)
    on, _, _ = _solve2(rounds, True)
    assert off.stop_reason == "no acceptable step" and not off.qualifying
    c = check2(on.V, F, outline)
    assert on.stop_reason == "converged" and on.qualifying
    assert c["flat"] <= 1e-10 and c["departure"] <= 0.03 and c["outline"] <= 1e-9 and c["valid"]
    assert 0.5 <= c["edges"][0] and c["edges"][1] <= 1.5
    assert any(h["blocker"] is not None for h in on.history)


def test_default_rounds_never_block_and_match_p1_bit_for_bit():
    off, _, _ = _solve2(50, False)
    on, _, _ = _solve2(50, True)
    assert not any(h["blocker"] is not None for h in on.history)
    assert np.array_equal(off.V, on.V) and off.iterations == on.iterations


def test_rule_on_keeps_fixture1_and_determinism():
    V, F = lifted()
    cfg = C.ConstrainedConfig(**{**CFG1.__dict__, "blocking_limit": True})
    a = C.solve_constrained(V, F, grid_polylines(3, 3), plane_proj, cfg, fixed_ids=LOCK1)
    b = C.solve_constrained(V, F[:, ::-1], grid_polylines(3, 3), plane_proj, cfg, fixed_ids=LOCK1)
    assert a.qualifying and np.array_equal(a.V, b.V)


def test_working_set_used_pending_and_carry_are_kept_apart():
    """Final-round additions are pending (not in W_used), final-round releases are
    pending removals (still in W_used), and the carry list is W after updates plus
    an accepted blocker."""
    seen_add = seen_remove = False
    for rounds in (1, 2):
        r, _, _ = _solve2(rounds, True)
        for h in r.history:
            used, add, rem = set(h["w_used"]), set(h["pending_add"]), set(h["pending_remove"])
            assert not (add & used) and rem <= used
            post = (used | add) - rem
            expect = post | ({h["blocker"]} if h["blocker"] is not None else set())
            assert set(h["carry"]) == expect
            seen_add |= bool(add)
            seen_remove |= bool(rem)
    assert seen_add and seen_remove


def test_blocking_candidates_slack_band_ties_and_empty_set():
    g = np.array([-0.75e-6, SLACK, 0.5, 0.5, 0.2])
    Gdx = np.array([-10.0, -10.0, -1.0, -1.0, +1.0])
    row, t0 = C.blocking_candidate(g, Gdx, [], SLACK)
    assert row == 1 and abs(t0 - 1.5 * SLACK / 10.0) < 1e-18          # g = +slack is a candidate
    row, _ = C.blocking_candidate(g[[0, 2, 3]], Gdx[[0, 2, 3]], [], SLACK)
    assert row == 1                                                    # -0.75e-6 excluded; tie -> lower index
    assert C.blocking_candidate(g, Gdx, [0, 1, 2, 3], SLACK) == (None, 1.0)   # empty candidate set
    assert C.blocking_candidate(np.array([5.0]), np.array([-1.0]), [], SLACK) == (None, 1.0)   # beyond t = 1


def test_slack_band_rows_are_still_protected_by_the_held_check():
    """A row inside the slack band is not a blocker candidate, yet counts as holding:
    in a real solve, a trial that would push it below -slack is refused although the
    merit allowed it, and a shorter step is accepted instead (review R3 (i))."""
    g = np.array([-0.75e-6])
    assert C.blocking_candidate(g, np.array([-1.0]), [], SLACK) == (None, 1.0)
    r, _, _ = _solve2(1, True, seed=7, noise=0.1)
    seen = []
    for h in r.history:
        for tr in h["trials"]:
            if tr["merit_ok"] and len(tr["held_broken"]) == 1:      # the held check alone refused it
                row, g0, gt = tr["held_broken"][0]
                if -SLACK <= g0 < 0:
                    assert gt < -SLACK and row != h["blocker"]       # band rows are never blockers
                    assert h["step_length"] < tr["t"]                # a shorter step was accepted instead
                    seen.append((h["step"], row, g0))
    assert any(abs(g0 + 0.75e-6) < 0.05e-6 for _, _, g0 in seen), seen   # e.g. row 57 at -7.6e-7, step 30
    assert len({s for s, _, _ in seen}) >= 3


def test_carry_after_acceptance_including_shorter_steps_but_not_after_rejection():
    assert C.carry_after([3, 7], 5, accepted=True) == [3, 5, 7]       # whatever length was accepted
    assert C.carry_after([3, 7], 5, accepted=False) == [3, 7]
    assert C.carry_after([3, 7], None, accepted=True) == [3, 7]
    # a real solve accepts a step shorter than t0 and carries the blocker into the next step,
    # where only the rule can have put it (it is neither in W_used nor pending) -- review R3 (ii)
    s, _, _ = _solve2(1, True, seed=6, noise=0.05)
    assert s.stop_reason == "converged" and s.qualifying
    short = [h for h in s.history if h["blocker"] is not None and h["step_length"] < h["t0"]]
    assert short and all(h["blocker"] in h["carry"] for h in short)
    only_rule = [h for h in short if h["blocker"] not in set(h["w_used"]) | set(h["pending_add"])]
    assert only_rule and only_rule[0]["step"] == 9 and only_rule[0]["blocker"] == 73
    r, _, _ = _solve2(5, True)                            # ends with a rejected step
    rej = r.blocking_rejected
    assert r.stop_reason == "no acceptable step" and rej is not None
    assert rej["carry"] == sorted(rej["post_update"])     # nothing carried from a rejected step
