"""Increment 01: focused regression tests for the implicit saddle experiment.

Mathematical correctness of the differential quantities, the conjugacy
residual and its degenerate cases, the field solver's conjugacy and
optimality, the integrator (including the checkerboard null-space bug it
once had), the independent flatness metric, and -- because flatness alone
has twice rewarded collapsed panels in this project -- that the validity
checks reject each kind of invalid output by name.
"""
import numpy as np
import pytest

from facade_copilot.experiments import implicit_saddle as ex

A = ex.A_SADDLE
TOL = 1e-10


@pytest.fixture(scope="module")
def pts():
    rng = np.random.default_rng(7)
    x, y = rng.uniform(-1, 1, 400), rng.uniform(-1, 1, 400)
    return x, y, ex.S_point(x, y, A)


# --- differential geometry -------------------------------------------------

def test_parameterization_lies_on_F_and_is_tangent(pts):
    x, y, P = pts
    assert np.abs(ex.F_value(P)).max() <= TOL
    Sx, Sy, *_ = ex.S_derivatives(x, y)
    g = ex.F_grad(P)
    gn = np.linalg.norm(g, axis=1)
    for S in (Sx, Sy):
        assert (np.abs(np.einsum("ni,ni->n", g, S)) / (gn * np.linalg.norm(S, axis=1))).max() <= TOL


def test_implicit_normal_and_II_match_parameterization(pts):
    x, y, P = pts
    assert np.abs(ex.implicit_normal(P) - ex.param_normal(x, y)).max() <= TOL
    rng = np.random.default_rng(8)
    cu, cw = rng.normal(size=(len(x), 2)), rng.normal(size=(len(x), 2))
    Sx, Sy, *_ = ex.S_derivatives(x, y)
    U, W = cu[:, :1] * Sx + cu[:, 1:] * Sy, cw[:, :1] * Sx + cw[:, 1:] * Sy
    rel = (ex.implicit_II(P, U, W) - ex.param_II(x, y, cu, cw)) / (
        ex.kappa_max(P) * np.linalg.norm(U, axis=1) * np.linalg.norm(W, axis=1))
    assert np.abs(rel).max() <= TOL


def test_analytic_derivatives_match_finite_differences(pts):
    _, _, P = pts
    eps, E = 1e-5, np.eye(3)
    fd = np.stack([(ex.F_value(P + eps * E[k]) - ex.F_value(P - eps * E[k])) / (2 * eps) for k in range(3)], 1)
    assert np.abs(fd - ex.F_grad(P)).max() <= 1e-8


# --- conjugacy residual ----------------------------------------------------

def test_coordinate_net_is_conjugate_but_not_principal(pts):
    x, y, P = pts
    Sx, Sy, *_ = ex.S_derivatives(x, y)
    assert ex.conjugacy_residual(P, Sx, Sy).stats()["max"] <= TOL
    Wm, t1, t2, _ = ex.shape_operator_2x2(P)
    _, ev = np.linalg.eigh(Wm)
    prin = ev[:, 0, :1] * t1 + ev[:, 1, :1] * t2
    a = ex.line_angle_deg(Sx, prin)
    assert np.minimum(a, 90 - a).max() > 5.0      # conjugate control is not principal alignment


def test_residual_vanishes_exactly_on_the_conjugate_family(pts):
    """On this surface a parameter-plane pair (rot(p1) e_x, rot(p2) e_y) is
    conjugate iff p1 + p2 = 0: an analytic oracle for the residual."""
    x, y, P = pts
    p1 = np.linspace(-0.6, 0.6, len(x))
    def pair(q1, q2):
        a = np.stack([np.cos(q1), np.sin(q1)], 1)
        b = np.stack([-np.sin(q2), np.cos(q2)], 1)
        return ex.param_dirs_to_3d(x, y, a), ex.param_dirs_to_3d(x, y, b)
    assert ex.conjugacy_residual(P, *pair(p1, -p1)).stats()["max"] <= TOL
    assert ex.conjugacy_residual(P, *pair(p1, -p1 + 0.3)).stats()["mean"] > 1e-2


def test_residual_scale_and_normal_components_do_not_hide_defect(pts):
    x, y, P = pts
    D1, D2 = ex.supplied_field(x, y)
    base = ex.conjugacy_residual(P, D1, D2).residual
    N = ex.implicit_normal(P)
    tweaked = ex.conjugacy_residual(P, 1e-6 * D1 + 3.0 * N, 50.0 * D2).residual
    assert np.allclose(base, tweaked, atol=1e-12)


