"""Increment 15, part 2: the solver's movement cap, Cobra's obstruction check and the grid verdict.

Only non-benchmark meshes are used here (an R = 4 m, r = 1.5 m torus); the benchmark inputs (R = 6 m,
r = 2 m) never reach Cobra before the frozen run."""
import numpy as np
import pytest

from facade_copilot.planarize import assess as asm
from facade_copilot.planarize.constrained import ConstrainedConfig, Problem, initial_normals, solve_constrained
from facade_copilot.planarize.obstruction import face_bounds, movement_obstruction

R_T, r_T = 4.0, 1.5


def project(P):
    P = np.asarray(P, float)
    rho = np.hypot(P[:, 0], P[:, 1])
    core = np.column_stack((R_T * P[:, 0] / rho, R_T * P[:, 1] / rho, np.zeros(len(P))))
    d = P - core
    n = d / np.linalg.norm(d, axis=1)[:, None]
    return core + r_T * n, n


def grid(m=24, n=12):
    u, v = np.meshgrid(np.arange(m) * 2 * np.pi / m, np.arange(n) * 2 * np.pi / n, indexing="ij")
    V = np.stack(((R_T + r_T * np.cos(v)) * np.cos(u), (R_T + r_T * np.cos(v)) * np.sin(u), r_T * np.sin(v)),
                 axis=-1).reshape(-1, 3)
    ids = np.arange(m * n).reshape(m, n)
    nx = np.roll(ids, -1, axis=0)
    F = np.stack((ids, nx, np.roll(nx, -1, axis=1), np.roll(ids, -1, axis=1)), axis=-1).reshape(-1, 4)
    return V, F


def median_edge(V, F):
    e = np.unique(np.sort(np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1), axis=0)
    return float(np.median(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)))


def lifted(k=40, amount=0.15):
    V, F = grid()
    W = V.copy()
    W[k] += amount * project(V[k:k + 1])[1][0]
    return W, F


def limits_for(V, F, cap_ratio, fit_ratio=0.4):
    h = median_edge(V, F)
    return asm.GridLimits(move_max=cap_ratio * h, departure_max=fit_ratio * h, edge_min=0.25 * h), h


# --- the movement cap row --------------------------------------------------------------------------

def test_movement_rows_are_appended_last_and_leave_every_other_row_unchanged():
    V, F = lifted()
    N0, _ = initial_normals(V, F, project(V)[1][F].mean(axis=1))
    x = np.concatenate([V.ravel() + 0.01 * np.sin(np.arange(V.size)), N0.ravel()])
    plain = Problem(V, F, [], ConstrainedConfig(edge_min=0.1), nref=N0)
    capped = Problem(V, F, [], ConstrainedConfig(edge_min=0.1, move_max=0.2), nref=N0)
    G0, g0 = plain.lim(x)
    G1, g1 = capped.lim(x)
    assert len(g1) == len(g0) + len(V)
    assert np.array_equal(g1[:len(g0)], g0)
    assert (G1[:len(g0)] != G0).nnz == 0


def test_movement_row_jacobian_matches_finite_differences():
    V, F = lifted()
    N0, _ = initial_normals(V, F, project(V)[1][F].mean(axis=1))
    pb = Problem(V, F, [], ConstrainedConfig(edge_min=0.1, move_max=0.2), nref=N0)
    rng = np.random.default_rng(2)
    x = np.concatenate([(V + 0.05 * rng.normal(size=V.shape)).ravel(), N0.ravel()])
    G, g = pb.lim(x)
    rows = np.arange(len(g) - len(V), len(g))
    d = rng.normal(size=x.size)
    eps = 1e-7
    fd = (pb.lim(x + eps * d)[1][rows] - pb.lim(x - eps * d)[1][rows]) / (2 * eps)
    assert np.allclose(G[rows] @ d, fd, rtol=1e-6, atol=1e-8)
    # value: (m^2 - |v - v0|^2) / m^2 with the solver's inset m
    dv = x[:pb.iN].reshape(-1, 3) - V
    assert np.allclose(g[rows], 1 - (dv * dv).sum(1) / pb.mmax ** 2)


def test_a_capped_solve_never_moves_a_vertex_beyond_the_cap():
    V, F = lifted()
    h = median_edge(V, F)
    cap = 0.08 * h
    seen = []

    def watch(P):
        if len(P) == len(V):
            seen.append(np.asarray(P, float).copy())     # every accepted iterate (and the seed)
        return project(P)

    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=cap)
    res = solve_constrained(V, F, [], watch, cfg)
    assert len(seen) >= 3
    assert max(np.linalg.norm(P - V, axis=1).max() for P in seen) <= cap
    assert np.linalg.norm(res.V - V, axis=1).max() <= cap


