# Increment 10 — P1: a solver that keeps every rule to the end

**Specified 2026-10-25 as the output of Increment 09 (P0); revised after the
P0 reviews (repair rounds 1–3). Class B.** Codex passed Increment 09 on
2026-10-25; P1 executed 2026-10-25; Codex PASS after two repair rounds (2026-10-25, `.agents/review-log.md`). Results at the end.
Everything above "Results" was frozen before the first P1 run, except the
iterate-0 rule (added after a smoke test, before the comparison run).

## The problem in one picture

The first fixture (in `scripts/increment09_preflight.py`) has nine points on a
flat square; only the centre may move. It starts lifted and pushed sideways.
Four flat panels need it back at height zero, and the point (1, 1, 0)
satisfies every rule with 90° corners. Flattening with the smallest change
and no limits ends at (1.35, 1.30, 0), which breaks the 51° corner limit.
Today's solver (`solve_hybrid`) shortens its step, finds no acceptable
length, and stops "blocked by validity", still 0.043 out of flat. On the real
roof every Increment 08 cell and every remesh probe ended the same way within
3 to 9 iterations, and the Increment 08 patches slid metres along the roof
on the way (P0 coverage: 37–79%).

The second defect: in its last stage the solver drops every soft row,
including "stay on the surface" and "stay on the outline".

P1 replaces "shorten the step, then give up" with "find a step that respects
the limits", and keeps the hard rules hard until the end. The old solver stays
unchanged as the comparison.

## What each rule becomes

