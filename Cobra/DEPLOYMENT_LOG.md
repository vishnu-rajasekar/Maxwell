# First-deployment progress and evidence log

Steps follow [ROADMAP.md](ROADMAP.md) § *Delivery sequence*.
- Nothing here is self-approved: every step awaits manual Codex review.
- Nothing is committed.
- Automatic review hooks remain disabled.

Interpreter (from `Cobra/`):
`PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.

---

## 2026-10-09 — Step 1: export isolation (review finding in `REVIEW_INCREMENT_03_REPAIR.md`)

**Defect.** Studies sharing one `OutDir` overwrote each other's bundle.
Browsing A then returned B's files, and deleted bundles were reported as
cached.

**Fix.** `workflow/export.py` now holds an export policy for every
interactive frontend: `export_study`, `validate_bundle`, `study_dir` and
`write_manifest`.
- **One folder per study.** Each study exports to
  `<OutDir>/study_<first 16 hex of the signature>/`.
- **Identity manifest.** `cobra_study.json` records the full signature and
  the SHA-256 of every file.
- **Validated on every request.** If the bundle is missing, belongs to
  another study, or has a changed or deleted file, it is regenerated from
  the cached study, never recomputed.
- **Nothing is deleted.** An invalid folder is renamed to
  `study_<id>.invalid-<n>`.
- **Atomic writes.** Each bundle is written to a temporary sibling, then
  renamed into place.
- **Existing outputs are preserved.** Files already in `OutDir` are left
  untouched.

**Hops changes.** The per-study `bundles` memo is removed. The `Report`
now carries `bundle` and `bundle_action` (`reused`, `written` or
`regenerated (...)`). The future Script Editor adapter must call
`export_study` too.

**Evidence.** `$PY -m pytest tests/test_hops_adapter.py` → 26 passed. The
new tests are:
- `test_shared_export_root_keeps_studies_apart`: A run → B run → A browse,
  one export root. It checks the bundle heights (400 vs 900), the
  manifests and that nothing is recomputed.
- `test_damaged_bundle_is_regenerated_not_returned`, with four cases:
  file deleted, file changed, folder deleted, foreign manifest.
- `test_existing_files_in_export_root_are_preserved`.

## 2026-10-09 — Step 2: Explore acceptance contract

**What was written:**
- **`EXPLORE_CONTRACT.md`:** the metric; the tolerance 1e-10 normalized
  with a coordinate-ratio guard of 1e5; the representation policy; the
  separate shape gates; structure; the benchmark and budget; the open
  decisions.
- **`src/facade_copilot/planarity.py`:** the independent metric, the
  tolerance constants and the exact-planarity finisher (SQP, hard
  coplanarity).
- **`src/facade_copilot/workflow/contract.py`:** the gates, plus
  `demo_contract()` with every value labelled `assumed`.

**Evidence.** `tests/test_planarity.py` → 19 passed:
- an analytic warp;
- the noise floor across 3 scales × 3 coordinate ratios;
- translation and scale invariance;
- the ratio guard;
- a degenerate panel;
- float32 storage failing the gate;
- exact JSON, OBJ and Rhino `PolylineCurve` round trips;
- rhino3dm's single-precision mesh accessor;
- the finisher converging below tolerance on a planar positive control,
  in fixed and glide modes.

**A change to existing behaviour.** Bundle OBJ files are now written
losslessly, with shortest-exact `repr` instead of `%.9g`. The historical
`runs/demo_gridshell/` bundle is unchanged. New bundles' `mesh.obj` bytes
differ from it in the last digits only.

## 2026-10-09 — Step 3: bounded route comparison — GATE NOT MET, decision requested

**Positive control.** On a translation surface with perturbed vertices,
the finisher converges in 4–21 iterations to 9e-15 – 8e-13, with 0
invalid panels.

**Glide path fix.** Gliding on the raw boundary polyline oscillated,
because the tangent flips at every kink. Glide now follows a cubic spline
through the original boundary vertices, split at the outline corners.

**Exploratory probes**, preceding the checked-in benchmark (scratch
scripts, summarised here):
- **Tang guided projection is a compromise, not a constraint.** It never
  reaches exact planarity. With 25, 100 or 300 iterations, panels stay
  64–89 mm off their planes (normalized 2.4–2.9e-2) and the steps
  oscillate (about 0.5 m).
- **Pure nearest-planar projection works numerically but collapses
  panels.** Minimum-norm Gauss–Newton reaches 4.5e-15 normalized, but
  with 107 invalid panels and edges from 18 mm to 16 m. Projecting
  towards the design in an SQP with a trust region gives 1.6e-13, but 41
  invalid panels and a minimum edge of 3 mm.
- **Six weightings of the finisher all collapse.** They give 14–47
  invalid panels and minimum edges of 0–54 mm. The collapsed panels lie
  in diagonal bands in the interior, for example grid cells (31,6) to
  (36,0).
- **Removing the surface term entirely does not help.** It still gives
  7–14 invalid panels and edges of 0 mm, so the collapse is not caused by
  the deviation limit.
- **All 16 curvature-grammar seeds collapse** in the same way.
- **The orientation search cannot align the grid.** Field alignment stays
  at 21.6–23.3° for every rotation from −60° to +60°, about the 22.5°
  expected of uncorrelated directions.
- **The principal field is incoherent on this reference.**
  - `estimate_principal_field` gives k1 up to 161 m⁻¹.
  - A fixed-radius quadric fit (R = 4, 7 or 10 m) on the faceted
    reference gives neighbouring principal directions turning by 27–38°
    on average (90th percentile 87°).
  - About 80% of vertices have K < 0.
  - The integrated principal pattern moves only α = 0.105 of the way
    towards the field.
- **There is no smooth surface in the file.** The only reference is the
  2.5 m faceted design mesh.

**Regenerated grammar evidence.** `scripts/explore_curvature_grammar.py
--out runs/curvature_grammar_regen_2026-10-09` gives 16/16 candidates,
identical to the historical `runs/curvature_grammar/` in every compared
metric. The best is 248/600 panels passing the default limits (not
planarized).

**Checked-in benchmark.** `$PY scripts/explore_exact_planarity.py` writes
`runs/explore_benchmark/results.json`. It ran 28 candidates in 569 s,
under `demo_contract()` (assumed limits), with **0 accepted**.

| Route | Candidates | Invalid panels | Min edge (mm) | Min corner (°) | Max surface dev. (mm) | Best planarity reached |
|---|---|---|---|---|---|---|
| R0 supplied grid (glide / fixed) | 2 | 16 / 30 | 0 / 45 | 0.5 / 0.0 | 1,113 / 1,433 | 5e-6 |
| R1 orientation search | 4 | 33–66 | 0 | ≤ 0.4 | 1,193–1,695 | 6e-8 |
| R2 curvature grammar (regenerated) | 16 | 33–52 | 0 | ≤ 1.3 | 1,177–1,864 | 7e-8 |
| R3 integrated principal pattern | 2 | 28 / 36 | 0 / 134 | 0.1 / 0.0 | 1,551–1,686 | 9e-5 |
| R4 Tang 25 iterations → finisher | 2 | 12 / 28 | 0 / 5 | 4.2 / 0.0 | 1,269 / 1,417 | 7e-6 |
| R5 parallel-edge net (planar by construction) → polish | 2 | 18 / 19 | 12 / 31 | 1.7 / 3.7 | 1,204 / 1,530 | 2e-7 after polish (3e-15 before) |

**Reading.**
- **Nothing came close.** Every route fails 6–8 of the 9 gates. The
  finisher stalls before 1e-10 because panels degenerate: collapsed edges,
  slivers and folds, in diagonal bands across the interior.
- **The collapse is geometric.** It does not come from the deviation
  placeholder: with the surface term removed entirely, the collapse
  remains.
- **The by-construction net is valid but not close.** It is exactly planar
  (3e-15), but it is 1.2–1.5 m from the design, with 17–21 invalid
  panels. The fixed-mode polish then degraded it to 2e-7: the finisher
  returns its last iterate, not its best.
- **Interpretation (not proven).** The 41 × 15 layout is not close to a
  conjugate net of this surface. The surface is about 80% anticlastic,
  with |k| up to about 0.3 m⁻¹ at 10 m smoothing. The only reference is
  the faceted 2.5 m design mesh, so the principal directions cannot be
  estimated reliably (neighbour turn 27–38° on average), and a
  principal-aligned regrid has no trustworthy field to follow.

**Smallest available decisions:** see the handoff, which also lists the
work that can continue meanwhile.

## 2026-10-09 — Step 4 (partial, independent of the generator)

- **`workflow/frontend.py`** holds what every frontend shares:
  - `run_study` (Analyze / Explore modes, the signature, the cache, the
    isolated export);
  - `bake_plan`, which bakes exact double-precision panel outlines as the
    planarity record and display meshes.
- **Analyze always scores only the design**, whatever the search
  settings.
- **Summaries** carry `planarity_norm_max` and `planarity_abs_max_mm`.
- **Bundles** carry a per-panel `planarity.csv`.
- **Evidence:** `tests/test_frontend.py` → 5 passed.

## 2026-10-09 — Step 5 (early): Script Editor / Yak feasibility (read-only checks)

- **Rhino.** Rhino 8.15 is installed at `/Applications/Rhino 8.app`. The
  Script Editor runs CPython **3.9.10** (`~/.rhinocode/py39-rh8`).
- **Yak.** The `yak` CLI is at
  `/Applications/Rhino 8.app/Contents/Resources/bin/yak`.
- **Dependencies.** Rhino's Python has **neither numpy nor scipy**. It has
  only pip, setuptools, wheel and certifi, and the default site-env is
  empty. Installing them is a dependency acquisition and needs approval.
- **Syntax.** All of `src/facade_copilot` compiles under Rhino's 3.9.10.
  Runtime compatibility is not yet verified, because that needs
  numpy/scipy there.
- **Live Rhino.** Rhino was not running during these checks.
- **`rhinocode`.** The CLI works (`list`, `script`, `project build`), so
  scripts can be run in a live Rhino and Script Editor projects can be
  built from the command line.
- **The bundled `yak` launcher crashes:** `FileLoadException: Could not
  load file or assembly 'yak, Version=0.14…'`, on the x86_64 dotnet. Not
  investigated. Publishing can also go through the Script Editor's own
  Yak build.
- **`rhino/cobra_rhino.py`** is the thin RhinoCommon glue: CobraAnalyze,
  CobraExplore, CobraBake, CobraOpen. It declares `# r: numpy==1.26.4`
  and `# r: scipy==1.13.1`. It is **unverified in Rhino**: no `.rhproj`
  exists yet (none on disk to copy the schema from), and numpy/scipy are
  absent.

