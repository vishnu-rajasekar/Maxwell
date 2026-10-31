# Increment 12 — P5a: from a direction field to a quad mesh

**Specification, draft 6 (2026-10-29). Class B. FROZEN** (2026-10-30) after
Codex readiness review 4 (READY, no required changes; a narrow extra round
approved by the user after reviews 1–3 said NOT READY; verbatim in
`.agents/review-log.md`). One non-blocking wording point from that review
was applied after READY (what the "quantisation setting" really is, step
"Saved evidence"). **Amendment 1** (2026-10-30, found while building, before
any planned case ran; Codex ACCEPTED) changes what is passed to the
integration on nets that are not perpendicular. **Amendment 2** (same day,
same stage; Codex ACCEPTED after one repair) applies a fixed repair at domain
corners that the extracted mesh is missing.
No gate, case, limit or budget changed. Run on 2026-10-30; see Results. Moved
ahead of P2 by the
user on 2026-10-28 (`.agents/RUN_PLAN.md`). P1c passed its implementation
review on 2026-10-29.

Draft 4 answered readiness review 1 (NOT READY, R1–R11); draft 5 answers
readiness review 2 (NOT READY, four changes: boundary identity, hidden
numerical failures, the gate definitions, the stiffening evidence). Both
verdicts are verbatim in `.agents/review-log.md`; the answers are listed
at the end. The main
changes: the controls use each surface's own known flat-quad net as the
field, not its curvature lines (T2's known net is not its curvature net);
solving the extracted meshes is reported with unknown feasibility, not
promised; one integration route (stiffening, whose round 0 is the plain
library); no edge collapsing (a quad that breaks a panel limit at the start
becomes two triangles); exact rules for folds, checks, budgets and the
saved evidence.

## Why

Every roof attempt so far flattened the architect's grid, or kept one
family of its lines exactly and computed the other (Increment 06: the
partner direction collapsed onto the kept lines in saddle areas, minimum
angle 0.07°). P1c showed that the frozen P1 solver solves every verified
feasible case from a disturbed start, while starts with no known answer
(T5 turned, T6, the roof) stall near 1.5–2.5e-2. Tools that make flat-quad
meshes on strongly curved surfaces (EvoluteTools T.MAP + PRO; Tao, Yang &
Deng, AAAI 2026) instead design a direction field whose two directions are
a conjugate pair (the pair flat quads can follow), integrate it into a
seamless parametrisation, extract the quad mesh, and only then flatten.

Cobra has never run this pipeline. P5a builds it with Directional and
hands the result to the P1 solver. It does not claim that P1c's stalls
were caused by direction, and it does not complete the user's longer aim
(a conjugate field shaped by design intent); that is P5. It answers two
narrower questions: does the pipeline produce valid, fold-free quad meshes
on surfaces whose flat-quad net is known, and how do the solver's results
on such field-made starts compare with P1c's?

## Earlier observations (unreviewed, 2026-10-28)

The session notes in `.agents/RUN_PLAN.md` ("P5a evaluation notes") record
exploratory runs that were not planned in advance, not reviewed, and whose
Python probes and inputs were lost; only the C++ drivers survive. They
reported, for T2 with a curvature-direction field, 165 quads and no folded
triangles, and for the roof 87–104 folded and 8–12 zero-area triangles out
of 17,280 for every field tried, with the mesher stopping. Those counts
used the old driver's measure (A < 0 and A exactly 0), which differs from
the official measure below. They saw the roof and T2, so neither is an
untouched test. They suggest that fold-free integration is a **necessary**
target on the roof; they do not show it is the only obstacle or that it
would be enough. A perfectly regular triangulation also stopped the mesher,
which is why the triangulation below is jittered.

Source facts at the pinned commit (checked 2026-10-29): Directional's
`integrate` rounds the integer unknowns one at a time to the nearest
integer and re-solves, with every edge weight fixed at 1 (`edgeWeights` in
`integrate.h`). Its older injectivity-preserving rounding
(`Deprecated/iterative_rounding.h`) is commented out and needs the
separate SaddlePoint library, older libigl calls and a field
(`localInjectivity`) that the current `IntegrationData` no longer has. It
is **not used** in this experiment; neither is libigl's MIQ.

## Cases

| Group | Surfaces | Field | Role |
|---|---|---|---|
| K (controls) | T1, T2, T3, T4, T5 | the known net's directions | gated pipeline checks; solve reported |
| C (curvature) | T2, T3, T4, T5, T6, roof | curvature directions | reported |
| B (intent) | roof | curvature + roof sides | reported |

T3's curvature field uses the T3 rule below, so its C case equals its K
field; it is still run and reported as its own case. Twelve cases in all,
each run exactly once. Public cases (all but the two roof cases) go to
`runs/increment12_p5a_<date>`; the roof cases go to a separate folder
`runs/increment12_p5a_roof_<date>`, local only, never published or staged.

## Inputs and tools

- **Surfaces:** P1c's `Surface` classes (`test_surfaces.py`, unchanged) on
  their own parameter domains; the roof as `NurbsReference.from_3dm` of
  `tests/rhino/BaseSrf.3dm` on its NURBS domain, in metres.
- **Directional** at full commit `25738730958f0bfa68289ae628a5cd3c4b719d61`
  (2026-07-01), MPL-2.0, already in `runs/_tools/Directional` (git-ignored,
  kept out of `facade-copilot`). `build.sh` no longer clones: it refuses to
  build unless the clone exists, `HEAD` equals that commit and
  `git status --short` is empty, and it records the compiler version and
  the SHA-256 of each built program. No new download is part of P5a.
- **Build:** Apple clang, `-std=c++20 -O2 -DNDEBUG -DUSE_GMP_ENABLED`, GMP
  from `/usr/local`. NDEBUG turns off all of Directional's assertions; the
  checks they did that this experiment relies on are re-done explicitly
  by the drivers (steps 2–4).
- **Licences recorded:** Directional MPL-2.0; its bundled Eigen MPL-2.0
  with the third-party notices in its `COPYING.README` (kept with the
  inventory);
  the copied libhedra OFF writer MPL-2.0 (header kept); GMP LGPL-3.0 or
  GPL-2.0 (dual), linked for exact meshing; the modified `integrate.h` copy
  MPL-2.0 with its header and a notice of the change. No GPL-only part.
  Shipping any of this is a separate decision (P7).
- **Target panel edge t:** T1–T5, the median edge of the P1c known grid;
  T6, the median edge of its P1c parameter grid; the roof, 2.5 m.
  `lengthRatio = t / (bounding-box diagonal of the triangulation)`.

## Step 1: the triangulation

1. **Counts:** `nu = ceil(Lu / 0.6) + 1`, `nv = ceil(Lv / 0.6) + 1` (metres),
   where Lu is the mean 3D length of the three u-lines at v = v0, (v0+v1)/2,
   v1, each measured as a 201-point polyline; Lv likewise. Grid points
   `u_i = u0 + i·Δu`, `v_j = v0 + j·Δv`, uniform.
2. **Jitter:** `rng = numpy.random.default_rng(17)`. First, for interior
   points in order i = 1…nu−2 (outer), j = 1…nv−2 (inner):
   `(du, dv) = rng.uniform(-0.25, 0.25, 2) * (Δu, Δv)`. Then boundary
   non-corner points, one draw each `rng.uniform(-0.25, 0.25)` times the
   spacing along that side, sides in this order and direction: v = v0 with
   i increasing; u = u1 with j increasing; v = v1 with i decreasing;
   u = u0 with j decreasing. Corners do not move.
3. **Triangles:** each cell (i, j)–(i+1, j)–(i+1, j+1)–(i, j+1) splits
   along the diagonal shorter in 3D; on a tie (equal to 1e-12 relative),
   along (i, j)–(i+1, j+1). Triangles are oriented so their normal agrees
   with the surface normal at their parameter centroid.
4. Points are placed by S(u, v). Each vertex keeps its (u, v), its side
   (0: v = v0, 1: u = u1, 2: v = v1, 3: u = u0) and whether it is a corner.

## Step 2: the field and its checks

Per triangle, at its parameter centroid, two tangent directions projected
into the triangle's plane and normalised:

- **K field:** Su and Sv (the known net of T1–T5: P1c's known grids are
  parameter grids). Both as constraints, weight 1, on every triangle.
- **C field:** the principal directions (analytic derivatives, or the NURBS
  frame for the roof), with clarity a = |k1 − k2| / (|k1| + |k2|) (a = 0
  when the denominator is 0). Both directions as constraints with weight
  `a²` on every triangle with a ≥ 0.05; none on the others. **T3 rule:**
  the sphere band has a = 0 everywhere, so its constraints are Su and Sv,
  weight 1 (meridians and parallels are its curvature lines).
- **B field (roof):** the C constraints, plus for every triangle with a
  vertex on a side, for each side it touches, the side's unit tangent at
  the point of that side nearest the triangle's 3D centroid (sides sampled
  at 2,001 uniform parameter values, so this is the tangent of the nearest
  segment) and its in-plane perpendicular, weight 1 each.

