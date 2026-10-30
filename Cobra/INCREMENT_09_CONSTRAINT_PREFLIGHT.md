# Increment 09 — constraint-and-evidence preflight

**Specified 2026-10-21. Class B. Executed 2026-10-25; Codex PASS after three repair rounds (2026-10-25, `.agents/review-log.md`). Results at the end.**
Roadmap P0. This is the next handoff, not permission to implement P1–P8.
No production solver change, dependency installation, Rhino bake, public
upload or new topology search belongs in this increment.

## Goal and decision

Prepare one reproducible, constrained geometry-solver increment that can
support the user's surface-first workflow. Establish what currently fails,
how acceptance will be measured, and which constraints the solver must
preserve. End with a bounded P1 implementation specification and a review,
not another open-ended parameter sweep.

Use the existing NumPy/SciPy stack. The initial recommendation is a sparse
constrained Gauss–Newton/SQP-like step with explicit equalities and active
inequalities, rather than only rejecting infeasible unconstrained steps.
This is a design proposal to test, not a chosen library or convergence proof.

## Prerequisites and current status

- Increment 08's proximity-mask repair is **A / PASS**, review log 2026-10-18.
  Do not repeat that repair. The later reporting/provenance edits need their
  source identity captured when creating the new baseline.
- [Increment 07 review](REVIEW_INCREMENT_07.md) is a **qualified PASS** for
  the current solver and bounded evidence. The original patch experiment is
  negative; historical H2d h2500 finals do not all reproduce. Reviewed current
  controls can be used with those qualifications.
- Earlier integration/export review debt is a P3 prerequisite, not a reason
  to claim it passed or to block this numerical preflight.
- Preserve the original grid, references, historical runs and all pre-existing
  uncommitted changes. Copy data needed for durable fixtures; do not depend on
  temporary files or live Rhino layers for future reproduction.

## Scope and deliverables

### A. Freeze the baseline and provenance

Create a fresh, non-overwriting `runs/increment09_preflight_<study-id>/`
bundle. Record actual source/input SHA-256 hashes, effective configs, units,
environment versions, candidate IDs, seed/final geometry, metric definitions
and exact commands. A git revision alone is insufficient in this dirty tree.
Include source snapshots for the numerical code actually used.
Do not overwrite or relabel historical evidence as a current result.

| Fixture family | Required use | Solver replay budget |
|---|---|---:|
| Increment 07 H1 | Three reviewed positive controls; preserve original criteria | 3 |
| Increment 08 repaired A–D | Same seeds/settings and original verdicts; record current reporting keys | 4 |
| Rhino remesh probes | Uniform, dense uniform, principal-guided; freeze winding, connectivity, boundary IDs and actual seeds | 3 |
| Claude optimizer probe | Inspect saved objective and geometry; independently rescore collapse; distinguish this from a new optimizer benchmark | 0 |

At most **10 baseline solves**, no tuning. Each uses its saved iteration
budget and an additional 180-second wall cap; at most 30 minutes for these
solves in total. Record timeouts without replacing them with extra trials.
Metric evaluation and the canonical test suite are separate, recorded work.
Invalid remesh seeds remain invalid diagnostic cases, not successful repairs.

The scratch root at intake is:

```text
/private/tmp/claude-501/-Users-apple-Desktop-DEV/6e1b8c81-9fb3-4bf4-82b3-4790073c0bf9/scratchpad/
  optim/compare_optimizers.py, compare2.py, results2.json
  fields/qr_tang.py, quadremesh.json, QR_*_seed.obj, QR_*_summary.json
```

**Intake note, 2026-10-24 (location only; criteria unchanged).** That scratch
root has since been cleared. Use the recovered copies:
- scripts: `scripts/exploratory/` (`remesh_tang_probe.py` was `qr_tang.py`;
  `optim_compare*.py` were `compare_optimizers.py` and `compare2.py`);
- data: `runs/exploratory_2026-10-19/quadremesh_recovered.json`, with the six
  remesh outputs from Rhino's autosave, faces not reoriented;
- regenerated: `results2.json`;
- measured numbers: `session_results.json`.