## 2026-10-09 — Canonical suite

`$PY -m pytest tests/ -q` → **232 passed** in 39.6 s (was 202).

## 2026-10-09 — User decisions

| Question | Decision |
|---|---|
| Explore | a principal regrid as one bounded increment (`INCREMENT_04_CONJUGATE_REGRID.md`) |
| Rhino | install numpy/scipy in Rhino's Python and launch Rhino |
| Portfolio | **a stand-in surface for all public material; no gridshell geometry** |
| Limits | keep the placeholders |

**Install.** `~/.rhinocode/py39-rh8/python3.9 -m pip install --only-binary=:all:
--target ~/.rhinocode/py39-rh8/site-envs/default-3d8rzk_6
numpy==1.26.4 scipy==1.13.1` succeeded. Wheels: cp39, macosx x86_64.

**Backend on Rhino's interpreter** (standalone, not yet inside the Rhino
app). Analyze on the gridshell takes 2.8 s and reproduces 202/560,
353.5175 mm and 608.8246 mm. Two portability fixes:
- matplotlib is optional in `pattern_visualize` (the HTML viewer does not
  need it);
- the bundle writes `NO_3DM.txt` instead of the .3dm when rhino3dm is
  absent.

## 2026-10-09 — Increment 04 (regrid): NEGATIVE

