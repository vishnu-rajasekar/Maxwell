# Increment 13 — P5b: keep the whole mesh valid during the solve

**Specification, draft 2 (2026-10-31). Class B.** Not run, not frozen; frozen only after a
Codex readiness review says READY. The user chose this direction on 2026-10-30 and said to
continue on 2026-10-31.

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
