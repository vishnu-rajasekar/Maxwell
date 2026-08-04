"""
Form-finding via the Force Density Method (Schek 1974) -- a genuinely
working, standard linear method, not a stub. Given fixed (boundary/support)
vertices and a force-density ratio per edge, free-vertex equilibrium
positions solve directly as a sparse linear system (no iteration needed).

This gives the pipeline a real "equilibrium shape" stage to feed into
planarization, distinct from (and prior to) the guided-projection solver.
Swap for compas_cem or a richer equilibrium backend later -- FDM is the
simplest correct starting point and keeps this pipeline's Day-1 scope small.
"""
from __future__ import annotations
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from .planarize.surface_geometry import QuadMesh


def form_find_fdm(mesh: QuadMesh, force_density: float = 1.0,
                   fixed: np.ndarray | None = None) -> QuadMesh:
    """Solve free-vertex positions under uniform force density on every
    mesh edge, with `fixed` vertices (default: mesh.boundary) held at
    their current position as supports.

    This is deliberately the simplest form-finding case (uniform q per
    edge). Extend to per-edge q, applied point loads, or self-weight only
    once this base case is verified end-to-end.
    """
    n = mesh.n_vertices()
    fixed = mesh.boundary if fixed is None else fixed
    fixed_set = set(fixed.tolist())
    free = np.array([i for i in range(n) if i not in fixed_set])

    if len(free) == 0:
        return mesh  # fully fixed, nothing to solve

    # Connectivity (branch-node) matrix C: one row per edge, +1/-1 at its
    # two endpoints. Force-density equilibrium: C^T Q C x = 0 for free
    # vertices, rearranged into free/fixed blocks (standard FDM derivation).
    n_edges = len(mesh.edges)
    row = np.repeat(np.arange(n_edges), 2)
    col = mesh.edges.flatten()
    data = np.tile([1.0, -1.0], n_edges)
    C = sp.csr_matrix((data, (row, col)), shape=(n_edges, n))

    Q = sp.diags([force_density] * n_edges)

    index_map = -np.ones(n, dtype=int)
    index_map[free] = np.arange(len(free))

    Cn = C[:, free]
    Cf = C[:, fixed]

    A = Cn.T @ Q @ Cn
    A = A + 1e-10 * sp.eye(A.shape[0])  # numerical safety
    b = -(Cn.T @ Q @ Cf)

    Vfixed = mesh.V[fixed]
    solve_fn = spla.factorized(A.tocsc())
    Vfree = np.empty((len(free), 3))
    for k in range(3):
        Vfree[:, k] = solve_fn((b @ Vfixed[:, k]))

    Vnew = mesh.V.copy()
    Vnew[free] = Vfree
    return QuadMesh(V=Vnew, F=mesh.F, boundary=mesh.boundary, feature=mesh.feature, edges=mesh.edges)


def load_path(mesh: QuadMesh, force_density: float = 1.0) -> float:
    """Sum of |force| * length over all edges -- a standard scalar proxy
    for structural material/load-path efficiency under the FDM force
    field. Lower is generally more efficient for a given force density."""
    lengths = np.linalg.norm(mesh.V[mesh.edges[:, 0]] - mesh.V[mesh.edges[:, 1]], axis=1)
    forces = force_density * lengths  # F = q * L in FDM
    return float(np.sum(np.abs(forces) * lengths))
