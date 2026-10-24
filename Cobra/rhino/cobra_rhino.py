#! python3
# r: numpy==1.26.4
# r: scipy==1.13.1
"""Cobra for the Rhino 8 Script Editor (CPython 3.9): thin RhinoCommon glue.

Every computation, the study cache, the isolated export policy and the bake
description come from `facade_copilot.workflow.frontend` -- the same code
the tests and the Hops adapter use. This file only converts Rhino geometry
to arrays and adds objects to the document.

Commands (each a function, wired to a Script Editor project command):
    CobraAnalyze   select design mesh (+ diagonals, reference mesh) -> score the design
    CobraExplore   the same + the bounded alternative search
    CobraBake      bake candidates of the last study in this document
    CobraOpen      reopen a saved study folder (imports its .3dm, prints its result)

UNVERIFIED IN RHINO: written before numpy/scipy were available in Rhino's
Python on the development machine. See DEPLOYMENT_LOG.md for what has
actually been exercised.

Requirements: the `# r:` lines make the Script Editor install numpy and
scipy from PyPI on first run (a network download; approve before use).
"""
import json
import os
import sys

import Rhino
import scriptcontext as sc
import System

_SRC = os.environ.get("COBRA_SRC") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from facade_copilot.workflow.frontend import bake_plan, run_study  # noqa: E402

UNIT_NAMES = {Rhino.UnitSystem.Millimeters: "mm", Rhino.UnitSystem.Centimeters: "cm",
              Rhino.UnitSystem.Meters: "m", Rhino.UnitSystem.Inches: "in", Rhino.UnitSystem.Feet: "ft"}
_STICKY = "cobra.last_study"


# --- Rhino -> arrays ------------------------------------------------------------

def _mesh_arrays(mesh):
    """Vertices as float64 (Point3d accessor, so double-precision meshes keep
    their precision) and faces as index lists."""
    V = [(p.X, p.Y, p.Z) for p in (mesh.Vertices.Point3dAt(i) for i in range(mesh.Vertices.Count))]
    F = []
    for i in range(mesh.Faces.Count):
        f = mesh.Faces[i]
        F.append([f.A, f.B, f.C] if f.IsTriangle else [f.A, f.B, f.C, f.D])
    return V, F


def _get_mesh(prompt, optional=False):
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt(prompt)
    go.GeometryFilter = Rhino.DocObjects.ObjectType.Mesh
    go.AcceptNothing(optional)
    r = go.Get()
    if r == Rhino.Input.GetResult.Nothing:
        return None
    if r != Rhino.Input.GetResult.Object:
        raise RuntimeError("cancelled")
    return go.Object(0).Mesh()


def _get_lines(prompt):
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt(prompt)
    go.GeometryFilter = Rhino.DocObjects.ObjectType.Curve
    go.AcceptNothing(True)
    if go.GetMultiple(0, 0) != Rhino.Input.GetResult.Object:
        return []
    out = []
    for i in range(go.ObjectCount):
        c = go.Object(i).Curve()
        a, b = c.PointAtStart, c.PointAtEnd
        out.append(((a.X, a.Y, a.Z), (b.X, b.Y, b.Z)))
    return out


def _export_root(doc):
    path = doc.Path
    if not path:
        return os.path.join(os.path.expanduser("~"), "Cobra studies")
    return os.path.splitext(path)[0] + "_cobra"


# --- arrays -> Rhino ------------------------------------------------------------

def _layer(doc, path, color=None):
    idx = doc.Layers.FindByFullPath(path, -1)
    if idx >= 0:
        return idx
    parent = None
    parts = path.split("::")
    for k in range(1, len(parts) + 1):
        sub = "::".join(parts[:k])
        idx = doc.Layers.FindByFullPath(sub, -1)
        if idx < 0:
            lay = Rhino.DocObjects.Layer()
            lay.Name = parts[k - 1]
            if parent is not None:
                lay.ParentLayerId = doc.Layers[parent].Id
            if color is not None and k == len(parts):
                lay.Color = System.Drawing.Color.FromArgb(*color)
            idx = doc.Layers.Add(lay)
        parent = idx
    return parent


def _attrs(doc, layer_path, name="", color=None):
    a = Rhino.DocObjects.ObjectAttributes()
    a.LayerIndex = _layer(doc, layer_path, color)
    a.Name = name
    return a


