"""
Durable equivalence tests for the Task 2 vectorization pass.

Repair item (see .agents/maxwell-cai-handoff.md, "Task 2 -- repair round
1"): the original verification comparing vectorized implementations
against the pre-existing per-face/per-vertex Python loops lived only in a
session-scratch file (never added to the repo), so it wasn't reproducible
by anyone else. This file is that evidence, in the repo working tree
(not yet committed -- see AGENTS.md's approval-before-commit rule), plus explicit
degenerate-input cases the original scratch check didn't cover.

Each `*_old` function below is the exact pre-vectorization loop
implementation (see git history prior to the Task 2 commit) -- kept here
verbatim as the reference, not re-derived, so this test can't accidentally
validate the new code against a second copy of itself.
"""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np

from facade_copilot.planarize.surface_geometry import (
    QuadMesh, ParametricSurface, build_grid_mesh, saddle_surface, project_batch,
)
from facade_copilot.planarize.solver import face_planarity_error, envelope_error
from facade_copilot.planarize import constraints as C


# ---------------------------------------------------------------------------
# Reference (pre-vectorization) implementations -- verbatim loop versions.
# ---------------------------------------------------------------------------

def _project_old(surface, p, iters=8):
    x, y = float(p[0]), float(p[1])
    for _ in range(iters):
        z = surface.f(x, y)
        zx, zy = surface.fx(x, y), surface.fy(x, y)
        r = np.array([x - p[0], y - p[1], z - p[2]])
        J = np.array([[1.0, 0.0], [0.0, 1.0], [zx, zy]])
        H = J.T @ J
        g = J.T @ r
        try:
            delta = np.linalg.solve(H + 1e-9 * np.eye(2), -g)
        except np.linalg.LinAlgError:
            break
        x += delta[0]
        y += delta[1]
    x = np.clip(x, *surface.xlim)
    y = np.clip(y, *surface.ylim)
    return np.array([x, y, surface.f(x, y)])


def _face_planarity_error_old(V, F):
    errs = np.zeros(len(F))
    for k, face in enumerate(F):
        pts = V[face]
        c = pts.mean(axis=0)
        _, S, Vt = np.linalg.svd(pts - c)
        normal = Vt[2]
        dist = (pts - c) @ normal
        scale = np.linalg.norm(pts[0] - pts[2]) + 1e-12
        errs[k] = np.sqrt(np.mean(dist ** 2)) / scale
    return errs


def _envelope_error_old(V, surface):
    errs = np.zeros(len(V))
    for i, p in enumerate(V):
        cp = _project_old(surface, p)
        errs[i] = np.linalg.norm(p - cp)
    return errs


def _planarity_targets_old(mesh):
    def _fn(V):
        targets = []
        for face in mesh.F:
            pts = V[face]
            c = pts.mean(axis=0)
            _, _, Vt = np.linalg.svd(pts - c)
            normal = Vt[2]
            proj = pts - np.outer((pts - c) @ normal, normal)
            targets.append(proj)
        return targets
    return _fn


def _proximity_targets_old(mesh, surface, skip=None):
    skip_set = set(skip.tolist()) if skip is not None else set()

    def _fn(V):
        targets = []
        for i in range(mesh.n_vertices()):
            if i in skip_set:
                targets.append(V[i:i + 1])
                continue
            targets.append(_project_old(surface, V[i])[None, :])
        return targets
    return _fn


def _fairness_targets_old(mesh, neighbors):
    def _fn(V):
        targets = []
        for i in range(mesh.n_vertices()):
            nbrs = neighbors[i]
            if len(nbrs) == 0:
                targets.append(V[i:i + 1])
                continue
            targets.append(V[nbrs].mean(axis=0, keepdims=True))
        return targets
    return _fn


def _edge_length_targets_old(mesh, target_length=None):
    if target_length is None:
        target_length = float(np.linalg.norm(
            mesh.V[mesh.edges[:, 0]] - mesh.V[mesh.edges[:, 1]], axis=1).mean())

    def _fn(V):
        targets = []
        for a, b in mesh.edges:
            pa, pb = V[a], V[b]
            mid = 0.5 * (pa + pb)
            d = pb - pa
            length = np.linalg.norm(d)
            if length < 1e-12:
                targets.append(np.stack([pa, pb]))
                continue
            dirn = d / length
            new_pa = mid - 0.5 * target_length * dirn
            new_pb = mid + 0.5 * target_length * dirn
            targets.append(np.stack([new_pa, new_pb]))
        return targets
    return _fn, target_length