See `INCREMENT_04_CONJUGATE_REGRID.md` § *Results*. The design's grid lines
run near the asymptotic directions (conjugacy ratio median 1.43; 0 =
conjugate). Planar quads along them must degenerate. Variant C (conjugacy
near the design) gave 0 of 4 accepted. Variant P (principal) needs scope
decisions: non-quad trimmed boundary panels, singularities, and a layout
24–45° from the design.

## 2026-10-09 — Step 5: verified INSIDE Rhino 8.15 (scripted)

**How it was run.** Rhino 8 was launched (approved). Then:
`"/Applications/Rhino 8.app/Contents/Resources/bin/rhinocode" script
$PWD/rhino/verify_in_rhino.py` → `runs/rhino_verify/verify_report.json`,
**passed**.

**Runtime:** Rhino 8.15.25013.13002, Python 3.9.10, numpy 1.26.4, scipy
1.13.1.

**Exercised:**
- **Input.** The input was read with RhinoCommon `File3dm` and converted
  by `cobra_rhino._mesh_arrays` (Point3d accessor): 615 vertices, 1,062
  faces, 502 diagonals.
- **Analyze:** 2.6 s; 202/560 panels, 353.5175 / 608.8246 mm. Identical to
  the CLI.
- **Explore:** 16.9 s; the six candidates are identical to the CLI
  bundle.
