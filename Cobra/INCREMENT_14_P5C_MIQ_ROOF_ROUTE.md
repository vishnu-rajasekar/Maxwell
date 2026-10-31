# Increment 14 — P5c: does MIQ reach a fold-free map on the roof's own fields?

**Specification, draft 3 (2026-10-31). Class B. FROZEN** after Codex readiness review 3 (READY, no required changes).
Drafts 2 and 3 answer readiness reviews 1 and 2 (both NOT READY, all verbatim in `.agents/review-log.md`). Nothing here has been built
or run. The user closed P5b on 2026-10-31 ("commit p5b as not passed and move on"), which made the fix in
Part 0 the required first step. The user approved evaluating libigl and its GPL dependency CoMISo on 2026-10-28,
including network access and installs, in an isolated place and never in `facade-copilot`. Shipping any of it is a
separate later decision (P7).

## Why

P5a and P5b did not pass, and the verdicts stand. The finding that matters here is that the roof still folds at the
step from field to map: Directional's integration with stiffening never reached zero folded triangles on the roof.
Nothing downstream can run until a map without folds exists. This plan asks one narrow question:

> Given the same triangulations and the same saved fields, does libigl's MIQ (Bommes et al. 2009) produce a map with
> no folded triangles, where Directional's route did not?

**This plan extracts no mesh.** A fold-free map would be necessary for a mesh, not sufficient. A negative answer goes
back to the user. No field is redesigned and no setting changes after a result.

**Keeping the checker small.** P5a and P5b both stopped on defects in their checkers while their numbers held up. So
the contract for `--verify` here is deliberately narrow and agreed before any run: the saved inputs are the right
ones, the code is the right code, and the fold and seam counts recompute from the saved map. It does not try to prove
the history of a run beyond that. See "What `--verify` checks".

## Part 0: fix the known gap (required first)

P5b's review 3 left one false pass in `_check_pending_marker` (`scripts/increment12_p5a.py`): a driver stop with
exit 12 and the reason "non-finite functions" still verifies when the kept functions are complete and finite.

The driver has exactly four exit 12 reasons (`scripts/exploratory/p5a/field_to_mesh.cpp:83,97,111,112`), and what it
must have kept follows from where each one is raised:

| Last log line: `INTEGRATION_ERROR ...` | What must be on disk | Why |
|---|---|---|
| `cannot read the field` | no `corners.txt` | it stops before the functions exist |
| `weights file too short` | no `corners.txt` | same |
| `integrate returned false` | `corners.txt` exists, and is either empty or complete (finite or not) | written just before this test. A linear solve failure returns false before the functions are allocated (`integrate_weighted.h:246-251`), which leaves an empty file. A false return with complete functions stays legal |
| `non-finite functions` | `corners.txt` complete, with at least one non-finite value | that is the only way to reach this line |

Any other reason is refused. Exit 12, no completion marker, the exact last line and agreement with the saved reason all
still apply. This changes the check only; the driver, the tolerances and the gates are untouched.

Tests: one honest control and one refreshed-hash attack per row, on a folder made by the current code, passing before
it is altered. Row 3 has two controls (an empty file, and complete finite functions) and one attack (the file missing).
Row 4's attack is finite functions in place of non-finite ones, the case review 3 found.

Changing `increment12_p5a.py` changes the source that P5b's `--verify` compares. So P5b's public run is repeated once
as `runs/increment13_p5b_<date>` and all 20 `final.txt` must be byte-identical to `..c`. This repeats one computation
and is not independent evidence. **P5a and P5b stay not passed;** this does not reopen them. P5a's folders stay on
`--historical`, as they already are.

## Part 1: source facts (read 2026-10-31, source only, nothing built or run)

Read from libigl at tag `v2.4.0`, commit `66b3ef2253e765d0ce0db74cec91bd706e5ba176`, and CoMISo at the commit libigl's
own recipe names, `536440e714f412e7ef6c0b96b90ba37b1531bb39`. These answer readiness review 1's API questions.

- **Which call.** `igl::copyleft::comiso::miq` overload 2 (combed directions, mismatch, singular flags, seams), which
  overload 1 calls after exactly the helper sequence below (`miq.cpp:1501-1516`). Calling the helpers directly gives
  the same computation and lets us save their arrays.
