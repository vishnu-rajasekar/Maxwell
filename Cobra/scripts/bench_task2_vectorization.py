#!/usr/bin/env python3
"""
Reproducible Task 2 vectorization benchmark: legacy per-face/per-vertex
Python loops vs. the current vectorized target functions, plus a profile of
where a real solve actually spends its time.

Companion to bench_task2_convergence.py (which covers the Anderson half of
Task 2). TASKS.md Task 2 asks for "before/after timing" evidence; the
convergence bench only records the Anderson comparison, so this supplies
the timing half rather than leaving the speedup claim unsupported in chat.

The `*_old` reference implementations live in
tests/test_vectorization_equivalence.py -- the same functions the
equivalence tests assert against, so this benchmark and the correctness
tests cannot drift apart.

HEADLINE RESULT (81-vertex bench mesh, see runs/task2_bench/vectorization.json).

Task 2 found the target-function vectorization to be real and large (~14x)
but not where the time went: the solver was dominated by sparse matrix
assembly in _build_global_matrix, which rebuilt a scipy lil_matrix from
~466 selector blocks and ran a sparse LU factorization on it every
iteration. Post-vectorization the targets were <1% of per-iteration cost.

Task 2b removed that assembly entirely -- the assembled matrix was always
diagonal, so the global step is an elementwise division (see solver.py's
module docstring). This script therefore now reports BOTH comparisons:
per-function target speedups, and legacy-vs-current whole-solve timing
using the pre-2b implementation kept in
tests/test_solver_diagonal_equivalence.py.

Usage:
    python scripts/bench_task2_vectorization.py [--out runs/task2_bench/vectorization.json]
"""
import argparse
import cProfile
import io
import json
import pstats
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np

from facade_copilot.topology import seed_from_grid
from facade_copilot.densify_smooth import densify, laplacian_smooth
from facade_copilot.form_find import form_find_fdm
from facade_copilot.planarize.surface_geometry import saddle_surface, vertex_neighbors
from facade_copilot.planarize.solver import GuidedProjectionSolver, SolverConfig
from facade_copilot.planarize.constraints import build_constraints
import facade_copilot.planarize.constraints as C
import test_vectorization_equivalence as T

# Same canonical case as bench_task2_convergence.py: 5x5 coarse grid, one
# densify subdivision. Deterministic -- no RNG in this pipeline path.
WEIGHTS = dict(planarity=1.0, proximity=0.15, fairness=0.005,
               edge_length=0.005, aspect_ratio=0.005, boundary=5.0, feature=10.0)
PROFILE_ITERS = 25


def _build_case():
    surface = saddle_surface()
    topo = seed_from_grid(surface, nu=5, nv=5)
    fine = densify(topo, subdivisions=1)
    smoothed = laplacian_smooth(fine, iterations=5)
    return surface, form_find_fdm(smoothed, force_density=1.0)


def _time(fn, V, n=200):
    fn(V)  # warm up (first call builds any cached structure)
    t0 = time.perf_counter()
    for _ in range(n):
        fn(V)
    return (time.perf_counter() - t0) / n * 1e3  # ms per call


def bench_targets(mesh, surface):
    V = mesh.V.copy()
    nbrs = vertex_neighbors(mesh)
    pairs = [
        ("planarity_targets", T._planarity_targets_old(mesh), C.planarity_targets(mesh)),
        ("proximity_targets", T._proximity_targets_old(mesh, surface), C.proximity_targets(mesh, surface)),
        ("fairness_targets", T._fairness_targets_old(mesh, nbrs), C.fairness_targets(mesh, nbrs)),
        ("edge_length_targets", T._edge_length_targets_old(mesh)[0], C.edge_length_targets(mesh)[0]),
        ("aspect_ratio_targets", T._aspect_ratio_targets_old(mesh), C.aspect_ratio_targets(mesh)),
        ("boundary_targets", T._boundary_targets_old(mesh, surface), C.boundary_targets(mesh, surface)),
    ]
    rows, tot_old, tot_new = [], 0.0, 0.0
    for name, old_fn, new_fn in pairs:
        ms_old, ms_new = _time(old_fn, V), _time(new_fn, V)
        tot_old += ms_old
        tot_new += ms_new
        rows.append(dict(function=name, legacy_ms=round(ms_old, 4),
                         vectorized_ms=round(ms_new, 4), speedup=round(ms_old / ms_new, 2)))
    return rows, tot_old, tot_new


