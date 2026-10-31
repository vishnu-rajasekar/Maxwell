# maxwell-cai handoff

## Current — P5c finished; the user chooses the roof route; no repair is open here — 2026-10-31

This file is not kept up to date milestone by milestone. `.agents/RUN_PLAN.md`
holds the current status and order, and wins over everything below. P5a and P5b
stopped without passing and were committed as records at the user's request. P5c
fixed the exit 12 false pass and passed its checkpoint, but the roof is still not
fold-free. Every "Current" heading below is an older record, not an active request.

## Repair D3 + D4: CODEX PASS — 2026-10-24

All 12 criteria in `Cobra/REPAIR_D3_D4.md` pass after two bounded repair
rounds (criterion 9: best-partial viewer label; untruncated `.3dm` layer
names). 272 tests pass. Verdicts: `.agents/review-log.md`. Increment 09 is the
next bounded task and has not started.

Repository (user decisions 2026-10-24): single `maxwell` repository, `Cobra/`
an ordinary folder (capital C); the inner Cobra repo is retired. `.agents/` is
tracked. Private `.3dm`, `runs/` and `SIGGRAPH/` are untracked and were
removed from all history; the GitHub repository was recreated (private), so
all commit hashes changed. No AI attribution lines in commits or PRs.
Details: `Cobra/HANDOFF.md` §7–§8.

## Current — Increment 09 constraint preflight: SPECIFIED, NOT EXECUTED — 2026-10-21

User request: convert the optimizer/geometry discussion into a methodical,
goal-oriented strategy and update the project docs. This handoff records the
next bounded task; this documentation update has not implemented a solver.

- **Strategy:** `Cobra/ROADMAP.md`, current section. Surface adjustment with
  the grid preserved → small layout changes → field/topology/grammar options.
  Shared core for a web tool, Rhino dockable panel and GH; early visual pilot;
  learning only after a measured baseline.
- **Next:** `Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md` (P0, Class B). Freeze
  controls and failures, validate coverage/deviation measurements, and specify
  one constraint-aware solver intervention. At most ten baseline replays;
  no new parameter search, production numerical edits or dependency installs.
- **Review status reconciled:** Increment 08 repair passed on 2026-10-18
  (`.agents/review-log.md`). Increment 07 has a qualified PASS dated
  2026-10-19 (`Cobra/REVIEW_INCREMENT_07.md`). Neither qualifies a full roof.
  Earlier integration/export review debt remains before product qualification.
- **User decisions, 2026-10-24:**
  - `Cobra/` is now a git repository, baseline commit `4269ff9`.
  - **Before Increment 09**, repair `Cobra/HANDOFF.md` D3 (reversed winding
    disables the validity guard) and D4 ("not_assessed" still counts as
    feasible). This is Class B: write the exit criteria first, add tests,
    leave historical verdicts unchanged, and stop for Codex review.
- **Start-here page (2026-10-24):** `Cobra/HANDOFF.md`. The session scratchpad
  was cleared. Its scripts were recovered to `Cobra/scripts/exploratory/` and
  its remesh seeds, Rhino document and numbers to
  `Cobra/runs/exploratory_2026-10-19/`. Seed planarity matches the session to
  15 significant figures. They are still exploratory, not regressions.
- **Evidence caution:** Claude's optimizer/remesh probes are in session
  scratch, not durable regressions. The source audit and independently
  recomputed collapse count are recorded in `Cobra/DESIGN_DECISIONS.md`.
  Timing comparisons were not rerun during the documentation update.
- **Stop:** return P0 evidence and the P1 specification for review. Do not
  proceed automatically to surface editing, topology work or packaging.

Use `Cobra/TASKS.md` for the queue. Preserve the original reference, all
historical evidence and pre-existing work. Existing role/checkpoint rules
remain unchanged. The dated sections below are historical handoffs, not
competing active requests.

## Archived — Increment 08 repair round 1: implemented, awaiting review at 2026-10-17; passed 2026-10-18

Responds to the 2026-10-17 review (B / repair required), criteria 1–5.
1. **Mask.** `planarize/tang_hybrid.py`: the projector may return
   `(T, Ns, active)`. Masked vertices get proximity weight zero, applied after
   the `w_prox_boundary` override; normals are kept for fairness and outline
   rows; 2-tuple callers are unchanged. New `HybridResult.termination`.
