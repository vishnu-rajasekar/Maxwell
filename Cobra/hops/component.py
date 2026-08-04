"""
Grasshopper frontend via Hops (`ghhops-server`). Hops is the standard
modern pattern for exposing a Python backend as GH components: this script
runs a small local web server that a "Hops" GH component (built into
Rhino 7+/Grasshopper) calls by URL, so GH sees ordinary component inputs/
outputs while the actual computation happens in this normal Python
process -- no IronPython/RhinoCommon constraints on the pipeline code.

Run with:
    pip install ghhops-server
    python hops/component.py
Then in Grasshopper: add a "Hops" component, point its URL at
    http://localhost:5000/pipeline_run
and wire up the inputs below.

This intentionally calls the SAME facade_copilot.pipeline.run_pipeline()
function as the FastAPI service (service/api.py) -- the pipeline logic is
not duplicated per-frontend, only this thin adapter differs.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import ghhops_server as hs
from flask import Flask

from facade_copilot.pipeline import run_pipeline, PipelineConfig

app = Flask(__name__)
hops = hs.Hops(app)


@hops.component(
    "/pipeline_run",
    name="FacadeCopilotRun",
    description="Run the topology->densify->smooth->form-find->planarize->metrics pipeline",
    inputs=[
        hs.HopsString("Surface", "S", "Test surface name: 'saddle' or 'dome'"),
        hs.HopsInteger("CoarseNU", "NU", "Coarse grid divisions, U direction"),
        hs.HopsInteger("CoarseNV", "NV", "Coarse grid divisions, V direction"),
        hs.HopsInteger("Subdivisions", "SUB", "Densify subdivision count"),
        hs.HopsInteger("SmoothIters", "SM", "Laplacian smoothing iterations"),
        hs.HopsNumber("FormDensity", "Q", "Uniform force density for form-finding"),
        hs.HopsInteger("MaxIters", "IT", "Planarizer max iterations"),
    ],
    outputs=[
        hs.HopsPoint("Vertices", "V", "Final panelized mesh vertices", access=hs.HopsParamAccess.LIST),
        hs.HopsString("FacesJSON", "F", "Final mesh faces as JSON (quad vertex index groups)"),
        hs.HopsString("MetricsJSON", "M", "Computed metrics (load path, planarity, envelope, skewness) as JSON"),
    ],
)
def pipeline_run(surface, nu, nv, sub, sm, q, max_iters):
    import json
    cfg = PipelineConfig(
        surface_name=surface or "saddle", coarse_nu=nu or 5, coarse_nv=nv or 5,
        densify_subdivisions=sub or 1, smooth_iterations=sm or 5,
        form_density=q or 1.0, planarize_max_iters=max_iters or 300,
    )
    result = run_pipeline(cfg)
    points = [f"{{{x},{y},{z}}}" for x, y, z in result.vertices]  # Rhino Point3d text form
    faces_json = json.dumps(result.faces)
    metrics_json = json.dumps(result.metrics.__dict__)
    return points, faces_json, metrics_json


if __name__ == "__main__":
    app.run(debug=True, port=5000)