# --- the obstruction -------------------------------------------------------------------------------

def test_obstruction_of_a_twisted_quad_is_the_analytic_rms():
    z = 0.05
    V = np.array([[1, 0, z], [0, 1, -z], [-1, 0, z], [0, -1, -z]], float)
    F = np.array([[0, 1, 2, 3]])
    r0, D0 = face_bounds(V, F)
    assert r0[0] == pytest.approx(z, rel=1e-9) and D0[0] == pytest.approx(2.0)
    assert movement_obstruction(V, F, 0.049)["obstructed"]
    assert not movement_obstruction(V, F, 0.0501)["obstructed"]
    assert not movement_obstruction(V, F, 0.0499, guard=1e-3)["obstructed"]


def test_obstruction_of_a_flat_grid_is_empty():
    V, F = grid()
    o = movement_obstruction(V, F, 0.0)
    assert not o["obstructed"] and o["lower_bound"] < 1e-12


# --- the verdict -----------------------------------------------------------------------------------

def test_an_already_flat_grid_is_kept_unmoved():
    V, F = grid()
    lim, h = limits_for(V, F, 0.02)
    a = asm.assess_supplied_grid(V, F, project, lim, time_limit_s=60)
    assert a.status == "repair_found"
    assert a.checks["max_move"] == 0.0 and a.checks["passed"]


def test_a_lifted_corner_under_a_tiny_cap_is_ruled_out():
    V, F = lifted()
    lim, h = limits_for(V, F, 0.002)
    a = asm.assess_supplied_grid(V, F, project, lim, time_limit_s=60)
    assert a.status == "ruled_out"
    assert a.obstruction["obstructed"] and a.obstruction["faces"]
    assert a.checks["max_move"] <= lim.move_max


def test_a_lifted_corner_with_room_to_move_is_repaired_within_its_limits():
    V, F = lifted()
    lim, h = limits_for(V, F, 0.5)
    a = asm.assess_supplied_grid(V, F, project, lim, time_limit_s=120)
    assert a.status == "repair_found", (a.solver["stop"], a.checks)
    assert a.checks["flatness"] <= 1e-10 and a.checks["max_move"] <= lim.move_max


def test_a_repair_claimed_against_a_proof_is_a_contradiction(monkeypatch):
    W, F = lifted()
    lim, h = limits_for(W, F, 0.002)

    class Fake:
        V = W.copy()
        best_feasible = None
        qualifying = True
        stop_reason, iterations, converged, restoration, note, winding_flipped, history = \
            "converged", 1, True, "not needed", "", False, []

    monkeypatch.setattr(asm, "solve_constrained", lambda *a, **k: Fake())
    monkeypatch.setattr(asm, "end_checks", lambda *a, **k: dict(passed=True))
    assert asm.assess_supplied_grid(W, F, project, lim).status == "contradiction"


# --- review A repairs ------------------------------------------------------------------------------

def test_an_inward_wound_grid_is_not_called_a_repair():
    V, F = grid()
    lim, h = limits_for(V, F, 0.02)
    a = asm.assess_supplied_grid(V, F[:, ::-1], project, lim, time_limit_s=60)
    assert a.status != "repair_found"
    assert not a.checks["winding_ok"] and len(a.checks["inward_faces"]) == len(F)


def test_a_zero_time_budget_judges_nothing():
    V, F = grid()                                  # already flat: it would qualify at step 0 if judged
    lim, h = limits_for(V, F, 0.02)
    a = asm.assess_supplied_grid(V, F, project, lim, time_limit_s=0.0)
    assert a.status == "no_repair_found"
    assert a.solver["stop"] == "time limit" and a.solver["iterations"] == 0 and not a.solver["qualifying"]


def test_no_iterate_finished_after_the_deadline_is_kept():
    import time
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    stamps = []
    deadline = time.perf_counter() + 0.05

    def watch(it, *a):
        stamps.append(time.perf_counter())         # called only for an iterate that was kept

    res = solve_constrained(V, F, [], project, cfg, progress=watch, deadline=deadline)
    assert res.stop_reason == "time limit"
    assert all(t < deadline + 0.5 for t in stamps)  # judged steps finished before the deadline (plus bookkeeping)
    assert res.iterations == len(stamps)


# --- review A2 repairs ------------------------------------------------------------------------------

