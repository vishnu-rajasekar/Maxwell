# Increment 03 — application demo: supplied-grid comparison

Approved by the user on 2026-10-08 as the first application-demo MVP: a
working demonstration for a Laing O'Rourke AI/computational-design
application, built on existing Cobra computation and reusable as the
foundation of the panelisation tool. Implementer: Claude. Reviewer: Codex,
manual review. Automatic review hooks are disabled at the user's request.
**No commits in this increment.**

Written before implementation, after inspecting the code at `6b9949c`; see
`INTEGRATION_BRIEF.md`.

## Product question answered

Given a reference surface and a supplied panel grid, compare a bounded set
of alternatives on three things:

- **fabrication quality** — per panel, pass/fail against declared limits;
- **structural response** — frame analysis on each candidate's actual
  geometry;
- **deviation from design intent** — surface, boundary and grid
  displacement.

Recommend only candidates that are feasible under declared criteria.
Otherwise report "no feasible candidate found within this search", as a
normal outcome.

## Inputs

All are explicit, and all are recorded in every result.

| Input | Content | Demo preset (labelled ASSUMED) |
|---|---|---|
| Geometry | design mesh: quads, or triangles plus diagonal lines; reference surface = the design mesh | the gridshell `.3dm` |
| Units | model length unit (mm, cm, m, in, ft); internal SI | mm, from the file |
| Fabrication limits | flatness metric and limit (`rms`, `max_distance` or `cold_bend` with divisor); max aspect; min/max edge; convex required | RMS ≤ 10 mm, aspect ≤ 3, edge ≥ 750 mm, convex. These are the existing `BuildLimits` defaults, not project values |
| Section and material | E, G, A, Iy, Iz, J, density; one section for all members | CHS ~139.7×8 steel (`Section()` defaults) |
| Loads | area load (Pa) on plan; self weight on or off | 1500 Pa + self weight |
| Supports and restraints | which nodes are supported: boundary, indices or points, with a tolerance; pinned or fixed | every boundary vertex, pinned |
| Bracing policy | options searched: `retain` and/or `remove` | both |
| Geometric boundary mode | how boundary vertices may move during planarization: `glide` (on the outline), `fixed` or `free`. **Separate from structural supports.** | `glide`, `fixed` |
| Search bound | boundary modes × edge-target weights × UV angles × bracing, plus a candidate cap | 2 × 1 × 1 × 2, + baseline |
| Structural acceptance | optional max deflection (mm) | **none** — structural feasibility not assessed |
| Deviation acceptance | optional max surface / boundary deviation (mm) | none |

## Outputs

A result object (JSON-safe) and a result bundle directory containing:

- `inputs.json` — every input and its source: preset, user or file;
  presets labelled ASSUMED.
- `result.json` — outcome, recommendation, and per-candidate metrics,
  feasibility gates and failures.
- `candidates/<id>/` — `panels.csv`, `members.csv`, `outlines.json` and
  `mesh.obj`.
- `viewer.html` — an offline viewer comparing the baseline and the
  candidates. It extends the existing pattern viewer.
- `cobra_demo_import.3dm` — one layer tree per candidate: mesh, failing
  panels, members. Brought into Rhino with Import.

Stable panel IDs are `P0001…`, in the order of the supplied faces; member
IDs are `M0001…`. Both are shared by all candidates.

**Projected outlines.** Each panel's corners are projected onto its
best-fit plane and given in local 2D coordinates, with the projection error
in mm. They are labelled `PROJECTED — not fabrication-ready`.

## Candidate generation

Existing algorithms only:

- the baseline, as designed: supplied geometry and supplied diagonals;
- alternatives:
  1. `rotate_grid_on_surface` when the angle is not 0;
  2. planarization with the existing `GuidedProjection`, in the chosen
     boundary mode;
  3. every geometry variant scored under each bracing option.

`pattern_explorer` provides the planarization through a shared helper, so
`evaluate_pattern_candidate`'s behaviour is unchanged.

**Iterate retention.** The solver records each iterate (no change to the
numerics). The first iterate that is geometrically valid and passes every
panel's fabrication limits is retained; otherwise the terminal iterate is
used. Whether any iterate qualified is reported. The analytic-saddle
retention result is **not** assumed to carry over; this increment measures
whether it does on the gridshell.

## Feasibility gates

All of these must hold for a candidate to be recommended:

1. finite coordinates and results;
2. geometry valid — distinct corners, non-degenerate area, orientation
   consistent with the baseline, every corner convex. 3D
   self-intersection is not checked, and this is stated;
3. every panel passes the fabrication limits;
4. the frame solve succeeds and is finite;
5. structural limits, if supplied; otherwise `not_assessed`, and then no
   structural feasibility is claimed;
6. deviation limits, if supplied.

**Structural reporting.**
- Frame-solve failure (a singular or non-finite stiffness system) and
  pin-jointed truss mechanisms (`mechanism_check`) are reported
  separately.
- The truss count is labelled as a property of the pin-jointed idealisation
  only. It is not a frame-stability certificate.

Candidates failing any gate stay in the results as diagnostics. The
geometry-valid, solve-ok candidate with the most panels passing fabrication
is reported as `best_partial`, explicitly not recommended.

**Recommendation rule** (fixed in advance): among feasible candidates, the
one with the smallest maximum surface deviation, ties broken by max
deflection.

## Frontends

All are thin adapters over one call, `facade_copilot.workflow.run_workflow`:

- **Hops** (`hops/component.py`, new `/cobra_compare` endpoint) — geometry
  passed in memory: the mesh, diagonal lines, an optional reference mesh
  and optional support points (amended in repair round 1).
  The existing `/pipeline_run` endpoint stays.
