#!/usr/bin/env python3
"""
Write the planarized result back out as Rhino geometry.

Default mode is `import`: a small .3dm holding ONLY the new layers, meant to
be pulled into an already-open model with Rhino's Import command. That is
deliberate. The source file is normally open in Rhino while this runs (it
has a .rhl lock), and Rhino writes the whole document on save -- so editing
the .3dm on disk underneath it means the added layers vanish the next time
the user saves, silently. Importing puts the layers in the live document
instead, where they survive.

`--mode copy` writes the original content plus the new layers to a separate
file, for when the result is wanted as a standalone model.

Layers mirror the source file's own structure, so the new geometry reads
against the original:
    Planarized::Mesh            the planarized quad mesh
    Planarized::Main elements   the grid members at planarized positions
    Planarized::Over tolerance  panels still outside --tolerance, isolated
                                so what did not make it is visible

Usage:
    python scripts/bake_planarized_3dm.py [--mode import|copy] [--tolerance 10.0]
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import rhino3dm as r3

from facade_copilot.rhino_io import load_quad_mesh

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
CACHE = ROOT / "runs/rhino_case/planarized_V.npy"
MM = 1000.0


def panel_rms_mm(V, F):
    pts = V[F]
    cen = pts - pts.mean(axis=1, keepdims=True)
    _, _, Vt = np.linalg.svd(cen)
    d = np.einsum("nij,nj->ni", cen, Vt[:, 2, :])
    return np.sqrt(np.mean(d ** 2, axis=1))


def add_layer(model, name, parent_id=None, color=(0, 0, 0, 255)):
    layer = r3.Layer()
    layer.Name = name
    layer.Color = color
    if parent_id is not None:
        layer.ParentLayerId = parent_id
    return model.Layers.Add(layer)


def build_mesh(V_mm, faces):
    mesh = r3.Mesh()
    for p in V_mm:
        mesh.Vertices.Add(float(p[0]), float(p[1]), float(p[2]))
    for f in faces:
        a, b, c, d = (int(x) for x in f)
        mesh.Faces.AddFace(a, b, c, d)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT_3DM))
    ap.add_argument("--cache", default=str(CACHE))
    ap.add_argument("--mode", choices=("import", "copy"), default="import")
    ap.add_argument("--tolerance", type=float, default=10.0,
                    help="mm RMS out-of-plane; panels above it are isolated")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    src = Path(args.file)
    rec = load_quad_mesh(src)
    cache = Path(args.cache)
    if not cache.exists():
        raise SystemExit(
            f"no planarized geometry at {cache}. Run "
            "scripts/study_fabrication_vs_statics.py (or planarize_rhino_case.py) first.")
    V_m = np.load(cache)
    if V_m.shape != rec.mesh.V.shape:
        raise SystemExit(f"cache shape {V_m.shape} != mesh {rec.mesh.V.shape}")
    V_mm = V_m * MM      # the solve runs in metres; the file is millimetres

    F = rec.mesh.F
    rms_mm = panel_rms_mm(V_mm, F)
    over = rms_mm > args.tolerance
    moved = np.linalg.norm(V_mm - rec.mesh.V, axis=1)
    print(f"{rec.summary()}")
    print(f"planarized panels: mean {rms_mm.mean():.2f} mm, max {rms_mm.max():.2f} mm; "
          f"{int(over.sum())} over {args.tolerance:g} mm")
    print(f"vertices moved: mean {moved.mean():.1f} mm, max {moved.max():.1f} mm")

    if args.mode == "copy":
        model = r3.File3dm.Read(str(src))
        default_out = src.with_name(src.stem + " [planarized].3dm")
    else:
        model = r3.File3dm()
        model.Settings.ModelUnitSystem = r3.File3dm.Read(str(src)).Settings.ModelUnitSystem
        default_out = src.with_name(src.stem + " [planarized import].3dm")
    out = Path(args.out) if args.out else default_out

    root = add_layer(model, "Planarized", color=(0, 160, 220, 255))
    root_id = model.Layers[root].Id
    li_mesh = add_layer(model, "Mesh", root_id, (0, 160, 220, 255))
    li_main = add_layer(model, "Main elements", root_id, (40, 40, 40, 255))
    li_over = add_layer(model, "Over tolerance", root_id, (230, 60, 60, 255))

    att = r3.ObjectAttributes()
    att.LayerIndex = li_mesh
    att.Name = "planarized_quad_mesh"
    model.Objects.AddMesh(build_mesh(V_mm, F), att)

    for a, b in rec.mesh.edges:
        att = r3.ObjectAttributes()
        att.LayerIndex = li_main
        model.Objects.AddLine(r3.Point3d(*V_mm[a]), r3.Point3d(*V_mm[b]))
        model.Objects[len(model.Objects) - 1].Attributes.LayerIndex = li_main

    if over.any():
        att_o = r3.ObjectAttributes()
        att_o.LayerIndex = li_over
        att_o.Name = f"panels_over_{args.tolerance:g}mm"
        model.Objects.AddMesh(build_mesh(V_mm, F[over]), att_o)

    model.Write(str(out), 8)
    print(f"\nwrote {out}")
    print(f"  layers: Planarized::Mesh ({len(F)} quads), "
          f"Planarized::Main elements ({len(rec.mesh.edges)} lines), "
          f"Planarized::Over tolerance ({int(over.sum())} quads)")
    if args.mode == "import":
        print("\n  In Rhino, with the original still open:  Import  ->  this file")
        print("  (the source .3dm is locked open, so writing into it directly")
        print("   would be overwritten by Rhino's next save)")


if __name__ == "__main__":
    main()
