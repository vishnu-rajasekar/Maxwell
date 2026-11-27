"""Can the designer keep this quad grid? One verdict for a supplied grid under declared limits (Increment 15).

`assess_supplied_grid` keeps the supplied faces and vertex connections. It first checks the movement
obstruction (planarize/obstruction.py), then makes one capped attempt with the constrained solver
(planarize/constrained.py), and returns one of:

    repair_found     the solver returned a mesh that met every limit, and Cobra's own end checks agree
    ruled_out        a face alone proves no repair within the cap exists; the solver's attempt is reported
    no_repair_found  neither: the search ended without a qualifying mesh; whether one exists stays open
    contradiction    the obstruction holds but the solver claims a repair: a defect, never expected

Lengths are in the mesh's units. Cobra's own checks are not the benchmark's independent verification.
"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Callable, Optional

import numpy as np

from ..planarity import planarity_residuals, shape_state
from .constrained import ConstrainedConfig, initial_normals, solve_constrained
from .obstruction import movement_obstruction

STATUSES = ("repair_found", "ruled_out", "no_repair_found", "contradiction")
FIT_SUBDIVISIONS = 8


@dataclass
class GridLimits:
    move_max: float                 # largest corner movement from the supplied position
    departure_max: float            # largest panel-to-surface distance
    edge_min: float                 # shortest panel edge
    angle_min_deg: float = 20.0     # corner angles in [angle_min, 180 - angle_min]
    flat_eps: float = 1e-10         # largest corner distance to the best-fit plane / larger diagonal
    guard: float = 0.0              # numerical guard on the obstruction's strict inequality


@dataclass
class Assessment:
    status: str
    obstruction: dict
    V: np.ndarray                   # the repair, or the solver's returned mesh (its best attempt)
    best_feasible: Optional[np.ndarray]
    solver: dict
    checks: dict                    # Cobra's own end checks on V
    seconds: dict = field(default_factory=dict)
    limits: dict = field(default_factory=dict)


def _panel_samples(V, F, n=FIT_SUBDIVISIONS):
    """Barycentric samples of both triangles of each quad (split along corners 0-2), corners included."""
    w = np.array([(i / n, j / n, (n - i - j) / n) for i in range(n + 1) for j in range(n + 1 - i)])
    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    return np.einsum("sk,tkj->tsj", w, np.asarray(V, float)[T]).reshape(-1, 3)


def restore_fixed(V, V0, fixed_ids):
    """V with the fixed rows put back to the supplied coordinates' stored bits. The solver leaves fixed vertices out
    of its steps, but adding a zero step turns a -0.0 coordinate into +0.0; this undoes that wherever a grid leaves
    the solver (acceptance, checkpoints, results)."""
    if V is None or fixed_ids is None or not len(fixed_ids):
        return V
    V = np.array(V, dtype=float, copy=True)
    V[np.asarray(fixed_ids, np.intp)] = np.asarray(V0, float)[np.asarray(fixed_ids, np.intp)]
    return V


def fixed_unchanged(V, V0, fixed_ids):
    """Every fixed vertex bit-identical to the supplied one (so -0.0 and +0.0 differ)."""
    if fixed_ids is None or not len(fixed_ids):
        return True
    i = np.asarray(fixed_ids, np.intp)
    a = np.ascontiguousarray(np.asarray(V, float)[i]).view(np.uint64)
    b = np.ascontiguousarray(np.asarray(V0, float)[i]).view(np.uint64)
    return bool(np.array_equal(a, b))


def end_checks(V, F, V0, surface_project, limits: GridLimits, fixed_ids=None):
    """Cobra's own judgement of a finished mesh with the faces exactly as they will be exported: flatness,
    movement, panel-to-surface distance at the sample points above (one way only: panels to surface; it
    cannot see a region of the surface that no panel covers), panel shape against each panel's supplied
    winding, and winding on the surface's normal side. The benchmark's verdict needs the independent
    two-way check as well."""
    V, V0, F = np.asarray(V, float), np.asarray(V0, float), np.asarray(F, np.intp)
    flat = planarity_residuals(V, F)["norm_max"]
    move = float(np.linalg.norm(V - V0, axis=1).max())
    P = _panel_samples(V, F)
    T = surface_project(P)[0]
    fit = float(np.linalg.norm(P - T, axis=1).max())
    # each panel's own starting normal (its supplied winding side): a corner turning against it is a fold
    nref, _ = initial_normals(V0, F, surface_project(V0)[1][F].mean(axis=1))
    ok, reasons = shape_state(V, F, nref, limits.edge_min, limits.angle_min_deg)
    p = V[F]
    newell = sum(np.cross(p[:, k], p[:, (k + 1) % 4]) for k in range(4))
    inward = np.flatnonzero(np.einsum("ij,ij->i", newell, surface_project(p.mean(axis=1))[1]) <= 0)
    rec = dict(flatness=float(flat), max_move=move, fit=fit, fit_direction="panels to surface only",
               shape_ok=int(ok.sum()), shape_reasons=reasons, inward_faces=inward.tolist(),
               flat_ok=bool(flat <= limits.flat_eps), move_ok=bool(move <= limits.move_max),
               fit_ok=bool(fit <= limits.departure_max), panels_ok=bool(ok.all()), winding_ok=not len(inward),
               fixed_ok=fixed_unchanged(V, V0, fixed_ids), fixed_vertices=0 if fixed_ids is None else len(fixed_ids))
    rec["passed"] = bool(rec["flat_ok"] and rec["move_ok"] and rec["fit_ok"] and rec["panels_ok"]
                         and rec["winding_ok"] and rec["fixed_ok"])
    return rec


def status_from(obstructed: bool, qualifying: bool, checks_passed: bool) -> str:
    """Cobra's verdict from its obstruction check, the solver's qualifying flag and its own end checks.
    One rule, used by assess_supplied_grid and by anyone rebuilding a result from a saved checkpoint."""
    repaired = bool(qualifying and checks_passed)
    if obstructed:
        return "contradiction" if repaired else "ruled_out"
    return "repair_found" if repaired else "no_repair_found"


def solver_config(limits: GridLimits, config: Optional[ConstrainedConfig] = None) -> ConstrainedConfig:
    base = asdict(config) if config is not None else {}
    base.update(departure_max=limits.departure_max, edge_min=limits.edge_min, angle_min_deg=limits.angle_min_deg,
                move_max=limits.move_max, flat_gate=limits.flat_eps)
    return ConstrainedConfig(**base)


def assess_supplied_grid(V0, F, surface_project: Callable, limits: GridLimits, time_limit_s: float = 300.0,
                         config: Optional[ConstrainedConfig] = None, deadline: Optional[float] = None,
                         on_keep: Optional[Callable] = None, fixed_ids=None) -> Assessment:
    """surface_project(P) -> (closest points, unit normals) on the reference surface. `config` sets any
    other solver setting; the four limits always come from `limits`. The solve ends at `deadline` (a
    time.perf_counter() value) if given, otherwise `time_limit_s` after it starts; only iterates finished
    and judged before then are kept. on_keep is passed to the solver (see solve_constrained). fixed_ids: vertices
    that must not move (Increment 16: the perimeter); their supplied bits are restored in every grid passed to
    acceptance, to on_keep and in the results, and the end checks require them unchanged."""
    t_start = time.perf_counter()
    V0 = np.asarray(V0, float)
    F = np.asarray(F, np.intp)
    obst = movement_obstruction(V0, F, limits.move_max, limits.flat_eps, limits.guard)
    t_obst = time.perf_counter()
    cfg = solver_config(limits, config)

    fixed = None if fixed_ids is None or not len(fixed_ids) else np.asarray(fixed_ids, np.intp)

    def accept(V):
        return end_checks(restore_fixed(V, V0, fixed), F, V0, surface_project, limits, fixed)["passed"]

    def keep(rec):
        if on_keep is not None:
            on_keep(dict(rec, V=restore_fixed(rec["V"], V0, fixed), best=restore_fixed(rec["best"], V0, fixed),
                         best_feasible=restore_fixed(rec["best_feasible"], V0, fixed)))

    stop_at = deadline if deadline is not None else time.perf_counter() + time_limit_s
    res = solve_constrained(V0, F, [], surface_project, cfg, fixed_ids=fixed, accept=accept, deadline=stop_at,
                            on_keep=keep if on_keep is not None else None)
    res.V = restore_fixed(res.V, V0, fixed)
    res.best_feasible = restore_fixed(res.best_feasible, V0, fixed)
    t_solve = time.perf_counter()
    checks = end_checks(res.V, F, V0, surface_project, limits, fixed)
    status = status_from(obst["obstructed"], res.qualifying, checks["passed"])
    solver = dict(stop=res.stop_reason, iterations=res.iterations, qualifying=bool(res.qualifying),
                  converged=bool(res.converged), restoration=res.restoration, note=res.note,
                  winding_flipped=bool(res.winding_flipped), time_limit_s=time_limit_s,
                  flatness_per_step=[h["flatness"] for h in res.history],
                  min_limit_per_step=[h["min_limit"] for h in res.history])
    return Assessment(status, obst, res.V, res.best_feasible, solver, checks,
                      dict(obstruction=t_obst - t_start, solve=t_solve - t_obst,
                           end_checks=time.perf_counter() - t_solve),
                      asdict(limits))
