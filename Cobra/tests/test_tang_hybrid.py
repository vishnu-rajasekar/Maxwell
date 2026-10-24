"""Increment 07: circularity metric and the Tang hybrid solver (planar +
circular + fair)."""
import sys
from pathlib import Path

import numpy as np
import pytest

from facade_copilot.planarity import PLANARITY_TOL_NORM, planarity_residuals
from facade_copilot.planarize.tang_hybrid import (HybridConfig, circularity_residuals, fairness_measures,
                                                  grid_polylines, solve_hybrid)


def cyclic_quads(n, size, offset, seed=0):
    rng = np.random.default_rng(seed)
    V, F = [], []
    for k in range(n):
        c = np.asarray(offset, float) + rng.uniform(-1, 1, 3) * size * 10
        nn = rng.normal(size=3); nn /= np.linalg.norm(nn)
        u = np.cross(nn, [0.3, 0.5, 0.8]); u /= np.linalg.norm(u); w = np.cross(nn, u)
        ang = np.sort(rng.uniform(0, 2 * np.pi, 4))
        V += [c + size * (np.cos(a) * u + np.sin(a) * w) for a in ang]
        F.append(list(range(4 * k, 4 * k + 4)))
    return np.array(V), np.array(F)


@pytest.mark.parametrize("size", [1.0, 1250.0])
@pytest.mark.parametrize("ratio", [0.0, 1e2, 1e4])
def test_circularity_floor_on_exact_cyclic_quads(size, ratio):
    V, F = cyclic_quads(200, size, np.array([1.0, 0.7, 0.1]) * ratio * size)
    r = circularity_residuals(V, F)
    good = planarity_residuals(V, F)["norm"] < 1e-8          # skip near-degenerate random draws
    assert r["norm"][good].max() < 1e-10


def test_non_cyclic_planar_quad_is_detected():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1.3, 0]], float)
    assert planarity_residuals(V, [[0, 1, 2, 3]])["norm_max"] < 1e-15
    assert circularity_residuals(V, [[0, 1, 2, 3]])["norm_max"] > 1e-3


def test_fairness_measures_on_a_straight_uniform_polyline():
    V = np.array([[i, 0.0, 0.0] for i in range(5)])
    m = fairness_measures(V, [np.arange(5)])
    assert m["turn_deg_max"] == pytest.approx(0.0, abs=1e-12) and m["length_ratio_max"] == pytest.approx(1.0)


def test_hybrid_recovers_a_perturbed_circular_principal_net():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import increment05_validation as iv
    c = iv.CONTROLS["C2_hyperboloid_principal"]
    ni, nj = c["ni"], c["nj"]
    V = iv.param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj))
    F = iv.grid_faces(ni, nj)
    assert circularity_residuals(V, F)["norm_max"] < 1e-14         # meridian/parallel net: circular
    surf = iv.fine_surface(c["fn"], c["ulim"], c["vlim"], n=81)
    tri_n = np.cross(surf._B - surf._A, surf._C - surf._A); tri_n /= np.linalg.norm(tri_n, axis=1)[:, None]

    def proj(P):
        T = surf.project_batch(P); _, t = surf._tree.query(T); return T, tri_n[t]

    interior = np.array([i * nj + j for i in range(1, ni - 1) for j in range(1, nj - 1)])
    boundary = np.setdiff1d(np.arange(ni * nj), interior)
    rng = np.random.default_rng(5)
    spacing = 0.9
    Vs = V.copy(); Vs[interior] += rng.normal(0, 0.15 * spacing, (len(interior), 3))
    Vs[interior] = surf.project_batch(Vs[interior])
    res = solve_hybrid(Vs, F, grid_polylines(ni, nj), proj, HybridConfig(edge_min=0.27, w_prox=1.0, w_fair=0.01),
                       fixed_ids=boundary)
    assert res.converged
    assert planarity_residuals(res.V, F)["norm_max"] < PLANARITY_TOL_NORM
    assert circularity_residuals(res.V, F)["norm_max"] < 1e-10
    fm = fairness_measures(res.V, grid_polylines(ni, nj))
    assert fm["turn_deg_max"] < 20 and fm["length_ratio_max"] < 1.5


def _normal_step_of_free_corner(project, **cfg_kw):
    """One main step on a single quad over the plane z = 0. Corners 0-2 are fixed with
    corner 2 lifted, so planarity must move the free corner 3 along the surface normal."""
    V = np.array([[0.0, 0, 0], [1.0, 0, 0], [1.0, 1, 0.3], [0.0, 1, 0]])
    F = np.array([[0, 1, 2, 3]])
    cfg = HybridConfig(iters_main=1, iters_polish=0, circularity=False, edge_min=0.1, **cfg_kw)
    res = solve_hybrid(V, F, grid_polylines(2, 2), project, cfg, fixed_ids=[0, 1, 2])
    return res.V[3, 2]


def _plane_projector(active=None, target_self=False):
    def project(P):
        T = P * np.array([1.0, 1, 0])
        if target_self:                       # the pre-repair slide-off: T = P, row kept
            T = P.copy()
        N = np.tile([0.0, 0, 1], (len(P), 1))
        return (T, N) if active is None else (T, N, np.full(len(P), active))
    return project


