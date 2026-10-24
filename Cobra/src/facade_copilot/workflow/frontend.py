"""What every interactive frontend shares (Hops, the Rhino Script Editor
tool, a future browser viewer): turn plain arrays into a study, run it once
per signature, export it under the isolated-study policy, and describe what
to bake. No Rhino types appear here, so this module is tested outside Rhino;
the RhinoCommon glue (rhino/cobra_rhino.py) only converts geometry and adds
objects to the document.
"""
from __future__ import annotations

import json
from typing import Optional, Sequence

import numpy as np

from .export import export_study, panel_id
from .geometry import from_arrays
from .inputs import apply_overrides, demo_preset
from .run import run_workflow
from .studies import StudyCache, study_signature

STUDIES = StudyCache(max_studies=8)

MODES = ("analyze", "explore")


def mode_overrides(mode: str) -> dict:
    """Analyze scores the supplied design only (both bracing options);
    Explore adds the bounded alternative search."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    return {"search": {"boundary_modes": []}} if mode == "analyze" else {}


def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def run_study(V, faces, diagonal_lines: Sequence = (), reference=None, units: str = "mm",
              support_points: Sequence = (), settings: Optional[str] = None, mode: str = "analyze",
              export_root: Optional[str] = None, source: str = "frontend", cache: StudyCache = None,
              compute: bool = True) -> dict:
    """Return {"status", "study_id", "signature", "result", "bundle", "bundle_action"}.
    `compute=False` only looks the study up (browsing)."""
    cache = STUDIES if cache is None else cache
    user = json.loads(settings) if settings and settings.strip() else {}
    full = _merge(user, mode_overrides(mode))      # Analyze never runs a search, whatever the settings
    pairs = [(tuple(map(float, a)), tuple(map(float, b))) for a, b in diagonal_lines]
    sig = study_signature(np.asarray(V, float), faces, [list(a) + list(b) for a, b in pairs], reference,
                          units, support_points, json.dumps(dict(mode=mode, settings=full), sort_keys=True))

    def _compute():
        design = from_arrays(V, faces, pairs, units=units, source=source, reference=reference)
        inputs = apply_overrides(demo_preset(), {"units": units}, source="file")
        if support_points is not None and len(support_points):
            inputs = apply_overrides(inputs, {"structure": {"supports": {
                "kind": "points", "points": [list(map(float, p)) for p in support_points]}}})
        if full:
            inputs = apply_overrides(inputs, full, source="user")
        return run_workflow(design, inputs)

    result = cache.get_or_compute(sig, _compute) if compute else cache.get(sig)
    if result is None:
        return dict(status="not_computed", study_id=sig[:16], signature=sig, result=None,
                    bundle=None, bundle_action="none")
    bundle, action = (None, "none")
    if export_root:
        path, action = export_study(result, export_root, sig)
        bundle = str(path)
    return dict(status="computed", study_id=sig[:16], signature=sig, result=result,
                bundle=bundle, bundle_action=action)


def bake_plan(result, study_id: str, candidate_ids: Optional[Sequence[str]] = None) -> list:
    """Plain description of what a frontend bakes, per candidate: layer paths,
    panel outlines as closed double-precision polylines (the planarity record;
    EXPLORE_CONTRACT.md §3), display meshes, members. Coordinates in model
    units, float64."""
    F = result.design.F
    want = set(candidate_ids) if candidate_ids else None
    plan = []
    for c in result.candidates:
        if want is not None and c.candidate_id not in want:
            continue
        root = f"Cobra::{study_id}::{c.candidate_id}"
        ok = np.asarray(c.fabrication["passed"], bool)
        pr = c.planarity(F)
        outlines = [dict(name=f"{panel_id(i)} | norm {pr['norm'][i]:.2e}", passed=bool(ok[i]),
                         points=[c.V_model[int(v)].tolist() for v in list(F[i]) + [F[i][0]]])
                    for i in range(len(F))]
        plan.append(dict(
            candidate_id=c.candidate_id, layer=root,
            layers=dict(passing=root + "::Panels passing", failing=root + "::Panels failing",
                        outlines=root + "::Panel outlines (exact)", members=root + "::Members",
                        diagonals=root + "::Diagonals"),
            vertices=c.V_model.tolist(), faces_passing=F[ok].tolist(), faces_failing=F[~ok].tolist(),
            outlines=outlines,
            members=[(c.V_model[a].tolist(), c.V_model[b].tolist(), role)
                     for (a, b), role in zip(c.members, c.member_roles)],
            planarity_norm_max=pr["norm_max"]))
    return plan