Design: `polyvector_field` with N = 4, `wSmooth = 1`, `wRoSy = 0`. It
returns nothing and its solver check is an assertion (removed by NDEBUG),
so the driver checks the solve itself: with the field data's own
`totalLhs`, `reducedDofs` and `totalRhs`, the residual
`‖totalLhs·reducedDofs − totalRhs‖₂ / ‖totalRhs‖₂` must be finite and
≤ 1e-8, and every entry of `reducedDofs` finite; otherwise `FIELD_ERROR`.

Conversion to vectors: the `CartesianField` version of `polyvector_to_raw`
discards the root solver's result and always returns true, so the driver
calls the **matrix version** `polyvector_to_raw(pvField.intField, 4,
roots, signSymmetry = true, normalizeRoots = false, rootTolerance = 1e-8)`
and stops on a false return (`FIELD_ERROR`). Every root must be finite and
non-zero; only then are the roots normalised to unit length (in the
driver). The four vectors per triangle must be in anticlockwise order about
the triangle normal (u, v, −u, −v); otherwise `FIELD_ERROR`.

**Directions to gradients (Amendment 1).** Directional's `integrate` targets
each vector as the *gradient* of a panel function, so panel lines run
perpendicular to it. To make panel lines run along the designed directions
(û, v̂), each triangle's stored vectors are the unit **dual pair**: û* = v̂
turned −90° and v̂* = û turned +90° (so û*·v̂ = 0 and v̂*·û = 0), in the order
(û*, v̂*, −û*, −v̂*), which stays anticlockwise. On a perpendicular pair
this returns the same vectors. They are stored with `set_intrinsic_field`.
The residual, the root result and the smallest root length are saved.

`principal_matching` then gives the matching and the cycle indices.
Directional stores **N × index** (an integer); the reported index is that
number divided by 4. **Explicit index check (replaces the assertion NDEBUG
removed):** the driver recomputes, for every cycle, `(basisCycles·effort +
N·cycleCurvature) / 2π` exactly as `effort_to_indices.h` does, and its
distance to the nearest integer. Any interior cycle with distance > 1e-6
stops the case (`FIELD_INDEX_ERROR`). Boundary-loop cycles are listed
separately with their distance and are allowed to be non-integer (the
field is not aligned to the boundary). Interior singular vertices are
counted with their indices.

## Step 3: integration with stiffening, and the fold count

Integration: Directional's `setup_integration`, then a copy of
`integrate` whose only change is that the per-edge weights are an input,
with `integralSeamless = true`, `roundSeams = false`. A false return from
`integrate` gives `INTEGRATION_ERROR`.

**Fold count**, per triangle of the whole mesh, from the corner values of
the first two functions (u, v): signed area A = ½ ((p1 − p0) × (p2 − p0)).
The orientation is fixed in advance, not taken from the data: the field
vectors are anticlockwise about the surface normal, so a correct
parametrisation has A > 0. First, any non-finite, missing or wrongly sized
function array stops the case (`INTEGRATION_ERROR`). Then:

