"""Generate and objectively compare quad-grid orientations on a target mesh.

This is the geometric half of the Oval/Tang middle ground:

* A harmonic disk map gives an arbitrary disk-like quad mesh a UV domain.
* Rotating that domain changes how the same fair grid meets the surface while
  boundary vertices continue to glide on the original perimeter.
* Tang-style guided projection then seeks planar quads, with fairness,
  proximity and edge lengths acting as regularizers.
* Fabrication, envelope, regularity and frame-stiffness metrics remain
  separate. Pareto ranking does not hide one failure inside a weighted sum.

The module does not claim that UV rotation changes topology. Coarse strip
topologies are generated separately by ``enumerate_topology_variants`` and can
be passed through the same evaluation/visualization layer after densification.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from .metrics import is_pareto_efficient
from .panel_quality import BuildLimits, panel_quality
from .planarize.guided_projection import GPConfig, GuidedProjection
from .planarize.solver import envelope_error
from .planarize.surface_geometry import MeshSurface, QuadMesh
from .rhino_io import boundary_loop_edges
from .statics import FrameModel, Section


@dataclass(frozen=True)
class PatternSearchConfig:
    angles_deg: tuple[float, ...] = (-30.0, -15.0, 0.0, 15.0, 30.0)
    edge_target_weights: tuple[float, ...] = (0.3, 1.0, 3.0)
    planarize_iters: int = 25
    proximity_weight: float = 0.5
    fairness_weight: float = 0.5
    area_load_pa: float = 1500.0


@dataclass
class PatternCandidate:
    candidate_id: str
    angle_deg: float
    edge_target_weight: float
    vertices: np.ndarray
    faces: np.ndarray
    metrics: dict
    pareto: bool = False

    def json_dict(self, include_geometry: bool = True) -> dict:
        metrics = {
            key: (None if isinstance(value, float) and not np.isfinite(value) else value)
            for key, value in self.metrics.items()
        }
        result = {
            "candidate_id": self.candidate_id,
            "angle_deg": self.angle_deg,
            "edge_target_weight": self.edge_target_weight,
            "pareto": self.pareto,
            "metrics": metrics,
        }
        if include_geometry:
            result.update(vertices=self.vertices.tolist(), faces=self.faces.tolist())
        return result


def ordered_boundary_loop(F: np.ndarray) -> np.ndarray:
    """Return the sole boundary loop in cyclic order.

    The current exploration method is defined for a disk. Multiple loops
    (holes) need an annular/multi-boundary parameterization and are rejected
    explicitly rather than silently stitched together.
    """
    edges = boundary_loop_edges(np.asarray(F, dtype=np.intp))
    adjacency: dict[int, list[int]] = {}
    for a, b in edges:
        adjacency.setdefault(int(a), []).append(int(b))
        adjacency.setdefault(int(b), []).append(int(a))
    if not adjacency or any(len(nbrs) != 2 for nbrs in adjacency.values()):
        raise ValueError("mesh boundary must be one or more closed manifold loops")

    unseen = set(adjacency)
    loops = []
    while unseen:
        start = min(unseen)
        loop = [start]
        previous, current = None, start
        while True:
            choices = [v for v in adjacency[current] if v != previous]
            nxt = choices[0]
            if nxt == start:
                break
            if nxt in loop:
                raise ValueError("boundary self-intersects topologically")
            loop.append(nxt)
            previous, current = current, nxt
        loops.append(loop)
        unseen.difference_update(loop)
    if len(loops) != 1:
        raise ValueError(
            f"harmonic disk parameterization requires one boundary loop; found {len(loops)}")
    return np.asarray(loops[0], dtype=np.intp)


def harmonic_disk_parameterization(mesh: QuadMesh) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Uniform-weight Tutte embedding with arc-length boundary spacing."""
    boundary = ordered_boundary_loop(mesh.F)
    points = mesh.V[boundary]
    segment_lengths = np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)
    perimeter = float(segment_lengths.sum())
    if perimeter <= 1e-12:
        raise ValueError("boundary has zero length")
    boundary_s = np.r_[0.0, np.cumsum(segment_lengths[:-1])] / perimeter
    boundary_uv = np.column_stack([
        np.cos(2.0 * np.pi * boundary_s),
        np.sin(2.0 * np.pi * boundary_s),
    ])

    n = mesh.n_vertices()
    boundary_set = set(map(int, boundary))
    interior = np.asarray([i for i in range(n) if i not in boundary_set], dtype=np.intp)
    uv = np.zeros((n, 2), dtype=float)
    uv[boundary] = boundary_uv
    if not len(interior):
        return uv, boundary, boundary_s

    neighbors = [[] for _ in range(n)]
    for a, b in mesh.edges:
        neighbors[int(a)].append(int(b))
        neighbors[int(b)].append(int(a))
    position = {int(v): i for i, v in enumerate(interior)}
    boundary_position = {int(v): boundary_uv[i] for i, v in enumerate(boundary)}
    rows, cols, data = [], [], []
    rhs = np.zeros((len(interior), 2), dtype=float)
    for row, vertex in enumerate(interior):
        nbrs = neighbors[int(vertex)]
        if not nbrs:
            raise ValueError(f"isolated interior vertex {vertex}")
        rows.append(row)
        cols.append(row)
        data.append(float(len(nbrs)))
        for nbr in nbrs:
            if nbr in position:
                rows.append(row)
                cols.append(position[nbr])
                data.append(-1.0)
            else:
                rhs[row] += boundary_position[nbr]
    matrix = sp.coo_matrix((data, (rows, cols)),
                           shape=(len(interior), len(interior))).tocsc()
    for axis in range(2):
        uv[interior, axis] = spla.spsolve(matrix, rhs[:, axis])
    if not np.isfinite(uv).all():
        raise ValueError("harmonic parameterization is singular")
    return uv, boundary, boundary_s


