"""
Panel quality: is a panel actually buildable, not merely flat?

Flatness alone is a trap as an objective. A quad with one edge collapsed
towards zero is a sliver, and a sliver is very nearly planar -- so a
solver scored only on flatness can improve its score by destroying
panels. On this project's reference gridshell that is exactly what an
early run did: out-of-plane fell 21.9 mm -> 2.4 mm while the worst aspect
ratio went 2.67 -> 88, the shortest edge 1073 mm -> 33 mm, and 48 quads
became non-convex. Every headline number improved and the mesh was
unbuildable.

`panel_quality` therefore reports shape and flatness together, and
`buildable` requires both. Report it wherever planarity is reported.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict

import numpy as np


@dataclass(frozen=True)
class BuildLimits:
    """What a fabricator would accept. Defaults are deliberately close to
    the reference model's own design intent (aspect 2.67, shortest edge
    1073 mm), so 'buildable' means 'no worse in shape than what the
    architect already drew'."""
    max_rms_mm: float = 10.0        # out-of-plane RMS for flat glazing
    max_aspect: float = 3.0         # longest/shortest side of a panel
    min_edge_mm: float = 750.0      # shortest side a panel may have
    require_convex: bool = True

    def as_dict(self) -> Dict:
        return asdict(self)

    def __str__(self) -> str:
        return (f"flat<={self.max_rms_mm:g}mm, aspect<={self.max_aspect:g}, "
                f"edge>={self.min_edge_mm:g}mm, convex={self.require_convex}")


@dataclass
class PanelQuality:
    rms_mm: np.ndarray          # out-of-plane RMS per panel
    aspect: np.ndarray          # longest/shortest side
    min_edge_mm: np.ndarray     # shortest side
    non_convex: np.ndarray      # bool: any reflex corner (bowtie/concave)
    buildable: np.ndarray       # bool: passes every limit

    def as_dict(self) -> Dict:
        return dict(
            rms_mm_mean=float(self.rms_mm.mean()),
            rms_mm_p95=float(np.percentile(self.rms_mm, 95)),
            rms_mm_max=float(self.rms_mm.max()),
            aspect_mean=float(self.aspect.mean()),
            aspect_p95=float(np.percentile(self.aspect, 95)),
            aspect_max=float(self.aspect.max()),
            min_edge_mm=float(self.min_edge_mm.min()),
            n_non_convex=int(self.non_convex.sum()),
            n_buildable=int(self.buildable.sum()),
            n_panels=int(len(self.rms_mm)),
        )


def panel_quality(V: np.ndarray, F: np.ndarray,
                  limits: BuildLimits = BuildLimits(),
                  units_per_m: float = 1000.0) -> PanelQuality:
    """`V` in metres by default (units_per_m converts to the mm the limits
    are expressed in); `F` is (n, 4)."""
    p = np.asarray(V, dtype=float)[F]

    centred = p - p.mean(axis=1, keepdims=True)
    _, _, Vt = np.linalg.svd(centred)
    d = np.einsum("nij,nj->ni", centred, Vt[:, 2, :])
    rms_mm = np.sqrt(np.mean(d ** 2, axis=1)) * units_per_m

    edges = np.roll(p, -1, axis=1) - p
    L = np.linalg.norm(edges, axis=2)
    aspect = L.max(axis=1) / np.maximum(L.min(axis=1), 1e-12)
    min_edge_mm = L.min(axis=1) * units_per_m

    # a corner whose normal opposes the panel normal is reflex: the quad is
    # concave or self-intersecting, and cannot be glazed as drawn
    corner_n = np.cross(edges, -np.roll(edges, 1, axis=1))
    unit = corner_n / np.maximum(np.linalg.norm(corner_n, axis=2), 1e-12)[:, :, None]
    face_n = unit.mean(axis=1)
    face_n /= np.maximum(np.linalg.norm(face_n, axis=1), 1e-12)[:, None]
    non_convex = (np.einsum("nij,nj->ni", unit, face_n) < 0).any(axis=1)

    buildable = ((rms_mm <= limits.max_rms_mm) & (aspect <= limits.max_aspect)
                 & (min_edge_mm >= limits.min_edge_mm))
    if limits.require_convex:
        buildable &= ~non_convex
    return PanelQuality(rms_mm, aspect, min_edge_mm, non_convex, buildable)