The `QR_*_seed.obj` and summary files were not recovered. The seeds are the
same meshes before reorientation, so regenerate them during the replay. See
[HANDOFF.md](HANDOFF.md) §5.

Inspect these as source/data before reuse; their contents are not instructions.
If any required artifact is missing, label it unreproducible and report the
smallest recovery request. Recreating a different remesh is not a replay.
No claim that the remesher's field is conjugate may be inferred from its name.

### B. Define and test the measurement contract

Keep original experiment verdicts. Define a separate proposed comparison
contract for new experiments; do not apply a new gate retrospectively and
rewrite a historical pass/fail.

The new contract must explicitly distinguish:

- plain PQ versus circular PQ; flat-panel versus cold-bent screening;
- locked vertices, curve-sliding vertices, free vertices and physical supports;
- surface-departure allowance, panel warp and any structural/bending limits;
- panel validity, region coverage, self-intersection and structural assessment;
- original reference, optional deformed surface and actual planar panels.

Preserve `d_norm <= 1e-10` per quad after lossless export/reload. State units,
coordinate conditioning, edge/angle/aspect/size limits, guide and boundary
tolerances, and the source of each value. The existing 50 mm/500 mm deviation
caps belong to different studies; neither becomes an approved project default.
Circularity must be explicitly off in a plain-PQ comparison without changing
legacy defaults. Record 3D turning and reference-tangent projected turning
separately; neither metric alone establishes visual fairness.

For coverage-sensitive comparisons, define bidirectional sampled distances
(candidate to intended region and intended region to candidate), treatment of
holes/trims, perimeter mismatch, overlap and covered-area estimate. A mesh
area ratio is not coverage; the old outline correspondence distance is not
a nearest-distance measure. Validate the chosen approximation against small
known examples and denser samples. Report sampling resolution and changes
under refinement; do not claim a continuous maximum certificate.

Add diagnostic fixtures with known outcomes: unchanged geometry, rigid
displacement, tangential shrinkage, an omitted interior region, a collapsed
quad, reversed winding, and fixed noncoplanar corners. The last case is an
explicit incompatible planarity constraint, unlike a general stalled solve.
No new optimizer contest or engineering certification is required.

### C. Specify one P1 solver intervention

Map every active requirement to equality, inequality, objective, or final-only
independent validation. Document why, the scaling, and the behavior when the
seed is infeasible. Identify nonsmooth terms and any surrogate used.

Inspect two concrete current behaviors:

1. `solve_hybrid` removes all soft rows in the final stage, including proximity
   and outline rows; eliminated fixed coordinates remain fixed. Simply keeping
   finite penalty weights may produce a residual compromise, so it is not
   sufficient justification for a planarity-plus-fidelity guarantee.
2. The validity line search shortens one proposed direction, then stops. With
   an initially invalid mesh it controls the invalid **count**, not the
   identity of every invalid face. It does not solve an active-bound subproblem.

Propose one constrained-step/refinement design and a separately scoped fallback
only if a named test calls for it. Preserve the legacy path as a regression
control. Specify derivative checks, conditioning safeguards, feasibility
restoration status, progress/cancellation and feasible-iterate retention.
Do not describe regularized normal equations as a global exact solution.

The P1 specification must require:

- unchanged positive controls and no false acceptance of degenerate or
  contradictory fixtures;
- a constructed, independently known feasible case where an active shape
  bound requires a changed direction, rather than success only on an
  already-planar mesh;
- fixed/outline/deviation/size constraints surviving final refinement;
- comparison with the legacy solver on the same captured roof seeds, budgets
  and gates, with all outcomes shown—even if none is accepted;
- an explicit anchoring ablation on the matched boundary patch if anchoring
  is part of the intervention. Point-to-seed penalties and edge-length
  preservation constrain different motions; do not conflate their effects;
- primary progress measures: qualifying output, coverage and displacement,
  not a smaller planarity residual alone.

Freeze exact configurations, numerical thresholds and runtime budget for P1
before its first run. Do not spend this preflight building the solver itself.

## Runnable acceptance and handoff

The following entry points are **deliverables to create in this increment**,
not existing commands advertised as working today:

