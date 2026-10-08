"""
Increment 02: valid-iterate retention experiment (see Cobra/INCREMENT_02.md).

Reuses Increment 01's surface, integrator, validity checks, measurements and
solver budgets unchanged. The only new behaviour is the retention rule:
keep the FIRST iterate that is geometrically valid and flat to the target,
applied by one function to both methods. Iterates are obtained by truncated
re-runs of the same deterministic solver, so the solver itself is untouched.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import numpy as np

from . import implicit_saddle as ex
from ..planarize.guided_projection import GPConfig, GuidedProjection
from ..rhino_io import boundary_loop_edges

# ---------------------------------------------------------------------------
# Fixed direction cases (INCREMENT_02.md). Angles in radians, parameter
# plane, counter-clockwise: family 1 = e_x rotated by th1, family 2 = e_y
# rotated by th2. Conjugate on this surface iff th1 + th2 = 0.
# ---------------------------------------------------------------------------

def _s(x): return np.sin(0.5 * np.pi * x)
def _c(x): return np.cos(0.5 * np.pi * x)


CASES: Dict[str, Callable] = {
    "C1_inc01": lambda x, y: (0.45 + 0.12 * _s(x) * _c(y), -0.15 + 0.10 * _c(x) * _s(y)),
    "C2_mild": lambda x, y: (0.10 + 0.05 * _s(x) * _c(y), -0.05 + 0.04 * _c(x) * _s(y)),
    "C3_mirrored": lambda x, y: (-0.35 + 0.10 * _c(x) * _s(y), 0.15 - 0.10 * _s(x) * _c(y)),
    "C4_high_freq": lambda x, y: (0.30 + 0.15 * np.sin(np.pi * x) * np.cos(np.pi * y),
                                  -0.05 + 0.12 * np.cos(np.pi * x) * np.sin(np.pi * y)),
    "C5_strong": lambda x, y: (0.55 + 0.08 * _s(x), 0.10 + 0.08 * _s(y)),
}


def case_field(case: str, x, y, a: float = ex.A_SADDLE):
    """Supplied direction pair for a case, as unit 3D tangents."""
    x = np.ravel(np.asarray(x, float)); y = np.ravel(np.asarray(y, float))
    th1, th2 = CASES[case](x, y)
    th1 = np.broadcast_to(th1, x.shape); th2 = np.broadcast_to(th2, x.shape)
    p1 = np.stack([np.cos(th1), np.sin(th1)], -1)
    p2 = np.stack([-np.sin(th2), np.cos(th2)], -1)
    return ex.param_dirs_to_3d(x, y, p1, a), ex.param_dirs_to_3d(x, y, p2, a)


def adjusted_case_field(case: str, a: float = ex.A_SADDLE):
    def fn(x, y):
        x = np.ravel(np.asarray(x, float)); y = np.ravel(np.asarray(y, float))
        P = ex.S_point(x, y, a)
        D1, D2 = case_field(case, x, y, a)
        adj = ex.adjust_to_conjugate(P, D1, D2, a)
        return adj.U, adj.W
    return fn


# ---------------------------------------------------------------------------
# Retention rule -- implemented once, used identically for both methods
# ---------------------------------------------------------------------------

def retain_first_qualifying(flatness_trace, valid_trace, target) -> Optional[int]:
    """Index of the first iterate that is BOTH geometrically valid and at or
    below the flatness target; None if none qualifies. Iterate 0 is the
    unsolved input and may qualify. Identical to Increment 01's
    first_valid_reach by construction -- the same definition of a
    qualifying mesh -- which is why this simply delegates."""
    return ex.first_valid_reach(flatness_trace, valid_trace, target)


@dataclass
class TracedRun:
    iterates: List[np.ndarray]          # vertices after k = 0..K iterations
    flatness: List[float]               # independent max face flatness per iterate
    valid: List[bool]                   # independent validity per iterate
    phase_a_len: int
    phase_b_len: int
    runtime_s: float
    segs: np.ndarray = field(repr=False, default=None)


def traced_run(net: "ex.Network", surface, phase_a: GPConfig, phase_b: GPConfig,
               validity: "ex.ValidityLimits", domain=ex.DOMAIN) -> TracedRun:
    """Every iterate of the Increment 01 budget, each obtained by re-running
    the same deterministic algorithm truncated at k, then measured
    independently (flatness from best-fit planes, full validity)."""
    import time
    mesh = net.quad_mesh()
    be = boundary_loop_edges(mesh.F)
    segs = np.stack([mesh.V[be[:, 0]], mesh.V[be[:, 1]]], axis=1)

    t0 = time.perf_counter()
    VA = GuidedProjection(mesh, surface, phase_a, boundary_segments=segs).solve(mesh.V)
    GuidedProjection(net.quad_mesh(VA), None, phase_b, boundary_segments=segs).solve(VA)
    runtime = time.perf_counter() - t0

    its = [mesh.V.copy()]
    for k in range(1, phase_a.max_iters + 1):
        its.append(GuidedProjection(net.quad_mesh(), surface, dataclasses.replace(phase_a, max_iters=k),
                                    boundary_segments=segs).solve(mesh.V))
    for k in range(1, phase_b.max_iters + 1):
        its.append(GuidedProjection(net.quad_mesh(VA), None, dataclasses.replace(phase_b, max_iters=k),
                                    boundary_segments=segs).solve(VA))
    flat = [float(ex.face_flatness(V, net.F).max()) for V in its]
    valid = [bool(ex.network_validity(V, net.F, net.h, surface, validity, domain)["valid"]) for V in its]
    return TracedRun(its, flat, valid, phase_a.max_iters, phase_b.max_iters, runtime, segs)


# ---------------------------------------------------------------------------
# Per-case and aggregate decision rules (INCREMENT_02.md, fixed in advance)
# ---------------------------------------------------------------------------

def _score_winner(d, f, tie_band, lower_better=True):
    if max(abs(d), abs(f)) == 0:
        return "tie"
    rel = (d - f) / max(abs(d), abs(f))
    if abs(rel) <= tie_band:
        return "tie"
    return "field" if (rel > 0) == lower_better else "direct"


def case_outcome(direct: Dict, field_: Dict, tie_band: float) -> Dict:
    """`direct` / `field_` each: accepted (bool), retained_iteration (int or
    None), surface_dev (float), intent_dev (float) -- scores of the RETAINED
    mesh, ignored unless that method is accepted."""
    ad, af = bool(direct["accepted"]), bool(field_["accepted"])
    conv = ex.convergence_winner(direct["retained_iteration"] if ad else None,
                                 field_["retained_iteration"] if af else None, tie_band)
    if ad and af:
        fid = _score_winner(direct["surface_dev"], field_["surface_dev"], tie_band)
        intent = _score_winner(direct["intent_dev"], field_["intent_dev"], tie_band)
    else:
        fid = intent = "direct" if ad else ("field" if af else "neither")
    if af and ((not ad) or conv == "field" or fid == "field"):
        outcome = "field_better"
    elif ad and ((not af) or conv == "direct" or fid == "direct"):
        outcome = "direct_better"
    elif ad and af:
        outcome = "both_accepted_tie"
    else:
        outcome = "neither"
    # field_better takes precedence only when its own condition holds; a case
    # where BOTH conditions hold (field wins convergence, direct wins
    # fidelity) is a split, not a win for either side
    if ad and af and (conv == "field" or fid == "field") and (conv == "direct" or fid == "direct"):
        outcome = "both_accepted_split"
    return dict(direct_accepted=ad, field_accepted=af, convergence_winner=conv,
                surface_fidelity_winner=fid, intent_retention_winner=intent, outcome=outcome)


def aggregate_verdict(outcomes: Dict[str, Dict], comparable: Dict[str, bool]) -> Dict:
    used = [k for k in outcomes if comparable.get(k, False)]
    n = len(used)
    fb = [k for k in used if outcomes[k]["outcome"] == "field_better"]
    db = [k for k in used if outcomes[k]["outcome"] == "direct_better"]
    adds = bool(n > 0 and len(fb) > n / 2 and len(db) == 0)
    return dict(n_comparable_cases=n, excluded_cases=[k for k in outcomes if k not in used],
                field_better=fb, direct_better=db,
                both_accepted=[k for k in used if outcomes[k]["outcome"].startswith("both_accepted")],
                neither=[k for k in used if outcomes[k]["outcome"] == "neither"],
                retention_field_adds_value=adds,
                rule="field_better in a strict majority of comparable cases AND direct_better in none",
                facade_work_authorized=False)
