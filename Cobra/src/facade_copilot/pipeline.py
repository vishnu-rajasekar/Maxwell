"""
The dynamic workflow itself: topology -> densify -> smooth -> form-find ->
planarize -> metrics, as one callable function returning a JSON-serializable
result. This is the single function every frontend (Rhino/GH via Hops, web
via the FastAPI service, or a bare CLI/test) calls -- see:
  - src/facade_copilot/service/api.py  (web/HTTP frontend)
  - hops/component.py                  (Grasshopper frontend)
  - scripts/run_pipeline_demo.py       (CLI / smoke-test frontend)

Keeping this function frontend-agnostic (plain numpy/dataclasses in and out,
no Rhino or web types) is what makes "plug into GH, or web, or standalone"
possible without duplicating pipeline logic per frontend.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Optional
import numpy as np

from .topology import CoarseQuadTopology, seed_from_grid
from .densify_smooth import densify, laplacian_smooth
from .form_find import form_find_fdm, load_path
from .metrics import compute_candidate_metrics, CandidateMetrics
from .planarize.solver import GuidedProjectionSolver, SolverConfig
from .planarize.constraints import build_constraints
from .planarize.surface_geometry import QuadMesh, saddle_surface, dome_surface


@dataclass
class PipelineConfig:
    surface_name: str = "saddle"          # "saddle" | "dome" (swap for a real Brep/mesh surface later)
    coarse_nu: int = 5
    coarse_nv: int = 5
    densify_subdivisions: int = 1
    smooth_iterations: int = 5
    form_density: float = 1.0
    planarize_max_iters: int = 900
    planarize_weights: Optional[dict] = None


@dataclass
class PipelineResult:
    vertices: list           # list[list[float]] -- JSON-friendly
    faces: list               # list[list[int]]
    metrics: CandidateMetrics
    stage_timings_s: dict
    config: PipelineConfig


def _get_surface(name: str):
    if name == "saddle":
        return saddle_surface()
    if name == "dome":
        return dome_surface()
    raise ValueError(f"Unknown surface_name '{name}'. Supply a real surface object directly "
                      f"to run_pipeline(..., surface=<ParametricSurface>) instead for non-test cases.")


def run_pipeline(config: PipelineConfig = PipelineConfig(), surface=None,
                  topology: Optional[CoarseQuadTopology] = None) -> PipelineResult:
    """Run the full dynamic workflow once, for one topology candidate.

    surface: pass a real ParametricSurface (or, once implemented, a
    NURBS/mesh-backed surface with the same .project()/.eval() interface)
    to bypass the built-in test surfaces.
    topology: pass a CoarseQuadTopology (e.g. from topology.enumerate_topology_variants)
    to bypass the default grid seed -- this is the hook the Day-1/2
    enumeration loop and the eventual ML surrogate both call through.
    """
    import time
    timings = {}
    surface = surface or _get_surface(config.surface_name)

    t0 = time.time()
    topo = topology or seed_from_grid(surface, nu=config.coarse_nu, nv=config.coarse_nv)
    timings["topology"] = time.time() - t0

    t0 = time.time()
    fine = densify(topo, subdivisions=config.densify_subdivisions)
    timings["densify"] = time.time() - t0

    t0 = time.time()
    smoothed = laplacian_smooth(fine, iterations=config.smooth_iterations)
    timings["smooth"] = time.time() - t0

    t0 = time.time()
    form_found = form_find_fdm(smoothed, force_density=config.form_density)
    timings["form_find"] = time.time() - t0

    # Computed on the pre-planarization equilibrium mesh -- the geometry the
    # FDM system actually solved on -- not the post-planarization result,
    # so this reflects the real equilibrium force field rather than the
    # same force density reapplied to flattened geometry.
    structural_load_path = load_path(form_found, force_density=config.form_density)

    t0 = time.time()
    weights = config.planarize_weights or dict(
        planarity=1.0, proximity=0.15, fairness=0.005,
        edge_length=0.005, aspect_ratio=0.005, boundary=5.0, feature=10.0,
    )

    def planarity_schedule(it, w0=weights["planarity"]):
        t = min(1.0, it / 300.0)
        return w0 + t * 150.0

    solver_config = SolverConfig(
        max_iters=config.planarize_max_iters, tol_planarity=1e-7, tol_step=1e-11,
        weight_schedule={"planarity": planarity_schedule}, verbose=False,
    )
    constraints = build_constraints(form_found, surface, weights)
    solver = GuidedProjectionSolver(form_found, surface, constraints, solver_config)
    V_final = solver.solve(form_found.V.copy())
    planarized = QuadMesh(V=V_final, F=form_found.F, boundary=form_found.boundary,
                           feature=form_found.feature, edges=form_found.edges)
    timings["planarize"] = time.time() - t0

    t0 = time.time()
    metrics = compute_candidate_metrics(
        planarized, surface, load_path=structural_load_path,
        planarizer_converged=solver.converged(), planarizer_iterations=len(solver.history),
    )
    timings["metrics"] = time.time() - t0

    return PipelineResult(
        vertices=planarized.V.tolist(),
        faces=planarized.F.tolist(),
        metrics=metrics,
        stage_timings_s=timings,
        config=config,
    )


def result_to_json_dict(result: PipelineResult) -> dict:
    """Frontend-agnostic serialization -- what the HTTP API returns and
    what a Hops/Grasshopper component or a browser client consumes."""
    d = asdict(result)
    return d
