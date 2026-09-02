#!/usr/bin/env python3
"""
Reproducible Task 2 convergence benchmark: plain relaxation vs. Anderson
acceleration on a fixed configuration.

Repair item (see .agents/maxwell-cai-handoff.md, "Task 2 -- repair round
1"): the original Anderson result was reported only in chat, from an
ad hoc scratch script. This is that benchmark, in the repo working tree
and rerunnable (not yet committed -- see AGENTS.md's approval-before-commit rule),
plus a small bounded tuning sweep over Anderson's (memory, beta)
parameters rather than a single untuned guess -- if no configuration
materially improves on plain relaxation without violating milestone
tolerances, that is reported plainly rather than left as an unsupported
"opt-in acceleration" claim.

Configuration is fixed and deterministic (no RNG anywhere in this
pipeline path -- form-finding and the solver are both deterministic given
a config), matching the canonical case named in the handoff: 5x5 coarse
grid, one densify subdivision, 150 iterations.

Usage:
    python scripts/bench_task2_convergence.py [--out runs/task2_bench/result.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from facade_copilot.topology import seed_from_grid
from facade_copilot.densify_smooth import densify, laplacian_smooth
from facade_copilot.form_find import form_find_fdm
from facade_copilot.planarize.solver import GuidedProjectionSolver, SolverConfig
from facade_copilot.planarize.constraints import build_constraints
from facade_copilot.planarize.surface_geometry import saddle_surface

WEIGHTS = dict(planarity=1.0, proximity=0.15, fairness=0.005,
               edge_length=0.005, aspect_ratio=0.005, boundary=5.0, feature=10.0)
MAX_ITERS = 150
MILESTONE_TOL_PLANARITY = 0.05   # matches the existing milestone-style tolerance
MILESTONE_TOL_ENVELOPE = 0.20    # (see planarize solver tests / README milestone section)


def _planarity_schedule(it, w0=WEIGHTS["planarity"]):
    return w0 + min(1.0, it / 300.0) * 150.0


def _build_case():
    """Deterministic: no RNG anywhere in topology/densify/smooth/form-find."""
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=5, nv=5)
    fine = densify(topo, subdivisions=1)
    smoothed = laplacian_smooth(fine, iterations=5)
    form_found = form_find_fdm(smoothed, force_density=1.0)
    return surface, form_found


def run_once(use_anderson: bool, anderson_memory: int = 5, anderson_beta: float = 1.0):
    surface, form_found = _build_case()
    constraints = build_constraints(form_found, surface, WEIGHTS)
    cfg = SolverConfig(
        max_iters=MAX_ITERS, tol_planarity=1e-7, tol_step=1e-11,
        weight_schedule={"planarity": _planarity_schedule}, verbose=False,
        use_anderson=use_anderson, anderson_memory=anderson_memory, anderson_beta=anderson_beta,
    )
    solver = GuidedProjectionSolver(form_found, surface, constraints, cfg)
    t0 = time.time()
    solver.solve(form_found.V.copy())
    elapsed = time.time() - t0
    last = solver.history[-1]
    return dict(
        use_anderson=use_anderson, anderson_memory=anderson_memory if use_anderson else None,
        anderson_beta=anderson_beta if use_anderson else None,
        n_iterations=len(solver.history), converged=solver.converged(), elapsed_s=round(elapsed, 3),
        planarity_max=last.max_planarity_error, envelope_max=last.max_envelope_error,
        max_step=last.max_step,
        meets_milestone_tolerance=(last.max_planarity_error < MILESTONE_TOL_PLANARITY
                                    and last.max_envelope_error < MILESTONE_TOL_ENVELOPE),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "runs" / "task2_bench" / "result.json"))
    args = ap.parse_args()

    print(f"Config: 5x5 coarse grid, densify=1, saddle surface, {MAX_ITERS} iterations, deterministic.\n")

    results = []

    print("plain relaxation (omega=1.0) ...")
    r = run_once(use_anderson=False)
    results.append(r)
    print(f"  {r}\n")

    for memory, beta in [(5, 1.0), (3, 1.0), (5, 0.5), (3, 0.5)]:
        print(f"anderson memory={memory} beta={beta} ...")
        r = run_once(use_anderson=True, anderson_memory=memory, anderson_beta=beta)
        results.append(r)
        print(f"  {r}\n")

    plain = results[0]
    anderson_variants = results[1:]
    best_anderson = min(anderson_variants, key=lambda r: r["planarity_max"])
    materially_better = (
        best_anderson["planarity_max"] < 0.9 * plain["planarity_max"]
        and best_anderson["envelope_max"] <= plain["envelope_max"] * 1.1
        and best_anderson["meets_milestone_tolerance"]
    )

    verdict = {
        "results": results,
        "best_anderson_config": {"memory": best_anderson["anderson_memory"], "beta": best_anderson["anderson_beta"]},
        "anderson_materially_better_than_plain": materially_better,
        "criterion": "best Anderson planarity_max < 0.9x plain's AND envelope_max within 1.1x AND within milestone tolerance",
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(verdict, f, indent=2)

    print("=" * 70)
    print(f"Verdict: anderson_materially_better_than_plain = {materially_better}")
    print(f"Wrote evidence to {out_path}")


if __name__ == "__main__":
    main()
