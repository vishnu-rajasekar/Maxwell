#!/usr/bin/env python3
"""Bake selected curvature-grammar patterns as an experimental Rhino branch."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import rhino3dm as r3

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.cold_bend import corner_warp_mm, panel_diagonal_mm  # noqa: E402

DEFAULT_TARGET = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge [planarized import].3dm"
DEFAULT_RESULTS = ROOT / "runs/curvature_grammar/results.json"
COLORS = [(25, 150, 180, 255), (240, 135, 40, 255),
          (160, 85, 190, 255), (35, 165, 95, 255)]


def add_layer(model, name, parent=None, color=(0, 0, 0, 255), visible=True):
    layer = r3.Layer()
    layer.Name, layer.Color, layer.Visible = name, color, visible
    if parent is not None:
        layer.ParentLayerId = parent
    return model.Layers.Add(layer)


def rhino_mesh(V, F):
    mesh = r3.Mesh()
    for p in V:
        mesh.Vertices.Add(*map(float, p))
    for face in F:
        mesh.Faces.AddFace(*map(int, face))
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--results", default=str(DEFAULT_RESULTS))
    parser.add_argument("--ids", default=(
        "curvature_grammar_00,curvature_grammar_03,"
        "curvature_grammar_04,curvature_grammar_15"))
    parser.add_argument("--visible", default="curvature_grammar_04")
    args = parser.parse_args()
    target = Path(args.target).resolve()
    lock = target.with_suffix(target.suffix + ".rhl")
    if lock.exists():
        raise SystemExit(f"close Rhino before baking ({lock.name} exists)")
    model = r3.File3dm.Read(str(target))
    if model is None:
        raise SystemExit(f"could not read {target}")
    payload = json.loads(Path(args.results).read_text())
    wanted = args.ids.split(",")
    by_id = {c["candidate_id"]: c for c in payload["candidates"]}
    candidates = [by_id[candidate_id] for candidate_id in wanted]
    initial_objects = len(model.Objects)
    root_index = add_layer(model, "Curvature Grammar - Experimental",
                           color=(25, 25, 25, 255))
    root_id = model.Layers[root_index].Id
    for index, candidate in enumerate(candidates):
        candidate_id, metrics = candidate["candidate_id"], candidate["metrics"]
        visible = candidate_id == args.visible
        color = COLORS[index % len(COLORS)]
        name = (f"{candidate_id} | {metrics['n_singularities']} sing | "
                f"flat {metrics['rms_mm_mean']:.1f}mm | "
                f"d52 {100*metrics['cold_bend_compatible_fraction']:.0f}% | "
                f"skew95 {metrics['skewness_p95_deg']:.0f}deg")
        parent_index = add_layer(model, name, root_id, color, visible)
        parent_id = model.Layers[parent_index].Id
        mesh_layer = add_layer(model, "Quad mesh", parent_id, color)
        edge_layer = add_layer(model, "Main elements", parent_id, color)
        singular_layer = add_layer(model, "Singularities", parent_id,
                                   (255, 0, 220, 255))
        fail_layer = add_layer(model, "Panels over d_52 proxy", parent_id,
                               (225, 45, 45, 255))
        V = np.asarray(candidate["vertices"], dtype=float) * 1000.0
        F = np.asarray(candidate["faces"], dtype=np.intp)
        attrs = r3.ObjectAttributes()
        attrs.LayerIndex, attrs.Name = mesh_layer, f"{candidate_id} quad mesh"
        for key, value in metrics.items():
            if isinstance(value, (str, int, float, bool)) and value is not None:
                attrs.SetUserString(key, str(value))
        model.Objects.AddMesh(rhino_mesh(V, F), attrs)
        edges = sorted({tuple(sorted((int(f[i]), int(f[(i+1) % 4]))))
                        for f in F for i in range(4)})
        degree = np.bincount(np.asarray(edges).ravel(), minlength=len(V))
        counts = {}
        for edge in edges:
            counts[edge] = 0
        for face in F:
            for i in range(4):
                counts[tuple(sorted((int(face[i]), int(face[(i+1) % 4]))))] += 1
        boundary = {v for edge, count in counts.items() if count == 1 for v in edge}
        for a, b in edges:
            att = r3.ObjectAttributes()
            att.LayerIndex, att.Name = edge_layer, f"{candidate_id} element"
            model.Objects.AddLine(r3.Point3d(*V[a]), r3.Point3d(*V[b]), att)
        for vertex in np.flatnonzero(degree != 4):
            if int(vertex) in boundary:
                continue
            att = r3.ObjectAttributes()
            att.LayerIndex, att.Name = singular_layer, f"valence {degree[vertex]}"
            att.SetUserString("valence", str(int(degree[vertex])))
            model.Objects.AddPoint(r3.Point3d(*V[vertex]), att)
        fail = corner_warp_mm(V, F, units_per_m=1.0) > (
            panel_diagonal_mm(V, F, units_per_m=1.0) / 52.0)
        if fail.any():
            att = r3.ObjectAttributes()
            att.LayerIndex, att.Name = fail_layer, f"{candidate_id} d_52 failures"
            model.Objects.AddMesh(rhino_mesh(V, F[fail]), att)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = target.with_name(f"{target.stem}.before-curvature-grammar-{stamp}{target.suffix}")
    shutil.copy2(target, backup)
    temporary = target.with_name(f".{target.name}.writing")
    if not model.Write(str(temporary), 8):
        raise SystemExit("Rhino writer failed")
    os.replace(temporary, target)
    check = r3.File3dm.Read(str(target))
    if check is None or len(check.Objects) <= initial_objects:
        raise SystemExit("baked file failed verification; backup is intact")
    print(f"wrote {target}")
    print(f"backup {backup}")
    print(f"added {len(check.Objects)-initial_objects} objects across {len(candidates)} candidates")


if __name__ == "__main__":
    main()