- **folded:** A < 0;
- **zero-area:** 0 ≤ A ≤ 1e-12 × median |A| (disjoint from folded);
- **score** = folded + zero-area; **fold-free** means score = 0.

**Seam check:** for every interior edge cut by a seam, the two triangles'
(u, v) values at both shared vertices must agree up to one of the four
quarter turns and the same integer shift, to 1e-9; otherwise
`SEAM_ERROR`. (This re-checks the integer jumps the mesher relies on.)

**Stiffening rounds r = 0…10.** Round 0 uses all edge weights 1 (the plain
library; reported as the baseline). After round r < 10 that is not
fold-free: collect the set of edges of every folded or zero-area triangle
and of every triangle sharing a vertex with one (one set, no repeats), and
multiply each of those edge weights by 10, capped at 1e6. Round r + 1
re-runs the whole integration and rounding from the same field with no
state kept from round r except the weights. Stop at the first fold-free
round; otherwise after round 10. Every round's weights, score and time are
saved. The case continues to meshing only from a fold-free round; else its
status is `FOLDS`.

## Step 4: meshing and clean-up (no collapsing)

1. Directional's `setup_mesher` and `mesher` on the fold-free result. A
   false return, an empty mesh or a non-finite vertex gives
   `MESHER_FAILED`.
2. **Boundary roles, decided before any projection**, against the
   step-1 triangulation (the mesher's vertices lie on its triangles; its
   boundary edges are chords between boundary grid points that carry
   their side). Let δ = 1e-9 × the triangulation's bounding-box diagonal.
   - A mesher vertex within δ of a step-1 **corner** point is that corner.
   - Otherwise, a mesher vertex within δ of a step-1 **boundary edge**
     (a triangle edge used by one triangle) gets that edge's side and its
     position t ∈ [0, 1] along the chord. If it is within δ of edges of two
     different sides and is not a corner, the case stops
     (`BOUNDARY_ERROR`). Two edges of the same side can only meet at their
     shared grid point; the vertex is then that grid point (t = 0 or 1 of
     either edge, same result).
   - Every other vertex is interior.
   **Corner restoration (Amendment 2).** The domain corners are taken in the
   order 0, 1, 2, 3 ((u0,v0), (u1,v0), (u1,v1), (u0,v1)), against the mesher's
   own open edges. For a corner that is not a mesh vertex: if exactly one open
   edge joins a vertex of its two sides, it gets one new vertex at the corner
   and the triangle (the edge, the corner), traversing that edge against its
   face; if two or more do, `BOUNDARY_ERROR`; if none does, it stays missing
   and `NO_CORNER` follows. Nothing else is added.
   Then every edge of the mesh used by one face must join two tagged
   vertices (corners or side vertices) of the same side, or a corner and a
   vertex of one of its two sides; otherwise `BOUNDARY_ERROR`. Each of the
   four domain corners must be a mesh vertex; otherwise `NO_CORNER`.
