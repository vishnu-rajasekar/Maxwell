# Increment 07: Claude subagent review findings (2026-10-19)

**Status.** These are findings, not a verdict. They do not replace Codex's
review: `REVIEW_INCREMENT_07.md` (Codex, 2026-10-19 11:40, "qualified PASS for
the current solver and bounded method evidence"; not yet entered in
`.agents/review-log.md`). No repairs have been made yet.

**Method.** Three Claude subagents worked separately, at the user's request:
1. code and metrics;
2. reproduction and claims;
3. protocol and validity.

None of them saw this conversation, the implementer's summaries or an
expected verdict. They were barred from later documents (DEPLOYMENT_LOG,
Increment 08, TOPOLOGY_OPTIONS, `.agents/`, research notes) and were
read-only on the repository. The spec under review contains its own
conclusions, so the review was not blind. The reviewers share the
implementer's model family, so this is not cross-system review.

Scripts and outputs are in the session scratchpad: `inc07_review_code/`,
`inc07_review_repro/`, `inc07_review_protocol/`.

## Agreed by the reviewers (and with Codex's review where noted)

- **Under the pre-registered contract the roof experiment is negative.**
  H2 is 0/4 and H3 was correctly not run. Every amendment run also fails
  the pre-registered gates. (Codex agrees.)
- **Reproduction with the current solver is exact for most groups:**
  H1, H2f (JSON, OBJ and rescore byte-identical), H2g, and the H2, H2b,
  H2c and H2e OBJs.
  - **H2d h2500 does not reproduce.** The saved runs stop at iteration 1;
    with the current solver, two of the four converge. (Codex agrees.)
  - **Current H2d h2500 fair0.3/prox0.3 is not reported.** It would pass
    the H2f-E rule (geodesic 17.5°, deviation 496 mm) and misses the
    original 3D gate by 0.09°.
- **The solver's maths checks out.** Hard-row Jacobians agree with finite
  differences to 9e-10. The circularity metric agrees with an independent
  circumcentre to 4.9e-13. Deviation maxima are stable under dense in-panel
  sampling (≤ 2 mm change).

## Findings

| # | Severity | Finding | Verified |
|---|---|---|---|
| 1 | blocking (H2g evidence); code fix needed | **Winding defect.** `solve_hybrid` signs `Nref` to the surface normal, while `shape_state` tests convexity by winding. A seed whose faces wind against the surface normal is "all invalid" from iteration 0, which silently disables the validity line search and makes "converged" impossible. Both H2g seeds have reversed winding (98/98 and 140/140 faces oppose the normal); H2f and Increment 08 seeds do not. H2g therefore ran without its validity guard. With the winding corrected, H2g u5-200 v75 stops "blocked by validity" at iteration 6. | Code reviewer; implementer rechecked the face orientation |
| 2 | blocking for reliance | **All five H2f passes rest on post-hoc changes.** <br>• The 3D-turn gate was replaced by geodesic ≤ 20° after 13–17° had been measured. <br>• Prox levels 0.3 and 1.0 were added after the first pass (prox 0.1) exceeded the deviation cap. <br>• Every pass comes from those added levels. <br>• The H2f setup also differs from H2: window, 50 panels, no outline. | Protocol + reproduction |
| 3 | blocking for reliance | **Coverage was never measured.** <br>• The passing runs keep 66–78% of the seed area. <br>• The seed covers 41% of the stated window's UV area. <br>• The final mesh is about 24% of the window's surface area. <br>• Vertices move up to 5.8 m. <br>• Deviation is one-sided, so it cannot see shrinkage. | All three |
| 4 | blocking for use as a control | **H1 is weak.** <br>• It fixes every boundary vertex and uses prox 1.0, fair 0.01. <br>• It applies neither the roof's edge and aspect gates nor a recovery check. <br>• 0%, 5%, 15% and 30% perturbations end at the same mesh, 2.3% of spacing away from the exact net, which is therefore not a fixed point of the solver. <br>• With only the corners fixed it lands 0.39 × spacing away and still passes H1. | Code + reproduction + protocol |
| 5 | should-fix | **Tests are thin.** 9 of 13 single-line solver mutants survive the tests. Untested: <br>• the validity line search; <br>• the best-iterate rule; <br>• the final hard-only stage; <br>• outline rows; <br>• geodesic fairness; <br>• `judge`, `run_roof`, the rescore; <br>• `traced_principal_grid`; <br>• winding. | Code reviewer |
| 6 | should-fix | **Missing runs.** <br>• Three H2f h2000 runs that never moved from the seed (evidence remains in the folder). <br>• The first H2f pass. <br>• The overwritten H2 round 1–3 OBJs. | Protocol + reproduction |
| 7 | should-fix | **"3D gate miscalibrated" is overstated.** It was argued from one spacing; at h = 2000 (current solver) the 3D turn is 21.9–22.2°, and H2d h2500 reaches 20.1°. | Reproduction + protocol |
| 8 | should-fix | **Process departures not declared.** <br>• The pre-registered rule said stop for the user after a negative H2; about 45 more roof solves ran, with no amendment budgets. <br>• The reported H2 was the 4th solver version. <br>• H1 was not rerun after the solver changed. | Protocol |
| 9 | should-fix | **Pre-registration cannot be verified.** <br>• Spec, script and solver are untracked. <br>• The spec was edited in place on 2026-10-19 by Codex's review. Only the hash of the earlier spec survives: `144c6d…` in `runs/increment07_review_20261019/source_hashes.json`. | Protocol + reproduction |
| 10 | should-fix | **Headlines mix verdicts.** <br>• "Works (method validated; real roof)" mixes pre-registered and amended verdicts. <br>• The stale "six runs pass" sentence is still in the spec. <br>• H2b and H2c JSONs have no exploratory flag. <br>• The "best run" selection rule was never declared. | Protocol + reproduction |
| 11 | should-fix | **Umbilic claims.** <br>• H2g v90 contains the (85.5, 83.2) −½ umbilic, so it is not umbilic-free. <br>• (234.6, 44.6) is +½, not −½. <br>• Two listed points show index 0. | Reproduction |
| 12 | minor | **Smaller code and spec mismatches.** <br>• `judge` validity is stricter than the spec (corner ≤ 150°, convexity). <br>• Boundary proximity weight is 1.0, against the declared single 0.01. <br>• The tracer test checks one line, not the grid builder. <br>• Tracer RK2 with ds = 150 mm: chord error up to 6.2°. <br>• `run_roof` mutates its config. <br>• The rescore does no provenance check. <br>• Small rounding drift in quoted figures. | Code + reproduction |

## What Increment 07 establishes, and what it does not

**Establishes:**
- The roof experiment under its pre-registered contract is negative.
- The current solver reaches planarity and circularity at the 1e-15 level
  with valid panels in two cases:
  - on a fixed-boundary hyperboloid control;
  - from one saved traced seed on one 50-panel umbilic-free subpatch with a
    free boundary. This holds as a regression fixture.

**Does not establish:**
- a qualified roof solution or adequate coverage;
- robustness to seed, spacing or weights (the passing H2f meshes differ by
  up to 2.1 m);
- that the 3D fairness gate is infeasible;
- reproducibility of historical files without code identity;
- that H1 controls the roof regime.