| Rule | Treatment | Row and scaling |
|---|---|---|
| Panel flatness | exact | n_f·(v_a − v_b)/L_f = 0 for the four edges of each quad (L_f = longer diagonal of the seed panel) |
| Unit face normals | exact | n_f·n_f − 1 = 0 |
| Corners on a circle | exact, circular contract only | as in `tang_hybrid` (÷ L_f²); off for plain flat panels |
| Locked points | removed from the unknowns | — |
| Points sliding on the outline | exact | two rows per point, a·(v − p) / l_min = 0 with p the nearest outline point and a ∈ {tangent × surface normal, surface normal} |
| Surface departure, limit d declared | limit | (d − n_s·(v − t))/d ≥ 0 and (d + n_s·(v − t))/d ≥ 0 per vertex, t and n_s the nearest reference point and normal |
| Departure at panel centres and edge midpoints (when declared) | limit | the same two rows at each panel centroid and each edge midpoint (linear in the corner coordinates), with their own nearest reference points: the Increment 08 gate samples exactly these points |
| Surface departure, no limit | nice to have | soft pull w_prox·n_s·(v − t) |
| Shortest / longest edge | limit | (|e| − l_min)/l_min ≥ 0, (l_max − |e|)/l_min ≥ 0 per edge |
| Corner angle | limit | cos θ_min − cos θ ≥ 0 and cos θ − cos(π − θ_min) ≥ 0 per corner (θ the interior corner angle) |
| No folded or reflex corner | limit | ((−a)×b)·n_ref/(|a||b|) − 0.05 ≥ 0 per corner (a = previous corner − this corner, b = next corner − this corner), n_ref the panel's own seed winding |
| Aspect ratio ≤ a_max (when declared) | limit | (a_max·|e_j| − |e_i|)/l_min ≥ 0 for every ordered pair of edges i ≠ j of a panel (12 rows per quad; the max/min ratio is not smooth, these rows are) |
| Edge-length ratio along a line ≤ ρ (when declared) | limit | (ρ·|e_k| − |e_{k+1}|)/l_min ≥ 0 and (ρ·|e_{k+1}| − |e_k|)/l_min ≥ 0 for consecutive edges of every polyline |
| Turning within the surface ≤ τ (the declared fairness gate) | limit | **cos φ − cos τ ≥ 0** at every interior polyline vertex v_k, where φ is the turning angle between the consecutive, oriented edges projected on the tangent plane at v_k: a = P(v_k − v_{k−1}), b = P(v_{k+1} − v_k), P = I − n nᵀ (n the surface normal at v_k, held fixed within a step), cos φ = a·b / (|a||b|). A straight line has φ = 0 and passes; φ = 40° against τ = 20° fails. If |a| or |b| < 1e-9·l_min the row is skipped that step (no direction on the surface); the independent end check still measures it |
| 3D turning, coverage, self-intersection, flat-panel gate after export | checked at the end, independently | 3D turning is reported (it is not this surface's gate); coverage and crossings are sampled |
| Line smoothness | nice to have | tangential second differences, weight w_fair |

**Why the extra limits (repair round 2).** The roadmap says size and shape
limits, permitted deviation and a declared fairness gate "still apply in the
final polishing step" and cannot be traded away through weights. In a scratch
prototype with end-only checks, the roof patch reached flatness 3e-14 with
every panel valid while failing aspect (4.5 > 3), sampled departure
(739 > 500 mm), turning within the surface (40° > 20°) and edge-length ratio
(1.78 > 1.5). Each now has a smooth row and is held throughout.

**Locked points on the outline.** A point that is both locked and listed as
sliding cannot move onto the curve (the roof patch's two locked corners lie
25 µm off the edge curve, which left a permanent residual). Locked wins: such
points are dropped from the sliding rows and the result lists them with their
distance to the curve. Captured roles in historical records are not changed.

**Safety margins.** The solver uses limits slightly inside the official ones,
larger than what the 1e-6 acceptance slack on a scaled limit row can lose
(about 1e-6 relative, or 1e-6 / sin(angle) radians on an angle row): lengths,
ratios and departure inset by a relative 1e-5; corner and turning angles by
1e-3°. A limit the solver holds therefore also passes the independent check.

**Winding.** A mesh wound against the reference normal throughout is a
convention, not a fold: it is turned round internally and its normals are
recomputed after turning, so it follows exactly the same arithmetic as the
forward mesh and gives bit-identical geometry. Panels wound against the
majority are folds and stay that way.

**Units and number precision.** Coordinates in metres. Each run reports the
precision floor 2.2e-16 × max|x| / min panel diagonal; it must be ≤ 1e-12
(the roof: about 7e-15), otherwise coordinates are re-centred first.

## Redundant is not contradictory

The four flatness rows of one quad are always dependent (they sum to zero),
and locked corners add more dependence. There can also be more linearised rows
than unknowns: in the first fixture the moving parts have 15 unknowns (the
centre and four normals) and 16 rows. Their rank is at most 15, so away from
the solution the straight-line targets generally cannot all be met at once,
yet the problem has an exact solution. "The linearised targets cannot all be
met this step" is therefore ordinary, never a contradiction, and does not
stop the solve. (Round 1's "consistency check" would have stopped this
solvable fixture at step 1.)

Real contradictions are reported only by the a-priori check
(`fixed_corner_conflicts`: four locked, non-coplanar corners of one panel), as
`stop_reason = "contradictory locked corners"`, before any step. Controls: four
locked coplanar corners (solves, no contradiction) and four locked
non-coplanar corners (reported as contradictory, never accepted).

## The step (authoritative)

At the current geometry x, with the surface and outline targets projected
once and held fixed for the whole step:

- c, A: the exact rows and their Jacobian; g, G: the limit rows and theirs;
  K, s: the nice-to-have rows. Locked coordinates are removed from every
  matrix.
- B = limits broken now (g < −1e-6); H = limits holding now (g ≥ −1e-6);
  W ⊆ H, the working set.
- α = 0.15 in the main phase while the largest |c| > 1e-4, otherwise 1.

1. **Broken limits are repair rows** ("elastic" restoration): they are added
   to the nice-to-have rows with weight w_b = 1e8,
   K_b = [K; √w_b·G_B], s_b = [s; −√w_b·g_B]. They pull hard towards their
   bound but cannot override an exact rule or a holding limit.
   Q = K_bᵀK_b + δ²I with δ = 1e-3, q = −K_bᵀs_b.
2. **Hard rows and their requested targets:** M = [A; G_W], r = [−α·c; −g_W].
3. **Normal step:** dn = argmin ‖M·d − r‖² + ε‖d‖², ε = 1e-14·max|M|²,
   solved through the augmented system [[I, M], [Mᵀ, −εI]]·[r − M·d; d] = [r; 0]
   with SuperLU. This is a direct (deterministic) solve that never forms MᵀM
   or MMᵀ, so dependent rows are not divided by tiny numbers.
   **Achievable targets** b = M·dn. **Shortfall** = ‖b − r‖∞ / max(1, ‖r‖∞),
   recorded: how much of the requested progress this step cannot deliver.
4. **The step itself:** solve the regularised KKT system
   [[Q, −Mᵀ], [M, ε′I]]·[dx; ν] = [−q; b], ε′ = 1e-12·max|M|², with SuperLU.
   Because of ε′ this is an approximate constraint solve (its second block row
   is M·dx + ε′ν = b), so the leftover is removed by one correction:
   dx ← dx + argmin ‖M·d − (b − M·dx)‖² + ε‖d‖² (as in 3). Recorded per
   step: the KKT residual, the **row residual** ‖M·dx − b‖∞ / max(1, ‖b‖∞),
   and the shortfall. If the KKT solve is not finite or the row residual
   exceeds 1e-8, the step falls back to dx = dn (which meets b to the damping
   level by construction) and records `fallback`.
5. **Active set**, at most 50 rounds per step: release the limit in W whose
   multiplier ν_i is most negative, if ν_i < −1e-8·max(1, max|ν_W|), and
   re-solve; otherwise add the holding limit outside W whose predicted value
   g_i + G_i·dx is most negative, if below −1e-10, and re-solve; otherwise
   stop. W starts as the holding limits at their bound (g ≤ 1e-6) plus the
   previous step's working-set limits still within 0.05 of their bound
   (nearly-active limits join only when the step would break them: pinning
   them at the bound over-constrains the step). Broken limits are repair rows,
   never in W, so they are never "released".
6. **Accepting the step:** merit m(x) = ½‖c‖² + ½‖min(0, g)‖². Try t = 1,
   halving up to 12 times; accept the first t for which (a) every limit
   holding at the start stays ≥ −1e-6, checked limit by limit, and
   (b) m(x + t·dx) ≤ m(x)·(1 + 1e-9). Face normals are renormalised after each
   trial. This full test is what decides; no separate descent guarantee is
   claimed for the exact rows alone (a working-set limit's target can pull
   against them; Codex review N1).

**A small dependent / inconsistent check (an exit test):** M = [[1], [1]],
r = [1, 0] (one unknown, two rows that disagree). The normal step gives
dn = 0.5, b = [0.5, 0.5], shortfall 0.5; the step meets b exactly; nothing is
reported as a failure.

## Phases and stopping

- **Iteration budget:** 200 steps in total, restoration and polish included:
  60 main steps, then 140 polish steps in which the nice-to-have weights decay
  by 0.85 per step. Exact rules and limits are never dropped.
- **Restoration** happens through the repair rows of step 1 whenever limits
  are broken (at the seed, or after re-projection moves a target). After 10
  consecutive steps without reducing the total violation it is marked
  stalled and the solve continues. The final label is `succeeded at step k`
  (with "after a stall" if it stalled first) once every limit holds,
  otherwise `failed (n limits still broken)`.
- **Two labels, kept apart (review finding R3):**
  - *Feasible iterate:* every exact row ≤ 1e-9 and every limit ≥ −1e-6.
  - *Qualifying iterate:* feasible, **and** the independent flat-panel
    residual (`planarity_residuals`) ≤ 1e-10, **and** every final-only gate
    the caller declares, passed in as `accept(V) -> bool`. (Codex's example:
    exact rows 7.1e-10, independent residual 1.8e-10: feasible, not
    qualifying.)
- **Converged:** the current iterate qualifies, every exact row ≤ 1e-11 and
  every outline row ≤ 1e-9.
- **Other stops:** `no acceptable step` (12 halvings failed), `max_iters`,
  `contradictory locked corners`, `singular step` (the normal step was not
  finite), `cancelled`.
- **The seed is iterate 0:** judged like every other iterate; a seed that
  already meets the convergence test is returned at once as converged, with
  0 steps (the exact H1 control has no step that could improve it).
- **Retained geometry:** the best qualifying iterate from any phase, ranked by
  the independent flat-panel residual, then by merit; a later iterate that
  does not qualify never replaces it. The best feasible iterate is kept
  separately and reported, never labelled qualifying.
- **Returned geometry:** the retained qualifying iterate (`qualifying = True`)
  or, if none, the last iterate (`qualifying = False`).
- **Cancel:** the progress callback receives (step, flatness, outline
  residual, smallest limit value); returning `False` stops with
  `stop_reason = "cancelled"`, returning the retained qualifying iterate, or
  the last one with `qualifying = False` and the note "no qualifying
  iterate".
- The solver's label is not the experiment's verdict: the comparison script
  exports every result to OBJ, reloads it and applies all gates
  independently.

## Checks on the code (exit tests)

- **Derivatives:** every Jacobian block (flatness, unit normal, circle,
  outline, edge, corner, fold, departure at vertices, centres and midpoints,
  aspect pairs, length ratio, turning within the surface) against central
  differences at h = 1e-7 on random states: relative error ≤ 1e-6.
- **Turning row, known answers:** straight (0°), 10° and 19° pass; 21° and 40°
  fail, against τ = 20°; a zero-length projected edge skips its row.
- **Small dependent / inconsistent targets:** as above.
- **Determinism:** two identical runs, and a run on the reversed mesh, give
  bit-identical geometry.
- **Retention and cancel:** a test cancels a solve after a qualifying iterate
  was found and checks that it is returned and labelled qualifying; another
  uses an `accept` callback that rejects every iterate and checks that
  nothing is labelled qualifying even when the exact rows and limits hold.

## Fixtures (constructed, known answers)

1. **Feasible bound (from P0):** as above. Must reach flatness ≤ 1e-10 with
   all four panels valid at the 51° limit, forward and reversed winding.
2. **Sliding outline and departure limit:** a cylinder of radius 5 m about
   the x-axis; vertices at x = 0, 1, …, 5 m and angle θ = 0°, 12°, …, 48°
   (6 × 5 vertices, 20 quads; quads between rulings are exactly flat; edges
   1.0 m and 1.045 m; corners 90°). Locked: the four corners. Sliding: the
   θ = 0 row except its locked corners, on the straight line y = 0, z = 5.
   Seed: the known answer with the 12 interior vertices moved by a fixed
   random offset (generator seed 7, σ = 0.05 m in each coordinate) and the 4
   sliding vertices moved 0.03 m off the line (in y). Limits: edges 0.5–1.5 m,
   corners ≥ 30°, departure ≤ 0.03 m **at the vertices only** (no centre or
   midpoint rows in this fixture). Known answer: the unperturbed grid (flat,
   departure 0, outline residual 0, all limits met). Pass: flatness ≤ 1e-10,
   every vertex departure ≤ 0.03 m, every sliding vertex within 1e-9 m of its
   line, every edge and corner limit, checked independently
   (`planarity_residuals`, `shape_state`, direct distances).
3. **Redundancy controls:** the positive and negative locked-corner cases.
4. **Winding:** fixtures 1 and 2 with every face reversed give bit-identical
   geometry.
5. **Collapsed seed:** fixture 2 with one interior edge collapsed to 0.1 m
   (below the 0.5 m limit): either restoration succeeds and the result
   qualifies, or the run reports failed restoration and `qualifying = False`;
   never labelled qualifying while invalid.

## Comparison with the old solver on the roof

Same seeds, budgets and gates for both solvers; every outcome shown, even if
none is accepted.

**Gates (unchanged from Increment 08; the new solver also holds them as
limits, inset by the safety margins):** flatness ≤ 1e-10 after OBJ export; all
panels valid (edges 750–4000 mm, corners ≥ 30°, convex); aspect ≤ 3; length
ratio ≤ 1.5; departure cap 500 mm (study value, sampled at vertices, edge
midpoints and panel centres); circularity ≤ 1e-10 for circular runs.
**Declared fairness gate:** turning within the surface ≤ 20°, because the
design seed's own 3D turning (43.0°, measured) already exceeds 20°, so a 3D
gate would judge the surface's curvature, not the layout (its turning within
the surface is 6.3°). 3D turning is still reported.

