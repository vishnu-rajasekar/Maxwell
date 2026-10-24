"""Supplied-grid comparison workflow (Increment 03, application demo).

One frontend-agnostic call -- `run_workflow(design, inputs)` -- used by the
CLI (`scripts/run_demo.py`) and the Hops adapter (`hops/component.py`).
"""
from .inputs import (DeviationLimits, FabricationLimits, SearchSpec, StructuralInputs,
                     SupportSpec, WorkflowInputs, apply_overrides, demo_preset,
                     unit_scale_to_m)
from .geometry import DesignGeometry, from_3dm, from_arrays, from_rhino3dm_mesh
from .run import Candidate, WorkflowResult, run_workflow

__all__ = ["DeviationLimits", "FabricationLimits", "SearchSpec", "StructuralInputs",
           "SupportSpec", "WorkflowInputs", "apply_overrides", "demo_preset",
           "unit_scale_to_m", "DesignGeometry", "from_3dm", "from_arrays",
           "from_rhino3dm_mesh", "Candidate", "WorkflowResult", "run_workflow"]
