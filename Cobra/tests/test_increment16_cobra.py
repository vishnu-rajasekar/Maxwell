"""Increment 16, part 2: Cobra-side changes (fixed perimeter in the assessment). Non-held-out surfaces only."""
import numpy as np
import pytest

from facade_copilot.planarize.assess import GridLimits, assess_supplied_grid, end_checks, fixed_unchanged, restore_fixed


def plane_project(P):
    P = np.asarray(P, float)
    T = P.copy()
    T[:, 2] = 0.0
    return T, np.tile([0.0, 0.0, 1.0], (len(P), 1))


def warped_grid(n=4, lift=0.05):
    xs = np.linspace(0.0, 3.0, n)
    V = np.array([[x, y, 0.0] for x in xs for y in xs])
    V[0, 0] = -0.0                                       # a boundary coordinate stored as minus zero
    ids = np.arange(n * n).reshape(n, n)
    F = np.stack((ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:]), -1).reshape(-1, 4)
    inner = [i for i in range(n * n) if 0 < i // n < n - 1 and 0 < i % n < n - 1]
    V[inner, 2] = lift * np.array([1.0, -1.0, -1.0, 1.0])[: len(inner)]
    boundary = [i for i in range(n * n) if i not in inner]
    return V, F, np.array(boundary)


def test_restore_and_compare_on_stored_bits():
    V0 = np.array([[-0.0, 1.0, 2.0], [3.0, 4.0, 5.0]])
    V = V0 + 0.0                                          # -0.0 + 0.0 is +0.0
    assert np.array_equal(V, V0) and not fixed_unchanged(V, V0, [0])
    assert fixed_unchanged(restore_fixed(V, V0, [0]), V0, [0])


def test_a_fixed_perimeter_solve_keeps_every_fixed_bit(tmp_path):
    V0, F, fixed = warped_grid()
    lim = GridLimits(move_max=1.0, departure_max=0.5, edge_min=0.2, angle_min_deg=20.0, flat_eps=1e-10)
    kept = []
    res = assess_supplied_grid(V0, F, plane_project, lim, time_limit_s=60, fixed_ids=fixed, on_keep=kept.append)
    assert res.status == "repair_found", res.solver
    assert np.abs(res.V[:, 2]).max() < 1e-6                   # interior corners moved onto the plane
    assert fixed_unchanged(res.V, V0, fixed) and res.checks["fixed_ok"]
    assert kept and all(fixed_unchanged(k["V"], V0, fixed) for k in kept)
    assert all(k["best"] is None or fixed_unchanged(k["best"], V0, fixed) for k in kept)
    # a grid whose fixed vertex lost its minus sign fails Cobra's own end checks
    W = res.V.copy()
    W[0, 0] = 0.0
    assert not end_checks(W, F, V0, plane_project, lim, fixed)["fixed_ok"]


def test_millimetres_keep_the_fixed_bits_but_the_solver_is_not_unit_free():
    V0, F, fixed = warped_grid()
    lim = GridLimits(move_max=1.0, departure_max=0.5, edge_min=0.2)
    m = assess_supplied_grid(V0, F, plane_project, lim, time_limit_s=60, fixed_ids=fixed)
    lim_mm = GridLimits(move_max=1000.0, departure_max=500.0, edge_min=200.0)
    mm = assess_supplied_grid(V0 * 1000.0, F, plane_project, lim_mm, time_limit_s=60, fixed_ids=fixed)
    assert m.status == mm.status == "repair_found"
    assert fixed_unchanged(mm.V, V0 * 1000.0, fixed)
    # ConstrainedConfig has absolute tolerances in metres (delta, limit_slack, reduction_until, ...), so the same
    # model in millimetres follows a different path: this is why the command solves in metres (Part 2, item 5)
    assert np.abs(mm.V / 1000.0 - m.V).max() > 1e-9


def test_cobras_obstruction_is_safe_under_translation():
    from facade_copilot.planarize.obstruction import movement_obstruction
    F = np.array([[0, 1, 2, 3]])
    V = np.array([[0., 0., 0.], [1., -1., 0.], [2., -1., -1.], [1., 0., -1.]])
    z0 = float(2 ** 30 + 1000)
    P = V.copy()
    P[:, 2] = z0 + (1 + np.spacing(z0)) * V[:, 2]
    h = 1.2
    assert not movement_obstruction(P, F, 1e-10 * h, 1e-10, 1e-8 * h)["obstructed"]
    W = V.copy()
    W[2, 2] += 0.01
    a = movement_obstruction(W, F, 1e-10 * h, 1e-10, 1e-8 * h)
    b = movement_obstruction(W + [0, 0, z0], F, 1e-10 * h, 1e-10, 1e-8 * h)
    assert a["obstructed"] and b["obstructed"] and abs(a["lower_bound"] - b["lower_bound"]) < 1e-8


def test_a_deadline_passed_while_the_right_hand_side_is_built_stops_the_solve(monkeypatch):
    import scipy.sparse as sp

    from facade_copilot.planarize import constrained as C
    clock = [1.0]

    class Late:                                     # building the right-hand side moves the clock past the deadline
        def __array__(self, dtype=None, copy=None):
            clock[0] = 2.0
            return np.ones(3, dtype=dtype)

    calls = []
    monkeypatch.setattr(C.spla, "spsolve", lambda *a, **k: calls.append(1) or np.zeros(a[0].shape[0]))

    def guard():
        if clock[0] >= 1.5:
            raise C._TimeUp

    M = sp.identity(3, format="csr")
    r = Late()
    with pytest.raises(C._TimeUp):
        C.damped_least_squares(M, r, 1e-8, guard=guard)
    assert calls == []                              # the sparse solve never started
