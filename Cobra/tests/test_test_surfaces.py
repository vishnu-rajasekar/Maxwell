"""P1c test surfaces (INCREMENT_10C_TEST_SURFACES.md): projectors, known grids, seeds,
limits and the diagonal-distance measure."""
import numpy as np
import pytest

from facade_copilot import test_surfaces as ts
from facade_copilot.planarity import planarity_residuals

ALL = list(ts.SURFACES.values())
KNOWN = [s for s in ALL if s.known]
# a safe offset along the normal: well inside the smallest curvature radius of each surface
OFFSET = {"T1": 0.5, "T2": 0.5, "T3": 0.5, "T4": 0.5, "T5": 0.5, "T6": 0.3}


def _params(s, n=7):
    u0, u1, v0, v1 = s.domain
    U, V = np.meshgrid(np.linspace(u0, u1, n), np.linspace(v0, v1, n), indexing="ij")
    return U.ravel(), V.ravel()


@pytest.mark.parametrize("s", ALL, ids=lambda s: s.id)
def test_projection_returns_the_known_nearest_point_along_the_normal(s):
    u, v = _params(s)
    P0, N0 = s.S(u, v), s.normal(u, v)
    for t in (-OFFSET[s.id], -0.05, 0.0, 0.05, OFFSET[s.id]):
        Q, Nq = s.project(P0 + t * N0)
        assert np.abs(Q - P0).max() <= 1e-9
        assert np.abs(Nq - N0).max() <= 1e-12


@pytest.mark.parametrize("s", ALL, ids=lambda s: s.id)
def test_normals_are_unit_and_perpendicular_and_the_residual_is_normal(s):
    u, v = _params(s)
    Su, Sv = s.derivs(u, v)[:2]
    Nn = s.normal(u, v)
    assert np.abs(np.linalg.norm(Nn, axis=1) - 1).max() <= 1e-12
    assert np.abs((Nn * Su).sum(1) / np.linalg.norm(Su, axis=1)).max() <= 1e-12
    assert np.abs((Nn * Sv).sum(1) / np.linalg.norm(Sv, axis=1)).max() <= 1e-12
    rng = np.random.default_rng(3)
    P = s.S(u, v) + rng.normal(0, 0.1, (len(u), 3))
    Q, Nq = s.project(P)
    r = P - Q
    tangential = r - (r * Nq).sum(1)[:, None] * Nq
    assert np.abs(tangential).max() <= 1e-9
    assert np.abs(np.linalg.norm(Nq, axis=1) - 1).max() <= 1e-12


def test_analytic_derivatives_match_finite_differences():
    h = 1e-6
    for s in ALL:
        u, v = _params(s, 4)
        Su, Sv, Suu, Suv, Svv = s.derivs(u, v)
        assert np.allclose(Su, (s.S(u + h, v) - s.S(u - h, v)) / (2 * h), atol=1e-6)
        assert np.allclose(Sv, (s.S(u, v + h) - s.S(u, v - h)) / (2 * h), atol=1e-6)
        d = lambda f, du, dv: (s.derivs(u + du, v + dv)[f] - s.derivs(u - du, v - dv)[f]) / (2 * h)
        assert np.allclose(Suu, d(0, h, 0), atol=1e-5)
        assert np.allclose(Suv, d(0, 0, h), atol=1e-5)
        assert np.allclose(Svv, d(1, 0, h), atol=1e-5)


@pytest.mark.parametrize("s", [ts.SURFACES[k] for k in ("T1", "T2", "T6")], ids=lambda s: s.id)
def test_graph_projection_is_a_local_nearest_point(s):
    rng = np.random.default_rng(5)
    u, v = _params(s, 5)
    P = s.S(u, v) + rng.normal(0, 0.2, (len(u), 3))
    Q, _ = s.project(P)
    for p, q in zip(P, Q):
        X, Y = np.meshgrid(np.linspace(q[0] - 2, q[0] + 2, 41), np.linspace(q[1] - 2, q[1] + 2, 41), indexing="ij")
        d2 = (X - p[0]) ** 2 + (Y - p[1]) ** 2 + (s.h(X, Y) - p[2]) ** 2
        assert d2.min() >= ((q - p) ** 2).sum() - 1e-12


