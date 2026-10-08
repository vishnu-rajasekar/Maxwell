# Increment 02 — valid-iterate retention experiment

Approved scope: the user's 2026-10-05 instruction — "the bounded 'retain a
valid solution once found' experiment, applied equally to both methods
across several fixed direction cases. No facade work yet." It follows
Codex's closing note on Increment 01 (`.agents/review-log.md`, round 2).

Drafted by the implementer (Claude) **before any code for this increment
ran**, as the pre-registration. Codex should confirm or reject the rule and
fixtures as part of review. Claude implements; Codex independently reviews;
stop after this increment.

## Question

Increment 01 showed the field-assisted candidate meeting the flatness
target while valid at iteration 21, then drifting to 7.6e-8 L by the end of
the budget. Direct planarization met the flatness target only while invalid.
This increment asks: if each method keeps the first valid, flat-enough
iterate it produces, how do direct and field-assisted planarization compare
across several fixed direction fields?

It is an experiment about a termination/retention rule. It is not a solver
change, not a general PQ claim, and it does not reinterpret Increment 01,
whose terminal-output verdict stays negative.

## Retention rule (fixed in advance; identical for both methods)

During the unchanged Increment 01 budget — phase A, 20 iterations; phase
B, 40 iterations — each iterate k = 0, 1, ..., 60 is measured
independently of the solver. Iterate 0 is the unsolved input.

- **Qualifying** iterate: geometrically valid under Increment 01's
  `network_validity` with the same limits, AND maximum face flatness
  ≤ 1e-8 L, where flatness is the maximum vertex distance to the face's
  orthogonal best-fit plane.
- **Retained** solution: the first qualifying iterate. Once found it is
  kept; later iterates are not considered, as if the solver stopped there.
- If no iterate qualifies, the method has no retained solution. Its
  terminal iterate is reported, but not accepted.

Iterates come from truncated re-runs of the same deterministic algorithm,
as in Increment 01's traces. The solver itself is not modified.

## Fixed inputs (unchanged from Increment 01)

- Surface F = z − 0.25(x² − y²) on [−1, 1]², in model units; L = 2.8723.
- Networks are integrated with Increment 01's integrator: 161 fine nodes,
  extent 1.15, strong weight 100, h = 1/6. Each case has a supplied network
  (the supplied field integrated directly) and a field-adjusted network
  (the field passed through `adjust_to_conjugate`, then integrated).
- Solver budgets, settings and the boundary rule are Increment 01's. The
  boundary rule is: boundary vertices glide on the network's own initial
  outline. The post-hoc boundary variants in Increment 01's diagnosis are
  **not** adopted; changing the boundary rule would be a separate increment.
- Thresholds: 1e-8 L flatness; Increment 01 validity limits; 10% tie band.

## Direction cases (fixed in advance)

Angles are in radians, in the parameter plane, counter-clockwise: family 1
is e_x rotated by θ1, family 2 is e_y rotated by θ2. On this surface the pair
is conjugate exactly when θ1 + θ2 = 0. Write s = sin(πx/2), c = cos(πx/2),
s' = sin(πy/2) and c' = cos(πy/2).

| case | θ1 | θ2 | intent |
|---|---|---|---|
| C1 `inc01` | 0.45 + 0.12 s c' | −0.15 + 0.10 c s' | Increment 01's field, exactly |
| C2 `mild` | 0.10 + 0.05 s c' | −0.05 + 0.04 c s' | small defect |
| C3 `mirrored` | −0.35 + 0.10 c s' | 0.15 − 0.10 s c' | opposite sense of rotation |
| C4 `high_freq` | 0.30 + 0.15 sin(πx) cos(πy) | −0.05 + 0.12 cos(πx) sin(πy) | faster spatial variation |
| C5 `strong` | 0.55 + 0.08 s | 0.10 + 0.08 s' | large defect |

Fixture checks, run before any comparison:

- every case has supplied RMS conjugacy defect ≥ 1e-3;
- supplied family separation ≥ 10°;
- the field varies spatially, so it is not a global rotation;
- C1 is identical to Increment 01's `supplied_field`.

A case whose supplied and adjusted networks fail Increment 01's
comparability rule is reported and **excluded** from the aggregate verdict.
The comparability rule: face counts within 20%; coverage ≥ 0.75 each;
coverage difference ≤ 0.10.

## Per-case comparison (fixed in advance)

- A method is **accepted** in a case iff it has a retained solution.
- **Convergence:** the retained iteration index; fewer is better, within 10%
  is a tie, and a method without a retained solution loses to one with one.
- **Surface fidelity** (maximum vertex distance to the surface) and
  **intent retention** (mean edge deviation from the supplied field,
  averaged over both families) are measured on the retained meshes. The gate
  is symmetric: scores are compared only if both methods are accepted; a
  sole accepted method wins; if neither is accepted, nobody wins.
- **Case outcome:**
  - `field_better` if field is accepted AND (direct is not, OR field wins
    convergence or fidelity);
  - `direct_better` under the symmetric condition;
  - `both_accepted_tie` if both are accepted and neither condition holds;
  - `neither` if neither method is accepted.
  - *Pre-run amendment, made while implementing and before any result
    existed:* if both are accepted and both conditions hold — for example
    field wins convergence while direct wins fidelity — the literal rule
    would label the case both `field_better` and `direct_better`. Such a
    case is `both_accepted_split` and counts for neither side.

## Aggregate verdict (fixed in advance)

Over comparable cases:

- `retention_field_adds_value` = `field_better` in a strict majority of
  comparable cases AND `direct_better` in none.
- Whatever the outcome, this increment does not authorize real-facade work.
  A positive result is a recommendation for the human and Codex to weigh,
  nothing more.

## Non-gating diagnostics

- Per method and case: the terminal (no-retention) outcome. This is
  Increment 01's rule, so for C1 it must reproduce Increment 01's metrics
  exactly — a regression anchor.
- The number of qualifying iterates, and whether the terminal iterate
  qualifies — that is, does retention matter?
- Retained-mesh boundary drift, fairness, minimum edge and area, aspect
  ratio and coverage.

## Acceptance checks

1. The canonical suite passes without weakening any existing assertion.
2. Fixture checks pass for all five cases, and C1 equals Increment 01.
3. C1's terminal outcome reproduces Increment 01 exactly, apart from timing.
4. The retention rule is implemented once and called identically for both
   methods. Unit tests cover:
   - the first qualifying iterate is retained;
   - invalid flat iterates and valid non-flat iterates are skipped;
   - iterate 0 can qualify;
   - "none" is reported when nothing qualifies;
   - the per-case and aggregate rules, with invalid or unaccepted outputs
     given deceptively better scores.
5. One deterministic evidence script; compact JSON; saved retained and
   terminal geometry; an offline visual comparison per case.
6. Results are reported as found. A tie or loss is a valid negative result.

## Boundaries

- No facade reruns.
- No change to the solver, surface API, thresholds, budgets or boundary
  rule.
- No new dependencies, network access or commits.
- No retroactive change to Increment 01's evidence.
- Preserve all pre-existing uncommitted work.
- Return the report in `Cobra/runs/iterate_retention/REPORT.md`, then stop
  for Codex review.
