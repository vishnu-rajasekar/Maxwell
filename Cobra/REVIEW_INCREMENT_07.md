# Increment 07 independent review — 2026-10-19

Review scope: the current Tang-style hybrid solver, independent metrics,
H1 positive controls, H2 roof patch, and the existing H2b–H2g extensions.
This review distinguishes the original contract from the later H2f-E
experimental amendment. Historical outputs are preserved.

**Verdict: qualified PASS for the current solver and bounded method evidence.**
The original roof-patch experiment is negative. Historical H2d h2500
reconstruction fails; the current replay is explicitly separated and its
previous causal summary has been withdrawn. This does not qualify a
full-roof, structural or fabrication solution.

## Verified outcomes

- Canonical suite: **255 passed**, one pytest cache-permission warning,
  75.08 seconds. No numerical implementation was changed during review.
- H1: all three controls pass; non-timing results and all three final OBJ
  files reproduce exactly. Perturbations are interior vertices projected
  back onto the triangulated hyperboloid; the boundary is fixed.
- H2: **0/4** under the original contract. The full-roof H3 prerequisite
  therefore remains unmet. H2f is an exploratory patch result, not a
  substitute authorization for H3.
- H2f: all nine runs converge with valid panels. All non-timing JSON,
  18 seed/final OBJ files and nine PNGs reproduce exactly. None passes the
  original 3D-turning gate. **5/9 pass the amended experimental gates**,
  checked again from reloaded geometry.
- H2f deviation: independent 9×9 bilinear samples per panel change the
  reported maxima by at most 2.285 mm and do not change the five-of-nine
  result. This finite sampling is not a continuous maximum certificate.
- All H2f runs shrink: 331.414 m² seed area becomes 217.888–258.004 m²,
  a loss of 22.151–34.255%. Coverage is not a gate in this study. These
  passes demonstrate local geometric feasibility, not retained roof coverage.

## H2d historical discrepancy and current result

All four h=2500 seed OBJ files reproduce, but the current solver does not
reproduce their saved final geometry. Saved runs stop at iteration 1 with
three invalid panels; current runs finish at iterations 20, 104, 104 and
24. The four h=2000 configurations do reproduce. The solver and runner
are untracked, and no exact source revision identifies the historical
h=2500 implementation. A prior solver version is a plausible explanation,
not a verified provenance fact. Do not overwrite the historical evidence
or assert that the current CLI reproduces every old result.

The current `H2d_h2500_fair0.3_prox0.3` configuration converges at iteration
104. A second independent solve from the same exported seed and effective
configuration reproduces its non-timing JSON and final OBJ exactly:

| Measure | Current reviewed result |
|---|---:|
| Panels | 36 |
| Planarity after export | 1.261e-15 normalized |
| Circularity after export | 5.279e-15 normalized |
| Invalid panels | 0 |
| Edge range | 1,343–3,907 mm |
| Maximum aspect | 2.9083 |
| Maximum adjacent edge ratio | 1.23 |
| 3D turning | 20.0901° |
| Projected-chord turning | 17.5438° |
| Sampled maximum deviation | 496.211 mm |
| Maximum with 9×9 / 17×17 panel samples | 496.211 / 496.211 mm |
| Seed / final area | 274.318 / 206.739 m² |

It still fails the original 3D-turn gate. Applying H2f-E's projected-chord
fairness rule to H2d would make this a qualifying geometric candidate,
but that extension is a **post-hoc sensitivity comparison**, not its
pre-registered verdict. Its roughly 24.6% area loss prevents interpreting
it as a coverage solution. The old conclusion that this integrator is
necessarily the bottleneck is not supported by the current replay.

## Corrections to earlier interpretation

1. H2c did not only narrowly miss fairness. Both configurations also fail
   edge, aspect and deviation gates (maximum deviations 525 and 914 mm).
2. H2b and H2c are not a controlled comparison of seed orientation alone.
   H2b has 84 faces and a 409.95 m² design seed; H2c has 16 faces and a
   154.37 m² interior seed, with different outline treatment. Their outcomes
   cannot isolate the causal effect of grid alignment.
3. Failed runs do not prove that a layout is infeasible, that topology
   changes are necessary, or that a regular off-surface PQ solution is
   impossible. Layout, anchoring and topology remain testable hypotheses.
4. The reported eight umbilics are candidates, not eight independently
   verified required mesh irregularities. The later singularity preflight
   has an inconsistent boundary index budget. This review does not close
   that separate diagnostic question.
