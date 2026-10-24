# Increment 08 — boundary × circularity, 2×2 (pre-registered)

**Origin:** Codex review of the McNeel PQ / curvature-line threads, relayed by
the user on 2026-10-15. Piker's examples fit a square grid to a target surface
and let it slide and rotate as constraints tighten, but warn that a constrained
boundary hampers this. Cobra's design-layout seeds were blocked by panel
validity in Increment 07 (H2, H2b, H2e). Two changes could explain that block:
circularity, and outline attraction. Changing both at once would not tell us
which mattered.

**Question:** on one representative boundary patch, how much do (i) the
circularity constraint and (ii) the outline restriction each contribute to the
validity block?

This was written before any Increment 08 solve. It is not self-approved, and
the Increment 07 manual review is still pending.

## Fixed conditions (identical in all four cells)

| Item | Value |
|---|---|
| Reference | `tests/rhino/BaseSrf.3dm` (exact NURBS, mm) |
| Patch | The H2b patch: design-grid cells i 10–22, j 0–7. It is umbilic-free, and row j = 0 lies on the real outline (the NURBS v = 0 edge). |
| Seed | The design layout on that patch, unchanged; the same seed in every cell |
| Solver | `solve_hybrid`, H2f best settings: w_fair 1.0, w_prox 1.0, tangential fairness, all other HybridConfig defaults |
| Anchoring | The two corners away from the outline are pinned. The three non-outline sides get the same boundary surface attraction as Increment 07. |
| Gates | As amended in H2f-E (see below) |

## The four cells

|  | Outline attraction (Increment 07 behaviour) | Boundary released / slide-off |
|---|---|---|
| **Plain PQ** (circularity off) | A | B |
| **Circular PQ** (circularity on) | C | D |

- **Outline attraction:**
  - row j = 0 is attracted point-to-curve to the v = 0 edge;
  - its two end corners are pinned (as in H2b).
