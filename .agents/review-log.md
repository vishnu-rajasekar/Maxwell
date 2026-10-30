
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
