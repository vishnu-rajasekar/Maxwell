# Integration brief — first Rhino demonstration

> **Status update (2026-10-09, after implementing Increment 03).** The gap
> status and the corrections found while implementing are listed directly
> below. The original brief follows, unchanged.

## Gap status

| # | Gap | Status |
|---|---|---|
| 1 | Frontend-agnostic workflow function | **Completed.** `facade_copilot.workflow.run_workflow` |
| 2 | Rhino adapter, geometry passed in memory | **Completed, adapter level.** `/cobra_compare` in `hops/component.py`; `from_rhino3dm_mesh` shares `rhino_io.recover_quads` with the file path. Verified over HTTP. **Interactive Rhino blocked:** Hops is not installed in Rhino 8 on the development machine, and Rhino was not running. |
| 3 | Hardcoded inputs made explicit | **Completed.** Units, fabrication limits, section and material, loads, supports and restraint, bracing, geometric boundary mode, search bound. All recorded with their source (`assumed` / `user` / `file`). |
| 4 | Diagonals in the structural model | **Completed.** The baseline is the as-designed structure with its 502 diagonals; candidates keep that connectivity, or remove it as an explicit alternative. |
| 5 | Instability reporting | **Completed, and corrected** (see below). Frame-solve failure and pin-jointed mechanisms are reported separately. |
| 6 | Baseline as a first-class candidate | **Completed.** |
| 7 | Export | **Completed, basic.** Panel IDs, member connectivity, projected outlines with projection error, assumptions, metrics, failures, an offline viewer, a `.3dm` for Import. **Remaining for milestone B:** outlines checked against the 3D geometry, schedules. |
| 8 | "No feasible candidate within this search" | **Completed.** The reference gridshell returns it under the demo preset. |

## Corrections found while implementing

These were verified by running the code.

1. **The `fixed` boundary mode did not hold the boundary.** The solver's
   fixed-vertex rows targeted the *current* iterate, so drift accumulated:
   1,430 mm on the gridshell. The rows are now anchored to the starting
   positions and reinstated after every step; boundary movement is
   0.000 mm, and a regression test pins it. With the boundary actually
   held, `fixed` passes 195 of 560 panels, not the 221 the drift had made
   it look like.
2. **The frame solver accepted singular systems.** A frame pinned at one
   node returned a finite 1.6×10¹⁶ mm deflection marked as valid, because
   the only guard was a test for non-finite values. `statics.solve` now
   checks the LU pivot ratio and the solution residual, with a regression
   test. The reference statics still reproduce to 1e-9.
3. **The tolerance for matching line endpoints to vertices must be
   relative.** rhino3dm stores mesh vertices in single precision and curves
   in double, so on a 70 m model in mm the same point differs by about
   0.004 units. The workflow uses 1e-6 × the bounding-box diagonal.
4. **The `388/560` cold-bend figure is not a regression anchor.** It came
   from an ad-hoc warp definition that differs from `cold_bend.py`. The
   anchors used are 560 quads / 0 leftover, 202/560 at the default limits,
   and the Task 4a statics rows.
5. **`mechanism_check` is a property of the pin-jointed idealisation**, and
   is labelled that way in every output. It is not a frame-stability
   certificate.
6. **The 88% braced/unbraced difference is not generalised.** It is
   reproduced only as the Task 4a reference case under its own
   assumptions. As-designed, the demo shows 353.5 → 608.8 mm (+72%) under
   those same assumed loads and sections.
7. **The reference `.3dm` now contains baked result layers.** Inputs must
   therefore name the original layers by their full paths.
8. **`rhino3dm.Line` cannot be serialized** (it has no `Encode`). The Hops
   member output is therefore `LineCurve` through `HopsCurve`.
9. **The analytic-saddle retention rule did not carry over.** No iterate
   qualifies on the gridshell under the demo limits, so terminal iterates
   are reported, and labelled as such.

---