2. **Regression.** `tests/test_tang_hybrid.py::test_masked_proximity_does_not_resist_normal_motion`.
   The free-corner normal step is 0.0430 m with no proximity term, identical
   when masked (also with a 1e3 boundary override). It is 9.6e-7 m unmasked
   (9.6e-10 with the override), and 9.6e-7 m for the pre-repair
   zero-residual row. Against the pre-repair solver the test fails (the
   3-tuple is rejected).
3. **Suite and replay.**
   - Suite: 250 passed.
   - `$PY scripts/increment08_boundary_2x2.py` → `Cobra/runs/increment08_repair1/`:
     0 of 4. A and C final OBJs are byte-identical to the original.
   - B: 8 iterations (was 9); otherwise unchanged at reported precision.
   - D: area 178 (was 177) m², gap 7,992 (was 8,005) mm.
   - The mask was active only in the first two projector calls (11 of 104
     vertices, then 0).
   - The original `runs/increment08/` is untouched (timestamps 2026-10-15).
4. **Wording.** Corrected in `INCREMENT_08_BOUNDARY_2X2.md`; termination is
   reported separately.
5. **Stopped for review.** The anchoring experiment has not been specified
   or run.

Runner changes: the slide-off projector returns the mask; the default output
is `runs/increment08_repair1/`; there is a `--out` option; JSON and print
include `termination`.

**Corrections and additions after an internal check** (two Claude subagents,
given only the review criteria and the artefacts; not independent review):
- **Mask timing:** the item 3 wording above is superseded. The mask changed
  exactly **one solve step**; the first projector call is initialisation.
  It masked 11 of the 13 outline-row vertices. "B otherwise unchanged" was
  wrong: dev p95 went 76 → 77.
- **H2f did shrink:** traced-seed runs lost 22–34% of their area. The
  spec's earlier statement was false and is corrected.
- **Code and tests:**
  - The mask is validated: bool, shape (nV,).
  - New test `test_masked_proximity_keeps_normals_for_fairness` catches the
    zeroed-normals substitute; verified by mutation outside the repo.
  - New test `test_malformed_proximity_mask_is_rejected`.
  - `--slideoff legacy` reproduces `runs/increment08/`: OBJ and PNG
    byte-identical, JSON equal apart from timings.
- **Declared:** testing anchoring first departs from the pre-registered rule
  for "all four fail".
- **Not changed:**
  - PNG titles still show only `stop_reason`; changing them would break
    byte-level reproduction of the saved images.
  - The pre-repair solver source has no history beyond a scratch copy.
  - The Increment 08 hard-gate list leaves the deviation cap ambiguous; the
    runner applies it as in H2f-E.
- **Suite:** 255 passed.

## Update 2026-10-10 — experimental fairness gate applied; topology options awaiting the user's choice

- **H2f:** 5 of 9 runs pass under the experimental geodesic gate, checked
  after export. The pre-registered verdicts are unchanged.
- **Review material:** `Cobra/TOPOLOGY_OPTIONS.md`. Nothing is applied.
- **Next:** the patch-and-transition study, after the user picks options.

## Current — Increment 07 Tang hybrid: works on an umbilic-free roof region; topology step next — 2026-10-09

- **Spec and results:** `Cobra/INCREMENT_07_TANG_HYBRID.md`.
- **Evidence:** `Cobra/runs/increment07/`.
- **Decisions pending:**
  - approve the geodesic fairness gate;
  - topology (line-density control, irregular vertices at umbilics),
    which needs designer input;
  - the deviation cap.
- **Suite:** 249 passed. Not committed; awaits manual review.

## Previous — Increment 06 pluggable Explore: 0/5 accepted, next = density control — 2026-10-09

- **Reference:** `Cobra/tests/rhino/BaseSrf.3dm`, a NURBS supplied by the
  user (Gensler; private).
- **Package:** `Cobra/src/facade_copilot/explore/`, with adapters and a
  shared evaluator. The specs are `Cobra/INCREMENT_06_PLUGGABLE_EXPLORE.md`
  (pre-registered) and `Cobra/EXPLORE_STRATEGY.md`.
- **Evidence:** `Cobra/runs/increment06/`.
- **Suite:** 239 passed.
- Not committed; awaits manual review.

## Previous — Increment 05 method validation: G1 PASS, G3 0/6, layout decision requested — 2026-10-09

