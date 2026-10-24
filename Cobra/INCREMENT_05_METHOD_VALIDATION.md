# Increment 05 — Explore method validation (pre-registered)

**Basis.**
- The user's instruction of 2026-10-09: hold plugin packaging; make the
  method useful and robust first; give Explore a proper rationale grounded
  in Piker, Pottmann, Oval and others.
- Codex's research report: `reports/Buildable panelisation for Cobra.md`,
  with notes in `research_notes/Buildable panelisation for Cobra/`.

**Pre-registration.** Written before any Increment 05 code ran. Awaits
manual review. Not self-approved.

## Corrections carried in from the report (accepted)

1. **The 32 collapsed candidates show a failure of the workflow, not
   geometric impossibility.** All of them passed through the same
   finisher, `planarize_exact`. It has no in-solve protection for edge
   length, corner angle or convexity, no validity-preserving line search,
   and it returns its last iterate. The impossibility statement given to
   the user is **withdrawn**.
2. **The conjugacy ratio |M| / √|LN| is not an angular test** for
   asymptotic alignment. The principal neighbour-turn statistic mixed up
   the two eigenvector families, so it is not evidence of singularities.
3. **The 259 mm gap belongs to one fitted spline only.**
4. **The step-3 and Increment 04 scripts saved no candidate geometry,** so
   their outputs cannot be inspected visually.

## Rationale for Explore (the user-facing purpose)

Explore proposes a **small number of named, designer-legible construction
strategies** and shows which of them survive the geometric and engineering
checks. It is not a sweep over solver settings.

The pipeline:
1. declared design features and freedoms;
2. coherent coarse layouts;
3. controlled refinement;
4. constrained rationalization that preserves panel shape **during** the
   solve;
5. independent checks of every panel;
6. comparison of the accepted alternatives with the baseline.

**Invalid or unattractive solver outputs are diagnostics.** They are never
offered to the designer as options.

## Questions and gates (in order; each gate must pass before the next is interpreted)

**G1 — finisher positive controls.** The repaired finisher
(`planarize_safe`) is run on exactly planar, valid PQ meshes:

| Control | Surface |
|---|---|
| C1 | a translation surface (synclastic/anticlastic mix) |
| C2 | the meridian/parallel net of a one-sheet hyperboloid (anticlastic, a principal net) |

Each control is run in two states:
- **unperturbed** — required: no vertex moves more than 1e-6 × the panel
  diagonal, and the result stays planar;
- **perturbed** by 5% and 15% of the spacing — required: it returns to
  d_norm ≤ 1e-10 with **0 invalid panels**, every corner ≥ 30°, every edge
  ≥ 0.5 × its seed length, and max vertex deviation ≤ 5% of the spacing.

The old finisher is run on the same inputs for attribution.

**G2 — corrected diagnostics.** On the derived spline:
- the direct 3D angle from each design line to the nearest asymptotic
  direction (where K < 0) and to the nearest principal direction, for both
  grid families;
- unordered-direction measures only, so the families cannot be swapped.

These are reported, not gated.

**G3 — roof-patch replay.** One patch: grid cells i ∈ [14, 26),
j ∈ [0, 7), which is 84 panels including the arched outline.

| | |
|---|---|
| Starts | the design patch; the Tang 25-iteration patch; the variant-C regrid patch |
| Boundary policies | outline fixed and cut sides fixed; outline fixed and cut sides free on the surface |

The result is **accepted** only if all of the following hold:
- d_norm ≤ 1e-10;
- 0 invalid panels;
- the `demo_contract()` edge, aspect, angle and size gates pass;
- sampled surface deviation (vertices, edge midpoints, panel centres)
  ≤ 50 mm against the faceted design. This is the existing placeholder,
  now sampled inside panels too: stricter, not relaxed.

The reports must include:
- the seed, final geometry and the whole iteration history for every run;
- a plan/perspective image for every run;
- the blocking constraints, if the finisher stops on validity.

**Decision after G3:**
- **If any patch run is accepted:** show it for visual approval, then run
  the panel/joint construction check (four panels and a node, with
  declared thickness and clearances) before any full-roof run.