3. **Placement:** a corner is put exactly at S of its domain corner. A
   side vertex is put on its own side: its running parameter is
   interpolated linearly in t between the chord's two endpoints' running
   parameters (the other parameter is the side's fixed value), and it is
   placed at S of that. An interior vertex goes to the closest point of
   the surface (P1c projectors for T1–T6; the existing metre adapter
   `roof_projectors` for the roof, which converts to and from the
   millimetre NURBS). Every vertex keeps its (u, v).
4. **Polygons with more than four sides** are cut into triangles by ear
   clipping in their own best-fit plane: start at the lowest vertex
   number, take the first ear in anticlockwise order, repeat. If no ear is
   found the case stops (`SPLIT_ERROR`).
5. **Quads that break a panel limit at the start** become two triangles:
   a quad is kept as a quad only if every edge is within [e_min, e_max],
   every corner angle ≥ 30°, its aspect ≤ aspect_max, and it is convex in
   its best-fit plane. Otherwise it is split along the shorter diagonal
   (tie: the diagonal from its lowest-numbered vertex). This is decided
   once, from the projected start; nothing is re-split after solving.
6. Every face is checked: three or four distinct vertices, no repeated
   face, consistent orientation with the surface normal, each edge used by
   at most two faces; else `TOPOLOGY_ERROR`. Zero quads gives `NO_QUADS`.
7. Counts kept: mesher faces by side count, triangles from step 4, quads
   split in step 5 (by reason), final quads and triangles, interior
   irregular vertices by valence, boundary vertices by side.

## Step 5: set-up checks, then the solve

**Solver input.** The full vertex array (unused vertices removed, numbering
kept stable by first use) and the **quad** face array only. P1c's frozen
settings: `ConstrainedConfig(w_fair = 1.0, angle_min_deg = 30,
length_ratio_max = 1.5, turn_max_deg = 20, circularity = False,
blocking_limit = False, **limits)`, every other field at its default;
`accept = None`; P1c's surface projector as `surface_project`.

- **Limits:** T1–T6, P1c's per-surface limits (`ts.limits`); roof, P1's
  roof limits (edges 0.75–4.0 m, departure 0.5 m, aspect 3).
- **Fixed IDs:** the four corners, and every vertex used only by triangles.
- **Sliding IDs:** every other side vertex (tagged in step 4), on its own
  side's curve, with the fixed IDs removed. **Side curves**, the same rule
  for every surface: the domain side mapped by S at 2,001 uniform values
  of its running parameter (millimetres, as in P1c). The outline projector
  sends each sliding vertex to the nearest point of its own side's curve
  (P1b's `poly_nearest`). Side order: each side's tagged vertices sorted
  by their running parameter, corner to corner.
- **Reference normals:** the solver's own, built from the starting quads
  (`Problem.nref`); these are the ones used to replay the rows. The
  surface normal at each quad centroid is reported as a separate
  diagnostic only.
- **Polylines:** chains of quad edges that continue through interior
  vertices with exactly four faces, all quads, taking the opposite edge.
  A chain starts at its lowest-numbered end; a closed chain starts at its
  lowest-numbered vertex, runs in the direction of its lower-numbered
  neighbour, and includes the closing triples. Chains of fewer than three
  vertices are dropped; if none remain, fairness, length-ratio and turn
  rows are absent and this is recorded.

**Set-up checks before solving** (a failure is `IMPOSSIBLE_SETUP`, not a
solver miss; passing them does not prove a solution exists):

- for each side and each interval between two consecutive **fixed**
  vertices on it (corners and triangle-only vertices, in side order): let
  m be the number of boundary edges in the interval that belong to quads
  (edges of triangles carry no limit and only add length), k the number
  of sliding vertices strictly inside it, and L the arc length of the side
  curve between the two fixed vertices' positions; require
  `m × e_min ≤ L + 2 k × 1 mm` (each sliding vertex may sit up to 1 mm off
  its curve, counted on both its edges);
- no quad whose four vertices are all fixed and which is not flat to the
  gate;
- no fixed corner conflicts (`fixed_corner_conflicts`).

**Budget and accounting:** each case has its own slots: field 120 s, each
integration round 300 s, mesher 300 s, clean-up 60 s, solve 600 s; each
runs in its own child process and is killed at its slot (`TIMEOUT` with
the stage). The solver itself stops at 600 s; the 660 s allowance is
only for the parent's measured elapsed time (process start-up and
writing), as in P1c, and never gives the solver extra time. A stage whose
elapsed time is above its slot but within 1.1 × the slot is flagged; an
interrupted stage is charged its full slot. Each case's attempt is written to the ledger before launch; there
are no retries. `--resume` runs only cases with no attempt and refuses a
damaged ledger. Any other error is `ERROR` with the stage and message.

**Statuses:** `FIELD_ERROR`, `FIELD_INDEX_ERROR`, `INTEGRATION_ERROR`,
`SEAM_ERROR`, `FOLDS`, `MESHER_FAILED`, `BOUNDARY_ERROR`, `NO_CORNER`,
`SPLIT_ERROR`,
`TOPOLOGY_ERROR`, `NO_QUADS`, `IMPOSSIBLE_SETUP`, `SOLVED`,
`QUALIFYING_ONLY`, `NOT_SOLVED`, `TIMEOUT`, `INTERRUPTED`, `ERROR`.

## Gates after export

All judged on the exported (lossless) final mesh, in P1c's units.

On the **quads**, P1c's own checks with this case's arrays:

- **solver-qualifying**, judged by fresh rows built from the same starting
  quads, the solver's seed-derived reference normals, scales and
  assignments: feasible rows (≤ 1e-9; limits ≥ −1e-6) and flatness
  (`planarity_residuals` norm max) ≤ 1e-10;
- P1c's **original gates** (as `judge`): flatness ≤ 1e-10; `shape_state`
  valid against the seed-derived reference normals with this case's e_min
  and 30°; edges within [e_min, e_max]; aspect ≤ aspect_max; length ratio
  ≤ 1.5 and within-surface turn ≤ 20° on the chains (with no chains these
  two are recorded as not applicable, not as passed); departure ≤ the
  limit;
- **fixed vertices** unmoved (≤ 1e-9 mm, all of them, not only corners);
  **sliding vertices** within 1 mm of their side curves; **side order**
  strictly increasing by more than 1e-3 mm.

P1c's diagonal distance and its validity marks stay a reported measure,
not a gate.

On **all faces** (quads and triangles): finite coordinates; every
triangle's area > 1e-12 m² and its normal within 90° of the surface
normal at its centroid (projected); no crossings by
`coverage.self_intersections` on the adapter's triangles, whose limited
scope is stated with the result (it skips pairs that share a vertex and
coplanar overlaps).

**Coverage**, by an adapter: each quad split along (v0, v2), triangles
kept, with a map back to the faces. h = the median of the **unique edges
of the cleaned, projected starting faces** (quads and triangles, before
the adapter's diagonals) divided by 8, computed once from the start.
Levels `[4h, 2h, h]` (`coverage_refinement(..., 4h, levels = 3)`); the
**h level decides**: covered ≥ 99 % and largest gap ≤ 250 mm; the change
between the last two levels is reported. Reach is passed explicitly: the
longest edge of the final mesh's own faces (not the adapter's diagonals),
which is what P1c's default gives for a quad mesh. Reference region: the
step-1 triangulation of the full domain, independent of the extracted
mesh.

`SOLVED` = solver-qualifying and every gate above.

## Measures

Per case and stage: times; field singularities and indices; every round's
score; seam check; mesher output; clean-up counts; set-up checks; starting
flatness of the quads (solver residual: max, median) and P1c's diagonal
distance; after solving, every gate value, departure, coverage, turn both
within the surface and in space. Nothing here is a gate unless named above.

## Saved evidence and `--verify`

**Saved per case** (the roof's only in its local folder):

- the plan and every setting, as written before the run; a copy of the
  bytes of every source file used (harness, drivers, the modified
  `integrate.h`, the Cobra modules they import) and the build record
  (Directional commit, compiler, program digests);
- the step-1 triangulation with (u, v), sides and corners;
- the field constraints; the field solve's `reducedDofs`, the PolyVector
  coefficients (`reducMat·reducedDofs + reducRhs`), the residual, the root
  result, the **unnormalised** roots and the raw field; the matching,
  cycle residuals and indices; the cut mesh and its maps to the whole
  mesh;
- for **every** stiffening round: the edge weights, the integration
  return value and log, the per-corner functions (u, v) of every
  triangle, its folded and zero-area triangles, score, seam check and
  time;
- the mesher's **actual input**: the kept round's compressed vector
  (`intData.nVertexFunction`) and the complete `MesherData` numerical
  input built by `setup_mesher` from that round's integration state (both
  transformation matrices, the integer variable IDs, the cut vertices and
  faces, and the conversion route actually used: `MesherData.exactResolution`
  is not used by the pinned mesher, which calls `init()` with its defaults,
  and under `USE_GMP_ENABLED` each double converts directly to an exact
  rational); the driver runs `setup_mesher` and
  `mesher` in the same process directly on the kept round's integration
  state, never from a reloaded file; then the mesher output; the boundary
  tags; each clean-up step's result and its map from mesher faces to
  final faces;
- the solver input (vertices, quads, fixed, sliding, chains, side curves),
  the solver record, the final mesh, every gate value;
- per stage: return value, status, measured time; the ledger.

**`--verify` checks**, for each case, after checking every file digest:

1. The plan and settings equal the frozen ones in the harness; the saved
   source bytes equal the reviewed files (by digest); the case matrix is
   complete.
2. The triangulation and field constraints rebuilt from the rules equal
   the saved ones. **Field replay:** the driver re-runs the field design
   and the root conversion from the rebuilt triangulation, constraints and
   frozen settings, and the result must equal the saved `reducedDofs`,
   coefficients, unnormalised roots and raw field; the residual is
   recomputed and must pass; the saved raw field must equal the saved
   roots after the prescribed normalisation, order and dual conversion. The matching and
   cycle residuals are recomputed from the saved raw field
   (`field_to_mesh --match-only`) and equal the saved ones. Every round
   used that one field (by digest).
3. **Stiffening history:** rounds are numbered 0, 1, … with none missing;
   round 0's weights are all 1; for each round r, its folded and
   zero-area triangles are recomputed from its saved functions, the
   affected edge set is rebuilt (edges of those triangles and of every
   triangle sharing a vertex with one), and round r + 1's weights must
   equal round r's with exactly that set multiplied by 10 and capped at
   1e6; the last round is the first fold-free one, or round 10 with
   status `FOLDS`. **Integration and mesher replay:** the driver re-runs
   the kept round's integration from the saved field and weights; its
   compressed vector and per-corner functions must equal the saved ones;
   it then rebuilds `MesherData` with `setup_mesher`, which must equal the
   saved mesher input, and expanding the compressed vector through the
   saved maps must reproduce the fold-checked corner functions; finally
   `mesher` on it must reproduce the saved mesher output.

   **Comparison rules (fixed now):** integer data (IDs, faces, integer
   matrices, matching, indices, counts) and the mesher's output
   connections must be identical; floating values must agree to a
   relative 1e-12 of each array's largest magnitude (the same programs on
   the same machine; any larger difference is a failure, not a tolerance
   to widen).
