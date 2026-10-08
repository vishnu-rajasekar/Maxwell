"""
Dynamic-workflow smoke tests. These are designed to be runnable and
meaningful EVEN BEFORE topology.py's compas_quad integration is verified
(they use seed_from_grid, the always-available fallback), so Claude Code
has a real regression suite from day zero rather than only after the
Day-0 spike passes.

Run with pytest, or (if pytest isn't installed) execute this file directly
-- see the __main__ block, same pattern as the planarize solver's tests.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np
try:
    import pytest
except ImportError:
    pytest = None

from facade_copilot.pipeline import run_pipeline, PipelineConfig
from facade_copilot.topology import (
    seed_from_grid, CoarseQuadTopology, try_import_compas_quad,
    add_strip, delete_strip, list_strips, enumerate_topology_variants,
)
from facade_copilot.densify_smooth import densify, laplacian_smooth
from facade_copilot.form_find import form_find_fdm
from facade_copilot.metrics import compute_candidate_metrics, is_pareto_efficient
from facade_copilot.planarize.surface_geometry import saddle_surface


def test_seed_topology_is_valid():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=5, nv=5)
    assert topo.V.shape[1] == 3
    assert topo.F.shape[1] == 4
    assert topo.F.max() < len(topo.V)


def test_densify_quadruples_faces_per_subdivision():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=4, nv=4)
    n_faces_before = len(topo.F)
    mesh = densify(topo, subdivisions=1)
    assert len(mesh.F) == 4 * n_faces_before
    # every face must still be a valid quad (4 distinct vertex indices)
    for f in mesh.F:
        assert len(set(f.tolist())) == 4


def test_smooth_does_not_move_boundary():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=5, nv=5)
    mesh = densify(topo, subdivisions=1)
    smoothed = laplacian_smooth(mesh, iterations=5, fix_boundary=True)
    disp = np.linalg.norm(smoothed.V[mesh.boundary] - mesh.V[mesh.boundary], axis=1)
    assert disp.max() < 1e-9


def test_form_find_moves_free_vertices_only():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=5, nv=5)
    mesh = densify(topo, subdivisions=1)
    result = form_find_fdm(mesh, force_density=1.0)
    disp_boundary = np.linalg.norm(result.V[mesh.boundary] - mesh.V[mesh.boundary], axis=1)
    assert disp_boundary.max() < 1e-9
    # free vertices should generically move under nonzero force density
    free_mask = np.ones(len(mesh.V), dtype=bool)
    free_mask[mesh.boundary] = False
    if free_mask.any():
        disp_free = np.linalg.norm(result.V[free_mask] - mesh.V[free_mask], axis=1)
        assert disp_free.max() > 0


def test_full_pipeline_runs_end_to_end():
    """The core 'dynamic workflow' claim: all stages run in sequence and
    produce a consistent, non-degenerate result. Kept to a small mesh and
    modest iteration count so this stays fast enough to run routinely --
    see TASKS.md for the known solver-speed limitation."""
    cfg = PipelineConfig(surface_name="saddle", coarse_nu=4, coarse_nv=4,
                          densify_subdivisions=1, smooth_iterations=3,
                          planarize_max_iters=150)
    result = run_pipeline(cfg)

    assert len(result.vertices) > 0
    assert len(result.faces) > 0
    V = np.array(result.vertices)
    assert np.all(np.isfinite(V))

    m = result.metrics
    assert m.planarity_max >= 0
    assert m.envelope_max >= 0
    assert m.skewness_max >= 0
    assert m.load_path >= 0
    # not asserting convergence/tight tolerance here -- see TASKS.md,
    # that's a tuning/performance task, not a correctness one.


def test_pareto_efficiency_mask_basic_case():
    # candidate 0 dominates candidate 1 on both axes; candidate 2 is a
    # different trade-off and should remain on the front.
    rows = np.array([
        [1.0, 1.0],
        [2.0, 2.0],
        [0.5, 3.0],
    ])
    mask = is_pareto_efficient(rows)
    assert mask.tolist() == [True, False, True]


def test_compas_quad_import_reports_cleanly_either_way():
    """This must not raise -- it should return None if compas_quad isn't
    installed/importable, so the rest of the pipeline can degrade
    gracefully rather than crash on import."""
    result = try_import_compas_quad()
    assert result is None or result is not None  # i.e.: no exception


def _assert_valid_quad_mesh(topo: CoarseQuadTopology):
    assert topo.V.shape[1] == 3
    assert topo.F.shape[1] == 4
    for face in topo.F:
        assert len(set(face.tolist())) == 4  # 4 distinct vertex indices
    assert topo.F.max() < len(topo.V)  # no out-of-range refs
    referenced = set(topo.F.flatten().tolist())
    orphans = set(range(len(topo.V))) - referenced
    assert not orphans, f"orphaned vertices not referenced by any face: {orphans}"


_needs_compas_quad = pytest.mark.skipif(
    pytest is not None and try_import_compas_quad() is None,
    reason="compas_quad not importable (see vendor/compas_quad, Task 0 report)",
) if pytest is not None else (lambda f: f)


@_needs_compas_quad
def test_add_strip_produces_valid_quad_mesh():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=3, nv=3)
    n_faces_before = len(topo.F)
    result = add_strip(topo, [0, 1])  # polyedge: one edge of the seed grid
    _assert_valid_quad_mesh(result)
    assert len(result.F) > n_faces_before
    assert result.source.startswith("seed_grid->strip_add:")
    lengths = np.linalg.norm(
        result.V[result.F[:, [1, 2, 3, 0]]] - result.V[result.F], axis=2)
    assert lengths.min() > 1e-9


def _newell_z(topo):
    """z of each face's Newell normal; the seed grid is a graph over xy wound
    counter-clockwise, so every face of a correctly oriented result has z > 0."""
    out = []
    for f in topo.F:
        p = topo.V[f]
        out.append(sum(np.cross(p[k], p[(k + 1) % len(f)]) for k in range(len(f)))[2])
    return np.array(out)


def _directed_edge_conflicts(topo):
    """Directed half-edges used by two faces: zero for consistent winding."""
    from collections import Counter
    he = Counter((int(f[k]), int(f[(k + 1) % len(f)])) for f in topo.F for k in range(len(f)))
    return sum(1 for c in he.values() if c > 1)


def _geometry_signature(topo):
    """Order-independent face signature: centroid, Newell normal (so winding
    counts) and sorted side lengths."""
    sig = []
    for f in topo.F:
        p = topo.V[f]
        n = sum(np.cross(p[k], p[(k + 1) % len(f)]) for k in range(len(f)))
        sides = np.sort(np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1))
        sig.append(tuple(np.round(np.r_[p.mean(axis=0), n, sides], 9)))
    return sorted(sig)


CLOSED_LOOP = [5, 6, 10, 9, 5]     # around the centre face of a 4 x 4 seed


@_needs_compas_quad
def test_closed_loop_strip_keeps_positive_face_orientation():
    """Regression: the closing face of a closed loop came back wound
    backwards (Newell z = -0.216 on this case) and the repeated first vertex
    was opened twice with different tangents."""
    topo = seed_from_grid(saddle_surface(), nu=4, nv=4)
    result = add_strip(topo, list(CLOSED_LOOP))
    _assert_valid_quad_mesh(result)
    assert (_newell_z(result) > 0).all()
    assert _directed_edge_conflicts(result) == 0


@_needs_compas_quad
def test_closed_loop_strip_is_invariant_to_its_starting_vertex():
    topo = seed_from_grid(saddle_surface(), nu=4, nv=4)
    loop = CLOSED_LOOP[:-1]
    reference = _geometry_signature(add_strip(topo, list(CLOSED_LOOP)))
    for shift in range(1, len(loop)):
        rotated = loop[shift:] + loop[:shift]
        assert _geometry_signature(add_strip(topo, rotated + rotated[:1])) == reference


@_needs_compas_quad
def test_open_strip_keeps_positive_face_orientation():
    topo = seed_from_grid(saddle_surface(), nu=4, nv=4)
    for path in ([1, 5, 9, 13], [4, 5, 6, 7]):
        result = add_strip(topo, list(path))
        assert (_newell_z(result) > 0).all()
        assert _directed_edge_conflicts(result) == 0


def _remapped_seed(column_x):
    """4 x 4 seed flattened to z = 0 with its columns moved to column_x,
    giving locally tiny cells next to normal ones."""
    from facade_copilot.topology import CoarseQuadTopology
    seed = seed_from_grid(saddle_surface(), nu=4, nv=4)
    xs = np.unique(np.round(seed.V[:, 0], 12))
    remap = dict(zip(xs, column_x))
    V = seed.V.copy()
    V[:, 0] = [remap[round(v, 12)] for v in V[:, 0]]
    V[:, 2] = 0.0
    return CoarseQuadTopology(V=V, F=seed.F.copy(), source="nonuniform_seed")


@_needs_compas_quad
def test_strip_opening_respects_local_clearance_on_nonuniform_grid():
    """Regression (Codex): a single global opening width (0.35 x median edge)
    pushed the duplicates of the x = 0.01 column past the x = 0 column and
    inverted three faces (min Newell z = -0.142). The input and the unopened
    grammar have none."""
    topo = _remapped_seed([0.0, 0.01, 1.0, 2.0])
    assert (_newell_z(topo) > 0).all()
    result = add_strip(topo, [4, 5, 6, 7])
    _assert_valid_quad_mesh(result)
    assert (_newell_z(result) > 0).all()
    assert _directed_edge_conflicts(result) == 0
    lengths = np.linalg.norm(result.V[result.F[:, [1, 2, 3, 0]]] - result.V[result.F], axis=2)
    assert lengths.min() > 1e-9                  # opened, not left at zero width


@_needs_compas_quad
def test_strip_opening_stays_oriented_across_nonuniform_spacings():
    for column_x in ([0, .01, 1, 2], [0, 1, 1.01, 2], [0, .5, .51, .52], [0, .001, .002, 3]):
        topo = _remapped_seed(column_x)
        for path in ([4, 5, 6, 7], [8, 9, 10, 11], [1, 5, 9, 13], [2, 6, 10, 14], [5, 6, 10, 9, 5]):
            result = add_strip(topo, list(path))
            assert (_newell_z(result) > 0).all(), (column_x, path)
            assert _directed_edge_conflicts(result) == 0, (column_x, path)


def _grid_seed(column_x, row_y):
    from facade_copilot.topology import CoarseQuadTopology
    seed = seed_from_grid(saddle_surface(), nu=4, nv=4)
    xs = np.unique(np.round(seed.V[:, 0], 12))
    ys = np.unique(np.round(seed.V[:, 1], 12))
    V = seed.V.copy()
    V[:, 0] = [dict(zip(xs, column_x))[round(v, 12)] for v in V[:, 0]]
    V[:, 1] = [dict(zip(ys, row_y))[round(v, 12)] for v in V[:, 1]]
    V[:, 2] = 0.0
    return CoarseQuadTopology(V=V, F=seed.F.copy(), source="grid_seed")


def _all_corners_convex(topo):
    """Every corner turns the same way as its face: convex, not locally
    folded. Stricter than a positive total Newell normal."""
    for f in topo.F:
        p = topo.V[f]
        n = len(p)
        ref = sum(np.cross(p[k], p[(k + 1) % n]) for k in range(n))
        if min(float(np.cross(p[k] - p[k - 1], p[(k + 1) % n] - p[k]) @ ref) for k in range(n)) <= 0:
            return False
    return True


@_needs_compas_quad
def test_strip_opening_never_returns_a_concave_or_sliver_quad_on_the_L_path():
    """Regression (Codex): every Newell z stayed positive while one corner
    folded (turn -8.5e-6); backtracking then removed the fold only by
    collapsing the strip to a 6e-6 sliver against a 2.2e-3 input edge. The
    opening must refuse rather than return either."""
    from facade_copilot.topology import StripOpeningError
    topo = _grid_seed([0, 0.0022, 0.0111, 1.615], [0, 0.2131, 0.2155, 0.2695])
    assert _all_corners_convex(topo)
    try:
        result = add_strip(topo, [1, 5, 4])
    except StripOpeningError:
        return
    assert _all_corners_convex(result)
    lengths = np.linalg.norm(result.V[result.F[:, [1, 2, 3, 0]]] - result.V[result.F], axis=2)
    assert lengths.min() >= 0.05 * 0.0022


@_needs_compas_quad
def test_strip_opening_invariant_on_random_nonuniform_grids():
    """Whatever the spacing, add_strip either returns a convex, consistently
    oriented, opened mesh or raises the typed StripOpeningError."""
    from facade_copilot.topology import StripOpeningError
    rng = np.random.default_rng(3)
    paths = ([4, 5, 6, 7], [1, 5, 9, 13], [5, 6, 10, 9, 5], [1, 5, 4])
    returned = 0
    for _ in range(15):
        cols = list(np.cumsum(np.r_[0, np.exp(rng.uniform(-6, 0, 3))]))
        rows = list(np.cumsum(np.r_[0, np.exp(rng.uniform(-6, 0, 3))]))
        topo = _grid_seed(cols, rows)
        for path in paths:
            try:
                result = add_strip(topo, list(path))
            except StripOpeningError:
                continue
            returned += 1
            assert _all_corners_convex(result), (cols, rows, path)
            assert (_newell_z(result) > 0).all() and _directed_edge_conflicts(result) == 0
            lengths = np.linalg.norm(result.V[result.F[:, [1, 2, 3, 0]]] - result.V[result.F], axis=2)
            assert lengths.min() > 0
    assert returned > 0                  # the invariant is exercised, not vacuous


@_needs_compas_quad
def test_delete_strip_produces_valid_quad_mesh():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=3, nv=3)
    strips = list_strips(topo)
    assert len(strips) > 0
    result = delete_strip(topo, strips[-1])
    _assert_valid_quad_mesh(result)
    assert result.source.startswith("seed_grid->strip_delete:")


@_needs_compas_quad
def test_enumeration_returns_bounded_distinct_valid_variants():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=3, nv=3)
    variants = enumerate_topology_variants(
        topo, max_variants=8, seed=7, max_edit_depth=1)
    assert 1 < len(variants) <= 8
    assert variants[0] is topo
    for variant in variants:
        _assert_valid_quad_mesh(variant)
    signatures = {(len(v.V), len(v.F), len({tuple(sorted(e)) for f in v.F
                   for e in zip(f, np.roll(f, -1))})) for v in variants}
    assert len(signatures) > 1


if __name__ == "__main__":
    if pytest is not None:
        raise SystemExit(pytest.main([__file__, "-v"]))
    else:
        print("pytest not installed; run the test_* functions in this file manually.")
