# Increment 16 — Supplied-grid demo in Rhino, checked on a held-out surface (milestone 2)

**Status: draft 6 (after Codex readiness reviews 1–5, 2026-11-27). Class B.** After review 5 the user chose "narrow, fix, then build": no torus fallback; only surfaces with no seam and no inner knot repeated degree times or more; one Codex re-review of this draft, then the build and run go ahead with the usual checkpoint reviews whatever it says, with any findings still open listed beside the results. Owner:
this repository (a structural capability and its Rhino adapter). Follows Increment 15 (the rotated-grid torus
benchmark; checkpoint 3 passed; commit `6a0a7de`).

## What this answers

A designer brings a surface and a quad grid in Rhino and declares limits. Cobra answers with one of the three
outcomes of `Cobra/PLAN.md`, shown on the model with its evidence. The workflow is checked on **one held-out
surface with independently established answers**, chosen by the user on 2026-11-27: an open patch of a
paraboloid of revolution. This surface and patch were not used in P1c or Increment 15 (P1c has a translation
dome with unequal coefficients, a sphere band and a torus patch; Increment 15 a closed torus); it is kept out of
all solver tuning. The check passes when the evidence is complete and correct; Cobra need not succeed on every
case.

### What the model and the report show

Each run has **Cobra's status** (`repair_found`, `ruled_out`, `no_repair_found` or `contradiction`, from
`planarize/assess.py`), the **independent certificate** (the obstruction test recomputed by the verifier from the
input grid and the declared cap and flatness; it needs no surface, so it is always available), and, where
available, the **independent check** of Cobra's returned grid (a separate program that knows the surface exactly,
works on the exact coordinates and applies the declared limits). Its verdict is `pass`, `fail` (a limit is
definitely missed), `unresolved` (the fit bound straddles the limit, or the check could not finish) or
`not available`.

The state shown is decided by the first rule that applies; Cobra's status is always written beside it.

| # | Condition | State shown |
|---|---|---|
| 1 | The run ended in an error | **Error** (with the message; any input certificate is shown as extra information) |
| 2 | The run stopped at the time limit with nothing kept | **Stopped, nothing kept** (likewise) |
| 3 | Cobra's status is `contradiction` (its own obstruction holds, yet its solver claims a repair) | **Contradiction (Cobra's own)** |
| 4 | The independent certificate holds **and** the check passes Cobra's returned grid, whatever Cobra said | **Contradiction (the independent checks disagree)**: a defect in the checks, never shown as an outcome |
| 5 | Cobra claims a repair and the independent certificate rules the cap out | **Contradiction**: a repair under a cap that cannot have one |
| 6 | Cobra claims a repair; check `pass` | **Verified repair** |
| 7 | Cobra claims a repair; check `fail` | Repair claimed by Cobra, **rejected** by the check (each failed limit shown) |
| 8 | Cobra claims a repair; check `unresolved` or `not available` | Repair claimed by Cobra, **not verified** (with the reason) |
| 9 | The independent certificate holds (Cobra did not claim a repair) | **The limits rule out a repair**, with the independent panel list; if Cobra's list differs, both lists and the difference are shown; if Cobra did not say `ruled_out`, that is noted |
| 10 | Cobra says `ruled_out` and the independent certificate does not hold | Obstruction claimed by Cobra, **not confirmed** |
| 11 | Cobra says `no_repair_found`; check `pass` on the retained attempt | **Contradiction**: Cobra rejected a grid the check accepts |
| 12 | Cobra says `no_repair_found`; check `fail` | **The search found no qualifying repair**, with the independently confirmed misses |
| 13 | Cobra says `no_repair_found`; check `unresolved` or `not available` | **The search found no qualifying repair**, from Cobra's own record: the limits its end checks measured as missed, if any; if its end checks passed but the solver did not mark the grid as qualifying, the solver's stop reason and the statement that no limit was measured as missed |

Wherever the fit is shown, the **largest measured distance**, the **guaranteed lower and upper ends** and the
allowance appear separately, so its uncertainty stays visible; if the check was interrupted, the record says that
no bound is available. Rules 4, 9, 11, 12 and 13 each have a test with a constructed combination.

Evidence on the model, each on its own layer so no overlay hides another: `Cobra input`, `Cobra result`,
`Cobra obstructing panels`, one layer for **every kind of failure the checks can report**, holding the failing
panels, edges or vertices and a point at each worst value: `Cobra miss: topology` (the offending edges and
vertices), `… winding` (flipped panels), `… convexity` (non-convex or degenerate panels), `… contact` (both panels
of every touching or crossing pair, and the nearest points), `… fit` (for panels → surface, the worst panel point;
for surface → panels, the uncovered surface point with a line to the nearest panel point and its distance),
`… flatness`, `… angle`, `… edge`, `… movement`, `… perimeter`; and a `Cobra report` text dot with the state
and Cobra's status. The failure lists come from the same resolved limits as the decision.

- **Ruled out:** every obstructing panel by index, with its **necessary cap floor** (r₀ − εD₀)/(1 + 2ε), the
  gap from that floor to the declared cap, and the guard used. r₀ = σ_min/2, where σ_min is the smallest
  singular value of the panel's four centred corners: a lower bound on the largest distance from a corner to
  any plane. D₀ is the larger diagonal; ε is the **declared** flatness tolerance; the guard is 1e-8·h. A panel is
  obstructing when r₀ > cap + ε(D₀ + 2·cap) + guard.
- **No repair found:** the retained attempt and how it was chosen (Cobra's rule: the best iterate that meets
  every limit, otherwise the last kept iterate), every limit it misses with its worst value and where (panel,
  edge, vertex or patch point), the time used against the budget, and the stop reason.

### Where the independent check exists

Only on the held-out dome: `scripts/increment16_verify.py` (exact distance to the bounded patch, guaranteed
two-way fit bound, the declared limits, an open disc). For any other surface the check is `not available`.
**Supported surfaces** (for Cobra's projection too): one untrimmed NURBS surface with no seam (it does not close
on itself) and no inner knot repeated degree times or more. The user narrowed the milestone to this on
2026-11-27; a closed or kinked surface is refused with a message.