def _triangulated_quads(F: np.ndarray) -> np.ndarray:
    return np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]).astype(np.intp)


def _map_inside_uv_mesh(query: np.ndarray, uv: np.ndarray, V: np.ndarray,
                        triangles: np.ndarray) -> np.ndarray:
    """Piecewise-linear UV-to-surface map over the mesh's own triangles."""
    a = uv[triangles[:, 0]]
    b = uv[triangles[:, 1]]
    c = uv[triangles[:, 2]]
    v0, v1 = b - a, c - a
    det = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    usable = np.abs(det) > 1e-14
    result = np.empty((len(query), 3), dtype=float)
    for qi, point in enumerate(query):
        v2 = point - a
        wa = np.full(len(triangles), -np.inf)
        wb = np.full(len(triangles), -np.inf)
        wa[usable] = ((v2[usable, 0] * v1[usable, 1]
                       - v1[usable, 0] * v2[usable, 1]) / det[usable])
        wb[usable] = ((v0[usable, 0] * v2[usable, 1]
                       - v2[usable, 0] * v0[usable, 1]) / det[usable])
        inside = np.flatnonzero(
            usable & (wa >= -1e-9) & (wb >= -1e-9) & (wa + wb <= 1.0 + 1e-9))
        if not len(inside):
            raise ValueError("rotated UV point left the parameterized mesh")
        tri = int(inside[0])
        result[qi] = ((1.0 - wa[tri] - wb[tri]) * V[triangles[tri, 0]]
                      + wa[tri] * V[triangles[tri, 1]]
                      + wb[tri] * V[triangles[tri, 2]])
    return result


def _sample_closed_polyline(points: np.ndarray, query: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)
    cumulative = np.r_[0.0, np.cumsum(lengths)]
    total = cumulative[-1]
    distance = np.mod(query, 1.0) * total
    segment = np.searchsorted(cumulative, distance, side="right") - 1
    segment = np.clip(segment, 0, len(points) - 1)
    local = (distance - cumulative[segment]) / np.maximum(lengths[segment], 1e-15)
    return ((1.0 - local[:, None]) * points[segment]
            + local[:, None] * points[(segment + 1) % len(points)])


