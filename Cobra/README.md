# Facade Copilot — Dynamic Panelization Workflow (MVP)

## Current direction

Cobra is becoming a **guided panelisation explorer**: inspect a supplied
design, try bounded surface changes while preserving its grid, then offer small
layout adjustments and topology alternatives. Show actual geometry, failure
maps and linked trade-off plots—not just a scalar score. The target is one
computational core used by a web tool, a compact dockable Rhino panel and
Grasshopper components. These are development targets, not packaged releases.

- [Roadmap](ROADMAP.md#current-strategy--2026-10-19): product modes and P0–P8
  milestones, including an early visual pilot.
- [Task queue](TASKS.md#active-queue--2026-10-19): current status and checkpoints.
- [Next increment](INCREMENT_09_CONSTRAINT_PREFLIGHT.md): reproducible evidence
  and constraint preflight, **specified but not executed**.
- [Architecture](ARCHITECTURE.md): actual code paths versus the shared-engine
  target; surface deformation as a proposed solver variable.
- [Decision record](DESIGN_DECISIONS.md): reviewed evidence, limitations and
  corrections to overly broad claims in earlier discussions.

Increment 08's bounded mask repair passed; Increment 07 has a qualified
current-solver/evidence pass. No full-coverage roof solution is qualified.
Flat-panel, circular-panel and cold-bent contracts are distinct. A small
planarity residual alone is not a useful or fabrication-approved design.

## What you can run today

The supplied-grid demo below remains runnable. Its October 9 deployment
proposal is historical; use the current roadmap for delivery order and
review status. The legacy browser pipeline and newer method experiments are
not yet a single shared product path.

**Historical first deployment target (2026-10-09):** Analyze plus Explore in a Rhino
Script Editor tool packaged through Yak. Accepted Explore outputs must pass
an independently checked machine-precision planarity contract, panel-validity
and declared design limits, with structural consequences reported. This is
not yet achieved by the comparison demo below. The website portfolio follows
that deployment. See [the release gates](ROADMAP.md#first-deployment-goal--user-decision-2026-10-09).

**The application demo: supplied-grid panelisation comparison.** Give it a
design surface and its panel grid. It compares the design with a small,
bounded set of alternatives on:
- fabrication — per-panel pass/fail against your limits;
- structure — frame analysis of each candidate's actual geometry, with and
  without bracing;
- deviation — how far each candidate moves from the design.

It recommends only feasible candidates, and otherwise reports "no feasible
candidate was found within this bounded search".

```bash
PY="$(conda info --base)/envs/facade-copilot/bin/python"
$PY scripts/run_demo.py              # reference gridshell -> runs/demo_gridshell/ (viewer.html, CSV, .3dm)
$PY hops/component.py                # Grasshopper: Hops -> http://localhost:5000/cobra_compare
```

- Instructions, assumptions, expected output and troubleshooting:
  **[DEMO.md](DEMO.md)**.
- Specification: [INCREMENT_03_DEMO.md](INCREMENT_03_DEMO.md).
- Milestones: [ROADMAP.md](ROADMAP.md).

Status: implemented and verified in Python and through the Hops adapter
over HTTP. Interactive Rhino verification is pending, because Hops isn't
installed in Rhino on the development machine. The whole increment is
awaiting independent review. Demo-preset fabrication limits, sections,
loads and supports are **assumed** values and are labelled as such in
every result.

The rest of this README describes the original research pipeline and
experiments, which are kept for reference.


## What this is

A frontend-agnostic backend implementing the closed loop:

```
topology (coarse quad mesh)
    -> densify (linear quad subdivision)
    -> smooth (Laplacian)
    -> form-find (force-density method)
    -> planarize (guided-projection / Shape-Up style solver)
    -> metrics (load path, planarity, envelope deviation, panel skewness)
```

as ONE pure-Python function (`facade_copilot.pipeline.run_pipeline`), callable
from:
- **CLI** — `scripts/run_pipeline_demo.py`, no server needed
- **Web/browser** — `src/facade_copilot/service/api.py` (FastAPI) + `web/viewer.html` (three.js)
- **Grasshopper/Rhino** — `hops/component.py` (Hops component)

The pipeline function itself has zero Rhino, web, or GH-specific types in
it — every frontend is a thin adapter around the same call. This is the
"not limited to Grasshopper" architecture: add a new frontend by writing a
new thin adapter, not by touching the pipeline.

## Status (be precise about this)

- **Verified working, tested, tuned:** densify, smooth, form-find (FDM),
  the guided-projection planarizer, metrics, and the full pipeline
  end-to-end on a built-in analytic test surface (`saddle`/`dome`).
  7/7 smoke tests pass (see `tests/test_pipeline_smoke.py`).
- **Verified working:** `compas_quad` strip-mutation (`add_strip`/
  `delete_strip`) via a vendored, patched copy (`vendor/compas_quad`;
  not on PyPI, needed COMPAS 2.x compatibility fixes — see `TASKS.md`
  Task 0/1). `compas_singular` is not currently used.
- **Verified working:** bounded strip add/delete topology enumeration with
  graph-isomorphism deduplication; mesh-backed Rhino surface input; and a
  harmonic-UV orientation study using the Tang-style quadratic-constraint
  solver. The study emits geometry, plots, CSV, and JSON rather than only a
  scalar ranking.
- **Not yet built:** ML surrogate and a coupled equilibrium-plus-planarity
  solve. Current structural values are a separate comparative frame analysis,
  not Tang's force variables inside the projection system.

See TASKS.md for the ordered, paced plan — this is explicitly NOT meant
to be run as one unattended overnight batch. See ARCHITECTURE.md for the
frontend-agnostic layering rationale.

## Quickstart

```bash
pip install -r requirements.txt   # compas_quad/compas_singular may need
                                    # BRG's install instructions if this fails —
                                    # see scripts/day0_spike.py

# 1. Verify the unverified assumption first
python scripts/day0_spike.py

# 2. Run what's already known to work
python -m pytest tests/ -v
python scripts/run_pipeline_demo.py --surface saddle --max-iters 300

# Explore the real gridshell: 5 UV rotations x 3 edge-preservation levels
python scripts/explore_rhino_patterns.py
# Open runs/pattern_exploration/viewer.html; static atlas/plots and metrics
# are written beside it.

# 3. Web frontend
uvicorn facade_copilot.service.api:app --reload --port 8008 --app-dir src
# then open web/viewer.html in a browser (edit the API URL field if needed)

# 4. Grasshopper frontend (requires Rhino 7+/8 with Hops)
python hops/component.py
# then add a Hops component in GH pointed at http://localhost:5000/pipeline_run
```

## Known limitation to fix before real use

The planarizer (`src/facade_copilot/planarize/solver.py`) is unaccelerated
local-global and converges only linearly (~0.98/iteration on the reference
test case) — 300 iterations on a small mesh does NOT reach tight planarity
tolerance yet. This is a known, documented limitation, not a silent one.

Speed is no longer part of that limitation. Tasks 2 and 2b took the
reference case from ~349 ms/iteration to ~4.7 ms/iteration (74x) by
vectorizing the constraint target functions and then removing the
per-iteration sparse assembly and LU factorization entirely — the global
system is diagonal, so the global step is an elementwise division. See
TASKS.md Tasks 2/2b and `runs/task2_bench/` for the measurements.

The remaining issue is the convergence *rate*, not the cost per
iteration. Anderson acceleration was implemented, benchmarked and found
not to beat plain relaxation on this case; it is available opt-in
(`SolverConfig.use_anderson`) but defaults off and is not recommended
without re-tuning. Now that iterations are cheap, simply running many
more of them is a viable interim answer.
