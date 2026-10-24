#! python3
"""Scripted verification INSIDE Rhino 8 (run with `rhinocode script`).

Exercises: Rhino's CPython + numpy/scipy, RhinoCommon -> array conversion
(rhino/cobra_rhino.py), Analyze and Explore through the shared frontend,
baking into the open document, saving, reopening, and the planarity
precision of what was reopened. It does NOT exercise interactive object
selection or the Script Editor plugin install; those are reported
separately. Writes a JSON report next to the output .3dm.
"""
import json
import os
import sys
import time
import traceback

COBRA = "/Users/apple/Desktop/DEV/maxwell/Cobra"
SITE = os.path.expanduser("~/.rhinocode/py39-rh8/site-envs/default-3d8rzk_6")
OUT = os.environ.get("COBRA_VERIFY_OUT", os.path.join(COBRA, "runs", "rhino_verify"))
for p in (SITE, os.path.join(COBRA, "src"), os.path.join(COBRA, "rhino")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.makedirs(OUT, exist_ok=True)
# Rhino keeps one Python process: purge cached modules so this run uses the
# code on disk, and use a fresh study cache so timings are real computations
for m in [m for m in sys.modules if m.startswith("facade_copilot") or m == "cobra_rhino"]:
    del sys.modules[m]
report = dict(steps={}, started=time.strftime("%Y-%m-%d %H:%M:%S"))


def step(name, fn):
    t = time.perf_counter()
    try:
        report["steps"][name] = dict(ok=True, result=fn(), seconds=round(time.perf_counter() - t, 2))
    except Exception as exc:  # recorded, not hidden
        report["steps"][name] = dict(ok=False, error=repr(exc), trace=traceback.format_exc()[-1500:])
        raise


try:
    import Rhino
    import scriptcontext as sc
    import numpy as np
    import scipy
    report["runtime"] = dict(rhino=str(Rhino.RhinoApp.Version), python=sys.version.split()[0],
                             numpy=np.__version__, scipy=scipy.__version__)
    import cobra_rhino as cr
    from facade_copilot.planarity import planarity_residuals
    from facade_copilot.workflow.frontend import bake_plan, run_study
    from facade_copilot.workflow.studies import StudyCache
    CACHE = StudyCache(4)

    REF = os.path.join(COBRA, "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm")
    L = "EOC::vr::2.5m x 2.5m Arch mesh::"
    ctx = {}

    def read_input():
        f3 = Rhino.FileIO.File3dm.Read(REF)
        paths = {lay.Index: lay.FullPath for lay in f3.AllLayers}
        mesh = next(o.Geometry for o in f3.Objects if isinstance(o.Geometry, Rhino.Geometry.Mesh)
                    and paths[o.Attributes.LayerIndex] == L + "Mesh")
        lines = [((o.Geometry.PointAtStart.X, o.Geometry.PointAtStart.Y, o.Geometry.PointAtStart.Z),
                  (o.Geometry.PointAtEnd.X, o.Geometry.PointAtEnd.Y, o.Geometry.PointAtEnd.Z))
                 for o in f3.Objects if paths[o.Attributes.LayerIndex] == L + "Diagonals"]
        ctx["V"], ctx["F"] = cr._mesh_arrays(mesh)
        ctx["lines"] = lines
        return dict(vertices=len(ctx["V"]), faces=len(ctx["F"]), diagonals=len(lines),
                    units=str(f3.Settings.ModelUnitSystem))
    step("read_input_via_RhinoCommon", read_input)

    root = os.path.join(OUT, "studies")

    def analyze():
        out = run_study(ctx["V"], ctx["F"], ctx["lines"], units="mm", mode="analyze", export_root=root,
                        source="Rhino (verify_in_rhino)", cache=CACHE)
        ctx["analyze"] = out
        s = out["result"].summary()
        return dict(study_id=out["study_id"], bundle=out["bundle"], bundle_action=out["bundle_action"],
                    outcome=s["outcome_text"],
                    candidates=[(c["candidate_id"], c["panels_passing"], c["max_deflection_mm"]) for c in s["candidates"]])
    step("analyze", analyze)

    def explore():
        out = run_study(ctx["V"], ctx["F"], ctx["lines"], units="mm", mode="explore", export_root=root,
                        source="Rhino (verify_in_rhino)", cache=CACHE)
        ctx["explore"] = out
        s = out["result"].summary()
        return dict(study_id=out["study_id"], bundle_action=out["bundle_action"], outcome=s["outcome_text"],
                    candidates=[(c["candidate_id"], c["feasible"], c["panels_passing"], c["planarity_norm_max"])
                                for c in s["candidates"]])
    step("explore", explore)

    def browse():
        out = run_study(ctx["V"], ctx["F"], ctx["lines"], units="mm", mode="explore", export_root=root,
                        compute=False, cache=CACHE)
        return dict(status=out["status"], same_study=out["study_id"] == ctx["explore"]["study_id"],
                    bundle_action=out["bundle_action"])
    step("browse_cached_explore", browse)

    def bake_and_save():
        # a headless document: verification never touches the user's open model
        doc = Rhino.RhinoDoc.CreateHeadless(None)
        doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
        res = ctx["explore"]["result"]
        plan = bake_plan(res, ctx["explore"]["study_id"], ["baseline", "a+0_fixed_w1"])
        ctx["plan"] = plan
        n = cr.bake(doc, plan)
        path = os.path.join(OUT, "baked.3dm")
        opts = Rhino.FileIO.FileWriteOptions()
        ok = doc.WriteFile(path, opts)
        ctx["path"] = path
        nobj = doc.Objects.Count
        doc.Dispose()
        return dict(candidates_baked=n, saved=bool(ok), path=path, objects=nobj, document="headless")
    step("bake_and_save", bake_and_save)

    def reopen_and_check():
        f3 = Rhino.FileIO.File3dm.Read(ctx["path"])
        paths = {lay.Index: lay.FullPath for lay in f3.AllLayers}
        out = {}
        for c in ctx["plan"]:
            want = {o["name"]: o["points"] for o in c["outlines"]}
            got = {}
            meshes = []
            for o in f3.Objects:
                lp = paths[o.Attributes.LayerIndex]
                if lp == c["layers"]["outlines"]:
                    pl = o.Geometry.ToPolyline() if hasattr(o.Geometry, "ToPolyline") else None
                    ok, poly = o.Geometry.TryGetPolyline()
                    got[o.Attributes.Name] = [[p.X, p.Y, p.Z] for p in poly]
                elif lp in (c["layers"]["passing"], c["layers"]["failing"]):
                    meshes.append(o.Geometry)
            exact = all(np.array_equal(np.array(got[k]), np.array(v)) for k, v in want.items() if k in got)
            P = np.array([got[k][:4] for k in sorted(got)]).reshape(-1, 3)
            norm_reloaded = planarity_residuals(P, np.arange(len(P)).reshape(-1, 4))["norm_max"]
            mesh_dbl = [m.Vertices.UseDoublePrecisionVertices for m in meshes]
            Vm = np.array([[m.Vertices.Point3dAt(i).X, m.Vertices.Point3dAt(i).Y, m.Vertices.Point3dAt(i).Z]
                           for m in meshes for i in range(m.Vertices.Count)]) if meshes else np.zeros((0, 3))
            Vref = np.array(c["vertices"])
            # each display mesh holds the full vertex list (unused vertices compacted away); compare by nearest match
            from scipy.spatial import cKDTree
            mesh_err = float(cKDTree(Vref).query(Vm)[0].max()) if len(Vm) else None
            out[c["candidate_id"]] = dict(outlines_found=len(got), outlines_expected=len(want),
                                          outline_coordinates_exact=bool(exact and len(got) == len(want)),
                                          planarity_norm_max_original=c["planarity_norm_max"],
                                          planarity_norm_max_reloaded=float(norm_reloaded),
                                          display_mesh_double_precision=mesh_dbl,
                                          display_mesh_max_coord_error=mesh_err)
        return out
    step("reopen_and_check_precision", reopen_and_check)
    report["passed"] = all(s["ok"] for s in report["steps"].values())
except Exception:
    report["passed"] = False
    report.setdefault("fatal", traceback.format_exc()[-2000:])
finally:
    with open(os.path.join(OUT, "verify_report.json"), "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print("COBRA VERIFY", "PASS" if report.get("passed") else "FAIL", os.path.join(OUT, "verify_report.json"))