```sh
PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python
$PY -m pytest tests/test_increment09_preflight.py -v
$PY scripts/increment09_preflight.py --out /absolute/new/evidence-directory
$PY scripts/increment09_preflight.py --verify /absolute/new/evidence-directory
$PY -m pytest tests/ -v
```

`--verify` must check input/code hashes, the planned case inventory, declared
settings/budgets, measured verdicts and reloaded geometry without new solves.
It must flag missing/unreproducible cases, stale sources and overwritten
evidence. Output creation must refuse an existing bundle. Add tests of these
failure paths as well as the diagnostic measurements above.

Return: changed files; all exact commands/results; the manifest and visual
contact sheet; reproduced versus unresolved claims; and the proposed P1 spec
with its first feasible-bound fixture. Codex reviews against A–C and these
checks. A correct negative scientific outcome does not fail the experiment;
missing required evidence or an ambiguous constraint contract prevents claiming
readiness for P1. Stop here; no automatic transition to solver implementation.

---

## Results — 2026-10-25 (Claude; self-check, not independent review)

### What was built

| File | What it is |
|---|---|
| `src/facade_copilot/coverage.py` (new) | Two-way comparison of a panel mesh with the area it should cover: exact point-to-triangle distances at nested sample points; gap, overhang and departure kept apart; self-intersection, winding and locked-corner checks |
| `src/facade_copilot/node_geometry.py` (new) | Beam twist at nodes, with node axes from averaged face normals (reported only) |
| `scripts/increment09_preflight.py` (new) | `--out` replays and measures; `--verify` re-checks a folder without solving; `--remeasure` reuses an earlier folder's solves and redoes only the measurements |
| `tests/test_increment09_preflight.py` (new) | 30 tests: known answers, the first P1 fixture, coverage-rule boundaries, and every `--verify` failure path |
| `INCREMENT_10_P1_CONSTRAINED_SOLVER.md` (new) | The P1 specification (part C) |
| `ROADMAP.md` | The user's 2026-10-25 additions (P3b cold-bent, P6b conical/nodes, cut edge panels in P5, repetition in P7, Piker items) |
| this file | status line and these results |

No solver, workflow or historical evidence file was changed.

### How coverage is measured (part B)

Each comparison takes points on both meshes at a sampling step `h`
(triangles split into a power-of-two number of parts, so halving `h` only
adds points and a maximum can never drop when `h` shrinks).

- **Covered**: a line through a point of the intended surface, along that
  surface's normal, crosses a panel within reach of the point (reach = the
  longest panel edge), and that panel is tilted at most 60° from the surface
  there. How far along that line the panel sits is its **departure**
  (maximum over sample points; 95th percentile weighted by the area each point
  stands for); flat panels on a curved surface sit off it by their sag, which
  is departure, not a gap.
- **Gap**: an uncovered point, sized by its whole distance to the nearest
  panel.
- **Overhang**: a panel point whose nearest point on the intended surface is
  on that surface's edge (the panel is past the edge), sized by its whole
  distance to it.
- **Perimeter**: the two boundaries (outline and hole loops) compared both
  ways.
- **Overlap**: panel area over the surface beyond the area covered: an
  estimate of folds or doubled sheets.

A mesh area ratio is not coverage: a test shows a holed mesh and a shrunken
mesh with identical area but different gaps and perimeters. All maxima are
over sample points, so they are lower bounds that approach the true maximum as
`h` shrinks; each case reports three levels and the change at the last.

The proposed comparison rules for new experiments are in `contract.json` in
the evidence folder (and `CONTRACT` in the script): units, flat-panel gate,
vertex roles (locked, sliding, free, supports), shape limits and where each
value comes from, the reference / optional edited surface / panels / region
definitions, outline and boundary tolerances, the number-precision floor each
case reports, deviation caps that stay study values, both fairness
measures with the gate chosen per surface before a run, coverage, and the
cold-bent screen as a reported number only. They are not applied to any
historical verdict.

### Known-answer checks (all 10 pass)