def rotate_grid_on_surface(mesh: QuadMesh, angle_deg: float,
                           parameterization=None) -> QuadMesh:
    """Rotate a grid in harmonic UV and map it back to its reference surface.

    Boundary points move by the same normalized arc-length phase along the
    original perimeter. Interior points use the piecewise-linear surface map.
    At zero degrees the original geometry is returned exactly.
    """
    if abs(float(angle_deg)) < 1e-14:
        return QuadMesh(mesh.V.copy(), mesh.F.copy(), mesh.boundary.copy(),
                        mesh.feature.copy(), mesh.edges.copy())
    uv, boundary, boundary_s = (parameterization
                                if parameterization is not None
                                else harmonic_disk_parameterization(mesh))
    theta = np.deg2rad(float(angle_deg))
    rotation = np.array([[np.cos(theta), -np.sin(theta)],
                         [np.sin(theta), np.cos(theta)]])
    rotated_uv = uv @ rotation.T
    boundary_set = set(map(int, boundary))
    interior = np.asarray([i for i in range(mesh.n_vertices())
                           if i not in boundary_set], dtype=np.intp)
    V = np.empty_like(mesh.V, dtype=float)
    triangles = _triangulated_quads(mesh.F)
    V[interior] = _map_inside_uv_mesh(rotated_uv[interior], uv, mesh.V, triangles)
    V[boundary] = _sample_closed_polyline(
        mesh.V[boundary], boundary_s + angle_deg / 360.0)
    return QuadMesh(V, mesh.F.copy(), boundary.copy(), mesh.feature.copy(),
                    mesh.edges.copy())


def fairness_measure(mesh: QuadMesh) -> float:
    """Dimensionless mean umbrella-Laplacian magnitude for interior vertices."""
    neighbors = [[] for _ in range(mesh.n_vertices())]
    for a, b in mesh.edges:
        neighbors[int(a)].append(int(b))
        neighbors[int(b)].append(int(a))
    boundary = set(map(int, mesh.boundary))
    residual = [np.linalg.norm(mesh.V[i] - mesh.V[neighbors[i]].mean(axis=0))
                for i in range(mesh.n_vertices()) if i not in boundary and neighbors[i]]
    edge_lengths = np.linalg.norm(
        mesh.V[mesh.edges[:, 0]] - mesh.V[mesh.edges[:, 1]], axis=1)
    return float(np.mean(residual) / max(float(np.mean(edge_lengths)), 1e-15))


def _score_mesh(solved: QuadMesh, target_surface: MeshSurface,
                config: PatternSearchConfig, limits: BuildLimits,
                section: Section, extra: dict) -> dict:
    quality = panel_quality(solved.V, solved.F, limits)
    envelope_mm = envelope_error(solved.V, target_surface) * 1000.0
    lengths = np.linalg.norm(
        solved.V[solved.edges[:, 0]] - solved.V[solved.edges[:, 1]], axis=1)
    frame = FrameModel(solved.V, solved.edges, section)
    load = frame.area_load(config.area_load_pa) + frame.self_weight_load()
    try:
        statics = frame.solve(solved.boundary, load, fix_rotations=False)
        static_metrics = {
            "strain_energy_J": float(statics.strain_energy),
            "max_deflection_mm": float(statics.max_displacement * 1000.0),
            "mass_kg": float(statics.total_mass),
            "statics_ok": True,
        }
    except (RuntimeError, ValueError):
        static_metrics = {
            "strain_energy_J": float("inf"),
            "max_deflection_mm": float("inf"),
            "mass_kg": float(frame.total_mass()),
            "statics_ok": False,
        }
    metrics = quality.as_dict()
    metrics.update(
        buildable_fraction=float(np.mean(quality.buildable)),
        envelope_mm_mean=float(np.mean(envelope_mm)),
        envelope_mm_p95=float(np.percentile(envelope_mm, 95)),
        envelope_mm_max=float(np.max(envelope_mm)),
        edge_length_cv=float(np.std(lengths) / max(float(np.mean(lengths)), 1e-15)),
        fairness=float(fairness_measure(solved)),
        **static_metrics,
        **extra,
    )
    return metrics


BOUNDARY_MODES = ("glide", "fixed", "free")