- **Scale.** `miq.cpp:1457` divides the size argument by the bounding-box diagonal of V, and `:878-879` with the
  left-hand side at `:869` gives a least-squares fit of the gradients to `(gradientSize / diag) × PD`. CoMISo solves
  `Ax = b` (`ConstrainedSolver.hh:74`). So s is the diagonal, as the review asked to establish, and for unit vectors
  and a target edge t, **`gradientSize = diag / t`**, giving a gradient length of 1/t. P5a's fields are unit length
  (checked on K_T1, C_T2 and C_T6) and Directional's own target is `paramLength = diag × lengthRatio = t`
  (`integrate_weighted.h:56`). So `gradientSize = 1 / length_ratio` from the case's saved `prepare.json` asks both
  routes for the same density. It sets intended density and does not guarantee a final edge length.
- **Orientation.** `local_basis` gives a right-handed (B1, B2, normal) about F's orientation. `comb_frame_field` takes
  PD1_combed at the smallest anticlockwise angle from the combed bisector and PD2_combed at the largest, which is just
  clockwise of it. `:879` then fits ∇v to **minus** PD2_combed. Together these make (∇u, ∇v) two consecutive directions
  of the field, anticlockwise. **Prediction from the source: a regular map has positive area under F's orientation**,
  the same sign as P5a's `fold_count` and as MIQ's own `IsFlipped` (`:1418`). No conversion is needed. The planar check
  in Part 3 tests this prediction before any planned case. The sign is never taken from a planned result.
- **Output.** `UV` has one row per vertex of the cut mesh, and `FUV` is the cut mesh's triangles in F's order
  (`:1247-1248`, `cut_mesh.h`). Corner functions are `UV[FUV[f,k], :2]`, `k = 0,1,2`, and never consecutive rows.
- **Failure.** `miq` returns nothing, and `solver.solve` at `:1134` has no result that is looked at. Failure shows up
  only as a crash, an assertion, or bad numbers, so the driver and parent must test the outputs (Part 4).
- **Rounding and stiffening.** `stiffness` is "reserved but not used". `iter` is the number of solves in the stiffening
  loop, which stops early once no triangle is flipped; the last solve is what is returned, flipped or not. The tutorial
  uses `iter = 0` and the header's default is `iter = 5`.
- **Boundaries.** The header warns that meshes with boundaries are not handled properly: "jagged edges along the
  boundary are possible". All cases here have boundaries. This bears on any later mesh, and is reported, not hidden.
  `find_cross_field_singularities` skips border vertices, so no boundary vertex is ever marked singular.

## Part 2: acquisition and build

**Stages, in this order.** Nothing is run from downloaded code until stage 3.

1. **Quarantine.** Fresh empty folder. `git clone` with hooks disabled and no submodules, at the pins below. Source only.
2. **Check and record.** Commit equals the pin; `git archive HEAD | shasum -a 256` equals the value below; working tree
   clean. Write `acquisition.json`: purpose, URL, commit, licence files, UTC time, SHA-256, outcome, final location.
3. **Promote and build.** Copy into `runs/_tools/libigl_eval/` (git-ignored), then compile with `clang++` directly.

| Part | Source | Pin | Tree SHA-256 (`git archive`) | Licence |
|---|---|---|---|---|
| libigl | github.com/libigl/libigl, tag v2.4.0 | `66b3ef2253e765d0ce0db74cec91bd706e5ba176` | `07e07ecabae423724f5e997233dcef656d86e453775e4c8cc819266b05c56234` | MPL-2.0 file headers, including `miq.cpp`, which includes GPL CoMISo headers, so the built program is treated as GPL-3.0 |
| CoMISo | github.com/libigl/CoMISo | `536440e714f412e7ef6c0b96b90ba37b1531bb39` | `086451bd758bfa5ed3946d2b545f848c75a176718a2e1c8603358a372d367fa3` | GPL-3.0 |
| gmm 4.2 | bundled in CoMISo `ext/` | as CoMISo | as CoMISo | LGPL-3.0-or-later with exceptions |
| Eigen | gitlab.com/libeigen/eigen, tag 3.3.7, as libigl's recipe | `21ae2afd4edaa1b69782c67a54182d34efe43f9c` | `1afd906abe1d476a70535ddaee1ece9325f7650ba7c4aad74324ecafe1109b88` | MPL-2.0 for the parts used, with the notices in its `COPYING.README` |
| Accelerate | macOS system framework | system version recorded | — | Apple system library |

