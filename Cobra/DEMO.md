# Cobra demo — supplied-grid panelisation comparison

**What it does.** You give Cobra a design surface and its panel grid. It
returns the design as drawn plus a small, bounded set of alternatives, and
for each one it reports:

- **Fabrication.** Which panels pass your limits, and why the others fail.
- **Structure.** Frame analysis of that candidate's actual geometry.
- **Deviation from the design.** How far the surface, the boundary and the
  grid moved.

It recommends only candidates that pass every declared criterion. When none
does, it says so: *"No feasible candidate was found within this bounded
search."*

Specification: [INCREMENT_03_DEMO.md](INCREMENT_03_DEMO.md). Status: awaiting
independent review.

---

## 1. Environment

Use the `facade-copilot` conda environment:
- Python 3.11
- numpy and scipy
- rhino3dm 8.x
- ghhops-server
- flask

Call its interpreter by absolute path. `conda run` can resolve to a
different interpreter; see `maxwell/AGENTS.md`.

```bash
PY="$(conda info --base)/envs/facade-copilot/bin/python"
cd Cobra
```

`compas_quad` is **not** needed for this demo: it makes no topology changes.

## 2. Run it without Rhino (the reproducible fallback)

```bash
$PY scripts/run_demo.py                 # reference gridshell, demo preset  (~15 s)
$PY scripts/check_hops_adapter.py --live  # Hops adapter over HTTP, cache, reference (~2 min)
$PY -m pytest tests/ -v                 # full suite
```

`run_demo.py` writes the bundle to `runs/demo_gridshell/`:

| File | Contents |
|---|---|
| `viewer.html` | Open in a browser, offline. Pick a candidate. Red outlines mark failing panels. |
| `result.json` | Outcome, the recommendation (or none), and per-candidate gates, metrics and failures. Also `checks`: the reference reproductions. |
| `inputs.json` | Every input, and whether it is `assumed`, `user` or `file`. |
| `candidates/<id>/panels.csv` | Stable panel IDs `P0001…`: measures, pass/fail, failure reasons. |
| `candidates/<id>/members.csv` | Stable member IDs `M0001…`: connectivity, role (main or diagonal), length, axial force. |
| `candidates/<id>/outlines.json` | **Projected** flat outlines, with each panel's projection error. See §6. |
| `candidates/<id>/mesh.obj` | Candidate geometry, in model units. |
| `cobra_demo_import.3dm` | In Rhino: `Import`. One layer tree per candidate: passing panels, failing panels (named by ID and reason), members, diagonals. |

**Other models:**

```bash
$PY scripts/run_demo.py --file model.3dm \
    --mesh-layer "Parent::Mesh" --diagonal-layer "Parent::Diagonals" \
    --line-layers "Parent::Main elements" "Parent::Diagonals" --out runs/my_model
```

A separate reference surface mesh can be given with
`--reference-layer "Parent::Reference"`; the default target is the design
mesh itself.

Use full layer paths. If a model contains baked results, a leaf name such as
`Diagonals` can match more than one layer. The reference file does contain
such results (`Planarized::…`, `Pattern Candidates::…`), which is why the
defaults name the original layers in full.

## 3. Run it in Rhino / Grasshopper (Hops)

1. **Install Hops** (one-off). Rhino 8 → `PackageManager` → search
   *Hops* → Install → restart Rhino. *It was not installed on the
   development machine, so this step is untested here; see §8.*
2. **Start the server**, and leave it running:
   ```bash
   $PY hops/component.py          # http://localhost:5000
   ```
3. **In Grasshopper**, add a **Hops** component. Right-click → *Path* →
   `http://localhost:5000/cobra_compare`. It grows these inputs:

   | Input | Wire in |
   |---|---|
   | `Mesh` | A Mesh parameter set to the design mesh. For the gridshell: the mesh on `EOC::vr::2.5m x 2.5m Arch mesh::Mesh`. |
   | `Diagonals` | A Line parameter set to the curves on `…::Diagonals`. Leave empty for a mesh that is already quads. |
   | `ReferenceMesh` | Optional: at most one triangle or quad mesh, in the same units, giving the design surface that projection and deviation are measured against. Leave empty and the design mesh itself is the target. `Report.reference_surface` records which was used. NURBS surfaces are not accepted; mesh them first. |
   | `Supports` | Points (optional). Leave empty to use all boundary vertices, pinned. |
   | `Units` | A panel: `mm` |
   | `Settings` | A panel holding JSON overrides (§5), or an empty panel. |
   | `OutDir` | A panel with an export root folder, or an empty panel for no bundle. Each study is saved in its own `study_<id>` subfolder. |
   | `Select` | An integer slider, 0–5, to browse candidates. Browsing never recomputes. |
   | `Run` | A Boolean toggle. `True` computes this study if it isn't already cached. `False` only browses a cached study (see *Studies and browsing* below). |

