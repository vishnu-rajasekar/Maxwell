"""Post-run diagnostic for P5a, not a gate and not part of the frozen measures: where a case's folded triangles sit.

For every stiffening round of every case in a run folder: the folded and zero-area triangles' straight-line 3D distance
from the triangle's centroid to the nearest interior singular vertex and to the nearest boundary vertex of the step-1
triangulation, over all of that round's folded plus zero-area triangles. Reads saved files only.

  python scripts/exploratory/p5a/fold_diagnostics.py <run folder> <output json, outside the run folder>

For a roof folder the output is private by the same rule as the folder, and it holds aggregates only.
"""
import json
import sys
from pathlib import Path

import numpy as np


def case_rounds(cdir):
    z = np.load(cdir / "triangulation.npz")
    V, F = z["V"], z["F"]
    cen = V[F].mean(axis=1)
    boundary = V[z["side"] != -1]
    out = []
    for r in json.loads((cdir / "case.json").read_text())["rounds"]:
        rdir = cdir / "rounds" / f"r{r['round']:02d}"
        text = (rdir / "singularities.txt").read_text().split()
        sing = np.array(text, dtype=np.int64).reshape(-1, 3) if text else np.zeros((0, 3), np.int64)
        inner = sing[sing[:, 2] == 0]
        S = V[inner[:, 0]]
        ids = np.array(r["folded_ids"] + r["zero_ids"], np.intp)
        row = dict(round=r["round"], folded=r["folded"], zero_area=r["zero_area"], interior_singular=len(inner),
                   indices={str(k / 4): int(n) for k, n in zip(*np.unique(inner[:, 1], return_counts=True))})
        if len(ids):
            db = np.linalg.norm(cen[ids][:, None] - boundary[None], axis=2).min(axis=1)
            row.update(to_boundary_median_m=float(np.median(db)), to_boundary_min_m=float(db.min()))
            if len(S):
                ds = np.linalg.norm(cen[ids][:, None] - S[None], axis=2).min(axis=1)
                row.update(to_singular_median_m=float(np.median(ds)), to_singular_max_m=float(ds.max()), within_2m_share=float((ds <= 2.0).mean()))
        out.append(row)
    return dict(triangles=len(F), vertices=len(V), largest_weight=float(np.loadtxt(rdir / "weights.txt").max()), rounds=out)


def main():
    run, target = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if run in target.parents:
        raise SystemExit("the output must be outside the run folder: that folder is sealed")
    res = {c.name: case_rounds(c) for c in sorted((run / "cases").iterdir()) if (c / "case.json").exists() and json.loads((c / "case.json").read_text())["rounds"]}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(run=run.name, definition=__doc__.split("\n\n")[0], cases=res), indent=1) + "\n")


if __name__ == "__main__":
    main()
