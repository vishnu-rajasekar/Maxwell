"""Pluggable Explore (INCREMENT_06): NURBS reference, network integration,
field combing, method registry."""
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parent / "rhino" / "BaseSrf.3dm"


@pytest.fixture(scope="module")
def ref():
    pytest.importorskip("rhino3dm")
    if not BASE.exists():
        pytest.skip("BaseSrf.3dm not present")
    from facade_copilot.explore.reference import NurbsReference
    return NurbsReference.from_3dm(BASE)


def test_nurbs_evaluation_matches_rhino(ref):
    import rhino3dm as r3
    s = r3.File3dm.Read(str(BASE)).Objects[0].Geometry.Surfaces[0]
    rng = np.random.default_rng(0)
    u = rng.uniform(*ref.domain[0], 50); v = rng.uniform(*ref.domain[1], 50)
    Q = np.array([[p.X, p.Y, p.Z] for p in (s.PointAt(a, b) for a, b in zip(u, v))])
    assert np.abs(ref(u, v) - Q).max() < 1e-6


def test_closest_uv_recovers_parameters(ref):
    rng = np.random.default_rng(1)
    u = rng.uniform(ref.domain[0][0] + 5, ref.domain[0][1] - 5, 30)
    v = rng.uniform(ref.domain[1][0] + 2, ref.domain[1][1] - 2, 30)
    P = ref(u, v)
    assert ref.distance(P).max() < 1e-6


def test_iso_parameter_field_integrates_to_a_clean_grid(ref):
    from facade_copilot.explore.networks import extract_lattice, integrate_network
    window = (120.0, 200.0, 0.0, 40.0)

    def iso(fr, U, W, shape=None):
        one, zero = np.ones(len(U)), np.zeros(len(U))
        return np.stack([one, zero], 1), np.stack([zero, one], 1)

    net = integrate_network(ref, window, iso, 2500.0, samples=(65, 33), psi_zero_side="v0")
    assert net["fold_fraction"] == 0.0
    V, F, UV, on_v0 = extract_lattice(ref, net, psi_zero_side="v0")
    q = V[F]
    e = np.linalg.norm(np.roll(q, -1, axis=1) - q, axis=2)
    assert len(F) > 10 and 0.8 * 2500 < e.min() and e.max() < 1.25 * 2500
    assert len(on_v0) > 0 and np.allclose(UV[on_v0, 1], 0.0, atol=1e-6)     # the outline is a lattice line


def test_comb_line_fields_undoes_family_swaps():
    from facade_copilot.explore.methods import comb_line_fields
    m, n = 6, 5
    a = np.tile([1.0, 0.0, 0.0], (m * n, 1)); b = np.tile([0.0, 1.0, 0.0], (m * n, 1))
    swap = np.random.default_rng(2).random(m * n) < 0.5
    da, db = np.where(swap[:, None], b, a), np.where(swap[:, None], -a, b)     # swapped and sign-flipped
    t1, t2 = comb_line_fields(da, db, (m, n), a)
    assert np.allclose(t1, a) and np.allclose(np.abs(t2), b)


def test_registry_methods_declare_their_systems():
    from facade_copilot.explore import methods  # noqa: F401
    from facade_copilot.explore.base import PANEL_SYSTEMS, REGISTRY, STRUCTURE_SYSTEMS
    assert {"supplied", "principal", "conjugate_to_design_u", "conjugate_to_design_v",
            "structure_plus_cladding"} <= set(REGISTRY)
    for m in REGISTRY.values():
        d = m.describe()
        assert d["panel_system"] in PANEL_SYSTEMS and d["structure_system"] in STRUCTURE_SYSTEMS
        assert d["rationale"] and d["scenario"]


def _hyperboloid_reference():
    """Hyperboloid of one sheet as an interpolating bicubic B-spline (mm):
    its meridians (u = const) and parallels (v = const) are curvature lines."""
    from scipy.interpolate import make_interp_spline
    from facade_copilot.explore.reference import NurbsReference
    us, vs = np.linspace(0.0, 1.6, 33), np.linspace(-0.8, 0.8, 33)
    U, W = np.meshgrid(us, vs, indexing="ij")
    P = np.stack([6000 * np.cosh(W) * np.cos(U), 6000 * np.cosh(W) * np.sin(U), 8000 * np.sinh(W)], -1)
    su = make_interp_spline(us, P, k=3, axis=0)
    C1 = su.c                                                   # (nu, 33, 3)
    sv = make_interp_spline(vs, C1, k=3, axis=1)
    return NurbsReference(sv.c, su.t, sv.t, 3, 3, source="hyperboloid control")


def test_traced_curvature_lines_follow_known_principal_lines():
    from facade_copilot.explore.networks import trace_line
    R = _hyperboloid_reference()
    window = (0.05, 1.55, -0.75, 0.75)
    # a family seeded at the centre must stay on one meridian or one parallel
    for fam in (0, 1):
        line = trace_line(R, window, np.array([0.8, 0.1]), fam, ds=100.0)
        assert len(line) > 20
        spread_u = np.ptp(line[:, 0]); spread_v = np.ptp(line[:, 1])
        assert min(spread_u, spread_v) < 2e-3 * max(spread_u, spread_v)
