"""Offline figure for Increment 02. Same colour roles and flatness scale as
Increment 01 (validated palette: blue = field-assisted, orange = direct)."""
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize

from . import implicit_saddle as ex
from .implicit_saddle_figures import BLUE, ORANGE, INK, INK2, GRID, SURF, LOG_LO, LOG_HI, CMAP, _style


def _mesh(ax, V, F, L, title, sub):
    vals = np.log10(np.maximum(ex.face_flatness(V, F) / L, 10.0 ** (LOG_LO - 1)))
    pc = PolyCollection([V[f][:, :2] for f in F], array=vals, cmap=CMAP,
                        norm=Normalize(LOG_LO, LOG_HI), edgecolors=SURF, linewidths=0.5)
    ax.add_collection(pc)
    ax.plot([-1, 1, 1, -1, -1], [-1, -1, 1, 1, -1], color=INK2, lw=0.8, ls="--")
    ax.set_xlim(-1.08, 1.08); ax.set_ylim(-1.08, 1.08); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(title, fontsize=9.5, weight="bold", loc="left", pad=16, color=INK)
    ax.text(0, 1.012, sub, transform=ax.transAxes, fontsize=7.8, color=INK2, va="bottom")
    return pc


def render(out, cases, geoms, L, flat_rel, phase_a, agg):
    _style()
    names = list(cases)
    fig = plt.figure(figsize=(15.5, 4.3 * len(names) + 1.2))
    gs = fig.add_gridspec(len(names), 3, width_ratios=[1, 1, 1.5], hspace=0.42, wspace=0.16,
                          top=0.935, bottom=0.03)
    pc = None
    for r, case in enumerate(names):
        c = cases[case]
        for col, (m, lab, colr) in enumerate((("direct", "direct", ORANGE), ("field", "field-assisted", BLUE))):
            ax = fig.add_subplot(gs[r, col])
            res = c["methods"][m]
            g = geoms[case][m]
            if res["accepted"]:
                d = res["retained"]
                pc = _mesh(ax, g["V_retained"], g["F"], L,
                           f"{case} · {lab}: retained @{res['retained_iteration']}",
                           f"flat/L {d['flatness_rel_L']['max']:.1e} · surface dev/L "
                           f"{d['surface_deviation_vertices_rel_L']['max']:.1e} · valid")
            else:
                d = res["terminal"]
                v = "valid" if d["validity"]["valid"] else f"INVALID ({len(d['validity']['failures'])} checks)"
                pc = _mesh(ax, g["V_terminal"], g["F"], L,
                           f"{case} · {lab}: none retained",
                           f"terminal shown · flat/L {d['flatness_rel_L']['max']:.1e} · {v}")
        ax = fig.add_subplot(gs[r, 2])
        for m, lab, colr in (("direct", "direct", ORANGE), ("field", "field-assisted", BLUE)):
            tr = np.log10(np.maximum(np.array(c["traces"][m]["flatness_rel_L"]), 10.0 ** (LOG_LO - 1)))
            it = np.arange(len(tr))
            ax.plot(it, tr, color=colr, lw=2, label=lab, solid_capstyle="round")
            bad = ~np.asarray(c["traces"][m]["valid"], bool)
            if bad.any():
                ax.scatter(it[bad], tr[bad], s=26, marker="x", color=colr, linewidths=1.3, zorder=4)
            k = c["methods"][m]["retained_iteration"]
            if k is not None:
                ax.scatter([k], [tr[k]], s=70, color=colr, edgecolors=INK, linewidths=1.0, zorder=5)
        ax.axhline(np.log10(flat_rel), color=INK2, lw=1.1, ls="--")
        ax.axvline(phase_a, color=GRID, lw=1.1)
        ax.set_ylim(LOG_LO - 0.5, LOG_HI + 0.3); ax.set_xlim(0, 61)
        ax.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.set_ylabel("log10(max flat / L)", fontsize=8)
        if r == len(names) - 1:
            ax.set_xlabel("iteration (identical budget; line at 20 = phase B start)")
        o = c["outcome"]
        ax.set_title(f"outcome: {o['outcome']}" + ("" if c["comparable"] else "  (NOT comparable)"),
                     fontsize=9.5, weight="bold", loc="left", pad=16, color=INK)
        ax.text(0, 1.012, "dot = retained iterate · x = invalid iterate · dashed = 1e-8 L target",
                transform=ax.transAxes, fontsize=7.8, color=INK2, va="bottom")
        if r == 0:
            ax.legend(frameon=False, fontsize=8, loc="upper right")
    cax = fig.add_axes([0.13, 0.952, 0.22, 0.005])
    cb = fig.colorbar(pc, cax=cax, orientation="horizontal")
    cb.set_label("log10( max vertex-to-plane distance / L )", fontsize=8, color=INK2)
    cb.ax.xaxis.set_label_position("top")
    cb.ax.xaxis.set_ticks_position("top")
    cb.outline.set_visible(False)
    fig.suptitle(f"Increment 02 — retain the first valid, flat iterate  ·  field_better in {len(agg['field_better'])}"
                 f" / direct_better in {len(agg['direct_better'])} of {agg['n_comparable_cases']} comparable cases"
                 f"  ·  retention_field_adds_value = {agg['retention_field_adds_value']}",
                 fontsize=11.5, color=INK, x=0.06, ha="left", y=0.995)
    fig.savefig(Path(out) / "comparison.png", dpi=105, bbox_inches="tight")
    plt.close(fig)


def render_from_saved(out):
    """Re-render comparison.png from metrics.json + geometry.npz (no solve)."""
    import json
    out = Path(out)
    m = json.loads((out / "metrics.json").read_text())
    z = np.load(out / "geometry.npz")
    geoms = {}
    for case in m["cases"]:
        geoms[case] = {}
        for meth in ("direct", "field"):
            key = f"{case}_{meth}_V_retained"
            geoms[case][meth] = dict(F=z[f"{case}_{meth}_F"], V_terminal=z[f"{case}_{meth}_V_terminal"],
                                     V_retained=z[key] if key in z.files else None)
    inh = m["inherited_from_increment_01"]
    render(out, m["cases"], geoms, inh["L"], inh["flat_target_rel"], inh["phase_A"]["max_iters"], m["aggregate"])