For Codex, to write the spec for the next increment. Prepared by Claude on
2026-10-08 by inspecting the code at `6b9949c`; nothing is inferred from
docs alone. The goal follows the user's agreed direction: **connect what
already exists into one workflow on the real gridshell**, and list actual
blockers. Nothing here is research.

## The headline

**Almost all of the computation exists and is already wired together.**
`pattern_explorer.evaluate_pattern_candidate` takes a quad mesh and a
reference surface and returns one candidate, with:

- planarization (Tang-style solver);
- panel quality;
- surface deviation;
- a frame-statics response;
- regularity and fairness.

`explore_orientations` runs it over a set of settings and marks the Pareto
front. `scripts/explore_rhino_patterns.py` already drives this end to end
on the gridshell, and `bake_pattern_candidates_3dm.py` writes the results
back as Rhino layers.

**What is missing is the frontend, user-supplied inputs and export — not
algorithms.**

## Inventory: existing pieces and the step each one serves

The workflow is select → constraints → compare → inspect → export.

| Step | Existing code | Status |
|---|---|---|
| Select | `rhino_io.load_quad_mesh(path, diagonal_layers, mesh_layer, line_layers)` — recovers quads from a triangulated mesh plus its diagonals layer; exact on the gridshell (560 quads, 0 leftover) | tested |
| Select | `surface_geometry.MeshSurface(V, triangles)` — exact closest-point projection | tested |
| Constraints | `panel_quality.BuildLimits(max_rms_mm, max_aspect, min_edge_mm, require_convex)` | tested |
| Constraints | `cold_bend.ColdBendLimits(diagonal_divisor=52, …)` and `cold_bend_screen` | tested |
| Constraints | `statics.Section(E, G, A, Iy, Iz, J, density)`; `FrameModel.solve(supports, load, fix_rotations, restrained)`; `area_load`; `self_weight_load` | closed-form validated |
| Compare | `pattern_explorer.evaluate_pattern_candidate` / `explore_orientations` / `mark_pareto` | tested (4 tests) |
| Compare | `guided_projection.GuidedProjection` + `GPConfig` | tested |
| Compare | `iterate_retention.retain_first_qualifying` (first valid flat iterate) | reviewed, A / PASS |
| Inspect | `statics.mechanism_check` (instability), `panel_quality` per-panel flags | tested |
| Inspect | `pattern_visualize` (atlas, trade-off plot, interactive `viewer.html`) | exists |
| Export | `bake_pattern_candidates_3dm.py`, `bake_planarized_3dm.py` — `.3dm` layers for Import | exists |
| Frontend | `hops/component.py` — **stale**: accepts only `'saddle'`/`'dome'` strings | needs rewrite |

All the dependencies are in the `facade-copilot` env: `ghhops_server`,
`flask`, `rhino3dm`, numpy and scipy. The demo path needs no `compas_quad`,
because it makes no topology changes.

## Gaps, at file level

1. **One frontend-agnostic workflow function**, for example
   `facade_copilot/workflow.py: run_panelisation(inputs) -> results`. It
   wraps the existing calls, and takes everything currently hardcoded as an
   explicit argument (list below). Per `ARCHITECTURE.md`, each frontend is a
   thin adapter over this one call.
2. **Rhino adapter.** Rewrite `hops/component.py` to take a mesh plus
   diagonal curves, or the reference surface, straight from Grasshopper,
   rather than a file path. It returns the candidate meshes, per-panel
   pass/fail and the metrics. `load_quad_mesh` currently takes only a file
   path, so add an entry point that takes geometry already in memory.
3. **Inputs that are hardcoded today and must become explicit, visible and
   recorded in the output:**
   - section: the placeholder CHS 139.7×8 in `Section()` defaults;
   - area load: 1500 Pa in `PatternSearchConfig.area_load_pa`;
   - supports: every boundary vertex, pinned (`frame.solve(solved.boundary, …, fix_rotations=False)`);
   - fabrication limits: the `BuildLimits` and `ColdBendLimits` defaults;
   - units: the mm ⇄ m conversion currently done inside scripts.