def test_flat_points_are_reported_not_divided(pts):
    x, y, _ = pts
    Pf = ex.S_point(x, y, 0.0)
    rep = ex.conjugacy_residual(Pf, np.tile([1.0, 0, 0], (len(x), 1)),
                                np.tile([1.0, 1.0, 0], (len(x), 1)), a=0.0)
    assert rep.flat.all() and np.all(rep.residual == 0.0)


def test_dependent_directions_are_flagged(pts):
    x, y, P = pts
    Sx, Sy, *_ = ex.S_derivatives(x, y)
    rep = ex.conjugacy_residual(P, Sx, Sx + 1e-3 * Sy)
    assert rep.dependent.all() and np.isnan(rep.residual).all()


# --- field solver ----------------------------------------------------------

def test_adjusted_field_is_conjugate_and_separated(pts):
    x, y, P = pts
    D1, D2 = ex.supplied_field(x, y)
    adj = ex.adjust_to_conjugate(P, D1, D2)
    rep = ex.conjugacy_residual(P, adj.U, adj.W)
    assert rep.stats()["max"] <= 1e-12 and not rep.dependent.any()
    assert ex.line_angle_deg(adj.U, adj.W).min() >= ex.DEPENDENT_ANGLE_DEG
    assert not adj.no_valid_pair.any()


def test_field_solver_reaches_brute_force_optimum(pts):
    x, y, P = pts
    D1, D2 = ex.supplied_field(x, y)
    P, D1, D2 = P[:6], D1[:6], D2[:6]
    adj = ex.adjust_to_conjugate(P, D1, D2)
    Wm, t1, t2, _ = ex.shape_operator_2x2(P)
    al = np.linspace(0, np.pi, 200000, endpoint=False)
    u = np.stack([np.cos(al), np.sin(al)], 1)
    for k in range(len(P)):
        wu = u @ Wm[k].T
        v = np.stack([-wu[:, 1], wu[:, 0]], 1)
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        d1 = np.array([D1[k] @ t1[k], D1[k] @ t2[k]]); d1 /= np.linalg.norm(d1)
        d2 = np.array([D2[k] @ t1[k], D2[k] @ t2[k]]); d2 /= np.linalg.norm(d2)
        assert adj.cost[k] <= (2 - (u @ d1) ** 2 - (v @ d2) ** 2).min() + 1e-10


def test_field_solver_does_not_return_the_coordinate_grid(pts):
    """A field solver that ignored its input and returned the known answer
    would pass the conjugacy test; it must instead follow the supplied
    intent, so it differs from the coordinate pair here."""
    x, y, P = pts
    D1, D2 = ex.supplied_field(x, y)
    adj = ex.adjust_to_conjugate(P, D1, D2)
    Sx, *_ = ex.S_derivatives(x, y)
    assert ex.line_angle_deg(adj.U, Sx).mean() > 5.0


# --- integration -----------------------------------------------------------

def test_potential_has_no_checkerboard_mode_on_exact_data():
    """Regression: with only 4-corner cell-centre gradient rows, the
    alternating mode was undetermined and contaminated t by ~3e-3."""
    sf = ex.sample_field(lambda a_, b_: ex.coordinate_field(a_, b_), 81, 1.15)
    X, Y = np.meshgrid(sf.xs, sf.xs, indexing="ij")
    t = ex._solve_potential(sf.xs, sf.p1c, sf.p2c, sf.p1h, sf.p2h, sf.p1v, sf.p2v, 100.0)
    assert np.abs(t - Y).max() <= 1e-10


def test_integrator_reproduces_the_coordinate_grid():
    sf = ex.sample_field(lambda a_, b_: ex.coordinate_field(a_, b_), 81, 1.15)
    net = ex.integrate_network("ctrl", sf, 2 / 8)
    ctrl = ex.coordinate_network(8)
    assert len(net.F) == len(ctrl.F)
    d = np.linalg.norm(net.V[:, None, :] - ctrl.V[None], axis=2).min(axis=1)
    assert d.max() <= 1e-10


# --- surface projection ------------------------------------------------------

