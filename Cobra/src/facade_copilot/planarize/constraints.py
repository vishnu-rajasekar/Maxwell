"""
Constraint set for the local-global (Shape-Up / guided-projection) solver.

Each constraint contributes rows to a fixed sparse selector matrix S_i and,
every iteration, a *local projection* p_i(V) -- the closest point on the
constraint's feasible set to the current vertex positions touched by S_i.

The global step then solves, once per iteration, the SAME sparse normal
system for x, y, z independently:

    (sum_i w_i S_i^T S_i) V_coord = sum_i w_i S_i^T p_i_coord

Because S_i doesn't change between iterations, the left-hand matrix is
assembled and factorized ONCE (see solver.py); only the right-hand side
changes. This is what makes the method stable and fast compared to
alternating projection: every constraint pulls on a shared, jointly-solved
system every step instead of vertices being dragged back and forth by
unrelated operators.
"""
from __future__ import annotations
import numpy as np
import scipy.sparse as sp
from dataclasses import dataclass, field
from typing import List, Callable, Optional

from .surface_geometry import QuadMesh, ParametricSurface, vertex_neighbors


@dataclass
class ConstraintTerm:
    name: str
    rows: List[np.ndarray]     # each: array of vertex indices touched (selector)
    weight: float
    project_fn: Callable[[np.ndarray], List[np.ndarray]]
    # project_fn(V) -> list of target blocks, one per row, matching len(rows[i])

    def local_targets(self, V: np.ndarray):
        return self.project_fn(V)


# ---------------------------------------------------------------------------
# Local projection functions
# ---------------------------------------------------------------------------

def planarity_targets(mesh: QuadMesh):
    def _fn(V):
        targets = []
        for face in mesh.F:
            pts = V[face]                      # (4,3)
            c = pts.mean(axis=0)
            _, _, Vt = np.linalg.svd(pts - c)
            normal = Vt[2]                      # least-significant singular vector
            # project each point onto the best-fit plane through c
            proj = pts - np.outer((pts - c) @ normal, normal)
            targets.append(proj)
        return targets
    return _fn


def proximity_targets(mesh: QuadMesh, surface: ParametricSurface, skip: Optional[np.ndarray] = None):
    skip_set = set(skip.tolist()) if skip is not None else set()

    def _fn(V):
        targets = []
        for i in range(mesh.n_vertices()):
            if i in skip_set:
                targets.append(V[i:i + 1])  # no-op target (weight should be 0 for these anyway)
                continue
            targets.append(surface.project(V[i])[None, :])
        return targets
    return _fn


def fairness_targets(mesh: QuadMesh, neighbors: List[List[int]]):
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


def edge_length_targets(mesh: QuadMesh, target_length: Optional[float] = None):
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


def aspect_ratio_targets(mesh: QuadMesh):
    """Heuristic aspect-ratio control: balance the two diagonal lengths of
    each quad toward their mean (discourages long thin 'sliver' quads that
    a pure planarity+proximity solve tends to produce near high curvature).
    Replace with a stricter min/max edge-ratio penalty if the fabrication
    spec needs a hard bound instead of a soft nudge."""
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


def boundary_targets(mesh: QuadMesh, surface: ParametricSurface, boundary_curve: Optional[Callable] = None):
    """Pull boundary vertices onto the true boundary curve of the surface
    (here: simply clamp to the domain edge and re-evaluate the surface,
    i.e. keep (x,y) on the domain rectangle boundary). Replace
    `boundary_curve` with a real trimmed-edge projector for production."""
    def _fn(V):
        targets = []
        for i in mesh.boundary:
            p = V[i]
            x = np.clip(p[0], *surface.xlim)
            y = np.clip(p[1], *surface.ylim)
            # snap to nearest domain edge to keep it ON the boundary, not just inside it
            dx = min(abs(x - surface.xlim[0]), abs(x - surface.xlim[1]))
            dy = min(abs(y - surface.ylim[0]), abs(y - surface.ylim[1]))
            if dx < dy:
                x = surface.xlim[0] if abs(x - surface.xlim[0]) < abs(x - surface.xlim[1]) else surface.xlim[1]
            else:
                y = surface.ylim[0] if abs(y - surface.ylim[0]) < abs(y - surface.ylim[1]) else surface.ylim[1]
            targets.append(surface.eval(np.array(x), np.array(y))[None, :])
        return targets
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

def build_constraints(mesh: QuadMesh, surface: ParametricSurface,
                       weights: dict) -> List[ConstraintTerm]:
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

    terms.append(ConstraintTerm(
        name="boundary",
        rows=[np.array([i]) for i in mesh.boundary],
        weight=weights["boundary"],
        project_fn=boundary_targets(mesh, surface),
    ))

    if mesh.feature.size:
        terms.append(ConstraintTerm(
            name="feature",
            rows=[np.array([i]) for i in mesh.feature],
            weight=weights["feature"],
            project_fn=feature_targets(mesh, surface),
        ))

    return terms