def _aspect_ratio_targets_old(mesh):
    def _fn(V):
        targets = []
        for face in mesh.F:
            p0, p1, p2, p3 = V[face]
            m1, m2 = 0.5 * (p0 + p2), 0.5 * (p1 + p3)
            d1, d2 = p2 - p0, p3 - p1
            L1, L2 = np.linalg.norm(d1), np.linalg.norm(d2)
            Lt = 0.5 * (L1 + L2)
            u1 = d1 / L1 if L1 > 1e-12 else np.zeros(3)
            u2 = d2 / L2 if L2 > 1e-12 else np.zeros(3)
            new_p0 = m1 - 0.5 * Lt * u1
            new_p2 = m1 + 0.5 * Lt * u1
            new_p1 = m2 - 0.5 * Lt * u2
            new_p3 = m2 + 0.5 * Lt * u2
            targets.append(np.stack([new_p0, new_p1, new_p2, new_p3]))
        return targets
    return _fn


def _boundary_targets_old(mesh, surface):
    def _fn(V):
        targets = []
        for i in mesh.boundary:
            p = V[i]
            x = np.clip(p[0], *surface.xlim)
            y = np.clip(p[1], *surface.ylim)
            dx = min(abs(x - surface.xlim[0]), abs(x - surface.xlim[1]))
            dy = min(abs(y - surface.ylim[0]), abs(y - surface.ylim[1]))
            if dx < dy:
                x = surface.xlim[0] if abs(x - surface.xlim[0]) < abs(x - surface.xlim[1]) else surface.xlim[1]
            else:
                y = surface.ylim[0] if abs(y - surface.ylim[0]) < abs(y - surface.ylim[1]) else surface.ylim[1]
            targets.append(surface.eval(np.array(x), np.array(y))[None, :])
        return targets
    return _fn


def _project_batch_old(surface, P):
    return np.array([_project_old(surface, p) for p in P])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _perturbed_mesh(seed=0, nu=6, nv=7, feature_row=2):
    """Non-degenerate case: a real mesh perturbed off-surface, mid-solve-like."""
    rng = np.random.default_rng(seed)
    surface = saddle_surface()
    mesh = build_grid_mesh(surface, nu=nu, nv=nv, feature_row=feature_row)
    V = mesh.V + 0.02 * rng.standard_normal(mesh.V.shape)
    return surface, mesh, V


def _degenerate_mesh():
    """A 3x3 grid mesh with vertex 1 collapsed onto vertex 0, producing:
      - a zero-length edge (0, 1) -- exercises edge_length_targets' and
        aspect_ratio_targets' `< 1e-12` branches,
      - a degenerate (zero-area) face containing that edge -- exercises
        planarity_targets'/face_planarity_error's SVD path on a
        near-singular point set.
    """
    surface = saddle_surface()
    mesh = build_grid_mesh(surface, nu=3, nv=3)
    V = mesh.V.copy()
    V[1] = V[0]
    return surface, mesh, V


def _degenerate_mesh_diagonal():
    """A 3x3 grid mesh with vertex 4 collapsed onto vertex 0. Face 0 of a
    3x3 grid is [idx(0,0), idx(1,0), idx(1,1), idx(0,1)] = [0, 3, 4, 1],
    i.e. (p0, p1, p2, p3) = (V[0], V[3], V[4], V[1]). Setting V[4] = V[0]
    zeroes that face's p2-p0 diagonal specifically -- NOT the same thing
    as `_degenerate_mesh` above, which collapses V[1] onto V[0] and only
    zeroes a face *edge* (p3-p0); aspect_ratio_targets operates on
    diagonals, so only this fixture actually exercises its
    `L1 <= 1e-12` branch.
    """
    surface = saddle_surface()
    mesh = build_grid_mesh(surface, nu=3, nv=3)
    assert list(mesh.F[0]) == [0, 3, 4, 1], "grid face-index assumption changed; update this fixture"
    V = mesh.V.copy()
    V[4] = V[0]
    return surface, mesh, V


def _flat_surface():
    """Zero-curvature surface -- degenerate/edge-case regime for the
    Gauss-Newton projection (zx = zy = 0 everywhere) distinct from the
    generic doubly-curved saddle used elsewhere."""
    f = lambda x, y: 0.0 * x
    fx = lambda x, y: 0.0 * x
    fy = lambda x, y: 0.0 * y
    return ParametricSurface(f, fx, fy)


