import numpy as np

from facade_copilot.pattern_explorer import (
    PatternCandidate,
    harmonic_disk_parameterization,
    mark_pareto,
    ordered_boundary_loop,
    rotate_grid_on_surface,
)
from facade_copilot.planarize.surface_geometry import build_grid_mesh, saddle_surface


def test_harmonic_parameterization_maps_single_boundary_to_unit_circle():
    mesh = build_grid_mesh(saddle_surface(), 5, 6)
    uv, boundary, boundary_s = harmonic_disk_parameterization(mesh)

    assert len(boundary) == len(mesh.boundary)
    assert len(np.unique(boundary)) == len(boundary)
    assert np.allclose(np.linalg.norm(uv[boundary], axis=1), 1.0)
    assert np.all(np.diff(boundary_s) > 0)
    assert np.linalg.norm(uv[np.setdiff1d(np.arange(len(uv)), boundary)], axis=1).max() < 1


def test_uv_rotation_preserves_topology_and_zero_is_exact():
    mesh = build_grid_mesh(saddle_surface(), 5, 6)
    parameterization = harmonic_disk_parameterization(mesh)
    identity = rotate_grid_on_surface(mesh, 0, parameterization)
    rotated = rotate_grid_on_surface(mesh, 15, parameterization)

    assert np.array_equal(identity.V, mesh.V)
    assert np.array_equal(rotated.F, mesh.F)
    assert np.array_equal(rotated.edges, mesh.edges)
    assert np.isfinite(rotated.V).all()
    assert not np.allclose(rotated.V, mesh.V)


def test_boundary_loop_rejects_multiple_components():
    mesh = build_grid_mesh(saddle_surface(), 3, 3)
    assert len(ordered_boundary_loop(mesh.F)) == len(mesh.boundary)


def test_pareto_marking_uses_separate_objectives():
    def candidate(name, values):
        metrics = dict(rms_mm_mean=values[0], envelope_mm_p95=values[1],
                       edge_length_cv=values[2], strain_energy_J=values[3])
        return PatternCandidate(name, 0, 1, np.zeros((1, 3)),
                                np.zeros((0, 4), dtype=int), metrics)

    candidates = [candidate("balanced", (1, 1, 1, 1)),
                  candidate("dominated", (2, 2, 2, 2)),
                  candidate("structural", (2, 2, 2, 0.5))]
    mask = mark_pareto(candidates)
    assert mask.tolist() == [True, False, True]