**No CMake.** libigl's CMake build fetches dependencies during configuration, which is what readiness review 1 objected
to. Instead `scripts/exploratory/p5c/build.sh` makes no network call and compiles only named files: the five CoMISo
sources in its own minimal `CMakeLists.txt` (`EigenLDLTSolver`, `MISolver`, `ConstrainedSolver`, `IterativeSolverT`,
`GMM_Tools`) with `-DINCLUDE_TEMPLATES`, and the driver against libigl's headers, with `-std=c++14 -O2`,
`-framework Accelerate`. No `-DNDEBUG`: an assertion in MIQ or the helpers should stop a case and be reported. CoMISo's
`ext/OpenBLAS-*` folder holds prebuilt Windows files; they are never used, and the build refuses to link them. Tool
versions and flags go in `build_record.txt`.

**How far authenticity goes.** No signature or separate checksum for these commits is available in what was acquired
(the commits are unsigned and libigl's tag is lightweight), so the check is the full commit hash over HTTPS from each project's own repository, and for CoMISo and Eigen the identity named
in libigl's own recipe. The plan proposes this as enough for a local, isolated evaluation, and it would not be enough to
ship. Readiness review 1 judged this adequate for this bounded evaluation. A changed source or unmatched hash stops for
the user.

**A build failure is not a result about MIQ.** It ends the plan as `UNAVAILABLE`, is reported to the user, and allows
only this: changes to the build file. No source file of any dependency is edited.

**Network during runs.** This session's sandbox and deny list were found not to be active, so they cannot be relied on.
Every child that runs the driver (planar runs, planned runs, the probe, helper rebuilds, replays) is launched under
`sandbox-exec -p '(version 1)(allow default)(deny network*)'`, which refused a network call when tested here on
2026-10-31. If `sandbox-exec` is missing or fails, the run stops. That is a stop in the harness, not `MIQ_ERROR`, and
says nothing about the method. **A roof folder is never run or rebuilt without it.** The field files are local inputs,
nothing is uploaded, and all roof outputs stay in the git-ignored local folder.

`sandbox-exec` cannot start inside another sandbox: it failed with "sandbox_apply: Operation not permitted" in Codex's
review environment, which has no network of its own. So `--verify` takes one explicit option, `--already-offline`, that
launches the driver without the wrapper. It is the caller's statement that the environment is already offline, and proves
nothing about that. Before any child starts, `--verify` confirms the folder's plan is the public one by its exact case set
and pinned inputs, not its name, and refuses otherwise. Its use is printed in the result. It covers helper rebuilds and a
public `--replay` only, never creating a run.

## Part 3: planar check (gated, public, before any planned case)

A planar rectangle 12 m × 8 m in the XY plane, a small well-shaped irregular triangulation with fixed coordinates and
anticlockwise faces, frozen in the script before it first runs. Unit field X1 = +x, X2 = +y. Target edge t = 2 m. Same settings as Part 4, except:

- **P1:** the mesh above.
- **P2:** the same mesh scaled by 3, with t = 6 m, so `gradientSize` is unchanged.

Required for both, before any planned case runs:

1. every triangle's area under `fold_count` is positive (score 0), confirming the sign prediction;
2. the map's Jacobian in the plane is within 1e-6 of `(1/t) × R`, with R one of the four quarter turns, the same R on
   every triangle, confirming the scale;
3. P2's `UV` equal P1's within 1e-6 (the same vertex order and field, and MIQ fixes the same vertex in both).

**If any of these fails, stop and report.** No sign flip or scale correction is added on the strength of a failed check
without a reviewed change to this plan. Those 1e-6 values are new tolerances for this check only, and they are set here,
before it runs.

## Part 4: the cases

**Inputs.** Exact saved files, never recomputed: `triangulation.npz`, `raw.rawfield` and `prepare.json` from
`runs/increment12_p5a_20261030c/cases/*` (ten public: K_T1–T5, C_T2–T6) and from
`runs/increment12_p5a_roof_20261030/cases/*` (C_roof, B_roof). The harness writes `input.off` from the triangulation with
`%.17g`. Reference manifests are pinned:
public `be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934`,
roof `e5184725c2a7f03bd43e4410282921fd744129001c33647fe7f24002136e66fc`.

**Field used.** X1 and X2 are the first two vectors of each triangle's line in `raw.rawfield`, used as they are.
**This is a change from draft 1 of P5b,** which replaced X2 with a perpendicular vector. The header defines PD1 and PD2
as the two lines of the Jacobian, the fit at `:878-879` uses them directly, and combing works when the two are not
parallel, so the sheared K fields need no projection and the comparison with P5a is on the same field. C fields are
about 0.003° from perpendicular at worst on the two checked; K_T1's run from 79° to 101°. The angle range is reported per
case, and a triangle whose two vectors are collinear (parallel or opposite) is `MIQ_ERROR` before MIQ is called.

**Exact sequence** (`scripts/exploratory/p5c/miq_driver.cpp`):

```
readOFF(input.off) -> V, F
read raw.rawfield -> X1, X2                                  (#F by 3, doubles)
compute_frame_field_bisectors(V, F, X1, X2, BIS1, BIS2)
comb_cross_field(V, F, BIS1, BIS2, BIS1c, BIS2c)
cross_field_mismatch(V, F, BIS1c, BIS2c, true, MMatch)
find_cross_field_singularities(V, F, MMatch, singular, index)
cut_mesh_from_singularities(V, F, MMatch, Seams)
comb_frame_field(V, F, X1, X2, BIS1c, BIS2c, PD1c, PD2c)
miq(V, F, PD1c, PD2c, MMatch, singular, Seams, UV, FUV,
    gradientSize = 1 / length_ratio, stiffness = 5.0, directRound = false, iter = 5, localIter = 5,
    doRound = true, singularityRound = true, roundVertices = {}, hardFeatures = {})
```

`iter = 5` is the header's default and is chosen over the tutorial's 0, because this plan is about reaching zero folds
and stiffening is the part aimed at that. Every value is fixed here, once, for all cases. A mode `--helpers-only` stops
before `miq` so `--verify` can rebuild the helper arrays. All numbers are written with `%.17g`.

**Measures, unchanged from P5a,** on every valid map. The area test is a check in this plan's own code, run before P5a's
functions, because very large finite coordinates can overflow to NaN in `fold_count`, and NaN counts as neither folded nor
zero-area. P5a's and P5b's code and tolerances stay as they are. Corners `UV[FUV[f,k]]` in F's order go to `field_mesh.fold_count` (folded `A < 0`,
zero-area `0 ≤ A ≤ 1e-12 × median |A|`, fold-free means score 0) and `field_mesh.seam_check` (tolerance 1e-9). Also
reported: reversed count; the interior singular vertices and their indices; the seam edge count; the gradient lengths
of the map against 1/t (median, 5th and 95th percentiles); MIQ's own last printed flip count.

