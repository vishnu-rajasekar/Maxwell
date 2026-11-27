"""A checkable reason a supplied quad grid cannot be made flat within a movement cap (Increment 15).

For one quad, r0 is the smallest root-mean-square distance of its four corners to any plane. If every
corner may move at most d, and the repaired face only has to be flat to a tolerance eps (largest corner
distance to its best-fit plane at most eps times its larger diagonal), then each original corner ends up
within d + eps (D0 + 2 d) of the repaired face's plane, where D0 is the face's larger starting diagonal
(the repaired diagonal is at most D0 + 2 d). So r0 <= d + eps (D0 + 2 d) for any acceptable repair, and a
face with r0 above that bound rules the cap out on its own. One such face is enough; when no face
qualifies, the bound says nothing about whether a repair exists.

This is Cobra's own implementation; the benchmark's independent verifier
(scripts/increment15_verify.py) computes the same quantity with separate code.
"""
from __future__ import annotations

import numpy as np


def face_bounds(V, F):
    """(r0, D0) per quad: the smallest RMS corner distance to any plane, and the larger diagonal. The plane
    normal is the eigenvector of the corners' centred second-moment matrix with the smallest eigenvalue;
    r0 is then measured directly along it. (The square root of that eigenvalue would carry rounding of
    order 1e-8 times the panel size, enough to report a flat panel as obstructed at a zero cap.)"""
    p = np.asarray(V, float)[np.asarray(F, np.intp)]
    rel = p - p[:, :1, :]          # Increment 16: from the panel's own corner, so a far-off panel is not made to
    q = rel - rel.mean(axis=1, keepdims=True)  # look warped by the rounding of a world-space centroid
    moment = np.einsum("fki,fkj->fij", q, q) / 4.0
    n = np.linalg.eigh(moment)[1][:, :, 0]
    r0 = np.sqrt(np.mean(np.einsum("fkj,fj->fk", q, n) ** 2, axis=1))
    D0 = np.maximum(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), np.linalg.norm(p[:, 3] - p[:, 1], axis=1))
    return r0, D0


def movement_obstruction(V, F, cap, flat_eps=1e-10, guard=0.0):
    """Faces whose r0 exceeds cap + flat_eps (D0 + 2 cap) + guard, the worst margin, and the largest r0
    (the smallest cap the faces alone do not rule out). Lengths in the mesh's units."""
    r0, D0 = face_bounds(V, F)
    margin = r0 - (cap + flat_eps * (D0 + 2.0 * cap) + guard)
    err = 256 * np.finfo(float).eps * (D0 + cap)     # Increment 16: rounding band; a face inside it is not certified
    faces = np.flatnonzero(margin > err)
    worst = int(np.argmax(margin))
    return dict(obstructed=bool(len(faces)), faces=faces.tolist(), worst_face=worst,
                worst_margin=float(margin[worst]), lower_bound=float(r0.max()), cap=float(cap),
                flat_eps=float(flat_eps), guard=float(guard))
