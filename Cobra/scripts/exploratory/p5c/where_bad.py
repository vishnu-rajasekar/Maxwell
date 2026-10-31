"""Post-run diagnostic for P5c, not a gate and not part of the frozen measures: where a run's bad triangles and seam failures sit.

Reads saved files only. For a roof folder the output is private by the same rule as the folder, and only its counts may reach the
repository.

  python scripts/exploratory/p5c/where_bad.py <run folder> <public|roof> <output json, outside the run folder>
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import increment14_p5c as p  # noqa: E402
from increment14_p5c import fm  # noqa: E402


def seam_size(F, c, a, b, f, g):
    """How far one failing edge is from a quarter turn and a whole-number shift, in panels."""
    q = c.reshape(-1, 3, 2)
    at = lambda x, v: q[x, np.argmax(F[x] == v)]
    best = np.inf
    for R in fm._QUARTERS:
        t = at(g, a) - at(f, a) @ R.T
        best = min(best, max(np.abs(at(g, b) - at(f, b) @ R.T - t).max(), np.abs(t - np.round(t)).max()))
    return float(best)


def case_summary(cdir, r):
    V, F = r["V"], r["F"]
    c = p.corners_from(p.read_floats(cdir / "uv.txt", 2), p.read_ints(cdir / "fuv.txt", 3))
    fc = fm.fold_count(c)
    bad = np.r_[fc["folded"], fc["zero_area"]].astype(np.intp)
    sing = np.flatnonzero(p.read_ints(cdir / "singular.txt", 2)[:, 0] != 0)
    edges, count = np.unique(np.sort(np.stack([F, np.roll(F, -1, axis=1)], 2).reshape(-1, 2), axis=1), axis=0, return_counts=True)
    border = np.unique(edges[count == 1])
    on_sing, on_border = np.isin(F[bad], sing).any(axis=1), np.isin(F[bad], border).any(axis=1)
    out = dict(bad=len(bad), touch_singular=int(on_sing.sum()), touch_boundary=int(on_border.sum()), touch_neither=int((~on_sing & ~on_border).sum()),
               singular_on_a_bad_triangle=int(np.isin(sing, F[bad]).sum()), singular_total=len(sing),
               seam_failure_size_panels=[seam_size(F, c, *e) for e in fm.seam_check(F, c)])
    if len(bad) and len(sing):
        cen = V[F].mean(axis=1)[bad]
        area = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
        to_sing = np.linalg.norm(cen[:, None] - V[sing][None], axis=2).min(axis=1)
        out.update(to_singular_m_median=float(np.median(to_sing)), to_singular_m_max=float(to_sing.max()), bad_area_share=float(area[bad].sum() / area.sum()))
    return out


def main():
    run, plan, target = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve()
    if run in target.parents:
        raise SystemExit("the output must be outside the run folder: that folder is sealed")
    ref, files = p.reference_of(plan)
    res = {cid: case_summary(run / "cases" / cid, p.reference_case(ref, files, cid)) for cid in p.PLANS[plan]}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(run=run.name, definition=__doc__.split("\n\n")[0], cases=res), indent=1) + "\n")


if __name__ == "__main__":
    main()