- **Codex was out of credits;** Claude continued from Codex's research
  report (`reports/Buildable panelisation for Cobra.md`).
- **Packaging is held.**
- **The impossibility claim is withdrawn.**
- **New:** `planarity.planarize_safe`, a validity-preserving finisher.
  - **G1:** passes on exact PQ controls.
  - **G2:** corrected direct-angle diagnostics.
  - **G3:** the roof patch gave 0/6 with no collapse; on this layout,
    planarity costs about 0.8 m of deviation.
- **Spec:** `Cobra/INCREMENT_05_METHOD_VALIDATION.md`.
- **Evidence:** `Cobra/runs/increment05/` (OBJ and PNG for every run).
- **Suite:** 234 passed.
- **Awaiting the user's layout decision and manual review.**

## Update — Increment 04 negative; Rhino verified by script — 2026-10-09

- **The user's decisions** (principal regrid; install and launch Rhino; a
  stand-in surface for public material; placeholder limits) are recorded
  in `Cobra/DEPLOYMENT_LOG.md`.
- **Increment 04** (`Cobra/INCREMENT_04_CONJUGATE_REGRID.md`, pre-registered
  and amended before any code ran): **NEGATIVE**, 0 of 4 accepted.
  - The design lines run near the asymptotic directions (conjugacy ratio
    median 1.43), so planar quads along them must degenerate.
  - The principal net needs scope decisions: trimmed non-quad boundary
    panels, singularities, and a layout 24–45° from the design.
  - Returned to the user.
- **Inside Rhino 8.15** (`rhinocode script rhino/verify_in_rhino.py`,
  PASS), the following were exercised:
  - Analyze and Explore, identical to the CLI;
  - cached browsing and the isolated export;
  - a headless bake, save and reopen, with exact outlines and exact
    double-precision display meshes.

  **Not exercised:** interactive selection, the `.rhproj` / plugin / Yak
  build and install.
- **Suite:** 232 passed.

## Current status: first deployment — steps 1–2 ready for manual review; step 3 gate NOT met, human decision requested — 2026-10-09

This is not self-approved. Hooks are off, there are no nested reviews,
nothing is committed and nothing is installed. The full evidence is in
`Cobra/DEPLOYMENT_LOG.md`.

**Step 1 — export isolation (review response to
`Cobra/REVIEW_INCREMENT_03_REPAIR.md`).** Implemented as recommended:
- study-specific `study_<id>` folders, each with an identity manifest
  (signature plus a SHA-256 per file);
- re-validation on every request; a bad bundle is regenerated from the
  cache and renamed aside, never deleted; atomic writes;
- one policy for every frontend: `workflow.export.export_study`, used by
  Hops and by `workflow.frontend.run_study`.

Tests: A/run → B/run → A/browse on one export root, and
deleted-file / changed-file / deleted-folder / foreign-manifest cases, in
`tests/test_hops_adapter.py` (26 passed) and `tests/test_frontend.py`.

**Step 2 — contract.** `Cobra/EXPLORE_CONTRACT.md`:
- **Metric:** the max vertex distance to the centred SVD plane, divided by
  the longer diagonal.
- **Tolerance:** 1e-10 normalized, with a coordinate-ratio guard of 1e5,
  justified by the fixtures.
- **Representation:** rhino3dm meshes are single precision, so they are
  display only. The record is the double-precision polylines, the JSON and
  a lossless OBJ.
- **Gates:** separate validity, edge, aspect, size, corner, deviation and
  boundary gates, with the assumed demo values labelled.
- **Structure:** response only.
- **Benchmark and budget** are stated.

Tests: `tests/test_planarity.py` (19).

**Step 3 — FAILED, within the bounded search.**
`scripts/explore_exact_planarity.py` → `runs/explore_benchmark/results.json`:
- 28 candidates over routes R0–R5, **0 accepted**;
- 12–66 invalid panels each, and ≥ 1.1 m surface deviation.

The regenerated grammar evidence is identical to the historical run.
**Decision requested** (choices and recommendation as given to the user):
1. a principal-curvature regrid on a smooth reference surface, ideally the
   designer's NURBS;
2. a different first-release benchmark, while the gridshell is reported
   as having no solution;
3. accept a changed roof form, using a planar-by-construction family;
4. stop Explore for the first release and ship Analyze.

