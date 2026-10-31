# Increment 13 — P5b: keep the whole mesh valid during the solve

**Specification, draft 2 (2026-10-31). Class B. FROZEN** after Codex readiness review 2 (READY,
no required changes; `.agents/review-log.md`). Not run. The user chose this direction on 2026-10-30
and said to continue on 2026-10-31.

Draft 2 answers readiness review 1 (NOT READY, six changes, verbatim in `.agents/review-log.md`).
Changes 1 and 2 are answered here. Changes 3–6 all concern libigl's MIQ, which cannot be settled
without reading its source and a staged download, so that part moves to its own plan,
**Increment 14**, written next. The user's choice covered both; only the order changed. This plan
needs no download and uses only existing data.

## Why

P5a stopped without passing its checkpoint (`INCREMENT_12_P5A_FIELD_TO_MESH.md`, "Final status").
This plan does not reopen or rescue it: that verdict stands. On four public cases the solver
flattened the quads to about 1e-12, and 2 to 22 triangles flipped: the solver sees only quads, and it
can move a vertex without knowing a triangle depends on it. Six other curved cases stopped early ("no
acceptable step"), for a reason not established. P5b tests one prospective answer to the flips, and
first repairs the checking it relies on. The roof has no mesh yet, so it is not in this plan.

## Part 0: repair the shared checks first

The new harness reuses P5a's lifecycle and verifier, so review 3's findings are required work:

1. **Solver record:** each stop reason's necessary conditions (`max_iters` only at the iteration
   budget), and finite, non-negative solver time and step times before any ordering test.
2. **Generic `ERROR`:** any retained final output is validated against its input and its numerical
   claims whatever the status, so a status cannot suppress the check. An `ERROR` during parent-side
   work after a good solve stays allowed.
3. **Driver outcomes:** recorded return codes must fit each stage's outcome (integration's may be
   empty, since its marker is written before the driver exits), and the round marker's counts must
   equal the recomputed fold counts and the decision to mesh.
4. **Parent fault after integration starts:** a legally begun final round that failed is told apart
   from completed rounds, so an honest fault verifies, with no retry.

Each of review 3's reproductions becomes a regression test, run on a control folder made by the current
code, which passes before it is altered (so a source-identity refusal cannot pass for a repaired check).
After this, the P5a folders verify only in `--historical` mode; that is disclosed, and P5a stays not passed.

## The solver change (additive, off by default)

`solve_constrained(..., triangle_faces=None)`, and the same argument on `Problem`.

- **Off (`None`):** no row is added, and the code takes the same path with the same arrays and arithmetic.
- **On:** for each triangle (a, b, c), one limit row is appended after all existing limit rows:

  `g = ((b − a) × (c − a)) · n₀ / (2 A₀) − μ ≥ 0`, with μ = 0.1,

  where n₀ and A₀ are the triangle's unit normal and area at the start, fixed for the solve and for any
  later replay of the rows. In words: measured along its starting normal, a triangle may not shrink below a
  tenth of its starting area. With e = b − a, f = c − a and s = 2A₀, the coordinate gradients are
  `J_a = (b − c) × n₀ / s`, `J_b = f × n₀ / s`, `J_c = n₀ × e / s`, and zero on all other unknowns.
- It enters the same limit, working-set and restoration machinery as other limit rows, with no new tolerance.
  With the solver's `limit_slack` of 1e-6, the accepted projected-area ratio is at least 0.099999. At the
  start every row equals 0.9 to rounding, so the limit is not broken by construction. μ = 0.1 is declared once
  here, in view of P5a's flips and with no trial, and it is not tuned afterwards.
- No flatness, edge, angle, aspect or fairness row is added for triangles, and no new departure samples at
  their centres or edge midpoints. Their edges keep no limit. This protects facing relative to n₀ only: it does
  not guarantee facing relative to the moving surface normal, the final absolute area, no crossings, or coverage.
  The unchanged gates test those.

An area row rather than a corner-angle row: P5a's starting triangles include slivers with very small angles, so a
corner-sine limit like the quads' would be broken at the start.

## Two modes, on one fixed set of meshes

**The reference** is `runs/increment12_p5a_20261030c`. Its ten `solver_input.npz`, their chains (`clean.json`) and
`final.txt` are read only; the plan records their SHA-256 before anything runs, and a mismatch stops the run. This
plan does not rerun the field, integration, mesher or clean-up, so the starting V, Q, T, numbering, tags, UV and chains
are the reference's by construction, and `--verify` still compares them. Those P5a checks and rules stay in P5a; this
plan does not claim to pass P5a or rewrite its records.

