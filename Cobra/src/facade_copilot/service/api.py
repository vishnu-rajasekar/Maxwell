"""
HTTP service exposing the pipeline. This is the frontend-agnostic surface:
- a browser client (web/viewer.html) calls this directly;
- a Grasshopper/Rhino client can call this too, OR use hops/component.py
  which wraps the same pipeline.run_pipeline() call locally via Hops
  instead of HTTP -- pick whichever deployment is more convenient later,
  the pipeline function itself doesn't change either way.

Run with:
    uvicorn facade_copilot.service.api:app --reload --port 8008
"""
from __future__ import annotations
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional

from ..pipeline import run_pipeline, PipelineConfig, result_to_json_dict

app = FastAPI(title="Facade Copilot", version="0.1.0")


class RunRequest(BaseModel):
    surface_name: str = "saddle"
    coarse_nu: int = 5
    coarse_nv: int = 5
    densify_subdivisions: int = 1
    smooth_iterations: int = 5
    form_density: float = 1.0
    planarize_max_iters: int = 300   # kept modest as an HTTP-request-friendly default;
                                       # see TASKS.md item on solver vectorization/acceleration
                                       # before raising this for interactive use.


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/pipeline/run")
def pipeline_run(req: RunRequest):
    try:
        cfg = PipelineConfig(
            surface_name=req.surface_name, coarse_nu=req.coarse_nu, coarse_nv=req.coarse_nv,
            densify_subdivisions=req.densify_subdivisions, smooth_iterations=req.smooth_iterations,
            form_density=req.form_density, planarize_max_iters=req.planarize_max_iters,
        )
        result = run_pipeline(cfg)
        return result_to_json_dict(result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
