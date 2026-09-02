"""
Constraint set for the local-global (Shape-Up / guided-projection) solver.

Each constraint contributes rows to a fixed sparse selector matrix S_i and,
every iteration, a *local projection* p_i(V) -- the closest point on the
constraint's feasible set to the current vertex positions touched by S_i.

The global step then solves, once per iteration, the SAME normal system
for x, y, z independently:

    (sum_i w_i S_i^T S_i) V_coord = sum_i w_i S_i^T p_i_coord

That left-hand side is DIAGONAL, and the solver exploits it. Every S_i
here is a pure selector -- one nonzero per row -- so each S_i^T S_i is
diagonal, and the global step reduces to an elementwise division: each
vertex moves to the weighted average of every target referencing it. The
solver never assembles or factorizes a matrix; see solver.py's module
docstring, and `selector_rows` on ConstraintTerm below for what happens
if a future constraint breaks that assumption.

This is what makes the method stable compared to alternating projection:
every constraint pulls on a shared, jointly-solved system every step
instead of vertices being dragged back and forth by unrelated operators.
"""
from __future__ import annotations
import numpy as np
import scipy.sparse as sp
from dataclasses import dataclass, field
from typing import List, Callable, Optional

from .surface_geometry import QuadMesh, ParametricSurface, vertex_neighbors, project_batch


@dataclass
class ConstraintTerm:
    name: str
    rows: List[np.ndarray]     # each: array of vertex indices touched (selector)
    weight: float
    project_fn: Callable[[np.ndarray], List[np.ndarray]]
    # project_fn(V) -> list of target blocks, one per row, matching len(rows[i])

    # Rows are PURE SELECTORS: every entry is a vertex index contributing a
    # single 1.0 to S_i, so each row has exactly one nonzero. The solver's
    # global step depends on this -- it is what makes the normal matrix
    # diagonal (see the module docstring above).
    #
    # A constraint needing weighted rows, or a differencing row with two
    # nonzeros (e.g. penalizing p_a - p_b directly rather than through two
    # separate selector rows), CANNOT be expressed here. Set this False and
    # the solver raises instead of silently misreading the rows as
    # selectors and computing a wrong global step; restoring a real sparse
    # assembly + solve is then required.
    selector_rows: bool = True

    def local_targets(self, V: np.ndarray):
        return self.project_fn(V)


# ---------------------------------------------------------------------------
# Local projection functions
# ---------------------------------------------------------------------------

def planarity_targets(mesh: QuadMesh):
    """Vectorized via a batched SVD across all faces at once (numerically
    verified identical to the old per-face loop -- see
    scratchpad/verify_vectorization.py from the Task 2 speedup)."""
    F = mesh.F

    def _fn(V):
        pts = V[F]                                    # (n_faces, 4, 3)
        c = pts.mean(axis=1, keepdims=True)
        centered = pts - c
        _, _, Vt = np.linalg.svd(centered)             # Vt: (n_faces, 3, 3)
        normal = Vt[:, 2, :]
        d = np.einsum('nij,nj->ni', centered, normal)
        proj = pts - d[:, :, None] * normal[:, None, :]
        return list(proj)
    return _fn


def proximity_targets(mesh: QuadMesh, surface: ParametricSurface, skip: Optional[np.ndarray] = None):
    """Vectorized via the project_batch helper (fast path if the surface
    implements .project_batch, otherwise falls back to one .project() call
    per vertex -- see surface_geometry.project_batch) instead of always
    calling .project() per vertex per iteration -- this was the hottest
    loop in the solver (every solver iteration, every non-skipped vertex)."""
    n = mesh.n_vertices()
    skip_mask = np.zeros(n, dtype=bool)
    if skip is not None and skip.size:
        skip_mask[skip] = True

    def _fn(V):
        proj = project_batch(surface, V)
        proj[skip_mask] = V[skip_mask]  # no-op target (weight should be 0 for these anyway)
        return [proj[i:i + 1] for i in range(n)]
    return _fn


def fairness_targets(mesh: QuadMesh, neighbors: List[List[int]]):
    """Vectorized: precompute a sparse row-averaging matrix once (topology
    doesn't change between iterations), then every call is one sparse
    matvec instead of a Python loop over vertices."""
    n = mesh.n_vertices()
    rows, cols, data = [], [], []
    empty = np.zeros(n, dtype=bool)
    for i, nbrs in enumerate(neighbors):
        if len(nbrs) == 0:
            empty[i] = True
            continue
        w = 1.0 / len(nbrs)
        for j in nbrs:
            rows.append(i)
            cols.append(j)
            data.append(w)
    M = sp.csr_matrix((data, (rows, cols)), shape=(n, n))

    def _fn(V):
        avg = M @ V
        avg[empty] = V[empty]
        return [avg[i:i + 1] for i in range(n)]
    return _fn


