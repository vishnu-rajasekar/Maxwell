"""Increment 10 (P1): the flat-panel solver that keeps every rule to the end.
Exit tests from INCREMENT_10_P1_CONSTRAINED_SOLVER.md, "Checks on the code"
and "Fixtures"."""
import numpy as np
import pytest
import scipy.sparse as sp

from facade_copilot.planarity import planarity_residuals, shape_state
from facade_copilot.planarize.constrained import (ConstrainedConfig, Problem, damped_least_squares,
                                                  initial_centres, initial_normals, solve_constrained)
from facade_copilot.planarize.tang_hybrid import grid_polylines

R0 = 5.0


def plane_proj(P):
    return np.c_[P[:, :2], np.zeros(len(P))], np.tile([0, 0, 1.0], (len(P), 1))


def lifted():
    V = np.array([[i, j, 0.0] for i in range(3) for j in range(3)])
    V[4] += [0.35, 0.3, 0.6]
    F = np.array([[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1] for i in range(2) for j in range(2)])
    return V, F


LOCK1 = [0, 1, 2, 3, 5, 6, 7, 8]
CFG1 = ConstrainedConfig(iters_main=20, iters_polish=40, edge_min=0.1, angle_min_deg=51, w_prox=0, w_fair=0)


def cylinder(seed=7, noise=0.05):
    """Fixture 2: flat quads between rulings of a radius-5 cylinder, seeded off it
    (other seeds and noise levels are P1b's solver-level controls)."""
    X, T = np.meshgrid(np.arange(6.0), np.radians(np.arange(5) * 12.0), indexing="ij")
    V = np.c_[X.ravel(), R0 * np.sin(T).ravel(), R0 * np.cos(T).ravel()]
    idx = np.arange(30).reshape(6, 5)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    corners = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
    outline = idx[1:-1, 0]
    interior = idx[1:-1, 1:-1].ravel()
    Vs = V.copy()
    Vs[interior] += np.random.default_rng(seed).normal(0, noise, (len(interior), 3))
    Vs[outline, 1] += 0.03
    return V, Vs, F, corners, outline, grid_polylines(6, 5)


def cyl_proj(P):
    n = np.c_[np.zeros(len(P)), P[:, 1:] / np.linalg.norm(P[:, 1:], axis=1)[:, None]]
    return np.c_[P[:, 0], R0 * n[:, 1], R0 * n[:, 2]], n


def line_proj(P):                       # the theta = 0 ruling: y = 0, z = 5
    return np.c_[P[:, 0], np.zeros(len(P)), np.full(len(P), R0)], np.tile([1.0, 0, 0], (len(P), 1))


CFG2 = ConstrainedConfig(edge_min=0.5, edge_max=1.5, angle_min_deg=30, departure_max=0.03,
                         departure_at_centres=False, w_fair=0.1)


def solve2(Vs, F, corners, outline, pls, cfg=CFG2, **kw):
    return solve_constrained(Vs, F, pls, cyl_proj, cfg, outline_ids=outline, outline_project=line_proj,
                             fixed_ids=corners, **kw)


def check2(V, F, outline, dmax=0.03, lmin=0.5, lmax=1.5):
    T, n = cyl_proj(V)
    E = np.unique(np.sort(np.c_[F.ravel(), np.roll(F, -1, 1).ravel()], 1), axis=0)
    le = np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)
    nref = sum(np.cross(V[F][:, k], V[F][:, (k + 1) % 4]) for k in range(4))
    ok, _ = shape_state(V, F, nref, lmin, 30.0)
    return dict(flat=planarity_residuals(V, F)["norm_max"],
                departure=float(np.abs(np.einsum("ij,ij->i", n, V - T)).max()),
                outline=float(np.linalg.norm(line_proj(V[outline])[0] - V[outline], axis=1).max()),
                edges=(float(le.min()), float(le.max())), valid=bool(ok.all()))


# --- checks on the code ----------------------------------------------------------------------

