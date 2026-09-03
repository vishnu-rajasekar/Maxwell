#!/usr/bin/env python3
"""Screen partially relaxed grids against geometric cold-bend proxies."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.cold_bend import (  # noqa: E402
    ColdBendLimits, cold_bend_screen, corner_warp_mm,
    interpolate_relaxation, panel_diagonal_mm,
)
from facade_copilot.panel_quality import BuildLimits  # noqa: E402
from facade_copilot.pattern_explorer import (  # noqa: E402
    PatternSearchConfig, _score_mesh, fairness_measure,
    harmonic_disk_parameterization, rotate_grid_on_surface,
)
from facade_copilot.planarize.solver import envelope_error  # noqa: E402
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh  # noqa: E402
from facade_copilot.rhino_io import load_quad_mesh  # noqa: E402
from facade_copilot.statics import Section  # noqa: E402

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
DEFAULT_RESULTS = ROOT / "runs/pattern_exploration/results.json"


def _candidate_id(angle: float, edge_weight: float) -> str:
    return f"uv_{angle:+g}_edge_{edge_weight:g}".replace(".", "p")


def _fit_axes(ax, V):
    lo, hi = V.min(axis=0), V.max(axis=0)
    span = np.maximum(hi - lo, 1e-9)
    pad = 0.04 * span
    ax.set(xlim=(lo[0] - pad[0], hi[0] + pad[0]),
           ylim=(lo[1] - pad[1], hi[1] + pad[1]),
           zlim=(lo[2] - pad[2], hi[2] + pad[2]))
    ax.set_box_aspect(span)
    ax.view_init(elev=32, azim=-58)
    ax.set_axis_off()


def _plot_atlas(representatives, F, path):
    fig = plt.figure(figsize=(16, 4.6))
    cmap = plt.get_cmap("viridis")
    norm = Normalize(0, 2)
    for index, item in enumerate(representatives, 1):
        V, metrics = item["vertices"], item["metrics"]
        ratio = corner_warp_mm(V, F) / (panel_diagonal_mm(V, F) / 52.0)
        ax = fig.add_subplot(1, len(representatives), index, projection="3d")
        ax.add_collection3d(Poly3DCollection(
            V[F], facecolors=cmap(norm(np.clip(ratio, 0, 2))),
            edgecolors=(0.06, 0.06, 0.06, 0.62), linewidths=0.22))
        _fit_axes(ax, V)
        ax.text2D(.5, .98,
                  f"{item['label']}  α={item['alpha']:.2f}\n"
                  f"d/52 pass {100*metrics['cold_bend_compatible_fraction']:.1f}% | "
                  f"shape {100*metrics['shape_valid_fraction']:.0f}%\n"
                  f"warp p95 {metrics['corner_warp_mm_p95']:.0f} mm | "
                  f"envelope p95 {metrics['envelope_mm_p95']:.0f} mm",
                  ha="center", va="top", fontsize=9, transform=ax.transAxes)
    scalar = ScalarMappable(norm=norm, cmap=cmap)
    scalar.set_array([])
    fig.colorbar(scalar, ax=fig.axes, fraction=.017, pad=.015,
                 label="corner warp / (panel diagonal / 52); <=1 passes proxy")
    fig.suptitle("Cold-bend continuation: preserve the grid and stop before shape failure",
                 fontsize=14, y=.99)
    fig.subplots_adjust(left=.01, right=.91, bottom=.01, top=.86, wspace=.01)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def _plot_tradeoff(rows, selected, path):
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5), layout="constrained")
    x = np.array([r["envelope_mm_p95"] for r in rows])
    y = 100 * np.array([r["cold_bend_compatible_fraction"] for r in rows])
    shape = np.array([r["shape_valid_fraction"] for r in rows])
    axes[0].scatter(x, y, c=shape, cmap="viridis", vmin=0, vmax=1,
                    s=18, alpha=.6, linewidths=0)
    path_rows = [r for r in rows if r["angle_deg"] == 0 and r["edge_target_weight"] == .3]
    path_rows.sort(key=lambda r: r["alpha"])
    axes[0].plot([r["envelope_mm_p95"] for r in path_rows],
                 [100*r["cold_bend_compatible_fraction"] for r in path_rows],
                 color="magenta", linewidth=2, label="unrotated, weak edge target")
    axes[0].scatter([selected["envelope_mm_p95"]],
                    [100*selected["cold_bend_compatible_fraction"]],
                    s=110, facecolors="none", edgecolors="black", linewidths=2,
                    label=f"selected α={selected['alpha']:.3f}")
    axes[0].set(xlabel="Envelope deviation p95 (mm)",
                ylabel="Panels passing d/52 proxy (%)")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=.2)

    alphas = np.array([r["alpha"] for r in path_rows])
    axes[1].plot(alphas, 100*np.array([r["cold_bend_compatible_fraction"]
                                      for r in path_rows]), label="d/52 pass")
    axes[1].plot(alphas, 100*np.array([r["shape_valid_fraction"]
                                      for r in path_rows]), label="shape valid")
    axes[1].plot(alphas, np.array([r["envelope_mm_p95"] for r in path_rows]),
                 label="envelope p95 (mm)")
    axes[1].axvline(selected["alpha"], color="black", linestyle="--", linewidth=1)
    axes[1].set(xlabel="Relaxation toward planarized endpoint (α)",
                ylabel="Percent or millimetres")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=.2)
    fig.suptitle("Cold-bend compatibility versus geometric displacement")
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_3DM))
    parser.add_argument("--pattern-results", default=str(DEFAULT_RESULTS))
    parser.add_argument("--out", default="runs/cold_bend")
    args = parser.parse_args()

    recovery = load_quad_mesh(args.file)
    print(recovery.summary(), flush=True)
    mesh = QuadMesh(recovery.mesh.V / 1000.0, recovery.mesh.F,
                    recovery.mesh.boundary, recovery.mesh.feature,
                    recovery.mesh.edges)
    surface = MeshSurface(recovery.target_vertices / 1000.0,
                          recovery.target_triangles)
    payload = json.loads(Path(args.pattern_results).read_text())
    endpoints = {c["candidate_id"]: np.asarray(c["vertices"], dtype=float)
                 for c in payload["candidates"]}
    config = payload["config"]
    parameterization = harmonic_disk_parameterization(mesh)
    screen_limits = ColdBendLimits()
    rows, geometries = [], {}
    for angle in config["angles_deg"]:
        raw = rotate_grid_on_surface(mesh, angle, parameterization).V
        for edge_weight in config["edge_target_weights"]:
            candidate_id = _candidate_id(angle, edge_weight)
            endpoint = endpoints[candidate_id]
            for alpha in np.linspace(0, 1, 41):
                V = interpolate_relaxation(raw, endpoint, alpha)
                metrics = cold_bend_screen(V, mesh.F, screen_limits)
                envelope = envelope_error(V, surface) * 1000.0
                metrics.update(
                    candidate_id=candidate_id, angle_deg=float(angle),
                    edge_target_weight=float(edge_weight), alpha=float(alpha),
                    envelope_mm_mean=float(np.mean(envelope)),
                    envelope_mm_p95=float(np.percentile(envelope, 95)),
                    envelope_mm_max=float(np.max(envelope)),
                    design_drift_mm_mean=float(np.mean(
                        np.linalg.norm(V - mesh.V, axis=1)) * 1000.0),
                    design_drift_mm_p95=float(np.percentile(
                        np.linalg.norm(V - mesh.V, axis=1) * 1000.0, 95)),
                    design_drift_mm_max=float(np.max(
                        np.linalg.norm(V - mesh.V, axis=1)) * 1000.0),
                    fairness=float(fairness_measure(QuadMesh(
                        V, mesh.F, mesh.boundary, mesh.feature, mesh.edges))),
                )
                rows.append(metrics)
                geometries[(float(angle), float(edge_weight), round(float(alpha), 3))] = V

    feasible = [r for r in rows if r["shape_valid_fraction"] == 1.0
                and r["envelope_mm_max"] <= 100.0
                and r["design_drift_mm_p95"] <= 150.0]
    selected = max(feasible, key=lambda r: (
        r["cold_bend_compatible_fraction"], -r["envelope_mm_p95"]))

    representative_specs = [
        ("design intent", 0.0), ("bounded result", .075),
        ("p95-only result", .75), ("full endpoint", 1.0),
    ]
    representatives = []
    score_config = PatternSearchConfig(area_load_pa=config["area_load_pa"])
    for label, alpha in representative_specs:
        V = geometries[(0.0, .3, alpha)]
        solved = QuadMesh(V, mesh.F, mesh.boundary, mesh.feature, mesh.edges)
        full = _score_mesh(
            solved, surface, score_config,
            BuildLimits(max_rms_mm=float("inf"), max_aspect=3,
                        min_edge_mm=750, require_convex=True),
            Section(), cold_bend_screen(V, mesh.F, screen_limits))
        representatives.append(dict(label=label, alpha=alpha, metrics=full,
                                    vertices=V, faces=mesh.F))

    output = ROOT / args.out
    output.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0])
    with (output / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    report = {
        "source": str(Path(args.file).resolve()),
        "method": "linear continuation from raw orientation to guided-projection endpoint",
        "screening_note": (
            "d/52 is reproduced from one tested mechanically retained IGU system; "
            "it is not a universal allowable and requires system-specific nonlinear analysis"),
        "selection_criteria": {
            "shape_valid_fraction": 1.0, "envelope_mm_max": 100.0,
            "design_drift_mm_p95_max": 150.0,
            "objective": "maximize fraction with corner warp <= panel diagonal / 52",
        },
        "selected": selected,
        "representatives": [dict(label=r["label"], alpha=r["alpha"],
                                  metrics=r["metrics"],
                                  vertices=r["vertices"].tolist(),
                                  faces=r["faces"].tolist())
                            for r in representatives],
    }
    (output / "results.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n")
    _plot_atlas(representatives, mesh.F, output / "geometry_atlas.png")
    _plot_tradeoff(rows, selected, output / "tradeoffs.png")

    print("selected:", json.dumps(selected, indent=2))
    for item in representatives:
        m = item["metrics"]
        print(f"{item['label']:14s} alpha={item['alpha']:.2f} "
              f"d/52={100*m['cold_bend_compatible_fraction']:.1f}% "
              f"shape={100*m['shape_valid_fraction']:.1f}% "
              f"env95={m['envelope_mm_p95']:.1f}mm "
              f"energy={m['strain_energy_J']:.0f}J "
              f"defl={m['max_deflection_mm']:.1f}mm")
    print(f"wrote {output.relative_to(ROOT)}/"
          "{results.json,metrics.csv,geometry_atlas.png,tradeoffs.png}")


if __name__ == "__main__":
    main()