**Roof patch:** design-layout seed on cells i 10–22, j 0–7 (the Increment 08
patch), w_fair = 1.0. Solver limits: edges 750–4000 mm, corners ≥ 30°,
aspect ≤ 3, edge-length ratio ≤ 1.5, departure ≤ 0.5 m at vertices, panel
centres and edge midpoints, turning within the surface ≤ 20°.

| Treatment | Sliding | Locked | Notes |
|---|---|---|---|
| outline held | the j = 0 row on the roof's v = 0 edge curve, except its two locked corners | the 4 patch corners | |
| slide-off | none | the 2 corners away from the edge | departure rows off where the nearest reference point is on the reference boundary (parameter distance 1e-6) |
| skirt | as "outline held" over the extended length (locked corners excepted) | the 4 corners of the extended patch | patch extended by one ring of design panels on the three sides away from the roof edge (cells i 9–23, j 0–8); the ring is removed after the solve and the inner patch judged |

Each × {plain flat, circular}: **6 new-solver solves**. The old solver's
"outline held" and "slide-off" results are the Increment 09 replays
(Increment 08 A–D); the old solver on "skirt" × {plain, circular}: **2 legacy
solves**.

**Remeshes:** the three replayed remeshes (uniform, dense, principal
"g0_long"), with the probe's setup (every boundary vertex sliding on the
nearest of the four reference edges, 4 roof corners locked, w_fair = 1.0),
plain flat, the same solver limits as the roof patch: **3 new-solver solves**;
old-solver results are the Increment 09 replays.