**Budget and attempts.** 900 s per case, of wall clock for the whole driver child (helpers, MIQ, writing). The clock
starts when the child starts. Parent steps are not charged. One attempt per case, no resume; a second try is a new folder
with a reason stated, and the first stays. The one exception is below.

**Determinism probe.** K_T1 only, and exactly one extra run, after its first. Compared byte for byte: `uv.txt`, `fuv.txt`,
`mmatch.txt`, `singular.txt`, `seams.txt`, `pd1c.txt`, `pd2c.txt`. Logs and times are excluded. The first run's result
stands whatever this shows.

- **Identical:** `--verify --replay` re-runs every completed case in a run folder and requires the same bytes. The roof's
  replay runs locally with network denied.
- **Not identical:** there is no replay. Every result rests on saved outputs, with helper arrays still rebuilt, and the
  results say so.

Either way, a replay is the same code producing the same bytes. It is never described as independent evidence that MIQ is
right.

**Two separate records per case.** The status says how the attempt ended. The map assessment says what the saved map
shows. Neither replaces the other.

**Map assessment.** Whenever `uv.txt` and `fuv.txt` form a valid complete map (integer ids in range, shape `#F × 3`,
finite UV, each UV id belonging to one original vertex, **and every signed area computed from the corners finite**),
whatever the status, the folds, zero areas and seam failures are
recomputed and reported, and the assessment is the first that applies: `SEAM_ERROR`, `FOLDS`, `FOLD_FREE`. Otherwise it
is `none`, and the case makes no claim about the map.