- **Browse a cached study:** no recompute; the bundle is `reused` under
  the isolated-export policy.
- **Bake** two candidates into a **headless** document (the user's model
  is untouched): 4,476 objects, written to `runs/rhino_verify/baked.3dm`.
- **Reopen with `File3dm.Read`:**
  - 560/560 outlines per candidate, coordinate-exact;
  - planarity norm identical before and after;
  - display meshes are double precision, with 0.0 coordinate error.

**Found and fixed:**
- **The Rhino process keeps Python modules and the study cache between
  script runs.** The first run's timings came from the cache. The script
  now purges `facade_copilot` modules and uses a fresh cache. **The
  plugin must document this:** reloading code needs a Rhino restart or a
  module purge.
- **`sc.doc` was None** (Rhino was on its start window). Verification now
  bakes into a headless document. `bake()` skips redraw when headless.

**Not exercised** (still needed; it requires a person at Rhino):
- the interactive commands' object selection (`GetObject`) in
  CobraAnalyze / CobraExplore;
- CobraOpen's Import;
- creating the Script Editor project (`.rhproj`) and building the plugin
  and the Yak package;
- installing from Yak on a clean setup.

The bundled `yak` CLI crashes (see above).

## 2026-10-09 — Increment 05: method validation (after Codex's research report)

- **Packaging is held** (user decision).
- **Withdrawn:** the "geometrically impossible" claim. The asymptotic
  statement is corrected; see `INCREMENT_05_METHOD_VALIDATION.md`.
- **G1 PASS:**
  - the new `planarize_safe` recovers the perturbed exact PQ controls
    (translation surface; anticlastic hyperboloid principal net) to
    ≤ 6e-16 with 0 invalid panels;
  - the old finisher collapses the anticlastic 15% case.
- **G2:** one grid family (j-lines) runs within 10° of an asymptotic
  direction over 44% of the anticlastic roof; the other over 17%.
- **G3:** the roof patch gave 0 of 6 accepted, with no collapse. With the
  boundary fixed, no valid planar completion was found. With the cut
  sides free, the panels are valid but 760–906 mm off the roof.
- **Suite:** 234 passed.

## 2026-10-09 — Increment 06: pluggable Explore, three strategies on one patch

- **The reference is now `tests/rhino/BaseSrf.3dm`**, supplied by the user:
  a Gensler NURBS. It is evaluated exactly by
  `explore.reference.NurbsReference`. **It is not for public assets.**
- **New package `src/facade_copilot/explore/`:**
  - context, proposal, method registry;
  - field-to-network integrator;
  - adapters: supplied, principal, conjugate u/v, structure + cladding;
  - one evaluator with the pre-registered scenario ranking.
  - Strategy: `EXPLORE_STRATEGY.md`.
- **Result:** 0 of 5 accepted (`runs/increment06/`).
  - Principal reaches 1.5e-13 with all panels valid, but its line spacing
    is uncontrolled (edges 1.2–9 m), and it folds at a near-umbilic point.
  - The conjugate variants are limited where the kept lines are
    asymptotic.
- **Next:** density control and singularities (one increment).
- **Suite:** 239 passed.

## 2026-10-09 — Increment 07: Tang hybrid (planar + circular + fair, off-surface allowed)

- **New code:**
  - `planarize/tang_hybrid.py`: the solver, with the circularity and
    fairness metrics;
  - `explore/networks.traced_principal_grid`: curvature-line tracing;
  - cached NURBS basis (about 1.3 ms per frame);
  - adapters `tang_hybrid_circular` and `curvature_line_hybrid`.
- **H1 (exact circular control): PASS**, down to 1e-15.
- **H2 (pre-registered): 0 of 4.** The design layout is skewed, so it
  cannot become circular within the shape limits. An umbilic lies in the
  patch.
