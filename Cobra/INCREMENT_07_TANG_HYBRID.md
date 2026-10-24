# Increment 07 — Tang hybrid: planar + circular + fair, off-surface allowed (pre-registered)

**Review completed 2026-10-19:** qualified PASS for the current solver and
bounded method evidence; the original roof experiment remains negative.
See [REVIEW_INCREMENT_07.md](REVIEW_INCREMENT_07.md) and
`runs/increment07_review_20261019/`. Historical H2d h2500 finals do not
reproduce with the current solver; current replays are preserved separately.
The original gates and historical evidence are unchanged. Corrections to
interpretation below do not retrospectively change acceptance decisions.

**User goal (2026-10-09):** "achieve planarity, fairness and circularity even
at the expense of nodes snapping out of the surface; combine all the research
into a hybrid strategy; don't stop till you finish."

**Sources:**
- Tang, Sun, Gomes, Wallner, Pottmann, *Form-finding with polyhedral meshes
  made simple*, SIGGRAPH 2014 (slides in `SIGGRAPH/`):
  - hard quadratic constraints (planarity (vᵢ−vⱼ)·n = 0, unit normals,
    circularity ‖vᵢ−c‖² = ‖vⱼ−c‖²);
  - soft energies (fairness, tangential fairness);
  - guided projection ‖Hx−r‖² + ‖ε(Kx−s)‖² + ‖δ(x−xₙ)‖².
- Pottmann & Wallner: circular meshes are discrete curvature-line nets,
  with offsets and torsion-free nodes.
- Piker / Oval: a regular, designed coarse topology.
- Increment 05: the validity-preserving finish.

Recorded as pre-registered before any Increment 07 code ran. The independent
review and current-state reproduction are now recorded separately above.

## Hybrid strategy

1. **Topology.** Keep a *regular* structured grid (the design's own
   connectivity), so fairness has well-defined polylines. A structured grid
   has no internal holes or trims, but this does not establish coverage of
   the design region: its extent and subsequent shrinkage must be measured.
2. **Hard constraints.**
   - Planarity: a unit normal per face, and (vᵢ−vⱼ)·n = 0 on every edge.
   - **Circularity:** a centre per face, and ‖vᵢ−c‖² = ‖vⱼ−c‖² for
     consecutive corners. Coplanar points equidistant from c lie on one
     circle.

   Circularity constrains panel shape. It does not enforce uniform spacing
   or establish that the off-surface mesh follows the reference surface's
   principal lines; spacing and layout require independent checks.
3. **Soft energies.**
   - Fairness along both polyline families: vᵢ ≈ (vᵢ₋₁+vᵢ₊₁)/2.
   - **Proximity to the NURBS, weak** (point-to-plane). Nodes may leave the
     surface, as asked; deviation is reported and capped only loosely.
   - Outline attraction for the real-outline row (point-to-curve, softer
     than hard).
   - Tang's damping δ.
4. **Schedule.** The guided projection runs with fairness kept, proximity
   weak and δ fixed. Then a polish: the soft weights decay to near zero,
   so the iteration becomes Newton on the hard constraints, down to
   the measured tolerance in successful runs. Every iterate's validity is
   checked. The best valid polish iterate is returned when one exists;
   otherwise failed diagnostic geometry is returned and may be invalid.

## Independent metrics and gates

`flat_circular_quad` panel system; all limits `assumed`.

| Gate | Rule |
|---|---|
| planarity | d_norm ≤ 1e-10 (existing metric) |
| **circularity** | per face, c = circumcentre of (v₀, v₁, v₂) in their plane, R its radius; c_norm = \|‖v₃−c‖ − R\| / L ≤ 1e-10. This is the same floor argument as planarity; tested on exact cyclic quads with translation and scale. |
| validity, shape | valid; edge 750–4,000 mm; aspect ≤ 3; corner ≥ 30° |
| **fairness** | the max turning angle between consecutive edges along every polyline is ≤ 20°, and the max ratio of adjacent edge lengths along a polyline is ≤ 1.5 |
| surface deviation | sampled against the NURBS: **reported**, with a loose cap of 500 mm (the user accepts off-surface nodes) |

## Gates, in order

