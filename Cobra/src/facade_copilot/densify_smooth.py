"""
Densify and smooth: turn a coarse quad topology into a fine analysis/
panelization mesh, and regularize it before form-finding + planarization.

These are self-contained (no compas_quad dependency) so the pipeline has a
fully working path even before the topology-mutation stage (topology.py)
is wired up to a real strip-operation library.
"""
from __future__ import annotations
import numpy as np
from .topology import CoarseQuadTopology
from .planarize.surface_geometry import QuadMesh


def densify(topology: CoarseQuadTopology, subdivisions: int = 2) -> QuadMesh:
    """Linear (Catmull-Clark-topology, non-smoothed) quad subdivision:
    each quad face is split into 4 by inserting edge midpoints and a face
    centroid. Repeated `subdivisions` times.

    Returns a QuadMesh (the type the planarize solver already consumes),
    with boundary/feature vertex sets recomputed from the finer topology.
    """
    V, F = topology.V.copy(), topology.F.copy()

    for _ in range(subdivisions):
        edge_midpoints = {}
        new_V = [v for v in V]
        new_F = []

        def get_edge_midpoint(a, b):
            key = (min(a, b), max(a, b))
            if key not in edge_midpoints:
                edge_midpoints[key] = len(new_V)
                new_V.append(0.5 * (V[a] + V[b]))
            return edge_midpoints[key]

        for face in F:
            a, b, c, d = face
            center_idx = len(new_V)
            new_V.append(V[face].mean(axis=0))
            mab = get_edge_midpoint(a, b)
            mbc = get_edge_midpoint(b, c)
            mcd = get_edge_midpoint(c, d)
            mda = get_edge_midpoint(d, a)
            new_F.append([a, mab, center_idx, mda])
            new_F.append([b, mbc, center_idx, mab])
            new_F.append([c, mcd, center_idx, mbc])
            new_F.append([d, mda, center_idx, mcd])

        V = np.array(new_V)
        F = np.array(new_F, dtype=int)

    return _quadmesh_from_arrays(V, F)


def laplacian_smooth(mesh: QuadMesh, iterations: int = 5, factor: float = 0.4,
                      fix_boundary: bool = True) -> QuadMesh:
    """Uniform (umbrella) Laplacian smoothing. Boundary vertices are held
    fixed by default so smoothing doesn't shrink the panel away from its
    intended edge -- form-finding/planarization handle further movement
    under their own boundary constraints."""
    from .planarize.surface_geometry import vertex_neighbors
    neighbors = vertex_neighbors(mesh)
    boundary_set = set(mesh.boundary.tolist())
    V = mesh.V.copy()

    for _ in range(iterations):
        Vnew = V.copy()
        for i in range(len(V)):
            if fix_boundary and i in boundary_set:
                continue
            nbrs = neighbors[i]
            if not nbrs:
                continue
            avg = V[nbrs].mean(axis=0)
            Vnew[i] = V[i] + factor * (avg - V[i])
        V = Vnew

    return _quadmesh_from_arrays(V, mesh.F, boundary=mesh.boundary, feature=mesh.feature)


def _quadmesh_from_arrays(V: np.ndarray, F: np.ndarray, boundary=None, feature=None) -> QuadMesh:
    if boundary is None:
        boundary = _infer_boundary(F, len(V))
    if feature is None:
        feature = np.array([], dtype=int)
    edge_set = set()
    for f in F:
        for k in range(4):
            a, b = int(f[k]), int(f[(k + 1) % 4])
            edge_set.add((min(a, b), max(a, b)))
    edges = np.array(sorted(edge_set), dtype=int)
    return QuadMesh(V=V, F=F, boundary=np.array(sorted(boundary), dtype=int),
                     feature=feature, edges=edges)


def _infer_boundary(F: np.ndarray, n_vertices: int) -> set:
    """A boundary edge belongs to exactly one face. Vertices touching any
    boundary edge are boundary vertices."""
    edge_count = {}
    for f in F:
        for k in range(4):
            a, b = int(f[k]), int(f[(k + 1) % 4])
            key = (min(a, b), max(a, b))
            edge_count[key] = edge_count.get(key, 0) + 1
    boundary = set()
    for (a, b), count in edge_count.items():
        if count == 1:
            boundary.add(a)
            boundary.add(b)
    return boundary
