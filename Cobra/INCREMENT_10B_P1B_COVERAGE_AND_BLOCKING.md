# Increment 10b — P1b: hold the whole patch in place, and stop stalling

**Specification, revised 2026-10-25 after readiness reviews 1 and 2 (`.agents/review-log.md`).
Class B.** Builds on the passed P1 solver. Everything above "Results" was frozen
before the first run.

## Why

P1's **plain** roof patch with the outline held passed every original gate
(the circular one did not), but only its roof-edge side and its four corners
were held: its other three sides
could move, and it slid along the roof (56% covered, largest gap 8.1 m). The
other P1 roof setups ended "no acceptable step". P1b tests two changes,
separately and together:

- **(a)** every side of the patch held on its own fixed boundary curve, with
  coverage, order and curve-distance gates;
- **(b)** a blocking-limit rule in the step.

**Deferred to P5:** the gradual tightening for seeds far outside the limits
(draft change (c)). The review showed it needs a row-identity design for
limits whose rows appear and disappear between steps, and the seeds it was
for (remeshes) are what P5 replaces. It is not part of P1b.

## (a) Every side held on its own fixed curve

**Sides**, on idx = arange(ni·nj).reshape(ni, nj) of the 13 × 8 patch (cells
i 10–22, j 0–7), each traversed in increasing index order:

| Side | Vertices | Curve |
|---|---|---|
| S0 (roof edge) | idx[:, 0] | the roof's own v = 0 edge curve, through the P1 projector `roof_projectors(R)[1]` (unchanged from P1) |
| S1 | idx[0, :] | the seed polyline below |
| S2 | idx[-1, :] | the seed polyline below |
| S3 | idx[:, -1] | the seed polyline below |

**Seed polylines (S1–S3).** Built once, from the immutable seed, never from
the moving candidate: each seed edge along the side is split into 8 equal
parts by linear interpolation of its two seed vertices in 3D (endpoints
included once), and each point is moved to its nearest point on the original
reference with `NurbsReference.closest_uv` followed by evaluation at that
(u, v) (deterministic Newton from the same start). Zero-length segments are
removed. The polylines are saved in the evidence folder.

**Locked and sliding.** The four patch corners idx[0, 0], idx[-1, 0],
idx[0, -1], idx[-1, -1] are locked at their seed coordinates (as in P1's
"outline held"; two of them are on the roof edge). Every other vertex of a
side slides on that side's curve, through P1's exact outline rows. Locked
vertices are removed from the sliding set once, and their distance to their
curves is reported (P1 already reports this for S0).

**Fixed assignment.** The sliding vertices are passed to the solver as one
list (S0's, then S1's, S2's, S3's, each in traversal order, corners removed).
The projector receives their coordinates in that order and projects each one
onto **its own side's curve**, by position in the list, never onto a nearer
side. Nearest point on a polyline: the exact closest point on each segment;
the segment with the smallest distance wins; equal distances go to the lower
segment index; the tangent is that segment's direction. Test: a vertex placed
nearer to another side's curve is still projected onto its own.

**Order gate.** After export, each side's vertices (corners included) are
given their position along their own curve: arc length in metres along the
seed polyline for S1–S3 (nearest point, same rule); for S0, the roof u of the
inherited Newton projection, converted to arc length in metres along the v = 0
edge. Positions must strictly increase in traversal order by more than
1e-6 m. A reversal or coincidence fails the gate. Test: a constructed swap
fails it. (The P0 crossing check does not detect order reversals: it skips
face pairs sharing a vertex and coplanar overlaps.)

