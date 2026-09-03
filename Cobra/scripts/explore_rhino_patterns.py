#!/usr/bin/env python3
"""Explore UV orientation and planarity/fairness trade-offs on a Rhino mesh."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.pattern_explorer import (  # noqa: E402
    PatternSearchConfig, explore_orientations,
)
from facade_copilot.pattern_visualize import (  # noqa: E402
    plot_candidate_atlas, plot_tradeoffs, write_interactive_html,
)
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh  # noqa: E402
from facade_copilot.rhino_io import load_quad_mesh  # noqa: E402

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"


def _numbers(text):
    return tuple(float(value) for value in text.split(",") if value.strip())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_3DM))
    parser.add_argument("--out", default="runs/pattern_exploration")
    parser.add_argument("--angles", default="-30,-15,0,15,30")
    parser.add_argument("--edge-weights", default="0.3,1,3")
    parser.add_argument("--iters", type=int, default=25)
    args = parser.parse_args()

    recovery = load_quad_mesh(args.file)
    print(recovery.summary(), flush=True)
    mesh = QuadMesh(
        recovery.mesh.V / 1000.0, recovery.mesh.F, recovery.mesh.boundary,
        recovery.mesh.feature, recovery.mesh.edges)
    surface = MeshSurface(recovery.target_vertices / 1000.0,
                          recovery.target_triangles)
    config = PatternSearchConfig(
        angles_deg=_numbers(args.angles),
        edge_target_weights=_numbers(args.edge_weights),
        planarize_iters=args.iters,
    )
    candidates = explore_orientations(mesh, surface, config)
    output = ROOT / args.out
    output.mkdir(parents=True, exist_ok=True)

    payload = {
        "source": str(Path(args.file).resolve()),
        "method": (
            "harmonic-disk UV rotation; Tang-style guided projection; "
            "separate fabrication, envelope, fairness and frame metrics"),
        "config": asdict(config),
        "candidates": [c.json_dict(include_geometry=True) for c in candidates],
    }
    (output / "results.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n")

    rows = [dict(candidate_id=c.candidate_id, angle_deg=c.angle_deg,
                 edge_target_weight=c.edge_target_weight, pareto=c.pareto,
                 **c.metrics) for c in candidates]
    with (output / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plot_candidate_atlas(candidates, output / "geometry_atlas.png")
    plot_tradeoffs(candidates, output / "tradeoffs.png")
    write_interactive_html(candidates, output / "viewer.html")

    print("\nID                         flat   build  env-p95  edge-cv      energy  Pareto")
    for c in candidates:
        m = c.metrics
        print(f"{c.candidate_id:25s} {m['rms_mm_mean']:6.2f} "
              f"{100*m['buildable_fraction']:6.1f}% {m['envelope_mm_p95']:8.1f} "
              f"{m['edge_length_cv']:8.3f} {m['strain_energy_J']:11.3g} "
              f"{'yes' if c.pareto else 'no'}")
    print(f"\nwrote {output.relative_to(ROOT)}/{{viewer.html,geometry_atlas.png,tradeoffs.png,metrics.csv,results.json}}")


if __name__ == "__main__":
    main()