**H1 — positive control.** The meridian/parallel net of a one-sheet
hyperboloid is exactly planar and circular (isosceles trapezoids are
cyclic). It is perturbed by 5% and 15% of the spacing. Required:
- it returns to planarity and circularity ≤ 1e-10;
- 0 invalid panels;
- the fairness gates pass;
- the deviation is ≤ 5% of the spacing.

**H2 — roof patch** (the Increment 05/06 patch: 84 panels, the arched
outline). The starts are:
- (a) the design patch;
- (b) the on-surface conjugate reparameterization (Increment 04 C).

Each is run with fairness weights {0.1, 1.0} and one proximity weight
(0.01). That makes 4 runs. A run is accepted if every gate passes.

**H3 — full roof** (560 panels), only if H2 has an accepted run. It uses
the best H2 configuration unchanged.

**Decision after a negative result.** Report the blocking gates and the
trade-off curves (deviation against fairness), and stop for the user.
Planarity and circularity tolerances are not relaxed.

## Amendment H2b (2026-10-09, after the H2 runs; does not replace H2)

H2 is negative (see the results). The principal-field analysis on the NURBS
found **index −½ umbilics**: one at (u, v) = (205.1, 29.1), inside the H2
patch, plus seven more, clustered at u 235–282 and at (85.5, 83.2).

A regular grid cannot be a curvature-line (circular) net across an index
±½ singularity.

**H2b** therefore runs the identical H2 configuration on an
**umbilic-free** patch: cells i 10–22 and the same j 0–7 (including the
outline). It tests whether the hybrid works on the real roof where the
topology is compatible. H2's negative result stands as recorded.

## Results (2026-10-09)

Reproduce with `$PY scripts/increment07_tang_hybrid.py --gate H1|H2|H2b|H2c|H2d|H2e|H2f|H2g`
→ `runs/increment07/` (results JSON, plus seed/final OBJ and PNG for every
run). H2b to H2g are amendments or exploratory runs, labelled as such.

### Solver development (each step recorded; H1 rerun after every change)

1. **Increment form plus elimination of fixed vertices.** Solving for the
   absolute state through normal equations conditioned around 1e12 left a
   floor near 1e-8. The step is now solved as an increment, so rounding
   error scales with the residual.
2. **The final stage drops the soft rows.** Faded soft rows held the hard
   residual at about (soft weight)²; the final stage is now an exact
   minimum-norm Newton step, Aᵀ(AAᵀ + εI)⁻¹ r, on the hard constraints only.
3. **Tangential fairness, pinned corners, boundary attraction and a
   validity-preserving line search.** H2 run 1 shrank the mesh to a point,
   which is Tang's warning about fairness without anchoring.
4. **A hard-row weight of 100.** With equal weights the step was a
   compromise and the hard constraints never progressed.
5. **Circle centres held in the face plane: n·(c − v₀) = 0.** Without it
   the centres drifted along each face's axis, leaving circularity rows
   ill-conditioned and convergence linear.
6. **Monotone invalid-panel count.** The number of invalid panels may never
   increase. This can allow repair of a seed with slivers, but does not
   guarantee repair or preserve each panel's individual validity. A failed
   return can remain invalid; acceptance is checked independently.

**H1 — PASS.** Hyperboloid principal net perturbed by 0, 5 and 15%:
- planarity ≤ 8e-16 and circularity ≤ 2e-15;
- 0 invalid panels;
- fair (turn 9.7°, ratio 1.19);
- deviation 2.7% of the spacing.

### H2 (pre-registered) — 0 of 4

- **Design-layout and regrid-C seeds:** no collapse, but blocked by panel
  validity (edges driven to the 750 mm floor). A circular quad needs
  opposite angles summing to 180°. The design quads are skewed (corner
  angles 64–115°), so circularity demands a large layout change.
- **An index −½ umbilic** at (u, v) = (205.1, 29.1) lies inside the H2
  patch. Umbilic map of the roof, at index ±½: (85.5, 83.2), (205.1, 29.1),
  (234.6, 44.6), (252.6, 52.6), (263.1, 54.7), (264.1, 67.2),
  (269.6, 76.7), (282.1, 52.1).

### Amendments