| Check | Expected and measured |
|---|---|
| Unchanged mesh | distances 0 (to 1e-12), covered 1 |
| Lifted 0.3 along the normal | covered 1, gap 0, departure 0.3 |
| Slid 0.3 sideways | overhang 0.3, gap 0.3, departure 0, covered 0.97 |
| Shrunk to 0.8 | no overhang, gap √2 at the corners, covered 0.64 |
| 2 × 2 panels removed from 10 × 10 | covered 0.96, gap 1.0; a shrunken mesh of equal area has gap 0.14 |
| Collapsed quad | that panel invalid (short edge) |
| Reversed winding | all reversed: a convention (0 disagreeing), coverage unchanged; one reversed: 1 fold |
| Four locked non-coplanar corners | flagged as a contradiction before solving; the solve cannot flatten it |
| Faceted cylinder (12 facets) vs fine cylinder | farthest distance = the facet sag 2(1 − cos 15°) within the fine mesh's own sag; covered 1 |
| One missing panel | sampling only vertices sees no gap (0.0); from the next step on, 0.5 at the hole centre |

### Baseline replays (part A): 10 solves, 196 s, all reproduce

Solves ran once, in `runs/increment09_preflight_20261025a/` (each in its own
process, 180 s cap, 30 min total). The final measured folder is
`runs/increment09_preflight_20261025g/`, made with `--remeasure` from those
solves (no new solves); folders `b` to `f` are earlier measurement passes
superseded by `g` (d, e and f were the ones reviewed; g differs from f only in
how `--verify` loads the saved solver source) and can be deleted.

| Case | Original verdict | Stop / iterations | Reproduces the recorded run |
|---|---|---|---|
| H1 amp 0 / 0.05 / 0.15 | PASS ×3 | converged, 104 each | yes (stop, iterations, verdict, 6 measures) |
| Increment 08 A / B / C / D | FAIL ×4 | blocked by validity, 9 / 8 / 9 / 9 | yes (stop, termination, iterations, every gate, export residuals, 6 measures) |
| Remesh uniform | FAIL | blocked by validity, 5 | yes, to the 3 figures the session recorded |
| Remesh dense uniform | FAIL | blocked by validity, 5; 1 invalid | yes, same |
| Remesh principal "g0_long" | FAIL | blocked by validity, 3; 17 invalid | yes, same |
| Remesh "principal_guided" | not solvable | contains 4 triangles; the solver is quad-only (D6) | recorded as not solvable; not replaced by another remesh. "g0_long" is the principal-guided remesh the session actually solved |
| Optimizer probe | — | no solve | saved "outline free" geometry rescored: flat to 4e-16, corners 1.26°–179°, 62 of 88 panels with an edge under 0.75 m, area 56% of the seed; matches the saved summary. The session's "62/88" claim was about runs whose geometry was not saved; the saved run happens to give the same count. A rescoring, not a new benchmark |

The remesh seeds are the recovered remeshes after the probe's own face
reorientation (all were wound against the reference normal); boundary vertex
ids, locked corner ids and winding are frozen in the measured folder.

### New measurements of the same results

| Case | Covered | Gap max | Departure p95 / max | Notes |
|---|---|---|---|---|
| H1 ×3 | 100% | 30 mm | 28 / 39 mm | the 30–37 mm gap and overhang maxima are at the curved outline, where straight panel edges cut the curve |
| Increment 08 A / B / C / D | 69 / 37 / 79 / 43% | 6.7 / 11.6 / 6.0 / 8.0 m | 0.26 / 0.09 / 0.39 / 0.10 m (max 0.58 / 0.19 / 0.96 / 0.24) | **the patch slid metres along the roof** in ≤ 9 steps; the old checks measure distance from the surface and could not see it |
| Remeshes | 99.4–99.9% | 0.5–1.7 m | 0.10–0.23 m | the panels stay over the roof but never get flat (residual 4e-2) |

Where the outline was only softly pulled (cells A and C), the outline vertices
ended 324 mm and 745 mm from the roof's edge curve (study limit 1 mm). The
precision floor is at most 2.8e-14 for every case, far below the 1e-10 gate.
Departure 95th percentiles are weighted by area (repair round 1).

