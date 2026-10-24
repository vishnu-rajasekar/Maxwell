# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
import json, traceback
import Rhino, System
from Rhino.Geometry import Point3d, Polyline, Mesh, Transform
D = "/Users/apple/Desktop/DEV/maxwell/Cobra/runs/exploratory_2026-10-19/"
log = []
try:
    doc = __rhino_doc__
    s = 0.001 if doc.ModelUnitSystem == Rhino.UnitSystem.Meters else 1.0
    data = json.load(open(D + "fields_roof.json"))
    cmap = json.load(open(D + "curvature_map.json"))
    COL = {"01": (220, 40, 40), "02": (30, 90, 220), "03": (20, 150, 60), "04": (120, 120, 120), "05": (120, 120, 120),
           "06": (240, 140, 0), "07": (0, 170, 200), "08": (150, 60, 180), "09": (0, 120, 140), "10": (210, 0, 160)}

    def layer(path, rgb=(0, 0, 0), visible=True):
        idx = doc.Layers.FindByFullPath(path, -1)
        if idx >= 0:
            return idx
        parent = None
        if "::" in path:
            parent = doc.Layers[layer(path.rsplit("::", 1)[0])]
        L = Rhino.DocObjects.Layer()
        L.Name = path.rsplit("::", 1)[-1]
        L.Color = System.Drawing.Color.FromArgb(*rgb)
        if parent is not None:
            L.ParentLayerId = parent.Id
        i = doc.Layers.Add(L)
        doc.Layers[i].IsVisible = visible
        return i

    def attrs(li):
        a = Rhino.DocObjects.ObjectAttributes(); a.LayerIndex = li; return a

    root = "Cobra Fields"
    # surface (exact brep, scaled to doc units)
    f3 = Rhino.FileIO.File3dm.Read("/Users/apple/Desktop/DEV/maxwell/Cobra/tests/rhino/BaseSrf.3dm")
    brep = None
    for o in f3.Objects:
        brep = o.Geometry.Duplicate(); break
    brep.Transform(Transform.Scale(Point3d.Origin, s))
    doc.Objects.AddBrep(brep, attrs(layer(root + "::00 Roof surface", (200, 200, 200))))
    # curvature colour map
    m = Mesh()
    for p in cmap["V"]: m.Vertices.Add(p[0] * s, p[1] * s, p[2] * s)
    for f in cmap["F"]: m.Faces.AddFace(*f)
    for c in cmap["C"]: m.VertexColors.Add(System.Drawing.Color.FromArgb(*c))
    m.Normals.ComputeNormals()
    doc.Objects.AddMesh(m, attrs(layer(root + "::00 Curvature map (blue saddle, red dome, white flat)", (40, 110, 230), visible=False)))
    n_obj = 0
    for name, lines in data["fields"].items():
        li = layer(root + "::" + name, COL[name[:2]], visible=name[:2] in ("01", "02"))
        for L in lines:
            pl = Polyline([Point3d(p[0] * s, p[1] * s, p[2] * s) for p in L])
            if pl.Count > 1:
                doc.Objects.AddPolyline(pl, attrs(li)); n_obj += 1
    # singularities
    li_s = layer(root + "::11 Umbilics (principal-field singularities)", (0, 0, 0))
    li_w = layer(root + "::11 Umbilics (principal-field singularities)::weak (near-flat region, may be numerical)", (150, 150, 150), visible=False)
    li_c = layer(root + "::12 Cross-field singularities", (210, 0, 160), visible=False)
    def dot(P, txt, li):
        d = Rhino.Geometry.TextDot(txt, Point3d(P[0] * s, P[1] * s, P[2] * s)); d.FontHeight = 12
        doc.Objects.AddTextDot(d, attrs(li))
    nstrong = 0
    for u in data["umbilics"]:
        strong = u["anisotropy"] >= 0.01
        nstrong += strong
        dot(u["P"], ("+" if u["index"] > 0 else "-") + "1/2", li_s if strong else li_w)
    for c in data["cross_singularities"]:
        dot(c["P"], ("+" if c["index"] > 0 else "-") + "1/4", li_c)
    doc.Views.ActiveView.ActiveViewport.ZoomExtents()
    doc.Views.Redraw()
    log.append("ok: %d polylines, %d umbilics (%d strong), %d cross singularities, scale %s" % (
        n_obj, len(data["umbilics"]), nstrong, len(data["cross_singularities"]), s))
except Exception:
    log.append(traceback.format_exc())
open(D + "draw_log.txt", "w").write("\n".join(log) + "\n")
