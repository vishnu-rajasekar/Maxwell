"""
Error visualization for the solver milestone.

Produces two static PNGs (matplotlib, no display server needed -> safe for
an overnight headless run):
  - planarity_error.png : each quad face colored by its planarity deviation
  - envelope_error.png  : each vertex colored by distance to the surface

Swap for polyscope/Rhino/Grasshopper display in later phases; the metric
functions in solver.py are display-agnostic so this file is the only
thing that needs replacing.
"""
from __future__ import annotations
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

from .solver import face_planarity_error, envelope_error


def plot_planarity_error(V, F, path, title="Face planarity error"):
    errs = face_planarity_error(V, F)
    fig = plt.figure(figsize=(8, 7))
    ax = fig.add_subplot(111, projection="3d")
    norm = Normalize(vmin=0, vmax=max(errs.max(), 1e-9))
    cmap = plt.get_cmap("inferno")
    polys = [V[face] for face in F]
    colors = [cmap(norm(e)) for e in errs]
    coll = Poly3DCollection(polys, facecolors=colors, edgecolor="k", linewidths=0.3)
    ax.add_collection3d(coll)
    _fit_axes(ax, V)
    sm = ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    fig.colorbar(sm, ax=ax, shrink=0.6, label="planarity deviation (normalized)")
    ax.set_title(f"{title}\nmax={errs.max():.2e}  mean={errs.mean():.2e}")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return errs


def plot_envelope_error(V, surface, path, title="Vertex envelope deviation"):
    errs = envelope_error(V, surface)
    fig = plt.figure(figsize=(8, 7))
    ax = fig.add_subplot(111, projection="3d")
    norm = Normalize(vmin=0, vmax=max(errs.max(), 1e-9))
    cmap = plt.get_cmap("viridis")
    sc = ax.scatter(V[:, 0], V[:, 1], V[:, 2], c=errs, cmap=cmap, norm=norm, s=25)
    _fit_axes(ax, V)
    fig.colorbar(sc, ax=ax, shrink=0.6, label="distance to surface")
    ax.set_title(f"{title}\nmax={errs.max():.2e}  mean={errs.mean():.2e}")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return errs


def _fit_axes(ax, V):
    mins, maxs = V.min(axis=0), V.max(axis=0)
    center = (mins + maxs) / 2
    r = (maxs - mins).max() / 2 + 1e-6
    ax.set_xlim(center[0] - r, center[0] + r)
    ax.set_ylim(center[1] - r, center[1] + r)
    ax.set_zlim(center[2] - r, center[2] + r)
    ax.set_box_aspect([1, 1, 1])