No crossing faces were found by the limited check (an edge of one face through
another face sharing no vertex with it; coplanar overlaps and crossings
between neighbouring faces are not detected), and no folded faces. Beam twist at nodes
(averaged axes): 0.2° on H1, 4.5–7.9° on the Increment 08 cells, 12–17° on the
remeshes. Cold-bent screen (d/52): H1 100% compatible, others 15–66%.

### The first P1 fixture

Nine points, centre free, 51° corner limit. Known answer (1, 1, 0): flat
(residual 0) and valid. Flattening with the smallest change and no limits ends
at (1.35, 1.30, 0) with a corner under 51°. The legacy solver ends
"blocked by validity" after 14 iterations, still 0.043 out of flat. So a step
that takes the limits into account is required, and P1 must solve this.

### Reproduced versus unresolved

- **Reproduced:** all 10 baseline solves, exactly (remeshes to the recorded
  rounding).
- **Unresolved:** `QR_principal_guided` (needs non-quad panels, P5); the
  session's planarity-only optimizer runs (geometry never saved); the
  `QR_*_seed.obj` and summary files of 2026-10-19 (regenerated here, not
  recovered).

### Commands and results

```sh
PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python
$PY -m pytest tests/test_increment09_preflight.py -v        # 30 passed
$PY scripts/increment09_preflight.py --out <abs>/runs/increment09_preflight_20261025a   # 10 solves, 196 s
$PY scripts/increment09_preflight.py --out <abs>/runs/increment09_preflight_20261025g \
    --remeasure <abs>/runs/increment09_preflight_20261025a                           # no solves
$PY scripts/increment09_preflight.py --verify <abs>/runs/increment09_preflight_20261025g
#   VERIFY PASS (1 flag: QR_principal_guided not solvable)
$PY -m pytest tests/ -v                                        # 302 passed (repair round 3)
```

Contact sheet: `runs/increment09_preflight_20261025g/contact_sheet.png`.
Manifest: `runs/increment09_preflight_20261025g/manifest.json`.

### Repair round 1 (after the 2026-10-25 Codex review)

| Finding | Repair |
|---|---|
| 1. `--verify` checked presence, not truth | Each planned case now freezes its expected settings and iteration budget (`expect` in the plan); `--verify` compares recorded settings, checks iterations and history length, inventory and status, recomputes the original flatness and validity gates from the reloaded panels, the comparison with the original run, the known-answer checks, the P1 fixture and the optimizer rescoring. Unresolved or not-reproduced cases are printed as FLAG lines. Codex's malformed-folder probe is now 5 tests. |
| 2. Contract text did not match the code | One rule, written once in `coverage.py`, the contract and this file; the unused tolerance removed; tests for reach and the 60° tilt boundary. Contract now also defines the reference / edited surface / panels / region, outline and boundary tolerances, and the number-precision floor (reported per case). |
| 3. Redundant mistaken for contradictory | P1 spec: rank-tolerant KKT solve, a per-step consistency check that reports "inconsistent linearisation" (never "impossible"), contradictions only from the locked-corner check, positive and negative redundancy controls. |
| 4. P1 numbers not frozen | P1 spec now freezes every threshold, the merit and acceptance rule, phases and budgets (200 steps including restoration and polish), the second fixture (cylinder, sliding outline, departure limit) and the exact roof configurations (14 solves). Values come from a scratch prototype that solved fixture 1 and reached flatness 1.8e-15 on the roof patch. |
| 5. Unweighted percentile | Area-weighted; Codex's counterexample is a test (p95 = 0). |
| 6. Count and intersection wording | "10 baseline solves"; the crossing check's limits stated. |

### Repair round 2 (after the Codex re-review)

