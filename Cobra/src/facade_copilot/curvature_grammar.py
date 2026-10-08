"""Curvature-guided coarse topology generation and Oval-style densification.

The design variables are coarse quad strips.  Geometry is processed only
after a grammar rule has produced a valid topology: equal strip density,
projection to the target surface, and area-weighted Laplacian relaxation.
This keeps topology independent of mesh density, as in Oval et al. (2024).
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import deque
from typing import Iterable

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree

from .densify_smooth import _quadmesh_from_arrays
from .planarize.constraints import boundary_curve_targets
from .planarize.surface_geometry import MeshSurface, QuadMesh, project_batch, vertex_neighbors
from .rhino_io import boundary_loop_edges
from .topology import CoarseQuadTopology, _to_coarse_quad_mesh, add_strip
from .pattern_explorer import _map_inside_uv_mesh


@dataclass
class PrincipalField:
    vertices: np.ndarray
    normals: np.ndarray
    direction_1: np.ndarray
    direction_2: np.ndarray
    curvature_1: np.ndarray
    curvature_2: np.ndarray
    anisotropy: np.ndarray


def _triangles_from_quads(F: np.ndarray) -> np.ndarray:
    F = np.asarray(F, dtype=np.intp)
    return np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])


def estimate_principal_field(V: np.ndarray, F: np.ndarray,
                             rings: int = 2) -> PrincipalField:
    """Estimate principal curvatures by a local quadratic Monge-patch fit.

    Directions are line fields: their signs are intentionally arbitrary.
    ``anisotropy`` approaches zero near umbilics where principal orientation
    is not reliable and should not strongly guide a grammar decision.
    """
    V = np.asarray(V, dtype=float)
    F = np.asarray(F, dtype=np.intp)
    triangles = _triangles_from_quads(F)
    face_normal = np.cross(V[triangles[:, 1]] - V[triangles[:, 0]],
                           V[triangles[:, 2]] - V[triangles[:, 0]])
    normals = np.zeros_like(V)
    for corner in range(3):
        np.add.at(normals, triangles[:, corner], face_normal)
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-15)[:, None]

    edges = {tuple(sorted((int(f[i]), int(f[(i + 1) % 4]))))
             for f in F for i in range(4)}
    adjacent = [set() for _ in V]
    for a, b in edges:
        adjacent[a].add(b)
        adjacent[b].add(a)

    d1 = np.zeros_like(V)
    d2 = np.zeros_like(V)
    k1 = np.zeros(len(V))
    k2 = np.zeros(len(V))
    for i, point in enumerate(V):
        neighborhood = set(adjacent[i])
        frontier = set(neighborhood)
        for _ in range(max(0, rings - 1)):
            frontier = {v for u in frontier for v in adjacent[u]} - neighborhood - {i}
            neighborhood.update(frontier)
        ids = np.asarray(sorted(neighborhood), dtype=np.intp)
        normal = normals[i]
        reference = V[ids[0]] - point if len(ids) else np.array([1., 0., 0.])
        tangent_1 = reference - np.dot(reference, normal) * normal
        if np.linalg.norm(tangent_1) < 1e-12:
            axis = np.eye(3)[np.argmin(np.abs(normal))]
            tangent_1 = axis - np.dot(axis, normal) * normal
        tangent_1 /= np.linalg.norm(tangent_1)
        tangent_2 = np.cross(normal, tangent_1)
        delta = V[ids] - point
        x = delta @ tangent_1
        y = delta @ tangent_2
        z = delta @ normal
        # z = .5*a*x^2 + b*x*y + .5*c*y^2 + d*x + e*y + f
        A = np.column_stack([.5*x*x, x*y, .5*y*y, x, y, np.ones_like(x)])
        if len(ids) < 6 or np.linalg.matrix_rank(A) < 5:
            d1[i], d2[i] = tangent_1, tangent_2
            continue
        coeff, *_ = np.linalg.lstsq(A, z, rcond=None)
        values, vectors = np.linalg.eigh([[coeff[0], coeff[1]],
                                         [coeff[1], coeff[2]]])
        order = np.argsort(np.abs(values))[::-1]
        values, vectors = values[order], vectors[:, order]
        k1[i], k2[i] = values
        d1[i] = vectors[0, 0] * tangent_1 + vectors[1, 0] * tangent_2
        d2[i] = vectors[0, 1] * tangent_1 + vectors[1, 1] * tangent_2
    scale = np.abs(k1) + np.abs(k2)
    anisotropy = np.abs(k1 - k2) / np.maximum(scale, 1e-12)
    return PrincipalField(V, normals, d1, d2, k1, k2, anisotropy)


def structured_quad_grid(mesh: QuadMesh) -> np.ndarray:
    """Recover the vertex matrix of a topological rectangular quad grid."""
    degree = np.bincount(mesh.edges.ravel(), minlength=mesh.n_vertices())
    corners = set(map(int, np.flatnonzero(degree == 2)))
    if len(corners) != 4:
        raise ValueError("mesh is not a rectangular regular quad grid")
    boundary_edges = boundary_loop_edges(mesh.F)
    adjacency: dict[int, list[int]] = {}
    for a, b in boundary_edges:
        adjacency.setdefault(int(a), []).append(int(b))
        adjacency.setdefault(int(b), []).append(int(a))
    start = min(corners)

    def path(first):
        result, previous, current = [start, first], start, first
        while current not in corners:
            nxt = next(v for v in adjacency[current] if v != previous)
            result.append(nxt)
            previous, current = current, nxt
        return result

    side_a, side_b = sorted((path(v) for v in adjacency[start]), key=len)
    grid = np.full((len(side_b), len(side_a)), -1, dtype=np.intp)
    grid[0, :] = side_a
    grid[:, 0] = side_b
    face_sets = [set(map(int, face)) for face in mesh.F]
    for i in range(1, grid.shape[0]):
        for j in range(1, grid.shape[1]):
            known = {int(grid[i - 1, j - 1]), int(grid[i - 1, j]),
                     int(grid[i, j - 1])}
            matches = [face for face in face_sets if known <= face]
            if len(matches) != 1:
                raise ValueError("quad connectivity is not a rectangular grid")
            grid[i, j] = next(iter(matches[0] - known))
    if len(np.unique(grid)) != mesh.n_vertices():
        raise ValueError("rectangular grid reconstruction did not cover every vertex")
    return grid


def coarse_seed_from_grid(mesh: QuadMesh, n_rows: int = 7,
                          n_cols: int = 5) -> CoarseQuadTopology:
    grid = structured_quad_grid(mesh)
    rows = np.rint(np.linspace(0, grid.shape[0] - 1, n_rows)).astype(int)
    cols = np.rint(np.linspace(0, grid.shape[1] - 1, n_cols)).astype(int)
    ids = grid[np.ix_(rows, cols)]
    vertices = mesh.V[ids.ravel()]
    faces = [[i*n_cols+j, (i+1)*n_cols+j, (i+1)*n_cols+j+1, i*n_cols+j+1]
             for i in range(n_rows - 1) for j in range(n_cols - 1)]
    return CoarseQuadTopology(vertices, np.asarray(faces, dtype=np.intp),
                              source=f"curvature_seed:{n_rows}x{n_cols}")


def integrated_principal_pattern(mesh: QuadMesh, field: PrincipalField,
                                 min_jacobian_ratio: float = .2
                                 ) -> tuple[QuadMesh, float]:
    """Reparameterize a regular grid toward an integrable principal field.

    Principal directions are generally non-integrable globally.  A sparse
    least-squares integration supplies the nearest scalar coordinate pair;
    continuation stops before any parameter-space triangle can fold.  The
    returned alpha records how much of the field-derived map was admissible.
    """
    grid = structured_quad_grid(mesh)
    reference = np.zeros((mesh.n_vertices(), 2), dtype=float)
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            reference[grid[i, j]] = (i / (grid.shape[0] - 1),
                                     j / (grid.shape[1] - 1))
    adjacency = [[] for _ in range(mesh.n_vertices())]
    for a, b in mesh.edges:
        adjacency[int(a)].append(int(b))
        adjacency[int(b)].append(int(a))
    direction_1 = field.direction_1.copy()
    seen = {0}
    queue = deque([0])
    while queue:
        i = queue.popleft()
        for j in adjacency[i]:
            if j in seen:
                continue
            if np.dot(direction_1[i], direction_1[j]) < 0:
                direction_1[j] *= -1
            seen.add(j)
            queue.append(j)
    direction_2 = np.cross(field.normals, direction_1)
    direction_2 /= np.maximum(np.linalg.norm(direction_2, axis=1), 1e-15)[:, None]
    edge_count = len(mesh.edges)
    B = sp.coo_matrix((np.tile([-1., 1.], edge_count),
                       (np.repeat(np.arange(edge_count), 2), mesh.edges.ravel())),
                      shape=(edge_count, mesh.n_vertices())).tocsr()
    edge_vector = mesh.V[mesh.edges[:, 1]] - mesh.V[mesh.edges[:, 0]]
    coordinates = []
    for directions in (direction_1, direction_2):
        midpoint_direction = directions[mesh.edges[:, 0]] + directions[mesh.edges[:, 1]]
        midpoint_direction /= np.maximum(
            np.linalg.norm(midpoint_direction, axis=1), 1e-15)[:, None]
        desired = np.einsum("ij,ij->i", edge_vector, midpoint_direction)
        pin = sp.csr_matrix(([1000.], ([0], [0])),
                            shape=(1, mesh.n_vertices()))
        coordinates.append(spla.lsqr(sp.vstack([B, pin]), np.r_[desired, 0.],
                                      atol=1e-10, btol=1e-10)[0])
    integrated = np.column_stack(coordinates)
    affine = np.linalg.lstsq(
        np.column_stack([integrated, np.ones(mesh.n_vertices())]),
        reference, rcond=None)[0]
    target = np.column_stack([integrated, np.ones(mesh.n_vertices())]) @ affine
    target[mesh.boundary] = reference[mesh.boundary]
    triangles = _triangles_from_quads(mesh.F)

    def signed_area(uv):
        a = uv[triangles[:, 1]] - uv[triangles[:, 0]]
        b = uv[triangles[:, 2]] - uv[triangles[:, 0]]
        return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]

    base_area = signed_area(reference)
    orientation = np.where(base_area >= 0, 1., -1.)
    threshold = min_jacobian_ratio * np.abs(base_area)
    low, high = 0., 1.
    for _ in range(30):
        alpha = .5 * (low + high)
        uv = reference + alpha * (target - reference)
        if np.all(orientation * signed_area(uv) >= threshold):
            low = alpha
        else:
            high = alpha
    alpha = low
    uv = reference + alpha * (target - reference)
    interior = np.setdiff1d(np.arange(mesh.n_vertices()), mesh.boundary)
    V = mesh.V.copy()
    V[interior] = _map_inside_uv_mesh(
        reference[interior], uv, mesh.V, triangles)
    return _quadmesh_from_arrays(V, mesh.F, boundary=mesh.boundary), float(alpha)


def one_turn_boundary_paths(n_rows: int, n_cols: int) -> list[list[int]]:
    """All boundary-to-boundary L polyedges on a rectangular coarse grid."""
    def key(i, j):
        return i*n_cols+j
    paths = []
    for j in range(1, n_cols - 1):
        for i in range(1, n_rows - 1):
            vertical = [key(r, j) for r in range(i + 1)]
            for end in (0, n_cols - 1):
                step = 1 if end > j else -1
                paths.append(vertical + [key(i, c) for c in range(j + step, end + step, step)])
            vertical = [key(r, j) for r in range(n_rows - 1, i - 1, -1)]
            for end in (0, n_cols - 1):
                step = 1 if end > j else -1
                paths.append(vertical + [key(i, c) for c in range(j + step, end + step, step)])
    # Reverse-equivalent paths represent the same grammar move.
    unique = {}
    for path in paths:
        identity = min(tuple(path), tuple(reversed(path)))
        unique[identity] = path
    return list(unique.values())


def two_turn_boundary_paths(n_rows: int, n_cols: int) -> list[list[int]]:
    """Boundary-to-boundary Z polyedges, creating two 3/5 pairs."""
    def key(i, j):
        return i*n_cols+j
    paths = []
    # top -> vertical -> horizontal -> bottom
    for j0 in range(1, n_cols - 1):
        for j1 in range(1, n_cols - 1):
            if j0 == j1:
                continue
            for row in range(1, n_rows - 1):
                first = [key(i, j0) for i in range(row + 1)]
                step = 1 if j1 > j0 else -1
                middle = [key(row, j) for j in range(j0 + step, j1 + step, step)]
                last = [key(i, j1) for i in range(row + 1, n_rows)]
                paths.append(first + middle + last)
    # left -> horizontal -> vertical -> right
    for i0 in range(1, n_rows - 1):
        for i1 in range(1, n_rows - 1):
            if i0 == i1:
                continue
            for col in range(1, n_cols - 1):
                first = [key(i0, j) for j in range(col + 1)]
                step = 1 if i1 > i0 else -1
                middle = [key(i, col) for i in range(i0 + step, i1 + step, step)]
                last = [key(i1, j) for j in range(col + 1, n_cols)]
                paths.append(first + middle + last)
    unique = {}
    for path in paths:
        identity = min(tuple(path), tuple(reversed(path)))
        unique[identity] = path
    return list(unique.values())


def field_alignment(V: np.ndarray, edges: np.ndarray,
                    field: PrincipalField) -> float:
    """Anisotropy-weighted mean angle to the nearest principal direction."""
    V = np.asarray(V, dtype=float)
    edges = np.asarray(edges, dtype=np.intp)
    midpoint = .5 * (V[edges[:, 0]] + V[edges[:, 1]])
    _, nearest = cKDTree(field.vertices).query(midpoint)
    direction = V[edges[:, 1]] - V[edges[:, 0]]
    normal = field.normals[nearest]
    direction -= np.einsum("ij,ij->i", direction, normal)[:, None] * normal
    direction /= np.maximum(np.linalg.norm(direction, axis=1), 1e-15)[:, None]
    a = np.abs(np.einsum("ij,ij->i", direction, field.direction_1[nearest]))
    b = np.abs(np.einsum("ij,ij->i", direction, field.direction_2[nearest]))
    angle = np.arccos(np.clip(np.maximum(a, b), 0, 1))
    weight = .1 + field.anisotropy[nearest]
    return float(np.average(angle, weights=weight) * 180.0 / np.pi)


def curvature_guided_grammar_seeds(seed: CoarseQuadTopology,
                                   field: PrincipalField,
                                   n_rows: int = 7, n_cols: int = 5,
                                   max_seeds: int = 12) -> list[CoarseQuadTopology]:
    """Rank one-turn strip additions by principal-field alignment."""
    scored = []
    paths = one_turn_boundary_paths(n_rows, n_cols)
    paths += two_turn_boundary_paths(n_rows, n_cols)
    for path in paths:
        try:
            candidate = add_strip(seed, path)
            coarse = _to_coarse_quad_mesh(candidate)
            edges = np.asarray(list(coarse.edges()), dtype=np.intp)
            score = field_alignment(candidate.V, edges, field)
            singularity_count = sum(
                coarse.vertex_degree(v) != 4
                for v in coarse.vertices()
                if not coarse.is_vertex_on_boundary(v))
            candidate.source += (f";path={','.join(map(str, path))}"
                                 f";field={score:.4f}deg")
            scored.append((score, singularity_count, candidate))
        except Exception:
            continue
    scored.sort(key=lambda item: item[0])
    # Isomorphic strip graphs can still be materially different embeddings:
    # a 3/5 singularity pair near the ridge is not the same pattern as the
    # same abstract graph mapped near a corner. Keep geometrically distinct
    # rule paths here; graph-isomorphism dedup belongs after boundary mapping.
    groups: dict[int, list[tuple[float, CoarseQuadTopology]]] = {}
    for score, count, candidate in scored:
        groups.setdefault(count, []).append((score, candidate))
    selected = [seed]
    offsets = {count: 0 for count in groups}
    counts = sorted(groups)
    while len(selected) < max_seeds and counts:
        remaining = []
        for count in counts:
            offset = offsets[count]
            if offset < len(groups[count]) and len(selected) < max_seeds:
                selected.append(groups[count][offset][1])
                offsets[count] += 1
            if offsets[count] < len(groups[count]):
                remaining.append(count)
        counts = remaining
    return selected


def oval_densify(topology: CoarseQuadTopology,
                  target_faces: int = 560) -> QuadMesh:
    """Equal strip density followed by COMPAS quad Coons densification."""
    coarse = _to_coarse_quad_mesh(topology)
    coarse.set_mesh_density_face_target(int(target_faces))
    coarse.densification()
    vertices, faces = coarse.dense_mesh().to_vertices_and_faces()
    return _quadmesh_from_arrays(np.asarray(vertices, dtype=float),
                                 np.asarray(faces, dtype=np.intp))


def relax_on_surface(mesh: QuadMesh, surface: MeshSurface,
                     boundary_segments: np.ndarray, iterations: int = 25,
                     factor: float = .45, field: PrincipalField | None = None,
                     field_weight: float = .35,
                     edge_length_weight: float = .25) -> QuadMesh:
    """Area-weighted and optionally field-guided projected relaxation.

    The field term rotates each edge toward its nearer principal direction
    while preserving its current length.  It acts on the complete pattern,
    avoiding a patched distinction between already-good and failing panels.
    """
    neighbors = vertex_neighbors(mesh)
    boundary = set(map(int, mesh.boundary))
    boundary_projector = boundary_curve_targets(mesh, boundary_segments)
    field_tree = cKDTree(field.vertices) if field is not None else None
    V = project_batch(surface, mesh.V)
    for _ in range(iterations):
        alignment_sum = np.zeros_like(V)
        alignment_count = np.zeros(len(V))
        if field_tree is not None and field_weight > 0:
            midpoint = .5 * (V[mesh.edges[:, 0]] + V[mesh.edges[:, 1]])
            _, nearest = field_tree.query(midpoint)
            edge_vector = V[mesh.edges[:, 1]] - V[mesh.edges[:, 0]]
            lengths = np.linalg.norm(edge_vector, axis=1)
            unit = edge_vector / np.maximum(lengths, 1e-15)[:, None]
            a = np.einsum("ij,ij->i", unit, field.direction_1[nearest])
            b = np.einsum("ij,ij->i", unit, field.direction_2[nearest])
            use_first = np.abs(a) >= np.abs(b)
            chosen = np.where(use_first[:, None], field.direction_1[nearest],
                              field.direction_2[nearest])
            signed = np.where(use_first, a, b)
            target_length = np.median(lengths[lengths > 1e-12])
            regularized_length = ((1.0 - edge_length_weight) * lengths
                                  + edge_length_weight * target_length)
            desired = chosen * np.where(
                signed >= 0, regularized_length, -regularized_length)[:, None]
            for edge_index, (u, v) in enumerate(mesh.edges):
                u, v = int(u), int(v)
                alignment_sum[u] += V[v] - desired[edge_index]
                alignment_sum[v] += V[u] + desired[edge_index]
                alignment_count[u] += 1
                alignment_count[v] += 1
        updated = V.copy()
        for i, nbrs in enumerate(neighbors):
            if i in boundary or not nbrs:
                continue
            # Neighbor weights approximate the area-weighting used in the
            # paper while remaining stable for coarse grammar outputs.
            lengths = np.linalg.norm(V[nbrs] - V[i], axis=1)
            weights = np.maximum(lengths, 1e-12)
            laplacian_target = np.average(V[nbrs], axis=0, weights=weights)
            target = laplacian_target
            if field_tree is not None and alignment_count[i] > 0:
                alignment_target = alignment_sum[i] / alignment_count[i]
                target = ((1.0 - field_weight) * laplacian_target
                          + field_weight * alignment_target)
            updated[i] += factor * (target - V[i])
        V = project_batch(surface, updated)
        targets = boundary_projector(V)
        V[mesh.boundary] = np.vstack([target[0] for target in targets])
    return _quadmesh_from_arrays(V, mesh.F, boundary=mesh.boundary)
