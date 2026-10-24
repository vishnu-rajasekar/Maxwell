# Evidence-led design decisions

**Current ordering:** the [roadmap](ROADMAP.md#current-strategy--2026-10-19)
and [active task queue](TASKS.md#active-queue--2026-10-19) supersede the earlier
zone-B-first proposal. The next task is the constraint preflight, followed by
solver hardening and surface-first exploration. This does not select a roof
topology or change historical acceptance criteria.

**Continuing user direction, 2026-10-10:** make research and development choices through
informed comparisons, then expose validated alternatives as interactive
design options. This document defines that workflow. It does not select a
roof topology or approve an unreviewed numerical result.

## Strategy evidence audit — 2026-10-21

Treat assistant summaries as claims to check, not specifications or proof.
The current strategy rests on the following distinctions.

| Evidence | What was inspected | Decision consequence / limitation |
|---|---|---|
| Increment 07 | [Independent review and replay](REVIEW_INCREMENT_07.md): qualified PASS; original H2 negative; H2f shrinks 22–34% | Keep the working numerical controls. A planar clean patch does not qualify coverage or the full roof. Historical H2d h2500 provenance is incomplete. |
| Increment 08 | [Review log](../.agents/review-log.md), 2026-10-18: proximity-mask repair passed; 0/4 accepted | The repair is closed. Preserve the failed cases and investigate anchoring/constraint handling under matched coverage. |
| Claude optimizer probe | Read `optim/compare_optimizers.py`, `compare2.py`, `results2.json` in the scratch root listed in Increment 09 | The saved table records minimum-norm GN reaching 1e-10 at iteration 4 and L-BFGS at 7,398. This was not independently rerun for timing here and is not a production constrained-solver comparison. |
| Collapse diagnosis | Independently recomputed edges from saved `results2.json` geometry | 62/88 quads have an edge below 0.75 m; shortest edge ≈ 2.24e-16 m. The saved area ratio is 0.564. This supports an anti-collapse/coverage gate, not an impossibility theorem. |
| Three remesh probes | Read `fields/qr_tang.py` and the uniform/guided/dense summary JSONs | All are rejected exploratory cases. Near-99% reported area is not a coverage proof, nor evidence that irregular vertices caused the difference. Guidance, seeds and constraints were not controlled across earlier experiments. |

The optimizer probe's main convergence comparison has no surface or boundary
constraint, size bounds or fairness requirement. Its later “fixed outline”
experiment uses a finite anchor penalty, not eliminated fixed coordinates.
Its surface-deviation formula is a local normal-distance approximation, not a
certified closest distance. L-BFGS is quasi-Newton, and the compared iterations
have different costs. Preserve the scripts/results as provisional evidence;
do not promise their timings or ranking for the roof. The remesh runner also
omits the adjacent-edge-ratio acceptance gate while reporting that metric;
do not label its contract identical to Increment 08 without qualification.

Intake identities (not yet a durable benchmark bundle):

```text
compare2.py           SHA-256 85a22bbd3d98c4d20732882c5b49d3f5ef8bd33a6e6ccfdf91178b35f2a8c1af
compare_optimizers.py SHA-256 ef09afc41b5d8ea379abe0c2e0a4d43a826bc23501bfe5a331d6288eb513b686
results2.json         SHA-256 272a7178aebcb4f8dee3a1ff2550a349772a35deb17003d89fefb3957579237a
```

### Scientific claims we will and will not build on

- **Tang is a strong starting point, not the only route to planar meshes.**
  Its auxiliary-variable guided projection combines constraints with fairness;
  convergence still has to be measured. Exact restricted deformation spaces
  also exist for already-planar meshes. Neither result promises every imposed
  roof layout can satisfy every design bound. Sources:
  [Tang et al. 2014](https://www.geometrie.tuwien.ac.at/geom/ig/publications/2014/formfinding22014/formfinding22014.pdf),
  [Poranne, Chen and Gotsman 2015](https://roipo.github.io/publication/2015-poranne-linear/linearPM.pdf).
- **Surface editing is a legitimate design lever.** Continuous deformation
  has been used for panelisation rationalisation. That supports investigating
  the lever, not claiming the cited method preserves our supplied connectivity
  or proves a small edit will suffice. Our fixed-UV spline formulation is a
  proposed implementation to test.
  [Jadon et al. 2022](https://cris.haifa.ac.il/en/publications/continuous-deformation-based-panelization-for-design-rationalizat/).
- **Topology, density and shape are distinct controls.** Oval's work motivates
  coarse strip/singularity alternatives and similarity-aware comparison. An
  L-system can encode such topology edits; it is not restricted to ornament.
  Grammar validity still does not establish a valid geometric embedding.
  [Oval et al. 2024](https://pure.tudelft.nl/ws/portalfiles/portal/212873390/1-s2.0-S0010448524000782-main.pdf),
  [Oval et al. 2023](https://journals.sagepub.com/doi/10.1177/09560599231207650).
- **Cold bending is not a single geometric tolerance.** Geometry/learning can
  assist an engineering model, but that model and its material/restraint domain
  need validation. Keep the current geometric screen labelled as a screen.
  [Gavriil et al. 2020](https://cdl.ethz.ch/publications/computational-design-of-cold-bent-glass-facades/).
- **No universal neural-network error floor or training-set size has been
  established here.** Deferring learning is a product/verification decision,
  not proof it cannot help. Warm starts, learned models and layout prediction
  remain hypotheses to compare under held-out, equal-budget evaluation.
- **No universal infeasibility conclusion follows from the remesh failures.**
  Orthogonality alone is not the defect: principal directions are orthogonal
  and conjugate. Finite mesh quality, field alignment, boundary compatibility,
  anchoring and the solver are separate causes to test. Moving off the original
  surface need not mean shrinking it. A failed run is not a theorem about all
  grids, local algorithms or panel families.

## Decision: shape first, then layout, then topology

This follows the user's preferred design workflow, not a claim that Shape
always produces the best solution. Offer a bounded deformation of a separate
surface copy while preserving connectivity and UV samples. Hold prescribed
supports, boundary conditions and guides; show physical displacement and
fairness over the whole requested region. If the designer rejects the result,
expose small layout changes, then topology changes. Do not automatically grant
more deformation or lower a gate.

The immutable original reference, candidate surface and actual panel mesh
must remain distinct. Independently measure panel-interior departure and
surface departure against the original; do not score only the new surface's
own vertices. A numerical optimum is locally found, not certified globally
minimal. Surface regularity and whole-region visual quality belong in the
comparison, not only smoothness at grid nodes.

## A decision has two stages

Research establishes where an option works, its costs and its limitations.
The designer then chooses among applicable options according to project
priorities. An experimental winner is a conditional recommendation, not a
universal default. B2, C1a and D2 currently remain untested recommendations.

For each material decision, record:

| Field | Required content |
|---|---|
| Question | One observable problem and the region or capability affected |
| Baseline | Current method under the same conditions, including failures |
| Options | Stable IDs; what each changes; applicability and prerequisites |
| Hypothesis | Expected benefit, mechanism, main risk, evidence that would refute it |
| Fixed conditions | Reference and units, region/coverage, boundary rules, panel system, target spacing, solver settings, supports, bracing, sections and loads |
| Contract | Hard gates, measured trade-offs, assumptions and unknowns |
| Budget | Exact configurations, perturbations and stopping rules, fixed before running |
| Evidence | Code/input/configuration identity, commands, all seed/final geometry, metrics, views, failures and export checks |
| Conclusion | Eligible options, uncertainty, conditional recommendation and what would change it |
| Status | Proposed → specified → evaluated → independently reviewed → available for design |

Record subsequent design selections separately, with the selected option,
project conditions, rationale and user overrides. Preserve earlier records.
If evidence motivates a changed criterion, version the contract and show
both verdicts; do not rewrite the original experiment as a pass.

## Compare feasibility before preference

Every accepted flat-panel option must pass the existing normalized planarity
gate of 1e-10 after export/reload, panel validity and the declared design
limits. Circularity is additionally mandatory for a circular-panel contract.
Failure of a hard gate cannot be offset by a better weighted score.

Among qualifying candidates, compare deviation, spacing, in-surface turning,
3D member kink, panel dimensions, seam length, node complexity, structural
response and computation cost. Show the actual values and geometry before
any aggregate ranking. Pareto comparisons are meaningful only for candidates
with compatible contracts and engineering assumptions. Visual coherence is
a documented designer judgement, supported by consistent views, not a
claim proven by a single fairness score.

Unknown joint or structural conditions remain unknown. A geometry-only pass
is not fabrication acceptance. An unstable structural model cannot rank as
an efficient candidate. Adding a seam must not silently add supports or
release member forces. Specify the seam connectivity and load transfer;
where these are unresolved, label structural comparisons conditional.

Use matched coverage and target spacing. Report actual panel count, covered
area, holes, trims and seam treatment so an option cannot improve by omitting
difficult roof regions. Sample panel interiors and boundaries for deviation,
not just nodes; state the sampling resolution and its convergence limits.

## Current topology questions and competing hypotheses

The source options and locations are in [TOPOLOGY_OPTIONS.md](TOPOLOGY_OPTIONS.md).

| Decision | Alternatives to compare | Main discriminating evidence |
|---|---|---|
| B: excessive line density | unchanged traced net; B1 termination; B2 seam; B3 graded spacing | Valid panels and coverage under identical size limits; seam and node consequences; deviation and spacing trade-off |
| C1: curved singularity | unchanged net; C1a split irregularity or single irregularity; C1b boundary/seam | Verified field index and mesh connectivity; local panel quality; effect on the adjacent zone and joints |
| D: clustered singularities | unchanged circular net; D1 irregular groups; D2 planar-only zone | Geometry and detailing under explicitly different contracts; shared planarity/validity/deviation metrics and cost of losing circularity |
| D3: surface editing | promoted to roadmap P2 as a bounded, fixed-layout option | Required shape change, whole-region fairness and coverage; no particular edited roof has been selected |

Before interpreting these options:

- Verify reported singularities and index stability across sampling scales.
  Record both curvature magnitudes and separation of principal curvatures;
  small curvature and an ill-conditioned direction field are different facts.
- Treat the four near-flat locations as candidates for simplified treatment,
  not as proof that any grid works. Small estimated sag does not imply exact
  planarity or circularity. Evaluate the actual finite panels.
- Verify C1a's proposed valences against the field-index convention, boundary
  index budget and a constructed local mesh. Index accounting alone does not
  guarantee a valid circular net or an acceptable joint.
- Test B3 against the existing size and adjacent-edge gates. Any experiment
  relaxing a gate is a separately labelled sensitivity study, not a pass
  under the original contract.
- D2 must explicitly use a planar-only solver configuration and contract.
  Holding the circularity constraints on while calling it planar-only would
  not test D2. Report circularity loss and the associated detail implications.

## Deferred topology comparison: zone B

The following retains the earlier bounded proposal for roadmap P5/P6; it is
not the next numerical task. Increment 07 now has a qualified review, but the
field/singularity and coverage prerequisites still need explicit checks.
Reconfirm this specification and budget when scheduling it; no topology option
is selected by the new surface-first strategy.

**Question:** can line-density treatment produce a usable transition while
preserving the successful clean-patch behaviour?

**Preflight deliverable:** one mapped region containing the bunching band and
an adjacent clean region, a common external boundary and coverage mask, and
four coarse seeds: unchanged traced grid, B1, B2 and B3. Show line/node/seam
placement and declared seam connectivity before densification. Fix the
reference, target spacing, solver configuration, gates and engineering
assumptions in a study manifest. Reuse the H2f best settings where applicable;
document unavoidable option-specific differences before solving.

**Budget:** four options at three matched seed placements (nominal and
±0.1 times target spacing along one declared tracing-seed coordinate): at
most 12 production solves, plus a replay of H1 and the saved best H2f control.
The small placement test checks sensitivity, not a statistical success rate.
Freeze iteration and wall-time limits and the actual seed geometries in the
manifest. An option that cannot construct a valid seed is a recorded failure;
do not replace it with extra tuning runs.

**Required evidence:** all seeds and final geometry, input/configuration/code
identities, iteration failure reasons, post-export independent geometry
checks, consistent overview and close-up views, both fairness measures,
panel-interior deviation, spacing and shape distributions, boundary/coverage
checks, seam/node detail sketch and declared structural comparison. Check
intersections between zones and gap/overlap at seams; individual valid
panels do not establish a valid assembly.

**Exit:** return a comparison for all four options and all three placements.
Recommend an option only with stated applicability and sensitivity; prefer a
consistently qualifying option over an isolated best result. If none qualifies,
identify the blocking gate and the smallest test that would distinguish its
cause. Stop at the manual checkpoint before C1/D or a full-roof combination.
Keep packaging paused. Test counts alone do not close this checkpoint.

C1 and D require their own representative regions after the B comparison;
do not test a C1 or D hypothesis solely on an umbilic-free patch. Finally test
the chosen combination across region interfaces: local winners can conflict
when assembled. Avoid an unrestricted Cartesian product of all options.

## Turn validated choices into interactive design controls

Maintain stable option IDs from study through frontend. The eventual flow is
select a region → inspect the diagnosed problem → compare applicable methods
→ preview → evaluate → choose and export. Each method presents:

- its design purpose, evidence level and supported panel systems;
- user-editable seed curves, spacing, seam position or irregular-node location;
- fixed requirements and adjustable project limits, with assumptions visible;
- predicted or measured consequences, including uncertainty and failures;
- the actual validated candidate and its study identity.

Changing a choice or limit produces a distinct study and re-evaluates its
geometry. A cached result is reusable only for identical relevant inputs.
Show why an option is unavailable; expose experimental methods explicitly as
experimental. Preserve several useful alternatives when preference determines
the winner. Do not promote the selected research example into an automatic
default without testing its applicability beyond that example.