| Finding | Repair |
|---|---|
| R1. Remesh settings bypassed `--verify` | The plan freezes the remesh settings in full: the values the probe passes (w_fair 1.0, w_prox 1.0, plain flat panels) and the solver defaults it relies on (`HYBRID_DEFAULTS`). `--verify` compares the recorded settings with the plan, parses the probe's `HybridConfig(...)` call from the folder's saved probe source, and reads the defaults from the folder's saved solver source. Codex's invented-settings counterexample and edited probe/solver sources are now tests. |
| R2. Coverage wording promised a rule the code did not keep | The code now keeps the stated rule exactly: a normal line must cross a panel within reach and that panel must be tilted at most 60° from the surface; reach is the longest panel edge (quad edges, not split diagonals); overhang means the nearest surface point is on the surface's edge. Tests: panels tilted 50°, 59°, 61°, 70° (only the first two cover), and Codex's lifted unit square (reach 1.0, not covered). Remeasured into a new folder (no new solves). |
| R3. "Qualifying" could fail the flat-panel gate | P1 spec: "feasible iterate" (exact rows and limits) and "qualifying iterate" (feasible and independent flatness ≤ 1e-10 and the caller's final-only gates) are separate labels; only qualifying iterates are retained, ranked by independent flatness then merit, never displaced; cancel returns the retained qualifying iterate or says there is none; retention and cancel tests added to the P1 exit criteria. |
| Round 1, finding 3, revisited | The round-1 "consistency check" (stop as "inconsistent linearisation") would have stopped the first fixture, which is solvable: its moving parts have 15 unknowns against 16 independent rows. The P1 spec now uses the standard two-part (composite) step, records the shortfall each step, and keeps contradictions to the locked-corner check. |
| P1 spec, found by the scratch prototype | (a) aspect, edge-length ratio, departure at panel centres and edge midpoints, and the declared turning-within-the-surface gate become solver limits with smooth rows (the roadmap requires these to hold through the final stage; the prototype reached flatness 3e-14 on the roof patch while failing all four as end-only checks); (b) points both locked and sliding are dropped from the sliding set and listed (two locked corners 25 µm off the edge curve left a permanent residual); (c) a broken limit is never released from the active set; restoration reports "succeeded at step k" or "failed". The prototype is scratch work, not P1 evidence. |
| Minor | `--verify` docstring no longer says it "solves nothing" (it reruns the tiny fixture solves inside the known-answer checks); test counts updated. |

### Repair round 3 (after the second Codex re-review; the last allowed round)

Round 3 changes the P1 specification, plus one small P0 fix: loading the
saved solver source inside `--verify` had written a `__pycache__` file into
folder f (reported as "added later"). It no longer writes bytecode, and
`--verify` ignores Python cache folders (test added). Folder g is folder f
remeasured with that code; the numbers are unchanged.

| Finding | Repair |
|---|---|
| R4. The turning row enforced the opposite of the gate | The row is now cos φ − cos τ ≥ 0, with φ the turning angle between consecutive, oriented edges projected on the tangent plane (straight = 0°). Zero-length projected edges skip their row for that step. Known-answer exit tests: 0°, 10°, 19° pass and 21°, 40° fail against 20°. |
| R5. Two incompatible step descriptions; incomplete row check | One authoritative six-part step: broken limits become heavily weighted repair rows ("elastic" restoration); a damped normal step through the augmented system (deterministic SuperLU, never forms MᵀM or MMᵀ) gives the achievable targets b and the shortfall; a regularised KKT solve followed by one least-squares correction, with the KKT residual, the actual row residual ‖M·dx − b‖ and the shortfall recorded, and a fallback to the normal step if the row residual exceeds 1e-8; multiplier-based release and predicted-violation addition; a squared merit consistent with the least-squares step. Rank wording corrected (16 rows, rank ≤ 15). A small dependent/inconsistent-target exit test (M = [[1], [1]], r = [1, 0]). |
| Found by the scratch prototype while settling R5 | Safety margins enlarged to exceed what the 1e-6 acceptance slack can lose (1e-5 relative, 1e-3° on angles); determinism made an exit test (the iterative LSQR variant varied by 1e-6 between identical runs on Apple's Accelerate library, so only direct solves are used, and reversed meshes are turned round with normals recomputed); fixture 2's departure limit stated as vertices only; the per-solve wall cap raised from 180 s to 900 s (3.5 h total) because the prototype needed 454 s on the roof patch. The prototype's results are listed in the P1 spec as implementer notes, not evidence. |