def test_projection_is_exact_closest_point():
    s = ex.ImplicitSaddleSurface()
    rng = np.random.default_rng(9)
    P = ex.S_point(rng.uniform(-1, 1, 50), rng.uniform(-1, 1, 50)) + rng.normal(0, 0.05, (50, 3))
    Q = s.project_batch(P)
    assert np.abs(ex.F_value(Q)).max() <= 1e-12
    n = ex.implicit_normal(Q)
    d = P - Q
    assert np.linalg.norm(d - np.einsum("ni,ni->n", d, n)[:, None] * n, axis=1).max() <= 1e-10


# --- flatness metric -------------------------------------------------------

def test_flatness_metric_exact_cases():
    V = np.array([[0, 0, 0], [1, 0, 0.3], [1.4, 1, 0.3], [0.4, 1, 0.0]], float)  # parallelogram
    assert ex.face_flatness(V, np.array([[0, 1, 2, 3]]))[0] <= 1e-15
    d = 1e-3
    T = np.array([[0, 0, 0], [1, 0, 0], [1, 1, d], [0, 1, 0]], float)             # twisted
    got = ex.face_flatness(T, np.array([[0, 1, 2, 3]]))[0]
    # independent route to the same definition (orthogonal best-fit plane):
    # eigh of the scatter matrix rather than the metric's SVD
    c = T - T.mean(axis=0)
    w, vec = np.linalg.eigh(c.T @ c)
    assert abs(got - np.abs(c @ vec[:, 0]).max()) <= 1e-15
    # and the analytic first-order value d/4 (vertical-fit plane), which the
    # orthogonal fit matches only to O(d^3)
    assert abs(got - d / 4) <= d ** 3


def test_translation_grid_is_exactly_planar():
    net = ex.coordinate_network(12)
    assert ex.face_flatness(net.V, net.F).max() <= 1e-14


# --- validity: each kind of invalid output is rejected by name -------------

def _grid(n=3, h=0.5):
    net = ex.coordinate_network(n)
    return net.V.copy(), net.F.copy(), net.h


SURF = ex.ImplicitSaddleSurface()


def test_valid_grid_passes_every_check():
    V, F, h = _grid()
    out = ex.network_validity(V, F, h, SURF)
    assert out["valid"], out["failures"]


def test_collapsed_edge_is_rejected():
    V, F, h = _grid()
    f = F[4]
    V[f[1]] = V[f[0]] + 1e-9 * (V[f[1]] - V[f[0]])
    out = ex.network_validity(V, F, h, SURF)
    assert not out["valid"] and "edge_above_floor" in out["failures"]


def test_duplicate_corners_are_rejected():
    V, F, h = _grid()
    F[0, 1] = F[0, 0]
    out = ex.network_validity(V, F, h, SURF)
    assert "distinct_corners" in out["failures"]


def test_flipped_face_is_rejected():
    V, F, h = _grid()
    F[3] = F[3][::-1]
    out = ex.network_validity(V, F, h, SURF)
    assert "ccw_orientation_param_plane" in out["failures"]
    assert "orientation_agrees_with_surface_normal" in out["failures"]


def test_bowtie_is_rejected_as_non_convex():
    V, F, h = _grid()
    f = F[4]
    V[f[1]], V[f[2]] = V[f[2]].copy(), V[f[1]].copy()
    out = ex.network_validity(V, F, h, SURF)
    assert not out["valid"] and "convex" in out["failures"]


def test_overlapping_faces_are_rejected():
    V, F, h = _grid()
    F = np.vstack([F, F[4:5]])                  # a second copy of one face
    out = ex.network_validity(V, F, h, SURF)
    assert "no_self_intersections" in out["failures"] and out["n_overlaps"] >= 1


def test_non_finite_coordinates_are_rejected():
    V, F, h = _grid()
    V[0, 0] = np.nan
    out = ex.network_validity(V, F, h, SURF)
    assert not out["valid"] and not out["finite"]


# --- validity-qualified convergence (Codex review, finding 1) ---------------

def test_invalid_flatness_crossing_is_not_credited_as_convergence():
    """Shape of the observed direct run: flatness crosses the target at
    iteration 26 while the mesh is already invalid. The historical rule
    credits it; the corrected rule must not."""
    target = 1e-8
    flat = [1e-3] * 26 + [1e-9, 1e-12, 1e-15]
    valid = [True] * 24 + [False] * 5
    assert ex.first_flatness_reach(flat, target) == 26          # historical: credited
    assert ex.first_valid_reach(flat, valid, target) is None    # corrected: not credited


