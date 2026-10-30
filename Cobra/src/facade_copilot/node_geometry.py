"""How much a beam along each mesh edge would have to twist where it meets
the nodes at its two ends (reported, not yet optimised).

Each node gets an axis: the area-weighted average of the surrounding face
normals. A straight beam along edge (a, b) whose web contains the edge and
the node axis at a, and also the axis at b, needs no twist only if both axes
lie in one plane with the edge. The twist is the angle between the two axes
after removing their components along the edge.

The averaged-normal axis is one common choice, not the best one. Meshes built
for twist-free nodes (conical meshes) use axes chosen with the mesh, so a
large value here says "this layout with averaged axes", not "impossible".
"""
from __future__ import annotations

import numpy as np


def node_axes(V, F):
    """Unit axis per vertex: area-weighted average of incident face normals
    (Newell normals, so the face winding sets the side)."""
    V = np.asarray(V, float)
    F = np.asarray(F, np.intp)
    p = V[F]
    m = F.shape[1]
    n = sum(np.cross(p[:, k], p[:, (k + 1) % m]) for k in range(m))   # length = 2 * area
    acc = np.zeros_like(V)
    for k in range(m):
        np.add.at(acc, F[:, k], n)
    norm = np.linalg.norm(acc, axis=1)
    return acc / np.where(norm > 0, norm, 1.0)[:, None]


def beam_twist_deg(V, F, axes=None):
    """Per unique edge: (edges (k, 2), twist in degrees)."""
    V = np.asarray(V, float)
    F = np.asarray(F, np.intp)
    axes = node_axes(V, F) if axes is None else np.asarray(axes, float)
    m = F.shape[1]
    E = np.unique(np.sort(np.stack([F, np.roll(F, -1, axis=1)], axis=2).reshape(-1, 2), axis=1), axis=0)
    e = V[E[:, 1]] - V[E[:, 0]]
    e /= np.maximum(np.linalg.norm(e, axis=1), 1e-300)[:, None]

    def perp(a):
        q = a - np.einsum("ij,ij->i", a, e)[:, None] * e
        return q / np.maximum(np.linalg.norm(q, axis=1), 1e-300)[:, None]

    qa, qb = perp(axes[E[:, 0]]), perp(axes[E[:, 1]])
    # atan2 of |cross| and dot stays accurate near zero, where arccos loses digits
    return E, np.degrees(np.arctan2(np.linalg.norm(np.cross(qa, qb), axis=1), np.einsum("ij,ij->i", qa, qb)))
