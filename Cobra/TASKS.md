# TASKS.md — Facade Copilot

## Active queue — 2026-10-19

The [current roadmap](ROADMAP.md#current-strategy--2026-10-19) is the product
strategy: coupled geometry optimisation; **surface adjustment before small
layout changes before topology alternatives**; one core for web, Rhino and
Grasshopper; learning only against a measured baseline. This section is the
source of truth for execution order. Historical “next” instructions below do
not authorize work.

| Item | Status | Next action / exit |
|---|---|---|
| Increment 08 proximity-mask repair | **A / PASS, bounded**, review log 2026-10-18 | Closed. Four roof configurations still fail; no accepted roof is implied. |
| Increment 07 current solver/evidence | **Qualified PASS**, [review 2026-10-19](REVIEW_INCREMENT_07.md) | Reproduced controls may be used with stated limits; H2d historical provenance remains incomplete and no full-coverage roof is qualified. |
| Increment 03 integration/export and earlier deployment contracts | **Review debt** | Audit before claiming qualified reuse in the visual pilot; HTTP/scripted checks do not establish interactive installation. |
| **P0 / Increment 09** | **NEXT — specified, not executed** | [Constraint-and-evidence preflight](INCREMENT_09_CONSTRAINT_PREFLIGHT.md). Freeze reproducible cases, measurements and one constrained-solver proposal; no production numerical change. Stop for review. |
| P1 | Planned; requires P0 pass and approved bounded implementation spec | Constraint-aware solver, preserving the old path and its controls. |
| P2 | Planned; requires P1 | Surface-first, fixed-connectivity/fixed-UV study with immutable reference. |
| P3 | Planned; depends on qualified Analyze/Shape path | Shared visual pilot, actual solves through browser/Rhino/GH adapters. |
| P4–P6 | Later, separate checkpoints | Modest layout changes; actual field integration; grammar/density search. |
| P7–P8 | Conditional | Release supported workflows; add learning only for measured benefit. |

This documentation update specifies work; it does not execute P0, authorize
a full-roof search or install dependencies. The current handoff is synchronized
in [the repository handoff](../.agents/maxwell-cai-handoff.md). Preserve the
existing implementer/reviewer separation and Class A/B/C definitions below.

### Per-increment execution checklist

- [ ] Freeze the user capability, permitted changes, input/code identity,
      units, constraint contract, baseline, run budget and negative-result
      decision before new solves.
- [ ] Keep the original reference and baseline; create a new evidence folder.
- [ ] Implement only the bounded task; label proposed APIs and missing inputs.
- [ ] Run the canonical suite with the absolute interpreter, plus the named
      task-specific checks and geometry/export replay.
- [ ] Show geometry and linked metrics, including failures and coverage.
- [ ] Obtain an independent verdict against the frozen criteria. At most two
      bounded repairs; architecture conflicts or further failure return to
      the user. A negative scientific result can still be a correctly executed
      experiment, but is not a positive product capability.
- [ ] Update this status, the handoff and the evidence record before advancing.

Canonical check, from `Cobra/`:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -m pytest tests/ -v
```

## Historical task record

The entries below preserve past work and proposals. In particular, the old
Task 3c “genuine topological limit” inference is withdrawn by the Increment 07
review: failed configurations do not prove layout infeasibility. No historical
install command, gate relaxation or topology proposal is current authority.

> **Historical direction, 2026-10-10:** develop robust Explore methods through
> bounded, evidence-led comparisons, then expose validated alternatives as
> interactive design choices. [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md)
> defines the decision records and first zone-B comparison;
> [TOPOLOGY_OPTIONS.md](TOPOLOGY_OPTIONS.md) lists the unselected hypotheses.
> Increment 07 and earlier pending implementation checkpoints still require
> manual review. Packaging is paused. The status paragraphs below are
> historical; they do not override this direction or authorize later work.

> **First deployment goal, 2026-10-09:** Analyze and Explore via Rhino
> Script Editor/Yak, with machine-precision planarity required for every
> accepted Explore result alongside validity and declared design limits.
> Portfolio presentation follows deployment. The ordered release gates in
> [ROADMAP.md](ROADMAP.md) govern next steps. Increment 03's repair is still
> awaiting manual review; this new goal does not retroactively change its spec.

> **Historical active work: [INCREMENT_03_DEMO.md](INCREMENT_03_DEMO.md)** — the
> application demo, supplied-grid comparison (roadmap milestone A),
> awaiting independent review. Milestones and exit gates:
> **[ROADMAP.md](ROADMAP.md)**. How to run it: [DEMO.md](DEMO.md).
>
> Everything below is the historical task record. Its experiments and their
> conclusions stand, including Increment 01 (negative terminal-output
> result) and Increment 02 (retention). The roadmap supersedes the
> research-first ordering below.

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

   Further evidence against it, from re-running the bench after Task 2b:
   plain relaxation reproduced its previous numbers to ~1e-15 (the
   expected floating-point reassociation), but every Anderson row moved
   materially — e.g. memory=5/beta=1.0 envelope 0.0605 -> 0.0794. The
   only input that changed was last-bit rounding in the global step, so
   the ill-conditioned `lstsq` over the residual history is amplifying
   it. A scheme whose 150-iteration output swings ~30% on floating-point
   noise is not a stable acceleration for this problem. Do not enable it
   without a rank/conditioning guard on `dF`.

**But the premise above was wrong.** This section assumed the per-face/
per-vertex Python loops were what made the solver slow. They were not.
Post-vectorization the targets are **0.8% of per-iteration cost** (3.3 ms
of 385 ms). A profile is ~100% scipy sparse-assembly overhead —
`lil_matrix`, `tolil`, `get_index_dtype`, `check_format` — with no
numerics in the top cost centres at all.

---

## Task 2b — Sparse assembly in the solver (Class B) — DONE

The real planarizer bottleneck, found while closing Task 2 (above).

The intended fix was to precompute the constant `S.T @ S` blocks and
rebuild only the data vector. The actual finding was stronger: **the
assembled matrix was always diagonal**, so there was nothing to assemble.

Every `ConstraintTerm` addresses its vertices through a selector with
exactly one nonzero per row, so each `S.T @ S` is diagonal and so is
their weighted sum. The solver was building a `lil_matrix` from ~466
selector blocks and running a full sparse LU (`spla.factorized`) every
iteration, to compute what is an elementwise division. The global step
is just "each vertex moves to the weighted average of every target
referencing it" — the standard local-global/Shape-Up structure, which
also explains the ~0.98/iteration linear convergence noted above.

Both per-block Python loops are gone: the matrix build, and the
right-hand-side accumulation (now one `np.bincount` scatter per
coordinate per term).

**Result: 348.8 ms/iter → 4.7 ms/iter, 74x**, on the canonical 81-vertex
case. The full test suite went from ~34s to ~16s as a side effect. The
Task 2 target vectorization is now 60% of per-iteration cost, i.e. the
dominant remaining term, which is the expected end state.

Evidence: `scripts/bench_task2_vectorization.py` (times the pre-2b path
and the current one in the same run), `runs/task2_bench/vectorization.json`.
Equivalence: `tests/test_solver_diagonal_equivalence.py` keeps the pre-2b
implementation verbatim and asserts identical output on two surfaces and
under weight continuation, to 1e-9.

`test_global_matrix_is_diagonal` is load-bearing: the optimization is only
valid while every constraint row stays a pure selector. A future
differencing-style constraint (two nonzeros in a row) would break it, and
that test fails loudly rather than letting the solver compute a wrong
global step silently. If it ever fails, restore a real linear solve.

---

## Task 3 — Real surface input (Class B) — DONE

Implemented additively, per the "don't change what's verified" rule:
`ParametricSurface` is untouched.

- `facade_copilot.rhino_io` reads a .3dm via rhino3dm and recovers the quad
  design intent. Real gridshells are often delivered TRIANGULATED with a
  bracing diagonal per quad, precisely because the quads are not flat
  enough to glaze; merging the two triangles adjacent to each diagonal
  reconstructs the quad grid. Checked rather than assumed —
  `QuadRecovery.leftover_triangles` reports anything unconsumed.
- `MeshSurface` (in `planarize/surface_geometry.py`) implements the same
  `.project()`/`.project_batch()` interface with a true closest-point
  query: KD-tree candidates over triangle centroids, then exact
  point-to-triangle (`closest_point_on_triangles`, vectorized barycentric
  region test). `max_projection_gap` verifies the candidate limit against
  brute force. `eval(x, y)` raises — a mesh is not a height field.
- `boundary_curve_targets` holds boundary vertices on a real outline
  polyline instead of a rectangular parameter domain. Additive:
  `build_constraints(..., boundary_segments=None)` keeps the old path
  byte-for-byte for the analytic surfaces.

Reference case: `tests/rhino/2026.05.14 EOC BBX Grid-shell arched right
edge.3dm` — 615 vertices, 560 quads (58 native + 502 recovered), 0
leftover. The recovered edges equal the file's own "Main elements" layer
exactly (1174), which is the real cross-check that the merge rebuilt the
intended grid. See `scripts/planarize_rhino_case.py` and Task 3b below.

---

## Task 3b — What the real case showed (read before Task 4)

Running the planarizer on the recovered gridshell
(`scripts/planarize_rhino_case.py`, 4000 iterations, ~200s):

| | design intent | planarized |
|---|---|---|
| panel out-of-plane, mean | 21.9 mm | 2.40 mm |
| p95 | 57.4 mm | 8.03 mm |
| max | 78.4 mm | 13.14 mm |
| panels flat to 20 mm | 298/560 | 560/560 |
| panels flat to 10 mm | 202/560 | 549/560 |
| envelope deviation, max | 0 mm | 184 mm |

Two things this establishes:

1. **The fabrication prize is real and countable.** Every quad brought
   inside glazing tolerance is a bracing diagonal that need not exist —
   502 of them in this model — and a flat quad panel instead of two
   triangles.
2. **Iteration count dominates, not weights.** 200 iterations leaves
   panels at ~18 mm; 4000 reaches 2.4 mm. An earlier 400-iteration run
   was misread as a topological limit on planarizability. It was not; it
   was the documented ~0.98/iteration linear convergence. Do not draw
   conclusions about a topology from a short run.

The open cost is **envelope drift**: 184 mm max off the design surface,
mean 43 mm. Whether that is acceptable is a design decision, and it is
one axis of the trade-off study Task 4 should map.

---

## Task 3c — CORRECTION: the earlier fabrication result was not real

The Task 3b table above reported panel out-of-plane falling 21.9 -> 2.40 mm
and 560/560 panels flat to 20 mm. That was measured on flatness alone, and
flatness alone is not a safe objective: a quad with one edge collapsed
toward zero is a sliver, and a sliver is very nearly planar. The solver
took that route. In the same run the worst aspect ratio went 2.67 -> 88,
the shortest edge 1073 -> 33 mm, and 48 quads became non-convex. Cause:
planarity ramps to 400 against edge_length 0.02 and aspect_ratio 0.01.

`facade_copilot.panel_quality` now scores a panel buildable only if it
passes flatness AND aspect AND minimum edge AND convexity, with limits set
to the design's own figures. Report it wherever planarity is reported.

`scripts/study_panel_quality.py`, 2000 iterations per row:

| config | flat mm | aspect max | min edge | non-convex | buildable |
|---|---|---|---|---|---|
| DESIGN INTENT | 21.93 | 2.67 | 1073 | 0 | 202/560 |
| baseline (Task 3b) | 4.31 | 1015 | 3 mm | 40 | 427/560 |
| shape x25 | 5.75 | 10.19 | 252 | 42 | 400/560 |
| shape x100 | 8.77 | 3.84 | 793 | 31 | 323/560 |
| shape x100, ramp 100 | 17.02 | 3.75 | 738 | 11 | 211/560 |
| shape x250, ramp 100 | 20.71 | 3.33 | 802 | 2 | 213/560 |
| shape x500, ramp 50 | 22.38 | 1.76 | 1167 | 0 | 204/560 |

The trade is monotone and there is no good corner. Preserve panel shape
fully and flatness ends up at 22.4 mm, i.e. no better than the design's
21.9. Buy real flatness and panels distort. Nothing in between delivers
both.

**This is a genuine topological limit, and this time it is evidenced.**
(Task 3b's earlier "plateau" claim was iteration count and was withdrawn;
this is a different result, reached by holding shape fixed and finding the
flatness gain disappears.) A quad mesh can be made planar only where its
edges follow a CONJUGATE curve network on the surface. This grid does not,
which is visible in the design's own out-of-plane map: the error is banded
and structured, not random.

Consequence for Task 4: the way to a planar quad gridshell here is a
different TOPOLOGY, not better solver tuning on this one. That is what the
singularity-layout variants are for, and `panel_quality` is the metric each
variant must be scored on -- never planarity alone.

Withdrawn from Task 3b: "502 diagonals removable", the envelope trade-off
curve, and the baked `[planarized import].3dm` -- all scored on flatness
alone. The Task 4a statics results stand: they were measured on member
topology and geometry, which panel shape does not affect.

---

## Task 3 — Real surface input (Class B) — original scope, for reference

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
