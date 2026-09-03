from .surface_geometry import QuadMesh, ParametricSurface, build_grid_mesh, saddle_surface, dome_surface
from .solver import GuidedProjectionSolver, SolverConfig, face_planarity_error, envelope_error
from .guided_projection import GuidedProjection, GPConfig, GPRecord
from .constraints import build_constraints

__all__ = [
    "QuadMesh", "ParametricSurface", "build_grid_mesh", "saddle_surface", "dome_surface",
    "GuidedProjectionSolver", "SolverConfig", "face_planarity_error", "envelope_error",
    "GuidedProjection", "GPConfig", "GPRecord",
    "build_constraints",
]
