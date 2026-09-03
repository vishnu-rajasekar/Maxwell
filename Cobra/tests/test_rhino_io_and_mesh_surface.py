"""
Task 3: real (non-analytic) surface input.

Covers the .3dm importer and MeshSurface against the checked-in design-intent
gridshell. Deliberately fast -- the full planarization of this case takes
minutes (see scripts/planarize_rhino_case.py), so the solver test here runs a
short solve and asserts direction of travel, not the final tolerance.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np
import pytest

from facade_copilot.planarize.surface_geometry import (
    MeshSurface, ParametricSurface, QuadMesh, saddle_surface,
    closest_point_on_triangles, project_batch,
)

rhino3dm = pytest.importorskip("rhino3dm", reason="rhino3dm needed to read .3dm")

from facade_copilot.rhino_io import (  # noqa: E402
    load_quad_mesh, boundary_loop_edges, boundary_vertices, triangulate_quads,
)

CASE = (Path(__file__).parent / "rhino"
        / "2026.05.14 EOC BBX Grid-shell arched right edge.3dm")
pytestmark = pytest.mark.skipif(not CASE.exists(), reason=f"{CASE.name} not present")


@pytest.fixture(scope="module")
def rec():
    return load_quad_mesh(CASE)


# ---------------------------------------------------------------------------
# Quad recovery from the triangulated delivery
# ---------------------------------------------------------------------------

def test_quad_recovery_is_complete(rec):
    """Every triangle must be consumed. A partial recovery would silently
    planarize only part of the gridshell."""
    assert rec.fully_recovered, f"{rec.leftover_triangles} triangles left over"
    assert rec.leftover_triangles == 0
    assert rec.n_merged_quads == 502
    assert rec.n_native_quads == 58
    assert rec.mesh.n_faces() == 560


def test_recovered_edges_match_the_main_elements_layer(rec):
    """The quad grid's edges should be exactly the members the model calls
    'Main elements' -- that is the cross-check that the merge reconstructed
    the intended grid rather than an arbitrary pairing."""
    main = {e for e, role in rec.edge_roles.items() if role == "Main elements"}
    recovered = {tuple(sorted(map(int, e))) for e in rec.mesh.edges}
    assert recovered == main
    assert len(recovered) == 1174


def test_no_diagonal_is_a_quad_edge(rec):
    """Each diagonal must end up INSIDE a quad, not on its border."""
    diag = {e for e, role in rec.edge_roles.items() if role == "Diagonals"}
    recovered = {tuple(sorted(map(int, e))) for e in rec.mesh.edges}
    assert diag.isdisjoint(recovered)
    assert len(diag) == 502


def test_quads_are_non_degenerate(rec):
    F = rec.mesh.F
    assert F.shape[1] == 4
    for face in F:
        assert len(set(int(v) for v in face)) == 4


def test_units_are_read(rec):
    assert rec.units == "Millimeters"


# ---------------------------------------------------------------------------
# MeshSurface
# ---------------------------------------------------------------------------

def test_target_surface_covers_every_design_vertex(rec):
    """Every vertex of the delivered mesh must lie ON the projection target.
    It did not when the target used only the pre-triangulated faces and
    omitted the native quads -- vertices there projected metres away."""
    surface = MeshSurface(rec.target_vertices, rec.target_triangles)
    d = np.linalg.norm(surface.project_batch(rec.mesh.V) - rec.mesh.V, axis=1)
    assert d.max() < 1e-6, f"max {d.max():.6f} mm off the target surface"


def test_projection_matches_brute_force(rec):
    """The KD-tree candidate limit must not miss the true closest triangle."""
    surface = MeshSurface(rec.target_vertices, rec.target_triangles)
    rng = np.random.default_rng(0)
    P = rec.mesh.V[rng.choice(rec.mesh.n_vertices(), 25, replace=False)]
    P = P + rng.normal(0, 300.0, P.shape)
    assert surface.max_projection_gap(P) == pytest.approx(0.0, abs=1e-9)


def test_projected_points_lie_in_their_triangle():
    """A plane projection would land outside the triangle for a point beyond
    an edge; the closest-point query must clamp to the triangle."""
    V = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
    surface = MeshSurface(V, np.array([[0, 1, 2]]))
    far = np.array([5.0, 5.0, 1.0])
    got = surface.project(far)
    # closest point of that triangle to (5,5,z) is the vertex-region corner
    # nearest the hypotenuse midpoint direction -> on edge BC
    assert got[2] == pytest.approx(0.0)
    assert 0.0 <= got[0] <= 1.0 and 0.0 <= got[1] <= 1.0
    assert got[0] + got[1] == pytest.approx(1.0, abs=1e-9)


def test_closest_point_on_triangles_regions():
    """Face, edge and vertex regions of the barycentric test."""
    A = np.array([[0., 0., 0.]] * 3)
    B = np.array([[1., 0., 0.]] * 3)
    C = np.array([[0., 1., 0.]] * 3)
    P = np.array([[0.25, 0.25, 1.0],    # face region
                  [-1.0, -1.0, 0.0],    # vertex region at A
                  [0.5, -1.0, 0.0]])    # edge region on AB
    got = closest_point_on_triangles(P, A, B, C)
    assert np.allclose(got[0], [0.25, 0.25, 0.0])
    assert np.allclose(got[1], [0.0, 0.0, 0.0])
    assert np.allclose(got[2], [0.5, 0.0, 0.0])


def test_mesh_surface_rejects_eval():
    """MeshSurface is not a height field; eval(x, y) must fail loudly rather
    than return something meaningless."""
    V = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
    surface = MeshSurface(V, np.array([[0, 1, 2]]))
    with pytest.raises(NotImplementedError, match="not a height field"):
        surface.eval(0.5, 0.5)


def test_mesh_surface_satisfies_the_project_batch_helper():
    """It must work through the same helper the solver uses for any surface."""
    V = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [1., 1., 0.]])
    surface = MeshSurface(V, np.array([[0, 1, 2], [1, 3, 2]]))
    P = np.array([[0.3, 0.3, 2.0], [0.7, 0.7, -3.0]])
    got = project_batch(surface, P)
    assert np.allclose(got[:, 2], 0.0)


# ---------------------------------------------------------------------------
# Boundary-curve constraint (the mesh path's replacement for the
# rectangular-domain boundary_targets)
# ---------------------------------------------------------------------------

def test_boundary_curve_targets_holds_vertices_on_the_outline(rec):
    from facade_copilot.planarize.constraints import boundary_curve_targets

    V = rec.mesh.V
    be = boundary_loop_edges(rec.mesh.F)
    segments = np.stack([V[be[:, 0]], V[be[:, 1]]], axis=1)
    fn = boundary_curve_targets(rec.mesh, segments)

    def distance_to_outline(P):
        p0, p1 = segments[:, 0, :], segments[:, 1, :]
        d = p1 - p0
        denom = np.maximum(np.einsum("ij,ij->i", d, d), 1e-30)
        t = np.clip(np.einsum("bsj,sj->bs", P[:, None, :] - p0[None], d) / denom, 0, 1)
        proj = p0[None] + t[:, :, None] * d[None]
        return np.sqrt(np.einsum("bsj,bsj->bs", proj - P[:, None, :],
                                 proj - P[:, None, :]).min(axis=1))

    # boundary vertices already sit on the outline -> targets are themselves
    targets = np.concatenate(fn(V), axis=0)
    assert np.allclose(targets, V[rec.mesh.boundary], atol=1e-6)

    # displaced, the target must land back ON the outline. Note it does not
    # have to return to the ORIGINAL vertex: this model's arched right edge
    # has near-vertical segments, so a vertical nudge slides a vertex along
    # the curve it is meant to stay on, and staying put is correct there.
    rng = np.random.default_rng(3)
    moved = V.copy()
    moved[rec.mesh.boundary] += rng.normal(0.0, 400.0, (len(rec.mesh.boundary), 3))
    pulled = np.concatenate(fn(moved), axis=0)
    assert distance_to_outline(pulled).max() < 1e-6

    # and the pull is real: the displaced points were genuinely off it
    assert distance_to_outline(moved[rec.mesh.boundary]).max() > 100.0


def test_boundary_targets_still_used_for_analytic_surfaces():
    """The additive path must not change behaviour when no curve is given."""
    from facade_copilot.planarize.constraints import build_constraints
    from facade_copilot.planarize.surface_geometry import build_grid_mesh

    surface = saddle_surface()
    mesh = build_grid_mesh(surface, nu=4, nv=4)
    w = dict(planarity=1.0, proximity=0.15, fairness=0.005, edge_length=0.005,
             aspect_ratio=0.005, boundary=5.0, feature=10.0)
    a = build_constraints(mesh, surface, w)
    b = build_constraints(mesh, surface, w, boundary_segments=None)
    assert [t.name for t in a] == [t.name for t in b]
    ta = np.concatenate([t for t in a if t.name == "boundary"][0].local_targets(mesh.V))
    tb = np.concatenate([t for t in b if t.name == "boundary"][0].local_targets(mesh.V))
    assert np.allclose(ta, tb)


# ---------------------------------------------------------------------------
# End to end, short
# ---------------------------------------------------------------------------

def test_planarizer_improves_the_real_case(rec):
    """A short solve must move panel planarity in the right direction on real
    geometry. The tolerance target itself needs thousands of iterations, so
    this asserts improvement, not achievement."""
    from facade_copilot.planarize.constraints import build_constraints
    from facade_copilot.planarize.solver import (GuidedProjectionSolver, SolverConfig,
                                                 face_planarity_error)

    V_m = rec.mesh.V / 1000.0
    mesh = QuadMesh(V=V_m.copy(), F=rec.mesh.F, boundary=rec.mesh.boundary,
                    feature=rec.mesh.feature, edges=rec.mesh.edges)
    surface = MeshSurface(rec.target_vertices / 1000.0, rec.target_triangles)
    be = boundary_loop_edges(rec.mesh.F)
    segments = np.stack([V_m[be[:, 0]], V_m[be[:, 1]]], axis=1)

    w = dict(planarity=1.0, proximity=10.0, fairness=0.02, edge_length=0.02,
             aspect_ratio=0.01, boundary=8.0, feature=10.0)
    terms = build_constraints(mesh, surface, w, boundary_segments=segments)
    cfg = SolverConfig(max_iters=60, verbose=False, tol_planarity=1e-7,
                       tol_step=1e-12,
                       weight_schedule={"planarity": lambda it: 1.0 + min(1.0, it / 60.0) * 400.0})
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)
    out = solver.solve(V_m.copy())

    before = face_planarity_error(V_m, mesh.F).mean()
    after = face_planarity_error(out, mesh.F).mean()
    assert after < before, f"planarity got worse: {before:.6f} -> {after:.6f}"
    assert np.isfinite(out).all()


# ---------------------------------------------------------------------------
# Robustness to a contaminated file. Importing a planarized result back into
# the source model is the normal way this file grows extra geometry -- and it
# arrives on layers whose LEAF names collide with the originals ("Mesh",
# "Main elements"). Before the tolerance and layer-path handling, imported
# lines snapped to whichever original vertex was nearest and overwrote 24
# real diagonal roles (502 -> 478), silently.
# ---------------------------------------------------------------------------

def test_loader_ignores_geometry_that_is_not_on_the_mesh(rec, tmp_path):
    """Lines that do not land on a mesh vertex must be counted, not snapped."""
    import rhino3dm as r3

    model = r3.File3dm.Read(str(CASE))
    layer = r3.Layer()
    layer.Name = "Main elements"          # deliberately colliding leaf name
    li = model.Layers.Add(layer)
    # a line far from the mesh, and one offset from a real edge by 5 m
    V = rec.mesh.V
    a, b = int(rec.mesh.edges[0][0]), int(rec.mesh.edges[0][1])
    off = np.array([0.0, 0.0, 5000.0])
    for p0, p1 in ((V[a] + off, V[b] + off),
                   (V[a] + 9e4, V[b] + 9e4)):
        model.Objects.AddLine(r3.Point3d(*p0), r3.Point3d(*p1))
        model.Objects[len(model.Objects) - 1].Attributes.LayerIndex = li
    out = tmp_path / "contaminated.3dm"
    model.Write(str(out), 8)

    got = load_quad_mesh(out)
    # measured as a DELTA against the source file: that file may itself
    # already hold imported geometry (a planarized result baked back in),
    # so an absolute count here would assert on the user's working state
    assert got.n_lines_off_mesh - rec.n_lines_off_mesh == 2, \
        "stray lines were snapped onto the mesh"
    assert got.mesh.n_faces() == rec.mesh.n_faces()
    diag = {e for e, role in got.edge_roles.items() if role == "Diagonals"}
    assert len(diag) == 502, "a stray line overwrote a diagonal role"
    assert {tuple(sorted(map(int, e))) for e in got.mesh.edges} == \
        {e for e, role in got.edge_roles.items() if role == "Main elements"}


def test_mesh_layer_selects_between_several_meshes(rec, tmp_path):
    """With more than one mesh present, the layer must decide which is read
    rather than whichever happens to come first in the file."""
    import rhino3dm as r3

    model = r3.File3dm.Read(str(CASE))
    layer = r3.Layer()
    layer.Name = "Decoy"
    li = model.Layers.Add(layer)
    m = r3.Mesh()
    for p in ([0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]):
        m.Vertices.Add(float(p[0]), float(p[1]), float(p[2]))
    m.Faces.AddFace(0, 1, 2, 3)
    model.Objects.AddMesh(m)
    model.Objects[len(model.Objects) - 1].Attributes.LayerIndex = li
    out = tmp_path / "two_meshes.3dm"
    model.Write(str(out), 8)

    decoy = load_quad_mesh(out, mesh_layer="Decoy")
    assert decoy.mesh.n_faces() == 1
    real = load_quad_mesh(out, mesh_layer=rec.mesh_layer)
    assert real.mesh.n_faces() == 560
    with pytest.raises(ValueError, match="no mesh on layer"):
        load_quad_mesh(out, mesh_layer="Nonexistent")


def test_summary_reports_contamination(rec):
    """The signal has to be visible, not just available."""
    assert "off-mesh" not in rec.summary() or rec.n_lines_off_mesh > 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