def _display_mesh(vertices, faces):
    m = Rhino.Geometry.Mesh()
    m.Vertices.UseDoublePrecisionVertices = True
    for x, y, z in vertices:
        m.Vertices.Add(Rhino.Geometry.Point3d(x, y, z))
    for f in faces:
        m.Faces.AddFace(*f)
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def bake(doc, plan):
    n = 0
    for c in plan:
        L = c["layers"]
        for key, faces, color in (("passing", c["faces_passing"], (40, 150, 90)),
                                  ("failing", c["faces_failing"], (210, 60, 50))):
            if faces:
                doc.Objects.AddMesh(_display_mesh(c["vertices"], faces), _attrs(doc, L[key], key, color))
        for o in c["outlines"]:
            pl = Rhino.Geometry.PolylineCurve([Rhino.Geometry.Point3d(*p) for p in o["points"]])
            doc.Objects.AddCurve(pl, _attrs(doc, L["outlines"], o["name"]))
        for a, b, role in c["members"]:
            doc.Objects.AddLine(Rhino.Geometry.Point3d(*a), Rhino.Geometry.Point3d(*b),
                                _attrs(doc, L["diagonals" if role == "diagonal" else "members"], role))
        n += 1
    if not doc.IsHeadless:
        doc.Views.Redraw()
    return n


# --- commands ---------------------------------------------------------------------

def _run(mode, settings=None):
    doc = sc.doc
    mesh = _get_mesh("Design mesh (quads, or triangles split by diagonals)")
    lines = _get_lines("Diagonal lines (Enter for none)")
    ref = _get_mesh("Reference surface mesh (Enter: use the design mesh)", optional=True)
    units = UNIT_NAMES.get(doc.ModelUnitSystem)
    if units is None:
        raise RuntimeError(f"unsupported model unit {doc.ModelUnitSystem}; use mm, cm, m, in or ft")
    V, F = _mesh_arrays(mesh)
    reference = _mesh_arrays(ref) if ref is not None else None
    Rhino.RhinoApp.WriteLine(f"Cobra {mode}: {len(F)} faces, {len(lines)} lines, units {units} ...")
    out = run_study(V, F, lines, reference=reference, units=units, settings=settings, mode=mode,
                    export_root=_export_root(doc), source="Rhino Script Editor")
    res = out["result"]
    s = res.summary()
    Rhino.RhinoApp.WriteLine(f"study {out['study_id']}: {s['outcome_text']}")
    for c in s["candidates"]:
        Rhino.RhinoApp.WriteLine(
            f"  {c['candidate_id']}: {'feasible' if c['feasible'] else 'not feasible: ' + ','.join(c['failures'])}"
            f" | {c['panels_passing']}/{c['panels_total']} panels | planarity {c['planarity_norm_max']:.2e}")
    Rhino.RhinoApp.WriteLine(f"bundle ({out['bundle_action']}): {out['bundle']}")
    sc.sticky[_STICKY] = out
    return out


def CobraAnalyze():
    return _run("analyze")


def CobraExplore():
    return _run("explore")


def CobraBake(candidate_ids=None):
    out = sc.sticky.get(_STICKY)
    if not out:
        raise RuntimeError("no study in this session: run CobraAnalyze or CobraExplore first")
    res = out["result"]
    ids = candidate_ids or [x for x in (res.recommended, res.best_partial, "baseline") if x]
    n = bake(sc.doc, bake_plan(res, out["study_id"], ids))
    Rhino.RhinoApp.WriteLine(f"baked {n} candidate(s) under layer Cobra::{out['study_id']}")


def CobraOpen(folder=None):
    folder = folder or Rhino.UI.Dialogs.ShowSelectFolderDialog(_export_root(sc.doc), "Cobra study folder")
    if not folder:
        return
    with open(os.path.join(folder, "result.json")) as fh:
        s = json.load(fh)
    Rhino.RhinoApp.WriteLine(f"{os.path.basename(folder)}: {s['outcome_text']}")
    f3 = os.path.join(folder, "cobra_demo_import.3dm")
    if os.path.exists(f3):
        Rhino.RhinoApp.RunScript(f'_-Import "{f3}" _Enter', False)


if __name__ == "__main__":
    CobraAnalyze()