- **Mode B (baseline replay).** Each case's original fixed, sliding and side assignment, projector, settings
  and `accept = None`, with the new solver and `triangle_faces = None`; `%.17g` output compared byte for byte with the
  reference `final.txt`. A failed replay is reported as such, and not replaced with W's locks or a wider comparison.
- **Mode W (whole mesh).** The same start, with two named changes together:
  1. Only the four domain corners are fixed. Triangle-only vertices are no longer locked: a side vertex slides on its
     side curve, and an interior one is free, with the existing departure rows.
  2. `triangle_faces` = that case's T.

  Everything else follows P5a step 5 (settings, limits, chains, `accept = None`, side curves, reference normals). Since
  both change together, W's result cannot be attributed to the area row alone. Assignment counts and changed vertex IDs
  are reported per case. A lock-only variant is not run.

Cases: K_T1–T5 and C_T2–T6 in each mode, 20 solves, each once. Mode B is judged only by the byte comparison. Mode W is
judged by P5a's gates.

### Set-up checks for W

Run before each W solve, with P5a's meaning (a failure is `IMPOSSIBLE_SETUP`, a pass proves nothing):

- Each side's only interval runs corner to corner; m counts the boundary edges belonging to quads and k all sliding vertices
  inside it; edges of triangles carry no limit.
- A triangle whose starting area is zero or non-finite stops the case, since n₀ and the row cannot be formed. A small positive
  starting area does not: a triangle can grow past the final 1e-12 m² gate, so it is not impossible.
- P5a's check for a quad with four fixed non-coplanar vertices stays, with the corners as the fixed set.

### Gates and statuses

P5a's gates, statuses, budgets (600 s per solve, 660 s outer allowance) and evidence rules, all unchanged. In particular
`triangle_facing` and the 1e-12 m² area gate are unchanged, and judged on the surface normal, not on n₀; the area row is a
means, and the gate is the test. Fresh rows at export use the case's original n₀, A₀ and assignment. A timed-out or failed solve is
recorded once and not retried.

## Saved evidence and `--verify`

As P5a with its Part 0 repairs, on a folder `runs/increment13_p5b_<date>`. In addition, `--verify`:

- checks the recorded reference digests and that each case's start equals the reference arrays;
- requires each mode's stored inputs to be exact: B's assignment equal to the reference's; W's fixed set equal to the corners, its
  sliding set equal to all side vertices, and its triangle list equal to T;
- for B, compares the saved final with the reference byte for byte;
- for W, rebuilds n₀ and A₀ from the start and re-judges fresh rows and every gate;
- refuses refreshed-hash attacks on these: changed assignment, changed T, changed n₀ or A₀, a substituted reference digest, a false byte-match
  claim. Each is a regression test.

## Exit criteria

1. **Part 0 (gated):** review 3's reproductions, and those of reviews 1 and 2, are refused on current-code control folders; honest faults verify,
   with the proper charge and no retry.
2. **Solver change is additive (gated):** all ten mode B solves reproduce their reference `final.txt` byte for byte, and the canonical
   suite passes. Central differences confirm the new row's Jacobian.
3. **W results (reported, not required):** every case's status, gates, flatness and flips, beside P5a's, naming both changes. Extracted
   problems still have unknown feasibility, and the row may make a solve harder: a case that loses flatness is a finding, not a failure of
   the experiment. **Stated target, not a gate:** K_T1, K_T2, K_T4 and C_T4 reach `SOLVED`.
4. **Independent Codex verdict.** Under `AGENTS.md`, at most two repair rounds, then back to the user.

## Not in scope

Changing any gate or limit; choosing or rerunning P5a's cases to look better; the six early stops' cause (with blocking off, the solver's
record does not hold the rows that blocked a step, and turning it on would be a different solver mode, so unavailable diagnostics are
stated as such); any roof work; MIQ (Increment 14); true conjugate-field design (P5); anything that treats a quad-subset result as a
whole-surface solution.

## Results (2026-10-31, after repair round 2; review 3 did not pass, see "Final status")