def edge_length_targets(mesh: QuadMesh, target_length: Optional[float] = None):
    E = mesh.edges
    if target_length is None:
        target_length = float(np.linalg.norm(
            mesh.V[E[:, 0]] - mesh.V[E[:, 1]], axis=1).mean())

    def _fn(V):
        pa, pb = V[E[:, 0]], V[E[:, 1]]
        mid = 0.5 * (pa + pb)
        d = pb - pa
        length = np.linalg.norm(d, axis=1)
        degenerate = length < 1e-12
        safe_len = np.where(degenerate, 1.0, length)
        dirn = d / safe_len[:, None]
        new_pa = mid - 0.5 * target_length * dirn
        new_pb = mid + 0.5 * target_length * dirn
        new_pa = np.where(degenerate[:, None], pa, new_pa)
        new_pb = np.where(degenerate[:, None], pb, new_pb)
        return [np.stack([a, b]) for a, b in zip(new_pa, new_pb)]
    return _fn, target_length


def aspect_ratio_targets(mesh: QuadMesh):
    """Heuristic aspect-ratio control: balance the two diagonal lengths of
    each quad toward their mean (discourages long thin 'sliver' quads that
    a pure planarity+proximity solve tends to produce near high curvature).
    Replace with a stricter min/max edge-ratio penalty if the fabrication
    spec needs a hard bound instead of a soft nudge."""
    F = mesh.F

    def _fn(V):
        pts = V[F]
        p0, p1, p2, p3 = pts[:, 0], pts[:, 1], pts[:, 2], pts[:, 3]
        m1, m2 = 0.5 * (p0 + p2), 0.5 * (p1 + p3)
        d1, d2 = p2 - p0, p3 - p1
        L1 = np.linalg.norm(d1, axis=1)
        L2 = np.linalg.norm(d2, axis=1)
        Lt = 0.5 * (L1 + L2)
        deg1, deg2 = L1 <= 1e-12, L2 <= 1e-12
        u1 = np.where(deg1[:, None], 0.0, d1 / np.where(deg1, 1.0, L1)[:, None])
        u2 = np.where(deg2[:, None], 0.0, d2 / np.where(deg2, 1.0, L2)[:, None])
        new_p0 = m1 - 0.5 * Lt[:, None] * u1
        new_p2 = m1 + 0.5 * Lt[:, None] * u1
        new_p1 = m2 - 0.5 * Lt[:, None] * u2
        new_p3 = m2 + 0.5 * Lt[:, None] * u2
        return [np.stack([a, b, c, d]) for a, b, c, d in zip(new_p0, new_p1, new_p2, new_p3)]
    return _fn


def boundary_targets(mesh: QuadMesh, surface: ParametricSurface, boundary_curve: Optional[Callable] = None):
    """Pull boundary vertices onto the true boundary curve of the surface
    (here: simply clamp to the domain edge and re-evaluate the surface,
    i.e. keep (x,y) on the domain rectangle boundary). Replace
    `boundary_curve` with a real trimmed-edge projector for production.

    Only the clip/snap arithmetic is vectorized (pure numpy, no surface
    dependency) -- `surface.eval` is still called once per boundary point
    with scalar (x, y), matching the documented eval()/project() interface
    (see pipeline.py's run_pipeline docstring). `boundary` is typically a
    small perimeter set, not the full vertex set, so batching this call
    the way proximity_targets batches project_batch would trade interface
    safety for a speedup this loop doesn't actually need."""
    B = mesh.boundary
    x0, x1 = surface.xlim
    y0, y1 = surface.ylim

    def _fn(V):
        p = V[B]
        x = np.clip(p[:, 0], x0, x1)
        y = np.clip(p[:, 1], y0, y1)
        # snap to nearest domain edge to keep it ON the boundary, not just inside it
        dx = np.minimum(np.abs(x - x0), np.abs(x - x1))
        dy = np.minimum(np.abs(y - y0), np.abs(y - y1))
        snap_x = dx < dy
        x_snapped = np.where(np.abs(x - x0) < np.abs(x - x1), x0, x1)
        y_snapped = np.where(np.abs(y - y0) < np.abs(y - y1), y0, y1)
        x = np.where(snap_x, x_snapped, x)
        y = np.where(snap_x, y, y_snapped)
        pts = np.stack([surface.eval(float(xi), float(yi)) for xi, yi in zip(x, y)])
        return [pts[i:i + 1] for i in range(len(B))]
    return _fn


