
## 2026-08-04T01:21:21Z -- verdict: B (no test runner detected)
The documented browser frontend cannot call the FastAPI service because the cross-origin JSON POST triggers a CORS preflight, but the API provides no CORS headers.
- **high** Cobra/src/facade_copilot/service/api.py: Missing CORS middleware blocks web/viewer.html when opened as documented from a file URL or another local origin.
- [step] Configure FastAPI CORS middleware for the intended local viewer origins (including the documented file/local-server workflow), without enabling credentials unnecessarily. (cites: Cobra/src/facade_copilot/service/api.py: missing CORS middleware blocks the documented browser frontend.)

## 2026-08-04T22:04:45Z -- verdict: B (no test runner detected)
The topology data is internally consistent, but the viewer fails while initializing its controls.
- **high** Cobra/scripts/view_topology_runs.py: TopologyRunViewer.init_controls() calls add_action() on viewer.ui.toolbar. The COMPAS viewer toolbar wrapper exposes its underlying Qt toolbar through .widget and does not provide add_action(), so startup raises AttributeError before rendering.
- [step] Update init_controls() to add and connect Qt actions through self.viewer.ui.toolbar.widget, following the established COMPAS viewer toolbar API. (cites: Cobra/scripts/view_topology_runs.py: invalid viewer.ui.toolbar.add_action() calls)

## 2026-08-04T22:29:10Z -- round cap (2) reached, skipping auto-review

## 2026-08-08T20:47:27Z -- verdict: B (no test runner detected)
The topology viewer uses geometry-style scene options for a Mesh, so vertices and target highlighting will not render as intended.
- **medium** cobra/scripts/view_topology_runs.py: _draw() passes show_points, pointcolor, and linecolor for a compas.datastructures.Mesh. COMPAS MeshObject expects show_vertices, vertexcolor, and edgecolor, so the newly added red target highlighting is ineffective.
- [step] Update _draw() to use show_vertices=True, vertexcolor=vertexcolor or DEFAULT_VERTEX_COLOR, and edgecolor=Color(0, 0, 0). (cites: cobra/scripts/view_topology_runs.py — _draw() uses incorrect MeshObject display-option names.)

## 2026-08-08T21:04:26Z -- verdict: A (no test runner detected)
The only uncommitted change is a new root README.md. Its scope, current-state claims, and link to Noam are consistent with the surrounding repository context; no material correctness or quality issues were found.

## 2026-08-09T00:43:53Z -- verdict: C (no test runner detected)
The vectorization changes introduce an incompatible surface API requirement: pipeline callers documented to provide project()/eval() surfaces now fail unless they also implement project_batch().
- **high** Cobra/src/facade_copilot/planarize/constraints.py: proximity_targets now unconditionally calls surface.project_batch(), and envelope_error in solver.py does likewise. This breaks run_pipeline's documented support for custom/NURBS/mesh-backed surfaces implementing the existing project()/eval() interface. Resolving whether project_batch becomes mandatory or retains a project() fallback requires an API decision.

## 2026-08-09T00:47:31Z -- round cap (2) reached, skipping auto-review

## 2026-08-09 -- Cobra Task 2, verdict: B / FAIL (bounded repair round 1)

Reviewed the complete uncommitted Task 2 state. The existing smoke suite passes
(9/9), and independent reference calculations confirm the vectorized formulas
to floating-point noise. The task is not complete because the claimed reference
test/evidence is absent and the proposed Anderson mode did not demonstrate
acceleration or convergence on the declared case (51.60 s versus 51.33 s plain;
both exhausted 150 iterations; Anderson had worse maximum planarity error).

- **high** `Cobra/src/facade_copilot/planarize/solver.py`: the new Anderson
  path has no durable correctness/convergence test and did not meet Task 2's
  acceleration/validation exit criterion in independent reproduction.
- **medium** `Cobra/src/facade_copilot/planarize/constraints.py` and
  `surface_geometry.py`: comments cite `scratchpad/verify_vectorization.py`,
  but no such reproducible evidence file or equivalent test exists.
- [step] Add fixed reference-equivalence tests, including degenerate geometry.
- [step] Add a reproducible before/after convergence benchmark and correct,
  tune, or withdraw the unsupported Anderson acceleration claim.

Full repair instructions and measurements: `.agents/maxwell-cai-handoff.md`.

## 2026-08-09 -- Cobra Task 2 repair, verdict: A / PASS

Reviewed the complete uncommitted Task 2 state after the bounded repair.
Task 2 passes its checkpoint; Task 3 may begin, subject to its own Class B
checkpoint.