def _assert_targets_equal(old_targets, new_targets, atol=1e-8):
    assert len(old_targets) == len(new_targets)
    for o, n in zip(old_targets, new_targets):
        assert np.allclose(o, n, atol=atol), f"mismatch: old={o!r} new={n!r}"


# ---------------------------------------------------------------------------
# Non-degenerate equivalence
# ---------------------------------------------------------------------------

def test_face_planarity_error_matches_legacy_loop():
    _, mesh, V = _perturbed_mesh()
    old = _face_planarity_error_old(V, mesh.F)
    new = face_planarity_error(V, mesh.F)
    assert np.allclose(old, new, atol=1e-10)


def test_envelope_error_matches_legacy_loop():
    surface, _, V = _perturbed_mesh()
    old = _envelope_error_old(V, surface)
    new = envelope_error(V, surface)
    assert np.allclose(old, new, atol=1e-8)


def test_planarity_targets_matches_legacy_loop():
    _, mesh, V = _perturbed_mesh()
    _assert_targets_equal(_planarity_targets_old(mesh)(V), C.planarity_targets(mesh)(V), atol=1e-10)


def test_proximity_targets_matches_legacy_loop():
    surface, mesh, V = _perturbed_mesh()
    skip = mesh.feature
    old = _proximity_targets_old(mesh, surface, skip=skip)(V)
    new = C.proximity_targets(mesh, surface, skip=skip)(V)
    _assert_targets_equal(old, new, atol=1e-8)


def test_fairness_targets_matches_legacy_loop():
    from facade_copilot.planarize.surface_geometry import vertex_neighbors
    _, mesh, V = _perturbed_mesh()
    neighbors = vertex_neighbors(mesh)
    old = _fairness_targets_old(mesh, neighbors)(V)
    new = C.fairness_targets(mesh, neighbors)(V)
    _assert_targets_equal(old, new, atol=1e-10)


def test_edge_length_targets_matches_legacy_loop():
    _, mesh, V = _perturbed_mesh()
    old_fn, old_len = _edge_length_targets_old(mesh)
    new_fn, new_len = C.edge_length_targets(mesh)
    assert abs(old_len - new_len) < 1e-12
    _assert_targets_equal(old_fn(V), new_fn(V), atol=1e-10)


def test_aspect_ratio_targets_matches_legacy_loop():
    _, mesh, V = _perturbed_mesh()
    _assert_targets_equal(_aspect_ratio_targets_old(mesh)(V), C.aspect_ratio_targets(mesh)(V), atol=1e-10)


def test_boundary_targets_matches_legacy_loop():
    surface, mesh, V = _perturbed_mesh()
    _assert_targets_equal(_boundary_targets_old(mesh, surface)(V), C.boundary_targets(mesh, surface)(V), atol=1e-10)


def test_project_batch_matches_legacy_loop():
    surface, _, V = _perturbed_mesh()
    P = V + 0.05 * np.random.default_rng(1).standard_normal(V.shape)
    old = _project_batch_old(surface, P)
    new = surface.project_batch(P)
    assert np.allclose(old, new, atol=1e-8)


# ---------------------------------------------------------------------------
# Degenerate-input equivalence
# ---------------------------------------------------------------------------

def test_edge_length_targets_handles_zero_length_edge():
    """The collapsed-vertex mesh has at least one zero-length edge; both
    old and new must take the `< 1e-12` no-op branch identically, not
    divide by (near-)zero and diverge."""
    _, mesh, V = _degenerate_mesh()
    old_fn, old_len = _edge_length_targets_old(mesh)
    new_fn, new_len = C.edge_length_targets(mesh)
    old_t, new_t = old_fn(V), new_fn(V)
    assert np.all(np.isfinite(np.concatenate([t.ravel() for t in new_t])))
    _assert_targets_equal(old_t, new_t, atol=1e-9)

    # explicitly confirm the degenerate edge's target is the no-op (pa, pb unchanged)
    edge_idx = [i for i, (a, b) in enumerate(mesh.edges) if a == 0 and b == 1 or a == 1 and b == 0]
    assert edge_idx, "expected the collapsed (0,1) edge to still be present in mesh.edges"
    for i in edge_idx:
        assert np.allclose(new_t[i][0], V[mesh.edges[i][0]])
        assert np.allclose(new_t[i][1], V[mesh.edges[i][1]])