4. **Outputs:**
   - `Ids` and `Status`, one line per candidate;
   - `Candidates`, all candidate meshes;
   - `Passing` and `Failing`, the selected candidate's panels;
   - `Members`, line curves;
   - `Report`, JSON with the outcome, assumptions and metrics;
   - `Bundle`, this study's validated bundle folder.

   Use Grasshopper's *Bake* to put any of these into Rhino.
5. The solve takes **~16 s**. In the Hops component's right-click menu,
   turn on **Asynchronous**, so Grasshopper doesn't freeze.

**Studies and browsing.**
- **What identifies a study.** A signature of every input the computation
  depends on: design mesh, diagonals, reference mesh, units, supports and
  settings. `Select` and `OutDir` are output-only, so they are not part of
  it.
- **Run = True** computes a study once, then reuses it while its inputs are
  unchanged.
- **Run = False** returns only a study whose inputs match exactly. Changing
  any computation input with `Run = False` returns *"No computed study
  matches these inputs. Set Run = True to run this study first"* with empty
  geometry — never another study's results.
- **Several Hops components can share one server.** Each sees only its own
  studies. Up to 8 studies are kept, and the least recently used is
  dropped first.
- **Simultaneous requests** for the same study compute it once.
- A new `OutDir` writes the bundle from the cached study, without
  recomputing.
- **Exports are isolated per study too.** Each study writes only
  `<OutDir>/study_<id>/`, with an identity manifest (`cobra_study.json`)
  holding its full signature and a SHA-256 for every file. Several
  studies can share one `OutDir`.
- **Every request re-validates the bundle.** If it is missing, changed or
  belongs to another study, it is regenerated from the cached study.
  Nothing is deleted: a bad folder is kept as `study_<id>.invalid-<n>`.
  `Report.bundle_action` says `reused`, `written` or `regenerated (...)`.
- `Report.study_id` identifies the study shown.

## 4. The demo preset — every value ASSUMED

Not one of these is a project value. Each is labelled `assumed` in
`inputs.json`, and the Hops `Report` lists them.

| Input | Value | Source of the value |
|---|---|---|
| Fabrication: flatness | RMS corner distance to the best-fit plane ≤ 10 mm | repository `BuildLimits` default |
| Fabrication: shape | aspect ≤ 3, every edge ≥ 750 mm, convex | `BuildLimits` defaults |
| Section | CHS ~139.7×8 steel: A = 3.31e-3 m², I = 7.29e-6 m⁴, E = 210 GPa, 7850 kg/m³ | Task 4a placeholder |
| Loads | 1500 Pa on plan + self weight | Task 4a placeholder |
| Supports | every boundary vertex, pinned | Task 4a placeholder |
| Bracing searched | retain, remove | — |
| Boundary modes searched | `glide` (slides along the outline), `fixed` | — |
| Planarization | 25 iterations; proximity 0.5; fairness 0.5; edge target 1.0 | existing pattern-explorer settings |
| Retention | keep the first iterate that is valid and passes all fabrication limits | Increment 02 rule; measured, not assumed, to carry over |
| Structural acceptance | **none** — response reported, feasibility **not assessed** | — |
| Deviation acceptance | none | — |

**Structural supports and the geometric boundary mode are separate
inputs.** The boundary mode only says how boundary vertices may move during
planarization.

## 5. Changing the inputs

Pass JSON to `--settings` (CLI, as a file or a string) or to `Settings`
(Hops). Use nested objects or dotted paths. An unknown field is an error,
not a silent no-op.