def planarize_mesh(seed_mesh: QuadMesh, target_surface: MeshSurface,
                   boundary_segments: np.ndarray, edge_target_weight: float,
                   config: PatternSearchConfig, boundary_mode: str = "glide",
                   record_iterates: bool = False):
    """Run the guided projection on one oriented mesh. Returns
    `(solver, V)`: the solver's `history` (and, if requested, `iterates`)
    describe the run, and `V` is the final vertex array.

    `boundary_mode` is the GEOMETRIC constraint on boundary vertices during
    planarization -- `glide` along the original outline, `fixed` in place, or
    `free` -- and is unrelated to structural supports."""
    if boundary_mode not in BOUNDARY_MODES:
        raise ValueError(f"boundary_mode must be one of {BOUNDARY_MODES}, got {boundary_mode!r}")
    gp_config = GPConfig(
        max_iters=config.planarize_iters,
        w_proximity=config.proximity_weight,
        eps_fair=config.fairness_weight,
        w_edge_length=1.0,
        w_edge_target=float(edge_target_weight),
        w_boundary=1.0 if boundary_mode == "glide" else 0.0,
    )
    solver = GuidedProjection(
        seed_mesh, target_surface, gp_config,
        boundary_segments=boundary_segments if boundary_mode == "glide" else None,
        fixed=seed_mesh.boundary if boundary_mode == "fixed" else None)
    V = solver.solve(seed_mesh.V, record_iterates=record_iterates)
    return solver, V


def evaluate_pattern_candidate(candidate_id: str, seed_mesh: QuadMesh,
                               target_surface: MeshSurface,
                               boundary_segments: np.ndarray,
                               angle_deg: float, edge_target_weight: float,
                               config: PatternSearchConfig,
                               limits: BuildLimits = BuildLimits(),
                               section: Section = Section()) -> PatternCandidate:
    """Planarize and score one already-oriented mesh candidate."""
    started = time.perf_counter()
    solver, V = planarize_mesh(seed_mesh, target_surface, boundary_segments,
                               edge_target_weight, config, boundary_mode="glide")
    solved = QuadMesh(V, seed_mesh.F, seed_mesh.boundary,
                      seed_mesh.feature, seed_mesh.edges)
    metrics = _score_mesh(
        solved, target_surface, config, limits, section, dict(
        guided_planarity_residual=float(solver.history[-1].max_planarity),
        iterations=len(solver.history),
        elapsed_s=float(time.perf_counter() - started),
        ))
    return PatternCandidate(candidate_id, float(angle_deg),
                            float(edge_target_weight), V, solved.F.copy(), metrics)


def mark_pareto(candidates: Sequence[PatternCandidate]) -> np.ndarray:
    """Mark the fabrication/envelope/regularity/statics Pareto front."""
    objectives = np.asarray([
        [c.metrics["rms_mm_mean"], c.metrics["envelope_mm_p95"],
         c.metrics["edge_length_cv"], c.metrics["strain_energy_J"]]
        for c in candidates
    ], dtype=float)
    finite = np.isfinite(objectives).all(axis=1)
    mask = np.zeros(len(candidates), dtype=bool)
    if finite.any():
        mask[finite] = is_pareto_efficient(objectives[finite])
    for candidate, on_front in zip(candidates, mask):
        candidate.pareto = bool(on_front)
    return mask


def explore_orientations(mesh: QuadMesh, target_surface: MeshSurface,
                         config: PatternSearchConfig = PatternSearchConfig(),
                         limits: BuildLimits = BuildLimits()) -> list[PatternCandidate]:
    """Generate, planarize, score and Pareto-rank all configured variants."""
    parameterization = harmonic_disk_parameterization(mesh)
    boundary_edges = boundary_loop_edges(mesh.F)
    boundary_segments = np.stack(
        [mesh.V[boundary_edges[:, 0]], mesh.V[boundary_edges[:, 1]]], axis=1)
    started = time.perf_counter()
    baseline_metrics = _score_mesh(
        mesh, target_surface, config, limits, Section(), dict(
            guided_planarity_residual=None, iterations=0,
            elapsed_s=float(time.perf_counter() - started)))
    candidates = [PatternCandidate(
        "design_intent", 0.0, 0.0, mesh.V.copy(), mesh.F.copy(), baseline_metrics)]
    for angle in config.angles_deg:
        oriented = rotate_grid_on_surface(mesh, angle, parameterization)
        for edge_weight in config.edge_target_weights:
            candidate_id = f"uv_{angle:+g}_edge_{edge_weight:g}".replace(".", "p")
            candidates.append(evaluate_pattern_candidate(
                candidate_id, oriented, target_surface, boundary_segments,
                angle, edge_weight, config, limits))
    mark_pareto(candidates)
    return candidates
