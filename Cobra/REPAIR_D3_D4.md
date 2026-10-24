# Repair D3 + D4 — winding guard and unassessed deviation gates

**Specified 2026-10-24, before implementation. Class B. Precedes Increment 09.**
User decision recorded in [HANDOFF.md](HANDOFF.md) §8. Stop for Codex review
after this repair; do not start Increment 09 automatically.

## D3 — reversed winding disables the solver's validity guard

**Defect.** `solve_hybrid` (`planarize/tang_hybrid.py`) builds the validity
reference `Nref` from best-fit face normals signed to the *surface* normal.
`shape_state` (`planarity.py`) tests convexity as the sign of each corner turn
against `Nref`, i.e. it tests *winding*. A seed wound against the surface
normal therefore reports every panel invalid, the monotone line search
compares against `bad_now = nF`, and every step is accepted: the guard is
silently off.

**Repair.** Orient the validity reference to the seed's own winding by a
majority vote of face winding (Newell normal) against the surface normal.
If the majority disagrees, flip `Nref` for the validity test only. The
unknowns `N`, the hard rows and the returned geometry semantics are unchanged.
Faces whose winding disagrees with the majority stay invalid (a genuine fold
remains detectable). Report the outcome on `HybridResult`.

**Exit criteria.**

1. *Guard invariant, both windings.* On a valid seed, every iterate recorded
   in `history` is valid, for the face list as given and for every face
   reversed. Fails on the pre-repair solver for the reversed case.
2. *Guard bites when reversed.* A constructed case where the forward solve
   must backtrack or stop on validity gives the same termination class and
   the same final geometry (to 1e-9) with every face reversed.
3. *No change for correctly wound input.* For a seed wound with the surface
   normal the solver output is bit-identical to the pre-repair solver
   (checked on the existing C2 hyperboloid control and the constructed case).
4. *Reporting.* `HybridResult` records whether the validity reference was
   flipped and how many seed faces disagree with the majority winding.
5. *Mixed winding stays visible.* A seed with one face reversed against the
   others is not reported as all valid at the seed.

## D4 — "not_assessed" deviation gates still allow FEASIBLE / RECOMMENDED

**Defect.** `workflow/evaluate.py::feasibility` marks the surface and boundary
deviation gates `not_assessed` when no limit is supplied, then computes
`feasible = all(v != "fail")`, so an unassessed deviation counts as a pass.
No frontend (CLI demo, Hops, Rhino) currently supplies these limits, so every
recommendation the tool has produced was made with deviation unchecked; the
user test recommended a flattened roof 4.3 m off the design.

**Repair.** An unassessed *deviation* gate blocks feasibility and therefore
recommendation. It is listed separately from failed gates (`unassessed`), so
a reader can tell "measured and failed" from "not measured". The structural
limit keeps its existing, separate semantics: without a deflection limit it is
reported and `structural_feasibility_claimed` is False, but it does not block
geometric feasibility (ROADMAP: geometry acceptance and engineering assessment
are separate statuses). No default deviation limit is invented; choosing one
is a project decision.

When nothing is feasible only because deviation limits were not declared, the
run outcome says so (`limits_not_declared`) instead of the generic
`no_feasible_candidate`, and every label (export, Hops, Rhino, CLI) names the
unassessed gates.

**Exit criteria.**

6. `feasibility` with no surface or boundary limit returns `feasible=False`
   and lists the gate(s) in `unassessed`, not in `failures`.
7. With both deviation limits supplied and met, the verdict is as before
   (feasible). Supplied-and-exceeded remains a `fail`.
8. An absent structural limit still does not block feasibility and is still
   not claimed (existing test unchanged).
9. End to end: the demo workflow without deviation limits recommends nothing,
   reports outcome `limits_not_declared`, and labels name the unassessed gates;
   with generous declared limits the same inputs produce a recommendation.
10. *Historical verdicts unchanged.* No file under `runs/` is rewritten. Old
    `result.json` files are not re-scored.

**Correction to an existing test.** `test_gates_require_every_criterion`
asserts `_gate()["feasible"]` with no deviation limit — it encodes D4. It is
changed to supply the limit; this is the defect correction, not a tolerance
change, and is listed in the review return.

## Both

11. Canonical suite passes with the absolute interpreter.
12. No dependency, network, commit, Rhino bake or new roof solve.

## Out of scope