4. The boundary tags and every clean-up step are replayed from the saved
   mesher output and must equal the saved results; the solver input is
   rebuilt and must equal the saved one.
5. The final mesh is re-judged: fresh rows, every gate, coverage at the
   three levels; the saved values and labels must agree, both ways.
6. Statuses, stage outcomes, skipped stages, charges and the ledger are
   reconciled; an honestly incomplete run is reported as incomplete.

Changed weights, a missing round, a later round kept, a substituted
field, matching or setting, moved fixed vertices, changed faces and
contradictory statuses are rejected even when the hashes are refreshed.
These are consistency checks on what the harness wrote, not protection
against a wholesale rewrite. Focused tests cover each, plus the
fold-count cases (correct, reversed, cancelling, near-zero, NaN, empty),
a failed root conversion, a failed field solve that still gives finite
unit vectors, a substituted raw field (rotated directions) that keeps a
passing residual, root flag and consistent matching, a substituted
compressed vector or transformation matrix that keeps the fold-checked
corner functions unchanged, and a curved-side chord (a mesher vertex on a
boundary chord of T3 stays on its side).

## Exit criteria

1. **Pipeline on the K controls (gated):** all five K cases (T1–T5) reach
   a fold-free integration, mesh, clean up without error and pass the
   set-up checks. Failing this is a negative result for the pipeline,
   reported with its stage.
2. **Solve results (reported, not required):** the extracted problems have
   unknown feasibility (P1c's known grid has different connections, locks
   and limits). Every case's status and gates are reported; a `SOLVED` K
   case is an experimental success, a `NOT_SOLVED` one is not a solver
   regression.
3. **C, B and the roof (reported):** every case reported with its stage;
   the roof's fold counts per round, and its solve if it gets that far.
4. Licences recorded as above; nothing GPL-only.
5. The harness `scripts/increment12_p5a.py` with `--verify` passes on both
   folders (roof locally); canonical suite passes; earlier evidence folders
   still verify; independent Codex verdict.

## Amendment 1 (2026-10-30): the field's vectors are gradients

Found while building the drivers, after the freeze and before any planned
case ran. `integrate.h` sets `gamma = rawField·edgeVector`, so each vector is
a function's gradient and panel lines run perpendicular to it. Draft 6
passed the designed directions directly. That is harmless on a perpendicular
pair (the two families swap) but wrong on a sheared one: T1 and T2's K nets,
and any non-perpendicular result from the PolyVector solve (`wRoSy = 0`).
The gated checks would not have caught it, since they test the mesh's
validity and not which way it runs.

Measured on a throwaway flat plane outside the case list (net at 0° and
60°, 3 m panels, the rebuilt drivers): passing the directions gave quad
edges at about 90° and 150°; passing the dual pair gave about 0° and 60°.
The plane's result is reported here only as a check of the rule; it is not
evidence for any planned case.

Changed: step 2's conversion and the field replay in `--verify`. Unchanged:
every gate, case, limit, budget and status. A focused test keeps the plane
check.

## Amendment 2 (2026-10-30): corner triangles

