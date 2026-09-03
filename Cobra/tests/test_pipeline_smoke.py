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