D1/D2 (Increment 09 / P1), exposing deviation limits as frontend inputs
(needs a UI/contract decision), D5–D8.

---

## Implementation return — 2026-10-24 (Claude; self-check, not independent review)

**Changed files.**
- `src/facade_copilot/planarize/tang_hybrid.py`: majority-winding validity
  reference; `HybridResult.winding_flipped`, `.winding_disagreeing`.
- `src/facade_copilot/workflow/evaluate.py`: `unassessed`, `DEVIATION_GATES`,
  `blocking_text`; undeclared deviation limits block feasibility.
- `src/facade_copilot/workflow/run.py`: outcome `limits_not_declared`
  (`outcome_of`, `OUTCOME_TEXT`), a note when limits are missing, `unassessed`
  and `blocking` in candidate summaries.
- `src/facade_copilot/workflow/studies.py`: `GATE_SEMANTICS = 2` is hashed into
  the study signature. Reason: `export_study` reuses an on-disk bundle whose
  signature matches, so without this a pre-repair bundle (with its old
  RECOMMENDED label) would be served for the same inputs. Old bundles are not
  touched; new runs get new study IDs. This addition was not in the criteria
  above — flagged for the reviewer.
- Labels: `workflow/export.py`, `hops/component.py`, `rhino/cobra_rhino.py`,
  `scripts/run_demo.py` name undeclared gates.
- Tests: `tests/test_tang_hybrid.py` (+6), `tests/test_workflow.py` (+6;
  `_gate` now declares generous deviation limits by default and
  `test_workflow_recommends_only_feasible` declares them — the two corrections
  of tests that encoded D4).

**Results.**

| Check | Result |
|---|---|
| Canonical suite (absolute interpreter, from `Cobra/`) | 267 passed (was 255) |
| New D3 tests on pre-repair solver (worktree at `4269ff9`) | 6 fail (reversed cases: every iterate invalid, `max_iters`) |
| New D4 tests on pre-repair code | 6 fail |
| Criterion 3, bit-identity vs `4269ff9` | forward fixture (51°, 30°) and C2 hyperboloid control: identical `V`, termination, iterations, validity history |
| Reversed fixture, 51° | pre: `max_iters`, 60 its, all iterates invalid; post: `blocked by validity`, 14 its, equal to forward within 1e-9 |
| `runs/` | no file modified |
| Rhino/Hops/CLI label edits | compile-checked; Hops covered by `test_hops_adapter.py`; Rhino not exercised in Rhino |

Comparison script (scratch, not checked in): runs the D3 fixtures and the C2
control against a solver root and pickles `V`, termination, iterations and
validity history; run once on a `git worktree` of `4269ff9` and once on the
working tree.

**Behaviour change users will see.** With the demo preset (no deviation
limits), CLI/Hops/Rhino no longer recommend anything: outcome
`limits_not_declared`. Declaring `deviation.max_surface_mm` and
`deviation.max_boundary_mm` in settings restores recommendations. No default
value was chosen; that is a project decision.

**Not done.** No roof solve, no Rhino run, no commit. D1/D2 untouched.

---

## Repair round 1 — criterion 9 (2026-10-24; Claude; self-check, not independent review)

Answers the Codex P2 finding of the HEAD-based re-review in
`.agents/review-log.md` ("criterion 9 remains unmet"). Criteria unchanged.

**Changed files.**
- `src/facade_copilot/workflow/export.py` (`_status_label`): the best partial
  is labelled `best partial (not feasible: <blocking_text>)`, so failed gates
  and undeclared limits are named the same way as for other infeasible
  candidates. The label feeds the viewer `status`, its `status` display row
  and the `.3dm` layer name.
- `tests/test_workflow.py`: removed the `or c.candidate_id == res.best_partial`
  exemption in `test_workflow_without_deviation_limits_recommends_nothing`;
  added `test_best_partial_viewer_label_names_undeclared_limits` (both limits
  missing; only the boundary limit missing), which checks the actual
  `_viewer_payload` JSON (`status` and the `status` display row) of the best
  partial, and that a declared limit is not named.

No change to solver, gates, outcomes, `runs/` or other label sites (Hops,
Rhino and CLI already use `blocking` and have no best-partial label).

**Results.**