**Identifying the surface.** The check is used only when the loaded NURBS **matches the approved
representation** (`increment16_verify.match_reference`): the same degrees and control-net size; **the same knot
multiplicity pattern exactly** (splitting a repeated knot by 2e-12 changes the pieces, so it is refused), and the
knot values equal to 1e-12 after mapping each direction's domain affinely onto [0, 1]; weights equal to a
relative w ≤ 1e-12; Cartesian control points within 1e-9 m (times the unit scale) of the approved ones; file units
equal to the declared units. With the pattern equal, the pieces correspond one to one at the same local
parameter, and there both surfaces are convex combinations of their control points with coefficients differing
by at most 2w/(1 − w) in total. So the loaded surface lies within the **reference shift** = (largest
control-point difference) + 2w/(1 − w) × (control-net diameter) + 1e-15 m (the approved net's own rounding) +
8 units in the last place of its largest coordinate (stored coordinates and unit conversion) of the analytic
surface. The shift is added to the fit allowance in both directions. The approved representation, in metres,
with u the angle about z and v the profile: degrees (2, 2), 3 × 3 net, knots [0, 0, 1, 1] both ways, rows
u = 0, 1, 2 at directions (1, 0), (1, 1), (0, 1) with weights 1, 1/√2, 1, profile (ρ, z) = (6, 1.8), (11, 4.8),
(16, 12.8): control point (ρX, ρY, z). Its raw normal S_u × S_v points **down**, away from the concave side.

The only reparameterisation accepted is an affine change of each direction's domain: no swap, no reversal, no
knot insertion, no degree change. The 41 × 41 sampled distance to the analytic surface is kept as a
diagnostic only. Tests: four knots inserted between two sample rows with one control row raised 0.5 m (every
sample unchanged, the surface 0.48 m off between them) is refused; an end knot split by 5e-13 is refused;
every control point raised 0.9 nm is accepted with that shift in the allowance; 2 nm is refused; a torus is
refused.

## What is reused

| Reused | From |
|---|---|
| Verdict function, movement cap, deadline guard, obstruction check | `planarize/assess.py`, `constrained.py`, `obstruction.py` (Increment 15) |
| Best-fit planes, corner angles, convexity, contacts with the exact fallback, triangle distances | `scripts/increment15_verify.py`, imported and unchanged (its hash is part of the sealed Increment 15 run). The new verifier applies the declared limits itself; Increment 15's built-in limit constants decide nothing here |
| Supervised case process: start marker, 300 s hard solve timer (kernel), 2 s save margin, 360 s launch watchdog, atomic checkpoints, inherited run lock, completion marker written after publication, rebuild from checkpoint; frozen plan, ledger, seal, `--verify` | `scripts/increment15_torus.py`: its helpers (hashes, atomic writes, the run lock, the environment record) are imported, and its mechanisms are carried into the command's own supervisor with these settings, plus the A7 repairs below. Increment 15's runner itself is unchanged, so its sealed run still verifies |
| Local twist with a known witness and a tight/loose cap pair | Increment 15's B cases, transferred to the new surface |
| NURBS evaluation and closest point | `explore/reference.py` (`NurbsReference`), extended |

## The held-out surface and cases (frozen here, before any Cobra run)

**Surface.** z = ρ²/(2c), c = 10 m, ρ = √(x² + y²). **Patch:** 6 m ≤ ρ ≤ 16 m, 0 ≤ θ ≤ 90°. Its edges are two
rings and two meridians. Upper (concave) side normal: (−x/c, −y/c, 1), normalised. In Rhino it is the approved
dome representation above (built by revolving the quadratic Bézier through 90°); it agrees with the formula to
1e-12 m on Cartesian samples (the rational parameter does not advance linearly in θ).

**Grid.** Rings ρ_j = 6 + 0.625 j (j = 0…16), meridians θ_i = 3.75° i (i = 0…24): 384 panels, 425 vertices,
80 on the boundary, vertex index 17 i + j, faces **`(i, j), (i, j+1), (i+1, j+1), (i+1, j)`**, which face the
upper normal. The same order is used for every layout, every witness and every export. Each aligned panel is
an isosceles trapezoid (its two ring chords are parallel), so it is flat. h is the median unique edge length of
each supplied grid; H = h of D00 = 0.842516 m.

**Chart at the centre.** θ_c = 45°, ρ_c = 11 m, k = √(1 + (ρ_c/c)²); x = ρ_c (θ − θ_c), y = k (ρ − ρ_c),
orthonormal at the centre.

**Local twists D15, D30, D45.** r = √(x² + y²), s = clamp((r/H − 1.5)/2.5, 0, 1), turn α (1 − 3s² + 2s³);
(x′, y′) = (x, y) turned by that angle; θ′ = θ_c + x′/ρ_c, ρ′ = ρ_c + y′/k. A vertex whose turn is exactly zero
keeps its ring-meridian coordinates unchanged (no round trip through the chart), so the perimeter and every
untwisted vertex are bit-identical to D00. Witness: D00.

**Whole-patch twist W.** u = 2 min(θ, 90° − θ)/90°, v = 2 min(ρ − 6, 16 − ρ)/10, t = min(u, v, 1),
w = 3t² − 2t³; turn 30° · w in the same chart; boundary vertices (w = 0) unchanged. The fixture checks every
turned vertex stays inside the patch.

**Caps, as dimensionless cap/h rules (applied by the fixture script).** Tight: cap/h = the largest multiple of
0.0005 not above 0.75 × (largest r₀)/h. Loose: cap/h = the smallest multiple of 0.05 not below (the witness's
largest movement)/h + 0.01. D00 and W: cap/h = 0.02 and 0.25. The fixture run (two clean runs, identical):

| Case | cap/h | Label | Evidence |
|---|---|---|---|
| D00_c02, D00_c25 | 0.02, 0.25 | feasible, feasible | the input is its own witness (zero movement) |
| D15_tight, D15_loose | 0.0035, 0.55 | infeasible, feasible | 4 obstructing panels, largest r₀ 0.00531h; witness moves 0.516h |
| D30_tight, D30_loose | 0.0080, 1.05 | infeasible, feasible | 3 panels, 0.01121h; witness 1.022h |
| D45_tight, D45_loose | 0.0135, 1.55 | infeasible, feasible | 2 panels, 0.01816h; witness 1.507h. The input has 4 corners above 160° (worst 167.5°), admitted by the input rule |
| W_c02, W_c25 | 0.02, 0.25 | open, open | no panel obstructs (largest r₀ 0.00786h) and no witness: no expected answer |

That is **10 blind attempts**. A label the check cannot confirm stays in the ledger as **unlabelled** (the
attempt is still made and reported). **Minimum labelled set before the blind run:** the aligned control, at
least one non-trivial loose witness and at least one certified tight case (present). Caps are never moved
afterwards.

**Input rule (fixtures and command).** A sound record (finite coordinates, valid indices, every vertex used,
quads only); one piece, manifold, every vertex a single ring or fan of faces, an open disc (one boundary loop,
Euler 1); one consistent side against the surface normal (all triangles on one side; that side is then used by
the solver, Cobra's end checks and the independent check, as described in Part 2, item 2); convex
non-degenerate panels; no contacts. **Corner-angle and edge limits apply to outputs only**: an input that
breaks them is admitted and its breaches are reported.

**Output limits for the held-out run.** Flatness ε = 1e-10 (largest corner distance to the best-fit plane over
the larger diagonal); two-way fit ≤ 0.15h; edges ≥ 0.25h; corner angles in [20°, 160°]; movement ≤ cap;
**perimeter fixed: every boundary vertex bit-identical to the input's** (compared as stored bits, so −0.0 and
+0.0 differ); certificate guard 1e-8·h; solve limit 300 s. Straight mesh edges along the curved patch edges are
chords; the fit limit covers them.

## Part 1 — Verifier for the dome and the fixtures (checkpoint 1)

`scripts/increment16_verify.py` (draft written; 29 tests pass) adds to Increment 15's pieces:

1. **Strict record reader.** Only `v x y z` (three finite numbers), `f a b c d` (four positive integers, no
   slashes), comments and blank lines; anything else is refused with its line number. Before any geometry:
   coordinates are an N × 3 finite array, faces a non-empty M × 4 integer array in range, every vertex is used,
   and (for outputs) the faces and vertex count equal the input's.
2. **Distance to the bounded patch.** For a point with polar angle φ, the best patch angle θ* is φ if it lies
   in [0°, 90°], otherwise the end with the larger cos(θ − φ) (this holds for every ρ). With
   a = ρ_P cos(θ* − φ), the squared distance along that meridian has derivative 2h(ρ), where
   h(ρ) = ρ³/(2c²) + ρ(1 − z_P/c) − a. h′ has at most one positive zero, so [6, 16] splits into at most two pieces
   on which h is monotone; each sign change is found by bisection to the last bit. The candidates (these roots
   and both ends) are evaluated as **actual patch points in Cartesian coordinates**, and the distance is the norm
   of the coordinate difference (no nearly equal squares are subtracted: the review's point 1e-8 m off a meridian
   now gives 1e-8 m).
   **Error bound.** Each candidate's distance is the distance to a real patch point, so it can exceed the true
   distance and never undercut it, except by rounding (a few units in the last place of 20 m, below 1e-14 m).
   For a point within c/2 = 5 m of the patch the minimising stationary point is a simple root with h′ ≥ 1/2, so
   bisection places it to about 1e-14 m and the computed distance is within 1e-13 m of the true one. A point
   farther than 5 m has a computed distance of at least its true distance. The dome check is therefore offered
   only for fit limits up to **1 m**; a larger declared limit leaves the fit `unresolved`. The numerical
   allowance is **1e-9·h + 1e-12 m**: the absolute part covers these bounds whatever h is, and the relative part is
   four orders above them at this h.
   **Triangle distances** come as an interval: the upper end is the distance to Ericson's nearest point (a point
   of the triangle up to a few units in the last place of the coordinates, which the added rounding term covers);
   the lower end is the supporting-plane bound: for the unit vector m from
   that point to the query, every point x of the triangle has m·(p − x) ≥ min over the corners of m·(p − v),
   which is at most the distance; it equals the distance when the nearest point is right. An interval wider than
   64 rounding units (an ill-conditioned query, such as Codex's 10 m by 2e-7 m triangle) is recomputed in exact
   rational arithmetic. The candidate triangles always include the nearest one: the search radius is the
   nearest-centroid distance plus the largest centroid-to-corner distance, enlarged by 1e-9 of itself plus
   1e-12 m for rounding. Tests: the meridian point, roots just inside and outside an end, a tie between both
   meridian edges, metre and millimetre queries, the thin triangle, and well-shaped triangles.
3. **Two-way fit with a guaranteed bound.** Distance to a fixed set changes by at most the distance moved.
   - Panels → patch: both triangles of every face (split 0–2), on the barycentric grid with n = 16 per edge;
     every point of a sub-triangle is within the triangle's circumradius R / n of a sample, so the triangle's
     maximum lies in [sampled max, sampled max + R/n]. A straddling triangle is resampled with n doubled, up
     to 1024.
   - Patch → panels: a 128 × 128 grid of (θ, ρ) cells including the edges and corners; every point of a cell is
     within half of (outer ring arc ρ₁Δθ + the cell's meridian arc) of a corner (go along the ring to the nearer
     corner angle, then along the meridian to the nearer corner radius). A straddling cell is halved, up to six
     times.
   - Both cover bounds (R/n and the cell bound) are multiplied by 1 + 1e-12 for rounding.
   - **Pass:** upper + allowance ≤ limit. **Fail:** lower − allowance > limit. Otherwise, or if any value is not
     finite: **unresolved**, never a verified repair. The allowance is the numerical allowance plus the reference
     shift. **Bounded work:** batches hold at most 2¹⁹ query points and 2²¹ point–triangle pairs; the clock is
     checked before each refinement level is allocated and between batches; at most 20,000 exact recomputations
     are allowed. Reaching the time limit or that count stops the check as `unresolved` with no bound reported;
     the command also runs the check in its own process with a hard timer (Part 2, item 5). The worst
     location, the largest measured distance and the upper bound are recorded in each direction. A test sets the
     limit equal to the largest measured distance: without refinement it is unresolved; with refinement, finer
     samples find a larger distance and it fails.
4. **Open-disc topology**, **winding** on the input's side for both exported triangles of every face,
   **contacts** (Increment 15's check unchanged, with its exact fallback; its rule adopted explicitly: faces
   sharing no corner stay more than 1e-9·h apart and do not cross; faces sharing a corner or an edge meet only
   within 1e-6·h of it, and edges leaving a shared corner are trimmed by the exact fraction 2⁻²⁰ of their length;
   a test pins these constants), **flatness, panels, movement, certificate and perimeter** with the declared
   limits.
5. **Limits are validated:** fit, edge minimum and flatness finite and positive; angle minimum strictly between
   0° and 90° (the range is symmetric, [a, 180° − a], as the solver's and Cobra's end checks are); guard finite
   and not negative; cap finite and positive; h finite and positive.
6. **Tests (written):** brute-force distance; points along the normal; the inner chord's midpoint; both rings,
   both meridians, a corner, a tie; stability near an edge and an end; a peak between coarse samples inside the
   bound; a straddling case refined to the brute-force verdict and, without refinement, unresolved; a coverage
   gap (grid stopping at ρ = 15 m) failing patch → panels only; the strict reader; malformed records; −0.0 on the
   perimeter; a hole, a pinch, mixed and reversed winding; relaxed flatness and invalid limits; a stricter
   angle limit; metres and millimetres; the cap floor and gap; the approved dome recognised and a torus refused;
   units, scale, a moved control point and a shifted domain; the between-sample bump; a split end knot; the 0.9 nm
   shift; the thin triangle; a limit inside the interval; an interrupted check reporting no bound; the absolute
   floor at a tiny h; a file with two objects; bare surface, brep, flipped brep and trimmed brep.

`scripts/increment16_fixtures.py` (draft written) writes, for every layout, the exact grid `inputs/<layout>.obj`
(%.17g); the command's surface file `inputs/surface.3dm` (exactly one untrimmed NURBS surface, model units
metres, matched to the approved dome); the witnesses; `layout/` data; labels; a manifest of every file's hash; a
preview PNG; and, separately, `preview/<layout>.3dm` (surface and display mesh, for looking at only; never a
command input). Two runs are compared file by file, the surface file by content.