**Status.** One per case, exactly:

| Status | Meaning | Evidence that must exist |
|---|---|---|
| `FOLD_FREE`, `FOLDS`, `SEAM_ERROR` | the attempt finished normally: child exit 0 and every output file present and valid. The status equals the assessment | all outputs, counts |
| `MIQ_ERROR` | child exited non-zero or was killed by a signal, or exited 0 with outputs missing, wrong in shape, out of range or non-finite, or with coordinates whose areas overflow | `log.txt`, exit code, whatever was written |
| `MIQ_TIMEOUT` | the 900 s ran out; the child was killed | `log.txt`, whatever was written |
| `INTERRUPTED` | stopped by the user | what was written |
| `ERROR` | fault in the parent | the fault's text, what was written |

A failure status stays as it is, even with a valid map on disk: a run that wrote a fold-free map and then crashed is
`MIQ_ERROR` with assessment `FOLD_FREE`, and it is reported as both. It does not count towards the stated target, which
needs a normal finish. `MIQ_TIMEOUT`, `MIQ_ERROR` and `INTERRUPTED` are reported as the attempt not finishing, never as
"no improvement". A case that ends `FOLD_FREE` does nothing further; **no meshing is required or attempted**.

## What `--verify` checks

1. **Files:** the manifest's hashes hold for every file. No file is missing or added.
2. **Code:** saved sources equal the current ones, and the build record's hashes match the driver in use.
3. **Inputs:** for that exact case, `input.off` rebuilds from the pinned reference's triangulation; the field file's hash and
   `prepare.json`'s value come from the same pinned reference; the plan's settings equal the constants above. Seams are
   checked against the reference's F.
4. **Map, whatever the status:** if `uv.txt` and `fuv.txt` are complete they are checked as above, and the assessment and
   counts are recomputed and must equal what is recorded. Retained map numbers cannot be left out or changed. Missing or
   malformed files are allowed only on a failure status, and support no claim.
5. **Status:** `FOLD_FREE`, `FOLDS` or `SEAM_ERROR` needs exit 0, every output, and the status equal to the assessment. A
   failure status needs its row's evidence, and is not replaced by the assessment.
6. **Helpers, for every valid map:** `--helpers-only` is run and `mmatch.txt`, `singular.txt`, `seams.txt`, `pd1c.txt` and
   `pd2c.txt` must be byte-identical where present; if the attempt ended normally they must all be present.
7. **Cross-check, for every valid map with MIQ's last line in its log:** MIQ's printed final flip count must equal the
   count of `A ≤ 0` from `uv.txt`. This uses `A ≤ 0`, not P5a's score, because P5a also counts very small positive areas.
8. **Time:** a timeout's stated time must be at least 900 s; a child that returned must have returned within 900 s by its
   own clock. Time above that from the parent's overhead is reported, not refused.

Regression tests, each on a folder made by the current code and passing before it is altered, with hashes refreshed.
**Honest controls that must pass:** a complete map with a non-zero exit; a parent fault after the outputs were written; a
failed attempt with no map. **Attacks that must be refused:** substituted field; substituted helper array; wrong `FUV`
mapping; altered fold or seam counts; altered assessment; map numbers removed from a failure record; a failure label on a
normal finish; a success label with a non-zero exit; wrong harness source, driver hash, `input.off` or `prepare.json`.
**Overflow:** three fixtures side by side, a regular unit square (valid), the same mesh collapsed at ordinary size (valid,
two zero-area triangles), and the collapse scaled by 1e200 (no map claim), with an attack that records zero counts for it. Fold and seam checks reuse P5a's functions, with their existing
tests. The canonical suite never builds the driver. Controls and attacks use a small stand-in program in a temporary
folder, which never replaces the real binary and cannot satisfy the build, planar or case gates. Tests of the real driver
skip when `runs/_tools/libigl_eval/bin/miq_driver` is absent.

