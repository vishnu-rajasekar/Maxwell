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
Then in Grasshopper: add a "Hops" component and point its URL at
    http://localhost:5000/cobra_compare   (the application demo; see DEMO.md)
or  http://localhost:5000/pipeline_run    (the original analytic-surface pipeline).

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


# ---------------------------------------------------------------------------
# Cobra application demo: supplied-grid comparison (INCREMENT_03_DEMO.md)
# ---------------------------------------------------------------------------
# A thin adapter: geometry arrives in memory from Grasshopper, everything is
# computed by facade_copilot.workflow.run_workflow -- the same call the CLI
# (scripts/run_demo.py) makes -- and results go back as Rhino geometry plus
# the saved bundle.
#
# Studies are cached by a SIGNATURE of every computation input (design mesh,
# diagonals, reference mesh, units, supports, settings) in a bounded,
# thread-safe LRU store, never as one process-wide "last result". So several
# Grasshopper components can share this server without seeing each other's
# results, Select browses without recomputing, and changed inputs can never
# return a stale study. Run=False with no matching study says so.

import json as _json

from facade_copilot.workflow.evaluate import blocking_text
from facade_copilot.workflow.studies import StudyCache, study_signature

import threading as _threading

STUDIES = StudyCache(max_studies=8)
_BUNDLE_LOCK = _threading.Lock()   # simultaneous requests must not write one bundle twice
NOT_COMPUTED = ("No computed study matches these inputs. Set Run = True to run this study first "
                "(geometry, reference mesh, units, supports or settings differ from every cached study).")


def _vf(mesh):
    from facade_copilot.workflow.geometry import _rhino3dm_vertices_faces
    return _rhino3dm_vertices_faces(mesh)


def _line_pairs(lines):
    return [((l.From.X, l.From.Y, l.From.Z), (l.To.X, l.To.Y, l.To.Z)) for l in (lines or [])]


def _single_reference(reference_meshes):
    refs = [m for m in (reference_meshes or []) if m is not None]
    if len(refs) > 1:
        raise ValueError("ReferenceMesh takes at most one mesh")
    return refs[0] if refs else None


def study_key(mesh, diagonals, supports, units, settings, reference_mesh):
    V, F = _vf(mesh)
    ref = _vf(reference_mesh) if reference_mesh is not None else None
    pts = [[p.X, p.Y, p.Z] for p in (supports or [])]
    return study_signature(V, F, [a + b for a, b in _line_pairs(diagonals)], ref,
                           units or "mm", pts, settings)


def _compute(mesh, diagonals, supports, units, settings, reference_mesh):
    from facade_copilot.workflow import apply_overrides, demo_preset, from_rhino3dm_mesh, run_workflow
    design = from_rhino3dm_mesh(mesh, diagonals or [], units=units or "mm",
                                reference_mesh=reference_mesh)
    inputs = apply_overrides(demo_preset(), {"units": units or "mm"}, source="user")
    if settings and settings.strip():
        inputs = apply_overrides(inputs, _json.loads(settings), source="user")
    if supports:
        inputs = apply_overrides(inputs, {"structure.supports.kind": "points",
                                          "structure.supports.points": [[p.X, p.Y, p.Z] for p in supports]},
                                 source="user")
    return {"result": run_workflow(design, inputs)}


def _rhino_mesh(V, F):
    import rhino3dm as r3
    m = r3.Mesh()
    for x in V:
        m.Vertices.Add(float(x[0]), float(x[1]), float(x[2]))
    for f in F:
        m.Faces.AddFace(*map(int, f))
    m.Normals.ComputeNormals()
    return m


