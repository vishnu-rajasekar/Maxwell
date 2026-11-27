#! python3
"""Can I keep this quad grid? Rhino 8 (macOS) Script Editor front end to scripts/cobra_assess.py (Increment 16).

The script does no geometry of its own and never imports Cobra. It
  1. (optional, for the held-out demo) loads a frozen case bit for bit: CobraLoadFrozen copies the frozen
     surface into the document and builds the selectable quad mesh from the frozen OBJ with double-precision
     vertices, then reads the mesh back by its id and checks every vertex's bits and the face order;
  2. CobraAssess: the designer selects one surface and one quad mesh and states the limits; the script writes the
     surface alone to a .3dm in the document's units and the mesh's double-precision vertices to an OBJ in Rhino's
     face order (a mesh with triangles or n-gons is refused, never converted), and runs the command with the
     interpreter named in COBRA_PYTHON (default: the facade-copilot environment);
  3. imports result.obj as one double-precision mesh plus the display layers of result.3dm, reads that same object
     back by its id, writes it as imported.obj and compares it with result.obj (faces, every vertex's bits) and
     its fixed vertices with the exported input; the display error must be within 1e-6 h. The comparison is
     written to live_check.json in the run folder.

The file reading, writing and comparing below are plain Python (no NumPy, no Rhino), tested outside Rhino in
tests/test_increment16_rhino.py. The functions that touch RhinoCommon import it when called.
"""
import json
import math
import os
import struct
import subprocess
import sys
import time

DEFAULT_PYTHON = "/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python"
COMMAND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "cobra_assess.py")
DISPLAY_TOL_RATIO = 1e-6


class RecordProblem(ValueError):
    pass


# --- plain functions (tested outside Rhino) ---------------------------------------------------------

def bits(x):
    return struct.pack("<d", float(x))


def write_obj(path, vertices, faces, units, title="grid exported from Rhino"):
    """The exact grid record: every coordinate with %.17g, faces 1-based, quads only."""
    for f in faces:
        if len(f) != 4 or len(set(f)) != 4:
            raise RecordProblem("the mesh has a face that is not a quad with four distinct corners; it is refused, "
                                "not converted")
    with open(path, "w") as fh:
        fh.write("# %s\n# units: %s; coordinates printed with %%.17g\n" % (title, units))
        for p in vertices:
            fh.write("v " + " ".join(format(float(c), ".17g") for c in p) + "\n")
        for f in faces:
            fh.write("f " + " ".join(str(int(k) + 1) for k in f) + "\n")


def read_obj(path):
    """Strict reader: only 'v x y z', 'f a b c d', comments and blank lines."""
    V, F = [], []
    with open(path) as fh:
        for n, line in enumerate(fh, 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            t = s.split()
            if t[0] == "v" and len(t) == 4:
                xyz = [float(c) for c in t[1:]]
                if not all(math.isfinite(c) for c in xyz):
                    raise RecordProblem("%s:%d: a coordinate is not finite" % (path, n))
                V.append(xyz)
            elif t[0] == "f" and len(t) == 5 and all(c.isdigit() for c in t[1:]):
                F.append([int(c) - 1 for c in t[1:]])
            else:
                raise RecordProblem("%s:%d: not a plain vertex or four-corner face line" % (path, n))
    if any(i < 0 or i >= len(V) for f in F for i in f):
        raise RecordProblem("%s: a face index is out of range" % path)
    return V, F


def same_record(V1, F1, V2, F2, ids=None):
    """(faces equal, every listed vertex's bits equal, the list of vertices that differ)."""
    faces = [list(f) for f in F1] == [list(f) for f in F2]
    ids = range(len(V1)) if ids is None else ids
    if len(V1) != len(V2):
        return faces, False, list(ids)
    differ = [i for i in ids if any(bits(a) != bits(b) for a, b in zip(V1[i], V2[i]))]
    return faces, not differ, differ


def largest_difference(V1, V2):
    return max((math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q))) for p, q in zip(V1, V2)), default=0.0)


def command_line(python, surface, grid, units, limits, out):
    """The command, exactly as the blind run uses it."""
    return [python, COMMAND, "--surface", surface, "--grid", grid, "--units", units, "--cap", limits["cap"],
            "--fit", limits["fit"], "--edge-min", limits["edge_min"], "--angle-min", limits["angle_min"],
            "--flatness", limits["flatness"], "--perimeter", limits["perimeter"], "--out", out]


