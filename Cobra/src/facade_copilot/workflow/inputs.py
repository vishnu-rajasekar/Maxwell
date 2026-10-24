"""Explicit, recorded workflow inputs.

Every assumption the comparison depends on is a field here -- units,
fabrication limits, section and material, loads, supports and restraints,
bracing policy, geometric boundary mode and the search bound -- and every
result carries a copy, with the SOURCE of each value: `assumed` for a
demonstration preset, `user` for an override, `file` for a value read from
the model. Nothing is silently defaulted inside the computation.
"""
from __future__ import annotations

import copy
import dataclasses
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from typing import Dict, Optional, Sequence, Tuple

from ..statics import Section

UNIT_TO_M = {
    "mm": 1e-3, "millimeters": 1e-3, "millimetres": 1e-3,
    "cm": 1e-2, "centimeters": 1e-2, "centimetres": 1e-2,
    "m": 1.0, "meters": 1.0, "metres": 1.0,
    "in": 0.0254, "inches": 0.0254,
    "ft": 0.3048, "feet": 0.3048,
}


def unit_scale_to_m(units: str) -> float:
    key = str(units).strip().lower()
    if key not in UNIT_TO_M:
        raise ValueError(f"unknown length unit {units!r}; use one of mm, cm, m, in, ft")
    return UNIT_TO_M[key]


FLATNESS_METRICS = ("rms", "max_distance", "cold_bend")


@dataclass
class FabricationLimits:
    """Per-panel fabrication limits. All lengths in millimetres.

    flatness_metric:
      * ``rms`` -- RMS distance of the corners to the best-fit plane;
      * ``max_distance`` -- maximum corner distance to the best-fit plane;
      * ``cold_bend`` -- corner warp (each corner to the plane of the other
        three) at most panel diagonal / ``cold_bend_divisor``. A screening
        proxy only; cold-bend capacity is system-specific.
    """
    flatness_metric: str = "rms"
    max_flatness_mm: float = 10.0
    cold_bend_divisor: float = 52.0
    max_aspect: float = 3.0
    min_edge_mm: float = 750.0
    max_edge_mm: Optional[float] = None
    require_convex: bool = True

    def validate(self):
        if self.flatness_metric not in FLATNESS_METRICS:
            raise ValueError(f"flatness_metric must be one of {FLATNESS_METRICS}")


@dataclass
class SupportSpec:
    """Which nodes are structurally supported, and how.

    kind:
      * ``boundary`` -- every boundary vertex of the supplied grid;
      * ``indices`` -- explicit vertex indices;
      * ``points`` -- points in model units, each matched to the nearest
        vertex within ``tolerance`` (model units); an unmatched point is an
        error, not a silent drop.
    restraint: ``pinned`` (translations held) or ``fixed`` (all six DOF).

    Structural supports are independent of the geometric boundary mode used
    during planarization.
    """
    kind: str = "boundary"
    indices: Tuple[int, ...] = ()
    points: Tuple[Tuple[float, float, float], ...] = ()
    tolerance: float = 1.0
    restraint: str = "pinned"

    def validate(self):
        if self.kind not in ("boundary", "indices", "points"):
            raise ValueError("support kind must be boundary, indices or points")
        if self.restraint not in ("pinned", "fixed"):
            raise ValueError("restraint must be pinned or fixed")


@dataclass
class StructuralInputs:
    section: Section = field(default_factory=Section)
    material: str = "steel (E 210 GPa, density 7850 kg/m3)"
    section_name: str = "CHS ~139.7x8 equivalent"
    area_load_pa: float = 1500.0
    self_weight: bool = True
    supports: SupportSpec = field(default_factory=SupportSpec)
    # optional acceptance limit; without it structural feasibility is NOT
    # assessed -- response is reported, no pass/fail is claimed
    max_deflection_mm: Optional[float] = None


@dataclass
class DeviationLimits:
    """Optional limits on departure from the design intent, in mm."""
    max_surface_mm: Optional[float] = None
    max_boundary_mm: Optional[float] = None


BOUNDARY_MODES = ("glide", "fixed", "free")
BRACING_OPTIONS = ("retain", "remove")