**Exit criteria 1:** two clean fixture runs identical (`.3dm` by content, PNG excluded); every input passes the
input rule; every label confirmed or reported as unlabelled, and the minimum labelled set present; the tests
above pass; the canonical suite passes; the fixture manifest's hash (which covers labels and witnesses) is
recorded in this file.

## Part 2 — Cobra: NURBS reference, projection, fixed perimeter, the supervised command (checkpoint 2)

1. **NURBS evaluation (`explore/reference.py`).** Rational and non-rational surfaces. The homogeneous splines
   (weighted points and weight) are evaluated with a one-sided Cox–de Boor recurrence that handles repeated
   knots (SciPy refuses second derivatives at the doubled knots of Rhino's circles); their derivatives above a
   direction's degree vanish. Evaluation works on any NURBS; projection is limited to the supported surfaces. The surface derivatives follow by the quotient
   rule, so a rational surface's pure second derivative can be non-zero in a degree-one direction. At a knot
   the right-hand piece is used (the left-hand one at the domain's end). **Parametric kinks are refused:** at
   every interior knot of multiplicity ≥ the degree, the left and right first derivatives across the knot line
   are compared. Times w² their difference is a polynomial of degree at most 2k on each span of the other
   direction, so it is checked at 2k + 1 Chebyshev points per span (ends included); a relative difference
   above 1e-9 is reported. (Such knots are refused for projection anyway in this increment.) Non-rational surfaces
   whose interior knots are repeated fewer times than the degree keep the existing SciPy path, so the P1c replay
   stays byte-identical. **One loader:** the command and the matcher both read the file with
   `increment16_verify.read_nurbs` (exactly one object; a surface, or a one-face brep for which `Brep.IsSurface`
   holds, read through its underlying surface); trimmed or multi-face breps are refused.
2. **Projection, local and honest** (written; 16 reference tests pass). Supported surfaces only: one refused
   for a seam (it meets itself across a domain edge with the same derivative, checked at 2k + 1 points per span)
   or an inner knot repeated degree times or more raises a projection error naming the reason. `project(P)` seeds
   from a fine mesh, runs damped Newton inside the domain (a step is kept only if the distance does not rise by
   more than rounding, so each point stays in its seed's basin), damped 1-D Newton along each of the four edges,
   and tries the four corners; the nearest qualifying candidate wins. **Qualifying** means evidence of a strict
   local minimum, with r = S − P and τ = |S_t|(1e-10|r| + 1e-12 L), L the control net's size (so it scales with
   the units): in a free direction |r·S_t| ≤ τ; on an edge either the derivative into the domain exceeds τ, or it
   is within τ and the direction counts as free; and the Hessian of |r|²/2 restricted to the free directions is
   positive definite (smallest eigenvalue above 1e-12 (|S_u|² + |S_v|²)). **At a knot where the second derivative
   can jump** (degree minus multiplicity below 2), this must hold with the pieces on every side (left and right in
   each direction the point lies on a knot); otherwise the candidate does not qualify and Newton's own candidate
   on the closer side wins. Non-finite values and zero-length tangents never qualify. A **projection error** is
   raised if no candidate qualifies, or if at the result a tangent is zero or not finite or
   |S_u × S_v| < 1e-12 |S_u| |S_v|. This is a **local** projection for the solver: a different span could be closer.
   That is why no repair is called verified without the independent check.
   **Normal side, pinned:** the command computes, for the input grid, the sign of each exported triangle's normal
   against the raw S_u × S_v at its centroid's closest point. All positive gives side +1, all negative −1, mixed
   refuses the run. The normals passed to the solver and to Cobra's end checks are side × S_u × S_v / |S_u × S_v|,
   and the independent check uses the same side against its analytic normal. On the dome, D00 faces up and the
   approved net's raw normal points down, so side = −1. Tests (non-held-out surfaces only, except the side test,
   which reads the approved net without running Cobra): a non-unit-weight surface after `.3dm` reload;
   derivatives against finite differences, one-sided at repeated knots; closest points on the interior, edges and
   corners against brute force; a point on a quarter cylinder's axis (a stationary point that is not a minimum)
   refused and one just off it projected to the nearer end; a cone apex (a zero tangent) refused; a quadratic
   surface whose curvature jumps at a simple knot, with points at the knot on the side where one piece is closer;
   a rational degree-one direction; a reversed surface (same points, opposite normals); a torus, a half
   cylinder with a doubled knot and a kinked surface refused; a bare surface and a flipped brep through the loader
   and the command with both grid windings (the side and the normals sent to the solver); the non-rational path
   and the P1c replay unchanged.
3. **`planarize/assess.py`.** `fixed_ids` passed to the solver, which leaves them out of its steps; wherever a
   grid leaves the solver (the acceptance test, every checkpoint, the results) the fixed rows are **restored
   from the input's stored bits** (adding a zero step turns −0.0 into +0.0); the end checks require them
   bit-identical. Tests: a fixed vertex with a −0.0 coordinate survives an actual solver step, the
   checkpoint, recovery and the OBJ round trip; a solve that moves interior vertices with the perimeter fixed, in
   metres and in millimetres, has its fixed coordinates checked bit for bit before acceptance, in the
   checkpoint and after recovery.
4. **Increment 15's A7 findings repaired**, with regressions: the deadline guard placed after argument
   preparation (right-hand side, checkpoint record) and immediately before each call, so work starting after
   preparation cannot cross the deadline unseen; an early failure after publication but before the completion
   marker recorded as **error** (not a limit stop), with any checkpoint kept and named. Increment 15's tests for
   a blocked supervisor and inherited signal state stay with Increment 15's runner; the command's supervisor
   repeats its mechanisms and is tested directly. **The stop cause is recorded as
   it happened:** which deadline fired (the 300 s solve timer, counted from the solve-start marker, or the 360 s
   launch watchdog, counted from launch: a solve that starts 90 s late is stopped by the watchdog after 270 s and
   is recorded as such), the signal or exit code, and whether the reported grid came from publication or from a
   checkpoint. Tests force the watchdog first, the solve timer first, and the verifier's own time limit.
5. **The command, `scripts/cobra_assess.py`** — the one supervised command both entry points use:
   `cobra_assess.py --surface S.3dm --grid GRID.obj --units m|mm|cm --cap … --fit … --edge-min … --angle-min …
   --flatness … --perimeter fixed|free --out NEW_FOLDER`.
   - **Files.** `--surface`: a `.3dm` holding exactly one object, an untrimmed NURBS surface or one-face brep;
     anything else refuses the run. `--grid`: the exact record, read by the strict reader. The `.3dm`'s model
     units must equal `--units`.
   - **Units.** The files, the limits and every output are in the declared units. Lengths are given either as a
     multiple of h (`0.02h`) or in the declared units; the report states the units of every length; the result
     OBJ and display `.3dm` use the declared units. **The solver works in metres** (found while building: several
     of Cobra's solver tolerances are absolute lengths in metres, so a millimetre model solved as it stands
     follows a different path; a test records the difference): the command divides the coordinates, the
     surface's control points and the limits by the unit scale, solves, multiplies the result back, and restores
     every fixed vertex's stored bits from the input, so fixed coordinates come back bit-identical. The dome check
     divides coordinates by the unit scale (m 1, mm 1000, cm 100) for distances only and compares the perimeter
     on the stored bits.
   - **Limits.** Validated as in Part 1 item 5; the angle range is symmetric. **The time limit is fixed at
     300 s** for this demo (with the 2 s save margin and 360 s launch watchdog); there is no flag for it.
   - **Run.** The solve runs in the supervised process; then the independent certificate, the surface match and
     the check where available, with the declared limits; then the state from the rules above. Outputs:
     `report.json` (Cobra's raw status and record, the certificate, the match record, the check's verdict and
     evidence, the state, and the solve, rebuild and check times separately), `result.obj` (exact record) and
     `result.3dm` (the display layers). Errors still write a report and hash whatever was produced.
   - **The independent check runs in its own process** after the solve, with the bounded work of Part 1 item 3
     and a hard 600 s timer (a signal, then a kill, as for the solve), so a blocked check cannot strand the
     attempt. The quick, definite parts run first (winding, panels, flatness, movement, perimeter, contacts) and
     the fit last, and the check saves its partial record after each part. Reaching the limit keeps the saved
     grid, every part completed and the stop cause; the check's verdict is `fail` if a completed part failed,
     otherwise `unresolved`; and **the full state table applies** (a certificate that holds still gives rule 5
     or 9; a definite miss gives rule 7 or 12). The check's time limit and work limits are recorded with the
     solve settings. **Replay:** `--verify` keeps a recorded time-limited check as recorded, recomputes its
     completed parts and checks they agree, and separately runs a fresh audit bounded at 3600 s, reported beside
     it as "audit after the run" (it may finish on another machine or load). The recorded state is never replaced
     by the audit.
6. **The Rhino script, `rhino/cobra_assess_rhino.py`**, for Rhino 8 on macOS, run from Rhino's Script Editor
   (Python 3). It launches the command with the interpreter named by absolute path in its settings (default:
   the `facade-copilot` environment's `bin/python`) and never imports Cobra itself. The designer selects one
   surface and one quad mesh and states the limits. The script writes the surface alone to a `.3dm` in the
   document's units, and the mesh's double-precision vertices (RhinoCommon) to an OBJ in Rhino's face order,
   refusing a mesh with triangles or n-gons rather than converting it. It then calls the command, imports
   `result.obj` as **one** double-precision mesh (`Mesh.Vertices.UseDoublePrecisionVertices`) plus the display
   layers, then **reads that same object back from the document by its id** and writes it as `imported.obj`, in
   Rhino's double-precision coordinates and the original face order. It compares that file's faces and every
   vertex's bits with `result.obj`, and its fixed vertices with the exported input, and reports the largest
   vertex difference as the display error, which must be within 1e-6·h. Its file writing and reading are plain
   functions tested outside Rhino; a test also checks that one run adds exactly one result mesh.
7. **Tests.** Equivalent metre and millimetre inputs (surface and grid scaled by 1000) give the same state, the
   same face order, bit-identical fixed vertices and result coordinates equal after scaling to 1e-9·h. The OBJ
   written for Rhino and read back is bit-identical. Refusals cover ambiguous files, unit mismatch, invalid
   limits, a time-limit flag and non-quad meshes. Fixed and free perimeter go through acceptance, end checks and
   checkpoint recovery. In one case Cobra claims a repair and the check rejects it, and the state must not say
   "verified". A reference moved by 1 mm makes the check "not available". Every rule of the state table is
   exercised on small non-held-out cases, and the display layers are checked for their contents (face indices,
   worst-value points, cap floors and gaps).
8. **Rehearsal before freezing** (non-held-out, through the same command): a rational cylinder patch (a
   quarter turn, no inner knots) with a local twist, in millimetres, fixed perimeter.

**Exit criteria 2:** tests and the canonical suite pass; the P1c replay is byte-identical; the rehearsal
recorded; the frozen plan for the 10 held-out attempts is written before any held-out run.

## Part 3 — The blind run (checkpoint 3a), then the demo in Rhino (checkpoint 3b, the milestone)

1. **Freeze.** `scripts/increment16_dome.py --freeze` copies, per case, only `surface.3dm` and the case's grid
   OBJ into the run folder. It records their hashes, the fixture manifest's hash (which covers labels and
   witnesses), the resolved command line, the environment (Python and library versions), the supervisor
   settings (300 s, 2 s, 360 s) and the hashes of every source file involved. Labels and witnesses stay in the
   fixture folder, which the case processes are never given.
2. **Run.** `--run` refuses to start if any hash has changed. It runs each case once through `cobra_assess.py`,
   writes the attempt ledger before each launch, and never reruns. Outputs are hashed even after an error.
3. **Seal and verify.** `--seal` and `--verify` refuse a changed hash or an incomplete ledger **before** reading
   labels, then check the labels and witnesses against the frozen manifest hash. `--verify` recomputes every
   metric, certificate face list, state and classification from the saved inputs and outputs, and must agree
   with the sealed record on attempt status, face lists, metrics and classifications.
4. **Checkpoint 3a (the blind run) passes** when all 10 attempts are recorded once with complete evidence and
   the replay agrees. A missed known repair is an honest result. An error or a contradiction does not block the
   record if it is **auditable**: its report names the stop cause and lists exactly which evidence is
   unavailable and why. It is listed as a finding and cannot serve as a display example. An **unexplained**
   missing file or metric (absent without such a record) fails the record check.
5. **Checkpoint 3b (the milestone) passes** only with live Rhino runs that qualify (needs the user to allow
   the Rhino tools in `.claude/settings.json`). The held-out cases are run again from
   `rhino/cobra_assess_rhino.py`, budgeted separately. **Like for like first:** before any comparison, the files
   the Rhino script exported must equal the frozen case: the surface's degrees, knots, weights and control points
   bit for bit, the units, the indexed faces, every vertex's bits and the resolved limits. A run whose export
   differs is a **diagnostic run**: it is recorded, but it never counts for the milestone. Comparison rule, fixed
   now: a case that finished before its deadline in both runs must give the same state and bit-identical result
   coordinates; a case that reached its deadline in either run is compared on state only, and any difference is
   reported. Every live run, deadline or not, gets its own geometry and display checks (`imported.obj` against
   `result.obj` and the exported input, as in Part 2 item 6).
   **Which runs count.** The milestone needs a **verified repair** and **the limits rule out a repair**, each from a
   like-for-like held-out export that passes its live checks. **The search found no qualifying repair** is shown
   live only if a held-out case produced it honestly (rule 12 or 13); otherwise the record says the held-out run
   did not produce one, and that state is covered by the tests only (the user's choice on 2026-11-27). If a
   required outcome has only diagnostic runs, 3b stays **pending**.
   **The live acceptance record** keeps, for each counted outcome: the case; the exported inputs; what was
   selected and typed; those comparisons; and captures of the input layer alone, the result layer alone and each
   evidence layer alone, each naming the outcome it supports and the panel indices or worst-value points it
   shows. **Before the live review** the saved model is opened and checked: every recorded view (at least one
   whole-model view per layer, plus close-ups) shows the whole grid and every affected feature (Increment 15's
   close-ups once hid hundreds of failing panels although the layers were right). If any of this is missing, the
   milestone is **pending**; if Rhino access is the blocker, the user gets numbered steps.

**Exit criteria 3:** 3a passed and reviewed; 3b passed and reviewed, or recorded as pending with the reason;
results and interpretation in this file; records updated. The milestone commit follows 3b. If 3b is blocked on
Rhino access, the user is asked whether to commit 3a's record meanwhile.

## Budget and stop rules

- Compute: 10 blind attempts × at most 300 s solve + 600 s check; the rehearsal and the Rhino repeats are
  budgeted separately (the same limits per run).
- **Three repair rounds per milestone** (user, 2026-10-25); a further round only with the user's approval.
- No network, installs, pushes or loosening of limits. All geometry here is analytic and public.

## Build record (checkpoints 1 and 2), 2026-11-27

Built after review 6, as the user decided ("narrow, fix, then build"). Review 6's three findings marked "before
the blind run" are fixed; its fourth (a bit-exact path into Rhino) is built into the Rhino script.

| Review 6 finding | What was done |
|---|---|
| 1. A flat panel far from the origin was certified as obstructing | Both certificates (Cobra's `obstruction.py` and the verifier) now measure each panel from its own first corner before centring, and a face whose margin lies within a rounding band of 256 units in the last place of (D₀ + cap) is not certified. The verifier's flatness and plane measurements use the same corner-relative frame. Tests: Codex's exactly flat quad near z = 2³⁰ m is not certified by either; a warped quad keeps its bound after translation |
| 2. The state after a verifier timeout | The check saves its partial record after each part; a stopped check keeps every completed part, and the full table applies (tests for rules 5, 7 and 9 after an interrupted check) |
| 3. Work limits before allocation | Panel samples are tiled when one triangle exceeds 2¹⁹ points; point–triangle pairs are counted before they are collected and taken in pieces of at most 2²¹; the reverse refinement builds its next level in chunks. A test with budgets of 600 points and 50 pairs gives exactly the same fit |
| 4. A bit-exact Rhino input path | `CobraLoadFrozen` copies the frozen surface into the document and builds the selectable mesh from the frozen OBJ with double-precision vertices, then reads it back by id and checks every bit and the face order before anything runs. Needs the live session |

Also found and fixed while building:

- **Units.** Cobra's solver tolerances are absolute lengths in metres, so the same grid in millimetres gave
  coordinates 7e-8 m different. The command now solves in metres (Part 2, item 5); metre, centimetre and
  millimetre runs now agree to 1e-9·h.
- **Increment 15's A7 findings.** The solver checks its deadline after building the sparse system's right-hand
  side and after building a checkpoint's contents, immediately before the call. A test confirms the old order
  started the solve after the deadline. An error after publication but before the completion marker is recorded
  as `error`, with the checkpoint named, never as a limit stop.
- **Repeated knots.** SciPy refuses second derivatives at Rhino's doubled circle knots; a one-sided Cox–de Boor
  recurrence replaces it for rational surfaces and repeated knots (projection still refuses those surfaces).

Files: `scripts/increment16_verify.py`, `scripts/increment16_fixtures.py`, `scripts/cobra_assess.py`,
`scripts/increment16_dome.py`, `rhino/cobra_assess_rhino.py`; changed `src/facade_copilot/explore/reference.py`,
`planarize/assess.py`, `planarize/constrained.py`, `planarize/obstruction.py`. Tests:
`tests/test_increment16_verify.py` (32), `test_increment16_reference.py` (16 with `test_explore.py`),
`test_increment16_cobra.py` (6), `test_increment16_command.py` (27), `test_increment16_rhino.py` (4),
`test_increment16_runner.py` (5).

**Rehearsal** (non-held-out; `runs/increment16_rehearsal_20261127a`): a quarter cylinder of radius 3,000 mm with
a 12° local twist (40 panels), in millimetres, cap 0.5h, fixed perimeter. Cobra found a repair (flatness
5e-15, largest move 0.085h, panels → surface fit 18 mm, 30 kept steps, 25 s); every fixed vertex bit-identical;
state rule 8, "repair claimed by Cobra, not verified", because only the dome has an independent check.

**Fixtures** (checkpoint 1 evidence): `runs/increment16_fixtures_20261127a` and `…b`, built from clean, compare
identical on all 23 files (the surface file by content). All ten labels reproduce: 5 feasible, 3 infeasible
(4, 3 and 2 obstructing panels), 2 open. Every input passes the input rule, side +1 against the analytic upper
normal; D45 has 4 panels with corners above 160° (worst 167.52°), admitted. The fixture manifest's SHA-256 is
`b51df9d53c029889c0925011e6f1c93dea404827365e72e74d42910e6482b704`; it covers `labels.json`, `cases.json` and the
witnesses. **P1c replay** (`runs/increment16_p1c_replay_20261127a`): all three cases byte-identical to the saved
run, with the changed solver.

### After the checkpoints 1 and 2 review (2026-11-27)

Codex failed both checkpoints with five items to fix before the blind run. Under the user's standing decision the
build goes ahead; all five are fixed, with tests:

| Item | Fix |
|---|---|
| 1. The check's deadline was not enforced when its record was accepted (a 604 s pass counted; an unexpected kill was called a timeout; an undecided fit could be listed as a failed limit) | The check writes start and finish markers; its hard timer fires at exactly 600 s and its own fit deadline is 2 s earlier. A record counts only if its finish marker is within the limit; otherwise only the parts finished by then are kept, each part carrying its finish time. The stop cause is recorded as it happened (its own timer, the supervisor, another signal, an error). An undecided fit is listed as unresolved, never as a failed limit. Replay judges a stopped check from its files with the same function |
| 2. A late publication could be accepted, and could leave `result.obj` in place | A publication counts only if its finish marker beats both the solve timer and the launch watchdog. Every ineligible file is moved out of the normal result path. A failed rebuild from the checkpoint is recorded as an error |
| 3. `--verify` did not compare the whole sealed outcome | Seal and replay build each row with one function. Replay rebuilds the attempt status from the case files, recomputes the certificate, the surface match, the check (or judges a stopped check from its files) and the state. It then compares the whole sealed row, the report and the ledger. It also checks that each staged input and the resolved cap, units and supervisor settings match the frozen plan, and checks the witnesses at seal. A doctored report (display text, attempt status) is refused even with every hash rewritten |
| 4. Refinement allocations exceeded the budgets | Barycentric weights are generated in pieces of at most the point budget (rows split too); the reverse refinement is depth first over chunks of at most 2¹⁹/9 cells; one point's long candidate list is split by the pair budget. A test with budgets of 18 points and 40 pairs checks every query |
| 5. The labels and witnesses were readable by the case processes | This session cannot start processes in an operating-system sandbox (`sandbox-exec` is refused). The run therefore moves `labels.json` and `witnesses/` into a folder with a random name for the length of the attempts (printed to the console only), puts them back afterwards and checks their hashes; a test confirms they are absent while each case runs. **Disclosed limit:** the case processes run under the same account, so this is separation by placement, not by permission; no code path of the command reads either file |

Also fixed: a changed face order is now a definite `fail` (it went to rule 8, not 7); the verifier refuses a cap
that is not finite and positive; the display adds the line from an uncovered surface point to the nearest panel
point. **Still to disclose beside the results:** Cobra's own certificate can flag an extremely slender, exactly
planar quad (the independent one does not); the seam filter needs matching end derivatives; the display shows
contact failures as both panels, without the nearest points; the far-point limit of the fit interval (review 6).

**Final fixtures** (with the final verifier; the witness checks' clock readings are left out of the labels so
builds stay reproducible): `runs/increment16_fixtures_20261127c` and `…d` compare identical on all 23 files; all
ten labels unchanged. The frozen run uses build c, manifest SHA-256
`a6597ee751b5b372efa4a1b7b3b9b275a6d844f18e733b36ffb7883e4d7a176f`. Tests before the freeze: the canonical suite,
907 passed (`runs/increment16_suite_20261127a.log`); the Increment 15 and 16 tests on the final code, 200 passed
(`runs/increment16_tests_20261127b.log`).

## Results — the blind run (checkpoint 3a), 2026-11-27

Run folder `runs/increment16_dome_20261127a` (plan SHA-256 `be4ec04f…816973fa`), frozen from fixture build c. All ten
cases were attempted once, in order, through `scripts/cobra_assess.py`; the labels and witnesses were held away
from the fixture folder for the length of the attempts and put back, hash-checked, afterwards. Every attempt
**completed** inside its limits (no stop by a timer, no error); every result was published by the case process
itself. Seal: record complete, and the independent certificate's panel lists equal the labels' in all ten cases.
**Replay** (`--verify`, `runs/increment16_dome_20261127a_verify.json`): no errors and no warnings. It rebuilt every
attempt status from the case files and recomputed every certificate, surface match, independent check and state.
It found every field of the sealed rows equal to the recomputation, and the report's and ledger's attempt status,
state and rule equal as well, in all ten cases. **Codex checkpoint 3a review: PASS**, with the corrections below
applied.

| Case | cap/h | Label | State shown (rule) | Cobra | Reading |
|---|---|---|---|---|---|
| D00_c02 | 0.02 | feasible | Verified repair (6) | repair_found | known repair verified |
| D00_c25 | 0.25 | feasible | Verified repair (6) | repair_found | known repair verified |
| D15_tight | 0.0035 | infeasible | The limits rule out a repair (9) | ruled_out | obstruction certified |
| D15_loose | 0.55 | feasible | Verified repair (6) | repair_found | known repair verified |
| D30_tight | 0.008 | infeasible | The limits rule out a repair (9) | ruled_out | obstruction certified |
| D30_loose | 1.05 | feasible | Verified repair (6) | repair_found | known repair verified |
| D45_tight | 0.0135 | infeasible | The limits rule out a repair (9) | ruled_out | obstruction certified |
| D45_loose | 1.55 | feasible | Verified repair (6) | repair_found | known repair verified |
| W_c02 | 0.02 | open | The search found no qualifying repair (12) | no_repair_found | open: no qualifying repair found |
| W_c25 | 0.25 | open | The search found no qualifying repair (12) | no_repair_found | open: no qualifying repair found |

**What Cobra returned, measured by the independent check** (warp = largest corner distance to the best-fit plane
over the larger diagonal; kept steps exclude the final rejected one):

| Case | Solver stop, kept steps, solve time | Peak warp | Panels over 1e-10 | Largest move | Independent check |
|---|---|---|---|---|---|
| D00_c02, D00_c25 | converged at the seed, 0, 16.07 s and 15.39 s | 5.6e-16 | 0 | 0 | pass |
| D15_loose | converged, 28, 73 s | 3.9e-13 | 0 | 0.143h | pass |
| D30_loose | converged, 32, 93 s | 5.9e-16 | 0 | 0.303h | pass |
| D45_loose | converged, 34, 86 s | 6.9e-13 | 0 | 0.383h | pass |
| D15_tight | no acceptable step, 12, 58 s | 3.1e-3 | 303 | 0.003500h (just below the cap) | fail: flatness |
| D30_tight | no acceptable step, 6, 31 s | 5.9e-3 | 282 | 0.007996h (just below the cap) | fail: flatness |
| D45_tight | no acceptable step, 12, 59 s | 9.2e-3 | 284 | 0.013499h (just below the cap) | fail: flatness; corner angles on faces 181, 202, 218, 247 |
| W_c02 | no acceptable step, 8, 40 s | 4.4e-3 | 384 | 0.0199h | fail: flatness |
| W_c25 | no acceptable step, 14, 65 s | 4.6e-3 | 384 | 0.249998h (just below the cap) | fail: flatness |

**Fit, in h** (largest measured two-way distance to the bounded patch; the guaranteed lower and upper ends; the
limit is 0.15h). The upper ends all sit just below the limit because refinement stops once the limit is proved;
they show the pass, not how close. Codex's separate fit calculation also cleared the limit on all five repairs,
with a largest upper bound of 118.1 mm against 126.4 mm allowed.

| Case | Largest measured | Lower end | Upper end |
|---|---:|---:|---:|
| D00_c02, D00_c25 | 0.011522 | 0.011522 | 0.149847 |
| D15_tight | 0.016282 | 0.016282 | 0.149998 |
| D15_loose | 0.041213 | 0.041213 | 0.149999 |
| D30_tight | 0.026580 | 0.026580 | 0.149970 |
| D30_loose | 0.074271 | 0.074271 | 0.149994 |
| D45_tight | 0.040744 | 0.040744 | 0.149997 |
| D45_loose | 0.112023 | 0.112023 | 0.149994 |
| W_c02 | 0.020435 | 0.020435 | 0.149999 |
| W_c25 | 0.072575 | 0.072575 | 0.149973 |

Every returned grid keeps all 80 perimeter vertices bit-identical to its input, with the indexed faces unchanged.
The input side was −1 in every case (the approved net's raw normal points down; the grids face up), and the
normals sent to the solver were turned accordingly. The exact grids are the result OBJs; the `.3dm` display
meshes round coordinates, by at most 0.721 µm. Independent checks took 3.9–6.0 s each (the geometry itself
3.2–5.2 s). The five repairs equal the best qualifying grid saved in the checkpoints (for D00, the unchanged seed);
the other five equal the last kept grid.

**Interpretation.**

- **Verified repairs (5 of 5 known).** Cobra repaired every feasible case, and the independent check confirms each
  repair against every declared limit, including the guaranteed two-way fit bound and the fixed perimeter. The
  three loose repairs moved far less than the known witnesses (0.143h, 0.303h and 0.383h, against witness moves
  of 0.516h, 1.022h and 1.507h). Cobra found different flat grids, closer to the supplied one, rather than
  rediscovering the ring-meridian grid. D45_loose has the largest measured fit distance, 0.112h.
- **Obstructions (3 of 3 certified).** In every tight case Cobra's own obstruction check named the same panels
  as the independent certificate (4, 3 and 2 panels), and the state shown is the geometric reason, with each
  panel's necessary cap floor and gap in the report. Cobra's search still ran and returned its attempt; that
  attempt's largest move is just below the cap and it remains warped (warp 3.1e-3 to 9.2e-3, on 303, 282 and 284
  panels), as the certificate says it must.
- **The whole-patch twist (open).** At both caps the search stopped after 8 and 14 kept steps ("no acceptable
  step", well inside the 300 s budget) with all 384 panels still warped (warp 4.4e-3 and 4.6e-3). No certificate
  holds and no witness is known, so whether a repair exists is still open: this is an honest "search found no
  qualifying repair", not a proof. At 0.25h the attempt's largest move is just below the cap. These two cases give the milestone its
  held-out example of the third outcome, so the live demo does not need a fallback.
- **Speed.** Solves took 15–93 s; none came near the 300 s limit.

**Disclosed beside the results** (none changes a verdict above):

- The case processes ran under the same account as the runner, so the labels' separation was by placement (a
  holding folder), not by permission. No code path of the command reads them.
- Limits found in earlier reviews, all outside the frozen inputs: Cobra's own certificate can flag an extremely
  slender, exactly planar quad (the independent certificate does not); the seam filter needs matching end
  derivatives; a large change in a surface's parameter scale can make projection fail; and the fit interval's
  lower end is unreliable at extreme distances (review 6).
- The display shows each obstructing panel and each failing panel. Each panel's cap floor and gap are in the
  report only. For a contact failure the record keeps the touching face pairs and a distance summary, not the
  contact points (no held-out result failed the contact check).

**Checkpoint 3b (the live demo in Rhino) is pending:** it needs the Rhino tools enabled in
`.claude/settings.json`, then `CobraLoadFrozen` and `CobraAssess` on held-out cases of each outcome (D15_loose or
D00 for a verified repair, D15_tight for the ruled-out reason, W_c25 for the search that found none).