```json
{
  "fabrication": {"flatness_metric": "cold_bend", "cold_bend_divisor": 52,
                  "min_edge_mm": 600, "max_edge_mm": 3000},
  "structure": {"area_load_pa": 2000, "max_deflection_mm": 250,
                "section": {"A": 0.0042, "Iy": 1.2e-5, "Iz": 1.2e-5, "J": 2.4e-5},
                "supports": {"kind": "indices", "indices": [0, 1, 2], "restraint": "fixed"}},
  "deviation": {"max_surface_mm": 50},
  "search": {"boundary_modes": ["glide", "fixed", "free"],
             "edge_target_weights": [0.3, 1.0, 3.0], "angles_deg": [0, 15]}
}
```

The search is bounded: `search.max_candidates` (default 24) rejects a search
larger than that.

## 6. Expected output on the reference gridshell (demo preset)

**Outcome: "No feasible candidate was found within this bounded search."**
That is a normal result, not an error. The search covers 2 boundary modes ×
1 setting × 2 bracing options at 25 solver iterations. It does **not** show
that no feasible grid exists, only that none was found among these
candidates.

| Candidate | Panels passing | Max surface deviation | Max boundary off outline | Max deflection |
|---|---|---|---|---|
| `baseline` (as designed, braced) | 202 / 560 | 0 mm | 0 mm | 353.5 mm |
| `baseline_unbraced` | 202 / 560 | 0 mm | 0 mm | 608.8 mm |
| `a+0_glide_w1` | 208 / 560 | 496.4 mm | 496.4 mm | 307.2 mm |
| `a+0_glide_w1_unbraced` | 208 / 560 | 496.4 mm | 496.4 mm | 557.9 mm |
| `a+0_fixed_w1` | 195 / 560 | 89.2 mm | 0 mm | 307.1 mm |
| `a+0_fixed_w1_unbraced` | 195 / 560 | 89.2 mm | 0 mm | 580.8 mm |

The two deviation columns measure different things:
- **max surface deviation**: the distance of any vertex from the reference
  surface;
- **max boundary off outline**: the distance of any boundary vertex from
  the design's boundary polyline.

For `glide` they coincide, because its worst vertex lies on the boundary.
For `fixed` the boundary is held exactly while interior vertices move off
the surface.

How to read it:

- **Every failing panel fails on flatness alone.** None fail on aspect,
  edge length or convexity.
- **Within this bounded search, planarization changes the pass count
  little.**
  - `glide` passes 6 more panels than the baseline. Its boundary vertices
    end up as much as 496.4 mm off the design outline, which is also its
    maximum surface deviation.
  - `fixed` holds the boundary exactly and passes 7 fewer. Its maximum
    surface deviation is 89.2 mm. Mean flatness improves slightly, from
    21.9 to 21.5 mm RMS, but more panels end above the 10 mm limit.
  - Other settings, more iterations or other grids were not tested here.
- **Removing the bracing increases deflection** by 72% on the as-designed
  geometry (353.5 → 608.8 mm), under these assumed loads and sections. That
  holds for this case only.
- `best_partial` is shown for diagnosis and is **not** a recommendation.
- The truss-mechanism count (29 braced, 455 unbraced) describes the
  *pin-jointed idealisation*. It is not a frame-stability certificate. The
  rigid-jointed frame solves in every case.

**Projected outlines** in `outlines.json` are panel corners projected onto
each panel's best-fit plane. `projection_error_mm` is how far each corner
was moved to make the panel flat. They are **not fabrication-ready**: they
ignore thickness, joints, tolerances and any cold-bend deformation.

## 7. Walkthrough (≈3 minutes) and suggested screenshots

1. **The problem** (Rhino, the gridshell). This is a 63 × 73 m steel
   gridshell. Its 560 quads arrived triangulated, with 502 bracing
   diagonals, and most of them are warped. *Screenshot:
   the model with the `Diagonals` layer on.*
2. **The constraints** (the Grasshopper definition and the Settings
   panel). Fabrication limits, section, loads, supports, bracing policy and
   boundary mode are all explicit inputs, and the preset values are
   labelled as assumptions. *Screenshot: the Hops component with its inputs
   wired, plus the `Report` output listing the assumed inputs.*
3. **The baseline** (`Select = 0`). 202 of 560 panels pass. The red ones
   fail on flatness only, by up to 78 mm. *Screenshot: `Passing` and
   `Failing` baked in green and red.*