def live_check(run_dir, imported_V, imported_F, h):
    """Compare the mesh read back from the document with result.obj and the exported input; write live_check.json."""
    rV, rF = read_obj(os.path.join(run_dir, "case", "result.obj"))
    iV, iF = read_obj(os.path.join(run_dir, "inputs", "grid.obj"))
    req = json.load(open(os.path.join(run_dir, "request.json")))
    fixed = req.get("fixed_ids") or []
    faces, all_bits, differ = same_record(imported_V, imported_F, rV, rF)
    _, fixed_bits, fixed_differ = same_record(imported_V, imported_F, iV, iF, fixed)
    err = largest_difference(imported_V, rV)
    rec = dict(faces_equal=faces, vertex_bits_equal=all_bits, differing_vertices=differ[:50],
               fixed_vertices=len(fixed), fixed_bits_equal_to_exported_input=fixed_bits,
               fixed_differing=fixed_differ[:50], display_error=err, display_tolerance=DISPLAY_TOL_RATIO * h,
               passed=bool(faces and fixed_bits and err <= DISPLAY_TOL_RATIO * h))
    with open(os.path.join(run_dir, "live_check.json"), "w") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
    return rec


# --- RhinoCommon glue (only inside Rhino) ----------------------------------------------------------

UNIT_NAMES = {"Meters": "m", "Millimeters": "mm", "Centimeters": "cm"}


def _units(doc):
    name = str(doc.ModelUnitSystem).split(".")[-1]
    if name not in UNIT_NAMES:
        raise RecordProblem("the document's units (%s) are not metres, centimetres or millimetres" % name)
    return UNIT_NAMES[name]


def _mesh_from_record(V, F):
    import Rhino
    m = Rhino.Geometry.Mesh()
    m.Vertices.UseDoublePrecisionVertices = True
    for p in V:
        m.Vertices.Add(float(p[0]), float(p[1]), float(p[2]))
    for f in F:
        m.Faces.AddFace(int(f[0]), int(f[1]), int(f[2]), int(f[3]))
    m.Normals.ComputeNormals()
    return m


def _record_from_mesh(m):
    V = [[p.X, p.Y, p.Z] for p in (m.Vertices.Point3dAt(i) for i in range(m.Vertices.Count))]
    F = []
    for i in range(m.Faces.Count):
        f = m.Faces[i]
        if not f.IsQuad:
            raise RecordProblem("the mesh has a triangle (face %d); it is refused, not converted" % i)
        F.append([f.A, f.B, f.C, f.D])
    if m.Ngons.Count:
        raise RecordProblem("the mesh has n-gons; it is refused, not converted")
    return V, F


def _layer(doc, name):
    i = doc.Layers.FindByFullPath(name, -1)
    if i < 0:
        import Rhino
        L = Rhino.DocObjects.Layer()
        L.Name = name
        i = doc.Layers.Add(L)
    return i


def CobraLoadFrozen(case_dir=None):
    """Load a frozen case's surface and grid bit for bit; returns (surface id, mesh id) after checking them."""
    import Rhino
    import scriptcontext as sc
    doc = sc.doc
    if not case_dir:
        rc, case_dir = Rhino.Input.RhinoGet.GetString("Frozen case folder (holds surface.3dm and grid.obj)", False, "")
    if not case_dir or not os.path.isdir(case_dir):
        raise RecordProblem("no frozen case folder given")
    surf = Rhino.FileIO.File3dm.Read(os.path.join(case_dir, "surface.3dm"))
    if len(surf.Objects) != 1:
        raise RecordProblem("the frozen surface file must hold exactly one object")
    if str(surf.Settings.ModelUnitSystem) != str(doc.ModelUnitSystem):
        raise RecordProblem("open a document in the frozen case's units first")
    a = Rhino.DocObjects.ObjectAttributes()
    a.LayerIndex = _layer(doc, "Cobra frozen surface")
    sid = doc.Objects.Add(surf.Objects[0].Geometry, a)
    V, F = read_obj(os.path.join(case_dir, "grid.obj"))
    b = Rhino.DocObjects.ObjectAttributes()
    b.LayerIndex = _layer(doc, "Cobra frozen grid")
    mid = doc.Objects.AddMesh(_mesh_from_record(V, F), b)
    back = _record_from_mesh(doc.Objects.FindId(mid).Geometry)
    faces, ok, differ = same_record(back[0], back[1], V, F)
    if not (faces and ok):
        raise RecordProblem("the loaded grid differs from the frozen record (faces %s, vertices %s)" % (faces, differ[:10]))
    doc.Views.Redraw()
    return sid, mid


