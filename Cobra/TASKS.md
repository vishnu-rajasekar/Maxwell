# TASKS.md — Facade Copilot

## Pacing note (read this first)

This is deliberately NOT written as an unattended overnight batch plan.
Task 0 is a cheap, fast, falsifiable spike specifically because the
riskiest assumption in this whole project (does compas_quad's real API
match what topology.py assumes?) should be resolved by a human looking at
real output, not discovered after a long autonomous run. Everything after
Task 0 branches on its result. Do not skip ahead.

Each task below states its class (matching the Bonobo project's own
Class A/B/C convention, reused here for consistency):
- **A** = local, mechanical, safe to do without a check-in
- **B** = scoped feature work, implement then report back before continuing
- **C** = architectural, requires explicit approval before starting

---

## Task 0 — Verify the topology-library assumption (Class A, ~30-60 min)

Run:
```bash
pip install compas compas_quad compas_singular
python scripts/day0_spike.py
```

This prints PASS/FAIL for each import and attempts to locate the real
class/method names for coarse quad meshes and strip operations.

**Stop and report back** with the exact spike output. Do not proceed to
Task 1 until this is reviewed — the entire shape of Task 1 depends on
what the spike finds (e.g. if the class is called something other than
`CoarseQuadMesh`, or strip methods have different names/signatures).

---

## Task 1 — Wire the real compas_quad API into topology.py (Class B)

Only start after Task 0's output has been reviewed.

- Replace the `raise NotImplementedError(...)` bodies of `add_strip` /
  `delete_strip` in `src/facade_copilot/topology.py` with real calls,
  using the exact class/method names Task 0 found.
- Add unit tests mirroring the existing style in
  `tests/test_pipeline_smoke.py`: build a small coarse topology, add a
  strip, assert the result is still a valid quad mesh (every face has 4
  distinct vertex indices, no orphaned vertices).
