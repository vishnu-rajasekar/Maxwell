"""The independent numerical-planarity metric and its tolerance
(EXPLORE_CONTRACT.md §1-2): reference fixtures, translation/scale behaviour,
representation round trips, and the exact-planarity finisher on a known
planar positive control.
"""
import json

import numpy as np
import pytest

from facade_copilot.planarity import (PLANARITY_TOL_NORM, MAX_COORD_RATIO, ExactPlanarityConfig,
                                      coordinate_ratio, planarity_residuals, planarize_exact)

EPS = np.finfo(np.float64).eps


def planar_quads(n, size, offset, seed=0):
    """n exactly-planar convex quads (corners on a plane, built in float64)."""
    rng = np.random.default_rng(seed)
    V, F = [], []
    for k in range(n):
        c = np.asarray(offset, float) + rng.uniform(-1, 1, 3) * size * 10
        nn = rng.normal(size=3); nn /= np.linalg.norm(nn)
        u = np.cross(nn, [0.3, 0.5, 0.8]); u /= np.linalg.norm(u); v = np.cross(nn, u)
        V += [c + size * (a * u + b * v) * rng.uniform(0.6, 1.4) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        F.append(list(range(4 * k, 4 * k + 4)))
    return np.array(V), np.array(F)


# --- the metric -------------------------------------------------------------------

def test_known_warp_is_measured_exactly():
    # unit square with one corner lifted by h: best-fit plane residual is h/4 at every corner
    h = 0.01
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, h], [0, 1, 0]], float)
    V[:, 2] -= h / 4                     # any offset: the plane fit is centred
    r = planarity_residuals(V, [[0, 1, 2, 3]])
    # twisted square: residuals +-h/4 at all corners, to first order in h
    # (the fitted plane tilts by O(h), giving the O(h^2) relative correction)
    assert r["abs"][0] == pytest.approx(h / 4, rel=h ** 2)
    assert r["scale"][0] == pytest.approx(np.sqrt(2 + h ** 2), rel=1e-12)   # local scale: longer diagonal
    assert r["norm"][0] == pytest.approx(r["abs"][0] / np.sqrt(2 + h ** 2), rel=1e-12)


@pytest.mark.parametrize("size", [1.0, 1250.0, 1e5])
@pytest.mark.parametrize("ratio", [0.0, 1e2, 1e4])
def test_noise_floor_is_scale_invariant_and_tracks_coordinate_ratio(size, ratio):
    V, F = planar_quads(300, size, np.array([1.0, 0.7, 0.1]) * ratio * size)
    r = planarity_residuals(V, F)
    floor = EPS * max(np.abs(V).max() / size, 1.0)
    assert r["norm_max"] <= 8 * floor
    assert r["norm_max"] < PLANARITY_TOL_NORM / 10        # >= 10x margin within the allowed ratio


def test_translation_and_uniform_scale_leave_the_normalized_residual_unchanged():
    rng = np.random.default_rng(3)
    V = rng.uniform(0, 1, (4, 3)); F = [[0, 1, 2, 3]]
    base = planarity_residuals(V, F)["norm"][0]
    for s, t in ((1000.0, 0.0), (1e-3, 0.0), (1.0, 50.0), (1000.0, 5e4)):
        assert planarity_residuals(V * s + t, F)["norm"][0] == pytest.approx(base, rel=1e-9)


def test_coordinate_ratio_guard():
    V, F = planar_quads(10, 1.0, [0, 0, 0])
    assert coordinate_ratio(V, F) < MAX_COORD_RATIO
    assert coordinate_ratio(V + 1e7, F) > MAX_COORD_RATIO


def test_degenerate_panel_has_no_finite_pass():
    V = np.zeros((4, 3)); r = planarity_residuals(V, [[0, 1, 2, 3]])
    assert not (r["norm"][0] <= PLANARITY_TOL_NORM)


# --- representations ---------------------------------------------------------------

def test_single_precision_storage_violates_the_tolerance():
    V, F = planar_quads(200, 1250.0, [7e4, 5e4, 1e4])
    assert planarity_residuals(V, F)["norm_max"] < PLANARITY_TOL_NORM
    V32 = V.astype(np.float32).astype(np.float64)
    assert planarity_residuals(V32, F)["norm_max"] > PLANARITY_TOL_NORM


def test_json_and_obj_text_round_trip_is_exact(tmp_path):
    from facade_copilot.workflow.export import _write_obj
    V, F = planar_quads(50, 1250.0, [7e4, 5e4, 1e4])
    assert np.array_equal(np.array(json.loads(json.dumps(V.tolist()))), V)
    _write_obj(tmp_path / "m.obj", V, F, "test")
    W = np.array([[float(x) for x in l.split()[1:]] for l in (tmp_path / "m.obj").read_text().splitlines()
                  if l.startswith("v ")])
    assert np.array_equal(W, V)


def test_rhino_polyline_outline_round_trip_is_exact(tmp_path):
    r3 = pytest.importorskip("rhino3dm")
    V, F = planar_quads(50, 1250.0, [7e4, 5e4, 1e4])
    model = r3.File3dm()
    for f in F:
        model.Objects.AddCurve(r3.PolylineCurve([r3.Point3d(*map(float, V[i])) for i in list(f) + [f[0]]]))
    model.Write(str(tmp_path / "p.3dm"), 8)
    back = r3.File3dm.Read(str(tmp_path / "p.3dm"))
    W = np.array([[g.Point(k).X, g.Point(k).Y, g.Point(k).Z] for o in back.Objects
                  for g in [o.Geometry] for k in range(4)])
    assert np.array_equal(W, V)
    assert planarity_residuals(W, F)["norm_max"] < PLANARITY_TOL_NORM


