# Increment 11 — P2: change the surface slightly, keep the grid

**Draft, 2026-10-25. Class B.** Not started; starts only after Codex passes
Increment 10 (P1), and may be revised by P1's results before it is frozen.

## The question

"Can this panel pattern work if the shape changes slightly?" The designer
keeps the grid (its connections and where each vertex sits in the surface's
own coordinates), the supports, the outline and any locked guides, and allows
the surface itself to move by at most a declared amount. The tool returns the
smallest smooth surface change that makes every panel flat within all the
other limits, or says that no such change exists within the allowance.

The original surface is never replaced: every departure is still measured to
it. The edited surface is a separate, saved candidate.

## Two routes

### Route 1 — a smooth correction field solved with the panels

The edited surface is the original plus a smooth normal offset,
S′(u, v) = S(u, v) + h(u, v)·n(u, v), with h a tensor-product cubic B-spline
on a coarse control grid (the "correction field"; 6 × 4 control values on
the Increment 08 patch, frozen before the first run). Its control values join
the P1 solver's unknowns:

| Rule | Treatment |
|---|---|
| Everything in P1 (flatness, limits, outline, locked points, fairness), including departure from the **original** surface ≤ the study cap at vertices, panel centres and edge midpoints | as in P1 |
| Vertices sit on the **edited** surface | limit rows |n·(v − S′(u, v))| ≤ 5 mm at every vertex (a flat panel's centre then sags off S′ by its own curvature, which is not limited separately: on this roof that sag is around 100 mm for a 2.5 × 3 m panel) |
| The surface moves at most D | limit rows |h| ≤ D at a fixed sample grid (every vertex's surface coordinates plus a 4× finer grid) |
| The surface does not move along the patch's edges | the correction basis vanishes there by construction (the B-spline's boundary control values are fixed at zero), so the edited surface meets the original along every side of the patch |
| The correction is smooth | nice to have: second differences of the control values (weight frozen before the first run) |

(Corrected 2026-10-25 from a first draft that limited panel centres to 10 mm
from the edited surface, which a flat panel on this roof cannot meet.)

Panel vertices may still slide within the edited surface (P1 freedom), but
their surface coordinates are reported and their drift is a reported
measure; a "grid held" variant locks each vertex to its seed surface
coordinates on S′ (vertices then follow the surface exactly).

### Route 2 — the nearest flat-panel-friendly surface (literature item)

Surfaces built by sliding one curve along another (translational,
P(u, v) = α(u) + β(v)) or by sliding and scaling it (scale-translational,
P(u, v) = α(u) + λ(u)·β(v)) give exactly flat four-sided panels on their
parameter grid with no optimisation: opposite edges are parallel, so every
quad lies in a plane (Glymph et al. 2004; the Schlaich glass roofs). Route 2
fits the nearest such surface to the original over the patch (least squares
on the seed vertices; α, β, λ per grid line; alternating linear solves) and
reports how far it moves from the original (max, p95, coverage both ways)
and the panel limits on its grid. No solver is involved; it is an instant
"what if we built it this way" answer.

## Fixtures (constructed, known answers)

1. **Bump removal (grid held).** A translational surface (flat panels on its
   9 × 9 grid) with a smooth bump of known amplitude A = 40 mm added, vanishing
   on the patch edges. Grid held: each free vertex stays on its seed point's
   normal line (two exact rows per vertex), so the surface correction is the
   only freedom and the known answer is unique: removing the bump. With
   D = 50 mm, route 1 must qualify with every surface change ≤ D, and the
   recovered correction must match −bump within 10 mm (vertices may sit up to
   5 mm off the edited surface); with D = 20 mm it must report no qualifying
   result (A > D cannot be undone), never a false pass. Without the grid held
   the fixture has no unique answer: a scratch prototype flattened it with a
   20 mm correction by also sliding vertices, so the free variant is reported,
   not used as a known-answer test.
2. **Fixed points honoured.** Fixture 1 with the outline held: the correction
   is zero along the outline (≤ 1e-9 m) and the panels' outline vertices stay
   on it.
3. **Route 2 exactness.** On a translational surface the fit is exact
   (departure ≤ 1e-9 m) and every panel's flatness residual ≤ 1e-12; on a
   scale-translational surface likewise with λ.
4. **Derivatives** of every new row (edited-surface departure, |h| ≤ D,
   h = 0) against central differences.

## Roof study

The Increment 08 patch, the P1 "outline held" setup and limits, with
D ∈ {50, 150, 300} mm declared before the run (illustrative allowances, not
project limits): 3 route-1 solves (plain flat) + 1 route-2 fit, 900 s cap
each. Every outcome shown: the edited surface, how far it moved (max, p95,
map), the panels' gates measured to the original surface **and** to the
edited one, coverage both ways, fixed-point checks, full-region fairness,
post-export panel checks.

If no allowance qualifies, the negative result is kept and the next lever
(grid moves, P4) is offered; a failed local solve is not an impossibility
claim.

## Not in P2

Grid changes (P4), new layouts (P5), cold bending (P3b), the visual pilot
(P3).