- **CLI / file** (`scripts/run_demo.py`) — the reproducible fallback.
- **Offline viewer** — reads the saved bundle.

## Acceptance checks (runnable)

1. **Canonical suite** passes (`pytest tests/ -v` from `Cobra/`), with no
   assertion weakened.
2. **Baseline reproduction**, checked by `scripts/run_demo.py`, which
   writes `checks` into `result.json`:
   - quad recovery of 560 quads (58 native + 502 merged) with 0 leftover;
   - baseline panel quality of 202 / 560 at the default limits, matching
     `runs/pattern_exploration` `design_intent`.
3. **Statics reproduction.** Under the reference assumptions (pinned
   boundary, 1500 Pa + self weight, default section), the baseline braced
   and baseline unbraced max deflection and strain energy reproduce
   `runs/rhino_case/fabrication_vs_statics.json`, rows `as_built` and
   `as_built_unbraced`, to a relative 1e-9. No claim is generalised beyond
   that case.
4. **Tests** cover:
   - unit conversion;
   - explicit supports (index, point, boundary; pinned vs fixed);
   - bracing retain and remove, with connectivity preserved;
   - frame-solve failure vs truss mechanism classification;
   - feasibility filtering, where an invalid or failed candidate with
     deceptively better scores cannot be recommended;
   - "no feasible candidate";
   - the in-memory geometry adapter matching the file path exactly;
   - iterate recording matching truncated re-runs;
   - projected-outline error;
   - the export schema.
5. **Adapter check.** `scripts/check_hops_adapter.py` starts the Hops app
   in-process and calls `/cobra_compare` over HTTP, using Hops' wire format
   and the gridshell geometry encoded as rhino3dm. It checks that the
   result matches the CLI run.
6. **The real run.** The full workflow on the gridshell, with inputs and
   results saved under `runs/demo_gridshell/`.
7. **Verification levels reported separately:** Python, adapter (HTTP),
   interactive Rhino. Interactive Rhino needs Hops installed and Rhino
   running, both outside this environment. If unavailable, this is
   reported as an exact blocker, never as passed.

## Out of scope

Topology grammar, singularity research, general field integration,
coupled statics, ML, Yak packaging, commits, any change to how Maxwell
relates to Noam.

## Known limitations carried into the demo

- The proximity normal uses a heuristic: when a vertex already lies on the
  surface, the solver probes in +z. That suits this roof-like gridshell
  but not vertical façades.
- The per-iteration normal renormalisation has not been ablated.
- The boundary-rule choice is unsettled, so it is exposed as an option.
- **Expected result (pre-implementation).** Planarizing the supplied grid
  helps this gridshell little. "No feasible candidate" is a likely and legitimate outcome, to
  be presented with per-panel failures and trade-offs.

## Repair round 1 (2026-10-09) — from Codex's review

**Status: implemented, AWAITING MANUAL CODEX REVIEW.** Not self-approved.
The acceptance criteria above are unchanged; this round adds the three
items below.

1. **Unsupported conclusions corrected.** The outcome now reads "No
   feasible candidate was found within this bounded search." Claims that
   planarizing in place *cannot* fix the grid were removed from
   `DEMO.md`, `README.md`, `ROADMAP.md` and `INTEGRATION_BRIEF.md` (where
   the old expectation is marked pre-implementation). `DEMO.md` reports
   max surface deviation and max boundary-off-outline distance as separate
   columns (glide 496.4 / 496.4 mm; fixed 89.2 / 0 mm).
2. **Hops results isolated per study.** The process-wide `_LAST` is
   replaced by `workflow/studies.py`:
   - `study_signature` is SHA-256 over mesh, diagonals, reference, units,
     supports and canonical settings;
   - `StudyCache` is a bounded (8) LRU store, with a lock and in-flight
     deduplication.
   - `Select` and `OutDir` browse without recomputing. `Run = False` with
     no matching study returns `status: not_computed` and empty outputs.
3. **Reference geometry exposed.** There is an optional `ReferenceMesh`
   input (at most one triangle or quad mesh; no NURBS, no remeshing),
   through `from_arrays(reference=)`, `from_rhino3dm_mesh(reference_mesh=)`
   and `from_3dm(reference_layer=)` / `run_demo.py --reference-layer`.
   - It is validated (finite, faces present, indices in range, not
     degenerate) and uses the declared units.
   - It is part of the signature, and `reference_surface` in the summary
     and report records its source.
   - When it is omitted, the design mesh is the target, as before, and a
     note says so. A WARNING is added when a supplied reference lies more
     than 10% of the extent from the design.

**Runnable checks.**
- `pytest tests/ -v` → 202 passed, including the new
  `tests/test_hops_adapter.py` (20, over HTTP). These cover:
  - interleaved studies;
  - browsing without recompute;
  - a stale miss for each changed input (geometry, reference, units,
    supports, settings);
  - LRU eviction;
  - simultaneous requests;
  - a differing reference (+100 mm) through the Python API and HTTP;
  - reference units in metres;
  - validation;
  - rejection of more than one reference.
- `scripts/run_demo.py --out <fresh dir>` reproduces the bundle.
  `result.json` is numerically identical and the 24 candidate files are
  byte-identical (`runs/demo_gridshell/reproduction_check.json`).
- `scripts/check_hops_adapter.py --live` → PASS. It covers the WSGI run,
  the cache checks, the reference checks, and a live socket request
  answered from the cache.

**Not verified:** interactive Rhino. Rhino was not running, and no Hops
package is installed in Rhino 8 on this machine.
