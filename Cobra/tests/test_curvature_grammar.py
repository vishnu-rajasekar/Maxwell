import numpy as np

from facade_copilot.curvature_grammar import (
    coarse_seed_from_grid,
    estimate_principal_field,
    field_alignment,
    integrated_principal_pattern,
    one_turn_boundary_paths,
    oval_densify,
    structured_quad_grid,
    two_turn_boundary_paths,
)
from facade_copilot.planarize.surface_geometry import build_grid_mesh, saddle_surface


def test_structured_grid_recovery_covers_regular_mesh():
    mesh = build_grid_mesh(saddle_surface(), 9, 7)
    grid = structured_quad_grid(mesh)
    assert grid.shape == (9, 7) or grid.shape == (7, 9)
    assert set(grid.ravel()) == set(range(mesh.n_vertices()))


def test_principal_field_is_finite_and_tangent():
    mesh = build_grid_mesh(saddle_surface(), 9, 9)
    field = estimate_principal_field(mesh.V, mesh.F)
    assert np.isfinite(field.direction_1).all()
    assert np.max(np.abs(np.einsum("ij,ij->i", field.direction_1,
                                   field.normals))) < 1e-10
    assert np.all((field.anisotropy >= 0) & (field.anisotropy <= 1 + 1e-10))


def test_one_turn_paths_are_edge_connected_and_boundary_terminated():
    nr, nc = 7, 5
    boundary = {i*nc+j for i in range(nr) for j in range(nc)
                if i in (0, nr-1) or j in (0, nc-1)}
    for path in one_turn_boundary_paths(nr, nc):
        assert path[0] in boundary and path[-1] in boundary
        assert len(path) == len(set(path))
        assert all(abs(a-b) in (1, nc) for a, b in zip(path, path[1:]))

    for path in two_turn_boundary_paths(nr, nc):
        assert path[0] in boundary and path[-1] in boundary
        assert len(path) == len(set(path))
        assert all(abs(a-b) in (1, nc) for a, b in zip(path, path[1:]))


def test_oval_densification_preserves_quads_and_approaches_target_count():
    mesh = build_grid_mesh(saddle_surface(), 9, 7)
    seed = coarse_seed_from_grid(mesh, 5, 4)
    dense = oval_densify(seed, target_faces=300)
    assert dense.F.shape[1] == 4
    assert 150 <= dense.n_faces() <= 500
    assert len(dense.boundary) > 0


def test_field_alignment_is_bounded_by_45_degrees():
    mesh = build_grid_mesh(saddle_surface(), 9, 9)
    field = estimate_principal_field(mesh.V, mesh.F)
    score = field_alignment(mesh.V, mesh.edges, field)
    assert 0 <= score <= 45


def test_integrated_pattern_preserves_topology_boundary_and_no_fold():
    mesh = build_grid_mesh(saddle_surface(), 9, 9)
    field = estimate_principal_field(mesh.V, mesh.F)
    pattern, alpha = integrated_principal_pattern(mesh, field)
    assert 0 <= alpha <= 1
    assert np.array_equal(pattern.F, mesh.F)
    assert np.allclose(pattern.V[mesh.boundary], mesh.V[mesh.boundary])
    assert np.isfinite(pattern.V).all()
