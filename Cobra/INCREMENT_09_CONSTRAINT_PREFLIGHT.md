# Increment 09 — constraint-and-evidence preflight

**Specified 2026-10-21. Class B. Status: ready for bounded execution; not run.**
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