**Steps 4 and 5 (partial, independent work):**
- `workflow/frontend.py`, the planarity metric in summaries and bundles,
  and `rhino/cobra_rhino.py`, which is unverified in Rhino.
- Rhino 8.15 and its CPython 3.9.10 are present; numpy and scipy are
  **absent** (installing them needs approval). The code compiles under
  3.9.
- `rhinocode` works; the bundled `yak` launcher crashes.

**Canonical suite:** 232 passed.

## Previous status: Increment 03 repair round 1 — implemented, AWAITING MANUAL CODEX REVIEW — 2026-10-09

This is not self-approved. Automatic review hooks remain disabled, and no
nested review was launched. Nothing is committed. The round is scoped by
Codex's review of Increment 03, passed on by the user. The details are in
`Cobra/INCREMENT_03_DEMO.md` § *Repair round 1*.

**Changed or added in this round** (all paths under `Cobra/`):
- **new:**
  - `src/facade_copilot/workflow/studies.py` (signature and bounded LRU
    study cache);
  - `tests/test_hops_adapter.py` (20 tests);
  - `runs/demo_gridshell/reproduction_check.json`.
- **rewritten:** `hops/component.py`:
  - `_LAST` is replaced by `STUDIES`;
  - a `ReferenceMesh` input is added;
  - `Run = False` misses return `not_computed`;
  - `OutDir` is output-only.
- **edited:**
  - `src/facade_copilot/workflow/geometry.py`: `reference_triangles`
    validation; the `reference` and `reference_mesh` parameters;
    `from_3dm(reference_layer=)`.
  - `src/facade_copilot/workflow/run.py`: the outcome wording, the
    `reference_surface` field, and the design-mesh and far-reference notes.
  - `scripts/run_demo.py` (`--reference-layer`) and
    `scripts/check_hops_adapter.py` (cache and reference checks, plus
    `served_from_cache`).