**Positive controls:** H1 × 3 with the new solver, original H1 criteria and
settings (w_prox = 1.0 as a soft pull, w_fair = 0.01, edge_min 0.3 × spacing,
corners ≥ 30°): **3 solves**.

**Budget:** 12 new-solver + 2 legacy = 14 solves, each at most 200 steps and
a **900 s** wall cap, at most 3.5 h in total, no tuning between runs,
timeouts recorded as results. (The 180 s cap frozen in round 2 is replaced:
the scratch prototype needed 454 s for 200 steps on the 84-panel roof patch,
and the remeshes are up to six times larger. Speed is a P3 concern; P1
records time per step.) Fixtures: unlimited, seconds each.

**Primary measures:** qualifying output (all gates), coverage both ways,
displacement from the seed. A smaller flatness residual alone is not
progress.

**Scratch prototype notes (implementer evidence only, not P1 results).**
With the step above: fixtures 1–5 pass in about 10 s together (fixture 5's
restoration succeeds at step 22; reversed runs bit-identical); every Jacobian
matches central differences within 6e-9; the "outline held" plain roof patch
returned a qualifying result after 200 steps (flatness 9.6e-12, no invalid
panel, aspect 2.99997, departure 499.995 mm, turning 19.999°, length ratio
1.49998, outline vertices about 1e-11 m from the edge curve).

