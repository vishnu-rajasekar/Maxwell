#!/usr/bin/env python3
"""Bake Pareto pattern-exploration candidates into an existing Rhino file.

Each candidate gets its own parent layer and three children: quad mesh, main
elements, and panels over the fabrication tolerance. Only one candidate is
visible initially so overlapping alternatives remain readable in Rhino.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import rhino3dm as r3

from facade_copilot.panel_quality import panel_quality

DEFAULT_TARGET = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge [planarized import].3dm"
DEFAULT_RESULTS = ROOT / "runs/pattern_exploration/results.json"
COLORS = [
    (24, 145, 180, 255),
    (42, 157, 92, 255),
    (237, 125, 49, 255),
    (170, 90, 190, 255),
    (0, 170, 170, 255),
    (215, 80, 120, 255),
]


def add_layer(model, name, parent_id=None, color=(0, 0, 0, 255), visible=True):
    layer = r3.Layer()
    layer.Name = name
    layer.Color = color
    layer.Visible = visible
    if parent_id is not None:
        layer.ParentLayerId = parent_id
    return model.Layers.Add(layer)


def build_mesh(vertices_mm, faces):
    mesh = r3.Mesh()
    for point in vertices_mm:
        mesh.Vertices.Add(*(float(value) for value in point))
    for face in faces:
        mesh.Faces.AddFace(*(int(value) for value in face))
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


def attributes(layer_index, name, candidate):
    att = r3.ObjectAttributes()
    att.LayerIndex = layer_index
    att.Name = name
    att.SetUserString("candidate_id", candidate["candidate_id"])
    att.SetUserString("uv_rotation_deg", str(candidate["angle_deg"]))
    att.SetUserString("edge_target_weight", str(candidate["edge_target_weight"]))
    for key in ("rms_mm_mean", "buildable_fraction", "envelope_mm_p95",
                "edge_length_cv", "strain_energy_J", "max_deflection_mm"):
        att.SetUserString(key, str(candidate["metrics"][key]))
    return att


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--results", default=str(DEFAULT_RESULTS))
    parser.add_argument("--tolerance", type=float, default=10.0)
    parser.add_argument("--visible", default="uv_-15_edge_0p3",
                        help="candidate visible when the file first opens")
    parser.add_argument("--all", action="store_true",
                        help="bake every candidate instead of Pareto candidates")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    results = Path(args.results).resolve()
    if not target.exists():
        raise SystemExit(f"target Rhino file does not exist: {target}")
    lock = target.with_suffix(target.suffix + ".rhl")
    if lock.exists():
        raise SystemExit(
            f"target appears open in Rhino ({lock.name} exists); close it before baking")
    model = r3.File3dm.Read(str(target))
    if model is None:
        raise SystemExit(f"could not read target Rhino file: {target}")
    payload = json.loads(results.read_text())
    candidates = [candidate for candidate in payload["candidates"]
                  if candidate["candidate_id"] != "design_intent"
                  and (args.all or candidate["pareto"])]
    if not candidates:
        raise SystemExit("results contain no selected candidates")
    if args.visible not in {candidate["candidate_id"] for candidate in candidates}:
        raise SystemExit(f"visible candidate {args.visible!r} is not selected")

    # Preserve old geometry but hide it so the initially visible candidate is
    # legible instead of coincident with the previous planarized result.
    for layer in model.Layers:
        if "::" not in layer.FullPath:
            layer.Visible = False

    root = add_layer(model, "Pattern Candidates", color=(20, 20, 20, 255))
    root_id = model.Layers[root].Id
    initial_objects = len(model.Objects)
    summaries = []
    for index, candidate in enumerate(candidates):
        metrics = candidate["metrics"]
        candidate_id = candidate["candidate_id"]
        color = COLORS[index % len(COLORS)]
        visible = candidate_id == args.visible
        label = (f"{index + 1:02d} {candidate_id} | flat {metrics['rms_mm_mean']:.1f}mm "
                 f"| build {100 * metrics['buildable_fraction']:.0f}% "
                 f"| env95 {metrics['envelope_mm_p95']:.0f}mm")
        parent = add_layer(model, label, root_id, color, visible)
        parent_id = model.Layers[parent].Id
        mesh_layer = add_layer(model, "Quad mesh", parent_id, color)
        edge_layer = add_layer(model, "Main elements", parent_id, color)
        over_layer = add_layer(model, f"Panels over {args.tolerance:g}mm",
                               parent_id, (230, 50, 50, 255))

        vertices_mm = np.asarray(candidate["vertices"], dtype=float) * 1000.0
        faces = np.asarray(candidate["faces"], dtype=np.intp)
        quality = panel_quality(vertices_mm, faces, units_per_m=1.0)
        over = quality.rms_mm > args.tolerance
        edges = sorted({tuple(sorted((int(face[k]), int(face[(k + 1) % 4]))))
                        for face in faces for k in range(4)})

        model.Objects.AddMesh(
            build_mesh(vertices_mm, faces),
            attributes(mesh_layer, f"{candidate_id} quad mesh", candidate))
        for a, b in edges:
            edge_att = r3.ObjectAttributes()
            edge_att.LayerIndex = edge_layer
            edge_att.Name = f"{candidate_id} main element"
            edge_att.SetUserString("candidate_id", candidate_id)
            model.Objects.AddLine(
                r3.Point3d(*vertices_mm[a]), r3.Point3d(*vertices_mm[b]), edge_att)
        if over.any():
            model.Objects.AddMesh(
                build_mesh(vertices_mm, faces[over]),
                attributes(over_layer,
                           f"{candidate_id} panels over {args.tolerance:g}mm",
                           candidate))
        summaries.append((candidate_id, visible, len(faces), len(edges), int(over.sum())))

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = target.with_name(f"{target.stem}.before-pattern-candidates-{timestamp}{target.suffix}")
    shutil.copy2(target, backup)
    temporary = target.with_name(f".{target.name}.writing")
    if not model.Write(str(temporary), 8):
        raise SystemExit(f"Rhino writer failed: {temporary}")
    os.replace(temporary, target)

    check = r3.File3dm.Read(str(target))
    if check is None or len(check.Objects) <= initial_objects:
        raise SystemExit("written Rhino file failed verification; backup is intact")
    print(f"wrote {target}")
    print(f"backup {backup}")
    print(f"preserved {initial_objects} objects; added {len(check.Objects) - initial_objects}")
    for candidate_id, visible, faces, edges, over in summaries:
        print(f"  {'VISIBLE' if visible else 'hidden ':7s} {candidate_id:22s} "
              f"{faces} quads, {edges} elements, {over} panels over {args.tolerance:g}mm")


if __name__ == "__main__":
    main()