def test_graph_projection_regression_point_and_every_known_grid_sample_converge():
    s = ts.SURFACES["T1"]
    K = ts.known_grid(s)
    p = K[[0, 11, 12, 1]].mean(axis=0)                 # the first panel centre (Codex readiness review 2)
    q, _ = s.project(p[None])
    x, y = q[0, :2]
    g = np.r_[x - p[0], y - p[1]] + (s.h(x, y) - p[2]) * np.r_[s.hx(x, y), s.hy(x, y)]
    assert np.abs(g).max() <= 1e-12
    for g_ in ("T1", "T2", "T6"):
        sg = ts.SURFACES[g_]
        V = ts.known_grid(sg)
        sg.project(np.vstack([V, ts.sample_points(V, ts.faces())]))


def test_projection_failures_raise():
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T1"].project(np.array([[0.0, 0.0, 20.0]]))     # a stationary saddle of the distance
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T3"].project(np.zeros((1, 3)))
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T4"].project(np.array([[3.0, 0.0, 0.0]]))
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T5"].project(np.array([[0.0, 0.0, 1.0]]))
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T5"].project(np.array([[15.0, 0.0, 0.0]]))      # on the tube's core circle
    with pytest.raises(ts.ProjectionError):
        ts.SURFACES["T2"].project(np.array([[np.nan, 0.0, 0.0]]))


@pytest.mark.parametrize("s", KNOWN, ids=lambda s: s.id)
def test_known_grids_are_flat(s):
    assert planarity_residuals(ts.known_grid(s), ts.faces())["norm_max"] <= 1e-12


def test_the_freeform_has_no_flat_parameter_grid():
    assert planarity_residuals(ts.known_grid(ts.SURFACES["T6"]), ts.faces())["norm_max"] > 1e-3


@pytest.mark.parametrize("s", ALL, ids=lambda s: s.id)
def test_seed_ordering_winding_and_noise(s):
    F = ts.faces()
    assert F.shape == (100, 4) and list(F[0]) == [0, 11, 12, 1] and list(F[-1]) == [108, 119, 120, 109]
    K, D = ts.known_grid(s), ts.seed(s, "k")
    UV = ts.param_grid(s, "k", 11)
    assert np.allclose(K.reshape(11, 11, 3), s.S(UV[..., 0], UV[..., 1]))
    nf = np.cross(K[F[:, 1]] - K[F[:, 0]], K[F[:, 3]] - K[F[:, 0]])
    centre = ts.param_grid(s, "k", 21)[1::2, 1::2].reshape(-1, 2)
    assert ((nf * s.normal(centre[:, 0], centre[:, 1])).sum(1) > 0).all()
    inner = np.array([11 * i + j for i in range(1, 10) for j in range(1, 10)])
    boundary = np.setdiff1d(np.arange(121), inner)
    assert np.array_equal(D[boundary], K[boundary])
    Z = np.random.default_rng(11).standard_normal((81, 3))
    want = s.project(K[inner] + Z * 0.02 * ts.median_edge(K, F))[0]
    assert np.abs(D[inner] - want).max() == 0.0
    assert np.allclose(s.project(D)[0], D, atol=1e-9)