## Exit criteria

1. The three H1 controls pass their original criteria with the new solver.
2. Fixtures 1, 2 and 4 pass; fixture 3's positive control solves and its
   negative control is reported as contradictory; fixture 5 is never labelled
   qualifying while invalid.
3. Every check in "Checks on the code" passes.
4. The roof and remesh comparison is complete: 14 solves, every outcome in an
   evidence folder with the Increment 09 manifest and `--verify` pattern.
5. Anchoring: the new solver uses no point-to-seed anchoring, so no anchoring
   ablation is required. If anchoring is added, an ablation on the matched
   boundary patch becomes an exit criterion.
6. Canonical suite passes; the Increment 09 folder still verifies (stale
   sources are warnings).

**Not in P1:** non-quad panels (P5), cold bending (P3b), surface changes
(P2), grid moves (P4).

---

## Results — 2026-10-25 (Claude; self-check, not independent review)

### What was built

| File | What it is |
|---|---|
| `src/facade_copilot/planarize/constrained.py` (new) | `solve_constrained`, `ConstrainedConfig`, `ConstrainedResult`, `Problem` (rows and Jacobians), `damped_least_squares`. The legacy `solve_hybrid` is unchanged. |
| `tests/test_constrained_solver.py` (new) | 21 tests (after repair round 2): derivatives (plain and circular), turning-row known answers, zero-length projection, the dependent/inconsistent example, determinism, retention and cancel, the `accept` rejection, fixtures 1–5, locked-and-sliding points, seed returned at step 0 |
| `scripts/increment10_comparison.py` (new) | the 14-solve comparison, `--out`, `--resume`, `--verify` |
| `tests/test_increment10_comparison.py` (new) | 16 tests (after repair round 2): the frozen plan, the skirt's inner patch, remesh polylines, the old-solver mapping, and `--verify` on a synthetic folder with each tampering case |
| this file | the iterate-0 rule (see below), Codex N1 wording, these results |