- Independent canonical suite: `27 passed in 30.54s`.
- Durable legacy/vectorized equivalence coverage now includes ordinary inputs,
  zero-length edges, an explicitly asserted zero face diagonal, degenerate SVD
  inputs, isolated vertices, flat surfaces, project-only surfaces, and a
  scalar-only `eval()` surface.
- Independent rerun of `scripts/bench_task2_convergence.py` reproduced every
  non-timing field in `runs/task2_bench/result.json` exactly. Plain relaxation:
  planarity max `0.0197244`, envelope max `0.1002563`, terminal max step
  `0.0006369`. Best tested Anderson variant (`memory=5`, `beta=0.5`): planarity
  max `0.0189212`, envelope max `0.0750098`, terminal max step `0.0041488`.
  The benchmark verdict is correctly `false`: no tested setting met the
  declared improvement criterion, and Anderson remains off by default and is
  documented as experimental/unproven rather than a working speedup.
- The repair also restored compatibility with the documented scalar
  `eval()`/`project()` surface contract and added a regression test.
- `git diff --check` passes. No commit, push, dependency install, network
  access, or test-tolerance weakening was performed.

Known limitation: none of the tested solvers reached the strict convergence
stopping criteria in 150 iterations, although all met the milestone
planarity/envelope tolerances. This is recorded evidence, not a blocker on the
bounded Task 2 implementation.

## 2026-08-09 -- Cobra Task 3 preflight, verdict: C / HUMAN DECISION

Task 3 cannot be implemented literally for arbitrary raw triangle/quad meshes
without selecting a surface-parameterization contract. Nearest-point
`project(point)` is well-defined, but raw vertices/faces do not define
`eval(x, y)`, and current grid seeding plus boundary constraints require a
rectangular, single-valued parameter domain. A closed shell has multiple
z-values at one `(x, y)`; an irregular footprint also leaves parts of its
bounding rectangle outside the surface.

Smallest coherent choices:

1. Restrict inputs to rectangular XY height fields and reject overhangs,
   overlaps, holes, and irregular footprints.
2. Require explicit per-vertex UV coordinates and define `eval(u, v)` through
   that parameterization.
3. Generalize the pipeline contract: arbitrary meshes provide nearest-point
   projection and 3D boundary data, while callers must provide the initial
   coarse topology. This best fits real facade geometry but is an explicit
   change to the written `.eval()` parity requirement.

No Task 3 production code was changed. Awaiting the human contract choice.

## 2026-09-02T22:05:38Z -- verdict: C (test suite failed, exit 1)
```
F..............................                                          [100%]
=================================== FAILURES ===================================
__________________________ test_deliberately_failing ___________________________

    def test_deliberately_failing():
>       assert 1 == 2, "temporary gate verification"
E       AssertionError: temporary gate verification
E       assert 1 == 2

tests/test_TEMP_gate_check.py:2: AssertionError
=========================== short test summary info ============================
FAILED tests/test_TEMP_gate_check.py::test_deliberately_failing - AssertionEr...
1 failed, 30 passed in 31.80s
```

## 2026-09-02T23:46:40Z -- round cap (2) reached, skipping auto-review

## 2026-10-04T20:08:25Z -- verdict: B (test suite (`cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, in /Users/apple/Desktop/DEV/maxwell) passed)
Independently reran the canonical suite: 115 passed. The evidence script completed successfully and reproduced every non-timing metric. One bounded reporting defect remains; the experiment’s negative conclusion is supported.
- **medium** Cobra/scripts/run_implicit_saddle.py:273-303: The convergence comparison counts flatness crossings without checking geometric validity. Independently reproducing direct iteration 26 gives flatness/L = 9.78e-10 but failures in all seven geometric validity checks. Reporting this as iterations-to-target violates criterion 6’s requirement to compare valid outputs. The report acknowledges this limitation, but the machine-readable comparison still credits the invalid mesh.
- [step] Record validity alongside the per-iteration flatness trace and add a validity-qualified convergence comparison, with regression coverage in the existing test_implicit_saddle.py. Preserve the original preregistered results as explicitly labeled historical metrics and update the existing evidence/report to distinguish them from the corrected comparison. (cites: Cobra/scripts/run_implicit_saddle.py:273-303 — convergence credits geometrically invalid outputs)

## 2026-10-05 — Increment 01, repair round 1 review: B / bounded repair remains

The observed-run convergence defect is repaired. The negative terminal-output
verdict remains supported; this is not permission to proceed to the facade.