@hops.component(
    "/cobra_compare",
    name="CobraCompare",
    nickname="Cobra",
    description=("Compare a supplied quad grid with bounded planarized alternatives on fabrication, "
                 "structure and deviation. Demo preset values are ASSUMED unless overridden."),
    inputs=[
        hs.HopsMesh("Mesh", "M", "Design mesh: quads, or triangles whose diagonals are given in D"),
        hs.HopsLine("Diagonals", "D", "Bracing diagonals; each splits one quad (optional)",
                    access=hs.HopsParamAccess.LIST, optional=True),
        hs.HopsMesh("ReferenceMesh", "R",
                    "Reference surface as a triangle/quad mesh in the same units (optional, at most one). "
                    "Empty: the design mesh itself is the target, and the result records that.",
                    access=hs.HopsParamAccess.LIST, optional=True),
        hs.HopsPoint("Supports", "S", "Structural support points (optional; default: all boundary vertices, pinned)",
                     access=hs.HopsParamAccess.LIST, optional=True),
        hs.HopsString("Units", "U", "Model length unit: mm, cm, m, in or ft"),
        hs.HopsString("Settings", "J", "JSON overrides of the demo preset, e.g. {\"fabrication\": {\"max_flatness_mm\": 15}} (optional)",
                      optional=True),
        hs.HopsString("OutDir", "O", "Export root (optional; empty = no bundle). Each study is saved in its own study_<id> subfolder", optional=True),
        hs.HopsInteger("Select", "I", "Index of the candidate to return in detail (browsing never recomputes)"),
        hs.HopsBoolean("Run", "R", "True: compute this study if it is not cached. False: only browse a cached study"),
    ],
    outputs=[
        hs.HopsString("Ids", "Id", "Candidate ids, in order", access=hs.HopsParamAccess.LIST),
        hs.HopsString("Status", "St", "Per candidate: feasibility and failed gates", access=hs.HopsParamAccess.LIST),
        hs.HopsMesh("Candidates", "C", "Candidate meshes, in order", access=hs.HopsParamAccess.LIST),
        hs.HopsMesh("Passing", "P", "Selected candidate: panels passing every fabrication limit"),
        hs.HopsMesh("Failing", "F", "Selected candidate: panels failing at least one limit"),
        # curves, not HopsLine: rhino3dm.Line cannot be serialized (no Encode),
        # so a Line output would fail outside Rhino.Inside; LineCurve encodes
        hs.HopsCurve("Members", "Mb", "Selected candidate: structural members (line curves)",
                     access=hs.HopsParamAccess.LIST),
        hs.HopsString("Report", "Rp", "Outcome, assumptions, study id and the selected candidate's metrics (JSON)"),
        hs.HopsString("Bundle", "B", "Path of this study's validated bundle folder"),
    ],
)
def cobra_compare(mesh, diagonals, reference_meshes, supports, units, settings, out_dir, select, run):
    import rhino3dm as r3
    reference_mesh = _single_reference(reference_meshes)
    key = study_key(mesh, diagonals, supports, units, settings, reference_mesh)
    if run:
        study = STUDIES.get_or_compute(
            key, lambda: _compute(mesh, diagonals, supports, units, settings, reference_mesh))
    else:
        study = STUDIES.get(key)
    empty = r3.Mesh()
    if study is None:
        report = _json.dumps(dict(status="not_computed", study_id=key[:16], message=NOT_COMPUTED))
        return [], [NOT_COMPUTED], [], empty, empty, [], report, ""

    result = study["result"]
    bundle, bundle_action = "", "none"
    if out_dir and out_dir.strip():
        # output-only: never recomputes. Each study exports to its own
        # study_<id> folder under OutDir with an identity manifest, re-validated
        # on every request (workflow.export.export_study), so studies sharing an
        # OutDir cannot return each other's -- or deleted/changed -- bundles.
        from facade_copilot.workflow.export import export_study
        with _BUNDLE_LOCK:
            path, bundle_action = export_study(result, out_dir.strip(), key)
        bundle = str(path)
    cands = result.candidates
    i = int(select or 0) % len(cands)
    c = cands[i]
    F = result.design.F
    ok = c.fabrication["passed"]
    passing = _rhino_mesh(c.V_model, F[ok]) if ok.any() else empty
    failing = _rhino_mesh(c.V_model, F[~ok]) if (~ok).any() else empty
    members = [r3.LineCurve(r3.Point3d(*map(float, c.V_model[a])), r3.Point3d(*map(float, c.V_model[b])))
               for a, b in c.members]
    status = []
    for k in cands:
        tag = ("RECOMMENDED" if k.candidate_id == result.recommended else
               "feasible" if k.feasible else "not feasible: " + blocking_text(k.gates))
        status.append(f"{k.candidate_id}: {tag} | {k.fabrication['n_pass']}/{k.fabrication['n_panels']} panels")
    summary = result.summary()
    report = _json.dumps(dict(status="computed", study_id=key[:16], outcome=summary["outcome_text"],
                              notes=summary["notes"], reference_surface=summary["reference_surface"],
                              bundle=bundle, bundle_action=bundle_action,
                              assumed_inputs=result.inputs.to_dict()["assumed_fields"],
                              selected=next(x for x in summary["candidates"] if x["candidate_id"] == c.candidate_id)),
                         default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    return ([k.candidate_id for k in cands], status,
            [_rhino_mesh(k.V_model, F) for k in cands], passing, failing, members, report, bundle)


if __name__ == "__main__":
    app.run(debug=False, port=5000)