- **documentation:**
  - `DEMO.md`: the inputs, *Studies and browsing*, the deviation vs
    off-outline columns, the verification table and troubleshooting;
  - `README.md`, `ROADMAP.md` (milestone C wording; milestone D now records
    the user's Script Editor + Yak decision), `INTEGRATION_BRIEF.md` and
    `INCREMENT_03_DEMO.md`.
- **regenerated:** `runs/demo_gridshell/`, replaced by a verified fresh
  reproduction. `adapter_check.json` was rewritten by the adapter check.

**Commands and outcomes** (from `Cobra/`, with
`PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`):
- `$PY -m pytest tests/ -v` → **202 passed**.
- `$PY scripts/run_demo.py --out runs/demo_gridshell_repro` → all reference
  checks pass:
  - `result.json` is numerically identical to the bundle;
  - `inputs.json` is identical apart from the new `reference` record;
  - all 24 candidate files are byte-identical.

  The repro directory was removed after the comparison.
- `$PY -u scripts/check_hops_adapter.py --live` → **PASS**: wsgi, cache,
  reference, and live_http with `served_from_cache = true`.

**The demo numbers are unchanged:**
- baseline 202/560;
- glide 208/560, 496.4 mm surface deviation and 496.4 mm off outline;
- fixed 195/560, 89.2 mm deviation and 0 mm off outline;
- no feasible candidate within this bounded search.

**Remaining blocker — interactive Rhino (not demonstrated).**
- On 2026-10-09, Rhino was not running; only the Rhino-MCP router process
  was present.
- There is no Hops package in
  `~/Library/Application Support/McNeel/Rhinoceros/packages/8.0`, in the
  Grasshopper libraries or in the app bundle.
- Nothing is listening on port 10500.

Manual steps:
1. Install Hops in Rhino 8 (`PackageManager` → Hops). This needs the
   user's approval.
2. Run `$PY hops/component.py`.
3. Follow `DEMO.md` §3: select → Run → browse with `Select` → bake.

The HTTP checks are not interactive verification.

**For the reviewer:**
- `Run = True` reuses an identical cached study rather than forcing a
  recompute, because results are deterministic. Restarting the server
  clears the cache.

## Previous status: Increment 03 (application demo) — implemented, AWAITING INDEPENDENT REVIEW — 2026-10-09

This is not self-approved. Automatic review hooks were disabled at the
user's request, so this needs a manual Codex review. Nothing is committed.

**Scope.** `Cobra/INCREMENT_03_DEMO.md`: a supplied-grid comparison on
fabrication, structure and deviation, exposed through Hops and through a
file-based fallback, with an offline bundle. The spec was written before
implementation. Roadmap milestone A in `Cobra/ROADMAP.md`.

**Starting state.** HEAD `6b9949c`. Pre-existing uncommitted entries:
` M .claude/settings.json` (the user's hook change, not mine) and
`?? Cobra/INTEGRATION_BRIEF.md`.

**Verification commands** (from `Cobra/`, with
`PY="$(conda info --base)/envs/facade-copilot/bin/python"`):
- `$PY -m pytest tests/ -v` → **182 passed**
- `$PY scripts/run_demo.py` → `runs/demo_gridshell/`, with `result.json →
  checks.all_passed = true`:
  - quad recovery 560 quads (58 + 502), 0 leftover;
  - baseline 202/560 at the default limits;
  - Task 4a statics `as_built` (353.5175 mm, 150 417.43 J) and
    `as_built_unbraced` (608.8246 mm, 506 985.46 J), to 1e-9 relative.
- `$PY scripts/check_hops_adapter.py --live` → PASS over in-process WSGI and
  a real localhost HTTP server; identical to the file run.
  `runs/demo_gridshell/adapter_check.json`.

**Verification levels.** Python: done. Adapter over HTTP: done.
**Interactive Rhino: BLOCKED** — Hops is not installed in Rhino 8 on this
machine, and Rhino was not running. It needs one manual session;
`Cobra/DEMO.md` §3 gives the steps.

**Result on the gridshell (demo preset, all values ASSUMED):** no feasible
candidate within this search.

| Candidate | Panels passing | Max surface deviation |
|---|---|---|
| baseline | 202 / 560 | — |
| glide | 208 / 560 | 496 mm |
| fixed | 195 / 560 | 89 mm |

- Every failing panel fails on flatness alone.
- Without the diagonals, the as-designed deflection goes 353.5 → 608.8 mm
  (this case only).
- No iterate qualified for retention; terminal iterates are labelled as
  such.

**Changes to pre-existing code** — each one needs review:
1. `planarize/guided_projection.py`
   - Opt-in iterate recording, with no change to the numerics; a test shows
     iterate k equals a run truncated at k.
   - **Bug fix:** `fixed` vertices are anchored to their starting positions
     and reinstated each step. They used to target the current iterate and
     drifted 1,430 mm.
2. `statics.py` — **Bug fix:** singular frames are detected (LU pivot ratio
   plus residual). A singular frame previously returned a finite 1.6e16 mm
   deflection as valid.
3. `rhino_io.py` — `recover_quads` extracted, so the file and in-memory
   paths share it; `QuadRecovery.diagonal_edges` added. Loader tests pass.
4. `pattern_explorer.py` — `planarize_mesh` helper (glide / fixed / free).
   `evaluate_pattern_candidate` is unchanged in behaviour.
5. `pattern_visualize.py` — the viewer accepts optional status rows and a
   failing-panel mask. Backward compatible.
6. `hops/component.py` — new `/cobra_compare` endpoint; `/pipeline_run`
   kept.

**New:**
- `src/facade_copilot/workflow/` (inputs, geometry, evaluate, run, export)
- `scripts/run_demo.py`, `scripts/check_hops_adapter.py`
- `tests/test_workflow.py`
- `DEMO.md`, `ROADMAP.md`, `INCREMENT_03_DEMO.md`
- updated `INTEGRATION_BRIEF.md`, `README.md`, `TASKS.md`
- `runs/demo_gridshell/`

**Known limitations, disclosed in the docs:**
- the +z proximity-normal heuristic, which is wrong for vertical façades;
- the unablated normal renormalisation;
- the boundary rule, unsettled and exposed as an option;
- the glide mode violating its outline by up to 496 mm;
- 3D self-intersection not checked;
- one section for all members.

**Side effects of the bug fixes:**
- `scripts/diagnose_implicit_saddle_boundary.py` (post-hoc, Increment 01)
  uses `fixed=`. A re-run would differ from the committed `diagnosis.json`,
  which stays as the historical record.
- Statics now solve through `splu`; the Task 4a reference rows reproduce to
  1e-9.

**Notes for the reviewer:**
- The first `--live` adapter run stalled for over 15 minutes in an
  undiagnosed way (output was buffered). Two later reruns completed in
  about 1 minute. The cause is not established.
- `best_partial` is a diagnostic. Its rule ranks by passing-panel count,
  not by deviation; under the preset it names `a+0_glide_w1`.

## Archived status: Increment 02 and strip repairs closed — 2026-10-08

Codex verdict: A / PASS. Independently verified 154 passing tests and replayed
the complete Increment 02 evidence. Every non-timing metric and saved geometry
matched. The three strip-opening repair findings are closed. See
`.agents/review-log.md` for the structured verdict and limitations.

Increment 02 is a positive result only for its five fixed direction cases.
Retention changes the outcome in C1 and C3; it is not the sole cause of the
positive aggregate. Facade work remains unauthorized by this experiment.

No Increment 02 or strip repair remains pending.

## Archived status: Increment 01 review closed — 2026-10-05

Codex verdict: A / PASS for the round-2 reporting repair. Independently
verified 125 passing tests and complete numerical/geometry reproduction.
See `.agents/review-log.md` for the structured verdict and evidence.

The experiment's terminal-output verdict remains NEGATIVE: neither comparison
candidate is accepted. No further Increment 01 repair is pending. Do not
reinterpret its result or proceed to the facade. The next proposed increment
is a separately specified valid-iterate retention experiment; it has not
started. Preserve the historical evidence and existing uncommitted work.

## Archived checkpoint: Increment 01 — implicit saddle experiment

### Completed request: bounded repair round 2 (2026-10-05)

Round 1 reproduces the saved evidence and passes 119 tests, but has one
remaining reporting defect. See the latest `.agents/review-log.md` entry.
In `Cobra/scripts/run_implicit_saddle.py:297-300`, fidelity/intent filtering
checks direct validity but can still credit an invalid field candidate.
Gate both sides symmetrically: compare scores only if both valid; credit
the sole valid side if exactly one is valid; report neither if neither is.
Test `compare_validity_qualified` itself for all four combinations, giving
invalid outputs deceptively better scores. Preserve the historical metrics,
thresholds, budgets and negative terminal-output verdict. Correct REPORT.md's
ratio: 7.6e-8 L is 7.6 times the 1e-8 L target, not 2.6 times.

Run the canonical suite and reproduce the evidence, then stop for review.
No solver changes, best-iterate selection or real-facade work in this repair.
This is the second bounded repair round; another failed review returns to
the human under the existing protocol.

The user approved this bounded increment on 2026-10-05. Implement only
`Cobra/INCREMENT_01.md`, which specifies the outcomes, comparison and exit
checks. Preserve all existing uncommitted work. Return the evidence and stop
for independent Codex review before advancing.

The preflight below is retained as historical context. `Cobra/TASKS.md` now
records the additive MeshSurface implementation; this old preflight is not
the current work request. This increment does not change that surface API.

## Archived checkpoint: Cobra Task 3 — surface-contract preflight

**Task 2 verdict: A / PASS.** The evidence and independent reproduction are in
`.agents/review-log.md`. Do not alter Task 2 code during this checkpoint.

Before implementing Task 3, resolve one bounded API question from the existing
spec without writing production code: `MeshSurface` is required to accept raw
3D triangle/quad meshes while preserving `.eval(x, y)` and `.project(point)`.
Nearest-point `.project()` is well-defined for an arbitrary mesh, but raw
vertices/faces contain no UV parameterization, and an arbitrary surface need
not be a single-valued z=f(x,y) height field. Therefore `.eval(x, y)` has no
unique general meaning, while the current seed and boundary paths call it.

Return a short evidence-grounded preflight report covering:

1. Every current call site of `.eval()` and `.project()` that Task 3 must
   satisfy, including grid seeding and boundary constraints.
2. Whether the written Task 3 contract can support arbitrary oriented/folded
   triangle and quad surfaces from raw vertices/faces without hidden
   assumptions. Include one compact counterexample if not.
3. The smallest explicit input-contract choice that would make implementation
   testable (for example, required UV coordinates; a height-field restriction;
   or topology supplied separately plus revised boundary semantics), with
   trade-offs. Do not silently choose or implement that contract.
4. A proposed runnable acceptance test for nearest-point correctness and the
   chosen sampling/parameterization semantics.

This is a Class B architectural preflight under the repository stop rule. Do
not edit Cobra production code, install dependencies, use the network, or
proceed to Task 3 implementation until Codex and the human resolve the input
contract.
