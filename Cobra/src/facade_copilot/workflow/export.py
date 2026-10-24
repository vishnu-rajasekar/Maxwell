"""Result bundle: what a website, a Rhino session or a reviewer reads.

    inputs.json             every input with its source (assumed / user / file)
    result.json             outcome, recommendation, per-candidate summaries
    candidates/<id>/
        panels.csv          stable panel IDs, measures, pass/fail, reasons
        members.csv         stable member IDs, connectivity, role, length, axial
        outlines.json       PROJECTED flat outlines with projection error
        mesh.obj            candidate geometry (model units, lossless decimal)
        planarity.csv       independent planarity metric per panel (abs mm, normalized)
    viewer.html             offline viewer, baseline vs candidates
    cobra_demo_import.3dm   layers for Rhino's Import command

Panel IDs are P0001.. in the supplied face order and member IDs M0001.. in
member order; both are shared by every candidate, so the same physical
panel or member can be followed across alternatives.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

from .evaluate import best_fit_plane, blocking_text
from .run import WorkflowResult

OUTLINE_LABEL = ("PROJECTED onto each panel's best-fit plane. Not fabrication-ready: "
                 "it ignores thickness, joints, tolerances and cold-bend deformation, "
                 "and a panel's projection_error_mm is the distance its corners were moved.")


def panel_id(i: int) -> str:
    return f"P{i + 1:04d}"


def member_id(i: int) -> str:
    return f"M{i + 1:04d}"


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def projected_outlines(V_model: np.ndarray, F: np.ndarray, scale_to_m: float) -> list:
    """Each panel's corners projected onto its best-fit plane, in local 2D
    coordinates (mm) with the plane frame in model units."""
    V_m = V_model * scale_to_m
    p = V_m[F]
    c, u, v, n = best_fit_plane(p)
    out = []
    for i in range(len(F)):
        d = p[i] - c[i]
        out.append(dict(panel_id=panel_id(i),
                        outline_mm=[[float(x @ u[i]) * 1000.0, float(x @ v[i]) * 1000.0] for x in d],
                        projection_error_mm=float(np.abs(d @ n[i]).max() * 1000.0),
                        plane_origin=(c[i] / scale_to_m).tolist(), plane_x=u[i].tolist(),
                        plane_y=v[i].tolist(), plane_normal=n[i].tolist()))
    return out


def _write_panels(path, cand, F):
    fab, geo = cand.fabrication, cand.geometry
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["panel_id", "v0", "v1", "v2", "v3", "passes", "failure_reasons", "geometry_valid",
                    "rms_mm", "max_distance_mm", "corner_warp_mm", "diagonal_mm", "aspect",
                    "min_edge_mm", "max_edge_mm", "flatness_value", "flatness_limit"])
        for i, f in enumerate(F):
            w.writerow([panel_id(i), *map(int, f), bool(fab["passed"][i]),
                        ";".join(fab["reasons"][i]), bool(geo["valid"][i]),
                        f"{fab['rms_mm'][i]:.4f}", f"{fab['max_distance_mm'][i]:.4f}",
                        f"{fab['corner_warp_mm'][i]:.4f}", f"{fab['diagonal_mm'][i]:.2f}",
                        f"{fab['aspect'][i]:.4f}", f"{fab['min_edge_mm'][i]:.2f}",
                        f"{fab['max_edge_mm'][i]:.2f}", f"{fab['flatness_value'][i]:.4f}",
                        f"{fab['flatness_limit'][i]:.4f}"])


def _write_members(path, cand, scale_to_m):
    V = cand.V_model * scale_to_m
    axial = cand.structure.get("axial_kN")
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["member_id", "node_a", "node_b", "role", "length_mm", "axial_kN"])
        for i, ((a, b), role) in enumerate(zip(cand.members, cand.member_roles)):
            length = float(np.linalg.norm(V[a] - V[b])) * 1000.0
            w.writerow([member_id(i), int(a), int(b), role, f"{length:.2f}",
                        "" if axial is None else f"{float(axial[i]):.4f}"])


def _write_planarity(path, cand, F):
    """Independent planarity metric per panel (EXPLORE_CONTRACT.md §1):
    absolute residual in mm and normalized by the longer diagonal."""
    pr = cand.planarity(F)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["panel_id", "abs_residual_mm", "normalized_residual", "local_scale_mm"])
        for i in range(len(F)):
            w.writerow([panel_id(i), repr(float(cand.fabrication["max_distance_mm"][i])),
                        repr(float(pr["norm"][i])), repr(float(cand.fabrication["diagonal_mm"][i]))])


def _write_obj(path, V, F, comment):
    with open(path, "w") as fh:
        fh.write(f"# {comment}\n")
        for x in V:
            fh.write(f"v {float(x[0])!r} {float(x[1])!r} {float(x[2])!r}\n")   # shortest exact repr: lossless
        for f in F:
            fh.write("f " + " ".join(str(int(i) + 1) for i in f) + "\n")


def _status_label(result: WorkflowResult, c) -> str:
    if c.candidate_id == result.recommended:
        return "RECOMMENDED"
    if c.feasible:
        return "feasible"
    if c.candidate_id == result.best_partial:
        return f"best partial (not feasible: {blocking_text(c.gates)})"
    return "not feasible: " + blocking_text(c.gates)


def _viewer_payload(result: WorkflowResult):
    F = result.design.F
    out = []
    for c in result.candidates:
        st = c.structure
        rows = [["status", _status_label(result, c)],
                ["panels passing", f"{c.fabrication['n_pass']} / {c.fabrication['n_panels']}"],
                ["geometry-invalid panels", str(c.geometry["n_invalid"])],
                ["RMS flatness mean / max", f"{c.fabrication['rms_mm'].mean():.2f} / {c.fabrication['rms_mm'].max():.2f} mm"],
                ["surface deviation p95 / max", f"{c.deviation['surface_mm_p95']:.1f} / {c.deviation['surface_mm_max']:.1f} mm"],
                ["boundary off outline max", f"{c.deviation['boundary_off_outline_mm_max']:.1f} mm"],
                ["bracing", c.bracing + f" ({st['n_members']} members)"],
                ["structural solve", st["status"]],
                ["max deflection", "-" if st.get("max_deflection_mm") is None else f"{st['max_deflection_mm']:.1f} mm"],
                ["steel mass", f"{st['mass_kg'] / 1000:.1f} t"],
                ["truss mechanisms (pin-jointed idealisation)", str(st.get("truss_mechanisms"))],
                ["boundary mode", str(c.boundary_mode or "-")],
                ["retention", c.retention.get("policy", "-")]]
        out.append(_Viewable(c.candidate_id, c.angle_deg, c.edge_target_weight or 0.0,
                             c.V_model, F, {}, c.candidate_id == result.recommended,
                             rows, _status_label(result, c),
                             [not bool(x) for x in c.fabrication["passed"]]))
    return out


class _Viewable:
    """Duck-types PatternCandidate for pattern_visualize.write_interactive_html."""

    def __init__(self, cid, angle, weight, V, F, metrics, pareto, rows, status, panel_fail):
        self.candidate_id, self.angle_deg, self.edge_target_weight = cid, angle, weight
        self.vertices, self.faces, self.metrics, self.pareto = V, F, metrics, pareto
        self.rows, self.status, self.panel_fail = rows, status, panel_fail

    def json_dict(self, include_geometry=True):
        d = dict(candidate_id=self.candidate_id, angle_deg=self.angle_deg,
                 edge_target_weight=self.edge_target_weight, pareto=self.pareto, metrics={},
                 display=self.rows, status=self.status, panel_fail=self.panel_fail)
        if include_geometry:
            d.update(vertices=np.asarray(self.vertices, float).tolist(),
                     faces=np.asarray(self.faces, int).tolist())
        return d


def bake_3dm(result: WorkflowResult, path, scale_to_m: float) -> None:
    import rhino3dm as r3
    model = r3.File3dm()
    unit_map = {"mm": r3.UnitSystem.Millimeters, "cm": r3.UnitSystem.Centimeters,
                "m": r3.UnitSystem.Meters, "in": r3.UnitSystem.Inches, "ft": r3.UnitSystem.Feet}
    model.Settings.ModelUnitSystem = unit_map.get(result.inputs.units.lower(), r3.UnitSystem.Millimeters)

    def layer(name, parent=None, color=(80, 80, 80, 255), visible=True):
        lay = r3.Layer(); lay.Name = name; lay.Color = color; lay.Visible = visible
        if parent is not None:
            lay.ParentLayerId = model.Layers[parent].Id
        return model.Layers.Add(lay)

    def mesh(V, faces):
        m = r3.Mesh()
        for x in V:
            m.Vertices.Add(float(x[0]), float(x[1]), float(x[2]))
        for f in faces:
            m.Faces.AddFace(*map(int, f))
        m.Normals.ComputeNormals(); m.Compact()
        return m

    def attr(li, name=""):
        a = r3.ObjectAttributes(); a.LayerIndex = li; a.Name = name
        return a

    root = layer("Cobra Demo")
    F = result.design.F
    for c in result.candidates:
        label = f"{c.candidate_id} | {_status_label(result, c)} | {c.fabrication['n_pass']}/{c.fabrication['n_panels']} panels"
        # never truncated: the name is the only place the .3dm says why a candidate is not feasible
        top = layer(label, root, visible=(c.candidate_id in (result.recommended, result.best_partial, "baseline")))
        ok = c.fabrication["passed"]
        if ok.any():
            model.Objects.AddMesh(mesh(c.V_model, F[ok]), attr(layer("Panels passing", top, (40, 150, 90, 255)), "passing"))
        if (~ok).any():
            li = layer("Panels failing", top, (210, 60, 50, 255))
            for i in np.flatnonzero(~ok):
                model.Objects.AddMesh(mesh(c.V_model, F[[i]]),
                                      attr(li, f"{panel_id(i)}: {';'.join(c.fabrication['reasons'][i])}"))
        lm = layer("Members", top, (30, 30, 30, 255))
        ld = layer("Diagonals", top, (90, 90, 200, 255))
        for i, ((a, b), role) in enumerate(zip(c.members, c.member_roles)):
            pa, pb = c.V_model[a], c.V_model[b]
            model.Objects.AddLine(r3.Point3d(*map(float, pa)), r3.Point3d(*map(float, pb)),
                                  attr(ld if role == "diagonal" else lm, member_id(i)))
    model.Write(str(path), 8)


def write_bundle(result: WorkflowResult, out_dir, bake: bool = True, viewer: bool = True) -> Path:
    from .inputs import unit_scale_to_m
    out = Path(out_dir)
    (out / "candidates").mkdir(parents=True, exist_ok=True)
    scale = unit_scale_to_m(result.inputs.units)
    (out / "inputs.json").write_text(json.dumps(_clean(dict(
        inputs=result.inputs.to_dict(), design_source=result.design.source,
        design_recovery=result.design.recovery, design_units=result.design.units)), indent=2) + "\n")
    summary = result.summary()
    summary["schema"] = "cobra.demo.result/1"
    summary["outline_label"] = OUTLINE_LABEL
    (out / "result.json").write_text(json.dumps(_clean(summary), indent=2) + "\n")
    F = result.design.F
    for c in result.candidates:
        d = out / "candidates" / c.candidate_id
        d.mkdir(parents=True, exist_ok=True)
        _write_panels(d / "panels.csv", c, F)
        _write_members(d / "members.csv", c, scale)
        (d / "outlines.json").write_text(json.dumps(_clean(dict(
            label=OUTLINE_LABEL, units_outline="mm", units_plane=result.inputs.units,
            panels=projected_outlines(c.V_model, F, scale))), indent=1) + "\n")
        _write_obj(d / "mesh.obj", c.V_model, F, f"Cobra demo {c.candidate_id} ({result.inputs.units})")
        _write_planarity(d / "planarity.csv", c, F)
    if viewer:
        from ..pattern_visualize import write_interactive_html
        write_interactive_html(_viewer_payload(result), out / "viewer.html")
    if bake:
        try:
            import rhino3dm  # noqa: F401
        except ImportError:
            # inside Rhino there is no rhino3dm; the frontend bakes into the
            # open document instead, and the bundle says so
            (out / "NO_3DM.txt").write_text("cobra_demo_import.3dm not written: rhino3dm is not available in "
                                            "this Python (inside Rhino, results are baked into the document).\n")
        else:
            bake_3dm(result, out / "cobra_demo_import.3dm", scale)
    return out


# ---------------------------------------------------------------------------
# Export policy for interactive frontends (Hops now, the Script Editor tool
# next). A frontend that browses cached studies must never hand back a folder
# that holds another study's files, or files changed or deleted since export:
#
#   <export root>/study_<first 16 hex of the signature>/
#       cobra_study.json      identity manifest: full signature + SHA-256 of
#                             every file in the bundle
#       ... the bundle (write_bundle) ...
#
# * Each study writes only its own folder, so studies sharing one export root
#   cannot overwrite each other.
# * Every request re-validates the folder against the manifest; a missing,
#   foreign or changed bundle is regenerated from the cached study, never
#   returned as is.
# * Nothing is deleted: an invalid folder is renamed aside
#   (`study_<id>.invalid-<n>`) before the fresh bundle is moved in, and the new
#   bundle is first written to a temporary sibling and then renamed, so a
#   half-written bundle is never visible under the study's name.
# ---------------------------------------------------------------------------

MANIFEST = "cobra_study.json"
MANIFEST_SCHEMA = "cobra.study_manifest/1"


def _sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def study_dir(root, signature: str) -> Path:
    return Path(root) / f"study_{signature[:16]}"


def write_manifest(out: Path, signature: str) -> dict:
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != MANIFEST)
    manifest = dict(schema=MANIFEST_SCHEMA, study_signature=signature,
                    files={p.relative_to(out).as_posix(): _sha256(p) for p in files})
    (out / MANIFEST).write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def validate_bundle(out, signature: str) -> tuple:
    """(ok, reason): the folder holds exactly this study's unchanged bundle."""
    out = Path(out)
    m = out / MANIFEST
    if not out.is_dir():
        return False, "missing"
    if not m.is_file():
        return False, "no manifest"
    try:
        manifest = json.loads(m.read_text())
    except (OSError, ValueError):
        return False, "unreadable manifest"
    if manifest.get("schema") != MANIFEST_SCHEMA:
        return False, "unknown manifest schema"
    if manifest.get("study_signature") != signature:
        return False, "belongs to another study"
    files = manifest.get("files") or {}
    if not files:
        return False, "empty manifest"
    for rel, digest in files.items():
        p = out / rel
        if not p.is_file():
            return False, f"missing file {rel}"
        if _sha256(p) != digest:
            return False, f"changed file {rel}"
    return True, "ok"


def export_study(result: WorkflowResult, root, signature: str, bake: bool = True,
                 viewer: bool = True) -> tuple:
    """Return (path, action) for this study's validated bundle under `root`.
    action is "reused", "written" or "regenerated (<reason>)". Callers that
    serve concurrent requests must serialise calls for one root."""
    import os
    import shutil
    import tempfile
    root = Path(root)
    dest = study_dir(root, signature)
    ok, reason = validate_bundle(dest, signature)
    if ok:
        return dest, "reused"
    root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{dest.name}.tmp-", dir=root))
    try:
        write_bundle(result, tmp, bake=bake, viewer=viewer)
        write_manifest(tmp, signature)
        action = "written"
        if dest.exists():
            n = 1
            while (aside := dest.with_name(f"{dest.name}.invalid-{n}")).exists():
                n += 1
            os.replace(dest, aside)
            action = f"regenerated ({reason}; previous folder kept as {aside.name})"
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    return dest, action