Found during a dry run of the new drivers on a throwaway surface outside the
case list (a shallow paraboloid, `z = (x² + y²) / 60` on [−6, 6]²). The
library's `simplify_mesh` deletes a face when fewer than three of its vertices
have more than two connections (its comment reads "killing perfect ear faces
(not doing corners atm)"), with no test of size, and it also removes
two-connection vertices. So when an integer panel line passes close to a
domain corner, the corner can stop being a mesh vertex. Two of that surface's
four corners were missing, each with one open edge between two adjacent sides;
the source explains how, though the final output cannot show which operation
removed a given corner. Draft 6 would stop every
such case with `NO_CORNER`, reporting a library clean-up as a pipeline
failure. K's panel size nearly divides each side (ten panels), so this may
happen there too; how often is not known and is not predicted here. Review 4
had flagged the risk and said not to add
corner insertion *after seeing an outcome*; this is decided on the throwaway
surface, with no planned case run.

**What this does and does not guarantee.** The rule is a fixed response to one
boundary shape, and it reads only that shape. It does not establish why a corner
is missing, so any other cause leaving the same shape is filled too, at whatever
size. It is a change to the clean-up: which extracted meshes get as far as the
corner and boundary checks. Those checks, the triangle area, facing and crossing
gates, coverage, and every limit, case, budget and status are unchanged, and they
judge the result. `NO_CORNER` still stops a corner with no such edge; `BOUNDARY_ERROR`
stops two candidate edges (at once, even if another corner is also missing) and,
once all corners exist, any remaining open edge with no common side. Inside the
final boundary check a missing corner is reported before a bad edge. Restored corners are saved in the
clean-up counts and replayed by `--verify`. Focused tests cover it, with scrambled
vertex numbers and with two candidates.

**A fixed face order (same stage).** Replaying the mesher on that surface gave
the same vertices and the same faces, but listed in a different order with
different starting corners from one run to the next; the numbering then feeds
the clean-up and the solver. The driver now writes each face from its lowest
vertex and sorts the faces, so the "identical connections" replay rule stands
and later stages repeat. The library is unchanged.

Full disclosure of that dry run, which is not evidence for any planned case:
K-style field on the throwaway surface, no folds and no seam failures, 125
mesher faces, 98 quads and 54 triangles after clean-up, starting flatness
1.2e-5, final flatness 3.2e-13. Only flatness was looked at; no gate was run.

## Not in scope

Changing the P1 solver or P1c's limits, polygon panels in the solver, cold
bending (P3b), pattern search (P6), tuning anything on any case, true
conjugate-field design (P5), Directional's deprecated injectivity rounding,
libigl's MIQ.

## Answers to readiness review 1

| Item | Change |
|---|---|
| R1 | T2 claim corrected; controls use the known net (K); extracted problems labelled unknown feasibility; set-up checks with the side-length bound; solving reported, not required. |
| R2 | One route (stiffening; round 0 = plain), so no selection; every case runs once through every stage it reaches. |
| R3 | Solver's own reference normals; full settings and `accept = None`; fixed/sliding/unused vertices defined; all fixed vertices checked; both turn measures reported. |
| R4 | No collapsing; boundary roles and tolerance; ear-clipping split with ties and a failure status; limit-breaking quads split once at the start; topology check; chain rules incl. closed chains; corner check against the domain corners. |
| R5 | Orientation fixed in advance; disjoint categories; non-finite/empty stops; rounds 0–10 with updates after 0–9, union of edges, fresh re-run; all rounds saved; tests listed. |
| R6 | Jitter order and direction; diagonal tie; Stage B query point and every touched side; index units; root normalisation; field checks; explicit cycle check and seam check replacing NDEBUG's lost assertions. |
| R7 | Coverage adapter and region; quad-only versus all-face gates; `self_intersections` scope stated; zero quads and zero chains handled. |
| R8 | I1 and MIQ dropped; dependency and licence list; `build.sh` refuses to build without the pinned, clean clone; no download in P5a. |
| R9 | Stage slots, child processes, charges, no retries, resume rule, full status list. |
| R10 | Saved evidence listed; `--verify` replays and reconciles; regression tests. |
| R11 | Earlier numbers labelled unreviewed with the old measure; fold-free integration called necessary, not sufficient. |

## Answers to readiness review 2

| Change | Answer |
|---|---|
| 1 Boundary identity | Boundary roles decided before projection, from the step-1 boundary chords (tolerance δ, `BOUNDARY_ERROR`); side vertices placed on their own side by their chord position; one side-curve rule for every surface; the set-up bound per interval between fixed vertices, with triangle edges excluded and the interval's own arc length; T3 chord regression. |
| 2 Hidden numerical failures | Field-solve residual checked by the driver; the matrix version of the root conversion with its real result, roots checked before normalising; `integrate` and `mesher` return values checked. |
| 3 Gate definitions | P1c's actual checks named (`judge` with `shape_state`, fresh rows); diagonal distance stays a measure; coverage h from the cleaned starting faces, levels 4h, 2h, h with h deciding, explicit reach. |
| 4 Stiffening evidence | Every round's functions, weights, return value and log saved; `--verify` rebuilds each weight update, checks the first fold-free stop, ties the mesher input and the one field, recomputes matching, compares settings and saved source bytes, reconciles the ledger; tests for each kind of tampering. |

## Answers to readiness review 3

| Change | Answer |
|---|---|
| 1 Field production recomputable | `reducedDofs`, coefficients and unnormalised roots saved; `--verify` replays field design and conversion and compares; normalisation of the saved roots must give the saved raw field; rotated-field regression. |
| 2 Mesher input bound | The compressed vector and full `MesherData` saved; the mesher runs in-process on the kept round; `--verify` replays the kept round's integration, `setup_mesher` and `mesher`; comparison rules fixed; substituted-vector/map regression. |
| Corner risk (non-blocking) | No change: `NO_CORNER` stays a possible honest negative result; no corner insertion or tolerance change after seeing it. |

## Results (2026-10-31, after repair round 2, awaiting the independent review)

**Which run is which.** The first official run stays as history, unedited:
`runs/increment12_p5a_20261030` (public) and `runs/increment12_p5a_roof_20261030`
(private). Codex implementation review 1 (REPAIR REQUIRED, verbatim in
`.agents/review-log.md`) found a clean-up defect affecting a gated control, a
projection plane that differed from the frozen "best-fit plane", and a verifier that
accepted contradictory evidence. The repaired run of the public cases is
`runs/increment12_p5a_20261030b`; this repeats the same frozen experiment with
corrected code, and it is **not** an independent second sample. The first run's
K_T4 stop stays recorded there. Review 2 (REPAIR REQUIRED) led to
`runs/increment12_p5a_20261030c`, **the evidence for the table below**: all 10 of its
solver inputs and final meshes are byte-identical to `..b`, so it is a third repetition of
one computation. The roof was not rerun: the numerical rules of the stages it reaches (field,
integration, stiffening) did not change, though the driver's non-numerical parts did, and it
stops before the repaired clean-up.

Verification: `..c` `--verify` PASS with no flags. `..b` and both first folders pass only in the
explicit historical mode (`--verify --historical`: file integrity, saved sources, field
and integration replay with the current programs), and it flags that they were made by earlier
code; it does not re-judge their clean-up or solves, their stage accounting or their summaries, so
such a pass is not a certification of them. Charged 286 s (`..c`) and 492 s (roof).

| Case | Status | Rounds to fold-free | Quads / triangles | Start flatness (max) | Final flatness | Failed gates |
|---|---|---|---:|---:|---:|---|
| K_T1 | QUALIFYING_ONLY | 0 | 85 / 86 | 2.1e-5 | 1.1e-12 | triangle facing |
| K_T2 | QUALIFYING_ONLY | 0 | 100 / 84 | 6.8e-5 | 2.0e-13 | triangle facing |
| K_T3 | NOT_SOLVED | 0 | 100 / 61 | 1.3e-3 | 1.4e-3 | flatness, curve distance, triangle facing |
| K_T4 | QUALIFYING_ONLY | 0 | 88 / 62 | 2.9e-6 | 1.9e-12 | triangle facing |
| K_T5 | NOT_SOLVED | 0 | 79 / 65 | 2.6e-3 | 2.6e-3 | flatness, curve distance, order, triangle facing, crossings |
| C_T2 | NOT_SOLVED | 0 | 97 / 44 | 7.1e-4 | 7.3e-4 | flatness, curve distance |
| C_T3 | NOT_SOLVED | 0 | 100 / 61 | 1.3e-3 | 1.4e-3 | as K_T3 (the same constraints, and the same result) |
| C_T4 | QUALIFYING_ONLY | 0 | 88 / 62 | 2.9e-6 | 1.9e-12 | triangle facing |
| C_T5 | NOT_SOLVED | 0 | 78 / 67 | 2.6e-3 | 2.6e-3 | flatness, curve distance, triangle facing |
| C_T6 | NOT_SOLVED | 0 | 68 / 118 | 9.1e-3 | 9.0e-3 | flatness |
| C_roof | FOLDS (first run) | none in 0–10 | none | none | none | no mesh |
| B_roof | FOLDS (first run) | none in 0–10 | none | none | none | no mesh |

**Exit criterion 1 is met in `..c`:** all five K cases integrate without folds, mesh,
clean up and pass the set-up checks. It was not met in the first run. **No case is
`SOLVED`,** so P5a has not produced a flat-panel mesh of a whole surface. Solving was
reported, not required (criterion 2).

What the evidence shows, and how far it goes:

1. **Fold-free integration held on all ten public cases at round 0,** so stiffening was
   never needed there, and every seam and cycle check passed. This includes T6, with 8
   interior singular points.
2. **The roof still folds, for this fixed field, integration and stiffening route.**
   Stiffening did not reach zero, and did not fall steadily: C_roof scored 71, 120, 103,
   91, 76, 111, 54, 60, 59, 53, 55; B_roof 57, 94, 56, 45, 99, 52, 30, 33, 54, 44, 25.
   Each triangulation has 13,158 triangles; the weights reached the 1e6 cap. Fold-free
   integration remains an unreached target on this roof. This cannot say whether it would
   be enough, or that every route must fail. C_roof has 32 interior singular points and
   B_roof 27, on one field each, so the two are not a comparison of methods.
3. **Where the roof's folds sit (a post-run diagnostic, not a frozen measure or a gate).**
   `scripts/exploratory/p5a/fold_diagnostics.py` measures the straight-line distance from
   each folded or zero-area triangle's centroid to the nearest interior singular vertex;
   its output for every round is in the private
   `runs/increment12_p5a_roof_20261030_supplement/`. The share within 2 m, round by round:
   C_roof 55, 68, 52, 47, 68, 51, 70, 90, 85, 83, 80%; B_roof 54, 56, 52, 58, 68, 29, 77,
   48, 35, 68, 72%. Many folds sit near singular points, and on C_roof more so in later
   rounds; on B_roof it jumps about with no steady trend. This shows no cause.
4. **The first run's K_T4 stop was a defect in my clean-up.** The polygon's last three
   vertices were taken with no check, and one was exactly on the line between the other
   two: a rounding error of about 1e-16 had let an earlier ear skip a vertex on its boundary.
   Ear clipping now tests turns exactly on the stored numbers, so such a vertex blocks the ear
   with no tolerance, and every vertex is kept and the last triangle checked.
5. **Flat quads, but flipped triangles.** Four cases flattened their quads to about 1e-12
   (K_T1, K_T2, K_T4, C_T4; the cylinder's K and C fields follow the same net) and failed
   only the triangle facing gate: 2, 22, 5 and 4 triangles flipped relative to the start.
   Vertices used only by triangles are locked (on K_T1 and K_T2 every boundary vertex, so
   none slide), the solver sees only quads, and vertices moved up to 2.0 m. **This flatness
   concerns the quad subset only; these are not solutions of the whole mesh.** The gate is
   doing its job; the mismatch comes from step 5's design and is a decision for the user.
   P1c's turned grids stalled at 1.5–2.5e-2, but they have different connections and locks,
   so this is a description, not a controlled demonstration that the field caused the gain.
6. **On the other curved starts the solver stopped early.** K_T3, K_T5, C_T2, C_T3, C_T5 and
   C_T6 ended with "no acceptable step" after 8–28 iterations, at about their starting flatness
   (7e-4 to 9e-3). Their extracted problems have unknown feasibility, so this is not a solver
   regression, and the cause is not established.

Not concluded: nothing here says the pipeline fails on the roof for good, that eliminating
folds would be enough, or that any surface has no flat-quad solution with these connections.

## Repair round 1 (2026-10-30)

Against the unchanged criteria: no gate, tolerance, case, weight or budget changed.

| Finding | Repair |
|---|---|
| 1 Ear clipping | A vertex in an ear or on its boundary blocks it; the last triangle is checked; failure is `SPLIT_ERROR`. Regressions with a straight run, rotations, renumbering and a tilted plane. Round 1's cutoff (1e-12 of size squared) was withdrawn in round 2. |
| 2 Best-fit plane | Now the orthogonal least-squares plane, oriented by the winding; a straight polygon gives no plane and fails safe. |
| 3 Statuses and stages | Stage sequence, stopping stage and how it ended are checked against the status; clean-up's stop and reason must match the case; the K pipeline label is rebuilt. |
| 4 Required evidence | Evidence required by the stopping stage is enforced; missing or unreadable records fail; the mesh is rebuilt for replay and compared with `mesh.off`; sources, programs, settings and build record must match the current ones (an explicit `--historical` mode exists for older folders, and it says what it cannot certify). |
| 5 Summaries and diagnostics | `results.json` is rebuilt from the checked records and compared; measures, gates, coverage, fresh rows, starting measures, field checks, singular points and the solver's record are compared. |
| 6 Rounds and whole numbers | Round numbers, fold ID lists, edge numbering and function shapes are checked; whole-number tables are read as whole numbers, and compared exactly. `--match-only` now fails on a bad cycle. |
| 7 Budgets and resume | Each stage's start and end are written as they happen; finished stages are charged as measured, a timed-out one at least its slot, an unfinished one its full slot. The solver has its own 600 s deadline, with 660 s for the outer process. Above the allowance is now an error. A resume checks plan, sources, programs and ledger before launching; a fault in the parent becomes a recorded `ERROR`. |
| 8 Measures | Raw mesher counts are taken before corner restoration; singular points and cycle checks are recorded for every field, every clean-up step's result is saved even on a stop, per-panel diagonals and validity marks are saved, and the full solver settings are in the plan. |
| 9 Tests | Added for each of the above. A real failed field solve is exercised through the real driver; a failed root conversion, timeouts and crashes through stand-in drivers (the real root-conversion failure was not forced). |
| 10 Results | This section. |
| 11 Licences | `DEPENDENCIES.md`, Eigen's notices in the run folder, and a build record that ties sources, flags, compiler and GMP to the programs. |

Also settled: B's side tangent is the tangent of the nearest segment of the side's 2,001-point
polyline (step 2's "sampled" wording, stated before any rerun; the roof folder is not rerun for
it). Face checks now come before the zero-quad stop, and all four corners must be used by a
final face. Not changed: the seam check still runs in the parent after the driver, so a seam
fault could show as a mesher failure first (no seam fault has been seen). `polygonal_write_OFF.h`
is unused and kept, as this project does not delete files without approval.

## Implementation review 2 and repair round 2 (2026-10-31)

Review 2 (REPAIR REQUIRED, verbatim in `.agents/review-log.md`) confirmed the Results table and
found eight more refreshed-hash attacks that got a false PASS, plus a clean-up rule problem. The
user approved one final repair round on 2026-10-30; if the next verdict fails, P5a stops for good.
(Round 1's blanket claims of completion were too strong, and these findings show how.)

| Finding | Repair |
|---|---|
| 1 Statuses and stages | The dead comparison is fixed, so a false clean-up stop is caught. Stages must fit the rounds, the kept round, clean-up's outcome and the files kept; `stages.jsonl` must pair each start with its end. |
| 2 Whole numbers | Compared exactly whatever form they were saved in: a fraction in a JSON count or a whole-number array saved as floats is refused, and arrays are checked before any cast. |
| 3 Identity and preparation | `programs.json` must list exactly both drivers, matching the actual programs and the folder's build record; `prepare.json` is rebuilt whole and compared. |
| 4 Solver record | Checked against itself, its settings and the measured stage: stop reasons the solver can give, the iteration limit, step numbering, ordered step times, its time against its stage, and the deadline. Impossible times are refused, and overruns within an allowance are flagged. These are consistency checks: they do not reproduce a termination claim, which only rerunning the solve could do. |
| 5 Resume and parent faults | A resume runs the full case check on every completed case before launching anything. A parent fault ends the stage it interrupted at its full slot, keeps the rounds, and verifies as an honest stop. |
| 6 Ear rule | The cutoff is gone. Turn and inside tests are exact on the stored coordinates (fractions), along the best-fit normal, so the frozen first-valid-ear rule holds with no tolerance: a shallow valid ear stays first, and a vertex exactly on a line blocks its ear. A vertex that is merely near a line is not on it. |

Effect on the numbers: none. Every `..c` solver input and final mesh is byte-identical to `..b`, so
the withdrawn cutoff never altered a result. No gate, tolerance, case, weight or budget changed.
Each attack from both reviews is now a regression test (135 P5a tests). Limits that remain: the real
root-conversion failure is exercised through a stand-in driver, not forced in the real one; the seam
check still runs in the parent after the driver, so a seam fault could first show as a mesher failure;
all of this checks what the harness wrote, and it is no protection against a wholesale rewrite.

## Final status (2026-10-31): stopped, checkpoint not passed

Codex implementation review 3 (verbatim in `.agents/review-log.md`): **REPAIR REQUIRED.** Under the user's
rule for the final round, P5a stops here with no further repair. The user then asked for it to be
committed, as a record of a stopped experiment (`78b8fd3`, 2026-10-31); that does not pass the checkpoint.

The review confirmed the numbers: exit criteria 1–4 are met on the retained `..c` computation, the Results
table agrees with the re-judged geometry, the ear rule holds, and all `..c` solver inputs and finals are
byte-identical to `..b`. Exit criterion 5 is not met, because `--verify` still gives a false PASS on some
refreshed-hash attacks: an impossible solver stop or NaN step times, a generic `ERROR` hiding an invalid
final mesh, driver return codes and round markers that contradict success; and a real parent fault after
integration starts cannot yet verify. So "Repair round 2" above overstates its rows on stages, the solver
record and parent faults, and **a `--verify` PASS on these folders is not a certification against such edits.**

The user chose, on 2026-10-30, a new reviewed plan as the next step (keeping triangles valid during the solve,
and a different fold-free route on the roof). Starting it after a failed checkpoint is for the user to confirm.