@pytest.mark.parametrize("s", ALL, ids=lambda s: s.id)
def test_turned_seed_is_the_largest_fitting_square_and_not_flat(s):
    uc, vc, su, sv, L = ts.turned_frame(s)
    u0, u1, v0, v1 = s.domain
    UV = ts.param_grid(s, "r", 11)
    assert UV[..., 0].min() >= u0 and UV[..., 0].max() <= u1 and UV[..., 1].min() >= v0 and UV[..., 1].max() <= v1
    span = L / ts.TURN_SHRINK * (np.cos(np.radians(30)) + np.sin(np.radians(30)))
    assert np.isclose(span, min((u1 - u0) * su, (v1 - v0) * sv))
    edge = np.r_[UV[1, 0, 0] - UV[0, 0, 0], UV[1, 0, 1] - UV[0, 0, 1]] * [su, sv]
    assert np.isclose(np.degrees(np.arctan2(edge[1], edge[0])), 30.0)
    assert planarity_residuals(ts.seed(s, "r"), ts.faces())["norm_max"] >= 1e-4


def test_limits_follow_the_rule_and_match_the_independent_values():
    want = {"T1": (1.351966867198, 3.921561811320, 0.079442364723), "T2": (1.803237089237, 4.091348921811, 0.053902887951),
            "T3": (0.841140052217, 2.577402651542, 0.05), "T4": (0.941509148734, 3.0, 0.05),
            "T5": (0.706535409280, 3.297165243305, 0.153142435269), "T6": (1.5, 3.188041685466, 0.10)}
    for k, (lo, hi, dep) in want.items():
        L = ts.limits(ts.SURFACES[k])
        assert np.allclose([L["edge_min"], L["edge_max"], L["departure_max"]], [lo, hi, dep], rtol=0, atol=1e-11)
        assert L["aspect_max"] == 3.0


def test_region_lies_on_the_surface_and_shares_the_seed_outline():
    for s in ALL:
        for kind in ("k", "r"):
            Vr, Fr = ts.region(s, kind)
            assert Vr.shape == (41 * 41, 3) and Fr.shape == (1600, 4)
            assert np.abs(s.project(Vr)[0] - Vr).max() <= 1e-9
            seed = ts.seed(s, kind).reshape(11, 11, 3)
            R = Vr.reshape(41, 41, 3)
            assert np.allclose(R[::4, ::4][[0, -1]], seed[[0, -1]]) and np.allclose(R[::4, ::4][:, [0, -1]], seed[:, [0, -1]])


# --- diagonal distance ----------------------------------------------------------------------

def test_diagonal_distance_is_zero_on_a_flat_convex_quad():
    V = np.array([[0, 0, 0], [2, 0, 0], [2.5, 1.5, 0], [0.2, 1, 0.0]])
    assert ts.diagonal_distance(V, [[0, 1, 2, 3]])[0] <= 1e-15


def test_diagonal_distance_of_a_twisted_quad_matches_the_hand_value():
    for h in (0.01, 0.1, 0.5):
        V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, h], [0, 1, 0.0]])
        dist = h / np.sqrt(2 * (2 + h * h))
        want = dist / (0.5 * (np.sqrt(2 + h * h) + np.sqrt(2)))
        assert np.isclose(ts.diagonal_distance(V, [[0, 1, 2, 3]])[0], want, rtol=1e-12)


def test_diagonal_distance_degenerate_and_parallel_cases():
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 0, 0], [0, 1, 0.0]])     # a -> c has zero length
    assert np.isnan(ts.diagonal_distance(V, [[0, 1, 2, 3]])[0])
    V = np.array([[0, 0, 0], [np.nan, 0, 0], [1, 1, 0], [0, 1, 0.0]])
    assert np.isnan(ts.diagonal_distance(V, [[0, 1, 2, 3]])[0])
    V = np.array([[0, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 0.0]])     # diagonals parallel, 1 apart
    assert np.isclose(ts.diagonal_distance(V, [[0, 1, 2, 3]])[0], 1.0)


def test_diagonal_distance_is_unchanged_by_translation_and_uniform_scale():
    rng = np.random.default_rng(2)
    V = rng.normal(size=(4, 3))
    d = ts.diagonal_distance(V, [[0, 1, 2, 3]])[0]
    assert np.isclose(ts.diagonal_distance(V * 7.5 + [3, -2, 11], [[0, 1, 2, 3]])[0], d, rtol=1e-12)
