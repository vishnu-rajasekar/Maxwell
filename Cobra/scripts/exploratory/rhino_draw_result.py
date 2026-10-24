# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
"""Add a solved mesh (OBJ, mm) to the Rhino doc, faces coloured by distance to the roof (per-face max of
vertex deviations given in a sidecar JSON). Set RESULT_TAG before exec."""
import json, traceback
import Rhino, System
from Rhino.Geometry import Mesh
D = "/Users/apple/Desktop/DEV/maxwell/Cobra/runs/exploratory_2026-10-19/"
log = []
try:
    doc = __rhino_doc__
    s = 0.001 if doc.ModelUnitSystem == Rhino.UnitSystem.Meters else 1.0
    tag = RESULT_TAG
    dev = json.load(open(D + tag + "_facedev.json"))
    V, F = [], []
    for line in open(D + tag + "_final.obj"):
        p = line.split()
        if not p: continue
        if p[0] == "v": V.append([float(x) * s for x in p[1:4]])
        elif p[0] == "f": F.append([int(x.split("/")[0]) - 1 for x in p[1:]])
    m = Mesh()
    for fi, f in enumerate(F):                      # unwelded so each face gets one colour
        d = dev["face_dev_mm"][fi]
        t = min(d / dev["scale_mm"], 1.0)
        c = System.Drawing.Color.FromArgb(int(40 + 215 * t), int(170 - 120 * t), int(90 - 50 * t))
        base = m.Vertices.Count
        for k in f:
            m.Vertices.Add(*V[k]); m.VertexColors.Add(c)
        m.Faces.AddFace(base, base + 1, base + 2, base + 3)
    m.Normals.ComputeNormals()
    parent = doc.Layers[doc.Layers.FindByFullPath("Cobra Fields", -1)]
    lay = Rhino.DocObjects.Layer(); lay.Name = tag + " (green 0 mm -> red %d mm off roof)" % dev["scale_mm"]
    lay.ParentLayerId = parent.Id; lay.Color = System.Drawing.Color.FromArgb(30, 30, 30)
    idx = doc.Layers.Add(lay)
    a = Rhino.DocObjects.ObjectAttributes(); a.LayerIndex = idx
    doc.Objects.AddMesh(m, a)
    doc.Views.Redraw()
    log.append("ok %d faces" % len(F))
except Exception:
    log.append(traceback.format_exc())
open(D + "draw_result_log.txt", "w").write("\n".join(log) + "\n")