**One spec change after review, before the comparison run:** a smoke test
showed the exact H1 control (whose seed already meets every rule) ending
"no acceptable step" with `qualifying = False`, because no step can improve
an exact answer. The seed is now iterate 0, judged like every other iterate,
and returned at once if it meets the convergence test. Test added.

### Fixtures and checks (all pass)

| Check | Result |
|---|---|
| Fixture 1, forward and reversed | converged in 23 steps, flatness 1.2e-16, all four panels valid at 51°; reversed bit-identical |
| Fixture 2, forward and reversed | converged in 42 steps, restoration succeeded at step 19, flatness < 1e-14, vertex departure ≤ 0.03 m, sliding vertices within 1e-19 m of the line, edges 1.000–1.052 m; reversed bit-identical |
| Fixture 3 | coplanar locked corners solve; non-coplanar reported "contradictory locked corners" |
| Fixture 5 (collapsed edge) | restoration succeeded at step 22, converged, qualifying, valid |
| Derivatives | every Jacobian block within 6e-9 of central differences (≤ 1e-6 required), plain and circular |
| Turning row | 0°, 10°, 19° pass, 21°, 40° fail against 20°; zero-length projection skipped |
| Dependent / inconsistent targets | dn = 0.5, b = [0.5, 0.5], shortfall 0.5 |
| Determinism | two runs and the reversed run bit-identical |
| Retention, cancel, `accept` | as specified |

### The comparison (14 solves, 31 min of solve time)

Evidence: `runs/increment10_comparison_20261025a/` (`--verify`: PASS; one
stale-source warning, explained below). Every result exported to OBJ,
reloaded and judged by the original gates. "Covered" and "gap" are the P0
coverage measures against the seed's footprint on the roof (the Increment 08
gates do not measure coverage).

| Case | New solver | Original gates | Covered / largest gap | Old solver (P0 replay) |
|---|---|---|---|---|
| H1 × 3 | converged (0, 184, 189 steps) | **PASS ×3** | 100% / 30 mm (outline sag) | PASS ×3 |
| Roof, outline held, plain | 200 steps, qualifying | **PASS** (flat 9.6e-12, valid, aspect 3.0, departure 500 mm, turning 20°, length ratio 1.5) | **56% / 8.1 m** | blocked, FAIL; 69% / 6.7 m |
| Roof, outline held, circular | no acceptable step (62) | FAIL: flatness 1.4e-2, departure, circularity | 83% / 5.3 m | blocked, FAIL; 79% / 6.0 m |
| Roof, slide-off, plain | no acceptable step (64) | FAIL: flatness 1.2e-2, departure | 29% / 11.7 m | blocked, FAIL; 37% / 11.6 m |
| Roof, slide-off, circular | no acceptable step (11) | FAIL | 56% / 5.3 m | blocked, FAIL; 43% / 8.0 m |
| Roof, skirt, plain | no acceptable step (158) | FAIL: flatness 2.2e-3, departure | 55% / 8.2 m | 10 steps, FAIL; 68% / 6.4 m |
| Roof, skirt, circular | no acceptable step (16) | FAIL | 71% / 6.8 m | 10 steps, FAIL; 71% / 6.9 m |
| Remesh uniform | no acceptable step (5); restoration failed (112 limits) | FAIL | 100% / 0.5 m | blocked, FAIL; 99% / 1.7 m |
| Remesh dense | no acceptable step (13) | FAIL | 100% / 0.7 m | blocked, FAIL; 100% / 0.9 m |
| Remesh principal g0_long | no acceptable step (1) | FAIL | 100% / 0.5 m | blocked, FAIL; 100% / 0.5 m |