4. **The alternatives** (stepping `Select`).
   - `glide` passes 6 more panels, while its boundary moves up to 496.4 mm
     off the design outline.
   - `fixed` holds the boundary exactly and passes 7 fewer, with up to
     89.2 mm of surface deviation.

   *Screenshot: `viewer.html` with each candidate in turn, red outlines
   visible.*
5. **The trade-off** (unbraced candidates). Removing the diagonals is an
   explicit alternative. Under these assumed loads and sections, the
   as-designed deflection rises from 353.5 to 608.8 mm. *Screenshot: the
   `Status` list or the viewer rows.*
6. **The result.** No feasible candidate was found within this bounded
   search. The failing panels stay visible. Whether wider settings or
   different grid generation (roadmap C) would find one is an open
   question; this run does not answer it. *Screenshot: the outcome line.*
7. **What is behind it** (the bundle folder). Stable panel and member IDs,
   projected outlines with their error, a machine-readable result, and
   checks that reproduce the earlier reference studies exactly.

## 8. Verification levels — stated separately

| Level | What ran | Result |
|---|---|---|
| **Python** | `pytest tests/` (202 tests) plus `scripts/run_demo.py` on the real gridshell | passes. Reference checks pass: quad recovery 560 / 0, baseline 202 / 560, braced and unbraced statics to 1e-9 relative. A fresh reproduction matches the saved bundle exactly (`runs/demo_gridshell/reproduction_check.json`). |
| **Adapter (HTTP)** | `scripts/check_hops_adapter.py --live`, plus `tests/test_hops_adapter.py`. These use the Hops server's own code, the payload format Grasshopper sends, and rhino3dm-encoded meshes. | passes: results identical to the file run; browsing without recompute; stale-input miss; explicit reference; interleaved and simultaneous studies; a reference that differs from the design. The live-socket request is answered from the cache. `runs/demo_gridshell/adapter_check.json` |
| **Interactive Rhino** | **not run** | **blocked**. On 2026-10-09: Rhino not running, and no Hops package found in Rhino 8's packages, the Grasshopper libraries or the app bundle. Needs one manual session: §3 steps 1–5. |

## 9. Troubleshooting

- **"No computed study matches these inputs".** `Run` is `False` and some
  computation input changed since the study was computed — or the server
  was restarted, which clears the cache. Set `Run = True`.
- **"ReferenceMesh takes at most one mesh".** Pass a single joined mesh.
- **"Missing value for required input" / Hops error on empty inputs.**
  `ghhops-server` expects every input to carry a value. Give `Settings` and
  `OutDir` an empty panel rather than leaving them unwired. If an empty
  `Diagonals` or `Supports` list fails, wire an empty parameter.
- **"triangles could not be merged into quads".** Some triangles have no
  diagonal line. Check that the `Diagonals` input holds every diagonal, or
  supply a quad mesh.
- **Diagonals not found / "no quads found".** Line endpoints must sit on
  mesh vertices within 1e-6 × the model's bounding-box diagonal. That
  allowance covers Rhino's single-precision mesh vertices.
- **The wrong mesh is picked from a file.** The file holds baked copies;
  pass `--mesh-layer` with the full layer path.
- **The solve takes more than a few seconds.** Expect about 16 s for 615
  vertices and six candidates. Turn on *Asynchronous* in Hops. Widening the
  search multiplies the time.
- **WARNING: the supplied reference mesh is far from the design.**
  Usually it is in different units, or it is the wrong mesh. Both meshes
  must be in the declared `Units`.
- **Port 5000 is in use.** Change `app.run(port=…)` at the end of
  `hops/component.py`, and the Hops path to match.

## 10. AI-assisted development vs. what the tool does

- **The tool contains no AI or ML feature.** Every result comes from
  deterministic geometry and mechanics:
  - quad recovery;
  - guided-projection planarization;
  - per-panel fabrication checks;
  - linear-elastic frame analysis;
  - declared feasibility gates.

  Nothing is learned, predicted or generated by a model at run time.
- **The development was AI-assisted.** An implementer agent (Claude) wrote
  the code and the evidence scripts, and a reviewer agent (Codex)
  independently re-ran and checked each increment against pre-registered
  acceptance criteria, recorded in `.agents/review-log.md`. A human set the
  scope and approved each increment.
- Present it as **AI-assisted engineering of a deterministic tool**, not as
  an AI tool.