Evidence: `runs/increment13_p5b_20261031c`. Complete, `--verify` PASS with no flags, canonical suite 648 passed. Charged 389 s. It
repeats the two earlier runs, `runs/increment13_p5b_20261031` and `..b`, with corrected checks (see "Repair round 1" and "Repair round 2"): all
20 final meshes are byte-identical to `..b`, so this is one computation done three times and not an independent sample. The earlier folders are
kept; they were made by earlier code, so the current `--verify` refuses them at its source check. P1c's folder still verifies, with its expected
note that the solver source changed.

**Exit criterion 2 is met:** all ten mode B solves reproduce their `..c` `final.txt` byte for byte, so with `triangle_faces`
off the solver change altered nothing on these cases.

| Mesh | P5a (`..c`) | Mode W | W final flatness | Flips vs start | W failed gates | W stop, iterations |
|---|---|---|---:|---:|---|---|
| K_T1 | QUALIFYING_ONLY | QUALIFYING_ONLY | 1.3e-12 | 0 | triangle facing | converged, 119 |
| **K_T2** | QUALIFYING_ONLY | **SOLVED** | 5.9e-15 | 0 | none | converged, 82 |
| K_T3 | NOT_SOLVED | NOT_SOLVED | 1.4e-3 | 0 | flatness, curve distance | no acceptable step, 10 |
| K_T4 | QUALIFYING_ONLY | NOT_SOLVED | 2.6e-6 | 0 | flatness | no acceptable step, 2 |
| K_T5 | NOT_SOLVED | NOT_SOLVED | 2.7e-3 | 0 | flatness, curve distance | no acceptable step, 10 |
| C_T2 | NOT_SOLVED | NOT_SOLVED | 7.6e-4 | 0 | flatness, curve distance | no acceptable step, 12 |
| C_T3 | NOT_SOLVED | NOT_SOLVED | 1.4e-3 | 0 | flatness, curve distance | no acceptable step, 10 |
| C_T4 | QUALIFYING_ONLY | NOT_SOLVED | 2.6e-6 | 0 | flatness | no acceptable step, 2 |
| C_T5 | NOT_SOLVED | NOT_SOLVED | 2.6e-3 | 0 | flatness, curve distance | no acceptable step, 10 |
| C_T6 | NOT_SOLVED | NOT_SOLVED | 9.2e-3 | 0 | flatness | no acceptable step, 9 |

What the evidence shows, and how far it goes:

1. **One whole surface passed every gate.** K_T2, the translation saddle with its known net: 100 quads flat to 5.9e-15 and 84
   valid triangles, with coverage and all else passing. It is the first field-made mesh in this project to do so. It is one public
   control with a known net, with mild curvature: it says nothing yet about the roof, which still has no mesh.
2. **The stated target was met on one of four.** K_T2 yes; K_T1, K_T4 and C_T4 no.
3. **No triangle flipped relative to its start in any case, but the row does not guarantee the facing gate.** K_T1 fails it on one
   sliver (edges 2.22, 2.22 and 0.04 m), whose area grew 26-fold as it turned 89.4° about its long edge, ending just past edge-on
   (facing −4.8e-5, with no flip by the sign test against its start). The row limits area along the starting normal only, as the plan
   said; a sliver can stand up and satisfy it. The gate did its job, and μ is not to be tuned.
4. **Two cases got worse.** K_T4 and C_T4 flattened in P5a and now stop after 2 iterations with "no acceptable step", having hardly moved
   (vertices move less than 0.0005 m, flatness 2.6e-6). Both of W's changes apply together, and the cause is not established.
5. **Other curved starts stay stuck.** K_T3, K_T5, C_T2, C_T3, C_T5 and C_T6 stop early as in P5a, so this plan does not touch that problem;
   their feasibility remains unknown.

Not concluded: W's outcomes cannot be credited to the area row alone, and one solved control is not a general method. No part of this
touches the roof, or P5a's verdict, which stands.

## Repair round 1 (2026-10-31)

Implementation review 1 (REPAIR REQUIRED, verbatim in `.agents/review-log.md`) found six checking and evidence gaps. It independently
re-judged K_T2's geometry (all 15 gates pass) and confirmed the solver change is additive and the ten replays byte-exact. No gate, tolerance,
limit, case or μ changed, and no number changed.