**Not asked of `--verify`:** proof about a run's timeline beyond the above, or that a saved log could not have been
edited together with its map. A hand-edited folder with every hash refreshed and consistent numbers shows only that the
numbers are consistent, and we say so in the results.

## Evidence

`runs/increment14_p5c_<date>` (public), `runs/increment14_p5c_roof_<date>` (roof, local only). Private data rule as in
P5a: no roof triangulation, field, map, log or other roof-derived output is staged, published or opened by a review. Roof
results reach the repository only as counts: triangles, folds, zero-area, seam failures, singular vertices.

`scripts/exploratory/p5c/DEPENDENCIES.md` records every part. The driver includes GPL headers and is built only for this
evaluation; the program is GPL-3.0 and stays in `runs/_tools/`, outside the product path and `facade-copilot`. The user
is to treat the driver's source accordingly if the repository is made public, and P7 decides anything about shipping.

## Exit criteria

1. **Part 0 (gated):** the four exit 12 rows behave as in the table, with controls and attacks; P5b's repeat has 20 of 20
   byte-identical finals; the canonical suite passes.
2. **Acquisition and build (gated):** stages followed in order; every pin and hash matches; no other download; a build
   record exists. Otherwise the plan ends `UNAVAILABLE`.
3. **Planar check (gated):** P1 and P2 meet all three requirements before any planned case. Otherwise stop and report.
4. **All twelve cases run once (gated) and `--verify` passes on both folders**, with the attacks refused.
5. **Results (reported, not required):** each case's status and counts next to P5a's round 0 and last round, and the
   determinism probe. **Stated target, not a gate:** both roof cases `FOLD_FREE`.
6. **Independent Codex verdict.** Under `AGENTS.md`, at most two repair rounds against unchanged criteria, then back to
   the user.

**How the result will be read, decided now:**

- **Both roof cases `FOLD_FREE`:** the next step is a reviewed plan for extracting a mesh from the map. It says nothing yet
  about flat panels, the boundary, or the solver.
- **One roof case, or fewer folds but not zero:** report the counts, and the route goes back to the user. Fewer folds are
  not a pass.
- **No improvement:** report that, and the route goes back to the user. Two integrators failing on the same field would
  raise the question of whether the field is the problem, but it would not show that: boundaries, the fixed settings and
  limits of the integrators remain other explanations. This plan does not test any of them.
- **A roof case ending `MIQ_TIMEOUT`, `MIQ_ERROR` or `UNAVAILABLE`:** that is an attempt not finishing, and it is reported
  as such. It is not evidence about folds.

## Not in scope

Extracting a mesh; running the solver on anything from this plan; changing any field; choosing or rerunning cases to look
better; tuning MIQ's settings after a result; editing dependencies; changing any gate or tolerance of P5a or P5b; treating
this as passing P5a or P5b; anything in `facade-copilot` or the product path.

## Results (2026-10-31, after repair round 1; Codex implementation review 2 PASS)

**The answer to the plan's question, on the roof's own fields: no.** Neither roof case is fold-free. Under the rule set
before the run, fewer folds are not a pass, and the route goes back to the user.

**Part 0.** The exit 12 check now follows the table, with 6 controls and 8 attacks. P5b's public run was repeated as
`runs/increment13_p5b_20261031d`: `--verify` passes and 20 of 20 finals are byte-identical to `..c`. That is one computation
repeated, not new evidence. P5a and P5b stay not passed.

**Acquisition and build.** All pins and hashes matched and nothing else was downloaded. The driver built on the first
attempt, with no change to any dependency and with assertions on. Record: `runs/_tools/libigl_eval/acquisition.json`, `bin/build_record.txt`.

**Planar check: passed, in both folders.** Smallest area positive, Jacobian error about 1e-15 and UV difference about 7e-15,
against a limit of 1e-6. The scale and sign predictions from the source held, with no conversion.

**Determinism probe: byte-identical on K_T1.** `--verify --replay` on the public folder re-ran all ten cases and got the same
bytes, and the same on the roof's two cases, locally. That is the same code giving the same bytes, not independent evidence
that MIQ is right.