@pytest.mark.parametrize("circular", [False, True])
def test_every_jacobian_matches_central_differences(circular):
    _, Vs, F, corners, outline, pls = cylinder()
    cfg = ConstrainedConfig(edge_min=0.5, edge_max=1.5, angle_min_deg=30, departure_max=0.03, aspect_max=3,
                            length_ratio_max=1.5, turn_max_deg=20, circularity=circular)
    N0, _ = initial_normals(Vs, F, cyl_proj(Vs)[1][F].mean(1))
    pb = Problem(Vs, F, pls, cfg, outline, nref=N0)
    parts = [Vs.ravel(), N0.ravel()] + ([initial_centres(Vs, F, N0).ravel()] if circular else [])
    x = np.concatenate(parts) + np.random.default_rng(3).normal(0, 0.01, sum(len(p) for p in parts))
    V = x[:pb.iN].reshape(-1, 3)
    T, Ns = cyl_proj(V)
    Ps = pb.sample_points(V)
    Ts, Nss = cyl_proj(Ps)
    Po, To = line_proj(V[outline])
    a = np.cross(To, Ns[outline])
    a /= np.linalg.norm(a, axis=1)[:, None]
    blocks = (lambda z: pb.eq(z, (Po, (a, Ns[outline]))),
              lambda z: pb.lim(z, (T, Ns, np.ones(len(V), bool)), (Ts, Nss, np.ones(len(Ps), bool)), Ns))
    for fn in blocks:
        J, _ = fn(x)
        J = J.toarray()
        Jn = np.stack([(fn(x + e)[1] - fn(x - e)[1]) / 2e-7 for e in np.eye(len(x)) * 1e-7], axis=1)
        assert np.abs(J - Jn).max() / max(1.0, np.abs(Jn).max()) <= 1e-6


@pytest.mark.parametrize("turn, passes", [(0.0, True), (10.0, True), (19.0, True), (21.0, False), (40.0, False)])
def test_turning_row_keeps_the_declared_gate(turn, passes):
    """cos(phi) - cos(tau) >= 0 with phi the turning angle: straight lines pass (review R4)."""
    t = np.radians(turn)
    V = np.array([[0, 0, 0], [1, 0, 0], [1 + np.cos(t), np.sin(t), 0], [5, 5, 0]], float)
    pb = Problem(V, np.array([[0, 1, 3, 2]]), [[0, 1, 2]], ConstrainedConfig(edge_min=0.1, turn_max_deg=20),
                 nref=np.array([[0, 0, 1.0]]))
    x = np.r_[V.ravel(), 0, 0, 1.0]
    _, g = pb.lim(x, turn_normals=np.tile([0, 0, 1.0], (4, 1)))
    assert bool(g[-1] >= 0) == passes


def test_zero_length_projected_edge_skips_its_turning_row():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1.0], [5, 5, 0]], float)     # second edge along the normal
    pb = Problem(V, np.array([[0, 1, 3, 2]]), [[0, 1, 2]], ConstrainedConfig(edge_min=0.1, turn_max_deg=20),
                 nref=np.array([[0, 0, 1.0]]))
    x = np.r_[V.ravel(), 0, 0, 1.0]
    G, g = pb.lim(x, turn_normals=np.tile([0, 0, 1.0], (4, 1)))
    pb.cturn = None
    G0, g0 = pb.lim(x)
    assert len(g) == len(g0)


def test_dependent_inconsistent_targets_give_the_achievable_part():
    M = sp.csr_matrix(np.array([[1.0], [1.0]]))
    r = np.array([1.0, 0.0])
    dn = damped_least_squares(M, r, 1e-14)
    b = M @ dn
    assert abs(dn[0] - 0.5) < 1e-12 and np.allclose(b, [0.5, 0.5]) and abs(np.abs(b - r).max() - 0.5) < 1e-12


def test_identical_runs_and_reversed_meshes_are_bit_identical():
    _, Vs, F, corners, outline, pls = cylinder()
    a, b = solve2(Vs, F, corners, outline, pls), solve2(Vs, F, corners, outline, pls)
    c = solve2(Vs, F[:, ::-1], corners, outline, pls)
    assert np.array_equal(a.V, b.V) and np.array_equal(a.V, c.V) and c.winding_flipped