4. **The structural model omits the diagonals.** `evaluate_pattern_candidate`
   builds the frame from the quad edges only, but the gridshell as built
   has 502 bracing diagonals. That changes deflection by about 88% (Task 4a
   study). The workflow needs an option for whether diagonals are kept, and
   the baseline must model the design as built.
5. **Instability is never reported in the candidate loop.**
   `mechanism_check` exists, but `evaluate_pattern_candidate` doesn't call
   it. Per Codex's milestone list, unstable models must be reported.
6. **Baseline as a first-class candidate.** The original grid, scored with
   identical metrics and kept in every comparison.
7. **Export for fabrication.** None of this exists yet:
   - panel IDs;
   - flat outlines of the panels that qualify;
   - member connectivity;
   - a report of assumptions and failures, in CSV or JSON plus HTML.
8. **A "no feasible candidate within this search" result**, distinct from
   an error.

## Known caveats for the demo (disclose; do not block on them)

- **Proximity normal heuristic.** The solver probes in +z when a vertex
  already lies on the surface (`guided_projection.py`, `_surface_normals`).
  That is fine for this roof-like gridshell and wrong for vertical
  façades. `MeshSurface` can supply true face normals; it's a small fix.
- **Normal renormalisation each iteration** is a deviation from Tang and
  hasn't been ablated.
- **The boundary rule is unsettled.** Expose glide, fixed and free as
  options rather than picking one.
- **Expected result on this grid (pre-implementation expectation, superseded by
  the measured demo result): little improvement from planarizing.** Shape-
  preserving runs take buildable panels from 202 to roughly 231 of 560,
  while 388 of 560 already pass the d/52 cold-bend screen. The demo should
  present this as a useful finding, not a failure.

## Inputs needed from the user (placeholders allowed for the demo)

- Fabrication limits: glass or panel type, the cold-bend allowance, and the
  maximum and minimum panel and edge sizes.
- Structure: support locations and conditions, member section, material,
  and load cases.

Without these, the demo runs on labelled placeholders, and every output
states that its limits and loads are assumptions.

## Proposed acceptance for the demo checkpoint

1. From Grasshopper via Hops, on the gridshell, with no Python edited:
   - select the grid and surface;
   - set limits and structural inputs;
   - get the baseline plus N candidates with fabrication, structural and
     deviation results;
   - bake the chosen candidate and its diagnostics.
2. Regression anchors match the existing studies:
   - baseline panel stats of 202 of 560 buildable at the default limits,
     and 388 of 560 at d/52;
   - quad recovery of 560 quads with 0 leftover;
   - Task 4a statics ratios for braced versus unbraced.
3. The canonical suite passes, plus tests for the workflow function and
   the in-memory geometry entry point.
4. A short written list of the real blockers found while running it.

## Bonobo

The relevant part of Bonobo is `vector_gs_kernel_v1`: a seeded,
rule-based generator with separate guidance, in Bonobo's own words. It
grows equilibrium-informed graphic-statics structure. Reusing it for axis
or singularity generation on a parameter domain is plausible at the level
of the engine pattern — state, admissible rules, seeded runs and guidance
— but its rules are force-based, not quad-layout rules. Bonobo also has a
Rhino MCP server (`morph-rhino-mcp/`), which is an alternative bridge to
Hops. **Neither is on the demo's critical path.** A reuse assessment can
be its own task once the baseline shows where topology is the obstacle.

## Size, from the inspection

The demo is glue code over working pieces: one workflow function, one
Hops adapter, five explicit-input changes, a mechanism check, a baseline
and a basic export. Measured against this project's record — about one
working session per increment, plus review rounds — it is **roughly one to
two working sessions plus review**. The main uncertainty is getting Hops
running in Rhino on the user's machine, which hasn't been exercised in this
project. Fabrication-grade export (flat outlines checked against the 3D
geometry) and clean-environment packaging are later checkpoints, not this
one.