- **H2f (traced curvature-line seed, 50 panels): all 9 configurations
  converge**, valid, to 1e-15. They pass every gate except the
  miscalibrated 3D turning gate. A geodesic turning gate is proposed for
  the user's approval.
- **H2g (larger regions):** 5–16 slivers remain where the lines converge.
  The next step is topology: line-density control and irregular vertices
  at 8 umbilics.
- **Suite:** 249 passed.

## 2026-10-10 — Experimental gate applied; topology review material

- **Rescore:** 5 of 9 H2f runs pass under the experimental geodesic gate,
  re-checked after export (`runs/increment07/rescore_H2f.json`). 3D kink
  is reported separately; the 500 mm cap is provisional.
- **`TOPOLOGY_OPTIONS.md` + `runs/topology_review/`:** the full-roof
  curvature-line map, the umbilics and the bottlenecks. Of 8 index ±½
  points, **4 are flat points** (R > 700 m; sag ≤ 1 mm) and 4 are curved
  umbilics. Options per zone are given for the user's choice; nothing is
  applied.

## 2026-10-15 — McNeel threads; Increment 08 boundary 2×2 (0/4)

- **Threads read and notes written** (`../research_notes/mcneel_pq_conical_threads.md`).
  Corrections recorded in TOPOLOGY_OPTIONS:
  - even-valence rule for curvature-line nets;
  - valence 2 kept as a candidate, after Codex corrected my categorical claim;
  - slide-off, skirt and extend-and-trim recorded as distinct techniques.
- **`scripts/singularity_diagnostics.py`** now detects by |k1 − k2|. Its results
  file is still from the earlier anisotropy-based run (the rerun was
  interrupted).
- **Increment 08** (pre-registered `INCREMENT_08_BOUNDARY_2X2.md`): 0 of 4. All
  four cells shrink tangentially to the 750 mm edge floor within 9 iterations.
  Neither circularity nor the boundary is the blocker on the design seed.
  Slide-off retreated 8–11 m from the outline. Proposed next tests: a
  tangential regulariser, and an extended traced seed. 249 tests pass.

## 2026-10-17 — Increment 08 repair round 1 (Codex: B / repair required)

- **User direction:** improve outcomes within Cobra; ABM/ABxM and learning
  are deferred until a scientific comparison is warranted. The proposal stays
  parked in `../research_notes/agent_pq_dual_rl_proposal.md`.
- **Repair:** the slide-off proximity row is now masked properly. It used to
  stay active with zero residual and restrain normal motion. Details,
  regression and replay are in `INCREMENT_08_BOUNDARY_2X2.md` § Repair
  round 1.
- **Replay:** still 0 of 4, with metrics essentially unchanged. The mask
  changed exactly one solve step (11 of the 13 outline-row vertices); after
  that the outline row lay inside the roof. Slide-off was barely exercised.
- **Internal subagent check** (Claude, not independent):
  - The mask is now validated, and two tests were added (normals kept for
    fairness; malformed masks rejected). `--slideoff legacy` reproduces the
    original run.
  - Corrected: H2f also shrank (22–34% area loss) and simply did not reach
    the edge floor.
  - Declared: testing anchoring first departs from the pre-registered rule.
- **Wording corrected:** "neither restriction is the blocker" now reads
  "removing either did not suffice". Shrinkage is an observed failure mode
  with its cause not established.
- **255 tests pass.** The original `runs/increment08/` is preserved. Not
  self-approved; awaiting review before the anchoring experiment.

## 2026-10-19 — Increment 08 measurement and provenance fixes; Increment 07 review started

- **Codex: repair round 1 A / PASS** (2026-10-18). Three follow-ups are now
  fixed in the runner:
  - the outline gap is labelled as a correspondence distance;
  - the slide-off variant and effective config are recorded;
  - legacy mode needs `--out`, and existing results are not overwritten.

  Spec § "Measurement and provenance fixes". Saved evidence is unchanged.
- **Codex ran out of credits** partway through the Increment 07 review, and
  no partial result was recorded. At the user's request, three Claude
  subagents are reviewing Increment 07 separately: code and metrics,
  reproduction and claims, protocol and validity. They get artefact-only
  instructions and are not shown later conclusions. This is not
  cross-system independent review.