def bench_legacy_solve(mesh, surface, iters=PROFILE_ITERS):
    """Time the pre-2b solve path (sparse assembly + LU per iteration), so
    the Task 2b speedup is measured here rather than quoted from an earlier
    run. Reuses the reference implementation the equivalence test asserts
    against, so benchmark and correctness test cannot drift apart."""
    from test_solver_diagonal_equivalence import _legacy_solve

    terms = build_constraints(mesh, surface, WEIGHTS)
    cfg = SolverConfig(max_iters=iters, verbose=False,
                       tol_planarity=0.0, tol_step=0.0)
    solver = GuidedProjectionSolver(mesh, surface, terms, cfg)
    t0 = time.perf_counter()
    _legacy_solve(solver, mesh.V.copy(), max_iters=iters)
    return time.perf_counter() - t0


def profile_solve(mesh, surface):
    """Time and profile a real solve, so the target-function speedup above
    is reported in proportion to total solver cost rather than in isolation."""
    schedule = {"planarity": lambda it: WEIGHTS["planarity"] + min(1.0, it / 300.0) * 150.0}

    def solve():
        terms = build_constraints(mesh, surface, WEIGHTS)
        cfg = SolverConfig(max_iters=PROFILE_ITERS, verbose=False, weight_schedule=schedule)
        GuidedProjectionSolver(mesh, surface, terms, cfg).solve(mesh.V.copy())

    t0 = time.perf_counter()
    solve()
    elapsed = time.perf_counter() - t0

    pr = cProfile.Profile()
    pr.enable()
    solve()
    pr.disable()
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(10)
    return elapsed, buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/task2_bench/vectorization.json")
    args = ap.parse_args()

    surface, mesh = _build_case()
    print(f"bench mesh: {mesh.n_vertices()} vertices, {len(mesh.F)} faces, "
          f"{len(mesh.edges)} edges\n")

    rows, tot_old, tot_new = bench_targets(mesh, surface)
    print(f"{'function':<24}{'legacy ms':>12}{'vector ms':>12}{'speedup':>10}")
    print("-" * 58)
    for r in rows:
        print(f"{r['function']:<24}{r['legacy_ms']:>12.3f}"
              f"{r['vectorized_ms']:>12.3f}{r['speedup']:>9.1f}x")
    print("-" * 58)
    print(f"{'TOTAL targets/iter':<24}{tot_old:>12.3f}{tot_new:>12.3f}"
          f"{tot_old / tot_new:>9.1f}x")

    legacy_elapsed = bench_legacy_solve(mesh, surface)
    legacy_ms_iter = legacy_elapsed / PROFILE_ITERS * 1e3

    elapsed, prof = profile_solve(mesh, surface)
    ms_iter = elapsed / PROFILE_ITERS * 1e3
    print(f"\nwhole-solve, {PROFILE_ITERS} iterations:")
    print(f"  pre-2b  (sparse assembly + LU): {legacy_elapsed:6.2f}s "
          f"({legacy_ms_iter:6.1f} ms/iter)")
    print(f"  current (diagonal, no solve):   {elapsed:6.2f}s "
          f"({ms_iter:6.1f} ms/iter)   {legacy_ms_iter / ms_iter:.0f}x faster")
    print(f"vectorized targets are {tot_new:.2f} ms of that "
          f"({tot_new / ms_iter * 100:.1f}% of per-iteration cost)")
    print("\nTop cost centres (tottime):")
    print("\n".join(prof.splitlines()[4:18]))

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(
        mesh=dict(n_vertices=int(mesh.n_vertices()), n_faces=int(len(mesh.F)),
                  n_edges=int(len(mesh.edges))),
        targets=rows,
        targets_total_legacy_ms=round(tot_old, 4),
        targets_total_vectorized_ms=round(tot_new, 4),
        targets_total_speedup=round(tot_old / tot_new, 2),
        solve_iters=PROFILE_ITERS,
        solve_elapsed_s=round(elapsed, 3),
        solve_ms_per_iter=round(ms_iter, 1),
        legacy_solve_elapsed_s=round(legacy_elapsed, 3),
        legacy_solve_ms_per_iter=round(legacy_ms_iter, 1),
        solve_speedup_vs_pre_2b=round(legacy_ms_iter / ms_iter, 1),
        targets_share_of_iteration_pct=round(tot_new / ms_iter * 100, 2),
        finding=("Task 2 vectorized the target functions (~14x) but they were not "
                 "the bottleneck. Task 2b removed the real one: the assembled "
                 "global matrix was always diagonal (every ConstraintTerm row is a "
                 "pure selector), so the per-iteration sparse assembly and LU "
                 "factorization were replaced by an elementwise division. The "
                 "vectorized targets are now the dominant remaining cost, which is "
                 "the expected end state."),
    )
    out.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"\nwrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
