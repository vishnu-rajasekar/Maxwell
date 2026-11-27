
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


## 2026-10-24 — D3/D4 re-review against recreated repository HEAD: B / REPAIR REQUIRED

User-directed scope: read `Cobra/HANDOFF.md` §8; review `git diff -- Cobra`
and the untracked `Cobra/REPAIR_D3_D4.md` against criteria 1–12; run
`.review-test-command`; use a temporary worktree of HEAD for the pre-repair
baseline; remove it afterward. No source/test/document edits or commits.
Stale pushed-history/branch statements in HANDOFF §7–8 were disregarded as
instructed. No remote or private-history investigation was performed.

Baseline: `75da1df45efb1abc36262852d4d16af5a70d97b8` (HEAD), not retired
`4269ff9`. The repair still contains the same unresolved criterion-9 issue.
This is a re-review of the same pending implementation after repository
recreation, not evidence of another implemented repair round failing.

### Verification performed

- Read the complete Cobra diff, the complete repair specification and its
  implementation return, local agent instructions and active handoff.
- Executed the exact non-comment command in `.review-test-command` from
  Maxwell: `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`.
  Conda base resolved to `/usr/local/Caskroom/miniconda/base`.
  **267 passed in 52.86 seconds.**
- Created detached HEAD worktree
  `/private/tmp/cobra-d3d4-review-jBraQZ/baseline`. Ran all 12 new tests against
  its pre-repair package while reading the tests from the working tree;
  no tests were copied or edited. Explicitly imported and checked the baseline
  package path before pytest collection, avoiding accidental use of the
  working-tree package. **12 failed, 43 deselected in 2.24 seconds.**
- These failures are not all behavioral: five D3 tests first fail on missing
  result fields; one D4 test on a missing field and another on a missing helper.
  Separate behavioral checks establish that baseline reversed runs record
  0 valid iterates out of 60, baseline missing-limit gates permit feasibility,
  and the baseline end-to-end test wrongly recommends a candidate.
- Compared the same constructed and C2 fixtures in separate processes importing
  the worktree and working-tree engines. Coordinates, complete histories,
  termination and iteration counts agree exactly for forward inputs. A
  supplemental in-memory HEAD-blob check also compared literal `V.tobytes()`:
  float64 bytes match for both constructed fixtures and C2.
- Independently exercised missing-both, missing-boundary-only and both-declared
  workflow cases and inspected the actual viewer payload, not only summary JSON.
- Verified the temporary worktree was clean, removed it with
  `git worktree remove`, removed its empty temporary parent, and confirmed
  `git worktree list` contains only the original Maxwell worktree.

### Verdict per frozen criterion

| # | Verdict | Evidence |
|---|---|---|
| 1 | PASS | Forward and reversed valid fixtures retain valid recorded iterates at both 30° and 51°. Reversed baseline behavior independently fails this condition (0/60 valid). |
| 2 | PASS | At 51°, forward/reversed terminate `blocked by validity` at iteration 14, with maximum coordinate difference 1.9984e-15 m (<1e-9). At 30°, both converge at 22 with difference 6.9500e-13 m. |
| 3 | PASS | Constructed forward fixtures at 30°/51° and C2 match HEAD exactly in coordinates, histories and termination; iteration counts are respectively 22, 14, 104. Literal float64-byte comparison also passes. |
| 4 | PASS | Result reports the flip flag and disagreement count; reversed uniform fixtures report `True, 0`; current parameterized tests pass. |
| 5 | PASS | Mixed-winding test reports one disagreeing face and does not report all-valid; its direct seed check identifies the reversed face. |
| 6 | PASS | Missing surface, boundary, or both limits returns non-feasible, with unassessed gates separate from failures; all three tests pass and fail behaviorally before repair. |
| 7 | PASS | Declared-and-met limits permit feasibility; exceeded limits fail. Independent generous-limit workflow recommends the baseline. |
| 8 | PASS | Existing structural-limit assertions pass: absent structural limit is unassessed and not claimed, without itself blocking geometric eligibility. |
| 9 | FAIL | Recommendation blocking and `limits_not_declared` work. Best-partial export/viewer label still omits the unassessed gate names, both when one limit and when both limits are missing. |
| 10 | PASS within observable scope | 582 historical run files retain identical aggregate content/path hash at verification checkpoints. No historical results were rescored or written by this review. Ignored files have no historical Git baseline, so prior filesystem events cannot be certified from the diff. |
| 11 | PASS | Exact canonical command: 267 tests pass. `git diff --check` also passes. |
| 12 | PASS within observable scope | No dependency install, network request, commit, Rhino bake or new roof solve; only synthetic checks and the explicitly requested temporary worktree. |

### Findings by severity

**P2 — criterion 9 remains unmet.**
`Cobra/src/facade_copilot/workflow/export.py:132–133` returns
`best partial (not feasible)` before `blocking_text` can name the missing
limits. `_viewer_payload` uses this text without another missing-limit field;
the export helper also supplies candidate labels in `.3dm` output.
On the 25-panel synthetic fixture, the best partial is `baseline` and the
viewer has neither `surface_deviation` nor `boundary_deviation` despite both
being unassessed. With only the boundary limit missing, that name is still
absent. Supplying both generous limits correctly recommends the same baseline.

`Cobra/tests/test_workflow.py:339` explicitly exempts best-partial candidates
from its label assertion. That is why the full suite is green despite the
frozen criterion failing. This is an explanation/coverage defect, not continued
false recommendation: the feasibility guard now rejects these candidates.

No additional blocking finding was identified in the scoped diff. The
`GATE_SEMANTICS` signature change is justified within D4 to prevent an older
recommendation bundle being reused under new gate semantics. The criterion-3
comparison remains absent as a permanent repo-owned regression script;
independent checks above verify this revision, not future changes. Interactive
Rhino was not exercised because this scope prohibits baking.

### Repair handoff — unchanged criteria, no scope expansion

Include failed/unassessed reasons on the best-partial export label; remove
the test exemption; test the actual best-partial viewer payload with both
missing limits and with just one missing limit. Preserve “not feasible” and
the failed-versus-unassessed distinction. Rerun the canonical suite and return
for review. Do not start Increment 09, change solver equations/gates, rewrite
historical evidence or commit as part of this repair.

### Integrity and cleanup record

```text
git diff -- Cobra SHA-256:
78ef60432fc4f134294e19f631f74b1525f26f2b8162792c57796f0f4c91d024
REPAIR_D3_D4.md SHA-256:
5ca8e942664eff04520513ab313111c0068977c378c10476a98cd36e47085f7d
582 run files, sorted (relative path, SHA-256) JSON aggregate, unchanged:
9e08343004cf253813cf8413b4ff93e40dbbaa5083226f2467b3e9d29acfee22
12 initially changed/untracked files, same aggregate method, unchanged:
3a66962963fba013b5a1a60d71b5b0da9b8cb4b019a556b8ac31ef1a51f0abac
```

Only this review-log entry was appended. All source, tests, other documents,
settings and saved results were preserved. The temporary checkout and its
empty parent directory are removed; their tracked contents remain recoverable
from HEAD. No worktree or background review process remains.


## 2026-10-24 — D3/D4 repair round 1 re-review: B / REPAIR REQUIRED (criterion 9, .3dm labels)

Scope: the complete current `git diff -- Cobra`, the untracked
`Cobra/REPAIR_D3_D4.md` including “Repair round 1,” and the preceding HEAD-based
D3/D4 review. HEAD remains `75da1df45efb1abc36262852d4d16af5a70d97b8`.
Criteria 1–12 are unchanged. This is the review of the first implemented repair
round: the earlier best-partial viewer omission is fixed and verified, but
the explicitly flagged layer-name truncation causes an actual export failure.

### Verification

- Ran the exact `.review-test-command` from Maxwell:
  `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`.
  **269 passed in 53.42 seconds.**
- Reviewed the removed best-partial test exemption and both new viewer-payload
  cases. In a separate process, restored only the previous label behavior in
  memory: the three affected tests fail (3 failed, 33 deselected, 0.99 seconds).
  No source or test file was edited for this negative control.
- Rechecked literal float64-coordinate bytes, complete history and termination
  against HEAD's solver loaded in memory. Both constructed forward cases
  (30°, 51°) and C2 match exactly, at 22, 14 and 104 iterations. Solver/evaluate
  source hashes and their full diff remain unchanged from the preceding
  worktree-based review; its baseline-winding behavioral evidence still applies.
- Ran five synthetic workflow cases: both limits missing; only boundary limit
  missing; fabrication failure with both missing; fabrication plus deflection
  failure with both missing; both limits declared and generous.
- For each case, exercised the actual `bake_3dm` file-export function, wrote
  a synthetic `.3dm` under a new temporary directory, read it with rhino3dm,
  and inspected its persisted candidate layer names. This was headless file
  serialization, with no Rhino application/document modification or live bake.
  The temporary files and directory were automatically removed afterward.
- Compared 207 tracked Cobra/source/test/doc files plus the untracked repair
  spec (208 files total) and all 582 saved run files at checksum checkpoints;
  both aggregates remain unchanged. `git diff --check` passes.

### Verdict per criterion

| # | Verdict | Evidence |
|---|---|---|
| 1 | PASS | Canonical winding tests pass for both orientations and both angle limits; unchanged solver and tests retain the preceding HEAD baseline comparison. |
| 2 | PASS | Reversed-guard fixture still passes: both windings block at iteration 14 with the previously verified difference 1.9984e-15 m, below 1e-9. |
| 3 | PASS | Fresh HEAD comparison gives identical float64 bytes, complete histories and termination on both constructed forward cases and C2. |
| 4 | PASS | Flip/disagreement reporting tests pass; no change to the result fields or winding implementation. |
| 5 | PASS | Mixed-winding test passes and continues to report the reversed face as invalid. |
| 6 | PASS | All missing-surface/boundary/both gate tests pass; observed missing-limit workflows recommend nothing. |
| 7 | PASS | Supplied-limit pass/fail tests pass; the independent generous-limit workflow recommends baseline. |
| 8 | PASS | Existing absent-structural-limit behavior remains correct; declaring a very low deflection limit independently produces a structural-limit failure. |
| 9 | FAIL, partial repair verified | Viewer `status` and status row now name all missing gates without the exemption, including the best partial. Persisted `.3dm` labels still truncate a missing gate name in a supported mixed-failure case. |
| 10 | PASS within observable scope | All 582 saved run files retain identical path/content aggregate. No historical result was written or rescored. |
| 11 | PASS | Exact canonical command: 269 passed in 53.42 seconds. |
| 12 | PASS within observed scope | No dependency install, network, commit, new roof solve or live Rhino bake. Only synthetic controls and temporary headless serialization checks were used. |

### Finding by severity — P2, criterion 9

`Cobra/src/facade_copilot/workflow/export.py:209–210` applies `label[:120]`
after placing the candidate ID, failed checks and verbose missing-limit
explanations into one string. The viewer fix at line 133 is correct, but
the saved `.3dm` can lose an entire missing-gate name.

Reproduced using the existing 25-panel synthetic saddle fixture and
`_quick_inputs` with:

```text
fabrication.max_flatness_mm = 1e-9
fabrication.min_edge_mm = 0.0
structure.max_deflection_mm = 0.001
deviation limits omitted
```

The baseline is the best partial, fails `fabrication` and `structural_limits`,
and has both deviation gates unassessed. Its full candidate label is 163
characters. After actual file write/read, the layer name is exactly:

```text
baseline | best partial (not feasible: fabrication, structural_limits, surface_deviation (no limit declared), boundary_d
```

`boundary_deviation` is absent. The same name is lost on two other candidates
in this case. The viewer retains the complete explanations and the candidate
is correctly not recommended, so this is a persisted explanation defect,
not a false-feasibility regression.

The simpler cases reported by Claude do work: with only missing limits, the
best-partial full label has 132 characters and both gate names survive the
cut; with one fabrication failure, both names survive but the second
explanation is shortened. Those examples do not bound the supported
combination of fabrication and structural failures demonstrated above.

The 120-character truncation existed before round 1. Its consequence now
directly intersects the unchanged requirement that export labels name
unassessed gates, and the current user explicitly requested its review.
Calling the risk pre-existing does not establish criterion-9 compliance.

Minimal reproducible check (from Maxwell; temporary synthetic export only):

```sh
PYTHONPATH=Cobra/src:Cobra/tests /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import rhino3dm as r3
import test_workflow as t
from facade_copilot.workflow import from_arrays, run_workflow
from facade_copilot.workflow.export import bake_3dm
v, f, lines = t._saddle_grid()
r = run_workflow(from_arrays(v, f, lines, units='mm'), t._quick_inputs(**{
    'fabrication.max_flatness_mm': 1e-9,
    'fabrication.min_edge_mm': 0.0,
    'structure.max_deflection_mm': 0.001}))
with TemporaryDirectory(prefix='cobra-layer-check-') as td:
    p = Path(td) / 'synthetic.3dm'
    bake_3dm(r, p, 1e-3)
    model = r3.File3dm.Read(str(p))
    name = next(l.Name for l in model.Layers
                if l.Name.startswith(r.best_partial + ' | '))
    print(name)
    assert 'boundary_deviation' in name, 'criterion 9: missing gate truncated'
PY
```

### Bounded repair round 2 handoff

Preserve the verified viewer fix. Make the persisted `.3dm` candidate labels
retain essential failed/unassessed gate names when several checks fail;
avoid blindly truncating the explanation. The choice of concise label
formatting or another complete export representation must preserve the
criterion's visible missing-gate distinction and candidate identity.

Add an actual temporary `.3dm` write/read regression for the mixed-failure
case above, as well as the simple missing-both and missing-one cases. Assert
gate names on the persisted layers, not only the untruncated Python string.
Keep outcome/feasibility/solver logic and historical results unchanged. Run
the canonical suite and return for review before Increment 09 or any commit.
This is the second bounded repair opportunity under the existing protocol;
another failed implemented repair returns to the user for a decision.

No other blocking finding was identified in the scoped diff. There is no
full-roof or fabrication qualification implied by this review.

### Integrity

```text
HEAD: 75da1df45efb1abc36262852d4d16af5a70d97b8
git diff -- Cobra SHA-256:
4e763f666988eccefdece90689e4295f5cac492d4e5e1ba1e02b8d2dbc855ac8
REPAIR_D3_D4.md SHA-256:
88c944721674e6688ecb9bb26594316b09dfcb768de050b2ebe4ad8233f8ce8b
208 Cobra/source/test/doc/spec files aggregate, unchanged:
36e69d6477f516719bc0c567240b1c0db05145489f1e01c930b16eb044f39c08
582 saved run files aggregate, unchanged:
9e08343004cf253813cf8413b4ff93e40dbbaa5083226f2467b3e9d29acfee22
```

Only this review-log entry was appended. Source, tests, other documents,
settings, history and saved evidence were preserved. No worktree was needed
for this round; the previous review's temporary worktree remains removed.

## 2026-10-24 — D3/D4 repair round 2 re-review: PASS

Scope: current `git diff -- Cobra`, untracked `Cobra/REPAIR_D3_D4.md`
including “Repair round 2,” and the round-1 review entry immediately above.
HEAD remains the pre-repair baseline (`75da1df45efb1abc36262852d4d16af5a70d97b8`).
Criteria 1–12 are unchanged. The round-2 change removes the fixed 120-character
cut from persisted candidate layer names and adds `.3dm` write/read regression
coverage.

### Verification

- Ran the exact `.review-test-command` from the Maxwell root:
  `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`.
  **272 passed in 53.89 seconds.**
- Independently reproduced the prior mixed-failure case on the existing
  synthetic 25-panel saddle: `max_flatness_mm=1e-9`,
  `min_edge_mm=0.0`, `max_deflection_mm=0.001`, with both deviation limits
  omitted. Wrote a temporary `.3dm` with `bake_3dm`, read it using
  `rhino3dm.File3dm.Read`, and verified all four candidate layer names retain
  their failed and unassessed gate names. The best-partial label persisted as
  a complete 163-character name, ending in `0/25 panels`; no Rhino session was
  opened. Temporary files were removed automatically.
- Reviewed the new regression test's three cases: both limits missing; only
  the boundary limit missing; and the mixed fabrication/structural failure
  with both limits missing. It checks persisted layer names after file
  readback, including identity, gate names, and panel count.
- The solver, evaluation and other D3/D4 logic remain unchanged from the prior
  review. The prior HEAD comparisons, guard controls, and unchanged `runs/`
  evidence therefore remain applicable. `git diff --check` is clean.

### Verdict per criterion

| # | Verdict | Evidence |
|---|---|---|
| 1 | PASS | Both-winding validity guard tests pass; baseline behavioral comparison recorded in the earlier HEAD-based reviews. |
| 2 | PASS | Reversed guard fixture still blocks at the same iteration for both windings, with the prior measured geometry difference below `1e-9`. |
| 3 | PASS | The forward-winding solver implementation is unchanged; prior direct HEAD comparison was bit-identical on the constructed controls and C2. |
| 4 | PASS | Winding flip and disagreement reporting tests pass; implementation is unchanged. |
| 5 | PASS | Mixed-winding seed remains visible as invalid; implementation and test are unchanged. |
| 6 | PASS | Missing deviation limits block feasibility and remain separately listed as unassessed; tests pass. |
| 7 | PASS | Declared limits still pass/fail by their values; generous-limit workflow still recommends a feasible candidate. |
| 8 | PASS | Missing structural limit keeps its separate not-assessed semantics; existing and declared-limit checks pass. |
| 9 | PASS | Viewer labels name missing gates; independent mixed-failure `.3dm` round-trip retains candidate identity, both failures, both unassessed limits, and panel count. New three-case persisted-label tests pass. |
| 10 | PASS within observed scope | Prior checksum comparison found all 582 saved run files unchanged; this repair changes only export naming and its tests. |
| 11 | PASS | Canonical suite: 272 passed in 53.89 seconds. |
| 12 | PASS within observed scope | No install, network, commit, roof solve, or interactive Rhino bake. Only synthetic in-memory workflow and temporary headless `.3dm` serialization were used. |

### Findings

No blocking or lower-severity finding remains in the reviewed D3/D4 scope.
The original 120-character truncation failure is fixed for the reproduced
case, and the new tests cover it after actual serialization and readback.
This does not establish full-roof feasibility, fabrication readiness, or how
long names appear in Rhino's interactive layer panel; those were not tested
and are outside these criteria.

Only this review-log entry was appended. Source, tests, spec, settings, history
and saved evidence were preserved. No commit was made.



## 2026-10-25 — Increment 09 / roadmap P0 — independent Codex review: FAIL / REPAIR REQUIRED

**Verdict: FAIL / bounded repair required. P1 is not ready to implement.**
This is the initial review of the submitted Increment 09 work, not a repair
round. The user's three-round repair limit in `.agents/RUN_PLAN.md:10`
overrides the older two-round rule. Repair P0 and re-review before starting
P1. Nothing found here requires reopening Increment 08's passed mask repair,
D3/D4, or another earlier closed increment. Earlier integration/export debt
still belongs at P3. The missing non-quad replay remains a disclosed P5 limit.

### Verdict by required part

| Criterion | Verdict | Evidence and limits |
|---|---|---|
| A — Freeze baseline and source/input identity | PASS, bounded | Both a and d have 143 files matching their manifests. All ten completed seeds, finals and case records are byte-identical a → d. The numerical solver sources are unchanged between the folders; only the preflight, coverage and node diagnostics changed. Ten solves / 196.2 s are recorded, within budget. Three H1 passes and seven negative roof/remesh outcomes retain their original verdicts. The non-quad principal-guided mesh and missing optimizer-run geometry are explicitly unresolved. This review verified and rescored saved geometry; it did not rerun the ten baselines. |
| B — Define and test measurement contract | FAIL | Required examples and refinement checks pass, but the saved contract describes a different coverage rule from the implementation; the reported area percentile also ignores area weights. Guide/boundary tolerances and coordinate conditioning are not specified in the proposed contract. |
| C — Specify one bounded P1 intervention | FAIL | The first feasible-bound example is independently valid, and the proposed active-set direction, legacy control, final-stage constraints, cancellation and retention are present. However, redundancy is mistaken for contradiction, and exact configurations/tolerances and the second fixture are not frozen. |
| Runnable acceptance and handoff | FAIL despite passing commands | Full suite 288 passed; focused suite 16 passed; d returns VERIFY PASS. But the verifier accepts invented settings and impossible iteration counts, failed diagnostic/reproduction claims, and some false geometry gates. Passing this verifier does not establish the promised acceptance checks. |
| Scope / Class B boundaries | PASS | No existing solver/workflow source changed. Roadmap additions reflect the run plan. No install, network, commit, new baseline replay, Rhino action, or new evidence folder under runs was performed in this review. Only this review log was changed. |

### Findings by severity

1. **P1 — Verify the declared settings and measured verdicts, rather than merely their presence.**
   `Cobra/scripts/increment09_preflight.py:963` checks only that `config` is
   non-null; it never compares effective settings/iteration budgets with the
   planned case. `:966` checks only agreement between a saved Boolean and saved
   gate Booleans. `:990` ties reloaded flatness to a gate only when its name is
   exactly `planarity_after_export`; H1/SYN use another name. `:1006` returns
   success without checking diagnostics, reproduction results or the
   optimizer rescoring. A temporary synthetic bundle with a proper manifest,
   `config={"not_a_solver_setting": true}`, 999999 iterations, failed
   diagnostics, failed reproduction, and a false flatness gate on planar
   geometry returned `ok=True`, with no warnings. This is a failure-path probe,
   not a claim that the submitted d bundle contains those faults. Freeze and
   compare each case's effective configuration and iteration budget, check
   inventory/status consistency, recompute the required verdict/history
   checks, and flag unresolved cases explicitly. Add regression tests for
   these paths. Preserve timeout/unreproducible outcomes as scientific data,
   while making them visible in verification.

2. **P1 — Make the comparison contract describe the actual coverage rule.**
   `Cobra/scripts/increment09_preflight.py:118` through `:126` (also saved in
   d/contract.json) define a nearest-offset split, a sideways tolerance, and
   coverage however far away the panel lies. `Cobra/src/facade_copilot/coverage.py:212`
   through `:220` instead require a normal-line triangle hit within a finite
   reach and twice the nearest distance; `tol` is unused (`:194`). A lifted
   sheet beyond the reach therefore contradicts the contract's unlimited
   departure rule. Gap/overhang are whole nearest distances for missed hits,
   not the stated sideways components. The coverage module's opening text
   (`:16`) is also stale. Choose and document one rule, including reach,
   tolerance, tilt behavior and units, and test its boundary cases. Complete
   the required guide/boundary tolerances, conditioning guard and intended
   reference versus optional edited surface versus panel definitions before
   calling this a frozen contract. Existing historical verdicts must remain
   unchanged.

3. **P1 — Distinguish redundant equations from contradictory constraints in P1.**
   `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:98` says to detect redundant
   exact rules and report a contradiction. Redundancy can be fully feasible:
   four locked coplanar corners are one example. In the legacy edge-incidence
   formulation, every quad's four plane equations sum identically to zero;
   an independent Jacobian calculation on a square gives rank 3 for those
   four rows. Carrying these dependent rows into the proposed ordinary KKT
   matrix makes it singular even on valid data. Specify an independent-row
   formulation or a rank-aware solve, a check that distinguishes a consistent
   dependent system from inconsistent constraints, and a feasible redundant
   positive control as well as the noncoplanar negative control. A singular
   linearization alone must not be reported as geometric impossibility.

4. **P1 — Freeze the remaining P1 inputs, numerical thresholds and configurations.**
   `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:53` leaves damping and weights
   qualitative; `:59` leaves the active margin unspecified; `:68` leaves merit
   weights/backtracking unspecified. `:114` names a second fixture without
   its geometry, known feasible answer, limits or boundary definition.
   `:118` does not identify the exact outline/skirt construction and per-cell
   settings/gates; `:133` freezes only part of the runtime budget. Specify
   equality/outline/departure/fold tolerances, derivative and linear-system
   residual thresholds, restoration/stopping rules, the second fixture and
   exact comparison configs before the first P1 run, as part C requires.
   Include how nonplanar seeds enter restoration when the exact equations
   cannot already hold, and how cancellation reports that no feasible iterate
   exists. State whether the 200 iterations include restoration and polish,
   and include the positive controls in the runtime accounting. This is a
   spec repair; it does not require implementing the solver during P0.

5. **P2 — Weight the departure percentile by sampled area.**
   `Cobra/src/facade_copilot/coverage.py:240` calls `np.nanpercentile(dep,95)`
   without `wr`, despite `:236` describing area-weighted centres. Different
   triangle sizes and subdivision counts change the implied distribution.
   Independent example: a 100-unit-area sheet at zero departure plus a
   1-unit-area sheet at departure 1 has area-weighted p95 = 0, but the current
   function reports 1 at h=20. Use the centre area weights for the percentile,
   add an unequal-area known-answer test, and remeasure the reported p95s
   without rerunning the baseline solves.

6. **P3 — Correct the baseline count and qualify intersection claims.**
   `Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md:298` says nine solvable
   baselines, but there are ten (3 H1 + 4 Increment 08 + 3 remesh).
   `:284` says every mesh has no self-intersections; the implemented checker
   explicitly misses coplanar overlaps and excludes any pair sharing a vertex
   (`Cobra/src/facade_copilot/coverage.py:264`, `:294`). Say that no crossings
   were detected by that limited check. It cannot serve as a complete
   no-intersection gate in P1 without either an explicit supported scope or
   additional validation. This does not establish that an intersection exists
   in the submitted results.

### Independent observations

- Inspected d/results.json, d/contract.json, plan/environment, and the contact
  sheet. The image visibly supports the large coverage loss in Increment 08
  B/D and the invalid remesh faces; green means shape-valid, not accepted.
- All ten recorded historical comparisons match. The non-quad case is retained
  as not solvable rather than replaced. The optimizer result is labelled a
  rescoring of saved free-outline geometry, not a new benchmark.
- Independent optimizer calculation (edge vectors and atan2 angles, without
  the preflight's measurement functions): 62/88 panels below 0.75 m;
  corner range 1.25636927165794°–178.982589089385°.
- Independent first-fixture known answer: all four scalar triple products
  zero, all sixteen corners 90°, and all edges 1 m at centre (1,1,0).
- The current solver really drops soft rows in final refinement
  (`planarize/tang_hybrid.py:316`) and its line search controls invalid count
  (`:343`), as part C describes. No existing solver repair is proposed here.

### Commands run and results

Commands below ran from `/Users/apple/Desktop/DEV/maxwell` unless they
explicitly change directory. No solve bundle was created under `Cobra/runs`.

```sh
git status --short
# Expected submitted changes only; ignored the user's settings and other folders.
cat .review-test-command
eval "$(sed -n '/^[^#[:space:]]/p' .review-test-command)"
# exit 0: 288 passed, 1 warning, 102.59 s.
# Non-fatal sandbox sysctl messages; pytest cache could not write under /Users/apple.
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify $PWD/runs/increment09_preflight_20261025d
# exit 0: VERIFY PASS; no warnings printed.
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -m pytest tests/test_increment09_preflight.py -v
# exit 0: 16 passed, 1 cache-write warning, 46.44 s.
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_increment09_spotchecks.py
# exit 0: both manifests pass, all ten replay files unchanged, independent
# optimizer and known-answer checks pass; p95 and rank counterexamples reproduced.
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_increment09_verifier_probe.py
# exit 0: malformed temporary bundle incorrectly returns ok=True, no warnings.
git diff --check
# exit 2: whitespace only in ignored .claude/settings.json:10; left unchanged.
git diff --check -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# exit 0, no output.
git diff --stat -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# 2 files, 145 insertions, 1 deletion.
git diff -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# Inspected full diff; original criteria preserved, results and roadmap additions added.
```

Read-only inspection used `cat`, `nl -ba` with `sed -n` slices, and `rg -n`
on the requested source/tests/specs, Cobra governance/architecture/task files,
run plan, active handoff, existing review-log tail, and d's JSON files. Inline
Python first printed every case's measurements/refinement changes, diagnostics
and feasible-bound fixture, then independently checked optimizer geometry,
the known answer, a/d identity, percentile behavior and equality rank. The
following scripts preserve those numerical and verifier checks in full so
this review does not depend on temporary files remaining available.

#### Exact review script: cobra_increment09_spotchecks.py

```python
import sys, json, hashlib
from pathlib import Path
import numpy as np
sys.path[:0] = ['Cobra/src', 'Cobra/scripts']
from facade_copilot.coverage import coverage
base = Path('Cobra/runs')
a, d = [base / ('increment09_preflight_20261025' + s) for s in ('a', 'd')]
r = json.loads((d / 'results.json').read_text())
for folder in (a, d):
    files = json.loads((folder / 'manifest.json').read_text())['files']
    assert all(hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest for name, digest in files.items())
    print(folder.name, 'manifest hashes PASS:', len(files), 'files')
for c in r['cases']:
    if c['status'] == 'completed':
        for name in ('seed.obj', 'final.obj', 'case.json'):
            assert (a / 'cases' / c['id'] / name).read_bytes() == (d / 'cases' / c['id'] / name).read_bytes()
print('all 10 replay case records/seeds/finals byte-identical a -> d')
x = json.loads((d / 'inputs/results2.json').read_text())
q = np.array(x['free_V'])[np.array(x['F'])]
e = np.linalg.norm(q - np.roll(q, -1, axis=1), axis=2)
u, v = np.roll(q, 1, axis=1)-q, np.roll(q, -1, axis=1)-q
ang = np.degrees(np.arctan2(np.linalg.norm(np.cross(u,v),axis=2),(u*v).sum(2)))
assert int((e.min(1)<.75).sum()) == 62
print('independent saved optimizer measurement: 62/88 short panels; corner range', ang.min(), ang.max())
f = r['feasible_bound_fixture']; W = np.array(f['seed']); W[4] = f['known_solution']['centre']
Q = W[np.array(f['faces'])]
u, v = np.roll(Q,1,axis=1)-Q, np.roll(Q,-1,axis=1)-Q
ang = np.degrees(np.arctan2(np.linalg.norm(np.cross(u,v),axis=2),(u*v).sum(2)))
vol = np.einsum('ij,ij->i',Q[:,3]-Q[:,0],np.cross(Q[:,1]-Q[:,0],Q[:,2]-Q[:,0]))
assert np.all(vol==0) and np.all(ang==90) and np.all(np.linalg.norm(v,axis=2)==1)
print('independent P1 known answer: triple products zero, all corners 90 degrees, all edges 1 m')
V = np.array([[0,0,0],[10,0,0],[10,10,0],[0,10,0],[20,0,0],[21,0,0],[21,1,0],[20,1,0]],float)
F = np.array([[0,1,2,3],[4,5,6,7]])
C = V.copy(); C[4:,2] = 1
m = coverage(C,F,V,F,20)
assert m['departure_p95'] == 1
print('p95 counterexample: 100/101 area has zero departure; area-weighted p95=0; implementation reports',m['departure_p95'])
Q=V[:4]; N=np.array([0.,0.,1.]); J=np.zeros((4,15))
for k in range(4):
    j=(k+1)%4
    J[k,3*k:3*k+3]=N; J[k,3*j:3*j+3]=-N; J[k,12:]=Q[k]-Q[j]
assert np.linalg.matrix_rank(J)==3 and np.linalg.norm(J.sum(0))==0
print('four quad edge-incidence rows: rank 3, row sum zero; redundancy exists on a feasible square')
```

#### Exact review script: cobra_increment09_verifier_probe.py

```python
import sys, tempfile, json
from pathlib import Path
sys.path[:0] = ['Cobra/src', 'Cobra/scripts']
import increment09_preflight as pf
import numpy as np
with tempfile.TemporaryDirectory(prefix='cobra-i09-review-') as temp:
    b = Path(temp)
    V, F = pf._flat_grid(1)
    rows = []
    for case in pf.PLANS['synthetic']:
        d = b / 'cases' / case['id']
        d.mkdir(parents=True)
        for name in ('seed.obj', 'final.obj', 'region.obj'):
            pf._write_obj(d / name, V, F, 'temporary verifier probe')
        rec = dict(id=case['id'], family='SYN', config={'not_a_solver_setting': True},
                   original=dict(passed=False, gates={'planarity':False}),
                   solver=dict(stop='invented', termination='invented', iterations=999999))
        pf.jdump(d / 'case.json', rec)
        measured = pf.measure_case(d, rec)
        rows.append(dict(id=case['id'], status='completed', measured=measured,
                         original_passed=False, history=dict(reproduced=False)))
    pf.jdump(b / 'plan.json', dict(plan='synthetic', cases=pf.PLANS['synthetic'],
             solve_cap_s=180., total_cap_s=1800., max_solves=10))
    pf.jdump(b / 'results.json', dict(cases=rows, solves_run=2, solve_wall_s=0,
             diagnostics_all_ok=False, diagnostics=[dict(ok=False)]))
    pf.jdump(b / 'source_sha256.json', {})
    pf.jdump(b / 'manifest.json', dict(files={str(p.relative_to(b)):pf.sha256(p)
             for p in b.rglob('*') if p.is_file()}))
    result = pf.verify(b)
    print('temporary bundle with bogus config, 999999 iterations, false diagnostics,')
    print('failed reproduction, and false flatness gate on planar geometry:', result)
```

### Review-log write limitation

The attempted append to `.agents/review-log.md` failed with `PermissionError: [Errno 1] Operation not permitted`. The session makes `.agents/` read-only and disallows escalation. The existing review log remains unchanged. This file is the complete pending append. No repository file was modified by this review.

_Appended verbatim by Claude from Codex's output file /private/tmp/cobra_increment09_review_verdict.md, because the Codex sandbox could not write to .agents/._


## 2026-10-25 — Increment 09 / roadmap P0 — Codex re-review after repair round 1: FAIL / REPAIR REQUIRED

**Verdict: FAIL / bounded repair required. P1 is not ready to implement.**

Repair round 1 fixes much of the first review, and the original malformed-folder probe now fails verification correctly. Two previous findings remain partly open, and the revised P1 return rule introduces a false qualification path. Complete another bounded P0 repair and re-review before starting P1. Nothing found requires reopening Increment 08's passed mask repair, D3/D4, Increment 07, or another earlier closed step. The earlier integration/export review debt remains a P3 prerequisite; non-quad panels remain a disclosed P5 limit.

The user's three-repair-round rule in `.agents/RUN_PLAN.md` takes precedence over the older two-round wording. This review is repair round 1, not exhaustion of that allowance.

## Verdict by required part

| Part | Verdict | Evidence and limits |
|---|---|---|
| A — Freeze baseline and source/input identity | PASS, bounded | Final folder `e` records ten reused baseline solves, zero new baseline solves, 196.2 s of original solve time. All ten completed case records, seeds and finals are byte-identical to `a`. Both manifests pass independent hash checks. Only the preflight and measurement modules differ in the recorded source comparison. Original three H1 passes and seven roof/remesh failures are preserved. The non-quad case and missing historical optimizer geometry remain disclosed. No baseline solve was rerun by this reviewer. |
| B — Define and test measurement contract | FAIL, narrow remainder | Area weighting, surface definitions, guide/boundary tolerances, conditioning, finite reach and crossing-check limitations are now stated. Known-answer tests pass. But the claim that the rule rejects panels tilted over 60 degrees is false for finite triangles, and default reach includes quad diagonals while the contract calls it the longest panel edge. See R2. |
| C — Specify one bounded P1 intervention | FAIL | Redundancy is now distinguished from geometric contradiction; numerical settings, phases, restoration, cancellation, second fixture and the 14-solve budget are substantially specified. However, returned `qualifying=True` does not require the independent flatness gate or the other final-only gates, and its equality tolerance is looser than the acceptance gate. See R3. |
| Runnable acceptance and handoff | FAIL despite passing submitted checks | Canonical suite: 295 passed. Final `e`: VERIFY PASS with one explicit unresolved non-quad flag. The old malformed bundle is rejected. However, a fresh-manifest copy of `e` with invented QR settings still verifies successfully. See R1. |
| Scope and Class B boundaries | PASS for reviewed changes | Existing solver/workflow code remains unchanged. Roadmap additions match the run plan. No install, network access, commit, Rhino action, or new evidence folder under `Cobra/runs` was performed by this reviewer. Repository files and submitted evidence were not edited. |

## Disposition of the six original findings

| Original finding | Result after repair round 1 | Reason |
|---|---|---|
| 1 — Settings and measured verdicts must be checked | FAIL, partly repaired | Settings checks work for the synthetic cases; impossible iteration counts, false flatness gates, failed diagnostics and inconsistent historical comparisons are caught. Genuine non-reproduction is explicitly flagged. But QR bypasses configuration comparison; an invented config still passes. R1. |
| 2 — Contract must match coverage code | FAIL, partly repaired | The main operational normal-line rule now matches, unused tolerance is removed, and missing contract fields are supplied. The stated tilt guarantee and the meaning of default reach still disagree with actual behavior. R2. |
| 3 — Redundant is not contradictory | PASS, bounded specification review | Rank-tolerant regularization, a residual check, local failure wording, and feasible/infeasible locked-corner controls are specified. A failed linear step is no longer called geometric impossibility. This approves the bounded design for implementation/testing, not a guarantee that the proposed regularization converges. |
| 4 — Freeze P1 inputs, thresholds and configurations | PASS for the original omissions | The document supplies damping, active-set/line-search numbers, restoration/stopping rules, derivative and linear residual checks, cylinder geometry and limits, skirt extent, 14 comparison solves, and a 200-step budget including polish/restoration. The newly explicit retained-iterate rule has a separate correctness issue, R3. Scratch-prototype claims in the repair table are implementer assertions, not independently reproduced performance evidence. |
| 5 — Area-weighted departure percentile | PASS | `weighted_percentile` uses sampled area weights; the 100-area-at-zero plus 1-area-at-one counterexample now gives p95 = 0. The canonical suite includes that regression; `e` contains remeasured percentiles without changing the solves. |
| 6 — Baseline count and intersection wording | PASS | Ten solves are reported, and absence of detected crossings is qualified by the check's exclusions. No full intersection certificate is claimed in the P0 results. |

## Remaining and new findings by severity

### R1 — P1: QR settings still bypass verification (continuation of finding 1)

**Location:** `Cobra/scripts/increment09_preflight.py:989`–`:1002`.

The QR branch never compares `rec['config']` with the planned settings. It looks for a literal configuration line in a source snapshot and checks the summary tag's circular suffix. Neither check establishes that the recorded effective configuration agrees with the plan. The iteration-count budget check later in the function does not close this hole.

Independent probe: copy final folder `e` into a temporary directory outside the repository; replace only `cases/QR_uniform/case.json`'s config with `{'not_a_solver_setting': True}`; rebuild the temporary manifest; run `verify`. It returns `ok=True`, `errors=[]`, `warnings=[]`, with only the existing non-quad unresolved flag. This is a verifier counterexample, not a claim that submitted `e` used invented settings.

**Required repair:** validate the QR recorded configuration too. Freeze and check the effective settings/defaults using the captured numerical source, rather than merely searching for one line. Add a QR-specific regression with a refreshed manifest. Keep historical geometry unchanged; this finding does not require rerunning the ten baseline solves.

### R3 — P1: A returned “qualifying” iterate can fail the flat-panel gate (new)

**Location:** `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:111`–`:117`; compare `:41`, `:105`–`:107`, and `:191`.

The retained/returned iterate qualifies when exact rows are within 1e-9 and limits hold. That rule omits the independent flat-panel gate and every final-only gate. The document elsewhere defines qualifying output as passing all gates, and convergence separately requires flatness <= 1e-10. A stop or cancellation before convergence can therefore return a false qualifying result.

Concrete plain-PQ example in metres: corners `(0,0,0), (1,0,0), (1,1,0), (0,1,1e-9)`, unit normal `(0,0,1)`, and seed diagonal sqrt(2). The largest scaled edge-plane equation is about **7.0711e-10**, below the retention threshold; unit normal and ordinary shape limits hold. Independent `planarity_residuals` gives **1.7677672e-10**, above the required flat-panel gate. None of the corners needs to be locked for this example.

**Required repair:** distinguish internal constraint feasibility from independently accepted/qualifying output. Require the independent flatness and applicable final-only checks before assigning the acceptance label, including on cancellation. Retain a fully qualifying iterate separately so a later iterate that fails those checks cannot displace it. Define the ranking of retained qualifying iterates. Add a targeted cancellation/retention test during P1 implementation. This is a P0 specification correction, not authority to implement P1 now.

### R2 — P2: Coverage wording still promises a different tilt/reach rule (continuation of finding 2)

**Locations:** `Cobra/src/facade_copilot/coverage.py:188`–`:190`, `:211`–`:219`; `Cobra/scripts/increment09_preflight.py:151`; `Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md:213`.

1. The distance ratio does not impose an unconditional 60-degree tilt cutoff. The nearest point on a finite triangle can lie on its edge instead of being the perpendicular projection onto its plane. A panel tilted **70 degrees** can then satisfy the ratio rule. The independent finite-panel example in the attached probe reports **covered_fraction = 1.0**. The new test merely checks that one particular 70-degree configuration has coverage below 0.5; it does not test the claimed guarantee.
2. Default reach is the maximum edge of the triangulated mesh, including the artificial 0–2 quad diagonal. For a unit-square quad lifted 1.2 units, the code reports **reach = sqrt(2)** and **coverage = 1**, although the longest actual panel edge is 1. The prose and saved contract say reach is the longest panel edge.

**Required repair:** either describe the implemented distance-ratio heuristic accurately, including finite-feature behavior and triangle-edge reach, or implement the stricter angle/panel-edge rule. Add boundary tests that expose these cases. If the numerical rule changes, remeasure into a new folder and preserve original solves/verdicts. A wording-only clarification of the actual operational rule needs no baseline rerun.

## Independent checks and observations

- The contact sheet in `e` was visually inspected. It supports the large slide in Increment 08 B/D and the invalid remesh panels. Its green fill means shape-valid, not accepted.
- The new area-weighted p95s are recorded in millimetres: H1 about 28.2–28.3; I08 A/B/C/D about 261.9 / 88.8 / 392.3 / 98.5; remesh uniform/dense/g0_long about 229.5 / 94.5 / 103.3.
- All ten completed cases report historical reproduction. `QR_principal_guided` is explicitly not solvable; it was not substituted for a new remesh.
- The two KKT block descriptions use opposite row-sign conventions; these are compatible after multiplying the constraint row by -1. That alone is not a new finding.
- The verification command does not rerun baseline solves. It does call the tiny legacy solves inside `diagnostics()` and `feasible_bound_fixture()` to recompute those checks. Thus the literal claim “solves nothing” is too broad, although no roof/control baseline replay is performed.
- Minor documentation cleanup: the “What was built” table still says 16 tests; the current suite contains 23 preflight tests. This is not a separate blocking finding.

## Exact verification commands and results

Working directory was `/Users/apple/Desktop/DEV/maxwell` unless a command changes it.

```sh
eval "$(sed -n '/^[^#[:space:]]/p' .review-test-command)"
# exit 0: 295 passed, 1 warning in 105.80 s.
# The warning is pytest's inability to write /Users/apple/.pytest_cache.
# Non-fatal sandbox sysctl messages were also printed.

cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify $PWD/runs/increment09_preflight_20261025e
# exit 0: FLAG UNRESOLVED QR_principal_guided: not solvable (...4 triangles...)
# VERIFY PASS (1 flags). No errors or stale-source warnings.

/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_increment09_verifier_probe.py
# exit 0 for the probe script; verify returns ok=False.
# Rejects missing planned settings, 999999 iterations, inconsistent stop fields,
# failed historical comparisons, false flatness gates, failed diagnostics,
# and missing P1 fixture. This is the unchanged earlier malformed-folder probe.

/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p0_rereview_probes.py
# exit 0; both manifests match; ten case/seed/final triples unchanged a -> e.
# 70-degree finite panel: covered_fraction=1.0.
# Unit-square panel lifted 1.2: reach=1.4142135623730951, covered_fraction=1.0.
# Temporary QR bogus-config bundle: ok=True, errors=[], warnings=[];
# only the expected unresolved non-quad flag remains.

git diff --check -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# exit 0, no output.

git status --short
git diff --numstat -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# Expected submitted files and ignored user work only.
# Spec diff: 158 additions / 1 removal; roadmap: 13 additions / 0 removals.
```

Read-only inspection used `cat`, `sed`, `rg`, `nl`, `ls`, `du`, and `git diff` on the requested files, prior verdict, run plan, handoff, governance documents and saved JSON. `view_image` inspected the contact sheet. A diagnostic `ps` attempt was denied by the sandbox; it had no effect on the checks. The focused 23-test file was included in the full canonical suite; it was not redundantly rerun separately.

The additional inline numerical check used the four corners stated in R3 with `planarity_residuals`; exit 0, maximum equation 7.071067811865476e-10 and independent residual 1.7677671992237908e-10. The coverage cases were also run separately inline; exit 0 with the same values above.

## Next checkpoint

Repair R1 and R2 in P0 and correct the P1 acceptance/retention contract in R3. Re-review before advancing. No earlier passed numerical repair needs to be revisited. Passing the current commands establishes the submitted regression results; the counterexamples explain why it does not yet establish all promised acceptance behavior.

No repository file, `.agents` file, submitted evidence file, or commit was changed by this review. Review output and probe scripts were written only under `/private/tmp`; malformed copies were created and removed there.

## Reproducible probe scripts

### cobra_increment09_verifier_probe.py

```python
import sys, tempfile, json
from pathlib import Path
sys.path[:0] = ['Cobra/src', 'Cobra/scripts']
import increment09_preflight as pf
import numpy as np
with tempfile.TemporaryDirectory(prefix='cobra-i09-review-') as temp:
    b = Path(temp)
    V, F = pf._flat_grid(1)
    rows = []
    for case in pf.PLANS['synthetic']:
        d = b / 'cases' / case['id']
        d.mkdir(parents=True)
        for name in ('seed.obj', 'final.obj', 'region.obj'):
            pf._write_obj(d / name, V, F, 'temporary verifier probe')
        rec = dict(id=case['id'], family='SYN', config={'not_a_solver_setting': True},
                   original=dict(passed=False, gates={'planarity':False}),
                   solver=dict(stop='invented', termination='invented', iterations=999999))
        pf.jdump(d / 'case.json', rec)
        measured = pf.measure_case(d, rec)
        rows.append(dict(id=case['id'], status='completed', measured=measured,
                         original_passed=False, history=dict(reproduced=False)))
    pf.jdump(b / 'plan.json', dict(plan='synthetic', cases=pf.PLANS['synthetic'],
             solve_cap_s=180., total_cap_s=1800., max_solves=10))
    pf.jdump(b / 'results.json', dict(cases=rows, solves_run=2, solve_wall_s=0,
             diagnostics_all_ok=False, diagnostics=[dict(ok=False)]))
    pf.jdump(b / 'source_sha256.json', {})
    pf.jdump(b / 'manifest.json', dict(files={str(p.relative_to(b)):pf.sha256(p)
             for p in b.rglob('*') if p.is_file()}))
    result = pf.verify(b)
    print('temporary bundle with bogus config, 999999 iterations, false diagnostics,')
    print('failed reproduction, and false flatness gate on planar geometry:', result)
```

### cobra_p0_rereview_probes.py

```python
import sys, json, tempfile, shutil, hashlib
from pathlib import Path
import numpy as np
sys.path[:0] = ['Cobra/src', 'Cobra/scripts']
import increment09_preflight as pf
from facade_copilot.coverage import coverage
base=Path('Cobra/runs')
a,e=[base/('increment09_preflight_20261025'+s) for s in ('a','e')]
r=json.loads((e/'results.json').read_text())
for c in r['cases']:
    if c['status']=='completed':
        for name in ('seed.obj','final.obj','case.json'):
            assert (a/'cases'/c['id']/name).read_bytes()==(e/'cases'/c['id']/name).read_bytes()
print('All ten case records/seeds/finals byte-identical a -> e')
for folder in (a,e):
    files=json.loads((folder/'manifest.json').read_text())['files']
    assert all(pf.sha256(folder/n)==h for n,h in files.items())
    print(folder.name, 'manifest PASS',len(files))
P=np.array([[0,0,.1],[1,0,.1+np.tan(np.radians(70))],[1,1,.1+np.tan(np.radians(70))],[0,1,.1]])
R=np.array([[0,.2,0],[.01,.2,0],[.01,.8,0],[0,.8,0]])
F=np.array([[0,1,2,3]])
c=coverage(P,F,R,F,.1)
print('70 degree finite panel over tiny region: covered_fraction=',c['covered_fraction'])
U=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0.]])
c=coverage(U+[0,0,1.2],F,U,F,.1)
print('Unit-square lifted 1.2 (longest panel edge 1): reach=',c['reach'],'covered_fraction=',c['covered_fraction'])
with tempfile.TemporaryDirectory(prefix='cobra-p0-rereview-',dir='/private/tmp') as t:
    b=Path(t)/'bundle'; shutil.copytree(e,b)
    p=b/'cases/QR_uniform/case.json'; rec=json.loads(p.read_text()); rec['config']={'not_a_solver_setting':True}; pf.jdump(p,rec)
    files={str(p.relative_to(b)):pf.sha256(p) for p in b.rglob('*') if p.is_file() and p.name!='manifest.json'}
    pf.jdump(b/'manifest.json',{'files':files})
    out=pf.verify(b)
    print('QR_uniform bogus config with refreshed manifest:',out,flush=True)
```

### Retained-iterate numerical check (exact inline Python)

```python
import sys, numpy as np
sys.path.insert(0, 'Cobra/src')
from facade_copilot.planarity import planarity_residuals
V = np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,1e-9]])
F = np.array([[0,1,2,3]])
print(max(abs(np.diff(np.r_[V[:,2], V[0,2]]))) / np.sqrt(2))
print(planarity_residuals(V, F))
```

_Appended verbatim by Claude from /private/tmp/cobra_p0_rereview_1.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 09 / roadmap P0 — Codex re-review after repair round 2: FAIL / REPAIR REQUIRED

**Verdict: FAIL / bounded specification repair required. P1 is not ready to implement.**

The three round-1 findings R1–R3 are repaired. Parts A and B pass. Part C still fails because the newly added turning limit has its inequality reversed, and the new two-part step has incompatible mathematical descriptions. These are P0 specification corrections, not permission to implement P1 or tune a solver. The user allows three repair rounds; round 2 leaves one bounded repair round available.

Nothing found requires reopening Increment 08's passed mask repair, D3/D4, Increment 07, or an earlier closed step. Return to the current P0 specification before moving forward. Earlier integration/export review debt remains a P3 prerequisite; the non-quad replay remains a disclosed P5 limit.

## Scope and evidence

Read the two previous verdicts, the round-2 repair table, RUN_PLAN, Cobra's governance/architecture/protocol/task files, the active handoff, all six requested source/test/design files, and the complete requested roadmap/preflight diffs. Reviewed final folder `Cobra/runs/increment09_preflight_20261025f`; b–e are superseded and were not used as final evidence. Ignored `.claude/settings.json` and the user's Mappers/, reports/, and research_notes/.

No repository source, document or evidence was edited, and nothing was committed. Review scripts, temporary bundle copies and this verdict were written outside the repository. No network access, dependency installation, baseline rerun or Rhino action was performed. The canonical tests can create their normal disposable runner files; their cache write outside the workspace was denied.

## Verdict by required part

| Part | Verdict | Evidence and limits |
|---|---|---|
| A — Frozen baseline, inputs and source identity | PASS, bounded | Independently checked a and f: each has 143 manifest entries, all hashes match. All ten completed case records, seeds and finals are byte-identical a → f. f records 10 reused baseline solves, zero here, and 196.2 s original solve time. Three H1 passes and seven roof/remesh failures remain unchanged; all ten historical comparisons reproduce. Numerical solver sources are unchanged; recorded source differences are preflight, coverage and node diagnostics. Missing historical optimizer geometry and the non-quad case are disclosed. |
| B — Measurement contract and diagnostic examples | PASS, bounded sampled contract | The coverage rule now uses an actual normal-line triangle intersection, a normal-angle test and actual panel-edge reach. The old 70° and lifted-square counterexamples no longer cover. Weighted p95, nested sampling, known-answer examples, surface/role/unit definitions and crossing-check exclusions remain in place. No continuous coverage or intersection certificate is claimed. |
| C — One bounded, frozen P1 intervention | FAIL | Retention/acceptance is repaired, and added hard limits are justified in principle. But R4 reverses the declared turning gate, and R5 leaves incompatible step equations and residual requirements. Those must be settled before implementation. |
| Runnable verification | PASS for submitted checks; handoff FAIL through C | Canonical suite: 301 passed. Final-folder verification and counterexample results are recorded below. Passing executable checks cannot validate an incorrect equation in an unimplemented P1 design. |
| Class B / scope boundaries | PASS | Legacy solver and workflow remain unchanged. Roadmap additions match the recorded user decisions. P1 implementation has not been accepted by this review. |

## Round-1 findings R1–R3

| Finding | Verdict | Independent evidence |
|---|---|---|
| R1 — QR configuration bypass | PASS | `_check_settings` now compares recorded passed settings to the frozen plan, parses the captured probe call, and checks captured HybridConfig defaults. The full-folder bogus-config probe with a refreshed manifest is rejected. Regression tests also cover changed captured probe/default values. |
| R2 — Tilt and reach mismatch | PASS | `_normal_line_hits` checks absolute normal dot product against cos(60°) and actual line intersection. Reach uses Fc's perimeter edges, excluding split diagonals. The exact earlier 70° finite panel reports covered_fraction 0; the unit square lifted 1.2 reports reach 1 and covered_fraction 0. f remeasures the original solves rather than changing them. |
| R3 — False qualifying retained iterate | PASS, specification only | Lines 146–168 distinguish feasibility from independent qualification, retain qualifying geometry separately, rank it by independent flatness then merit, preserve it on cancellation, and return an explicit false label when none exists. The old example still has exact rows about 7.0711e-10 and independent flatness about 1.7677672e-10, so the revised rule rejects it. Retention and rejecting-callback tests are required during P1; they are not claimed implemented in P0. |

## Disposition of the original six findings

| Original finding | Status |
|---|---|
| 1 — Check declared settings and measured verdicts | PASS for the bounded repaired verifier, including QR. |
| 2 — Match coverage contract to code | PASS; actual angle and panel-edge rule now agrees with the text. |
| 3 — Redundancy is not contradiction | Conceptual distinction PASS; exact new step specification FAIL under R5. No stalled step is called geometric impossibility. |
| 4 — Freeze P1 inputs, settings and budgets | Original omissions repaired, but implementation readiness FAIL under new R4/R5. |
| 5 — Area-weighted departure percentile | PASS; unequal-area regression remains in the passing suite. |
| 6 — Baseline count and intersection wording | PASS; ten solves and limited crossing-check scope are explicit. |

## New findings, by severity

### R4 — P1: The new fairness inequality enforces the opposite limit

**Location:** `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:44` (compare the roof's ≤20° gate later in that document and `Cobra/src/facade_copilot/planarize/tang_hybrid.py:57`).

The declared limit is turning φ ≤ τ, but its row is `cos τ − cos φ ≥ 0`. Cosine decreases on [0, π], so this enforces φ ≥ τ. With τ = 20°:

| Actual turn | Specified row | Specified row passes? | Declared gate passes? |
|---|---:|---|---|
| 0° | −0.0603073792 | no | yes |
| 10° | −0.0451151322 | no | yes |
| 40° | +0.1736481777 | yes | no |

Independently constructed three-point polylines on a flat plane and evaluated the existing `fairness_measures`; it reports 0°, 10° and 40° as expected. Thus this is not an alternative interior-angle convention. It would drive acceptable lines toward excessive turning and oppose the independent gate. Derivative checks alone would not catch a consistently differentiated wrong inequality.

**Required repair:** use `cos φ − cos τ ≥ 0` with explicitly oriented consecutive polyline edges, and require known-answer tests on straight, below-limit and above-limit polylines in addition to derivative checks. State how zero-length tangent projections are handled. Preserve the declared 20° gate.

### R5 — P2: The two-part step still has incompatible targets and an incomplete hard-row check

**Locations:** `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:91`, `:113`, `:123`, `:176`; related incorrect rank wording at `:82`.

The new explanation replaces unattainable requested targets r with achievable targets b = M·dn. But “Each step solves” still requires the original exact target `A_eq·dx = −αc` and original active-limit targets. These are different subproblems whenever the shortfall is nonzero—the very case motivating the repair. A compact reproducible example is M = [[1], [1]], r = [1, 0]: the normal step is approximately 0.5, and b = [0.5, 0.5], whereas no dx can meet r. The implementation must not have to choose which paragraph is authoritative.

Also, the specified second KKT system has a nonzero lower-right εI block. Its lower equation is `M·dx + ελ = b`, not `M·dx = b`. A small residual of that regularized KKT system does not by itself bound the actual hard-row error `M·dx − b`. The document currently tests only the former and the normal step's shortfall. This does not prove the proposed method cannot work, but the promised exact constrained step and its numerical acceptance are not fully specified.

The statement “15 unknowns against 16 independent rows” cannot literally describe a Jacobian rank: a matrix with 15 columns has rank at most 15. More equations than unknowns can give inconsistent linearized targets; they do not establish 16 independent rows.

**Required repair:** write one authoritative complete step system, including its right-hand side, how active bounds enter M/r and how achievable targets affect multiplier release/restoration. If εI is retained, describe it as a regularized approximate constraint solve and record/check the actual second-step row residual as well as KKT residual and original-target shortfall. Specify failure/progress behavior when those checks fail; do not equate linear inconsistency with nonlinear impossibility. Correct the rank wording. Add a small dependent/inconsistent-target test to the P1 exit checks. This is a bounded clarification of the proposed design, not a demand for a different library or a general convergence proof.

## Assessment of the other round-2 P1 changes

- **Two-part step:** justified direction. A solvable nonlinear problem can have inconsistent linearized targets, so the round-1 stop rule was too strong. Recording shortfall and avoiding an impossibility claim are improvements. The scratch prototype is implementer evidence only, not independently reproduced P1 performance. R5 must settle the actual equations.
- **Extra solver limits:** justified by the roadmap's requirement that size, shape, departure and declared fairness survive polishing. Pairwise edge rows avoid differentiating max/min aspect; midpoint/centroid departure samples align with the stated sampling sites. Their inclusion is appropriate; the turning row needs R4. Nearest-feature changes remain local approximations, with independent final validation still authoritative.
- **Locked-and-sliding points:** the explicit fixed-wins policy is workable for these named fixtures: remove locked IDs from solver sliding rows, retain their fixed coordinates and report their curve distances. The stated 25 µm mismatch is below the separate 1 mm study boundary tolerance, so this need not relax that historical tolerance. This is an explicit role-precedence choice, not evidence that a point off a curve satisfies an exact curve equation. Apply and report it consistently for roof/remesh and fixture comparisons; do not silently move captured locked points or rewrite their roles in historical records.
- **Retention/cancellation:** fully specified enough to implement the bounded R3 correction, subject to the required tests. The independent export/reload experiment verdict remains separate from the solver's label.
- **Restoration and budgets:** the broken-bound retention rule and explicit success/stall/failure labels are useful. The 200-step total and 14 comparison-solve cap remain bounded. Neither guarantees success on the roof; a complete negative comparison can still satisfy P1's experiment criteria.

## Commands and results

All commands start in `/Users/apple/Desktop/DEV/maxwell` unless they explicitly change directory. Absolute interpreter:
`/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

```sh
eval "$(sed -n '/^[^#[:space:]]/p' .review-test-command)"
# exit 0: 301 passed, 1 warning in 105.22s.
# Warning: pytest could not write /Users/apple/.pytest_cache/v/cache/nodeids.
# Non-fatal sandbox sysctl messages also appeared.

cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify $PWD/runs/increment09_preflight_20261025f
# exit 0: VERIFY PASS (1 flags).
# FLAG UNRESOLVED QR_principal_guided: not solvable (4 triangles; quad-only solver).
# WARNING file not in manifest (added later):
# source/src/facade_copilot/planarize/__pycache__/tang_hybrid.cpython-311.pyc
# No stale-source warnings. Manifest-listed hashes still match.

/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p0_rereview_2_probes.py
# exit 0:
# a and f manifests PASS (143 files each); all 10 case records/seeds/finals identical.
# 70-degree finite panel: covered_fraction 0.0.
# Unit square lifted 1.2: reach 1.0, covered_fraction 0.0.
# QR bogus config: ok=False, explicit recorded-settings/plan mismatch;
# warnings=[], stale_sources=[], only the disclosed non-quad unresolved flag.
# R3 row max 7.071067811865476e-10; independent flatness 1.7677671992237908e-10;
# revised predicate: feasible=True, qualifying=False.
# Turning row at 0/10/20/40 degrees:
# -0.06030737921409157 / -0.04511513222629959 / 0 / 0.17364817766693041.

git diff --check -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
# exit 0, no output.
```

Independent manifest/identity check (exit 0): a and f each have 143 matching hashes; all ten completed case.json, seed.obj and final.obj files are byte-identical a → f. Read-only git status before/after the review showed the same submitted changes and ignored user entries. The final contact sheet was visually inspected: the large roof slides and invalid remesh faces remain visible; green means shape-valid, not accepted.

Read-only inspection used `cat`, `head`, `tail`, `nl -ba`, `sed -n`, `rg`, `git diff` and `git status`. Numerical checks used inline Python and the exact probe script appended below. The P1 formula checks are calculations against a design, not executions of a P1 solver.

## Exact counterexample and identity script

```python
import sys, json, tempfile, shutil, hashlib
from pathlib import Path
import numpy as np
sys.path[:0] = ['Cobra/src', 'Cobra/scripts']
import increment09_preflight as pf
from facade_copilot.coverage import coverage
base=Path('Cobra/runs')
a,e=[base/('increment09_preflight_20261025'+s) for s in ('a','f')]
r=json.loads((e/'results.json').read_text())
for c in r['cases']:
    if c['status']=='completed':
        for name in ('seed.obj','final.obj','case.json'):
            assert (a/'cases'/c['id']/name).read_bytes()==(e/'cases'/c['id']/name).read_bytes()
print('All ten case records/seeds/finals byte-identical a -> f')
for folder in (a,e):
    files=json.loads((folder/'manifest.json').read_text())['files']
    assert all(pf.sha256(folder/n)==h for n,h in files.items())
    print(folder.name, 'manifest PASS',len(files))
P=np.array([[0,0,.1],[1,0,.1+np.tan(np.radians(70))],[1,1,.1+np.tan(np.radians(70))],[0,1,.1]])
R=np.array([[0,.2,0],[.01,.2,0],[.01,.8,0],[0,.8,0]])
F=np.array([[0,1,2,3]])
c=coverage(P,F,R,F,.1)
print('70 degree finite panel over tiny region: covered_fraction=',c['covered_fraction'])
U=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0.]])
c=coverage(U+[0,0,1.2],F,U,F,.1)
print('Unit-square lifted 1.2 (longest panel edge 1): reach=',c['reach'],'covered_fraction=',c['covered_fraction'])
with tempfile.TemporaryDirectory(prefix='cobra-p0-rereview-',dir='/private/tmp') as t:
    b=Path(t)/'bundle'; shutil.copytree(e,b)
    p=b/'cases/QR_uniform/case.json'; rec=json.loads(p.read_text()); rec['config']={'not_a_solver_setting':True}; pf.jdump(p,rec)
    files={str(p.relative_to(b)):pf.sha256(p) for p in b.rglob('*') if p.is_file() and p.name!='manifest.json'}
    pf.jdump(b/'manifest.json',{'files':files})
    out=pf.verify(b)
    print('QR_uniform bogus config with refreshed manifest:',out,flush=True)

from facade_copilot.planarity import planarity_residuals
V=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,1e-9]])
row=float(max(abs(np.diff(np.r_[V[:,2],V[0,2]])))/np.sqrt(2))
flat=float(planarity_residuals(V,F)['norm_max'])
print('R3 exact-row max=',row,'independent flatness=',flat,'feasible=',row<=1e-9,'qualifying=',row<=1e-9 and flat<=1e-10)
assert row<=1e-9 and flat>1e-10
for phi in (0,10,20,40):
    print('P1 specified turning row at',phi,'degrees:',float(np.cos(np.radians(20))-np.cos(np.radians(phi))))

```

## Exact additional P1 equation checks

Executed from the repository root (exit 0):

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import sys, numpy as np
sys.path.insert(0,'Cobra/src')
from facade_copilot.planarize.tang_hybrid import fairness_measures
for deg in (0,10,40):
    V=np.array([[0,0,0],[1,0,0],[1+np.cos(np.radians(deg)),np.sin(np.radians(deg)),0.]])
    f=fairness_measures(V,[[0,1,2]],np.tile([0,0,1.],(3,1)))
    row=np.cos(np.radians(20))-np.cos(np.radians(deg))
    print('turn',f['geodesic_turn_deg_max'],'spec g=',row,'spec passes',row>=0,'official passes',f['geodesic_turn_deg_max']<=20)
M=np.array([[1.],[1.]])
r=np.array([1.,0.]); eps=1e-12
normal=M.T@np.linalg.solve(M@M.T+eps*np.eye(2),r)
print('composite example rank=',np.linalg.matrix_rank(M),'normal=',normal,'achievable b=',M@normal,'original r=',r)
PY
```

Output: turns 0, 9.999999999999975 and 39.99999999999999 degrees; row/gate comparisons as R4's table. Composite rank 1, dn [0.5], b [0.5, 0.5], original r [1, 0].

An additional algebra stress control, also exit 0, illustrates why the regularized KKT residual and actual hard-row residual must be distinguished. This is not a claim that the roof objective has this magnitude:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import numpy as np
M=np.array([[1.],[1.]]);r=np.array([1.,0.]);eps=1e-12
n=M.T@np.linalg.solve(M@M.T+eps*np.eye(2),r)
print('M=',M.tolist(),'r=',r.tolist(),'dn=',n.tolist(),'b=',(M@n).tolist())
Q=np.array([[1.]])
A=np.block([[Q,-np.ones((1,1))],[np.ones((1,1)),eps*np.eye(1)]])
rhs=np.array([1e12,0.]);x=np.linalg.solve(A,rhs)
print('regularized KKT stress control: dx=',x[0],'lambda=',x[1],'KKT relative residual=',np.linalg.norm(A@x-rhs,np.inf)/np.linalg.norm(rhs,np.inf),'actual Mdx-b=',x[0])
PY
```

Output: dx 1.000088900582341, multiplier −999999999998.9999, relative KKT residual 8.890058334110051e-17, actual hard-row error 1.000088900582341.

Auxiliary process inspection (`ps -o pid,etime,time,%cpu,rss,command -ax`) was denied by the sandbox; it supplied no evidence and did not affect verification. The extra saved-source bytecode file was already visible in the verifier's inventory before its settings import; it is outside the manifest and was left in place. No cache/evidence cleanup was attempted.

The acceptance boundary remains: repair R4 and R5 in P0, then independently re-review before implementing P1. A new baseline solve or reopening an earlier closed increment is not required by these findings.

_Appended verbatim by Claude from /private/tmp/cobra_p0_rereview_2.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 09 / roadmap P0 — Codex re-review after repair round 3: PASS

**Verdict: PASS / P0 complete within its stated scope. The P1 specification is ready to implement as a separately reviewed Class B experiment.**

R4 and R5 are repaired. Parts A, B, C and the runnable acceptance list pass. No further P0 repair round is required. The advisory N1 below does not block the checkpoint.

Nothing found requires returning to Increment 08's passed mask repair, D3/D4, Increment 07 or another closed step. Earlier integration/export review debt remains a P3 prerequisite; non-quad panels and the disclosed unreplayable case remain a P5 limit. Update the run/handoff status through the normal implementer workflow before advancing; this review does not execute P1 or accept the scratch prototype as P1 evidence.

## Scope

Independent review of the complete submitted P0 work against parts A, B, C and the runnable acceptance list in `Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md`, with particular attention to R4 and R5 from the previous verdict. Read all three previous Increment 09 verdicts, the round-3 repair table, the rewritten P1 specification, `.agents/RUN_PLAN.md`, the repository review rules, architecture, task status and existing handoff. The user's three-round limit overrides the older two-round wording.

The final evidence is `Cobra/runs/increment09_preflight_20261025g`; a is the original solve bundle. Superseded folders b–f were not treated as final evidence. Inspected the scratch prototype's step and cylinder construction only to assess whether the design can be implemented. Did not execute or accept that prototype as P1 evidence. P1 implementation and performance are outside this review.

Ignored `.claude/settings.json`, `Mappers/`, `reports/` and `research_notes/`. No repository source, document or evidence was edited, no baseline solves were repeated, and nothing was committed. No network, installation, Rhino action or dependency change was used. Review code and this report are outside the repository. The required test runner may create its usual disposable files.

## Verdict by required part

| Part | Verdict | Evidence and limits |
|---|---|---|
| A — Frozen baseline and source/input identity | PASS, bounded | Both a and g have 143 manifest-listed files, all independently hash-checked. All ten completed case records, seed meshes and final meshes are byte-identical a → g. All ten recorded historical comparisons reproduce. g records ten reused solves, zero new baseline solves, and 196.2 seconds of original solve time. Three H1 passes and seven roof/remesh failures remain unchanged. Numerical solver sources are unchanged; the recorded source differences are the preflight and measurement modules. Missing optimizer-run geometry and the non-quad case remain disclosed. |
| B — Measurement contract and diagnostic examples | PASS, bounded sampled contract | The explicit normal-line intersection, 60° normal-angle bound and actual panel-edge reach agree with the contract. Known-answer, refinement, unequal-area percentile and prior counterexample regressions are included in the passing suite. Surface definitions, units, roles, boundary tolerances, conditioning and limited crossing-check scope remain explicit. These measurements do not certify continuous coverage or absence of every intersection. |
| C — One bounded P1 intervention | PASS for implementation readiness | The authoritative step replaces the contradictory descriptions, distinguishes requested from achievable targets, checks the actual row error, and specifies fallback, restoration, release/addition, trial acceptance and stopping. R4 and R5 are addressed below. The first independently feasible active-bound fixture, cylinder fixture, positive/negative controls, derivatives, retention/cancel, independent export checks and bounded comparison remain required. This is approval to implement and test the experiment, not a convergence or roof-success claim. |
| Runnable acceptance and handoff | PASS | Canonical suite: 302 tests pass. Final g: VERIFY PASS with one disclosed unresolved non-quad flag, no stale-source or added-file warning. Existing-folder refusal and malformed/missing/stale/settings/verdict/measurement failure paths are covered by the suite. No new `--out` baseline run was needed or permitted by this review; synthetic creation is exercised by the tests outside the repository. |
| Class B boundaries | PASS | Legacy solver/workflow source is unchanged. Roadmap additions agree with the user's run plan. Scratch P1 code remains outside production source and is not accepted implementation. |

## Findings R1–R5

| Finding | Verdict | Evidence |
|---|---|---|
| R1 — QR settings bypass | PASS | Recorded settings, captured probe arguments and saved solver defaults are checked against the frozen plan. The invented-settings and edited-snapshot regressions pass in the canonical suite. |
| R2 — Coverage tilt and reach mismatch | PASS | Explicit normal-angle and line-hit checks remain in `coverage.py`; reach excludes quad split diagonals. The 50°/59°/61°/70° and lifted-square regressions pass. g reuses original geometry and remeasures it. |
| R3 — False qualifying retained iterate | PASS, specification | `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:161` separates feasible from independently qualifying geometry; `:173` retains qualifying output separately; `:179` applies that distinction on cancellation. P1 tests must demonstrate this behavior. |
| R4 — Reversed turning inequality | PASS, specification and independent calculation | `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:44` now uses cos φ − cos τ ≥ 0 with consecutive oriented, projected edges. Straight means 0°. It defines the near-zero projected-edge skip and keeps independent final measurement. Known-answer and derivative tests are required at `:190`. Independent calculations below give the requested pass/fail answers. |
| R5 — Incompatible step targets and incomplete residual check | PASS, specification and independent calculation | `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:96` is explicitly authoritative. M/r include exact and active-limit rows (`:113`); the augmented normal solve defines b and shortfall (`:114`); the regularized KKT solve is explicitly approximate and followed by a correction and actual row-residual threshold/fallback (`:120`). Active-set/restoration behavior is specified at `:104`, `:108`, `:129` and `:155`. There is no second conflicting exact-target subproblem. Rank wording at `:80` now correctly says 16 rows and rank at most 15. The dependent/inconsistent-target exit test is explicit at `:145`. |

## Original six findings

| Original finding | Final disposition |
|---|---|
| 1 — Check settings and measured verdicts | PASS for the bounded verifier and tested failure paths, including QR. |
| 2 — Match coverage code and contract | PASS for the stated sampled rule. |
| 3 — Redundancy versus contradiction | PASS. Dependence and local shortfall do not imply nonlinear impossibility. Explicit locked-corner contradictions remain separate. |
| 4 — Freeze P1 settings, fixtures and budget | PASS. The revised numbers replace the earlier spec before accepted P1 runs; no prior accepted P1 outcome is being relabelled. |
| 5 — Area-weighted departure percentile | PASS. The unequal-area regression remains in the passing suite. |
| 6 — Baseline count and limited intersection wording | PASS. Ten solves and the crossing check's exclusions are explicit. |

## P1 design assessment

The augmented system in step 3 has the stated damped least-squares solution: its first block gives y = r − M d; its second gives Mᵀy = εd. The KKT system in step 4 has second block M dx + ε′ν = b, and the text now says so. A small KKT residual alone is no longer treated as an actual row-accuracy guarantee. The correction and 1e-8 row threshold address precisely that defect; fallback to dn uses the same b = M dn. Original-target shortfall remains visible instead of being hidden or called impossibility.

The algorithm is a local, regularized constrained-step experiment. Multipliers from an approximate/corrected solve and changing nearest features do not provide a general convergence guarantee. The explicit trial test and independent qualification/export gates remain necessary. The scratch step uses the same normal/KKT/correction structure and elastic repair mechanism, which supports implementability but does not independently establish P1 success.

Safety margins at `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:62` are now large enough for the declared scaled slack in the named comparisons. At turning 19.999° and corner limits 30.001°/51.001°, a 1e-6 cosine-row loss corresponds to approximately 0.00016753°/0.00011459°/0.00007372°, below the 0.001° inset. Relative length, ratio and departure insets are 1e-5, larger than the 1e-6 scaled allowance for these nondegenerate fixtures. This does not certify nearest-feature changes or replace independent measurements.

Direct solves and canonical reversal with normals recomputed are a workable deterministic implementation choice. Bit-identical repeat/reversal output is an explicit P1 exit test (`:197`), not a result established here or a cross-platform numerical promise.

Fixture 2 (`:208`) is now feasible as written: its departure cap applies only at vertices. The independent unperturbed construction has 30 vertices, 20 quads, flatness 3.261774835264896e-16, edge lengths 1.0–1.045284632676535 m and zero vertex departure. The stated ruling is y = 0, z = 5. Its 12 perturbed interior vertices and four sliding vertices are distinct; four corners stay locked. Restricting departure sampling in this small fixture does not weaken the roof comparison's vertex/midpoint/centroid gate.

The revised comparison budget at `:271` is internally consistent: 12 new-solver plus two legacy solves, 200 steps each and 900 seconds per solve; 14 × 900 = 12,600 seconds = 3.5 hours. Existing old-solver replays stopped from validity rather than wall time, so reusing them does not hide a wall-time truncation. Larger remeshes may still time out; those are required reported outcomes. Prototype timing is motivation for the cap, not independently reproduced performance. No comparison run or budget was consumed by this review.

No new blocking finding was found. One low-priority mathematical wording issue is recorded separately below.

## New finding by severity

### N1 — P3 / advisory: the merit parenthesis is stronger than the mixed-row projection establishes

Location: `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:142`.

The parenthesis says the projected change cannot increase ½‖c‖². When M includes active-limit rows with their own targets, least squares minimizes the combined row error; it need not minimize the exact-row error separately. For the scalar mixed-row example A = G_W = [1], c = 0 and g_W = 5e-7 (a holding limit at the declared working-set bound), r = [0, −5e-7] and dn is approximately −2.5e-7. Any nonzero step increases the exact-row squared residual from zero. The combined projection statement alone is therefore not a descent proof for that individual term.

This is advisory because the authoritative procedure explicitly evaluates the full nonlinear merit and each holding limit before accepting a trial. The example is rejected by that rule, and the specification permits `no acceptable step`; it does not require successful convergence on arbitrary inputs. It does not reopen R5 or require another P0 repair round. Read the parenthesis as intuition; the actual acceptance test is authoritative. A later wording cleanup can remove the individual-term guarantee. No new implementation or tolerance change is requested here.

## Commands and results

Commands started in `/Users/apple/Desktop/DEV/maxwell` unless specified. No repository-changing command was issued.

```sh
eval "$(sed -n '/^[^#[:space:]]/p' .review-test-command)"
```

Exit 0: **302 passed, 1 warning in 102.59 s**. The file expands to `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`, using the absolute interpreter from the facade-copilot environment. The warning is pytest's denied attempt to write `/Users/apple/.pytest_cache/v/cache/nodeids`; non-fatal sandbox `sysctl` messages also appeared.

```sh
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify $PWD/runs/increment09_preflight_20261025g
```

Exit 0: **VERIFY PASS (1 flags)**. Only flag: `UNRESOLVED QR_principal_guided: not solvable (4 triangles among its faces; the solver is quad-only (D6), so it cannot be replayed. Recorded as not solvable, not replaced by a different remesh.)` No stale-source or added-cache warnings. No baseline solve is run by this command; its known-answer checks rerun the existing tiny fixture solves.

```sh
# Working directory: /private/tmp
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p0_rereview_3_checks.py
```

Exit 0. Exact reproducible script is saved at `/private/tmp/cobra_p0_rereview_3_checks.py`. It uses NumPy/SciPy direct solves and the existing independent geometry measurements; no P1 implementation is imported. Results:

| Turn | cos φ − cos 20° | Pass |
|---|---:|---|
| 0° | 0.060307379214092 | yes |
| 10° | 0.045115132226300 | yes |
| 19° | 0.0058259548134084 | yes |
| 21° | −0.0061121942887067 | no |
| 40° | −0.173648177666930 | no |

`fairness_measures` independently reports these turning angles. For M = [[1], [1]], r = [1, 0], rank = 1, dn = [0.5], b = [0.5, 0.5], normalized shortfall = 0.5000000000000026. KKT/correction checks give:

| Scalar q | Normalized KKT residual | Actual row residual before correction | After correction |
|---|---:|---:|---:|
| 0 | 5.551115123125783e-17 | 2.5002222514558525e-13 | 0 |
| 1e12 | 9.476028529570301e-17 | 0.5000609720976241 | 2.3869795029440866e-15 |

Both return dx = [0.5] and meet the 1e-8 row threshold. The second is an algebra stress control, not a claim about roof objective magnitudes. The script also checks the margin values, cylinder known answer, budget arithmetic, a/g manifest hashes and all ten unchanged records/meshes described above.

The advisory N1 calculation also ran from `/private/tmp`, exit 0:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import numpy as np
M=np.ones((2,1)); r=np.array([0.,-5e-7]); eps=1e-14
aug=np.block([[np.eye(2),M],[M.T,-eps*np.eye(1)]])
dn=np.linalg.solve(aug,np.r_[r,0.])[2:]
print('mixed-row merit advisory: dn=',dn,'exact squared residual after unit step=',float(.5*dn[0]**2),'holding limit after step=',float(5e-7+dn[0]))
assert .5*dn[0]**2>0 and 5e-7+dn[0]>=-1e-6
PY
```

Output: dn = −2.5e-7; exact squared residual rises from zero to 3.124999999999969e-14; the holding limit remains 2.500000000000012e-7. This is why the explicit merit test, rather than the parenthetical explanation, must decide acceptance.

Additional temporary-directory source-load check, exit 0: `_snapshot_defaults` restores both possible incoming values of `sys.dont_write_bytecode`, returns `max_backtracks = 8`, and creates no cache folder. Exact command:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
from pathlib import Path
import sys, tempfile, shutil
sys.dont_write_bytecode=True
sys.path[:0]=['Cobra/scripts','Cobra/src']
import increment09_preflight as p
with tempfile.TemporaryDirectory(dir='/private/tmp', prefix='cobra-p0-cache-') as td:
    out=Path(td)/'tang_hybrid.py'
    shutil.copyfile('Cobra/src/facade_copilot/planarize/tang_hybrid.py',out)
    for initial in (False, True):
        sys.dont_write_bytecode=initial
        defaults=p._snapshot_defaults(out)
        assert sys.dont_write_bytecode is initial
        assert not list(Path(td).rglob('__pycache__'))
        print('saved-source load: initial flag',initial,'restored; no cache; max_backtracks',defaults['max_backtracks'])
PY
```

`Cobra/scripts/increment09_preflight.py:1015` disables bytecode only around the saved-source load and restores the flag/module state in `finally`. `:1090` excludes `__pycache__` from late-addition warnings; manifest-listed files still receive hash checks. `Cobra/tests/test_increment09_preflight.py:332` adds the no-bytecode regression and is included in the passing full suite. Folder g had no cache directory when independently inspected.

```sh
git diff --check -- Cobra/ROADMAP.md Cobra/INCREMENT_09_CONSTRAINT_PREFLIGHT.md
git status --short
```

Both exit 0. No whitespace errors; status matches the initial submitted paths. Read-only inspection additionally used `cat`, `head`, `tail`, `nl -ba`, `sed -n`, `rg` and `git diff`; the final contact sheet was visually inspected using `view_image`. It shows the large roof slide and invalid remesh faces; green denotes shape-valid panels, not an accepted roof. A process-status diagnostic (`ps -Ao pid,etime,%cpu,command | rg 'increment09_preflight.py --verify|pytest tests/'`) was denied by the sandbox (exit 1); it affected no verification result.

_Appended verbatim by Claude from /private/tmp/cobra_p0_rereview_3.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 10 / roadmap P1 — independent Codex review: FAIL / REPAIR REQUIRED

P1 does not yet pass its checkpoint. The numerical experiment has useful, reproducible positive controls and one roof patch passing the frozen local geometry gates. Three P1 defects need repair: incomplete evidence verification, a required cancellation test that never cancels, and incorrect restoration status after target reprojection introduces broken limits. These are bounded P1 repairs. Nothing found requires reopening P0, Increment 08, Increment 07, or another closed step. Do not advance to P2 on this verdict.

P1b is a reasonable subject for a separately frozen follow-up, but its current text is not a sufficient implementation specification. In particular, the proposed reprojection timing already exists and cannot by itself be claimed to remove the stall.

## Scope and boundaries

Reviewed only the five submitted P1 files: `Cobra/src/facade_copilot/planarize/constrained.py`, `Cobra/tests/test_constrained_solver.py`, `Cobra/scripts/increment10_comparison.py`, `Cobra/tests/test_increment10_comparison.py`, and `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md`. Read the whole specification, including Results, the last P0 passing verdict, `.agents/RUN_PLAN.md`, and the applicable repository rules, architecture, protocol and task queue. The draft Increment 11 exists but is outside this review. P0 files remain uncommitted and are not part of this change review.

Evidence: `Cobra/runs/increment10_comparison_20261025a`; P0 comparison/check: `Cobra/runs/increment09_preflight_20261025g`.

No repository file or original evidence was edited; no commit, network access, dependency installation, baseline solve or full comparison rerun was performed. Review scripts, output and a deliberately altered COPY of the evidence are under `/private/tmp`. Tests ran with their normal temporary-file behavior. The later temporary scripts disable bytecode writes. No subagent or implementer was used for this independent review.

## Verdict by exit criterion

| Criterion | Verdict | Evidence and limits |
|---|---|---|
| 1 — Three H1 controls pass original criteria | PASS | Independently reloaded all three final OBJs and called the original H1 judge against a freshly constructed reference. Planarity, circularity, validity, turning, length ratio and departure all pass for each. Recorded solver steps are 0, 184 and 189. |
| 2 — Constructed fixtures 1–5 | PASS | Verbose tests pass the feasible 51-degree bound, cylinder sliding/departure/size limits, coplanar and contradictory locked controls, reversal/determinism and collapsed seed. Independently compared fixture 1 forward/reversed: bit-identical, 23 steps each. This fixture verdict does not excuse the late-restoration status bug in R3. |
| 3 — Every named code check | FAIL | Both derivative tests, all five turning answers, zero projected-edge skip, dependent targets, repeat/reverse determinism and rejecting `accept` callback tests pass. The required checked-in cancellation test does not cancel (R2). A stronger independent temporary check demonstrates that the implemented retention/cancel behavior works, but the required durable regression is missing. |
| 4 — Complete 14-case comparison with P0 manifest/verification pattern | FAIL for verification; comparison data complete | All 14 planned cases completed: 12 new, 2 legacy; 12 records kept on resume, two solved afterward; recorded solve accounting 1881.0 s. All 133 manifest entries and 58 saved-source digests independently match. One stale source is exactly the disclosed comparison script. Four matched roof seeds equal P0 geometry and incidence exactly. However, the verifier accepts materially incorrect re-hashed settings, budgets and primary results (R1). The current bundle's numerical failures are legitimate results, not grounds alone for failing this criterion. |
| 5 — No point-to-seed anchoring | PASS | No objective pulls vertices towards their seed positions. Seed-based panel scales, initial winding, declared fixed coordinates and current-step damping are not a point-to-seed anchoring objective. No anchoring ablation is required. |
| 6 — Canonical suite and P0 verification | PASS | Canonical suite: 325 passed, one harmless denied-cache-write warning, 121.62 s. P0 verifier: VERIFY PASS, with its one previously disclosed unresolved non-quad case. |

The Class B scope is respected: the legacy numerical path is preserved, no P2 surface editing or later product capability is claimed by this review. The seed-as-iterate-0 rule is a reasonable disclosed clarification and has a regression test. The N1 merit wording correction is also sound. Neither requires returning to P0.

## Findings by severity

### R1 — P2 / blocking: the P1 verifier does not enforce the frozen experiment or recompute important verdicts

Locations: `Cobra/scripts/increment10_comparison.py:505`, `:512`, `:514`, `:517`, `:521`; `Cobra/tests/test_increment10_comparison.py:14`.

The verifier exempts H1 from settings checks, checks only the explicit `ROOF_LIMITS` subset for new roof/remesh cases, and compares iteration count with the record's own editable phase budgets rather than the frozen 60 + 140. It checks no legacy configuration. It checks `case.json`'s overall pass only against its own recorded gate booleans, and rechecks only flatness and invalid count against the measurements. The recomputed coverage and intersection count returned by `pf.recheck_case` are ignored. Departure, fairness, aspect, length ratio, circularity, H1 original gates, and summary-versus-case agreement are not enforced. Even the declared number of solves is not reconciled.

Independent reproduction uses only a temporary copy. It changes H1 `w_fair` to 123, changes the passing roof's recorded departure gate and case verdict to false while leaving its summary pass true, changes roof polish budget to 440, reports the roof's coverage as 100% rather than 55.88%, and sets `solves_run` to 999. It then refreshes the copy's manifest hashes, as would happen if wrong data were originally produced by the writer. This is a semantic consistency check, not a claim that hashes should prevent an attacker rewriting both data and manifest.

Result: `ok=True`, no errors, no unresolved flags; only the already disclosed stale-script warning. The real geometry and original evidence were not altered. The copy is `/private/tmp/cobra-p1-verifier-5dief278/bundle`.

Required repair: enforce the frozen effective configurations and budgets for all treatments, compare summary/case records, and independently reproduce the applicable geometry gates and primary coverage/departure results. Add failure-path regressions, using temporary fixtures rather than expensive comparison solves. The current four comparison tests test helpers and constants; none exercises `verify` or resume. The existing P0 verifier already treats these distinctions as load-bearing; the new P1 wrapper must not drop them. No finding here invalidates P0's passed verifier.

### R2 — P2 / blocking: the required cancellation regression ends by convergence

Location: `Cobra/tests/test_constrained_solver.py:141` (especially `:147` and `:148`); the overstatement is repeated at `Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md:346`.

The first solve converges at k = 23. The second uses identical numerics and would cancel only at k + 3 = 26; it converges at step 23 first. The assertion explicitly accepts either cancellation or convergence. It therefore passes even if the cancellation branch is removed, and does not show an earlier qualifying iterate surviving subsequent rejection.

Independent observations: the checked-in test's construction returns `converged`, 23 steps, while its callback would cancel at 26. A separate temporary check lowers the convergence threshold, lets `accept` approve only the first qualifying iterate, rejects later iterates, and cancels three steps later. It returns `cancelled` at step 26, `qualifying=True`, and exactly the saved step-23 geometry. Thus the behavior is presently implemented; the required reproducible regression is the defect.

Required repair: make a durable test reach the cancellation branch, assert `stop_reason == "cancelled"`, and assert that the retained earlier qualifying geometry is returned despite later nonqualifying iterates. Keep the existing reject-everything check. Correct the Results claim until this is checked in.

### R3 — P2 / blocking: restoration status is initialized once and misses later broken limits

Locations: `Cobra/src/facade_copilot/planarize/constrained.py:524`, `:552`, `:576`, `:581`, `:600`.

Repair rows are correctly assembled whenever limits are broken. The reporting state is not: restoration starts as `not needed` if the seed holds its limits, and the update/finalization logic only runs when it was already `in progress` or `stalled`. After reprojection creates a broken departure limit, a solve can stop with broken limits and still report `not needed`. A restoration that previously succeeded has the same re-entry problem.

This happens in the submitted evidence, not merely a hypothetical input. Recomputed limit rows at the exported final geometry give:

| Case | Recorded restoration | Actual broken rows | Smallest row |
|---|---|---:|---:|
| ROOF_outline_circular_new | not needed | 9 | -0.0011796477524515588 |
| ROOF_slideoff_plain_new | not needed | 29 | -0.0023979655237691172 |

The first matches the history minimum to rounding, and the second does likewise. The frozen phases section explicitly includes broken limits introduced by reprojection and requires a final failed/succeeded label. This bug does not create a false passing roof geometry, but it violates that reporting contract and obscures the stall diagnosis.

Required repair: enter/re-enter restoration when newly evaluated targets break limits; define/reset its progress accounting for that episode; report the final state and broken count honestly. Add a regression for a fixed curved reference where reprojection introduces a violation. Preserve original evidence; disclose any corrected derived labels separately. No change to the frozen geometry gates or tolerances is justified by this finding.

### N1 — P3 / advisory: stale explanation of the algorithm

Location: `Cobra/src/facade_copilot/planarize/constrained.py:23`.

The module docstring still describes smaller-target retries and an `inconsistent linearisation` termination. The implementation correctly uses achievable targets and does neither. The unused `max_target_halvings` setting at `:78` is already disclosed. Align the explanation with the authoritative step; do not introduce the abandoned stopping behavior.

## Match to “The step (authoritative)”

The numerical core largely matches the frozen algorithm. Locked coordinates are removed through the sparse free-column map. Broken rows enter the weighted repair objective; exact and working-set rows form M/r. The augmented damped solve forms neither M-transpose-M nor M-M-transpose; b is computed as M dn, and shortfall is recorded. The regularized KKT step is corrected with the same augmented solve, checked against actual row residual, and falls back to dn when needed. Multiplier release and predicted-limit addition use the specified order and thresholds, within 50 rounds. Trial normals are renormalized; every initially holding row and the full merit are tested with frozen targets. Main/polish schedules preserve exact and limit rows. Separate feasible and qualifying records and independent flatness are present.

The callback path is implemented correctly in my stronger check. The returned roof patch passes the original geometry gates despite `max_iters`, which is allowed: solver termination and experiment qualification are separate.

R3 is a mismatch with the authoritative phases/reporting contract. Approximate KKT multipliers and nearest-feature changes do not establish convergence on arbitrary meshes; the observed negative cases remain negative evidence. No nonlinear impossibility follows from a stall or inconsistent linearized targets.

## Independent geometry evidence and honesty of Results

A fresh OBJ parser and direct centered SVD/edge/corner/cross-product arithmetic recompute the passing roof patch without using the solver's normals or comparison measurement function:

| Quantity | Independent result |
|---|---:|
| Normalized maximum flatness | 9.588059816801734e-12 |
| Shape/edge/corner validity | all pass |
| Edge range | 750.0075000005206–3999.9600000068694 mm |
| Corner range | 30.223707782766475–149.99900000011604 degrees |
| Maximum edge aspect | 2.9999700000410705 |
| Maximum departure over ALL vertices, face-edge midpoints and centroids | 499.99500003135347 mm |
| Precision floor | 5.383346559918918e-15 |

Departure uses fresh closest-point queries on the immutable reference. Including the boundary-associated samples still passes, so the historical gate's boundary exclusion does not explain away this result.

The saved sampled coverage is 0.5587674335017956 and largest gap 8104.999439804064 mm. These support the stated 56% and 8.1 m. Coverage is a sampled area measure against the seed footprint; it is not a continuous coverage certificate. This is a local geometry success and a poor coverage outcome. The text clearly discloses that distinction; it does not establish a useful full-area roof result.

The crash/resume explanation is consistent with the source diff and records: the first script called the P0 measurement function with a remesh record lacking the expected summary key; the revised adapter supplies it. The revised script adds resume and preserves case files when present. The bundle records 12 kept cases, two remaining completed cases, and 1881.0 s of reported solve accounting. All saved-source bytes match their digest record; only the comparison script differs from current source. The diff includes the measurement handoff, resume, and allowing zero solver steps in verification. No numerical solver-source drift is present. There is no independent pre-crash hash ledger here, so “unchanged since before the crash” is supported by the mechanism and records, not independently certified by a second earlier digest. This disclosure does not require throwing away completed solves.

The stall explanation is a plausible hypothesis, supported by broken reprojected departure rows. It is not an established exclusive cause or a demonstrated remedy. “The other roof setups ... about -1e-3” is too broad: slide-off circular has a recorded last minimum around -0.087. Correct the generalization. The restoration label and cancellation claim need the repairs above.

## P1b assessment and earlier-step decision

Do not go back to P0: it correctly distinguished feasibility, qualification, coverage, and dependent linear targets. The P1 evidence exposes limits of the method and a verification implementation gap; it does not overturn that contract. A bounded negative experiment is permissible under the frozen exit criteria; there was no requirement that every roof/remesh solve succeed.

P1b(a), assigning each side to its own fixed region-boundary curve and adding an explicit coverage acceptance test, is worth testing. Four sides held to curves alone do not guarantee interior coverage, ordering, lack of crossing or feasibility; retain the independent coverage/intersection checks and state numerical thresholds and sampling before runs. Do not retroactively call P1's 56% patch a coverage pass.

P1b(b), at spec lines 398–400, is already the current timing: targets are projected before qp at solver line 552, held during backtracking at 564, and reprojected/rechecked after acceptance at 576. Repeating that description cannot support “removes the stall.” First isolate whether the problem is target movement, working-set changes, restoration behavior, or merit stagnation. Specify an actual changed acceptance/restoration rule and a falsifiable regression. Correct R3's status bookkeeping separately from changes to numerical behavior.

P1b(c), gradual limit tightening for far-out seeds, is a reasonable experimental hypothesis. Temporary relaxed bounds must be clearly separated from final qualification; keep the final original limits, budget, failed cases, and retained-iterate semantics. It needs a frozen tightening rule and tests, not a convergence promise.

Repair and independently re-review P1 first. Then a revised, bounded P1b can be the next Class B experiment. The draft P2 is not approved by this review.

## Exact commands and results

Commands start at `/Users/apple/Desktop/DEV/maxwell` unless shown otherwise. Absolute interpreter: `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

```sh
eval "$(sed -n '/^[^#[:space:]]/p' .review-test-command)"
```

Exit 0: 325 passed, 1 warning in 121.62 s. The file expands to `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`. The warning is pytest being denied a write to `/Users/apple/.pytest_cache/v/cache/nodeids`; nonfatal sandbox sysctl messages also appeared.

```sh
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment10_comparison.py --verify $PWD/runs/increment10_comparison_20261025a
```

Exit 0: `VERIFY PASS`. One warning: `stale source: scripts/increment10_comparison.py has changed since this run`. No flags. R1 explains why this passing command is necessary but insufficient.

```sh
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -v -p no:cacheprovider
```

Exit 0: all 23 named P1 tests passed in 10.48 s. The ineffective cancellation test is included in that count.

```sh
cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment09_preflight.py --verify $PWD/runs/increment09_preflight_20261025g
```

Exit 0: `VERIFY PASS (1 flags)`. The only flag is `UNRESOLVED QR_principal_guided`: four triangular faces, outside the quad-only solver contract; no substitution of another mesh. This is the same disclosed limitation accepted at P0. No stale-source warning.

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_review_checks.py > /private/tmp/cobra_p1_review_checks.out 2>&1
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_gate_checks.py > /private/tmp/cobra_p1_gate_checks.out 2>&1
```

The first script inventories all 14 results, independently parses and measures the passing roof, reproduces the ineffective test, actually cancels after later rejection, then exercises the verifier on the temporary re-hashed copy. The second independently rejudges all three H1 exports, recomputes late broken-limit rows, checks every manifest/snapshot digest and compares the four matched P0/P1 roof seeds. Detailed numerical output is retained in the adjacent `.out` files. Both scripts exit 0. The corrupted-copy verifier returns `ok=True` with no errors; H1 original gates all pass, manifest and saved-source checks all pass, and all four roof seeds match P0 exactly.

An additional absolute-interpreter heredoc imported the fixture helpers, solved fixture 1 forward and reversed, and asserted `np.array_equal(a.V, b.V)`: exit 0, bit-identical, 23 steps each. Routine read-only inspection used cat, sed, tail, rg, nl, wc, ls, git status and diff. `git diff --check --` on the five P1 paths exits 0 (these new files are untracked, so this is not a substitute for source review).

One exploratory script, `/private/tmp/cobra_p1_restoration_check.py`, exited 1 because its assertion inspected the previous accepted history after a callback changed the reference. That artificial changing-reference setup is outside the immutable-reference contract and is not used to support any finding. R3 instead uses the actual saved roof geometry with the fixed reference, as reproduced by `cobra_p1_gate_checks.py`.

## Bounded handoff

Repair R1–R3 against the same acceptance criteria, preserve the original evidence, and return for independent review. Do not tune limits or replace negative outcomes. The user permits up to three repair rounds under RUN_PLAN; this is the initial P1 review. No P0 repair, new baseline, architecture expansion or immediate full comparison rerun is requested by this verdict.

_Appended verbatim by Claude from /private/tmp/cobra_p1_review_1.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 10 / roadmap P1 — Codex re-review after repair round 1: FAIL / REPAIR REQUIRED

Verdict: FAIL / REPAIR REQUIRED. P1 does not yet pass. R2 and N1 are closed. R1 is substantially repaired but still accepts incorrect primary numerical results. R3's reporting implementation is repaired on inspection, but the requested fixed-reference regression is still missing. These are bounded P1 repairs; no finding requires returning to P0, Increment 08, Increment 07 or another closed step. Do not advance to P1b or P2 on this verdict. The user permits three repair rounds; this is the review after round 1.

## Scope and discipline

Reviewed only the submitted P1 solver, its tests, the comparison runner, its tests and INCREMENT_10_P1_CONSTRAINED_SOLVER.md. Read the previous FAIL verdict, R1–R3 and N1, the repair section and revised P1b, the repository rules, architecture, protocol, task queue, handoff and RUN_PLAN. The handoff's older checkpoint text is superseded by the explicit current request and RUN_PLAN. P0 files remain outside the change review. Re-running the P0 evidence verifier below is criterion 6 verification, not a new P0 review.

No repository file or original evidence was edited. No commit, network access, dependency installation, new baseline solve or full comparison solve was performed. Review scripts and deliberately altered evidence copies are outside the repository under /private/tmp. No subagent or implementer participated. Python ran with bytecode writes disabled; pytest attempted its normal cache write, which the sandbox denied harmlessly.

## Findings and disposition

### R1 — P2 / blocking: primary coverage and departure records still escape semantic checks

Locations: Cobra/scripts/increment10_comparison.py:734–749, especially the unused m_again at 734 and the selected-field comparison at 740–743.

The repair now checks the effective new, H1 and legacy configurations, frozen iteration settings, solve count, summary verdict/stop/iteration agreement, original geometry gate booleans, flatness, invalid count, covered fraction, largest gap, sampled departure max/p95 and crossing count. This is substantial progress. The original review's exact combined tampering probe is now rejected; details are recorded with the command results below.

However, recheck_case returns both candidate_to_region_max and region_to_candidate_max, overhang and area measures, and perimeter distances. verify discards these results. It also computes the family-specific numerical measures as m_again, then checks only g_again, leaving original.measures unverified. A correct pass/fail boolean does not make a wrong reported departure value acceptable.

Independent temporary-copy probe: in ROOF_outline_plain_new, changed candidate_to_region_max, region_to_candidate_max, overhang_max, uncovered_area, overhang_area and overlap_area_estimate in results.json to 123456789.0. Changed case.json original.measures.dev_mm_max to 123456789.0 mm. Refreshed the copy's manifest hashes. Neither geometry nor any gate boolean changed. The script is /private/tmp/cobra_p1_review2_extra.py. The verifier returned ok=True and errors=[], with only the disclosed warnings and restoration flags. The probe exited 1 because its assertion that incorrect measurements must be rejected failed; this is the reproduced defect, not a replay crash. Output and temporary-copy location are recorded below. This tests wrong writer output with internally matching hashes, not resistance to an attacker rewriting a manifest.

Required repair: compare the returned family-specific numerical measures with original.measures and compare the complete primary coverage result at its recorded final sampling step, including both directions and overhang. Use explicit tolerances and handle optional values. Add cheap temporary-bundle failure regressions that isolate these omitted values. Preserve the real bundle. Do not change gates, solver numerics or historical outcomes.

### R2 — CLOSED / PASS

Cobra/tests/test_constrained_solver.py:141–163 now makes convergence unreachable, approves only the first qualifying iterate, rejects later iterates and cancels three steps later. It asserts exactly cancelled, the step count, qualifying=True and bit-identical retained geometry. It ran successfully in both the verbose P1 checks and full suite. The reject-everything test remains. This fixes the original durable-regression defect.

### R3 — P2 / required regression incomplete; implementation repaired on inspection

Cobra/src/facade_copilot/planarize/constrained.py:527–543, 574 and 611–630 now enters an episode whenever freshly evaluated limits break, resets its best/stale/stalled accounting for each episode and finalizes against the final projected limits. It can re-enter after a successful episode. The saved-source diff shows bookkeeping, result metadata, removal of an unused setting and explanation changes, with no change to the numerical step. The old evidence is correctly preserved rather than silently relabelled.

The verifier explicitly reports corrected failed-restoration labels for the three disclosed roof cases. These derived labels concern the saved final geometry, not a reconstructed full episode history. The skirt's removed ring is unavailable, so its full restoration state cannot be replayed; the spec discloses this limit.

The previous required repair specifically asked for a fixed curved reference where reprojection introduces a violation. Cobra/tests/test_constrained_solver.py:166–183 instead changes a plane's height after a counter reaches four projector calls. This is openly described, but it is outside the immutable-reference contract and depends on incidental call count. It checks entry into a late failed episode; it does not reproduce a changed closest point/normal on one unchanged reference, or successful restoration followed by re-entry.

Required bounded completion: add the requested fixed curved-reference regression. Assert initial limits hold, a later fresh projection breaks at least one, and the final failed/succeeded label and broken count match fresh end measurements. Keep the current synthetic bookkeeping test if useful. An additional re-entry test would strengthen coverage, but is advisory rather than a new acceptance condition. No original geometry failure or tolerances need changing.

### N1 — CLOSED / PASS

The module explanation now describes the achievable normal step, shortfall and weighted repair rows. It no longer claims target-halving retries or inconsistent-linearisation termination. The unused max_target_halvings field was removed; historical records carrying it receive an explicit retired-setting warning. This is consistent with the actual method.

### Minor documentation count

The spec says 21 solver tests plus 9 comparison tests and reports 30 P1 tests. The actual verbose run collected 29: 20 solver tests and 9 comparison tests. Correct that count; it is not an additional checkpoint blocker. The full-suite count of 331 is correct.

## Exit criteria 1–6

| Criterion | Verdict | Evidence and boundary |
|---|---|---|
| 1 — H1 controls | PASS | All three saved final controls rejudge against the original H1 gates in the current verifier. No solver numerical change invalidates the earlier independent H1 checks. |
| 2 — Fixtures 1–5 | PASS | Verbose fixture tests pass feasible bound, cylinder outline/departure/size limits, coplanar and contradictory locked controls, winding/determinism and collapsed-seed honesty. R3's remaining regression requirement is listed separately. |
| 3 — Named code checks | PASS | Both derivative cases, five turning answers, projected-zero-edge skip, dependent targets, bit-identical repeats/reversal, real cancellation/retention and reject-everything all pass. |
| 4 — 14-case comparison and verification pattern | FAIL | All 14 outcomes are completed, with 133 matching manifest entries and 58 matching saved-source hashes; 1881.0 s recorded solve accounting. The current verifier still accepts materially incorrect primary numerical records (R1). |
| 5 — No point-to-seed anchoring | PASS | The repair adds no objective anchoring vertices to seed positions; the numerical step is unchanged. No anchoring ablation is triggered. |
| 6 — Canonical suite and P0 evidence verification | PASS | 331 tests pass; P0 verifies with its one previously accepted unresolved non-quad case. No P0 change review was performed. |

The passing outline/plain patch remains a local geometry success with approximately 56% coverage and an 8.1 m largest sampled gap. It is not a qualified full-region roof. Negative roof/remesh outcomes do not themselves fail this bounded experiment or establish impossibility. No changed acceptance limit or fresh full comparison run is justified by the remaining review findings.

## Revised P1b

The revised P1b is a sound, bounded direction for a separately frozen Class B experiment, conditional on closing P1. It now proposes actual changes: all four sides assigned to their own region curves, an explicit sampled coverage gate, a blocking-limit rule and a frozen tightening schedule for far-out seeds. It withdraws the earlier proposal to repeat reprojection timing that already existed. The scratch observations are correctly labelled implementer notes and hypotheses, not reviewed evidence or an infeasibility proof.

It is not yet an executable frozen specification. Before running, state numerical coverage/gap thresholds and sampling, curve construction and vertex assignment/order, the exact blocking rule and regression, and the complete relaxation/tightening schedule and budget accounting. A linear blocking fraction cannot alone guarantee a nonlinear limit holds; retain the original nonlinear per-limit checks and merit test. Final qualification and retained qualifying iterates must always use the original final limits, even while temporary relaxed bounds guide exploration. Keep crossing checks: boundary placement alone does not ensure interior coverage or prevent overlap. If the three changes are tested together, report their combined effect and avoid attributing improvement to one without an isolating control.

The proposed seeds and budgets can remain bounded. Failure after a frozen P1b would be useful evidence for considering P2, not proof that the fixed-surface problem has no solution. This review does not authorize P2 or approve its draft.

## Exact verification record

All commands start at /Users/apple/Desktop/DEV/maxwell unless another working directory is shown. Interpreter: /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python. PYTHONDONTWRITEBYTECODE=1 or -B was used to prevent import cache writes.

Canonical command read from .review-test-command at the root:

```sh
PYTHONDONTWRITEBYTECODE=1 zsh -c 'eval "$(sed -n "/^[^#[:space:]]/p" .review-test-command | head -n 1)"'
```

Exit 0: 331 passed, 1 warning in 142.40 s. The file expands to cd Cobra followed by the absolute facade-copilot interpreter resolved through conda info --base and pytest tests/ -q. Warning: denied cache write under /Users/apple/.pytest_cache; nonfatal sysctl sandbox messages also appeared. Log: /private/tmp/cobra_p1_review2_suite.log.

From Cobra/:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -v
```

Exit 0: 29 passed, 1 denied-cache warning in 52.85 s. Log: /private/tmp/cobra_p1_review2_p1tests.log.

From Cobra/:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment10_comparison.py --verify "$PWD/runs/increment10_comparison_20261025a"
```

Exit 0: VERIFY PASS (3 flags). The three flags correct restoration to failed with 9, 29 and 15 broken limits for outline/circular, slide-off/plain and slide-off/circular respectively. Warnings: retired max_target_halvings in 12 records and the two disclosed stale sources, constrained.py and increment10_comparison.py. Log: /private/tmp/cobra_p1_review2_verify.log. A passing real-bundle replay does not negate R1's failure-path probe.

From Cobra/:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify "$PWD/runs/increment09_preflight_20261025g"
```

Exit 0: VERIFY PASS (1 flags). Only flag: QR_principal_guided has four triangles, outside the quad-only solver contract, and remains not solvable without substituting another mesh. No stale-source warning. Log: /private/tmp/cobra_p1_review2_p0verify.log.

Original earlier tampering probe, extracted into its own script without the old unrelated cancellation diagnostic:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_review2_tamper.py
```

Exit 0: asserts verifier ok=False. Six errors correctly identify solve count 999, H1 w_fair=123, roof polish budget 440, summary/case disagreement, false departure gate and coverage changed to 100% versus recomputed 0.5587674335017956. Log: /private/tmp/cobra_p1_review2_tamper.log. Copy: /private/tmp/cobra-p1-verifier-uerm2_im/bundle.

Additional omitted-primary-measures probe:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_review2_extra.py
```

Exit 1: verifier returns ok=True, errors=[], causing AssertionError: INCORRECT primary measurements accepted. It accepts the six falsified coverage/overhang/area values and falsified case departure described in R1. Log: /private/tmp/cobra_p1_review2_extra.log. Copy: /private/tmp/cobra-p1-extra-ihzqr2i8/bundle. Original evidence was untouched.

An independent hashlib pass checked all 133 manifest entries and all 58 saved-source hashes against the original bundle. All match. results.json lists 14 completed cases, 14 solves, and 1881.0 s of solve accounting. The only current-source differences are the two disclosed files. Direct diff against the saved solver confirms no numerical-step changes in this repair. Final git status matches the initial set of modified/untracked paths, including all pre-existing P0 and unrelated work. Routine inspection used cat, sed, tail, rg, wc, ls, git status and diff.

## Bounded handoff

Complete R1's numerical-record checks and R3's fixed-reference regression under the unchanged criteria; update the test count. Keep all original evidence and negative results. Then re-review P1. R2 and N1 need no further repair. Nothing requires going back to an earlier milestone. No later implementation was performed or approved here.

_Appended verbatim by Claude from /private/tmp/cobra_p1_review_2.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 10 / roadmap P1 — Codex re-review after repair round 2: PASS

Verdict: PASS. P1 meets frozen exit criteria 1–6 after repair round 2. R1 and R3 are closed; R2 and N1 remain closed. No blocking finding or further P1 repair remains. Nothing requires returning to P0, Increment 08, Increment 07 or another earlier step.

## Scope and review discipline

Reviewed the five submitted P1 files: the constrained solver, its tests, the comparison runner, its tests, and INCREMENT_10_P1_CONSTRAINED_SOLVER.md. Read the previous round-1 FAIL verdict at the end of .agents/review-log.md, the round-2 repair record, the Cobra operating rules, architecture, review protocol, task queue, handoff and RUN_PLAN. The user's allowance of three repair rounds supersedes the older two-round limit. This is the re-review after repair round 2.

P0 was not re-reviewed. Its existing evidence verifier was run only because P1 exit criterion 6 requires it. Inspection of the measurement helper called by the P1 verifier was limited to understanding that call and its inputs. No later milestone or P1b implementation is approved by this review.

No source, specification, review log or original evidence was edited. No commit, network access, dependency installation, new baseline run or full 14-case solve was performed. The P1 test fixture runs its small synthetic comparison in a temporary directory. Deliberately altered copies and review scripts are under /private/tmp, outside the repository. No implementer or subagent participated in this independent review.

## Finding dispositions

### R1 — CLOSED / PASS

Locations: Cobra/scripts/increment10_comparison.py:676–697, 758–780; Cobra/tests/test_increment10_comparison.py:128–142.

The previously unused family-specific measurement result is now compared recursively with original.measures. The entire primary final coverage result is also compared recursively with the geometry replay at the recorded final sampling step. This covers both distance directions, overhang, gap, areas, sampled departure and nested perimeter values. These comparisons use explicit relative tolerance 1e-9 and absolute tolerance 1e-12. Optional None values must match; missing keys and unequal list lengths are differences.

The seven added regressions independently corrupt a family-specific departure measure and each of the six coverage/area fields omitted by the old verifier. All pass. Additional direct checks of the recursive helper reject a changed nested perimeter value, None versus a number, a missing optional key, and a changed list element; a perturbation inside the stated numeric tolerance is accepted and one outside is rejected.

Both earlier real-bundle tampering probes now fail verification as required. The original combined probe returns ok=False with six errors: false solve count, H1 settings, roof iteration budget, summary disagreement, false departure gate and false coverage. The formerly accepted extra probe also returns ok=False: it identifies the falsified original.measures.dev_mm_max and all six falsified coverage/area values. Its two grouped errors enumerate all seven wrong values. Both probe scripts exit 0 because their rejection assertions now hold.

These probes deliberately refresh hashes only in temporary copies. They test whether incorrect writer output can slip through with internally matching hashes; they do not claim that a self-contained manifest authenticates evidence against an adversary rewriting every record.

### R3 — CLOSED / PASS

Locations: Cobra/tests/test_constrained_solver.py:253–286; Cobra/src/facade_copilot/planarize/constrained.py:527–543, 574, 611–630.

The requested durable regression now uses one unchanged analytic cylinder. The seed has no broken limits; interior vertices start 9.9 mm outside a radius-5 m cylinder under a 10 mm departure cap. No projector state or call counter changes that reference. The test exercises late restoration and re-entry, then checks the final label against freshly projected end measurements.

I independently traced accepted geometry and compared the same step against its frozen targets and fresh targets, keeping the seed's panel-side normals fixed for all limit measurements. Radial distance was also computed directly as abs(sqrt(y*y + z*z) - 5 m). This confirms the physical violation rather than relying only on episode labels:

| Observation | Independent result |
|---|---:|
| Seed minimum scaled limit | 0.00999009990085225; zero broken rows |
| Seed maximum departure | 9.900000000000908 mm |
| Step 1 minimum at frozen targets | approximately -3.94e-14; holding |
| Step 1 minimum after fresh projection | -0.0921712568901028; six broken rows |
| Step 1 maximum true radial departure | 10.921603351775389 mm |
| First restoration episode | starts at step 1, succeeds at step 5 |
| Re-entry | step 6, one broken row; fresh minimum -1.139851304654906e-6 |
| Second restoration episode | succeeds at step 7 |
| Termination and final label | converged at step 30; succeeded at step 7 (2 episodes) |
| Freshly measured broken rows on returned geometry | 0 |

The trace also verifies that locked corners remain bit-identical to the seed. It supplies stronger evidence than the original moving-plane test, which remains explicitly synthetic. Script and full trace: /private/tmp/cobra_p1_review3_fixed_reference.py and /private/tmp/cobra_p1_review3_fixed_reference.log; exit 0.

The solver changes relative to the saved comparison source are restoration bookkeeping, result metadata, removal of an unused setting, and explanatory text. The numerical step is unchanged. Historical evidence remains intact; derived corrections are reported separately by the verifier.

### R2 and N1 — remain CLOSED / PASS

The real cancellation/retention regression still passes: convergence is made unreachable, only the first qualifying geometry is approved, later iterates are rejected, and cancellation returns exactly the approved geometry with the cancelled label. The reject-everything test also passes. The module explanation describes achievable targets and shortfall consistently with the implementation. The retired unused setting remains explicitly disclosed in historical records.

The documentation test count is corrected: 21 solver tests plus 16 comparison tests, 37 P1 tests in total. The full suite has 339 passing tests.

## Frozen exit criteria 1–6

| Criterion | Verdict | Evidence and boundary |
|---|---|---|
| 1 — H1 controls pass their original gates | PASS | All three saved H1 outputs rejudge successfully from exported geometry; no solver numerical change invalidates them. |
| 2 — Fixtures 1–5 | PASS | Verbose tests pass the feasible-bound fixture in both windings, cylinder outline/departure/size checks, coplanar and contradictory locked controls, reversed deterministic geometry, and collapsed-seed honesty. |
| 3 — Named code checks | PASS | Both full derivative cases, all five turning answers, projected-zero-edge skip, dependent targets, identical/reversed runs, actual cancellation with retention and reject-everything checks pass. The new fixed-reference restoration regression also passes. |
| 4 — Complete 14-case comparison and verification | PASS | 12 new-solver and two legacy cases completed; 14 recorded solves, 1881.0 s solve accounting. All 133 manifest hashes and all 58 saved-source hashes match. The real bundle verifies, and the old false-record probes are rejected. |
| 5 — No point-to-seed anchoring | PASS | No objective penalizes distance to seed vertex positions. Seed-based scaling, orientation and declared locks are not a point-to-seed anchoring objective. No anchoring ablation is triggered. |
| 6 — Canonical suite and existing P0 folder verify | PASS | Canonical command: 339 passed. Existing P0 folder: VERIFY PASS with the one previously accepted unresolved non-quad case. No P0 change review. |

## Evidence limits and earlier-step decision

The outline/plain roof patch still passes the original exported geometry gates but covers only 0.5587674335017956 of the sampled intended region, with a largest sampled gap of 8104.999439804064 mm. That is a local geometry success and poor coverage, not a full-region roof qualification. The other roof/remesh failures remain part of the experiment. Their failure does not demonstrate nonlinear impossibility.

The comparison verifier reports the same three derived restoration corrections: outline/circular has 9 broken solver limits, slide-off/plain 29, and slide-off/circular 15. Their stored labels say not needed; the reported corrected labels say failed. Warnings identify the retired unused setting in 12 records and the two disclosed stale sources. These are understood historical reporting differences, not new solver geometry changes or hidden passing outcomes.

The missing outer ring prevents replay of the skirt solves' full restoration state; that limitation remains disclosed. Derived final-state corrections do not reconstruct complete historical episode traces. The crash/resume record also has no separate pre-crash hash ledger; this repair does not create one or strengthen that historical claim.

The bounded Class B P1 checkpoint passes. No third repair round or replacement comparison run is required. Preserve the original bundle and its failures. There is no reason to reopen an earlier milestone on this evidence. A later experiment must freeze its own changes and acceptance tests. This verdict does not qualify general arbitrary meshes, continuous coverage, global intersections, fabrication, or P2 surface editing.

## Exact verification record

Repository root: /Users/apple/Desktop/DEV/maxwell. Interpreter: /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python. The following commands were independently executed; outputs are retained outside the repository.

Canonical command, read directly from .review-test-command:

```sh
PYTHONDONTWRITEBYTECODE=1 zsh -c 'eval "$(sed -n "/^[^#[:space:]]/p" .review-test-command)"' > /private/tmp/cobra_p1_review3_suite.log 2>&1
```

Exit 0: 339 passed, one warning in 156.66 s. The command resolves the absolute environment interpreter through conda info --base, changes to Cobra, and runs pytest tests/ -q. The warning is a denied write to /Users/apple/.pytest_cache/v/cache/nodeids; nonfatal sandbox sysctl messages also appeared.

From Cobra/:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10_comparison.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment10_comparison_20261025a > /private/tmp/cobra_p1_review3_verify.log 2>&1
```

Exit 0: VERIFY PASS (3 flags). No errors. The three label flags and 14 warnings are explained above; the warning count is 12 retired-setting records plus two stale sources.

From Cobra/:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -v -p no:cacheprovider > /private/tmp/cobra_p1_review3_p1tests.log 2>&1
```

Exit 0: all 37 named P1 tests passed in 69.83 s. Cache provider disabled for this targeted run.

From Cobra/:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment09_preflight.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment09_preflight_20261025g > /private/tmp/cobra_p1_review3_p0verify.log 2>&1
```

Exit 0: VERIFY PASS (1 flags). Only flag: UNRESOLVED QR_principal_guided, four triangular faces outside the quad-only contract, not substituted with another mesh. This is the previously accepted limitation, not a new P0 finding.

Earlier tampering probes, unchanged and run against the current verifier:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_review2_tamper.py > /private/tmp/cobra_p1_review3_tamper.log 2>&1
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1_review2_extra.py > /private/tmp/cobra_p1_review3_extra.log 2>&1
```

Both exit 0; both deliberately corrupted copies return ok=False. The first returns six errors, the second two grouped errors covering all seven previously omitted values. Temporary copies: /private/tmp/cobra-p1-verifier-4idlcvv2/bundle and /private/tmp/cobra-p1-extra-4ofiibig/bundle. No mutation is made to the real folder.

Additional read-only source/manifest inventory: /private/tmp/cobra_p1_review3_inventory.py, exit 0; output /private/tmp/cobra_p1_review3_inventory.log. A second inventory is byte-identical. All saved-source hashes match; only constrained.py and increment10_comparison.py differ from current source, as disclosed. The aggregate SHA-256 of the sorted mapping of every original bundle file to its digest is aad0c26038e4234495c91016f89fec0d5e15f39966a0de1b7a97c13e2fa22816, unchanged across both inventories. Reviewed-file hashes are recorded in /private/tmp/cobra_p1_review3_scoped_hashes.json.

Existing unrelated changes were preserved. A new untracked INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md appeared during the review; it was not opened, edited or included in this verdict. No review-log entry was appended because the user requested the complete verdict only in /private/tmp.

_Appended verbatim by Claude from /private/tmp/cobra_p1_review_3.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 10b / P1b specification readiness review 1: NOT READY

**Verdict: NOT READY to implement and run as a frozen Class B experiment.** The direction is bounded and consistent with the purpose of P1b, but the draft still leaves numerical and experimental choices to the implementer. The blocking regression is useful and independently reproduces its main claim; its five-round control claim needs correction. P1 remains passed. No finding here requires reopening P0 or rerunning the original P1 comparison.

Reviewed: INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md, the passed constrained.py and its tests, INCREMENT_10_P1_CONSTRAINED_SOLVER.md including Results and P1b notes, the last passing review-log entry, RUN_PLAN.md, Cobra's operating rules, architecture, task queue, review protocol and handoff. Inspected the comparison and coverage code to resolve inherited definitions. The old handoff/task queue contains stale status; the user's current request, RUN_PLAN and final P1 verdict establish the active checkpoint. RUN_PLAN records the user's allowance of three repair rounds, superseding the older two-round rule.

## Readiness by criterion

| Criterion | Verdict |
|---|---|
| Bounded changes and immutable original reference | Direction sound; effective configuration and feature switches still need freezing |
| Coverage thresholds and final sample spacing | PASS as stated: covered fraction >= 0.99, gap <= 0.25 m, median seed edge / 8; independent limited crossing check retained |
| Curve construction, assignments and order | Incomplete: exact samples, projection rules, assignments and order verdict need definition |
| Blocking rule and compatibility with P1 | Incomplete at edge cases and working-set exhaustion; original nonlinear acceptance must remain |
| Falsifiable cylinder regression | Main positive/negative contrast reproduced; five-round no-change control is false |
| Tightening schedule | Formula and 30/200 counts stated; row meaning and integration into acceptance/restoration remain undefined |
| Run matrix and attribution | 12 solves count correctly; remesh treatment (a) is misleading and comparisons need naming |
| Budgets, evidence checks and milestone exit | Numerical solve caps stated; execution accounting, verification and explicit exit criteria incomplete |

## Exactly what must change before the first P1b comparison run

The following eight items are required. They can be resolved without a parameter search, a new dependency, a new surface, or a larger comparison matrix.

### 1. Finish the boundary contract (draft lines 19–30)

Define eight equal subsegments per original seed edge, including endpoints once, if that is the intended meaning of “subdivided 8 times.” State that interpolation is in the immutable seed's 3D coordinates, followed by closest-point projection onto the original reference, and that these polylines are built once and never rebuilt from the moving candidate. Name the projector and its deterministic tie rule. Define closest segment, clamping, tangent choice at polyline knots, equal-distance ties and zero-length segments. Reuse existing deterministic routines where possible; identify them.

Give the four sides as explicit index arrays on idx.reshape(ni,nj): idx[:,0], idx[0,:], idx[-1,:], idx[:,-1], with their traversal directions. “Last column” is less precise than the actual index. List locked IDs, remove them from sliding rows once, and preserve locked seed coordinates. P1's outline-held setup locked all four patch corners, although only two are on the roof edge; correct the opening “two corners were held” wording to distinguish these facts. Report the distances of locked corners from the curves, as P1 already does, rather than moving them silently.

Freeze a vertex-to-side mapping. The existing outline_project callback receives coordinates, not vertex IDs; the adapter must preserve its positional mapping after locked vertices are removed. It must never select another side merely because it becomes nearer. Include a test where the wrong side is nearer.

“Reported, not enforced” and “must keep their order” need one explicit meaning. It is reasonable to keep order out of the solver but fail the final result on a reversal. State whether that is the rule, define the signed arc-length comparison and numerical tolerance, and whether coincident parameters count as failure. Independently measure nearest distance to each assigned curve after export, with a declared tolerance; exact outline rows alone are not that measurement, especially at clamped endpoints. Do not imply the P0 crossing check detects every order reversal: it excludes face pairs sharing any vertex and misses coplanar overlaps. Add a small failing-order control.

### 2. Complete the blocking rule, including the P1 loop boundary (lines 40–50)

Specify that g and G use the same current targets, bounds, row scaling and fixed-coordinate elimination as the step, held fixed through all its backtracks. Express the slack through cfg.limit_slack (default 1e-6), or explicitly disallow changing it for this experiment. Define the empty-candidate case as t0=1, deterministic tie-breaking, and the accepted-step/carry-forward rule when nonlinear backtracking shortens t below the predicted blocking fraction. Preserve P1's multiplier release policy; “joins” must not secretly mean pinned forever.

Handle the permitted negative numerator. For example g=-0.75e-6 is holding under P1's slack, but g+0.5e-6 is negative. The draft then proposes a negative trial length. The scratch code clamps this to zero, which the draft does not say and which can admit a zero-progress step. Freeze a safe treatment and its progress/termination behavior, and test it. Keep the nonlinear held-limit test and the existing merit tolerance, normal renormalisation and maximum 12 halvings unchanged. Do not replace them with the linear fraction.

Resolve which working set the blocker excludes. In current P1, qp can add a row on its last allowed round and return without ever recomputing dx with that row; it can likewise release a row on its last round. Thus the returned active list is not necessarily the set used to compute the returned step. Define the treatment of these pending rows explicitly and test final-round add/release cases. A row appended after the last solve must not be described as already enforced by dx. Keep numerical changes confined to the approved rule and record any resulting difference from the scratch recipe.

### 3. Correct and freeze the blocking regression (lines 51–58)

Use the exact cylinder() seed, CFG2 fields, fixed corners, outline callback and check2 measurements from test_constrained_solver.py, changing only max_active_rounds and the blocking feature switch. Add durable tests before the comparison. With one and two rounds, require the disabled rule to reproduce the failure and the enabled rule to converge and pass independent flatness, departure, outline, edge and validity checks. Treat the reported tiny residuals as observations; the exit threshold is flatness <=1e-10, not equality to a last-bit number. Retain deterministic/winding checks.

Correct the five-round statement. Both versions qualify, but they do not follow the same path or return the same geometry. Use the default 50-round case as the observed no-blocking/no-change control, and assert that no blocking event occurred before requiring identical output. Instrument the new rule so the low-round tests establish that it actually fires and carries the identified row forward. This fixture demonstrates a bounded failure and repair; it does not establish that all roof stalls have this cause or guarantee general convergence.

### 4. Define the tightening schedule in terms of actual solver rows (lines 62–69)

The formula alone does not define b_seed. P1 has lower and upper edge rows, two angle rows, a fold row, two-sided departures at multiple sample families, ordered aspect-pair rows, two length-ratio rows per triple and projected-turn rows. Enumerate which are eligible and how each broken row's temporary bound is formed. State whether relaxation is per row/sample or per whole config field. A single relaxed global edge_max would also relax edges that held at the seed, contrary to the draft. Define “broken” using the official or safety-inset bound and an explicit slack. Preserve P1's safety margins at the final bounds.

State whether interpolation is in physical length/ratio/angle units or in scaled residual space. Interpolating an angle and its cosine gives different schedules. Fix row normalisation; changing lmin also changes outline scaling and other rows, and changing departure_max changes both its numerator and denominator. Explain the treatment of absent/disabled rows and projected-zero-edge turning rows, and keep row identity stable as targets and row availability change. A raw array index cannot safely identify a constraint across such changes.

Define k precisely: seed evaluation, first attempted step, accepted-step count versus attempted-step count, failed backtracking and step 30. Tighten once per declared outer step, never inside its line search. State how the active set is carried across bound changes. Specify which bounds are used for working-set membership, repair rows, blocking, nonlinear held-limit checks and merit. Compare trial and current merit at the same bounds and targets, not across two schedule stages.

Keep a separate fresh evaluation at the real final limits for feasible/qualifying retention, convergence and restoration labels. The draft already requires this for feasibility/qualification; extend it explicitly to convergence and restoration so a relaxed seed cannot be labelled restored or end the solve as a relaxed success. State early-convergence behavior before step 30. Preserve P1's restoration episodes, re-entry and final fresh-target measurement. Add tests of k=0/1/30, unchanged initially holding rows, both lower/upper limits, real-limit rejection during relaxation and final restoration reporting.

### 5. Freeze judging and retention for every case

State that the new coverage and crossing gates apply to all 12 P1b outputs, or list any exceptions explicitly. Reuse the original P0 coverage rule including reach, 60-degree tilt, area weighting, nested refinement and reported refinement change. Identify the immutable region: P1's seed-footprint region for patches and whole-reference region for remeshes. Keep the existing region construction fixed for comparison; eight-segment constraint curves do not silently replace P1's four-subdivision region mesh. Store the actual h and units. There is no need to change the proposed 0.99/0.25 m thresholds.

Name the complete independent gate function for each family. P1's judge_qr omits an independent length-ratio gate even though the solver has length_ratio_max=1.5; the roof judge includes it. Say explicitly whether the P1b remesh verdict inherits judge_qr or adds that check. Do not silently claim all original checks cover it.

Separate solver qualifying, original-gate pass and P1b full pass in records. Freeze whether the new end checks participate in the accept callback/retained-iterate selection or only judge the returned P1 output. If only end checks are used, disclose that an earlier full-coverage iterate may not be the returned best-flatness iterate. If used for retention, define the evaluation cadence and its budget. Every retained qualifying iterate must use real final limits; relaxed best-feasible geometry must never replace it as qualifying.

### 6. Correct the matrix labels and name the attribution comparisons (lines 73–86)

Give stable case IDs, exact P1 seeds/tags, order and baseline record IDs; freeze all effective ConstrainedConfig fields, including the normal 50 active rounds, the 60+140 phase split and fairness choice, plus explicit independent switches for (a), (b), (c). An inactive switch must reproduce the passed P1 behavior. Build on the passed solver; do not copy the whole scratch solver, which lacks P1's repaired restoration episodes and contains obsolete fields and debug code.

Run 5's remesh boundary rule is already P1's rule. It is not treatment (a), which assigns each patch side to its own immutable curve. Mark (a) unchanged/not applicable on remeshes and keep P1's dynamic nearest-of-four-reference-edges rule and fixed-ID selection. If fixed per-edge assignments are intended instead, they are an additional intervention and need their own frozen contract and attribution control.

The existing 12 solves suffice if the claims are limited correctly. For patches, compare run 1 and run 2 separately with the matched outline-held P1 baseline; run 3 versus run 1 isolates adding (b) with (a) present, and versus run 2 isolates adding (a) with (b) present. For remeshes, run 4 versus P1 isolates (c); run 5 versus run 4 isolates adding (b) with (c) present. There is no remesh (b)-only run, so do not claim its standalone effect or a separately measured interaction. Rescore saved baselines under the new gates without rewriting their historical P1 verdicts. Attribute coverage gains to changed boundary conditions as such, not to a solver-only improvement.

### 7. Add explicit execution, evidence and milestone exit rules

Retain 12 comparison solves, 200 total outer steps including tightening, 900 s per solve and 10800 s total solve budget. Specify what the cap includes (setup/export/measurement versus solve), the clock used, fixed ordering, timeout/error/cancellation records, no tuning or automatic retries, and treatment of partially completed cases. Separate fixture/test and measurement time from the comparison budget. Say whether a timeout that prevents the complete matrix is an incomplete milestone or an accepted recorded negative; it must not disappear from the plan.

Require a new evidence folder, copied inputs and code/config hashes, saved curve samples and vertex assignments, seed/final geometry, schedule and blocker diagnostics, per-step timing, all gate values, baseline links and exact commands. Use the passed manifest/--verify pattern: independently reload geometry and recompute the original and new gates, boundary/order distances, real-limit status, every primary coverage measure, declared sampling rule, settings, case matrix and budgets. Add small tampering regressions for new fields; do not rely on validating only values at an arbitrary recorded h. Resume must verify saved identity and completed records before reuse; do not overwrite the original P1 bundle.

List executable exit criteria: boundary/blocking/tightening regressions pass; all existing P1 tests and canonical suite pass; P0 and P1 evidence still verify with their already accepted flags; all 12 outcomes are accounted for and the new bundle verifies; report every failure and obtain the independent Class B verdict before P2. A scientifically negative comparison may pass this experiment's execution criteria without qualifying a roof. H1/fixture checks need not add new full-roof comparison solves.

### 8. Weaken the negative-result inference (lines 90–93)

Replace “evidence that this patch ... needs the surface itself to change” with “this frozen solver and budget did not find a qualifying result with these boundary conditions; this supports testing surface changes in P2.” The following disclaimer about proof does not fix the stronger preceding claim. The same observation is also consistent with slow local convergence, tiny blocking steps, an unsuitable local model or starting point. No result from this bounded run establishes that surface change is necessary. Keep the decision to consider P2 separate from a claim about mathematical feasibility.

## Independent blocking reproduction

I tested the passed P1 source with only the scratch blocking calculation and carry-forward change transplanted into an in-memory module. I did not execute the old scratch module or copy its restoration bookkeeping. This reproduction intentionally follows its nonnegative clamp; item 2 above explains why that still needs a complete frozen policy.

| Active rounds | P1 | P1 plus scratch blocking rule |
|---|---|---|
| 1 | no acceptable step, step 13; flatness 0.0253227747042; not qualifying | converged, step 55; flatness 8.059306669e-13; qualifying |
| 2 | no acceptable step, step 12; flatness 0.0181618340088; not qualifying | converged, step 52; flatness 8.103541554e-15; qualifying |
| 5 | converged, step 46; flatness 7.963788108e-15; qualifying | converged, step 44; flatness 9.531835853e-15; qualifying |
| 50 (default) | converged, step 42; flatness 8.965620451e-15; qualifying | same steps, residual and bit-identical geometry |

The five-round outputs differ by up to 0.033002213786 m in one coordinate. Both satisfy fixture 2's independent departure <=0.03 m, outline <=1e-9 m, edges 0.5–1.5 m and validity checks. Thus “both converge” is true at five rounds; “never blocks / must not change” is not an appropriate control for that setting. The tiny residual observations quoted in the draft for one and two rounds do reproduce.

Command, from any directory:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1b_review_probe.py > /private/tmp/cobra_p1b_review_probe.log 2>&1
```

The script reads current fixture/config definitions, runs rule off/on at 1/2/5/50 rounds, records independent geometry checks and blocking events, and compares output arrays. Source SHA-256 of the passed constrained.py: 18e294bd7174ed90087673edc7d486440c003838aa915b992b6cf942867a99a8.

This is a specification review and a bounded diagnostic, not a new roof comparison, a replacement P1 review or an implementation approval. No repository file was modified, no commit was made, and no network or installation was used. All review outputs are in /private/tmp.

## Additional verification

From Cobra/:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -q -p no:cacheprovider > /private/tmp/cobra_p1b_review_p1tests.log 2>&1
```

Exit 0: **37 passed in 63.15 s**. This was the existing P1 test set, not a new P1b implementation. The full canonical suite and historical evidence verifiers were not rerun for this read-only specification review; their earlier PASS is recorded in the last P1 verdict.

The instrumented blocking reproduction exited 0. It recorded 16, 9 and 3 proposed blocking events at 1, 2 and 5 rounds respectively, and zero at 50 rounds. The latter is therefore a directly checked no-blocking control, not an inference from matching output alone. Final git status has the same modified/untracked paths as the initial inventory. Bytecode and pytest cache writes were disabled for the test run.

_Appended verbatim by Claude from /private/tmp/cobra_p1b_spec_review_1.md (the Codex sandbox cannot write to .agents/)._


## 2026-10-25 — Increment 10b / P1b specification readiness review 2: NOT READY

**Verdict: NOT READY to freeze and run yet. The scope and numerical direction are sound; four bounded clarifications below remain before the first comparison run.** No larger matrix, tightening implementation, new dependency, P0 reopening or replacement P1 run is required.

Reviewed the revised `Cobra/INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md` against all eight required changes in the last review-log entry. Cross-checked the passed `constrained.py`, the P1 specification and results, `increment10_comparison.py`, both P1 test files, the inherited coverage/reference/projector routines, and repository operating rules. This is a specification review, not a passing review of an implemented P1b.

## Scope decision and nine-solve matrix

**PASS.** Deferring gradual tightening to P5 is a defensible scope reduction. It removes an intervention whose row definitions, scaling, changing row availability and final-limit bookkeeping were not yet specified. It does not make tightening unnecessary or establish that P5 will solve the far-out-seed problem. P5 must freeze its own design and tests if it takes this up.

The revised count is correct: six patch solves (a, b and ab, each plain/circular), plus three remesh solves with b alone. The matched saved P1 outputs supply the unchanged-boundary, blocking-off controls. The stated patch comparisons isolate the two interventions under each panel family; remesh comparisons isolate blocking alone. Marking remesh treatment (a) as not applicable is correct: P1 already used the nearest of four reference edges, not fixed side assignments.

All nine new cases use the same P1 roof limits, 50 active rounds, 60 main plus 140 polish steps and fairness weight 1.0. P1's roof and remesh runner both instantiate those settings. Keep all other effective fields from the passed configuration, safety margins, fresh-target restoration episodes and retention logic. The disabled blocker must preserve the existing numerical path. No claim of general convergence, nonlinear impossibility or coverage certification follows from this matrix.

## Disposition of the eight earlier requirements

| Review 1 item | Review 2 finding |
|---|---|
| 1. Boundary contract | Substantially resolved: explicit sides, eight equal parts, immutable projected curves, four locks, fixed positional assignments, deterministic segment ties, strict order and independent distance gates. |
| 2. Blocking rule | Partly resolved. The positive-slack candidate rule safely avoids the negative numerator, and the original nonlinear acceptance remains. The last-solve/release definition still contradicts itself; see requirement A. |
| 3. Blocking regression | Corrected cylinder fixture and 50-round control are sound and independently reproduced. Required edge-case and carry-forward tests still need to be named, and the five-round sentence is false for the revised rule; see B. |
| 4. Tightening schedule | Removed from P1b by the deliberate deferral. No tightening requirements remain in this milestone. |
| 5. Judging and retention | Resolved: all nine get coverage/crossing checks, immutable regions are retained, remesh length ratio is added, three verdict labels are separate, and new gates judge returned geometry only. |
| 6. Matrix and attribution | Resolved for the reduced scope. Nine stable IDs and matched baseline IDs are supplied, and remesh attribution is corrected. |
| 7. Execution, evidence and exit | Largely resolved, but sampling-rule verification and interrupted-run accounting remain incomplete; see C and D. |
| 8. Negative-result inference | Resolved. Failure supports testing surface changes; it does not establish their necessity. |

## Required changes before the first comparison run

### A. Correct the last-solve working-set definition

Spec lines 84–87 say both “the set of the last solve” and that a row released after that solve is not in W_used. These are different sets. In P1's `qp`, Wl is captured before the solve; a negative multiplier can remove a row from W on the final round and return the existing dx without solving again. That released row **was used to calculate dx**, even though it is absent from the returned carry list. A final-round addition has the opposite status.

Freeze the rule as follows: W_used is the sorted Wl from the last actual solve, captured before any subsequent add/release. A final-round addition is absent from W_used; a final-round release remains in W_used. Keep the post-update carry list separate and record pending removals as well as pending additions. Specify that an accepted blocker is unioned into that post-update carry list, preserving P1's release behavior. Use the same scaled g, Jacobian and fixed-coordinate elimination as that solve; for the returned full dx, G @ dx equals Gf @ dx_free.

My reproduction below uses this interpretation. Do not silently change the QP iteration count or perform an extra numerical solve to hide the distinction. With blocking disabled, retain the passed P1 behavior.

### B. Correct the five-round claim and restore the small edge-case test obligations

Spec lines 117–118 still say both five-round versions converge. That was observed for the earlier scratch recipe, not for this revised rule. In the separate five-round reproduction, passed P1 converges at step 46; the revised rule stops at step 31 with “no acceptable step”, does not qualify, and returns flatness 2.58e-4 and outline error 0.306 mm. Delete the convergence claim or label it explicitly as historical evidence for the earlier rule. The revised rule has no demonstrated monotonic benefit as the active-round cap changes. This does not require adding a tenth comparison solve or making five-round success a new exit criterion.

The cylinder checks are necessary but do not replace review 1's explicit final-round add/release and near-slack tests. Add these to the frozen exit tests before the comparison:

- Final-round add and release: assert W_used, pending changes and next-step carry membership separately.
- Holding rows with negative slack, for example g = -0.75e-6 at the default slack, are excluded from blocker fractions; they still receive the nonlinear held-row protection. Include the positive-slack boundary, an empty candidate set and deterministic tied blockers.
- Show that the identified blocker is carried after acceptance, including when backtracking accepts a shorter step than t0; show it is not newly carried after rejection. An event counter alone does not establish this behavior.

These are bounded tests of the approved rule, not a requirement to guarantee progress for every near-bound row. The revised policy may still stop when nonlinear protection cannot find an acceptable step; report that outcome honestly. Preserve the exact P1 merit tolerance, normal renormalisation and 12-halving limit.

### C. Require verification of the sampling rule and fresh final-limit status

Lines 171–174 promise recomputation at the stored h. That alone repeats the specific weakness called out in review 1: a self-consistent result at a coarser h can still verify. P1's existing verifier recomputes at recorded h and does not establish the required h from the seed.

Require the P1b verifier to derive h independently from unique seed panel edges and units, check h = median seed edge / 8, and check the inherited /2, /4, /8 refinement levels and reported final refinement change. Check that the saved intended region and side curves/assignments match their frozen input constructions. Keep recomputation of all primary coverage values, not only the two pass thresholds. Add a tampering test that changes h and recomputes consistent measurements and hashes: verification must still reject the wrong sampling rule.

Also explicitly retain the P1 fresh-target final-limit replay and restoration-label check for the new completed cases. Original exported-geometry gates alone are not that check: P1 has safety-inset solver bounds, and its passed evidence includes disclosed historical restoration-label corrections. The P1b evidence section does not currently name this inherited check. Preserve those historical flags without treating them as permission to emit unchecked new labels.

### D. Finish interruption and budget accounting

Lines 123–128 define ordinary timeout/error outcomes, but not cancellation or a crash with an incomplete case. Lines 174–175 allow reuse of kept cases without defining the charge for an interrupted attempt. Name a monotonic clock and state that 8100 s is the aggregate comparison charge across invocations; fixture/test and excluded parent measurement time are separate.

Freeze a policy consistent with nine solves and no retries: persist an attempt record before launch, retain its elapsed charge, reuse only verified completed records without solving them again, and preserve an interrupted incomplete attempt as an explicit outcome rather than silently rerunning it. State whether cancellation or an unattempted case leaves the milestone incomplete. Completed error/timeout cases may remain accepted negative outcomes as already specified.

Do not copy P1's resume behavior unchanged: `_run_cases` substitutes solver-only seconds for completed cases after interruption and launches an unfinished case again. That does not meet this new setup/export/judging wall-time definition or a strict nine-attempt/no-retry contract. This is a P1b harness requirement, not a reason to rewrite P1's historical evidence.

## Independent numerical check

I loaded the passed solver into an in-memory module and added only the revised blocker and instrumentation. W_used was captured from Wl before the solve's final add/release. Candidates used g >= limit_slack, without the old nonnegative clamp. No repository solver file was changed and no scratch restoration implementation was imported.

| Active rounds | Blocking off | Revised blocking on |
|---|---|---|
| 1 | No acceptable step, step 13; not qualifying | Converged, step 53; qualifying; flatness 3.43e-13; 17 proposed blocking events |
| 2 | No acceptable step, step 12; not qualifying | Converged, step 51; qualifying; flatness 8.87e-15; 16 proposed blocking events |
| 5 (additional diagnostic) | Converged, step 46; qualifying | No acceptable step, step 31; not qualifying |
| 50 | Converged, step 42 | Converged, step 42; zero blocking events; bit-identical returned geometry |

Both low-round enabled outputs independently pass check2: departure below 0.03 m, outline below 1e-9 m, edge lengths within 0.5–1.5 m and valid panels. The changed iteration counts relative to review 1 are expected: this is the revised W_used/candidate policy, not the old scratch recipe. They are observations, not frozen last-bit targets. This supports the named 1/2/50-round regression, not an explanation of every roof stall or an improvement at every active-round cap. The five-round diagnostic shows why that distinction matters.

Reproduction script: `/private/tmp/cobra_p1b_review2_probe.py`; output: `/private/tmp/cobra_p1b_review2_probe.log`; exit 0. It uses the exact checked-in cylinder(), CFG2, fixed corners, line_proj and check2. Additional five-round script/output: `/private/tmp/cobra_p1b_review2_probe5.py` and `/private/tmp/cobra_p1b_review2_probe5.log`; exit 0. Passed solver SHA-256: `18e294bd7174ed90087673edc7d486440c003838aa915b992b6cf942867a99a8`.

## Minor wording and boundaries

The opening should say the **plain** outline-held roof case passed all original gates; the circular outline-held case failed. The P1 results distinguish them. The old P1 “proposed next step” and RUN_PLAN still mention tightening; treat them as superseded by the revised P1b scope and synchronize the active task description when handing off implementation. Do not edit historical results to suggest tightening ran.

For S0, document that order follows increasing roof u, with arc length in metres; the P1 projector returns point/tangent, not arc length. Reuse the named finite Newton projection as specified, and describe it as the inherited projection estimate rather than a certified global nearest point. The independent distance gate is especially useful at clamped endpoints, where P1's two transverse outline rows cannot constrain displacement along the tangent.

P1 remains passed. A scientifically negative nine-case result can satisfy this experiment's execution criteria once the required checks and complete accounting pass. It still does not qualify a full-coverage roof or general arbitrary meshes.

## Verification and repository boundary

From `Cobra/`, independently ran:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -q -p no:cacheprovider
```

Exit 0: **37 passed in 61.82 s**. Output: `/private/tmp/cobra_p1b_review2_p1tests.log`. These are existing P1 tests, not proof that the proposed P1b implementation passes its new tests. The full canonical suite and historical bundle verifiers were not rerun in this specification-only review; their prior passed status is recorded in the review log, and the revised P1b exit criteria require them again after implementation.

No repository files were modified, no commit was made, no dependency was installed and no network was used. The final git status lists the same modified/untracked paths as the initial inventory. Review scripts, numerical logs and this verdict were written only under `/private/tmp`.

_Appended verbatim by Claude from /private/tmp/cobra_p1b_spec_review_2.md._


## 2026-10-25 — Increment 10b / P1b specification readiness review 3: READY

Reviewed 2026-10-25. **READY to implement and run as the specified Class B experiment, with the required tests completed before the comparison.** Required changes A–D from readiness review 2 are resolved. I found no new ambiguity that blocks this bounded experiment. This is specification readiness, not approval of a P1b implementation or its results.

Reviewed specification: `Cobra/INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md`, SHA-256 `8e9f7d647ec0bc71a278f3b368fc4a0468406eb223e73d210807916e5f18cfb1`. Its digest was unchanged across the review. Compared it directly with the last entry in `.agents/review-log.md`, including the minor wording points, and checked the relevant inherited solver, runner, reference routine, operating rules and active run plan.

## Required changes

| Requirement | Verdict | Evidence in revised specification |
|---|---|---|
| A. Last-solve working set | PASS | Lines 89–114 define W_used before later updates: final-round additions are excluded and final-round releases remain included. The post-update carry list and pending additions/removals are separate. An accepted blocker is unioned into that carry list. The same scaled rows and locked-coordinate elimination apply; P1's solve and release rules remain. |
| B. Regression and edge cases | PASS | Lines 116–143 retain the exact cylinder fixture and 1/2/50-round controls, correct the five-round result to the observed failure, and explicitly require final-round add/release, negative-slack protection, the positive-slack boundary, empty/tied candidates and accepted/shortened/rejected carry tests. The five-round result is a disclosed limitation, not a hidden success requirement. |
| C. Independent evidence verification | PASS | Lines 202–220 require deriving h from unique seed panel edges and units, checking all three refinement levels and refinement change, rebuilding regions/curves/assignments, recomputing primary coverage values, and fresh-target final-limit replay with restoration-label checks. A self-consistent coarser-h tampering case must fail. Historical P1 label corrections remain separate. |
| D. Interruption and budgets | PASS | Lines 147–162 name the parent's monotonic clock, charge setup/solve/export/original judging across invocations, separate excluded measurements/tests, and retain the 900 s per-case and 8100 s aggregate caps. Attempts are persisted before launch; interrupted attempts retain their charge and cannot be retried. Resume checks completed-file hashes and cannot relaunch an attempted case. Cancellation or an unattempted case leaves the milestone incomplete. |

These are concrete implementation obligations. In particular, a missing or damaged attempt record cannot justify a retry or a claim of complete budget accounting. Timeout/error outcomes may be recorded negatives; interrupted execution does not supply a qualifying geometry.

## Minor wording and remaining boundaries

The opening now distinguishes the plain outline-held P1 pass from the circular failure. S0 order uses increasing roof u converted to arc length in metres. Its distance measurement is explicitly described as the inherited Newton estimate, without a global nearest-point guarantee, and the endpoint limitation of the transverse outline rows is explained.

The active `.agents/RUN_PLAN.md` now defers tightening to P5. The older P1 proposed-next-step text and `Cobra/HANDOFF.md` still mention tightening. This is a handoff synchronization item, not an unresolved numerical choice in this specification: the revised P1b scope explicitly excludes it. When handing off implementation, point to this frozen scope and synchronize the active handoff without rewriting historical results.

The nine-case matrix, matched P1 controls, independent switches, unchanged remesh boundary rule, returned-geometry-only end gates and separate verdict labels remain coherent. The exit criteria retain the existing suite, historical evidence verification, complete outcome accounting, new bundle verification and independent review before P2. No additional comparison solve, tuning, tightening implementation or P0/P1 reopening is needed. A scientifically negative result can satisfy execution criteria; it cannot establish that changing the surface is necessary.

## Verification limits and repository boundary

This pass checked specification closure and relevant source semantics. I did not rerun numerical probes, the test suite or historical bundle verifiers, and do not claim new numerical reproduction. Review 2 already records the independent cylinder reproduction; this revision adopts its working-set interpretation and corrects its five-round wording. The specification still requires implementation-time regressions and verification before the comparison and milestone acceptance.

The solver source changed during this review, including the appearance of blocking-rule code. Those implementation edits are outside this verdict and were not reviewed for correctness. The specification itself remained unchanged. Initial and final git status showed the same modified/untracked paths; path status alone does not establish unchanged file contents.

I modified no repository files, appended no review-log entry, made no commit, installed nothing and used no network. This verdict was written only to `/private/tmp/cobra_p1b_spec_review_3.md`.

_Appended verbatim by Claude from /private/tmp/cobra_p1b_spec_review_3.md._

## 2026-10-25 — Increment 10b / P1b implementation review: REPAIR REQUIRED

Reviewed the submitted P1b implementation, its frozen specification and results,
the readiness reviews, and the relevant passed P1 code and evidence. Overall:
**FAIL / bounded repair required before P2.** P0 and P1 remain passed. This is
the first implementation review of P1b, rather than another specification
readiness review. The current run plan permits three repair rounds.

Claude presented two separately switched changes: keeping each patch side on
its own curve, and shortening a step when it would reach another limit. All
nine saved cases completed, and none passed every P1b requirement. The plain
rule-only output is byte-identical in vertex coordinates to its P1 baseline.
Keeping every side does preserve sampled coverage, but the panels remain far
from flat and sliding boundary vertices miss their curves by about 40–105 mm.
These negative results are useful. The findings below concern the promised
checks and run safeguards; they do not demonstrate a new numerical solver bug
or require another nine-case roof comparison.

| Frozen exit criterion | Verdict | Evidence |
|---|---|---|
| 1. Boundary tests and blocking regression | FAIL, partially met | Assignment, order, curve-distance and 1/2/50-round controls pass. Two required solver edge cases are not actually exercised by their named tests; R3 below. |
| 2. P1 tests, canonical suite, P0/P1 folders | PASS | Exact canonical command: 361 passed in 194.52 s. P0 verifies with its accepted one non-quad flag; P1 verifies with its accepted three historical restoration-label flags. |
| 3. Nine outcomes recorded and new folder verifies | FAIL, partially met | All nine real outcomes are recorded; 1773.41 s total, 463.19 s maximum, within the caps. The existing checker reports PASS, but accepts an empty outcome list, and resume can repeat a case after a missing ledger. The promised input capture is also absent; R1, R2 and R4 below. |
| 4. Failures disclosed and independent verdict before P2 | PASS for reporting/checkpoint | All nine failures and returned-geometry-only end checks are disclosed. This independent verdict records the remaining repairs before P2. It does not approve progression. |

**R1 — P2: the verifier accepts missing outcomes and does not cross-check the
run records.** Location: `Cobra/scripts/increment10b_p1b.py:495–519`.
The loop uses `zip(planned, res["cases"])` without first checking exact count
and case IDs. Removing every entry from `results.json.cases` skips all geometry
and per-case checks. In a temporary copy of the real bundle I set that list
to `[]` and refreshed only its manifest digest. `verify` returned `ok=True`,
no errors and no flags. This contradicts the promised case-list check. The
same code also does not compare each summary status/charge with its attempt
record or derive the saved `complete` flag from them. A summary marked
non-completed skips checks even if its attempt says completed.

Require exactly the planned case IDs in order, consistent attempt/result/case
statuses, valid nonnegative finite charges, a derived completeness flag, and
the reported summary fields checked against their case records and recomputed
gates. Add temporary-copy regressions for missing/extra outcomes and inconsistent
statuses/completeness. Refreshing hashes in a test checks faulty writer output;
it is not a claim that a self-contained manifest prevents deliberate rewriting.

**R2 — P2: a lost attempt ledger permits a repeat solve.** Locations:
`Cobra/scripts/increment10b_p1b.py:381–383, 386–390, 410–434`.
`_attempts` silently returns an empty dictionary if `attempts.json` is missing.
Resume then treats existing case directories as unattempted and launches them
again. Readiness review 3 explicitly forbids treating a missing or damaged
record as permission to retry. I copied the completed bundle into a temporary
directory, removed its manifest to model unfinished finalization, removed the
attempt ledger, and intercepted `subprocess.run`. Resume reached a launch of
`P1B_a_plain` despite its existing completed files. The interception raised
before starting a child: no roof solve was performed. Removing an individual
attempt entry has the same path when its case files remain.

Resume must refuse missing or inconsistent accounting, including orphan case
artifacts, rather than manufacture an unattempted case. Test a missing ledger
and a missing entry with a launch sentinel that proves no child is started.
Preserve the existing treatment of a recorded running attempt as interrupted
and never retry it. Keep any conservative interruption charge clearly labelled.

**R3 — P2: two frozen solver edge cases are only checked as helper expressions.**
Location: `Cobra/tests/test_increment10b_blocking.py:76–91`.
The negative-slack test evaluates `(g >= -SLACK).all()` in the test itself;
it never sends a proposed violating step through the solver's nonlinear
acceptance check. It would remain green if that protection were removed from
the solver. The shortened-step test calls `carry_after(..., accepted=True)`
without any shortened accepted step. Its actual solve checks rejection only.
I independently ran the enabled 1- and 2-round cylinder fixtures: they converge
at steps 53 and 51, but neither has a blocking event with `step_length < t0`.
Thus the separate history/carry checks do not cover this missing case either.

Add durable solver-level controls that (i) reject or shorten a trial which
would break a row starting at `g = -0.75e-6`, and (ii) actually accept a step
shorter than its proposed blocker fraction and carry that blocker forward.
Assert that these situations occurred. Keep the current negative-slack
candidate exclusion, rejected-carry and working-set checks. No roof rerun or
new five-round convergence obligation is requested.

**R4 — P2: the new evidence folder does not capture or bind its external
geometry inputs as specified.** Locations:
`Cobra/scripts/increment10b_p1b.py:386–409`, and its calls to P1's live-file
reference and seed loaders. The new folder saves source, seed/final meshes,
regions and side curves, but contains no copied reference/seed input files or
input digest record. Measurements and curve reconstruction still open the
current `tests/rhino/BaseSrf.3dm`; remesh setup opens the current recovered JSON.
The frozen evidence requirement explicitly calls for copied inputs. The
original reference cannot be reconstructed from a sampled region mesh.

I checked the three live files against the accepted P0 input copies:
`BaseSrf.3dm`, the EOC grid `.3dm`, and `quadremesh_recovered.json` all have
matching SHA-256 values. This gives a bounded repair route: record and verify
the exact saved inputs, using copies or explicit hash-checked links to those
immutable snapshots, and make the verifier use or validate them. Keep the
original run unchanged; attach a clearly described supplementary evidence
record or checked copy. Add a changed-input check. No replacement solve is
needed while the matching inputs and original solver outputs are retained.

Independent verification performed from the Maxwell root or `Cobra/` as
appropriate, using `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`:

- Exact `.review-test-command`: `cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q`.
  Exit 0: **361 passed in 194.52 s**.
- `scripts/increment10b_p1b.py --verify runs/increment10b_p1b_20261025a`:
  exit 0, PASS, no flags; two changed-source warnings. Inspection confirms
  the current P1b runner differs from its saved copy only by the disclosed
  read-only baseline-rescoring mode; P1's runner additionally handles the new
  default-False configuration field in historical records.
- `scripts/increment10_comparison.py --verify runs/increment10_comparison_20261025a`:
  exit 0, PASS with the same three accepted historical label flags (9, 29
  and 15 broken limits), retired-setting warnings and two changed-source warnings.
- `scripts/increment09_preflight.py --verify runs/increment09_preflight_20261025g`:
  exit 0, PASS with the accepted four-triangle unresolved case.
- Independently checked all 113 P1b manifest file hashes, all nine completed
  statuses, aggregate/per-case charge, and byte equality of the plain
  rule-only output to its P1 counterpart. All match the reported real run.
- Ran the two temporary-copy reproductions described above; their temporary
  directories were removed automatically. Re-ran the enabled small cylinder
  fixtures solely to check the unexercised shortened-step branch.
- `git diff --check -- Cobra` passes. Repository-wide checking also reports
  pre-existing trailing whitespace in `.claude/settings.json:10`; unrelated
  to this review and left untouched.

Reviewed source digests (SHA-256):

```text
P1b specification: 6f72128490a7b76b7003c50e01c0d8a37ab1cadda55fbd8533cba3c0350a4fba
P1b runner: 205aab6e289fdc48713811ec71c730db0ddf1256967205d1cee7c944f2766738
constrained solver: 95cb85fc523a1320de33dd708842453a8416de36713ce3738594e82cdfb07d2a
blocking tests: 8fbee7ef69755ff9d0b6687c518aff59466fd18baa0b1eaef4b597ac6e9fab71
P1b harness tests: b6356e26a5b75931b77b49d192d2df65f1449a9f1b39bc3bee1540a77d526c4d
```

Claude handoff: perform one bounded P1b repair against unchanged criteria,
addressing R1–R4. Preserve the nine-case outputs and negative results. Add the
missing verifier, resume and solver-edge regressions; bind input snapshots;
rerun the canonical suite and all three evidence verifiers, then return for
independent review. Do not start P2 or commit. No finding calls for reopening
P0/P1, tuning the solver, adding tightening, or rerunning the roof matrix.

Only this review-log entry was written in the repository. Source, tests,
other documents, settings and original evidence were not edited. No commit,
installation, network call or interactive Rhino action was performed.

## 2026-10-25 — Increment 10b / P1b implementation re-review, repair round 1: REPAIR REQUIRED

**REPAIR REQUIRED.** R3 is resolved and the saved-input repair addresses R4. The original empty-outcome and missing-ledger reproductions now fail safely. R1 and R2 remain partly open: the verifier still accepts contradictory case statuses, and resume accepts invalid ledger charges before launching further work. These are bounded repairs against the previous findings and unchanged criteria. P0 and P1 remain passed. Do not advance to P2.

The nine actual outcomes remain completed, with 1773.41 s charged in total and 463.19 s maximum per case. None passes P1b. All 113 files in the original P1b manifest still match their recorded hashes. I found no evidence that the remaining defects changed the saved numerical results; they prevent accepting the promised verification and interruption safeguards.

| Frozen exit criterion | Verdict | Independent evidence |
|---|---|---|
| 1. Boundary tests and blocking regression | PASS | Canonical suite passes. R3 now uses real cylinder solves. Both new controls pass unmodified and fail under separate removal of the relevant solver protection. |
| 2. P1 tests, canonical suite, P0/P1 verification | PASS | 372 tests pass. P0 and P1 verifiers pass with their accepted unresolved/label flags. |
| 3. All nine outcomes recorded and new folder verifies | REPAIR REQUIRED | All nine outcomes and original hashes are intact. The verifier and resume still have the R1/R2 gaps below. |
| 4. Failures disclosed and independent verdict before P2 | PASS for reporting/checkpoint | All nine negative outcomes remain disclosed. This verdict records the remaining repairs; it does not approve progression. |

### R1 — P2, partly unresolved: case status and aggregate charge are not fully checked

Locations: `Cobra/scripts/increment10b_p1b.py:492–497`, `:667–668`, `:697–703`.

The new outcome-list check works: on a temporary copy of the real bundle, setting `results.json.cases = []` and refreshing its manifest digest returns `ok=False` with “not the planned cases”. Summary/ledger status and selected summary-field comparisons are also present.

However, `_record_fields` omits the case record's status, and `_verify_case` never compares it with the ledger and summary. In a temporary synthetic bundle made by the real runner, I changed the first `case.json.status` from `completed` to `error`, refreshed that case's completion digest and the manifest, and left its ledger and summary completed. Full `verify` returned `ok=True`, with no errors or flags. This violates R1's explicit requirement for consistent attempt/result/case statuses. The refreshed hashes exercise inconsistent writer output; this is not a claim about protection against deliberate wholesale rewriting.

Separately, on a temporary real-bundle copy I changed only `results.json.charged_s` to `NaN` and refreshed the manifest digest. Full verification returned `ok=True`, no errors and no flags. The per-attempt finite check does not validate this aggregate. At lines 667–668, `abs(total - NaN) > 0.05` is False, so an invalid reported total evades the cross-check. Python's JSON writer and reader both permit this value.

Require each completed case record's status to agree with its ledger and summary, explicitly require every reported charge, including the aggregate, to be finite and nonnegative, and add regressions that refresh the relevant hashes. Keep the exact ordered case-list check and current gate recomputation.

### R2 — P2, partly unresolved: resume accepts damaged numeric accounting

Locations: `Cobra/scripts/increment10b_p1b.py:468–474`, `:558–567`.

The original missing-ledger reproduction is fixed. On a temporary copy of the real bundle, removing the manifest and ledger causes `SystemExit` before the launch trap is called. Removing one ledger entry while its case folder remains also refuses before launch. The canonical tests cover unreadable JSON and retained interrupted attempts.

The ledger validator checks only whether each charge is an `int` or `float`. It accepts negative and nonfinite charges. I modelled an unfinished run using a temporary real-bundle copy: retained the first completed case and its matching files, removed the later case folders and entries, and set the first charge to `-1.0`. Resume reached the launch trap for the next case. Repeating with `NaN` also reached it. Each trap intercepted one launch; no roof child was started. Invalid accounting therefore reaches the budget calculation and permits more work instead of refusing the damaged ledger. Verification's later finite-charge check cannot protect a resume that has already launched work.

Validate finite, nonnegative charges when loading the ledger, before any resume mutation or launch. Add negative/nonfinite ledger regressions with a launch trap. Preserve the recorded-running-attempt treatment and its explicitly conservative 900 s charge. No new roof comparison is required.

### R3 — resolved: the tests exercise the solver and detect removal

Locations: `Cobra/tests/test_increment10b_blocking.py:76–111`; `Cobra/src/facade_copilot/planarize/constrained.py:621–652`.

The seed-7/noise-0.1 solve now records merit-allowed trials refused because a holding row inside the negative slack band would break its bound, followed by shorter accepted steps. The seed-6/noise-0.05 solve qualifies and includes an accepted step shorter than its blocker fraction, with the blocker carried despite being absent from both W_used and pending additions.

I copied source and the two relevant test files under `/private/tmp` and ran the controls against those copies. Unmodified: **2 passed in 4.25 s**. Replacing `if held_ok.all() and merit_ok:` with `if merit_ok:`: **1 failed in 4.51 s**, at the assertion requiring an observed protected negative-slack row. Separately replacing the accepted-step carry assignment with `active = active`: **1 failed in 1.92 s**, at the assertion that shortened accepted steps carry their blockers. These failures establish that the controls depend on the actual solver checks. Repository source and tests were untouched.

The diff against the sealed solver source adds trial diagnostics and splits the same acceptance expression into named values; it does not change the acceptance rule. The canonical controls retain the 50-round bit-identical rule-off/rule-on comparison.

### R4 — resolved: saved inputs match P0 and are used by verification

Locations: `Cobra/scripts/increment10b_p1b.py:391–453`, `:590–603`, `:630–644`, `:704–709`; `Cobra/scripts/increment07_tang_hybrid.py:111–120`.

The supplementary input record explicitly labels the copies as attached after the run. The original 113-file manifest remains intact. I independently compared each copy with its recorded SHA-256 and accepted P0 copy; all match:

| Input | SHA-256 |
|---|---|
| `BaseSrf.3dm` | `b8f850c59bddc4430291e9962b0186f4002f0c4131e3f4b03b985f7d6994f07b` |
| `2026.05.14 EOC BBX Grid-shell arched right edge.3dm` | `a174d54edc251214ff9aa4313398552017dd0f0d556c5c79290ea7e593f94a78` |
| `quadremesh_recovered.json` | `75ce44caee5fc3625f91e511df3dca2a4003e6325545efb2895499b976c8f970` |

Verification loads the saved surface into the reference cache used by gate and fresh-target checks, rebuilds roof seeds with `roof_setup(..., rhino_dir=inputs)`, and reads remesh seeds from the saved recovered JSON. The default roof setup remains unchanged. An additional full verification with the three live paths reported absent and Python Path-based reads of them trapped returned `ok=True`, no errors and no flags, with the expected live-input warnings. The observed saved-input reads include the recovered JSON; source inspection also confirms that both native roof loaders receive paths inside the saved input folder. Canonical tests cover changed copies, changed live inputs, missing input records, attachment labels and rebuilt-seed mismatch. The P1 settings compatibility change fills an absent `blocking_limit` only when the expected value is False.

### Commands and results

From the Maxwell root, ran the non-comment command in `.review-test-command` exactly:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **372 passed, 1 warning in 220.35 s**. The warning concerns inability to write `/Users/apple/.pytest_cache/v/cache/nodeids`; no test failed. Conda resolves the interpreter to `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

From `Cobra/`, ran:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10b_p1b.py --verify runs/increment10b_p1b_20261025a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10_comparison.py --verify runs/increment10_comparison_20261025a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment09_preflight.py --verify runs/increment09_preflight_20261025g
```

P1b: exit 0, VERIFY PASS, no flags; warnings identify the after-run input attachment and four changed sources (constrained solver, Increment 07 runner, P1 runner and P1b runner).

P1: exit 0, VERIFY PASS, three accepted historical label flags (9, 29 and 15 broken limits), retired-setting warnings and changed-source warnings. P0: exit 0, VERIFY PASS, the accepted unresolved four-triangle `QR_principal_guided` flag and the changed roof-setup source warning.

Additional independent scripts, each invoked with the same absolute interpreter and `-B`:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1b_review_probes.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1b_status_probe.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p1b_mutations.py
```

All three driver scripts exited 0. The probe and mutation details are recorded above; the two expected mutation pytest failures were captured by the driver. Logs: `/private/tmp/cobra_p1b_review_probes.log`, `/private/tmp/cobra_p1b_status_probe.log`, `/private/tmp/cobra_p1b_mutations.log`. The mutation driver invokes `python -B -m pytest <temporary tests>/test_increment10b_blocking.py -q -p no:cacheprovider -k <control selection>` with `PYTHONPATH` pointing to the corresponding temporary source copy. Baseline selects both controls; each mutation selects its affected control. `git diff --check -- Cobra` exits 0. Initial and final git status list the same modified/untracked paths.

No repository source, tests, settings, evidence or review-log entry was edited. No commit, installation or network access was performed. Temporary reproductions and mutations were confined to `/private/tmp`; their temporary bundle/source directories are removed automatically. This is the only verdict file written for the review.

## 2026-10-25 — Increment 10b / P1b implementation re-review, repair round 2: PASS

**PASS.** The remaining R1 and R2 defects are resolved. All four round-1 reproductions now refuse the inconsistent data safely. Both resume probes stop before the launch trap and before changing any copied file. R3 and R4 remain resolved under the preceding review; this review is limited to the remaining findings and the unchanged exit criteria in `Cobra/INCREMENT_10B_P1B_COVERAGE_AND_BLOCKING.md`.

This passes the bounded Class B P1b implementation checkpoint. It does not establish a qualifying roof: all nine recorded outcomes are completed, but none passes P1b. The numerical conclusion remains that this frozen solver and budget did not find a qualifying result with these boundary conditions. It does not establish that surface changes are necessary. No P2 work was performed.

| Frozen exit criterion | Verdict | Independent evidence |
|---|---|---|
| 1. Boundary tests and blocking regression | PASS | The canonical suite passes all 380 tests, including the boundary and blocking controls. R3's independent removal controls from the preceding review remain accepted; they were not repeated in this bounded review. |
| 2. P1 tests, canonical suite, P0/P1 evidence verification | PASS | 380 tests pass. P0 and P1 independently verify with their previously accepted unresolved/label flags. |
| 3. All nine outcomes recorded and new folder verifies | PASS | P1b verifier exits 0 with no flags. Nine completed outcomes; all 113 original manifest hashes match. R1/R2 reproductions now fail safely. |
| 4. Failures disclosed and independent verdict before P2 | PASS | All nine negative P1b outcomes remain disclosed. This file records the independent checkpoint verdict for Claude to append verbatim to the review log before progression. |

### Findings and resolution

**R1 — resolved: case status/ID and every reported charge are checked.**

Locations: `Cobra/scripts/increment10b_p1b.py:477–479`, `:665–675`, `:703–707`; regressions at `Cobra/tests/test_increment10b_p1b.py:389–405`.

`_verify_case` now compares the completed case record's status with the ledger and its ID with the planned case. The existing ordered outcome-list and summary/ledger checks make this a comparison across all three records. `_verify_cases` validates ledger charges, result-row charges and the aggregate before subtraction or budget comparisons. `_valid_charge` requires a finite, nonnegative numeric value and excludes booleans.

Independent reproduction: made a fresh synthetic bundle using the real runner, copied it, changed the first `case.json.status` from `completed` to `error`, refreshed that case's completion hashes and the manifest hashes, and retained completed status in the ledger and summary. Full verification returned `ok=False`, with the error `SYN_sides_blocking: the case record says SYN_sides_blocking/error, the ledger and results SYN_sides_blocking/completed`. No flags.

Separately, copied the actual nine-case P1b folder, set only `results.json.charged_s` to NaN, and refreshed the manifest hashes. Verification returned `ok=False`, with `a charge is negative or not a number`. No flags. The invalid aggregate no longer reaches the NaN-sensitive subtraction check. These refreshed-hash checks exercise contradictory saved records; they do not claim protection against wholesale deliberate rewriting.

**R2 — resolved: invalid ledger charges are refused before resume mutates or launches.**

Locations: `Cobra/scripts/increment10b_p1b.py:459–479`, `:512–518`; regressions at `Cobra/tests/test_increment10b_p1b.py:408–419`.

`_attempts` now uses `_valid_charge` when loading the ledger. `create(..., resume=True)` loads it before changing attempt records, creating case folders or launching children.

Independent reproductions used two temporary copies of the actual P1b folder. Each copy retained the first completed case and its matching files, removed the manifest and all later case folders/ledger entries, and changed the first ledger charge to either `-1.0` or NaN. Each resume raised `SystemExit` reporting a damaged ledger. Each launch trap recorded **zero calls**. SHA-256 maps of every file before and after resume were identical, confirming refusal before any copied file changed. The next planned case was unattempted, so these probes would expose a launch if validation were bypassed. No roof solve was started.

The full suite also passes the new negative/infinite/NaN total-charge regressions and negative/NaN/infinite/boolean ledger-charge regressions. Existing interrupted-attempt and missing/damaged-ledger checks continue to pass. There are no remaining findings within this bounded review.

### Commands and results

From the Maxwell root, ran the first non-comment command in `.review-test-command` exactly, including its declared `-q`:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **380 passed, 1 warning in 217.71 s**. The warning is a denied write to `/Users/apple/.pytest_cache/v/cache/nodeids`. The runner also printed denied `sysctl` diagnostics; no test failed. The environment interpreter is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

From `Cobra/`, ran:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10b_p1b.py --verify runs/increment10b_p1b_20261025a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10_comparison.py --verify runs/increment10_comparison_20261025a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment09_preflight.py --verify runs/increment09_preflight_20261025g
```

All exited 0:

- **P1b: VERIFY PASS, no flags.** Warnings identify the already documented input attachment after the run and four changed source files: the constrained solver and Increment 07, P1 and P1b runners.
- **P1: VERIFY PASS, three accepted historical label flags.** The final geometries break 9, 29 and 15 solver limits for `ROOF_outline_circular_new`, `ROOF_slideoff_plain_new` and `ROOF_slideoff_circular_new`. Retired-setting and changed-source warnings remain.
- **P0: VERIFY PASS, one accepted unresolved flag.** `QR_principal_guided` contains four triangles and cannot be replayed by the quad-only solver. The changed Increment 07 source warning remains.

The independent four-probe driver was run from `Cobra/` through standard input, without writing a driver file:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B - <<'PY'
import hashlib, json, shutil, sys, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path('scripts').resolve()))
import increment10b_p1b as p

def read(path):
    return json.loads(path.read_text())
def write(path, data):
    path.write_text(json.dumps(data, indent=2))
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def refresh(b, cid=None):
    if cid:
        a = read(b / 'attempts.json')
        d = b / 'cases' / cid
        a[cid]['files'] = {f.name: digest(f) for f in sorted(d.iterdir()) if f.is_file()}
        write(b / 'attempts.json', a)
    m = read(b / 'manifest.json')
    m['files'] = {rel: digest(b / rel) for rel in m['files']}
    write(b / 'manifest.json', m)

with tempfile.TemporaryDirectory(prefix='cobra_p1b_review3_', dir='/private/tmp') as t:
    root = Path(t)
    syn = root / 'synthetic'
    p.create(syn, plan='synthetic')
    b = root / 'status'
    shutil.copytree(syn, b)
    cid = p.SYN_PLAN[0]['id']
    f = b / 'cases' / cid / 'case.json'
    rec = read(f)
    assert rec['status'] == 'completed'
    rec['status'] = 'error'
    write(f, rec)
    refresh(b, cid)
    r = p.verify(b)
    assert not r['ok'] and any('the case record says' in e for e in r['errors']), r
    print('CASE_STATUS:', json.dumps({k: r[k] for k in ('ok','errors','flags')}), flush=True)
    real = Path('runs/increment10b_p1b_20261025a')
    b = root / 'nan_total'
    shutil.copytree(real, b)
    res = read(b / 'results.json')
    res['charged_s'] = float('nan')
    write(b / 'results.json', res)
    refresh(b)
    r = p.verify(b)
    assert not r['ok'] and any('negative or not a number' in e for e in r['errors']), r
    print('NAN_TOTAL:', json.dumps({k: r[k] for k in ('ok','errors','flags')}), flush=True)
    for name, bad in [('negative', -1.0), ('nan', float('nan'))]:
        b = root / ('resume_' + name)
        shutil.copytree(real, b)
        (b / 'manifest.json').unlink()
        a = read(b / 'attempts.json')
        first = p.PLAN[0]['id']
        a = {first: a[first]}
        a[first]['charged_s'] = bad
        write(b / 'attempts.json', a)
        for d in (b / 'cases').iterdir():
            if d.name != first:
                shutil.rmtree(d)
        before = {str(f.relative_to(b)): digest(f) for f in b.rglob('*') if f.is_file()}
        launches = []
        def trap(*args, **kwargs):
            launches.append(args)
            raise AssertionError('child launch reached')
        with patch.object(p.subprocess, 'run', trap):
            try:
                p.create(b, resume=True)
            except SystemExit as e:
                message = str(e)
                assert 'damaged' in message, message
            else:
                raise AssertionError('resume did not refuse')
        after = {str(f.relative_to(b)): digest(f) for f in b.rglob('*') if f.is_file()}
        assert not launches and before == after
        print('RESUME_' + name.upper() + ': ' + message + '; launches=0; all copied files unchanged', flush=True)
print('ALL FOUR ROUND-1 REPRODUCTIONS NOW REFUSED SAFELY', flush=True)
PY
```

Driver exit 0; all assertions passed, with the four results described above. Matplotlib reported that its usual cache directory was unwritable and used a temporary cache. The temporary bundle tree was removed automatically.

A separate read-only SHA-256/JSON audit, invoked from the root with the same absolute interpreter and `-B -` through standard input, confirmed **113 matching manifest files, nine completed outcomes, complete=True, 1773.41 s total charged, 463.19 s maximum per case, zero P1b passes**. Initial and final `git status --short` list the same modified/untracked paths.

No repository source, tests, settings, evidence, governance files or review-log entry was edited. No commit, dependency installation or network access was performed. The only retained review output is `/private/tmp/cobra_p1b_impl_review_3.md`; Claude can append it verbatim to `.agents/review-log.md`.


<!-- Appended verbatim by Claude from /private/tmp/cobra_p1c_spec_review_1.md -->

## 2026-10-25 — Increment 10c / P1c specification readiness review 1, draft 2: NOT READY

**NOT READY to freeze and implement.** The five known-flat-grid claims are correct, and the revised numerical limits fit those grids. The scope is appropriate for a Class B measuring experiment before P2. Required changes below concern the experiment contract and interpretation; they do not require changing or tuning the frozen solver.

This is the first completed readiness review of this specification. Draft 1 has no completed verdict. P1b's latest passing checkpoint is accepted as context; its negative roof result does not establish infeasibility.

| Readiness criterion | Verdict | Evidence |
|---|---|---|
| Known flat-quad constructions | PASS | Algebraic check and independent numerical reconstruction of T1–T5. |
| Known-grid edge, angle, aspect, adjacent-length-ratio and turning limits | PASS | Table below; all have margin. |
| Known-grid sampled departure limits | PASS, under the stated projection interpretation below | Independent closest-point calculations agree with the draft table to rounding. |
| Seeds and projector contract | NOT READY | R2 and R3. |
| Boundary, coverage region and returned-result gates | NOT READY | R1. Full known-grid coverage/boundary qualification is not established by the shape table. |
| Budgets and outcome interpretation | NOT READY | R4 and R5. |
| Independent flatness diagnostic and tests | NOT READY | R6. |
| Scope and repository boundaries | PASS | Six generated surfaces, two seeds and two settings are bounded; no solver tuning, roof qualification or P2 implementation belongs here. |

### Mathematical and numerical checks

For a translation surface, write P(i,j) = A(i) + B(j). Both pairs of opposite quad edges are equal vectors, so each cell is a parallelogram. For a surface of revolution, the two longitude chords at successive meridian samples are parallel: each is its radius times the same planar chord vector. The four corners therefore form a planar trapezoid. The stated sphere band and torus avoid zero-radius cells. The cylinder cells are rectangles. These arguments establish flatness of the straight-sided panels, not that their interiors lie on the smooth surface; the latter difference is exactly why a departure allowance is needed.

I independently constructed the equal-parameter 11 × 11 grids and evaluated straight panel edges, arithmetic panel centres, edge midpoints, corner angles, longest/shortest panel-edge aspect, and consecutive-edge ratios along all rows and columns. I used the existing independent SVD flatness metric and existing fairness measurement, with analytic surface normals. Projection for these checks was onto the underlying smooth surface: radial projection for sphere/cylinder, the analytic torus projection, and converged closest-point Newton equations for the graph surfaces. These calculations do not settle the unspecified finite-domain policy in R2.

| ID | Shortest–longest edge, m | Largest sampled departure, m | Largest aspect | Smallest angle | Largest adjacent ratio | Largest turning within surface |
|---|---|---|---|---|---|---|
| T1 | 1.802622–2.614375 | 0.052961576 | 1.450317 | 80.017442° | 1.040022 | 2.677228° |
| T2 | 2.404316–2.727566 | 0.035935259 | 1.134446 | 76.952045° | 1.047820 | 3.536289° |
| T3 | 1.121520–1.718268 | 0.030384703 | 1.244721 | 88.142402° | 1.000000 | 3.831227° |
| T4 | 1.255346–2.000000 | 0.024661330 | 1.593187 | 90.000000° | 1.000000 | approximately 0° |
| T5 | 0.942047–2.198110 | 0.102094957 | 1.992696 | 87.036968° | 1.000000 | 6.000000° |
| T6 parameter grid | 2.000000–2.125361 | 0.072626724 | 1.062681 | 87.800576° | 1.029187 | 1.533802° |

T1–T5 maximum normalized flatness residuals were between 2.4e-16 and 1.7e-15. The corresponding maximum 3D turning angles were 6.181940°, 6.867261°, 5°, 9° and 18°. Both turning definitions happen to pass 20° for these known grids, but they are different measurements and the choice still matters to the solves.

The formula-derived departure caps for T1, T2 and T5 are 0.079442365 m, 0.053902888 m and 0.153142435 m; T3/T4 use the 0.05 m floor. For example, the torus outermost panel centre has radius (15 + 6 cos² 9°) cos 3° and height 6 sin 9° cos 9°; its distance from the tube circle is approximately 0.102094957 m. Draft 2 fixes the earlier unfair 0.10 m cap. Treat all displayed rounded limits as explanatory, with unrounded formula values authoritative. T6's displayed 3.20 m upper edge limit is only approximate: the formula gives 3.188041685 m, normally rounded to 3.19 m.

Using the stated centre metric and the exact largest-square side formula, the rotated seeds have maximum normalized flatness about 0.001975, 0.013173, 0.001559, 0.008622, 0.018368 and 0.008838 respectively. Thus all six can support a meaningful non-flat-seed test. These are explanatory calculations, not frozen seed hashes; draft 2's bisection choices are not yet fixed.

### Required changes before freezing

**R1 — Define the new coverage region, all four sides and the acceptance callback explicitly.** Locations: specification lines 114–132 and 140–155.

“P1b's construction” is insufficient to identify the region on these surfaces. P1b uses a seed footprint made by bilinearly subdividing every seed cell 4 × 4 in 3D and projecting those samples onto the reference (`increment09_preflight._grid_region_from_seed`). It also treats S0 specially as the analytic roof edge, with projected polylines only for S1–S3 (`increment10b_p1b.context`). The new suite has no such roof edge, and the rotated footprint covers only part of the parameter domain. Testing it against the full domain would be a different, unfair coverage problem.

State whether each region is the projected seed footprint, an undisturbed footprint for k, or a parameter-mapped patch, and give its mesh construction and triangulation. State which side construction applies to S0 as well as S1–S3, including the 8-way subdivision, side traversal and corner exclusion. Define metre/millimetre conversions when reusing P1b helpers. Explicitly inherit the coverage reach, tilt rule, refinement levels, area weighting and limited crossing detector; “no crossings” must not imply a complete intersection certificate.

Require the known answer to pass against the **same disturbed-case region, saved side curves, assignments, locked coordinates and seed-derived validity reference** used for that solve. Run this preflight for all five k problems before launching any comparison solve, and verify it independently after export/reload. It must also satisfy the actual frozen solver's fresh-target limit checks, including its internal margins; a passing standalone panel table alone is not a complete witness.

Finally, name the gates in `accept(V)` and those applied only to returned geometry. P1b deliberately leaves its new end gates outside that callback. Preserve or explicitly choose that contract here, and retain separate solver-qualifying and final-all-gates labels. Otherwise a boundary/coverage failure can be confused with failure to retain a suitable iterate.

**R2 — Specify and test correct projection, not merely membership and unit normal length.** Locations: lines 41–43 and 160–162.

A function returning one fixed point on the surface and any unit vector passes the stated projector tests. A wrong unit normal also changes the solver's departure and turning rows. These tests cannot establish the claimed nearest-point behaviour.

Freeze whether projection is onto the bounded parameter patch or its underlying extended surface, including seam/branch choices, boundary treatment, deterministic Newton initialization/convergence/failure handling, and normal orientation. A local Newton estimate is acceptable if labelled and checked as such; it is not automatically a globally nearest point, especially on T6. State how solver departure rows and independent Euclidean departure measurements treat boundary projections. The solver measures normal displacement; at a clamped boundary this need not equal full point-to-surface distance. Do not silently import the roof's slide-off exclusions.

Require off-surface tests with known nearest answers where available, tangent stationarity for interior projections, analytic normal direction/perpendicularity checks, boundary and failure cases, and a deterministic local search check for the graph projectors. Give dimensioned absolute/relative tolerances instead of “1e-12 relative” without a reference scale. Implementation choices may be frozen in code before the experiment; their correctness tests must be part of the acceptance contract.

**R3 — Finish the deterministic seed and settings contract.** Locations: lines 69–89, 105–118 and 164.

Specify vertex flattening order, quad connectivity/winding, all row/column polylines, unique-edge median, RNG reset per surface, and identical seed inputs for blocking off/on. These choices affect noise assignment, fairness and gate reconstruction. For rotation, state the metric factors as the norms of the two parameter derivatives at the centre, angle direction, and deterministic bisection return/termination rule, or allow the closed-form largest-square construction with a stated comparison tolerance. A 1 mm bracket alone does not identify one returned side length.

Declare turning within the surface as the gate if that is intended, with 3D turning always reported, consistent with RUN_PLAN. State plain-flat mode (`circularity=False`), the full frozen config and the precise validity/corner-angle contract. The current solver also limits the upper corner angle and prevents folds. Use formula-derived, unrounded limits identically for both seeds and both rule settings. Require initial violation counts and per-gate values so an exploratory rotated seed outside a limit is visible. Define “rotated seed is not flat” using a numerical threshold, not exact inequality to zero.

**R4 — Reconcile full per-case slots with measured parent charges.** Locations: lines 121–124.

The multiplication 24 × 300 = 7200 is correct, but the promised full slots do not follow from unchanged P1b accounting. P1b measures parent elapsed time around subprocess execution and logging, then sets the next timeout to `min(case_cap, total_cap - used)` (`increment10b_p1b.py:563–579`). A timed-out child can cost slightly more than its timeout because termination and bookkeeping take time. After 23 such attempts the last case can get less than 300 s. P1b's verifier allows some overrun; that tolerance does not reserve time for the next case.

Freeze one consistent budget policy: either preserve the hard measured total and disclose reduced late slots, or guarantee 24 full execution slots with separately declared overhead accounting/allowance. State the case order and timed/untimed work explicitly. Keep no retries, interrupted-attempt charging, incomplete status and damaged-ledger refusal. Add a synthetic timeout/resume accounting test that checks the chosen policy without spending the real solve budget.

**R5 — Narrow the “solver fault” conclusion and separate execution failures.** Locations: lines 30–31 and 140–147.

A passing exact grid proves that a qualifying configuration exists for the verified discrete problem. It does not prove that a local solver must recover it from this start in 200 steps/300 s, or that a miss is a programming defect. Local convergence, conditioning, boundary linearization, iterate selection and the time cap remain possible explanations.

Use “failed to find a qualifying result on a verified feasible case within the frozen budget,” or define “solver fault” explicitly as that limited capability result. Do not apply it indiscriminately to interruption, missing output, damaged evidence, projector failure or harness error. A timeout is a budget outcome; an error needs attribution. Specify which statuses complete the experiment, which leave it incomplete, and which can receive the known-feasible-miss label. A failed witness preflight invalidates the comparison setup and must not become a solver failure. Negative completed solves may still pass this measuring milestone; no minimum solve-success rate should be invented later.

**R6 — Make the diagonal diagnostic reproducible and its checks meaningful.** Locations: lines 134–138 and 160–164.

Choose distance between finite diagonal segments or between their supporting infinite lines; they differ on invalid or near-degenerate panels. Specify handling of parallel/zero-length diagonals, nonfinite data and invalid panels, and store per-panel values plus the reported aggregate on reloaded geometry. The cross-product line formula needs a parallel case; returning zero there can hide a bad panel.

Replace literal zero on floating-point flat quads with a stated tolerance. Test a convex flat quad, a known twisted quad, degeneracies, translation/scale invariance and saved-metric tampering. Keep the diagnostic outside acceptance if desired, but require agreement near zero on qualifying valid panels and disclosure of discrepancies. It is a separate geometric calculation, not statistically independent evidence and not a 1% substitute for the 1e-10 gate. The libhedra attribution/tolerance is not verified by this review; provide an existing local source or remove the unnecessary specific attribution rather than treating it as established.

### Verification performed and limits

Read the root and Cobra working/review rules, RUN_PLAN, current handoff, architecture/task context, the complete draft 2, P1/P1b specifications, the P2 draft and the latest P1b review entries. Inspected the existing solver, independent flatness/fairness measures, coverage construction, P1b side helpers and timing/verification logic. Ran the numerical reconstruction above through standard input with `PYTHONPATH=Cobra/src /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -`; it exited 0. No P1c implementation exists to test in this review. I did not rerun the full canonical suite or historical evidence verifiers, and do not claim that all known grids already pass the unspecified coverage/boundary contract.

No repository files were modified. No solves, dependency installations, network access, commits or changes to earlier gates/tolerances were performed. The only file written is `/private/tmp/cobra_p1c_spec_review_1.md`. After the bounded specification changes above, return the revised spec for readiness review before running the 24-case experiment.


<!-- Appended verbatim by Claude from /private/tmp/cobra_p1c_spec_review_2.md -->

## 2026-10-28 — Increment 10c / P1c specification readiness review 2, draft 3: NOT READY

**NOT READY to freeze.** Draft 3 resolves most of R1–R6. The surface constructions, limits and turned seeds check out. Three bounded clarifications remain: make graph projection numerically reliable and verify that it finds a local minimum; preserve the disturbed seed's actual reference data in the known-answer check; and keep the miss explanation consistent with the two acceptance labels. These changes need no solver tuning or broader experiment.

This reviews the specification, not an implementation checkpoint. P1c remains a Class B measuring experiment. The user's 2026-10-28 decision puts P5a after P1c and before P2; it does not change P1c's cases or acceptance criteria. No minimum success rate is required, and no roof qualification follows from this suite.

| Previous finding | Verdict | Evidence / remaining change |
|---|---|---|
| R1: region, four sides, acceptance and feasible witness | PARTLY RESOLVED | The region, sides, units, coverage and `accept=None` contract are explicit. The zero-step call works. It regenerates reference normals from the exact grid, however; see required change R1 below. |
| R2: projector definition and correctness tests | PARTLY RESOLVED | Extended-surface projection, analytic projectors, orientations and dimensional tests are specified. The graph stopping/line-search contract has a reproducible roundoff failure and accepts non-minimum stationary points. |
| R3: deterministic seeds and settings | RESOLVED | Ordering, RNG reset, edge median, rotation, plain-flat mode, fairness gate and unrounded limits are specified. Independent calculations agree. |
| R4: budget accounting | RESOLVED | Each launch receives 300 s regardless of earlier charges. 7920 s is an allowance, not a launch-stopping total cap. Timed work, interrupted charging and no retries are stated. |
| R5: interpretation and execution statuses | PARTLY RESOLVED | Statuses and limited conclusions are substantially corrected. One sentence still equates failure of final gates with failure to find a solver-qualifying result. |
| R6: diagonal diagnostic | RESOLVED | Finite segments, normalization, degeneracies, invalid-panel marks, saved values and useful tests are defined; it remains outside acceptance. |

### Required changes

**R2 — Make the graph projector's numerical and local-minimum contract executable.** Specification lines 82–91 and 289–295.

The literal distance-decrease rule can prevent the required 1e-12 m convergence even on the exact known grid. I reproduced this in float64 for T1's first panel centre, approximately `p = (-10.8, -8.1, 4.3542)` m. Starting at its x/y coordinates, full-Hessian Newton followed by halving whenever computed squared distance increases reaches a maximum stationarity component of about **2.051316e-11 m**, then stalls through iteration 50. The last accepted step factor is about 3.051758e-5. Squared-distance differences near the solution are below useful float64 resolution. This makes an ordinary limit-derivation sample a harness error before the experiment starts.

Freeze roundoff-aware step acceptance or another robust local convergence rule, including what happens when all 30 halvings fail or the Hessian is singular. Preserve the required projection accuracy; this is not a request to loosen the solver's gates. Add a regression using this generated panel centre and the full known-grid departure sample sets.

Stationarity also does not establish a local nearest point. On T1, `p = (0, 0, 20)` m starts with zero gradient at `(x,y) = (0,0)`, so the written stopping rule accepts it immediately. Half the squared-distance Hessian there is `diag(0.2, -0.2)`: it is a saddle. Squared distance is 400 m² at the returned origin but **399.99800009 m²** at `(0, 0.1, 0.0003)` m. This example lies outside the intended small-offset tests; it demonstrates the missing failure contract, not that the specified seeds take this path. Require a local-minimum safeguard or a checked validity region with explicit failure outside it. A finite search performed only in unit tests does not protect arbitrary points queried during a solve. Do not label every stationary root a local nearest point.

For reproducibility, the roundoff failure can be checked with the existing absolute environment interpreter and this standalone calculation; it writes no files:

```python
import numpy as np
x, y = np.linspace(-12, 12, 11), np.linspace(-9, 9, 11)
p = np.array([[u, v, .02*u*u + .03*v*v] for u, v in
              [(x[0], y[0]), (x[1], y[0]),
               (x[1], y[1]), (x[0], y[1])]]).mean(0)
w = p[:2].copy()
def d(w):
    return ((w-p[:2])**2).sum() + (.02*w[0]**2+.03*w[1]**2-p[2])**2
for it in range(50):
    u, v = w
    z = .02*u*u + .03*v*v - p[2]
    dh = np.array([.04*u, .06*v])
    g = w-p[:2] + z*dh
    if np.abs(g).max() < 1e-12:
        break
    H = np.eye(2) + np.outer(dh, dh) + z*np.diag([.04, .06])
    dw, a = np.linalg.solve(H, g), 1.
    for j in range(31):  # full step, then up to 30 halvings
        trial = w-a*dw
        if d(trial) <= d(w):
            break
        a *= .5
    w = trial
print(it+1, np.abs(g).max(), a)
```

**R1 — Check the exact answer against the disturbed problem's reference data, in addition to the zero-step solve.** Specification lines 209–224; `planarize/constrained.py:423–434` and `Problem.__init__`.

The zero-step test correctly calls `judge` on iterate 0 with fresh targets. With `accept=None`, qualification checks core/outline residuals against `tol_feasible`, all limit rows against `limit_slack`, and independent flatness against `flat_gate`. The stricter convergence test is separate, as draft 3 says. There is no missing iterate-0 judge.

However, `solve_constrained(exact_grid, ...)` rebuilds its Newell reference normals and `Problem.L` scales from the exact grid. The comparison solve builds them from the disturbed grid. In particular, fold rows use each seed's reference **normal vector**, not merely the same vertex ordering or winding sign. The public solver has no argument to substitute the disturbed seed's reference normals. Thus the zero-step call alone does not fulfil the stated same-problem witness check.

Keep the zero-step call, and explicitly require an additional fresh-target row evaluation at the exact answer using a `Problem` constructed from the actual disturbed seed, its reference normals, outline IDs and config. Require the same feasibility thresholds and use the disturbed reference normals for reloaded `shape_state` checks. This can be harness code; do not change the frozen solver API. Record and repeat it in `--verify`. My independent evaluation of the existing limit rows with disturbed reference normals passed all five grids, with minimum scaled rows about 0.055–0.060, so this identifies a missing durable check, not observed infeasibility.

**R5 — Correct the remaining acceptance-label mismatch.** Specification lines 249–254 versus 202–207.

The miss label is triggered by a completed known-feasible case failing **any final gate**, but its explanation says the solver did not find a “qualifying result.” A returned geometry can be `solver-qualifying=True` and fail coverage or another final-only gate; the solver may have found exactly what its acceptance contract requested. Say that the run did not return a result passing every gate within the budget, and retain the solver-qualifying label alongside it. Do not infer that no fully passing intermediate iterate was visited when final-only gates were not evaluated on those iterates. The existing cautious list of possible causes and separate timeout/error statuses can remain.

### Independent numerical checks

I reconstructed all six parameter grids and turned grids in memory, including the T6 centre metric factor `|S_u| = sqrt(1 + 0.375²)`. The closed-form square is correct: its horizontal and vertical spans are both `L*(cos(30°)+sin(30°))`; the smaller available width determines the limit. Maximum turned-seed normalized flatness values were:

| T1 | T2 | T3 | T4 | T5 | T6 |
|---|---|---|---|---|---|
| 0.001974704 | 0.013173424 | 0.001558507 | 0.008621544 | 0.018368091 | 0.008837999 |

All exceed 1e-4. Known-grid edge, departure, aspect and fairness figures agree with the draft to its displayed precision. Formula-derived limits are:

| ID | Edge minimum, m | Edge maximum, m | Departure maximum, m | Aspect maximum |
|---|---|---|---|---|
| T1 | 1.351966867198 | 3.921561811320 | 0.079442364723 | 3 |
| T2 | 1.803237089237 | 4.091348921811 | 0.053902887951 | 3 |
| T3 | 0.841140052217 | 2.577402651542 | 0.050000000000 | 3 |
| T4 | 0.941509148734 | 3.000000000000 | 0.050000000000 | 3 |
| T5 | 0.706535409280 | 3.297165243305 | 0.153142435269 | 3 |
| T6 | 1.500000000000 | 3.188041685466 | 0.100000000000 | 3 |

These displayed values are rounded evidence, not replacement constants. The formula remains authoritative. Translation-grid parallelograms, revolution-grid trapezoids and cylinder rectangles establish the five flat constructions algebraically. Their numerical flatness maxima were approximately 2.4e-16 to 1.7e-15.

After separating the graph line-search issue above, I used converged undamped Newton for the graph samples as an independent numerical calculation, not as an approved replacement projector. With the stated limits and P1b side assignments, all five zero-step solver calls returned `qualifying=True`, `iterations=0`, `stop_reason='converged'`. T6 was not qualifying, as expected; it has no known-flat witness requirement.

The four-side construction matches P1b's subdivisions and units. P1b's `make_projector` calls its supplied `edge0` for S0 before iterating the polyline dictionary; supplying an S0 polyline adapter gives the required uniform treatment without changing the helper. The parameter-mapped 41 × 41 region is a clear deliberate choice distinct from P1b's projected 3D bilinear footprint. The known grids against these regions gave covered fraction 1.0, largest gaps approximately **0, 35.94, 18.75, 0 and 73.87 mm**, no detected crossings and passing `shape_state` checks against disturbed reference normals. Sliding-vertex distances to their saved-style curves were below 8e-15 m. Nonzero maximum gaps can coexist with covered fraction rounded to 1.0 because the helper uses lattice nodes for gap maxima and area-weighted centres for the fraction.

The new budget policy fixes P1b's shrinking-last-slot issue. Implementation must replace P1b's `min(case_cap, total_cap-used)` launch calculation and its old verifier caps; “unchanged otherwise” does not retain those conflicting rules. Include timeout followed by resume in the synthetic test to demonstrate that prior charges neither shorten later slots nor permit a retry.

One nonblocking wording improvement: the expectation of intersecting diagonals should refer to valid convex flat panels. A concave coplanar quad can have disjoint finite diagonals; its positive diagnostic is then compatible with zero plane residual. Preserve the invalid mark and avoid presenting that as numerical disagreement.

### Verification limits and boundaries

Read the requested rules, draft 3, the last P1c verdict, RUN_PLAN, architecture/task/handoff context and the relevant solver, side, coverage, fairness, export and ledger code. Ran the calculations through standard input with `PYTHONPATH=Cobra/src:Cobra/scripts /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -`. No P1c implementation exists to verify. No comparison optimization steps were run; only diagnostic zero-step calls. I did not run the canonical suite, historical bundle verifiers or an actual OBJ file round trip, and do not claim those implementation exit criteria have passed. The existing OBJ writer uses lossless float representations; the implemented witness must still exercise export/reload as specified.

No repository files were modified. No dependencies, network access, commits or earlier gate/tolerance changes were used. The only file written is `/private/tmp/cobra_p1c_spec_review_2.md`. Return the bounded specification corrections for readiness review before freezing and launching P1c.


<!-- Appended verbatim by Claude from /private/tmp/cobra_p1c_spec_review_3.md -->

## 2026-10-28 — Increment 10c / P1c specification readiness review 3, draft 4: READY

**READY to freeze. Required changes: none.** Draft 4 resolves R2, R1 and R5 from readiness review 2. I found no new blocking ambiguity, unfair solver requirement or untestable exit criterion. This is specification readiness, not approval of the implementation or completion of P1c.

P1c remains a Class B measuring experiment: the same 24 cases, frozen solver, declared limits and budget, and no minimum success rate. The user's 2026-10-28 decision places P5a after P1c and before P2; it does not expand this review or qualify the roof.

| Finding | Verdict | Evidence |
|---|---|---|
| R2 — graph step acceptance and local-minimum safeguard | RESOLVED | Lines 99–123 specify the rounding allowance, Hessian shift, halving limit, stationarity tolerance, positive-definite unshifted Hessian at convergence, and explicit failure. Both earlier counterexamples behave correctly. |
| R1 — exact answer against the disturbed problem | RESOLVED | Lines 244–267 retain the zero-step check and add fresh-target rows from a `Problem` built on the disturbed seed, including its reference normals and scales. Reloaded validity uses those disturbed reference normals. Recording and repetition by `--verify` cover all three parts. |
| R5 — final-gate miss versus solver qualification | RESOLVED | Lines 295–307 say the returned result missed at least one gate, retain the solver-qualifying label, and explicitly avoid claiming that no passing intermediate iterate was visited. Timeouts, errors, interruptions and failed setup checks remain separate. |

### Numerical evidence

For R2, I reran T1's generated first panel centre, `(-10.8, -8.1, 4.3542000000000005)` m. Its largest stationarity component was **3.782e-16 m**, below the unchanged 1e-12 m requirement. T1's `p = (0, 0, 20)` m was refused with the non-minimum stationary-point error. The positive-definiteness check runs inside the projector at convergence; it is not merely a finite-search assertion in a unit test.

I independently reconstructed the gradient and unshifted Hessian at every returned projection for all **441 departure samples per graph surface**: 121 vertices, 100 centres and 220 unique-edge midpoints. Results:

| Surface | Largest stationarity component, m | Smallest Hessian eigenvalue |
|---|---:|---:|
| T1 | 9.924e-13 | 0.997011 |
| T2 | 8.669e-13 | 0.998494 |
| T6 | 3.719e-13 | 0.994403 |

All meet the stationarity tolerance and have positive-definite Hessians. These are local projection checks, not a proof of global nearest points.

For R1, I captured the actual `Problem` constructed by a zero-step call starting from each disturbed seed, with blocking off and on. At the exact grid I then independently rebuilt fresh vertex, centre, midpoint and outline targets and evaluated that captured object's equality and limit rows. The results matched the harness's `rows_at` output. I also confirmed that the disturbed reference normal vectors and panel scales actually differ from the exact grid's, so this check exercises the distinction identified in review 2.

All ten configurations passed. Maximum core and outline residuals were approximately **9.978e-15** and **8.127e-15** respectively, in the solver's scaled row units. The minimum limit row ranged from **0.0548233 to 0.0603014**, safely above `-limit_slack`. All ten exact-grid zero-step calls were qualifying with zero iterations, and `shape_state` passed against the disturbed reference normals. Inspection confirms that `known_answer_check` records these rows and that `--verify` reruns it; this review did not execute a complete evidence-folder verification.

### Disclosure and nonblocking wording

The opening disclosure distinguishes earlier timing probes and harness fixtures from the official comparison. Their outcomes are already known, so this is a prospective freeze for the official run, not an experiment with no prior exposure. With no outcome-dependent tuning reported and no required solve-success rate, that disclosure does not make this measuring task unfair. Preserve it in the final report; the official repetition does not erase the earlier exposure.

Two wording points remain nonblocking:

- Lines 115–116 assert that all solve queries are close enough for uniqueness. A trial step has no stated distance bound, and positive definiteness establishes a local minimum rather than global uniqueness. Treat this sentence as an expectation, not a guarantee or a basis for stronger distance claims. The explicit local-projector contract and runtime failure rules are sufficient for this spec.
- Lines 320–321 should tie the expectation of intersecting finite diagonals to valid convex flat panels, as noted in review 2. A concave coplanar quad can have disjoint finite diagonals. The diagnostic stays outside acceptance and cannot invalidate an otherwise passing result merely because it is positive.

Neither point requires changing a gate, tolerance, case or budget, or another readiness round.

### Verification scope and boundaries

Read the root and Cobra working rules, implementation/reviewer protocol, RUN_PLAN, handoff, architecture/task context, draft 4 and the previous P1c verdict. Inspected the four supplied implementation/test files and the relevant frozen solver setup, targets, rows and iterate judgment.

Focused check, from `Cobra/`:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -m pytest -p no:cacheprovider tests/test_test_surfaces.py tests/test_increment10c_p1c.py::test_the_rows_check_uses_the_disturbed_seed_reference -q
```

**43 passed in 1.09 s.** Additional calculations ran through standard input with the same absolute interpreter and `PYTHONPATH=src:scripts`. Only zero-step solver calls were used; no comparison optimization steps were run.

I did not run the full canonical suite, the synthetic solve plan, historical P0/P1/P1b verifiers, an OBJ round trip or the 24-case experiment. Those remain implementation and experiment exit criteria, including independent review before P5a. This verdict does not approve the full uncommitted implementation.

No repository files were modified. No dependencies were installed, network used, commits made, or earlier gates or tolerances changed. The only review file written is `/private/tmp/cobra_p1c_spec_review_3.md`.


<!-- Appended verbatim by Claude from /private/tmp/cobra_p1c_impl_review_1.md -->

## 2026-10-28 — Increment 10c / P1c implementation and results review 1

**REPAIR REQUIRED.** The numerical result is reproducible: all ten verified feasible cases pass every measured gate, and the two turned-sphere cases also pass. The official files have the expected topology and unchanged locked corners. However, the evidence checker accepts several contradictory or incomplete records, the diagonal records omit the required panel validity marks, and two conclusions in Results exceed the evidence. These are bounded harness, evidence and reporting repairs under the frozen criteria. They do not call for changing the solver, cases, limits, tolerances or budget. P1c's Class B checkpoint is not passed; this verdict does not authorize advancement to P5a.

Reviewed the root and Cobra working rules, implementation/reviewer protocol, RUN_PLAN, handoff, architecture/task context, complete frozen draft 4 including Results, all four named implementation/test files, and the relevant solver, export, boundary, coverage and ledger helpers. The handoff's historical P0 entry does not replace the user's explicit P1c review request.

| Frozen criterion | Verdict | Evidence |
|---|---|---|
| Six maps, domains, analytic derivatives and normal orientations | PASS | Implementation matches the numerical definitions; derivative and normal tests pass. T6's radius description needs a wording correction noted below. |
| Extended-surface projectors and failure rules | PASS | Analytic radial projectors and graph Newton/Hessian/rounding/local-minimum logic match the specified method. Regression, normal-offset, stationarity, finite-search and failure tests pass. Graph projection remains local, as disclosed. |
| Known/disturbed and turned seeds; indexing, winding, RNG and limits | PASS | Definitions match; all twelve off/on pairs have numerically byte-identical seed arrays. Unrounded limits follow the prescribed known-grid rule, including T6's departure override. |
| Four assigned sides, units and mapped coverage region | PASS for construction | Side subdivision/projection, fixed side assignment and mm/m conversions match P1b; the region is subdivided in parameter space. Final corner-lock verification is missing: R2. |
| Frozen solver settings and acceptance contract | PASS for execution | Defaults plus specified overrides, 200 steps, plain flat mode, within-surface turning and `accept=None`; final-only gates are applied after export/reload. Solver source matches the run's saved hash. |
| Three-part known-answer check before comparison | PASS | All ten records repeat successfully: zero-step qualification with zero iterations; fresh-target rows using disturbed-seed scales/normals; exported geometry passing original and end gates. Full-config starts also converge at iteration zero. Minimum limit rows: 0.0548233–0.0603014. |
| Original and final-only gates | PARTIAL | Flatness, validity, size, aspect, fairness, departure, coverage, crossings, side order and sliding-curve distance are recomputed. R1/R2 prevent the checker from establishing the full exported-mesh contract. |
| Budget launch policy, ledger and no retries | PARTIAL | Every official attempt has the fixed 300 s slot; no total-cap launch cutoff or retries. Suite tests exercise real short timeouts and resume. Interrupted-charge verification is missing: R4. |
| Statuses, two acceptance labels and miss/timeout labels | PARTIAL | Official records are consistent; completed/timeout/error versus interrupted completeness and the restricted miss labels are implemented correctly. A contradictory solver-qualifying label passes verification: R3. |
| Diagonal and known-grid measures | PARTIAL | Finite-segment calculation, normalization, degeneracies, parallel case and transform tests pass; saved-value tampering is detected. Required per-panel invalid marks are absent: R5. |
| Canonical regression suite | PASS | 442 passed in 356.10 s; one cache-write warning, no test failures. |
| P0/P1/P1b evidence still verifies | PASS | P0 and P1 PASS with their one and three accepted flags respectively; P1b PASS with no flags. Historical warnings are listed below. |
| All 24 official outcomes and folder verification | PASS for original evidence | 24 completed attempts; no timeout/error/interruption. P1c CLI verification exits 0 with no flags/warnings; independent in-process verification also passes. 221 manifest entries. |
| Semantic tamper refusal | FAIL | Rehashed diagonal alteration is refused; removed final faces, a moved locked corner, false qualification and an undercharged interruption are accepted. R1–R4. |
| Results and scientific interpretation | PARTIAL | Counts, timings, flatness, restoration events and the three side-length impossibility arguments check out. R6 narrows unsupported layout and T2 conclusions. No roof qualification follows. |

**R1 — P1: verification ignores the final OBJ's faces.** Location: `Cobra/scripts/increment10c_p1c.py:545`, also the final reloads in `run_case_child` and `_summary_entry`.

On a temporary copy of the official folder, I removed every `f ` line from `cases/T4_k_off/final.obj`, retained the vertices, and refreshed its completion hashes and manifest. Full `verify` returned `ok=True`, no errors and no flags. The exported file contains zero panels, while the checker still reports passing panel, crossing and coverage gates because those calculations use module-global `F` after discarding the saved faces.

Require the reloaded final face array, vertex shape and finite coordinates to match the frozen mesh contract before judging it. A missing, changed or reversed final face must be refused. Add a refreshed-hash regression. This does not question the original final files: I independently checked that all 24 have exactly the expected face array.

**R2 — P2: a displaced locked corner still passes every gate and verification.** Locations: `Cobra/scripts/increment10c_p1c.py:186–207`, `:526–572`; frozen specification's four locked corners.

I moved only vertex 0 of the official T4 k/off final by +5 mm along x. This preserves that panel's planarity. I recomputed the case's original measures/gates and its summary with the existing harness, then refreshed the file hashes. Every original and end gate remained true, `passes_all_gates=True`, and full `verify` returned `ok=True`, no errors/flags. The saved `locked_corner_distance_mm` even reports 5 mm from side S1, without rejecting it.

The end gates check distance only for sliding vertices. Corner distances are informational distances to curves, not displacement from the seed's locked coordinates. `rows_at` also has no fixed-coordinate test. Check each final locked vertex against its own seed position, including during qualification verification, with only a justified export-rounding allowance. Validate the recorded fixed/outline IDs against construction. Add the moved-corner regression. In the original 24 finals the maximum locked-coordinate displacement is exactly 0 mm.

**R3 — P2: the solver-qualifying label is copied, not checked against geometry.** Locations: `Cobra/scripts/increment10c_p1c.py:294–298`, `:310–323`, `:534–572`.

I changed `T5_r_off`'s `case.json.solver.qualifying` from false to true and made the matching summary change, then refreshed completion/manifest hashes. Full `verify` returned `ok=True`, no errors/flags, although the unchanged geometry has flatness 0.01528136, six broken limit rows and fails the flatness gate. The summary/case equality check only compares two copies of the same assertion.

Check the qualification claim against the frozen flatness and fresh-target feasibility contract, including fixed coordinates. At minimum such an obvious false positive must be impossible; retain the distinction between solver qualification and final-only gates. Add a regression that changes both copies together. The official qualification labels do agree with fresh-target row and flatness checks for all 24 cases.

**R4 — P2: verification does not enforce the interrupted-case charge.** Locations: `Cobra/scripts/increment10c_p1c.py:478–518`; compare the correct resume writer at `:389–393` and required 300 s conservative charge.

A direct ledger check accepted an interrupted official-plan case charged 1 s. I then exercised full `verify` on a temporary derived synthetic folder using the real T4 records: off completed, on interrupted, `cap_s=300`, `charged_s=1`, matching total and summary, `complete=False`, and the normal conservative-charge note. Result: `ok=True`, no errors/warnings, only `INTERRUPTED T4_k_on`. The note falsely says the full slot was charged.

For interrupted attempts, require the prescribed 300 s charge and note, and agreement in the ledger and result. Validate this on resume before any mutation/launch as well as in the finished-folder checker. Preserve the specified ability to verify an honestly incomplete folder with flags; the defect is accepting incorrect accounting, not the presence of an interruption flag.

**R5 — P2: invalid panels lose their individual marks beside diagonal values.** Locations: `Cobra/scripts/increment10c_p1c.py:150–167`, `:210–220`; frozen specification `Cobra/INCREMENT_10C_TEST_SURFACES.md:316–325`.

The diagonal record contains values, maximum, degenerate IDs and discrepancy IDs. Validity is stored only as case-level counts/reason counts, with no per-panel validity array or invalid IDs. For example, all 100 panels of T4 r/off fail `shape_state`, but their saved diagonal values carry no corresponding invalid mark. The specification explicitly requires invalid panels to retain that mark. The discrepancy mask also currently selects all flat panels rather than the specified valid convex flat panels.

Save and verify panel validity against the disturbed seed's reference normals alongside the diagonal values, and apply that validity mask to the specified discrepancy disclosure. Keep the measure outside acceptance. Add a fixture containing both valid and invalid panels and a refreshed-hash validity-mark tamper test.

**R6 — P2: narrow two Results conclusions.** Location: `Cobra/INCREMENT_10C_TEST_SURFACES.md:414–420`, `:437–439`.

The observed T5 r and T6 k stalls are real. They do not demonstrate that their direction is the cause or that a local solver “cannot turn a grid into a direction that admits flat panels.” No feasible witness is known for these constrained cases, and the frozen text itself lists conditioning, boundary linearisation, iterate retention and defects as possible causes of misses. Say that these starts stalled under this solver/settings/budget and that a field-guided layout is a motivated next experiment. Treat the directional explanation as a hypothesis.

Likewise, T2 r is not covered by the side-length impossibility proof: 18.48424 m exceeds the ten-edge minimum of 18.03237 m. Its initially broken rows confound the comparison, but do not establish infeasibility or justify grouping it with the three impossible cases as outcomes that “say nothing about the solver's ability.” Report it as an unsuccessful restoration attempt with unknown feasibility. Keep the three mathematically excluded cases separate.

**Results that do stand.** All 24 cases completed once; the recorded charge sums to 112.73 s and the maximum is 20.96 s. There are 12 solver-qualifying results and 12 all-gates results: both settings for T1–T5 k and T3 r. There are no solver-qualifying-only cases, no misses on verified feasible cases, and no timeouts. All remaining cases fail both labels. Blocking off/on produces identical passing geometries and step counts; it changes some stalled trajectories without changing outcomes. Restoration at T2 k step 10 and T5 k step 7 agrees with the records. Coverage, crossings and order pass in all cases, with the stated sampling/detector limitations. The maximum diagonal measure among panels meeting the flatness threshold is 7.9574474e-14; no discrepancy is present.

I freshly reran T3 r/on and T5 r/on through `run_case_child`. They respectively converge at step 29 and stop with “no acceptable step” at step 10. Both final OBJs are byte-identical to the official files; the maximum vertex difference is 0 mm. These reproduce one successful turned case and one stalled case, not a second complete 24-case experiment. The canonical suite also runs the synthetic known-cylinder cases.

The known-grid distances support “nearby grids”: T1 0.260465 m, T2 0.362769 m, T3 0.0317589 m, T5 0.200063 m. T4 is within 6.90535e-7 m of its exact grid; “0.000 m” is fair rounding, while “exactly” should mean within that numerical tolerance. The ten successful known-answer solves support a bounded capability on these disturbed starts, not a general success guarantee whenever a feasible answer exists.

**Independent check of the three construction-based exclusions.** I summed the saved finite side-polyline segment lengths in metres. The argument needs the stated side-order gate: ordered projections partition a side into non-overlapping intervals. Each straight edge is no longer than its corresponding curve interval, plus the distances of its endpoints from the curve. With four corners locked and nine sliding vertices per side within 1 mm, the whole ten-edge chain is at most `side length + 18 mm`. The conclusion remains strict even with that final gate's tolerance:

| Turned case | Shortest side, m | Side plus 18 mm, m | Ten minimum edges, m |
|---|---:|---:|---:|
| T1 r | 13.111992763 | 13.129992763 | 13.519668672 |
| T4 r | 9.015195789 | 9.033195789 | 9.415091487 |
| T6 r | 13.774496679 | 13.792496679 | 15.000000000 |

Thus no result can satisfy the intended ordered-side, locked-corner and edge-minimum contract for those three cases, regardless of flatness or solver. This is an impossibility statement for the full declared problem; it should not be conflated with solver-only qualification, whose iterate test does not include the final side-order gate. R2 is a gap in checking that intended contract, not a counterexample to the geometric argument. Disclosing this frozen-plan flaw without retuning was appropriate. T2 r's necessary length condition passes, which proves neither feasibility nor infeasibility.

**Additional wording correction, nonblocking.** `test_surfaces.py:143` and the frozen surface table say T6 bends down to about 4 m radius. The defined map gives a minimum principal radius of 10.6667 m: at `(x,y)=(2π,0)`, the gradient vanishes and principal curvatures have magnitudes 0.09375 and 0.06 per metre. The Hessian can be written as `D [[-A,-B],[-B,-A]] D`, with `D²=diag(0.09375,0.06)`, `A=sin(x/4)cos(y/5)`, `B=cos(x/4)sin(y/5)`, and `|A±B|≤1`; its norm is at most 0.09375. The graph metric cannot increase this curvature bound. A separate 401×401 curvature calculation gave 10.6668007 m. Correct the description, not the frozen map. The earlier timing/test exposure is already disclosed clearly and should remain disclosed; the official repetition does not erase it.

**Commands and results.** All verification commands used the absolute environment interpreter. The canonical command was selected and executed exactly from `.review-test-command`, including its `-q` flag:

```sh
command_to_run=$(awk '!/^#/ && NF {print; exit}' .review-test-command)
eval "$command_to_run"
```

This executes, from the repository root:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **442 passed, 1 warning in 356.10 s**. The warning is failure to write `/Users/apple/.pytest_cache/v/cache/nodeids` under the sandbox. `conda info --base` resolves to `/usr/local/Caskroom/miniconda/base`; it also emits sandbox-denied `sysctl` diagnostics, without preventing the command or tests.

From `Cobra/`:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment10c_p1c.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment10c_p1c_20261028a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment09_preflight.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment09_preflight_20261025g
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment10_comparison.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment10_comparison_20261025a
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python scripts/increment10b_p1b.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment10b_p1b_20261025a
```

- P1c: exit 0, `VERIFY PASS`, no flags or warnings.
- P0: exit 0, `VERIFY PASS (1 flags)`. Accepted unresolved `QR_principal_guided` quad-only limitation; stale-source warning for `increment07_tang_hybrid.py`.
- P1: exit 0, `VERIFY PASS (3 flags)`. Accepted restoration-label corrections for `ROOF_outline_circular_new`, `ROOF_slideoff_plain_new` and `ROOF_slideoff_circular_new` (9, 29 and 15 broken limits). Twelve retired `max_target_halvings` warnings; stale-source warnings for `constrained.py`, `increment07_tang_hybrid.py` and `increment10_comparison.py`.
- P1b: exit 0, `VERIFY PASS`, no flags. Disclosed warning that input copies were attached after the original run and match the accepted P0 copies; stale-source warnings for `constrained.py`, `increment07_tang_hybrid.py`, `increment10_comparison.py` and `increment10b_p1b.py`.

Independent probe commands, from the repository root:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p1c_review_probe.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p1c_extra_probe.py
```

Both exit 0. The first script's SHA-256 is `1caa80687def43158d358b9c0feb480b58d78943db50a57fb793c21c9c3679e7`; the second's is `a400756bc71e406e6992a89acc56d0cc9006972af98e013e24c77b5f9953e764`. Full official copies and reruns are under `/private/tmp/cobra_p1c_review_gwp59xqi`; the derived interrupted-ledger folder is `/private/tmp/cobra_p1c_ledger_rm40pocj/bundle`. The first script independently verifies the original bundle, calculates the side bounds, exercises R1–R3 plus raw/rehashed diagonal tampering, and reruns the two cases above. The second checks ledger accounting, official final topology/corners, panel validity, and full verification of the interrupted synthetic folder. The initial extra-probe invocation preceded its appended full-verifier block; I reran the completed script and obtained the full result reported in R4.

Raw diagonal tampering fails the manifest check. Refreshed-hash diagonal tampering fails recomputation at `/diagonal[0]`. Each R1–R3 mutation instead returns `ok=True` with empty errors/flags; R4 returns `ok=True` with its interruption flag. Refreshed hashes intentionally test contradictory writer output and semantic consistency, as the repository's own tamper tests do. They are not a claim that unsigned local hashes can prevent wholesale deliberate rewriting.

Additional standard-input calculations with the same interpreter independently read all 24 official finals, compare paired seeds, evaluate fresh-target rows versus the recorded qualification labels, and check per-panel diagonals and T6 curvature. Exit 0: no qualification mismatches, no paired-seed mismatches, and the numerical values reported above. Read-only inspection used `rg`, `cat`, `sed`, `nl`, `wc`, `du`, `git status --short`, `git diff --stat` and `shasum -a 256`. A `ps` diagnostic was denied by the sandbox; no result relies on it.

I made no repository source or run-evidence edits, commits, installations or network requests. Probes and mutated copies are confined to `/private/tmp`; this report is the review deliverable. Preserve the original run. Repairs should add explicit checks and regressions, clearly identify any derived/recomputed evidence, and correct the report without silently replacing the original observations.

## 2026-10-29 — Increment 10c / P1c implementation and results review 2

**PASS.** Repair round 1 resolves R1–R6 and the T6 radius wording from implementation review 1. The canonical suite passes, the regenerated `runs/increment10c_p1c_20261028b` folder verifies without errors, warnings or flags, and all 24 final OBJ files are byte-identical to `..a`. The requested contradictory records now fail content checks after their hashes are refreshed. P1c's Class B checkpoint passes against the unchanged frozen criteria.

This is a bounded re-review of those findings, the named repair files and the frozen specification. I read the root/Cobra working rules, implementation/reviewer protocol, RUN_PLAN, handoff and prior verdict. The handoff's older checkpoint does not replace the user's explicit P1c request. Previously passing findings outside this repair scope stand; I did not reopen the surface/projector design or rerun the historical P0/P1/P1b folder verifiers. Their earlier accepted flags remain as recorded in review 1.

| Criterion / prior finding | Verdict | Independent evidence |
|---|---|---|
| R1: judge the exported mesh's actual faces and finite vertex array | PASS | Removing every final face from a full temporary copy of `..b`, then refreshing completion and manifest hashes, produces an explicit face-contract error. `load_grid` checks exact ordered faces and 121 finite vertices. |
| R2: four locked corners and constructed fixed/sliding assignments | PASS | A 5 mm corner edit is rejected even after recomputing original gates and the complete summary. The new corner gate fails, overall acceptance and qualification recheck become false, and verification explicitly rejects the displacement. All 24 official finals have zero corner movement. |
| R3: qualification checked against geometry, separately from final-only gates | PASS | Changing both label copies to true on T5 r/off is rejected; changing both to false on T4 k/off is also rejected. Fresh-target rows, flatness and locked positions are checked. All 24 official labels agree with the geometry recheck. |
| R4: conservative interruption accounting and safe resume | PASS | A matching 1 s interruption in ledger/results is rejected. Resume rejects it before mutation or launch. A correct 300 s interruption verifies with its expected incomplete-run flag. Removing the required note from either record is rejected. |
| R5: per-panel diagonal validity marks and discrepancy mask | PASS | All 2,400 official validity marks and their invalid-panel IDs match a separate `shape_state` calculation against seed normals. Changing a mark and the matching ID list together is rejected. A mixed fold fixture marks its four invalid panels and excludes them from discrepancy reporting. |
| R6: Results items 3 and 5 stay within the evidence | PASS | Direction is a hypothesis beside the stated alternatives; field-guided layout is a proposed experiment. T2 r has unknown feasibility and is separate from the three side-length exclusions. The 18 mm allowance is stated and the inequalities still hold. |
| T6 radius wording | PASS | Module description and surface table say about 10.7 m. The numerical map is unchanged. |
| Frozen solver, cases, limits, tolerances and budget | PASS | Saved `plan.json` is identical between `..a` and `..b`. Across their saved source maps, only the P1c harness and surface-description file change. The latter diff contains only the description edit; solver source is identical in both folders and the workspace. The added corner check enforces the existing lock contract. |
| Canonical regression suite | PASS | 448 passed, one cache-write warning, exit 0. Includes the repair regressions. |
| All 24 outcomes, known-answer checks and folder verification | PASS | CLI and independent in-process verification pass without errors/warnings/flags. All ten known-answer checks repeat. All 24 attempts completed; 12 qualify and pass every gate, with no qualifying-only cases or misses on verified feasible cases. |

**Findings and resolutions.** No required repair remains within the requested scope.

**R1 resolved — actual saved topology.** Locations: `Cobra/scripts/increment10c_p1c.py:157`, `:296`, `:341`, `:580`; regression `Cobra/tests/test_increment10c_p1c.py:126`. On a full `..b` copy, `cases/T4_k_off/final.obj` with all `f ` lines removed now returns `ok=False` with `final.obj: its faces differ from the frozen 10 x 10 grid`. The failure is a content check, not a stale-hash rejection. Inspection confirms the loader also refuses a changed ordered face array, wrong vertex shape or non-finite vertex coordinates.

**R2 resolved — locked positions.** Locations: `Cobra/scripts/increment10c_p1c.py:223`, `:348`, `:586`; regression `Cobra/tests/test_increment10c_p1c.py:135`. I repeated the stronger round-1 reproduction: move only T4 k/off vertex 0 by +5 mm in x, recompute the original measures/gates, rebuild its entire summary and refresh hashes. Every original gate still passes, as do coverage, crossings, side order and sliding-curve distance. The new `locked_corners` gate fails with displacement 5 mm. Verification independently reports both the moved corner and false recorded qualification, even with the recomputed summary. Fixed/sliding IDs are checked against construction. The `1e-9 mm` allowance matches the lossless-export lock contract; it does not relax the solver.

**R3 resolved — both directions of a false label.** Locations: `Cobra/scripts/increment10c_p1c.py:345`, `:619`; regressions `Cobra/tests/test_increment10c_p1c.py:118`, `:143`. On separate full copies, I changed both `case.json.solver.qualifying` and the corresponding summary label. T5 r/off falsely marked true now gives `the record says solver-qualifying, but the geometry is not`. T4 k/off falsely marked false gives `the record says not solver-qualifying, but the returned geometry qualifies`. The checker compares geometry with the claim rather than merely comparing its two copies. The suite also passes the interior-vertex 50 mm regression under a qualifying record.

**R4 resolved — verify and resume.** Locations: `Cobra/scripts/increment10c_p1c.py:356`, `:392`, `:530`, `:555`; regression `Cobra/tests/test_increment10c_p1c.py:156`. I marked T4 k/on interrupted in a full copy, set both charges to 1 s, included the correct conservative-charge note, updated the total and completeness, and refreshed hashes. Full verification returns `ok=False`: `interrupted but charged 1.0 s`. A separate control with 300 s verifies successfully with only `INTERRUPTED T4_k_on`; an honestly incomplete run remains distinguishable from damaged accounting. Independently removing the note from the ledger or results also fails.

For resume, I removed the copy's manifest/results, retained the bad interruption and left T6 r/on genuinely unattempted with no case folder. I replaced the child-launch function with a trap and hashed every file before calling the real `create(..., resume=True)` entry point used by `--resume`. It exits with `the attempt ledger is damaged (T4_k_on: interrupted but charged 1.0 s): refusing to continue`. Launch count is zero and the full before/after file maps are identical.

**R5 resolved — panel marks.** Locations: `Cobra/scripts/increment10c_p1c.py:233`, `:614`; regressions `Cobra/tests/test_increment10c_p1c.py:179`, `:192`. Every official result stores 100 validity booleans beside the diagonal array plus its invalid IDs. A separate calculation agrees for all 24 finals; for example, T4 r/off correctly marks all 100 panels invalid. On a refreshed-hash copy I changed panel 5 to valid and removed it from the invalid list together. Verification rejects both discrepancies against geometry. A separate folded T4 fixture has invalid panels `[44, 45, 54, 55]`, leaves the other 96 valid, and reports no diagonal discrepancy on an invalid panel. The measure remains outside acceptance.

**R6 resolved — bounded interpretation.** Locations: `Cobra/INCREMENT_10C_TEST_SURFACES.md:418`, `:431`. Item 3 now reports the observed stalls without assigning their cause. It explicitly names direction as one hypothesis alongside conditioning, boundary linearisation, iterate retention and a defect, and does not promise that P5a will remedy them. Item 5 explicitly says T2 r's necessary side-length condition proves neither feasibility nor infeasibility and reports unsuccessful restoration with unknown feasibility. Only T1 r, T4 r and T6 r are excluded by the full declared boundary/edge contract. Recomputed shortest-side bounds, including nine sliding vertices each counted twice at 1 mm, are:

| Turned case | Shortest side, m | Side + 18 mm, m | Ten minimum edges, m |
|---|---:|---:|---:|
| T1 r | 13.111992763 | 13.129992763 | 13.519668672 |
| T2 r | 18.484240346 | 18.502240346 | 18.032370892 |
| T4 r | 9.015195789 | 9.033195789 | 9.415091487 |
| T6 r | 13.774496679 | 13.792496679 | 15.000000000 |

Item 1 also now states T4 returns within `7e-7 m`, consistent with review 1's measured distance. The earlier timing/test exposure remains disclosed. The repair section clearly identifies `..a` as superseded, retained evidence and `..b` as an identical-computation repetition rather than a new independent sample.

**T6 wording resolved.** Locations: `Cobra/src/facade_copilot/test_surfaces.py:143`, `Cobra/INCREMENT_10C_TEST_SURFACES.md:82`. Both now round the previously checked minimum principal radius, 10.6667 m, to about 10.7 m. The saved-source diff confirms that the map and derivatives were not edited.

**Numerical result retained.** The 24 final files match byte for byte between the two runs. All cases completed once; `..b` charges 103.83 s. Both blocking settings pass every gate on T1–T5 k and T3 r; the other cases fail both labels. No verified feasible case was missed, no result is qualifying-only, and no diagonal discrepancy is reported. These are the same bounded outcomes reviewed in round 1. The new checks strengthen the evidence contract without changing the returned geometries.

**Commands and results.** From the repository root, I selected and ran the first non-comment command exactly as `.review-test-command` declares:

```sh
command_to_run=$(awk '!/^#/ && NF {print; exit}' .review-test-command)
eval "$command_to_run"
```

The selected command is:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **448 passed, 1 warning in 293.50 s**. The warning is a sandbox-denied write to `/Users/apple/.pytest_cache/v/cache/nodeids`. `conda info --base` also emits sandbox-denied `sysctl` diagnostics; the absolute interpreter resolves correctly to `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python` and the entire suite runs.

From `Cobra/`:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B scripts/increment10c_p1c.py --verify /Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment10c_p1c_20261028b
```

Exit 0: **VERIFY PASS**, no flags or warnings.

From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B -u /private/tmp/cobra_p1c_impl_review_2_probe.py > /private/tmp/cobra_p1c_impl_review_2_probe.log 2>&1
shasum -a 256 /private/tmp/cobra_p1c_impl_review_2_probe.py /private/tmp/cobra_p1c_impl_review_2_probe.log
```

Both commands exit 0. The probe performs the byte comparisons, unchanged-plan/source checks, all official validity/corner checks, full verification and every reproduction above. Each tampered-folder call uses the real full `verify` function without replacing its geometry checks. Completion and manifest hashes are refreshed so the failures establish content consistency. Resume alone uses a launch trap. Its final assertion confirms the original `..b` file map is unchanged.

- Probe script SHA-256: `86eb42890b10cf1b9b2c2873c3685cef5c72d36cdc65aaea73ee3b01776b71af`.
- Probe log SHA-256: `2b78ea39e905bf1f2dd4dcb807cad809c25edf937265d8569d632a6e6a26abe9`.
- Full temporary copies and controls: `/private/tmp/cobra_p1c_review2_fhvsfaq1`.

I also ran `diff -u` between `..a/source/scripts/increment10c_p1c.py` and the current harness, and between `..a/source/src/facade_copilot/test_surfaces.py` and the current module. Both exit 1 for the expected repairs described above. Standard-input Python checks with the same absolute interpreter confirmed the saved/current solver SHA-256 is identical (`2487d1cf7f47aa36668f8402e015333ac477720b935c07aebf90329fb4077555`). Read-only inspection used `rg`, `cat`, `sed`, `nl`, `tail`, `ls`, `du`, `stat`, `date`, `shasum -a 256`, `git diff --stat` and `git status --short`.

No repository files were edited, no commits or installations made, and no network used. The repository review log is untouched. Review artifacts and deliberate mutations are confined to `/private/tmp`; this verdict is written only to `/private/tmp/cobra_p1c_impl_review_2.md` for Claude to append verbatim.

## 2026-10-29 — Increment 12 / P5a readiness review 1

**NOT READY**

Draft 3 has several real improvements: it discloses earlier exposure, fixes many numerical settings, keeps starting flatness outside acceptance, and allows a negative roof result. It still leaves consequential choices open. In particular, its positive-control claim does not establish feasibility for the extracted meshes, its prescribed solver reference normals cannot be supplied through the frozen API, its fold rule accepts a cancelling fold, and its route-selection rule does not identify an unambiguous end-to-end winner.

This is a specification review, not an implementation or results review. I read the requested rules, RUN_PLAN decisions/evaluation notes, P1c reviews, the pinned source and the relevant Python/C++ code. I ran only small public-surface, formula and API checks. No solver call, field design, integration, meshing, build, full suite, historical-folder verifier or private-roof calculation was run. The old handoff's October 24 checkpoint is historical context; the user's explicit request and P1c review 2 govern this review.

### Required changes

1. **R1 — Correct the control-net claim and separate a known surface from a known feasible extracted problem.**

   **Location:** specification lines 62–67, 83–85, 196–209 and 248–249; `test_surfaces.py:131–139`, `:281–285`, `:327–334`; P1c review 2 and its same-problem witness checks.

   **Problem:** T2's known flat grid is its translation grid, not its principal-curvature grid. At `(u,v)=(6,6)` m, its normalised parameter tangents have dot product `-0.0825688073` (angle `94.736236°`). Its shape matrix has nonzero off-diagonal entries, approximately `±0.003510666 /m`; the parameter axes are not principal directions. The grid nevertheless has flatness about `2.95e-16`. Thus the parenthetical reason for excluding T1 applies to T2's *known grid* too. This does not prove that no other suitable T2 net exists. It disproves treating P1c's supplied witness as the curvature-line witness without further work.

   More generally, differential conjugacy does not establish exact finite flat quads from this integration and cleanup. Soft PolyVector alignment also need not retain the supplied curvature directions exactly, even on T3–T5. Extraction changes vertex counts, connections, boundary positions and locked sets. P1c's 10 × 10 answer cannot certify those new problems. Copying its limits is therefore a new experiment, not a transferred feasibility proof.

   **Concrete fix:** correct the claim and explicitly label the extracted problems as having unknown feasibility unless a witness with their actual connections, locks, curves and limits is supplied. Keep independently checked P1c known-grid solver controls, and state separately whether all-four extracted `SOLVED` results are a desired experimental success or a required checkpoint backed by such witnesses. Freeze that distinction before running. Add setup checks for absent quads, invalid connections, contradictory fully locked nonflat quads, and necessary boundary-length bounds before a solve. For an ordered side consisting of `m` edges each subject to `e_min`, with locked endpoints and other vertices within `epsilon` of its curve, the necessary bound is `m*e_min <= curve_length + 2*(m-1)*epsilon`. Use the actual applicable chain, not a count from the old grid. A failed necessary check is an impossible setup, not a solver miss; passing it does not prove feasibility. Do not repair these cases by changing limits after seeing outcomes.

   I have **not** proved any particular future P5a mesh infeasible: those meshes do not exist yet. The present specification lacks the checks that would prevent the earlier P1c mistake recurring.

2. **R2 — Make selection and the positive checkpoint refer to the same fixed candidates.**

   **Location:** lines 169, 224–226 and 237–252.

   **Problem:** “passes the controls” means only fold-free integration. A preferred route can then fail meshing, lose a corner or fail a control solve, while another route solves all four controls. The text does not say whether to fail, switch routes, or use the existential wording of exit criterion 1. If all roof routes fold, it selects nothing for the roof but does not name the control route meant by “with it.” Roof exit criterion 2 can also mean one fold-free route or every fold-free route. These are consequential choices available after results arrive.

   **Concrete fix:** define separate integration and end-to-end pass labels. Freeze an eligible set and a total order for the end-to-end choice, including mesher/cleanup/solve failures. For example, require all four control `SOLVED` results for end-to-end eligibility, then apply the declared roof preference and fixed route order. Record a control selection even if roof selection is null. State explicitly that every available route receives the same planned cases, every fold-free output proceeds through the specified later stages once, and no losing route or case is dropped. Define the no-eligible-route result without a fallback search. `--verify` must recompute the choices from the complete case table.

   The proposed singular-count tiebreak does not distinguish I0/I2/I1 when they integrate the same field: `principal_matching` fixes the field's singularities before any route runs. Remove that inert tiebreak or identify a different, precisely defined quantity; do not invent one after observing results.

3. **R3 — Specify a solver handoff that the frozen API can actually execute.**

   **Location:** lines 192–218, especially 210–211; `planarize/constrained.py:403–434`; P1c harness `:123–147`, `:169–188`.

   **Problem:** `solve_constrained` has no reference-normal argument. It builds initial panel normals from the starting quads, orients them using mean surface normals at their vertices, and stores those panel normals in `Problem.nref`. These are not generally the surface normal at a projected quad centroid prescribed here. P1c deliberately reconstructs the solver's actual starting data when checking fresh-target rows. Using the proposed normals only in the final judge would change the meaning of the claimed P1c check; modifying the solver would cross the frozen boundary. The draft also leaves `accept` unspecified. Passing final gates through `accept` changes iterate retention and the meaning of qualification relative to P1c's default `accept=None`.

   **Concrete fix:** retain the current solver construction and name its actual seed-derived reference normals as authoritative for solver-row and validity replay. Keep centroid surface normals as a separate diagnostic if wanted. Freeze the complete `ConstrainedConfig`, including inherited defaults, the surface/outline callback contracts and `accept=None` if matching P1c. State explicitly that the turn gate is within-surface turning and that both turn measures are reported. Define the full vertex array versus quad face array, every fixed ID (including triangle-only vertices), removal of fixed IDs from sliding IDs, and whether unused vertices are removed. Check **all** prescribed fixed positions after lossless export, not just the four corners. Rebuild fresh-target rows using the same starting faces, normals, scales and assignments when checking the solver-qualifying label.

4. **R4 — Finish the cleanup and irregular-mesh construction contract.**

   **Location:** lines 172–205.

   **Problem:** boundary sides/corners have no recognition rule or tolerance after projection. Collapsing an edge with both endpoints on the same boundary side currently falls into the midpoint/surface-projection branch, which need not remain on that side. Corner-versus-boundary priority and two-corner cases are unclear. Replacing vertex IDs can leave repeated nonadjacent IDs, reversed faces, duplicate faces or invalid connectivity even with three distinct vertices. An uncollapsible shortest edge can also cause an endless retry unless excluded from the search. “One quad and triangles along its shortest diagonals (fan from the quad's last vertex)” does not determine which quad, diagonal metric, tie order or legal split of a concave polygon is intended. New diagonals appear *after* the short-edge pass. Chain extraction does not define closed chains or their closing turn/length-ratio triples.

   **Concrete fix:** retain source boundary/corner identity through meshing where available and define geometric matching tolerances and side assignment otherwise. Freeze collapse priorities, same-side placement, stable-ID tie order, how refused edges are skipped, and the topology/face checks after replacement. Define an explicit legal polygon split with deterministic ties and a failure result if none exists. State how new short edges or bad angles are judged, without additional outcome-driven cleanup. Freeze closed-chain start/orientation and closing triples; handle the absence of any three-vertex chain explicitly. Define the corner check against the original domain corners, not merely against whatever vertex survived cleanup.

5. **R5 — Make “fold-free” reject cancelling, empty and invalid parametrisations.**

   **Location:** lines 139–156.

   **Problem:** with signed areas `[1,-1]`, the prescribed `sigma=sign(sum(A))` is zero. Both “folded” tests are false and neither triangle is zero-area. The stated rule therefore declares an exactly cancelling fold fold-free. With `[1,NaN]`, ordinary NumPy comparisons likewise give zero folded and zero zero-area triangles. I reproduced both directly. The classification also leaves overlap between the folded and near-zero categories, affecting I2's score. “After each round r (r ≤ 10)” does not clearly distinguish ten updates from an update after round 10.

   **Concrete fix:** reject empty, non-finite or dimensionally inconsistent function arrays first. Choose orientation from a fixed nondegenerate reference triangle, or reject a zero/ambiguous orientation sum explicitly; do not let zero multiply away signs. Define whether categories are disjoint and the exact score. Freeze I2 as an explicit round range, say rounds 0–10 with updates only after 0–9, union each affected edge set before multiplying, and reset integration/rounding state between rounds. Record all rounds, not only the retained one. Add positive, reversed-global-orientation, cancelling-fold, near-zero, NaN and empty-array checks to the required self-checks.

6. **R6 — Close the remaining input/field choices and restore numerical checks bypassed by NDEBUG.**

   **Location:** lines 90–131; exploratory `build.sh:3–5`, `:14`; Directional `polyvector_to_raw.h:175–187`, `effort_to_indices.h:37–42`.

   **Problem:** the jitter rule does not state boundary traversal direction, and equal diagonal lengths have no tie rule. These cases occur on symmetric controls. Stage B does not say which point is used to find the nearest point on a side, or exactly how a triangle touching two sides gets constraints. “Singular points with their indices” does not distinguish Directional's stored integer numerator from the actual field index (the header describes it as index × N). Root normalisation and failure handling are left to library defaults. NDEBUG removes **all** assertions, including the check that cycle indices are within `1e-6` of integers, not only the troublesome boundary-loop assertion. The library then rounds them silently. A count of resulting singularities alone does not recover that check.

   **Concrete fix:** freeze index/traversal order and diagonal ties, the Stage B query point and all touched-side constraints, and the exact field conversion settings (including root normalisation). State index units and boundary-loop classification. Require finite, nonzero, correctly ordered field vectors and checked library results. When using NDEBUG, independently check the numerical invariants relied on for acceptance: in particular interior-cycle integer residuals, valid matching, and integer seam/rounding consistency. List the allowed boundary-loop exception separately, with its measured residual; do not silently exempt interior cycles. A failed numerical invariant must stop that case with an explicit error status.

7. **R7 — Define executable coverage and validity gates for the combined mesh.**

   **Location:** lines 215–220 and 257–261; `coverage.py:89–94`, `:187–212`; P1c harness `:206–228`.

   **Problem:** P1c's helpers take rectangular face arrays. Directly passing quads and triangles together fails conversion; my small check raises `ValueError`. Triangulating first also changes coverage's default reach from longest **panel edge** to potentially a quad diagonal unless reach is supplied explicitly. “P1c's coverage rule” names two thresholds but does not fix the roof's reference region mesh, the seed used for the sampling step, or the mixed-face conversion. The draft puts no-crossing/no-fold gates “on the quads,” although triangles count towards whole-surface coverage and can move at shared vertices. Coverage alone cannot establish that the combined mesh is valid. Existing `self_intersections` also expressly omits coplanar overlaps and pairs sharing a vertex, so it does not establish an unrestricted “no crossings” claim.

   **Concrete fix:** specify a harness adapter with explicit panel-to-triangle and triangle-to-panel maps, fixed quad diagonals, original-panel-edge reach, region construction for every surface, units, sampling step/refinements and reported sensitivity. Use the whole patch as reference, independent of the extracted footprint. Freeze which panel limits apply only to quads and which finite/area/orientation/connectivity/intersection checks apply to **all** faces. Either define the stronger crossing check being claimed or state the existing check's exact limited scope. Define behaviour for zero quads and zero eligible fairness triples, so empty reductions cannot produce a crash or a vacuous success. Triangles are coplanar by definition; that does not ensure positive area, correct orientation or absence of intersections.

8. **R8 — Freeze the optional route and dependency/licence/acquisition contracts.**

   **Location:** lines 80–82, 157–165 and 254–256; exploratory `build.sh:9–15`; Directional `Deprecated/iterative_rounding.h:11–16`, `:34–93`, `Deprecated/IterativeRoundingTraits.h:11–17`.

   **Problem:** I1 says “with the documented steps,” but supplies no such steps, SaddlePoint source/version/licence, compatible libigl pin, adapter, `localInjectivity` setting or bounded build/run test. The old call refers to `intData.localInjectivity`, absent from the current `IntegrationData`; trait headers also refer to old include locations. This is more than uncommenting a call. “Attempted once” does not bound how much compatibility work happens before the attempt or what counts as a successful T2 run. The pinned clone/source supports the MPL statements examined, but a complete inventory must also include the copied libhedra writer, bundled Eigen and GMP, and the actual optional dependency chain. `build.sh` currently clones directly into the tools directory and executes a build without the acquisition checks required by the supplied global rules.

   **Concrete fix:** either mark I1 unavailable for this frozen experiment, or specify its exact pinned dependencies, licence texts, permitted compatibility edits, numeric settings, time/attempt bounds and availability test before any official case runs. Specify the same build-versus-negative-result distinction for optional MIQ. Record the complete dependency inventory and keep evaluation tools isolated from `facade-copilot`. For any future retrieval/rebuild, require the authorised acquisition record, staged inspection and integrity checks before execution; do not treat the existing convenience script as satisfying those rules. Keep the MPL header and modification notice with the weighted integration copy. Retain the separate product decision for any GPL dependency. No network, retrieval or build was performed in this review.

9. **R9 — Bound every route/stage and distinguish execution failures from geometric outcomes.**

   **Location:** lines 144–165, 212–227 and 248–262.

   **Problem:** only the solve has a time limit. Field design, each I2 integration, meshing, cleanup and I1's build/test can run indefinitely. The statuses omit unavailable, timeout, integration failure, invalid cleanup and general errors; `INTERRUPTED` is not a measured timeout. The 660 s allowance has no definition of what is charged, no interrupted charge, no retry/resume rule and no complete planned case table. These gaps permit selective reruns or an experiment that never reaches a reviewable exit.

   **Concrete fix:** freeze the case matrix, stage and build limits, total allowance versus launch-stopping caps, measured sections and child termination policy. Give each solve its full declared slot independent of prior charges. Record attempts before launch, distinguish unavailable/error/timeout/interrupted/setup rejection from a completed geometric failure, and state completeness. Adopt explicit no-retry and resume/reuse rules and conservative interrupted accounting, with a small synthetic timeout/resume self-check. Implementation repairs must not silently create fresh official attempts under the same plan.

10. **R10 — Make the verifier enforce the frozen experiment, not just remeasure saved outputs.**

    **Location:** lines 257–262; protocol §§1, 5, 6 and P1c implementation reviews 1–2.

    **Problem:** rebuilding control inputs and checking saved meshes does not establish that all planned attempts occurred, the same field fed all routes, I2 used the prescribed weights/rounds, or the final mesh is the specified cleanup of the mesher output. The spec does not require saved intermediate connections/functions, immutable settings/source identity, expected topology, ledger checks, complete case/status reconciliation or independent recomputation of both qualification labels and selection. P1c's repaired verifier cannot simply be called: its face and vertex contract is the fixed 10 × 10 grid.

    **Concrete fix:** specify a saved evidence schema before running: frozen plan/configuration/source and input digests; tool/dependency identities; per-stage logs and return values; original and cut triangulations and maps; field/constraints/matching; every I2 weight vector and round result; mesher inputs/output; ordered cleanup operations or deterministic replay; seed/final panel connectivity and fixed/sliding/chain assignments; timings/ledger; full per-gate values; solver qualification and final acceptance; and recomputed selections. `--verify` must compare these with regenerated expectations, replay cleanup and fresh-target judging, reject missing/changed faces or locks and contradictory statuses even after hashes are refreshed, and identify honestly incomplete runs. Require focused regressions for these failures and the numerical cases above. Keep this in the harness/tests; leave the frozen solver and earlier evidence untouched.

11. **R11 — Qualify the historical evaluation claims and distinguish the old fold measure.**

    **Location:** lines 38–58; RUN_PLAN “P5a evaluation notes”; exploratory `field_to_mesh.cpp:47–55`.

    **Problem:** the numerical claims match the session notes, but the notes explicitly say the runs were exploratory, not reviewed, and their Python probes were lost. The surviving drivers do not independently substantiate the exact surface/setting matrix or all reported counts. The old driver counts `A<0` and exact `A==0`; draft 3 changes both orientation handling and zero-area tolerance. Those measurements are not interchangeable. “The missing piece is a fold-free integration” also reads as a sufficient diagnosis, although the same notes disclose a mesher failure on a regular triangulation. Fold-free integration alone does not establish successful extraction or acceptable boundary pieces.

    **Concrete fix:** label the numbers as unreviewed historical observations reported in the session notes, with lost inputs/probes and the old signed/exact-zero definition. State that the new official fold measure differs. Describe fold-free integration as a necessary target or proposed next intervention, not an established sole cause or guarantee. Preserve the prior-exposure disclosure; a later planned repetition cannot turn those observations into an untouched holdout. Retain the accurate source-based claims about greedy rounding and the deprecated dependencies.

### Non-blocking points and confirmed facts

- The Directional clone is at full commit `25738730958f0bfa68289ae628a5cd3c4b719d61`, dated 2026-07-01, and `git status --short` within it is empty. `integrate.h:52`, `:258–288` confirms unit edge weights and one-at-a-time nearest-integer rounding with re-solves. Its old iterative-rounding call is commented out at line 328. The old traits do use SaddlePoint and libigl calls including `igl::slice`. These library descriptions are accurate; they do not guarantee fold-free results.
- The public P1c known grids really are flat: my maximum residuals for T2, T3, T4 and T5 were approximately `2.95e-16`, `1.69e-15`, `2.35e-16`, `1.00e-15`. T6's parameter grid was about `0.0249031` and its module correctly declares no known answer. T3's meridians/parallels and T4/T5's parameter nets support the intended known-net descriptions. This does not certify the proposed extracted meshes.
- The P1c summary is substantially fair when read as the ten verified feasible disturbed starts, rather than a general solver guarantee. The text correctly avoids attributing the roof stalls to direction as an established cause. Removing a guessed starting-flatness threshold is appropriate. Do not bring it back after seeing results.
- The private-data rule is explicit and consistent with existing ignore rules: `tests/rhino/*.3dm` and `runs/` are ignored. `git check-ignore` confirms the roof, tools and a prospective roof output path. Preserve local-only handling for roof triangulations, fields, functions, meshes, logs and other derived outputs, including optional MIQ outputs. Keep public-control evidence separate so copying or staging it cannot include roof data. There was no private input read, upload or publication during this review. Ignore rules help prevent staging; they do not replace the stated rule.
- Reporting both stages, failed cases, per-stage times, cut pieces and starting measures is useful. The narrower curvature-field experiment should be described as such: it does not complete the user's longer-term conjugate-field/design-intent objective while true conjugate-field design remains deferred to P5.

### Commands run and evidence

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. All file writes were under `/private/tmp`. Repeated read-only inspections are grouped below; no command shown here requests a build or experimental run.

Repository/context inspection used `pwd`, `git status --short`, `git diff --stat`, `cat AGENTS.md`, `cat Cobra/AGENTS.md`, `cat Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md`, `cat .agents/RUN_PLAN.md`, `tail -n 260 .agents/review-log.md`, `sed -n '2817,3070p' .agents/review-log.md`, `head -n 30 .agents/maxwell-cai-handoff.md`, `ls -la .agents/maxwell-cai-handoff.md`, `sed -n '1,100p' Cobra/ARCHITECTURE.md`, `sed -n '1,85p' Cobra/TASKS.md`, and heading/finding searches with `rg -n` in `.agents/review-log.md`. `nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md` read the full draft.

Code inspection used `cat`, `sed -n`, `nl -ba`, and focused `rg -n` searches on these files (including their signatures, defaults, row/normal construction, fields, cleanup, measures, gates and licence headers):

```text
Cobra/src/facade_copilot/test_surfaces.py
Cobra/src/facade_copilot/planarize/constrained.py
Cobra/src/facade_copilot/planarize/tang_hybrid.py
Cobra/src/facade_copilot/coverage.py
Cobra/src/facade_copilot/explore/reference.py
Cobra/scripts/increment10c_p1c.py
Cobra/scripts/increment10b_p1b.py
Cobra/scripts/increment09_preflight.py
Cobra/scripts/exploratory/p5a/build.sh
Cobra/scripts/exploratory/p5a/field_to_mesh.cpp
Cobra/scripts/exploratory/p5a/design_field.cpp
Cobra/scripts/exploratory/p5a/polygonal_write_OFF.h
Cobra/INCREMENT_10_P1_CONSTRAINED_SOLVER.md
Cobra/INCREMENT_10C_TEST_SURFACES.md
Cobra/runs/_tools/Directional/include/directional/integrate.h
Cobra/runs/_tools/Directional/include/directional/setup_integration.h
Cobra/runs/_tools/Directional/include/directional/polyvector_field.h
Cobra/runs/_tools/Directional/include/directional/polyvector_to_raw.h
Cobra/runs/_tools/Directional/include/directional/PolyVectorData.h
Cobra/runs/_tools/Directional/include/directional/principal_matching.h
Cobra/runs/_tools/Directional/include/directional/effort_to_indices.h
Cobra/runs/_tools/Directional/include/directional/mesher.h
Cobra/runs/_tools/Directional/include/directional/setup_mesher.h
Cobra/runs/_tools/Directional/include/directional/NFunctionMesher.h
Cobra/runs/_tools/Directional/include/directional/Deprecated/iterative_rounding.h
Cobra/runs/_tools/Directional/include/directional/Deprecated/SIInitialSolutionTraits.h
Cobra/runs/_tools/Directional/include/directional/Deprecated/IterativeRoundingTraits.h
Cobra/runs/_tools/Directional/README.md
.gitignore
Cobra/.gitignore
```

File discovery used `rg --files` on the exploratory drivers and Directional, and `rg --files --hidden --no-ignore` on `Cobra/runs` / `Cobra/runs/_tools`, filtered with `rg` and limited with `head`, to look for surviving evaluation records, dependencies and licence files. Failed path/glob probes were also read-only: `IntegrationData.h`, `FunctionMesher.h`, `src/facade_copilot/nurbs_reference.py`, `Directional/LICENSE*` and candidate `CGAL*`/`BigRat*` header globs. The relevant existing definitions were then found in the files listed above. No conclusion relies on those failed probes.

Exact identity/privacy commands:

```sh
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional show -s --format='%H %cs %s' HEAD
git -C Cobra/runs/_tools/Directional status --short
git check-ignore Cobra/tests/rhino/BaseSrf.3dm Cobra/runs/_tools/Directional Cobra/runs/p5a_roof/mesh.obj
```

I wrote the small calculation script with a quoted `cat > /private/tmp/cobra_p5a_readiness_probe_1.py <<'PY'` here-document. It imports the existing public surfaces and measures, checks T2's metric/curvature matrix, measures existing known grids and their limits, inspects the solver signature, exercises the literal draft fold formula and existing mixed-face/fairness helper edge cases, and hashes the four reviewed specification/harness/solver files. It does not call `solve_constrained` or generate a P5a field/mesh. Execution and evidence commands:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_readiness_probe_1.py > /private/tmp/cobra_p5a_readiness_probe_1.log
cat /private/tmp/cobra_p5a_readiness_probe_1.log
shasum -a 256 /private/tmp/cobra_p5a_readiness_probe_1.py /private/tmp/cobra_p5a_readiness_probe_1.log
git diff --stat
git status --short
```

The probe exited 0. Script SHA-256: `de35a2225551dddcaa61ad34d819a40610f9e95e5fc5e8f0356c159bc2c33102`. Log SHA-256: `0d3df8577af633be58d0bc1652f2f1b2698369f9e38012f14be0d89015d16cf8`.

Reviewed draft SHA-256: `07c0ca389ea4db41a65c9318838080dee9aa7f2f28a9a74973c8c9d0438bfafc`. Frozen solver SHA-256: `2487d1cf7f47aa36668f8402e015333ac477720b935c07aebf90329fb4077555`, matching the value recorded in P1c review 2. The final status listing matches the initial listing. The report itself was written with a quoted `cat > /private/tmp/cobra_p5a_readiness_review_1.md <<'EOF'` here-document, then checked by read-only commands. No repository files were edited, committed or staged. No dependencies were installed and no network was used. The canonical suite and historical verifiers remain implementation/run exit criteria; I do not claim to have rerun them in this readiness review.

## 2026-10-29 — Increment 12 / P5a readiness review 2

**NOT READY**

Draft 4 resolves most of review 1. Four bounded changes remain: boundary identity can be lost during projection; the stated numerical error checks do not match the pinned library's actual behaviour; two final gate definitions still allow consequential choices; and the verifier cannot yet establish the prescribed stiffening history. These affect correctness or verification, rather than presentation.

| Review 1 item | Resolved? | Assessment of draft 4 |
|---|---|---|
| R1 — known net versus feasible extracted problem | Yes | T1–T5 K fields use parameter-net constraints; T2's claim is corrected. Extracted feasibility is unknown, solves are reported, and necessary setup checks are specified. Boundary construction still needs change 1 below. |
| R2 — route selection and controls | Yes | One route, a fixed stopping rule, twelve named cases and no route selection. |
| R3 — frozen solver handoff | Yes | Seed-derived reference normals, actual configuration defaults, `accept=None`, quad faces with the full vertex array, fixed/sliding sets and fresh-row replay match the API. |
| R4 — cleanup and mesh construction | No | Removing collapses closes several old gaps, but geometric boundary recognition after unrestricted projection loses real boundary vertices. See change 1. |
| R5 — fold definition and rounds | Yes | Fixed positive orientation, disjoint counts, invalid-array rejection, rounds 0–10, unioned edge updates and fresh integration state close the old formula defects. Recording/verifying every round remains part of change 4. |
| R6 — inputs, field and checks under NDEBUG | No | Ordering, ties, constraints, units of indices and interior-cycle checks are now stated. The conversion return and field-solve checks still need change 2. |
| R7 — combined-mesh gates | No | Mixed-face coverage and reference region are substantially specified, but the supposed P1c diagonal gate does not exist and the sampling schedule remains ambiguous. See change 3. |
| R8 — optional routes, build and licences | Yes | I1/MIQ are excluded. The existing clean pinned clone is required; no retrieval occurs. Dependency families and the modified-header notice are identified. |
| R9 — cases, slots and failure accounting | Yes | Fixed case matrix, per-stage slots, child termination, error statuses, conservative interruption charge, no retries and resume restrictions address the original open-ended search. See the non-blocking timing clarification below. |
| R10 — enforce the frozen experiment | No | Replay is much stronger, but weight updates, stopping, field production and immutable settings/source identity need enforceable evidence requirements. See change 4. |
| R11 — historical claims | Yes | Counts are attributed to unreviewed session notes, lost inputs are disclosed, and the old signed/exact-zero count is distinguished. Fold-free integration is not promised to solve extraction. |

This is a Class B specification review, not an implementation or results checkpoint. I read the requested working rules, RUN_PLAN, previous verdict and historical handoff. The user's explicit request governs over the handoff's older October 24 checkpoint. No solver, field design, integration, mesher, build, test suite, historical evidence verifier or private-roof calculation was run. The small Python checks use public surfaces and formulas only.

### Required changes

1. **Preserve boundary roles through projection and use actual constrained boundary intervals.**

   **Location:** `Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md:195–202`, `:231–236`, `:252–253`; public projector contract in `Cobra/src/facade_copilot/test_surfaces.py:3–8`, `:171–177`.

   **Problem:** P1c's projectors target the extended surface, not a domain side. A mesher vertex on a chord of an input boundary edge generally projects away from that side's parameter line. Step 4 then silently classifies it as an interior vertex. Its sliding constraint, side-order membership and contribution to the necessary boundary-chain check can disappear. This is a construction defect even though coverage might later reject some consequences.

   Concrete public example: on T3, use the specified grid counts and jitter draws, and take the midpoint of the first triangulation boundary edge on `u=u0`. Its endpoint azimuth separation is `0.0279771103 rad`. Radial projection moves its polar parameter off the original side by `4.81778772e-5 rad`, versus the declared tolerance `8.72664626e-10 rad`—about 55,208 times the tolerance. This is an analytic counterexample using a possible boundary-edge extraction point; it is not an observed P5a mesher output. Tightening or modestly enlarging the tolerance does not repair the underlying loss of identity.

   **Concrete fix:** carry the input boundary edge/side and original corner identity to mesher output, or freeze a reconstruction rule against the unprojected input boundary edges before surface projection. Specify deterministic assignment/failure rules. Keep corners at the original domain corners; place tagged boundary vertices on their assigned original surface side with a fixed projection rule; use the surface projector for interiors. Define public side curves, ordered side IDs and setup checks from that retained boundary, including triangle boundary pieces. For a quad-edge subchain between fixed vertices, use the length of its actual side-curve interval, not the entire side's length; state what happens where triangles interrupt the quad-edge chain. Verify the tags and assignments by reconstruction. Add a curved-side chord regression like the T3 example. No outcome-dependent tolerance adjustment.

2. **Check numerical failures that the pinned public wrappers and NDEBUG hide.**

   **Location:** draft `:88–91`, `:140–156`; pinned `Directional/include/directional/polyvector_to_raw.h:108–189`, `:201–213`; `polyvector_field.h:266–290`; exploratory `build.sh:5–7`.

   **Problem:** the draft's call is the `CartesianField` overload of `polyvector_to_raw`. That overload discards the lower-level convergence result at line 211 and unconditionally returns `true` at line 213. Thus “a false return stops the case” does not check root convergence through the named API. A nonconverged but finite result can also pass the unit-length test because roots are normalised afterwards. Separately, `polyvector_field` returns `void`; its linear-solver success check is only an assertion at line 290, removed by this build. Cycle integrality and seamlessness do not establish that the intended field-design system was solved correctly.

   **Concrete fix:** specify a driver adapter that calls the matrix/root overload and propagates its real boolean, or an equivalent local wrapper that preserves that result. Check conversion before using its output. Restore an explicit field-design solve check, for example a finite, scaled residual of `pvData.totalLhs * reducedDofs - totalRhs`, with the residual formula and tolerance fixed before running. Require actual integration/mesher return values to be checked too. Record these results and stop the case on failure. Add regressions for a failed root conversion and a failed field solve that would otherwise produce finite normalised vectors. Keep the pinned clone clean; this can be done in driver/harness code. `build.sh`'s comment should describe these checks as required future driver work until they exist.

3. **Name the real P1c validity gates and freeze coverage sampling numerically.**

   **Location:** draft `:274–291`; `Cobra/scripts/increment10c_p1c.py:169–188`, `:206–245`; `Cobra/scripts/increment10b_p1b.py:145–149`; `Cobra/src/facade_copilot/coverage.py:277–283`.

   **Problem:** P1c has no “diagonal check” gate meaning “valid, not folded.” It uses `shape_state` for validity, fresh rows for qualification, and an independent geometry judge for its original gates. `diagonal_distance` and its validity mask are diagnostics; even a discrepancy is disclosed rather than rejected. The draft introduces this nonexistent gate without saying which function or threshold to implement.

   Coverage also leaves two materially different readings: “sampling step = median panel edge / 8” could be the first level, or P1c's final level. P1c sets `h` from unique seed edges and calls refinement at `4h, 2h, h`; starting three levels at `h` instead ends at `h/4`. Seed versus final edges and edge multiplicity are not fixed in the new text. Those choices change the sampled gate and runtime.

   **Concrete fix:** explicitly reuse P1c's geometry gates on the actual quad array, including `shape_state` against seed-derived normals and the declared strict panel/fairness/departure limits, with solver qualification checked separately through fresh rows. Keep the diagonal measure diagnostic as in P1c, or define any intended new gate and its numerical threshold now. Define `h` from the unique edges of the cleaned projected seed panels, before the coverage adapter splits quads, and list the exact three sample spacings and which level decides acceptance. To match P1c, use `[4h, 2h, h]` with `h=median_edge/8`. Explicitly define reach from the cleaned original panel edges, before adapter diagonals, including whether it is evaluated on the seed or final geometry. Require verification to recompute these values and gate decisions.

4. **Make the saved evidence prove the stiffening rule and the frozen experiment.**

   **Location:** draft `:180–189`, `:258–265`, `:303–321`.

   **Problem:** the evidence list requires every round's weights and score, but only “the parametrisation's corner values.” It does not clearly require the functions for every attempted round. The verifier recomputes fold/seam/cycle measures, but is not required to check weight transitions or that the retained round was the first fold-free round. Scores alone cannot reconstruct the affected triangles and their vertex neighbours. A changed weight vector or skipped earlier success could therefore satisfy the stated final checks.

   Likewise, regenerating field constraints does not check that the saved raw field, matching and integration inputs are the products of the stated calculation. Per-case plan/source/program digests, without required comparison against the frozen plan and preserved source identity, do not close that gap. The new text no longer expressly requires the cut triangulation/maps and per-stage command/return logs needed to connect these records.

   **Concrete fix:** require every attempted round's corner functions and original/cut face maps, integration return/log, weights and timing. The verifier must recompute each round's affected set, require unit weights at round 0, check exactly the union-and-cap update, contiguous rounds, and termination at the first fold-free round or the declared terminal failure. Bind the retained functions and compressed mesher inputs to that round. Validate field-production evidence using the numerical checks in change 2, recompute matching from the saved raw field, and check that this same field feeds every round. Preserve the reviewed source/configuration bytes or an accessible immutable revision, in addition to digests; compare the complete case matrix and settings against frozen expectations. Reconcile stage outcomes, skips and charges with the ledger. Require focused tests that alter weights, omit a round, select a later round, substitute field/matching/configuration, or contradict a stage status after refreshing hashes. These are consistency checks on the writer's output, not a request for signatures or protection against wholesale deliberate rewriting.

### Non-blocking points and confirmed facts

- **No impossible future K case is established by this review.** T1–T5's supplied parameter grids independently measure flat to about `2.6e-16`–`1.7e-15`; this does not certify future extracted connections or locks. The new distinction between a gated pipeline result and reported solves is appropriate. Soft field design can change the supplied net directions, so it also provides no extracted feasibility proof. Keep a failed K pipeline as an honest negative result, without tuning or replacing cases. The roof may fail without invalidating a correctly conducted experiment.
- **The frozen solver setup is now executable.** The signature has no external reference-normal parameter, as the draft now recognises. Its configuration uses the same P1c overrides and inherited defaults, with blocking off and `accept=None`. The solver SHA-256 is `2487d1cf7f47aa36668f8402e015333ac477720b935c07aebf90329fb4077555`, matching P1c review 2. Closed chains can be represented through the existing polyline input by explicitly encoding both closing triples; no solver change is needed.
- **The new fold rule closes the earlier cancellation defect.** Small formula checks give one folded triangle for `[1,-1]`, two for a global negative orientation, and two zero-area triangles for `[0,0]`. Reversed output is now deliberately rejected against the fixed CCW field convention. There is no zero orientation multiplier. Empty or invalid-sized arrays must fail before computing the median, as required by the draft's shape check/tests.
- **Build and licences:** the clone is at the exact declared commit and has empty short status. `sh -n build.sh` passes. The script contains no clone/download operation, checks the pin/clean state, uses the declared flags and records compiler/binary identities. I did not execute it. The examined Directional and copied libhedra headers are MPL-2.0; bundled Eigen's `COPYING.README` describes MPL-2.0 plus compatible third-party notices; the installed GMP/GMPXX headers offer LGPL-3.0-or-later or GPL-2.0-or-later. Keep those bundled notices with the inventory rather than describing every Eigen file as solely MPL. No GPL-only dependency was found in the scoped build. The older injectivity code and its absent `localInjectivity` API/dependencies are accurately described and excluded. No legal or shipping approval is implied.
- **Timing:** clarify that the 660 s allowance is elapsed parent/process overhead accounting, if that is intended, while the solve is terminated at 600 s. It must not become an optional extra 60 s of solver work. This is consistent with the existing P1c distinction and is not a separate blocker.
- **Units:** the declared contract is metres. `NurbsReference.from_3dm` preserves stored coordinates; existing `roof_projectors` explicitly converts metre queries to millimetres and answers back to metres. Use that established adapter, or scale the reference once consistently. No private file was opened to check this.
- **Private data:** separate local-only roof evidence folders are explicit. Ignore rules cover `tests/rhino/BaseSrf.3dm`, tools and prospective roof outputs. All roof-derived triangulations, fields, functions, geometry, input digests and logs must remain in the local roof evidence; public-control evidence and the report must not copy them. The review used no private input or roof-derived numerical record. No network, upload, build, installation, commit or repository edit occurred.

### Commands run

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. Repeated read-only inspections are grouped below; file writes were confined to `/private/tmp`.

Context and state: `pwd`; `rg --files` for the requested rules/specification/build files; `cat AGENTS.md Cobra/AGENTS.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md .agents/RUN_PLAN.md`; `cat`/`head` of `.agents/maxwell-cai-handoff.md`; `tail -n 300 .agents/review-log.md`; targeted `sed -n` extraction of readiness review 1 including R11; `wc -l` and `nl -ba` of the complete draft; `head`/`sed` of `Cobra/ARCHITECTURE.md` and `Cobra/TASKS.md`; `git status --short`; `git diff --stat`; `git diff -- Cobra/scripts/exploratory/p5a/build.sh` (the directory is untracked, so its contents were read directly).

Code/source inspection used `nl -ba`, `cat`, `sed -n`, `head` and focused `rg -n` searches on:

```text
Cobra/src/facade_copilot/planarize/constrained.py
Cobra/src/facade_copilot/planarize/tang_hybrid.py
Cobra/src/facade_copilot/test_surfaces.py
Cobra/src/facade_copilot/planarity.py
Cobra/src/facade_copilot/coverage.py
Cobra/src/facade_copilot/explore/reference.py
Cobra/scripts/increment07_tang_hybrid.py
Cobra/scripts/increment09_preflight.py
Cobra/scripts/increment10_comparison.py
Cobra/scripts/increment10b_p1b.py
Cobra/scripts/increment10c_p1c.py
Cobra/scripts/exploratory/p5a/{build.sh,design_field.cpp,field_to_mesh.cpp,polygonal_write_OFF.h}
Cobra/runs/_tools/Directional/include/directional/{PolyVectorData.h,polyvector_field.h,polyvector_to_raw.h,principal_matching.h,effort_to_indices.h,dual_cycles.h,PCFaceTangentBundle.h,setup_integration.h,integrate.h,setup_mesher.h,mesher.h,NFunctionMesher.h}
Cobra/runs/_tools/Directional/include/directional/Deprecated/iterative_rounding.h
Cobra/runs/_tools/Directional/external/eigen/COPYING.README
Cobra/runs/_tools/Directional/external/eigen/Eigen/{OrderingMethods,SparseLU,src/OrderingMethods/*}
/usr/local/include/gmp.h
/usr/local/include/gmpxx.h
```

`rg --files --hidden --no-ignore` located Eigen's bundled licence files. A search for a local `coverage_refinement` definition in `increment09_preflight.py` found none; it is imported from `coverage.py`, which was then read. No conclusion relies on a missing definition.

Exact identity/build-syntax/privacy checks:

```sh
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
git -C Cobra/runs/_tools/Directional show -s --format='%H %cs %s' HEAD
sh -n Cobra/scripts/exploratory/p5a/build.sh
git check-ignore Cobra/tests/rhino/BaseSrf.3dm Cobra/runs/increment12_p5a_roof_20261029/final.obj Cobra/runs/_tools/Directional
shasum -a 256 Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md Cobra/scripts/exploratory/p5a/build.sh Cobra/src/facade_copilot/planarize/constrained.py
```

Small check script, written with a quoted here-document under `/private/tmp`:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_readiness_probe_2.py > /private/tmp/cobra_p5a_readiness_probe_2.log
cat /private/tmp/cobra_p5a_readiness_probe_2.log
shasum -a 256 /private/tmp/cobra_p5a_readiness_probe_2.py /private/tmp/cobra_p5a_readiness_probe_2.log
```

The initial invocation reached its assertions but failed while serialising a NumPy boolean to JSON and emitted a NumPy 2D-cross-product deprecation warning. I corrected only the scratch script using the same absolute interpreter through a standard-input Python command, then reran it successfully: exit 0, no warning. The final script checks the public known grids/limits, solver signature/defaults, the T3 chord calculation and fold formulas; it calls no solver or external program.

- Probe SHA-256: `ec6880b95c9fedfe9bdbb344d5fa6e9b85f2ff0698e80b83824dd40c0f75a94e`.
- Probe log SHA-256: `569842a4377769016c3a3e8fb1483245b7a8ee2f983155d93c4b5825cb107c07`.
- Reviewed draft SHA-256: `c25fb74f245f622c2ab2a8a01f2471c0600389b51904c34c851ed04bc5f75bb2`.
- Reviewed build script SHA-256: `ccd12f14ede717b44044a1dc3e8120825d79b2662aecc1c505fdfa941add04dd`.

The final repository status listing matches the initial listing. This verdict was written with a quoted here-document to `/private/tmp/cobra_p5a_readiness_review_2.md`, followed by read-only heading/content checks. The repository review log is untouched. The canonical suite and historical folder verifiers remain future implementation/run checks, not checks claimed in this readiness review.

## 2026-10-29 — Increment 12 / P5a readiness review 3

**NOT READY**

Draft 5 resolves review 2's first three changes and most of its fourth. Two links in the saved numerical evidence remain unspecified. They affect whether the stated verifier can detect a substituted field or mesher input, rather than presentation. No change to the experiment's scientific gates is requested.

| Review 2 required change | Resolved? | Assessment of the main text |
|---|---|---|
| 1. Boundary identity and constrained intervals | Yes | Steps 4–5 assign roles against the unprojected boundary chords, place side vertices on their original sides, retain corners, reject ambiguous assignments, and use intervals between fixed vertices. Replay and a T3 chord regression are required. |
| 2. Hidden numerical failures | Yes, for execution | The matrix root overload propagates its real result; roots are checked before normalisation. The field-system residual and tolerance are fixed. Integration and mesher returns are checked. The build comment correctly calls these future driver work. Rechecking the field calculation from evidence still needs required change 1 below. |
| 3. Actual P1c gates and coverage sampling | Yes | Fresh solver rows and `shape_state` replace the invented diagonal gate. Unique starting panel edges define h; levels are explicitly 4h, 2h, h, with h deciding. Reach uses final original panel edges, excluding adapter diagonals. |
| 4. Stiffening history and frozen-experiment evidence | Partly | Every round's functions, weights, return/log and timing are required. Weight transitions, contiguous rounds, first-success stopping, source/settings and ledger reconciliation are checked. The field-production and actual mesher-input links below remain open. |

This is a Class B specification review, not an implementation or results checkpoint. The explicit current request governs over the handoff's historical October 24 checkpoint. I inspected local source and ran only syntax, identity and small public-surface/algebra checks. I did not run a solver, field design, integration, mesher, build, suite or historical evidence verifier, or open the private roof or its numerical outputs.

### Required changes

1. **Make field-production checks recomputable from the saved evidence.**

   **Location:** `Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md:145–161`, `:379–381`, `:398–402`, `:419–427`; pinned `polyvector_field.h:275–304`, `polyvector_to_raw.h:138–187`.

   **Problem:** the execution rule now correctly checks `totalLhs`, `reducedDofs` and `totalRhs`, then converts polynomial coefficients to roots before normalising them. The evidence rule saves the resulting residual, root-result flag and normalised raw field, but does not require the solved coefficients/unknowns or the unnormalised roots. The verifier says those checks pass without specifying a reconstruction of these missing inputs. A saved scalar residual and success flag cannot independently establish that the saved raw field came from the specified constrained field solve.

   Normalisation loses information: roots `[2, 3i, −2, −3i]` have polynomial `z^4 + 5z^2 − 36`, while their unit roots have polynomial `z^4 − 1`. The raw field alone cannot reproduce the original polynomial/root check. Recomputing matching validates the supplied raw field's matching, not its relationship to the frozen constraints. A common intrinsic rotation of every face's raw vectors also preserves the ratios used by `principal_matching`, so matching is not a unique check of that relationship. The blanket requirement to reject a substituted field is therefore stronger than the specified evidence/checks support.

   **Concrete fix:** require saved `reducedDofs`, the resulting PolyVector coefficients and unnormalised roots. In `--verify`, rebuild the field operators from the regenerated triangulation, constraints and frozen settings; recompute the declared scaled residual; reconstruct the coefficients through `reducMat * reducedDofs + reducRhs`; and check that the saved roots belong to those coefficients and that their prescribed normalisation/order gives the saved raw field. Fix numerical comparison rules before any official run. Alternatively, explicitly require deterministic replay of field design and conversion against saved outputs, with its comparison rules fixed now. Extend the refreshed-hash substitution regression to change the raw directions while retaining a passing scalar residual/root flag and consistent matching. Keep this in the drivers/harness, leaving the clone clean.

2. **Record and bind the input that the pinned mesher actually consumes.**

   **Location:** draft `:176–179`, `:210–212`, `:382–388`, `:403–413`; pinned `setup_mesher.h:27–40`, `:53–106`; `integrate.h:335–350`; `NFunctionMesher.h:607–657`.

   **Problem:** the evidence calls the mesher's input “the kept round's functions”, and verification compares that input to the last round's per-corner functions. That is not the pinned API's input. `setup_mesher` copies `intData.nVertexFunction`, builds floating and integer transformation matrices, and copies integer-variable IDs and the cut mesh. `NFunctionMesher::init` quantises that compressed vector and applies the integer matrix to construct the functions used for extraction. Saving and comparing only the exposed per-corner functions does not bind these separate values to the fold-checked round. A stale `nVertexFunction` or transformation from another round could reach meshing while the stated function comparisons still pass.

   **Concrete fix:** explicitly save the retained round's compressed vector and the complete `MesherData` numerical input, including both transformation matrices, integer IDs, cut vertices/faces and the effective quantisation setting. Require the verifier to reconstruct `setup_mesher` from the retained integration state, compare its actual inputs, and expand the compressed vector through the retained maps to reproduce the checked corner functions before quantisation. Bind the launched mesher to this saved input. Freeze comparison tolerances before running. Add a refreshed-hash regression that substitutes the compressed vector or a map while keeping the fold-checked corner functions unchanged. This restores review 2's explicit request to bind the compressed mesher inputs to the retained round; it does not require a new meshing route.

### Non-blocking points and confirmed checks

- **Review 1 R1–R11:** R1–R9 and R11 remain resolved at specification level. R10 remains partly unresolved for the two evidence links above. R1's known-net/unknown-extracted-feasibility distinction, R2's single route, R3's solver handoff, R4's cleanup and boundary contract, R5's fixed-orientation/disjoint fold counts, R6's fixed inputs and explicit numerical execution checks, R7's mixed-face judging, R8's scoped tools/licences, R9's budgets/no-retry rules and R11's qualified historical claims are retained in the main text. The answer tables were not treated as evidence of resolution.
- **Frozen solver/P1c:** the signature accepts the specified surface/outline callbacks, fixed/sliding IDs, chains and `accept=None`; it has no external reference-normal argument. Seed-derived `Problem.nref`, fresh-target replay and the stated configuration overrides/defaults match P1c. All fixed vertices are checked after export. The solver digest remains `2487d1cf7f47aa36668f8402e015333ac477720b935c07aebf90329fb4077555`. P1c's diagonal distance is correctly diagnostic. The 600 s solver cap is distinguished from 660 s parent overhead allowance.
- **Gates and feasibility:** limits, fold/seam tests, splitting, sampling, stage slots, the twelve cases and first-fold-free stopping are fixed before runs; tuning and retries are excluded. The solve is reported with unknown feasibility, so exact flatness is not an impossible promised solve exit. Independent checks give T1–T5 known-grid flatness maxima of approximately `2.6e-16` to `1.7e-15`; T6 is about `0.0249031` and correctly has no known answer. These are facts about the supplied grids, not feasibility proofs for extracted meshes. I established no unavoidable failure of all five gated K pipeline cases by construction.
- **Corner-preservation risk, not an additional blocker:** the library does not generally promise to retain all input corners. `NFunctionMesher::simplify_mesh` removes some degree-two vertices and ear faces (`:500–549`, `:567–579`). The specified jittered T2 triangulation has two incident triangles at each domain corner, unlike T1/T3's one. Whether an extracted corner survives can also depend on isolines. The frozen `NO_CORNER` rejection can therefore be a real negative pipeline result; this inspection does not prove it unavoidable. Do not add outcome-driven corner insertion or relax the tolerance after seeing it.
- **Directional/build/licences:** the clone is clean at `25738730958f0bfa68289ae628a5cd3c4b719d61`, dated 2026-07-01. Source supports the stated unit-weight greedy rounding and exclusion of the obsolete injectivity route. The lower-level root API and field-data members named in draft 5 exist. `sh -n build.sh` passes; the script requires the clean pin, uses the declared flags, records identities and contains no download. Inspected Directional/libhedra headers use MPL-2.0; Eigen's bundled notices include compatible third-party terms; GMP/GMPXX headers offer LGPL-3.0-or-later or GPL-2.0-or-later. No scoped GPL-only dependency was identified. This is no shipping/legal approval.
- **Units and privacy:** the public surfaces are in metres; `roof_projectors` explicitly converts metre queries to millimetres and answers back to metres. The new sampled side polylines are in millimetres with the established callback conversion. The separate local-only roof folder rule covers the roof and every derived input, field, function, geometry, digest and log. Ignore checks cover the private source, tools and prospective roof output. Nothing from the private roof was read, uploaded, published or written into this review.

### Commands run

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. Repeated read-only inspections are grouped here. The only writes were the probe, its log and this verdict under `/private/tmp`.

Context/state commands: `pwd`; `rg --files` for the requested rules, specification, source and build files; `cat AGENTS.md Cobra/AGENTS.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md .agents/RUN_PLAN.md .agents/maxwell-cai-handoff.md`; `tail -n 500 .agents/review-log.md`; focused `rg -n` and `sed -n` extraction of both previous readiness verdicts, including every R1–R11 item; `head` of `Cobra/ARCHITECTURE.md` and `Cobra/TASKS.md`; `wc -l`; `git status --short`; `git diff --stat`.

Full draft/build/driver reads and focused `nl -ba`, `sed -n`, `rg -n` and `cat` inspections covered:

```text
Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
Cobra/scripts/exploratory/p5a/{build.sh,design_field.cpp,field_to_mesh.cpp,polygonal_write_OFF.h}
Cobra/src/facade_copilot/{test_surfaces.py,coverage.py,planarize/constrained.py}
Cobra/scripts/{increment07_tang_hybrid.py,increment10_comparison.py,increment10b_p1b.py,increment10c_p1c.py}
Cobra/runs/_tools/Directional/include/directional/{PolyVectorData.h,CartesianField.h,polyvector_field.h,polyvector_to_raw.h,principal_matching.h,effort_to_indices.h,integrate.h,setup_integration.h,setup_mesher.h,mesher.h,NFunctionMesher.h,dcel.h}
Cobra/runs/_tools/Directional/include/directional/Deprecated/iterative_rounding.h
Cobra/runs/_tools/Directional/external/eigen/COPYING.README
/usr/local/include/{gmp.h,gmpxx.h}
```

A search also named nonexistent `FunctionDCEL.h`; `FunctionDCEL` was then located as the typedef in `NFunctionMesher.h` and its implementation read in `dcel.h`. A search for `roof_projectors` in `increment10_comparison.py` found no definition; the actual definition in `increment07_tang_hybrid.py` was read. No conclusion relies on either unsuccessful lookup.

```sh
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
git -C Cobra/runs/_tools/Directional show -s --format='%H %cs %s' HEAD
sh -n Cobra/scripts/exploratory/p5a/build.sh
git check-ignore Cobra/tests/rhino/BaseSrf.3dm Cobra/runs/increment12_p5a_roof_20261029/final.obj Cobra/runs/_tools/Directional
shasum -a 256 Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md Cobra/scripts/exploratory/p5a/build.sh Cobra/src/facade_copilot/planarize/constrained.py
rg --files --hidden --no-ignore Cobra/runs/_tools/Directional | rg '/(LICENSE[^/]*|COPYING[^/]*)$' | head -n 25
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_readiness_probe_3.py > /private/tmp/cobra_p5a_readiness_probe_3.log
cat /private/tmp/cobra_p5a_readiness_probe_3.log
shasum -a 256 /private/tmp/cobra_p5a_readiness_probe_3.py /private/tmp/cobra_p5a_readiness_probe_3.log
```

The probe was written with a quoted here-document and passed, exit 0. It checks the solver signature, public known grids/limits/target lengths, specified triangulation counts/jitter and corner incidence, and loss of polynomial information on root normalisation. It calls no solver or external program.

- Draft SHA-256: `af7f81c0dfd848081f3536f409b6757378b81a31246308abc92c4bd0987df7b4`.
- Build-script SHA-256: `dc227977acb7d04e2c53782dc12acbf5c35a9d6fd827d7f190e70aa75ab67558`.
- Probe SHA-256: `44dd92108786d2dca4e9dd2513627ca5829464f2097d86ed678309f2adcfd630`.
- Probe-log SHA-256: `120ecdd20d5452d12d93fd4cbe5f8e6eda76abdc9200d2dbc1e60cfb49c66405`.

This verdict was written with a quoted here-document to `/private/tmp/cobra_p5a_readiness_review_3.md`, then checked with read-only `head`, `wc`, `rg`, `shasum` and a final `git status --short`. No repository file was edited, staged or committed. No network, dependency installation or build occurred. The repository review log remains untouched.

## 2026-10-30 — Increment 12 / P5a readiness review 4

**READY**

Draft 6 resolves review 3's two required changes in the main text. Within this narrow confirmation review, I found no new defect in those additions that permits tuning, makes the result wrong, or prevents verification. This is readiness for implementation of the Class B specification, not an implementation or results checkpoint. Earlier resolved points were not reopened.

Reviewed draft SHA-256: `9684a65ac3b9d32cb1ded8e4fa7e36a007f3a6cdd35197d5abc5b2d27943d08c`.

### Review 3's two changes

1. **Field production recomputable from saved evidence — RESOLVED.**

   **Main text:** `Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md:381–385`, `:408–417`, `:433–438`, `:451–456`.

   The evidence now includes `reducedDofs`, the reconstructed coefficients and the unnormalised roots. Verification rebuilds the triangulation and constraints, re-runs field design and root conversion with the frozen settings, compares all those outputs, recomputes the residual, and checks that normalising and ordering the saved roots gives the saved raw field. This adopts review 3's explicit replay alternative; a saved residual and success flag no longer stand in for the calculation. The rotated-field substitution regression is required even when the scalar checks and matching remain consistent.

   **Pinned source confirms this is achievable:** `PolyVectorData.h:45–56` exposes `reducMat`, `reducRhs`, `totalLhs`, `totalRhs` and `reducedDofs`. `polyvector_field.h:273–304` constructs the operators, solves, forms `reducMat * reducedDofs + reducRhs`, and lays out those coefficients by coefficient column. `CartesianField.h:58–74` exposes the real/imaginary storage and accepts complex intrinsic fields. The matrix overload in `polyvector_to_raw.h:108–189` accepts that storage, returns its actual success result, and supplies unnormalised roots with deterministic initialisation and ordering. The drivers can save and replay these values without editing the clone.

2. **Actual mesher input saved and bound to the kept round — RESOLVED.**

   **Main text:** draft `:390–398`, `:418–438`, `:451–458`.

   The draft now saves `intData.nVertexFunction` and the complete numerical `MesherData` input, including both maps, integer IDs, cut geometry and the effective conversion setting. Meshing must run directly on the kept round's integration state. Verification re-runs that round, compares its compressed vector and corner functions, reconstructs and compares `MesherData`, expands the saved vector through the saved maps to recover the fold-checked corners, and reproduces the mesher output. The substituted-vector/map regression keeps the old corner functions unchanged, directly covering review 3's failure case.

   **Pinned source confirms the link:** `IntegrationData` and its maps are declared in `setup_integration.h:27–67`; `setup_integration` produces the cut mesh and combed field (`:112–126`, `:628`). `integrate.h:335–350` derives the corner functions from the same `fullx` stored in `nVertexFunction`. `setup_mesher.h:28–40`, `:53–106` contains every named input and builds both maps from that integration state. For N = 4, it retains the first two rows of each four-function packet. Multiplying that map by the compressed vector and gathering through `cutF` therefore recovers the same two corner functions used by the fold check. `NFunctionMesher.h:607–657` consumes these inputs; `mesher.h:39–80` supplies the extraction call and result.

   **Frozen comparison rules:** draft `:433–438` fixes identical integer data and output connections, and a floating comparison of 1e-12 times each array's largest magnitude, with the same programs on the same machine. A larger discrepancy is a failure, with no permission to widen the tolerance. Replay checks saved outputs; it does not authorise a replacement experimental attempt or candidate selection.

### Required changes

None within the requested scope.

### Non-blocking points

- **Effective conversion setting:** `MesherData.exactResolution` is unused by the pinned mesher. `mesher.h:47` calls `init()` with its default resolution of `1e7`, passing tolerance `1e-7` to the number constructor. Under the specified `USE_GMP_ENABLED` build, `exact_geometric_definitions.h:20–24` selects `ENumber_GMP.h`, whose constructor (`:75`) ignores that tolerance and converts the double directly to a rational value. Integer IDs are explicitly rounded in `NFunctionMesher.h:626–628`. Thus review 3's general description of quantisation needs this qualification. Record the actual path and defaults rather than treating `exactResolution` as an effective control. This does not block readiness: the draft requires the effective setting, freezes the source/build route, saves the consumed inputs and requires mesher replay.
- **Execution remains to be demonstrated.** Source inspection establishes that the named APIs and data are available and the specified replay can be implemented. The scratch check confirmed the N = 4 map/corner relationship, coefficient/root relationship and example substitutions; it did not execute Directional. The actual replay, substitution regressions and existing exit checks remain implementation deliverables. No field solve, integration, mesher, build, suite or private roof data was run or opened during this review.

### Commands run

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. Repeated read-only inspections are grouped below. Writes were confined to `/private/tmp`; no repository edits, commits, installations, builds or network access occurred.

Context and identity:

```sh
pwd
rg --files -g 'AGENTS.md' -g 'IMPLEMENTER_REVIEWER_PROTOCOL.md' -g 'ARCHITECTURE.md' -g 'TASKS.md' -g 'INCREMENT_12_P5A_FIELD_TO_MESH.md' -g 'review-log.md' -g 'maxwell-cai-handoff.md' -g '!Cobra/runs/_tools/**' -g '!.git/**' -g '!.venv/**' -g '!node_modules/**' . .agents
cat AGENTS.md Cobra/AGENTS.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
tail -n 300 .agents/review-log.md
rg -n '^## 2026-10-29 — Increment 12 / P5a readiness review 3' .agents/review-log.md
sed -n '3591,$p' .agents/review-log.md
sed -n '3591,3675p' .agents/review-log.md
cat .agents/maxwell-cai-handoff.md
head -n 75 .agents/maxwell-cai-handoff.md
git status --short
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
shasum -a 256 Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
```

The clone is clean at `25738730958f0bfa68289ae628a5cd3c4b719d61`. A recursive `rg --files --hidden --no-ignore ... -g AGENTS.md` found no additional rules in the clone.

Full draft inspection used `nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md`, followed by focused `sed -n '330,570p'` and `sed -n '295,330p'` reads. Source inspection used `nl -ba` with focused `sed -n` ranges and `rg -n` searches for members, replay calls, randomness and resolution handling on:

```text
Cobra/runs/_tools/Directional/include/directional/
  PolyVectorData.h
  CartesianField.h
  polyvector_field.h
  polyvector_to_raw.h
  setup_integration.h
  integrate.h
  setup_mesher.h
  mesher.h
  NFunctionMesher.h
  exact_geometric_definitions.h
  ENumber_GMP.h
  ENumber_internal.h
  generate_mesh.h
Cobra/scripts/exploratory/p5a/
  build.sh
  design_field.cpp
  field_to_mesh.cpp
```

Lookups also named nonexistent `MesherData.h`, `IntegrationData.h` and `ENumber.h`. Their actual definitions were read in `setup_mesher.h`, `setup_integration.h` and `ENumber_GMP.h`/`ENumber_internal.h`. No conclusion relies on those failed lookups. The build script was read, never executed.

Scratch verification:

```sh
git status --short > /private/tmp/cobra_p5a_review4_status_before.txt
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_readiness_probe_4.py > /private/tmp/cobra_p5a_readiness_probe_4.log
cat /private/tmp/cobra_p5a_readiness_probe_4.log
shasum -a 256 /private/tmp/cobra_p5a_readiness_probe_4.py /private/tmp/cobra_p5a_readiness_probe_4.log
git status --short > /private/tmp/cobra_p5a_review4_status_after.txt
cmp /private/tmp/cobra_p5a_review4_status_before.txt /private/tmp/cobra_p5a_review4_status_after.txt
```

The probe was written with a quoted here-document. Its first run failed because my second synthetic polynomial fixture had an incorrect coefficient. A standard-input invocation of the same absolute Python interpreter corrected only that scratch fixture; the rerun passed, exit 0, with corner-expansion maximum error 0. The checks used synthetic arrays and source text only. Repository status comparison passed; the clone remained clean.

- Final probe SHA-256: `420648c597600a69cc231e805dbdb9b8dae3c62386602f94fe1823f70c2109fa`.
- Final probe-log SHA-256: `b11a9ac63b83d9367dbf31a072c41fa2d70b7e82bc8de4ac72f2044f10074b90`.

This verdict was written with a quoted here-document to `/private/tmp/cobra_p5a_readiness_review_4.md` and checked with the absolute Python interpreter for its heading, verdict, required sections and prohibited wording, followed by digest and repository-status checks. `.agents/review-log.md` was left untouched.

## 2026-10-30 — Increment 12 / P5a Amendment 1 review

**ACCEPTED**

The amendment corrects the direction-to-gradient handoff. Its formula and implementation preserve the orientation required by the frozen fold rule. I found no amendment-specific change needed to the earlier gates and no new choice that permits outcome-driven tuning. This accepts this narrow correction; it does not certify the unfinished harness or any planned result.

I read the root/Cobra working rules and readiness review 4 (READY), the amendment and its surrounding field, integration and evidence rules, the complete `design_field.cpp`, and the relevant pinned integration, matching and meshing code. The clone is clean at `25738730958f0bfa68289ae628a5cd3c4b719d61`. All numerical checks used my own flat synthetic mesh under `/private/tmp`. No planned case, private data, build, installation, network operation or repository edit was used.

### (1) Does `integrate` interpret raw vectors as gradients?

**Yes, as target gradients.** In pinned `include/directional/integrate.h:78–81`, the unknown difference is `f(vertex_next) − f(vertex)`, and its target is `raw_vector · edge_vector / paramLength`. Lines 184–186 and 234–236 form the weighted least-squares equations for those differences. There is no quarter turn in this calculation. Lines 53–64 apply a common positive scale, which does not change the direction. `mesher.h:31` describes extraction from integer isolines: along an isoline the function is constant, so its tangent is perpendicular to its gradient.

Consequently, directly passing a pair at 0° and 60° targets panel lines at 90° and 150°. My independent 60-triangle synthetic-plane run with the existing binary reproduced this, with maximum interior-edge angular error below `9e-14` degrees. Both function-area signs were positive; a fold gate alone would not detect this directional mistake.

The word “makes” is shorthand: incompatible spatially varying targets and integer/seam constraints are fitted approximately. The amendment fixes what the integration targets; it does not guarantee exact alignment everywhere after integration.

### (2) Is the dual formula, ordering and sign correct?

**Yes.** Let `J` mean a +90° turn in the oriented face plane, and let the unit input pair be `a, b`, with `s = det(a,b) > 0`. The amendment supplies

```text
g0 = −J b
g1 =  J a
```

Then `g0·b = 0`, `g1·a = 0`, and `det(g0,g1) = s > 0`. The first function's isolines follow `b`; the second's follow `a`. The two panel families therefore follow the designed pair. With both gradients scaled by `1/t`, their ideal function-map determinant is `s/t²`, positive. The fixed positive-area fold convention remains correct.

Both gradients remain unit length. Their angular separation is `π − angle(a,b)`, strictly between 0 and π. Thus `(g0,g1,−g0,−g1)` remains anticlockwise and sign-symmetric. If `b = J a`, then `g0 = a` and `g1 = b`: a perpendicular pair returns exactly the same ordered vectors.

`design_field.cpp:62–78` implements precisely this operation after the prescribed root checks and normalisation. Multiplication by the complex number `i` is +90° because Directional's face basis is oriented with the triangle normal (`TriMesh.h:189–197`). The result is passed to `set_intrinsic_field`, with no extra sorting or sign choice.

Independent algebra checks passed for 91 pairs, including acute, obtuse, nearly parallel and perpendicular pairs, across several rotations. They checked orthogonality to the opposite direction, unit length, positive determinant, sign symmetry, perpendicular identity and compatibility with all four cyclic relabellings. Reconstructing the built driver's raw vectors from its saved roots and the triangle frames differed by at most `3.34e-16`.

### (3) Effects on the remaining plan and verification

**No unstated change to a rule or required evidence link was found. Numerical outcomes can change.**

- **K, C and B:** the constraints, weights and PolyVector solve remain unchanged; the conversion acts on their resulting unit roots. It applies to every non-perpendicular output, not just T1/T2 K. Analytic principal directions are perpendicular in their true tangent plane, but projection into a triangle plane and field fitting need not preserve that. B's individual tangent/perpendicular constraints also do not force every fitted output pair to be perpendicular. These effects are covered by the amendment's “any non-perpendicular result” statement. An exactly perpendicular output is unchanged.
- **Fold counts and stiffening:** the formula preserves the target pair's determinant and requires no sign multiplier or gate change. It can change the fitted functions, actual fold counts, affected-edge sets, stopping round, extracted mesh and later solve. The unchanged items are the counting formula, thresholds, first-success rule and budget, not the measured results. Nothing permits keeping an earlier unconverted field or choosing between conversions after seeing outcomes.
- **Matching and seams:** the converted field is still an ordered four-vector field. The conversion commutes with face-frame rotations and cyclic relabellings, so it respects the same four quarter-turn transitions. Such transitions remain integer signed permutations of the first two functions; the integer-shift seam contract is unchanged. The product of the four unit vectors is also preserved, so the conversion introduces no inherent reversal of the phase used for principal effort/index calculation. Matching, cuts, indices and seam residuals must still be calculated and checked from the converted field as specified. The plane has no nontrivial seam; this conclusion about seams rests on algebra and source inspection, not a curved/seamed runtime test.
- **Replay:** the amended sentence explicitly binds the raw field to the saved roots through normalisation, order and dual conversion. The saved unknowns, coefficients and unnormalised roots still describe the original PolyVector calculation; replay must not try to make the dual vectors roots of that original polynomial. Existing raw-field, matching, per-round and mesher-input comparisons remain applicable. Two synthetic field-design runs produced all five field files byte for byte identically. This supports deterministic replay on this input; the complete harness and its substitution regressions remain implementation deliverables.

The corrected direct-field and actual field-driver runs both produced interior edges at 0°/60°, with maximum angular error below `1.85e-13` degrees, and zero folded/zero-area triangles. The direct-field mesh changed from 14 to 15 quads on this bounded plane. This illustrates a changed result under unchanged rules, not a new acceptance criterion.

### (4) Correction or change to the earlier gates?

**A correction, with the amendment retained in the frozen record.** The declared K/C/B inputs describe panel directions. Passing them directly as gradients violates that meaning on a sheared pair. The new deterministic conversion restores that meaning without changing the cases, constraints, objective weights, numerical tolerances, gates, budgets, statuses or retry policy. It needs neither a new route-selection decision nor relaxed gates.

Its mathematical justification and the independent synthetic check do not depend on a planned result. I have not independently established the historical assertion that no planned case had yet run; that is the supplied review boundary. Acceptance relies on that boundary. If planned outcomes had informed this amendment, the experiment's exposure history would need an explicit update rather than being described as unchanged.

### Required changes

None within the requested scope.

### Non-blocking points

- **Wording, plan step 2 and amendment / `design_field.cpp:68`:** “targets each function's gradient” would describe the least-squares behaviour more precisely than “makes each vector a function's gradient.” This does not change the conclusion.
- **Unit dual versus coordinate dual:** the reciprocal basis is `(g0/s, g1/s)`; the amendment correctly uses its unit directions. With unit gradients and length scale `t`, parallel isolines are separated normally by `t`, while ideal parallelogram edge lengths are `t/sin(theta)`. For 60°, that is about `1.155t`. The stated target edge length is therefore a scale, not an exact sheared-grid edge-length guarantee. Both the old and corrected uniform fields have this factor; it is not a new amendment defect or grounds to change limits.
- **Focused regression:** the promised plane regression should check panel-edge direction as well as fold freedom, and retain the perpendicular/order/sign checks. My scratch probe is independent review evidence, not a checked-in implementation test.
- Other settled readiness points were not reopened. The synthetic runs establish no planned case's feasibility or success.

### Commands run

All shell commands ran from `/Users/apple/Desktop/DEV/maxwell`; spawned numerical programs ran with their working directory inside the synthetic scratch folder. Repeated read-only inspections are grouped below. The initial broad read output was truncated, so the decisive sections were read again in focused commands.

```sh
pwd
git status --short
cat AGENTS.md Cobra/AGENTS.md
tail -n 270 .agents/review-log.md
cat .agents/maxwell-cai-handoff.md
head -n 40 .agents/maxwell-cai-handoff.md
cat Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md | head -n 100
sed -n '/^## 2026-10-.*Increment 12 \/ P5a readiness review 4/,$p' .agents/review-log.md
cat Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
git diff -- Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
rg --files Cobra/scripts/exploratory/p5a Cobra/runs/_tools/bin
nl -ba Cobra/scripts/exploratory/p5a/design_field.cpp
nl -ba Cobra/runs/_tools/Directional/include/directional/integrate.h
sed -n '95,225p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '375,475p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
nl -ba Cobra/scripts/exploratory/p5a/field_to_mesh.cpp | sed -n '1,260p'
sed -n '88,108p' Cobra/scripts/exploratory/p5a/field_to_mesh.cpp
```

Focused `rg -n`, `nl -ba`, `sed -n`, and `head` inspections also covered:

```text
plan and review log: amendment, directions, dual, K/C/B, fold, seam, replay, readiness review 4
pinned include/directional/principal_matching.h: 1–240
pinned include/directional/polyvector_to_raw.h: 105–195
pinned include/directional/CartesianField.h: 30–115
pinned include/directional/PCFaceTangentBundle.h and TriMesh.h: face basis and cross products
pinned include/directional/setup_mesher.h: 20–150
pinned include/directional/NFunctionMesher.h: isolines/functions/integer handling, 650–740
pinned include/directional/mesher.h: 30–85
pinned include/directional/polyvector_field.h: constraints, sign symmetry, wRoSy
pinned include/directional/integrate.h: 180–190, 230–240
```

```sh
diff -u Cobra/runs/_tools/Directional/include/directional/integrate.h Cobra/scripts/exploratory/p5a/integrate_weighted.h | head -n 80
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
cat Cobra/runs/_tools/bin/build_record.txt
shasum -a 256 Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md Cobra/scripts/exploratory/p5a/design_field.cpp Cobra/runs/_tools/bin/design_field Cobra/runs/_tools/bin/field_to_mesh
git status --short > /private/tmp/cobra_p5a_amendment1_status_before.txt
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_amendment1_probe.py > /private/tmp/cobra_p5a_amendment1_probe.log
cat /private/tmp/cobra_p5a_amendment1_probe.log
git status --short > /private/tmp/cobra_p5a_amendment1_status_after.txt
cmp /private/tmp/cobra_p5a_amendment1_status_before.txt /private/tmp/cobra_p5a_amendment1_status_after.txt
shasum -a 256 /private/tmp/cobra_p5a_amendment1_probe.py /private/tmp/cobra_p5a_amendment1_probe.log
```

The probe and this verdict were written using quoted here-documents under `/private/tmp`. The probe exited 0 on its first run; all five child commands exited 0. Exact child commands follow.

```sh
/Users/apple/Desktop/DEV/maxwell/Cobra/runs/_tools/bin/field_to_mesh /private/tmp/cobra_p5a_amendment1_3b22eu9a/plane.off /private/tmp/cobra_p5a_amendment1_3b22eu9a/directions.rawfield /private/tmp/cobra_p5a_amendment1_3b22eu9a/weights.txt 0.1685165581382384 /private/tmp/cobra_p5a_amendment1_3b22eu9a/directions
/Users/apple/Desktop/DEV/maxwell/Cobra/runs/_tools/bin/field_to_mesh /private/tmp/cobra_p5a_amendment1_3b22eu9a/plane.off /private/tmp/cobra_p5a_amendment1_3b22eu9a/dual.rawfield /private/tmp/cobra_p5a_amendment1_3b22eu9a/weights.txt 0.1685165581382384 /private/tmp/cobra_p5a_amendment1_3b22eu9a/dual
/Users/apple/Desktop/DEV/maxwell/Cobra/runs/_tools/bin/design_field /private/tmp/cobra_p5a_amendment1_3b22eu9a/plane.off /private/tmp/cobra_p5a_amendment1_3b22eu9a/constraints.txt 1 0 /private/tmp/cobra_p5a_amendment1_3b22eu9a/designed
/Users/apple/Desktop/DEV/maxwell/Cobra/runs/_tools/bin/field_to_mesh /private/tmp/cobra_p5a_amendment1_3b22eu9a/plane.off /private/tmp/cobra_p5a_amendment1_3b22eu9a/designed/raw.rawfield /private/tmp/cobra_p5a_amendment1_3b22eu9a/weights.txt 0.1685165581382384 /private/tmp/cobra_p5a_amendment1_3b22eu9a/designed_integration
/Users/apple/Desktop/DEV/maxwell/Cobra/runs/_tools/bin/design_field /private/tmp/cobra_p5a_amendment1_3b22eu9a/plane.off /private/tmp/cobra_p5a_amendment1_3b22eu9a/constraints.txt 1 0 /private/tmp/cobra_p5a_amendment1_3b22eu9a/designed_replay
```

Reviewed identities (SHA-256):

```text
plan:         20e9fc0f1cebb9825f9fdecdfdaa89f89c3b84e40cb1abb79e49c42e7fe90cf4
driver source:792d51b7e47aa52581b5ab4807e8f4c1d45a8470d7d23454aedf8f3617081681
design_field: d539d9be2ada08f939ea0ceeec4a986a02f6f2392a39c2df305fde76e3173c50
field_to_mesh:a106c6e0f19e9e5952150f7b6b38625cbc15d45c74a9014147b0ef5629137c13
probe:        e32aafaeed9b098212c4bcfbdb6007b54254acf9f622730af9409d6631ff2d65
probe log:    53c2d5b028958d739e0c9e62143c66c045a404169c94943a2c1aa478a73bcf04
```

The binary digests match the existing build record. That record does not itself bind a source digest to each binary; source inspection plus the synthetic output/formula comparison support this narrow implementation finding. No rebuild was attempted.

The before/after status comparison around the probe passed. The final status check additionally showed untracked `Cobra/src/facade_copilot/field_mesh.py`, which appeared during this review; I did not open or write it. Thus I do not claim that concurrent repository state stayed unchanged throughout. I made no repository edits, and `.agents/review-log.md` is untouched by this review. The pinned clone remained clean. Final read-only checks of this verdict used the absolute Python interpreter to check its heading, verdict, required sections and excluded wording, followed by `shasum -a 256` of the verdict and a final `git status --short` / clean-clone check. A final standard-input Python invocation updated only this status note in the temporary verdict and repeated the wording check.

## 2026-10-30 — Increment 12 / P5a Amendment 2 review

**NOT ACCEPTED**

Two narrow corrections are required: make the stated processing order agree with the code, and replace the unsupported claim of an exact undo of a library deletion with the guarantee the rule actually provides. The library defect is real, the shared-edge winding is correct, and a second candidate edge still causes rejection. I found no outcome-selection loop or numerical gate relaxation in this function.

This verdict covers Amendment 2, step 4's corner-restoration paragraph, and `restore_corners` with its immediate boundary helpers. It does not review the unfinished remainder of `field_mesh.py`, the harness, or any planned result. I read the root and Cobra rules, readiness review 4 and the Amendment 1 review. No planned case or roof data was opened or run. All checks used synthetic arrays under `/private/tmp`; no suite, build, install, network operation or repository edit occurred.

### (1) Pinned library's simplification

**The corner-loss mechanism is supported; the description is too specific.** The clean clone is at `25738730958f0bfa68289ae628a5cd3c4b719d61`.

In `Cobra/runs/_tools/Directional/include/directional/NFunctionMesher.h:500–549`, the comment really says “killing perfect ear faces (not doing corners atm)”. The code counts vertex valences, then deletes a face when fewer than three of its vertices have valence greater than two. It disconnects the surviving neighbouring faces and invalidates vertices with both incident face edges on the boundary. A corner ear with two attachment vertices can therefore disappear, leaving the claimed open edge.

There is no size, area, distance-to-corner or three-vertex test in this deletion rule. “Small triangle” can describe the reported observation; it is not the library's restriction. Lines 567–579 also remove eligible degree-two vertices and clean the mesh. `dcel.h:713–747` shows that edge unification removes a vertex and joins its two edges, rather than deleting a triangular face. The final output alone does not identify which simplification operation lost a corner.

`mesher.h:52–77` confirms that extraction runs before simplification and that the returned polygon mesh is the simplified result. Source inspection supports the reported explanation, but I did not independently reproduce the disclosed paraboloid run, its two lost corners, or its numerical results.

### (2) What is restored; exactness, winding, order and multiple candidates

**The addition is tightly bounded, but it is a boundary-pattern repair rather than a demonstrated exact inverse.**

`field_mesh.py:372–393` uses only the post-mesher positions, face incidence and tags. It adds a corner only for an original edge used by exactly one face, with two ordinary side-tagged endpoints whose distinct sides are the pair meeting at that missing corner. It adds at most four vertices and four triangles, at most one per corner. It leaves existing positions and faces unchanged. The new position is exactly `tri.V[tri.corners[c]]`, which is the domain corner under the step-1 contract.

**Winding passes.** If the surviving face uses the edge as `a → b`, the new face is `[b, a, new]`. Thus the two faces traverse their shared edge in opposite directions. This preserves local mesh orientation; it does not certify agreement with the surface normal, which remains subject to the existing face checks. My synthetic tests passed for both windings.

**The implementation is deterministic for identical numbered inputs, but does not follow the stated corner order.** `boundary_edges` returns lexicographically sorted unordered vertex pairs (`:362–369`). `restore_corners` loops over those edges first, then over corner IDs. The paragraph at plan `:245–246` instead says sides and corners are taken in order. One synthetic clipped square restored `[0, 1, 2, 3]`; renumbering the same geometry restored `[3, 0, 1, 2]`. This affects appended vertex IDs, face order and the returned restoration list. Repeating identical inputs gave identical results; applying restoration twice made no further additions.

**More than one candidate does not offer a successful choice.** The first edge in vertex-ID order gets the corner. Every other candidate for that same corner remains an open edge between different sides. Adding the first triangle cannot consume those other edges, because its other two edges use the newly created vertex. The subsequent boundary check rejects them. The two-candidate synthetic check raised `BoundaryError` as expected. Nevertheless, the text should explicitly state this rejection and freeze the processing order, rather than leave readers to infer it.

**The cause of the cut is not checked.** An arbitrary clipped polygon that never passed through Directional receives the same additions and passes `check_boundary`. This is a synthetic counterexample to a deletion-only guarantee, not evidence that Directional produced an invalid planned result. There is no deleted-face record or comparison establishing that the new triangle was a particular face removed by the library. On curved boundaries, missing intermediate vertices also prevent an assumption of exact geometric equality with a deleted polygon.

### (3) Failure visibility, tuning, gates and remaining stops

**No new tuning option is present in this function.** With frozen inputs and code it always applies the same rule; it does not inspect solver success, coverage or flatness to decide whether to restore. The saved raw mesher output, clean-up counts and clean-up replay required by the plan make the repair inspectable. These requirements remain implementation obligations, not verified harness behaviour.

The repair cannot rescue a prior `FIELD_ERROR`, index, integration, seam or fold failure, or a mesher failure: those stop before this stage. It cannot move existing vertices, change the field or choose another integration round. Existing topology checks, triangle area/orientation checks, intersection checks, coverage gates and quad/solver gates still apply to the resulting mesh. Their thresholds are unchanged. Restored triangles receive the existing triangle checks; they do not acquire the quad size, aspect or flatness gates.

However, “anything else” is too strong. Any missing corner with this endpoint pattern is filled, whatever caused the cut and however large the added triangle is. Boundary tags cannot distinguish an intended library ear deletion from some other extraction defect leaving the same pattern. A defect of that form may cease to be a corner failure; the later checks then judge the repaired mesh. This does not prove that a bad final mesh will pass those checks, but it prevents a claim that only a known library deletion can be repaired. Replay establishes repeatability, not the cause of a missing face.

The amendment changes which extracted meshes can proceed to the corner/boundary checks. That is an explicit change in clean-up policy, even though the check predicates, numerical limits, statuses and budgets remain the same.

The immediate helpers still stop as follows:

- **`NO_CORNER`:** after restoration, at least one corner tag is missing. Examples include a corner with no direct eligible edge, a boundary detour through an interior vertex, or a cut joining non-adjacent sides. The synthetic detour check raised `NoCorner`.
- **`BOUNDARY_ERROR`:** once all corner tags exist, a remaining open edge has endpoints with no common side. This includes extra candidates for an already restored corner, opposite-side edges and edges involving untagged interior vertices. Synthetic checks covered these cases. Existing corner tags also prevent restoration at that corner, leaving any cross-side edge for rejection.
- **Status precedence:** `check_boundary` tests missing corners before bad edges (`:398–403`). A mesh with both defects raises `NoCorner` first. Therefore a cut across more than one corner is rejected, but is not guaranteed to receive `BOUNDARY_ERROR` specifically. Duplicate corner hits and ambiguous side tags are rejected earlier by `tag_boundary`.

The dry run's disclosure is useful and includes exposure to a solved flatness result, not just inspection of an ear. I cannot establish the historical claim that no planned case ran. Taking that stated boundary as supplied, this is a prospective amendment informed by a disclosed development run, rather than evidence of tuning to a planned outcome. The earlier historical exposures remain as already recorded; I have not reopened them.

### (4) Code versus text

The eligibility pattern, one new corner per corner ID, exact corner coordinates and reversed shared-edge winding match step 4. Two points do not:

1. The written side/corner order is not the edge-first vertex-ID order used by the code.
2. Neither the code nor its inputs establish the amendment's assertion that it puts back only the particular triangle the library removed. The actual guarantee is a fixed response to a boundary pattern.

The promised restoration counts, focused regression and `--verify` integration cannot be certified from this function alone. They belong to the later implementation review.

### Required changes

1. **Plan step 4, `Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md:242–250`; `field_mesh.py:382–392` — freeze one matching order and the ambiguous-edge rule.** A concrete fix preserving the stated corner order is to inspect the original boundary edges for corners 0, 1, 2, 3 in that order. For each missing corner, restore only if exactly one edge qualifies; reject multiple candidates with `BOUNDARY_ERROR`, and leave zero candidates for `NO_CORNER`. Preserve the reverse shared-edge winding. State these rules in the paragraph and keep a focused regression with deliberately scrambled vertex IDs and two candidates. This removes an array-order mismatch and makes the existing rejection of ambiguity explicit; it adds no successful candidate selection.

2. **Amendment 2, plan `:525–540`, and the `restore_corners` description at `field_mesh.py:373–375` — state the guarantee accurately.** Describe the valence-based ear removal without implying a size or triangle-only test. Replace the deletion-only assertion with the exact signature-based repair rule, explicitly saying that the endpoint test does not establish the cause of a missing corner. State that the amendment changes clean-up before the unchanged checks, and that other causes with the same signature are also filled. If literal recovery of only a recorded deleted triangle is a required restriction, retain and verify a deletion record and reject unmatched candidates instead; endpoint tags alone cannot enforce that restriction. The exact-undo claim should not remain alongside the present code.

### Non-blocking points

- The source supports corner loss, but not the prediction about how often it will occur on K cases. Keep that prediction separate from observed results; no planned run is needed to resolve this review.
- My probe is independent scratch evidence, not the promised checked-in regression. The later implementation checkpoint still needs the focused test, saved counts and replay, including failures.
- The corner check currently concerns tags in the vertex array, not whether every tagged corner is used by a face. That is pre-existing boundary-helper behaviour; this function's newly added corners are used. It is not an amendment blocker here.
- A concurrent edit added the face-order paragraph at plan `:542–547`. Its driver code (`field_to_mesh.cpp:133–148`) rotates each face to its lowest vertex and sorts the face list, preserving its winding. This does not change the vertex-ID edge order in `restore_corners` and does not resolve required change 1. The claimed cross-run vertex stability and rebuilt binary are outside this corner review and were not tested.
- No other settled specification point was reopened. No conclusion is offered about the unfinished module or harness.

### Commands run

All shell commands ran from `/Users/apple/Desktop/DEV/maxwell`. Repeated inspections are grouped. Initial large output was truncated; decisive review, amendment and source sections were reread in focused ranges. No executable in `runs/_tools/bin` was run.

Context and source inspection:

```sh
pwd
rg --files -g 'AGENTS.md' -g 'ARCHITECTURE.md' -g 'IMPLEMENTER_REVIEWER_PROTOCOL.md' -g 'TASKS.md' -g '*handoff*' -g '.review-test-command' -g 'review-log.md' -g 'INCREMENT_12_P5A_FIELD_TO_MESH.md' -g 'field_mesh.py' -g 'NFunctionMesher.h' -g '!tests/rhino/**' -g '!Cobra/tests/rhino/**' -g '!**/roof/**' -g '!**/roof*' . .agents
cat AGENTS.md Cobra/AGENTS.md Cobra/ARCHITECTURE.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md Cobra/TASKS.md
cat .agents/maxwell-cai-handoff.md
tail -n 300 .agents/review-log.md
sed -n '3678,3781p' .agents/review-log.md
sed -n '3782,3855p' .agents/review-log.md
sed -n '1,105p' Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
sed -n '1,110p' Cobra/TASKS.md
git diff -- Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
git status --short
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
cat Cobra/runs/_tools/bin/build_record.txt
```

Focused `rg -n` searches covered amendment headings, restoration, boundary/corner statuses, `simplify_mesh`, valences, `isEar`, `generate_mesh`, `to_polygonal` and `unify_edges`. Additional `rg --files -g AGENTS.md` searches covered `Cobra/src`, `Cobra/scripts` and the pinned Directional clone; no additional rules were found there. `nl -ba` / `sed -n` reads covered:

```text
Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md: 1–285, 315–350, 339–465, 515–550
Cobra/src/facade_copilot/field_mesh.py: 1–155, 1–300, 300–530 (scope assessment only outside the boundary helpers)
Directional/include/directional/NFunctionMesher.h: 175–245, 300–475, 475–600, 658–705
Directional/include/directional/mesher.h: 25–100
Directional/include/directional/dcel.h: 705–782
Directional/include/directional/read_raw_field.h: 30–110
Cobra/scripts/exploratory/p5a/field_to_mesh.cpp: 1–95, 125–235
```

A lookup of `Directional/include/directional/FunctionDCEL.h` failed because that path does not exist; the implementation was then located and read in `dcel.h`. One chained inspection stopped at that failed lookup; its later build-record read was rerun separately. No finding depends on the failed lookup. The binary input-format inspection was preparatory; no binary or surface case was subsequently run.

Synthetic checks and identity checks:

```sh
git status --short > /private/tmp/cobra_p5a_amendment2_status_before.txt
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_amendment2_probe.py > /private/tmp/cobra_p5a_amendment2_probe.log
cat /private/tmp/cobra_p5a_amendment2_probe.log
shasum -a 256 /private/tmp/cobra_p5a_amendment2_probe.py /private/tmp/cobra_p5a_amendment2_probe.log Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md Cobra/src/facade_copilot/field_mesh.py Cobra/runs/_tools/Directional/include/directional/NFunctionMesher.h
git status --short > /private/tmp/cobra_p5a_amendment2_status_after.txt
cmp /private/tmp/cobra_p5a_amendment2_status_before.txt /private/tmp/cobra_p5a_amendment2_status_after.txt
```

The probe was written with a quoted here-document under `/private/tmp`. It extracts and executes only the reviewed boundary helpers, tag dataclass and corner-side constant from the source's syntax tree. It uses no project surface classes or unfinished pipeline functions. Its first run exited 0; all synthetic assertions passed. The first repository-status comparison passed, and the three reviewed source digests were unchanged at that check. The final comparison differed: untracked `Cobra/scripts/increment12_p5a.py` appeared, and the plan digest changed to `8e5b69dac1f2334f5f01600308fac1c4551444d2dfa5a5ad6fd09ec94909b10d`. I reread step 4 and Amendment 2: the reviewed corner rules and claims were unchanged; a face-order paragraph had been added, noted above. The module and pinned mesher digests stayed unchanged. I did not open the new harness file. I made no repository edits; I do not claim that concurrent repository state stayed unchanged throughout.

Reviewed SHA-256 values:

```text
plan:    519f7db0502428f91d283f996ba0b76f29cf4af26a600b3b353ef1ffc1753269
module:  b0905b58014c3c5e063e6e11fa87f8c624b1f0698aba8543b05bc23070d59c7f
mesher:  52c6e2baddcb3a0a2a10118dbcc942c5b62acf9e3e8b9ae948c674af5d79faa9
probe:   7dd7be067bdb4a07959cc72e9d686260be774a36407efae97b666168b1b5ab45
log:     d963e4a8d00d3b4e5303f4998213c02cb627a311a82a40a189b8c8658b50a95b
```

This verdict was written with a quoted here-document to `/private/tmp/cobra_p5a_amendment_2_review.md`. A final standard-input invocation of the same absolute Python interpreter checked its heading, verdict, required sections and excluded wording; final shell checks hashed the verdict, compared repository status and checked that the pinned clone remained clean. The concurrent-change follow-up used `diff -u` on the two status files, repeated `shasum -a 256` on the reviewed files, reread plan lines 1–15, 229–252 and 521–565, and read driver lines 125–165. A final standard-input Python invocation updated only this temporary verdict and repeated its structure and wording checks. `.agents/review-log.md` was not edited.

## 2026-10-30 — Increment 12 / P5a Amendment 2 re-review

**ACCEPTED**

Both required changes from the first Amendment 2 review are resolved. The code and step 4 now agree on corner order and explicit rejection of multiple candidates. The amendment and function description now correctly describe a boundary-pattern repair, including its inability to establish why a corner is missing. This accepts the narrow amendment; it does not certify the remaining module, harness, replay implementation or planned results.

I read the root and Cobra working rules, readiness review 4, the Amendment 1 review and the first Amendment 2 verdict. Checks used my own synthetic arrays only. No planned case, roof data, `tests/rhino/`, suite, built program, build, installation or network access was used. All writes were under `/private/tmp`; the repository was left unedited by me.

### (1) Pinned library's simplification

**Accurate as revised.** The Directional clone is clean at `25738730958f0bfa68289ae628a5cd3c4b719d61`.

`NFunctionMesher.h:500–549` computes vertex valences from valid halfedges, including the target of boundary halfedges. It invalidates a face when fewer than three of its vertices have valence greater than two. It disconnects surviving neighbours and invalidates boundary vertices along the removed face. There is no size, area, proximity-to-corner or triangle-only condition. Thus the revised description at plan lines 527–534 is supported. Later removal/unification of eligible low-valence vertices (`:563–579`; `dcel.h:713–747`) is a separate possible source of lost vertices. Not every degree-two vertex is removed: the unification also tests validity and `!isEar`.

`mesher.h:52–77` extracts, simplifies, then returns the simplified polygon mesh. Corner loss is a supported mechanism. Neither the source nor the final simplified output proves which operation removed either reported dry-run corner. The amendment now says this explicitly. I did not reproduce the disclosed paraboloid run or its numerical results.

### (2) What is restored; exactness, winding, order and multiple candidates

**It does not restore only a recorded deletion, and no longer claims that guarantee in the reviewed sections.** Any missing corner with the eligible endpoint pattern is filled, regardless of cause or size. My clipped synthetic polygon, which never passed through Directional, is filled and passes the immediate boundary check. This confirms the limitation now disclosed at plan lines 542–547 and in the function docstring.

The rule itself is exact and deterministic for the same numbered inputs:

- `field_mesh.py:384` captures the original open edges: unordered vertex pairs used exactly once. Added edges never enter the candidate set.
- Corners are processed in order 0, 1, 2, 3 (`:385`). An existing corner tag prevents insertion. Candidates must have two ordinary side tags equal to the two distinct sides meeting at that corner (`:388–389`); interior vertices and other corner vertices do not qualify.
- Zero candidates leaves the corner missing. More than one raises `BoundaryError` immediately (`:390–391`), rather than choosing an edge. Exactly one adds the copied coordinate `tri.V[tri.corners[c]]`, its corner tag and one triangle. Existing positions and faces are preserved. At most four vertices and four triangles are added.
- If the surviving face uses the edge as `a → b`, the added triangle is `[b, a, new]` (`:393–397`). The shared edge is therefore traversed in opposite directions. This preserves local orientation; agreement with the surface normal remains a later check.

Independent checks passed for 64 clipped-octagon variants with scrambled vertex IDs and both windings. They checked corner append order, exact corner coordinates, unchanged original data, reversed shared-edge traversal, repeatability and no further additions on a second call. Separate checks rejected multiple candidates with either input face order and with renumbered vertices. No successful choice depends on candidate ordering. Focused checked-in regressions for winding, scrambled numbering, two candidates and zero candidates are present at `Cobra/tests/test_field_mesh.py:227–262`; I inspected these without importing or running their fixtures.

“Exact” here means the specified coordinate copy and connection rule. It does not mean recovery of the original deleted geometry, a curved boundary arc or a particular deleted library face.

### (3) Failure visibility, tuning, gates and remaining stops

**A real extraction defect with the same pattern can lose its missing-corner failure status.** Endpoint tags cannot distinguish its cause. The amendment now discloses this rather than presenting the repair as deletion-only. Later gates judge the repaired mesh; they do not prove that the missing region was a harmless library deletion.

This explicitly changes clean-up and which meshes proceed. The rule has no size threshold, outcome-dependent option, retry or choice between repaired and unrepaired results. It reads no solver score, coverage or flatness. With the code frozen before planned cases, there is no candidate-selection mechanism here. The unchanged gate predicates and limits apply to different geometry; measured coverage, its mesh-derived sampling scale, counts and eventual solver results can consequently change.

The amendment cannot repair a preceding field, index, seam, integration, fold or mesher failure. The existing topology/orientation checks, triangle area and facing checks, crossing checks within their stated scope, coverage requirements and quad/solver gates still apply. Restored triangles receive the triangle checks; they do not become subject to quad-only size, angle, aspect or flatness limits. Those existing limits do not guarantee detection of every possible extraction defect. Saved mesher output, restoration counts and clean-up replay make the intervention inspectable; their harness implementation remains outside this review.

Remaining stops are precise:

- **`NO_CORNER`:** restoration finishes but at least one corner is still absent. Examples are a boundary detour through an interior vertex, a cut between non-adjacent sides, or no eligible direct open edge. My detour check raised `NoCorner`.
- **`BOUNDARY_ERROR`:** a missing corner has multiple eligible edges during restoration. It also arises after all corner tags exist if any remaining open edge has endpoints without a common side, including opposite-side or interior endpoints. An existing corner is never inserted again to rescue such an edge. Synthetic checks covered these cases. Earlier ambiguous side tagging and duplicate corner hits remain boundary errors.
- **Precedence:** `check_boundary` checks missing corners before remaining bad edges. However, ambiguous candidates raise `BoundaryError` in `restore_corners`, before `check_boundary` is called, even when another corner has no candidate. Both behaviours were independently checked.

The dry run disclosed in lines 561–564 includes a solved flatness result: it is outcome exposure on a development surface. It must not be described as a change made before seeing any outcome at all. Taking the supplied boundary that no planned case ran, this is a prospective method amendment informed by an explicitly disclosed throwaway run. I cannot independently verify that historical boundary, and have not inspected planned data to try. Acceptance relies on it; it offers no permission to add another repair after seeing a planned outcome.

### (4) Code versus text

**The two required changes are resolved in the requested locations.** Step 4, lines 242–248, matches `restore_corners:372–399`: original open edges, corner order 0–3, one candidate only, exact corner position, reverse shared-edge winding and explicit rejection of ambiguity. The revised Amendment 2 section and docstring accurately disclose the cause-independent repair and the change to clean-up before unchanged checks. Neither reviewed description asserts literal recovery of a known deleted triangle.

**The face-order paragraph is mechanically correct, with a limited scope.** `field_to_mesh.cpp:135–148` rotates each face to its lowest vertex ID, lexicographically sorts the face list, and writes corresponding degrees and padded connections. Rotation preserves winding; sorting preserves face contents. My source-level model checked 360 permutations/rotations and confirmed that reversed winding remains distinct. This removes face-list and starting-vertex differences when vertex IDs and oriented cycles already agree. It cannot fix different vertex numbering, coordinates, winding or topology, or by itself guarantee that every later numerical calculation repeats. The reported cross-run vertex stability is an observation from the disclosed run, not a general library guarantee; I did not test the built binary.

### Required changes

None within this narrow re-review.

### Non-blocking points

- **Status wording, plan lines 548–550:** qualify “a mesh with both defects reports `NO_CORNER` first” as applying inside `check_boundary` to missing corners plus remaining bad edges. Multiple candidate edges fail earlier with `BOUNDARY_ERROR`, even if another corner is missing. The explicit ambiguity rule and code are correct; this imprecise parenthesis does not enable a successful result.
- **Opening summary, plan lines 10–12:** “puts back corner triangles the library's simplification deletes” remains looser than the corrected amendment. “Applies the fixed corner-boundary repair described below” would avoid suggesting an exact inverse. The amendment's operative text now states the limitation clearly.
- The dry-run observations, saved restoration counts, complete replay and later gates still need their implementation checkpoint. This review supplies no evidence of planned-case success and reopens no other settled point.
- Concurrent work changed the module's whole-file digest and added untracked `Cobra/tests/test_increment12_p5a.py` during this review. The reviewed restoration and boundary helpers were reread and are unchanged from the initial inspection. I did not open the new test or the harness. The plan and pinned mesher digests stayed unchanged.

### Commands run

All shell commands ran from `/Users/apple/Desktop/DEV/maxwell`. Repeated inspections are grouped below. Some initial combined output was truncated; decisive sections were reread in focused ranges.

```sh
pwd
git status --short
cat AGENTS.md
cat Cobra/AGENTS.md
tail -n 320 .agents/review-log.md
rg -n '^## .*P5a|^## .*Amendment' .agents/review-log.md
sed -n '3678,3855p' .agents/review-log.md
sed -n '3970,3993p' .agents/review-log.md
sed -n '4010,4050p' .agents/review-log.md
cat Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
if test -f .agents/maxwell-cai-handoff.md; then cat .agents/maxwell-cai-handoff.md; fi
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
rg --files --hidden -g AGENTS.md Cobra/src Cobra/scripts Cobra/runs/_tools/Directional
rg -n 'corner|restore|scrambl|candidate' Cobra/tests/test_field_mesh.py
rg -n 'restor|raw mesher|counts|replay|verify|crossing|triangle|area' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
```

`nl -ba` piped to `sed -n` read these exact files/ranges (overlapping repeat reads grouped):

```text
Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md: 1–16, 220–275, 358–380, 452–467, 510–610
Cobra/src/facade_copilot/field_mesh.py: 1–85, 290–450 (only boundary helpers assessed)
Cobra/runs/_tools/Directional/include/directional/NFunctionMesher.h: 475–605
Cobra/runs/_tools/Directional/include/directional/mesher.h: 30–90
Cobra/runs/_tools/Directional/include/directional/dcel.h: 710–755
Cobra/scripts/exploratory/p5a/field_to_mesh.cpp: 115–165
Cobra/tests/test_field_mesh.py: 214–285 (only corner regressions assessed)
```

The scratch probe was created using a quoted here-document at `/private/tmp/cobra_p5a_amendment2_review2_probe.py`. It extracts only the reviewed helpers, tag dataclass, exceptions and side-pair constant from the module's syntax tree, and executes them with synthetic arrays. It imports no project surface classes or harness. The first run exposed an error in my detour fixture: closing its triangular cycle accidentally created a qualifying edge. A standard-input invocation of the same absolute Python interpreter added an interior vertex to that scratch fixture only. The corrected run passed every assertion. This was a test-fixture correction, not a code change.

```sh
git status --short > /private/tmp/cobra_p5a_amendment2_review2_status_before.txt
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_amendment2_review2_probe.py > /private/tmp/cobra_p5a_amendment2_review2_probe.log
cat /private/tmp/cobra_p5a_amendment2_review2_probe.log
shasum -a 256 Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md Cobra/src/facade_copilot/field_mesh.py Cobra/runs/_tools/Directional/include/directional/NFunctionMesher.h Cobra/scripts/exploratory/p5a/field_to_mesh.cpp /private/tmp/cobra_p5a_amendment2_review2_probe.py /private/tmp/cobra_p5a_amendment2_review2_probe.log
git status --short > /private/tmp/cobra_p5a_amendment2_review2_status_after.txt
diff -u /private/tmp/cobra_p5a_amendment2_review2_status_before.txt /private/tmp/cobra_p5a_amendment2_review2_status_after.txt
```

The status comparison detected the concurrent new test noted above. The module's digest changed from `af854d2ba35d3908148abd21b69fd66560cd8c40344118061401098292391c86` to the value below; the final probe used the latter version, and the reviewed helpers were unchanged on rereading. Reviewed SHA-256 values:

```text
plan:   e41fede507a559db8a3e80aa0c5935edb070babeac3ac5c841d9bb5b0ed4eaf9
module: 9f359e7460be2268a1107dcaa4cad4a1b4c8f9f6164612815d3c1a69cb0f2eb4
mesher: 52c6e2baddcb3a0a2a10118dbcc942c5b62acf9e3e8b9ae948c674af5d79faa9
driver: c7a3da7173f15a64d48436c662977a81b7a45d83cbe882de18062d034946b622
probe:  485c4cfd47df8126c710f0ecec3126b6babcd6b6410ed120b429ae1712ab5bf9
log:    d886de61c617abd7625276f4b8bf30c499769e6b100ef1b68bae47c65de85357
```

This verdict was written with a quoted here-document to `/private/tmp/cobra_p5a_amendment_2_review_2.md`. Final checks used the absolute Python interpreter to validate its heading, verdict, required sections and excluded wording, compare current reviewed helper definitions with the reviewed text, and print the current file digests; shell checks hashed the verdict and checked the pinned clone's status. No repository file was written.

## 2026-10-30 — Increment 12 / P5a implementation and results review 1

**REPAIR REQUIRED**

| Criterion | Verdict | Evidence |
|---|---|---|
| 1. All five K controls integrate without folds, mesh, clean up and pass setup | **NOT MET; implementation defect prevents acceptance** | All five integrate without folds at round 0. Four reach solving. K_T4 deterministically produces an exactly collinear triangle during clean-up and stops. This is not evidence that its extracted geometry cannot be triangulated. Findings 1–2. |
| 2. Solve results reported, feasibility unknown | **Numerical table agrees; reporting/verification repairs required** | Nine public solves: three `QUALIFYING_ONLY`, six `NOT_SOLVED`; no `SOLVED`. Independently reproduced the reported triangle-facing failures. Export checks preserve the negative result, but several saved diagnostics and summaries are unchecked. Findings 3–8. |
| 3. C/B/roof outcomes and stages reported | **Negative fold result supported; additional claims incomplete** | Both roof cases verify with the current verifier. Allowed JSON records show eleven nonzero scores each: C 71 to minimum 53 at round 9, ending 55; B 57 to minimum/terminal 25. No meshing or solving is warranted. Singular-point/distance claims are not independently auditable through the permitted JSON. Findings 6, 8, 10. |
| 4. Licences recorded; no GPL-only dependency | **Scoped dependency choice supported; inventory incomplete** | Clean Directional pin, MPL headers, Eigen notices and installed GMP dual-licence header agree with the declared route. The promised notice/inventory material is not preserved in the run bundle. No shipping approval. Finding 11. |
| 5. Verifiers, canonical suite, earlier evidence, independent verdict | **FAIL** | Both official P5a verifier commands return PASS without flags, but refreshed-hash full-copy attacks also return false PASS. Earlier public P1c folder verifies PASS. Canonical suite result is recorded below. Earlier private evidence was not separately inspected or replayed. |
| Frozen steps, gates and scope | **PARTIAL** | Triangulation, K/C rules, T3 exception, dual conversion, fold categories, weight-update formula, boundary restoration, quad-only handoff, gate thresholds and coverage schedule largely follow the freeze. The projection plane, clean-up robustness, evidence enforcement and lifecycle/accounting contracts do not fully do so. No repository edits, builds, installs, commits or network operations were performed. |

A negative scientific result can pass this checkpoint. These runs cannot pass the implementation checkpoint yet: a reproducible clean-up defect affects a gated control, another clean-up calculation differs from the frozen rule, and the verifier accepts contradictory evidence. Preserve the first official folders as historical evidence. Do not change gates, tolerances, cases, weights, budgets or select a better round in response to these results.

### Numbered findings

1. **K_T4's clean-up defect is confirmed, but the reported ear diagnosis is wrong.**

   **Location:** `Cobra/src/facade_copilot/field_mesh.py:473–498`; Results item 4, spec lines 650–655.

   **Problem:** `_inside` uses unprotected floating sign tests, and `ear_clip` appends the last three vertices without checking them. The offending triangle was not accepted as an ear with a slightly positive turn. It was the unchecked final remainder.

   **Reproduction:** My public-only replay obtains 88 quads and 62 triangles, 150 faces total. Restored-input polygon 113 is `[126,141,142,143,128,127]`. The algorithm clips `[127,126,141]`, `[127,141,142]`, then `[127,142,143]`; their 3D areas are approximately 1.32265, 0.66170 and 0.66358 m². It then appends `[143,128,127]`, whose 3D cross product and area are exactly zero. Vertex 128 is on segment 127–143, at fraction 0.3196563193. For the preceding ear's inside test, the three cross products for this point are `0.4236569269`, `0.9016943998`, and `-1.1102230246251565e-16`. The last rounding error excludes a point on the ear boundary. Source and trace are in `/private/tmp/cobra_p5a_trace.py` and `cobra_p5a_trace_detail.log`.

   **Concrete fix:** Use robust orientation/point-on-edge predicates so a boundary point prevents this ear, preserve the frozen first-valid-ear order and all vertices, and validate the terminal triangle. Failure to find a valid split must be `SPLIT_ERROR`, with the source polygon recorded. Merely turning this particular failure into another status is insufficient: correctly handle valid polygons with collinear boundary vertices. Add a synthetic regression with a collinear side, vertex rotations/renumbering and a non-axis-aligned plane; check positive triangle areas, covered polygon area and unchanged boundary. Correct Results item 4. Keep the later area/facing gates unchanged.

   **Run requirement:** A new disclosed public run folder is required after the clean-up repair; do not overwrite K_T4 or silently continue its original attempt. No new roof integration is required for this downstream repair.

2. **The plane used for clipping and convexity is not the frozen best-fit plane.**

   **Location:** `field_mesh.py:454–466`, used at `:483` and `:514`; spec step 4.4–4.5.

   **Problem:** The code computes the polygon's Newell normal, then projects onto its perpendicular plane. It computes an SVD but uses only its first direction; it does not use the least-squares plane normal, `Vt[-1]`. For a warped polygon these planes differ. This can change ear selection and whether a quad is split, hence connections, locks, chains, coverage sampling and solve results. A function name and the presence of an SVD do not establish the prescribed plane.

   **Reproduction:** The independent synthetic polygon `[(0,0,0),(4,0,0),(4,3,2),(1,4,-1),(0,2,0)]` gives a 3.25028° angle between the two normals (`cobra_p5a_probe.log`). This is an algorithm difference, not a changed gate tolerance. Cobra's existing `planarity.py:1–16` explicitly defines its best-fit plane as the orthogonal least-squares plane, supporting this interpretation of the frozen term.

   **Concrete fix:** Use the actual best-fit plane, orient its basis consistently with the polygon winding, and specify deterministic handling of an ill-defined plane. Retain the frozen vertex-order and split-diagonal rules. Test a warped polygon and warped quads against an independent least-squares projection, as well as planar cases. Do not choose the plane that produces a preferred outcome.

   **Run requirement:** New public evidence is required because the cleaned problems can change. The roof stops before this operation.

3. **Stopped-case statuses and stage transitions are not reconciled.**

   **Location:** `scripts/increment12_p5a.py:787–871`, especially `:824–852`; `:655–664`, `:911–919`.

   **Problem:** Case/ledger/result status strings are compared, but their agreement is treated as enough. Clean-up replay compares against `clean.json`, not against the case's stopping status. A `TIMEOUT` or `ERROR` bypasses geometric re-judging even when completed geometry is present. The verifier does not require the stages implied by the status, validate allowed transitions, reconcile skipped stages, or derive `k_pipeline_passed` again.

   **Reproduction:** In a complete public copy, I changed K_T4's case, ledger and summary to `TIMEOUT`, `why="solve"`, and set `k_pipeline_passed=true`. I left its actual clean-up failure, stage history and absence of a solver input unchanged. With both levels of hashes refreshed, full `verify()` returned `ok=true`, no errors and no flags (`false_stop` in the tamper log).

   **Concrete fix:** Implement status-specific required stages/files and transitions. Derive failure labels from replayed stage outcomes; compare clean status/reason to the case; require a passed clean/setup result before any solve or solve timeout. Treat a timeout without the corresponding started/timed-out stage as contradictory. Recompute the pipeline summary. Test false negative statuses as well as false `SOLVED` statuses.

   **Run requirement:** Verifier repair and re-verification do not require another numerical attempt. Preserve the original outcomes.

4. **Required evidence is optional in the verifier, and saved identities are self-declared.**

   **Location:** harness `:155–159`, `:673–707`, `:745–785`, `:812–845`, `:890–901`.

   **Problem:** Missing `triangulation.npz` makes `_verify_case` return successfully. Missing mesher maps/output skip their comparisons. Source checks iterate the saved source list without checking its completeness; source/program differences from the current reviewed files only produce flags. The field replay uses saved `mesh.off` rather than a newly written OFF from the rebuilt triangulation, and no comparison binds that OFF to the rebuilt mesh. Triangulation `nu/nv`, field-file header and several metadata dimensions are not checked. A manifest detects changes only until the hashes are refreshed.

   **Reproduction:** The `missing_inputs` full-copy attack removes K_T4's triangulation and clean record and supplies a contradictory field timeout. The separate required-evidence probe removes K_T4's two mesher maps, integer IDs and all three mesh-output arrays, while retaining its claimed successful extraction/clean-up failure. The `missing_source` attack deletes the saved harness and its source-list entry. Results are recorded below. These are small local edits to full copies, not a replacement implementation or wholesale rewrite.

   **Concrete fix:** Require an exact, reviewed inventory, with mandatory evidence conditional on the actual stopping stage. Rebuild the OFF input from the checked triangulation for replay, and compare saved OFF/header/count data. Require complete mesher inputs and outputs whenever extraction succeeded. Fail closed on source/program identity differences for certification of the current implementation. If historical versions are to be verified, make that an explicit reviewed-version mode with a clearly reported version; do not silently treat changed code as current certification. Missing required data should return a structured verification failure, not success or an uncaught exception.

   **Run requirement:** Mostly verification-only. Restore or regenerate missing reporting evidence into a labelled supplement; never pretend it was recorded before the first run. The original official files inspected here are present; the finding is an enforcement failure, not an allegation that they were deleted.

5. **The verifier accepts false summary values and ignores many claimed measurements.**

   **Location:** harness `:643–651`, `:849–872`, `:907–924`; field replay `:673–688`.

   **Problem:** Only each result entry's ID/status and the total charge are reconciled. Counts, start values, final values, gates, round scores, singularities and per-case charges in `results.json` need not agree with `case.json`. Even the case record's counts are not compared against the replayed clean record. Re-judging checks final float-valued measures, but ignores integer/dict/string/None measures, `coverage`'s three-level record and refinement changes, fresh `rows`, starting measures, saved field-check scalars, singularities/cycles summaries and the solver record's stop/iterations/qualification. Field replay recomputes a good residual, but never checks that the saved residual/root flag/minimum root claims match it.

   **Reproduction:** The `summary` full-copy attack sets K_T1's summary quad count to 999999, flatness to 42 and round score to 999, and sets the failed K pipeline to passed. Full verification returns PASS with no flags. The `diagnostics` attack changes the saved start, singularities, fresh-row summary, folded/zero IDs, field-check file and solver stop/iteration record; see the command results below.

   **Concrete fix:** Rebuild complete summary entries from checked case records and compare every value with the frozen integer/float rules. Compare complete fresh row/gate/coverage records, start measurements and field diagnostics. Cross-check the solver summary against `solver.json`; where a termination claim cannot be reconstructed without a solve, state the limit and check its internal consistency with retained history. Preserve timing as measured evidence, but reconcile its duplicate records. Do not infer correct saved diagnostics merely from a successful replay.

   **Run requirement:** No solve is needed to repair these checks or regenerate deterministic diagnostics from unchanged geometry. Use a disclosed reporting supplement/new evidence package rather than editing the first official folder.

6. **Round-history and integer comparison checks are weaker than the freeze.**

   **Location:** harness `:172–176`, `:695–743`, `:759–765`; driver `field_to_mesh.cpp:85`, `:103–122`; harness `:514–537`.

   **Problem:** Directory names, aggregate fold counts and weight updates are checked, but record `round` numbers, folded/zero triangle ID lists and their correspondence to the actual functions are not. Updates trust each saved `face_edges.txt` instead of binding it and `edges.txt` to the triangulation/driver ordering. Saved singularity files are not compared with matching replay. Matching, cycle integer fields and the integer transformation matrix are loaded as floats, so `_same` applies a relative tolerance rather than exact integer comparison. Array checking accepts any nonempty number of `(u,v)` rows, rather than explicitly requiring one per whole-mesh triangle. `--match-only` returns 0 even if its explicit cycle check finds bad interior cycles.

   **Reproduction:** `_same` accepts a matching entry increased by `1e-13`; the full required-evidence probe includes that fractional matching edit. The diagnostics attack substitutes nonempty fold-ID lists in a recorded zero-fold round. Source inspection shows the unchecked edge-map and record-number paths. The successful public cases and roof's last-round replay do not demonstrate that every such input is enforced.

   **Concrete fix:** Parse/validate integer columns as integers and compare them exactly, including sparse matrix indices/values and matching. Rebuild edge and face-edge ordering, compare round indices and ID arrays, compare replayed singularities/cycle summaries, validate exact function dimensions, and make an unsuccessful cycle check explicit in match-only replay. Check required success predicates independently of matching equality. The freeze requires deterministic integration replay of the kept round, not eleven new solves during every verification; do not invent that additional requirement to address these simpler omissions.

   **Run requirement:** Verification repair only for the recorded successful integrations. If a repaired check exposes an actual numerical-stage mismatch, stop and disclose it before deciding whether a fresh run is needed.

7. **Budgets, interrupted charges and resume handling do not implement the stated contract.**

   **Location:** harness `:424–457`, `:477–493`, `:565–579`, `:585–606`, `:624–638`, `:802–808`; `stage_solve:314–318`.

   **Problem:** The parent kills the whole solve stage at 600 s, including startup/writing; `SOLVE_ALLOWANCE_S=660` is used only while verifying recorded times. The solver has no 600 s deadline in this wrapper. Timeout charges use measured elapsed time, which can be less than a full slot (notably the remaining field-design slot after preparation); interrupted accounting charges *every begun stage* its full slot, including already completed stages, because `stages.jsonl` contains only starts. For meshing interruption there is no mesher-start entry until after `_round` returns, so the running stage can be misidentified. Verifying times above the allowed maximum merely adds a flag; the frozen 1.1 boundary is not enforced. Ordinary exceptions in parent-side judging/accounting can leave a `running` attempt instead of a staged `ERROR`. Stage records do not preserve the requested explicit return codes/booleans consistently.

   Resume checks unknown case IDs and orphan directories, but does not validate the frozen plan, saved source/program identity, existing ledger entry schema, per-file hashes or completed case consistency before continuing. The per-case `files` dictionaries are not checked by `verify` either.

   **Reproduction:** In a full temporary copy I replaced K_T1's ledger digest for `final.txt` with `not-a-valid-digest`, removed the manifest, and invoked `create(..., resume=True)`. It accepted the damaged ledger, skipped every case and sealed the folder, preserving the invalid digest. No new case ran. The `zero_charge` attack changes all recorded stage seconds and charges to zero while leaving the recorded solver times intact; see results below. Existing tests explicitly assert the overcharge of all begun stages, so they encode the current mistake rather than the frozen accounting rule.

   **Concrete fix:** Persist start, completion, return value and measured duration incrementally for every stage/round. Charge completed work at recorded duration and only unfinished work at its full slot; make the integration/mesher marker recoverable for interruption. Enforce the solver deadline separately from its 660 s outer allowance without changing frozen solver numerics. Validate ledger/source/settings/files before any resume launch. Fail on charges/times/transitions outside the declared rules and catch/report ordinary errors with their stage. Add failure/timeout/interruption/resume regressions without running a long numerical case.

   **Run requirement:** The present completed cases are far below their slots; these issues do not explain their negative numerical results. Correct accounting/reporting without rerunning them. New executions must use the repaired lifecycle.

8. **Several required saved measures/steps are absent or mislabelled.**

   **Location:** harness `:228–274`, `:540–545`, `:561–564`, `:398–401`; module `:532–555`; spec `:275–277`, `:386–426`.

   **Problem and reproduction:**

   - `mesher_by_sides` counts the faces *after corner additions*. K_T4 and C_T4 have 12 raw mesher triangles, but report 15; K_T2 has 5 but reports 8; K_T1 has 4 but reports 5. The differences exactly equal restored corners. These are incorrectly attributed to the mesher. Final quad/triangle counts in the Results table are correct.
   - Singularities and cycle summaries are copied to `case.json` only after a kept/meshed round. Both `FOLDS` roof case records therefore omit them, even though the driver writes singularity files before integration. Saying the singular points were not recorded anywhere overstates this gap; the missing part is their summary and verification.
   - The evidence has the raw mesh, final compact solver input and face-origin arrays for successful clean-up, but not each intermediate clean-up result. Boundary tags/placement, polygon cuts and face maps disappear on an early clean-up stop such as K_T4. The required per-step saved evidence is incomplete.
   - The implementation saves diagonal-distance maxima, not the per-panel diagonal distances and corresponding validity marks specified by the P1c reporting rule. Complete solver defaults are implicit in archived code rather than explicitly listed in the pre-run settings record.

   **Concrete fix:** Count raw degrees before restoration; keep restoration/cleaning counts separate. Save and verify singularities for every field that reaches matching, regardless of later success. Preserve the requested stage snapshots/maps even on failure. Record per-panel diagonal diagnostics/validity and the complete frozen solver configuration. Generate omitted deterministic measurements from original evidence in a labelled supplement; do not claim they were present in the original run.

   **Important qualification:** The frozen “Measures” paragraph does **not** actually specify per-fold boundary distances, nearest-singularity distances, a 2 m threshold, or a distance metric. Results item 7 incorrectly says it does. Such measures are useful post-run diagnostics, but must not become new retrospective acceptance criteria. The missing singularity summary *is* covered by the frozen measures.

9. **The regression suite does not exercise several promised failure paths.**

   **Location:** `tests/test_increment12_p5a.py`, especially `:161–360`; `tests/test_field_mesh.py:279–294`; spec `:472–483`.

   **Problem:** The tests include useful real-driver replay and substitution checks, but no test forces a failed root conversion or failed field solve that still supplies finite unit vectors. They do not exercise the observed boundary-collinear final remainder, the actual best-fit plane, a false stopped status, omitted mandatory evidence/source entry, damaged resume ledger, fractional integer data or contradictory summary/coverage records. There is no direct regression for a later fold-free round wrongly kept or substituted matching. Tests of `_same` using two integer arrays do not test the float parsers used for matching and sparse integer maps.

   **Reproduction:** The full-copy attacks above pass despite the existing checked-in tests; the simple polygon test and wholly collinear polygon test miss a valid polygon with a collinear boundary subset.

   **Concrete fix:** Add focused regressions for the actual contracts in findings 1–8, including controlled driver failure injection or small extracted numerical-check helpers. Keep gate constants and tolerances fixed. Passing the broad smoke suite is necessary but cannot substitute for these checks.

10. **Results are mostly faithful, but the diagnosis and additional roof claims need correction or support.**

   **Location:** Results table and items 1–7, spec `:608–673`.

   **Confirmed:** The table's statuses, kept rounds, final counts and rounded flatness values agree with the saved case records. The public verifier independently re-judges the nine exports. The exact folder charges are 253.55 s and 491.59 s, consistent with the rounded 254/492 s. K_T3 and C_T3 have identical constraints and numerical results. All public scores are zero at round 0. C_T6's record lists eight interior singular vertices. The six stated stalls have stop reason “no acceptable step” at 8–28 iterations. Their feasibility remains unknown.

   My independent public checks find no initially reversed retained triangle; final reversed counts are 2/22/4 for K_T1/K_T2/C_T4, exactly as reported. Maximum vertex displacements for these three are 1.95766/0.94390/0.40357 m. Both K_T1 and K_T2 have zero sliding vertices. Thus “up to 2.0 m” and “failed only triangle facing” are accurate for these three. Other stalled cases also acquire reversed triangles (4 on K/C_T3, 23 on K_T5, 17 on C_T5), as their failed-gate table already indicates.

   **Required corrections:** Replace the K_T4 explanation with finding 1. Correct the scope of the supposedly required distance measures and the missing-singularity statement (finding 8). Report the raw mesher counts correctly. The opening “Not run” statement is stale now that Results exist.

   **Privacy-limited claims:** The allowed roof JSON contains the scores and statuses, but not triangle count 13,158, weight maxima, the asserted 32/27 singular-point counts, distance definitions or the 55/83% and 54/72% figures. I did not open private triangulation, mesh, field, function or singularity files, and cannot certify those additional numbers. The official verifier's PASS does not establish them because it does not check those summaries. Source inspection shows why they may be recoverable; it is not a numerical reproduction. Supply a checked-in reproducible diagnostic script plus permitted aggregate results, explicitly labelled post-run, defining the distance, representative point, denominator, zero-area treatment and selected rounds. Two snapshots, one selected as the minimum score, support a reported pattern at those snapshots; they do not establish a trend through all rounds or a causal mechanism.

   **Attribution:** The successful flattening concerns the *quad subset*. C_T4 is a curvature-field case, not a K control, although the cylinder's principal directions follow its known net. The comparison with P1c uses different connections and locks and is descriptive, not a controlled demonstration that the field caused the improvement. The Results already make the central unknown-feasibility and whole-mesh limitations clear. Do not weaken these qualifications.

11. **The declared dependency inventory is not fully preserved with the evidence.**

   **Location:** spec `:93–112`; `build.sh`; harness `:155–159`, `:612–620`; public bundle source list/build record.

   **Problem:** The build script correctly refuses an absent, wrong or dirty Directional clone and has no download path. The weighted header differs from the pinned integration header only in the documented interface/weight substitution and guards. The clean clone is at `25738730958f0bfa68289ae628a5cd3c4b719d61`; installed GMP offers LGPL-3.0-or-later or GPL-2.0-or-later; the scoped source headers support the declared MPL route. However, the bundle does not include the promised dependency inventory/Eigen `COPYING.README` and third-party notices, nor the explicit effective exact-number conversion/defaults. `mesher_input.txt` records only N and vector size, and is not verified. The compiler record binds the program bytes, not the source bytes used to build them.

   **Concrete fix:** Preserve the declared notices and dependency/build inventory, including the effective GMP conversion path/defaults, and bind reviewed source/flags/compiler/dependency pin to the recorded binaries in future build records. No installation, download or rebuild is needed merely to preserve existing local notices or describe the already pinned route. Do not imply that this review certifies every linked binary's licensing or permits distribution.

### Items for the human

- **Triangle flips are a design decision, not a repair to the frozen experiment.** Step 5 deliberately passes only quads to the solver with `accept=None`. Locking triangle-only vertices still allows triangles incident to moving quad vertices to turn over. The all-face export gate is doing its intended job by refusing the three otherwise qualifying quad subsets. Altering the solver's constraints/retention callback, locking shared vertices, changing the panel representation or changing the facing gate would define a new experiment. Keep the reported first-run failures. Decide separately whether and how a subsequent method should preserve the whole mesh during solving; do not call a quad-only success a whole-mesh solution.
- **The roof's nonzero fold scores are an honest negative result for this fixed field/integration/stiffening route.** Do not extend the rounds, raise the cap, choose a lower-score round for meshing, tune the field or relax the fold rule. A different integration/field method needs a prospective design decision and its own specification/run. These data do not establish that every roof route must fail, or that eliminating folds would be sufficient.
- **Repair boundary:** Correct clean-up and verification under the unchanged criteria, then use a new disclosed public folder. Verification-only fixes and deterministic reporting supplements need no new solves. Reuse the first roof outcome as historical evidence if stages 1–3 are unchanged; repairing downstream clean-up is not a reason to retry the roof. If any upstream input/field/integration rule changes, disclose that change and use a new roof folder as well. Review those changes before treating new results as comparable; never overwrite the first folders.
- **No exit criterion is shown mathematically impossible by construction.** Known flat-quad nets do not imply feasibility of the extracted, differently locked problems, and the freeze correctly makes solving reported rather than required. Four controls reaching solving argues against a universal pipeline impossibility. K_T4's present deterministic failure is an implementation fault, not a theorem about the cylinder. Setup checks are necessary start-geometry checks, not feasibility certificates; initial retained-quad edge limits and ordered side placement already make the side-length bound weak on many starts. The quad-only qualification and all-face final gates test different objects, deliberately; the design problem is their mismatch during the solve, not evidence that the final triangle gate tests the wrong thing.

### Non-blocking points

- The fixed triangulation draws/ordering, the known-net fields, analytic public principal-direction computation, clarity weights, sphere exception, dual-pair conversion, positive-area convention, disjoint fold categories and vertex-neighbour stiffening update agree with the stated rules on inspection. The driver uses the real root-conversion boolean and checks the finite field-solve residual before normalisation. Meshing uses the live kept integration state in the same process. Corner restoration matches the accepted cause-independent amendment; it is not an exact undo of a recorded deletion.
- The seam check covers every interior edge, which includes the specified seam edges. This is a stronger check on the intended seamless field and not evidence that any current case was wrongly rejected. However, the C++ driver can reach meshing before the parent's seam check; move that same predicate before extraction so a seam failure cannot instead manifest as a mesher failure/timeout. This changes failure reporting/order, not the seam threshold. No official seam failure was observed.
- B constraints use the tangent of the nearest segment of the 2,001-point side polyline (`field_mesh.py:224–226`), rather than evaluating a surface derivative there. The freeze's sampled-side wording should explicitly identify this approximation. On my public synthetic query the dot product with the analytic tangent is 0.9999996916. If the intended frozen contract was the actual surface tangent at the interpolated parameter, this is an upstream divergence requiring a disclosed B_roof rerun after correction; settle the meaning from the pre-run contract, not from whether folds improve. I have not read roof geometry to quantify it.
- Failure precedence also differs in `check_topology`: `NO_QUADS` is raised before any remaining face is checked, whereas step 4 lists face checks before the zero-quad stop. This cannot manufacture a successful mesh, but should be made explicit or brought into the stated order. Corner existence is checked against pre-compaction tags; assert that all four corners remain used in the final compact input as required by the four fixed-corner contract. The official public inputs retain their four corners.
- Interior `(u,v)` values are approximated from a search of at most 16 original triangles, before closest-surface projection (`field_mesh.py:412–450`), rather than recovered at the projected point. They are not consumed by the current solver/gates, but should be labelled approximate reporting coordinates.
- The crossing checker expressly omits shared-vertex pairs and coplanar overlaps; the reported scope is accurate. Passing it does not certify an unrestricted absence of intersections. Coverage uses the correct whole-domain reference, start-edge h, three refinement levels and final own-edge reach. These are sampled measures, with their limitations retained.
- `fixed_corner_conflicts` is not called by name in setup, but the all-fixed-quad residual check duplicates its predicate at the same `1e-10` threshold; I do not count that as a missing check.
- Build-script comments still say the explicit checks are “not yet written,” and an unused OFF writer is retained in the inventory. Correct the stale comment; this does not invalidate numerical evidence.

### Commands run and results

All commands ran from `/Users/apple/Desktop/DEV/maxwell` unless a command explicitly changes directory. All authored files and attack copies are under `/private/tmp`. The only roof data I manually read were `results.json`, `attempts.json` and each `case.json`, using the counts/status script below. I ran the explicitly permitted roof verifier. No roof geometry files were copied into the review output. No build, install, network operation, commit or repository edit was performed.

Canonical verification, exactly as declared in `.review-test-command`:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **521 passed, 1 warning in 595.56 s**. The warning says pytest could not write `/Users/apple/.pytest_cache/v/cache/nodeids` under the sandbox; it is not a test failure.

Independent evidence verification (absolute interpreter, fresh processes):

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_roof_20261030
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment10c_p1c.py --verify Cobra/runs/increment10c_p1c_20261028b
```

All three exited 0: `VERIFY PASS`, no flags. I did not run the older P0/P1/P1b private-input verifiers under this review's privacy boundary.

Public replay, metadata and synthetic probes, all with the same absolute interpreter:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_read_counts.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_probe.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_trace.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_trace_detail.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_contract_probe.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_tamper.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_required_evidence_probe.py
```

Counts/probe/trace/contract scripts exited 0. Their numerical results are quoted in the findings. `cobra_p5a_probe.py` only replays public clean-up and evaluates exported meshes; it does not run another planned solve. The contract probe re-seals a temporary copy without launching cases. Each tamper test starts with a **complete copy of the public folder**, refreshes the per-case file digests in `attempts.json` and the complete manifest, and calls the unmodified full `verify()` function. It does not patch the verifier or skip other cases.

All seven full-copy attacks returned **`ok=true`, `errors=[]`, `flags=[]`**. Every script completed with exit 0. These are false passes:

| Full-copy attack | Changed content | Full verification time |
|---|---|---:|
| `summary` | Wrong summary counts/flatness/scores and false K pipeline success | 103.75 s |
| `false_stop` | K_T4 clean-up failure relabelled as solve timeout | 116.12 s |
| `missing_inputs` | K_T4 triangulation and clean record deleted; false field timeout | 114.39 s |
| `diagnostics` | False start/singularities/row/ID/field-check/solver records | 102.71 s |
| `missing_source` | Archived harness and its source-list entry deleted | 99.56 s |
| `zero_charge` | All stage durations and charges zero, solver times unchanged | 98.17 s |
| Required-evidence probe | K_T4 mesher maps/IDs/output deleted; fractional K_T1 matching entry | 115.34 s |

The six named copies remain under `/private/tmp/cobra_p5a_tamper_review1/`; the seventh is `/private/tmp/cobra_p5a_required_evidence_review1`. Reproduction code/logs are `/private/tmp/cobra_p5a_tamper.py`, `cobra_p5a_tamper.log`, `cobra_p5a_required_evidence_probe.py` and `cobra_p5a_required_evidence_probe.log`. The combined seventh attack establishes that both edits escape the exercised verifier paths; the separate `_same` probe also confirms the fractional-integer comparison directly. The resume-only copy is `/private/tmp/cobra_p5a_resume_review1`.

Read-only inspection and identity checks (repeated inspections grouped):

```sh
pwd
git status --short
cat .review-test-command
cat AGENTS.md
cat Cobra/AGENTS.md
cat Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
cat .agents/RUN_PLAN.md
cat .agents/maxwell-cai-handoff.md
cat Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '1,220p' Cobra/ARCHITECTURE.md
sed -n '1,120p' Cobra/TASKS.md
tail -n 240 .agents/review-log.md
sed -n '3282,3355p' .agents/review-log.md
sed -n '3356,3459p' .agents/review-log.md
sed -n '3460,3500p' .agents/review-log.md
sed -n '3501,3590p' .agents/review-log.md
sed -n '3591,3635p' .agents/review-log.md
sed -n '3636,3677p' .agents/review-log.md
sed -n '3678,3920p' .agents/review-log.md
sed -n '3921,3970p' .agents/review-log.md
sed -n '3971,4055p' .agents/review-log.md
cat Cobra/scripts/exploratory/p5a/build.sh
sh -n Cobra/scripts/exploratory/p5a/build.sh
diff -u Cobra/runs/_tools/Directional/include/directional/integrate.h Cobra/scripts/exploratory/p5a/integrate_weighted.h
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
git diff --stat
```

The shell syntax check passed; the header diff contains the declared weighted-interface change; the clone is clean at the declared pin. The historical handoff predates this checkpoint; the current explicit user request controls.

Focused `rg`, `rg --files`, `nl -ba`/`sed`, `head`, `wc -l`, `ls`, `du -sh`, `cat` and a standard-input Python count calculation inspected the complete two implementation modules, both test files, both drivers/build script, the modified integration header, public case/solver/clean records and public source/build inventories. Supporting reads covered `test_surfaces.py` (limits/aspect/diagonal/departure), `coverage.py` (intersection/refinement/fixed-corner checks), `planarize/constrained.py` (defaults, callback, locks, normals), the P0/P1/P1b/P1c source/evidence helpers, pinned `setup_mesher.h`, Eigen `COPYING.README`, installed GMP/GMPXX headers and the unused OFF-writer header. The public bundle is about 28 MB. No manually targeted read included `tests/rhino/` or restricted roof arrays.

Some initial combined reads were truncated; decisive spec, code and review sections were reread in smaller ranges. One optional inventory glob had no match, a lookup of `Directional/LICENSE.MPL2` found no file, and a process-status attempt using `ps`/`pgrep` was denied by the sandbox. None was used as positive evidence. The test runner initially printed sandbox `sysctl` permission notices; its final result is recorded above.

Reviewed SHA-256 identities:

```text
spec:              cdbaaee7be303f47dd3b64e5bb35d7f498bbdd7ed292f6dc0b9e6c3cad06d4b0
field_mesh.py:     9f359e7460be2268a1107dcaa4cad4a1b4c8f9f6164612815d3c1a69cb0f2eb4
increment12_p5a.py:e14379691a973343b881aaa41a8b11c9bb72a73a2df7110ee5e31fb1c73109ee
design_field.cpp:  9026b6cb005d979a544996d64e571ff47ca91be12bd897e0365ee6726320b2be
field_to_mesh.cpp: c7a3da7173f15a64d48436c662977a81b7a45d83cbe882de18062d034946b622
weighted header:   7d2ed18c28c5d73dcc125dacf9a17403370cf6b1e5ed45a593a98aa68d736711
```

Final checks reread and hashed the reviewed files, checked the report structure/wording and confirmed that the final short repository-status listing matches the initial listing. The six reviewed source/spec identities above were unchanged. `.agents/review-log.md` was not edited; this verdict is delivered only at the requested temporary path. Probe/log and verdict hashes were recorded by `shasum -a 256` after writing.

## 2026-10-30 — Increment 12 / P5a implementation and results review 2

**REPAIR REQUIRED**

| Review-1 finding / exit criterion | Verdict | Evidence from review 2 |
|---|---|---|
| Finding 1 — collinear remainder | Partly resolved | The original K_T4 defect is fixed: 88 quads / 62 positive-area triangles reach solving in `..b`. Straight-side, tilted-plane and renumbering regressions were added. The replacement ear predicate also changes the frozen first-valid-ear rule; new finding 6. |
| Finding 2 — best-fit plane | Resolved | `best_fit_2d` uses the centred SVD's least-squares normal, with winding orientation. The warped-polygon regression checks this plane. |
| Finding 3 — statuses / transitions | Not resolved | Original `false_stop` is rejected. A fabricated clean-up failure and a missing mesher stage still pass; new finding 1. |
| Finding 4 — mandatory evidence / identity | Partly resolved | Missing triangulation, mesher evidence and saved harness entry now fail; OFF is rebuilt. Program inventory and preparation metadata remain unchecked in important places; new finding 3. |
| Finding 5 — summaries / diagnostics | Partly resolved | Original summary and diagnostics attacks now fail; fresh rows, gates and coverage are re-judged. Fractional counts, contradictory paired solver records and impossible timing still pass; findings 2 and 4. |
| Finding 6 — rounds / exact integers | Partly resolved | Text matching now rejects fractions; round IDs, bad-triangle IDs, shapes and edge tables are checked. NPZ integer fields and JSON counts still admit fractions; finding 2. |
| Finding 7 — budgets / resume | Partly resolved | Start/end logging, timeout minimum charges, the separate solve allowance and rejection above the allowance are improvements. Consistent zero charges, incomplete ledger inventories and parent-error accounting remain wrong; findings 4–5. |
| Finding 8 — saved measures / steps | Resolved for the completed repaired evidence; failure paths remain qualified | Raw counts precede restoration; `clean_steps.npz`, face maps, per-panel diagonal/validity arrays and explicit solver defaults are present and replayed. The private supplement supplies the historical roof aggregates. The blanket claim about every failure path is too broad; findings 1 and 5. |
| Finding 9 — regressions | Partly resolved | Substantial targeted coverage was added, including the original attacks and real-driver field failure. Stand-in root/timeout/crash tests are honestly disclosed. The new false passes below require focused regressions. |
| Finding 10 — Results | Numerical/reporting corrections resolved | Table values, first-versus-repaired disclosure, original K_T4 diagnosis and quad-subset qualification agree with evidence. The blanket repair-completion claims remain too strong, especially “no ... tolerance ... changed”; finding 6. |
| Finding 11 — dependency inventory | Resolved within P5a's scope | `DEPENDENCIES.md`, Eigen notices, source/flag/compiler/program build record and the effective GMP conversion route are retained. This is not distribution approval. |
| Exit 1 — five K pipelines | Met by the retained `..b` geometry, with frozen-rule qualification | All five integrate fold-free at round 0, mesh, clean up and pass setup. The first run's K_T4 failure is retained. This supports the literal Results statement about reaching solving; it does not settle finding 6 or grant the whole checkpoint. |
| Exit 2 — solve results reported | Met numerically | Ten public solves: four `QUALIFYING_ONLY`, six `NOT_SOLVED`, zero `SOLVED`. Failed gates and rounded flatness agree with the re-judged geometry. |
| Exit 3 — C / B / roof reported | Met within stated privacy limit | Historical roof scores and `FOLDS` statuses agree with allowed JSON; historical replay passes. Supplement supports the printed aggregate numbers and is explicitly post-run. Distances were not independently recomputed from private geometry. |
| Exit 4 — licences / nothing GPL-only | Met for the declared route | Local inventory and retained notices support the declared MPL / GMP dual-licence route. No shipping or full linked-binary licence audit is implied. |
| Exit 5 — verification / regressions / independent verdict | Not met | Required official verifier commands pass, but full refreshed-hash copies still produce false PASS. Canonical suite and earlier public P1c verification are recorded below. |
| Frozen rules / Class B boundary | Not met | Export gates, case matrix, weights and numerical budgets were not loosened. The new geometric ear cutoff is not established as a rounding-only implementation detail. No advancement is approved. |

The negative scientific outcome is acceptable in principle. The blockers are executable verification failures and the clean-up rule issue below, not the absence of a `SOLVED` case. Under the user's stated final-repair boundary, this failed checkpoint returns to the human. The fixes below define the remaining requirements; they do not authorize another automatic repair round.

### Numbered findings

1. **Clean-up status reconciliation has a dead branch, and stage checking permits skipped stages.**

   **Location:** `Cobra/scripts/increment12_p5a.py:852–898`, `:1069–1081`, `:1181–1186`; Repair round 1 row 3.

   **Problem:** `_STOP_STAGE[status]` is a tuple, so comparing it to the string `"cleanup"` at line 1080 is always false. A replayed successful clean-up can therefore coexist with a claimed `SPLIT_ERROR`. Stage checking sorts the names and limits repetitions, but never requires the full prefix implied by a completed solve, or binds integration stage count to round count. Saved final evidence can be bypassed by a false stopped status.

   **Reproduction:** Full copies `false_cleanup` and `missing_mesher_stage` under `/private/tmp/cobra_p5a_attacks_review2/`. The former relabels K_T4 as `SPLIT_ERROR`, removes only its solve stage entries, reconciles charge/summary and leaves the actual successful `clean.json`, solver input and final evidence intact. The latter removes K_T1's mesher stage entries and reconciles charge/summary, retaining its successful extraction and solve. Both use the unmodified full verifier with both hash levels refreshed. Results are in the attack table below.

   **Concrete fix:** Compare the stop-stage tuple's stage element, enforce the required stage prefix and round/stage relationship, validate paired starts/ends and return outcomes, and reconcile retained completed outputs with stopped labels. Require clean/setup success before a solve or solve timeout. Add these two full-copy regressions. Keep statuses and all geometric gates unchanged. Correct the text's claim that the reconciliation is complete.

2. **Integer equality still depends on the saved file's type, and a loader silently truncates fractions.**

   **Location:** harness `:186–188`, `:202–213`, `:825–835`, `:1159–1161`; Repair round 1 row 6.

   **Problem:** `_same` is exact only when both operands already have integer types. `_same_tree` likewise applies floating tolerance when one JSON operand is a float. `_load_tri` converts `nu/nv` with `int()` before validation. The frozen rule explicitly requires identical IDs, indices and counts.

   **Reproduction:** `fractional_summary_count` changes only K_T1's summary quad count from 85 to `85 + 1e-11`. `fractional_npz` stores `side` as floats, adds `1e-13` to its first tag and adds `0.25` to `nu`. Both full verifications return `ok=true`, `errors=[]`, `flags=[]`. In contrast, the separate fractional matching attack now fails as required.

   **Concrete fix:** Validate integer fields according to their schema before casting; reject non-finite or fractional input and compare integer values exactly regardless of how they were serialized. Apply this to NPZ metadata/arrays and JSON counts as well as text matching/maps. Do not widen or tune any comparison tolerance. Add the two reproductions as regressions and narrow the text's current “whole numbers ... compared exactly” claim until it is true.

3. **Required identity inventory and preparation measurements are still self-declared in part.**

   **Location:** harness `:689–700`, `:1165–1168`, `:1208–1237`; Repair round 1 rows 4–5.

   **Problem:** Program checking iterates whatever keys `programs.json` happens to contain. An empty inventory performs no program digest checks. `prepare.json` is checked only for `length_ratio` and edge count; its triangle/vertex counts, `nu/nv` and target edge are not reconciled with rebuilt inputs.

   **Reproduction:** `missing_program_inventory` replaces `programs.json` with `{}`. `prepare_metadata` changes K_T1 preparation vertices to 999999, triangles to 123, both grid counts to 999 and target edge to 1000, preserving the checked ratio/edge fields. Each is a full refreshed-hash copy; see the attack results below. The current build record does not cure an unchecked missing inventory or contradictory saved measurements.

   **Concrete fix:** Require the exact two driver keys and valid digests, and cross-check them against the retained/current build record and actual binaries. Rebuild the complete preparation record and compare all its fields using the frozen integer/float rules. Use the same checks before resume. Add both regressions; update the repair-completion wording.

4. **Solver record comparison does not reconcile its internal history or its time with the charged solve stage.**

   **Location:** harness `:672–686`, `:878–884`, `:1098–1130`; Repair round 1 rows 5 and 7.

   **Problem:** Comparing three values between two editable JSON records is not enough. The history check only rejects too many saved steps, not an impossible iteration count, contradictory stop/termination labels or incompatible timings. Stage/log agreement does not bind either record to `solver.json` or its step timestamps. Overruns within 1.1 times a slot also receive no promised flag.

   **Reproduction:** `zero_charge_consistent` sets stage durations, matching end-log durations, round times and charges to zero, leaving positive solver seconds and timestamps intact. K_T1 still records 62.35 solver seconds. `solver_pair` changes K_T1 solver seconds and iterations to 999999 and stop to `fabricated stop`, changes the duplicate case stop/iterations to match, and leaves `termination="converged"`, 120 saved steps and the 200-iteration configuration unchanged. See the full-verifier outcomes below.

   **Concrete fix:** Reconcile solver seconds and monotone step timestamps with the measured parent solve interval, allowing only their recorded rounding; check the configured iteration bound, step numbering/count and stop/termination/deadline consistency according to the solver's actual termination paths. Reject negative/non-finite durations and impossible charges; emit the specified overrun flags. No new solve is needed to detect these contradictions. State explicitly that consistency checks do not independently reproduce a termination claim without rerunning the solve. Add both attacks as regressions.

5. **Resume accepts a missing required file when its ledger key is removed; parent errors lose unfinished-stage charges.**

   **Location:** harness `:689–709`, `:752–770`, `:773–780`, `_charged:672–686`; Repair round 1 row 7.

   **Problem:** Resume checks only file keys still present in the ledger and does not validate the complete inventory or completed-case consistency. The new parent exception handler reconstructs only ended stages, then charges that incomplete list; it loses the stage that had started but not ended.

   **Reproduction:** The original invalid-digest resume attack is rejected. The separate full copy `resume_missing_entry` deletes K_T1's `final.txt` and its ledger file key, removes the manifest and calls `create(..., resume=True)`. No new cases run; it accepts and reseals `complete=true`, `k_pipeline_passed=true`. The controlled synthetic parent-error probe writes a field start then raises an ordinary exception. `create()` records `ERROR` but charges 0 seconds; charging its retained start log correctly gives 120 seconds. The generated bundle's verifier fails with “no stage was recorded”.

   **Concrete fix:** Compare the complete actual/required file inventory and validate every completed case before continuing or sealing a resumed folder. Reconstruct and account for a pending stage in parent-error handling, preserve already recorded round history, and retain enough stage information to verify the honest error record. Add omitted-key resume and error-after-start regressions. This needs no numerical retry or budget change.

6. **The new `1e-12 × size²` ear cutoff changes which valid ear is first.**

   **Location:** `Cobra/src/facade_copilot/field_mesh.py:31`, `:478–509`; spec step 4.4 and `:689–693`.

   **Problem:** Blocking a point truly on an ear boundary and validating the terminal triangle are legitimate repairs. Calling every positive turn below a fixed size-based threshold “rounding” goes further. It skips well-resolved valid ears and changes connections under the frozen first-valid-ear rule. It is not an export-gate relaxation, but that alone does not make it a neutral implementation detail.

   **Reproduction:** In metres, use vertex IDs 0–4 at `100 × [(1,0,0), (2,1e-13,0), (2,2,0), (0,2,0), (0,0,0)]`, face `[0,1,2,3,4]`. This is a simple convex planar polygon. The first ear is `[4,0,1]`, with no other vertex inside it, positive cross product `1e-9 m²` and area `5e-10 m²` (above the unchanged `1e-12 m²` triangle gate). Projection gives cross product about `1.000444e-9`, while the new cutoff is about `4e-8`. The implementation skips it and starts with `[0,1,2]`. The projection error here is about `4.4e-13`, far smaller than the positive turn being rejected. The probe saves this reproduction without changing repository code.

   **Concrete fix:** Preserve the frozen first-valid-ear rule using robust predicates with a justified floating-error bound and an appropriate higher-precision/uncertain-case fallback, including projection error. Retain boundary vertices and the terminal-triangle check. Do not select another arbitrary cutoff from the observed cases. Add this well-resolved shallow-ear regression alongside the collinear one. If a deliberate near-collinear geometric policy is desired, it is a prospective amendment for the human, not certification of unchanged rules. Correct “no ... tolerance ... changed” and the assertion that this is only a code detail. Preserve both public folders. If corrected clean-up changes solver inputs, fresh disclosed downstream evidence is needed; verifier-only repairs do not require new solves.

### Items for the human

- This checkpoint fails the user's final repair boundary. Decide whether to stop or explicitly authorize further work against these bounded requirements. No later task is cleared.
- Triangle preservation is a separate method decision. Step 5 intentionally solves quads with `accept=None`; triangles sharing moving vertices can flip despite triangle-only locks. A future whole-mesh retention strategy, different constraints or representation needs a new prospective specification. Keep the facing gate and these negative results.
- The roof is an honest negative result for this fixed route. A different field/integration method would be a new experiment. Do not extend rounds, raise the cap, mesh a selected lower-score round or retry the same roof to seek success.
- A deliberate minimum-turn/near-collinear policy would change the clean-up design. It must not be approved retrospectively merely because `..b` gets K_T4 through. The implementation option is to retain the frozen rule with numerical predicates justified independently of these results.

### Non-blocking points and scientific scope

- The Results table is faithful to the retained records. Exact charges are 284.35 s for `..b`, 253.55 s for the first public run and 491.59 s for the roof. The first K_T4 still records `TOPOLOGY_ERROR` for `[143,128,127]`; `..b` records `QUALIFYING_ONLY`. The text correctly discloses the repeat as repaired evidence, not an independent sample.
- “Criterion 1 is met in `..b`” accurately describes all five retained K cases passing the pipeline and setup. It must not be read as resolving the predicate/frozen-rule issue or the independent checkpoint. No whole surface is solved.
- I independently count 2 / 22 / 5 / 4 final reversed retained triangles for K_T1 / K_T2 / K_T4 / C_T4. All four fail only triangle facing. Their maximum vertex displacements are approximately 1.958 / 0.944 / 0.404 / 0.404 m; K_T1 and K_T2 have no sliding vertices. The statement that flatness concerns the quad subset is necessary and correct. The P1c comparison remains descriptive, with different connections and locks.
- The six other public cases record “no acceptable step” at 8–28 iterations and remain near their starting flatness. Feasibility is unknown; these data do not establish a solver regression or a mathematical impossibility.
- Reusing the historical roof fold result is justified for the numerical path reached. Comparing current code with the first public run's archived common source shows unchanged triangulation, constraints, fold/seam rules, weight update, roof adapter, field driver and weighted integration header. The integration driver changed match-only error reporting and marker-file writing, plus a later mesher description; its numerical integration/fold computation is unchanged. “Numerical rules unchanged” is more exact than saying all stage code bytes are unchanged. No roof rerun is required for the downstream repairs reviewed here.
- `--historical` clearly says it checks integrity, saved sources and field/integration replay with current programs, while not re-judging clean-up or solves. It flags earlier code and programs. Its PASS is not current-implementation certification; it also skips current plan/stage/accounting and rebuilt-summary checks. That limitation should remain explicit wherever historical PASS is cited.
- The permitted roof JSON and supplement agree with the two eleven-round score sequences, 13,158 triangles, cap of 1e6, 32 / 27 interior singular points and all printed rounded within-2-m percentages. Inspection of `fold_diagnostics.py` confirms Euclidean 3D distance from each folded-or-zero triangle centroid to the nearest interior singular vertex, with the union of those triangle categories as denominator, for every round. I did not run that script on private data or recompute distances from private geometry. The supplement supplies reported aggregate evidence, not an independent distance reproduction or a causal test.
- The earlier non-blocking seam-order caveat remains: extraction can precede the parent's seam check and affect a failure label. B's nearest-polyline-segment tangent is now explicit and matches unchanged code. Face checking now precedes `NO_QUADS`, final corner usage is checked, and approximate interior UV reporting is labelled.

### Commands run and results

All commands ran from `/Users/apple/Desktop/DEV/maxwell` unless they explicitly change directory. Every authored file and every attack copy is under `/private/tmp`. No repository edit, commit, build, install, network operation or new planned-case attempt was performed. Test runners made their ordinary temporary files. The repository status comparison showed no change.

For the private roof I ran only the requested historical verifier and manually read only its `results.json`, `attempts.json`, two `case.json` files and the supplement's `fold_diagnostics.json`. I did not open `tests/rhino/`, inspect private array/function files, copy private geometry or run the diagnostic script on the roof.

Canonical command, exactly as `.review-test-command` declares:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **569 passed, 1 warning in 786.00 s (13:05)**. The warning concerns the sandbox preventing writes to `/Users/apple/.pytest_cache/v/cache/nodeids`; it is not a test failure. Initial `sysctl` permission notices were also environmental. No test was skipped or failed. Final returned test output is saved in `/private/tmp/cobra_p5a_review2_canonical.log`.

Required evidence commands (absolute interpreter, fresh processes):

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030b
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030 --historical
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_roof_20261030 --historical
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B Cobra/scripts/increment10c_p1c.py --verify Cobra/runs/increment10c_p1c_20261028b
```

All exit 0. `..b`: `VERIFY PASS`, no flags. Each historical folder: `VERIFY PASS`, with three flags: restricted historical scope, six source-inventory differences, and the earlier `field_to_mesh` program (current program used for replay). Earlier public P1c: `VERIFY PASS`. Logs are `/private/tmp/cobra_p5a_review2_verify_b.log`, `cobra_p5a_review2_verify_first.log`, `cobra_p5a_review2_verify_roof.log` and `cobra_p5a_review2_verify_p1c.log`. Earlier private P0/P1/P1b folders were not replayed under this privacy boundary; the broad earlier-evidence criterion is qualified accordingly.

Independent probes and full-copy attacks:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_review2_probe.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_review2_attacks.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_review2_extra_attacks.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_review2_resume_probe.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/cobra_p5a_review2_lifecycle_probe.py
```

All exit 0; an attack script's successful exit means it completed the experiment, not that the verifier behaved correctly. Each verification attack starts from a full copy of `..b`, retains all ten public cases, refreshes the per-case file hashes and complete manifest, and calls the unmodified full `verify()` function. No acceptance code, plan or case matrix is patched. Copies and per-attack JSON results remain in `/private/tmp/cobra_p5a_attacks_review2/`; corresponding scripts/logs retain the exact edits. Runs were grouped concurrently, so elapsed times are under shared load and are not performance claims.

| Full-copy attack | Full verifier result | Seconds |
|---|---|---:|
| `false_stop` | Rejected as required | 192.09 |
| `missing_inputs` | Rejected as required | 185.47 |
| `required_evidence` | Rejected as required | 192.10 |
| `missing_source` | Rejected as required | 197.90 |
| `summary` | Rejected as required | 178.96 |
| `diagnostics` | Rejected as required | 181.75 |
| `fractional_matching` | Rejected as required | 160.05 |
| `zero_charge` | Rejected as required | 177.12 |
| `zero_charge_consistent` | **FALSE PASS — no errors or flags** | 169.59 |
| `missing_program_inventory` | **FALSE PASS — no errors or flags** | 168.11 |
| `prepare_metadata` | **FALSE PASS — no errors or flags** | 169.98 |
| `false_cleanup` | **FALSE PASS — no errors or flags** | 161.45 |
| `missing_mesher_stage` | **FALSE PASS — no errors or flags** | 129.43 |
| `solver_pair` | **FALSE PASS — no errors or flags** | 125.03 |
| `fractional_npz` | **FALSE PASS — no errors or flags** | 144.69 |
| `fractional_summary_count` | **FALSE PASS — no errors or flags** | 144.68 |

**8 false passes out of 16 full-verifier attacks.** The original damaged-digest resume attack was also repeated on a complete copy and rejected before any launch. The omitted-file-and-key resume variant was accepted/resealed; the controlled parent-error probe recorded zero instead of the 120-second pending slot. These two lifecycle results are separate from the full-verifier attack count.

The public geometry probe exited 0 and produced the numerical checks quoted above. Its roof inspection reads only the permitted JSON. Additional standard-input Python commands checked historical/public charges, K_T4 status, raw degree counts, solver-history/timestamp consistency, and equality of archived common upstream definitions; all exited 0. They performed no solve. Probe logs are `/private/tmp/cobra_p5a_review2_probe.log`, `cobra_p5a_review2_resume_probe.log` and `cobra_p5a_review2_lifecycle_probe.log`.

Read-only inspection used `pwd`, `git status --short`, `git diff --numstat`, focused `git diff`, `rg`, `rg --files`, `cat`, `head`, `tail`, `sed -n`, `nl -ba`, `ls`, `diff -u` and `shasum -a 256`. It covered the named policy/spec/review files, complete P5a modules/drivers, both test files, build/inventory/diagnostic files, public saved source/build/notice/case/solver records, and supporting solver/source-inventory functions. Some large combined outputs were truncated; decisive ranges were reread in focused calls. `sh -n Cobra/scripts/exploratory/p5a/build.sh` exited 0 (syntax only; no build). The pinned Directional clone is clean at `25738730958f0bfa68289ae628a5cd3c4b719d61`. `diff -u /private/tmp/cobra_p5a_review2_status.txt <(git status --short)` exited 0.

Reviewed SHA-256 values:

```text
81b03c59e7ed31d67397cb1f3624eefc5962d95352618b28810a56400927133a  Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
49fcc89d7bfb29dcfc97d84c686b82149aeb689e5e6cfd9271e09d97d58b51e9  Cobra/src/facade_copilot/field_mesh.py
c0c8a27a1e3b544dabb89ea307698850b65e1d2e40a6657be05f3946bdeadc5e  Cobra/scripts/increment12_p5a.py
9026b6cb005d979a544996d64e571ff47ca91be12bd897e0365ee6726320b2be  Cobra/scripts/exploratory/p5a/design_field.cpp
da69008f6bc25e6a35797f7f8d4088236894fec5cf53024a1297c33efa6948d7  Cobra/scripts/exploratory/p5a/field_to_mesh.cpp
7d2ed18c28c5d73dcc125dacf9a17403370cf6b1e5ed45a593a98aa68d736711  Cobra/scripts/exploratory/p5a/integrate_weighted.h
```

## 2026-10-31 — Increment 12 / P5a implementation and results review 3

**REPAIR REQUIRED**

| Review-2 finding / frozen exit criterion | Verdict | Evidence |
|---|---|---|
| 1. Statuses, stage sequence and clean-up reconciliation | Partly resolved | The dead clean-up comparison is fixed and the original missing-stage attacks fail. Return outcomes and completed final evidence behind an `ERROR` still need enforcement; findings 2–3 below. |
| 2. Whole numbers before casts and in summaries | Resolved for the bounded findings | Both original fractional attacks are rejected. `_same` and `_same_tree` now require integer kinds when either expected operand is an integer; triangulation fields are compared before `_load_tri` casts metadata. |
| 3. Program inventory and preparation metadata | Resolved | The exact two program keys, actual binary digests and build-record entries are required. The whole preparation record is rebuilt. Both original attacks are rejected. |
| 4. Solver history, stop and time consistency | Partly resolved | The original impossible paired record and zero-charge attacks fail. A different impossible stop and non-finite step times still pass; finding 1. The new limitation about not reproducing termination without a solve is appropriate, but does not excuse contradictions that can be checked without one. |
| 5. Resume and parent faults | Partly resolved | Both damaged completed-case resume probes are refused before any case launch. Field-start parent faults are now charged their full slot and verify. An integration-start parent fault is charged correctly but cannot verify; finding 4. |
| 6. Frozen first-valid-ear rule | Resolved | The arbitrary ear cutoff is removed. Exact rational predicates on stored coordinates and the computed best-fit normal agree with an independent exact projection implementation on the shallow-ear polygon, K_T4, 44 synthetic variants and all 53 public polygons sent to clipping. Boundary vertices and the terminal triangle are preserved. |
| Exit 1. Five K controls reach fold-free integration, mesh, clean-up and setup | Met by the retained `..c` computation | All five reach solving from round 0. K_T4 has 88 quads and 62 triangles. The first folder's failed K_T4 remains historical. |
| Exit 2. Solve statuses and gates honestly reported | Met for the actual retained numerical results | Four `QUALIFYING_ONLY`, six `NOT_SOLVED`, no `SOLVED`. Re-judged values agree with the Results table. The verifier gaps do not themselves establish that these actual results are false. |
| Exit 3. C/B/roof outcomes reported | Met within the privacy boundary | All cases are reported. Both roof cases stay `FOLDS` through round 10. Permitted JSON supports the score sequences and post-run aggregates; private distances were not independently recomputed. |
| Exit 4. Licence inventory / no GPL-only part in the declared route | Met within P5a's scope | Retained dependency table, notices and source/compiler/program build record support the stated MPL and GMP dual-licence route. This does not approve distribution. |
| Exit 5. Canonical suite, evidence verification, independent checkpoint | Not met | Required official verifications pass, but the refreshed-hash attacks below return real false PASS within the verifier's stated scope. Canonical result is recorded below. |
| Frozen settings and Class B boundary | Numerical settings preserved; checkpoint fails | No gate, case, weight, round limit or budget has been loosened. All 10 `solver_input.npz` and all 10 `final.txt` files in `..c` are byte-identical to `..b`. No further P5a repair or later task is authorized by this review. |

The negative scientific result is acceptable. The remaining blockers concern contradictory evidence and failure handling. Under the user's final-round instruction, this verdict **stops P5a for good**. The concrete corrections below explain the defects; they are not authority for another repair round.

### Numbered findings

1. **The solver consistency check still accepts impossible termination evidence.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1138–1160`; `Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md:730`. The solver's actual loop/termination paths are in `src/facade_copilot/planarize/constrained.py:600–662`.

   **Problem:** Membership in a list of stop names and an upper bound on iterations do not enforce the meaning of the chosen stop. `max_iters` can only follow exhaustion of the configured 60 + 140 iterations, yet the check accepts it at 120. The time comparisons also never require each step timestamp to be finite; NaN makes every relevant ordering/range comparison false.

   **Reproduction:** In the full `solver_max_iters` copy, change only K_T1's `solver.json` `stop` and `termination` from `converged` to `max_iters`, and its duplicate case stop to match. Leave its 120 iterations, 120 saved steps, times, settings and geometry unchanged. Rebuild the summary and both hash levels. Unmodified full verification returns `ok=true, errors=[], flags=[]`. The `nan_step_times` variant replaces the saved timestamps with NaNs without changing their count. Detailed results are in the attack table below.

   **Concrete fix:** Enforce the necessary conditions of each actual termination path, including equality to the configured iteration budget for `max_iters`, and require finite, nonnegative solver duration and every timestamp before ordering/range checks. Keep the explicit distinction between internal consistency and independently rerunning termination. Add these focused regressions and correct the text's blanket “impossible times are refused” claim. No numerical retry or tolerance change is needed to detect these contradictions.

2. **A generic `ERROR` still bypasses completed final-mesh validation.**

   **Location:** harness `:901–903`, `:1242–1247`, `:1276–1281`; spec saved-evidence checks 5–6 and Repair round 1 rows 3–5.

   **Problem:** For `ERROR`, stage checking requires only that the message start with the last stage's name. A retained successful solve, successful solver record and complete saved gate/measure claims can coexist with that label. `_verify_final` then runs only for `GEOMETRIC` statuses. This is the same kind of status-based evidence bypass raised in review 1, through the generic error path.

   **Reproduction:** `error_invalid_final` changes K_T1's case and ledger to `ERROR`, with `why="solve: controlled fault"`, and replaces `final.txt` with one row `0 0 0`. Its completed solve stage, successful solver record and original gates/measures remain. Rebuild the summary and hashes; the complete verifier accepts the contradictory evidence. This changes neither code nor the field, integration, extracted mesh or solver input. The result is not a wholesale rewrite.

   **Concrete fix:** Reconcile an error with the stage and the completed records that exist. An error during parent-side postprocessing can be honest, so do not prohibit that path. Validate any retained completed final output against its input and retained numerical claims, or explicitly represent it as incomplete/unjudged without retaining certified geometry claims. A changed status must not suppress schema, shape and measurement checks on a claimed completed result. Add a full-copy regression and narrow the repair-completion wording.

3. **Saved driver outcomes can contradict successful stages without detection.**

   **Location:** harness `:881–948`, `:1018–1075`; driver `scripts/exploratory/p5a/field_to_mesh.cpp` exit/marker handling; spec saved-evidence check 6 and repair row `:727`.

   **Problem:** Stage/log equality checks only duplicate records; it does not bind a driver's exit code to the reported success. The round marker is mandatory but its contents are not reconciled during verification. These are recorded outcomes the harness itself uses to decide whether to continue.

   **Reproduction:** In `return_codes`, set the successful K_T1 field stage's `rc` to 10 (`FIELD_ERROR`) and its successful mesher stage's `rc` to 13 (`MESHER_FAILED`), in both `case.json` and the paired end-log events. Leave statuses `ok`, the successful pipeline and every numerical artifact unchanged. Refresh hashes. Full verification returns `ok=true, errors=[], flags=[]`. In `marker_counts`, replace the zero-fold round marker with `folded 500 zero_area 600` while its functions, round record and mesher stage still show fold-free extraction. See the attack results below.

   **Concrete fix:** Validate driver return codes against stage outcomes and case transitions, respecting that the integration marker is written before the driver's final exit and therefore its recorded integration `rc=None` is legitimate. Parse and compare the marker's fold/zero counts to the recomputed counts and the decision to enter meshing. Add local contradiction regressions. No driver rerun, new gate or adversarial code replacement is required.

4. **A real parent fault after integration starts still fails verification as an honest stop.**

   **Location:** harness `_round:481–495`, `_fault:528–542`, `_check_stages:908–915`, `_check_rounds:1018–1027`, `_replay_match:994–1012`, `_verify_case:1264–1275`; spec repair row `:731`.

   **Problem:** The exception handler now preserves the field record, closes the pending integration stage and charges its full 300 s. However, the verifier requires every existing `rNN` directory to be a completed round and tries to replay matching/integration from its missing files. `_round` creates that directory before starting the stage, so an ordinary fault in this interval produces evidence the same implementation cannot verify.

   **Reproduction:** On the unplanned synthetic D0 surface, let the real preparation and real field driver finish. Wrap `Stages.begin` in the temporary probe process so it first writes the real start event, then raises `RuntimeError` only when integration starts. The actual `_round` has already created `rounds/r00` and `weights.txt`; its numerical body has not started. `run_case` catches it through the real `_fault`; it preserves the field diagnostics, records `ERROR` at integration and charges field time plus 300 s. Full `verify()` fails with `the record has 0 rounds, the folder 1` and missing `rounds/r00/matching.txt`. The original field-start parent probe now passes. This later probe exposes the still-incomplete lifecycle handling, not a numerical integration failure.

   **Concrete fix:** Distinguish completed rounds from one legally begun, failed final round. Verify all completed stages/rounds, the pending round's stage/error/accounting and any partial files that actually exist; do not require completed integration output for a stage that failed before writing it. Retain failure visibility and prohibit continuation/retry. Add an end-to-end fault-after-integration-start regression. Correct “verifies as an honest stop” until the full path does so.

### Items for the human

- Apply the agreed stop: close P5a with this failed implementation checkpoint and preserve all three public folders and the private historical evidence. This review does not invite a third repair round.
- The next reviewed plan should address keeping triangles valid while quads move. The retained result is four flat quad subsets with flipped triangles, not a solved whole surface. Any changed representation, constraints or retention method is a prospective method choice; keep the facing gate.
- A different fold-free field/integration route on the roof is a new experiment. These data justify neither extending the existing stiffening budget nor choosing a favourable seen round or tuning the existing cases.
- Carry the general harness failure-handling and consistency defects into the next plan explicitly if that infrastructure is reused. Preserve the exact frozen criteria and this negative result; changing method does not retroactively pass this checkpoint.

### Non-blocking points

- The Results table and the numerical discussion are faithful to the actual retained evidence. K_T1/K_T2/K_T4/C_T4 have respectively 2/22/5/4 reversed retained triangles and fail only triangle facing. Their maximum movements are about 1.958/0.944/0.404/0.404 m. K_T1 and K_T2 have no sliding vertices. The other six stop with “no acceptable step” after 8–28 iterations. These observations establish neither infeasibility nor a solver regression.
- The exact-ear repair meets the bounded numerical request. The independent reference projects the original stored coordinates onto the computed least-squares plane using rational arithmetic, then uses 2D determinants. It agrees with the new 3D scalar-triple-product predicates. Review 2's shallow polygon starts `[4,0,1]`. K_T4 polygon `[126,141,142,143,128,127]` yields `[127,126,141]`, `[127,141,142]`, `[142,143,128]`, `[142,128,127]`, avoiding the old collinear remainder. No clean-up regression was found in the exercised geometry. The SVD normal itself remains a floating computation, as disclosed by “exact on the stored coordinates”.
- All 20 claimed byte identities hold. The `..c` public charge is exactly 286.30 s; the historical roof charge is 491.59 s. Repetitions are correctly disclosed as the same computation, not independent samples.
- Roof JSON supports scores C `[71,120,103,91,76,111,54,60,59,53,55]` and B `[57,94,56,45,99,52,30,33,54,44,25]`, 13,158 triangles, the 1e6 cap, 32/27 interior singular points and the printed rounded within-2-m shares. The diagnostic source uses straight-line distance from each folded-or-zero triangle centroid to the nearest interior singular vertex. I read only the permitted private JSON, did not run the diagnostic on roof arrays, and did not independently reproduce those distances. The causal caution is appropriate.
- Reusing the historical roof outcome is supported for the numerical stages reached. Comparison against the first **public** folder's archived common code confirms unchanged triangulation, constraint, fold/seam and weight-update functions, roof adapter, field driver and weighted integration header. Later marker/error-reporting edits do not establish a changed numerical route. No roof rerun is needed for the downstream repairs examined here.
- Historical PASS remains a limited result: integrity, saved sources and field/integration replay with current programs. It skips current clean-up/solve certification, stage accounting, current settings and summary reconciliation. The Results text now states those limits. The ordinary commands' PASS does not cure the demonstrated false passes.
- The real root-conversion failure is still tested with a stand-in; the real field-solve failure is exercised through the real driver. The parent's seam check still follows the driver's extraction and can affect a failure label; no seam fault is present in this evidence. These disclosed limits are not new blockers.

### Commands run and results

All commands ran from `/Users/apple/Desktop/DEV/maxwell` unless they specify `Cobra/`. Authored scripts, reports and attack copies are under `/private/tmp`. No repository source or evidence was edited; no commit, build, installation, network access or new planned-case solve was performed. The fault probes use the unplanned D0 test surface. Repository status before and after is identical. `.agents/review-log.md` was not edited, as requested.

The canonical command was read from `.review-test-command` and executed unchanged:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **583 passed, 1 warning in 969.71s (0:16:09)**. Full log: `/private/tmp/cobra_p5a_review3_canonical.log`. Initial `sysctl` sandbox notices did not prevent execution; any pytest warning is retained in that log.

Required verifier commands (each used `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`):

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030c
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030b --historical
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_20261030 --historical
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment12_p5a.py --verify Cobra/runs/increment12_p5a_roof_20261030 --historical
```

All exited 0. Current `..c`: `VERIFY PASS`, no flags. Historical `..b`: PASS with the explicit historical-mode warning and two changed source files. First public and roof: PASS with historical-mode warnings, six changed source files and earlier-program/build-record flags. Logs are `cobra_p5a_review3_verify_{c,b,first,roof}.log` under `/private/tmp`.

Reproducible review scripts (same absolute interpreter):

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_attacks.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_combined.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_extra.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_lifecycle.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_direct.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_parent_real_round.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_evidence.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5a_review3_ears.py
```

All scripts exited 0; their findings, rather than the script exit status, are the verification results. Logs have the matching `cobra_p5a_review3_*.log` names. Scripts refuse/assume new output directories, so use fresh paths before reproducing them. No probe patches the full verifier. Every attack below starts with a complete public `..c` copy, refreshes every per-case digest in `attempts.json` and the full manifest, and calls unmodified `verify()` across all ten cases. Archive source, programs and numerical settings stay unchanged except in the deliberately removed-source/inventory attacks.

The eight requested review-2 attacks:

| Full-copy attack | Full verifier result | Seconds |
|---|---|---:|
| `false_cleanup` | Rejected as required | 166.18 |
| `missing_mesher_stage` | Rejected as required | 167.23 |
| `fractional_summary_count` | Rejected as required | 118.39 |
| `fractional_npz` | Rejected as required | 155.52 |
| `missing_program_inventory` | Rejected as required | 167.48 |
| `prepare_metadata` | Rejected as required | 176.52 |
| `zero_charge_consistent` | Rejected as required | 172.37 |
| `solver_pair` | Rejected as required | 158.62 |

All eight original attacks are now rejected. Repeated review-1 attacks and the separate matching check:

| Full-copy attack | Full verifier result | Seconds |
|---|---|---:|
| `false_stop` | Rejected as required | 158.34 |
| `missing_inputs` | Rejected as required | 151.69 |
| `required_evidence` | Rejected as required | 158.34 |
| `missing_source` | Rejected as required | 163.36 |
| `summary` | Rejected as required | 172.30 |
| `diagnostics` | Rejected as required | 172.28 |
| `zero_charge` | Rejected as required | 172.40 |
| `fractional_matching` | Rejected as required | 140.49 |
| `combined_required_evidence_fractional_matching` | Rejected as required | 100.98 |

New attacks of the same kind:

| Full-copy attack | Full verifier result | Seconds |
|---|---|---:|
| `solver_max_iters` | **FALSE PASS — no errors or flags** | 151.27 |
| `nan_step_times` | **FALSE PASS — no errors or flags** | 148.28 |
| `return_codes` | **FALSE PASS — no errors or flags** | 151.26 |
| `marker_counts` | **FALSE PASS — no errors or flags** | 148.29 |
| `error_invalid_final` | **FALSE PASS — no errors or flags** | 130.78 |
| `missing_cleanup_stage` | Rejected as required | 144.97 |
| `fractional_round` | Rejected as required | 130.23 |

**Five false passes in 24 full-copy verifier attacks.** Each false pass returned exactly `ok=true, errors=[], flags=[]`. Original copies/JSON outcomes are in `/private/tmp/cobra_p5a_attacks_review3/`; the exact combined review-1 probe is in `/private/tmp/cobra_p5a_combined_attack_review3/`; new copies/outcomes are in `/private/tmp/cobra_p5a_extra_attacks_review3/`.

The lifecycle script uses full public copies for both resume probes, with a launch sentinel: damaged digest rejected; deleted `final.txt` plus deleted ledger key rejected. No case was launched or folder resealed. The original field-start fault records `ERROR`, charges 120.00 s and verifies PASS. The later integration-start fault records the real field's 1.252 s plus its full 300 s pending slot (301.25 s after rounding), preserves the field diagnostics and fails verification for the incomplete round as described in finding 4. A separate direct probe reproduces that failure with a 301.10 s total. A third probe raises from the real `Stages.begin` hook, leaving the real `_round` and its already-written weights intact; it also fails on the incomplete round and missing matching output, with 300.95 s correctly charged. Synthetic outputs are in `/private/tmp/cobra_p5a_review3_lifecycle/`, `/private/tmp/cobra_p5a_review3_parent_integration_direct/` and `/private/tmp/cobra_p5a_review3_parent_real_round/`.

The evidence script checks public byte identities, counts, gate lists, flatness, triangle facing, displacements and solver stops, and reads only allowed roof JSON. The ear script performs the independent exact-plane projection/determinant comparisons described above. Standard-input Python helpers additionally confirmed identical K_T3/C_T3 solver input and final bytes, the printed roof aggregate percentages, and unchanged upstream common definitions against the first public source archive.

Additional checks:

```sh
# Collection only, executed from Cobra/ (other commands from repository root):
(cd Cobra && /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -m pytest tests/test_field_mesh.py tests/test_increment12_p5a.py --collect-only -q -p no:cacheprovider)
sh -n Cobra/scripts/exploratory/p5a/build.sh
git -C Cobra/runs/_tools/Directional rev-parse HEAD
git -C Cobra/runs/_tools/Directional status --short
git status --porcelain=v1
```

Collection: 135 tests, exit 0, confirming the count in the repair text. Build-script syntax: exit 0, no build run. Directional: clean at the frozen full pin `25738730958f0bfa68289ae628a5cd3c4b719d61`. Repeated `git status` output matches the saved initial listing.

Read-only inspection used `cat`, `rg`, `rg --files`, `sed`, `nl`, `head`, `tail`, `ls`, `wc`, `git diff --stat`, focused `diff -u` and `shasum -a 256` on the named policy/spec/review files, P5a modules/drivers/tests, local inventory/build records, public archived common sources and supporting solver functions. Source diffs exit 1 because they show the intended repairs. Large truncated reads were followed by focused decisive ranges. One optional `ps` inventory was denied by the sandbox and was not used as evidence.

For the private roof I ran only the requested historical verifier and manually read `results.json`, `attempts.json`, each `case.json` and the supplement's `fold_diagnostics.json`. I did not open `tests/rhino/`, any private triangulation/mesh/field/function files, or copy roof geometry into review outputs. I inspected the public diagnostic script but did not run it on the roof.

Reviewed SHA-256 values:

```text
e100b60c62f8d8df254087fbe15097058f5fb7039e7903f63f51d1e74dbe6d79  Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
eefaf8ca7eaee09e70c30bd39d47fed2421b1df8da16215782d7fa1c8a2b5149  Cobra/src/facade_copilot/field_mesh.py
fefa2c605e9de0363fcc09b58d4ea7141585494ea83957b1df3be5ef7e7d4e72  Cobra/scripts/increment12_p5a.py
9026b6cb005d979a544996d64e571ff47ca91be12bd897e0365ee6726320b2be  Cobra/scripts/exploratory/p5a/design_field.cpp
da69008f6bc25e6a35797f7f8d4088236894fec5cf53024a1297c33efa6948d7  Cobra/scripts/exploratory/p5a/field_to_mesh.cpp
7d2ed18c28c5d73dcc125dacf9a17403370cf6b1e5ed45a593a98aa68d736711  Cobra/scripts/exploratory/p5a/integrate_weighted.h
```


## 2026-10-31 — Increment 13 / P5b readiness review 1

**NOT READY**

1. **Define the off-mode replay and the complete common starting mesh.**

   **Location:** Part A, “Off”, “Cases”; Saved evidence; exit criteria 2–3 (lines 46–47, 71–74, 119–121, 130–133).

   **Problem:** The draft names only mode W, changes its locks, then refers to “two modes” and requires off-mode reproduction of `..c`. Removing the triangle rows from W does not restore P5a: the fixed/sliding assignment is also different. In `constrained.py:434–446`, fixed vertices determine which coordinate columns enter the step; new sliding vertices add outline equalities. Those changes alter the linear systems even with `triangle_faces=None`. Also, comparing only quad/triangle connections is insufficient to establish an unchanged starting problem. Starting coordinates, numbering, tags and chains matter.

   There is **no inherent obstruction to the byte gate** if it means the original `..c` problems with their original assignments. A genuine `None` branch can preserve the old row arrays, sparse matrices and arithmetic. The current solver and harness source bytes match their public `..c` archives. However, after Part 0 and the solver extension, the ordinary P5a verifier will reject those archives at its source check (`increment12_p5a.py:1312–1325`); historical mode deliberately skips solve certification. Neither is the requested numerical replay.

   **Concrete fix:** Name a baseline replay B, separate from W. B loads the immutable public `..c` solver inputs and chains, uses the original fixed/sliding/side assignments, projector, configuration and `accept=None`, calls the new solver with `triangle_faces=None`, and writes `%.17g` for byte comparison with the archived `final.txt`. Keep the original budgets and report a failed replay rather than substituting W's locks or widening the comparison. Record the reference artifact hashes and current replay code independently; do not rewrite old source inventories or claim that this passes P5a. W runs once per case with the declared new assignments and triangle rows. Require equality of ordered starting V, Q, T, numbering, tags/UV, chains and side curves against the reference, allowing only the named assignment changes and new triangle metadata. State that field/integration/mesher replay keeps P5a's existing comparison rules, while this solver-output gate is byte exact.

2. **Remove the false impossibility test for a small positive starting triangle.**

   **Location:** Part A, “Set-up checks”, lines 78–79.

   **Problem:** `A0 <= 1e-12 m²` does not imply that the final area gate is impossible. The proposed row imposes a relative lower bound, with no upper bound. A triangle starting at `5e-13 m²` can grow to `2e-12 m²` while keeping its normal and satisfying the area row. Calling that setup impossible would exclude a potentially feasible problem for a false mathematical reason. Conversely, merely starting above `1e-12` does not guarantee that the final absolute-area gate will pass after shrinkage.

   **Concrete fix:** Reject non-finite or zero starting areas because n0 and the normalization cannot be formed. Do not classify positive areas below the final threshold as impossible solely on that basis. Keep the final absolute-area gate unchanged and add the small-positive-triangle growth regression. If a numerical minimum starting area is intended instead, it must be explicitly defined as a restriction of this experiment, with an appropriate reason/status, before freezing; it is not a proof of infeasibility.

3. **Freeze a complete MIQ adapter, rather than a list of related helper names.**

   **Location:** Part B, “Conversion”, “Settings”, “Measure”; Saved evidence, lines 100–109, 122–124.

   **Problem:** The draft does not choose the MIQ overload or fully define its arguments. The known v2.4-era interface distinguishes a convenience path from a path supplied with combed directions, mismatch, vertex singularity information and seams. Naming combing, mismatch and cutting does not define the missing singularity construction or whether MIQ will recompute those data. Cutting/seam construction is also not itself an output corner-function array. The stated tutorial values omit rounding enablement and any additional rounding vertices or hard-feature constraints. Different legitimate choices can change the answer.

   MIQ returns UV coordinates and a separate triangle-to-UV index array, commonly named `UV` and `FUV`. Applying the fold formula to consecutive UV rows, or to UV indexed by the original F, would generally be wrong across cuts.

   **Concrete fix:** Specify one complete path and its exact calls: the ordered, oriented input V/F; X1 from the saved first gradient and X2 = n × X1 using that triangle's oriented unit normal; combing; the mismatch call's combed/uncombed flag; singularity flags/indices; seams; and one MIQ overload consuming those exact arrays. Declare every numerical/rounding argument, including whether integer rounding is enabled, any extra rounded vertices, and hard features (explicit empty lists if none). Define the corner array as `UV[FUV[f,k], :2]` in the original triangle/corner order, including any fixed convention conversion from finding 4. Require integer, in-range FUV with the expected shape, finite UV, saved input/output maps, and fresh fold/seam recomputation from those maps. Rebuild the conversion/mismatch/singularity/seam inputs in verification, rather than trusting saved derived arrays after their hashes are refreshed.

   **API limit of this review:** No libigl v2.4.0 headers/tutorial or CoMISo source are present in the inspected local tool tree. I did not download them. I cannot certify exact overload signatures, defaults, internal normalization, axis/sign convention, return/failure behavior or dependency pins from the tag name or earlier session notes. Resolve these by an authorized source-only preflight and update the draft before planned runs; stop if the actual interface differs structurally. The helper sequence and output form above are interface knowledge, not a new inspection of that tag.

4. **Establish MIQ's physical scale and orientation before using P5a's measure.**

   **Location:** Part B, lines 104–109.

   **Problem:** `gradient size = bounding-box diagonal / target edge` assumes a particular normalization inside MIQ. It is dimensionless, whereas the gradient of a dimensionless panel coordinate on a mesh in metres has units of inverse metres. For an objective directly fitting unit tangent vectors on the unscaled mesh, the target magnitude would be `1 / target edge`. The proposed ratio is justified only with the corresponding normalization of mesh coordinates. The tutorial's example value 30 does not establish that normalization.

   Likewise, anticlockwise input directions alone do not establish the order/sign of MIQ's returned coordinate functions. A fixed positive-area test is valid after a fixed, correct output convention is established. If the API systematically returns the opposite handedness, the current rule could classify an otherwise regular map as all folded. Reporting its reversed count would expose the issue but would not make the primary zero-fold comparison valid.

   **Concrete fix:** From the pinned source, write down the effective coordinate scaling and the mapping from the argument to approximate physical panel spacing. If the effective coordinates are `V/s`, the corresponding gradient target is `s/t`; identify the actual s rather than assuming it is the bounding-box diagonal. State that this controls intended density, not a guaranteed final edge length. Freeze a small right-handed planar cross-field check, outside the case matrix, and a geometrically scaled copy to check that meaning. Use these to verify a source-defined UV axis/sign mapping and require positive areas under the fixed convention. If the convention is opposite, specify a single fixed conversion before any planned case, then use it for every case and for seam checks. Never infer the convention from a planned output's majority sign or select the lower fold count. The published fold formula, near-zero threshold and quarter-turn/integer-shift seam test can then be reused without changing their tolerances.

5. **Fix the determinism probe and Part B's verification/failure contract.**

   **Location:** Saved evidence, lines 117–124; Part B budget; exit criterion 5.

   **Problem:** “A repeat run on a public case” leaves the case and comparison object open. That observation decides whether roof replay becomes required, so it cannot be chosen after seeing results. “As P5a” also does not fully describe the new lifecycle: in P5a a fold-free kept round proceeds to meshing and clean-up, whereas Part B explicitly stops at a parametrisation. A verifier needs to distinguish this successful evaluation from missing mesher evidence, and a timed-out or failed MIQ case from a completed map.

   **Concrete fix:** Name one public case now (for example K_T1), allow exactly one additional invocation solely for the determinism check, and define byte equality on the saved numerical UV/FUV and required conversion/cut data, excluding timings/log text. Keep the first result regardless of equality; do not choose a favourable repeat or another probe case. Declare the replay branch and its comparisons before running. Preserve the stated saved-output-only limitation if byte determinism fails, and never describe such a claim as independently reproducing MIQ's computation.

   Give Part B an explicit terminal stage/status mapping and required evidence for a completed map, folds/seam failure, MIQ failure, timeout, interruption and parent fault. State precisely what the 900 s covers and retain single-attempt accounting. Verify every completed output independently of its status, and verify a failed partial attempt without demanding nonexistent completed arrays. Do not inherit a requirement to mesh a fold-free MIQ output. Define refreshed-hash regressions for a substituted conversion, bad FUV/corner mapping, altered fold/seam labels and a completed output hidden behind an error.

6. **Make acquisition satisfy the repository's controls before any build.**

   **Location:** Part B, “Isolation”, lines 94–97; root AGENTS.md, external-resource rules.

   **Problem:** Recording download commits and self-computed digests before a build is necessary but insufficient under the supplied rules. The draft leaves the cmake package/version and fetched dependency identities open, and does not require publisher/integrity verification or quarantine before downloaded build code runs. CMake dependency fetching can retrieve and build code during configuration; recording it afterwards would miss the stated ordering requirement.

   **Concrete fix:** Declare a staged acquisition/build boundary. Pin the cmake distribution and libigl/dependency identities; inventory all dependencies actually selected by the build. Record purpose, primary/resolved source URLs, version/commit, licence/notices, timestamp, SHA-256, verification outcome and final location. Stage acquisitions in a fresh quarantine directory, inspect file/archive contents as applicable, and verify publisher signatures or independently published checksums where available before extraction/execution. Explicitly stop for the user if authenticity cannot meet the required risk level. Only then promote approved material into the isolated, ignored evaluation folder and build with recorded flags/tool identities; prevent unreviewed dependency fetches during that build. Complete acquisition before processing private inputs and run the roof evaluation locally without network access. This concerns the future plan only: this review authorizes and performs no acquisition.

**Non-blocking points**

- **P5a remains not passed.** The opening and Part 0 preserve review 3's stop. A new solver or MIQ result cannot repair that historical checkpoint. The failed scientific outcomes and the failed implementation checkpoint are correctly distinguished.
- **Part 0 captures all four outstanding findings.** Necessary stop/time conditions, status-independent final validation, driver/marker reconciliation, and one legally begun failed final round are all present. Its regression verdicts should mean contradictory records are rejected and honest faults are accepted with the proper charge and no retry. Use current-source valid control bundles that pass before mutation, so a source-identity rejection of an old bundle cannot masquerade as a repaired numerical check. This is particularly relevant once all P5a folders require historical mode.
- **The area row is mathematically correct.** With e = b−a, f = c−a and s = 2A0, its coordinate gradients are `J_a = (b−c) × n0 / s`, `J_b = f × n0 / s`, `J_c = n0 × e / s`; all auxiliary-normal/centre columns are zero. n0 and A0 must remain those of the starting triangle, including during fresh-row verification. A central-difference check on a perturbed synthetic triangle gave maximum absolute error `1.28e-10`. The seed row is 0.9 to rounding.
- **Existing solver machinery is compatible with that row.** Append it after the existing limit rows and leave those rows untouched. It participates in working-set prediction/release, nonlinear held-limit acceptance, merit and broken-limit restoration. With `limit_slack = 1e-6`, the accepted projected-area ratio is at least `0.099999`, rather than exactly 0.1, and remains strictly positive. Starting rows are held; their n0/A0 targets never move, so an accepted step cannot simply move a held triangle into the broken/restoration category. This protects facing relative to n0; it does not guarantee facing relative to the changing projected surface normal, the final absolute area, absence of crossings, or coverage. The unchanged independent gates are therefore necessary. No new margin or tolerance is needed merely to preserve positive projected area.
- **Freeing triangle-only vertices is structurally sound.** Problem allocates coordinates for every V0 vertex, not only vertices used by quads. Departure rows cover all active vertices. A new side slider receives the same two outline equalities as other sliders. Such vertices need no auxiliary quad normal and need not acquire fairness/edge rows. Tangential degrees with no other row are controlled by the existing positive step damping (`delta² I`), rather than making the step singular. A synthetic extra vertex with no quad had both departure rows and, when sliding, both outline rows. Triangle-only face interiors/midpoints still get no new departure samples; that is a declared limitation, not an implicit whole-face deviation guarantee.
- **The other setup checks remain sensible necessary checks.** With only corners fixed, boundary intervals run corner to corner; count only boundary edges belonging to quads in m and all sliding vertices inside the interval in k. Triangle-only edges contribute no minimum-length requirement. Preserve the all-fixed nonflat-quad and fixed-corner checks. Passing these checks does not establish feasibility.
- **Part A is a fair comparison of a joint new design.** Unlocking vertices and adding triangle rows are two changes together. Comparing their result with retained P5a outcomes is useful, provided the report names both changes and shows assignment counts/changed vertex IDs. It cannot identify the area row's isolated effect or establish that triangle flips caused the six early stops. A separate lock-only ablation is not required for this stated question. The four SOLVED targets are appropriately reported targets, not requirements for accepting the experiment.
- **The cross-field projection is a substantive change, already disclosed.** Replacing the second saved gradient by n × X1 makes the field perpendicular. A MIQ improvement would concern this fixed conversion plus the new integration route, not an isolated integration-method effect on an unchanged sheared field. Retaining the original and converted per-triangle vectors/angles makes the qualification assessable; summary wording need not block readiness.
- **Licence/isolation/privacy intent is appropriate.** The recorded user decision in `.agents/RUN_PLAN.md:44–47` permits the separate GPL evaluation; it does not approve product use or distribution. The full linked dependency inventory still needs the acquisition work in finding 6. The separate ignored tools, inherited separate private run folders, no extraction and local-only roof outputs respect the intended boundary. Keep every roof-derived array, log, count, image and report local. I opened no roof geometry or private evidence file.
- **“Blocking rows from the solver's record” is currently limited.** With `blocking_limit=False`, the existing record has active counts but not the full rejected trial/row identities available under the blocking option. Do not infer an early-stop cause from those counts. This is outside the required success criteria; disclose unavailable diagnostics rather than turning on a different solver mode.

**Commands run**

All commands used the repository root as cwd. Only scratch files under `/private/tmp` were written. No planned case, pytest suite, driver, build, install, network operation, commit or private geometry access was run. Commands quoted in the historical review log were read, not executed. No subagents were used.

Read-only inspection used the following commands, with focused `sed`/`nl` ranges to recover truncated reads:

```sh
pwd
rg --files -g 'AGENTS.md' -g 'INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md' -g 'INCREMENT_12_P5A_FIELD_TO_MESH.md' -g 'IMPLEMENTER_REVIEWER_PROTOCOL.md' -g 'ARCHITECTURE.md' -g 'TASKS.md' -g 'constrained.py' -g '*p5a*' -g '*p5b*' -g '!tests/rhino/**' -g '!Cobra/tests/rhino/**'
cat AGENTS.md Cobra/AGENTS.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
cat Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md
cat Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
cat Cobra/src/facade_copilot/planarize/constrained.py
tail -n 210 .agents/review-log.md
rg -n 'Increment 12 / P5a implementation and results review 3|^##|^###' .agents/review-log.md | tail -n 35
nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '1,310p'
nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md | sed -n '330,660p'
sed -n '4627,4785p' .agents/review-log.md
sed -n '330,400p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '651,730p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
rg -n 'Problem\(|def |solver|final.txt|historical|time.monotonic|seconds|elapsed|outline|fixed|source' Cobra/scripts/increment12_p5a.py
rg --files Cobra/runs/_tools -g '*miq*' -g '*cross_field*' -g '*singularit*' -g '*comiso*' -g '*LICENSE*' -g '*CMake*' -g '*cut_mesh*' -g '*igl*' 2>/dev/null | head -n 100
git status --short
test ! -f .agents/maxwell-cai-handoff.md || cat .agents/maxwell-cai-handoff.md
sed -n '330,398p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '651,745p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '1,230p' Cobra/scripts/increment12_p5a.py
sed -n '365,475p' Cobra/scripts/increment12_p5a.py
sed -n '680,730p' Cobra/scripts/increment12_p5a.py
sed -n '1120,1225p' Cobra/scripts/increment12_p5a.py
sed -n '230,370p' Cobra/scripts/increment12_p5a.py
rg -n 'libigl|miq|CoMISo|comiso|cmake' Cobra/DEPENDENCIES.md .agents/RUN_PLAN.md Cobra/scripts/exploratory/p5a/build.sh Cobra/runs/_tools/Directional/CMakeLists.txt
rg --files Cobra/runs/_tools/Directional -g '*miq*' -g '*cross_field*' -g '*cut_mesh_from_singularities*' -g '*find_cross_field*' -g '*frame_field*'
sed -n '35,105p' .agents/RUN_PLAN.md
sed -n '300,330p' Cobra/src/facade_copilot/planarize/constrained.py
rg -n 'def fixed_and_sliding|def setup_checks|def side_order|def fold|def seam' Cobra/src/facade_copilot/field_mesh.py
rg --files /private/tmp -g '*miq*' -g '*cross_field*' -g '*cut_mesh_from_singularities*' -g '*MIQ*' -g '!**/tests/rhino/**' 2>/dev/null | head -n 70
nl -ba Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md
sed -n '225,300p' Cobra/src/facade_copilot/field_mesh.py
sed -n '640,680p' Cobra/src/facade_copilot/field_mesh.py
sed -n '726,775p' Cobra/src/facade_copilot/field_mesh.py
rg --files /usr/local/Caskroom/miniconda/base/envs/facade-copilot -g '*miq*' -g '*cross_field*' -g '*cut_mesh_from_singularities*' -g '*igl*.pyi' -g '*igl*.py' 2>/dev/null | head -n 50
ls -la Cobra/runs/_tools
rg --files Cobra/runs/_tools -g '*.pyi' -g 'miq.h' -g 'miq.cpp' -g 'comb_cross_field.h' -g 'cross_field_mismatch.h' -g 'cut_mesh_from_singularities.h' -g '*igl*' -g '!**/eigen/**' | head -n 70
sed -n '1,100p' Cobra/ARCHITECTURE.md
sed -n '1,110p' Cobra/TASKS.md
sed -n '4179,4215p' .agents/review-log.md
sed -n '4448,4488p' .agents/review-log.md
rg -n '^def departure|^def limits' Cobra/src/facade_copilot/test_surfaces.py
sed -n '420,465p' Cobra/src/facade_copilot/test_surfaces.py
rg -n 'miq|gradient.size|gradientSize|singularityRound|roundVertices|doRound' Cobra/scripts .agents -g '*.md' -g '*.cpp' -g '*.h' -g '*.py' -g '!**/rhino/**'
sed -n '310,338p' Cobra/src/facade_copilot/test_surfaces.py
sed -n '1284,1333p' Cobra/scripts/increment12_p5a.py
ls Cobra/runs/increment12_p5a_20261030c/source/src/facade_copilot/planarize/
sed -n '1,65p' Cobra/scripts/exploratory/p5a/build.sh
sed -n '420,448p' Cobra/src/facade_copilot/planarize/constrained.py
sed -n '556,610p' Cobra/src/facade_copilot/planarize/constrained.py
sed -n '740,790p' Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md
sed -n '4780,4815p' .agents/review-log.md
rg -n 'def test_.*|_full_bundle|attack|nan|parent|fault|source' Cobra/tests/test_increment12_p5a.py | tail -n 85
rg -n '^def source_files' Cobra/scripts/increment09_preflight.py
```

The optional inventory search reported that `Cobra/DEPENDENCIES.md` and `Cobra/runs/_tools/Directional/CMakeLists.txt` do not exist. No MIQ implementation was found in the listed local locations; no network fallback was attempted.

The scratch check source was written by a shell heredoc to `/private/tmp/cobra_p5b_readiness_checks_1.py`, then run as follows:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_readiness_checks_1.py
```

Exit 0. It checks the independently derived area Jacobian on synthetic coordinates, gives the tiny-triangle growth counterexample, inspects existing departure/outline row support for a synthetic nonquad vertex, and compares only the public archived solver/harness source hashes with their current files. It does not invoke `solve_constrained` or any planned case.

This report was written by a shell heredoc to `/private/tmp/cobra_p5b_readiness_review_1.md`. Final report-format and repository-status checks are recorded below.

Final checks used the same absolute Python with `PYTHONDONTWRITEBYTECODE=1` and a standard-input helper to correct one sentence, assert the exact heading/verdict, six numbered findings, both trailing sections and balanced code fences, and compute SHA-256 values. Result: `Report format: PASS; required changes: 6`. A final `git status --short` matched the initial listing; repository changes were preserved.

Reviewed draft SHA-256: `0ac1bcacd2bcfe6917ace4bf38963cf8df8c96195a8bce28c2b5dd27fdcbd6c5`.
Scratch-check source SHA-256: `658def9f902d8fc6c3ce4946c2554003dfb1a2db3b7467c3d0386d8df6eb7e94`.

## 2026-10-31 — Increment 13 / P5b readiness review 2

**READY**

**Required changes:** None.

**Non-blocking points**

- **Review 1, change 1: resolved** (`Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md:66–87,106–123`). B explicitly restores the original fixed/sliding/side assignments, projector, settings, chains and `accept=None`. W changes the locks and adds triangle rows together. Both use the ordered reference starting arrays. This is an exact replay control plus a joint method comparison; it does not isolate the area row's effect. The fixed case list is ten cases in each mode, once each.

- **The byte gate is achievable in principle; no construction-level obstruction was found.** This corrects no conclusion from review 1, but supplies the further checks requested here. The current solver, P5a runner, P1b polyline helper, field-mesh module and public surface module all match their archived source files byte for byte. Python, NumPy and SciPy versions also match the reference environment. All 30 named reference files (`solver_input.npz`, `clean.json`, `final.txt` for ten cases) match their archived manifest digests.

  Loading the NPZ preserves the solver's starting floating values. For all ten cases, the saved fixed/sliding/side arrays equal the assignments rebuilt by `fixed_and_sliding`, and the ordered chains loaded from `clean.json` equal those rebuilt by `fm.chains`. These are the chains that determine the existing fairness and chain-limit rows; substituting other chains would change B.

  The original outline projector (`increment12_p5a.py:311–324`) uses the same sampled side curves, the same metre-to-millimetre conversion and `increment10b_p1b.poly_nearest`, whose equal-distance rule picks the lower segment. Every sliding entry has a valid side, no sliding vertex is fixed, and every output row is assigned. Repeated projection of the saved starting sliders is exactly equal and finite; the transverse direction can be formed. K_T1, K_T2 and C_T6 have no sliders. Nothing in this projector requires a fresh mesher run or introduces a random choice.

  All ten archived final arrays serialize back to their original bytes through `np.savetxt(..., fmt="%.17g")`. The text format therefore does not make the comparison impossible. With `triangle_faces=None`, preserving the old row arrays and arithmetic can preserve the same iterates and retained output. This is an implementable regression gate, **not a claim that the future replay has passed**. Sparse numerical computations and deadline behavior still have to be checked by the prescribed replay; a mismatch remains a failure, with no tolerance expansion or replacement baseline.

- **Review 1, change 2: resolved** (`:89–103`). Only a zero or non-finite starting triangle area prevents forming the row. A small positive area is allowed; the final absolute-area test remains separate. An independent synthetic check gives starting area `5e-13 m²`, final area `2e-12 m²`, and a passing relative-area row. This supplies the clear expected answer for the earlier requested growth regression. The stated Jacobian also agrees with central differences on synthetic coordinates: maximum absolute error `1.07e-10`. No solve was used for either check.

- **MIQ is honestly deferred, with no dangling Increment 13 gate** (`:7–11,20,129–134`). The plan identifies review 1's changes 3–6 as unfinished work for Increment 14. No MIQ conversion, scale, orientation, determinism probe, acquisition, build or roof result is required or claimed here. Readiness for Increment 13 does not approve that later plan or close those findings. The retained filename does not expand the stated scope.

- **The scientific gates are fixed before any run** (`:48–61,82,99–104,118–134`). The row uses fixed starting normals/areas and `mu=0.1`; the existing slack gives the stated `0.099999` accepted lower ratio. Settings, limits, independent gates and 600/660-second budgets are inherited from the fixed P5a rules. No lock-only variant, retry, case selection or post-result tuning is allowed. B's exact replay and the verification repairs are gates. W's outcomes, including the four named SOLVED targets, are reported results. There is no required scientific success that the new row makes impossible by construction. Its narrower protection relative to the starting normal is disclosed; the surface-facing, absolute-area, crossing and coverage checks remain necessary.

- **Reading the reference instead of rerunning earlier stages is sound for this question** (`:68–72,106–116`). P5b compares solvers on fixed extracted meshes. Repeating field construction, integration, meshing or clean-up would add upstream variation without testing the new solver. Ordered V/Q/T, tags, UV, numbering, assignments and chains are available in the saved reference; the new verifier must bind imported inputs to that reference and check the declared changes. Coverage still uses P5a's full-domain reference, not the extracted mesh as its own coverage target. The text expressly leaves upstream replay rules in P5a and makes no new claim that those stages were run or independently reproduced here. The implementation can represent imported inputs and new solve attempts without inventing executed upstream stages.

- **Part 0 remains a real prerequisite, and P5a remains not passed** (`:15–16,22–39,120–121`). All four outstanding review-3 defects are carried forward: necessary stop/time conditions, status-independent final validation, driver/marker reconciliation, and an honest failed final integration round. Regressions start from passing current-code controls, preventing an old-source rejection from masquerading as the intended check. An honest parent error remains distinguishable from contradictory evidence. Historical verification of old folders is explicitly limited. These are bounded, testable repairs; readiness does not certify their future implementation or change the old verdict.

**Commands run**

All shell commands ran from `/Users/apple/Desktop/DEV/maxwell`. Only `/private/tmp` files were written. No planned solve, pytest suite, driver, build, install, network operation, commit, repository edit, subagent, `tests/rhino/` file or roof data was used. Historical commands printed while reading the review log were not executed.

Read-only inspection commands are listed below. Repeated/focused reads recovered truncated tool output; the ranges shown are the ranges actually requested.

```sh
pwd && rg --files -g AGENTS.md -g IMPLEMENTER_REVIEWER_PROTOCOL.md -g ARCHITECTURE.md -g TASKS.md -g INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md -g review-log.md -g increment12_p5a.py -g constrained.py -g .review-test-command -g maxwell-cai-handoff.md -g '!tests/rhino/**' -g '!Cobra/tests/rhino/**' -g '!Cobra/runs/**' -g '!Cobra/data/**' -g '!Cobra/roof/**' -g '!*roof*' . .agents
cat AGENTS.md Cobra/AGENTS.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md Cobra/ARCHITECTURE.md Cobra/TASKS.md
tail -n 260 .agents/review-log.md
nl -ba Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md
rg -n 'Increment 13 / P5b readiness review 1' .agents/review-log.md && cat .agents/maxwell-cai-handoff.md && git status --short
sed -n '4819,4920p' .agents/review-log.md && sed -n '4627,4785p' .agents/review-log.md
nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '1,330p'
rg -n 'def |solver_input|final.txt|outline|savetxt|Problem\(|solve_constrained|source_files|historical|settings|chains' Cobra/scripts/increment12_p5a.py && nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md | sed -n '330,460p'
sed -n '1,160p' Cobra/ARCHITECTURE.md && sed -n '1,150p' Cobra/TASKS.md
nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '1,220p'
nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '395,650p'
rg -n 'def |solver_input|final.txt|outline|savetxt|Problem\(|solve_constrained|historical|chains' Cobra/scripts/increment12_p5a.py
nl -ba Cobra/scripts/increment12_p5a.py | sed -n '1,230p'
nl -ba Cobra/scripts/increment12_p5a.py | sed -n '233,445p' && nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '643,715p'
rg -n 'def poly_nearest|def side_curve|def fixed_and_sliding|def chains|def setup_checks|def side_order' Cobra/scripts/increment10b_p1b.py Cobra/src/facade_copilot/field_mesh.py && nl -ba Cobra/scripts/increment10b_p1b.py | sed -n '50,130p' && nl -ba Cobra/src/facade_copilot/field_mesh.py | sed -n '640,785p'
nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md | sed -n '330,398p' && nl -ba Cobra/INCREMENT_12_P5A_FIELD_TO_MESH.md | sed -n '458,530p'
ls -la Cobra/runs/increment12_p5a_20261030c && nl -ba Cobra/src/facade_copilot/field_mesh.py | sed -n '125,180p' && nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '328,395p' && sed -n '4627,4725p' .agents/review-log.md
nl -ba Cobra/src/facade_copilot/planarize/constrained.py | sed -n '213,345p' && rg -n 'def project|def _unit|SURFACES' Cobra/src/facade_copilot/test_surfaces.py && cat Cobra/runs/increment12_p5a_20261030c/environment.json
nl -ba Cobra/src/facade_copilot/test_surfaces.py | sed -n '1,245p' && cat Cobra/runs/increment12_p5a_20261030c/cases/K_T4/clean.json
```

The scratch source was created by a shell heredoc at `/private/tmp/cobra_p5b_readiness_checks_2.py`. Its initial version checked source identity, assignments/chains, configuration, projection and formatting. After that successful invocation, `apply_patch` changed only this scratch file to add reference-manifest checks, nonzero transverse directions and the two synthetic area checks. Exact execution commands:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_readiness_checks_2.py
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_readiness_checks_2.py > /private/tmp/cobra_p5b_readiness_checks_2.log && cat /private/tmp/cobra_p5b_readiness_checks_2.log
```

Both exited 0. The source and final log are retained at those paths. The helper imports the existing runner to call loading/configuration/projector helpers and construct rows; it never calls `solve_constrained`, a stage runner or a verifier.

One additional standard-input Python command inspected only the public manifest/source-index structure:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import json
from pathlib import Path
r = Path('Cobra/runs/increment12_p5a_20261030c')
for f in ('manifest.json', 'source_sha256.json'):
    obj = json.loads((r / f).read_text())
    print(f, type(obj).__name__, list(obj)[:5])
    if f == 'manifest.json':
        for k, v in list(obj.items())[:2]:
            print(k, str(v)[:350])
PY
```

This report was written by a shell heredoc to `/private/tmp/cobra_p5b_readiness_review_2.md`. Final format, file-digest and repository-status checks used the same absolute Python with `PYTHONDONTWRITEBYTECODE=1`, followed by `git status --short`; results are recorded below.

The initial final-check helper passed the heading/section/fence assertions, then failed its `git status --short` equality assertion: an external commit appeared during the review. It stopped before appending any results to this report. Read-only follow-up commands were:

```sh
git log -2 --format='%h %ad %s' --date=iso-strict && git show -1 --stat --oneline && shasum -a 256 Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md /private/tmp/cobra_p5b_readiness_checks_2.py && git status --short
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_readiness_checks_2.py > /private/tmp/cobra_p5b_readiness_checks_2_after_commit.log && cat /private/tmp/cobra_p5b_readiness_checks_2_after_commit.log && nl -ba Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md
```

The new HEAD is `78b8fd3` (2026-10-31T01:53:03Z), which commits the P5a work and this 134-line draft. I did not create that commit. Rereading the draft found the same reviewed text, and the scratch checks passed again, including every archived/current numerical source comparison. The verdict therefore stands. The final status contains only the pre-existing `.claude/settings.json` change and untracked `.codex/`, `Mappers/`, `reports/` and `research_notes/`; it is **not** claimed equal to the opening status.

Reviewed draft SHA-256: `6a98f29c1cd9e8d350e5008d9dd08d09ed2af6584545c9206859c0196491174c`.

Scratch-check source SHA-256: `9d2757da281d2c49c0587752bbf485cc465cca96da05bf50b5cda7141bfff8d4`.

Final report-format and recorded-digest checks: PASS. No solve was run.

## 2026-10-31 — Increment 13 / P5b implementation and results review 1

**REPAIR REQUIRED**

| Frozen exit criterion / review-3 finding | Verdict | Evidence |
|---|---|---|
| Exit 1: Part 0, including earlier attacks on current-code controls | Not met in full | The original attacks now fail for their intended reasons, and the original parent faults verify. New full-copy attacks still expose impossible solver records and an unchecked final integration round; findings 1 and 6. |
| Exit 2: additive solver, ten exact B replays, Jacobian, canonical suite | Met | All ten saved B finals are byte-identical to the pinned reference. Inspection finds only the declared additive solver changes. Existing rows agree exactly with the new rows disabled; the central-difference regression passes. Canonical suite: 612 passed, 1 warning in 1287.82s (0:21:27). |
| Exit 3: W results reported, including the four targets | Met for the numerical results | The ten rows of the Results table agree with the evidence and fresh checks. K_T2 independently passes every frozen gate; one of four targets is met. The losses of flatness are reported honestly. |
| Exit 4: independent Class B checkpoint | REPAIR REQUIRED | The defects below concern checking and evidence, not the mixed scientific outcome. |
| Review 3 finding 1: necessary solver stop/time conditions | Partly resolved | Original `solver_max_iters` and `nan_step_times` probes are rejected on a passing current-code D0 control. `converged` with `qualifying=false` still passes; finding 1. |
| Review 3 finding 2: generic ERROR must not hide retained final evidence | Original P5a defect resolved; P5b B has the same kind of bypass | `error_invalid_final` is rejected on current P5a and P5b W copies. Changing B to ERROR still hides a one-row final and a false retained byte-match claim; finding 3. |
| Review 3 finding 3: return codes and marker counts | Completed-round probes resolved; pending-round hole remains | Original `return_codes` and `marker_counts` are rejected. A contradictory marker beside complete corner functions in the pending final round is ignored; finding 6. |
| Review 3 finding 4: fault after integration starts | Original reproduction resolved | The real D0 preparation and field run, followed by a fault immediately after the real integration start, produces ERROR and verifies with 301.05 s charged, preserved field diagnostics, r00 weights and no r01/retry. The new exemption needs the bounded checks in finding 6. |
| Modes, imported reference, settings, setup and numerical gates | Met for this run | Correct B/W assignments and ordered imported arrays/chains; pinned reference checks; corners-only W locks; all side vertices slide; T is supplied only in W. Setup uses corner-to-corner intervals, quad edges only, positive starting triangle area and the unchanged fixed-quad test. No gate, tolerance, weight or budget change found. |
| Saved evidence, ledger and verification contract | Not met | Missing solve evidence, unchecked assignment reports, contradictory stage records and the B ERROR bypass can pass full verification after both hash levels are refreshed; findings 2–5. |

### Numbered findings

1. **The shared solver check still accepts a stop the solver cannot return.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1158–1185`, called by P5b at `increment13_p5b.py:320–324`; the actual stop paths are in `constrained.py:608–706`.

   **Problem:** The finite-time and early `max_iters` repairs work, but the check still omits necessary conditions for other stops. `converged` implies a qualifying iterate: both the seed and step convergence paths call `judge`, and `done` includes `qualifies`. The verifier accepts `stop=termination="converged"` together with `qualifying=false`. This is a contradiction inside the saved solver record; detecting it requires no solve replay. The final geometry check does not repair this inconsistency. P5b also accepts changing only the original 26-second solver stop to `cancelled`, setting `deadline_hit=true`, and changing the duplicate stop, while retaining a SOLVED case and successful stage. Its last callback is 26.124 s, which cannot trigger the 600-second callback. This full-copy `attacks/false_early_cancel` probe returns the same false PASS.

   **Reproduction:** Start with the passing current-code D0 control at `/private/tmp/cobra_p5b_impl_review_1_part0/control`. In a full copy, change only `solver.json.qualifying` and its duplicate in `case.json.solver` to false, retaining `converged`, the geometry and all steps. Rebuild results and both hash levels. Full P5a verification returns `ok=true, errors=[], flags=[]`. The same attack on the complete public P5b folder also returns that exact false PASS. Sources, settings and inputs are unchanged. See `part0_extra/converged_but_not_qualifying` and `extra_attacks/converged_but_not_qualifying` under the review's scratch paths.

   The new `max_iters` test also uses a reverse implication it cannot justify: it rejects `no acceptable step`, `singular step` or `cancelled` at iteration 200. Those paths can break the loop on its final iteration. A direct record with 199 accepted steps followed by rejection at 200 is refused solely by this condition. This direct check is a test of the condition, not a claimed numerical run.

   **Concrete fix:** Enforce the necessary conditions of each actual path, including `converged => qualifying`. Check cancellation against the harness's real deadline evidence, including its last callback time, rather than only pairing two labels. Make `max_iters => iterations == budget` one-way, allowing another stop at the last iteration. Add current-control regressions for these contradictions and the legal last-iteration paths. Preserve the explicit limit that verification does not reproduce termination by rerunning the solve.

2. **P5b can certify a completed solve after its solver record has been removed.**

   **Location:** `Cobra/scripts/increment13_p5b.py:320–330`; inherited saved-evidence requirements in P5a, “Saved per case”; P5b specification lines 101 and 108.

   **Problem:** `_verify_case` checks `solver.json` only if it exists. A case can retain a successful solve stage, SOLVED label and summarized solver claims without the record containing its steps, times and termination. P5a's required-file checks were not carried into P5b. A refreshed ledger and manifest then conceal the omission.

   **Reproduction:** Delete only `cases/W_K_T2/solver.json` from a complete public P5b copy, refresh every per-case digest and the full manifest, and call unmodified full `verify`. It returns `ok=true, errors=[], flags=[]` (`attacks/missing_solver`).

   **Concrete fix:** Require the solver record for every completed solve and for the timeout paths where the child returned a record; reconcile evidence requirements with the stage outcome. Preserve honest failures before such output exists. Add a full-copy deletion regression whose control first passes. Merely validating an optional record is insufficient.

3. **An ERROR label bypasses B's retained final-output and byte-match checks.**

   **Location:** `Cobra/scripts/increment13_p5b.py:331–335`; the inherited Part 0 rule and P5b's explicit byte-comparison requirement at specification lines 25–29 and 113.

   **Problem:** In B, byte-claim validation runs only for REPRODUCED/DIFFERS, and the function returns before the shape/finiteness checks used by W. An ERROR can retain a successful solver, `byte_identical=true`, and invalid final geometry without any contradiction being reported. An honest parent error after a solve is allowed; its retained claims still need checking.

   **Reproduction:** In a complete public copy, set B_K_T2's case and ledger status to ERROR, keep its successful solve stage and solver record, retain `byte_identical=true`, and replace its final with `0 0 0\n`. Rebuild results and hashes. Full verification returns `ok=true, errors=[], flags=[]`. The probe also uses an error reason unrelated to the solve; that too is accepted. Copy: `/private/tmp/cobra_p5b_impl_review_1_extra_attacks/baseline_error_invalid_final`.

   **Concrete fix:** Validate every retained final's shape and finiteness in both modes, and every retained byte-match claim regardless of status. Reconcile ERROR reasons with the last stage while permitting an error during parent postprocessing. Add this exact full-copy regression. Do not impose W's geometric gates on B.

4. **P5b's stage check does not fully reconcile its log, timeout and solver evidence.**

   **Location:** `Cobra/scripts/increment13_p5b.py:253–278,320–324`; `increment12_p5a.py:808–815` reads only end events.

   **Problem:** Comparing only the extracted end events is weaker than P5a's start/end reconciliation. The verifier accepts an extra solve-start event without accounting for it. It also lacks the inherited check connecting a solve TIMEOUT with the solver's deadline record. These are observable contradictions within the declared lifecycle scope.

   **Reproduction:** Prepend one `{"event":"start","stage":"solve"}` event to W_K_T2's otherwise unchanged log in a complete public copy and refresh hashes. Full verification returns `ok=true, errors=[], flags=[]` (`extra_attacks/duplicate_solve_start`). In `attacks/false_timeout`, set W_K_T2 to TIMEOUT with `why="solve"`, set the paired stage/end event to timeout and charge its full 600-second slot. Keep the original solver record: `converged`, 26.14 s, last callback 26.124 s, `deadline_hit=false`. Rebuild results and hashes. Full verification again returns `ok=true, errors=[], flags=[]`.

   **Concrete fix:** Require a legal paired start/end sequence for the sole attempted solve, with no unexplained extra starts. Reconcile timeout/error/completed outcomes with the retained solver record and the deadline callback's necessary time conditions. Test both contradictions on complete copies, and keep honest outer timeouts without child output distinguishable from a child that returned normally.

5. **The required assignment report omits changed vertex IDs, and false reports are not checked.**

   **Location:** `Cobra/scripts/increment13_p5b.py:152,194–208,281–310`; frozen specification lines 82–84.

   **Problem:** The frozen plan requires assignment counts and changed vertex IDs per case. The run records only fixed/sliding/original-fixed counts; it does not report changed IDs. The verifier checks the actual arrays correctly but never rebuilds the separate assignment report. It also does not bind `case.json`'s id/mode/mesh/field/surface fields to the planned case. Thus contradictory per-case evidence can be presented as verified even when its numerical arrays remain correct.

   **Reproduction:** In a complete public copy, change W_K_T2's assignment counts to 999 and rebuild results and hashes. Full verification returns `ok=true, errors=[], flags=[]` (`attacks/false_assignment_report`). A separate full-copy attack replaces that record's identity fields with those of other modes/cases while retaining the correct directory, arrays and result. Full verification again returns `ok=true, errors=[], flags=[]` (`attacks/wrong_case_identity`). The original unaltered case contains no changed-ID report.

   **Concrete fix:** Derive and save the assignment counts and the vertex IDs whose fixed/sliding/free assignment changed from B to W. Recompute those reports in verification, and require all per-case identity fields to equal the plan and ledger entry. This needs no solve, gate change or new experiment; it can be derived from the pinned reference and saved starts.

6. **The pending-round exemption suppresses checks on retained completed integration evidence.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1030–1036,1084–1087`; `_round:481–490` writes weights before starting integration.

   **Problem:** The repair correctly stops treating the honest integration-start fault as a completed round. However, it then excludes that directory from all normal round checks and checks only weights, only if present. A completion marker beside complete corner functions can contradict those functions without detection. Removing the already-written input weights also passes. A failed stage does not make retained completed numerical output exempt from the marker-count rule.

   **Reproduction:** The control is the fresh honest fault folder `/private/tmp/cobra_p5b_impl_review_1_part0/parent_integration`, which first verifies with no flags. In one full copy, add the complete current-control `corners.txt` and `integrated.done`, then change the marker to `folded 500 zero_area 600`. The corner functions are fold-free. Full verification returns `ok=true, errors=[], flags=[]`. In another copy, delete only r00's weights; it also passes. Multiplying the weights by three is correctly rejected, showing the deletion bypass. Every copy has refreshed hashes. See `/private/tmp/cobra_p5b_impl_review_1_pending/`.

   **Concrete fix:** Keep the one failed final round distinct, but validate the data that its completion marker certifies whenever that marker exists, including shape, finite functions, recomputed counts and the decision to mesh. Require the weights that necessarily precede a recorded integration start, with the prescribed round/update and shape. Do not demand nonexistent completed output from the original honest fault and do not retry it. Add both positive and negative controls.

### Items for the human or the next plan

- Return these bounded checking/evidence repairs to the implementer under the unchanged P5b criteria. This is review 1; the agreed limit remains at most two repair rounds. Do not advance this Class B checkpoint before a passing independent review.
- Keep P5a stopped with its failed historical checkpoint. Passing current-code controls or repairing shared checks does not retrospectively pass its old folders.
- Treat K_T2 as one solved public control under the frozen sampled checks. W changed locks and triangle rows together; these data cannot separate their effects or establish a general method.
- Any study of the remaining early stops, a different method, or the deferred MIQ/roof route belongs to a separately reviewed plan. Do not tune mu, loosen a gate, select a favourable case or retry the retained planned solves in response to this review.

### Non-blocking points

- **The production solver change is additive.** Comparing the complete solver diff with both HEAD and the reference archive finds only the optional triangle argument, starting-reference helper, appended rows and argument forwarding. No existing row, weight, active-set/restoration step, retention rule or tolerance changed. With None, the original arrays/arithmetic remain on the old path. All ten stored B results are byte-exact matches; this review independently checked the bytes rather than accepting the summary flag.
- **The rows use the start in both solve and replay.** `Problem` builds n0/A0 from V0 once. `rows_at` now forwards `triangle_faces` while still constructing the Problem from V0, not the final V. All ten saved W n0/A0 arrays equal independently computed starting cross products and areas. The added rows equal the stated formula; the existing rows and Jacobian blocks remain unchanged. The central-difference regression, including zero auxiliary columns, passes. Small positive starting areas are allowed; zero/nonfinite areas stop setup. There is no new triangle flatness/edge/fairness objective or triangle-interior departure sampling.
- **K_T2's SOLVED claim is supported.** A separate geometry script, without calling `p5a.judge` or `qualifying_recheck` for its independent gate calculation, redoes flatness, edge/angle/convexity, aspect, departure samples, chain ratios/turns, fixed positions, side distance/order, triangle area/facing and finite coordinates. It independently invokes the frozen coverage and crossing routines against the full-domain reference. All 15 gates pass: 100 quads, 84 triangles; normalized flatness about 5.87e-15; minimum triangle area 1.51524e-6 m²; minimum surface-facing dot product 3.03048e-6 m²; no counted crossings; coverage 1.0 and gap 38.57665 mm. Departure is 0.0539023489 m against 0.0539028880 m. Fresh original-start rows also pass in the official verification. This confirms the retained geometry, not a second independent optimization run or a continuous geometric certificate. The frozen crossing exclusions and finite coverage/departure samples still define the claim.
- **The Results table and explanatory items agree with the numerical evidence.** All ten W statuses, failed-gate lists, flatness values, flips, stops and iterations agree. K_T1's one failing triangle is ID 60, vertices [97,138,136]. Its final edges are 2.22182, 2.21834 and 0.038965 m; area grows from 0.00164576 to 0.0430782 m² (26.1753 times); the normal turns 89.4259 degrees from its start. Its surface-facing value is −4.83940e-5 m² while its projected-start area ratio is still 0.262281, above the row's lower bound. The stated explanation is supported. K_T4/C_T4 each stop at iteration 2 after one accepted step, with flatness 2.62397e-6 and maximum movement 0.0003169174 m. Both changes apply jointly and the cause is correctly left unknown. The other six remain NOT_SOLVED; no infeasibility conclusion is justified or claimed.
- **The mixed scientific outcome does not cause this failed verdict.** One of the four targets is solved, none of W's triangles flips relative to its start, and flatness worsens on two cases. The text preserves the surface-facing gate and does not credit the row alone. The recorded charge is 396.58 s, correctly rounded to 397 s in Results. The earlier public P1c folder also verifies with its expected stale-solver-source warning.
- **Redundant row-reference metadata:** removing `triangle_rows.npz` is accepted, whereas changing its n0 or A0 is rejected. The verifier still independently derives the actual rows from the immutable start. I do not count deletion of this redundant derived file as a separate scientific false PASS; missing `solver.json` in finding 2 is materially different because it removes the required solve history and timing record.

### Commands run and results

Commands ran from `/Users/apple/Desktop/DEV/maxwell` unless they explicitly changed to `Cobra/`. Only scratch scripts, reports and evidence copies were authored under `/private/tmp`; the canonical test runner could create its usual transient caches. No repository source/evidence edit, commit, install, build, network access, subagent, `tests/rhino/` inspection or roof-geometry access was performed. No planned solve was rerun. The new solves and deliberate parent faults used only the unplanned D0 test surface. The reference folder was read only.

Read-only inspection used `pwd`, bounded `rg --files` searches excluding Rhino/private geometry, `cat`, `sed -n`, `nl -ba`, `tail`, `rg -n`, `git status --short`, `git diff --stat/--numstat`, and `git diff --` for the specified implementation/tests and changed results/handoff files. Files read included the two AGENTS files, protocol, architecture/tasks, `.review-test-command`, the active-handoff existence check, the P5a review-3 and both P5b readiness reviews, the frozen spec and Results, named source/tests, public evidence, and the relevant geometry routines. The historical review text's printed commands were not executed. A diagnostic `ps -Ao ...` was denied by the sandbox; `du -sh`, `stat -f` and the clock were used only for scratch-job progress. No permission escalation was attempted. `git diff --check` reports one extra blank line at the end of test_increment12_p5a.py; this has no numerical effect and is not a required change.

The canonical command was read from `.review-test-command` and run unchanged:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **612 passed, 1 warning in 1287.82s (0:21:27)**. Initial conda/sysctl sandbox notices did not prevent execution. Full log: `/private/tmp/cobra_p5b_impl_review_1_pytest.log`.

Other verification commands used this absolute interpreter, with `PYTHONDONTWRITEBYTECODE=1`:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment10c_p1c.py --verify Cobra/runs/increment10c_p1c_20261028b
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_geometry.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_part0.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_part0_extra.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_pending.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_p5b_attacks.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_1_extra.py
```

The official P5b command exited 0, `VERIFY PASS`, no flags. The P1c command exited 0, VERIFY PASS, with the expected warning that constrained.py changed; there were no flags. The geometry script exited 0 and its final assertion that every independently calculated K_T2 gate passes succeeded. Its per-case byte comparisons, starting-row checks and numerical table are saved in `/private/tmp/cobra_p5b_impl_review_1_geometry.log`.

The Part 0 script creates and fully verifies a current-code control before attacking full copies. It adapts the retained review-3 attack definitions to that new D0 control; it does not use historical-source rejection as its test. Sixteen earlier attack forms plus the seven review-3 extra forms are rejected. The combined missing-required-evidence/fractional-matching attack is also rejected. The requested review-3 probes report:

| Probe | Result |
|---|---|
| solver_max_iters | Rejected: max_iters at 126 of 200 iterations |
| nan_step_times | Rejected: times not finite and non-negative |
| error_invalid_final | Rejected: final shape differs from input |
| return_codes | Rejected: successful field/mesher with rc 10/13 |
| marker_counts | Rejected: marker differs from recomputed counts |
| fault after integration start | Honest ERROR verifies; 301.05 s charged, field retained, r00 weights present, no r01 |
| field-start fault | Honest ERROR verifies; full 120 s charged |
| damaged-digest / missing-final-ledger-entry resume | Both refused before a launch sentinel could run |

The extra Part 0 convergence contradiction falsely passes. The pending-round control first passes, then missing weights and a contradictory retained completion marker falsely pass; changed weights and the combined prior attack are rejected. Logs and complete copies are retained under the corresponding `/private/tmp/cobra_p5b_impl_review_1_part0*` and `_pending*` paths. Probe scripts exit 0 when they finish collecting outcomes; the reported verifier result is the result of each attack.

Every P5b attack starts from a complete copy of all 20 public cases, refreshes all per-case hashes and the full manifest, and calls the unmodified full verifier with the default pinned reference. No source/configuration/verifier monkeypatch was used. A read-only helper also confirmed that the actual 20 public logs each contain one paired successful solve, the reference manifest matches its pin, and its archived solver equals `git show HEAD:Cobra/src/facade_copilot/planarize/constrained.py`. For changed JSON claims, summaries were also rebuilt so a stale summary cannot supply a false rejection. Outcomes:

| Full-copy P5b attack | Full verifier outcome | Seconds |
|---|---|---:|
| changed_A0 | Rejected | 107.97 |
| changed_T | Rejected | 97.21 |
| changed_assignment | Rejected | 97.20 |
| changed_n0 | Rejected | 107.98 |
| error_invalid_final | Rejected | 82.35 |
| false_assignment_report | **FALSE PASS**, no errors/flags | 97.44 |
| false_byte_match | Rejected | 99.80 |
| false_early_cancel | **FALSE PASS**, no errors/flags | 93.54 |
| false_timeout | **FALSE PASS**, no errors/flags | 97.44 |
| missing_solver | **FALSE PASS**, no errors/flags | 96.83 |
| missing_source | Rejected | 89.81 |
| missing_triangle_rows | Accepted; redundant derived metadata, not counted separately | 96.83 |
| nan_charged | Rejected | 88.10 |
| nan_step_times | Rejected | 91.00 |
| return_codes | Rejected | 90.27 |
| solver_max_iters | Rejected | 93.54 |
| substituted_reference_digest | Rejected | 99.80 |
| wrong_case_identity | **FALSE PASS**, no errors/flags | 90.21 |
| baseline_error_invalid_final | **FALSE PASS**, no errors/flags | 79.08 |
| converged_but_not_qualifying | **FALSE PASS**, no errors/flags | 108.60 |
| duplicate_solve_start | **FALSE PASS**, no errors/flags | 108.62 |

Eight false passes in 21 public-copy attacks, excluding the accepted deletion of redundant row metadata. The fresh Part 0 copies supply three further false passes: the convergence contradiction and the two pending-round probes. These are failures of internal checking, not evidence that the original retained geometry is false.

Final checks: Repository status equals the recorded pre-probe status; all seven reviewed source/test/specification SHA-256 values remain unchanged. The archived reference solver equals HEAD, so the reviewed solver diff is also the complete diff against that reference. All 20 actual case logs contain exactly one successful solve start/end pair. The reference manifest remains pinned at `be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934`. The reviewed specification SHA-256 is `623a6281b4225c866baff64dbb63c7ea8f8cedadb5bfbed45c5d57bdcffef9ca`. Report heading, six numbered findings, required section order, balanced code fences and absence of unresolved placeholders were checked. The finish helper is `/private/tmp/cobra_p5b_impl_review_1_finish.py`; it uses read-only Git status/source reads and SHA-256 checks, then writes only scratch output.


## 2026-10-31 — Increment 13 / P5b implementation and results review 2

**REPAIR REQUIRED**

| Review-1 finding / frozen exit criterion | Verdict | Evidence |
|---|---|---|
| Finding 1: necessary solver stop and deadline conditions | Partly resolved; repair introduced another bypass | The original convergence and early-cancellation attacks are rejected. Legal last-iteration rejection/cancellation records pass. Newly accepting `contradictory locked corners` without its early-return conditions permits an impossible retained history; finding 1 below. |
| Finding 2: required solver record | Resolved | Full-copy `missing_solver` is rejected because a normally returned solve requires both `solver.json` and `final.txt`. |
| Finding 3: B ERROR must not hide retained output or byte claims | Resolved | The original malformed-final attack is rejected. Shape/finiteness checks now precede the B return, and retained byte claims are checked independently of status. |
| Finding 4: reconcile stages, logs and timeout records | Partly resolved | The normal solve path checks paired events and child deadline evidence. The newly added pre-solve ERROR exception skips those checks and permits a contradictory log; finding 2 below. Honest-path limits are recorded below. |
| Finding 5: assignment report and case identity | Resolved | Counts and changed-ID lists are saved and rebuilt from the reference. Case identity is compared with the plan. Full-copy attacks and the canonical regressions test these rules. |
| Finding 6: pending integration round | Partly resolved | Missing/wrong weights, a false marker, absent functions and nonfinite functions are rejected on full copies of a fresh passing P5a fault control. Changing its label to `INTEGRATION_ERROR` restores the marker bypass; finding 3 below. |
| Exit 1: Part 0, earlier attacks, honest faults, correct charge and no retry | Not met in full | All 23 inherited P5a attack forms are rejected on a fresh current-code control; the original parent faults verify. The new false passes and honest-path failures below remain. |
| Exit 2: additive solver, ten exact B replays, Jacobian, canonical suite | Met | All ten B finals match the pinned reference byte for byte. The production solver is unchanged from the first P5b archive; its complete diff is additive. Independent row and geometry checks pass. Exit 0: **627 passed, 1 warning in 1383.67s (0:23:03)**. Full log: `/private/tmp/cobra_p5b_impl_review_2_pytest.log`. Sandbox sysctl notices were emitted; the suite executed with the absolute environment interpreter. The single warning is a refused write to `/Users/apple/.pytest_cache`, outside the writable workspace. |
| Exit 3: report all W outcomes, including losses and four targets | Met | All ten reported statuses, failed gates, flatness values, flips, stops and iteration counts match `..b`. K_T2 independently passes all 15 frozen gates. One of four targets is met; the two losses of flatness and unknown feasibility of the other starts are disclosed. |
| Exit 4: independent Class B checkpoint | REPAIR REQUIRED | The mixed scientific result is acceptable. The remaining defects concern evidence consistency and honest lifecycle handling. |

### Numbered findings

1. **The new locked-corner stop exemption accepts an impossible solver history.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1174–1188`, called by P5b's verifier; actual early return at `Cobra/src/facade_copilot/planarize/constrained.py:445–448`.

   **Problem:** Repair 1 adds `contradictory locked corners` to the accepted stops and exempts it from the iteration/step-count relation, but checks none of that path's necessary conditions. The actual solver returns immediately with zero iterations, no accepted steps or callbacks, and `qualifying=false`. A record saying this happened after 82 accepted steps, with `qualifying=true`, is internally impossible. This needs no optimization replay to detect.

   **Reproduction:** Full public copy `/private/tmp/cobra_p5b_impl_review_2_extra/contradictory_locked_after_steps`. Change only W_K_T2's `solver.json.stop` and `termination` to `contradictory locked corners` and its duplicate summary stop. Retain the 82 iterations, steps, callback times, qualification and SOLVED geometry. Rebuild the summary and both hash levels. Unmodified full verification returns `ok=true, errors=[], flags=[]` (118.14 s).

   **Concrete fix:** Check this early return's actual necessary conditions, including zero iterations, empty steps/times, non-qualification and the locked-corner conflict in the start. Keep the repaired one-way `max_iters` condition. Add this full-copy regression and a legal early-return control. Do not rerun or tune the public solves.

2. **The new pre-solve ERROR exception bypasses log reconciliation.**

   **Location:** `Cobra/scripts/increment13_p5b.py:271–272`, before the checks at 284–305.

   **Problem:** Returning immediately for the synthetic `field` fault record skips event pairing, agreement with the actual log, return-code/time checks and consistency with retained solve evidence. The exception intended to preserve honest faults can now certify an error before any solve while the unchanged log records a completed solve.

   **Reproduction:** Full public copy `/private/tmp/cobra_p5b_impl_review_2_extra/field_error_mismatched_log`. Change W_K_T2's case/ledger status to ERROR, its reason to `field: fabricated parent fault`, and its case-stage list to one `field/error/120 s/rc=null` entry; charge 120 s. Leave `stages.jsonl` unchanged: it still records the original successful solve. Leave the solver record and final unchanged. Rebuild summary and hashes. Full verification returns `ok=true, errors=[], flags=[]` (118.14 s).

   **Concrete fix:** Validate the pre-solve exception as a lifecycle path, including its paired log, charge, time/return-code conditions and absence of evidence requiring an attempted solve. Apply common reconciliation before any early return. Keep the honest before/after-start controls passing. The repair text's claim that the log must fit the stage needs to hold on this path too.

3. **INTEGRATION_ERROR still suppresses the pending-round marker check.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1089` and P5b specification, “Repair round 1”, finding 6.

   **Problem:** The new check deliberately skips every retained marker when the case says `INTEGRATION_ERROR`. A label alone therefore still hides a contradiction between complete, finite corner functions and their completion marker. This is the original pending-round defect with a different accepted status, not a consistent rewrite of the evidence.

   **Reproduction:** First create and fully verify the current-code D0 parent fault immediately after integration starts. The control passes with 301.14 s charged, r00 weights retained and no retry. In its full copy `/private/tmp/cobra_p5b_impl_review_2_lifecycle/integration_error_bad_marker`, add the control reference's complete fold-free `corners.txt` and a marker saying `folded 500 zero_area 600`; change case/ledger status to `INTEGRATION_ERROR`, rebuild the summary and both hash levels. Full P5a verification returns `ok=true, errors=[], flags=[]`. The same marker under the original ERROR label is correctly rejected.

   **Concrete fix:** Check every retained marker against any complete, finite functions, regardless of status. Where an integration error records missing or invalid functions, reconcile that failure explicitly instead of exempting the whole status. Preserve the untouched honest fault and legitimate integration-error paths. Add the status-variant regression. Make the repair text's unconditional marker claim true.

4. **A real outer timeout is rejected for its unavoidable observer overhead.**

   **Location:** `Cobra/scripts/increment13_p5b.py:286–287`; the measured subprocess timeout in `increment12_p5a.py:450–459`. The inherited P5a check at 942–946 uses the same strict elapsed-time ceiling.

   **Problem:** The parent passes exactly 660 seconds to `subprocess.run(timeout=...)`, then measures elapsed time after the timeout has been raised and the process ended. That elapsed time includes timeout handling and shutdown. Requiring it to be at most exactly 660 seconds rejects an honest expiry of the frozen budget.

   **Reproduction:** `/private/tmp/cobra_p5b_impl_review_2_outer/outer_timeout`. On a fresh synthetic reference, inject a sleeping child for the first B solve while keeping the real parent runner, real clock and original 660-second allowance. There is no sleep or clock substitution in verification. The parent actually waits for `TimeoutExpired`, records `TIMEOUT`, `why=solve`, `rc=null`, no solver record or final, and 660.018 seconds. Full verification returns false solely with `B_K_D0: solve took 660.018 s, above the allowance`. The W control completes normally. The helper's total 710.63 seconds includes that case and verification as well as the timeout.

   **Concrete fix:** Represent and check the 660-second child execution budget separately from measured parent timeout/cleanup overhead. Keep charging measured elapsed time honestly and preserve the existing solve budget; do not increase it or introduce an arbitrary acceptance window. Add an actual outer-expiry regression, or a test of the same runner outcome with explicit budget/overhead evidence, that verifies without requiring nonexistent child output.

5. **An honest parent fault before start output is written still fails verification.**

   **Location:** `Cobra/scripts/increment13_p5b.py:149–152,331–343`, together with the new pre-solve-fault exception at 271–272.

   **Problem:** The repair recognizes a parent fault before the solve, and allows its assignment report to be absent, but still unconditionally requires `start.npz`. The same legal fault path is accepted immediately before `Stages.begin` and refused earlier in setup, although no solve was attempted in either case. This violates the frozen honest-fault requirement; it is not a reason to waive missing inputs for an attempted solve.

   **Reproduction:** `/private/tmp/cobra_p5b_impl_review_2_lifecycle/p5b_before_start_output`. With the real `create`/`run_case`/`_fault` lifecycle, inject a parent exception at the start of `_save_start`, before it writes anything. Restore the helper before verifying. Both cases are sealed once as ERROR, with the real paired fallback `field` log and 120-second fault charge, and no solve or retry. Full verification rejects only `B_K_D0: start.npz is required and is missing` and the corresponding W error. The fresh reference and normal control both first pass. Faults just before and just after solve-start logging pass, as does a parent postprocessing fault after a good solve.

   **Concrete fix:** Make required evidence depend on whether setup/solve reached the point that necessarily writes it. Validate retained inputs exactly; require them for every attempted solve. Allow their absence on the narrowly checked pre-output parent-fault path, while retaining the log/file consistency checks required by finding 2. Add the earlier fault as a positive control.

### Items for the human or the next plan

- Keep this Class B checkpoint stopped. These are bounded checking repairs under the unchanged criteria; one repair round remains before the agreed two-round limit. A further failed review after that round returns to the human.
- Keep P5a's failed historical checkpoint unchanged. Passing current controls does not pass its old folders.
- K_T2 supports one solved public control under the frozen sampled checks. W changes locks and triangle rows together; their effects cannot be separated here. Broader claims, diagnosis of early stops, method variants, MIQ and roof work require a separate plan. Do not tune μ, loosen a gate or select/retry public cases in response to this review.

### Non-blocking points

- **The final-byte claim is true.** Independent byte reads and SHA-256 checks find all 20 `..b` finals identical to the first P5b run, and all ten B finals identical to the pinned P5a finals. This repeats the same numerical result; it does not add an independent scientific sample. The actual charge is 388.44 s, correctly rounded to 388 s in Results.
- **The numerical Results stay within the evidence.** The independent K_T2 calculation gives 100 quads, 84 triangles, normalized flatness about 5.87e-15, minimum triangle area 1.51524e-6 m², minimum surface-facing value 3.03048e-6 m², zero counted crossings, coverage 1.0 and gap 38.57665 mm. Departure is 0.0539023489 m against the unchanged 0.0539028880 m limit. The finite samples and frozen crossing exclusions still define the claim. K_T1's sliver explanation and the small movement/flatness loss of K_T4 and C_T4 also match the independent calculations. None of the checking defects establishes that these retained finals are wrong.
- **The solver repair did not change the numerical method.** Its source matches the first P5b archive exactly. Comparing with HEAD shows only the declared optional triangle argument, fixed starting normal/area helper, appended rows and forwarding. Independent checks on all ten W cases reproduce n₀/A₀ and the appended area formula, leave existing rows/Jacobian blocks exact, and confirm central differences. No existing gate, tolerance, weight, retention rule or solve setting was weakened.
- **Redundant triangle metadata is optional as disclosed.** Deleting `triangle_rows.npz` is accepted; changing retained n₀/A₀ is rejected. The actual rows are rebuilt from the immutable start, so deletion is not a required repair.
- **Historical-folder claims are accurate.** The first P5b folder is refused because its sources differ (and its older assignment reports lack the new fields). P1c still verifies with the expected changed-solver-source warning. Repair text is accurate for the specific original reproductions, but its broader stage/marker assurances are incomplete as detailed above.

### Commands run and results

All commands ran from `/Users/apple/Desktop/DEV/maxwell` unless shown otherwise. Only scratch scripts, reports and evidence copies were authored under `/private/tmp`; the canonical suite could create its usual transient caches. No repository source/evidence edit, commit, install, build, network access, subagent, `tests/rhino/` inspection or roof-geometry read was performed. No planned public solve was rerun. New solves and fault controls used only the unplanned D0 surface. The pinned reference was read only.

Read-only inspection used `pwd`, bounded `rg --files`/`rg -n`, `cat`, `sed -n`, `nl -ba`, `tail`, `ls -l`, `du -sh`, `date -u`, `git status --short/--porcelain=v1`, `git diff --stat`, `git diff --` on the named source/tests, `diff -u` against the first run's archived harnesses, `cmp` for its archived solver, and `shasum -a 256`. The requested policy files, frozen specification/Results/repair text, review-1 verdict, active-handoff record and relevant architecture/task sections were read. Scratch helpers were inspected before reuse; their printed historical commands were not executed as instructions.

The canonical command was read from `.review-test-command` and run unchanged, with output redirected to `/private/tmp/cobra_p5b_impl_review_2_pytest.log`:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **627 passed, 1 warning in 1383.67s (0:23:03)**. Full log: `/private/tmp/cobra_p5b_impl_review_2_pytest.log`. Sandbox sysctl notices were emitted; the suite executed with the absolute environment interpreter. The single warning is a refused write to `/Users/apple/.pytest_cache`, outside the writable workspace.

Other checks used the absolute interpreter below with `PYTHONDONTWRITEBYTECODE=1`:

```sh
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031b
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python Cobra/scripts/increment10c_p1c.py --verify Cobra/runs/increment10c_p1c_20261028b
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_geometry.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_part0.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_lifecycle.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_outer.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_attacks.py
/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python /private/tmp/cobra_p5b_impl_review_2_extra.py
```

The unmodified `..b` CLI exits 0, `VERIFY PASS`, no flags. The first P5b CLI exits 1 with source-identity and older-assignment-report errors, as expected. P1c exits 0, VERIFY PASS, with only its expected stale-solver-source warning. The geometry helper exits 0; its independent all-gates assertion passes. Logs use the matching `/private/tmp/cobra_p5b_impl_review_2_*.log` names. A separate absolute-Python standard-input calculation checked all final bytes/digests and the complete reported W table; its output is `/private/tmp/cobra_p5b_impl_review_2_bytes.log`.

The Part 0 helper exits 0: its control first passes, all 16 earlier attack forms and seven review-3 forms are rejected, and damaged-digest/missing-final-ledger-entry resumes are refused before a launch sentinel can run. The lifecycle helper exits 0 and records the individual verification outcomes; its normal P5a and P5b baseline controls first pass. Honest P5a faults before/after field start pass with 120 s charged; the integration-start fault passes with 301.14 s and no r01. P5b faults just before/after solve-start logging pass with 120/600 s per case. The earlier pre-output fault fails as documented in finding 5. It also confirms legal `no acceptable step`, `singular step` and deadline `cancelled` records at the last iteration. These direct records test the consistency predicate, not claimed optimization runs. Pending-round attacks use full current-code P5a controls because P5b has no integration rounds. The two pending probes are rejected; the new status variant falsely passes.

Every public attack starts from a full copy of all 20 `..b` cases, leaves the source/configuration/verifier unchanged, refreshes every per-case digest and the full manifest, and calls the unmodified full verifier against the default pinned reference. Summaries are rebuilt when claims change. The original unmodified `..b` first passes. The attack helper exits 0 when collection finishes; its per-attack results below are the actual verification outcomes.

| Full-copy public probe | Full verifier outcome | Seconds |
|---|---|---:|
| baseline_error_false_byte_claim | Rejected | 72.09 |
| baseline_error_invalid_final | Rejected | 86.04 |
| changed_A0 | Rejected | 119.81 |
| changed_T | Rejected | 93.68 |
| changed_assignment | Rejected | 93.68 |
| changed_n0 | Rejected | 119.81 |
| contradictory_locked_after_steps | **FALSE PASS**, no errors/flags | 86.25 |
| converged_but_not_qualifying | Rejected | 87.07 |
| duplicate_solve_start | Rejected | 86.89 |
| error_invalid_final | Rejected | 79.15 |
| false_assignment_report | Rejected | 90.81 |
| false_byte_match | Rejected | 96.48 |
| false_changed_ids | Rejected | 86.38 |
| false_early_cancel | Rejected | 89.45 |
| false_timeout | Rejected | 90.81 |
| missing_assignment | Rejected | 86.51 |
| missing_solver | Rejected | 89.44 |
| missing_source | Rejected | 87.49 |
| missing_triangle_rows | Accepted, allowed redundant-file deletion | 89.44 |
| nan_charged | Rejected | 87.48 |
| nan_step_times | Rejected | 87.33 |
| return_codes | Rejected | 86.82 |
| solver_max_iters | Rejected | 89.44 |
| substituted_reference_digest | Rejected | 96.48 |
| wrong_case_identity | Rejected | 86.87 |

The separate extra helper also fully verifies two public copies: `contradictory_locked_after_steps` and `field_error_mismatched_log`. Both falsely pass with no errors or flags, each in 118.14 s. These include the new fallback-log attack in finding 2. There are two distinct false-pass forms on public copies, plus the pending-round status variant on the fresh P5a fault copy. No accepted consistent rewrite is counted as a defect.

The real outer-timeout helper exits 0 after collecting a **failed** verification result: the child was timed out by the unmodified runner at the original budget; its measured 660.018-second stage is rejected. This is finding 4, not a failed numerical solve being relabelled. A separate postprocessing helper, `/private/tmp/cobra_p5b_impl_review_2_postprocess.py`, exits 0 and fully verifies an honest W ERROR after the child returned a good solve; its log is `/private/tmp/cobra_p5b_impl_review_2_postprocess.log`.

Final read-only checks: repository status matches the recorded initial status; all six reviewed source/test/specification hashes are unchanged. The reference manifest remains pinned at `be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934`. Reviewed specification SHA-256: `6fce8da5ac6ea8684dd271c8325af099cb3a9dc6e0f3bd21b9af8a3b5de29acf`. `/private/tmp/cobra_p5b_impl_review_2_finish.py` checks these assertions and final report structure, then writes only this report. The report has the requested heading, verdict/table/section order, five numbered findings, balanced code fences and no unresolved placeholders.

## 2026-10-31 — Increment 13 / P5b implementation and results review 3

**NOT PASSED**

| Review-2 finding / frozen exit criterion | Verdict | Evidence |
|---|---|---|
| 1. Locked-corner stop after accepted steps | Resolved | Full `..c` copy `contradictory_locked_after_steps` is rejected. The check now requires zero iterations, empty steps and times, non-qualification, an actual conflict in the saved start, and an unchanged final. A real solver early-return control passes; separate mutations of these conditions fail. The repair text describes these conditions accurately. |
| 2. Pre-solve `field` ERROR bypasses the log | Resolved | Full `..c` copy `field_error_mismatched_log` is rejected. Reconciliation now precedes the exception. A matching fallback log cannot hide retained solver output, a child log or result claims. New wrong-code, wrong-charge, duplicate-event and retained-input attacks are rejected. |
| 3. `INTEGRATION_ERROR` hides a contradictory marker | Original reproduction resolved; new error form incomplete | `integration_error_bad_marker` is rejected on a full copy of a fresh, passing P5a integration-start fault. Both new error forms have passing controls, and most contradictory variants fail. However, the exit-12 form accepts a driver log claiming non-finite functions while the retained functions are complete and finite. Finding 1 below. The repair text also overstates what is refused. |
| 4. Real 660 s outer timeout fails on observer overhead | Resolved | The real runner expires a sleeping child at the unchanged 660 s budget on both a fresh synthetic control (660.017 s measured) and a full `..c` copy (660.019 s). Both verify, need no child output, charge measured time and report overhead as a flag. |
| 5. Parent fault before start output fails verification | Resolved | The real `_save_start` fault now verifies with neither start nor chains, a paired fallback log, 120 s charged per case and no retry. This passes both on fresh synthetic controls and after replacing one case in a full `..c` copy. Faults between setup outputs also pass; corrupt retained starts/chains/triangle metadata fail. Attempted solves still require start and chains. |
| Exit 1. Part 0, inherited attacks, honest faults, charge, no retry | Not met in full | All 23 inherited P5a attacks are rejected on a passing current-code control. The five original review-2 reproductions now behave correctly. The new inconsistent exit-12 record still falsely passes full verification. |
| Exit 2. Additive solver, ten byte-exact B replays, Jacobian, canonical suite | Met | All ten B finals equal the pinned reference byte for byte. The solver matches all three P5b source archives exactly; its complete change from HEAD is additive and off by default. Independent formula/row checks and central differences pass. 648 passed, 1 warning in 1446.17s (0:24:06). |
| Exit 3. Report all W outcomes, including losses and four targets | Met | All ten reported statuses, gates, flatness values, flips, stops and iteration counts match `..c`. K_T2 independently passes all 15 gates. One of four targets is met, and the losses of flatness and unknown feasibility of other starts are disclosed. |
| Exit 4. Independent Class B checkpoint | NOT PASSED | The mixed scientific result is acceptable under the frozen criteria. The remaining defect is in shared evidence checking. Repair round 2 was the last allowed round; the checkpoint returns to the human. |

### Numbered findings

1. **The new exit-12 form accepts a driver failure that contradicts its retained functions.**

   **Location:** `Cobra/scripts/increment12_p5a.py:1079–1083`; driver conditions at `Cobra/scripts/exploratory/p5a/field_to_mesh.cpp:110–112`; repair claim at `Cobra/INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md:207`.

   **Problem:** The exit-12 branch checks the return code, absence of a completion marker, and agreement between the case reason and driver log. It never reconciles that reason with retained `corners.txt`. The reviewed driver writes its functions before testing `corners.allFinite()`. Its specific `INTEGRATION_ERROR non-finite functions` stop therefore contradicts a saved matrix of complete, finite functions. Agreement between two text records does not resolve that contradiction.

   **Reproduction:** `/private/tmp/cobra_p5b_impl_review_3_driver_lifecycle.py` runs the real P5a parent lifecycle on D0, substituting only its integration child with a controlled child that writes non-finite functions, prints that exact error, and exits 12. The real parent records one integration launch, no retry, an integration `error/rc=12`, no completed round and no marker. Restore the child launcher before checking. Full unmodified verification of `..._driver_lifecycle/control` returns `ok=true, errors=[], flags=[]`.

   Make a full copy at `/private/tmp/cobra_p5b_impl_review_3_driver_lifecycle/finite_functions_nonfinite_driver_error`. Replace only `cases/K_D0/rounds/r00/corners.txt` with the fresh normal control's complete, finite 882-by-6 functions (recomputed fold score 0). Refresh the case ledger digests and full manifest. Leave the case, summary, stages, driver log, sources, settings and verifier unchanged. Full verification still returns **`ok=true, errors=[], flags=[]`**. The independent construction in `..._driver_reason/nonfinite_log_finite_functions` gives the same result.

   This is within the stated consistency-check scope: a retained file contradicts the specific recorded reason. It does not require reproducing the numerical integration or a solver termination, and it is not a consistent rewrite of the folder. P5b has no integration rounds, so this does not invalidate its retained final meshes; it leaves the shared Part 0 gate incomplete.

   **Concrete fix for the human's disposition:** Reconcile each checkable exit-12 reason with the evidence that the driver necessarily retains. In particular, its “non-finite functions” reason cannot certify retained finite functions. Keep the legal controls, including `integrate returned false`, which can leave finite functions without a marker; do not impose a blanket ban on all finite functions under exit 12. Add the one-file control/attack pair and narrow the repair text accordingly. This describes the remaining defect; it does not authorize another repair round.

### Items for the human or the next plan

- Keep this Class B checkpoint stopped and return it to the human. One required consistency defect remains after the two allowed repair rounds. Whether and how to reopen this work is a human decision; no further round is proposed here.
- Preserve P5a's failed historical checkpoint and all earlier evidence. This review does not pass those old folders.
- The early stops, the effects of the two W changes separately, MIQ and any roof work belong to separately authorized scope. Do not tune μ, loosen gates or select/retry public cases in response to these results.

### Non-blocking points

- **The byte claim and source claim are true.** All 20 `..c` finals equal both `..b` and the first P5b run byte for byte. All ten B finals equal the pinned P5a finals. The solver SHA-256 is `6f2419475dc3e055cc006bcab1006075b112e70ea3669e706d02ebb019e4ac06` in current code and all three archives. The measured charge is 389.17 s, correctly rounded to 389 s. Three identical computations are not three independent scientific samples.
- **The numerical Results stay within the evidence.** Independent K_T2 checks give 100 quads, 84 triangles, normalized flatness about 5.87e-15, minimum triangle area 1.51524e-6 m², minimum surface-facing value 3.03048e-6 m², zero counted crossings, sampled coverage 1.0 and gap 38.57665 mm. Departure is 0.0539023489 m against the unchanged 0.0539028880 m limit. The frozen sampling and crossing exclusions still bound this claim. K_T1's 26.18-fold sliver-area growth, 89.43° normal turn and negative surface-facing value also reproduce, as do the less-than-0.0005 m movements and loss of flatness on K_T4/C_T4. W changes locks and triangle rows together; no separate causal effect is established.
- **The timeout limitation is disclosed.** The checker still refuses a normally returned child whose measured parent time is just above 660 s. That limitation is stated in Repair round 2. The repaired actual outer-expiry path preserves the original child budget and charges the measured overhead; it does not widen the execution budget.
- **Redundant triangle metadata remains optional.** Removing `triangle_rows.npz` is accepted, while retained altered values are refused; rows are rebuilt from the immutable start. This is not a missing-evidence finding.
- **Historical-folder claims reproduce.** Current P5b checking refuses `..b` and the first run for changed sources (the first also has old assignment reports). P1c still verifies with its expected changed-solver-source warning. The new exit-12 defect and the overbroad sentence about finite functions are the exceptions to the repair text's checking assurances.

### Commands run and results

Only scratch files and evidence copies were authored under `/private/tmp`; the canonical runner could create its usual transient caches. No repository source/evidence edits, commits, installs, builds, network access or subagents were used. No manual opening of `tests/rhino/` or roof geometry occurred. Public numerical solves were not rerun: the public fault copies retain the other cases and substitute a fault or sleeping child for the one reviewed case. All child substitutions were restored before full verification.

Read-only inspection used `pwd`, bounded `rg --files`/`rg -n`, `cat`, `tail`, `head`, `sed -n`, `nl -ba`, `ls -l`, `git status --short/--porcelain=v1`, `git diff --stat`, `git diff --` on the reviewed files, and `diff -u` against archived scripts. The requested policy/specification/review/handoff files and relevant architecture/task sections were read. The old scratch helpers were read before adapting them. A `ps` status query was denied by the sandbox; it had no effect on the review.

The exact canonical command from `.review-test-command` was run from the repository root:

```sh
cd Cobra && "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -q
```

Exit 0: **648 passed, 1 warning in 1446.17s (0:24:06)**. Full log: `/private/tmp/cobra_p5b_impl_review_3_pytest.log`. The warning concerns the pytest cache outside the writable workspace. Conda emitted sandbox sysctl notices before pytest; the intended absolute interpreter executed the suite. The verification commands also emitted Matplotlib cache notices.

Other executable checks used `PYTHONDONTWRITEBYTECODE=1` and the absolute interpreter `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`:

| Command after the interpreter | Result |
|---|---|
| `Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031c` | Exit 0, VERIFY PASS, no flags. |
| `Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031b` | Exit 1, expected source-identity refusal. |
| `Cobra/scripts/increment13_p5b.py --verify Cobra/runs/increment13_p5b_20261031` | Exit 1, expected source-identity and old-assignment-report refusals. |
| `Cobra/scripts/increment10c_p1c.py --verify Cobra/runs/increment10c_p1c_20261028b` | Exit 0, VERIFY PASS, expected stale-solver-source warning. |
| `/private/tmp/cobra_p5b_impl_review_3_geometry.py` | Exit 0; all-case area formula and unchanged old row/Jacobian blocks checked; independent K_T2 all-gates assertion passes. |
| `/private/tmp/cobra_p5b_impl_review_3_jacobian.py` | Exit 0; central differences on one triangle per W case; largest error divided by `1 + abs(gradient)` is 2.24e-8, below the review check's 1e-7. No production tolerance changed. |
| `/private/tmp/cobra_p5b_impl_review_3_part0.py` | Exit 0; passing control; all 16 inherited attacks and seven later attacks refused; damaged-digest and missing-final-ledger-entry resumes refused before a launch sentinel. |
| `/private/tmp/cobra_p5b_impl_review_3_lifecycle.py` | Exit 0; P5a/P5b controls and honest before/after-start faults pass. All six pending-round attacks fail, including `integration_error_bad_marker`. Legal last-iteration rejection/cancellation records pass. |
| `/private/tmp/cobra_p5b_impl_review_3_new.py` | Exit 0; 31 recorded checks, including legal exit-12 and invalid-functions forms, partial-output faults and their inconsistent variants. Includes the exit-12 false pass; script completion is not its endorsement. |
| `/private/tmp/cobra_p5b_impl_review_3_driver_reason.py` | Exit 0; non-finite driver-error control passes; replacing only its functions with finite functions falsely passes. |
| `/private/tmp/cobra_p5b_impl_review_3_driver_lifecycle.py` | Exit 0; same false pass after the real parent records a controlled failing child; one driver launch, no retry. |
| `/private/tmp/cobra_p5b_impl_review_3_postprocess.py` | Exit 0; honest parent ERROR after a returned good solve verifies. |
| `/private/tmp/cobra_p5b_impl_review_3_outer.py` | Exit 0; actual 660 s expiry, 660.017 s measured, no solver/final, full verification passes with one overhead flag. |
| `/private/tmp/cobra_p5b_impl_review_3_public_faults.py` | Exit 0; all three full-copy public fault controls pass, then actual 660 s expiry measures 660.019 s and verifies with one overhead flag. No public numerical solve is run. |
| `/private/tmp/cobra_p5b_impl_review_3_attacks.py` | Exit 0 after collecting all 26 results; 25 inconsistent cases rejected, allowed redundant-file deletion accepted. Full table below. |

The log for each command is `/private/tmp/cobra_p5b_impl_review_3_<suffix>.log` (CLI logs use `verify_c`, `verify_b`, `verify_first` and `p1c`). Individual probe JSON and full evidence copies are in the corresponding scratch directories. A separate absolute-Python standard-input calculation compared every final's bytes and digest, archived solver sources, reference manifest and reported charge; its output is `/private/tmp/cobra_p5b_impl_review_3_bytes.log`.

Every public attack below starts from a full copy of all 20 `..c` cases, refreshes both case digests and the full manifest, and uses the unmodified full verifier with the default pinned reference. Summaries are rebuilt when claims change. The unmodified `..c` first passes. Source, plan and verifier remain unchanged except in the explicit missing-source/reference-digest attacks.

| Full-copy public probe | Full verifier outcome | Seconds |
|---|---|---:|
| baseline_error_false_byte_claim | Rejected | 87.57 |
| baseline_error_invalid_final | Rejected | 85.93 |
| changed_A0 | Rejected | 110.51 |
| changed_T | Rejected | 96.90 |
| changed_assignment | Rejected | 96.89 |
| changed_n0 | Rejected | 110.51 |
| contradictory_locked_after_steps | Rejected | 85.53 |
| converged_but_not_qualifying | Rejected | 85.98 |
| duplicate_solve_start | Rejected | 86.01 |
| error_invalid_final | Rejected | 78.02 |
| false_assignment_report | Rejected | 91.92 |
| false_byte_match | Rejected | 100.27 |
| false_changed_ids | Rejected | 85.08 |
| false_early_cancel | Rejected | 88.28 |
| false_timeout | Rejected | 91.92 |
| field_error_mismatched_log | Rejected | 85.97 |
| missing_assignment | Rejected | 85.01 |
| missing_solver | Rejected | 92.95 |
| missing_source | Rejected | 86.50 |
| missing_triangle_rows | Accepted: optional redundant file | 92.94 |
| nan_charged | Rejected | 86.32 |
| nan_step_times | Rejected | 86.48 |
| return_codes | Rejected | 87.03 |
| solver_max_iters | Rejected | 88.29 |
| substituted_reference_digest | Rejected | 100.27 |
| wrong_case_identity | Rejected | 87.10 |

Final integrity check: repository status matches the initial snapshot; all ten snapshotted policy/review/specification/source/test files remain byte-identical. The pinned reference manifest remains `be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934`. Reviewed specification SHA-256: `34202153a5bd003421692c98e9be9702f4baef6b9716f35518569ae22b5edd63`. The report structure, completed check counts and final integrity assertions are checked by `/private/tmp/cobra_p5b_impl_review_3_finish.py`.


## 2026-10-31 — Increment 14 / P5c readiness review 1

**NOT READY**

Draft 1 answers most of P5b readiness findings 3–6. The scale and orientation predictions are supported by the pinned source, using the saved frame vectors is justified, and the planar tolerances need not be loosened. Two bounded changes are required: Part 0 would reject an honest integration failure, and the completed-map rule conflicts with the failure statuses.

This is a readiness review, not an implementation or numerical-results checkpoint. No dependency was built or executed, no planned case or suite was run, and no network access was used. No private geometry or private run folder was opened. Repository files were not changed.

### Required changes

1. **Allow the empty corner file actually produced by “integrate returned false”.**

   **Location:** plan lines 31–44, especially the third row at line 38; exit criterion 1 at lines 247–248.

   **Problem:** Writing a matrix does not establish that it is complete. The driver creates default-empty `NFunction, NCorner` at `Cobra/scripts/exploratory/p5a/field_to_mesh.cpp:103`, calls the integrator at line 104, creates `corners` with `NCorner.rows()` at line 108, writes it at line 110, and only then checks the Boolean at line 111.

   The actual integrator is in the checked-in `scripts/exploratory/p5a/integrate_weighted.h`, not an unspecified external implementation. Its LU failure returns false at lines 246–251, before either allocation of `NCornerFunctions` at lines 312–315 and 350–353. The later normal exit returns `success`, which is set to true at line 332 and returned at line 355. Thus the real false-return path leaves a zero-row corner matrix. The driver writes an empty/whitespace `corners.txt` and exits 12. Requiring complete functions would refuse this honest failure.

   The other three rows agree with the driver's control flow: the field-read and short-weight exits precede corner writing (lines 83 and 97), and the non-finite exit follows corner writing and an explicit failed `allFinite()` test (lines 110–112). The latter must require the expected complete shape and at least one non-finite entry.

   **Concrete fix:** Change the third row to require that `corners.txt` was written, while allowing it to be empty; do not require fold-checkable functions for that reason. Preserve the earlier agreed complete-finite false-return control rather than introducing a blanket finite-functions ban. Add an empty-file control and paired missing-file attack, alongside the four row controls/attacks and the existing non-finite-control/finite-replacement attack. Keep exit 12, no completion marker, the exact recognised last error line, and agreement with the saved reason. Unknown reasons remain refused. No driver, numerical setting or tolerance change is needed.

   This fixes the review-3 false pass at `increment12_p5a.py:1079–1083` without creating a false refusal. The parent records exit 12 immediately at lines 599–605, so its honest failure does not first acquire a completed round.

2. **Make lifecycle failure and retained-map assessment consistent.**

   **Location:** plan lines 196–225 and regressions at lines 227–229.

   **Problem:** The status table assigns `MIQ_ERROR` whenever the child exits non-zero, including after writing all outputs. It assigns `ERROR` for a parent fault. But verification item 4 recomputes the terminal status from a complete map and says that a complete fold-free map cannot remain behind `MIQ_ERROR`. A child can write its files and then fail, or the parent can fail after the files exist. Following either rule literally violates the other.

   There is a second ambiguity in the same contract: line 209 requires all files before a fold count, whereas item 4 requires counts whenever UV/FUV are complete. A valid saved map with another output missing fits `MIQ_ERROR` yet still has independently countable folds and seams. Item 7's “nothing else” also conflicts with checking such retained maps. Finally, `FOLDS` and `SEAM_ERROR` overlap when both checks fail.

   **Concrete fix:** Keep the small terminal-status list, but distinguish it from the map assessment. Preserve a supported child/parent failure status and its existing row evidence. Whenever UV/FUV form a valid complete map, always recompute and report its folds, zero areas and seams, including under a failure status. Record a map assessment using `SEAM_ERROR` first, otherwise `FOLDS`, otherwise `FOLD_FREE`. Require the helper comparison and printed-flip cross-check for that valid map regardless of the terminal label. Missing or malformed UV/FUV can remain a verified failed attempt; they cannot support a map claim.

   Restrict the terminal success statuses to an otherwise completed attempt, and explicitly exempt supported lifecycle failures from replacement by the map assessment. Replace “hidden behind MIQ_ERROR” with a ban on suppressing or misreporting retained-map metrics. Test an honest complete-map/non-zero-exit control and a parent-fault-after-output control; reject an altered error label on a normal completed control, suppressed metrics, and altered map assessments/counts. This reconciles existing records and numbers; it does not require a stronger history check or replay of failed numerical solves.

### Non-blocking points

**Earlier MIQ findings.**

| P5b readiness finding | Assessment of this draft |
|---|---|
| 3: adapter, singularities, arguments, corners, helper rebuilding | Answered. The helper order, supplied-data overload, all rounding arguments, empty extra constraints, output indexing and helper rebuilding are explicit. Keeping both saved frame vectors is a justified replacement for the earlier perpendicular conversion. |
| 4: physical scale and orientation | Answered by the pinned source and a fair gated planar experiment. Actual MIQ execution remains to be checked after implementation. |
| 5: determinism, budgets, terminal states, failed attempts | K_T1 and the exact byte comparison are frozen; the first result stands; the replay branches and whole-child 900 s budget are clear. Required change 2 resolves the remaining internal conflict. |
| 6: dependencies, quarantine, integrity, build boundary | Pins and archive hashes match. Direct compilation reasonably replaces the CMake-distribution requirement. The proposed authenticity level is acceptable for this bounded local evaluation, with the limits below. |

**Part 1 source audit.** Paths below are relative to the supplied quarantine root, ending in `libigl_quarantine_20261031`. These are source observations, not results from running the libraries.

| Claim | Source and assessment |
|---|---|
| Supplied-data overload and helper equivalence | `libigl/include/igl/copyleft/comiso/miq.h:97–116` defines the exact overload and arguments. `miq.cpp:1500–1535` runs the same bisector → cross comb → mismatch with true → singularity → seams → frame comb → supplied-data MIQ sequence. Correct. |
| Scale | `miq.cpp:1457` divides the argument by the bounding-box diagonal. Lines 854–879 form the weighted gradient normal equations, with RHS targets `PD1 × gradientSize/diag` and `−PD2 × gradientSize/diag`. `comiso/Solver/ConstrainedSolver.hh:74–101` specifies Ax=b; the MIQ call at `miq.cpp:1134` supplies regularisation 0. Correct: for unit vectors, `gradientSize = diag/t = 1/length_ratio`. V itself is not rescaled; the diagonal enters the RHS scale. |
| Directional comparison | Checked-in `Cobra/scripts/exploratory/p5a/integrate_weighted.h:56–84` gives `paramLength = diag × lengthRatio` and the edge-difference target. Its shared average-norm adjustment cancels between field and paramLength. The plan correctly calls this intended density, not a guaranteed final edge length. |
| Unit lengths and reported angles | Independently loaded only pinned public K_T1, C_T2 and C_T6 field/triangulation/prepare files after checking their hashes against the public manifest. Maximum unit-length error was 4.44e−16 in each. `diag × length_ratio − target_edge` was 0 m in each. K_T1 angles were 78.9945933°–101.0349410°; C_T2 89.9989122°–90.0011771°; C_T6 89.9969793°–90.0029102°. Line 153's “within 0.003°” is rounded: C_T6 reaches about 0.003021°. “About 0.003°” or “within 0.0031°” is more accurate, without changing any gate. Private fields were not inspected. |
| Orientation | `libigl/include/igl/local_basis.cpp:35–42` makes B1/B2/normal right-handed. `comb_frame_field.cpp:36–69` chooses the minimum and maximum positive angular offsets from the combed bisector, retaining signed original vectors. The minus sign at `miq.cpp:879` gives the second target the required handedness. Positive signed area for an aligned regular map follows. `miq.cpp:1414–1418` regards area ≤0 as flipped. This is a source-defined prediction, not a guarantee that integration will avoid folds. |
| Frame field without perpendicular conversion | `compute_frame_field_bisectors.cpp:34–60` constructs angular bisectors, and `comb_frame_field.cpp:36–69` selects among ±PD1 and ±PD2 without orthogonalising or normalising the stored vectors. `miq.cpp:874–879` fits them directly. The non-collinear sheared fields do not need the earlier projection. Qualify “any non-zero angle” as non-collinear: parallel and antiparallel lines are degenerate; the assertion at `comb_frame_field.cpp:62–66` also matters. This wording issue does not obstruct the declared fields or settings. |
| Output/corner mapping | `miq.cpp:1202` cuts V/F; `mapCoords` at lines 952–971 uses Fcut to produce WUV and assigns UV by cut-vertex row. Lines 1247–1248 return UV_out and Fcut. `libigl/include/igl/cut_mesh.h:28–33` describes duplicated vertices and redirected face indices; `cut_mesh.cpp:22–26,125–129` preserves face/corner order. `UV[FUV[f,k], :2]` is correct. |
| Failure behaviour | `miq.h:98` and `comiso/Solver/ConstrainedSolver.hh:92–101` return void; `miq.cpp:1134` has no success value to check. Deeper Eigen factorisation/solve methods do return success (`comiso/Solver/EigenLDLTSolverT.cc:81–94`, `EigenLDLTSolver.cc:76–85`), but `MISolver.cc:87–94` ignores those values. Therefore a normal child exit alone does not establish success. Shape/range/finiteness checks and fold/seam recomputation are appropriate. A finite but folded/collapsed output remains possible. |
| Rounding/stiffening | `miq.h:38–43,108–116` documents the reserved stiffness parameter and defaults. `miq.cpp:1223–1248` performs up to iter solves and returns the last result; lines 1374–1406 stop stiffening once no flip remains. Tutorial `libigl/tutorial/505_MIQ/main.cpp:238–241,283–297` uses iter=0; the header defaults to 5. Correct. |
| Boundary handling | `miq.h:27–29` contains the stated boundary warning. `libigl/include/igl/find_cross_field_singularities.cpp:32–38,50–55` zeros the flags and skips boundary vertices. Correct; this does not establish boundary quality for a later extracted mesh. |

**The planar check is achievable in principle.** On a small, well-shaped connected triangulation of the declared rectangle, a constant frame has zero interior mismatch and no interior singularities. The cutter's flood/retraction rules (`cut_mesh_from_singularities.cpp:45–75,77–138,154–174`) leave the boundary cycle after removing interior dangling branches. Boundary edges are skipped when collecting MIQ seam constraints (`miq.cpp:448–454`). Consequently there are no interior seam-translation variables or singular coordinates that would force integer rounding to distort the affine solution. The origin constraint fixes vertex 0 when there is no singularity (`miq.cpp:745–764`). Extra rounded vertices and hard features are empty.

CoMISo takes its direct continuous path when there are no integer variables (`comiso/Solver/MISolverT.cc:64–83`; `MISolver.cc:87–94`). Thus the exact affine gradient is a feasible zero-residual fit. An irregular mesh does not by itself prevent it, and the boundary warning does not impose approximate gradients here. A badly conditioned fixture could fail numerically; choosing a modest non-degenerate fixed fixture is routine implementation work, not a missing scientific design decision. Freeze it in the test before the gate, as the plan intends.

As an independent algebra check, I assembled the gradient normal equations on a nine-vertex/eight-triangle irregular 12 m × 8 m rectangle, anchored vertex 0, and solved for a permitted quarter-turn target. Maximum Jacobian errors were 4.44e−16 for P1 and 1.39e−16 for P2; scaled UV disagreement was 2.66e−15. The reduced matrix condition number was about 73.8. This calculation executed no quarantined code and does not certify the future MIQ binary. It does show no mathematical need to relax 1e−6 or replace the affine Jacobian requirement with a loose average-scale test. The scale-copy check is fair because vertex order, fields and the origin anchor are preserved.

**Pins, contents and authenticity.** All three local working trees are clean, and all recorded pins and archive hashes match exactly:

| Tree | HEAD | SHA-256 of git archive HEAD |
|---|---|---|
| libigl | 66b3ef2253e765d0ce0db74cec91bd706e5ba176 | 07e07ecabae423724f5e997233dcef656d86e453775e4c8cc819266b05c56234 |
| CoMISo | 536440e714f412e7ef6c0b96b90ba37b1531bb39 | 086451bd758bfa5ed3946d2b545f848c75a176718a2e1c8603358a372d367fa3 |
| Eigen | 21ae2afd4edaa1b69782c67a54182d34efe43f9c | 1afd906abe1d476a70535ddaee1ece9325f7650ba7c4aad74324ecafe1109b88 |

Local origins are the three stated HTTPS repositories. libigl's local v2.4.0 tag points to the stated commit. The dependency recipes name the CoMISo commit (`libigl/cmake/recipes/external/comiso.cmake:7–16`) and Eigen 3.3.7 (`external/eigen.cmake:7–16`); Eigen's version macros at `eigen/Eigen/src/Core/util/Macros.h:14–16` are 3,3,7. The Eigen checkout lacks a local tag, so a local tag-to-commit check was unavailable; the exact commit and archive pin nevertheless match. Recursive Git tree inspection found only ordinary tracked file modes, no symlinks or submodules.

The three commits have no commit signature, and libigl's local tag is lightweight. This establishes content identity and agreement with the supplied pins; it is not an independent publisher signature. The absolute claim that the projects publish no signatures/checksums anywhere cannot be established from these offline checkouts. Record “none available in the acquired evidence” unless there is separately retained evidence.

My risk judgement is that the declared primary HTTPS sources, exact pins, recipe agreement, inspected source, no build hooks/dependency fetching, and fail-closed local network control are adequate for this limited evaluation. No additional human authenticity decision is required solely because these commits are unsigned. This accepts the explicitly stated limited assurance; it does not establish a shipping or distribution decision. A changed source, unmatched hash or inability to meet the controls must stop for the user.

**Direct build and notices.** The five named CoMISo sources and `INCLUDE_TEMPLATES` agree with `comiso/CMakeLists.txt:10–23`; Accelerate agrees with lines 38–40. The dependency fetches avoided by this plan are visible in the recipe lines cited above. Reproducing the include layout, including the CoMISo prefix supplied by `comiso.cmake:20–29`, is routine build-file work. Nothing in the inspected build recipe requires executing downloaded configuration code. A build failure remains UNAVAILABLE, with no conclusion about MIQ.

Preserve actual licence notices in the dependency record. MIQ's own file header is MPL-2.0 (`miq.cpp:5–7`), while it includes GPL CoMISo headers at lines 25–28. The evaluation program's combined dependency boundary is therefore the material issue; “all copyleft files are GPL” is too broad a file-level description. gmm's notice is LGPL-3.0-or-later with exceptions (`comiso/ext/gmm-4.2/include/gmm/gmm.h:8–28`); Eigen's mixed-notice warning and optional MPL-only define are at `eigen/COPYING.README:1–18`. These refinements do not require a new build design or a shipping decision now.

**Network control.** The proposed deny-network profile is a reasonable control for these native child processes when sandbox-exec can apply it. Apply it to planar runs, planned runs, the determinism probe, helper rebuilding and replay, as “every child” already requires. Treat launcher failure as a stop, not as MIQ_ERROR evidence about the method, and never fall back to an unsandboxed private run.

In this review environment, the harmless command `sandbox-exec -p '(version 1)(allow default)(deny network*)' /usr/bin/true` failed with “sandbox_apply: Operation not permitted”. No network attempt was made. The installed manual marks sandbox-exec deprecated. I therefore cannot reproduce the earlier session's successful network-denial test here. The plan already stops on missing/failed sandbox-exec, so this is an operational availability limit, not a reason to weaken the control or a further readiness defect.

**Small verification scope.** After required change 2, the proposed contract is proportionate: fixed reference inputs and settings, current source/binary identities, UV/FUV validity, helper rebuilding, fresh fold/seam counts, and the library's printed count. Keep the printed count comparison at A≤0, not P5a's score: P5a also counts very small positive areas as zero-area (`field_mesh.py:233–245`), whereas MIQ does not. The quarter-turn/integer-translation seam test is exactly `field_mesh.py:263–283`, with its existing 1e−9 tolerance.

There is no requirement here to defeat a consistent rewrite of every saved record, prove chronology, or replay a non-deterministic numerical solve. The stated limitation is honest. The time rule's final “excess is reported, not refused” should govern observer overhead; it should not recreate P5b's earlier just-over-budget false refusal.

**Privacy, historical checkpoints and reading results.** Separate private folders, local-only arrays/logs and repository summaries limited to the stated aggregate counts respect this plan's boundary. The stricter no-opening rule for this review was obeyed; the private manifest hash and private-input claims were not independently checked. That limitation must not be described as private numerical reproduction.

Repeating the public P5b run after the shared source edit is coherent: `increment13_p5b.py:201–202,436–442` includes and compares the P5a source. The twenty byte comparisons check unchanged output; they do not reopen the failed P5a/P5b checkpoints or add independent samples.

A completed map with score zero and clean seams is a fair stated target for the next reviewed extraction plan, without implying panels, good boundaries or global injectivity. Fewer folds do not meet that target. The “field becomes the leading suspect” sentence at lines 264–265 is a hypothesis, not an inference established by two unsuccessful integration routes. Boundary handling, fixed settings and integrator limitations remain alternative explanations; timeouts/errors are availability or execution outcomes rather than measured “no improvement”. Report them accordingly. This wording does not change the declared acceptance gate.

### Commands run

All shell commands used the repository root as working directory. Only the requested report was written, under /private/tmp. No subagents, pytest run, driver invocation, compiler, installer, fetch, commit or network test was used.

Read-only inspection used `pwd`, bounded `rg --files` and `rg -n`, `cat`, `tail`, `head`, `sed -n`, `nl -ba`, `shasum -a 256`, `git status --short/--porcelain=v1`, `git diff --stat/--name-only`, and `test ! -f ... || cat ...`. These covered the requested policies, plan, readiness findings 3–6, final P5b review 3, active handoff, relevant architecture/task rules, named code and the weighted integrator. Commands shown inside historical logs were read, not executed.

The source-tree checks were:

```sh
Q=/private/tmp/claude-501/-Users-apple-Desktop-DEV-maxwell-Cobra/65e288c1-f167-44a2-b378-f7040ac25f6b/scratchpad/libigl_quarantine_20261031
for part in libigl comiso eigen; do
  git -C "$Q/$part" -c core.fsmonitor=false rev-parse HEAD
  git -C "$Q/$part" -c core.fsmonitor=false status --porcelain=v1 --untracked-files=all
  git -C "$Q/$part" remote -v
  git -C "$Q/$part" archive HEAD | shasum -a 256
done
```

Additional Git reads used `ls-tree HEAD`, `ls-tree -r HEAD` (filtered for unusual file modes), `ls-tree -r --name-only HEAD`, `tag --points-at HEAD`, `log -1 --format=...`, and `cat-file -t/-p refs/tags/v2.4.0`. All were local reads. A search for packed-refs reported that CoMISo/Eigen have no packed-refs file; that was not treated as evidence about remote publication.

The only numerical command was an original standard-input Python calculation:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
# Read only the three named public cases, check their files against
# the pinned public manifest, calculate norms/angles/density agreement.
# Separately assemble and solve the nine-vertex planar gradient
# normal equations with NumPy for scales 1 and 3.
PY
```

Exit 0; the measured results are given above. No repository module or code from the quarantined folders was imported. This command was an algebra/public-input check, not MIQ execution.

The launcher inspection used `command -v sandbox-exec`, the harmless sandbox-exec/true command quoted above, and `man sandbox-exec | col -b | head -n 70`. The launcher failed before executing true; the documentation read succeeded.

The public reference manifest SHA-256 is still `be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934`. Reviewed plan SHA-256: `92f822edce7ad524dc9f27907c87b5e6b31196fbc9dc4f8918472a33f8dae7f5`. Final repository status matches the initial status: existing changes to .agents/RUN_PLAN.md and .claude/settings.json, and the same untracked entries. This review adds no repository changes.



## 2026-10-31 — Increment 14 / P5c readiness review 2

**NOT READY**

Both required changes from readiness review 1 are answered correctly. One new, reproduced numerical false pass remains: finite UV coordinates can overflow during the area calculation, allowing a collapsed map to receive zero folds, zero zero-area triangles and clean seams. This falls inside the agreed narrow verification contract; it does not ask for stronger run-history checks.

This is a readiness review of draft 2, SHA-256 `65a1c8e681317a6aac76060c4914ca92125b606bcf2d34500f7bd4d76481d02b`. It is not an implementation or results checkpoint. No private geometry, private run data or excluded directory was opened. No repository file was changed. No quarantined code was built, compiled, imported or executed; no network access was used.

### Required changes

1. **Require finite calculated areas before accepting map counts or an assessment.**

   **Location:** plan lines 187–188, 211–214 and 237–245; `Cobra/src/facade_copilot/field_mesh.py:236–245`; pinned `libigl/include/igl/copyleft/comiso/miq.cpp:1414–1418`.

   **Problem:** Map validity currently requires finite UV, then delegates counting to P5a's existing functions. Those functions check finite coordinates but do not check finite calculated areas. Subtraction of overflowing products can produce NaN. Both `A < 0` and `A <= threshold` are false for NaN, so such triangles disappear from both counts. MIQ's `Area <= 0` has the same weakness. Its printed flip cross-check therefore cannot close this gap.

   I reproduced this using only the selected checked-in counting functions and two synthetic triangles:

   ```python
   F = np.array([[0, 1, 2], [0, 2, 3]])
   UV = 1e200 * np.repeat(np.arange(4.)[:, None], 2, axis=1)
   corners = UV[F].reshape(-1, 6)
   ```

   Every UV coordinate is finite. Every vertex lies on `u = v`, so both triangles have exactly zero mathematical area. FUV is in range and each UV id consistently belongs to one original vertex. The functions return:

   | Fixture | Calculated areas | Folded | Zero-area | Score | Seam failures | Count of A ≤ 0 |
   |---|---|---:|---:|---:|---:|---:|
   | Regular unit square | 0.5, 0.5 | 0 | 0 | 0 | 0 | 0 |
   | Collapsed, ordinary coordinates | 0, 0 | 0 | 2 | 2 | 0 | 2 |
   | Same collapse, coordinates scaled by 1e200 | NaN, NaN | 0 | 0 | 0 | 0 | 0 |

   This establishes a defect in the proposed numerical check, not an observed result from a future P5c verifier or MIQ run. It is new evidence for revisiting this particular previously accepted check. It does not reopen the accepted API, scale, orientation, seam definition or tolerances.

   **Concrete fix:** Add an explicit P5c requirement that all signed areas used for classification are finite, before interpreting fold/zero-area counts, comparing the printed count or assigning any map assessment. Arithmetic failure must give no map claim; for a child that exited 0, support `MIQ_ERROR` with an explicit numerical-output reason. A pre-existing supported lifecycle failure keeps its status and records the unusable map. `--verify` must refuse recorded counts or `FOLD_FREE`/`FOLDS`/`SEAM_ERROR` assessments for such a map. Add the large finite collapsed fixture beside an ordinary valid control and the ordinary collapsed control, including a refreshed-hash attack claiming zero counts. This can be a P5c wrapper check; no P5a/P5b tolerance change or reopening of their verdicts is needed.

### Non-blocking points

- **Review 1, required change 1: answered.** Lines 32–47 match the driver's four exit-12 paths. The LU failure returns before corner allocation (`integrate_weighted.h:246–251,312–315`); the driver nevertheless writes the empty file before testing the Boolean (`field_to_mesh.cpp:103–112`). Empty and complete-finite false-return controls remain allowed, a missing file is attacked, and the non-finite reason requires complete functions containing a non-finite value. Exit 12, no completion marker, exact final reason and saved-reason agreement remain required. Unknown reasons are refused. The current checker remains unfixed until Part 0 is implemented, as the plan states.

- **Review 1, required change 2: answered.** Lines 208–245 separate how the attempt ended from what its retained map shows. Seam failure has priority over folds. Supported child and parent failures retain their status; valid retained maps still require counts, assessment and helper comparison. Missing/malformed maps support no map claim. Normal success requires exit 0 and every valid output. The complete-map/non-zero-exit and parent-fault controls, plus the altered-label, suppressed-metric and altered-assessment/count attacks, cover the earlier contradiction. Comparing only helper files that survived a failure is sensible; normal attempts require all of them. The printed-count comparison applies when that line survived in the log. This does not require reconstructing an absent line after a failure.

- **`--already-offline`: a reasonable explicit public verification option.** It addresses nested-sandbox launcher failure without allowing a private run to fall back to an unwrapped child. Treat it as the caller's assertion of an existing offline environment, not as a mechanism that creates or proves network isolation. Validate the recognized public plan, exact case set and pinned input identity before launching anything; a folder's name alone is insufficient. Keep the private-plan refusal before any child launch and print use of the option. The exception at lines 127–130 should also say whether it covers public `--verify --replay` children or only `--helpers-only`; either bounded public interpretation is implementable. Do not silently broaden it to case creation or private verification. Synthetic tests can check launch arguments and early refusal without accessing private data or attempting a network connection. I did not retest sandbox-exec or the environment's network isolation.

- **Stand-in rule: clarify the last sentence at lines 254–255.** Literally, it skips tests needing the real program when it is absent and uses a stand-in “otherwise”, when it is present. State the intended split directly: harness controls and attacks use an isolated stand-in; real-driver integration tests use the real binary when present and skip when absent; neither builds dependencies during the canonical suite. Stand-in outputs exercise file handling and refusal rules, and cannot satisfy the actual build, planar or twelve-case evidence gates. Those separate gates already require real numerical execution, so this is a test-wording point rather than another numerical-design blocker. Never overwrite the actual tool binary to install a fixture.

- **Wrong inputs, code, mappings and counts:** apart from the arithmetic gap above, the stated contract provides the necessary checks. Input reconstruction and field/prepare comparisons must use the pinned reference for that exact case, rather than just an internally consistent saved copy. Code comparison includes the harness and counting code, the driver source and the recorded binary identity. Integer/range/shape checks and the association `FUV[f,k] → F[f,k]` precede corner extraction; seams use the original reference F. Counts and assessment are recomputed independently of the saved status. Refreshed hashes cannot excuse a mismatch in any of these comparisons. A coherent rewrite of an entire history remains outside scope, as already accepted. Adding direct wrong-source, wrong-binary and wrong-prepare/off attacks would make these mandatory checks easier to audit; they do not need a broader verifier design.

- **No new mathematical or status contradiction found.** The supplied-data helper sequence, fixed rounding/stiffening arguments, cut-corner indexing, scale prediction and planar gate still agree with the pinned source. I rechecked the relevant source sections and all three local commit/archive pins; the trees are clean and hashes match the plan. Earlier accepted acquisition/build decisions remain accepted. The licence, angle-range and negative-result wording now incorporate the earlier refinements. “Parallel” at line 165 should mean collinear, including antiparallel. A clean map still does not establish global injectivity or panel quality, which remain outside this checkpoint.

### Commands run

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. Only this report was written, under `/private/tmp`. No suite, planned case, driver, compiler, installer, fetch, commit or network test was run. Commands quoted inside inspected files were not executed.

Read-only inspection used:

```sh
pwd
git status --short
git diff --stat
git diff --name-only
git -c core.fsmonitor=false status --porcelain=v1
rg --files -g 'AGENTS.md' -g 'ARCHITECTURE.md' -g 'IMPLEMENTER_REVIEWER_PROTOCOL.md' -g 'TASKS.md' -g 'INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md' -g 'review-log.md' -g 'maxwell-cai-handoff.md' -g '!**/runs/**' -g '!**/tests/rhino/**' -g '!**/*roof*/**' -g '!**/*Roof*/**' -g '!**/*ROOF*/**'
cat AGENTS.md Cobra/AGENTS.md Cobra/ARCHITECTURE.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md Cobra/TASKS.md
cat Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md
tail -n 260 .agents/review-log.md
wc -l Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md .agents/review-log.md
rg -n '^## ' .agents/review-log.md | tail -n 8
sed -n '5511,5577p' .agents/review-log.md
sed -n '5577,5647p' .agents/review-log.md
test ! -f .agents/maxwell-cai-handoff.md || cat .agents/maxwell-cai-handoff.md
```

Additional bounded `rg -n`, `nl -ba ... | sed -n ...`, `sed -n` and `head` reads covered the named four code files, `Cobra/tests/test_increment12_p5a.py`, `Cobra/tests/test_increment13_p5b.py`, and the task/protocol rules. No test module was imported. `shasum -a 256` covered the plan, both AGENTS files, the four named code files and the review log.

Pinned-source reads and identity checks:

```sh
Q=/private/tmp/claude-501/-Users-apple-Desktop-DEV-maxwell-Cobra/65e288c1-f167-44a2-b378-f7040ac25f6b/scratchpad/libigl_quarantine_20261031
for part in libigl comiso eigen; do
  git -C "$Q/$part" -c core.fsmonitor=false rev-parse HEAD
  git -C "$Q/$part" -c core.fsmonitor=false status --porcelain=v1 --untracked-files=all
  git -C "$Q/$part" archive HEAD | shasum -a 256
done
```

`nl -ba ... | sed -n ...` inspected only these libigl source sections: `miq.cpp:948–980,1200–1255,1300–1436,1440–1538`, `miq.h:75–125`, `comb_frame_field.cpp:30–74` and `compute_frame_field_bisectors.cpp:28–65`. All are source-data reads.

The numerical reproducer, exit 0:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import ast
from pathlib import Path
import numpy as np
p = Path('Cobra/src/facade_copilot/field_mesh.py')
tree = ast.parse(p.read_text())
names = {'ParamError', 'fold_count', 'interior_edges', 'seam_check'}
selected = [n for n in tree.body
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
ns = dict(np=np, ZERO_AREA=1e-12, SEAM_TOL=1e-9,
          _QUARTERS=[np.array([[1,0],[0,1]]), np.array([[0,-1],[1,0]]),
                     np.array([[-1,0],[0,-1]]), np.array([[0,1],[-1,0]])])
exec(compile(ast.Module(body=selected, type_ignores=[]), str(p), 'exec'), ns)
F = np.array([[0,1,2], [0,2,3]])
regular = np.array([[0.,0.],[1.,0.],[1.,1.],[0.,1.]])
for label, UV in [
    ('regular', regular),
    ('collapsed_small', np.repeat(np.arange(4.)[:,None],2,axis=1)),
    ('collapsed_large', 1e200*np.repeat(np.arange(4.)[:,None],2,axis=1))]:
    corners = UV[F].reshape(-1,6)
    with np.errstate(over='ignore', invalid='ignore'):
        fc = ns['fold_count'](corners)
        seams = ns['seam_check'](F, corners)
    print(label, 'finite_uv=', bool(np.isfinite(UV).all()),
          'areas=', fc['area'].tolist(), 'folded=', len(fc['folded']),
          'zero_area=', len(fc['zero_area']), 'score=', fc['score'],
          'seam_failures=', len(seams),
          'A_le_zero=', int((fc['area'] <= 0).sum()))
PY
```

Only those four selected repository definitions were evaluated, with synthetic arrays and NumPy. No surface loader, run-data reader or quarantined source was executed. Final repository status matches the initial status: the same three tracked modifications and the same untracked entries.

Report checks used `head -n 7`, `wc -l` and `shasum -a 256` on this temporary report, repeated the plan hash and repeated `git -c core.fsmonitor=false status --porcelain=v1`. The heading and verdict were present, the plan hash was unchanged and repository status was unchanged.


## 2026-10-31 — Increment 14 / P5c readiness review 3

**READY**

Draft 3 is ready to freeze. Readiness review 2's required change is answered correctly, and its wording points have been incorporated without a new blocking contradiction. This is approval of the Class B plan, not an implementation, build or numerical-results checkpoint. Previously accepted points remain closed.

Reviewed draft SHA-256: `5dc594f69077443df816594c9d669b2e6688d038e7b000101e84ee96f83c9ec4`.

### Required changes

None.

### Non-blocking points

- **Finite-area requirement: answered.** Plan lines 189–192 put the new check before P5a's counting functions. Lines 215–219 require every computed signed area to be finite before a map can receive counts or an assessment. Line 226 makes area overflow an output error even after child exit 0. Lines 231–233 preserve an already supported failure status; an unusable map receives assessment `none` under lines 215–219. Verification lines 243–251 apply those rules regardless of status and allow no map claim from malformed output. Together these refuse recorded zero counts or any `FOLD_FREE`, `FOLDS` or `SEAM_ERROR` assessment for the overflowing map. No P5a/P5b tolerance or counting-code change is required.

- **All three fixtures and the attack: present and correct.** Lines 255–264 require controls made by the current code, refreshed hashes for attacks, a regular unit square, an ordinary collapsed map, and the same collapse scaled by `1e200`, plus an attack claiming zero counts for the last fixture. I independently evaluated the expression at `field_mesh.py:241–245` on the synthetic two-triangle square used in review 2:

  | Fixture | Finite UV | Computed signed areas | Existing folded / zero-area counts | Draft 3 treatment |
  |---|---|---|---|---|
  | Regular unit square | Yes | 0.5, 0.5 | 0 / 0 | Valid map |
  | Ordinary collapse onto `u = v` | Yes | 0, 0 | 0 / 2 | Valid map with two zero-area triangles; assessment `FOLDS` |
  | Same collapse scaled by `1e200` | Yes | NaN, NaN | 0 / 0 | Invalid map; no counts or map claim |

  The ordinary collapse is valid as a complete numerical map, not fold-free. The large collapse must not inherit the old zero counts. Refreshing hashes cannot make its areas finite; even an otherwise supported failure record cannot retain a zero-count map claim. The local script checked that implication of the proposed rule. It did **not** run a P5c verifier or demonstrate a passing implementation of the attack test.

- **The printed-count check remains secondary.** The pinned source at `libigl/include/igl/copyleft/comiso/miq.cpp:1414–1418` computes the determinant and tests `Area <= 0`; NaN fails that comparison. Draft 3 correctly places finite-area validation ahead of the cross-check and limits the cross-check to valid maps. The printed count cannot rescue an unusable map.

- **Offline option: clarified.** Lines 127–132 describe `--already-offline` as the caller's assertion, require the exact public case set and pinned inputs before a child starts, and expressly cover helper rebuilds and public replay only. This fits lines 120–125: private children still require the network-denying wrapper. It does not broaden the exception to creating runs or private verification. I did not test network isolation.

- **Stand-ins: clarified.** Lines 262–264 assign harness controls and attacks to a separate temporary stand-in, keep the actual binary intact, and skip real-driver tests when it is absent. The stand-in cannot satisfy the build, planar or case gates. The canonical suite builds no driver.

- **Other wording and attacks: incorporated.** Line 167 explicitly includes opposite vectors in the collinear refusal. Lines 257–259 add direct wrong-source, wrong-driver-hash, wrong-`input.off` and wrong-`prepare.json` attacks alongside the existing mapping/count attacks. Lines 231–234 and 299–303 retain the distinction between an unfinished attempt and a negative numerical result. The narrow scope at lines 22–25 and 266–268 remains intentional and sufficient for this checkpoint. No further requirement about reconstructing run history is added.

Implementation review must still establish that the finite-area guard precedes classification, that numerical output failures are clearly recorded, and that the real verifier refuses the stated attacks. Those are checks against this plan, not reasons to delay freezing it.

### Commands run

All commands ran from `/Users/apple/Desktop/DEV/maxwell`. No repository file was modified. No excluded directory, private geometry or private run data was opened. No suite, driver, build, compiler, installer, fetch, commit or network operation was run. The quarantined source was read only as text. The only executed numerical code was a local synthetic NumPy calculation; it imported no repository or quarantined module.

Read-only shell inspection:

```sh
pwd && rg --files -g 'AGENTS.md' -g 'ARCHITECTURE.md' -g 'IMPLEMENTER_REVIEWER_PROTOCOL.md' -g 'TASKS.md' -g 'INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md' -g 'review-log.md' -g 'field_mesh.py' -g 'maxwell-cai-handoff.md' -g '!**/roof*/**' -g '!**/Roof*/**' -g '!**/tests/rhino/**' -g '!**/runs/**' -g '!**/BaseSrf*'
cat AGENTS.md Cobra/AGENTS.md Cobra/ARCHITECTURE.md Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md Cobra/TASKS.md
tail -n 240 .agents/review-log.md
awk '/^## / {entry=$0 ORS; next} {entry=entry $0 ORS} END {printf "%s", entry}' .agents/review-log.md
nl -ba Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md
nl -ba Cobra/src/facade_copilot/field_mesh.py
wc -l Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md Cobra/src/facade_copilot/field_mesh.py && nl -ba Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md | sed -n '1,205p'
nl -ba Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md | sed -n '204,330p'
nl -ba Cobra/src/facade_copilot/field_mesh.py | sed -n '1,90p;210,325p'
test ! -f .agents/maxwell-cai-handoff.md || cat .agents/maxwell-cai-handoff.md
sed -n '1,220p' Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md
sed -n '1,35p' .agents/maxwell-cai-handoff.md
Q=/private/tmp/claude-501/-Users-apple-Desktop-DEV-maxwell-Cobra/65e288c1-f167-44a2-b378-f7040ac25f6b/scratchpad/libigl_quarantine_20261031
nl -ba "$Q/libigl/include/igl/copyleft/comiso/miq.cpp" | sed -n '1402,1436p'
shasum -a 256 Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md Cobra/src/facade_copilot/field_mesh.py .agents/review-log.md
GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false diff --numstat -- Cobra/INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md Cobra/src/facade_copilot/field_mesh.py
```

The synthetic check used this command, exit 0:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python - <<'PY'
import hashlib
import json
import numpy as np

# Synthetic arrays only. Expression copied from field_mesh.py:241-245.
F = np.array([[0, 1, 2], [0, 2, 3]])
regular = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])
collapsed = np.repeat(np.arange(4.)[:, None], 2, axis=1)
for name, UV in [('regular', regular), ('collapsed', collapsed),
                 ('collapsed_large', 1e200 * collapsed)]:
    c = UV[F].reshape(-1, 6)
    with np.errstate(over='ignore', invalid='ignore'):
        A = 0.5 * ((c[:, 2] - c[:, 0]) * (c[:, 5] - c[:, 1])
                   - (c[:, 3] - c[:, 1]) * (c[:, 4] - c[:, 0]))
        folded = A < 0
        zero = ~folded & (A <= 1e-12 * np.median(np.abs(A)))
    finite = bool(np.isfinite(A).all())
    print(name, 'finite_uv=', bool(np.isfinite(UV).all()),
          'areas=', A.tolist(), 'finite_areas=', finite,
          'old_folded=', int(folded.sum()), 'old_zero=', int(zero.sum()),
          'new_map_eligible=', finite)
    if name == 'regular':
        assert A.tolist() == [0.5, 0.5] and finite and not zero.any()
    elif name == 'collapsed':
        assert A.tolist() == [0., 0.] and finite and int(zero.sum()) == 2
    else:
        assert np.isnan(A).all() and not finite
        assert not folded.any() and not zero.any()
        # Model the proposed rule, not a P5c verifier.
        record = dict(status='MIQ_ERROR', assessment='FOLD_FREE',
                      folded=0, zero_area=0, seam_failures=0)
        payload = json.dumps(record, sort_keys=True).encode()
        refreshed_hash = hashlib.sha256(payload).hexdigest()
        assert refreshed_hash == hashlib.sha256(payload).hexdigest()
        claims_map = record['assessment'] != 'none' or any(
            key in record for key in ('folded', 'zero_area', 'seam_failures'))
        refused = not finite and claims_map
        assert refused
        print('refreshed_hash_zero_count_attack:', 'refused by proposed rule=', refused)
        for status in ('MIQ_ERROR', 'MIQ_TIMEOUT', 'INTERRUPTED', 'ERROR'):
            assessment = 'none' if not finite else 'FOLD_FREE'
            assert assessment == 'none'
        print('supported_failure_statuses: retained; map assessment: none')
print('synthetic arithmetic and rule checks passed')
PY
```

The command listing omits only explanatory Python comments from the executed script. Tool discovery inspected available tool metadata. `apply_patch` wrote this temporary report. Final checks read its heading, checked its required sections, and repeated the three repository-file hashes above.


## 2026-10-31 — Increment 14 / P5c implementation review 1

**REPAIR REQUIRED — one blocking check linking the build to its source is missing. The public numerical results reproduced.**

| Exit criterion | Verdict | Evidence and limits |
|---|---|---|
| 1. Part 0; P5b repeat; suite | PASS for independently checked scope | All four exit 12 rows match the table, including empty or complete functions for `integrate returned false`, and complete non-finite functions for the last row. Six controls and eight attacks are present. Selected P5a tests: 24 passed. P5b verification passed; independently compared all 20 `final.txt` files with the preceding `..c` run: all identical. The implementer's 712-test full-suite result was not rerun or independently confirmed. |
| 2. Acquisition and build | Public records match; checker needs R1 | Recorded pins and tree digests match draft 3. Independently hashed the promoted libigl, CoMISo and Eigen files against the acquisition record. Actual build-record source hashes match the reviewed driver, build script and acquisition script. Flags retain assertions; only the five named object files are present. No fetch or rebuild performed. Historical acquisition order, first-attempt build and absence of other downloads remain claims supported by the records, rather than events independently observed here. |
| 3. Planar gate | PASS, public | Saved P1/P2 checks recompute; real-driver planar test passed. Jacobian errors are 1.78e-15 and 8.60e-16; UV difference is 7.11e-15. Areas are positive. Creation gates the planned cases on this result. |
| 4. Twelve attempts; verification and attacks | Public PASS except R1; private portion unverified | Public verifier passed and replayed all ten completed cases byte for byte. All 50 P5c tests passed, including the listed controls and attacks. No private folder was opened or verified. |
| 5. Results and interpretation | Public numbers confirmed; private claims not independently checked | All ten public maps independently have zero folds, zero-area triangles and seam failures. P5a's pinned public case records also report zero at round 0 and the last round. Independently computed gradient medians range from 0.987292 to 1.017546, consistent with 0.99–1.02 when rounded to two decimals. The saved K_T1 probe is identical. The Results section fairly limits the comparison, treats replay as repeated computation, leaves the route unsuccessful on its reported private counts, and makes no mesh or solver claim. |
| 6. Independent checkpoint | REPAIR REQUIRED | R1 below must be repaired against the existing criteria. This is a checker defect, not evidence that the public executable or its numerical results are wrong. |

| Numbered verification item | Review result |
|---|---|
| 1. File set and hashes | Implemented; additions, removals and changed bytes are detected. |
| 2. Code | Saved sources and binary identity are checked, but the source hashes in the build record are ignored: R1. |
| 3. Inputs and settings | Pinned reference manifest and case files, rebuilt OFF text, raw field hash, reference values and fixed settings are checked. Seam failures use the reference F. |
| 4. Map under every status | Integer FUV, dimensions, ranges, finite UV, corner ownership and finite signed areas precede counting. Recorded map numbers must exactly match recomputation, including failure records. |
| 5. Attempt status | Normal completion needs exit 0, valid outputs and matching assessment. Non-zero completion can retain a valid map under `MIQ_ERROR`; parent faults retain their separate status and map. Failure controls passed. |
| 6. Helpers | Rebuilt for each valid map; present arrays compared byte for byte; normal completion requires all helpers. |
| 7. MIQ flip cross-check | Last printed count is compared with `A <= 0`, separately from the small-positive-area threshold. |
| 8. Time | Timeout needs no return code and at least 900 s. A returned child's printed time is checked against the budget; parent overhead is flagged. No extra timeline guarantees were required. |

**Required changes**

| ID and location | Reproduction and effect | Concrete fix |
|---|---|---|
| R1 — `Cobra/scripts/increment14_p5c.py:600–612`, especially line 609 | On a temporary copy of the passing public folder, replace only the `miq_driver.cpp` hash in `build_record.txt` with 64 zeros and refresh only that file's manifest entry. Leave the sources, plan, binary, inputs, outputs and every count unchanged. `verify(..., already_offline=True)` still returns `ok=True`, with no errors. Reproduced by `/private/tmp/cobra_p5c_review_build_attack.py`; both baseline and altered folder passed. The build record can therefore openly identify a different source from the reviewed snapshot without refusal. Since creation snapshots current sources without checking which sources built the existing binary, a stale binary's recorded source mismatch is also missed. This falls within the agreed right-code check; it does not require detecting a consistent rewrite of a whole folder. | Parse the named build-record entries. Require its `miq_driver.cpp`, `build.sh` and `acquire.py` hashes to equal the corresponding current/saved source hashes, its acquisition hash to equal the saved acquisition record's hash, and its named program hash to equal the binary in use. Refuse missing or mismatched entries. Add a passing-baseline, refreshed-manifest regression for a changed build source hash; make the temporary stand-in fixture supply an honest complete build record. No new cryptographic build proof is requested. |

**Non-blocking points**

| Point | Finding |
|---|---|
| Private-data limit | I did not open private geometry, any forbidden input, or any folder whose name contains `roof`. Consequently I cannot independently check the Results section's roof counts, timings, diagnostics, private planar check, helper rebuild or verification claim. I reviewed the shared code that computes those results: both plans use the same driver, settings, corner mapping, assessment and verifier; the plan selects different references and case IDs. Equality of the private folder's saved code with this reviewed code remains dependent on the implementer's verification claim, because inspecting that folder is forbidden. |
| Driver and numerical path | The driver follows the frozen helper sequence, uses the first two field vectors unchanged, rejects collinear inputs, calls the specified overload with the exact fixed arguments, and writes UV/FUV directly. The dependency source confirms FUV comes from the cut mesh. The finite-area guard precedes both counting functions. No numerical defect found in this path. |
| Seam-edge reporting | `_helper_summary` at `Cobra/scripts/increment14_p5c.py:206` reports `seam_flags`, a count of non-zero face-edge entries. It does not report the distinct seam-edge count promised among the supplementary measures. For public C_T6, these are 310 entries and 223 distinct edges. The existing name is accurate; adding the distinct count would complete that diagnostic. This does not affect `seam_failures`, map assessment or the route decision. |
| Public independent calculation | `/private/tmp/cobra_p5c_review_counts.py` uses its own signed-area and edge/quarter-turn calculations, without importing either counting implementation. Checked all ten maps, including cut-map case C_T6. Largest best seam residual was 2.665e-15. Gradient percentiles were independently recomputed as well. |
| Scope and boundaries | Class B review only. No dependency fetched, installed or rebuilt; no network use; no repository file modified and no commit. The broader suite was not rerun because the requested focused tests and public replays passed, and the identified gap needs a new targeted regression rather than a broad numerical rerun. P5a/P5b remain not passed. |

**Commands run**

From `Cobra/`, `PY` below means `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Every test, verifier and independent evidence script used `PYTHONDONTWRITEBYTECODE=1`. Pytest's cache provider was disabled to avoid repository writes.

| Command | Result |
|---|---|
| `$PY -m pytest -p no:cacheprovider tests/test_increment14_p5c.py -q` | 50 passed in 105.77 s; no skips. |
| `$PY -m pytest -p no:cacheprovider tests/test_increment12_p5a.py -k 'exit_12 or integration or marker or functions_that' -q` | 24 passed, 94 deselected in 108.95 s. |
| `$PY scripts/increment14_p5c.py --verify runs/increment14_p5c_20261031 --already-offline --replay` | VERIFY PASS; 10 cases, planar passed, 10 replayed. Offline option use was printed. |
| `$PY scripts/increment13_p5b.py --verify runs/increment13_p5b_20261031d` | VERIFY PASS. |
| `$PY /private/tmp/cobra_p5c_review_counts.py` | All independent public counts and gradient percentiles agree; 20/20 P5b finals identical; promoted dependency files and actual build source hashes agree with records. |
| `$PY /private/tmp/cobra_p5c_review_build_attack.py` | Baseline passes; changed build-source hash incorrectly passes, reproducing R1. Temporary copy removed automatically. |
| Read-only inspection using `git status --short`, `git diff`, `cat`, `sed`, `rg`, `nl`, `wc` and `ls`; inline public C_T6 seam-edge calculation | Reviewed agreements, architecture/protocol/task context, draft 3 and Results, all scoped code/tests, acquisition/build records and relevant local dependency source. Repository status unchanged at the end. |


## 2026-10-31 — Increment 14 / P5c implementation review 2

**PASS — R1 is repaired. No required changes. Private roof numbers cannot be checked by me.**

This is the bounded Class B implementation checkpoint, not a positive result for the route. The Results section still reports failure of the stated target and returns the route to the user. P5a and P5b remain not passed.

| Exit criterion | Verdict | Evidence and limits |
|---|---|---|
| 1. Part 0; P5b repeat; suite | Earlier checks remain closed | Repair did not touch these checks. The implementer's full-suite result is 721 passed; I did not independently rerun it. The focused suite passed all 59 tests in 129.02 s. No finding justified the roughly 26-minute full rerun. |
| 2. Acquisition and build; R1 | PASS for the repair | `build_record_problems` checks all three requested source hashes, the acquisition hash and the program hash. Verification also checks saved/current sources, saved/current acquisition records and the actual binary against the plan. Together these connect the named build hashes to both the saved files and code in use. Creation applies the same check before making the output folder or reading reference inputs. No fetch or rebuild was performed. Earlier acquisition-history limits remain. |
| 3. Planar gate | Closed; public recheck passes | The repaired public folder verifies with `planar_passed=True`. Both planar runs' seven numerical output files are byte-identical to the earlier folder. No planar or numerical-path change appears in the saved harness comparison. |
| 4. Attempts; verification; attacks | PASS for public and repair scope | Public verification passes and replays all ten completed cases. The earlier R1 attack, applied to the new folder with only the build-record manifest entry refreshed, now fails solely because the `miq_driver.cpp` source hash differs. Private runs were not inspected or verified. |
| 5. Results and interpretation | Consistent with checked public evidence; private claims unverified | All 70 primary public map/helper outputs, seven probe outputs and 14 planar outputs match the earlier folder byte for byte: 91/91. Earlier public counts and gradient conclusions remain closed. The repeated computation is labelled as such. The claim of 84 unchanged planned-case files across both public and private runs cannot be fully checked: I confirmed the public 70, not the private 14. Private counts, timings, diagnostics and replay remain implementer claims. |
| 6. Independent checkpoint | PASS, bounded | Required change R1 is closed. No new false pass or false refusal was found within the agreed wrong-code, wrong-input and fold/seam-count scope. This verdict does not authorize another experiment, meshing or solver work. |

### Required changes

| Item | Finding |
|---|---|
| None | No blocking defect found. |

### Non-blocking points

| Point | Finding and suggested follow-up |
|---|---|
| Creation regression tests a different mismatch than its name suggests | At `Cobra/tests/test_increment14_p5c.py:414–419`, appending a zero hash for `miq_driver.cpp` puts it after `program:`. The parser therefore treats it as a replacement program digest. I reproduced that the only error is `the build record names a different program, or none`. The test would still pass if creation stopped checking source hashes but retained its program-hash check. Replace the existing source-entry digest in place and assert the source-specific error. This is a coverage weakness, not a current implementation failure: I independently replaced the real record's source digest in a temporary copy, called `create` with reference reads/child launches set to fail if reached, and confirmed a source-specific refusal with no output folder created. |
| Other R1 regressions exercise their stated checks | The `clean` fixture verifies before alteration. The five parameterized attacks at test lines 392–404 replace the intended entry, refresh only the build-record manifest entry, and demand the relevant error. The missing-entry test removes `build.sh`; the real-record control passes. Independently, changing and removing each of the five required entries produced exactly its expected error, while the unchanged real record passed. |
| Distinct seam edges: resolved | `_helper_summary` at `Cobra/scripts/increment14_p5c.py:206–214` converts flagged face edges to sorted vertex pairs and removes duplicates. The two-triangle regression correctly flags both sides of shared edge 0–2. An independent set-based calculation agrees for every public case; C_T6 has 310 flagged entries and 223 distinct edges. The summary is recomputed during verification. No change to seam-failure counting or map assessment was found. |
| Private-data boundary | I did not open private geometry or private run data, including the excluded input and run folders. Roof numbers cannot be checked by me. Published aggregate statements in the plan were read as claims, not independently established facts. |
| Review boundary | Saved old/new harness comparison shows only the build-record check, its creation guard, distinct-edge summary and its two call-site updates. Other saved source files are unchanged between the public folders. Earlier driver, statuses, map assessment, finite-area guard and public-count checks remain closed. No repository file was modified; no commit, network access, dependency installation, fetch or build occurred. |

### Commands run

All Python commands ran from `/Users/apple/Desktop/DEV/maxwell/Cobra/` with `PYTHONDONTWRITEBYTECODE=1`. `$PY` means `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Inline scripts used only public files, synthetic arrays and temporary copies outside the repository.

| Command | Result |
|---|---|
| `$PY -m pytest -p no:cacheprovider tests/test_increment14_p5c.py -q` | Exit 0; 59 passed in 129.02 s, no skips. |
| `$PY scripts/increment14_p5c.py --verify runs/increment14_p5c_20261031b --already-offline --replay` | Exit 0; VERIFY PASS, ten cases, planar passed, ten replayed. Offline option use was printed. |
| `$PY - <<'PY'` — earlier R1 reproduction adapted to the new public folder | Copied only `runs/increment14_p5c_20261031b` to a temporary `public` folder; baseline `verify(..., already_offline=True)` passed. Replaced the single driver-source digest in `build_record.txt` with 64 zeros; refreshed only `manifest['files']['build_record.txt']`. Verification returned `ok=False` with exactly the source-hash error. Temporary copy removed automatically. |
| `$PY - <<'PY'` — byte comparison and saved-source diff | Compared matching relative file sets for `uv.txt`, `fuv.txt`, `mmatch.txt`, `singular.txt`, `seams.txt`, `pd1c.txt`, `pd2c.txt` under the two named public folders using `read_bytes()`. All 91 files identical. Printed the saved harness diff; separately checked the other four saved sources are unchanged. |
| `$PY - <<'PY'` — parser and creation controls | Unchanged real record passed. Changed and removed each of three source entries, acquisition digest and program digest: ten expected refusals. Source-only creation mismatch refused before reference access, child launch or output creation. Also reproduced the checked-in creation-test coverage weakness described above. |
| `$PY - <<'PY'` — independent distinct-edge check | For all ten public cases, read public reference F and saved seam flags; inserted sorted endpoints of flagged edges into a Python set. Every saved `seam_edges` value agrees. |
| Read-only `cat`, `sed`, `nl`, `rg`, `tail`, `git status --short`, `git diff`, `shasum -a 256` | Read repository agreements, architecture, protocol, tasks, handoff, frozen plan including Repair round 1, last review-log entry, scoped code/tests and public build record. Repository status unchanged. `git diff --check` also reported existing trailing whitespace in unrelated `.claude/settings.json:10`; no change made. |

Reviewed SHA-256 values:

- Plan: `d4f06da9f23447bab84546b98a126c7cbeb71b89d51496c2c044c1c0e11252e2`
- Harness: `51bb99d72ec2b0130d88be2851cd9c51fd07b9c43c8babd8abff09f8bfa44447`
- Focused tests: `532e373755660ec1c03f0478c873d6fdcdcb6dc8a262a286cd857937840fb0c7`


## 2026-11-26 — Increment 15 / T1 review A (readiness, checkpoint 1, checkpoint 2)

- **(A) Readiness — NOT READY.** Draft 2 preserves the specified geometry, numerical limits, caps and labels. It leaves out required reporting and does not fully define what happens when Cobra and the independent verifier disagree.
- **(B) Checkpoint 1 — REPAIR REQUIRED.** I reproduced the evidence for all 15 labels and five open cases. The verifier still misses a face piercing and accepts a mesh with pinched vertices as a manifold.
- **(C) Checkpoint 2 — REPAIR REQUIRED.** The movement row, no-cap replay, frozen hashes and file-read checks passed. Cobra can claim a repair with inward winding, the solve deadline is checked late, and the runner can fail while recording a rejected result.

The blind run remains unstarted. I did not run Cobra’s solver or obstruction check on any benchmark input. I wrote scratch files only under `/private/tmp`.

### Required changes

1. **A — Carry the full reporting contract into the plan.** The case report omits local scores for the three twisted patches, a comparison of the reflection pairs A15/A75 and A30/A60, and an explicit worst cap excess. Add these to the required output, including a definition of the affected patch and a requirement to explain any observed pair asymmetry. Correct the example command to show `--freeze ... --fixtures ...` followed by `--run ...`. [Plan, line 229](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:229) · [Specification, line 29](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:29)

2. **B — Check for intersections beyond shared vertices and edges.** The verifier discards every pair of faces that shares any vertex. Two convex planar quads sharing only vertex 0 passed the contact check even though a nonshared edge pierced the other quad at `(1, 1, 0)`. Keep the centroid search. For faces with shared indices, allow the shared vertex or edge itself and test for intersections beyond it. Add the piercing case alongside the test for allowed shared contact. [Verifier, line 312](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:312) · [Plan, line 81](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:81)

3. **B — Check that the faces around each vertex form one closed ring.** I pinched a subdivided cube at two pairs of vertices. It passed every implemented topology check with Euler characteristic zero, even though each pinched vertex had two separate rings of incident faces. Check for one ring per vertex and add the pinched mesh as a regression test. [Verifier, line 105](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:105)

4. **B — Finish the layout record and listed verifier tests.** The recorded crossing-angle distribution uses only corner 0, although measure 11 calls for every corner. Use all four corners. Add the flat-panel-against-plane fit test required by criterion 1.7. The current aligned-torus test covers a different case. [Verifier, line 461](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:461) · [Plan, line 153](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:153)

5. **A/C — Define what Cobra’s status certifies and enforce outward winding.** On a synthetic closed torus with all faces reversed, Cobra returned `repair_found` at step zero. Its shape check uses the starting winding, and the runner exports the original face order. Check outward winding on the returned geometry with the faces that will be exported. State explicitly that Cobra’s eight-subdivision fit check is one-way and that the benchmark verdict requires the independent two-way check. A synthetic quarter torus showed the distinction: it returned `repair_found` with panel-to-torus fit `0.1232h` and reverse fit `9.6331h`. [Assessment, line 59](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:59) · [Runner, line 184](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:184) · [Plan, line 180](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:180)

6. **C — Enforce the 300 s solve budget before accepting a result.** The callback runs after an accepted step and after that step has been judged. With a zero budget, the aligned synthetic seed returned `repair_found`. With a 1 ms budget, a warped synthetic case took about 95 ms and completed one step before cancellation. The parent’s hard timeout worked in a separate synthetic subprocess test. Check the solve deadline before starting more work and before retaining an iterate. If a native call can block across the deadline, enforce the solve budget at the process boundary and retain only results completed in time. Keep 360 s as the outer case watchdog. [Assessment, line 95](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:95) · [Solver, line 635](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:635)

7. **C — Make the runner record failed checks and use verified evidence in its classification.** I supplied a synthetic result with a reordered face list. The verifier rejected it, then the summary raised `KeyError('flatness')`, which would prevent sealing. Record unavailable measurements and preserve the failed topology verdict. The classifier also leaves an open case open when its saved geometry independently passes but Cobra says `no_repair_found`. Record that as a verified repair and retain Cobra’s original status. Require an independently validated certificate before awarding a certified rejection. Add synthetic tests for all three cases. [Runner, line 244](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:244) · [Runner, line 262](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:262)

8. **C — Close criterion 2.2 as written and freeze the repaired run inputs.** The timing record covers 1,040 panels. Criterion 2.2 calls for 1,024. Record timing on a non-benchmark 1,024-panel closed torus, then regenerate the fixture evidence affected by the verifier fixes and freeze a new plan with the updated hashes. [Plan, line 219](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:219) · [Timing record](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_timing_20261125a/timing.json)

### Non-blocking points

- The certificate is sound. Moving either end of a diagonal by at most \(d\) increases its length by at most \(2d\). Each original corner must then be within \(d+\varepsilon(D_0+2d)\) of the repaired plane. The smallest possible RMS distance is \(\sigma_{\min}/2\). Both implementations add the specified \(10^{-8}h\) guard and apply a strict comparison. The independently recomputed fixture face IDs matched the verifier and saved labels for all 20 cases. The two implementations also matched on 12 synthetic comparisons.
- The centroid search radii are sufficient. A triangle lies inside the sphere centred at its centroid with radius equal to the farthest corner. The nearest centroid supplies an upper bound on the nearest triangle distance. All 512 exhaustive closest-point comparisons matched the filtered search. The reproduced contact miss occurs after candidate selection.
- The cap Jacobian passed finite differences. With `limit_slack=1e-6`, the inset bounds accepted movement to `0.9999905 × cap`. All three uncapped P1c replays reproduced both saved OBJ files byte for byte.
- At the observed rate of 20–21 s per iteration, 300 s buys roughly 14–15 iterations. Both timing probes stopped earlier with “no acceptable step,” so the evidence cannot establish whether the loose benchmark cases will exhaust the clock. The specification calls for a budgeted attempt. Report elapsed solve time, iterations, stop reason, the best saved geometry and the limits it missed. A budget-limited miss on a witnessed case is a search failure. An open case with neither a verified repair nor a certificate stays open.

### Commands and results

`$PY` denotes `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python commands ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `git status --short`, scoped `git diff` and `git diff --check` | Reviewed the movement-cap diff. Whitespace check passed. |
| `PYTHONPATH=src $PY -m pytest -c /private/tmp/i15.ini --rootdir . --confcutdir . -p no:cacheprovider tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **38 passed** in 106.26 s. The full-suite result of 759 passes is from the implementation record. |
| `$PY /private/tmp/i15_review_probe.py fixtures` | Checked fixture manifests, recomputed all 20 case records, and verified the frozen plan hash, 56 source hashes, 20 caps and empty attempt ledger. |
| `$PY /private/tmp/i15_review_probe.py synthetic` and the planar-piercing probe | Ordinary violations were rejected. Reproduced the piercing miss, inward repair claim and late deadline. Closest-point and certificate comparisons matched. |
| `$PY /private/tmp/i15_review_edges.py` | Reproduced the pinched topology pass, one-way fit gap, summary crash and missed verified open-case repair. Confirmed the parent timeout on a synthetic subprocess. |
| `$PY scripts/increment15_fixtures.py --out <scratch>` and `$PY /private/tmp/i15_review_exports.py` | Regenerated all fixtures. Only the `.3dm` differed in bytes. Reopened 13 meshes and their outlines in each of three exports. Maximum outline coordinate error was `7.11e-15 m`. Inspected the saved PNG. |
| `PYTHONPATH=src $PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261125a --out <scratch>` | Historical values reproduced. JSON and Markdown matched the saved evidence byte for byte. |
| `PYTHONPATH=src $PY scripts/increment15_p1c_replay.py --out <scratch>` | All three saved seeds and finals matched byte for byte. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-26 — Increment 15 / T1 review A2 (re-review after repair round 1)

- **(A) Readiness — NOT READY.** Draft 3 adds the requested reporting, but the case table leaves out what happens when an attempt times out and the independent certificate still proves infeasibility. The contact rule also needs to cover coplanar overlap.
- **(B) Checkpoint 1 — REPAIR REQUIRED.** All ten inputs and three witnesses passed the current checks, and all 15 labels and five open cases reproduced. The verifier still accepts two kinds of invalid face contact. Criteria 1.1 and 1.3–1.7 have supporting evidence. The fixtures pass 1.2 under the current verifier, but the verifier needs repair. The post-repair canonical result for 1.8 was absent from the plan when I checked.
- **(C) Checkpoint 2 — REPAIR REQUIRED.** All 52 focused tests passed. The 1,024-panel timing record and frozen plan satisfy 2.2 and 2.3 for this snapshot. Criterion 2.1 remains open because a late result can still qualify, and the runner has gaps in when it reads metadata and what it reports.

The blind run remains unstarted. No benchmark input went through Cobra’s solver, assessment or obstruction check. I made no repository edits. I wrote the review probes and generated evidence under `/private/tmp`. One Matplotlib import created an automatic cache in the system temporary directory.

### Status of review A's required changes

| # | Required change | Status and evidence |
|---|---|---|
| 1 | Reporting contract and example command | **Closed in the plan.** Part 3 defines local scores, reflection pairs and worst cap excess. It shows the freeze, run and verify commands in order. The implementation still has the reporting gaps below. |
| 2 | Intersections beyond a shared vertex or edge | **Open.** The original pierce at `(1, 1, 0)` is now rejected. A coplanar overlap and an intersection along a shared diagonal both pass. |
| 3 | One closed ring around each vertex | **Closed.** The pinched Euler-zero cube fails. Valid quad cubes at four subdivision levels have no reported pinches. All ten inputs and three witnesses have no reported pinches. |
| 4 | All four crossing angles and flat-plane fit test | **Closed.** The layout calculation uses all four corners. The crossing-angle and two-way flat-plane tests passed. |
| 5 | Outward winding and the scope of Cobra’s claim | **Closed.** The reversed synthetic torus returned `no_repair_found`. The quarter torus still illustrates the documented one-way limit. Cobra claimed a repair at `0.1232h` forward fit, while reverse fit was `9.6331h`. |
| 6 | Enforce the solve deadline before accepting a result | **Open.** The zero-budget aligned case and the 1 ms warped case both stopped with zero iterations and no repair claim. A seed that entered its acceptance check before the deadline still qualified when that check finished after it. |
| 7 | Record topology refusal and classify from independent evidence | **Closed for the three reported scenarios.** Reordered faces sealed and reverified with unavailable measurements. An independently passing open case received credit even when Cobra made no repair claim. `ruled_out` without an independent certificate received no certified rejection. The timeout path still drops the certificate. |
| 8 | Record 1,024-panel timing and freeze fresh evidence | **Closed for this snapshot.** I reconstructed the separate closed 1,024-panel timing lattice. The saved solves took 157.7 s and 161.3 s. The frozen plan hash, 56 source hashes, 20 caps, input hashes and three patch hashes matched. The attempt ledger and cases folder were empty. |

### Required changes

1. **Reject overlap beyond the actual shared boundary.** Two outward, convex quads in the plane `x = 8` share only `(8, 0, 0)`. One lies partly inside the other, yet both pass the shape and winding checks and `contacts()` reports no contact. A second pair shares two opposite corners and intersects along the diagonal between them. That pair also passes because the checker treats the diagonal as a shared edge. Keep the centroid filter. Add a coplanar overlap check, and exempt a segment only when it is an indexed edge in both faces. Add both regressions and rebuild the fixture evidence. [Verifier contact tests](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:307) · [Shared-boundary handling](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:387) · [Plan contact rule](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:83)

2. **Apply the deadline through acceptance and stop further solve work once it expires.** With a controlled clock, seed acceptance started before the deadline and returned after it. The solver reported `converged`, `qualifying=True`, and zero iterations. In a second probe, the first sparse least-squares call crossed the deadline and the solver still started another. Check after acceptance and before saving a qualifying result or changing the retained iterate. Stop before further solver stages once time expires. Enforce the 300 s limit at a process boundary for native calls that block, and keep 360 s as the outer case watchdog. Preserve the count of retained iterations on timeout. The probes that stopped before retaining a step and after retaining one step correctly reported zero and one. [Solver acceptance](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:622) · [Step retention](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:694) · [Case watchdog](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:218)

3. **Check attempt completion before opening labels or patch files.** On a synthetic frozen folder with an empty ledger, `seal()` opened both files and wrote a manifest. `verify()` on that folder identified the missing attempts but still opened the saved labels and patch file. The normal `run_all()` path orders these reads correctly. Add the same completion guard to `seal()` and make `verify()` return before those reads when the ledger is incomplete or the frozen plan hash fails. Keep the existing checks that reject changed label and layout files. [Sealing](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:399) · [Saved-run verification](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:560)

4. **Keep the independent certificate when Cobra has no result.** A synthetic lifted-corner grid at a 1 mm cap had four independently certified obstructing faces. Its timeout summary omitted the certificate and said “no verdict on an infeasible case,” even though `classify()` has a branch for a timeout with a valid certificate. Recompute the input certificate for every case after the attempts, save its face IDs and margin, and pass it to the classifier even when Cobra returns no geometry. Add timeout and error rows to the plan table and retain the attempt outcome alongside the independent verdict. [Certificate and classification](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:278) · [Timeout summary](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:365) · [Plan classification table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:283)

5. **Report the scores over the patch defined in the plan.** The face set and `5H` surface region match the plan. Movement uses only the originally twisted vertices. In a synthetic patch, moving an untwisted corner of a selected face by `0.05 m` still produced zero local movement. Measure over all vertices of the selected faces. Keep the local fit values at each density, their peak locations and distances in metres and `h`, and include short edges in local panel validity. The current fields retain only one normalized maximum per fit direction and omit short edges. [Local scores](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:263) · [Plan patch reporting](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:262)

6. **Flag reflection pairs whose independent outcomes differ.** A synthetic pair had identical Cobra claims, movement and fit. One side was a verified repair and the other a false repair. The pair record stored both classifications but set `asymmetric` to false. Include the independent classifications and attempt outcomes in the status comparison, and show the differing statuses in the pair table. [Pair comparison](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:375) · [Pair table](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:460)

### Non-blocking points

- The three uncapped P1c replays reproduced both OBJ files byte for byte. Stop reasons and iteration counts also matched at 31, 5 and 13.
- `verify()` recomputed the local scores, cap excess and reflection pairs on synthetic saved results. Changing those fields and refreshing the manifest hash still produced verification errors. The fixture patch lists independently matched 45 twisted vertices and 60 affected faces per B layout, with a surface reach of `3.927 m`.
- The 1,024-panel timing probe supports about 20 s per iteration on that separate lattice. Both solves stopped before the deadline, so the record gives no direct evidence about behaviour at 300 s.
- I did not rerun the canonical suite. The plan still recorded the earlier 759-pass run and the post-repair focused run. Refresh the frozen source hashes after the required repairs.

### Commands and results

`$PY` is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| Read-only `cat`, `sed`, `nl`, `rg`, `git status --short`, scoped `git diff` and `git diff --check` | Reviewed the specification, plan, prior verdict, solver diff, scripts and evidence. The scoped whitespace check passed. |
| `PYTHONPATH=src $PY -m pytest -c /private/tmp/i15.ini --rootdir . --confcutdir . -p no:cacheprovider tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **52 passed in 120.77 s.** Includes reordered faces, claim and certificate classification, and synthetic child file-read checks. |
| `$PY /private/tmp/i15_a2_review_probe.py fixtures` | Recomputed all 20 certificate records and feasible checks. Verified both fixture manifests and the frozen plan. |
| `$PY scripts/increment15_fixtures.py --out <scratch>` and `--compare` against `20261126a` | All ten inputs and three witnesses passed. All labels and open cases confirmed. Only the `.3dm` differed in bytes. |
| `$PY /private/tmp/i15_a2_review_exports.py` | Reopened both saved Rhino exports. Checked 13 meshes per export, outlines and obstruction face counts. Largest outline error was `7.11 × 10⁻¹⁵ m`. |
| `$PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261126a --out <scratch>` and `cmp` | Historical values and scale invariance reproduced. JSON and Markdown matched the saved files byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out <scratch>` | All three uncapped replays matched their saved seed and final meshes, stop reasons and iteration counts. |
| `$PY /private/tmp/i15_review_probe.py synthetic`, `$PY /private/tmp/i15_a2_adversarial.py`, `$PY /private/tmp/i15_a2_details.py` and inline synthetic probes | Confirmed the original repairs and reproduced the remaining contact, deadline, premature-read, certificate and reporting defects. Confirmed metadata hash rejection and saved-field recomputation. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-26 — Increment 15 / T1 review A3 (re-review after repair round 2)

- **(A) Readiness — NOT READY.** Draft 4 covers the requested reporting. It still allows solve work beyond the specified 300 s limit and can call a case open or uncertified even when the independent certificate settles it.
- **(B) Checkpoint 1 — REPAIR REQUIRED.** All ten inputs and three witnesses passed their checks. All 15 labels and five open cases reproduced. Criterion 1.2 remains open because the verifier misses a near-contact covered by the plan. Criteria 1.1 and 1.3–1.7 have supporting evidence. The canonical suite had no final result for 1.8.
- **(C) Checkpoint 2 — REPAIR REQUIRED.** All 61 focused tests passed, and the timing and frozen-plan evidence satisfy 2.2 and 2.3 for this snapshot. Criterion 2.1 remains open because of deadline and metadata handling. The blind run remains unstarted. The attempt ledger and case folder are empty.

### Status of review A2's required changes

| # | Required change | Status and evidence |
|---|---|---|
| 1 | Reject contact beyond the shared boundary | **Open.** The original coplanar overlap and shared diagonal now fail. A pair of outward convex quads still passes with an edge gap of `6 × 10⁻¹⁰ h` half an edge-length away from its shared corner. |
| 2 | Apply the deadline through acceptance and stop further solve work | **Open.** Late seed acceptance returned `time limit`, zero steps and no qualifying result. A late sparse call was the last sparse solve started. Expiry after one retained step returned one history entry. Two other late paths reported one iteration with empty history and the wrong stop reason. |
| 3 | Read labels and patch data after all attempts and validate their hashes | **Open.** Both entry points refused an empty ledger before opening metadata. `verify()` rejected a changed plan, and sealing rejected changed fixture labels and patch files. A changed plan still bypassed the guard in `seal()`. `verify()` parsed changed saved labels after detecting their hash mismatch. A second supervisor also sealed while the original supervisor was still waiting for its child. |
| 4 | Keep the independent certificate after a timeout | **Closed.** A timed-out synthetic case saved four obstructing face IDs and the margin, retained the timeout, and recorded that the verifier ruled out the cap. The sealed run reverified. |
| 5 | Score the full twisted patch | **Closed.** Moving untwisted corner 27 by `0.05 m` produced that local peak and the correct vertex ID. Each frozen B layout had 45 twisted corners, 60 affected faces, 77 corners in those faces and a `3.927 m` surface reach. The local record includes short edges and both fit directions at both base densities, with peak locations and distances in metres and `h`. |
| 6 | Flag reflection pairs with different verified outcomes | **Closed.** Equal Cobra claims, movement and fit produced an asymmetry flag when only the independent repair verdict differed. The pair table showed both classifications. |

### Required changes

1. **Check edge proximity outside the allowed shared boundary.** I used two coplanar convex quads sharing only `(8, 0, 0)`. At `y = 0.5 m`, their edge gap was `6 × 10⁻¹⁰ m` with `h = 1 m`. Both passed shape and winding, and `contacts()` returned an empty list. The closest-points routine returns the shared corner, so the checker never examines the part farther along the edges. Test the segment portions outside the tolerance around the shared boundary, and add this pair as a regression. [Neighbour contact check](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:377) · [Plan contact rule](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:83)

2. **Make the deadline take precedence over late solver exits.** When the first sparse solve crossed the deadline and returned a nonfinite result, the solver reported `singular step`, one iteration and zero history entries. When the last rejected line-search trial crossed the deadline, it reported `no acceptable step` with the same count mismatch. The final target evaluation also runs after expiry. Check the clock immediately after sparse calls and trial evaluation, before acting on their results. On expiry, return the retained state and use its saved diagnostics. The 360 s watchdog killed a blocking dummy child in my probe. That watchdog limits total case time. An in-flight call of unknown duration still exceeds the specified 300 s solve limit, so enforce the solve limit at a process boundary with the last in-budget iterate retained. [Sparse return](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:561) · [Trial exit and final evaluation](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:690) · [Benchmark budget](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:55)

3. **Validate the plan before sealing and stop on a label mismatch.** I removed two cases from a synthetic `plan.json` and left `plan.sha256` unchanged. `seal()` opened the expected outcomes and wrote a one-case seal. In a separate probe, I edited the saved labels and refreshed their manifest hash. `verify()` detected the mismatch with the frozen plan and still parsed the edited labels. Check the plan digest before using its case list. Hash the metadata bytes before decoding them, return immediately on mismatch, and use the checked bytes when parsing or copying. [Seal](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:435) · [Saved label validation](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:619) · [Saved label parsing](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:645)

4. **Prevent a second supervisor from sealing during an active attempt.** I held a synthetic child open and invoked `run_all()` again on the same folder. The second invocation changed `running` to `interrupted` and opened the expected outcomes while the first invocation was still waiting. Hold a per-run lock through launches and sealing. Recover an interrupted attempt only once its child has exited. [Attempt recovery](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:197)

5. **Use the independent certificate for completed attempts too.** With a rejected mesh, a valid independent certificate and Cobra saying `no_repair_found`, `classify()` returns `rejected without a certificate` for a labelled infeasible case and `still open` for an open case. The table has the same gap. Give a valid certificate a branch for every rejected mesh. Keep the Cobra outcome visible so a false repair claim or a missed obstruction remains visible alongside the certified verdict. [Classifier](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:313) · [Plan classification table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:315)

### Non-blocking points

- The three uncapped P1c replays reproduced both saved OBJ files byte for byte. Stop reasons and iteration counts matched at 31, 5 and 13 steps. The separate 1,024-panel timing record showed 157.7 s and 161.3 s, about 20 s per reported iteration. Both stopped before 300 s.
- `verify()` caught changes to local movement, cap excess and the reflection-pair flag after I refreshed the results manifest hash.
- I made no repository edits and ran no benchmark input through Cobra’s solver, assessment or obstruction check. One Matplotlib import created an automatic cache in the system temporary directory. The Cobra whitespace check passed. The repository-wide check reported existing trailing whitespace in `.claude/settings.json`.

### Commands and results

`$PY` is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `git status --short`, `git diff --check`, `git diff --check -- Cobra`, and read-only file inspection | Reviewed the current plan, specification, prior verdicts, scripts and evidence. The scoped whitespace check passed. |
| `PYTHONPATH=src $PY -m pytest -c /private/tmp/i15.ini --rootdir . --confcutdir . -p no:cacheprovider tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **61 passed in 124.95 s.** |
| `$PY /private/tmp/i15_a3_fixtures.py fixtures` | Verified both 28-file fixture manifests and independently recomputed all 20 certificate records. Confirmed the frozen plan digest, 56 source hashes, 20 caps and empty ledger. |
| `$PY scripts/increment15_fixtures.py --out <scratch>` and `--compare` against `20261126c` | All ten inputs and three witnesses passed. All labels and open cases reproduced. Only the `.3dm` differed in bytes. |
| `$PY /private/tmp/i15_a3_exports.py` and preview inspection | Reopened all 13 meshes in each saved Rhino export and checked outlines and obstruction counts. Maximum outline error was `7.11 × 10⁻¹⁵ m`. The PNG showed all ten layouts. |
| `$PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261126c --out <scratch>` and `cmp` | Historical values and scale invariance reproduced. JSON and Markdown matched the saved evidence byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out <scratch>` | All three seeds and final meshes matched byte for byte. Stop reasons and counts matched. |
| `$PY /private/tmp/i15_a3_attacks.py` and `$PY /private/tmp/i15_a3_supervisor.py` | Reran the six A2 probes and reproduced the new contact, deadline, metadata, concurrent sealing and classification failures above. |
| `tail -n 14 <scratchpad>/suite_20261126b.log` | The implementer’s canonical run **had not finished** when checked. The log showed progress past 36% with no final pass/fail line. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-26 — Increment 15 / T1 review A4 (re-review after repair round 3)

- **(A) Readiness — NOT READY for the blind run.** Draft 5 gives clear expected outcomes and a 300 s solve limit. The verifier can still pass a prohibited contact, and the runner can accept a result saved after the limit.
- **(B) Checkpoint 1 — FAIL.** Criteria 1.1 and 1.3–1.8 have passing evidence. All ten inputs and all three witnesses passed, and all 15 labels and five open cases reproduced. Criterion 1.2 remains open because the contact check missed a constructed pair.
- **(C) Checkpoint 2 — FAIL.** The timing record and frozen plan satisfy 2.2 and 2.3 for this snapshot. Criterion 2.1 remains open because of the deadline and interrupted-supervisor failures. The attempt ledger and case folder are empty.

This was the last authorized repair round. The decision returns to the user before any blind run.

### Status of review A3's required changes

| # | Required change | Status and evidence |
|---|---|---|
| 1 | Catch the near-contact beyond a shared corner | **Closed for the A3 case.** The exact pair with a `6 × 10⁻¹⁰ h` gap half a metre from the shared corner was caught. The clear-angle controls and all 13 fixture meshes passed. A separate skew-edge case still fails the contact contract. |
| 2 | Give the deadline precedence and stop in-flight solve work | **Open.** The late nonfinite sparse result and the trial that crossed the deadline now return `time limit` with zero kept steps and no extra evaluation on those paths. A stopped child was rebuilt from its checkpoint, which uses Cobra’s `status_from` and `end_checks`. An interrupted save preserved the previous checkpoint byte for byte. Other solver paths still start work after expiry, and the supervisor accepted a late result. |
| 3 | Check the frozen plan and saved metadata before use | **Closed.** Removing cases without changing `plan.sha256` stopped sealing before any labels were opened. Edited saved labels were rejected even after their manifest hash was refreshed. Sealing and verification hash the label and patch bytes before parsing them. |
| 4 | Prevent a second supervisor from sealing while a child is live | **Open.** The lock refused a second supervisor, and recovery refused a live child with a recorded PID. When the first supervisor failed after spawning the child and before saving its PID, recovery marked the attempt `interrupted` while that child was still running. |
| 5 | Use the independent certificate for completed attempts | **Closed.** A rejected mesh with a valid certificate and Cobra reporting `no_repair_found` was classified as certified infeasible for both labelled and open cases. The classification table agrees with the code for those cases and the separate contradiction rule. |

### Required changes

1. **Detect the closest points of nearly parallel edges.** Two flat, convex, outward quads with no shared vertex passed `contacts()`. Their one-metre edges came within `5 × 10⁻¹⁰ h` at their midpoints, below the `10⁻⁹ h` tolerance. The routine reported `4.03 × 10⁻⁹ h` because subtracting two nearly equal dot-product terms rounded the denominator to zero. Compute the interior closest-point candidate using cross products and compare it with endpoint-to-segment distances. Add this pair as a regression. [Segment distance](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:292)

2. **Check expiry before starting another solver evaluation and before returning.** In a controlled-clock probe, the initial target projection crossed the deadline and the solver then started building constraint rows. A qualifying seed whose checkpoint write crossed the deadline still returned `converged` after making two more projection calls. Check expiry between projection and evaluation, after callbacks, and before final diagnostics. Reuse the kept diagnostics and return `time limit` with the kept-step count. [Initial evaluation](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:617) · [Callbacks and final evaluation](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:763)

3. **Enforce one elapsed-time deadline at the process boundary.** With a 0.230 s limit, a blocking child ran about 0.36 s from its marker. A second child saved at 0.266 s and was recorded as `completed`. The loop polls every 0.2 s, checks exit before expiry, and uses wall-clock time for the solve marker. Use a monotonic deadline for the supervisor’s timed wait, interrupt a live child when it expires, and require a saved completion timestamp within the budget before accepting a completed result. Recover the checkpoint otherwise. [Solve marker](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:260) · [Supervisor wait](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:317)

4. **Keep recovery blocked during the gap between child launch and PID recording.** With an injected write failure after `Popen`, a new supervisor advanced to sealing while the child was still alive. Have the child retain the run lock from launch through exit, with the lock released when the last holder closes it. Write the attempt ledger atomically so interruption leaves a readable record. [Run lock](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:77) · [PID recording](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:322) · [Recovery](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:367)

### Non-blocking points

- The `10⁻⁶ h` zone worked for all fixture meshes and distinguished the A3 pair from the clear-angle controls. The plan could describe the edge test more precisely. It trims by distance along each edge from a shared endpoint. The crossing and corner tests measure distance to the shared corner or edge.
- Each twisted-patch file is hash-checked on every read. The two caps cause it to be read twice per layout, although the plan says once.
- The full focused test run used pytest’s default system temporary directory. I repeated the selected A3 checks with temporary files explicitly under `/private/tmp`. I changed no repository files and ran no benchmark input through Cobra’s solver, assessment, or obstruction check.

### Commands and results

`$PY` is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

| Command or check | Result |
|---|---|
| `git status --short`, `git diff --check -- Cobra`, and read-only inspection | Cobra whitespace check passed. The frozen ledger and case directory remained empty. |
| `$PY -m pytest` with the prescribed config and three Increment 15 test files | **80 passed in 143.23 s.** |
| Focused pytest repeat with `--basetemp` under `/private/tmp` | **30 passed, 50 deselected.** Covered the A3 contact, deadline, metadata, lock, and classification cases. |
| `$PY scripts/increment15_fixtures.py --out <scratch>` and `--compare` | All ten inputs and three witnesses passed. All labels and open cases reproduced. The Rhino export was the only file that differed in bytes. |
| `$PY /private/tmp/i15_a4_fixtures.py fixtures` and `$PY /private/tmp/i15_a4_exports.py` | Checked both 28-file manifests, recomputed all 20 certificates, and checked 56 source hashes and 20 frozen caps. Reopened both Rhino exports. Maximum outline error was `7.11 × 10⁻¹⁵ m`. The preview showed all ten layouts. |
| `$PY scripts/increment15_reconcile.py` and `cmp` | Historical values and scale invariance reproduced. Both evidence files matched byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out <scratch>` | All three uncapped seeds and final meshes matched byte for byte. Stop reasons and counts matched at 31, 5, and 13 steps. |
| Independent timing and plan checks | Rebuilt the non-benchmark 1,024-panel timing lattice. Recorded solves were 157.7 s and 161.3 s. Confirmed the frozen metadata hashes. |
| `$PY /private/tmp/i15_a4_probes.py` and `$PY /private/tmp/i15_a4_deadline_extra.py` | Reproduced the four blockers above and confirmed that an interrupted checkpoint write preserved the prior record. |
| `tail -12 <scratchpad>/suite_20261126c.log` | The implementer’s full suite recorded **801 passed in 1,612.57 s**. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 review A5 (re-review after repair round 4)

- **(A) Readiness — NOT READY for the blind run.** Draft 6 carries forward the benchmark’s geometry, caps, labels, and reporting requirements. The contact check and deadline enforcement still fall short of the plan.
- **(B) Checkpoint 1 — FAIL.** Criteria 1.1 and 1.3–1.8 have passing evidence. All ten inputs and three witnesses passed, and all 15 labels and five open cases reproduced. Criterion 1.2 remains open because the verifier still accepts a prohibited near-contact.
- **(C) Checkpoint 2 — FAIL.** The non-benchmark 1,024-panel timing and frozen hashes satisfy 2.2 and 2.3 for this snapshot. Criterion 2.1 remains open because the solver can start work after expiry and the supervisor can count a late result as completed.

The blind run remains unstarted. The frozen ledger and case directory are empty. I made no repository edits and used only the independent verifier on benchmark inputs. The checkpoint returns to the user under the limit on repair rounds.

### Status of review A4's blocking items

| A4 item | Status | Evidence |
|---|---|---|
| 1. Nearly parallel edge distance | **Open** | The original pair is now rejected at `5 × 10⁻¹⁰ h`, and the `5 × 10⁻⁹ h` control passes. Crossing, parallel, and zero-length controls passed. So did 512 comparisons against bounded least squares. A rotated, offset pair still passes despite an exact gap of `5.000004 × 10⁻¹⁰ h`. |
| 2. Solver work after expiry | **Open** | A seed checkpoint write that crosses the deadline now returns `time limit` with zero steps and no further projection. The original initial-projection probe still starts constraint rows after expiry. The final-diagnostics probe starts more work after expiry and returns `converged`. |
| 3. Supervisor deadline and late result | **Open** | With a `0.230 s` limit, the blocking child and the child scheduled to save at `0.260 s` were both stopped at `0.231 s` in the ordinary path. A late-stamped record was archived as `case_saved_after_limit.json`, and the supervisor rebuilt from the checkpoint. With the PID ledger write delayed, the real case writer published at `0.261 s` and the runner counted it as `completed` because the stamp was taken before publication. |
| 4. Failure between child launch and PID recording | **Closed** | I injected a failure at the ledger rename after `Popen`. The original ledger stayed readable with no PID. The live child held the inherited lock and blocked recovery and sealing. After the child exited, recovery marked the attempt `interrupted`. |

### Required changes

1. **Make the nearly parallel distance check reliable in rotated coordinates.** Two flat, convex, outward quads with no shared vertices passed `contacts()`. Exact arithmetic on their stored coordinates puts the closest points inside both edges, at a gap of `5.000004 × 10⁻¹⁰ h`. The verifier reported a nearest gap of `3.04 × 10⁻⁹ h`, above the `10⁻⁹ h` tolerance. The cross product and its dot product still lose precision when the edges are nearly parallel and offset along their length. Keep the current calculation for well-conditioned pairs and recompute uncertain pairs with compensated or higher-precision arithmetic. On this machine, extended precision recovered the failing edge gap. Add the rotated pair as a regression. [Segment distance](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:306) · [Reproduction](/private/tmp/i15_a5/conditioning.py)
2. **Check expiry between solver stages and through the return.** An initial projection that crossed the deadline still led to constraint rows. With centre sampling enabled, the solver could also start a second projection after expiry. The same gap exists in the post-step and final paths. When the final projection crossed the deadline on a qualifying seed, the solver returned `converged` with zero steps. Check expiry before starting each projection or row build and after final diagnostics. On expiry, reuse the last kept diagnostics and return `time limit` with `len(history)` steps. Keep the untimed path unchanged. [Target projections](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:489) · [Initial evaluation](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:619) · [Post-step evaluation](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:759) · [Final diagnostics](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:785)
3. **Arm the supervisor deadline before blocking on ledger I/O and record completion after publication.** The PID ledger write sits ahead of the timed wait. In the injected delay, `write_case()` stamped at `0.003 s` and published at `0.261 s`, beyond the `0.230 s` budget. `launch()` accepted the result. Move the PID save off the deadline-critical path and use a completion marker timestamped after `case.json` is atomically published. If that marker is late or absent, use the existing checkpoint recovery path. [Case writer](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:281) · [Completion check and launch](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:329) · [Reproduction](/private/tmp/i15_a5/production_stamp.py)

### Non-blocking points

- The three uncapped P1c replays reproduced all six OBJ files byte for byte. Stop reasons and step counts matched at 31, 5, and 13 steps.
- The timing record shows solve times of 157.7 s and 161.3 s on the separate 1,024-panel torus. This supports criterion 2.2. The new timing probes used short synthetic cases to test the deadline paths.
- The draft’s file lists still point to older evidence folders. The repair-round record and frozen plan identify the November 27 evidence.

### Commands and results

`$PY` denotes `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python ran from `Cobra/` with bytecode writes disabled. Review output went under `/private/tmp`.

| Command or check | Result |
|---|---|
| `PYTHONPATH=src $PY -m pytest -c /private/tmp/i15.ini --rootdir . --confcutdir . -p no:cacheprovider --basetemp /private/tmp/i15_a5/pytest tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **87 passed in 149.75 s.** |
| `tail -12` on `suite_20261127a.log` | Implementer’s full suite recorded **808 passed in 1,608.47 s**. I did not repeat it. |
| `$PY /private/tmp/i15_a5/probes.py`, `conditioning.py`, `precision_check.py`, and `production_stamp.py` | Repeated the A4 probes and the segment controls. Reproduced the rotated contact miss, solver deadline gaps, and late publication accepted by the real writer. Confirmed lock inheritance and atomic ledger recovery. |
| `$PY /private/tmp/i15_a5/earlier.py` and `$PY /private/tmp/i15_a4_fixtures.py synthetic` | Earlier contact, certificate, and timing controls held. The altered reports and labels were rejected. Sealing refused the altered plan. The 1,024-panel timing lattice reconstructed as closed. |
| `$PY scripts/increment15_fixtures.py --out /private/tmp/i15_a5/regen`, `--compare`, and the scratch fixture and export checks | All ten inputs, three witnesses, 15 labels, and five open cases reproduced. Only the Rhino export differed in bytes. Both saved exports reopened with 13 meshes each and a maximum outline coordinate error of `7.11 × 10⁻¹⁵ m`. The preview shows all ten layouts. The frozen plan hash, 56 source hashes, inputs, metadata, and all 20 caps matched. |
| `$PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261127a --out /private/tmp/i15_a5/reconcile` and `diff -qr` | Historical values and scale invariance reproduced. Both output files matched the saved evidence byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out /private/tmp/i15_a5/replay` | All three replays matched the historical seeds, final meshes, stop reasons, and step counts. |
| `git status --short`, `git diff --check -- Cobra`, and read-only review of the plan and run records | Cobra whitespace check passed. Repository status was unchanged. The frozen ledger and case directory remained empty. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 review A6 (re-review after the structural repair round)

- **(A) Readiness — NOT READY for the blind run.** The current file identifies itself as draft 7. It carries forward the benchmark’s geometry, caps, labels, and reporting requirements. The verifier and deadline mechanisms still fall short of the plan.
- **(B) Checkpoint 1 — FAIL.** Criteria 1.1 and 1.3–1.8 have passing evidence. All ten inputs and three witnesses passed, and all 15 labels and five open cases reproduced. Criterion 1.2 remains open because the same contact rule can falsely accept or reject a pair in a returned mesh.
- **(C) Checkpoint 2 — FAIL.** The 1,024-panel timing record and the frozen hashes satisfy 2.2 and 2.3 for this snapshot. Criterion 2.1 remains open because the solver can start work after its deadline and the hard timer depends on inherited signal settings.

The blind run remains unstarted. The frozen ledger and case directory are empty. I used only the independent verifier on benchmark inputs and made no repository edits. The checkpoint returns to the user for a decision.

### Status of review A5's open items

| A5 item | Status | Evidence |
|---|---|---|
| 1. Contact tests near the tolerance | **Open** | The original rotated pair at `5.000004 × 10⁻¹⁰ h` is now rejected, with 25 exact rechecks. The three primitive distance and crossing tests agreed with separate rational calculations on 2,700 probes. Two new shared-corner cases still give opposite wrong verdicts because the fallback starts from rounded trim points. |
| 2. Solver work after expiry | **Open** | The original initial-projection, centre-sampling, and final-projection probes now return `time limit` without starting another projection or row build. The final-projection probe retains its qualifying seed at zero steps. New probes started an acceptance callback and a sparse solve after expiry. Expiry during final bookkeeping still returned `converged`. |
| 3. Hard stop and late publication | **Open** | With a `0.230 s` limit and the ledger stalled, the child’s timer stopped a delayed `case.json` write and the supervisor rebuilt the three-step checkpoint. With `SIGALRM` inherited as ignored, the child continued and published at `0.267 s`. The completion check rejected that late result, archived both JSON records, and rebuilt the checkpoint. The publication check held in that probe, but the hard stop failed. |

### Required changes

1. **Recompute the trim from the original edge in the exact contact check.** Two flat, convex, outward quads share a single corner. With `h = 1 m`, the gap after a `10⁻⁶ m` trim is `9.999999500 × 10⁻¹⁰ m`, below the `10⁻⁹ m` limit. Cobra’s verifier passes the pair. The reverse case has a gap of `1.000000050 × 10⁻⁹ m` and is rejected. In both cases the fallback worked exactly on the already rounded endpoints, whose gaps lie on the opposite side of the limit. Pass the original endpoints and trim length to the fallback. Bound the trim and distance together, refining until the comparison is resolved, and handle equality explicitly. [Trim calculation](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:609) · [Fallback call](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:660) · [Reproduction](/private/tmp/i15-a6/trim_reference.py)
2. **Guard the actual callback and sparse operations, and check expiry through the return.** When the seed’s flatness calculation crosses the deadline, `accept` still starts. When building the damped system crosses the deadline, `spsolve` still starts. Both calls run on the benchmark path. When final bookkeeping crosses the deadline, a qualifying seed still returns `converged`. Put the guard at each operation’s entry and exit, including the solve inside `damped_least_squares`. Route timed setup and final diagnostics through one catch and build the timeout result from the kept state and `len(history)`. [Acceptance callback](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:661) · [Sparse solve](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:419) · [Final return](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:763) · [Stage probes](/private/tmp/i15-a6/solver_probe.py) · [Return probe](/private/tmp/i15-a6/solver_return.py)
3. **Set the timer’s signal handling in the child.** `setitimer()` arms the clock but leaves the signal disposition and mask inherited from the launcher. With inherited `SIG_IGN` and the supervisor stalled in the ledger write, the child continued past `0.230 s` and exited normally. In the child entry point, restore `SIGALRM` to `SIG_DFL` and unblock it before arming the timer. Keep the supervisor’s separate wait and add an inherited-signal regression case. [Timer setup](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:273) · [Ledger and timed wait](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:358) · [Reproduction](/private/tmp/i15-a6/runner_probe.py)

### Non-blocking points

- The unguarded final outline callback can still run after expiry when fixed and outline vertices overlap. The frozen runner supplies neither. The same guard cleanup can cover this path. [Outline callback](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:788)
- If the timer fires while `solve_start.json` is being written, the ledger reports `error` even though `stopped_by` says `its own timer`. No iterate can have been kept at that point. In the ignored-signal probe, a result published in time also counted as complete when only its marker rename was delayed, because the marker records the clock before its own write. That probe accepted geometry published within budget. [Result rules](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:336)
- On the untimed path, all six P1c OBJ files matched byte for byte, and the stop reasons and step counts matched at 31, 5, and 13. The non-benchmark timing record reports 157.7 s and 161.3 s for the two solves. The plan’s earlier file lists still name superseded evidence folders.

### Commands and results

`$PY` is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled. Scratch output went under `/private/tmp`.

| Command or check | Result |
|---|---|
| `PYTHONPATH=src $PY -m pytest -c /private/tmp/i15.ini --rootdir . --confcutdir . -p no:cacheprovider --basetemp /private/tmp/i15-a6-pytest tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **99 passed in 190.29 s.** |
| `tail -12` on `suite_20261127b.log` | Implementer’s full suite recorded **820 passed in 1,683.28 s**. I did not repeat the full suite. |
| `$PY` on `a5_contact.py`, `primitives.py`, `trim_probe.py`, and `trim_reference.py` | The original rotated pair was rejected. All 2,700 primitive comparisons agreed with the reference. The trimmed-edge probe reproduced one false pass and one false refusal. |
| `$PY` on `solver_probe.py`, `solver_return.py`, `runner_probe.py`, and `earlier.py` | Reproduced the deadline findings and checkpoint recovery. Earlier overlap, shared-diagonal, near-contact, retained-step, and report-tampering checks held. The focused suite also passed the inherited-lock recovery test. |
| `$PY scripts/increment15_fixtures.py --out /private/tmp/i15-a6-regen`, `--compare`, and the `fixtures.py` and `exports.py` scratch checks | Ten inputs, three witnesses, and all 20 case expectations reproduced. Only the Rhino export differed in bytes. Both saved exports reopened with 13 meshes each and maximum outline error `7.11 × 10⁻¹⁵ m`. The preview showed all ten layouts. |
| `$PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261127c --out /private/tmp/i15-a6-reconcile` and `diff -qr` | Historical values and scale invariance reproduced. Both files matched the saved reconciliation byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out /private/tmp/i15-a6-replay` | All three uncapped replays matched the historical geometry, stop reasons, and step counts. |
| Frozen plan and timing checks, `shasum -a 256`, `git status --short`, and `git diff --check -- Cobra` | Plan digest matched `44851c5410e914020f66c61fa8ebbba1198a28c2b4ac1f20290abf46be00357d`. All 56 source hashes, the input hashes, and all 20 caps matched. The timing grid reconstructed as closed with 1,024 quads. Repository status was unchanged, and the whitespace check passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 review A7 (re-review after repair round 6)

- **(A) Readiness — REPAIR REQUIRED.** Draft 8 preserves the benchmark’s geometry, caps, expected cases, and reporting requirements. Its fractional edge trim can change a contact verdict under its stated shared-zone rule. The deadline and attempt reporting also have gaps.
- **(B) Checkpoint 1 — FAIL.** Criteria 1.1 and 1.3–1.8 have passing evidence. All ten inputs and three witnesses passed, and all 15 labels and five open cases reproduced. Criterion 1.2 remains open because the verifier can accept or reject the wrong returned mesh near a shared corner.
- **(C) Checkpoint 2 — FAIL.** The 1,024-panel timing record and the frozen hashes satisfy 2.2 and 2.3. All focused tests passed, including the runner’s file-access checks. Criterion 2.1 remains open because work can start after the software deadline and an early child error can be reported as a timeout.

The frozen ledger and case directory were empty at the end of the review. I used only the independent verifier on benchmark inputs and made no repository edits. The recorded decision to proceed after A7 applies. The three limits below belong beside the results. [Run decision](/Users/apple/Desktop/DEV/maxwell/.agents/RUN_PLAN.md:322)

### Status of review A6's items

| A6 item | Status | Evidence |
|---|---|---|
| 1. Rounded trim near a shared corner | **Closed for the exact fractional calculation** | I reused the two rotated, translated pairs and adjusted their angles for the new trim. The gaps computed from the original stored corners were \(9.999999523 \times 10^{-10}\) m and \(1.000000048 \times 10^{-9}\) m at \(h=1\) m. The verifier rejected the first and accepted the second, with 25 exact rechecks each. The change in physical trim length creates finding 1 below. |
| 2. Late solver operations and final return | **Partly closed** | Expiry during flatness measurement prevented the acceptance callback. Expiry while building the damped matrix prevented the sparse solve. Expiry during final bookkeeping returned `time limit` with the qualifying seed and zero steps. The solver body lets expiry reach the single catch, which returned the saved state in these probes. Expiry during right-hand-side preparation or checkpoint-record construction still allowed the next operation to start. |
| 3. Inherited `SIGALRM` setting | **Closed** | With `SIGALRM` inherited as ignored and the supervisor stalled, the child died from its own timer at the synthetic 0.230 s limit and the supervisor recovered the three-step checkpoint. When the timer fired before `solve_start.json` appeared, the status was `stopped at the solve limit, nothing kept`. Finding 3 concerns a separate early error. |

### Required changes

1. **Use the stated physical shared-zone cutoff for the edge test.** The plan allows shared-corner contact within \(10^{-6}h\), but the edge test removes \(2^{-20}\) of each edge’s length. I tested flat, convex, outward quads with \(h=1\) m. For a pair of 0.30 m incident edges, the gap at the stated zone boundary was \(3.00 \times 10^{-9}\) m, while the fractional trim tested a gap of \(0.858 \times 10^{-9}\) m and rejected the pair. For a pair of 1.50 m edges, the gaps were \(0.800 \times 10^{-9}\) m and \(1.144 \times 10^{-9}\) m, and the verifier accepted the pair. Restore the \(10^{-6}h\) trim and bound its exact position from the original corners when the double-precision screen is inconclusive. **Verdict impact:** if this is the deciding contact check on an otherwise passing loose-cap or open-case mesh, the run could record a false repair or reject a valid repair. The frozen labels reproduced. [Plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:83) · [Trim code](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:620) · [Probe](/private/tmp/i15-a7.ePjn9m/boundaries.py)
2. **Move the deadline checks after argument preparation.** `damped_least_squares` checks the clock before assembling the right-hand side. With a deadline of 1.0 on a controlled clock, I advanced the clock to 2.0 during that assembly. `spsolve` still started. I also advanced the clock while recording a kept seed, and `on_keep` started after expiry. Build the right-hand side and callback payload first, then guard immediately before each call. **Verdict impact:** the sparse step was discarded in the probe. In a run, a late sparse solve can consume the two-second save margin and force recovery from the last saved checkpoint. A late checkpoint callback can change which geometry is recovered if the hard timer fires during that window. The attempt status or mesh verdict can change if the recovered geometry differs from the in-memory result. [Sparse solve](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:424) · [Checkpoint callback](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:669) · [Probe](/private/tmp/i15-a7.ePjn9m/boundaries.py)
3. **Report a child error before the completion marker as an error.** `launch()` treats the existence of `case.json` as evidence of a limit stop. I forced a child to publish that file and then raise while writing `case_done.json`. It published at about 0.008 s against a 0.230 s limit, exited with code 1, and had no recorded stop signal. The supervisor reported `stopped at the solve limit` and judged the checkpoint. Use a timer stop or a recorded completion time past the limit to assign the limit status. If an early error leaves a checkpoint, retain it and identify the error explicitly. **Verdict impact:** an early output failure can appear as a search that used all its time, or yield a repair verdict from the recovered checkpoint where the child itself left an incomplete result. The independent infeasibility certificate is unaffected. [Status rules](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:382) · [Probe](/private/tmp/i15-a7.ePjn9m/early_crash.py)

### Non-blocking points

- With `deadline` and `on_keep` both `None`, all six P1c replay OBJ files matched the historical files byte for byte. Stop reasons matched, with 31, 5, and 13 steps.
- The saved 1,024-panel timing runs took 157.7 s and 161.3 s on the separate test torus. These are measurements from that lattice. The frozen benchmark layouts can take different amounts of time.
- The review prompt mentions draft 5 and the current plan identifies itself as draft 8. I reviewed draft 8 and used the evidence folders named in repair round 6.

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled. `$D` was `/private/tmp/i15-a7.ePjn9m`.

| Command or check | Result |
|---|---|
| `PYTHONPATH=src $PY -m pytest -c "$D/pytest.ini" --rootdir . --confcutdir . -p no:cacheprovider --basetemp "$D/pytest" tests/test_increment15_verify.py tests/test_increment15_cobra.py tests/test_increment15_runner.py` | **104 passed in 187.88 s.** |
| `tail -15` on `suite_20261127c.log` | The implementer’s full suite recorded **825 passed in 1,668.20 s**. I used the saved log for the full-suite result. |
| `$PY` on `boundaries.py`, the A6 `solver_probe.py`, and the adapted `solver_return.py`, `runner_probe.py`, and `early_crash.py` | Reproduced the A6 fixes and the three findings above. |
| `$PY` on `a5_contact.py`, `primitives.py`, and the updated `earlier.py` | The earlier near-parallel pair was rejected, and 2,700 primitive comparisons agreed with independent calculations. Shared-corner overlap, shared diagonals, late-result rejection, retained-step counts, and report-tampering checks held. |
| `$PY scripts/increment15_fixtures.py --out "$D/regen"` and `--compare`, plus `fixtures.py` and `exports.py` | All ten inputs and three witnesses passed. The 15 labels and five open cases reproduced. Across 28 compared files, only the Rhino file differed in bytes. Both saved Rhino files reopened with 13 meshes each and a maximum outline error of \(7.11 \times 10^{-15}\) m. |
| `$PY scripts/increment15_reconcile.py --fixtures runs/increment15_fixtures_20261127e --out "$D/reconcile"` and `diff -qr` | Historical values and scale invariance reproduced. Both reconciliation files matched the saved copies byte for byte. |
| `$PY scripts/increment15_p1c_replay.py --out /private/tmp/i15-a7-replay.gmLSuR/output` | All three uncapped replay results matched. |
| `plan_problems`, `shasum -a 256`, `git status --short`, and `git diff --check -- Cobra` | All 56 source hashes, all input hashes, and all 20 caps matched. The plan digest was `b1b64fb2341bcd671e41d586a4a02b8650978a01231af56029b74a995aa53720`. The ledger was empty, repository status was unchanged, and the whitespace check passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 checkpoint 3 review (blind run and results)

**Verdict: REPAIR REQUIRED.** The run passes exit 3.1. All 20 cases completed once, the verifier returned zero errors and zero warnings, and the recorded hashes match. The results tables reproduce. The Rhino export fails exit 3.2, and several claims in the interpretation need correction for exit 3.3. The saved evidence is sufficient to make those repairs without rerunning the benchmark. [Checkpoint criteria](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:398)

**Benchmark answer.** Cobra explained all eight certified failures and recovered one of the three non-trivial known repairs. The two misses support improving repair search. At the practical `0.25h` cap, none of the five interior sweep layouts yielded a verified repair, and all five remain open. That supports prioritising alternate layouts for this torus. Performance beyond this torus needs a second independently labelled surface. [Specification exit decision](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:62)

### Required changes

1. **Complete the visual exports.** The Rhino file opens with 40 mesh objects on 40 layers. Each input and its result have the same placement offset, so they overlap. The file has no failing-panel layers. Give each input and result distinct positions and add a layer showing the failing panels at the result’s position. The PNG shows all 20 meshes and highlights warp, but the six B views lack a marked twist region. Outline the affected patch in each B view and mark the sampled fit exceedances on the two flat misses. Publish corrected visuals alongside the sealed evidence. [Exit 3.2](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:403) · [Rhino placement and layers](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:772) · [Preview requirement](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:35)
2. **Distinguish the fit failure from its cause.** Fit was the only failed gate on the two returned loose meshes. At the solver’s corners, centres and edge midpoints, both peaked at `0.1499985h`. Denser samples found the B30 peak inside face 994 and the B45 peak along an edge of face 977 at the contract density. This shows where the solver’s samples missed the excess. Whether adding those samples would recover the known repairs remains untested. Describe denser fit rows as a change to test, and keep B30’s unresolved measurement flag beside its observed exceedance. [Results interpretation](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:807)
3. **Correct the description of the five open cases.** Each stopped on iteration 6 or 7 with `no acceptable step`. The histories contain five or six accepted steps, followed by the rejected step. Worst normalised warp increased by about 16% in every case, all 1,024 panels in each remained above the flatness limit, and all five also exceeded the fit limit. Replace “flatness unchanged” with those observations. [Results interpretation](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:816)
4. **Qualify the reflection-pair claim.** Both pairs agree in status, classification, iteration count and geometry scores to the reported precision. Reflecting and reindexing the returned meshes, with a half-turn for A15/A75, gave a largest vertex difference below `4e-12 m`. Solve times differed by `1.2–3.3 s`. State the agreement in geometry and outcomes, and leave the timing differences as measured. [Results interpretation](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:822)
5. **Describe the tight-twist trade-off.** The number of panels above the flatness limit rose from 60 to 604, 828 and 865. At the same time, both worst absolute warp and worst normalised warp fell in all three cases. The last iterate also had the smallest recorded worst normalised warp in each history. Replace the proposed “least-warped iterate” fix with the observed trade-off. A future change would need to define what to minimise, such as the number of warped panels. [Results interpretation](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:825)

### Non-blocking points

- **Run integrity.** The ledger and run log show one completed attempt per case, with 20 distinct process IDs and completion markers. I checked all 186 run-manifest entries, 28 fixture-manifest entries, 56 frozen source hashes, and the hashes for the plan, inputs, labels, layout data and attempt files. The main, twisted-patch and reflection-pair tables in the write-up match the sealed Markdown. [Sealed run](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_torus_20261127c/manifest.json)
- **All 20 classifications agree with the plan.** The four A00/A90 controls and B15_loose are correct repairs. The five interior `_c02` cases and three B tight cases are correct rejections. B30_loose and B45_loose are missed feasible cases. The five interior `_c25` cases remain open. There were zero false repairs. [Case results](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_torus_20261127c/results.md)
- **Independent geometry checks.** I computed each input’s median edge length, fitted planes to the saved OBJ faces, and sampled both triangles of each panel. All three loose returns were flat and inside their caps. B30 was above the sampled fit limit and remained in the unresolved band after refinement. B45 was above that band.

| Case | Worst normalised flatness | Largest move / cap | Panel-to-torus peak | Excess over `0.15h` |
|---|---:|---:|---:|---:|
| B15_loose | `1.93e-15` | `0.257050h / 0.50h` | — | — |
| B30_loose | `1.17e-15` | `0.568740h / 1.00h` | `0.151304h` at 32 subdivisions | `0.001304h`, or `1.018 mm` |
| B45_loose | `9.97e-16` | `0.751821h / 1.45h` | `0.156603h` at 16 subdivisions | `0.006603h`, or `5.153 mm` |

- **Certificates.** Independent recomputation matched both recorded face lists for all 20 cases. For B30_tight the obstructing faces were `46, 47, 48, 63, 960, 975, 976, 977`, with a worst guarded margin of `13.913 mm` on face 46. For B45_tight they were `46, 47, 63, 960, 976, 977`, with `20.172 mm` on face 977. [Independent calculation](/private/tmp/i15_checkpoint3_review.py)
- **A7 limits.** The sensitivity replay matched the saved file byte for byte. Both trims returned zero contact pairs for every mesh. Each child exited normally and wrote its completion marker before the internal deadline. The longest recorded solve window was `234.142 s` against the `298 s` internal deadline. None of the three disclosed limits affected a verdict in this run. [Sensitivity record](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_torus_20261127c_sensitivity.json)
- **Exit 3.4 remains pending.** `HANDOFF.md` and `RUN_PLAN.md` record the blind run and identify checkpoint 3 as pending. I made no repository edits or commit. I replayed the run verifier and sensitivity check. The full pytest result remains the earlier recorded run. [Handoff](/Users/apple/Desktop/DEV/maxwell/Cobra/HANDOFF.md:39) · [Run plan](/Users/apple/Desktop/DEV/maxwell/.agents/RUN_PLAN.md:339) · [Saved suite result](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:712)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python commands ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `$PY scripts/increment15_torus.py --verify runs/increment15_torus_20261127c` | Passed, 20 cases, zero errors and warnings. |
| `$PY /private/tmp/i15_checkpoint3_review.py` | Matched recorded hashes, ledger, certificates, case classifications and all three tables. Reopened the PNG and Rhino model and confirmed the Rhino export defects. |
| `$PY /private/tmp/i15_checkpoint3_details.py` | Confirmed reflected geometry, the tight-twist iterate histories and an empty `plan_problems` list. |
| `cp -R` to a scratch folder, `$PY scripts/increment15_sensitivity.py` on that copy, and `cmp` | Passed. Replay output matched byte for byte. |
| `sips -Z 1000` to a scratch PNG, then visual inspection | Confirmed all 20 labelled views and the missing twist-region and fit markings. |
| `git status --short --branch` and `git diff --check -- Cobra` | Branch `cobra-into-maxwell`. Repository status remained as found, and the whitespace check passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 checkpoint 3 re-review (after repair round 1)

**Verdict — REPAIR REQUIRED.** Exit 3.1 still passes. The Rhino export meets its part of exit 3.2, but the revised PNG crops out hundreds of failing panels. Exit 3.3 still needs two wording fixes. Exit 3.4 remains pending.

**Benchmark answer.** Cobra explained all eight certified failures and recovered one of the three known loose-cap repairs. The two misses support improving repair search. At the practical `0.25h` cap, Cobra found no verified repair for the five interior layouts. All five remain open. This supports prioritising alternate layouts for this torus. A second independently labelled surface is needed before extending the result. [Specification exit decision](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:62)

### Status of the five required changes

| # | Change | Status and evidence |
|---|---|---|
| 1 | Visual exports | **Open.** I reopened the Rhino file and checked all 20 input/result pairs against the saved OBJ meshes. Each pair is 20 m apart with disjoint bounds. The file has 40 meshes on 73 layers, 15,822 failing-panel and fit outlines, and 384 patch boundary segments. The outlines and patch boundaries match within `1.5e-14 m`. The PNG shows all 20 cases, six blue patch outlines, and both flat fit misses in purple with peak markers. Each B view shows only 248 of 1,024 faces. The three tight views omit 384, 587, and 621 non-flat panels. |
| 2 | Fit failure and its cause | **Closed.** Fit was the only failed gate. Both meshes peaked at `0.1499985h` at the solver’s sample points. Denser sampling gave `0.151304h` inside face 994 for B30 and `0.156603h` on an edge of face 977 for B45, about 1.0 and 5.2 mm over the limit. B30’s unresolved flag is recorded. The write-up leaves denser fit sampling as an untested change. B15’s movement, fit, and witness comparison also match the saved files. |
| 3 | Five open cases | **Closed.** Each kept five or six steps and stopped on the next with `no acceptable step`. Worst normalised warp rose by 15.9–16.5%. All 1,024 panels in each case remained above the flatness limit, and fit ranged from `0.169h` to `0.202h`. |
| 4 | Reflection pairs | **Open.** Outcomes, iterations, and geometry scores agree to the reported precision. After reflection and reindexing, the largest vertex difference was `3.66e-12 m`. Sorted warp and movement differed by at most `3.17e-12 m`. The timing gaps round to 1.2–3.3 s. The run gives no basis for attributing those gaps to measurement noise. |
| 5 | Tight-twist trade-off | **Open on wording.** The non-flat count rose from 60 to 604, 828, and 865. Peak absolute warp fell from 21.5 to 19.3 mm, 54.2 to 45.9 mm, and 105.5 to 88.7 mm. Peak normalised warp also fell in all three cases. The last accepted iterate had the lowest recorded **normalised** peak. The history supports the observed trade-off, while the write-up implies a reason for it. |

### Required changes

1. Add a whole-mesh view for each B case to the PNG, keeping the outlined close-ups and both fit markers. Update the preview description to match the repaired legend. [Visual script](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_visuals.py:146) · [Preview description](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:789)
2. Remove the attribution to measurement noise. Keep the measured times and the verified agreement in outcomes and geometry. [Item 4](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:840)
3. Specify that the last accepted iterate had the smallest recorded worst **normalised** warp. Describe the result as more warped panels and a lower peak. [Item 5](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:847)

### Non-blocking points

- The sealed run matches the scratch copy made during the first review. All 188 file hashes also matched before and after verification. No benchmark solves were rerun.
- The Rhino shaded meshes differ from the OBJ coordinates by up to `7.63e-6 m`. The OBJ files remain the numerical record.
- No repository files were edited. This re-review used the sealed-run verifier and targeted checks. The full pytest result remains the earlier recorded run.

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python commands ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `$PY scripts/increment15_torus.py --verify runs/increment15_torus_20261127c` | Passed. 20 cases, zero errors, zero warnings. |
| `diff -qr` against the first review’s scratch copy | No differences. |
| `find` and `shasum -a 256` before and after verification, then `cmp` | All 188 file hashes matched. |
| `$PY -B /private/tmp/i15_C2_review.py` | Reopened the Rhino model, checked geometry and layers, measured the preview crop, and recomputed the numbers in items 2–5. |
| `$PY -B` saved-label and verifier check | Confirmed the witness values, the failed fit gates, and B30’s unresolved flag. |
| `sips -Z 1250` and visual inspection | Confirmed 20 case views, six outlined close-ups, and both purple fit misses with peak markers. |
| `git diff --check -- Cobra` | Passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 15 / T1 checkpoint 3 re-review 2 (after repair round 2)

**Verdict: PASS.** All three required changes are closed. Exits 3.1–3.3 pass. All 20 cases completed once, the sealed-run verifier returned zero errors and zero warnings, and all 188 file hashes match the previous review and the before-and-after checks. Exit 3.4, the records and commit, follows this verdict.

### Status of the three required changes

| Required change | Status and evidence |
|---|---|
| Add whole-mesh views for the six B cases | **Closed.** The PNG shows all six whole meshes alongside their close-ups. Both sets retain the blue patch outlines and the peak markers for the two loose-cap fit misses. I reopened the Rhino file and checked all 20 input/result pairs against the saved OBJs. Each result is offset 20 m from its input and their bounds are disjoint. Across 73 layers, I checked 15,822 failing-panel and fit outlines and 384 patch boundary segments. Their largest coordinate difference was below `1.5e-14 m`. [PNG](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_torus_20261127c_visuals/preview_results.png) · [Rhino file](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment15_torus_20261127c_visuals/results.3dm) |
| Report timing gaps without assigning a cause | **Closed.** The four gaps round to 2.3, 3.3, 1.2 and 1.4 s. Outcomes and iteration counts match for each pair. After reflection and reindexing, the largest vertex difference was `3.66e-12 m`. Item 4 says the run does not show why the times differ. [Item 4](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:839) |
| Specify normalised warp and describe the observed trade-off | **Closed.** In each tight-twist history, the last accepted step had the smallest recorded peak normalised warp. The non-flat panel counts rose from 60 to 604, 828 and 865. Both absolute and normalised peak warp fell in all three cases. Item 5 describes that trade-off and leaves the choice of what to minimise open. [Item 5](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:847) |

### Benchmark answer against the specification

Cobra explained **all eight certified failures** and recovered **one of the three known loose-cap repairs**. B30 and B45 missed only the fit gate after 200 steps. Both peaked at `0.1499985h` at the solver’s sample points. Denser checks found `0.151304h` inside face 994 for B30 and `0.156603h` on an edge of face 977 for B45. B30 also retained its unresolved measurement flag. The two misses support improving repair search. Whether denser fit sampling would recover either repair remains untested. [Results, item 2](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:810)

At the practical `0.25h` cap, **all five interior sweep layouts remain open**. Each kept five or six steps before stopping with `no acceptable step`. Peak normalised warp rose by 15.9–16.5%, all 1,024 panels in each result remained above the flatness limit, and fit ranged from `0.169h` to `0.202h`. This supports prioritising alternate layouts for this torus. Extending the result requires a second independently labelled surface. [Results, item 3](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:829) · [Specification exit decision](/Users/apple/Desktop/DEV/maxwell/Cobra/ROTATED_TORUS_BENCHMARK.md:62)

### Non-blocking points

- The PNG heading is clipped at both edges. The colour key and individual close-up and whole-mesh labels are readable. [Plot heading](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_visuals.py:91)
- The shaded Rhino meshes differ from the OBJ coordinates by up to `7.63e-6 m`. The OBJs are the numerical record.
- This review used the sealed verifier and targeted checks. The full suite result is the earlier recorded **825 passes**. No benchmark solves were rerun, and repository status stayed as found. [Suite record](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:712)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `$PY scripts/increment15_torus.py --verify runs/increment15_torus_20261127c` | Exit 0. Verified 20 cases with zero errors and zero warnings. |
| `find`, `sort`, `shasum -a 256`, `cmp`, and `diff -qr` | All 188 file hashes matched before and after verification and against the previous review. The first review’s scratch copy had no differences. |
| `$PY -B /private/tmp/i15_C2_review.py` and a saved-label and fit-record check | Reopened the new Rhino model, checked placement and layers, and confirmed the numbers in items 2–5. |
| `$PY -B /private/tmp/i15_checkpoint3_review.py`, then the corrected scratch copy | The old script’s fixed line range missed part of the tables after the write-up moved. The scratch copy used section headings and passed. It matched all three tables, all classifications, and the recorded hashes and certificates. |
| `sips -Z 1500`, visual inspection, and an original-PNG edge check | Confirmed all 26 views, patch outlines, fit markers, and heading clipping. |
| `$PY -B scripts/increment15_visuals.py` on a scratch copy, then `cmp` | The regenerated PNG and `faces.json` matched the published files byte for byte. |
| `git status --short` and `git diff --check -- Cobra` | Status matched the starting snapshot. The whitespace check passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 1

**Verdict: NOT READY.** The paraboloid is a valid held-out surface, and the aligned grid gives a sound flat witness. The plan leaves three gaps that can change the verdict shown in Rhino. Its outside-patch rule flags the witness itself, the ordinary `.3dm` mesh path loses more precision than the verification allows, and the command can display Cobra’s repair claim before the independent checks have passed.

### Required changes

1. **Part 1 — Measure fit to the bounded patch.** The midpoint of the first inner-ring chord projects to radius `5.997638 m` on the extended paraboloid, outside the `6 m` inner edge. Its distance to the actual patch is only `3.212 mm`. Make the outside flag diagnostic and use distance to the bounded patch for acceptance. For this patch, select the angle that maximises the horizontal dot product over the allowed interval, then check every real stationary radius in `[6, 16]` and both endpoints. Test the inner chord, both rings, both meridians, patch corners and queries with tied closest points. State that the perimeter constraint fixes the **vertices**. Straight mesh edges along curved patch edges are chords. [Part 1](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:62)

2. **Part 1 — Give the verifier a checkable acceptance rule.** Include the patch edges and corners in reverse-fit sampling. A peak can fall between samples even when every sampled value sits outside the refinement band. Use a conservative bound on how much distance can rise between samples, refine where that bound straddles the limit, and keep unresolved cases out of verified repairs. Require finite coordinates, valid indices, unchanged indexed faces, no duplicate faces, and a single fan of incident faces at each boundary vertex. Check both exported triangles against the analytic surface normal. A face normal with a positive Z component alone does not establish agreement with a tilted surface normal. Carry forward the exact contact fallback and state the shared-corner rule explicitly. Increment 15’s fractional trim and physical shared-zone rule gave opposite verdicts in both directions. Use the physical rule or adopt and test the fractional rule explicitly before freezing. [Part 1](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:64) · [Increment 15 contact finding](/Users/apple/Desktop/DEV/maxwell/.agents/review-log.md:6327)

3. **Cases and checkpoint 1 — Freeze the layouts, limits and minimum labelled set.** Define the centre, one fixed length for a chart cell, the local taper and the exact W map. Check that W stays in the patch and that every witness shares the input’s indexed faces and boundary coordinates. Freeze the cap formulas, rounding, guard, fit limit, flatness tolerance, shape limits and fixed-vertex tolerance. Increment 15 stored specific cap pairs, so “rounded as Increment 15 did” supplies no general rounding rule. Require the aligned control, at least one nontrivial loose witness and one certified tight case before the blind run. Give W an explicit rule if either cap gets a certificate, and report all excluded labels. In my probe, using `h` from D00 as the chart cell length, the local twists’ largest raw movement bounds were `0.00531h`, `0.01121h` and `0.01816h`. Their witness moves were `0.516h`, `1.022h` and `1.507h`. These values support tight/loose pairs and show why the loose trials need their own interpretation. [Cases and labels](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:49) · [Increment 15 cap constants](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_fixtures.py:38)

4. **Part 2 — Specify what the projector supports and how it fails.** The existing `closest_uv` takes a fixed number of locally seeded steps and clips the parameters. That can miss a better point on an edge, at a corner or in another part of the surface. Define the supported surface domain and return an explicit projection error when a reliable answer cannot be established. Reject trimmed or multi-face inputs until trim handling exists. Test a non-unit-weight surface after `.3dm` reload, checking Rhino’s homogeneous control points, first and second derivatives, normals, and closest points on the interior, edges and corners. Include reversed orientation and a degree-one direction, where the pure second derivative is zero. Keep the existing non-rational evaluation and P1c replay checks. [Part 2](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:85) · [Current projector](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/explore/reference.py:135)

5. **Part 2 and the Rhino comparison — Define one file, units and precision contract.** The fixture has several grid layers, while the command expects exactly one `Cobra grid`. Have both entry points package one selected grid and reference in the same way. Reject ambiguous layers, unsupported units, invalid limits and inputs that would silently recover triangles or reorder faces. Declare units for every length flag and output. Test equivalent metre and millimetre inputs, including surface scaling, mesh scaling and result import. The ordinary `rhino3dm` mesh round trip moved a dome vertex by `5.91 × 10⁻⁷ m`. Setting the double-precision flag still left the vertex accessor returning rounded coordinates in a separate probe. Use a demonstrated double-precision path or an authoritative indexed coordinate record. Apply the `1e-9 m` comparison and the fixed-perimeter check to that record, and measure display-mesh error separately. Test fixed and free modes through normal acceptance, final checks and checkpoint recovery. [Command and Rhino wrapper](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:90) · [Existing mesh reader](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/rhino_io.py:132)

6. **Parts 2–3 — Make the verdict on the model match the evidence.** `assess.py` checks sampled fit from panels to surface only. It does not establish reverse coverage or check contacts. Require the independent checks before the model says “verified repair.” State whether that check covers all accepted references or only the dome demo. Keep the raw Cobra claim in the report. Add a regression in which Cobra claims a repair and independent verification rejects it. For `ruled_out`, show indexed obstructing faces and the tolerance-adjusted necessary movement lower bound. For `no_repair_found`, show the retained attempt, how it was selected, each missed limit and where it peaks, and the budget and stop reason. Keep errors, timeouts without an output and contradictions visible as distinct records. On the model, make the input, result and failure marks independently visible so overlays cannot hide the evidence. [Current end checks](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:57) · [Designer’s evidence contract](/Users/apple/Desktop/DEV/maxwell/Cobra/PLAN.md:7)

7. **Part 3 — Make deadline, blindness and completion gates explicit.** Use the same supervised command for both launch paths. Keep the start watchdog, hard process timer, software save margin, atomic checkpoints, inherited run lock and completion marker written after publication. Add regressions for the three A7 findings, especially work starting after argument preparation crosses the deadline and an early publication error being counted as a timeout. Freeze the actual command inputs, settings and source hashes. Keep labels and witnesses out of solver access, and have `--verify` recompute case metrics, certificate face lists and classifications from the saved inputs and outputs. The table defines **10** blind attempts. Budget Rhino repeat runs separately and predeclare how deadline-limited repeats will be compared. Require a live Rhino acceptance record and one inspected example of each outcome. If the dome gives no honest search-miss example, use the predeclared command test case for that display and identify it in the evidence. Missing Rhino access leaves the live demo pending. The recorded repair allowance is three rounds **per milestone**. [Part 3 and budget](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:107) · [Increment 15 known limits](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:714) · [Run rules](/Users/apple/Desktop/DEV/maxwell/.agents/RUN_PLAN.md:7)

### Non-blocking points

- The surface is held out by fixture. P1c includes an anisotropic quadratic dome, a sphere band and a torus patch, so the dome shares traits with earlier cases. The rotational paraboloid and this indexed patch were absent from those cases and Increment 15’s closed torus. The result will establish what happened on this patch. [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120)
- The grid dimensions are sensible. The aligned grid has `384` panels and `425` vertices. Edges range from `0.393 m` to `1.163 m`, the unique-edge median is `0.843 m`, and the largest within-panel longest-to-shortest edge ratio is `1.88`. The two ring chords of each panel are parallel, giving a planar isosceles trapezoid. Matching bilinear weights on the cell and panel gives a conservative continuous two-way fit bound of `13.46 mm`, about `0.016h`. [Scratch geometry check](/private/tmp/i16-readiness.RCbtPb/probe.py)
- The rational construction is correct. The quadratic profile has Bézier control points `(ρ,z) = (6,1.8), (11,4.8), (16,12.8) m`. The quarter-circle direction has weights `1, 1/√2, 1`. A scratch `.3dm` surface built from that net and read back had a maximum height residual of `5.33 × 10⁻¹⁵ m` on a `41 × 41` sample. Compare evaluated Cartesian points with the analytic surface. The rational knot parameter does not advance linearly in polar angle. [Scratch construction](/private/tmp/i16-readiness.RCbtPb/probe.py)

### Commands and results

| Command or check | Result |
|---|---|
| `cat` on the supplied review prompt, plan and review protocol, plus `sed` and `rg` on the run record, source and Increment 15 reviews | Checked the milestone, existing verifier and runner, inherited review findings and fixture definitions. |
| `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python -B /private/tmp/i16-readiness.RCbtPb/probe.py` | Measured grid dimensions, twist bounds and witness movement. Confirmed the inner-chord flag and ordinary `.3dm` mesh rounding. |
| Same interpreter with inline `rhino3dm` probes | Checked the vertex accessor with the double-precision flag and sampled the rational surface after `.3dm` reload. |
| `git log -1 --oneline`, `git status --short --branch` and `git diff --check -- Cobra` | Confirmed the Increment 15 commit and inspected the existing working changes. The whitespace check passed. |

This was a read-only plan review. The numerical probes used scratch files and called no Cobra solver. The canonical suite and live Rhino workflow were outside the verification performed here.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 2

**Verdict: NOT READY.** Draft 2 addresses the right milestone. The dome is a valid held-out surface, and the aligned grid gives a feasible witness after its winding is corrected. As written, all 768 aligned triangles face the wrong way, D45 fails the inherited input shape check, and the command can still verify against the wrong reference or limits.

### Status of review 1's required changes

| Review 1 requirement | Closed by draft 2? |
|---|---|
| 1. Measure fit to the bounded patch | **Yes.** The angle and radius minimisation is correct. The outside flag is diagnostic, and the perimeter rule fixes vertices. |
| 2. Make verifier acceptance checkable | **Partly.** The two-way bound, topology rules and fractional contact rule are specified. The winding convention conflicts with the face order, and the numerical fit bounds and malformed-input checks need explicit acceptance tests. |
| 3. Freeze layouts, limits and labels | **Partly.** The chart, twists, cap rules and minimum labelled set are defined. D45 conflicts with input validity, and the certificate guard and treatment of unconfirmed labels need to be explicit. |
| 4. Define projector support and failure | **Partly.** Edges, corners, trim rejection and projection errors are covered. Local optimality does not establish a global closest point, and the derivative rule needs to distinguish rational derivatives from spline basis derivatives. |
| 5. Define file, units and precision | **Partly.** The indexed OBJ is authoritative and fixed/free recovery is covered. The two entry points still need one export contract, explicit unit conversion, and a checked Rhino import. |
| 6. Match the model verdict to the evidence | **Partly.** The plan gates “verified repair” on an independent check and keeps Cobra’s raw claim. It needs to bind verification to the actual surface and declared limits, and define what the model shows when the checks disagree. |
| 7. Make deadline, blindness and completion gates explicit | **Partly.** The shared supervisor, A7 fixes, ten attempts and Rhino repeat rule are present. The isolation and replay gates, fallback evidence and live completion rule still need tightening. |

### Required changes

1. **Grid, cases and exit 1 — fix the frozen fixtures.** The listed face order advances around the ring before advancing radially, so it points down. With the draft verifier’s upward normal, all 768 D00 triangles fail. Use `(i,j), (i,j+1), (i+1,j+1), (i+1,j)` consistently in the fixtures, witness, NURBS normal convention and Rhino exports. D45 also has four faces above 160°, peaking at 167.52°. Keep all ten trials by explicitly admitting angle violations in starting grids while requiring sound topology, winding and panel geometry. Apply the 20°–160° gate to qualifying outputs. State that an unconfirmed label stays in the ten-attempt ledger as unlabelled, and freeze the inherited certificate guard of `1e-8h`. [Grid and case rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:53)

2. **Part 1 — make the fit and topology gates safe at their boundaries.** The Lipschitz argument is sound. Specify the initial and maximum refinement, an explicit cell covering bound, and how numerical uncertainty affects the verdict. For a patch cell, a conservative bound is half the sum of its maximum meridian and ring arc spans. Allow for distance-query and rounding error in both bounds, and treat nonfinite or ambiguous results as unresolved. Record the peak location in each direction. Add tests for a peak between samples, a result straddling the limit, and a reverse-fit coverage gap. Validate the vertex count, coordinate shape and face indices before doing geometry. In the draft verifier, empty and negative-index faces raised exceptions, a mesh with an unused vertex passed the topology gate, and changing `+0.0` to `-0.0` passed the bit-identity check. [Part 1](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:91) · [Draft verifier](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:223)

3. **Part 2.1 — state the projection guarantee the command can meet.** A Newton solve can reach a valid local minimum while a different span or edge is closer. Either bound the search across spans or call the result a local projection for the solver and gate any verified result on the independent distance check. Test competing minima, boundary optimality, periodic seams for the torus, repeated knots, and singular or reversed surface normals. Reject unsupported cases explicitly. Clarify that derivatives above the degree vanish for the homogeneous splines. The rational surface’s pure second derivative can be nonzero in a degree-one direction. The current evaluator gets that example right. [Projection plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:136) · [Current evaluator](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/explore/reference.py:78)

4. **Parts 1, 2.4–2.6 and 3 — define one units and export contract.** Reconcile the combined fixture `.3dm` with the wrapper’s surface export. State which objects and layers are allowed, require the `.3dm` model units to agree with `--units`, and give the units of the OBJ, display `.3dm` and report fields. Verify fixed coordinates in the authoritative record and preserve original document-unit values on import. A millimetre-to-metre round trip can change a coordinate by one float64 step. Test the complete export, solve, recovery and Rhino import path in metres and millimetres, including face order, fixed vertices and display-mesh error. Use a strict quad reader so malformed records cannot silently change the grid. [Command and Rhino wrapper](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:151)

5. **“What this answers” and Parts 1–2 — bind model claims to the actual evidence.** Enable analytic verification only after matching the loaded reference to the recorded dome or torus, including scale and placement. Use the resolved CLI limits. Increment 15’s shape and fit routines hard-code the benchmark limits, and its torus fit is sampled. Either give the torus the same bounded acceptance rule or state the narrower check in its label. Define model states for a rejected or unresolved repair claim and an unconfirmed obstruction. Keep the attempt status visible even when an independent input certificate exists without a result mesh. For each certified face, show the necessary cap floor `(r₀ − εD₀)/(1 + 2ε)`, the gap to the declared cap and the guard used in the decision. Test a changed reference and a stricter user limit that the benchmark defaults would pass. [Outcome contract](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:7) · [Inherited check limits](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:238)

6. **Parts 2–3 — make the blind run and live completion separately checkable.** Freeze both input files, the resolved invocation, environment and supervisor settings. Keep labels and witnesses outside the case process’s inputs. Make run, seal and verify reject changed hashes or an incomplete ledger before reading labels, and hash outputs even on errors. Carry over the 300 s hard solve timer, 2 s save margin and 360 s launch watchdog explicitly. Record post-solve recovery and verification time separately. Rehearse the same command on a non-held-out rational case before freezing. Qualify the A45 fallback through that command, since its historical result used an analytic projector, and freeze its invocation. Require the Rhino acceptance record to show all three outcomes with independently inspectable layers and matching indexed results where the comparison applies. If Rhino access or an honest display example is missing, record the live milestone as pending. [Blind run and live acceptance](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:169) · [Increment 15 known limits](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:714)

### Non-blocking points

- The rotational paraboloid and this patch were absent from P1c and Increment 15. The earlier translation dome has unequal quadratic coefficients, and the sphere band and torus have different profiles. Keep the dome out of solver tuning and use it for fixture verification and the frozen run. [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120)
- The quadratic Bézier profile and rational quarter-circle construction are correct. The aligned cells are planar isosceles trapezoids. Their edges span `0.393–1.163 m`, the median is `0.842516 m`, and the largest within-panel edge ratio is `1.88`. The chord midpoint gives the expected diagnostic: extended radius `5.997638 m`, bounded fit distance `3.212 mm`.
- The chart and W map reproduce. All four twisted layouts stayed inside the patch and preserved the boundary coordinates. The local tight and loose cap estimates reproduced. W’s largest raw movement bound was `0.00786h`, so the stated certificate leaves both W caps open. The aligned witness has a continuous two-way fit bound of `13.45 mm`, about `0.016h`, comfortably inside all three loose fit limits.

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

| Command or check | Result |
|---|---|
| `cat`, `sed`, `nl`, `rg` on the plan, protocol, run decisions, past reviews and source | Checked draft 2 against each prior requirement and the inherited runner and verifier contracts. |
| `$PY -B` with inline NumPy and SciPy geometry probes | Reproduced grid dimensions, cap inputs, D45 angle failures, W bounds and the inner-chord distance. |
| `$PY -B` with the draft dome verifier and synthetic fixtures | Confirmed 768 flipped triangles as written. With reversed winding, D00 passed. Also reproduced malformed-topology and signed-zero findings. |
| `$PY -B` with inline NURBS and units probes | Confirmed a nonzero pure second derivative for a degree-one rational direction, a repeated-knot derivative failure and a millimetre round-trip bit change. |
| `$PY -B -m pytest … tests/test_increment16_reference.py` with scratch configuration and cache disabled | **3 passed in 1.08 s.** |
| `git rev-parse --short HEAD`, `git status --short`, `git diff --check -- Cobra` | HEAD was `6a0a7de`. The whitespace check passed. I made no repository edits. |

This was a read-only readiness review. I did not run the canonical suite, the blind solves or live Rhino.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 3

**Verdict: NOT READY.**

### Status of review 2's required changes

| Required change | Closed by draft 3? |
|---|---|
| 1. Fix the frozen fixtures | **Yes.** The face order points up, D45’s starting angles are allowed, unconfirmed labels stay in the ledger, and the certificate guard is frozen. The trial caps and panel counts reproduced. |
| 2. Make the fit and topology gates safe | **Partly.** The open-patch topology, signed-zero rule, refinement and failure tests are specified. The claimed numerical error allowance still needs a defensible bound. |
| 3. State the projection guarantee | **Yes.** The plan calls projection local, handles the rational derivative distinction, and names the requested tests. The implementation needs explicit boundary and knot-line acceptance conditions. |
| 4. Define one units and export contract | **Partly.** The surface-only file, matching units, strict OBJ and document-unit coordinates are specified. The live exit still needs numerical checks on the mesh Rhino actually imports and a display-error check. |
| 5. Bind model claims to the evidence | **Partly.** The plan preserves Cobra’s claim and defines rejection and disagreement states. The sampled surface match can accept the wrong surface, the inherited certificate uses a fixed flatness tolerance, and several outcome combinations remain undefined. |
| 6. Make the blind run and live completion checkable | **Partly.** The shared command, rehearsals, ten attempts, separated timing, seal and replay are specified. The fallback conflicts with the input rule, the timer settings conflict with the CLI range, and the milestone can still close with the live demo pending. |

### Required changes

1. **“Where the independent check exists” — identify the actual reference before verifying it.** I inserted knots in the intended dome NURBS and changed one row of control points. All 1,681 sampled points still agreed with the analytic surface to floating-point precision, as did the corners. Between sample rows, the height differed by **0.667 m**. The check could therefore certify against the wrong patch. For this demo, match the loaded NURBS to an approved dome or torus representation by comparing its degrees, knots, weights, control net, domain and units. Spell out which reparameterisations are accepted. Keep the 41 × 41 check as a diagnostic and add the between-sample bump as a rejection test. [Surface match rule](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:48) · [Probe](/private/tmp/i16_readiness3_probe.py)

2. **Part 1 — make the fit interval reliable in floating point.** The bounded-patch minimisation and both sampling cover arguments are sound. The fixed `1e-9h` allowance does not follow from them. The draft distance query returned zero at `(10, −1e-8, 5) m`, whose nearest point is `(10, 0, 5) m`. Subtracting nearly equal squares erased a gap larger than the allowance. Require stable Cartesian distance evaluation and a bounded error for both query directions, including root selection and triangle pruning. An evaluated patch point can supply an upper distance bound. A lower bound also needs to account for any missed minimiser. Mark uncertain comparisons unresolved. Test the meridian example, roots near a patch endpoint or a tie, and equivalent queries in metres and millimetres. [Distance and fit rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:135) · [Draft distance query](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:69)

3. **Caps, verifier reuse and Part 2 — carry the resolved limits through every decision.** The inherited certificate uses its own flatness tolerance and guard. In a synthetic saddle quad, it certified a `0.01h` cap as impossible even though the unchanged panel met a declared flatness tolerance of `0.2`. Define `r₀` as the lower bound `σmin/2`, then apply the declared flatness tolerance and recorded guard independently. Define tight and loose as dimensionless `cap/h` rounding rules. The CLI also accepts independent angle endpoints, while the inherited solver and end checks use `[angle_min, 180° − angle_min]`. Either restrict the command to symmetric limits or carry both endpoints through search, end checks, recovery and verification. Require finite limits and positive `h` and edge minimum. Test relaxed flatness, an asymmetric angle pair, and invalid numbers. Derive the missed-feature lists from the same resolved limits. [Cap rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:99) · [Inherited certificate](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:835) · [Assessment limits](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:35)

4. **Outcome table, input rule and fallback — define what each display can claim.** The one-boundary-loop, Euler-characteristic-1 rule rejects A45’s closed torus grid before its rehearsal. Dispatch explicitly to the disk or closed-torus topology check. Allow the sampled torus fallback to establish a missed limit from a definite exceedance and label the fit evidence as sampled. A sample pass cannot earn **Verified repair**. Complete the outcome table for a search with an unresolved or unavailable independent check, Cobra’s raw `contradiction`, and an agreeing obstruction verdict with different panel lists. Use the input’s established side in the independent winding check as well as the solver. Test the fallback through the same command and check the displayed layer contents, including the face IDs, peak markers and cap-floor gaps. [Outcome table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:17) · [Input rule](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:116) · [Fallback](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:238)

5. **Part 2 — pin projection, fixed-coordinate and supervisor behaviour at the boundaries.** State what qualifies a local projection at edges and corners, including the derivative sign in feasible directions. At a repeated knot where the first derivative jumps, check both sides or refuse that surface. Define the supported launcher and interpreter for Rhino. The accepted `1–3600 s` time range conflicts with a fixed 2 s save margin and 360 s launch watchdog. The smallest fix is to support 300 s for this demo. Retain tests for expiry during argument preparation, a blocked supervisor and inherited signal state, and an early crash between publication and the completion marker. Check that normal and recovered fixed coordinates survive an actual solver step and OBJ round trip, including `−0.0`. Freezing a degree of freedom still leaves opportunities for floating-point arithmetic to change a zero’s sign. [Projection and supervisor plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:182) · [Inherited supervisor](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:261)

6. **Part 3 — give the blind run and live demo separate pass conditions.** Freeze hashes for the labels and witness files at checkpoint 1. Keep them outside the case processes’ inputs and validate them when used after the ledger is complete. Require replay to agree on attempt status, certificate face lists, metrics and classifications. State how errors and contradictions affect the checkpoint. Ten recorded attempts can establish a complete run record. A missed known repair can be an honest result, but a contradiction or missing evidence cannot count as a qualified example. Keep the **live milestone pending** until Rhino shows all three outcomes with inspectable evidence. Record the actual Rhino-exported inputs, read the imported mesh back from the document, and compare indexed faces and fixed coordinate bits to the authoritative OBJ. Also measure display-mesh error against a stated tolerance and check the input and result independently in the viewport. [Blind and live exit criteria](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:248) · [Increment 15 visual review](/Users/apple/Desktop/DEV/maxwell/.agents/review-log.md:6357)

### Non-blocking points

- The dome is held out from P1c and Increment 15. P1c’s translation dome has unequal quadratic coefficients. Its sphere, cylinder and torus have different profiles. The quadratic Bézier and rational quarter-circle construction are correct. My synthetic surface agreed with the analytic height to `7.1e-15 m` on the sample grid. [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120)
- The aligned grid has 425 vertices, 384 flat trapezoids and 80 boundary vertices. Its edges span `0.393–1.163 m`, the median is `0.842516 m`, and the largest within-panel edge ratio is `1.88`. The aligned witness has a continuous two-way fit bound of `13.46 mm` under all three loose cases’ fit limits. Its boundary bits matched each twisted layout. Those facts do not transfer to an arbitrary returned mesh, which still needs both checks.
- The local twists reproduced the tight certificate counts of **4, 3 and 2**, and the aligned witness stayed within each loose cap. W remained inside the patch, preserved the boundary, and had a largest cap floor of `0.007856h`. Both W cases remain open. The extended-surface outside flag is correctly diagnostic. A chord can lie within the fit limit while its nearest point on the extended surface lies outside the patch.
- The exact contact fallback is worth retaining. Draft 3 explicitly adopts the inherited fractional trim, so the acceptance test should pin that rule with short and long edges. Increment 15 also showed how the number of warped panels can rise while peak warp falls. Keep both measures in the interpretation if that pattern recurs. [Increment 15 known limits](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:714) · [Increment 15 results](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:803)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

| Command or check | Result |
|---|---|
| `cat` on the task file, plans and working rules, then `sed` and `rg` on the reviews, run decisions and source | Checked draft 3 against all six review 2 requirements and the inherited solver, verifier and supervisor contracts. |
| `PYTHONPATH=Cobra/scripts $PY -B /private/tmp/i16_readiness3_probe.py` | Reproduced dimensions, winding, cap floors and fixed boundary bits. Built the rational dome and reproduced the sampled-match and inherited-certificate failures. |
| `PYTHONPATH=Cobra/scripts $PY -B -` with the meridian distance probe | Draft query returned `0 m` for a `1e-8 m` gap. The proposed allowance at D00’s `h` is `8.43e-10 m`. |
| `git rev-parse --short HEAD`, `git status --short`, `git diff --check -- Cobra`, and `shasum -a 256` on the plan | HEAD was `6a0a7de`. The tracked Cobra whitespace check passed. The plan hash began `08af7401`. Repository status matched the initial snapshot. |

This was a read-only plan review. The numerical probes used synthetic data. I made no repository edits and ran no canonical suite, blind solves or live Rhino session.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 4

**Verdict: NOT READY.** The dome is a valid held-out surface, and both fixture runs reproduced all ten labels. Draft 4 lays out the right milestone. The remaining blockers are the fit guarantee, the supported `.3dm` and projection paths, and the rules that connect saved evidence to what Rhino shows.

### Status of review 3’s required changes

| Review 3 requirement | Closed by draft 4? |
|---|---|
| 1. Identify the actual reference | **Partly.** Matching the control net rejects the hidden bump and specifies the allowed reparameterisation. The match still accepts changes in geometry without including their effect in the fit bound. |
| 2. Make the fit interval reliable in floating point | **Partly.** The meridian cancellation is fixed. The reverse distance query can exceed its stated error allowance, so the interval does not yet justify every verdict. |
| 3. Carry resolved limits through every decision | **Yes, in the plan.** The cap formulas, declared flatness and guard, symmetric angle range, and limit validation are specified. The fixture runs confirmed the cap calculations. |
| 4. Define what each display can claim | **Partly.** The closed-torus fallback, sampled fit labels and input-side rule are specified. Two branches can still hide a contradiction or present a search miss without an identified failed check. |
| 5. Pin projection, fixed coordinates and supervisor behaviour | **Partly.** The fixed-coordinate rule, launcher, fixed budget and A7 regressions are specified. The projection test can accept a zero tangent or a stationary point that is not a minimum. The promised Brep path also needs a reload test. |
| 6. Separate blind-run and live-demo completion | **Partly.** The plan freezes answers, separates the checkpoints and keeps the milestone pending until the live demo. The live comparison still needs to bind the actual exported inputs to the blind invocation and check the imported mesh against the original fixed coordinates. |

### Required changes

1. **“Identifying the surface” and Part 1 — bind the fit interval to the loaded surface.** I shifted every dome control point up by `0.9 nm`. The matcher accepted the file. At `(6, 0, 1.8) m`, the analytic check returned zero and the loaded patch was `0.9 nm` away. The entire D00 fit allowance is `0.843 nm`. Either require the approved geometry exactly after the allowed unit and domain handling, or add a conservative bound on the difference between the loaded and analytic surfaces to both fit directions. For the torus, a sampled exceedance must clear that allowance before it counts as a definite miss. Add the accepted near-match as a regression alongside the rejected bump. [Surface match](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:58)

2. **Part 1.2–1.3 — give both distance queries a checkable numerical error bound.** The sampling cover arguments work. The inherited point-to-triangle routine does not supply a bounded nearest distance for all allowed shapes. In a synthetic triangle 10 m long and about `2.03 × 10⁻⁷ m` high, it returned `0.207 m` for an interior projection whose distance was `2.03 × 10⁻⁸ m`. A computed point on a triangle supplies an upper bound. It supplies a lower bound only if the error in finding the nearest point is bounded. Use a conditioning check and a reliable fallback for uncertain triangles, or leave those comparisons unresolved. Include rounding in the pruning radius. The dome argument also says a point beyond 5 m can never pass, while the CLI allows fit limits above 5 m. Bound the query across the supported range or leave comparisons outside that range unresolved. Test the thin triangle and a threshold near the verified interval. [Fit rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:156) · [Inherited triangle query](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:294)

3. **Part 2.1–2.2 and 2.5 — make the supported surface and projection rules enforceable.** With installed `rhino3dm 8.32.0`, reloading a one-face Brep made from the approved dome raised `AttributeError` because the draft calls `BrepFace.IsSurface`. The installed binding exposes `Brep.IsSurface`. Use one tested loader for the command and matcher. Add `.3dm` round trips for bare surfaces and untrimmed Breps, including a reversed face, plus a trimmed refusal. In the projector, reject zero-length and nonfinite tangents explicitly. The proposed strict cross-product comparison evaluates `0 < 0` when one tangent vanishes. First-order tests alone can also accept a saddle or maximum. Require evidence of a local minimum, including along edges, or return a projection error. Finally, 17 points along a knot line cannot establish continuity across the line. Check continuity span by span or narrow the supported repeated-knot inputs. Add regressions for a zero tangent, a stationary nonminimum and a kink between sample points. Apply the metre-based residual floor in the declared unit scale. [NURBS and projection rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:217) · [Draft loader](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:515)

4. **State table and report — check disagreements against the evidence before choosing a display state.** Rule 8 can show **The limits rule out a repair** when the independent certificate holds and the retained grid independently passes, provided Cobra did not claim a repair. Those independent results contradict each other. Catch that combination before choosing any of the three outcomes. Rule 12 also promises misses from Cobra’s end checks, but `assess.py` can return `no_repair_found` when the solver’s qualifying flag is false and its end checks pass. In that branch, show the recorded reason the solver declined the grid and the limits it actually measured as missed, if any. Keep independent fit uncertainty visible and distinguish the largest measured sample from the upper bound. Test both combinations. [State table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:20) · [Cobra verdict function](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:86)

5. **Part 2.4–2.5 and Part 3 — preserve the real stop cause and finish the audit after a timeout.** The inherited supervisor waits until the earlier of the solve deadline and the launch watchdog, then can label either expiry `solve limit`. For example, if the solve starts 90 seconds after launch, the 360-second watchdog fires after only 270 seconds of solve time. Record which deadline fired, the signal or exit code, and whether the reported mesh came from publication or a checkpoint. Retain the A7 regressions for blocked supervision, inherited signal state, late calls and an early completion-marker failure. Give post-solve verification a bounded way to finish as well. At the final refinement level, batching 64 triangles at `n=1024` produces about 34 million query points before root and candidate arrays are allocated. Limit batches by point count and record unfinished verification as unresolved or an error, with the saved attempt intact. Add forced watchdog-first, solve-first and verifier-limit tests. [Supervisor plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:245) · [Inherited launcher](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_torus.py:349)

6. **Part 2.6–2.8 and Part 3.5 — compare like-for-like runs and qualify the live mesh.** Before comparing results, require the Rhino export to agree with the frozen case on surface data, units, indexed faces, vertex bits and resolved limits. Compare the imported fixed vertices directly to the Rhino-exported input as well as to `result.obj`. For a case that hits the deadline, state-only comparison between runs is reasonable, but the live output still needs its own geometry and display checks. Make the acceptance record identify which live outcome each capture supports, including its face IDs or worst-point markers. Use the approved torus net for the fallback and check the match through the same command. If neither the held-out cases nor the frozen fallback produces a usable search-miss example, keep 3b pending. [Rhino wrapper](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:268) · [Live exit](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:311)

### Non-blocking points

- The rotational paraboloid and this indexed patch were absent from P1c and Increment 15. The scope of the held-out claim is this patch, provided it stays out of solver tuning. The quadratic Bézier profile and rational quarter-circle construction are correct. The sampled Cartesian discrepancy was `6.65 × 10⁻¹⁵ m`. [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120)
- D00 has 384 planar trapezoids, 425 vertices and 80 boundary vertices. Its edges span `0.393–1.163 m`, its median edge is `0.842516 m`, and its largest within-panel edge ratio is `1.88`. The earlier continuous witness bound of `13.46 mm` is comfortably below the roughly `126.38 mm` fit limit. The draft verifier’s looser sampling bound also passed all five feasible cases. [Grid and fixture definitions](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:99)
- The local and whole-patch twists stayed inside the patch and preserved the boundary bits. The three tight cases reproduced **4, 3 and 2** obstructing panels. The aligned witness moved `0.516h`, `1.022h` and `1.507h` in the loose cases, all below their caps. Both W cases remain open. The outside flag is correctly diagnostic because a chord can project outside the extended patch edge and still meet the bounded fit limit. [Frozen cases](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:110)
- The open-disc checks cover connectivity, boundary loops, vertex fans and indexed face order. Checking both triangles on the input’s side is appropriate. Draft 4 explicitly adopts the fractional edge trim that affected Increment 15’s review. Keep the short- and long-edge cases that distinguish that rule from a physical trim, and carry both peak normalised warp and warped-panel count into the results. [Open-disc checks](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:187) · [Increment 15 results](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:803)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Scratch output went under `/private/tmp/i16-r4.4mTExR`.

| Command or check | Result |
|---|---|
| `cat`, `sed`, `nl` and `rg` on the task, plans, reviews, protocol and source | Reviewed draft 4 against the six prior requirements and the inherited Increment 15 checks. |
| `$PY -B -m pytest -p no:cacheprovider --basetemp <scratch>/pytest tests/test_increment16_verify.py` from `Cobra/` | **23 passed in 27.74 s.** |
| `$PY -B scripts/increment16_fixtures.py --out <scratch>/a` and again for `b`, then `--compare` | Both runs returned five feasible, three infeasible and two open cases. No differences under the draft comparison, and the input surface content matched. |
| `$PY -B -` with synthetic NumPy and `rhino3dm` probes | Reproduced grid dimensions, witness movement and boundary bits. Confirmed the fixed `10 nm` meridian query, the accepted shifted reference, the Brep reload error, the zero-tangent test and the thin-triangle distance error. |
| `git rev-parse --short HEAD`, `shasum -a 256 Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md`, `git status --short`, and `git diff --check -- Cobra` | HEAD was `6a0a7de`. The reviewed plan hash began `96bd7144`. Repository status was unchanged and the tracked whitespace check passed. |

This was a read-only readiness review. I made no repository edits. The canonical suite, blind solves and live Rhino acceptance were outside this review.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 5

**Verdict: NOT READY.** The dome and its independently labelled cases are sound. Two probes exposed gaps in the plan’s guarantees. The matcher accepted a torus whose geometry differed from the analytic reference by more than its reported allowance. The projection test accepted a point on a smooth knot line even though moving to one side brought it closer. The live demo also needs an explicit rule for which runs can satisfy the milestone.

The approved fourth repair round ends with this review. The run plan calls for returning to the user before further repairs or a blind run. [User decision](/Users/apple/Desktop/DEV/maxwell/.agents/RUN_PLAN.md:308)

### Status of review 4's required changes

| Review 4 requirement | Closed by draft 5? |
|---|---|
| 1. Bind the fit interval to the loaded surface | **Partly.** The control-point and weight allowance addresses the shifted-dome example. The knot comparison can still accept a change in spline structure that the allowance does not cover. |
| 2. Bound both distance queries | **Partly.** The dome query is stable near the meridians, and the reverse-distance interval handles the thin-triangle regression. The torus fallback still uses the old reverse query for a definitive miss, and the dome’s stated rounding allowance needs a floor. |
| 3. Make the loader and projection rules enforceable | **Partly.** The shared loader, zero-tangent refusal and minimum test address the earlier examples. The Hessian test uses one side at a knot where curvature can jump. The flipped-Brep test checks that the file loads, but leaves the normal convention untested. |
| 4. Resolve disagreements before choosing the display state | **Yes.** The two requested state-table branches are explicit, with tests specified. The evidence layers still need to cover every failure the table can report. |
| 5. Preserve the stop cause and finish the audit after timeout | **Partly.** The stop causes, output source and A7 regressions are specified. The post-solve time check can be held up inside a large batch, and a timed-out check has no defined replay rule. |
| 6. Compare like-for-like runs and qualify the live mesh | **Partly.** The input comparison, imported mesh checks and capture requirements are specified. The exit still leaves room for a different-input run to count as the held-out demonstration, and the fallback freezes an invocation without explicitly freezing its inputs. |

### Required changes

1. **Surface identification — preserve knot multiplicities.** In a valid `.3dm`, I split the torus’s doubled knot at `1` into `1` and `1 + 2e-12`. The matcher accepted it and reported a `1e-15 m` shift bound. A sampled point was `2.55e-12 m` off the analytic torus. The bound assumes each span is a rational Bézier piece, which the split changes. Require the exact clamping and multiplicity pattern before applying tolerances to the distinct breakpoints. If those breakpoints may differ, state that the geometric bound pairs each span at the same *local* parameter. Include unit conversion and stored-coordinate rounding in the bound. Add the split-knot file as a refusal test. [Plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:71) · [Probe](/private/tmp/i16-readiness5/probe.py)

2. **Part 1 and torus fallback — use a lower bound for every definite fit miss.** A reverse-fit sample is a real point on the surface, but the inherited torus routine can overestimate its distance to the nearest triangle. Use the bounded triangle query for torus samples too, or treat a reverse exceedance from the old routine as unresolved. For the dome, include an absolute numerical floor alongside `1e-9·h`. The plan permits any positive `h`, so the relative allowance alone cannot cover the stated absolute distance error. Include rounding in the sampling cover bounds and use a point confirmed to lie on the triangle for each upper distance bound. Report the measured sample and interval ends separately. For a sampled torus check or an interrupted dome check, show when an upper bound is unavailable. [Fit rules](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:161) · [Inherited torus query](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:767)

3. **Part 2.1–2.3 — check both sides of a knot and pin the normal and perimeter contracts.** On a synthetic quadratic surface with a continuous first derivative, the proposed test accepted a point at a knot with distance `1.00000 m`. A small step to one side reduced it to `0.99995 m`. The right-hand Hessian passed while the left-hand one failed. Check the feasible sides at a repeated knot or wrapped seam, or decline candidates there when the minimum cannot be established. Require a span-wide seam check that accounts for unequal rational weights, or restrict wrapping to seams with a demonstrated match. Also pin how the selected input side sets the normals sent to the solver and its end checks. The approved dome’s raw `Sᵤ × Sᵥ` points down, while D00 faces up. Test a bare surface and a flipped Brep through the common loader and command with both grid windings. Exercise a nonzero fixed-perimeter solve in metres and millimetres, and check the restored coordinates before acceptance, checkpointing and recovery. [Projection plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:236) · [Cobra end checks](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/assess.py:59) · [Probe](/private/tmp/i16-readiness5/probe.py)

4. **Model evidence and Part 2.6–2.7 — make every reported failure inspectable.** The layer list covers fit, flatness, angles, edges, movement and perimeter. A check can also fail on topology, winding, convexity or contact. Require markers for those failures too, including both faces of a contact pair. For a reverse-fit miss, show the point on the reference and its distance to the mesh. Test that a Rhino run displays one result mesh and that the script reads back that exact object. The acceptance comparison should use Rhino’s double-precision coordinates and the original face order, with the fixed vertices checked against the exported input. [Model evidence](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:40) · [Rhino script](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:302)

5. **Part 2.4–2.5 and Part 3.3–3.4 — bound verification and define timeout replay.** A query-point cap alone leaves the number of point–triangle pairs and exact fallbacks unbounded within a batch. The draft can also allocate a full refinement level before it checks the clock. Bound that work and put post-solve verification behind an enforceable deadline so a blocked check cannot strand the attempt. Preserve the saved grid, last completed checks and stop cause. Define how replay reconstructs the recorded `unresolved` state from a timeout. A fresh audit can finish on a different machine or system load, so report that result separately. At 3a, distinguish an auditable error with an explicit list of unavailable evidence from an unexplained missing file or metric. The latter should fail the record check. [Supervisor and command](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:274) · [Blind-run exit](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:333)

6. **Part 2.8 and Part 3.5 — say exactly which Rhino runs count.** Require the verified repair and certified obstruction to come from like-for-like held-out exports that pass their live checks. For the search-miss outcome, use a qualifying held-out run or the frozen torus fallback. Freeze the fallback’s surface, indexed grid, resolved limits and source hashes along with its invocation. Treat a different-input export as a diagnostic run and keep 3b pending if it is the only example for a required outcome. Before the live review, open the saved model and check that the whole grid and all affected features are visible across the recorded views. Increment 15’s close-ups hid hundreds of failing panels even though the underlying Rhino layers were correct. [Live acceptance](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:353) · [Increment 15 visual review](/Users/apple/Desktop/DEV/maxwell/.agents/review-log.md:6403)

### Non-blocking points

- **The milestone scope and held-out choice are sound.** The rotational paraboloid and this indexed patch were absent from P1c and Increment 15. P1c’s translation dome has unequal quadratic coefficients. The supplied-grid demo answers the first part of the designer’s question. Alternative layouts belong to milestone 3. The held-out claim remains specific to this patch and depends on keeping it out of solver tuning. [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120) · [Milestone scope](/Users/apple/Desktop/DEV/maxwell/.agents/RUN_PLAN.md:285)
- **The geometry and scale check out.** Parallel ring chords give 384 planar isosceles trapezoids. The grid has 425 vertices and 80 boundary vertices. D00 edges span `0.393–1.163 m`, `h` is `0.842516 m`, and the largest within-panel edge ratio is `1.88`. D45 raises that ratio to `3.95` and has four corners above `160°`, as allowed for an input. The quadratic profile and rational quarter-circle net are correct. The maximum sampled discrepancy was `6.65e-15 m`. [Cases](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:106)
- **The frozen labels reproduced.** Both fixture builds gave five feasible cases, three certified infeasible cases and two open W cases. All turned vertices stayed inside the patch and the boundary bits matched D00. The three loose witnesses used `0.516h`, `1.022h` and `1.507h`, below their caps. The witness fit limit is about `126.38 mm`. Matching bilinear points on each aligned panel and its patch cell gives an independent continuous bound of about `13.46 mm`. Both W cases remain open, with no certificate and no qualifying witness established. [Fixture evidence](/private/tmp/i16-readiness5/a/labels.json)
- **The open-patch method is sound in exact arithmetic.** The angular choice followed by stationary radii and endpoints gives the bounded-patch distance. The outside flag is diagnostic because an inner-ring chord can project beyond the extended patch edge while still meeting the fit limit. The two sampling cover arguments, disc topology checks and winding checks on both triangles are appropriate. Retain the exact contact fallback and test short and long edges around the adopted fractional trim. In the results, keep both peak warp and the count of warped panels. Increment 15 showed those measures can move in opposite directions. [Verifier plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:161) · [Increment 15 results](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:803)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Python checks ran from `Cobra/` with bytecode writes disabled.

| Command or check | Result |
|---|---|
| `cat`, `sed` and `rg` on the task, plans, run decisions, reviews and source | Checked draft 5 against the six review 4 requirements and the inherited verifier, solver and supervisor rules. |
| `$PY -B -m pytest -q -p no:cacheprovider --basetemp /private/tmp/i16-readiness5/pytest tests/test_increment16_verify.py tests/test_increment16_reference.py tests/test_explore.py` | **44 passed in 63.31 s.** |
| `$PY -B scripts/increment16_fixtures.py --out` for each scratch build, then `--compare` | Both builds reproduced all ten labels. The comparison reported 22 entries, no differences under its rules, and identical command-surface content. |
| `PYTHONPATH=src $PY -B /private/tmp/i16-readiness5/probe.py` | Reproduced the split-knot match, the one-sided projection failure, the raw dome normal, the surface sample discrepancy and the grid dimensions. |
| `git rev-parse --short HEAD`, `shasum -a 256` on draft 5, `git status --short` and `git diff --check -- Cobra` | HEAD was `6a0a7de`. The plan hash began `e1eaadad874a`. Repository status matched the initial snapshot and the tracked whitespace check passed. |

This was a read-only plan review. Scratch output stayed under `/private/tmp`. The canonical suite, P1c solver replay, blind solves and live Rhino acceptance remain unverified in this review.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / M2 readiness review 6

**Verdict: NOT READY.** The held-out dome and its labels check out. The plan still permits a false geometric obstruction and gives conflicting instructions for choosing the Rhino verdict after a verifier timeout. The user’s decision to proceed with the build and blind run stands. Carry any open findings into the results and state which cases they could affect.

### Status of review 5's required changes

| Review 5 requirement | Draft 6 status |
|---|---|
| 1. Preserve knot multiplicities and account for reference shift | **Closed for the dome.** Exact multiplicities are checked before comparing values. The approved net has one span in each direction, so pairing the local parameters is valid. The allowance includes control-point, weight and unit-conversion error. The torus fallback is dropped. |
| 2. Require a lower bound for definite fit misses | **Partly closed.** The dome has a numerical floor, a bounded triangle query and separate interval fields. The far-point argument supports a decision only if it supplies a conservative lower bound. The draft also reports numerical interval ends beyond that argument’s range. |
| 3. Check both sides of knots and pin normals and the fixed perimeter | **Partly closed.** Both Hessian sides, the normal convention and bitwise perimeter recovery are specified. The seam filter still admits a surface whose edges coincide when its derivatives differ across the join. |
| 4. Make every failure inspectable in Rhino | **Closed in the plan.** The layer list covers all failure types and requires reverse-fit evidence. The script must read back the single result mesh by ID and check its double-precision coordinates and face order. Live evidence remains a 3b check. |
| 5. Bound verification and define timeout replay | **Partly closed.** Draft 6 specifies a separate timed process, keeps the attempt, separates the later audit and distinguishes explained absences from missing evidence. Batch allocations can still exceed the stated limits. The timeout paragraph can also bypass the state table. |
| 6. Specify which live runs count | **Closed as an acceptance rule.** Only like-for-like held-out runs count. A search miss appears live only if the dome produces one. The plan still needs a way to load the exact frozen mesh into Rhino before the selection step. |

### Required changes

1. **Before the blind run — make the obstruction certificate safe under coordinate translation.** Both implementations subtract a centroid computed in world coordinates. I gave them an exactly planar, convex quad with `h ≈ 1.414 m` and a large offset in `z`. Both ruled it out at a cap of `1e-10h`. The independent check reported a false cap floor of `6.86 × 10⁻⁸ m`. This can put **The limits rule out a repair** on a feasible grid. Subtract one panel corner before centring. Allow for numerical error in the certificate margin and leave uncertain cases uncertified. Test the same planar quad and a genuinely warped quad before and after translation. The frozen dome cases have metre-scale coordinates and guarded margins of at least `0.00181h` on their strongest obstructing panels. [Certificate rule](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:51) · [Cobra obstruction](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/obstruction.py:19)

2. **Before the blind run — apply the full state table after a verifier timeout.** Part 2.5 sends a timeout to rule 8 or 13. A completed certificate can still require rule 5 or 9. An earlier completed output check can also establish a definite miss. Record the interrupted check as unresolved, preserve completed evidence, and apply the first applicable rule in the full table. Freeze the verifier deadline and work limits alongside the solve settings. Require replay to validate the stop record and recompute completed checks. Bound the separate audit and keep its result beside the original. Exercise a timeout after a valid certificate and after a definite output miss. [State table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:21) · [Timeout and replay](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:324)

3. **Before the blind run — enforce the fit work limits before allocation.** At `n = 1024`, one triangle produces **525,825** samples against a **524,288** point limit. The reverse query collects and flattens all candidate pairs before applying its pair limit. It also builds the full next refinement level before streaming distance queries. Tile the barycentric samples, candidate pairs and reverse cells before those allocations. Test a forced refinement and a dense candidate query. Keep the hard process timer as a backstop. This gap can turn a checkable repair or miss into an unresolved result or an error. [Fit work limits](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:204) · [Batch code](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:291)

4. **Before counting a live run — supply a bit-exact Rhino input path.** The D00 preview differed from the frozen OBJ at **all 425 vertices**, with a maximum difference of `5.91 × 10⁻⁷ m`. It is a display mesh. Open or copy the frozen surface in a document with the correct units, and build the selectable quad mesh from the frozen OBJ using Rhino’s double-precision vertices. Read the mesh back by ID and check its bits and face order before launching the command. Rehearse this path with a non-held-out surface, including a `−0.0` coordinate. Clarify that a whole-model view is required per layer and close-ups can show only the relevant features. Until those checks and the qualifying live runs are recorded, 3b stays pending. [Rhino script](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:331) · [Live acceptance](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:375)

### Non-blocking points

- **The dome is genuinely held out.** P1c’s translation dome has unequal quadratic coefficients. Increment 15 used a torus. The rational quarter-turn net and quadratic profile reproduce the new dome. The largest vertical discrepancy in my 41 × 41 sample was `8.88 × 10⁻¹⁵ m`. Parallel ring chords give 384 flat trapezoids. D00 has 425 vertices, 80 on the boundary, edge lengths of `0.393–1.163 m`, `h = 0.842516 m` and a largest within-panel edge ratio of `1.88`. [Dome plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:106) · [P1c surfaces](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/test_surfaces.py:120)

- **The frozen labels reproduced.** Both fixture builds gave five feasible, three certified infeasible and two open cases. All five layouts preserve the perimeter bits. The loose witnesses use `0.516h`, `1.022h` and `1.507h`, below their caps. Matching bilinear points on each D00 panel to the corresponding analytic patch gives a continuous two-way fit bound of `13.45 mm`, against about `126.38 mm` allowed. W stays open at both caps. A missed loose witness measures repair-search performance. It does not settle W. [Frozen labels](/private/tmp/i16-readiness6.BdpbhT/a/labels.json)

- **Disclose the fit interval’s far-point limit.** The bounded angle and radius minimisation and both sampling covers are sound in exact arithmetic. The outside-patch flag belongs in diagnostics, since an inner-ring chord can trigger it while meeting fit. At `(0, 0, 10¹⁶ m)`, the measured distance rounded `0.80 m` above the high-precision distance. Subtracting the stated allowance can leave a false lower endpoint. This probe is far beyond the dome run’s fit limit and does not change its pass/fail decision. For distant queries, use an outward-rounded enclosure or report a conservative distance floor that establishes the miss. For reverse fit, build the upper bound from a confirmed feasible triangle point and retain that point for the Rhino marker. [Fit method](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:168) · [Probe](/private/tmp/i16-readiness6.BdpbhT/probe.py)

- **Disclose the projection limits beside the blind results.** A valid reloaded cubic Bézier extrusion was `IsClosed(0)` in rhino3dm, yet passed Cobra’s seam filter because its end derivatives differed. A flat unit patch also projected successfully with a unit parameter domain and failed when one domain was stretched to `10⁷`. Neither case affects admission of the frozen dome. Before claiming support for other surfaces, reject closure independently of tangent agreement, normalise the projection domains or scale the Hessian test, and add both regressions. Keep the command-level tests for flipped Breps, both grid windings, fixed and free perimeters, and metre, millimetre and centimetre inputs. [Projection plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:245) · [Probe](/private/tmp/i16-readiness6.BdpbhT/probe.py)

- **Keep the Increment 15 distinctions in the results.** The disc and both-triangle winding checks are appropriate. For a contact failure, retain the offending crossing or trimmed closest pair from the check. An ordinary nearest point on the shared edge cannot explain the failure. Report peak normalised warp and warped-panel count, sampled fit and interval ends, and which timer fired and where the retained mesh came from. Draft 6 already specifies the A7 deadline and publication regressions. A complete 3a record can include a feasible miss, an auditable error or an open case. The live milestone still needs the verified repair and the certified obstruction. [Increment 15 known limits](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_15_ROTATED_TORUS.md:714) · [Live exit criteria](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:370)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. I used scratch files under `/private/tmp` and made no repository edits. I did not run Cobra on the held-out dome or launch Rhino.

| Command or check | Result |
|---|---|
| `cat`, `sed`, `rg` and `git status --short` | Read draft 6, the milestone decisions, earlier reviews and the relevant source. The worktree changed during the review. |
| `$PY -B scripts/increment16_fixtures.py --out` twice, then `--compare` | **22 entries matched** under the fixture comparison rules. The command surface matched by content. All ten labels reproduced. |
| `$PY -B -m pytest -q -p no:cacheprovider` on the verifier, reference and explore tests | **45 passed in 64.10 s.** |
| `PYTHONPATH=src:scripts $PY -B` on the scratch probe and geometry scripts | Reproduced the false certificate, seam acceptance, parameter-scale failure and far-distance rounding. Confirmed the dome geometry, fixed perimeter and preview precision gap. |
| `$PY -B -m pytest -q -p no:cacheprovider` on `tests/` | **298 passed, 1 failed before I stopped the run.** The P5a replay detected that `constrained.py` differed from its saved source. A direct `increment12_p5a.py --verify` reproduced that mismatch. The full suite still needs a clean run against stable sources. |
| `git diff --check -- Cobra` | Passed. |

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / checkpoints 1 and 2 review

**Checkpoint 1 — FAIL.** Two fresh builds reproduced all ten labels and passed the input rule on all five layouts. The targeted tests passed. The verifier still exceeds its stated work limits on forced refinement, and the canonical suite result was unavailable at review close.

**Checkpoint 2 — FAIL.** The cylinder rehearsal reproduced the result OBJ byte for byte, with all fixed vertices unchanged. All three saved P1c replay cases matched their original seed and final OBJs. The 13-rule table follows the plan when it receives a valid record. The timing and replay code can supply or accept records that do not support the reported outcome.

### Must fix before the blind run

1. **Enforce the check deadline before accepting its verdict.** The child timer allows 605 seconds and the parent accepts a finished record without checking the 600-second deadline. A synthetic 604-second `pass` was accepted. An unexpected `SIGKILL` was also labelled a timeout. When fit runs out of time after a definite geometry miss, the report can list fit itself as a definite miss, and replay treats the record as a completed check. Record the actual start, completion and stop cause. Keep only parts completed by the deadline, distinguish unresolved fit from a failed limit, and use the same partial-record rules in replay. This could affect all ten cases, especially a loose or W case near the fit limit. [Command supervisor](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/cobra_assess.py:367) · [Verifier verdict](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:819)

2. **Use both deadlines to accept a solve publication.** The completion test checks the solve timer but omits the launch watchdog. A publication interrupted before its marker can also leave `result.obj` in the normal result path when no checkpoint exists. My probe reproduced “nothing kept” alongside that file. Compare the completion marker with both deadlines and move every ineligible publication out of the normal result path. Keep checkpoint recovery bounded and write an error report if recovery fails. This could affect any slow or interrupted attempt, especially the twisted and W cases. The existing A7 test for an early crash before the marker passed. [Solve completion and recovery](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/cobra_assess.py:265)

3. **Make `--verify` compare the recomputed evidence with the sealed outcome.** A synthetic bundle passed verification with **Verified repair** as its display text, rule 8 in its report, and **error** in its ledger. The verifier recomputes the certificate face list, surface identity and some check fields. It still decides the state from the recorded check, drops the recomputed state text, and leaves attempt status and several sealed metrics unchecked. Bind the staged inputs and resolved limits to the frozen plan. Reconstruct the stop and check records from the saved evidence, then compare the complete sealed row, including state text, status, certificate and metrics. Check witness hashes at seal as well. This could falsely validate the record for any of the ten cases. [Seal](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:181) · [Replay](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:220)

4. **Bound the refinement allocations themselves.** The forward path generates all 525,825 barycentric weights at the deepest level before tiling the queries. The reverse path batches queries but retains and concatenates the whole next level. With an 18-point budget, my forced refinement kept every query batch within budget and still assembled 64-cell arrays. One dense query can also exceed the pair cap by itself. Generate weights and visit child cells in bounded chunks, check the clock before allocating them, and split a single oversized candidate list. The full-size pair exception cannot occur with the frozen 768 triangles. The refinement allocation can still turn a near-limit check into an unresolved result or an error. [Candidate pairs and forward fit](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:291) · [Reverse fit](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:414)

5. **Make the labels and witnesses unreadable to case processes.** Freeze reads the manifest, `cases.json` and the selected inputs. The current command has no code path that reads label or witness contents. The processes nevertheless inherit the same account’s file access, and the frozen plan gives the fixture location. Run cases with access to the staged inputs, code and runtime only, or hold the label and witness files somewhere the case account cannot read until all ten attempts finish. This affects the blind claim for the whole batch. [Freeze](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:60) · [Case launch](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:110)

### Disclose beside the results

- **Fixture geometry and labels reproduced.** Five cases were feasible, three were certified infeasible, and both W cases remained open. The tight cases had 4, 3 and 2 obstructing panels. Their strongest margins ranged from `0.00181h` to `0.00466h`. An independent interpolation bound gives **13.45 mm** for both directions of the aligned fit, against about **126 mm** allowed. The bounded distance calculation, both sampling covers, reference-shift allowance, disc topology, two-triangle winding, contact checks and bitwise perimeter comparisons support the frozen labels. The reported far-point fit interval still has the numerical limit described in readiness review 6. [Fixture evidence](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment16_fixtures_20261127a/labels.json)
- **Two verifier edge cases sit outside the frozen path.** A changed face order returned a topology failure without `verdict="fail"`, sending a constructed repair claim to rule 8 instead of rule 7. The normal exporter writes the original face order. The standalone verifier also bypasses positive, finite validation for a cap passed directly. The supervised command validates the frozen caps. [Output check](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:785) · [Standalone verifier](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_verify.py:850)
- **The supplied-surface command still has limits outside this dome.** Cobra’s own certificate falsely flagged an extremely slender, exactly planar test quad. The independent SVD certificate rejected the obstruction. The seam filter also requires matching end derivatives, so a closed surface with different end tangents can get through. The solver’s metre conversion and fixed-bit restoration passed the targeted tests. [Cobra certificate](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/obstruction.py:19) · [Seam filter](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/explore/reference.py:345)
- **Live Rhino remains pending.** The plain Python tests passed. Live acceptance still needs to establish the frozen surface and mesh round trip. The display also lacks the specified reverse-fit line and nearest contact points. The W summary currently groups unverified repair and obstruction claims under “open case: no repair found,” so keep the exact state and rule alongside that summary. [Rhino import](/Users/apple/Desktop/DEV/maxwell/Cobra/rhino/cobra_assess_rhino.py:166) · [Display](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/cobra_assess.py:459) · [Classification](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:150)

### Commands and results

`$PY` was `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. Commands ran from `Cobra/` unless noted.

| Command or check | Result |
|---|---|
| `$PY -m pytest -c <scratch>/pytest.ini --rootdir . --confcutdir . -p no:cacheprovider --basetemp <scratch>/pytest-work tests/test_increment16_*.py tests/test_explore.py` | **88 passed in 261.60 s.** I stopped the first launch after finding it used the system temporary directory, then restarted with temp paths under `/private/tmp`. |
| `$PY -B scripts/increment16_fixtures.py --out …` twice, then `--compare` on the fresh and saved builds | All ten labels reproduced. Each comparison inventoried 23 entries. Deterministic files and command-surface content agreed under the comparison rules. |
| `shasum -a 256` and per-file hash checks | Both saved fixture manifests matched all 23 listed files. The first manifest matched the hash in the plan. |
| `$PY -B scripts/cobra_assess.py …` on the non-held-out cylinder, then `cmp` | Rule 8, 30 kept steps, 24.47 s of solve time, fixed bits unchanged. Result OBJ byte-identical. |
| `$PY -B` on the scratch probes | Reproduced the timeout, late publication, replay, topology and allocation findings. Compared all six saved P1c OBJs byte for byte. [Replay and geometry probe](/private/tmp/i16-codex.s51GZb/probe.py) · [Timing probe](/private/tmp/i16-codex.s51GZb/stop_probe.py) · [Work limit probe](/private/tmp/i16-codex.s51GZb/work_probe.py) |
| `git diff --check -- Cobra` from the repository root | Passed. |
| Canonical suite | Left to the implementer as permitted. The suite log was empty at review close. |

I made no repository edits and ran no held-out Cobra solves.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._


## 2026-11-27 — Increment 16 / checkpoint 3a review (blind run)

**Verdict: PASS.** All ten planned cases have one recorded attempt and complete evidence. Every solve and check finished within its deadline. The official replay exited `0` with no errors or warnings. The saved evidence supports five verified repairs, three certified obstructions, and two open cases where the search found no qualifying repair. No finding changes a held-out verdict. Checkpoint 3b remains pending on live Rhino access. [Sealed results](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment16_dome_20261127a/results.json)

### Must fix

1. None. The run has no unexplained missing evidence, errors, or contradictions.

### Disclose beside the results

1. **The answer files were separated by placement.** The runner moved the labels and witnesses during the attempts and checked their hashes after restoring them. The case processes shared the runner’s account and permissions. I found no command path that reads the answers. [Plan](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:474)
2. **The exact grids are the saved OBJs.** All 80 perimeter vertices in every result OBJ match the frozen input bit for bit, and the indexed faces are unchanged. The `.3dm` display meshes round coordinates. The largest difference from the exact result was `0.721 µm`. The live Rhino round trip is a separate check. [Display writer](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/cobra_assess.py:534)
3. **Keep the limits found in the earlier reviews.** Cobra’s own certificate can flag an extremely slender planar quad. The seam filter can admit a closed surface with mismatched end derivatives. A large change in parameter scale can make projection fail, and the dome fit interval can give an unreliable lower end at extreme distances. These examples fall outside the frozen inputs. The contact report records affected face pairs and a distance summary. It does not save the contact-point coordinates, as the results text currently implies. No held-out output failed the contact check. [Readiness review](/Users/apple/Desktop/DEV/maxwell/.agents/review-log.md:6774) · [Contact record](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment15_verify.py:740)
4. **Describe what replay compares.** It recomputes the geometry checks, certificate, reference match and state, and compares the fields in the sealed rows. It checks selected report and ledger fields. My separate audit compared the saved check sections with the reports and checked the recorded command arguments, limits, hashes and completion markers. [Replay code](/Users/apple/Desktop/DEV/maxwell/Cobra/scripts/increment16_dome.py:338)

### Corrections to the plan’s results text

1. **Correct the kept-step counts.** D15_tight, D30_tight and D45_tight kept **12, 6 and 12** steps. W_c02 and W_c25 kept **8 and 14**. The reported iteration counts of 13, 7, 13, 9 and 15 include the final rejected iteration. The converged counts are correct. All ten results were published by the case process. The five repairs match the best qualifying grid saved in the checkpoints, including the unchanged D00 seed. The other five match the last kept grid. [Results table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:517) · [Solver return](/Users/apple/Desktop/DEV/maxwell/Cobra/src/facade_copilot/planarize/constrained.py:729)
2. **Correct the timing and rounding.** The two D00 solves took **16.07 s** and **15.39 s**, respectively. D15_loose moved **0.14346h** at most. D30_tight’s peak warp was **5.949 × 10⁻³**. The `4–6 s` check summary is accurate for rounded process wall time (`3.931–6.008 s`). The geometry checks themselves took `3.198–5.234 s`. [Results table](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:517)
3. **Describe the tight and W results using the measured maxima.** The tight-case maximum moves were `0.003499790h`, `0.007996044h` and `0.013499437h`, each just below its cap. The tight results had **303, 282 and 284** warped panels. D45_tight also exceeded the angle limit on faces **181, 202, 218 and 247**. W_c25’s maximum move was `0.249997625h`, just below its `0.25h` cap. Both W grids still had 384 warped panels. [Interpretation](/Users/apple/Desktop/DEV/maxwell/Cobra/INCREMENT_16_SUPPLIED_GRID_DEMO.md:540)
4. **Show both fit endpoints.** D45_loose had the largest measured sample. D15_loose had the upper endpoint closest to `0.15h`. Each saved upper endpoint is below the limit. The separate fit calculation also cleared the limit on all five repairs, with a largest upper bound of **118.1 mm** against **126.4 mm** allowed. [Sealed fit values](/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment16_dome_20261127a/results.json)

All fit values below are multiples of `h`.

| Case | Largest measured | Lower end | Upper end |
|---|---:|---:|---:|
| D00_c02, D00_c25 | 0.01152192033 | 0.01152191933 | 0.14984678396 |
| D15_tight | 0.01628150828 | 0.01628150728 | 0.14999789613 |
| D15_loose | 0.04121332353 | 0.04121332253 | 0.14999893825 |
| D30_tight | 0.02657987682 | 0.02657987581 | 0.14997018636 |
| D30_loose | 0.07427090132 | 0.07427090032 | 0.14999364320 |
| D45_tight | 0.04074440931 | 0.04074440831 | 0.14999747100 |
| D45_loose | 0.11202285899 | 0.11202285798 | 0.14999405608 |
| W_c02 | 0.02043472825 | 0.02043472725 | 0.14999897909 |
| W_c25 | 0.07257487235 | 0.07257487135 | 0.14997348568 |

### Commands and results

`$PY` is `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`. `$RUN` is `/Users/apple/Desktop/DEV/maxwell/Cobra/runs/increment16_dome_20261127a`.

| Command | Result |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1 "$PY" scripts/increment16_dome.py --verify "$RUN"` from `Cobra/` | Exit `0`. `ok: true`, no errors, no warnings. |
| `"$PY" -B /private/tmp/maxwell_i16_cp3a_audit.py` | Exit `0`. Checked the ten attempts, saved files, and perimeter bits. Recomputed peak warp, warped-panel counts and movement. Independently reproduced the fit passes and all obstruction faces and cap gaps. The certified faces were D15_tight **181, 186, 202, 218**, D30_tight **186, 202, 218**, and D45_tight **202, 218**. [Audit script](/private/tmp/maxwell_i16_cp3a_audit.py) · [Audit output](/private/tmp/maxwell_i16_cp3a_audit.log) |
| `cat`, `sed`, `rg`, `jq`, `shasum -a 256`, `git status --short`, `git diff --check -- Cobra` | Reviewed the plan, prior findings, source and records. The plan and fixture manifest hashes matched. The tracked Cobra whitespace check passed. |

No repository files were edited and no blind cases were rerun.

_Appended verbatim by Claude (maxwell-cai) from `codex exec -o`; Codex cannot write to `.agents/` from its sandbox._