5. A structured rectangle retains its connectivity; it does not guarantee
   coverage of the design region. The tracer returns an interior rectangle
   and the solver can shrink it.
6. The solver retains the best valid **polish** iterate. If none exists it
   returns failed diagnostic geometry, which may be invalid. Invalid count
   is monotone, not each panel's validity while invalid panels remain.
   Independent acceptance rejects failed geometry. Source documentation was
   corrected in this review; no numerical code changed.
7. “Geodesic turning” here is the angle between chords projected onto the
   reference-surface tangent plane at the middle vertex's closest point.
   It is a reference-dependent fairness proxy for off-surface meshes.
8. The circularity residual is a radial distance about the first triangle's
   circumcentre. Planarity must also pass before it establishes a circular
   panel. Current acceptance correctly requires both.
9. The final hard-only solve is a regularized minimum-norm linearized step,
   not a globally exact constraint solve or convergence guarantee. The
   independent exported residuals establish success in the verified runs.

Local validity checks do not certify global mesh self-intersection,
continuous coverage, connections, structural adequacy or fabrication.

## Next bounded work

Use the reproduced current baseline for an explicitly specified anchoring
comparison. Fix the region and coverage target, anchor definition and
weight, displacement and coverage metrics, solver budget and unchanged
geometry gates before running. Point-to-seed anchoring and edge-length
preservation constrain different motions and must be identified separately.
Measure coverage directly; preventing short edges alone is not success.
Retain the original and amended gate verdicts separately. A negative
configuration rules out that tested configuration, not the entire layout.

Full-roof qualification follows demonstrated region coverage and the
singularity/density/interface studies; it does not follow automatically
from a clean-patch solve. ABM, RL and packaging remain outside this task.


## Complete reproduction record

All 36 existing current-runner configurations were replayed. No H3 or new
parameter sweep was run. Original acceptance decisions remain unchanged.

| Group | Configurations | Matching OBJ / PNG artifacts | Non-timing result comparison |
|---|---:|---:|---|
| H1 | 3 | 3 / 3 | Exact |
| H2 | 4 | 12 / 12 | Shared values exact; added schema fields documented |
| H2b | 4 | 12 / 12 | Shared values exact; added schema fields documented |
| H2c | 2 | 6 / 6 | Shared values exact; added schema fields documented |
| H2d | 8 | 16 / 24 | h2000 matches; four h2500 finals differ |
| H2e | 4 | 12 / 12 | Shared values exact; added schema fields documented |
| H2f | 9 | 27 / 27 | Exact |
| H2g | 2 | 6 / 6 | Shared values exact; added schema fields documented |
| Total | 36 | 94 / 102 | All 33 seed OBJs match |

H2g again has 5 and 16 invalid short-edge panels, minimum edges 500 and
274 mm, and maximum aspects 4.81 and 8.24. These are correctly rejected
failed configurations, not accepted solutions.

Older `results_H2_run1_collapsed.json` and run2/run3 blocked snapshots are
preserved development records. The current runner does not expose those
older implementations; their exact historical provenance was not recovered.
They are excluded from claims of current-version reproduction.

Commands, run from `Cobra/` with
`PY=/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`:

```sh
$PY -m pytest tests/ -v
$PY scripts/increment07_tang_hybrid.py --gate H1 --out /private/tmp/cobra-i07-review-h1-20261019
$PY scripts/increment07_tang_hybrid.py --gate H2f --out /private/tmp/cobra-i07-review-h2f-20261019
```

For each of H2, H2b, H2c, H2d, H2e, H2g, the same runner was invoked with
that gate name and `--out /private/tmp/cobra-i07-review-other-20261019`.
Temporary `MPLCONFIGDIR` locations were used. Complete current outputs,
comparisons, suite log, deviation checks, environment versions, source
snapshots and SHA-256 records are retained in
`runs/increment07_review_20261019/`. Historical evidence is unchanged.

Two reviewers worked separately: one audited constraints/metrics and H1;
one replayed the other 24 roof configurations. The parent reran the full
suite and H2f, recomputed H2f export/shape/fairness/deviation metrics, and
independently confirmed the new H2d candidate. These are agents in the same
Codex session, not independent model families. Numerical functions and gates
were unchanged. The review corrected interpretation/status text and solver
docstrings/comments only.

The next geometry study may use the reproduced current configurations as
bounded controls. It must state the coverage requirement separately from
local geometric feasibility, retain the original versus amended verdicts,
and avoid treating a successful patch as evidence for singularity regions
or a whole roof. No installation, network access, commit or push occurred.
