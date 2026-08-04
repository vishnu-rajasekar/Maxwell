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
