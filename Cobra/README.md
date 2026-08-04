# Facade Copilot — Dynamic Panelization Workflow (MVP)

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
- **Not yet built:** topology enumeration/search loop, ML surrogate,
  real (non-analytic) surface input (NURBS/Brep from Rhino).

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
tolerance yet, and the per-iteration Python loop is slow (300 iters ≈ 50s
on an 81-vertex mesh). This is a known, documented limitation, not a
silent one — see TASKS.md item 1.
