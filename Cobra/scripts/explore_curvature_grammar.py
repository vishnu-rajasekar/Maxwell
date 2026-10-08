#!/usr/bin/env python3
"""Generate curvature-guided grammar topologies and densify them equally."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.cold_bend import cold_bend_screen  # noqa: E402
from facade_copilot.curvature_grammar import (  # noqa: E402
    coarse_seed_from_grid, curvature_guided_grammar_seeds,
    estimate_principal_field, field_alignment, oval_densify, relax_on_surface,
)
from facade_copilot.metrics import is_pareto_efficient, panel_skewness  # noqa: E402
from facade_copilot.panel_quality import BuildLimits  # noqa: E402
from facade_copilot.pattern_explorer import (  # noqa: E402
    PatternCandidate, PatternSearchConfig, _score_mesh,
)
from facade_copilot.pattern_visualize import (  # noqa: E402
    plot_candidate_atlas, plot_tradeoffs, write_interactive_html,
)
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh  # noqa: E402
from facade_copilot.rhino_io import boundary_loop_edges, load_quad_mesh  # noqa: E402
from facade_copilot.statics import Section  # noqa: E402
from facade_copilot.topology import _to_coarse_quad_mesh  # noqa: E402

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_3DM))
    parser.add_argument("--out", default="runs/curvature_grammar")
    parser.add_argument("--max-candidates", type=int, default=16)
    parser.add_argument("--target-faces", type=int, default=560)
    parser.add_argument("--relax-iters", type=int, default=35)
    args = parser.parse_args()

    recovery = load_quad_mesh(args.file)
    print(recovery.summary(), flush=True)
    mesh = QuadMesh(recovery.mesh.V / 1000.0, recovery.mesh.F,
                    recovery.mesh.boundary, recovery.mesh.feature,
                    recovery.mesh.edges)
    surface = MeshSurface(recovery.target_vertices / 1000.0,
                          recovery.target_triangles)
    boundary_edges = boundary_loop_edges(mesh.F)
    boundary_segments = np.stack(
        [mesh.V[boundary_edges[:, 0]], mesh.V[boundary_edges[:, 1]]], axis=1)

    started = time.perf_counter()
    field = estimate_principal_field(mesh.V, mesh.F, rings=2)
    seed = coarse_seed_from_grid(mesh, 7, 5)
    topologies = curvature_guided_grammar_seeds(
        seed, field, 7, 5, max_seeds=args.max_candidates)
    print(f"field + grammar: {len(topologies)} candidates in "
          f"{time.perf_counter()-started:.2f}s", flush=True)

    candidates = []
    score_config = PatternSearchConfig()
    shape_limits = BuildLimits()
    for index, topology in enumerate(topologies):
        t0 = time.perf_counter()
        dense = oval_densify(topology, args.target_faces)
        relaxed = relax_on_surface(dense, surface, boundary_segments,
                                   iterations=args.relax_iters, field=field,
                                   field_weight=.35)
        coarse = _to_coarse_quad_mesh(topology)
        singular = [coarse.vertex_degree(v) for v in coarse.vertices()
                    if not coarse.is_vertex_on_boundary(v)
                    and coarse.vertex_degree(v) != 4]
        align = field_alignment(relaxed.V, relaxed.edges, field)
        skew = panel_skewness(relaxed)
        extra = dict(
            field_alignment_deg=align,
            skewness_mean_deg=float(np.mean(skew)),
            skewness_p95_deg=float(np.percentile(skew, 95)),
            n_singularities=len(singular),
            singularity_valences=",".join(map(str, sorted(singular))),
            coarse_faces=int(len(topology.F)),
            grammar_source=topology.source,
            elapsed_s=float(time.perf_counter() - t0),
            **cold_bend_screen(relaxed.V, relaxed.F),
        )
        metrics = _score_mesh(relaxed, surface, score_config, shape_limits,
                              Section(), extra)
        candidate = PatternCandidate(
            f"curvature_grammar_{index:02d}", 0.0, 0.0,
            relaxed.V, relaxed.F, metrics)
        candidates.append(candidate)
        print(f"{candidate.candidate_id}: {len(relaxed.F)} faces, "
              f"sing={singular}, align={align:.1f}deg, "
              f"flat={metrics['rms_mm_mean']:.1f}mm, "
              f"d/52={100*metrics['cold_bend_compatible_fraction']:.1f}%, "
              f"skew95={metrics['skewness_p95_deg']:.1f}deg", flush=True)

    objectives = np.asarray([
        [c.metrics["rms_mm_mean"], c.metrics["field_alignment_deg"],
         c.metrics["edge_length_cv"], c.metrics["strain_energy_J"]]
        for c in candidates])
    mask = is_pareto_efficient(objectives)
    for candidate, pareto in zip(candidates, mask):
        candidate.pareto = bool(pareto)

    output = ROOT / args.out
    output.mkdir(parents=True, exist_ok=True)
    result = {
        "source": str(Path(args.file).resolve()),
        "method": (
            "quadratic-fit principal field; curvature-ranked strip grammar; "
            "equal-strip-density Coons densification; projected Laplacian relaxation"),
        "config": vars(args),
        "field": {
            "curvature_1": field.curvature_1.tolist(),
            "curvature_2": field.curvature_2.tolist(),
            "anisotropy": field.anisotropy.tolist(),
        },
        "candidates": [candidate.json_dict(True) for candidate in candidates],
    }
    (output / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n")
    rows = [dict(candidate_id=c.candidate_id, pareto=c.pareto, **c.metrics)
            for c in candidates]
    with (output / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plot_candidate_atlas(candidates, output / "geometry_atlas.png",
                         max_candidates=len(candidates))
    plot_tradeoffs(candidates, output / "tradeoffs.png")
    write_interactive_html(candidates, output / "viewer.html")
    print(f"wrote {output.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