### What it means

1. **The two defects are fixed where the setup allows it.** On fixtures with
   known answers, the new solver takes the changed direction an active limit
   requires and keeps every exact rule and limit to the end. On the roof patch
   with the outline held it produced the first result to pass every original
   Increment 08 gate after export, including the declared fairness gate and
   the 500 mm departure cap.
2. **That passing patch does not cover the intended area (56%).** Its roof
   edge and two corners were held, but nothing kept its other three sides on
   the intended region, so it slid along the roof, exactly as the old solver's
   patches did (P0). The Increment 08 gates cannot see this; P0's coverage
   measure can. A useful result needs the patch's other sides to slide on
   their own boundary curves too (all four sides held to the region's
   outline), which this comparison's frozen setup did not include.
3. **The other roof setups stall** ("no acceptable step") with limits broken
   at the end (the smallest limit row between about −1e-3 and −0.09; slide-off
   circular is the −0.09 case). A hypothesis, not an established cause: the
   targets are re-projected each step, so a limit that held can read as broken
   under the new targets, and then no short step lowers the merit without
   breaking another holding limit. A probe after the review (below) found a
   different, concrete mechanism in one case.
4. **Remesh seeds start far outside the limits** (112 limits broken on the
   uniform remesh: edges up to 5.6 m against 4 m, aspect 4.4 against 3), and
   restoration does not recover them; the new solver keeps them covering the
   roof (gap ≤ 0.7 m, better than the old solver's 0.9–1.7 m) but not flat.

### Proposed next step (P1b, for review; not started)

Revised after the P1 review, which noted that the re-projection timing first
proposed here is already what the solver does. Two scratch probes on the roof
patch (implementer notes, not evidence) informed it:

- **Holding every side of the patch** on the intended region's boundary (the
  region's rim, sampled 8× per seed edge and pulled onto the roof): coverage
  rose to 100% (largest gap 138 mm, against 8.1 m), but the solve stalled at
  step 11, 1.5e-2 out of flat.
- **Why it stalled:** one turning-within-the-surface limit started 2.6e-5
  above its bound, outside the working set, and the step would lower it by
  0.074. The working-set loop adds one predicted breach per round and had run
  out of rounds, so every trial length above about 3e-4 broke that limit.
  Adding the classical **blocking-limit rule** (walk along the step only until
  the first outside limit reaches its bound, take that step, pin the limit
  for the next step) removed the stall, but the steps stayed tiny: after 200
  steps the patch still covered 100% and was still 1.5e-2 out of flat. With
  all four sides held and every gate as a limit, this patch may have too
  little freedom to flatten; that points to P2 (allowing the surface itself to
  change) rather than to the solver. This is a hypothesis, not a proof.

P1b would freeze, before any run: (a) every side held on its own
region-boundary curve, with an explicit sampled coverage gate (covered
fraction and largest gap thresholds stated before the run; the independent
coverage and crossing checks kept, as holding the sides alone does not
guarantee interior coverage or the absence of crossings); (b) the
blocking-limit rule, with a falsifiable regression built from the stall
above; (c) a limit homotopy for far-out seeds (temporarily relaxed bounds,
tightened by a frozen rule, kept separate from final qualification). The same
seeds and budgets would then be rerun. Restoration bookkeeping is already
repaired in P1 itself (below).

### Repair round 1 (after the Codex review)

| Finding | Repair |
|---|---|
| R1. The comparison's `--verify` did not enforce the frozen experiment | It now checks every case's full effective settings against the frozen plan (the new solver's, the H1 controls' and the old solver's), the frozen 200-step budget, the summary against each case record, the solve count, the original gates recomputed from the reloaded geometry (one judging function per case family, shared with the run), and the coverage, departure and crossing numbers recomputed at the recorded sampling step. A small synthetic plan (the cylinder fixture, both solvers) makes this testable: Codex's tampering cases (changed settings, a 440-step budget, a verdict that disagrees with the summary and the geometry, misreported coverage, a false solve count) are now tests. |
| R2. The cancellation test never cancelled | It now approves only the first qualifying iterate, makes convergence unreachable, cancels three steps later, and checks `cancelled`, the step count, `qualifying` and that the returned geometry is exactly the approved one. |
| R3. Restoration was only tracked from the seed | Restoration now runs in episodes: one starts whenever the limits, measured at freshly projected targets, are broken (at the seed or later), and the final label reflects the end of the last episode (`succeeded at step k`, `failed (n limits still broken)`, with the episode count if more than one). A regression moves the reference partway through a solve and checks the label. The saved evidence is not changed: `--verify` recomputes the limits at each saved final geometry and flags where the recorded label is wrong: |

| Case | Recorded label | Final geometry | Corrected label (derived, flagged by `--verify`) |
|---|---|---|---|
| Roof, outline held, circular | not needed | 9 limits broken | failed (9 limits still broken) |
| Roof, slide-off, plain | not needed | 29 limits broken | failed (29 limits still broken) |
| Roof, slide-off, circular | not needed | 15 limits broken | failed (15 limits still broken) |

The skirt cases cannot be rechecked this way (their removed ring was not
saved); `--verify` says so by not flagging them.

| Minor | Repair |
|---|---|
| N1. Stale description of the algorithm | The module docstring now describes the normal step, shortfall and repair rows; the unused `max_target_halvings` setting is removed (the evidence's records still carry it; `--verify` lists it as a retired setting, a warning). |
| Stall wording | Corrected above (−1e-3 to −0.09; a hypothesis). |

### Repair round 2 (after the Codex re-review)

| Finding | Repair |
|---|---|
| R1. Primary numbers still escaped the check | `--verify` now recomputes and compares, value by value, every family-specific measure recorded in each case (`original.measures`, from the same judging function the run used) and the whole coverage result at the recorded final sampling step: both directions, overhang, gap, departure, covered, uncovered, overhang and overlap areas, and the perimeter distances. Codex's probe values (each coverage field and a departure measure set to 123456789) are now 7 tests. On the real folder every recorded value recomputes: VERIFY PASS with the same 3 label flags. |
| R3. The regression needed a fixed curved reference | New test on the unchanged cylinder: vertices start 9.9 mm out against a 10 mm departure limit (every limit holds at the seed, checked independently); sliding along the cylinder at fixed targets looks like no change in departure, but the true distance grows with the square of the slide, so a later fresh projection breaks limits; restoration runs in two episodes ("succeeded at step 7 (2 episodes)", the re-entry case) and the final label is checked against a fresh measurement at the end. The moving-plane test is kept as a second, deliberately synthetic case. |
| Test count | Corrected (20 then 21 solver tests; 9 then 16 comparison tests). |

### Notes

- **Measurement crash and resume.** The first run stopped in the parent
  process while measuring the first remesh (the Increment 09 measurement
  code expects the remesh probe's own summary record). No solve was lost:
  `--resume` kept the 12 completed case records as they were, solved the
  remaining 2 remeshes, then measured everything. `results.json` records
  `resumed_after_measurement_crash = true` and that the kept cases' wall
  time is the solver's own time. There is no separate pre-crash hash ledger;
  that the kept records are unchanged rests on the mechanism and records.
- **Stale sources.** The comparison script (measurement hand-off, `--resume`,
  the stronger `--verify`) and the solver (restoration bookkeeping, the
  removed unused setting, the docstring) changed after the run, so
  `--verify` reports both as stale. Neither change alters any solve's
  geometry: the bookkeeping change only affects the restoration label, which
  `--verify` now recomputes.

### Commands

```sh
PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python
$PY -m pytest tests/test_constrained_solver.py tests/test_increment10_comparison.py -v   # 37 passed
$PY scripts/increment10_comparison.py --out <abs>/runs/increment10_comparison_20261025a  # stopped in measurement
$PY scripts/increment10_comparison.py --resume <abs>/runs/increment10_comparison_20261025a
$PY scripts/increment10_comparison.py --verify <abs>/runs/increment10_comparison_20261025a
#   VERIFY PASS: 3 flags (the corrected restoration labels above); warnings: the retired setting
#   in 12 records, and the two stale sources
$PY -m pytest tests/ -v                                                                   # 339 passed
```