def test_cancel_returns_the_retained_qualifying_iterate():
    """The caller's gate approves only the first qualifying iterate; later ones are
    rejected; convergence is out of reach; the run is cancelled three steps later.
    The earlier qualifying geometry must come back, labelled qualifying (review R2)."""
    V, F = lifted()
    approved, first = {}, []

    def accept(Vc):
        if not approved:
            approved["V"] = Vc.copy()
            return True
        return False

    def progress(it, *_):
        if approved and not first:
            first.append(it)
        return not (first and it >= first[0] + 3)

    cfg = ConstrainedConfig(**{**CFG1.__dict__, "tol_exact": 0.0, "iters_polish": 400})   # never converges
    r = solve_constrained(V, F, grid_polylines(3, 3), plane_proj, cfg, fixed_ids=LOCK1, accept=accept,
                          progress=progress)
    assert r.stop_reason == "cancelled" and r.iterations == first[0] + 3
    assert r.qualifying and np.array_equal(r.V, approved["V"])


def test_limits_broken_partway_start_a_restoration_episode():
    """Re-projection can break a limit in the middle of a solve. Here the reference
    plane is moved 0.05 m after a few projections (a deliberately moving target, the
    simplest way to cause that); with every vertex but the centre locked the
    departure limit cannot be repaired, so the label must say so (review R3)."""
    V, F = lifted()
    V[4] = [1.1, 1.05, 0.015]                    # inside the 0.02 m limit at the start, not yet flat
    calls = [0]

    def moving(P):
        calls[0] += 1
        T = np.c_[P[:, :2], np.full(len(P), 0.05 if calls[0] > 4 else 0.0)]
        return T, np.tile([0, 0, 1.0], (len(P), 1))

    cfg = ConstrainedConfig(**{**CFG1.__dict__, "departure_max": 0.02, "departure_at_centres": False})
    r = solve_constrained(V, F, grid_polylines(3, 3), moving, cfg, fixed_ids=LOCK1)
    assert r.restoration.startswith("failed") and r.restoration_episodes
    assert r.restoration_episodes[-1]["start"] > 0 and r.restoration_episodes[-1]["result"] == "failed"


def test_nothing_qualifies_when_the_callers_gates_reject_everything():
    V, F = lifted()
    r = solve_constrained(V, F, grid_polylines(3, 3), plane_proj, CFG1, fixed_ids=LOCK1, accept=lambda V: False)
    assert not r.qualifying and r.best_feasible is not None              # feasible, never "qualifying"


# --- fixtures --------------------------------------------------------------------------------

@pytest.mark.parametrize("reverse", [False, True])
def test_fixture1_feasible_bound(reverse):
    V, F = lifted()
    Fs = F[:, ::-1] if reverse else F
    r = solve_constrained(V, Fs, grid_polylines(3, 3), plane_proj, CFG1, fixed_ids=LOCK1)
    ok, _ = shape_state(r.V, F, np.tile([0, 0, 1.0], (4, 1)), 0.1, 51.0)
    assert r.qualifying and planarity_residuals(r.V, F)["norm_max"] <= 1e-10 and ok.all()


def test_fixture2_sliding_outline_and_departure_limit():
    _, Vs, F, corners, outline, pls = cylinder()
    r = solve2(Vs, F, corners, outline, pls)
    c = check2(r.V, F, outline)
    assert r.qualifying and r.restoration.startswith("succeeded")
    assert c["flat"] <= 1e-10 and c["departure"] <= 0.03 and c["outline"] <= 1e-9 and c["valid"]
    assert 0.5 <= c["edges"][0] and c["edges"][1] <= 1.5


def test_fixture3_redundancy_controls():
    Vq = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0.0]])
    Fq = np.array([[0, 1, 2, 3]])
    cfg = ConstrainedConfig(edge_min=0.1, w_prox=0, w_fair=0)
    ok = solve_constrained(Vq, Fq, [], plane_proj, cfg, fixed_ids=[0, 1, 2, 3])
    assert ok.stop_reason != "contradictory locked corners" and ok.qualifying
    Vq[2, 2] = 0.2
    bad = solve_constrained(Vq, Fq, [], plane_proj, cfg, fixed_ids=[0, 1, 2, 3])
    assert bad.stop_reason == "contradictory locked corners" and not bad.qualifying