| Finding | Repair |
|---|---|
| 1 Solver stops | `converged` needs a qualifying iterate; the deadline record must fit the last step time, using the callback's own test; `max_iters` needs the full budget, one way, so another stop on the last iteration stays legal. |
| 2 Missing solver record | A solve that returned must leave `solver.json` and `final.txt`. |
| 3 `ERROR` in mode B | Any kept final is checked for shape and finiteness, and any byte-match claim against the bytes, whatever the status; an `ERROR` must name its stage. |
| 4 Stage log and timeouts | The log must be exactly one solve's start and end, and how the stage ended must fit the deadline record. An outer timeout leaves no record; a child that returned must. |
| 5 Assignment report | Counts and the changed vertex IDs are saved and rebuilt in `--verify`; each record's identity fields must match the plan. |
| 6 Unfinished round | The weights written before a round starts are required; a marker in an unfinished round must fit its functions. |

Limits that remain: these are consistency checks on what the harness wrote, and they do not reproduce a termination claim, which only rerunning
the solve could do. A deliberately consistent rewrite of a folder is out of scope. Deleting `triangle_rows.npz` is not refused: it is a redundant
copy, since the rows are always rebuilt from the start.

## Repair round 2 (2026-10-31): the last one allowed

Implementation review 2 (REPAIR REQUIRED, verbatim in `.agents/review-log.md`) found five checking defects: three false passes that my round 1
exceptions opened or left open, and two honest stops that verification wrongly refused. It found exit criteria 2 and 3 met and no defect in the
retained meshes. No gate, tolerance, limit, budget, case or μ changed, and the solver source did not change.

| Finding | Repair |
|---|---|
| 1 Locked-corner stop | This stop happens before any iteration, so it needs zero iterations, no steps or step times and a non-qualifying record, and its final must equal the start. It is checked both ways against the start: the stop is legal only if the start's locked corners conflict, and such a conflict allows no other stop. |
| 2 Fault before the solve | The log and the record are reconciled before any early return, on every path. A fault before the solve must be the exact stop `_fault` writes (one `field` stage, ended `error`, no return code, its 120 s slot), with no `solver.json`, `final.txt` or child log, and no result claims. |
| 3 Pending-round marker | A retained marker is checked against complete, finite functions whatever the status. `INTEGRATION_ERROR` now has two checked forms: the driver stopped with exit 12, no marker and its log's reason; or integration finished and the functions cannot be fold-checked, with that exact reason. Complete, finite functions are refused on the second form. On the exit 12 form they are not, which is what review 3 found (see "Final status"). |
| 4 Outer timeout | The child's 660 s budget is checked apart from the parent's clock. A solve timed out from outside must have reached the budget, needs no solver record, cannot leave one, and has no ceiling; the extra time is charged as measured and reported as a flag. A child that returned must still have returned within the budget. Applies to P5a's check too. |
| 5 Fault before start output | What is required now depends on how far the case got. An attempted solve must have `start.npz` and `chains.json`. A fault before the solve need not, but anything it did keep is still checked exactly. |
| Found by this round's own control | A test of the honest `INTEGRATION_ERROR` path showed verification wrongly refused it: integration ended `ok` with no round recorded, and the rounds' times check expected one. That stage is now excluded from the comparison, for that status only. |

Limits that remain: a child that returned normally but is measured a few milliseconds above 660 s, because the parent's timer read comes after the
return, is refused. That errs on the safe side and needs a child ending within the timer's own delay of the budget. Likewise, P5a's path where the
driver's fold count differs from the harness's is reported by the run but refused by verification, since its marker really does contradict its
functions. P5b has no integration rounds, so this cannot occur here.

## Final status (2026-10-31): stopped, checkpoint not passed

Implementation review 3 (NOT PASSED, verbatim in `.agents/review-log.md`) came after the last repair round allowed, so this goes back to the human.

- **What is still wrong:** one false pass in a check shared with P5a. A driver stop with exit 12 and the reason "non-finite functions" still verifies
  when the kept functions are complete and finite. The check compares the reason with the driver's log, but not with the functions.
- **What it does not touch:** P5b has no integration rounds, so this check never runs on its 20 cases, and Codex found it does not invalidate their
  final meshes. The other four findings of review 2 are resolved.
- **Exit criteria:** 2 and 3 are met, and Codex confirmed the numbers independently: all ten mode B solves are byte-identical to `..c`, K_T2 passes all
  15 gates, and one of the four targets is met. Criterion 1 is not met in full, because of this false pass, and so criterion 4 is not met.
- **Not repaired:** no further change was made to the code or the evidence after review 3.
- **Closed by the user (2026-10-31):** committed as not passed. The false pass stays as a known gap until the first step of P5c (Increment 14) fixes it:
  each exit 12 reason that can be checked is compared with what the driver must have kept, and "integrate returned false" stays legal.