def test_masked_proximity_does_not_resist_normal_motion():
    free = _normal_step_of_free_corner(_plane_projector(), w_prox=0.0, w_prox_boundary=0.0)
    assert free > 1e-3                                                   # planarity lifts corner 3
    masked = _normal_step_of_free_corner(_plane_projector(active=False), w_prox=1.0)
    assert masked == pytest.approx(free, rel=1e-12, abs=1e-15)
    # a boundary-weight override must not re-enable a masked row
    masked_bd = _normal_step_of_free_corner(_plane_projector(active=False), w_prox=1.0,
                                            boundary_ids=[3], w_prox_boundary=1e3)
    assert masked_bd == pytest.approx(free, rel=1e-12, abs=1e-15)
    # the unmasked term still contributes, through both the default and the override weight
    on = _normal_step_of_free_corner(_plane_projector(active=True), w_prox=1.0)
    on_bd = _normal_step_of_free_corner(_plane_projector(active=True), w_prox=1.0,
                                        boundary_ids=[3], w_prox_boundary=1e3)
    assert on < 0.99 * free and on_bd < 0.99 * on
    assert _normal_step_of_free_corner(_plane_projector(), w_prox=1.0) == pytest.approx(on, rel=1e-12)
    # the defect being repaired: a zero-residual row (T = P) still restrains normal motion
    assert _normal_step_of_free_corner(_plane_projector(target_self=True), w_prox=1.0) < 0.99 * free


def test_masked_proximity_keeps_normals_for_fairness():
    """Tangential fairness reads the projector normals at masked vertices too: masking
    must equal removing proximity, not zeroing normals (which would break the frames)."""
    ni = nj = 4
    I, J = np.meshgrid(np.arange(ni), np.arange(nj), indexing="ij")
    V = np.c_[I.ravel(), J.ravel(), 0.05 * (I * J).ravel()].astype(float)
    F = np.array([[i * nj + j, (i + 1) * nj + j, (i + 1) * nj + j + 1, i * nj + j + 1]
                  for i in range(ni - 1) for j in range(nj - 1)])
    corners = [0, nj - 1, (ni - 1) * nj, ni * nj - 1]

    def run(project, **kw):
        cfg = HybridConfig(iters_main=3, iters_polish=0, circularity=False, edge_min=0.1, w_fair=1.0, **kw)
        return solve_hybrid(V, F, grid_polylines(ni, nj), project, cfg, fixed_ids=corners).V

    ref = run(_plane_projector(), w_prox=0.0, w_prox_boundary=0.0)
    masked = run(_plane_projector(active=False), w_prox=1.0)
    assert np.isfinite(masked).all() and np.abs(ref - V).max() > 1e-3
    np.testing.assert_allclose(masked, ref, rtol=0, atol=1e-12)


@pytest.mark.parametrize("bad", [False, np.ones(4), np.ones(3, bool), np.ones((4, 1), bool)])
def test_malformed_proximity_mask_is_rejected(bad):
    V = np.array([[0.0, 0, 0], [1.0, 0, 0], [1.0, 1, 0.3], [0.0, 1, 0]])

    def project(P):
        return P * np.array([1.0, 1, 0]), np.tile([0.0, 0, 1], (len(P), 1)), bad
    with pytest.raises(ValueError, match="mask"):
        solve_hybrid(V, [[0, 1, 2, 3]], grid_polylines(2, 2), project,
                     HybridConfig(iters_main=1, iters_polish=0, circularity=False, edge_min=0.1), fixed_ids=[0, 1, 2])


# --- D3: the validity guard must not depend on the seed's winding (REPAIR_D3_D4.md) ----------

def _lifted_centre_grid():
    """3x3 vertices over z = 0, centre lifted and shifted; only the centre is free. With a
    51 degree corner-angle limit the seed is valid and planarity drives a corner below it,
    so the solve ends blocked by validity (the guard has to act)."""
    V = np.array([[i, j, 0.0] for i in range(3) for j in range(3)])
    V[4] += [0.35, 0.3, 0.6]
    F = np.array([[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1]
                  for i in range(2) for j in range(2)])
    return V, F


def _guard_solve(V, F, angle_min_deg=51.0):
    cfg = HybridConfig(iters_main=20, iters_polish=40, circularity=False, edge_min=0.1,
                       angle_min_deg=angle_min_deg, w_prox=0.0, w_fair=0.0)
    return solve_hybrid(V, F, grid_polylines(3, 3), _plane_projector(), cfg,
                        fixed_ids=[0, 1, 2, 3, 5, 6, 7, 8])


@pytest.mark.parametrize("angle", [30.0, 51.0])
@pytest.mark.parametrize("reverse", [False, True])
def test_validity_guard_holds_for_either_winding(angle, reverse):
    V, F = _lifted_centre_grid()
    res = _guard_solve(V, F[:, ::-1] if reverse else F, angle)
    assert res.winding_flipped is reverse and res.winding_disagreeing == 0
    assert res.history and all(h[3] for h in res.history)          # valid seed: every iterate valid


def test_reversed_winding_reproduces_the_forward_solve():
    V, F = _lifted_centre_grid()
    fwd, rev = _guard_solve(V, F), _guard_solve(V, F[:, ::-1])
    assert fwd.termination == "blocked by validity"                 # the guard acts in this fixture
    assert (rev.termination, rev.stop_reason, rev.iterations) == (fwd.termination, fwd.stop_reason,
                                                                   fwd.iterations)
    np.testing.assert_allclose(rev.V, fwd.V, rtol=0, atol=1e-9)


def test_a_single_reversed_face_stays_invalid():
    from facade_copilot.planarity import shape_state
    V, F = _lifted_centre_grid()
    F = F.copy(); F[0] = F[0, ::-1]                                  # one fold against three faces
    res = _guard_solve(V, F, angle_min_deg=30.0)
    assert res.winding_flipped is False and res.winding_disagreeing == 1
    assert not any(h[3] for h in res.history)                       # never reported all valid
    ok, why = shape_state(V, F, np.tile([0.0, 0, 1], (4, 1)), 0.1, 30.0)
    assert not ok[0] and why["nonconvex_or_flipped"] == 1