@dataclass
class SearchSpec:
    """The bounded alternative set: boundary modes x edge-target weights x UV
    angles, each scored under every bracing option, plus the baseline."""
    boundary_modes: Tuple[str, ...] = ("glide", "fixed")
    edge_target_weights: Tuple[float, ...] = (1.0,)
    angles_deg: Tuple[float, ...] = (0.0,)
    bracing: Tuple[str, ...] = ("retain", "remove")
    planarize_iters: int = 25
    proximity_weight: float = 0.5
    fairness_weight: float = 0.5
    retention: str = "first_qualifying"     # or "terminal"
    max_candidates: int = 24

    def n_candidates(self) -> int:
        geo = len(self.boundary_modes) * len(self.edge_target_weights) * len(self.angles_deg)
        return (geo + 1) * len(self.bracing)

    def validate(self):
        bad = [m for m in self.boundary_modes if m not in BOUNDARY_MODES]
        if bad:
            raise ValueError(f"unknown boundary modes {bad}; use {BOUNDARY_MODES}")
        bad = [b for b in self.bracing if b not in BRACING_OPTIONS]
        if bad:
            raise ValueError(f"unknown bracing options {bad}; use {BRACING_OPTIONS}")
        if self.retention not in ("first_qualifying", "terminal"):
            raise ValueError("retention must be first_qualifying or terminal")
        if self.n_candidates() > self.max_candidates:
            raise ValueError(f"search would produce {self.n_candidates()} candidates, "
                             f"above max_candidates={self.max_candidates}")


@dataclass
class WorkflowInputs:
    units: str = "mm"
    fabrication: FabricationLimits = field(default_factory=FabricationLimits)
    structure: StructuralInputs = field(default_factory=StructuralInputs)
    deviation: DeviationLimits = field(default_factory=DeviationLimits)
    search: SearchSpec = field(default_factory=SearchSpec)
    # dotted field path -> "assumed" | "user" | "file"
    sources: Dict[str, str] = field(default_factory=dict)
    preset: str = ""

    def validate(self):
        unit_scale_to_m(self.units)
        self.fabrication.validate()
        self.structure.supports.validate()
        self.search.validate()
        return self

    def to_dict(self) -> dict:
        d = asdict(self)
        d["assumed_fields"] = sorted(k for k, v in self.sources.items() if v == "assumed")
        return d


def _leaf_paths(obj, prefix=""):
    for f in fields(obj):
        value = getattr(obj, f.name)
        path = f"{prefix}{f.name}"
        if f.name in ("sources", "preset"):
            continue
        if is_dataclass(value):
            yield from _leaf_paths(value, path + ".")
        else:
            yield path


def demo_preset() -> WorkflowInputs:
    """Demonstration preset. EVERY value is an assumption, labelled as such:
    fabrication limits are the repository's BuildLimits defaults, the section
    and loads are the placeholders used in the Task 4a study, and supports are
    all boundary vertices pinned. None of these are project values."""
    inputs = WorkflowInputs(preset="demo_assumed")
    inputs.sources = {p: "assumed" for p in _leaf_paths(inputs)}
    return inputs


def _with_field(obj, name, value):
    """Set `name` on `obj`, returning the (possibly new) object. Frozen
    dataclasses such as Section are rebuilt with dataclasses.replace."""
    params = getattr(obj, "__dataclass_params__", None)
    if params is not None and params.frozen:
        return dataclasses.replace(obj, **{name: value})
    setattr(obj, name, value)
    return obj


def _set_path(obj, path, value):
    parts = path.split(".")
    if len(parts) == 1:
        current = getattr(obj, parts[0])
        if isinstance(current, tuple) and isinstance(value, list):
            value = tuple(tuple(v) if isinstance(v, list) else v for v in value)
        return _with_field(obj, parts[0], value)
    child = _set_path(getattr(obj, parts[0]), ".".join(parts[1:]), value)
    return _with_field(obj, parts[0], child)


def apply_overrides(inputs: WorkflowInputs, overrides: Optional[dict],
                    source: str = "user") -> WorkflowInputs:
    """Return a copy with dotted-path or nested overrides applied, recording
    each overridden leaf's source. Unknown fields are an error."""
    out = copy.deepcopy(inputs)
    if not overrides:
        return out

    def walk(d, prefix=""):
        for k, v in d.items():
            path = f"{prefix}{k}"
            target = out
            for part in path.split("."):
                if not hasattr(target, part):
                    raise KeyError(f"unknown input field {path!r}")
                target = getattr(target, part)
            if is_dataclass(target) and isinstance(v, dict):
                walk(v, path + ".")
            else:
                _set_path(out, path, v)
                out.sources[path] = source

    walk(overrides)
    return out.validate()
