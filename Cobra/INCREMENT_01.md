# Increment 01 — implicit saddle and conjugate-field experiment

Approved scope: the user's 2026-10-05 instruction to proceed with one bounded,
visible increment. Claude implements; Codex independently reviews. Stop after
this increment. This is an experiment, not a general PQ-meshing claim.

## Outcome

Produce a reproducible visual comparison showing whether conjugate-field
adjustment improves valid planar-quad meshing relative to direct planarization
of supplied directions. Use an analytic implicit saddle with a known answer.
Reuse existing QuadMesh, quality checks, planarizers and visualization where
appropriate. Do not build another application or replace the surface API.

## Inputs and comparisons

- Use a bounded analytic saddle, for example F=z-0.25*(x*x-y*y)=0.
  Document model units, domain, sampling, boundary freedom and resolution.
- Include the known conjugate coordinate network as a correctness control.
- Include a deterministic perturbation of the supplied direction pair with
  nonzero conjugacy defect. Recover/adjust directions from this input; simply
  returning the known coordinate grid is not a field solver.
- Derive differential quantities from F and independently check them against
  the analytic parameterization. Use analytic derivatives, not a learned SDF.
- Show the supplied network, field-adjusted/integrated network, direct
  planarization of the supplied network, and planarization of the adjusted
  network. Use identical solver budgets and settings for the latter two.
- Compare on the same design domain with comparable face counts and coverage.
  Record boundary changes. Do not win by shrinking the domain, flattening the
  entire surface, collapsing cells or increasing density.

## Acceptance checks

Before running the comparison, put the fixtures, thresholds and budgets in
the evidence script. Save failures as failures; do not tune thresholds after
seeing the results.

1. Existing canonical tests pass without weakening existing assertions:
   from Cobra, "$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -v
2. Tangency, analytic derivatives and the known conjugate control agree within
   1e-10 after explicit normalization. Document a dimensionless conjugacy
   residual and its handling of near-zero curvature and dependent directions.
3. The perturbed case starts with a nontrivial defect (RMS at least 1e-3),
   and field adjustment reduces RMS conjugacy defect by at least 100x.
   Report maximum defect and angular intent change as well.
4. Integration yields a finite, nondegenerate quad network. Explicitly test
   cell orientation, positive area, distinct corners, boundary coverage and
   absence of self-intersections for these small fixtures. Finite coordinates
   alone are not a validity test. Report direction error after integration.
5. Measure finite-quad flatness independently from solver normal variables:
   maximum vertex distance to each face's best-fit plane, in model units and
   normalized by the reference domain's bounding-box diagonal L.
   Target max error <= 1e-8*L for final accepted PQ candidates. Report mean,
   p95 and maximum, surface deviation, edge/area minima, aspect, convexity,
   coverage, fairness, runtime and iteration counts separately.
6. Compare direct versus field-assisted planarization at a matched budget.
   Report whether the field improves convergence, surface fidelity or intent
   retention among valid outputs. A tie or loss is a useful negative result,
   not proof of added value. Do not proceed to the real facade in that case.
7. Provide one deterministic runnable evidence script, compact JSON metrics,
   saved candidate geometry and an offline visual comparison. Add focused
   regression tests for mathematical correctness and invalid outputs.

If a numerical target is unattainable within the fixed budget, deliver the
diagnosis and artifacts and stop for review. The task must not expand into a
solver rewrite to force a passing demonstration.

## Lessons to preserve

- Flatness alone previously rewarded collapsed/sliver panels. Geometric
  validity remains required even though target panel dimensions are free.
- Principal alignment is not general conjugacy. Conjugacy is a differential
  condition; finite panel flatness needs its own measurement.
- A global rotation is not a general spatially varying field solver.
- A failed local search is not a proof that a compatible solution is absent.
- A planarity weight or a variable named 'hard' is not evidence of an exactly
  satisfied constraint. Measure the returned mesh independently.
- Earlier curvature runs measured near-zero surface deviation, not near-zero
  planarity. Their script did not execute final planarization.
- Preserve existing speed improvements and leave Anderson acceleration off.
- Keep implicit modelling local to this experiment until its benefit is clear.

## Boundaries and return package

Read Cobra/AGENTS.md, ARCHITECTURE.md, IMPLEMENTER_REVIEWER_PROTOCOL.md and
TASKS.md. Preserve all pre-existing uncommitted work. Record the starting git
status and identify your incremental diff in the return report.

No singularity search, real-facade reruns, ML, new dependencies, network,
production API changes, commits or UI framework work. Those are later tasks.
This comparison tests intent adjustment explicitly; it does not change the
product's intended order: try supplied intent, try automatic topology repair,
then offer controlled relaxation. Domain-only diversity follows separately.

Return changed files, exact commands, test results, evidence locations,
assumptions and limitations in Cobra/runs/implicit_saddle/REPORT.md. Codex must
rerun the evidence and review validity before the next increment starts.
