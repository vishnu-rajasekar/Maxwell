# Topology options for the reference roof — FOR DESIGN REVIEW (nothing applied)

**Update, 2026-10-21:** these remain hypotheses, not the active task. The
[roadmap](ROADMAP.md) schedules constraint handling and bounded surface-first
exploration before topology alternatives. Increment 07 now has a qualified
review; its patch passes do not establish coverage. The singularity locations
and boundary index budget still require validation before mesh construction.
The “next study” text below records the earlier proposal only.

**Date:** 2026-10-10. **Status:** hypotheses for comparison; no option selected.
The user's subsequent direction is to make informed choices through bounded
research comparisons and later expose validated alternatives to the designer.
[DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) governs this process. Stars below
record the original implementer recommendations, not approved defaults.

**Reproduce:** `$PY scripts/topology_options.py` → `runs/topology_review/`:
- `roof_curvature_lines_umbilics.png` (plan view);
- `zoom_arched_end_cluster.png`;
- `topology_review.json` (every location, its index and curvature).

**Reference surface:** `tests/rhino/BaseSrf.3dm` (private Gensler geometry).
Curvature lines are traced at h = 2.5 m.

## What the curvature-line field shows

| Zone (plan, m) | What happens | Why it matters |
|---|---|---|
| **A — lower-left lobe** (x −20…10, y 0…35) | a clean, near-orthogonal curvature-line net | a regular circular PQ net works here; H2f, the experimental pass, lies in this kind of region |
| **B — neck and a diagonal band** (x −2…10, y 30…40; and from (−18, 26) to (5, 15)) | lines of one family bunch: spacing < 0.6 h over long runs | a single regular grid gives slivers here (the H2g failures) |
| **C1 — umbilic (12.7, 50.0)**, reported index −½, R 58 m | reported curved singularity | verify the field index and compare irregular or boundary treatments |
| **C2 — "umbilic" (12.3, 13.0)**, reported index −½, R 1,950 m | near-flat location at the outline | estimated 0.4 mm sag suggests testing a simpler treatment; exact panel gates still apply |
| **D — arched-end cluster** (x 21…34, y 55…67) | six singular points; net index +1 | lines loop around it; see below |

**Zone D in detail.** Of its six points:
- **three are flat points**, with R 780–4,200 m: (27.9, 61.2), (30.6, 59.5)
  and (33.3, 59.3);
- **three are curved umbilics**, with R 38–107 m: (21.4, 56.2), (25.9, 59.0)
  and (30.3, 66.5).

The near-flat classification is a diagnostic hypothesis. Curvature magnitude
alone does not determine direction-field conditioning, and low estimated sag
does not establish exact planarity or circularity of finite panels. Verify
these locations and actual candidate geometry under the decision process.

## Options, per zone (original implementer recommendation marked ★)

### Zone B — line bunching
- **B1. Strip termination.** End one curvature line in the band. This adds
  a valence-3/5 vertex pair, or a T-junction where the joint system
  allows. It keeps a single connected net.
- **B2 ★. Seam along a curvature line.** Split the roof into panel zones
  at a family-2 line crossing the neck. Each zone gets its own regular
  spacing, and the seam carries a mullion or structural line. This is
  common in façade practice; it needs a seam joint detail.
- **B3. Graded spacing.** Let h vary across the band. Test whether it can
  satisfy the existing size and adjacent-edge gates. A claimed need for
  ratios above 1.6 must be measured; relaxing a gate is a separate study.

### Zone C1 — umbilic at (12.7, 50.0)
- **C1a ★.** Test a valence-5 vertex pair or a single valence-6 vertex
  near the reported umbilic. Verify the index convention and boundary
  budget, then construct and solve each local mesh. Matching an index does
  not by itself establish valid circular panels or a workable joint.
- **C1b.** Put the B2 seam or a zone boundary through the umbilic, so no
  interior irregularity is needed.

### Zone C2 — flat point at (12.3, 13.0) on the outline
- **C2 ★. Test no special treatment.** It is near-flat and on the
  boundary; retain this simplification only if the actual panel gates pass.

### Zone D — the arched-end cluster
- **D1. One irregular vertex group per curved umbilic** (the three curved
  ones). This is the busiest option: several valence-3/5 pairs within
  about 12 m.
- **D2 ★. A separate zone with a different panel system.** Use a *planar
  conjugate* (not circular) regular grid, or a near-orthogonal fair grid
  over the near-flat part. Test whether this removes the difficulty on
  this region. Circularity is dropped only in this zone, under an explicit
  planar-only contract, and the proposed zone boundary is a B2 seam.
- **D3. Designer edits the NURBS locally.** Paired +½/−½ points can cancel
  under small surface edits. This changes the design surface, so it
  needs the designer.

## Next study: obtain evidence before selecting a topology

Follow [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md): first compare the unchanged
grid, B1, B2 and B3 on the same zone-B transition with an adjacent clean region.
Freeze the contract and budget before solving; the pending Increment 07
manual checkpoint remains a prerequisite. C1 and D follow on representative
regions at subsequent checkpoints. D2 changes the circularity contract and
must be reported separately. The full-roof choice comes after interface checks.

The original statements above about required valence, flat-point treatment,
spacing limits and regularity through umbilics are hypotheses to validate,
not sufficient evidence for approval. No B/C1/D option has been selected by
the user's instruction to establish this comparison process.

## Correction, 2026-10-15: valence parity (source: Piker, McNeel forum)

See `../research_notes/mcneel_pq_conical_threads.md`. A curvature-line
(circular) net admits only **even-valence** irregular vertices. Valence 3 or 5
has index ±¼, which swaps the two principal families. Hence, for the circular
contract:
- **C1a:** only the single valence-6 vertex remains; the valence-5 pair is
  withdrawn.
- **B1:** strip termination must be a T-junction (or end at a seam), not a
  3/5 pair.
- **D1:** valence-3/5 pairs are withdrawn. A +½ umbilic corresponds to a
  valence-2 vertex. Piker describes valence 2 as useful in dome/bowl regions,
  so it stays a candidate until a constructed example is checked. Alternatives
  are a seam or boundary placement, or a non-circular zone (D2). (Softened
  after Codex review: the earlier "must" was too categorical.)

Plain PQ (conjugate) nets may allow odd valences; this is unverified. The
earlier options above are kept as recorded.

**Boundary options for comparison** (distinct techniques):
- slide-off, where surface attraction is released at the reference boundary;
- a skirt ring;
- extend-and-trim.

The first controlled test, a 2×2 of plain/circular PQ × outline attraction or
slide-off, is in `INCREMENT_08_BOUNDARY_2X2.md`.
