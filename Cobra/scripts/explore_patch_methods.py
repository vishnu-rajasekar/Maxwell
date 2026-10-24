#!/usr/bin/env python3
"""Run every registered Explore method on the reference-roof patch, judge
all proposals with the one evaluator, rank them per pre-registered scenario
(INCREMENT_06_PLUGGABLE_EXPLORE.md).

    python scripts/explore_patch_methods.py [--out runs/increment06] [--only principal,...]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from facade_copilot.curvature_grammar import structured_quad_grid  # noqa: E402
from facade_copilot.explore import methods as _methods  # noqa: E402,F401  (registers the adapters)
from facade_copilot.explore.base import REGISTRY, ExploreContext  # noqa: E402
from facade_copilot.explore.evaluate import LIMITS, evaluate, finish, rank  # noqa: E402
from facade_copilot.explore.methods import PLANNED  # noqa: E402
from facade_copilot.explore.reference import NurbsReference  # noqa: E402
from facade_copilot.workflow import from_3dm  # noqa: E402
from facade_copilot.workflow.export import _write_obj  # noqa: E402

DESIGN = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"
BASE = ROOT / "tests/rhino/BaseSrf.3dm"
CELLS_I, CELLS_J = (14, 26), (0, 7)


def build_context():
    ref = NurbsReference.from_3dm(BASE)
    d = from_3dm(DESIGN, mesh_layer=LAYER + "Mesh", diagonal_layer=LAYER + "Diagonals",
                 line_layers=(LAYER + "Main elements", LAYER + "Diagonals"))
    G = structured_quad_grid(d.quad_mesh(1.0))
    sub = G[CELLS_I[0]:CELLS_I[1] + 1, CELLS_J[0]:CELLS_J[1] + 1]
    Vd = d.V[sub]
    uv = ref.closest_uv(Vd.reshape(-1, 3)).reshape(*sub.shape, 2)
    window = (float(uv[0, :, 0].mean()), float(uv[-1, :, 0].mean()), float(ref.domain[1][0]), float(uv[:, -1, 1].mean()))
    return ExploreContext(reference=ref, window=window, design_V=Vd, outline_sides=("v0",), spacing_mm=2500.0,
                          notes=[f"patch = design cells i {CELLS_I}, j {CELLS_J}; window {window}"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/increment06")
    ap.add_argument("--only", default=None)
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    from increment05_validation import render
    t_all = time.perf_counter()
    ctx = build_context()
    print(ctx.notes[0], flush=True)
    results = []
    ids = args.only.split(",") if args.only else list(REGISTRY)
    for mid in ids:
        m = REGISTRY[mid]
        miss = m.missing_inputs(ctx)
        if miss:
            results.append(dict(id=mid, skipped=f"missing inputs {miss}"))
            continue
        for p in m.propose(ctx, budget={}):
            t0 = time.perf_counter()
            if len(p.F) and not p.finisher.get("own_solver"):
                finish(p, ctx)
            r = evaluate(p, ctx)
            r["seconds"] = round(time.perf_counter() - t0, 1)
            r["method_card"] = m.describe()
            results.append(r)
            tag = p.id.replace(":", "__")
            if len(p.F):
                _write_obj(out / f"{tag}_seed.obj", p.seed_V, p.F, p.id + " seed (mm)")
                _write_obj(out / f"{tag}_final.obj", p.V, p.F, p.id + " final (mm)")
                bad = np.zeros(len(p.F), bool)
                render(out / f"{tag}.png", [("seed", p.seed_V * 1e-3, p.F, bad), ("final", p.V * 1e-3, p.F, bad)],
                       f"{p.id}: accepted={r['accepted']} failed={r['failed']}")
            mm = r.get("measures", {})
            print(f"{p.id:48s} panels={r['n_panels']:4d} {p.finisher.get('stop', '-'):9s} "
                  f"norm={mm.get('planarity_norm_max', float('nan')):.1e} inv={mm.get('invalid_panels')} "
                  f"dev95={mm.get('sampled_dev_mm_p95', float('nan')):.0f} devmax={mm.get('sampled_dev_mm_max', float('nan')):.0f} "
                  f"cov={mm.get('coverage', float('nan')):.2f} ang={mm.get('angle_to_design_lines_deg_mean', float('nan')):.1f} "
                  f"folds={r['params'].get('fold_fraction', 0):.3f} accepted={r['accepted']} failed={r['failed']}", flush=True)
    ranking = rank([r for r in results if "skipped" not in r])
    summary = dict(schema="cobra.explore_patch/1", reference=str(BASE.relative_to(ROOT)), window=ctx.window,
                   limits=LIMITS, methods=[REGISTRY[i].describe() for i in REGISTRY], planned=PLANNED,
                   results=results, ranking=ranking, elapsed_s=round(time.perf_counter() - t_all, 1))
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)) + "\n")
    print(json.dumps(ranking, indent=1))


if __name__ == "__main__":
    main()