| Check | Result |
|---|---|
| The 3 affected tests on the unfixed label (tests edited first) | 3 failed |
| Same tests after the fix | 3 passed |
| `.review-test-command` from the Maxwell root | 269 passed in 53.30 s (was 267; +2 parametrized cases) |
| `git diff --check` | clean |
| Viewer payload, both limits missing | best partial `baseline`: `best partial (not feasible: surface_deviation (no limit declared), boundary_deviation (no limit declared))`; others `not feasible: ...` same gates |
| Viewer payload, boundary limit missing only | `best partial (not feasible: boundary_deviation (no limit declared))` |
| Viewer payload, failed gate and both limits missing (`max_flatness_mm=1e-9`) | `best partial (not feasible: fabrication, surface_deviation (no limit declared), boundary_deviation (no limit declared))`; outcome `no_feasible_candidate` |
| Both limits declared (1e9) | `baseline` RECOMMENDED, others `feasible` (unchanged) |

**Open risk, not fixed (pre-existing, outside this criterion's repair).**
`bake_3dm` cuts layer names at 120 characters (`label[:120]`). With both
limits missing the best-partial layer is 132 characters: both gate names
survive and only the panel count is cut. With a failed gate as well, the
label exceeds 120 before the end of the second gate's explanation. The same
cut already applied to `not feasible: ...` layers. Not exercised in Rhino
(no baking in scope); for the reviewer or a later task.

**Not done.** No roof solve, no Rhino bake, no commit, no Increment 09.

---

## Repair round 2 — criterion 9, persisted .3dm labels (2026-10-24; Claude; self-check, not independent review)

Answers the round-1 Codex finding in `.agents/review-log.md`: with fabrication
and deflection failures plus both limits missing, `bake_3dm` cut the 163-char
best-partial layer name at 120 and lost `boundary_deviation`. Criteria
unchanged. This is the second and last bounded repair round.

**Cause and fix.** `bake_3dm` named each candidate layer `label[:120]`. The cut
has no recorded reason, and rhino3dm 8.32.0 writes and reads back a 325-char
layer name unchanged (checked). The candidate layer is now named with the full
label, which persists candidate identity, every failed gate and every
undeclared limit. The Rhino plugin (`rhino/cobra_rhino.py`) builds its layers
from fixed contract paths, not from these labels, so it is unaffected. The
round-1 viewer fix is unchanged.

**Changed files.**
- `src/facade_copilot/workflow/export.py` (`bake_3dm`): `layer(label[:120], …)`
  → `layer(label, …)`, with a one-line comment.
- `tests/test_workflow.py`: `test_baked_3dm_layer_names_keep_identity_and_every_gate`,
  3 cases — both limits missing; only the boundary limit missing; both missing
  with `fabrication` and `structural_limits` failing (Codex's reproduction
  inputs). Each bakes a real `.3dm` to `tmp_path`, reads it back with
  `rhino3dm.File3dm.Read`, and checks every candidate's persisted layer: one
  layer per candidate, starts with the candidate id and `best partial (not
  feasible: ` or `not feasible: `, names every failed gate and every
  `<gate> (no limit declared)`, and still ends with the panel count.

**Results.**

| Check | Result |
|---|---|
| New tests on the 120-char cut (tests written first) | 2 failed (both-missing, mixed); one-missing passed (93 chars, under the cut) |
| Same tests after the fix, with round-1 tests | 6 passed |
| `.review-test-command` from the Maxwell root | **272 passed** in 54.00 s (was 269) |
| `git diff --check` | clean |
| Persisted best-partial layer, mixed case (163 chars) | `baseline \| best partial (not feasible: fabrication, structural_limits, surface_deviation (no limit declared), boundary_deviation (no limit declared)) \| 0/25 panels` |
| Persisted best-partial layer, both missing (132) | `baseline \| best partial (not feasible: surface_deviation (no limit declared), boundary_deviation (no limit declared)) \| 25/25 panels` |
| Persisted best-partial layer, boundary missing (93) | `baseline \| best partial (not feasible: boundary_deviation (no limit declared)) \| 25/25 panels` |

Every other candidate's persisted layer was also printed and checked in all
three cases (12 layers, 82–163 chars, none cut).

**Not checked.** Opening the file in interactive Rhino (no baking in scope);
layer names this long show in full in the file, but the layer panel may
display them clipped.

**Not done.** No solver, gate, outcome or `runs/` change; no roof solve, no
Rhino session, no commit, no Increment 09.