| Run | Seed / setup | Result |
|---|---|---|
| H2b | design seed, umbilic-free patch | 0/4, blocked at the edge floor; layout and anchoring remain hypotheses |
| H2c | integrated principal seed, small | converges (planarity 8e-16, circularity 3e-15, valid); both runs fail edge maximum, aspect, deviation and turning gates; one also fails length ratio |
| H2d | integrated principal seed, larger window | historical h2500 results are not reproduced by the current solver; two current h2500 runs converge, but all eight still fail the original gates; see the dated review |
| H2e | design seed with circularity ramped in | blocked at the edge floor |
| **H2f** | **traced curvature-line seed** (the tracer is validated on the hyperboloid: `test_traced_curvature_lines_follow_known_principal_lines`), window u 40–195, v 0–60, 50 panels, 9 configurations | **all 9 converge, all panels valid**; detail below |
| H2g | largest umbilic-free windows (120 / 165 vertices) | planarity and circularity reach 1e-15 and fairness is good, but 5 / 16 invalid panels remain where the curvature lines converge strongly |

**H2f detail.** Converges at planarity ≤ 2e-12 and circularity ≤ 6e-12.
With proximity ≥ 0.3:
- edges 1.0–3.8 m;
- aspect ≤ 2.44;
- adjacent-edge ratio 1.10–1.42;
- **geodesic turning 13–17°**;
- sampled deviation from the NURBS 245–573 mm max.

The best run is fair 1.0, proximity 1.0: planarity 1.1e-15, circularity
7.3e-15, edges 1.19–3.57 m, aspect 2.18, ratio 1.11, geodesic turning
13.5°, deviation 302 mm p95 / 430 mm max.

**Under the pre-registered gates, every H2f run fails the 3D turning gate**
(≤ 20°, measured 25–28°). **That gate is miscalibrated.** 3D turning
includes the surface's own normal curvature, about κₙ·L = 0.17 m⁻¹ ×
2.5 m ≈ 24° per panel, and the design itself turns 43°.

**Proposed correction, for the user's approval:** gate fairness on the
**geodesic** (in-surface) turning, ≤ 20°. Under it, the six H2f runs with
proximity ≥ 0.3 pass every gate. **Not self-applied:** they stay marked
"accepted = False" under the pre-registered contract.

H2g shows short-edge failures on two larger interior windows. It motivates
line-density studies; it is not a full-roof test or proof that topology is
the only possible remedy.

## Hybrid strategy — what now works and what remains

**Works** (method validated; real roof, umbilic-free region):
1. Exact NURBS reference.
2. Curvature lines traced on it (validated).
3. A structured seed.
4. The Tang hybrid: hard planarity and circularity (with centres held in
   plane), tangential fairness, weak proximity, damping.
5. Monotone validity and an exact Newton finish.

**Remains** (candidate studies; topology changes require a design decision):
- **Line-density control:** end or merge curvature lines where they
  converge (H2g slivers).
- **Singularity diagnosis and possible irregular vertices.** The eight
  reported locations are candidates; later diagnostics have not closed the
  boundary index budget. Neither this study nor an index count establishes
  a required topology for an off-surface solution.

Strip collapse/insertion and irregular vertices are possible treatments,
not established necessities. Their placement and joint consequences need
explicit study. Layout and anchoring remain competing explanations.

## Amendment H2f-E (2026-10-10, user decision via Codex's report)

- **Fairness:** geodesic turning ≤ 20° is adopted as an **experimental
  study gate** (assumed, not a project requirement). 3D member kink is
  still reported separately.
- **Deviation:** the 500 mm cap stays **provisional**.

`$PY scripts/increment07_rescore.py` → `runs/increment07/rescore_H2f.json`
re-checks planarity and circularity on the exported, reloaded OBJs.
**5 of 9 H2f runs pass under the experimental rule.** That corrects the
earlier "six": the fair 1.0 / prox 0.3 run is 573 mm max, over the cap.

The best run is fair 1.0 / prox 1.0:
- after export: planarity 1.1e-15, circularity 7.3e-15;
- geodesic turning 13.5°; 3D kink 26.8° (reported);
- deviation 302 mm p95 / 430 mm max.

These are method demonstrations, **not accepted project solutions**.
Topology options for review are in `TOPOLOGY_OPTIONS.md`.
