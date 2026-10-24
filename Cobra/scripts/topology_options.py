#!/usr/bin/env python3
"""Topology REVIEW material for the user (no topology is changed here).

    python scripts/topology_options.py  ->  runs/topology_review/

On the design NURBS (tests/rhino/BaseSrf.3dm):
  * umbilics: anisotropy minima with the principal line-field index on
    unclipped loops where possible (+1/2 lemon/monstar, -1/2 star);
  * curvature lines of both families traced over the whole roof at the
    target spacing h, from seeds on the two central lines;
  * line-spacing bottlenecks: where neighbouring traced lines of one family
    come closer than 0.6 h (merge / termination candidates) or spread wider
    than 1.6 h (insertion candidates).
Writes a plan-view figure, a close-up per singular zone and a JSON file.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.explore.networks import _arc_points, _tangent_at, _through  # noqa: E402
from facade_copilot.explore.reference import NurbsReference  # noqa: E402

H = 2500.0
OUT = ROOT / "runs/topology_review"


def umbilics(R):
    from scipy.ndimage import minimum_filter
    U, W = np.meshgrid(np.linspace(*R.domain[0], 614), np.linspace(*R.domain[1], 181), indexing="ij")
    fr = R.frame(U.ravel(), W.ravel())
    an = (np.abs(fr.k2 - fr.k1) / np.maximum(np.abs(fr.k1) + np.abs(fr.k2), 1e-30)).reshape(U.shape)
    loc = (an == minimum_filter(an, size=25)) & (an < 0.15)
    out = []
    for i, j in zip(*np.nonzero(loc)):
        u, v = U[i, j], W[i, j]
        idx, clipped = line_field_index(R, u, v)
        if abs(idx) > 0.25:                        # keep true singularities (index +-1/2)
            P = R(np.array([u]), np.array([v]))[0]
            out.append(dict(u=float(u), v=float(v), x=float(P[0]), y=float(P[1]), z=float(P[2]),
                            anisotropy=float(an[i, j]), index=round(float(idx) * 2) / 2, loop_clipped=bool(clipped)))
    return out, (U, W, an)


def line_field_index(R, uc, vc, rad=3.0):
    th = np.linspace(0, 2 * np.pi, 721)
    sc = (R.domain[0][1] - R.domain[0][0]) / (R.domain[1][1] - R.domain[1][0])
    uu, vv = uc + rad * sc * np.cos(th), vc + rad * np.sin(th)
    clipped = bool((uu < R.domain[0][0]).any() or (uu > R.domain[0][1]).any() or (vv < R.domain[1][0]).any()
                   or (vv > R.domain[1][1]).any())
    f = R.frame(np.clip(uu, *R.domain[0]), np.clip(vv, *R.domain[1]))
    t1 = f.Su / np.linalg.norm(f.Su, axis=1)[:, None]; t2 = np.cross(f.N, t1)
    a = np.arctan2((f.d1 * t2).sum(1), (f.d1 * t1).sum(1))
    a2 = np.unwrap(2 * a) / 2
    return (a2[-1] - a2[0]) / (2 * np.pi), clipped


def trace_families(R, window, h):
    c = np.array([0.5 * (window[0] + window[1]), 0.5 * (window[2] + window[3])])
    l1 = _through(R, window, c, 0, 150.0)
    l2 = _through(R, window, c, 1, 150.0, across=_tangent_at(R, l1, c))
    fam1 = [_through(R, window, s, 0, 150.0, across=_tangent_at(R, l2, s)) for s in _arc_points(R, l2, h)]
    fam2 = [_through(R, window, s, 1, 150.0, across=_tangent_at(R, l1, s)) for s in _arc_points(R, l1, h)]
    return fam1, fam2


def bottlenecks(R, fam, h):
    """Spacing between consecutive traced lines of one family (3D), sampled
    along each line; flags < 0.6 h and > 1.6 h."""
    from scipy.spatial import cKDTree
    P = [R(l[:, 0], l[:, 1]) for l in fam]
    flags = []
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        if len(a) < 2 or len(b) < 2:
            continue
        d, _ = cKDTree(b).query(a)
        for k in range(0, len(a), 5):
            if d[k] < 0.6 * h or d[k] > 1.6 * h:
                flags.append(dict(x=float(a[k, 0]), y=float(a[k, 1]), spacing_mm=float(d[k]),
                                  kind="converging (merge/terminate)" if d[k] < 0.6 * h else "diverging (insert)"))
    return flags


def figure(R, ums, fam1, fam2, flags, path, extent=None, title=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11, 11 if extent is None else 8))
    Ub = np.r_[np.linspace(*R.domain[0], 200), np.full(60, R.domain[0][1]), np.linspace(*R.domain[0], 200)[::-1],
               np.full(60, R.domain[0][0])]
    Vb = np.r_[np.full(200, R.domain[1][0]), np.linspace(*R.domain[1], 60), np.full(200, R.domain[1][1]),
               np.linspace(*R.domain[1], 60)[::-1]]
    B = R(Ub, Vb)
    ax.plot(B[:, 0] / 1e3, B[:, 1] / 1e3, color="0.2", lw=1.2, label="roof outline")
    for fam, col, lab in ((fam1, "#2a6fdb", "curvature lines, family 1"), (fam2, "#d9822b", "curvature lines, family 2")):
        for k, l in enumerate(fam):
            P = R(l[:, 0], l[:, 1])
            ax.plot(P[:, 0] / 1e3, P[:, 1] / 1e3, color=col, lw=0.6, alpha=0.85, label=lab if k == 0 else None)
    for kind, mk, col in (("converging (merge/terminate)", "v", "#b3261e"), ("diverging (insert)", "^", "#6b4fbb")):
        f = [q for q in flags if q["kind"] == kind]
        if f:
            ax.scatter([q["x"] / 1e3 for q in f], [q["y"] / 1e3 for q in f], s=10, marker=mk, color=col,
                       alpha=0.6, label=f"spacing {'< 0.6h' if 'conv' in kind else '> 1.6h'}: {kind}")
    for u in ums:
        mk = "*" if u["index"] < 0 else "o"
        ax.scatter(u["x"] / 1e3, u["y"] / 1e3, s=220, marker=mk, facecolor="#ffd60a", edgecolor="k", zorder=5)
        ax.annotate(f"{u['index']:+.1f}", (u["x"] / 1e3, u["y"] / 1e3), xytext=(6, 6), textcoords="offset points",
                    fontsize=9, weight="bold")
    ax.scatter([], [], s=120, marker="*", facecolor="#ffd60a", edgecolor="k", label="umbilic, index -1/2 (star)")
    ax.scatter([], [], s=80, marker="o", facecolor="#ffd60a", edgecolor="k", label="umbilic, index +1/2")
    if extent:
        ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal"); ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
    ax.set_title(title or f"Curvature-line field on BaseSrf (h = {H / 1e3:.1f} m) — review only, no topology applied")
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    R = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
    ums, _ = umbilics(R)
    print(f"{len(ums)} umbilics (index +-1/2):")
    for u in ums:
        print(f"  u={u['u']:6.1f} v={u['v']:5.1f}  xyz=({u['x'] / 1e3:6.1f},{u['y'] / 1e3:6.1f},{u['z'] / 1e3:6.1f}) m  "
              f"index {u['index']:+.1f}  aniso {u['anisotropy']:.3f}{'  (loop clipped at the edge)' if u['loop_clipped'] else ''}")
    zones = {"main (umbilic-free) u 5-200": (5.0, 200.0, 0.0, 90.257), "arched end u 200-306": (200.0, 306.6, 0.0, 90.257)}
    all_flags, lines = [], {}
    for name, win in zones.items():
        f1, f2 = trace_families(R, win, H)
        fl = bottlenecks(R, f1, H) + bottlenecks(R, f2, H)
        for q in fl:
            q["zone"] = name
        all_flags += fl
        lines[name] = (f1, f2)
        print(f"zone {name}: {len(f1)} + {len(f2)} lines traced, {len(fl)} spacing flags "
              f"({sum('conv' in q['kind'] for q in fl)} converging, {sum('div' in q['kind'] for q in fl)} diverging)")
    f1 = lines["main (umbilic-free) u 5-200"][0] + lines["arched end u 200-306"][0]
    f2 = lines["main (umbilic-free) u 5-200"][1] + lines["arched end u 200-306"][1]
    figure(R, ums, f1, f2, all_flags, OUT / "roof_curvature_lines_umbilics.png")
    arch = [u for u in ums if u["u"] > 200]
    if arch:
        xs, ys = [u["x"] / 1e3 for u in arch], [u["y"] / 1e3 for u in arch]
        figure(R, ums, f1, f2, all_flags, OUT / "zoom_arched_end_cluster.png",
               extent=(min(xs) - 12, max(xs) + 12, min(ys) - 12, max(ys) + 12),
               title="Arched-end umbilic cluster — review only")
    (OUT / "topology_review.json").write_text(json.dumps(dict(
        reference="tests/rhino/BaseSrf.3dm", spacing_mm=H, umbilics=ums,
        index_sum_arched_end=float(sum(u["index"] for u in arch)),
        spacing_flags=all_flags, note="review material only; no topology change applied"), indent=1) + "\n")


if __name__ == "__main__":
    main()