def CobraAssess(limits=None, python=None, out_root=None):
    import Rhino
    import scriptcontext as sc
    doc = sc.doc
    units = _units(doc)
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt("Select the reference surface (one untrimmed surface)")
    go.GeometryFilter = Rhino.DocObjects.ObjectType.Surface | Rhino.DocObjects.ObjectType.Brep
    go.Get()
    srf = go.Object(0).Object()
    gm = Rhino.Input.Custom.GetObject()
    gm.SetCommandPrompt("Select the quad grid (a mesh)")
    gm.GeometryFilter = Rhino.DocObjects.ObjectType.Mesh
    gm.Get()
    msh = gm.Object(0).Object()
    if limits is None:
        limits = {}
        for key, default in (("cap", "0.02h"), ("fit", "0.15h"), ("edge_min", "0.25h"), ("angle_min", "20"),
                             ("flatness", "1e-10"), ("perimeter", "fixed")):
            rc, val = Rhino.Input.RhinoGet.GetString("%s (%s)" % (key, default), True, default)
            limits[key] = val or default
    stamp = time.strftime("%Y%m%d-%H%M%S")
    root = out_root or os.path.join(os.path.expanduser("~"), "CobraRuns")
    work = os.path.join(root, "export-" + stamp)
    os.makedirs(work)
    f = Rhino.FileIO.File3dm()
    f.Settings.ModelUnitSystem = doc.ModelUnitSystem
    f.Objects.Add(srf.Geometry, None)
    f.Write(os.path.join(work, "surface.3dm"), 8)
    V, F = _record_from_mesh(msh.Geometry)
    write_obj(os.path.join(work, "grid.obj"), V, F, units)
    out = os.path.join(root, "run-" + stamp)
    argv = command_line(python or os.environ.get("COBRA_PYTHON", DEFAULT_PYTHON), os.path.join(work, "surface.3dm"),
                        os.path.join(work, "grid.obj"), units, limits, out)
    proc = subprocess.run(argv, capture_output=True, text=True)
    with open(os.path.join(work, "command_log.txt"), "w") as fh:
        fh.write(" ".join(argv) + "\n\n" + proc.stdout + "\n" + proc.stderr)
    if proc.returncode != 0:
        print(proc.stderr)
        return None
    report = json.load(open(os.path.join(out, "report.json")))
    rid = None
    if os.path.exists(os.path.join(out, "case", "result.obj")):
        RV, RF = read_obj(os.path.join(out, "case", "result.obj"))
        a = Rhino.DocObjects.ObjectAttributes()
        a.LayerIndex = _layer(doc, "Cobra result (exact)")
        a.Name = "%s | Cobra: %s" % (report["state"], report["cobra_status"])
        rid = doc.Objects.AddMesh(_mesh_from_record(RV, RF), a)          # exactly one result mesh
    disp = Rhino.FileIO.File3dm.Read(os.path.join(out, "result.3dm"))
    for obj in disp.Objects:
        layer = disp.AllLayers.FindIndex(obj.Attributes.LayerIndex).Name
        if layer in ("Cobra result",):
            continue                                            # the exact mesh above replaces the display copy
        b = Rhino.DocObjects.ObjectAttributes()
        b.LayerIndex = _layer(doc, layer)
        b.Name = obj.Attributes.Name
        doc.Objects.Add(obj.Geometry, b)
    if rid is not None:
        back = _record_from_mesh(doc.Objects.FindId(rid).Geometry)
        write_obj(os.path.join(out, "imported.obj"), back[0], back[1], units, "the result mesh read back from Rhino")
        rec = live_check(out, back[0], back[1], report["h"])
        print("live check:", json.dumps(rec))
    doc.Views.Redraw()
    print("%s  (Cobra: %s)  ->  %s" % (report["state"], report["cobra_status"], out))
    return out
