#!/usr/bin/env python3
"""Re-score Increment 07 H2f under the AMENDED EXPERIMENTAL fairness rule
(geodesic turning <= 20 deg as an assumed study gate; 3D member kink reported
separately, never gated away) and re-check planarity/circularity on the
exported, reloaded OBJ geometry. Nothing is recomputed by the solver.

    python scripts/increment07_rescore.py   ->  runs/increment07/rescore_H2f.json
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.planarity import planarity_residuals  # noqa: E402
from facade_copilot.planarize.tang_hybrid import circularity_residuals  # noqa: E402

RUN = ROOT / "runs/increment07"
EXPERIMENTAL = dict(geodesic_turn_deg=20.0, label="assumed study gate (amended after H2f; not a project requirement)")


def read_obj(path):
    V, F = [], []
    for line in path.read_text().splitlines():
        if line.startswith("v "):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            F.append([int(x) - 1 for x in line.split()[1:5]])
    return np.array(V), np.array(F)


def main():
    h2f = json.loads((RUN / "results_H2f.json").read_text())
    rows = []
    for r in h2f["rows"]:
        g = dict(r["gates"])
        m = r["measures"]
        pre_registered_accepted = bool(r["accepted"])
        g.pop("turn", None)                                   # 3D kink: reported below, not gated
        g["geodesic_turn_experimental"] = m["geodesic_turn_deg_max"] <= EXPERIMENTAL["geodesic_turn_deg"]
        V, F = read_obj(RUN / f"{r['tag']}_final.obj")
        exported = dict(planarity_norm_max=planarity_residuals(V, F)["norm_max"],
                        circularity_norm_max=circularity_residuals(V, F)["norm_max"])
        g["planarity_after_export"] = exported["planarity_norm_max"] <= 1e-10
        g["circularity_after_export"] = exported["circularity_norm_max"] <= 1e-10
        rows.append(dict(tag=r["tag"], accepted_preregistered=pre_registered_accepted,
                         accepted_experimental=all(g.values()), gates_experimental=g,
                         kink_3d_deg_max=m["turn_deg_max"], geodesic_turn_deg_max=m["geodesic_turn_deg_max"],
                         deviation_mm=dict(p95=m["dev_mm_p95"], max=m["dev_mm_max"], cap_provisional=500.0),
                         exported=exported, edges_mm=[m["edge_min_mm"], m["edge_max_mm"]],
                         aspect_max=m["aspect_max"], length_ratio_max=m["length_ratio_max"]))
        x = rows[-1]
        print(f"{x['tag']:36s} pre-reg={x['accepted_preregistered']!s:5s} experimental={x['accepted_experimental']!s:5s} "
              f"3D kink {x['kink_3d_deg_max']:.1f} geod {x['geodesic_turn_deg_max']:.1f} "
              f"export plan {exported['planarity_norm_max']:.1e} circ {exported['circularity_norm_max']:.1e} "
              f"dev {m['dev_mm_p95']:.0f}/{m['dev_mm_max']:.0f}")
    out = dict(rule=EXPERIMENTAL, note="H2f results under the amended experimental rule; pre-registered verdicts unchanged",
               rows=rows, n_experimental=sum(r["accepted_experimental"] for r in rows))
    (RUN / "rescore_H2f.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print("accepted under the experimental rule:", out["n_experimental"], "of", len(rows))


if __name__ == "__main__":
    main()