- **If none is accepted:** report which constraints block the solve,
  layout or shape, and propose two or three named coarse layouts. These
  are a curvature-informed transverse layout and a support- or
  feature-informed layout. The user picks; there are no automatic sweeps.

## Out of scope

Plugin packaging, full-roof searches, singularity research, coupled
statics, Kangaroo integration (a comparison only if the user wants one).

## Results (2026-10-09)

Reproduce with `$PY scripts/increment05_validation.py --gate G1|G2|G3`
→ `runs/increment05/`. Every run saves its seed and final OBJ, and the
15%-perturbed and patch runs also save a PNG.

### G1 — PASS (run 4; runs 1–3 failed and are recorded)

The repaired finisher is `planarity.planarize_safe`. It has:
- guard rows for edges and angles near their limits;
- a validity-preserving line search: monotone first, with a non-monotone
  fallback;
- the return of the best valid iterate;
- gradual planarity (reduction 0.1, smoothness 0.1);
- a minimum-norm polish once the attraction steps settle.

How the earlier G1 runs failed, and what each fix was:

| Run | Failure | Fix |
|---|---|---|
| 1 | The fixed seed-anchored smoothness kept the noise (deviation 8.7% of a spacing); the C1-15% seed was itself invalid | decaying smoothness; perturbations redrawn until the seed is valid |
| 2 | Stalled at 3e-10: faceted-target sliding kept disturbing planarity | the polish phase |
| 3 | 15% cases at 6–8% deviation: planarity locked in too early | gradual planarity |
| 4 | **all 6 cases pass:** ≤ 6e-16, 0 invalid panels, deviation ≤ 0.8% of a spacing | — |

A non-monotone variant tried for G3 broke G1. It was replaced by the
monotone-first rule, and G1 was rerun: PASS.

**Attribution: the old `planarize_exact` collapses panels on a known-feasible
input.** On the anticlastic principal net at 15% perturbation it ends with
2 invalid panels. The earlier "all candidates collapse" evidence was
therefore at least partly a finisher defect, as Codex's report said.

**Regression tests (in `tests/test_planarity.py`):**
- `test_safe_finisher_recovers_perturbed_anticlastic_principal_net_without_collapse`;
- `test_safe_finisher_refuses_an_invalid_seed`.

### G2 — corrected diagnostics (derived spline only; reported, not gated)

These are direct, unordered 3D angles at 9,177 samples, 80% of them
anticlastic.

| Grid family | Angle to the nearest principal direction (median / p90) | Angle to the nearest asymptotic direction where K < 0 (median) | Within 10° of asymptotic |
|---|---|---|---|
| i-lines | 25° / 41° | 26.5° | 17% |
| j-lines | 22° / 39° | **7.9°** | **44%** |

**One family (the j-lines) lies close to an asymptotic direction over
much of the anticlastic roof.** That makes a faithful PQ mesh on this
layout difficult. It does not prove impossibility. The earlier statement
("the design lines run near asymptotic directions") is corrected to this.

### G3 — roof patch (84 panels, cells i 14–26 and j 0–7, including the arched outline): 0 of 6 accepted

With the repaired finisher, **no run collapsed any panel** (0 invalid;
corners ≥ 39.8°; edges ≥ 858 mm).

| Boundary policy | Starts | Result |
|---|---|---|
| All fixed | design, Tang-25, regrid C | no progress: norm stays about 2e-2. No valid planar completion of this boundary was found near the seed. |
| Outline fixed, cut sides free | the same three | valid panels reach norm 1–2.5e-4, but only by bending off the roof: sampled deviation 760–906 mm against the 50 mm placeholder; aspect and max-edge gates fail. The images show crumpled strips. |

**Reading.** On this patch, with this layout, planarity and fidelity
trade off directly once collapse is prevented. Making the layout's cells
planar costs metres of deviation. This is a statement about this layout
under this method and these limits, not a proof of impossibility.

**Decision under the pre-registered rule.** No layout passes, so per the
rule, two or three named coarse layouts go to the user, who picks one
(see the handoff and `DEPLOYMENT_LOG.md`). There are no automatic sweeps.
