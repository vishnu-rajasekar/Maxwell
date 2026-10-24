# Increment 04 — conjugate regrid for Explore (pre-registered)

**Approved by the user on 2026-10-09:** "Principal regrid (Recommended)".
This is one bounded research increment, under the ROADMAP research entry
rule.
- **Derived reference.** No NURBS is available, so the smooth reference is
  derived from the design mesh and labelled `derived`.
- **Pre-registration.** Written before any regrid code ran.
- **Review.** Awaits manual Codex review; not self-approved.

## Entry rule

1. **Blocked capability.** Explore cannot return an accepted generated
   alternative on the reference gridshell. The step-3 benchmark found 0 of
   28 (`runs/explore_benchmark/results.json`).
2. **Question.** If the grid is first re-derived along a *conjugate*
   direction field of a smooth reference, can it be finished to the
   contract without collapse? The two fields tested are the principal
   field and the design's own directions adjusted to conjugacy.
3. **Acceptance criterion (fixed now).** At least one candidate passes
   every gate of `demo_contract()` (EXPLORE_CONTRACT.md §2 and §4, values
   unchanged) on the **original faceted design mesh** as the reference.
   Its frame solve must also succeed (§5).
4. **Decision after a negative result.** Stop and return the evidence to
   the user. The next options would be:
   - the designer's NURBS surface;
   - an explicit deviation allowance;
   - a release of Analyze only.

   Planarity is never relaxed.

## Method

1. **Smooth reference (derived).** Loop subdivision of the design
   triangulation, with the boundary kept as a crease. Its distance from the
   faceted design mesh is reported. Deviation *gates* are measured against
   the original faceted mesh, not the derived surface.
2. **Curvature.** A fixed-radius quadric fit on the derived surface, with
   field coherence reported (the neighbour turn angle). The principal field
   is used only where anisotropy is ≥ 0.2.
3. **Fields, on the design's own structured chart** (the 41 × 15 grid
   gives a four-sided parameter domain (i, j)):
   - **P — principal.** A smoothed 4-RoSy principal field.
   - **C — design-intent conjugate.** Start from the design's grid
     directions d₁ = ∂/∂i and d₂ = ∂/∂j. Find the smallest smooth change
     that makes II(d₁, d₂) = 0 (conjugate), with the angle between the two
     families kept ≥ 45°. Near the outline, d₁ or d₂ stays tangent to the
     boundary.
4. **Integration.** New parameter functions φ, ψ on the chart, by sparse
   least squares, with ∇φ ⟂ d₂ and ∇ψ ⟂ d₁, plus boundary conditions:
   - φ is constant on the two i-sides, and ψ on the two j-sides (variant C,
     and variant P where admissible);
   - a fold check (positive Jacobian), as in `integrated_principal_pattern`.
5. **Extraction.** Iso-lines of φ and ψ at the design's panel count
   (40 × 14), giving a 41 × 15 structured quad mesh with the same patch
   boundary. The bracing diagonals are re-derived by quad index.
6. **Finish.** `planarize_exact`, in fixed and glide modes. Then the
   independent gates.

## Amendment A1 — before any regrid code ran (2026-10-09)

**Measurement** (`scratchpad probe`; to be reproduced by the increment
script). A bicubic spline that interpolates the 41 × 15 design vertices
S(i, j) differs from the faceted design mesh as follows:

| Where | Max | p95 | Median |
|---|---|---|---|
| Interior | 259 mm | 64 mm | 10 mm |

Its arched boundary side bulges up to 259 mm off the outline polyline; the
other long side, 19 mm.

**So the faceted mesh is a coarse representation of the roof.** The
contract's deviation and boundary gates are still measured against the
faceted mesh and the polyline, unchanged, as the user decided. Deviation
from the derived spline is reported alongside as a diagnostic. **Which
surface counts as "the design" is flagged to the user as a decision.**

**Method change, replacing steps 1–5 for variant C.**
- **Discrete conjugate reparameterization.** The smooth reference is the
  interpolating spline S (derived). Unknowns are the chart positions
  (u, v) of the 41 × 15 grid vertices, so every vertex lies on S by
  construction.
- **Boundary.** Corners are fixed. The side vertices slide along their
  chart side, or are fixed.
- **Objective (Gauss–Newton / least squares):**
  - planarity of every on-surface quad (the scale-free coplanarity
    residual);
  - smoothness of the chart displacement;
  - a barrier keeping chart edges ≥ 0.5 of their design length and chart
    corner angles ≥ 30°.
- **Then** `planarize_exact` closes the remaining residual with small
  moves off S.

Variant P is the existing `integrated_principal_pattern` field evaluated
on S, used as a starting chart for the same procedure.

## Budget (fixed)

- **Candidates:** at most 16. That is 2 fields × 2 boundary modes ×
  {40 × 14, 32 × 12} panel counts × 2 field-smoothing weights.
- **Iterations:** at most 400 finisher iterations each.
- **Effort:** one working session of implementation. If the integration
  itself folds (Jacobian ≤ 0) for every variant, stop.

## Out of scope

General singularity placement, mixed-integer parameterization, coupled
statics, ML, changes to the contract's limits.

## Results (2026-10-09) — NEGATIVE; stopped under the pre-registered rule

`$PY scripts/increment04_regrid.py` → `runs/increment04/results.json`
(87 s).

**Derived reference.** The spline lies 0–259 mm from the faceted design:
median 10 mm, p95 64 mm. The worst gap is at the arched edge, which also
bulges 259 mm off the outline polyline.

**Exact curvature on the spline:**
- 80% of the samples are anticlastic.
- |k| reaches 1.34 m⁻¹.
- The principal field turns 5.1° per sample on average, but 87° at the
  99th percentile: there are flip regions, consistent with near-umbilic
  points or singularities.
- The design lines run 23.8° from the principal directions on average,
  41° at p90 and 45° at most.
- **The design directions are far from conjugate.** The ratio
  |II(Su,Sv)| / √|II(Su,Su)·II(Sv,Sv)| has a median of 1.43 and a p90 of
  5.1; a conjugate net has 0. II along the grid lines is small relative to
  the twist term, so the design lines run close to the **asymptotic
  directions**. An asymptotic direction is conjugate to itself, so a PQ
  mesh that keeps these directions must degenerate.

That explains the folding seen in all 28 step-3 candidates.

**Variant C:**
- On-spline reparameterization keeps every panel valid (corner angles
  ≥ 50°, edges ≥ 790 mm). It lowers the normalized residual only from
  3.3e-2 to 2.3e-2, and the residual stays spread over the whole patch.
- The finisher then collapses it again: 22–35 invalid panels.
- 0 of 4 accepted.

**Variant P was not run as a candidate.** The principal net:
- does not conform to the four-sided patch boundary, so the boundary
  panels would be trimmed and non-quad, which the contract does not
  cover;
- has flip regions, which would need singularities (out of scope);
- would run 24–45° from the design layout.

Each of these is a scope decision for the user, not an implementation
step.

**Decision returned to the user**, per the rule (see the handoff).