- **Slide-off** (Piker's definition):
  - no outline attraction, and the outline corners are not pinned;
  - any vertex whose closest reference point lies on the reference boundary
    gets zero surface attraction, so it can leave across the edge.

  This is not a skirt and not an extended surface.

## Gates and reported measures

- **Hard gates in every cell:**
  - planarity ≤ 1e-10, after export and reload;
  - validity: edges 750–4,000 mm, corner ≥ 30°, aspect ≤ 3;
  - adjacent-edge ratio ≤ 1.5;
  - geodesic turning ≤ 20° (the experimental gate, H2f-E).
- **Circularity** ≤ 1e-10 after export is a hard gate in C and D only. It is
  reported in A and B.
- **Deviation:**
  - samples are nodes, edge midpoints and face centres;
  - samples whose closest reference point is interior give the on-surface
    deviation; the provisional 500 mm cap applies to these;
  - samples projecting onto the reference boundary are reported as
    **overhang** beyond the outline, not as deviation.
- **Coverage** is reported, not gated:
  - the maximum gap between the outline and the mesh's outline row;
  - the maximum overhang;
  - the patch area against the seed.
- **Always reported:** 3D member kink, stop reason, iterations and time.

## Budget and stopping

- Exactly 4 solves, one per cell. There is no tuning: a cell that is blocked
  or fails is recorded as such.
- All seeds and finals are saved as OBJ, with one PNG per cell and
  `runs/increment08/results_2x2.json`.

## Interpretation, fixed in advance

- **B passes and A fails:** outline restriction is a blocker for plain PQ.
- **D passes and C fails:** the same, for circular PQ.
- **A and B pass, C and D fail:** circularity is the blocker on this seed.
- **All four fail:** report the blocking gates. The seed layout itself is the
  next suspect, not further boundary techniques.

Next, test trimming on any passing slide-off result. It must report panel
types, short edges and coverage, and must not snap nodes back to the outline
in a way that breaks planarity. After that, a full-roof run of the supported
configuration.

## Results (2026-10-15) — 0 of 4; all fail before the polish phase

Reproduce with `$PY scripts/increment08_boundary_2x2.py --slideoff legacy --out runs/increment08`
(the pre-repair slide-off projector; see Repair round 1). Outputs are
`results_2x2.json` plus, per cell, the seed OBJ, final OBJ and PNG. A legacy
replay into a scratch folder matches all saved OBJ and PNG files byte for byte.

**Seed** (design layout, 13 × 8 nodes):
- planarity 2.3e-2, circularity 0.43;
- valid; edges 1,595–3,089 mm; aspect 1.69;
- area 409.9 m², with the outline row on the edge (< 0.05 mm).

| Cell | Stop | Planarity | Min edge | Area m² | Outline gap mm | Dev p95/max mm | Failed gates |
|---|---|---|---|---|---|---|---|
| A plain, outline | blocked at it 9 | 1.5e-2 | 750 | 284 | 325 | 290 / 564 | planarity, aspect, dev |
| B plain, slide-off | blocked at it 9 | 1.3e-2 | 750 | 155 | 10,856 | 76 / 174 | planarity, aspect |
| C circular, outline | blocked at it 9 | 1.1e-2 | 750 | 343 | 747 | 474 / 925 | planarity, circularity, aspect, geodesic, dev |
| D circular, slide-off | blocked at it 9 | 1.5e-2 | 750 | 177 | 8,005 | 97 / 237 | planarity, circularity, aspect |

**Mechanism, the same in all four cells.**
- Planarity barely improves (2.3e-2 → 1.1–1.5e-2).
- The patch **shrinks tangentially**, losing 16–62% of its area, until edges
  reach the 750 mm floor. The validity line search then blocks the step.
- A possible mechanism (a hypothesis, not tested): proximity is
  point-to-plane, so it does not resist sliding along the surface; and the
  planarity rows are scaled by a fixed seed diagonal, so shrinking a skewed
  quad may be a cheap way to reduce them.
- The stop reason is recorded as "no valid polished iterate" because the
  block occurs before the polish phase. The underlying termination is
  "blocked by validity" in all four cells (now reported separately as
  `termination`).

**Interpretation (pre-registered rule: all four fail).** Wording corrected
in repair round 1 (see below); the original wording overstated the cause.
- Removing either tested restriction (circularity, or outline attraction) did
  not suffice on this seed: plain PQ blocks like circular PQ. This does not
  show that neither restriction contributes.
- Slide-off made coverage much worse. The patch retreated 8–11 m from the
  outline instead of rotating into alignment. This is a variant of Piker's
  warning that slide-off meshes can drift.
- Tangential shrinkage is the observed failure mode; its complete cause is
  not established. Candidate explanations to test are the **seed layout**
  (design quads far from a conjugate net) and the solver's **missing
  tangential anchoring**.
- Shrinkage is not specific to the design seed. Every saved H2f run with the
  traced seed (`runs/increment07/H2f_traced_h2500_*`) also lost 22–34% of its
  area (331.4 m² → 217.9–258.0 m²). Those runs stayed above the edge floor
  (minimum edges 975–1,282 mm) and so were not blocked. (Corrected
  2026-10-17; the earlier text said H2f did not shrink.)
- **Departure from the pre-registered rule, declared.** For "all four fail",
  the rule named the seed layout as the next suspect. On Codex's
  recommendation (review of 2026-10-17), tangential anchoring is now tested
  alongside the seed hypothesis, and first. This was decided after the
  results, not before.

**Smallest tests that would separate the causes** (not run; budget closed):
1. The same 2×2 with a tangential regulariser: soft closeness to the seed in
   all three directions, or edge-length preservation. It tests whether
   anchoring alone unblocks plain PQ on the design seed.
2. A curvature-aligned seed reaching the outline: the traced net extended
   past the v = 0 edge (extend-and-trim). It tests the seed hypothesis with
   the boundary handled as Piker recommends.

Not self-approved; stop for review.

## Repair round 1 (2026-10-17) — slide-off proximity masked; outcome unchanged

**Defect (Codex review, `.agents/review-log.md`, 2026-10-17).** The original
slide-off projector set the target to the vertex itself but returned the
normal, so the proximity row stayed active with zero current residual. That
row still penalised normal motion in the next step, so slide-off did not
fully release the boundary vertices as specified.

**Repair.**
- `solve_hybrid` (`planarize/tang_hybrid.py`) accepts an optional third
  projector output, a boolean `active` mask. Masked vertices get proximity
  weight zero, overriding `w_prox_boundary`; their normals are still used by
  the fairness and outline rows. Callers that return two values are
  unchanged.
- `HybridResult.termination` keeps the underlying loop exit when
  `stop_reason` becomes "no valid polished iterate".
- The runner's slide-off projector returns the mask. Its default output
  folder is now `runs/increment08_repair1/`. The original evidence in
  `runs/increment08/` is kept unchanged as the pre-repair record.
- Regression `test_masked_proximity_does_not_resist_normal_motion`: a single
  quad over z = 0 with a lifted fixed corner. Over one step, the free corner
  moves 0.0430 m with no proximity term. It moves the same with a masked term,
  including with a boundary weight override of 1e3. With unmasked proximity
  it moves 9.6e-7 m (9.6e-10 with the override). The pre-repair zero-residual
  row also gives 9.6e-7 m.

**Replay** (same seeds, settings, gates and budget; 4 solves):
`$PY scripts/increment08_boundary_2x2.py` → `runs/increment08_repair1/`.

| Cell | Stop / termination | It | Planarity | Area m² | Outline gap mm | Dev p95/max mm | Failed gates |
|---|---|---|---|---|---|---|---|
| A plain, outline | no valid polished / blocked by validity | 9 | 1.5e-2 | 284 | 325 | 290 / 564 | planarity, aspect, dev |
| B plain, slide-off | no valid polished / blocked by validity | 8 (was 9) | 1.3e-2 | 155 | 10,856 | 77 (was 76) / 174 | planarity, aspect |
| C circular, outline | no valid polished / blocked by validity | 9 | 1.1e-2 | 343 | 747 | 474 / 925 | planarity, circularity, aspect, geodesic, dev |
| D circular, slide-off | no valid polished / blocked by validity | 9 | 1.5e-2 | 178 (was 177) | 7,992 (was 8,005) | 96 (was 97) / 240 (was 237) | planarity, circularity, aspect |

- **Still 0 of 4.** A and C are unaffected by the repair; their final OBJ
  files are byte-identical to the original run.
- **The mask changed exactly one solve step.** In cells B and D it masked 11
  of the 13 outline-row vertices (not the two at the i = 0 end) on the seed.
  The solver's first projector call is initialisation and does not use the
  mask, so only iteration 1 was affected. From iteration 2 on, no vertex was
  masked: every closest reference point was interior, so slide-off behaved
  as ordinary surface attraction.
- Slide-off as defined was therefore barely exercised. The repaired B and D
  are not a sustained slide-off test. The definition releases vertices beyond
  the edge but does nothing to stop a retreat inward.

**Additions after an internal check** (two Claude subagents, given only the
review criteria and the artefacts; this is not the independent Codex review):
- The solver now rejects a mask that is not a bool array of shape (nV,).
  Before, a scalar `False` silently disabled all proximity rows.
- New test `test_masked_proximity_keeps_normals_for_fairness`, on a 4 × 4
  grid with tangential fairness. It catches the forbidden substitute of
  zeroing the normals for masked vertices, which the single-quad test did
  not: checked by mutation on a copy outside the repository.
- New test `test_malformed_proximity_mask_is_rejected`.
- `--slideoff legacy` restores the pre-repair projector so the original
  evidence can be reproduced.
- Suite: 255 passed. Masked replay: OBJ and PNG byte-identical to
  `runs/increment08_repair1/`, JSON equal apart from timings.
- Claims corrected: H2f shrinkage, the mask timing, the mechanism wording,
  the missing "(was …)" values, and the reproduction command.

Not self-approved; returned for independent review before the anchoring
experiment.

## Measurement and provenance fixes (2026-10-19, after Codex's A / PASS of repair round 1)

- **"Outline gap" is a correspondence distance.** In both tables above it
  means: take the u of each outline-row vertex's closest surface point, then
  measure to the edge point (u, v = 0). It is not the nearest distance to the
  outline, and it can exceed it. Codex measured the nearest distance with the
  curve projector (2026-10-18): B 10,178 mm (reported 10,856), D 7,828 mm
  (reported 7,992). Neither vertex-only measure establishes continuous
  coverage. The historical values stay as recorded, now labelled; the runner
  writes the definition into `metric_definitions` in the results JSON. The
  next study must declare and validate its own coverage measure.
- **Provenance.** Results JSON now records `slideoff_variant`, at top level
  and per row, and the effective `HybridConfig` per row.
- **Evidence protection.** `--slideoff legacy` requires an explicit `--out`.
  Any run refuses to replace an existing `results_2x2.json` unless
  `--overwrite` is passed.
- **Check.** A masked replay into scratch gives OBJ and PNG byte-identical to
  `runs/increment08_repair1/`, and the JSON is equal apart from timings and
  the new keys. Saved evidence untouched.
