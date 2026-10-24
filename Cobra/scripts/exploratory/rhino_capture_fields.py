# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
import traceback
import Rhino, System
D = "/Users/apple/Desktop/DEV/maxwell/Cobra/runs/exploratory_2026-10-19/"
log = []
try:
    doc = __rhino_doc__
    root = doc.Layers.FindByFullPath("Cobra Fields", -1)
    kids = [L for L in doc.Layers if L.FullPath.startswith("Cobra Fields::")]
    # no isocurves on the roof brep, so the field lines read clearly
    for o in doc.Objects.FindByLayer(doc.Layers[doc.Layers.FindByFullPath("Cobra Fields::00 Roof surface", -1)]):
        a = o.Attributes.Duplicate(); a.WireDensity = -1; doc.Objects.ModifyAttributes(o, a, True)
    sets = {
        "A_principal": ["01", "02", "11 Umbilics (principal-field singularities)"],
        "B_asymptotic": ["03"],
        "C_conjugate_to_u": ["04", "06"],
        "D_iso_uv": ["04", "05"],
        "E_slope_descent_contours": ["07", "08"],
        "F_conjugate_to_descent": ["07", "09"],
        "G_cross_field": ["10", "12"],
        "H_curvature_map": ["00 Curvature", "11 Umbilics (principal-field singularities)"],
    }
    view = doc.Views.ActiveView
    for name, keys in sets.items():
        for L in kids:
            leaf = L.FullPath.split("::", 1)[1]
            on = leaf.startswith("00 Roof") or any(leaf.startswith(k) for k in keys)
            if leaf.startswith("00 Roof") and "00 Curvature" in keys: on = False
            L.IsVisible = on
            if on and "::" in leaf: pass
        # keep the weak umbilic sublayer off
        wi = doc.Layers.FindByFullPath("Cobra Fields::11 Umbilics (principal-field singularities)::weak (near-flat region, may be numerical)", -1)
        if wi >= 0: doc.Layers[wi].IsVisible = False
        for vname, setup in (("top", "top"), ("persp", "persp")):
            vp = view.ActiveViewport
            if setup == "top":
                vp.SetProjection(Rhino.Display.DefinedViewportProjection.Top, "Top", False)
                vp.ZoomExtents()
            else:
                vp.SetProjection(Rhino.Display.DefinedViewportProjection.Perspective, "Perspective", False)
                vp.SetCameraLocations(Rhino.Geometry.Point3d(11, 36, -6), Rhino.Geometry.Point3d(-55, -50, 45))
                vp.ZoomExtents()
            mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
            vp.DisplayMode = mode
            doc.Views.Redraw()
            cap = Rhino.Display.ViewCapture(); cap.Width = 1000; cap.Height = 780; cap.ScaleScreenItems = False
            cap.DrawAxes = False; cap.DrawGrid = False; cap.DrawGridAxes = False; cap.TransparentBackground = False
            bmp = cap.CaptureToBitmap(view)
            bmp.Save(D + "cap_%s_%s.png" % (name, vname), System.Drawing.Imaging.ImageFormat.Png)
            log.append("saved %s %s" % (name, vname))
    # leave the principal set visible for the user
    for L in kids:
        leaf = L.FullPath.split("::", 1)[1]
        L.IsVisible = leaf.startswith("00 Roof") or leaf.startswith("01") or leaf.startswith("02") or leaf.startswith("11 Umbilics (principal-field singularities)")
    wi = doc.Layers.FindByFullPath("Cobra Fields::11 Umbilics (principal-field singularities)::weak (near-flat region, may be numerical)", -1)
    if wi >= 0: doc.Layers[wi].IsVisible = False
    doc.Views.Redraw()
except Exception:
    log.append(traceback.format_exc())
open(D + "capture_log.txt", "w").write("\n".join(log) + "\n")