class Clock:
    """A controllable stand-in for the solver's clock."""
    def __init__(self):
        self.now = 0.0

    def perf_counter(self):
        return self.now


def test_an_acceptance_check_that_ends_after_the_deadline_keeps_nothing(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    V, F = grid()                                       # flat: the seed would qualify and converge at once
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.02 * h)

    def slow_accept(P):
        clock.now = 10.0                                # the check started before the deadline, ends after it
        return True

    res = solve_constrained(V, F, [], project, cfg, accept=slow_accept, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0
    assert not res.qualifying and not res.converged and res.best_feasible is None


def test_no_long_calculation_starts_after_the_deadline(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    calls = []
    original = cm.damped_least_squares

    def slow_least_squares(*a, **k):
        calls.append(clock.now)
        clock.now = 10.0                                # this sparse solve runs past the deadline
        return original(*a)

    monkeypatch.setattr(cm, "damped_least_squares", slow_least_squares)
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0)
    assert calls == [0.0]                               # exactly one, started in time; none after
    assert res.stop_reason == "time limit" and res.iterations == 0 and not res.qualifying
    assert np.array_equal(res.V, V)                     # nothing finished late was kept


def test_a_step_judged_after_the_deadline_is_not_kept(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    original = cm.planarity_residuals
    calls = []

    def measured(V, F):
        calls.append(1)
        if len(calls) == 2:                             # the first finished step is measured after the deadline
            clock.now = 10.0
        return original(V, F)

    monkeypatch.setattr(cm, "planarity_residuals", measured)
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    kept = []
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0, progress=lambda it, *a: kept.append(it))
    assert len(calls) == 2
    assert res.stop_reason == "time limit" and res.iterations == 0 and kept == [] and res.history == []
    assert np.array_equal(res.V, V) and not res.qualifying


# --- review A3 repairs ------------------------------------------------------------------------------

def test_a_broken_sparse_result_after_the_deadline_is_a_time_limit_not_a_singular_step(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)

    def late_and_broken(M, r, eps, **k):
        clock.now = 10.0
        return np.full(M.shape[1], np.nan)

    monkeypatch.setattr(cm, "damped_least_squares", late_and_broken)
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0 and res.history == []


def test_a_trial_step_that_crosses_the_deadline_stops_the_solve_and_nothing_is_evaluated_after(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    original = cm.Problem.lim
    calls = []

    def counted(self, *a, **k):
        calls.append(clock.now)
        if len(calls) == 4:            # seed, step start, step solve, then the first trial step: it ends late
            clock.now = 10.0
        return original(self, *a, **k)

    monkeypatch.setattr(cm.Problem, "lim", counted)
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0 and res.history == []
    assert len(calls) == 4 and calls[-1] < 5.0          # no evaluation started after the deadline
    assert np.array_equal(res.V, V)


def test_on_keep_sees_every_kept_step_and_nothing_else():
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    kept = []
    res = solve_constrained(V, F, [], project, cfg, on_keep=kept.append)
    assert [k["iterations"] for k in kept] == list(range(len(res.history) + 1))
    assert np.array_equal(kept[-1]["V"], res.V) or (kept[-1]["best"] is not None and np.array_equal(kept[-1]["best"], res.V))
    assert kept[-1]["qualifying"] == res.qualifying
    # without the hook, the same solve gives the same answer
    plain = solve_constrained(V, F, [], project, cfg)
    assert np.array_equal(plain.V, res.V) and plain.iterations == res.iterations


# --- review A4 repair ------------------------------------------------------------------------------

def test_a_projection_that_ends_after_the_deadline_starts_no_more_work(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    seen, rows = [], []

    def slow_project(P):
        seen.append(len(P))
        if len(seen) == 5:             # initial normals, the seed's two projections, then the first step's
            clock.now = 10.0
        return project(P)

    original = cm.Problem.lim
    monkeypatch.setattr(cm.Problem, "lim", lambda self, *a, **k: (rows.append(clock.now), original(self, *a, **k))[1])
    res = solve_constrained(V, F, [], slow_project, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0 and res.history == []
    assert len(seen) == 5 and all(t < 5.0 for t in rows)     # no projection or rows after the deadline


def test_a_checkpoint_save_that_ends_after_the_deadline_keeps_the_seed_and_does_no_more(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    V, F = grid()                                        # flat: the seed qualifies
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.02 * h)
    after = []

    def counted(P):
        if clock.now >= 5.0:
            after.append(len(P))
        return project(P)

    def slow_save(rec):
        clock.now = 10.0

    res = solve_constrained(V, F, [], counted, cfg, deadline=5.0, on_keep=slow_save)
    assert res.stop_reason == "time limit" and res.iterations == 0
    assert res.qualifying and np.array_equal(res.V, V)  # judged in time, so the flat seed stands
    assert after == []                                  # no projection after the deadline


# --- review A5 repair: one deadline guard ------------------------------------------------------------

def _clocked(monkeypatch, at_call):
    """A clock and a projector that moves it past the deadline (5.0) as projection number `at_call` ends;
    also counts row builds (Problem.eq) and when they started."""
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    calls, rows = [], []

    def projector(P):
        calls.append((clock.now, len(P)))
        out = project(P)
        if len(calls) == at_call:
            clock.now = 10.0
        return out

    original = cm.Problem.eq
    monkeypatch.setattr(cm.Problem, "eq", lambda self, *a, **k: (rows.append(clock.now), original(self, *a, **k))[1])
    return projector, calls, rows


def test_the_seed_projection_ending_late_builds_no_rows(monkeypatch):
    projector, calls, rows = _clocked(monkeypatch, at_call=2)     # initial normals, then the seed's corners
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    res = solve_constrained(V, F, [], projector, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0 and not res.qualifying
    assert len(calls) == 2 and rows == []                   # no sample projection, no rows after the deadline


def test_a_late_final_projection_on_a_converged_seed_is_a_time_limit(monkeypatch):
    projector, calls, rows = _clocked(monkeypatch, at_call=4)     # normals, seed corners, seed samples, final
    V, F = grid()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.02 * h)
    res = solve_constrained(V, F, [], projector, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and res.iterations == 0
    assert res.qualifying and np.array_equal(res.V, V)       # the seed was judged in time
    assert len(calls) == 4 and all(t < 5.0 for t in rows)


def test_every_projection_and_row_build_starts_before_the_deadline(monkeypatch):
    for at in range(1, 9):
        with monkeypatch.context() as m:
            projector, calls, rows = _clocked(m, at_call=at)
            V, F = lifted()
            h = median_edge(V, F)
            cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
            res = solve_constrained(V, F, [], projector, cfg, deadline=5.0)
            assert res.stop_reason == "time limit", at
            assert all(t < 5.0 for t, _ in calls) and all(t < 5.0 for t in rows), at
            assert res.iterations == len(res.history), at



# --- review A6 repair: guards at every operation's entry, one catch through the return ----------------

def test_no_acceptance_check_starts_after_the_deadline(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    original = cm.planarity_residuals

    def slow_flatness(V, F):
        clock.now = 10.0                                # the seed's flatness is measured past the deadline
        return original(V, F)

    monkeypatch.setattr(cm, "planarity_residuals", slow_flatness)
    V, F = grid()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.02 * h)
    checks = []
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0, accept=lambda P: checks.append(1) or True)
    assert checks == [] and res.stop_reason == "time limit" and res.iterations == 0 and not res.qualifying


def test_no_sparse_solve_starts_after_its_system_is_built_late(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    builds, solves = [], []
    bmat, spsolve = cm.sp.bmat, cm.spla.spsolve

    def slow_bmat(*a, **k):
        builds.append(clock.now)
        if len(builds) == 1:
            clock.now = 10.0                            # building the first damped system crosses the deadline
        return bmat(*a, **k)

    monkeypatch.setattr(cm.sp, "bmat", slow_bmat)
    monkeypatch.setattr(cm.spla, "spsolve", lambda *a, **k: (solves.append(clock.now), spsolve(*a, **k))[1])
    V, F = lifted()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.5 * h)
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0)
    assert builds and solves == [] and res.stop_reason == "time limit" and res.iterations == 0


def test_an_answer_completed_after_the_deadline_is_a_time_limit(monkeypatch):
    from facade_copilot.planarize import constrained as cm
    clock = Clock()
    monkeypatch.setattr(cm, "time", clock)
    inner = cm._solve_constrained

    def slow_return(*a, **k):
        out = inner(*a, **k)
        clock.now = 10.0                                # the final bookkeeping ends past the deadline
        return out

    monkeypatch.setattr(cm, "_solve_constrained", slow_return)
    V, F = grid()
    h = median_edge(V, F)
    cfg = ConstrainedConfig(edge_min=0.25 * h, departure_max=0.4 * h, angle_min_deg=20, move_max=0.02 * h)
    res = solve_constrained(V, F, [], project, cfg, deadline=5.0)
    assert res.stop_reason == "time limit" and not res.converged
    assert res.qualifying and np.array_equal(res.V, V) and res.iterations == 0     # the seed was kept in time
