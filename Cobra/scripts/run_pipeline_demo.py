#!/usr/bin/env python3
"""
CLI smoke-test / demo of the dynamic workflow, no server or GH needed.

Usage:
    python scripts/run_pipeline_demo.py --surface saddle --max-iters 300
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from facade_copilot.pipeline import run_pipeline, PipelineConfig, result_to_json_dict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surface", choices=["saddle", "dome"], default="saddle")
    ap.add_argument("--nu", type=int, default=5)
    ap.add_argument("--nv", type=int, default=5)
    ap.add_argument("--subdivisions", type=int, default=1)
    ap.add_argument("--smooth-iters", type=int, default=5)
    ap.add_argument("--max-iters", type=int, default=300)
    ap.add_argument("--out", default=None, help="optional path to write result JSON")
    args = ap.parse_args()

    cfg = PipelineConfig(
        surface_name=args.surface, coarse_nu=args.nu, coarse_nv=args.nv,
        densify_subdivisions=args.subdivisions, smooth_iterations=args.smooth_iters,
        planarize_max_iters=args.max_iters,
    )

    print(f"Running pipeline: surface={args.surface} coarse={args.nu}x{args.nv} "
          f"subdivisions={args.subdivisions} max_iters={args.max_iters}")
    result = run_pipeline(cfg)

    print(f"\nVertices: {len(result.vertices)}  Faces: {len(result.faces)}")
    print("Metrics:")
    for k, v in result.metrics.__dict__.items():
        print(f"  {k}: {v}")
    print("\nStage timings (s):")
    for k, v in result.stage_timings_s.items():
        print(f"  {k}: {v:.3f}")

    if args.out:
        with open(args.out, "w") as f:
            json.dump(result_to_json_dict(result), f, indent=2)
        print(f"\nWrote full result to {args.out}")


if __name__ == "__main__":
    main()