**Curve-distance gate.** After export, every sliding vertex is within 1 mm
of its own curve (the P0 contract's outline tolerance), measured
independently by the nearest-point rule above (S0: to the roof edge curve,
through the same Newton projection P1 uses, an inherited estimate, not a
certified global nearest point). This check matters most at the ends of a
side, where P1's two outline rows do not restrain motion along the curve.

**Coverage gate.** The P0 coverage rule (normal-line hit within reach, 60°
tilt, area weighting, nested sampling, reported refinement change), against
the P1 region (the seed footprint, 4 subdivisions per seed edge, unchanged; the
8-part side curves do not replace it), at the final sampling step
h = median seed edge / 8: covered fraction ≥ 0.99 and largest gap ≤ 0.25 m,
units and h stored; and no crossing faces by the limited P0 check.

## (b) The blocking-limit rule

Enabled by `ConstrainedConfig.blocking_limit = True` (default False: P1's
behaviour, bit-identical).

1. The step's QP is solved as in P1. **W_used** is the sorted working set of
   the last actual linear solve, captured before any later add or release: a
   limit added on the final round (after that solve) is not in W_used; a limit
   released on the final round (that solve used it) is in W_used. The
   post-update list P1 returns for the next step (the carry list) is kept
   separately, and the step records the pending additions and pending
   removals. G·dx uses the same scaled rows, Jacobian and locked-coordinate
   elimination as that solve.
2. With the current targets and bounds (held fixed through the halving), the
   candidates are the limits with g ≥ +limit_slack (clearly away from their
   bound), not in W_used, and with G_i·dx < 0. Each has the blocking fraction
   t_i = (g_i + 0.5·limit_slack) / (−G_i·dx), which is positive by
   construction (limits within ±limit_slack of their bound and outside W_used
   were released or never active; the nonlinear check below still protects
   them).
3. No candidate, or min t_i ≥ 1: the halving starts at t = 1 (P1). Otherwise
   it starts at t₀ = min t_i; ties go to the lower row index.
4. The halving and the acceptance test are P1's, unchanged: at most 12
   halvings, normals renormalised, every limit holding at the start checked
   one by one with its nonlinear row (≥ −limit_slack), merit not increased.
5. If t₀ < 1 and the step is accepted (at t₀ or shorter), the limit that set
   t₀ is unioned into the carry list, so the next step's working set starts
   with it if it is then within 0.05 of its bound (P1's rule for carried
   limits). A rejected step carries nothing new. The blocker can be released
   later by P1's multiplier rule; it is not pinned forever.
6. Each step records whether a blocker set t₀, its row and t₀.

**Regression (frozen as tests before the comparison).** P1's fixture 2
exactly as in `tests/test_constrained_solver.py` (cylinder(), CFG2, the four
locked corners, `line_proj`, `check2`), changing only `max_active_rounds` and
`blocking_limit`:

| max_active_rounds | blocking off (P1) | blocking on |
|---|---|---|
| 1 | must end "no acceptable step", not qualifying | must converge and pass check2 (flatness ≤ 1e-10, departure ≤ 0.03 m, outline ≤ 1e-9 m, edges 0.5–1.5 m, valid), with at least one recorded blocking event |
| 2 | same | same |
| 50 (default) | converges | no blocking event, and bit-identical geometry to blocking off |

The 5-round case is not part of the regression: with this revised rule it
stops "no acceptable step" at step 31 where P1 converges (Codex's
reproduction, readiness review 2); the rule's benefit is not monotonic in the
round cap, and that is reported, not hidden. Fixture 1 and the determinism and
winding checks still pass with the rule on.

**Edge-case tests (also frozen before the comparison):**

- a final-round addition and a final-round release, asserting W_used, the
  pending additions and removals, and the next step's carry list separately;
- a holding row inside the slack band below its bound (g = −0.75e-6) is not
  a blocker candidate but is still protected by the nonlinear held-row
  check; a row exactly at g = +limit_slack is a candidate; an empty candidate
  set starts the halving at 1; two tied blockers resolve to the lower row
  index;
- after an accepted step the blocker is in the carry list, including when the
  halving accepts a step shorter than t₀; after a rejected step it is not.

## Runs

New evidence folder; every case solved in its own process, in the order
below. **Time** is measured with a monotonic clock (`time.perf_counter`) in
the parent around each child process; the child's setup, solve, export and
original-gate judging count. The comparison's charge is the sum over all
invocations, at most 8100 s, and at most 900 s per case; the parent's P0
measurements, the new end gates, fixtures and tests are not charged. No
tuning, no automatic retries.

**Attempts.** Before launching a case the parent writes an attempt record
(case, start time). Outcomes: completed, timeout, error (recorded, counted
as solves, part of the result), or interrupted (the parent stopped before the
case finished: its attempt record and elapsed charge are kept and it is
recorded as "interrupted"; it is **not** solved again). `--resume` reuses only
completed records whose saved files match their recorded hashes, never
re-solves a case with an attempt record, and charges every attempt's recorded
time. A cancelled or never-attempted case leaves the milestone incomplete.

| ID | (a) | (b) | Case | P1 baseline |
|---|---|---|---|---|
| P1B_a_plain | yes | no | roof patch, plain flat | ROOF_outline_plain_new |
| P1B_a_circular | yes | no | roof patch, circular | ROOF_outline_circular_new |
| P1B_b_plain | no (P1 outline held) | yes | roof patch, plain flat | ROOF_outline_plain_new |
| P1B_b_circular | no (P1 outline held) | yes | roof patch, circular | ROOF_outline_circular_new |
| P1B_ab_plain | yes | yes | roof patch, plain flat | ROOF_outline_plain_new |
| P1B_ab_circular | yes | yes | roof patch, circular | ROOF_outline_circular_new |
| P1B_b_QR_uniform | not applicable | yes | remesh, P1's setup | QR_uniform_new |
| P1B_b_QR_uniform_dense | not applicable | yes | remesh, P1's setup | QR_uniform_dense_new |
| P1B_b_QR_principal_g0_long | not applicable | yes | remesh, P1's setup | QR_principal_g0_long_new |

9 solves. All other settings are P1's: `ConstrainedConfig(**ROOF_LIMITS,
circularity=…)` with 50 active-set rounds, 60 + 140 steps, w_fair = 1.0;
remeshes keep P1's nearest-of-four-roof-edges boundary rule and locked
corners.

**Attribution.** P1B_a vs the P1 baseline: the effect of holding every side
(a change of boundary conditions, not of the solver). P1B_b vs the P1
baseline: the effect of the rule alone. P1B_ab vs P1B_a: adding the rule with
the sides held; P1B_ab vs P1B_b: adding the held sides with the rule. Remesh
P1B_b vs P1: the rule alone on far-out seeds. No interaction effect is
claimed beyond these comparisons.

**Gates for each case.**

- Roof patch, all six: P1's `judge_roof` (Increment 08 gates) **and** the
  coverage gate; for (a) runs also the order and curve-distance gates. "P1b
  pass" means all of these; the record keeps solver-qualifying, original-gate
  pass and P1b pass as three separate labels.
- Remeshes: P1's `judge_qr` plus an edge-length-ratio ≤ 1.5 gate (the solver
  holds it; `judge_qr` did not check it), and the coverage gate against the
  whole reference. P1 baselines are rescored under these gates in the report
  without rewriting their recorded P1 verdicts.
- The new end gates are applied to the returned geometry only; they are not
  part of the solver's `accept` callback (an earlier iterate passing them
  would not be retained). This is stated with the results.

**Evidence.** A new folder (never overwriting P1's), with copied inputs, code
and settings hashes, the side curves and vertex assignments, seed and final
geometry, per-step blocking events, W_used, pending changes and timing, every
gate value, links to the P1 baselines, the attempt records, and exact
commands. `--verify` follows the P1 pattern and adds:

- it derives the sampling step independently, from the seed's unique panel
  edges and units, checks h = median seed edge / 8 and the inherited /2, /4,
  /8 refinement levels and the reported final refinement change, and
  recomputes every primary coverage value at that derived h;
- it rebuilds the intended region and the side curves and assignments from
  their frozen constructions and checks them against the saved ones;
- it reloads the geometry and recomputes the original gates and the order and
  curve-distance gates, the settings, case list, attempts and budgets;
- it keeps P1's fresh-target replay of the solver limits at each final
  geometry and checks every new case's restoration label against it (P1's
  three historical label corrections stay flagged in P1's own folder);
- tampering regressions cover the new fields, including a coarser h with
  self-consistent recomputed measurements and hashes, which must still fail.

## Exit criteria

1. The boundary tests (fixed assignment with a nearer wrong side; order gate
   on a constructed swap; curve distance) and the blocking regression pass.
2. All P1 tests and the canonical suite pass; the P0 and P1 evidence folders
   still verify with their accepted flags.
3. All 9 outcomes are recorded and the new folder verifies.
4. Every failure is reported, and an independent Codex verdict is recorded
   before P2.

A comparison in which no roof case passes can still meet these criteria.

## Reading a negative result

If P1B_ab keeps the roof patch in place (coverage gate passed) but no run
passes every gate, the conclusion is only this: this frozen solver and budget
did not find a qualifying result with these boundary conditions. That
supports testing surface changes in P2. It does not show that surface change
is necessary: the same outcome is consistent with slow local convergence,
very short blocked steps, an unsuitable local model or starting point.

## Results (run 2026-10-25, awaiting independent review)

Evidence folder: `runs/increment10b_p1b_20261025a` (private: roof-derived).
Command: `PY scripts/increment10b_p1b.py --out <absolute folder>`; check with
`--verify`. All 9 cases were attempted once and completed (no timeout, error
or interruption). Charged time: 1773 s of the 8100 s allowance; the longest
case took 463 s of its 900 s.

**No case passes P1b.** Rows: the solver's stop and step count, flatness of
the exported panels (gate 1e-10), the original gates that failed, then the new
end gates.

| Case | Stop, step | Flatness | Original gates failed | Covered / largest gap | Order; curve distance (max) | Blocking events | Broken limits at end |
|---|---|---|---|---|---|---|---|
| P1B_a_plain | no acceptable step, 10 | 1.5e-2 | flatness | 1.000 / 130 mm | pass; **fail (40.8 mm)** | 0 | 0 |
| P1B_a_circular | no acceptable step, 14 | 2.3e-2 | flatness, circularity | 1.000 / **257 mm** | pass; **fail (104.3 mm)** | 0 | 0 |
| P1B_b_plain | 200-step limit | 9.6e-12 | none (original pass) | **0.559 / 8105 mm** | n/a | 0 | 0 |
| P1B_b_circular | no acceptable step, 63 | 1.4e-2 | flatness, deviation study cap, circularity | **0.827 / 5344 mm** | n/a | 2 | 9 |
| P1B_ab_plain | no acceptable step, 16 | 1.5e-2 | flatness | 1.000 / 222 mm | pass; **fail (40.3 mm)** | 11 | 1 |
| P1B_ab_circular | no acceptable step, 64 | 2.3e-2 | flatness, circularity | 1.000 / 241 mm | pass; **fail (104.8 mm)** | 62 | 0 |
| P1B_b_QR_uniform | no acceptable step, 14 | 5.5e-2 | flatness, edges, aspect, turning | 0.999 / **495 mm** | length ratio **2.25** | 13 | 112 |
| P1B_b_QR_uniform_dense | no acceptable step, 14 | 3.9e-2 | flatness, valid, edges, aspect, turning | 0.999 / **695 mm** | length ratio **1.55** | 11 | 35 |
| P1B_b_QR_principal_g0_long | no acceptable step, 12 | 4.8e-2 | flatness, valid, edges, aspect, turning | 0.999 / **465 mm** | length ratio **4.59** | 11 | 213 |

Every case had no crossing faces. Restoration labels agree with a fresh
replay of the solver limits at each final geometry (checked by `--verify`).

**What the comparisons show.**

- **(a) holding every side, against the P1 baseline.** The patch now stays in
  place (covered 1.000, against 0.559 and 0.827 in P1), but both solves stop
  within 10–14 steps with panels far from flat, and the sliding vertices end
  40 mm (plain) and 104 mm (circular) from their curves. The seed itself does
  not lie on the side curves: they are the seed's side edges pulled onto the
  reference, and the seed vertices sit up to 22 mm (S3) and 16 mm (S1) off the
  reference. The solve moved the boundary further away while trading boundary
  error against flatness (S0 went from 0.04 mm to 41 mm) and then found no
  acceptable step. The curve-distance gate measures with the same projections
  the solver uses, so this is the solver's own boundary error, not a
  measuring difference.
- **(b) the blocking rule alone, against P1.** On the plain patch no step was
  blocked, and the result is bit-identical to P1's (the original-gate pass
  stands, and it still slides: 0.559 covered). On the circular patch it
  blocked 2 steps and ended at step 63 instead of 62, again failing, with 9
  limits still broken. On the remeshes it ran 12–14 steps instead of P1's
  1–13 before "no acceptable step", with 35–213 limits still broken: the rule
  removed the immediate stall but not the far-out-seed problem, which the
  scope already sent to P5.
- **(a) and (b) together.** The rule was active (11 and 62 blocking events),
  and the circular patch ran 64 steps instead of 14, but the outcome did not
  change: no acceptable step, flatness about 2e-2, boundary 40–105 mm off.

**Reading.** As the frozen "Reading a negative result" section says: with
these boundary conditions this frozen solver and budget did not find a
qualifying result. Holding every side does keep the patch in place, which
P1 could not. That supports testing surface changes in P2, but it does not
show they are necessary. A plain alternative explanation stands out: the
seed's sides are up to 22 mm off the curves they must slide on, and the patch
has to become flat while staying on four fixed curves at once. P2's
correction field relaxes the second of these.

**P1 baselines under the new end gates** (`--rescore-p1
runs/increment10_comparison_20261025a`; P1's recorded verdicts unchanged):

| P1 baseline | P1 original | Covered / largest gap | Length ratio |
|---|---|---|---|
| ROOF_outline_plain_new | pass | 0.559 / 8105 mm | — |
| ROOF_outline_circular_new | fail | 0.827 / 5344 mm | — |
| QR_uniform_new | fail | 0.999 / 489 mm | 2.25 |
| QR_uniform_dense_new | fail | 0.999 / 699 mm | 1.54 |
| QR_principal_g0_long_new | fail | 0.999 / 467 mm | 4.60 |

The new end gates judge only the returned geometry; they were not part of the
solver's `accept` callback, so an earlier iterate passing them would not have
been kept.

**Tests.** `tests/test_increment10b_blocking.py` (8, the blocking regression
and edge cases) and `tests/test_increment10b_p1b.py` (14: plan, side order,
polyline nearest point and tie rule, the nearer-wrong-side assignment, order
swap, curve distance, moved geometry, self-consistent coarser h, changed curves
and assignment, settings/charge/budget tampering, a false restoration label,
an interrupted attempt kept and never solved again, and resume refusing
changed files).

**After the run** the `--rescore-p1` reading mode was added to the script. It
touches no run code, so `--verify` reports the script as a changed source (a
warning, not an error).

## Repair round 1 (after implementation review 1, 2026-10-25)

Codex's first implementation review asked for four bounded repairs (R1–R4)
against the unchanged criteria. No roof case was solved again; the nine
outcomes and their negative reading stand.

- **R1, the checker trusted the outcome list.** `--verify` now requires the
  results to list exactly the planned cases in order. It cross-checks each
  case's status and charge against the attempt ledger, rejects negative or
  non-numeric charges, and derives "complete" from the ledger (an interrupted
  or never-attempted case leaves it incomplete). It also checks each summary
  field (stop, steps, solver-qualifying, original verdict, failed gates,
  blocking events) against the case record, and checks the recorded original
  verdict against its recomputed gates. Tests: missing, short and extra
  outcome lists; a status the ledger contradicts; a wrong completeness flag; a
  summary field that disagrees; a negative charge.
- **R2, a lost ledger allowed a repeat solve.** `--resume` now refuses a
  missing, unreadable or damaged ledger, any ledger entry outside the plan,
  and any case folder without an attempt record. A new attempt is recorded
  before its folder is created, so a folder without a record can only mean a
  damaged ledger. An interrupted attempt keeps the full 900 s cap as its
  charge, labelled as a conservative charge (its end time is unknown), not a
  measurement. Tests: a missing ledger, an unreadable ledger, and a missing
  entry whose files remain each stop resume before any child is launched (the
  launch is replaced by a trap that would fail the test); the interrupted
  label is present.
- **R3, two solver edge cases were not exercised.** When the blocking rule is
  on, the solver now records each refused trial of the halving: its length,
  whether the merit allowed it, and every holding row it would break, with
  that row's value before and after. The rule-off path computes exactly what
  it did before (the 50-round control stays bit-identical). Two real solves of
  the cylinder fixture, with other seeds, now serve as controls:
  - seed 7, noise 0.1, round cap 1: row 57 sits inside the slack band (for
    example −7.6e-7 at step 30). Trials that would push it below −1e-6 are
    refused although the merit allowed them, and a shorter step is accepted;
    the row is never a blocker candidate.
  - seed 6, noise 0.05, round cap 1 (converges, qualifies): at step 9 the
    blocker (row 73) set t₀ = 0.697, the halving accepted 0.349, and row 73 is
    in the next carry list while being in neither W_used nor the pending
    additions, so only the rule put it there.

  Removing the held-row check from a scratch copy of the solver fails the
  first test; removing the blocker's carry fails the second.

  **Finding.** The first control shows a slow mechanism: a row inside the
  slack band is neither a blocker candidate (g < +slack) nor repaired
  (g > −slack), so it creeps down towards −slack (row 57: −5.2e-7, −7.6e-7,
  −9.3e-7, −9.9e-7 over steps 28–35), forcing ever-shorter steps. This is one
  explanation for the very short steps seen on the roof. It is reported, not
  tuned here.
- **R4, the inputs were not saved.** New runs copy their three geometry
  inputs (the roof surface, the roof grid file and the recovered remeshes)
  into `inputs/` with their SHA-256 values before any solve, and each child
  refuses to start if a live input no longer matches its saved copy. For this
  first run, `--attach-inputs` added the copies afterwards, without touching
  the sealed run files or their manifest. Their record says so, and it was
  allowed only because each live file's hash equals the accepted P0 input copy
  in `runs/increment09_preflight_20261025g/inputs`. `--verify` now judges with
  the saved surface copy, rebuilds every case's seed from the saved inputs and
  compares it with the saved seed, warns when a live input has changed, and
  fails when a copy differs from its recorded hash. `roof_setup` in
  `increment07_tang_hybrid.py` takes an optional folder for this (the default
  is unchanged). Tests: hash-checked copies, a changed live input (warning,
  and a child refuses to start), a changed copy (error), a missing input
  record (error), the "attached after the run" label, and a tampered
  synthetic seed.

After this repair, `--verify` on the run folder warns that the solver and
harness sources changed since the run. The solver change only adds the R3
trial record when the rule is on; the harness changes are the checks above.

## Repair round 2 (after implementation re-review 1, 2026-10-25)

Codex found R3 and R4 resolved and two gaps left in R1 and R2.

- **R1.** `--verify` now requires each completed case record's own status
  and ID to match the ledger and the results, and requires every charge
  (each ledger entry, each result row and the reported total) to be a
  finite, nonnegative number, so a `NaN` total can no longer slip past the
  comparison. Tests: a case record saying "error" under a completed ledger;
  a `NaN`, negative or infinite total.
- **R2.** Loading the ledger now rejects any charge that is negative,
  infinite, `NaN` or not a number (including `true`), before resume changes
  anything or launches a case. Tests: each of these with the next case left
  unattempted; resume stops before the launch trap.