- Independent canonical suite: 119 passed, 2 warnings in 32.58 seconds.
- Independently reran the numerical evidence with OUT redirected to a fresh
  temporary directory. Every non-timing metrics.json field matches exactly,
  including the historical comparison and the newly recorded validity traces.
  The redirected run wrote metrics and geometry, then exited at the progress
  message's OUT.relative_to(ROOT): the temporary directory is outside ROOT.
  This is a reviewer redirection limitation, not a numerical failure. Figures
  were not regenerated; the submitted comparison.png was visually inspected.
- Direct becomes invalid at iteration 21 and never reaches the flatness
  target while valid. Field-assisted is valid at all 61 samples, reaches
  4.997073864782244e-9 L at iteration 21, then ends at 7.632e-8 L, above
  the 1e-8 L terminal target. No terminal comparison candidate is accepted.
- git diff --check passes. Pre-existing tracked changes remain the topology
  edit, its smoke test and the deleted Rhino lock file; no code was edited
  during this review. This is a repair review, not approval of unrelated work.

Remaining medium finding: scripts/run_implicit_saddle.py:297-300 filters
invalid final outputs asymmetrically. When direct is valid, fidelity and
intent use the historical comparison without checking field validity. A
counterexample made from copied run records (valid direct, invalid field,
field's fidelity and intent values set to zero) awards both axes to field.
This contradicts the function's own stated rule that invalid outputs cannot
win. The current saved experiment is unaffected, but the repair is incomplete.

Repair round 2, unchanged criterion 6: gate each final-output axis symmetrically.
Both valid: compare scores; direct only: direct; field only: field; neither:
neither. Add tests that invoke compare_validity_qualified itself for all four
validity combinations, with invalid candidates assigned deceptively better
scores. Keep the historical comparison and thresholds/budgets unchanged.

Small report correction: 7.6e-8 / 1e-8 is 7.6 times the target, not 2.6 times.
Do not change the experiment to select iteration 21 post hoc. Its temporary
success is evidence for a later bounded solver/iterate-retention study, not
a passing terminal result under this increment's rule.

## 2026-10-05 — Increment 01, repair round 2: A / PASS (reporting repair)

No remaining blocking finding in the bounded repair. Increment 01 is closed
as a reproducible negative terminal-output experiment, not a successful PQ
capability gate. Criteria 5 and 6 do not authorize real-facade progression.

- Canonical command independently rerun from Cobra: 125 passed, 2 warnings
  in 32.19 seconds. Warnings were the expected singular statics fixture and
  sandbox-denied pytest cache write under /Users/apple.
- Inspected the symmetric validity gate and all six new tests, including
  calls to compare_validity_qualified for all four validity combinations.
  Invalid outputs with deceptively better scores cannot win final fidelity
  or intent. Convergence uses per-iteration validity independently.
- Full evidence script rerun through runpy into a fresh temporary directory;
  OUT and ROOT (used for output-path printing) were redirected in memory,
  with no numerical configuration changes. Exit 0, 158.6 seconds, including
  regenerated figures. Every non-timing metric matches the submitted JSON
  exactly. All six OBJ files match byte-for-byte. Inspected the regenerated
  comparison.png: invalid-iteration markers and validity-qualified summary
  are present and consistent with the data.
- Compared against the retained independent round-1 replay: preregistration,
  criteria 2–5 (including traces), and historical comparison are unchanged
  except timing. The reported 7.6x ratio is corrected.
- Evidence replay directory:
  /var/folders/kr/fs1zc3wx1k31kkq_5w1wn34r0000gn/T/cobra-review-round2-piqws1zd
- Submitted metrics.json SHA-256:
  af1941f08184344ff3981b425d92aa104b2b6128f56323d4c99139c25d9201a4
- git diff --check passed. No production or experiment code was edited by
  the reviewer; pre-existing work remains outside this repair's approval.

Supported result: direct never meets target while valid. Field-assisted is
valid at all 61 traced samples and meets target at iteration 21, but its final
max flatness is 7.632e-8 L against 1e-8 L. Neither terminal candidate passes.
The proposed next bounded experiment is retaining qualifying intermediate
meshes under a rule fixed in advance, applied equally to both methods and
tested on several fixed directional fixtures. That proposal is not executed
or retroactively applied to Increment 01 by this review.

## 2026-10-04T21:05:11Z -- verdict: B (test suite (`cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, in /Users/apple/Desktop/DEV/maxwell) passed)
Independently ran the canonical checks: 150 passed, 2 warnings. A targeted reproduction exposed a strip-opening regression despite the passing suite. Full experiment reproduction was stopped before completion. No files were modified.
- **high** Cobra/src/facade_copilot/topology.py:105: The global median-based opening can exceed local clearance and invert existing faces. Reproduction: create a 4×4 seed, remap its x coordinates to [0, 0.01, 1, 2], set z=0, and add strip [4,5,6,7]. The input and HEAD grammar have no inverted faces; the current wrapper produces three, with minimum Newell z=-0.142222. unify_cycles fixes winding consistency but cannot repair these geometric inversions.
- [step] Bound strip displacement by local clearance or backtrack the opening until adjacent faces remain nondegenerate and consistently oriented. Add the nonuniform-grid regression to the already-touched Cobra/tests/test_pipeline_smoke.py and rerun the canonical suite. (cites: Cobra/src/facade_copilot/topology.py:105 — global median-based opening inverts existing faces)

## 2026-10-04T21:24:07Z -- round cap (2) reached, skipping auto-review

## 2026-10-04T21:41:31Z -- verdict: B (test suite (`cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, in /Users/apple/Desktop/DEV/maxwell) passed)
Independently reran the canonical suite: 152 passed, 2 warnings. git diff --check passed. C1 metrics and geometry reproduced exactly; the remaining evidence rerun was stopped after confirming a strip-opening defect.
- **high** Cobra/src/facade_copilot/topology.py: add_strip's bad_faces() checks total Newell orientation and area, which can accept a concave quad. Reproduction: flatten a 4×4 seed, place columns at [0, 0.0022, 0.0111, 1.615] and rows at [0, 0.2131, 0.2155, 0.2695], then add_strip(seed, [1, 5, 4]). The input has zero nonconvex panels; the result has one, with minimum corner cross product −8.4874e−6 despite every Newell z remaining positive. This leaves folded local geometry undetected before densification.
- [step] Extend the opening backstop to reject concave or locally inverted quads and backtrack their moved vertices; add the reproduced L-path case to the existing smoke tests and rerun the canonical suite. (cites: Cobra/src/facade_copilot/topology.py — bad_faces() accepts concave quads with positive total Newell orientation.)

## 2026-10-08 — Increment 02 and strip-opening repairs: A / PASS

No blocking finding remains in the reviewed scope. Increment 02 is accepted as
a bounded deterministic experiment; it does not authorize facade work.

- Canonical suite independently rerun from `Cobra/`: 154 passed, 2 expected
  warnings in 33.23 seconds.
- Full Increment 02 evidence independently replayed into
  `/private/tmp/maxwell-increment02-review`: exit 0 in 504 seconds. Every
  non-timing `metrics.json` field matched exactly; all NPZ arrays matched
  exactly; every retained/terminal OBJ matched byte-for-byte.
- All five cases are comparable. Submitted and reproduced retained iterations:
  C1 field 21 (direct none), C2 direct 23 / field 21, C3 field 21 (direct
  none), C4 field 21 (direct none), C5 field 22 (direct none). The aggregate
  rule reports field-better 5/5, direct-better 0/5, and explicitly keeps
  `facade_work_authorized=false`.
- Interpretation condition: retention itself changes the outcome only in C1
  and C3. C2, C4 and C5 already have qualifying terminal field outputs. The
  positive aggregate therefore supports this fixed five-case experiment, not
  a general PQ or facade claim.
- The three strip-opening repairs pass their targeted regressions: closed-loop
  winding/start invariance, local-clearance protection on nonuniform grids,
  and concave/sliver rejection for the L-path case. The randomized invariant
  test is non-vacuous and verifies returned candidates are convex,
  consistently wound and nonzero-width; unsafe candidates raise the typed
  `StripOpeningError` for enumeration callers to skip.
- `git diff --check` passed. No production or experiment implementation was
  changed during review.

## 2026-10-08T10:48:43Z -- verdict: A (test suite (`cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, in /Users/apple/Desktop/DEV/maxwell) passed)
The only uncommitted change deletes a Rhino lock metadata file (.3dm.rhl); no staged or untracked changes exist. No material issues found. Independently reran the canonical suite: 154 passed in 32.52s, exit code 0, with singular-matrix and sandbox cache-write warnings. Repository status remained unchanged.

## 2026-10-08T10:48:50Z -- verdict: A (test suite (`cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, in /Users/apple/Desktop/DEV/maxwell) passed)
The only uncommitted change deletes a Rhino .rhl lock file; no material correctness or quality issues found. No staged or untracked changes. Independently reran the canonical suite: 154 passed, 2 warnings (singular-matrix test and sandbox-blocked pytest cache write). git diff --check passed.


## 2026-10-15 — ABxM PQ/dual/RL proposal: REVISE before implementation

Scope: research_notes/agent_pq_dual_rl_proposal.md and
research_notes/scripts/abxm_pq_probe.py, checked against local ABxM.Core 1.7.0
source, the supplied Further Instructions PDF, and Cobra topology/planarity
code. This is a proposal review, not approval of Increment 08 or a review of
all pre-existing uncommitted Cobra changes.

Checks:
- PASS numerical reproduction: reran the complete probe using
  /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python.
  All eight displayed proposal rows reproduce at their reported precision;
  the two surface-off rows were run separately via run_primal(w_surf=0).
- FAIL framework-equivalence claim: dual updates vertices before fitting
  planes from the new vertices; uses normalized normal blending rather than
  CartesianAgent's quaternion averaging. No real ABxM trajectory comparison.
- FAIL connected-PQ guarantee: least-squares incident-plane intersection
  with positive regularization does not enforce exact plane incidence.
  Independently projected face corners are planar but need not be shared.
- FAIL general conclusion: the tested fixed configurations do not establish
  that agents cannot finish PQ meshes or that alignment dominates all weights.
  Aligned primal controls remain near machine precision. The dual controls
  degrade to 4.9e-9 (syn) and 1.9e-9 (anti), above the 1e-10 gate.
- INCOMPLETE topology contract: AddAndRemoveAgents only edits agent lists;
  shared mesh edits, conflicting proposals, ID remapping, adjacency rebuild,
  validation and rollback remain unspecified. Strip grammar is not a blanket
  geometric-validity guarantee.
- INCOMPLETE learning contract: horizon/termination, action arbitration,
  bounded feasibility-first reward, coverage constraints and training versus
  deployment evaluation budgets need definition. Shared weights do not prove
  generalisation across mesh sizes.

Recommendation: retain the coupled primal/dual/coarse-agent hypothesis;
revise the representation and transition contract and narrow the empirical
claims before a bounded implementation study. Use one authoritative mesh
incidence structure and commit validated edits atomically. Report independent
planarity, shared-corner consistency, shape validity and target coverage.

Boundaries respected: no production/probe edits, downloads, dependencies,
network access, commits, or topology implementation. Only this review record
was appended. Full Cobra suite not rerun: no implementation changes were
made and this review does not certify the wider workspace.


## 2026-10-17 — Increment 08 targeted review: B / REPAIR REQUIRED

User direction: improve outcomes within Cobra; defer ABM/ABxM and learning
until a scientific comparison is warranted. No ABM implementation authorized
or needed for this checkpoint.

Scope: Increment 08 specification, runner, relevant solve_hybrid assembly,
saved evidence, and the proposed next-step interpretation. This is not a
blanket approval of unreviewed Increments 03-repair through 07.

Verification:
- Canonical suite: 249 passed in 76.24 seconds, one pytest cache-permission
  warning. Interpreter: /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python.
- Independently replayed all four cells with runner OUT redirected to
  /private/tmp/cobra-increment08-review-20261017. All non-timing JSON values
  match exactly; all eight seed/final OBJ files are byte-identical.
- Historical outcome confirmed: 0/4 accepted. This negative outcome remains
  valid for the implemented configurations.

Blocking finding:
- scripts/increment08_boundary_2x2.py:43-53 sets T=V for samples projecting
  to the reference boundary but returns unchanged normals. In
  src/facade_copilot/planarize/tang_hybrid.py:272-277 the weighted normal row
  remains active. Its current residual is zero, but it penalizes n.dot(deltaV)
  in the next step. This is a proximal normal-motion restraint, not zero
  surface attraction as specified. The boundary ablation cannot pass its
  implementation-contract review until this is corrected and replayed.
  Simple check: a competing goal (d-1)^2 gives d=1 with this row removed,
  but adding the retained zero-current-residual row d^2 gives d=0.5.

Bounded repair acceptance criteria for the implementer:
1. Explicitly disable the proximity contribution for masked slide-off
   samples, including boundary-weight overrides, while retaining valid
   surface normals for fairness and other uses. Preserve default behaviour
   for unmasked callers. Do not zero normals as a substitute.
2. Add a meaningful regression verifying that a masked proximity term does
   not resist another objective's normal displacement; verify the unmasked
   term still contributes. Cover boundary weight overrides.
3. Run the canonical suite and replay the four fixed cells with identical
   seeds, settings, gates and budget into a new evidence directory. Preserve
   original results. Report geometry, metrics and changed outcomes, even if
   all four still fail. No tuning or anchoring change in this repair.
4. Correct causal wording: all four failing shows that removing either
   tested restriction did not suffice; it does not establish neither
   contributes. Anchoring failure cannot prove design-layout infeasibility.
   Preserve the underlying termination cause separately from the absence of
   a polished candidate when reporting follow-up evidence.
5. Return for independent review before starting the next experiment.

Next experiment after repair and relevant prerequisite review: freeze a
matched anchoring comparison against the corrected baseline, with explicit
anchor target/weight, fixed solve budget, unchanged geometry gates, coverage
and design-layout displacement measures, and separately reported failure
causes. Preserve rigid rotation freedom if the selected hypothesis requires
it; point-to-seed anchoring and edge-length preservation test different
restrictions. A positive result must satisfy all declared conditions, not
merely prevent shrinkage.

Extended aligned seeds and trimming are a separate study: boundary panel
types, coverage and short-edge treatment must be explicit. Zone B, C/D and
interface checks precede a full-roof qualification; a clean patch does not
qualify singularity regions. The saved singularity preflight also has
boundary_budget.consistent=false, so the topology map is not yet closed.

Only this review record was changed. No solver or experiment code changed;
no new production experiment, installation, network access or commit.


## 2026-10-18 — Increment 08 repair round 1: A / PASS (bounded repair)

Review scope: proximity masking, termination reporting, compatibility and
replay of Increment 08. This closes the 2026-10-17 mask-repair checkpoint;
it does not qualify a roof solution or approve unreviewed earlier increments.

Review method: two fresh-context subagents received neutral artefact/scope
instructions, no parent conversation, expected verdict, previous findings,
or implementer summary. One inspected code and targeted behaviour; the other
reproduced evidence and audited interpretation. Reports were formed separately.
These are Codex-session agents, not a different model/provider. Repository
specifications contain prior conclusions, so this was not a fully blinded
review; shared model biases remain possible.

Criteria:
1. PASS mask semantics: coefficients and RHS zeroed after boundary overrides;
   normals retained for other terms. Two-output projectors unchanged.
2. PASS regressions: masked/unmasked normal movement, boundary override,
   fairness-normal preservation and malformed-mask checks. Code reviewer ran
   15 targeted tests and additional mixed-mask cases. Free motion
   0.04302147491094235 m; unmasked boundary restraint 9.58366708168159e-10 m.
3. PASS suite: parent ran canonical absolute-interpreter command; 255 passed
   in 74.72 seconds, one pytest cache-permission warning.
4. PASS replay: evidence reviewer independently ran masked and legacy modes
   to /private/tmp/cobra-blind-review-masked and
   /private/tmp/cobra-blind-review-legacy. For each mode, eight OBJ and four
   PNG files match the respective saved evidence byte-for-byte. Masked JSON
   matches excluding timings; legacy matches excluding timings and the new
   termination field. Parent also confirmed original non-timing results and
   all eight OBJ files against the 2026-10-17 independent replay.
5. PASS reporting repair: underlying termination retained; causal language
   appropriately narrowed. H2f area loss independently corroborated across
   twelve saved h2500 finals: 331.414 -> 217.888–258.004 m², loss 22.151–34.255%.

Findings to address before the next coverage-sensitive study (not new
blocking conditions imposed on the completed mask repair):
- P2, scripts/increment08_boundary_2x2.py:106–108: outline_gap uses the u
  coordinate from closest projection onto the surface, then forces v=0.
  It is a correspondence distance, not nearest distance to the outline.
  The existing curve projector gives B 10,178.487 mm versus reported
  10,855.642 mm, D 7,828.322 versus 7,992.222 mm. Parent corroborated these
  values. Relabel historical metric explicitly; use a declared, validated
  coverage measure for the next study. Neither vertex-only measure proves
  continuous bidirectional coverage. The alternative six-step projection
  is not a global minimization certificate. Current rejection unaffected.
- Low, runner metadata: projector variant (masked/legacy) is absent from
  results JSON. Record variant and effective configuration for future runs.
- Low, runner output default: --slideoff legacy without --out writes to the
  repaired evidence directory. Require explicit replay output or separate
  variant-specific destinations; preserve existing evidence.

Scientific conclusion remains 0/4 for this bounded experiment. The boundary
factor is a combined treatment (corner release, outline-force removal and
proximity masking), not an isolated force ablation. H2f shrinkage means its
small-patch geometric success cannot stand in for matched-coverage success.

Next: prepare the anchoring comparison specification with explicit metrics,
coverage and displacement contract, fixed budget and conditional conclusions;
resolve the above measurement/provenance issues in that preparation. Relevant
Increment 07 review remains pending before relying on it as a qualified
control or advancing broader topology work. No new solves were authorized by
this review beyond reproductions; no anchoring/topology experiment was run.

Only this review log was appended. Production code and historical evidence
unchanged; no installation, network, commit or push.


## 2026-10-22 — Strategy/documentation revision: verification record

User requested a methodical execution strategy and project-document updates
based on Claude's findings, retaining a tool useful through evolving workflows.
This is a documentation self-check, not an independent review of an authored
implementation and not a passing P0/P1 checkpoint.

Updated: Cobra roadmap, active task queue, architecture, README, decision
record, method/topology catalogue status notes, and the current handoff.
Added `Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md` as the next bounded Class B
task. Historical experiments and their gates are preserved. The active handoff
now reflects the already-passed Increment 08 repair and the qualified
Increment 07 review; no new scientific pass is granted.

Evidence inspection: read the scratch optimizer/remesh scripts and saved
results. Independently recomputed 62/88 panels below the 0.75 m edge threshold
from the saved optimizer-probe geometry. Did not rerun or certify its optimizer
timings, and did not replay the three remesh solves in this documentation task.
Primary research sources were read through web browsing and linked in the
decision record; no dependency was installed and no downloaded code was executed.

Checks after the substantive documentation edits:

- Canonical absolute-interpreter suite from Cobra: 255 passed in 64.08 seconds.
- Local Markdown checks: 9 updated documents, 41 local links, no missing
  targets/anchors or unclosed code fences.
- `git diff --check`: clean.

No production numerical code, test tolerance, acceptance contract or Rhino
geometry was changed. Existing uncommitted work is preserved. No installation,
hosting, upload, commit or push. Increment 09 remains specified, not executed;
its proposed runner and test entry points do not yet exist.


## 2026-10-24 — D3/D4 repair review: B / REPAIR REQUIRED

Scope: the complete Cobra uncommitted diff plus the untracked
`REPAIR_D3_D4.md`, against its frozen criteria 1–12. Reviewed directly in
the Codex session; no nested reviewer or implementer self-review substituted
for execution. The implementer's narrative was available, so this was not
a blinded review. No production code or test was modified.

Review base: Cobra commit `4269ff93e2ccc2669da1ac44d96dbdd8b914505a`.
Both Maxwell and the nested Cobra repository track overlapping files. The
repair diff was taken from Cobra, not inferred from Maxwell's older diff.
Repository ownership, hooks and commit history were left unchanged.

### Verdict by criterion

| # | Verdict | Independently checked evidence |
|---|---|---|
| 1 | PASS | Valid forward/reversed lifted-centre seeds at 30° and 51° have only valid recorded iterates. Baseline reversed runs have 0/60 valid iterates. |
| 2 | PASS | At 51°, both windings terminate `blocked by validity` at iteration 14; final-coordinate maximum difference 1.9984e-15 m, below 1e-9. At 30°, both converge at 22; difference 6.9500e-13 m. |
| 3 | PASS, measured | Forward outputs, full histories and termination match baseline bit-for-bit on both constructed cases and C2 hyperboloid; C2 converges at 104 iterations in both versions. See reproducibility note below. |
| 4 | PASS | New result fields report global reference reversal and disagreeing face count; parameterized tests exercise both orientations. |
| 5 | PASS | One reversed face is counted and remains visible as invalid in the mixed-winding fixture; all-valid is not reported. |
| 6 | PASS | Missing either or both deviation limits blocks feasibility; missing gates are separate from failed gates. |
| 7 | PASS | Declared-and-met limits permit feasibility; exceeded surface/boundary limits fail. Independent workflow run with both generous limits recommends the baseline. |
| 8 | PASS | An absent structural limit retains `not_assessed` / no structural-feasibility claim without itself blocking geometry eligibility. |
| 9 | FAIL — partial implementation | End-to-end recommendation blocking and `limits_not_declared` work. The best-partial export/viewer label omits the unassessed gates, contrary to the required labeling. |
| 10 | PASS, inspected scope | No historical run output was rewritten or rescored in this review; the repair changes no saved run file. Signature-version change prevents reuse of old-verdict bundles for new requests. Ignored historical files have no Git baseline, so this is not a certification of every prior filesystem event. |
| 11 | PASS | Canonical suite: **267 passed in 53.43 seconds**, absolute interpreter, `-m pytest tests/ -q` from Cobra. |
| 12 | PASS, observed scope | No dependency installation, network access, commit, Rhino bake or new roof solve in this review. Only synthetic controls/workflow checks were run. No dependency changes in the repair diff. |

### Blocking finding — P2, criterion 9

`Cobra/src/facade_copilot/workflow/export.py:132–133` returns early with
`best partial (not feasible)`, bypassing `blocking_text`. The actual viewer
payload for that candidate contains no missing-limit names. The same helper
supplies the `.3dm` candidate label. On the existing 25-panel synthetic
workflow fixture, `best_partial` is `baseline`, both deviation gates are
unassessed, and the exported label is exactly that generic string.

`Cobra/tests/test_workflow.py:339` explicitly exempts the best-partial candidate
from its label assertion (`or c.candidate_id == res.best_partial`). Therefore
the green suite does not establish criterion 9. The feasibility safety gate
itself is repaired: this candidate is not falsely recommended.

Reproduction (from Cobra; exits 1 with the criterion-9 assertion):

```sh
PYTHONPATH=src:tests /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import test_workflow as t
from facade_copilot.workflow import from_arrays, run_workflow
from facade_copilot.workflow.export import _status_label
v, f, lines = t._saddle_grid()
r = run_workflow(from_arrays(v, f, lines, units='mm'),
                 t._quick_inputs(**t._LOOSE_FAB))
c = r.candidate(r.best_partial)
label = _status_label(r, c)
print(r.outcome, c.candidate_id, c.gates['unassessed'], label)
assert all(g in label for g in c.gates['unassessed']), 'criterion 9'
PY
```

### Bounded repair request (round 1; same criteria)

1. Include the failed/unassessed gate explanation for best-partial export
   labels as well as other rejected candidates. Keep “not feasible” explicit;
   do not alter feasibility, numerical constraints or history.
2. Remove the test exemption. Assert both missing gate names in the actual
   best-partial viewer payload, and cover a case with only one missing limit.
   Preserve the distinction between failed and unassessed gates.
3. Rerun the canonical suite and targeted reproduction, then return for review.
   Do not proceed to Increment 09 or change the acceptance criteria.

### Additional verification and nonblocking notes

- Loaded the baseline solver directly from `git show 4269ff9:...` into an
  isolated in-memory module and used the existing test fixtures. No worktree
  checkout/reset was needed. The exact constructed fixture is
  `tests/test_tang_hybrid.py::_lifted_centre_grid`, with `_guard_solve` settings
  at 30°/51°; C2 is `test_hybrid_recovers_a_perturbed_circular_principal_net`.
  Compared arrays via `numpy.array_equal`, complete `history` equality,
  termination and iteration counts. The repair's criterion-3 comparison
  script is still described as scratch-only: retain a repo-owned reproducible
  check before relying on this as a long-term regression guarantee.
- Independently exercised missing-both, missing-boundary-only and
  both-declared workflow cases. The first two recommend nothing; the last
  recommends the same baseline. Ordinary candidate labels name the missing
  gates; the best-partial exception is the defect above.
- The `GATE_SEMANTICS = 2` signature change is a justified compatibility
  measure within D4. Identical inputs give different pre/post-repair signatures;
  existing cache/export tests pass. Add a direct semantics-version regression
  when maintaining this path, so future gate changes cannot silently serve
  an old recommendation.
- `git diff --check` passes. Interactive Rhino behavior was not exercised.
- The settings file found is `maxwell/.claude/settings.json`, not
  `Cobra/.claude/settings.json`. The canonical `.review-test-command` also
  lives in Maxwell; its relative `cd Cobra` must be resolved from that parent.
  Direct review here did not require enabling hooks or relaxing permissions.
- The new HANDOFF repeats stronger scientific claims than the reviewed
  decision record: near-99% area does not establish coverage or isolate an
  irregular-vertex effect; the scratch optimizer comparison does not prove
  universal method superiority; allowing surface changes changes the feasibility
  problem. Reconcile these in later documentation maintenance, not by changing
  this repair's numerical scope.

Source identity at review:

```text
REPAIR_D3_D4.md SHA-256 5ca8e942664eff04520513ab313111c0068977c378c10476a98cd36e47085f7d
tang_hybrid.py SHA-256 bf5c787d495a9f8932fb946b4569f9a59a75244a75a4a5618514b75d08279765
evaluate.py    SHA-256 d671955b0b8551613370b34dc4f3aa86ab8c29f6d4931edd99f6392d35b866fd
export.py      SHA-256 ea8811a1664d1271df3493f1b9310a01f72a70ce785bcc54eb7df0e8a29cdec0
```

Only this review-log entry was written. Production files, tests, historical
evidence, repository ownership and settings are unchanged. The next action is
the bounded criterion-9 repair, not a commit or the next research increment.