**Public cases** (`runs/increment14_p5c_20261031b`, `--verify` passes): all ten `FOLD_FREE`, no seam failures, with median gradient
length × target edge between 0.99 and 1.02. They were fold-free under P5a's round 0 as well, so they show that the route works and
aims at the same density. They do not separate the two integrators.

**Roof cases** (`runs/increment14_p5c_roof_20261031b`, local only, `--verify --replay` passes with the network denied), 13,158 triangles:

| Case | Status | Folded | Zero-area | Seam failures | Reversed (A > 0) | Interior singular | Seconds | P5a round 0 (folded + zero) | P5a round 10 (folded + zero) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| B_roof | `SEAM_ERROR` | 10 | 6 | 1 | 13,142 | 27 | 4.6 | 51 + 6 | 19 + 6 |
| C_roof | `SEAM_ERROR` | 9 | 9 | 1 | 13,142 | 32 | 5.7 | 61 + 10 | 43 + 12 |

MIQ's own printed flip count (16 on both) equals the count of `A ≤ 0` from the saved map on both. Its stiffening did not settle:
it printed 24, 39, 24, 29, 16 flips on B_roof and 29, 41, 26, 31, 16 on C_roof. The fixed `iter = 5` was the
limit, and no other value was tried.

**Post-run diagnostic, not a gate and not part of the frozen measures** (`scripts/exploratory/p5c/where_bad.py`, saved files only). The
plan lets only counts of roof results reach the repository, so distances, area shares and seam sizes stay in the local
`runs/increment14_p5c_roof_20261031_supplement/where_bad.json`.

| Case | Bad triangles touching a singular vertex | Touching the boundary | Touching neither | Singular vertices on a bad triangle |
|---|---:|---:|---:|---:|
| B_roof | 15 of 16 | 0 | 1 | 12 of 27 |
| C_roof | 17 of 18 | 1 | 1 | 13 of 32 |

**How far this goes:**

- The bad triangles are few and sit almost entirely at singular vertices. That points to the area around those vertices, but
  this plan does not test why: the mesh there may be too coarse, the singular points may be badly placed by the field, or
  rounding them to whole numbers may crowd their neighbours. None of these has been established.
- The seam failures are real: each is many orders of magnitude above the 1e-9 tolerance, so they are not rounding noise. One edge
  in each case fails. The cause has not been established. A later mesh would need this explained or fixed.
- 16 and 18 bad triangles are fewer than P5a's 25 and 55, on the same fields. It is one comparison at fixed settings and is not a
  general claim about the two methods. **It is not a pass, and it does not give a mesh.**
- No mesh was extracted, and nothing here says anything about flat panels, the boundary or the solver.

## Repair round 1

Implementation review 1 (REPAIR REQUIRED, verbatim in `.agents/review-log.md`) reproduced the public numbers independently and
found one defect in the checker: the source hashes named in the build record were never compared with the code in use, so a
record naming other sources still verified.

| Change | What it does now |
|---|---|
| Build record | `--verify` parses it and requires its `miq_driver.cpp`, `build.sh` and `acquire.py` hashes to equal the current sources, its acquisition hash to equal the saved record, and its program hash to equal the program used. A run will not start otherwise. Regressions cover each entry changed, an entry missing, and the real record. |
| Distinct seam edges | Now reported as `seam_edges`, as the plan promised, next to the existing count of flagged corners. |

Neither touches the driver, the settings, the gates or the tolerances. A harness change means the earlier folders no longer match
the current source, so both runs were repeated as `..b`. Those are repeats, for this stated reason: the first folders stay, and all
84 output files are byte-identical to theirs, which is one computation done twice.

## Final status (2026-10-31): checkpoint passed, the route goes back to the user

Codex implementation review 2 passed this checkpoint with no required changes (verbatim in `.agents/review-log.md`). **The checkpoint
passing means the experiment was done as planned and its numbers can be relied on. It is not a positive result for the route.** The
stated target was missed: neither roof case is fold-free.

Codex checked everything public independently. It could not check the roof numbers, because reviews may not open roof data; those rest on
the same reviewed code and on `--verify --replay` run locally. P5a and P5b stay not passed.

