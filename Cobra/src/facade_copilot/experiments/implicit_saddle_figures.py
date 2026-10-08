"""Offline figures for Increment 01. Matplotlib only, no network.

Colour roles (validated with the dataviz skill's validator, light mode,
all-pairs): blue = field-assisted / adjusted field, orange = direct /
supplied field, aqua = coordinate control. Aqua is below 3:1 contrast on
the surface, so every line also carries a direct label. Flatness uses one
sequential ramp (cividis) on log10(max vertex-to-plane distance / L), with
the same limits in every panel so panels are directly comparable.
"""
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from . import implicit_saddle as ex

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
LOG_LO, LOG_HI = -16.0, -2.0
CMAP = "cividis"


def _style():
    plt.rcParams.update({
        "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID,
        "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})


def _logflat(V, F, L):
    return np.log10(np.maximum(ex.face_flatness(V, F) / L, 10.0 ** (LOG_LO - 1)))


def _title(ax, title, sub):
    ax.set_title(title, fontsize=10.5, weight="bold", loc="left", pad=20, color=INK)
    ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=8.2, color=INK2, va="bottom")


def _plan(ax, V, F, L, title, sub):
    vals = _logflat(V, F, L)
    pc = PolyCollection([V[f][:, :2] for f in F], array=vals, cmap=CMAP,
                        norm=Normalize(LOG_LO, LOG_HI), edgecolors=SURF, linewidths=0.5)
    ax.add_collection(pc)
    lo, hi = ex.DOMAIN
    ax.plot([lo, hi, hi, lo, lo], [lo, lo, hi, hi, lo], color=INK2, lw=0.9, ls="--")
    ax.set_xlim(lo - 0.08, hi + 0.08); ax.set_ylim(lo - 0.08, hi + 0.08)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    _title(ax, title, sub)
    return pc


def render_all(out, nets, pre, runs, L, flat_rel, phase_a_iters, fc, decision, adjust_fn, a):
    _style()
    out = Path(out)
    fig = plt.figure(figsize=(16, 15.5))
    gs = fig.add_gridspec(3, 3, hspace=0.36, wspace=0.12, height_ratios=[1, 1, 0.9])

    # (0,0) field: supplied vs adjusted directions over the supplied defect
    ax = fig.add_subplot(gs[0, 0])
    g = np.linspace(-1, 1, 41)
    X, Y = np.meshgrid(g, g, indexing="ij")
    P = ex.S_point(X.ravel(), Y.ravel(), a)
    D1, D2 = ex.supplied_field(X.ravel(), Y.ravel(), a)
    res = ex.conjugacy_residual(P, D1, D2, a).residual.reshape(41, 41)
    im = ax.imshow(res.T, origin="lower", extent=(-1, 1, -1, 1), cmap="Greys", vmin=0, vmax=0.6, alpha=0.55)
    gq = np.linspace(-0.9, 0.9, 10)
    Xq, Yq = np.meshgrid(gq, gq, indexing="ij")
    Pq = ex.S_point(Xq.ravel(), Yq.ravel(), a)
    S1, S2 = ex.supplied_field(Xq.ravel(), Yq.ravel(), a)
    adj = adjust_fn(Pq, S1, S2)
    seg = 0.075
    for U, col, lw in ((S1, ORANGE, 1.6), (S2, ORANGE, 1.6), (adj.U, BLUE, 1.6), (adj.W, BLUE, 1.6)):
        d = U[:, :2] / np.linalg.norm(U[:, :2], axis=1, keepdims=True) * seg
        c = Pq[:, :2]
        ax.add_collection(LineCollection(np.stack([c - d, c + d], 1), colors=col, linewidths=lw,
                                         capstyle="round"))
    ax.set_xlim(-1.08, 1.08); ax.set_ylim(-1.08, 1.08); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    v = fc["values"]
    _title(ax, "Direction fields",
           f"orange supplied (rms defect {v['supplied_residual']['rms']:.3f})  ·  "
           f"blue adjusted ({v['adjusted_residual']['rms']:.1e})")
    cb = fig.colorbar(im, ax=ax, shrink=0.62, pad=0.01)
    cb.set_label("supplied conjugacy defect", color=INK2, fontsize=8); cb.outline.set_visible(False)

    def sub(k, when):
        d = (pre[k] if when == "pre" else runs[k]["post"])
        nf = len(d["validity"]["failures"])
        ok = "valid" if d["validity"]["valid"] else f"INVALID ({nf} validity checks failed)"
        return (f"{d['n_faces']} faces · max flat/L {d['flatness_rel_L']['max']:.1e} · {ok}")

    _plan(fig.add_subplot(gs[0, 1]), nets["supplied"][0].V, nets["supplied"][0].F, L,
          "Supplied network (integrated, before)", sub("supplied", "pre"))
    pc = _plan(fig.add_subplot(gs[0, 2]), nets["adjusted"][0].V, nets["adjusted"][0].F, L,
               "Field-adjusted network (integrated, before)", sub("adjusted", "pre"))
    _plan(fig.add_subplot(gs[1, 0]), nets["control"][0].V, nets["control"][0].F, L,
          "Coordinate control (known conjugate net)", sub("control", "pre"))
    _plan(fig.add_subplot(gs[1, 1]), runs["supplied"]["V"], nets["supplied"][0].F, L,
          "Direct planarization of supplied", sub("supplied", "post"))
    _plan(fig.add_subplot(gs[1, 2]), runs["adjusted"]["V"], nets["adjusted"][0].F, L,
          "Planarization of field-adjusted", sub("adjusted", "post"))
    cax = fig.add_axes([0.915, 0.42, 0.010, 0.22])
    cb = fig.colorbar(pc, cax=cax)
    cb.set_label("log10( max vertex-to-plane distance / L )", color=INK2, fontsize=8)
    cb.outline.set_visible(False)

    # (2, 0:2) convergence
    ax = fig.add_subplot(gs[2, 0:2])
    tgt = np.log10(flat_rel)
    ends = []
    for k, col, name in (("supplied", ORANGE, "direct"), ("adjusted", BLUE, "field-assisted"),
                         ("control", AQUA, "control")):
        tr = np.log10(np.maximum(np.array(runs[k]["trace_max_flatness"]) / L, 10.0 ** (LOG_LO - 1)))
        it = np.arange(len(tr))
        ax.plot(it, tr, color=col, lw=2, solid_capstyle="round", label=name)
        bad = ~np.asarray(runs[k].get("trace_valid", [True] * len(tr)), bool)
        if bad.any():
            ax.scatter(it[bad], tr[bad], s=34, marker="x", color=col, linewidths=1.4, zorder=4)
        ends.append([tr[-1], name, it[-1]])
    # spread end labels so near-equal finals do not overprint
    ends.sort(key=lambda e: e[0])
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i - 1][0] < 0.7:
            ends[i][0] = ends[i - 1][0] + 0.7
    for yv, name, xv in ends:
        ax.text(xv + 0.8, yv, name, color=INK, fontsize=8.5, va="center")
    ax.axhline(tgt, color=INK2, lw=1.2, ls="--")
    ax.text(0.5, tgt + 0.35, f"acceptance target {flat_rel:.0e} L", color=INK2, fontsize=8.2)
    ax.axvline(phase_a_iters, color=GRID, lw=1.2)
    ax.text(phase_a_iters + 0.5, LOG_HI - 0.6,
            "phase B: no fairness, no proximity\n(same for both)", color=INK2, fontsize=8, va="top")
    ax.set_xlim(0, len(tr) + 9); ax.set_ylim(LOG_LO - 0.5, LOG_HI + 0.3)
    ax.set_xlabel("iteration (identical budget)"); ax.set_ylabel("log10( max flatness / L )")
    ax.grid(True, color=GRID, lw=0.7); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, loc="upper right", fontsize=8.5)
    _title(ax, "Convergence, measured independently of solver normals",
           "each point re-runs the same algorithm truncated there  ·  x = geometrically INVALID output")

    # (2,2) summary
    ax = fig.add_subplot(gs[2, 2]); ax.axis("off")
    rd, rf = runs["supplied"]["post"], runs["adjusted"]["post"]

    def row(lbl, a_, b_):
        return f"{lbl:<26s}{a_:>14s}{b_:>14s}"

    lines = [row("", "direct", "field"),
             row("accepted PQ", str(rd["accepted_pq"]), str(rf["accepted_pq"])),
             row("valid", str(rd["validity"]["valid"]), str(rf["validity"]["valid"])),
             row("max flatness / L", f"{rd['flatness_rel_L']['max']:.2e}", f"{rf['flatness_rel_L']['max']:.2e}"),
             row("max surface dev / L", f"{rd['surface_deviation_vertices_rel_L']['max']:.2e}",
                 f"{rf['surface_deviation_vertices_rel_L']['max']:.2e}"),
             row("intent dev, mean deg",
                 f"{0.5*(rd['direction_error_vs_supplied_intent_deg']['family1_mean_deg']+rd['direction_error_vs_supplied_intent_deg']['family2_mean_deg']):.2f}",
                 f"{0.5*(rf['direction_error_vs_supplied_intent_deg']['family1_mean_deg']+rf['direction_error_vs_supplied_intent_deg']['family2_mean_deg']):.2f}"),
             row("min edge / h", f"{rd['validity']['min_edge']/nets['supplied'][0].h:.3f}",
                 f"{rf['validity']['min_edge']/nets['adjusted'][0].h:.3f}"),
             row("aspect max", f"{rd['validity']['aspect_max']:.2f}", f"{rf['validity']['aspect_max']:.2f}"),
             row("fairness mean", f"{rd['fairness']['mean']:.4f}", f"{rf['fairness']['mean']:.4f}"),
             row("coverage", f"{rd['validity']['coverage']:.3f}", f"{rf['validity']['coverage']:.3f}"),
             row("iterations", f"{runs['supplied']['iters_A']}+{runs['supplied']['iters_B']}",
                 f"{runs['adjusted']['iters_A']}+{runs['adjusted']['iters_B']}"),
             "",
             f"valid-at-target its: direct {decision['iterations_to_valid_target']['direct']}"
             f", field {decision['iterations_to_valid_target']['field']}",
             f"convergence  -> {decision['convergence_winner']}",
             f"surface fid. -> {decision['surface_fidelity_winner']}",
             f"intent       -> {decision['intent_retention_winner']}",
             f"field adds value: {decision['field_adds_value']}"]
    ax.text(0, 1.0, "\n".join(lines), va="top", family="monospace", fontsize=8.6, color=INK, linespacing=1.55)
    ax.set_title("Matched-budget comparison", fontsize=10.5, weight="bold", loc="left", pad=20, color=INK)

    fig.savefig(out / "comparison.png", dpi=125, bbox_inches="tight")
    plt.close(fig)

    # 3D views
    fig = plt.figure(figsize=(15, 11.5))
    items = [("supplied", "pre", "Supplied network, before"), ("adjusted", "pre", "Field-adjusted network, before"),
             ("supplied", "post", "Direct planarization"), ("adjusted", "post", "Field-assisted planarization")]
    cmap = plt.get_cmap(CMAP)
    for i, (k, when, ttl) in enumerate(items):
        ax = fig.add_subplot(2, 2, i + 1, projection="3d")
        n = nets[k][0]
        V = n.V if when == "pre" else runs[k]["V"]
        vals = (_logflat(V, n.F, L) - LOG_LO) / (LOG_HI - LOG_LO)
        coll = Poly3DCollection([V[f] for f in n.F], facecolors=cmap(np.clip(vals, 0, 1)),
                                edgecolors=INK2, linewidths=0.25)
        ax.add_collection3d(coll)
        ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_zlim(-0.5, 0.5)
        ax.set_box_aspect((1, 1, 0.45)); ax.view_init(elev=26, azim=-58)
        ax.set_xticks([-1, 0, 1]); ax.set_yticks([-1, 0, 1]); ax.set_zticks([-0.25, 0, 0.25])
        d = pre[k] if when == "pre" else runs[k]["post"]
        ax.set_title(f"{ttl}\nmax flat/L {d['flatness_rel_L']['max']:.1e} · "
                     f"max surface dev/L {d['surface_deviation_vertices_rel_L']['max']:.1e}",
                     fontsize=9.5, color=INK)
    fig.suptitle("Increment 01 — geometry (colour = log10 flatness / L, same scale as comparison.png)",
                 fontsize=11, color=INK, y=0.98)
    fig.savefig(out / "geometry_3d.png", dpi=110, bbox_inches="tight")
    plt.close(fig)