def test_valid_crossing_is_credited_at_the_first_valid_iteration():
    flat = [1e-3, 1e-9, 1e-9, 1e-10]
    valid = [True, False, True, True]
    assert ex.first_valid_reach(flat, valid, 1e-8) == 2


def test_validity_trace_must_match_flatness_trace():
    with pytest.raises(ValueError):
        ex.first_valid_reach([1e-9, 1e-9], [True], 1e-8)


def test_convergence_winner_rule():
    assert ex.convergence_winner(None, 21, 0.1) == "field"        # direct never valid at target
    assert ex.convergence_winner(21, None, 0.1) == "direct"
    assert ex.convergence_winner(None, None, 0.1) == "neither"
    assert ex.convergence_winner(30, 21, 0.1) == "field"
    assert ex.convergence_winner(22, 21, 0.1) == "tie"           # within the 10% band


# --- compare_validity_qualified itself, all four validity combinations ------
# (Codex review, round 2.) Every invalid output is given deceptively BETTER
# scores -- lower surface deviation, lower intent deviation and an earlier
# flatness crossing -- so a gate that let invalid outputs compete would fail.

import importlib
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "scripts"))
reg = importlib.import_module("run_implicit_saddle")

_GOOD = dict(surf=1e-3, intent=10.0, flat=[1e-3] * 5 + [1e-9] * 3, valid_trace=[True] * 8)
_BAD = dict(surf=1e-12, intent=0.01, flat=[1e-3, 1e-12] + [1e-15] * 6, valid_trace=[True] + [False] * 7)


def _run(valid):
    d = _GOOD if valid else _BAD
    return dict(trace_max_flatness=list(d["flat"]), trace_valid=list(d["valid_trace"]),
                post=dict(accepted_pq=valid, validity=dict(valid=valid),
                          surface_deviation_vertices_abs=dict(max=d["surf"]),
                          direction_error_vs_supplied_intent_deg=dict(
                              family1_mean_deg=d["intent"], family2_mean_deg=d["intent"])))


def _cmp(direct_valid, field_valid):
    return reg.compare_validity_qualified(_run(direct_valid), _run(field_valid), L=1.0)


def test_comparison_both_valid_compares_scores():
    # identical good scores on both sides -> scores are compared -> ties
    c = _cmp(True, True)
    assert c["surface_fidelity_winner"] == "tie"
    assert c["intent_retention_winner"] == "tie"
    assert c["convergence_winner"] == "tie"
    assert c["iterations_to_valid_target"] == {"direct": 5, "field": 5}


def test_comparison_both_valid_uses_the_better_score():
    d, f = _run(True), _run(True)
    f["post"]["surface_deviation_vertices_abs"]["max"] = 1e-6       # field genuinely better
    f["post"]["direction_error_vs_supplied_intent_deg"] = dict(family1_mean_deg=1.0, family2_mean_deg=1.0)
    c = reg.compare_validity_qualified(d, f, L=1.0)
    assert c["surface_fidelity_winner"] == "field"
    assert c["intent_retention_winner"] == "field"


def test_comparison_only_direct_valid_credits_direct():
    c = _cmp(True, False)                     # invalid field has the better scores
    assert c["surface_fidelity_winner"] == "direct"
    assert c["intent_retention_winner"] == "direct"
    assert c["convergence_winner"] == "direct"
    assert c["iterations_to_valid_target"]["field"] is None
    assert c["field_adds_value"] is False


def test_comparison_only_field_valid_credits_field():
    c = _cmp(False, True)                     # invalid direct has the better scores
    assert c["surface_fidelity_winner"] == "field"
    assert c["intent_retention_winner"] == "field"
    assert c["convergence_winner"] == "field"
    assert c["iterations_to_valid_target"]["direct"] is None
    assert c["field_adds_value"] is True      # field accepted, direct not


def test_comparison_neither_valid_credits_nobody():
    c = _cmp(False, False)
    assert c["surface_fidelity_winner"] == "neither"
    assert c["intent_retention_winner"] == "neither"
    assert c["convergence_winner"] == "neither"
    assert c["field_adds_value"] is False


def test_validity_gated_winner_rule():
    assert ex.validity_gated_winner("direct", True, True) == "direct"
    assert ex.validity_gated_winner("direct", False, True) == "field"
    assert ex.validity_gated_winner("field", True, False) == "direct"
    assert ex.validity_gated_winner("field", False, False) == "neither"
