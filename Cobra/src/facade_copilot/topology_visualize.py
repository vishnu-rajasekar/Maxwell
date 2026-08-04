"""
Static visualization for coarse-topology stages (seed / strip-add /
strip-delete). Same headless-Agg, static-PNG pattern as
planarize/visualize.py -- swap for interactive display in later phases.
"""
from __future__ import annotations
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def plot_topology(V, F, path, title="Coarse topology", label_vertices=True):
    V = np.asarray(V, dtype=float)
    F = np.asarray(F, dtype=int)
    fig = plt.figure(figsize=(6, 6))
    ax = fig.add_subplot(111, projection="3d")
    polys = [V[face] for face in F]
    coll = Poly3DCollection(polys, facecolors="#8ecae6", edgecolor="k",
                             linewidths=1.0, alpha=0.85)
    ax.add_collection3d(coll)
    ax.scatter(V[:, 0], V[:, 1], V[:, 2], color="k", s=15)
    if label_vertices:
        for i, (x, y, z) in enumerate(V):
            ax.text(x, y, z, str(i), fontsize=8, color="crimson")
    _fit_axes(ax, V)
    ax.set_title(f"{title}\nV={len(V)}  F={len(F)}")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _fit_axes(ax, V):
    mins, maxs = V.min(axis=0), V.max(axis=0)
    center = (mins + maxs) / 2
    r = (maxs - mins).max() / 2 + 1e-6
    ax.set_xlim(center[0] - r, center[0] + r)
    ax.set_ylim(center[1] - r, center[1] + r)
    ax.set_zlim(center[2] - r, center[2] + r)
    ax.set_box_aspect([1, 1, 1])
