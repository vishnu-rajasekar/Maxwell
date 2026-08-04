# ARCHITECTURE.md — Facade Copilot

## Layering

```
┌─────────────────────────────────────────────────────────────┐
│ Frontends (thin adapters, no pipeline logic of their own)    │
│   - scripts/run_pipeline_demo.py   (CLI)                     │
│   - src/facade_copilot/service/api.py  (FastAPI, web/HTTP)   │
│   - hops/component.py              (Grasshopper, via Hops)   │
│   - web/viewer.html                (browser, three.js)       │
└───────────────────────────┬────────────────────────────────┘
                             │  PipelineConfig in, PipelineResult out
                             │  (plain dataclasses / numpy / JSON-safe)
┌───────────────────────────▼────────────────────────────────┐
│ src/facade_copilot/pipeline.py  — run_pipeline()             │
│ The ONE function every frontend calls.                       │
└───────────────────────────┬────────────────────────────────┘
                             │
        ┌────────────┬───────────────┬──────────────┬──────────────┐
        ▼            ▼               ▼              ▼              ▼
   topology.py  densify_smooth.py  form_find.py  planarize/*    metrics.py
   (compas_quad  (self-contained,   (FDM, self-   (guided-       (self-
    wrapper —     no external        contained)    projection      contained)
    UNVERIFIED)   deps)                             solver —
                                                     VERIFIED)
```

## Why this split

**Frontend-agnostic by construction.** `pipeline.run_pipeline()` takes and
returns plain Python (dataclasses, numpy arrays, lists) — nothing Rhino-,
web-, or GH-specific leaks into it. Every frontend (CLI, FastAPI, Hops) is
a thin translation layer: parse frontend-specific input into
`PipelineConfig`, call `run_pipeline`, serialize `PipelineResult` back out
in whatever shape that frontend needs (JSON over HTTP, Rhino Point3d
strings for Hops, etc). Adding a new frontend later (e.g. a native Rhino 8
plugin using RhinoCommon directly, or a different web framework) means
writing a new thin adapter file, not touching the pipeline.

This mirrors the `morph-rhino-mcp` / core-engine separation already
established in the Bonobo project — same reasoning, same benefit: swap or
add frontends without touching validated core logic.

## Stage boundaries and their trust level

Each pipeline stage is an independent, independently-testable module. This
matters because they currently have DIFFERENT levels of verification —
keeping them as separate modules with a stable interface (`QuadMesh` in,
`QuadMesh` out) means a stage can be swapped or hardened without touching
its neighbors:

| Stage | Module | Status |
|---|---|---|
| Topology seed/mutation | `topology.py` | seed_from_grid: verified. Strip add/delete: **unverified stub**, see `scripts/day0_spike.py` |
| Densify | `densify_smooth.py` | Verified (unit-tested) |
| Smooth | `densify_smooth.py` | Verified (unit-tested) |
| Form-find | `form_find.py` | Verified (FDM, standard linear method, unit-tested) |
| Planarize | `planarize/` | Verified functionally correct; convergence SPEED is a known open issue (see README) |
| Metrics | `metrics.py` | Verified (unit-tested) |

## Data contract between stages

Every stage after topology generation operates on the same `QuadMesh`
dataclass (`planarize/surface_geometry.py`: `V`, `F`, `boundary`,
`feature`, `edges`). Keeping one shared mesh representation across
densify/smooth/form-find/planarize/metrics — rather than each stage
inventing its own — is what makes the pipeline composable and testable
stage-by-stage rather than only end-to-end.

## Where compas_quad/compas_singular fit in

They own `topology.py` only. Nothing downstream (densify, smooth,
form-find, planarize, metrics) depends on compas_quad's internal
datastructures — they only ever see the plain `CoarseQuadTopology` /
`QuadMesh` dataclasses. This means: if compas_quad's real API turns out to
be substantially different from what's assumed, or if it needs to be
swapped for a different topology library later, only `topology.py`
changes.

## What's deliberately NOT here yet

- Topology enumeration/search loop (similarity-driven search, with
  NetworkX isomorphism dedup) — depends on topology.py being verified first.
- ML surrogate (gradient-boosted regressor over mesh descriptors) —
  depends on having real enumerated samples to train on.
- Real (non-analytic) surface input — currently only the two built-in
  test surfaces (`saddle`, `dome`) from the earlier planarization MVP.
  Swapping in a Rhino-supplied NURBS/Brep surface (via `rhino3dm` or
  RhinoCommon, depending on frontend) is a scoped, bounded task once the
  rest of the loop is trusted — see TASKS.md.

These are excluded on purpose, not by oversight — see the project's own
pacing discussion: verify each foundational layer before building the
next one on top of it.
