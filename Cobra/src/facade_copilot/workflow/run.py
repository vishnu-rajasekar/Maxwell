"""`run_workflow`: the one call every frontend makes.

Baseline (the supplied design, scored as designed) plus a bounded set of
alternatives built only from existing algorithms:

    orientation  rotate_grid_on_surface (only when an angle is nonzero)
    geometry     pattern_explorer.planarize_mesh, in the chosen boundary mode
    bracing      every geometry scored with diagonals retained and/or removed

Each candidate is scored on its own geometry. Recommendation is gated on the
declared feasibility criteria; a search with no feasible candidate returns
outcome "no_feasible_candidate", which is a normal result.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

from ..pattern_explorer import (PatternSearchConfig, harmonic_disk_parameterization,
                                planarize_mesh, rotate_grid_on_surface)
from ..planarize.surface_geometry import MeshSurface, QuadMesh
from ..rhino_io import boundary_loop_edges
from .evaluate import (blocking_text, deviation_report, fabrication_report, feasibility,
                       geometric_validity, members_for, resolve_supports,
                       structural_report)
from .geometry import DesignGeometry
from .inputs import WorkflowInputs, unit_scale_to_m


@dataclass
class Candidate:
    candidate_id: str
    kind: str                      # "baseline" | "alternative"
    boundary_mode: Optional[str]
    edge_target_weight: Optional[float]
    angle_deg: float
    bracing: str
    V_model: np.ndarray
    members: np.ndarray
    member_roles: List[str]
    fabrication: dict
    geometry: dict
    structure: dict
    deviation: dict
    gates: dict
    retention: dict = field(default_factory=dict)
    runtime_s: float = 0.0

    @property
    def feasible(self) -> bool:
        return self.gates["feasible"]

    def planarity(self, F) -> dict:
        """Independent numerical-planarity metric (EXPLORE_CONTRACT.md §1) on
        the candidate's model-unit geometry; the normalized residual is
        unit-free."""
        from ..planarity import planarity_residuals
        return planarity_residuals(self.V_model, F)

    def summary(self) -> dict:
        s = self.structure
        return dict(
            candidate_id=self.candidate_id, kind=self.kind, boundary_mode=self.boundary_mode,
            edge_target_weight=self.edge_target_weight, angle_deg=self.angle_deg,
            bracing=self.bracing, feasible=self.feasible, failures=self.gates["failures"],
            unassessed=self.gates["unassessed"], blocking=blocking_text(self.gates),
            gates=self.gates["gates"],
            panels_passing=self.fabrication["n_pass"], panels_total=self.fabrication["n_panels"],
            panel_failures_by_check=self.fabrication["n_fail_by_check"],
            flatness_metric_mean=float(np.nanmean(np.where(np.isfinite(self.fabrication["flatness_value"]),
                                                           self.fabrication["flatness_value"], np.nan))),
            rms_mm_mean=float(self.fabrication["rms_mm"].mean()),
            rms_mm_max=float(self.fabrication["rms_mm"].max()),
            geometry_invalid_panels=self.geometry["n_invalid"],
            structural_status=s["status"], max_deflection_mm=s.get("max_deflection_mm"),
            strain_energy_J=s.get("strain_energy_J"), max_axial_kN=s.get("max_axial_kN"),
            mass_kg=s["mass_kg"], n_members=s["n_members"],
            truss_mechanisms=s.get("truss_mechanisms"),
            equilibrium_residual_kN=s.get("equilibrium_residual_kN"),
            **{f"deviation_{k}": v for k, v in self.deviation.items()},
            retention=self.retention, runtime_s=round(self.runtime_s, 3))


@dataclass
class WorkflowResult:
    inputs: WorkflowInputs
    design: DesignGeometry
    candidates: List[Candidate]
    outcome: str                   # "recommended" | "no_feasible_candidate" | "limits_not_declared"
    recommended: Optional[str]
    best_partial: Optional[str]
    notes: List[str]
    runtime_s: float

    def candidate(self, cid: str) -> Candidate:
        return next(c for c in self.candidates if c.candidate_id == cid)

    def summary(self) -> dict:
        return dict(
            outcome=self.outcome,
            outcome_text=OUTCOME_TEXT[self.outcome] + (self.recommended or ""),
            recommended=self.recommended,
            best_partial=self.best_partial,
            best_partial_note=("Most panels passing among geometry-valid, solve-ok candidates. "
                               "NOT recommended: it fails at least one gate or a deviation "
                               "limit was not declared.")
                              if self.best_partial else None,
            recommendation_rule=("among feasible candidates: smallest max surface deviation, "
                                 "then smallest max deflection"),
            reference_surface=self.design.recovery.get("reference"),
            notes=self.notes, runtime_s=round(self.runtime_s, 2),
            candidates=[dict(c.summary(), planarity_norm_max=c.planarity(self.design.F)["norm_max"],
                             planarity_abs_max_mm=float(c.fabrication["max_distance_mm"].max()))
                        for c in self.candidates])


OUTCOME_TEXT = {
    "recommended": "Recommended candidate: ",
    "no_feasible_candidate": "No feasible candidate was found within this bounded search.",
    "limits_not_declared": ("No candidate can be recommended: surface/boundary deviation limits "
                            "were not declared (deviation.max_surface_mm, deviation.max_boundary_mm), "
                            "so departure from the design was not checked."),
}


def outcome_of(candidates, recommended) -> str:
    """`limits_not_declared` when nothing is feasible but some candidate fails no
    assessed gate -- only the missing deviation limits stand in its way."""
    if recommended:
        return "recommended"
    if any(not c.gates["failures"] and c.gates["unassessed"] for c in candidates):
        return "limits_not_declared"
    return "no_feasible_candidate"


def _boundary_segments(V, F):
    be = boundary_loop_edges(F)
    return np.stack([V[be[:, 0]], V[be[:, 1]]], axis=1)


def _qualifies(V_m, F, V0_m, limits) -> bool:
    if not np.isfinite(V_m).all():
        return False
    return (geometric_validity(V_m, F, V0_m)["all_valid"]
            and fabrication_report(V_m, F, limits)["n_pass"] == len(F))


def select(candidates):
    """Recommendation rule, fixed in INCREMENT_03_DEMO.md.

    Only candidates passing every declared gate are eligible; among them the
    smallest max surface deviation wins, then the smallest max deflection.
    Scores of a failing candidate are never consulted for the recommendation,
    however favourable. If nothing is feasible, `best_partial` names the
    geometry-valid, solve-ok candidate with the most passing panels -- a
    diagnostic, never a recommendation."""
    feasible = [c for c in candidates if c.feasible]
    if feasible:
        best = min(feasible, key=lambda c: (c.deviation["surface_mm_max"],
                                            c.structure["max_deflection_mm"]))
        return best.candidate_id, None
    partial = [c for c in candidates if c.geometry["all_valid"] and c.structure["status"] == "ok"
               and np.isfinite(c.deviation["surface_mm_max"])]
    if not partial:
        return None, None
    best = max(partial, key=lambda c: (c.fabrication["n_pass"], -c.deviation["surface_mm_max"]))
    return None, best.candidate_id


def run_workflow(design: DesignGeometry, inputs: WorkflowInputs) -> WorkflowResult:
    t_start = time.perf_counter()
    inputs.validate()
    # inputs.units is authoritative; frontends set it from the model (source
    # "file") or from the user, and it is recorded with the result
    scale = unit_scale_to_m(inputs.units)
    V0_m = design.V * scale
    F = design.F
    mesh0 = design.quad_mesh(scale)
    surface = MeshSurface(design.target_V * scale, design.target_T)
    segs0 = _boundary_segments(V0_m, F)
    supports = resolve_supports(inputs.structure.supports, design.V, design.boundary)
    s = inputs.search
    cfg = PatternSearchConfig(planarize_iters=s.planarize_iters, proximity_weight=s.proximity_weight,
                              fairness_weight=s.fairness_weight,
                              area_load_pa=inputs.structure.area_load_pa)
    notes = []
    if len(design.diagonals) == 0:
        notes.append("No bracing diagonals were supplied; 'retain' and 'remove' are identical.")

    def score(cid, kind, mode, weight, angle, bracing, V_m, retention, t0):
        M, roles = members_for(design.edges, design.diagonals, bracing)
        geo = geometric_validity(V_m, F, V0_m)
        fab = fabrication_report(V_m, F, inputs.fabrication)
        st = structural_report(V_m, M, inputs.structure, supports)
        dev = deviation_report(V_m, V0_m, design.boundary, segs0, surface)
        gates = feasibility(geo, fab, st, dev, inputs.structure, inputs.deviation)
        return Candidate(cid, kind, mode, weight, angle, bracing, V_m / scale, M, roles,
                         fab, geo, st, dev, gates, retention, time.perf_counter() - t0)

    candidates: List[Candidate] = []
    for bracing in s.bracing:
        t0 = time.perf_counter()
        cid = "baseline" if bracing == "retain" else "baseline_unbraced"
        candidates.append(score(cid, "baseline", None, None, 0.0, bracing, V0_m.copy(),
                                dict(policy="none (supplied geometry)"), t0))

    parameterization = None
    for angle in s.angles_deg:
        if abs(angle) > 1e-12 and parameterization is None:
            parameterization = harmonic_disk_parameterization(mesh0)
        oriented = rotate_grid_on_surface(mesh0, angle, parameterization)
        for mode in s.boundary_modes:
            for weight in s.edge_target_weights:
                t0 = time.perf_counter()
                solver, V_term = planarize_mesh(oriented, surface, segs0, weight, cfg,
                                                boundary_mode=mode, record_iterates=True)
                iterates = solver.iterates
                qualifying = [k for k, Vk in enumerate(iterates)
                              if _qualifies(Vk, F, V0_m, inputs.fabrication)]
                if s.retention == "first_qualifying" and qualifying:
                    k_used, policy = qualifying[0], "first qualifying iterate retained"
                else:
                    k_used = len(iterates) - 1
                    policy = ("terminal iterate (no iterate qualified)" if s.retention == "first_qualifying"
                              else "terminal iterate (retention off)")
                retention = dict(policy=policy, iteration_used=int(k_used),
                                 n_iterates=len(iterates), n_qualifying=len(qualifying),
                                 first_qualifying=(qualifying[0] if qualifying else None),
                                 solver_reported_planarity=float(solver.history[-1].max_planarity))
                V_used = iterates[k_used]
                t_geo = time.perf_counter() - t0
                for bracing in s.bracing:
                    base = f"a{angle:+g}_{mode}_w{weight:g}".replace(".", "p")
                    cid = base if bracing == "retain" else base + "_unbraced"
                    cand = score(cid, "alternative", mode, float(weight), float(angle),
                                 bracing, V_used, retention, time.perf_counter())
                    cand.runtime_s += t_geo        # share of the planarization it reuses
                    candidates.append(cand)

    recommended, best_partial = select(candidates)
    ref = design.recovery.get("reference", {})
    if ref.get("source", "").startswith("design mesh"):
        notes.append("Reference surface: the design mesh itself (no separate reference mesh was "
                     "supplied), so the baseline's surface deviation is zero by construction.")
    else:
        # a supplied reference far from the design is almost certainly a units or
        # selection mistake; report it rather than silently scoring against it
        span = float(np.linalg.norm(design.V.max(axis=0) - design.V.min(axis=0)))
        base_dev = candidates[0].deviation["surface_mm_max"] / 1000.0 / scale if candidates else 0.0
        if span > 0 and base_dev > 0.1 * span:
            notes.append(f"WARNING: the supplied reference mesh is far from the design "
                         f"(baseline max deviation {base_dev:.4g} model units, over 10% of the design "
                         f"extent). Check its units and that the right mesh was supplied.")
    if inputs.structure.max_deflection_mm is None:
        notes.append("No structural acceptance limit supplied: structural response is reported, "
                     "structural feasibility is not assessed or claimed.")
    if inputs.deviation.max_surface_mm is None or inputs.deviation.max_boundary_mm is None:
        notes.append("Deviation limits not declared: surface/boundary departure is reported but not "
                     "checked, so no candidate is recommended.")
    return WorkflowResult(inputs, design, candidates, outcome_of(candidates, recommended),
                          recommended, best_partial, notes, time.perf_counter() - t_start)
