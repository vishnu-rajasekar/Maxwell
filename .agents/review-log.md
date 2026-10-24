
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