def test_fixture5_collapsed_seed_is_never_accepted_while_invalid():
    _, Vs, F, corners, outline, pls = cylinder()
    a, b = F[5, 0], F[5, 1]
    mid = 0.5 * (Vs[a] + Vs[b])
    d = (Vs[b] - Vs[a]) / np.linalg.norm(Vs[b] - Vs[a])
    Vs[a], Vs[b] = mid - 0.05 * d, mid + 0.05 * d
    r = solve2(Vs, F, corners, outline, pls)
    c = check2(r.V, F, outline)
    if r.qualifying:
        assert c["valid"] and c["flat"] <= 1e-10 and c["edges"][0] >= 0.5
    else:
        assert r.restoration.startswith("failed")


def test_locked_points_are_dropped_from_the_sliding_rows_and_listed():
    _, Vs, F, corners, outline, pls = cylinder()
    with_corners = np.r_[corners[:2], outline]           # the two theta = 0 corners are locked
    r = solve2(Vs, F, corners, with_corners, pls)
    assert sorted(v for v, _ in r.dropped_sliding) == sorted(corners[:2].tolist())


def test_a_seed_that_already_meets_every_rule_is_returned_at_once():
    """The seed is iterate 0 (the exact H1 control: no step can improve it)."""
    V, F = lifted()
    V[4] = [1.0, 1.0, 0.0]                                 # the known answer itself
    r = solve_constrained(V, F, grid_polylines(3, 3), plane_proj, CFG1, fixed_ids=LOCK1)
    assert r.stop_reason == "converged" and r.iterations == 0 and r.qualifying
    assert np.array_equal(r.V, V)


def _limits_now(V, F, pls, cfg):
    """Limit rows at V with freshly projected targets on the fixed cylinder (independent of the solve)."""
    nref, _ = initial_normals(V, F, cyl_proj(V)[1][F].mean(1))
    pb = Problem(V, F, pls, cfg, nref=nref)
    T, n = cyl_proj(V)
    _, g = pb.lim(np.r_[V.ravel(), nref.ravel()], (T, n, np.ones(len(V), bool)), turn_normals=n)
    return g


def test_reprojection_on_a_fixed_curved_reference_breaks_limits_and_restoration_reenters():
    """Review R3 (round 2): on the unchanged cylinder, sliding a vertex along it at fixed targets
    looks like zero change in departure, but its true distance grows with the square of the slide.
    Vertices start 9.9 mm out against a 10 mm limit, so every limit holds at the seed; a later
    fresh projection breaks some; restoration runs in episodes and the final label matches a
    fresh measurement at the end."""
    V, _, F, corners, _, pls = cylinder()
    idx = np.arange(30).reshape(6, 5)
    inner = np.isin(np.arange(30), idx[1:-1, 1:-1].ravel())
    rng = np.random.default_rng(11)
    th, r = np.arctan2(V[:, 1], V[:, 2]), np.full(30, R0)
    th[inner] += rng.normal(0, 0.012, inner.sum())
    r[inner] += 0.0099
    Vs = np.c_[V[:, 0] + np.where(inner, rng.normal(0, 0.05, 30), 0.0), r * np.sin(th), r * np.cos(th)]
    cfg = ConstrainedConfig(edge_min=0.5, edge_max=1.5, angle_min_deg=30, departure_max=0.01,
                            departure_at_centres=False, w_fair=0.1)
    assert _limits_now(Vs, F, pls, cfg).min() >= -cfg.limit_slack           # all hold at the seed
    res = solve_constrained(Vs, F, pls, cyl_proj, cfg, fixed_ids=corners)
    ep = res.restoration_episodes
    assert ep and ep[0]["start"] > 0 and len(ep) >= 2                        # broken later, re-entered
    broken_end = int((_limits_now(res.V, F, pls, cfg) < -cfg.limit_slack).sum())
    if res.restoration.startswith("succeeded"):
        assert broken_end == 0
    else:
        assert res.restoration.startswith(f"failed ({broken_end} ")
