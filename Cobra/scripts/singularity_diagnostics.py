#!/usr/bin/env python3
"""Diagnostic inspection (DESIGN_DECISIONS.md, "Before interpreting these options"):

    python scripts/singularity_diagnostics.py  ->  runs/increment08_preflight/singularities.json

For every reported singular point of the principal line field on BaseSrf:
  * detection by the absolute separation |k1 - k2| (the earlier relative
    anisotropy misses flat points where k1, k2 have opposite tiny signs);
  * index stability: the line-field index on loops of 0.5-4 m radius;
  * curvature magnitudes (k1, k2, max |k|) and their separation |k1 - k2|,
    reported separately (small curvature and an ill-conditioned direction
    field are different facts);
  * direction-field conditioning: the largest principal-direction change
    between points one target panel (2.5 m) apart on a ring around the point;
  * the quad-mesh valence options matching the measured index under the
    convention index(valence v) = (4 - v) / 4;
  * a boundary budget: the index on a loop just inside the roof outline
    must equal the sum of the enclosed detected indices (a completeness
    check on the detection).
No geometry is changed and nothing is solved.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from facade_copilot.explore.reference import NurbsReference  # noqa: E402

OUT = ROOT / "runs/increment08_preflight"
H = 2500.0


def _rot_index(R, uu, vv):
    """Rotation of d1 relative to the S_u frame along a closed chart loop, / 2 pi."""
    f = R.frame(uu, vv)
    t1 = f.Su / np.linalg.norm(f.Su, axis=1)[:, None]; t2 = np.cross(f.N, t1)
    a = np.arctan2((f.d1 * t2).sum(1), (f.d1 * t1).sum(1))
    d = np.diff(2 * a)
    d = (d + np.pi) % (2 * np.pi) - np.pi          # line field: angle modulo pi, doubled
    return float(d.sum() / 2 / (2 * np.pi)), float(np.abs(d).max())


def loop_index(R, u, v, rad_m):
    """Index on a near-circular 3D loop of radius ~rad_m around (u, v)."""
    fr = R.frame(np.array([u]), np.array([v]))
    su, sv = np.linalg.norm(fr.Su[0]), np.linalg.norm(fr.Sv[0])
    th = np.linspace(0, 2 * np.pi, 1441)
    uu, vv = u + rad_m * 1e3 / su * np.cos(th), v + rad_m * 1e3 / sv * np.sin(th)
    inside = bool((uu >= R.domain[0][0]).all() and (uu <= R.domain[0][1]).all()
                  and (vv >= R.domain[1][0]).all() and (vv <= R.domain[1][1]).all())
    i, jump = _rot_index(R, np.clip(uu, *R.domain[0]), np.clip(vv, *R.domain[1]))
    return i, inside, jump


def detect(R, nu, nv, win, measure="separation"):
    """Candidate umbilics: local minima of the ABSOLUTE separation |k1 - k2|
    (the umbilic condition), or of the relative anisotropy used by
    topology_options.py. The relative measure is ~1 at flat points where k1
    and k2 have opposite tiny signs, so it misses some of them."""
    from scipy.ndimage import minimum_filter
    U, W = np.meshgrid(np.linspace(*R.domain[0], nu), np.linspace(*R.domain[1], nv), indexing="ij")
    fr = R.frame(U.ravel(), W.ravel())
    sep = np.abs(fr.k2 - fr.k1).reshape(U.shape) * 1e3            # 1/m
    an = (np.abs(fr.k2 - fr.k1) / np.maximum(np.abs(fr.k1) + np.abs(fr.k2), 1e-30)).reshape(U.shape)
    m, thr = (sep, 2e-3) if measure == "separation" else (an, 0.15)
    loc = (m == minimum_filter(m, size=win)) & (m < thr)
    return np.stack([U[loc], W[loc]], 1)


def refine(R, u, v, half=1.5, n=61):
    U, W = np.meshgrid(np.linspace(u - half, u + half, n), np.linspace(v - half, v + half, n), indexing="ij")
    U = np.clip(U, *R.domain[0]); W = np.clip(W, *R.domain[1])
    f = R.frame(U.ravel(), W.ravel())
    k = int(np.argmin(np.abs(f.k1 - f.k2)))
    return float(U.ravel()[k]), float(W.ravel()[k])


def conditioning(R, u, v, rad_m=H * 1e-3):
    """Max angle (deg) between principal line directions at ring points one
    panel apart (line field: angle modulo 180)."""
    fr0 = R.frame(np.array([u]), np.array([v]))
    su, sv = np.linalg.norm(fr0.Su[0]), np.linalg.norm(fr0.Sv[0])
    n = max(8, int(np.ceil(2 * np.pi * rad_m / (H * 1e-3))))
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    uu = np.clip(u + rad_m * 1e3 / su * np.cos(th), *R.domain[0]); vv = np.clip(v + rad_m * 1e3 / sv * np.sin(th), *R.domain[1])
    f = R.frame(uu, vv)
    d = f.d1
    c = np.abs((d * np.roll(d, -1, axis=0)).sum(1))
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))).max())


def describe(R, u, v):
    fr = R.frame(np.array([u]), np.array([v]))
    k1, k2 = float(fr.k1[0]) * 1e3, float(fr.k2[0]) * 1e3          # 1/m
    P = R(np.array([u]), np.array([v]))[0]
    idx = {}
    for rad in (0.5, 1.0, 2.0, 4.0):
        i, inside, jump = loop_index(R, u, v, rad)
        idx[f"r{rad:g}m"] = dict(index=round(i, 3), loop_inside_domain=inside, max_step_rad=round(jump, 3))
    small = [round(2 * idx[k]["index"]) / 2 for k in ("r0.5m", "r1m")]
    return dict(u=u, v=v, x_m=float(P[0]) / 1e3, y_m=float(P[1]) / 1e3, z_m=float(P[2]) / 1e3, k1_per_m=k1, k2_per_m=k2,
                kmax_per_m=max(abs(k1), abs(k2)), separation_per_m=abs(k1 - k2),
                index_by_loop_radius=idx, index=small[1] if small[0] == small[1] else None,
                small_loops_agree=small[0] == small[1],
                direction_change_deg_between_ring_points_1_panel_apart=conditioning(R, u, v))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    R = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
    rev = json.loads((ROOT / "runs/topology_review/topology_review.json").read_text())
    reported = [(s["u"], s["v"]) for s in rev["umbilics"]]
    cand = detect(R, 614, 181, 25, "separation")
    refined = []
    for u, v in list(cand) + reported:
        u, v = refine(R, u, v)
        if all(np.hypot(u - a, v - b) > 1.0 for a, b in refined):
            refined.append((u, v))
    rows = [describe(R, u, v) for u, v in refined]
    for r in rows:
        r["previously_reported"] = any(np.hypot(r["u"] - a, r["v"] - b) < 2.0 for a, b in reported)
        r["singular"] = bool(r["index"]) and r["small_loops_agree"]
        r["kind"] = ("not singular" if not r["singular"] else
                     "near-flat (|k| < 2e-3 /m)" if r["kmax_per_m"] < 2e-3 else "curved umbilic")
        m = r["index"] or 0.0
        r["valence_options"] = {-0.5: "one valence-6 vertex (odd valences swap principal families; see research_notes/mcneel_pq_conical_threads.md)",
                                0.5: "valence 2 (degenerate): place on a seam, boundary or non-circular zone"}.get(
            m, "regular (no irregular vertex required)")
    # boundary budget: loop inset from the outline
    (u0, u1), (v0, v1) = R.domain
    eu, ev = 0.5, 0.5
    n = 6000
    uu = np.r_[np.linspace(u0 + eu, u1 - eu, n), np.full(n, u1 - eu), np.linspace(u1 - eu, u0 + eu, n), np.full(n, u0 + eu)]
    vv = np.r_[np.full(n, v0 + ev), np.linspace(v0 + ev, v1 - ev, n), np.full(n, v1 - ev), np.linspace(v1 - ev, v0 + ev, n)]
    total, jump = _rot_index(R, uu, vv)
    enclosed = sum((r["index"] or 0.0) for r in rows if r["singular"] and u0 + eu < r["u"] < u1 - eu and v0 + ev < r["v"] < v1 - ev)
    budget = dict(outline_inset_loop_index=round(total, 3), loop_max_step_rad=round(jump, 3),
                  sum_enclosed_singular=enclosed, consistent=abs(total - enclosed) < 0.1)
    rows.sort(key=lambda r: r["u"])
    for r in rows:
        print(f"({r['x_m']:6.1f},{r['y_m']:6.1f}) u {r['u']:6.1f} v {r['v']:5.1f} {r['kind']:26s} idx {r['index']} "
              f"{ {k: d['index'] for k, d in r['index_by_loop_radius'].items()} } |k|max {r['kmax_per_m']:.4f} "
              f"sep {r['separation_per_m']:.1e}/m dir-change {r['direction_change_deg_between_ring_points_1_panel_apart']:.0f} deg "
              f"reported={r['previously_reported']}")
    print("boundary budget:", budget)
    (OUT / "singularities.json").write_text(json.dumps(dict(
        reference="tests/rhino/BaseSrf.3dm",
        convention="line-field index = rotation of d1 / 2pi on a loop (doubled angle, wrapped steps); quad valence v has index (4 - v)/4",
        detector="local minima of |k1 - k2| (614 x 181 grid, window 25, < 2e-3 /m) plus the 8 previously reported points, each refined to the minimum of |k1 - k2| within 1.5 parameter units",
        points=rows, boundary_budget=budget, note="diagnostic inspection only; no geometry changed"), indent=1) + "\n")


if __name__ == "__main__":
    main()
