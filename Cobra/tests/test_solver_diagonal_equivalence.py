"""
Task 2b equivalence: the diagonal global step vs. the sparse-assembly one.

The pre-2b solver assembled a scipy sparse matrix from one selector block
per constraint row, every iteration, and ran a full sparse LU factorization
on it. That matrix was always diagonal -- every ConstraintTerm addresses
its vertices through a selector with exactly one nonzero per row, so each
S.T @ S is diagonal and so is their weighted sum.

`_legacy_solve` below is the pre-2b implementation verbatim, kept the same
way tests/test_vectorization_equivalence.py keeps its `*_old` references:
so the equivalence claim is checked against the real previous behaviour
rather than against a description of it.

test_global_matrix_is_diagonal is the load-bearing one. The whole
optimization rests on that structural property, so if a future constraint
type ever breaks it (a differencing-style term, say, with two nonzeros in
a row), this fails loudly instead of the solver silently computing a wrong
global step.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np
import pytest
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from facade_copilot.topology import seed_from_grid
from facade_copilot.densify_smooth import densify, laplacian_smooth
from facade_copilot.form_find import form_find_fdm
from facade_copilot.planarize.surface_geometry import saddle_surface, dome_surface
from facade_copilot.planarize.solver import GuidedProjectionSolver, SolverConfig
from facade_copilot.planarize.constraints import build_constraints, ConstraintTerm

WEIGHTS = dict(planarity=1.0, proximity=0.15, fairness=0.005,
               edge_length=0.005, aspect_ratio=0.005, boundary=5.0, feature=10.0)


def _case(surface_fn=saddle_surface, nu=5, nv=5):
    surface = surface_fn()
    topo = seed_from_grid(surface, nu=nu, nv=nv)
    fine = densify(topo, subdivisions=1)
    smoothed = laplacian_smooth(fine, iterations=5)
    return surface, form_find_fdm(smoothed, force_density=1.0)


# ---------------------------------------------------------------------------
# Pre-2b implementation, verbatim: explicit selector blocks, sparse assembly,
# LU factorization, per-block right-hand-side accumulation.
# ---------------------------------------------------------------------------

def _legacy_selector_blocks(constraints, n):
    S_all = []
    for term in constraints:
        blocks = []
        for row in term.rows:
            k = len(row)
            S = sp.lil_matrix((k, n))
            for r, v in enumerate(row):
                S[r, v] = 1.0
            blocks.append(S.tocsr())
        S_all.append(blocks)
    return S_all


def _legacy_build_global_matrix(solver, S_all, it):
    A = sp.lil_matrix((solver.n, solver.n))
    for term, blocks in zip(solver.constraints, S_all):
        w = solver._current_weight(term, it)
        if w <= 0:
            continue
        for S in blocks:
            A += w * (S.T @ S)
    A = A.tocsr()
    return A + 1e-10 * sp.eye(solver.n)


def _legacy_solve(solver, V0, max_iters):
    """The pre-2b solve loop, reduced to the parts that determine V."""
    V = V0.copy()
    n = solver.n
    S_all = _legacy_selector_blocks(solver.constraints, n)
    for it in range(max_iters):
        A = _legacy_build_global_matrix(solver, S_all, it)
        solve_fn = spla.factorized(A.tocsc())

        bx, by, bz = np.zeros(n), np.zeros(n), np.zeros(n)
        for term, blocks in zip(solver.constraints, S_all):
            w = solver._current_weight(term, it)
            if w <= 0:
                continue
            targets = term.local_targets(V)
            for S, row, tgt in zip(blocks, term.rows, targets):
                bx += w * (S.T @ tgt[:, 0])
                by += w * (S.T @ tgt[:, 1])
                bz += w * (S.T @ tgt[:, 2])

        Vraw = np.empty_like(V)
        Vraw[:, 0] = solve_fn(bx)
        Vraw[:, 1] = solve_fn(by)
        Vraw[:, 2] = solve_fn(bz)
        V = Vraw
    return V


# ---------------------------------------------------------------------------
# The structural property the optimization depends on
# ---------------------------------------------------------------------------

def test_global_matrix_is_diagonal():
    """Demonstrates the property for the CURRENT constraint set.

    Note this test alone is not the guard: _legacy_selector_blocks builds
    S itself with one nonzero per row, so the product is diagonal by
    construction and this could not fail. (Codex flagged exactly that
    circularity.) The real guard is the solver-boundary contract check
    exercised by the test_solver_rejects_* tests below, which fail when a
    constraint violates the selector assumption.
    """
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    solver = GuidedProjectionSolver(mesh, surface, terms,
                                    SolverConfig(max_iters=1, verbose=False))
    S_all = _legacy_selector_blocks(terms, solver.n)
    for it in (0, 1, 25):
        A = _legacy_build_global_matrix(solver, S_all, it).tocsr()
        off = A - sp.diags(A.diagonal())
        off.eliminate_zeros()
        assert off.nnz == 0, f"global matrix has {off.nnz} off-diagonal entries at it={it}"


def test_every_constraint_row_is_a_pure_selector():
    """The reason the matrix is diagonal, asserted directly on the contract:
    each local row maps to exactly one vertex."""
    surface, mesh = _case()
    for term in build_constraints(mesh, surface, WEIGHTS):
        for row in term.rows:
            arr = np.asarray(row).ravel()
            assert arr.ndim == 1 and arr.size >= 1
            assert np.issubdtype(arr.dtype, np.integer), term.name


# ---------------------------------------------------------------------------
# The actual guard: the solver rejects constraints that break the selector
# contract, instead of silently misreading them as selectors. These are
# non-circular -- they construct a violating term and assert the solver
# refuses it.
# ---------------------------------------------------------------------------

def _valid_term(mesh, name="probe"):
    rows = [np.array([i], dtype=np.intp) for i in range(mesh.n_vertices())]
    return ConstraintTerm(name=name, rows=rows, weight=1.0,
                          project_fn=lambda V: [V[r] for r in rows])


def _build_solver(mesh, surface, terms):
    return GuidedProjectionSolver(mesh, surface, terms,
                                  SolverConfig(max_iters=1, verbose=False))


def test_solver_rejects_declared_non_selector_rows():
    """A differencing/weighted constraint declares selector_rows=False and
    must be refused -- this is the escape hatch a future constraint author
    is told to use, so it has to actually raise."""
    surface, mesh = _case()
    term = _valid_term(mesh)
    term.selector_rows = False
    with pytest.raises(NotImplementedError, match="selector_rows=False"):
        _build_solver(mesh, surface, [term])


def test_solver_rejects_non_integer_rows():
    """Float rows are the shape per-entry weights would take."""
    surface, mesh = _case()
    term = _valid_term(mesh)
    term.rows = [np.array([0.0, 1.0])]
    with pytest.raises(ValueError, match="integer vertex indices"):
        _build_solver(mesh, surface, [term])


def test_solver_rejects_out_of_range_rows():
    surface, mesh = _case()
    term = _valid_term(mesh)
    term.rows = [np.array([mesh.n_vertices() + 5], dtype=np.intp)]
    with pytest.raises(ValueError, match="outside"):
        _build_solver(mesh, surface, [term])


def test_duplicate_indices_in_a_row_match_legacy():
    """A row may reference the same vertex twice, and both paths agree.

    Codex review of dcf6b2e asked for duplicates to be REJECTED, on the
    grounds that a selector row has one nonzero so S.T @ S should
    contribute 1 while the flattened path counts 2. That premise is wrong:
    for row [0, 0] the legacy code builds a (2, n) S with S[0,0]=S[1,0]=1
    -- two rows, both at column 0 -- so S.T @ S contributes 2, exactly as
    np.bincount does. This test pins that equivalence rather than adding a
    restriction that would fix nothing and could reject a legitimate
    future constraint.
    """
    surface, mesh = _case()
    rows = [np.array([0, 0], dtype=np.intp), np.array([1, 2], dtype=np.intp)]
    term = ConstraintTerm(name="dup", rows=rows, weight=1.0,
                          project_fn=lambda V: [V[r] for r in rows])
    solver = _build_solver(mesh, surface, [term])

    S_all = _legacy_selector_blocks([term], solver.n)
    legacy_diag = _legacy_build_global_matrix(solver, S_all, 0).diagonal()
    assert legacy_diag[0] == pytest.approx(2.0, abs=1e-9), \
        "legacy S.T @ S contributes 2 for a doubled index, not 1"
    assert np.allclose(solver._build_global_diagonal(0), legacy_diag,
                       rtol=0, atol=1e-12)

    V0 = mesh.V.copy()
    assert np.allclose(solver.solve(V0.copy()),
                       _legacy_solve(solver, V0.copy(), max_iters=1),
                       rtol=0, atol=1e-12)


def test_solver_accepts_the_real_constraint_set():
    """The guard must not reject the constraints actually in use."""
    surface, mesh = _case()
    _build_solver(mesh, surface, build_constraints(mesh, surface, WEIGHTS))


def test_diagonal_matches_legacy_assembled_matrix():
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    solver = GuidedProjectionSolver(mesh, surface, terms,
                                    SolverConfig(max_iters=1, verbose=False))
    S_all = _legacy_selector_blocks(terms, solver.n)
    for it in (0, 3, 40):
        legacy = _legacy_build_global_matrix(solver, S_all, it).diagonal()
        assert np.allclose(solver._build_global_diagonal(it), legacy, rtol=0, atol=1e-12)


def test_diagonal_matches_legacy_under_weight_continuation():
    """Weights move every iteration under continuation -- the case the old
    code rebuilt and refactorized the matrix for."""
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    schedule = {"planarity": lambda it: 1.0 + min(1.0, it / 300.0) * 150.0}
    solver = GuidedProjectionSolver(
        mesh, surface, terms,
        SolverConfig(max_iters=1, verbose=False, weight_schedule=schedule))
    S_all = _legacy_selector_blocks(terms, solver.n)
    for it in (0, 5, 150, 400):
        legacy = _legacy_build_global_matrix(solver, S_all, it).diagonal()
        assert np.allclose(solver._build_global_diagonal(it), legacy, rtol=0, atol=1e-12)


# ---------------------------------------------------------------------------
# End-to-end: same vertices out
# ---------------------------------------------------------------------------

def test_solve_matches_legacy_solve():
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    cfg = SolverConfig(max_iters=12, verbose=False, tol_planarity=0.0, tol_step=0.0)
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)

    new_V = solver.solve(mesh.V.copy())
    legacy_V = _legacy_solve(solver, mesh.V.copy(), max_iters=12)

    assert np.allclose(new_V, legacy_V, rtol=0, atol=1e-9), \
        f"max abs difference {np.abs(new_V - legacy_V).max():.3e}"


def test_solve_matches_legacy_under_weight_continuation():
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    schedule = {"planarity": lambda it: 1.0 + min(1.0, it / 300.0) * 150.0}
    cfg = SolverConfig(max_iters=12, verbose=False, tol_planarity=0.0, tol_step=0.0,
                       weight_schedule=schedule)
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)

    new_V = solver.solve(mesh.V.copy())
    legacy_V = _legacy_solve(solver, mesh.V.copy(), max_iters=12)
    assert np.allclose(new_V, legacy_V, rtol=0, atol=1e-9), \
        f"max abs difference {np.abs(new_V - legacy_V).max():.3e}"


def test_solve_matches_legacy_on_dome():
    """A second surface, so the equivalence is not a property of one case."""
    surface, mesh = _case(surface_fn=dome_surface, nu=4, nv=6)
    terms = build_constraints(mesh, surface, WEIGHTS)
    cfg = SolverConfig(max_iters=8, verbose=False, tol_planarity=0.0, tol_step=0.0)
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)

    new_V = solver.solve(mesh.V.copy())
    legacy_V = _legacy_solve(solver, mesh.V.copy(), max_iters=8)
    assert np.allclose(new_V, legacy_V, rtol=0, atol=1e-9), \
        f"max abs difference {np.abs(new_V - legacy_V).max():.3e}"


def test_energy_is_still_reported():
    """The energy term was accumulated inside the per-block loop that 2b
    removed; it must still be computed and still decrease."""
    surface, mesh = _case()
    terms = build_constraints(mesh, surface, WEIGHTS)
    solver = GuidedProjectionSolver(mesh, surface, terms,
                                    SolverConfig(max_iters=10, verbose=False,
                                                 tol_planarity=0.0, tol_step=0.0))
    solver.solve(mesh.V.copy())
    energies = [r.energy for r in solver.history]
    assert len(energies) == 10
    assert all(np.isfinite(e) for e in energies)
    assert energies[-1] < energies[0]


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