def test_rhino3dm_mesh_vertices_are_single_precision():
    """Documents why a rhino3dm Mesh is display geometry only, never the
    planarity record: its vertex accessor returns Point3f."""
    r3 = pytest.importorskip("rhino3dm")
    m = r3.Mesh(); m.Vertices.UseDoublePrecisionVertices = True
    m.Vertices.Add(71234.123456789, 0.0, 0.0)
    assert m.Vertices[0].X != 71234.123456789


# --- finisher: positive control ------------------------------------------------------

def _translation_grid(n=8, S=20.0):
    from facade_copilot.planarize.surface_geometry import MeshSurface
    f = lambda x, y: 0.02 * x ** 2 - 0.015 * y ** 2          # translation surface: planar grid exists
    xs = np.linspace(-S / 2, S / 2, n + 1)
    V = np.array([[x, y, f(x, y)] for y in xs for x in xs])
    F = np.array([[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i]
                  for j in range(n) for i in range(n)])
    m = 61; fine = np.linspace(-S / 2, S / 2, m)
    TV = np.array([[x, y, f(x, y)] for y in fine for x in fine])
    TT = np.array([t for j in range(m - 1) for i in range(m - 1)
                   for t in ([j * m + i, j * m + i + 1, (j + 1) * m + i + 1], [j * m + i, (j + 1) * m + i + 1, (j + 1) * m + i])])
    return V, F, MeshSurface(TV, TT), n


@pytest.mark.parametrize("mode", ["fixed", "glide"])
def test_finisher_reaches_tolerance_on_positive_control(mode):
    from facade_copilot.pattern_explorer import ordered_boundary_loop
    from facade_copilot.workflow.run import _boundary_segments
    from facade_copilot.workflow.evaluate import geometric_validity
    V, F, surf, n = _translation_grid()
    assert planarity_residuals(V, F)["norm_max"] < 1e-14              # the control is planar
    rng = np.random.default_rng(0)
    interior = [i for i in range(len(V)) if 0 < i % (n + 1) < n and 0 < i // (n + 1) < n]
    Vp = V.copy(); Vp[interior] += rng.normal(0, 0.05, (len(interior), 3))
    Vp[interior] = surf.project_batch(Vp[interior])
    assert planarity_residuals(Vp, F)["norm_max"] > 1e-4
    E = np.array(sorted({(min(a, b), max(a, b)) for f in F for a, b in zip(f, np.roll(f, -1))}))
    res = planarize_exact(Vp, F, E, ordered_boundary_loop(F), surf, _boundary_segments(V, F),
                          ExactPlanarityConfig(boundary_mode=mode))
    assert res.converged
    assert planarity_residuals(res.V, F)["norm_max"] < PLANARITY_TOL_NORM
    assert geometric_validity(res.V, F, V)["all_valid"]


# --- validity-preserving finisher (Increment 05, gate G1) ----------------------------

def test_safe_finisher_recovers_perturbed_anticlastic_principal_net_without_collapse():
    """One-sheet hyperboloid meridian/parallel net (an exact PQ mesh on an
    anticlastic surface), perturbed by 15% of the spacing. The safe finisher
    must return to tolerance with every panel valid and close to the surface;
    the old finisher collapses panels on the same input (attribution)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import increment05_validation as iv
    from facade_copilot.planarity import SafeConfig, planarize_safe, shape_state
    c = iv.CONTROLS["C2_hyperboloid_principal"]
    ni, nj = c["ni"], c["nj"]
    V = iv.param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj))
    F = iv.grid_faces(ni, nj); E = iv.edges_of(F)
    surf = iv.fine_surface(c["fn"], c["ulim"], c["vlim"], n=81)
    assert planarity_residuals(V, F)["norm_max"] < 1e-14
    spacing = float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))
    edge_min = 0.5 * float(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1).min())
    interior = np.array([i * nj + j for i in range(1, ni - 1) for j in range(1, nj - 1)])
    rng = np.random.default_rng(7)
    Vs = V.copy(); Vs[interior] += rng.normal(0, 0.15 * spacing, (len(interior), 3))
    Vs[interior] = surf.project_batch(Vs[interior])
    res = planarize_safe(Vs, F, E, iv.ordered_boundary_loop(F), surf, iv.segments_of(V, F),
                         SafeConfig(boundary_mode="fixed", edge_min=edge_min))
    s, ok = iv.summarise(res.V, F, V, surf, edge_min)
    assert res.converged and s["planarity_norm_max"] < PLANARITY_TOL_NORM
    assert s["n_invalid"] == 0
    assert s["max_vertex_dev"] <= 0.05 * spacing


def test_safe_finisher_refuses_an_invalid_seed():
    from facade_copilot.planarity import SafeConfig, planarize_safe
    from facade_copilot.planarize.surface_geometry import MeshSurface
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [2, 0, 0], [2, 1, 0]], float)
    V[4] = V[1] + [1e-6, 0, 0]                      # a collapsed edge
    F = np.array([[0, 1, 2, 3], [1, 4, 5, 2]])
    E = np.array([[0, 1], [1, 2], [2, 3], [0, 3], [1, 4], [4, 5], [2, 5]])
    surf = MeshSurface(V, np.array([[0, 1, 2], [0, 2, 3]]))
    res = planarize_safe(V, F, E, [0, 1, 4, 5, 2, 3], surf, np.zeros((1, 2, 3)),
                         SafeConfig(boundary_mode="fixed", edge_min=0.1))
    assert not res.converged and res.stop_reason.startswith("seed invalid")