def test_aspect_ratio_targets_handles_degenerate_diagonal():
    """Face 0's p2-p0 diagonal is forced to exactly zero length (see
    _degenerate_mesh_diagonal); both old and new must take the
    `L1 <= 1e-12` no-op-direction branch identically, not divide by
    (near-)zero and diverge."""
    _, mesh, V = _degenerate_mesh_diagonal()
    face0 = mesh.F[0]
    diag_norm = np.linalg.norm(V[face0[2]] - V[face0[0]])
    assert diag_norm <= 1e-12, f"fixture did not actually zero the diagonal (norm={diag_norm})"

    old_t = _aspect_ratio_targets_old(mesh)(V)
    new_t = C.aspect_ratio_targets(mesh)(V)
    for t in new_t:
        assert np.all(np.isfinite(t))
    _assert_targets_equal(old_t, new_t, atol=1e-9)


def test_planarity_targets_handles_degenerate_face():
    """SVD of a degenerate (near-zero-area) point set must still produce
    finite, matching output from both implementations -- this is the
    branch with no explicit degenerate guard in either version, so it's
    the one most likely to silently diverge (e.g. via SVD sign
    ambiguity) if the vectorization introduced any assumption the loop
    didn't have."""
    _, mesh, V = _degenerate_mesh()
    old_t = _planarity_targets_old(mesh)(V)
    new_t = C.planarity_targets(mesh)(V)
    for t in new_t:
        assert np.all(np.isfinite(t))
    _assert_targets_equal(old_t, new_t, atol=1e-9)


def test_face_planarity_error_handles_degenerate_face():
    _, mesh, V = _degenerate_mesh()
    old = _face_planarity_error_old(V, mesh.F)
    new = face_planarity_error(V, mesh.F)
    assert np.all(np.isfinite(new))
    assert np.allclose(old, new, atol=1e-8)


def test_fairness_targets_handles_isolated_vertex():
    """A hand-built neighbor list with one empty entry (isolated vertex,
    independent of mesh topology) -- both implementations must return
    the vertex's own position unchanged as a no-op target."""
    _, mesh, V = _perturbed_mesh(nu=4, nv=4)
    from facade_copilot.planarize.surface_geometry import vertex_neighbors
    neighbors = vertex_neighbors(mesh)
    neighbors[0] = []  # force an isolated vertex regardless of real topology
    old_t = _fairness_targets_old(mesh, neighbors)(V)
    new_t = C.fairness_targets(mesh, neighbors)(V)
    assert np.allclose(new_t[0][0], V[0])
    _assert_targets_equal(old_t, new_t, atol=1e-10)


def test_project_batch_matches_legacy_on_flat_surface():
    """Zero curvature everywhere (zx = zy = 0) is a distinct regime from
    the generic doubly-curved case -- confirms the closed-form 2x2 solve
    in project_batch doesn't rely on nonzero curvature to stay correct."""
    surface = _flat_surface()
    rng = np.random.default_rng(2)
    P = rng.uniform(-1, 1, size=(20, 3))
    old = _project_batch_old(surface, P)
    new = surface.project_batch(P)
    assert np.all(np.isfinite(new))
    assert np.allclose(old, new, atol=1e-8)


def test_envelope_error_matches_legacy_on_flat_surface():
    surface = _flat_surface()
    rng = np.random.default_rng(3)
    V = rng.uniform(-1, 1, size=(20, 3))
    old = _envelope_error_old(V, surface)
    new = envelope_error(V, surface)
    assert np.allclose(old, new, atol=1e-8)


# ---------------------------------------------------------------------------
# project_batch fallback (surface implementing only .project()/.eval())
# ---------------------------------------------------------------------------

class _ProjectOnlySurface:
    """Deliberately implements ONLY the documented .project()/.eval()
    interface -- no project_batch -- covering the Codex-flagged
    regression where proximity_targets/envelope_error had started
    hard-requiring project_batch."""

    def __init__(self, base):
        self._base = base
        self.xlim, self.ylim = base.xlim, base.ylim

    def eval(self, x, y):
        return self._base.eval(x, y)

    def project(self, p):
        return self._base.project(p)