- Run the FULL existing smoke suite (`pytest tests/ -v`) to confirm
  nothing downstream broke — it shouldn't, since nothing else depends on
  compas_quad internals (see ARCHITECTURE.md's data-contract note), but
  verify rather than assume.
- **Report back**: what the real API looked like, what changed, test
  output. Do not proceed to Task 2 until this is reviewed.

---

## Task 2 — Speed and convergence of the planarizer (Class B)

Known issue (see README): unaccelerated local-global convergence is
linear (~0.98/iteration observed), and the per-iteration Python loops
over faces/vertices are slow (300 iterations ≈ 50s on an 81-vertex mesh).
This matters a lot once Task 4 (enumeration) needs to run this hundreds
of times.

Two independent improvements, do both:
1. **Vectorize** the per-face/per-vertex Python loops in
   `planarize/constraints.py` (local projection functions) and
   `planarize/solver.py` (metric functions) using numpy batch operations
   instead of Python `for` loops. This is a Class A-adjacent mechanical
   change IF it's verified to produce numerically identical results
   (write a test comparing old vs. new output on a fixed small mesh
   before deleting the loop version).
2. **Add Anderson acceleration** (or another standard local-global
   acceleration scheme) to `GuidedProjectionSolver.solve()` as an
   opt-in config flag, defaulting OFF so existing tests/behavior don't
   silently change. Validate against the existing milestone-style test
   (planarity/envelope tolerances) before making it the default.

**Report back** with before/after timing and convergence-rate numbers.
Do not silently change solver defaults that existing tests depend on.

### Outcome (both parts done — read before starting Task 2b)

1. **Vectorization: done, and it works.** ~12-14x on the target functions
   (`scripts/bench_task2_vectorization.py`, evidence in
   `runs/task2_bench/vectorization.json`). Numerical equivalence against
   the pre-vectorization loops is asserted in
   `tests/test_vectorization_equivalence.py`, which keeps the `*_old`
   reference implementations the benchmark also reuses.
2. **Anderson: implemented, benchmarked, NOT recommended.** No
   configuration in memory {3,5} x beta {0.5,1.0} beat plain relaxation
   by the pre-registered bar. Left as opt-in, default OFF. See
   `runs/task2_bench/result.json` and the `use_anderson` comment in
   `solver.py`.

**But the premise above was wrong.** This section assumed the per-face/
per-vertex Python loops were what made the solver slow. They were not.
Post-vectorization the targets are **0.8% of per-iteration cost** (3.3 ms
of 385 ms). A profile is ~100% scipy sparse-assembly overhead —
`lil_matrix`, `tolil`, `get_index_dtype`, `check_format` — with no
numerics in the top cost centres at all.

---

## Task 2b — Sparse assembly in the solver (Class B, not yet started)

The real planarizer bottleneck, found while closing Task 2 (above).

`GuidedProjectionSolver._build_global_matrix` builds `A` into a
`scipy.sparse.lil_matrix` and accumulates `A += w * (S.T @ S)` once per
constraint row, and does this **every iteration** because the weight
schedule changes weights each iteration. Each `+=` reallocates.

The structure is fixed: `S_i` depends only on mesh topology (already
noted in `_assemble_selector_matrices`), so every `S.T @ S` is constant
across iterations and across weight changes. Only the scalar `w`
multiplying each one moves. So the per-iteration work should be a
weighted sum of precomputed constant sparse blocks — ideally accumulated
once into fixed COO index arrays where only the data vector is rebuilt —
not a from-scratch `lil_matrix` assembly.

Exit criteria: numerically identical solver output on the canonical case
(same tolerance style as `tests/test_vectorization_equivalence.py`), the
full suite still passing, and a before/after `ms/iter` from
`scripts/bench_task2_vectorization.py`.

This gates Task 4 — enumeration runs the solver hundreds of times, so
385 ms/iter on an 81-vertex mesh is the binding constraint on whether an
overnight batch is feasible at all.

---

## Task 3 — Real surface input (Class B)

Currently only `saddle`/`dome` analytic test surfaces exist
(`planarize/surface_geometry.py`). Add support for a surface supplied as
a triangle or quad mesh (e.g. loaded from an OBJ, or passed as raw
vertex/face arrays from a Rhino frontend), with:
- a `MeshSurface` class implementing the same `.eval()` / `.project()`
  interface as `ParametricSurface` (so nothing downstream needs to know
  the difference — reuse the existing interface, don't invent a new one),
- `.project()` implemented via a proper nearest-point query (libigl AABB
  tree or scipy KDTree as a cheaper fallback), replacing the Newton-
  iteration approach that only works for analytic `f(x,y)` surfaces.

**Do not** change `ParametricSurface`'s existing interface — additive
only, per the "don't touch what's verified" principle.

---

## Task 4 — Topology enumeration loop (Class B, only after Tasks 1-3)

Implement `enumerate_topology_variants` in `topology.py` for real:
apply a bounded number of strip add/delete operations, dedupe by graph
isomorphism (NetworkX-based dedup), run each
surviving variant through `run_pipeline`, collect `CandidateMetrics`.

This is the first task that should run as an unattended batch (e.g.
overnight) — and only because by this point every stage it depends on
has been individually verified. Cap the batch size explicitly (e.g. a
few hundred candidates) and log
progress/failures per-candidate rather than only a final summary, so a
partial run overnight is still inspectable in the morning.

---

## Candidate for evaluation after Task 4 — jax_fdm

`form_find_fdm` (see `form_find.py`) currently uses one hand-chosen, uniform
force density across every edge, solved once, with no coordination between
the equilibrium shape and the planarizer's separate pull toward flat.
[jax_fdm](https://github.com/arpastrana/jax_fdm) (Pastrana et al.) is a
JAX reimplementation of the same Force Density Method, made differentiable
so per-edge force densities (and possibly support positions) can be
optimized directly against a loss (e.g. proximity to the target surface,
or load path) via gradient descent through the equilibrium solve, instead
of guessed as a constant.

Worth evaluating once Task 4's discrete topology search is working — it
answers a different question (best force-density pattern for a *given*
topology) than Task 4 (best topology among many). Note it does **not**
add FEM/stress physics — still the same FDM equilibrium formulation, just
a differentiable solve for the same force-density design variables. Would
need its own COMPAS 2.x compatibility check (new dependency: JAX) before
committing to it, the same way compas_singular was checked and rejected.

---

## Task 5 — ML surrogate (Class C — requires explicit approval)

Do not start without an explicit go-ahead. Depends on Task 4 having
produced real enumerated samples with real (not synthetic/placeholder)
metrics. Scope, per the earlier discussion: gradient-boosted regressor
(not a GNN), honest held-out error reporting, explicit framing as "a
closed generate-evaluate-learn-rank loop with measured surrogate error,"
not a claim of a trained production model.

---

## Stop conditions (apply throughout, not just per-task)

- If Task 0's spike reveals compas_quad's API is substantially different
  from what topology.py assumes (not just renamed methods, but a
  different conceptual model), stop and report rather than improvising a
  workaround — that's an architectural question, not a mechanical fix.
- If any change to `planarize/` (Task 2) causes the existing milestone
  tests to regress, stop and report the regression rather than loosening
  the test tolerances to make it pass.
- Do not commit, push, or open a PR without explicit approval, matching
  the Bonobo project's own `AGENTS.md` convention — reuse that discipline
  here even though this is a separate repo.
