# Increment 06 — pluggable Explore: three layout methods on one patch (pre-registered)

**User instruction (2026-10-09):**
- Test all three layout strategies and pick objectively.
- If each is good for different scenarios, keep them all as adapters of a
  general panel-exploring tool with many pluggable methods.
- Build on Eike Schling's curve-network research.

**Pre-registration.** Written before any method in this increment ran.
Awaits manual review; not self-approved.

## The reference surface (new)

- The user supplied `tests/rhino/BaseSrf.3dm`, a single non-rational
  bicubic NURBS (136 × 41 control points, mm). It is the authoritative
  design surface; the faceted mesh and the derived spline are retired as
  references.
- `explore.reference.NurbsReference` evaluates it exactly (it matches
  Rhino's `PointAt` to 3e-11 mm) with first and second derivatives.
- The supplied grid follows the NURBS's own chart: j = 0 is v = 0 and
  j = 14 is v = max. The design vertices lie 4 mm from it at the median
  and 80 mm at most.
- **Curvature on the true surface:** median |k| 0.048 m⁻¹, p95 0.17 m⁻¹,
  80.5% anticlastic. The maximum, 1.9 m⁻¹, is at the u = max edge.

## Strategy: methods are curve-network × panel-system × structure-system adapters

Schling's work, and the Pottmann/Wallner work behind it, shows that **each
curve family buys a fabrication simplification**:
- principal lines give torsion-free nodes and PQ panels or developable
  strips;
- geodesics give straight planks or strips laid tangent to the surface, and
  mullions for developable panels;
- asymptotic lines give straight flat lamellas standing normal to the
  surface, assembled flat.

Hybrid webs (AGG, AAG) give triangulated bracing, and **structure and
cladding may follow different families**. Asymptotic structure with
principal or geodesic-supported cladding appears in Schling's envelope
prototype and in the AAG façade.

So a method in `facade_copilot.explore` declares:
- its curve network and construction rationale;
- its **panel system** (`flat_quad`, `cold_bent_quad` or
  `developable_strip`), which selects the acceptance contract;
- its **structure system** (`panel_network` or `separate_network`);
- its intended scenario and its required inputs.

**All proposals go through one independent evaluator** and are compared
only under the scenario rankings below.

### Methods in this increment

| ID | Network | Panel / structure | Scenario | Basis |
|---|---|---|---|---|
| `supplied` | the design grid, finished by `planarize_safe` | flat_quad / panel_network | baseline | — |
| `principal` (A) | principal-curvature lines, integrated | flat_quad / panel_network | flat glass where a new structural grid is allowed | Zadravec, Schiftner & Wallner 2010; Pottmann et al. 2015 |
| `conjugate_to_design_u` / `_v` (C) | keep one design family (the iso-v or iso-u lines) and integrate its **conjugate** partner | flat_quad / panel_network | flat panels while keeping the design's primary line character (the u-lines include the arched outline) | conjugate nets, Zadravec et al. 2010 |
| `structure_plus_cladding` (B) | structure = the supplied lath grid, unchanged; cladding = a principal PQ network on the same surface | flat_quad / separate_network | keep the lath structure; clad it separately | Schling & Wan 2022; Schling et al. 2022 |

**Planned adapters** (registered as descriptors only; not run):
- geodesic strips → developable cladding;
- asymptotic lamellas (AGG / AAG webs);
- cold-bent quads, judged by the existing d/52 screen;
- feature- or support-driven coarse layouts (Piker, Oval), which need
  declared supports and openings.

## Patch, inputs, budget

- **Patch.** The chart window spanned by design cells i 14–26 and j 0–7.
  This is the same region as Increment 05 G3 and includes the arched
  outline at v = 0.
- **Spacing.** h = 2,500 mm, the design's panel size.
- **Finishing.** `planarize_safe` (G1-validated): outline vertices fixed
  where a method places them on the outline; everything else free on the
  surface; edge_min 750 mm; corner ≥ 30°.
- **Budget.** At most 600 finisher iterations per proposal, and one
  proposal per method variant.

## Gates (flat_quad; demo placeholders, all `assumed`)

A proposal is **accepted** only if every panel meets all of:
- d_norm ≤ 1e-10;
- valid;
- edge between 750 and 4,000 mm;
- aspect ≤ 3;
- corner ≥ 30°;
- **sampled** deviation from the NURBS ≤ 50 mm, at vertices, edge
  midpoints and panel centres.

**Reported, not gated:**
- coverage of the patch;
- whether the outline is followed;
- edge-length CV;
- angle to the design lines;
- patch-level frame response (all boundary vertices pinned; a relative
  comparison only);
- for B, the bracket distance from each panel vertex to the nearest lath.

## Objective selection (fixed now)

Only accepted proposals are ranked.

| Scenario | Ranks the proposals that | Primary key | Tiebreak |
|---|---|---|---|
| S1 — flat glass, new structural grid allowed | have structure = panel_network | sampled deviation p95, lower is better | coverage, higher is better |
| S2 — keep the supplied laths | have structure = separate_network | p95 bracket distance, lower is better | sampled deviation p95 |
| S3 — keep the design's line character | have structure = panel_network | mean angle to the design lines, lower is better | sampled deviation p95 |

- **Coverage.** A proposal covering < 90% of the patch is flagged
  *needs trimmed edge panels*. It still ranks, but the flag is shown.
- **If no proposal is accepted for a scenario,** that scenario reports *no
  solution within this bounded search*, together with the blocking
  gates.
- **If different methods win different scenarios,** all of them stay as
  adapters. There is no single overall winner.

## Results (2026-10-09) — 0 of 5 accepted; no scenario has a winner yet

**Reproduce:** `$PY scripts/explore_patch_methods.py` → `runs/increment06/`.
That folder holds `results.json`, the seed and final OBJ and a PNG for
every proposal.

**Development fixes made before the official run** (each recorded):
- **Field integration.**
  - Rows normalised, because u and v chart coefficients differ by orders of
    magnitude, and `lsqr` stopped early.
  - A small Laplacian removes the checkerboard null mode.
  - The direction constraint is weighted above the spacing term.
  - The outline is held as an exact lattice level (Dirichlet).
  - Check: the iso-parameter field reproduces a clean grid (0 folds; edges
    2.2–2.8 m), pinned by `tests/test_explore.py`.
- **Principal families are combed by continuity.** Labelling them "closer
  to u" swapped them where the directions pass 45°, which folded the
  network.
- **Seed hygiene, the same rule for every network method.** Panels already
  invalid in the integrated network are dropped and counted. They are
  never finished.

| Proposal | Panels | Finisher | Planarity | Invalid | Sampled dev. p95 / max (mm) | Coverage | Angle to design lines | Failed gates |
|---|---|---|---|---|---|---|---|---|
| supplied (as designed) | 84 | max iterations | 3.9e-5 | 0 | 194 / 845 | 0.59 | 20.0° | planarity, max edge, aspect, deviation |
| **principal** (A) | 19 | **converged** | **1.5e-13** | **0** | 235 / 721 | 0.72 | 20.1° | max edge, aspect, deviation |
| conjugate to design u (C) | 27 | stalled | 1.8e-5 | 0 | 303 / 889 | 0.35 | 19.7° | planarity, max edge, aspect, deviation |
| conjugate to design v (C′) | 24 | **converged** | 1.6e-13 | 0 | **55 / 80** | 0.22 | 16.0° | max edge, aspect, deviation |
| structure + cladding (B) | 19 | converged | 1.5e-13 | 0 | 235 / 721 | 0.72 | 20.1° | max edge, aspect, deviation (bracket p95 764 mm) |

**What this shows:**
1. **The validated finisher plus a principal network reaches exact
   planarity on the real roof with all panels valid.** This is the first
   time. The field is right, but the **line spacing is not controlled**:
   principal lines spread apart, and with one lattice level every 2.5 m
   the edges range from 1.2 to 9 m. Large panels sag up to 0.72 m off the
   roof.
2. **There is a near-umbilic point in the patch** (anisotropy 0.056). The
   principal field is singular there, which gives 5% folded cells and the
   hole in the image. Piker and Oval would place an irregular vertex there
   by design.
3. **The conjugate-to-design strategy is limited by the geometry, not the
   solver.** The kept lines are asymptotic in places, so their conjugate
   partner becomes parallel to them: the minimum field angle is 0.15°
   (u-lines) and 0.07° (v-lines). C′ is the most faithful where it works
   (80 mm max), but covers 22% of the patch.
4. **B's cladding equals A's panels.** Its 764 mm bracket p95 means a
   principal cladding layer sits far from the supplied laths, so brackets
   would be large. That is useful information for the S2 scenario.

**Selection.** No scenario has an accepted proposal, so each reports *no
solution within this bounded search*. Every method is still retained as an
adapter: they fail for different, identified reasons.

**Next technical gap (one increment).** Line-density control and
singularity placement for network methods:
- Insert or terminate strips where spacing exceeds h_max (the Oval-style
  strip grammar already in `topology` / `curvature_grammar`).
- Put an irregular vertex at umbilics (Piker).

Both feed the same finisher and evaluator.