def test_project_batch_helper_falls_back_for_project_only_surface():
    base = saddle_surface()
    surface = _ProjectOnlySurface(base)
    assert not hasattr(surface, "project_batch")
    rng = np.random.default_rng(4)
    P = rng.uniform(-1, 1, size=(15, 3))
    result = project_batch(surface, P)
    expected = np.array([base.project(p) for p in P])
    assert np.allclose(result, expected, atol=1e-8)


# ---------------------------------------------------------------------------
# boundary_targets scalar-eval regression (Codex-flagged: boundary_targets
# had started calling surface.eval() once with the whole boundary batched
# as arrays, silently requiring vectorized eval() support beyond the
# documented scalar eval()/project() interface)
# ---------------------------------------------------------------------------

class _ScalarOnlyEvalSurface:
    """A surface whose eval() only accepts true scalar (0-d) x, y and
    raises otherwise -- reproduces the exact failure mode a real
    scalar-only custom/NURBS surface would hit if boundary_targets
    batched its eval() call across the whole boundary at once."""

    def __init__(self, base):
        self._base = base
        self.xlim, self.ylim = base.xlim, base.ylim

    def eval(self, x, y):
        if np.ndim(x) != 0 or np.ndim(y) != 0:
            raise ValueError("this surface only supports scalar eval(x, y)")
        return self._base.eval(x, y)

    def project(self, p):
        return self._base.project(p)


def test_boundary_targets_works_with_scalar_only_eval_surface():
    base = saddle_surface()
    surface = _ScalarOnlyEvalSurface(base)
    mesh = build_grid_mesh(base, nu=4, nv=4)
    V = mesh.V + 0.01 * np.random.default_rng(5).standard_normal(mesh.V.shape)

    old_t = _boundary_targets_old(mesh, surface)(V)  # legacy also only ever calls eval with 0-d/scalar x, y
    new_t = C.boundary_targets(mesh, surface)(V)      # must not raise ValueError from batched eval()
    _assert_targets_equal(old_t, new_t, atol=1e-9)


# ---------------------------------------------------------------------------
# ParametricSurface.project_batch with scalar-only f/fx/fy (Codex-flagged:
# the vectorized project_batch started passing whole arrays to the
# constructor callables. The pre-vectorization project_batch just looped
# over project(), which passes Python floats, so a ParametricSurface built
# from scalar-only callables used to work and would now raise.)
# ---------------------------------------------------------------------------

def _scalar_only_saddle(scale=0.35):
    """The same saddle as saddle_surface(), but built from callables that
    reject array input -- exactly what a surface defined with `math`
    functions, or a scalar callback into external geometry (a Rhino
    NURBS evaluator, say), would look like."""

    def _check(x, y):
        if np.ndim(x) != 0 or np.ndim(y) != 0:
            raise TypeError("this surface's f/fx/fy only accept scalars")

    def f(x, y):
        _check(x, y)
        return scale * (x * x - y * y)

    def fx(x, y):
        _check(x, y)
        return scale * 2.0 * x

    def fy(x, y):
        _check(x, y)
        return -scale * 2.0 * y

    return ParametricSurface(f, fx, fy, xlim=(-1.0, 1.0), ylim=(-1.0, 1.0))


def test_parametric_surface_project_batch_supports_scalar_only_callables():
    surface = _scalar_only_saddle()
    rng = np.random.default_rng(11)
    P = rng.uniform(-1, 1, size=(12, 3))

    # must not raise, and must agree with the per-point project() path
    result = surface.project_batch(P)
    expected = np.array([surface.project(p) for p in P])
    assert np.allclose(result, expected, atol=1e-12)


def test_project_batch_helper_supports_scalar_only_callables():
    """The module-level helper routes through ParametricSurface.project_batch,
    so it must inherit the same scalar-only tolerance."""
    surface = _scalar_only_saddle()
    rng = np.random.default_rng(12)
    P = rng.uniform(-1, 1, size=(12, 3))
    assert np.allclose(project_batch(surface, P),
                       np.array([surface.project(p) for p in P]), atol=1e-12)


def test_vectorized_surface_still_takes_the_batch_path():
    """The scalar fallback must not silently disable the speedup for the
    normal (numpy-vectorized) surfaces the pipeline actually uses."""
    surface = saddle_surface()
    assert surface._accepts_array_input() is True
    rng = np.random.default_rng(13)
    P = rng.uniform(-1, 1, size=(12, 3))
    assert np.allclose(surface.project_batch(P), _project_batch_old(surface, P), atol=1e-8)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