def feature_targets(mesh: QuadMesh, surface: ParametricSurface):
    """Keep designated feature vertices on their original (x, y) parameter
    line while allowed to move only along the surface normal-ish z. MVP
    version: hard-pin to their initial position (feature curve preserved
    exactly). Swap for a curve-projection for curved features."""
    pinned = {i: mesh.V[i].copy() for i in mesh.feature}

    def _fn(V):
        return [pinned[i][None, :] for i in mesh.feature]
    return _fn


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def boundary_curve_targets(mesh: QuadMesh, segments: np.ndarray):
    """Hold boundary vertices on a polyline given as (s, 2, 3) segment
    endpoints -- typically the design mesh's own outline.

    The `boundary_targets` above clamps to a rectangular parameter domain,
    which only means anything for a `z = f(x, y)` surface over a rectangle.
    A real outline (an arched edge, a trimmed opening) is a curve in space,
    so boundary vertices are held by closest-point projection onto it
    instead. Additive: `boundary_targets` is untouched and still used for
    the analytic surfaces.
    """
    B = mesh.boundary
    P0 = np.asarray(segments, dtype=float)[:, 0, :]
    P1 = np.asarray(segments, dtype=float)[:, 1, :]
    D = P1 - P0
    denom = np.einsum("ij,ij->i", D, D)
    denom = np.where(denom < 1e-30, 1e-30, denom)

    def _fn(V):
        pts = V[B]                                     # (b, 3)
        # closest point on every segment, for every boundary vertex
        w = pts[:, None, :] - P0[None, :, :]           # (b, s, 3)
        t = np.einsum("bsj,sj->bs", w, D) / denom[None, :]
        t = np.clip(t, 0.0, 1.0)
        proj = P0[None, :, :] + t[:, :, None] * D[None, :, :]
        d = np.einsum("bsj,bsj->bs", proj - pts[:, None, :], proj - pts[:, None, :])
        nearest = proj[np.arange(len(pts)), np.argmin(d, axis=1)]
        return [nearest[i:i + 1] for i in range(len(B))]
    return _fn


def build_constraints(mesh: QuadMesh, surface: ParametricSurface,
                       weights: dict,
                       boundary_segments: Optional[np.ndarray] = None
                       ) -> List[ConstraintTerm]:
    """`boundary_segments`, when given as (s, 2, 3) polyline endpoints,
    holds the boundary on that curve instead of on a rectangular parameter
    domain -- required for a MeshSurface, which has no such domain."""
    neighbors = vertex_neighbors(mesh)
    terms = []

    terms.append(ConstraintTerm(
        name="planarity",
        rows=[face for face in mesh.F],
        weight=weights["planarity"],
        project_fn=planarity_targets(mesh),
    ))

    skip = np.concatenate([mesh.feature]) if mesh.feature.size else None
    terms.append(ConstraintTerm(
        name="proximity",
        rows=[np.array([i]) for i in range(mesh.n_vertices())],
        weight=weights["proximity"],
        project_fn=proximity_targets(mesh, surface, skip=skip),
    ))

    terms.append(ConstraintTerm(
        name="fairness",
        rows=[np.array([i]) for i in range(mesh.n_vertices())],
        weight=weights["fairness"],
        project_fn=fairness_targets(mesh, neighbors),
    ))

    edge_fn, target_len = edge_length_targets(mesh)
    terms.append(ConstraintTerm(
        name="edge_length",
        rows=[np.array([a, b]) for a, b in mesh.edges],
        weight=weights["edge_length"],
        project_fn=edge_fn,
    ))

    terms.append(ConstraintTerm(
        name="aspect_ratio",
        rows=[face for face in mesh.F],
        weight=weights.get("aspect_ratio", 0.0),
        project_fn=aspect_ratio_targets(mesh),
    ))

    boundary_fn = (boundary_curve_targets(mesh, boundary_segments)
                   if boundary_segments is not None
                   else boundary_targets(mesh, surface))
    terms.append(ConstraintTerm(
        name="boundary",
        rows=[np.array([i]) for i in mesh.boundary],
        weight=weights["boundary"],
        project_fn=boundary_fn,
    ))

    if mesh.feature.size:
        terms.append(ConstraintTerm(
            name="feature",
            rows=[np.array([i]) for i in mesh.feature],
            weight=weights["feature"],
            project_fn=feature_targets(mesh, surface),
        ))

    return terms
