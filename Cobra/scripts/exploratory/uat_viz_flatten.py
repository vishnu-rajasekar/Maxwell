# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
import sys, json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
U = sys.argv[1]
def obj(p):
    V, F = [], []
    for l in open(p):
        s = l.split()
        if s and s[0] == "v": V.append(list(map(float, s[1:4])))
        if s and s[0] == "f": F.append([int(x.split("/")[0]) - 1 for x in s[1:]])
    return np.array(V) * 1e-3, np.array(F)
V0, F = obj(f"{U}/out_C_tuned/candidates/baseline/mesh.obj")
V1, _ = obj(f"{U}/out_C_tuned/candidates/a+0_free_w1/mesh.obj")
c = V0.mean(0); V0 -= c; V1 -= c
mv = np.linalg.norm(V1 - V0, axis=1)
res = json.load(open(f"{U}/out_C_tuned/result.json"))
cb = [x for x in res["candidates"] if x["candidate_id"] == "baseline"][0]
cr = [x for x in res["candidates"] if x["candidate_id"] == "a+0_free_w1"][0]

fig = plt.figure(figsize=(12, 5.6), dpi=90)
fig.patch.set_facecolor("white")
axes = [fig.add_subplot(1, 2, i + 1, projection="3d") for i in range(2)]
lim = np.abs(np.r_[V0, V1]).max(0)
def draw(ax, V, title, sub, color, ghost=None):
    ax.cla()
    if ghost is not None:
        ax.add_collection3d(Poly3DCollection(ghost[F], facecolor=(0, 0, 0, 0), edgecolor=(0.6, 0.6, 0.6, 0.5), lw=0.5, linestyle="--"))
    ax.add_collection3d(Poly3DCollection(V[F], facecolor=color, edgecolor="k", lw=0.4, alpha=0.9))
    ax.set_xlim(-lim[0], lim[0]); ax.set_ylim(-lim[1], lim[1]); ax.set_zlim(-4, 4)
    ax.set_box_aspect((lim[0], lim[1], 4)); ax.set_axis_off()
    ax.set_title(title, fontsize=13, fontweight="bold", pad=0)
    ax.text2D(0.5, 0.02, sub, transform=ax.transAxes, ha="center", fontsize=9.5)
def frame(i):
    az = -60 + 120 * np.sin(2 * np.pi * i / 60) / 2
    draw(axes[0], V0, "Design (as drawn)", f"height range {np.ptp(V0[:,2]):.2f} m   ·   {cb['panels_passing']}/88 panels pass (flatness)", (0.55, 0.7, 0.9))
    draw(axes[1], V1, "Explore: \"Recommended … FEASIBLE\"",
         f"height range {np.ptp(V1[:,2]):.2f} m   ·   {cr['panels_passing']}/88 pass   ·   vertices moved up to {mv.max():.1f} m\n"
         "surface deviation: NOT ASSESSED (no limit set by default)   ·   dashed = original design", (0.95, 0.55, 0.45), ghost=V0)
    for ax in axes: ax.view_init(elev=18, azim=az)
    fig.suptitle("Stand-in saddle, 30° grid: with free boundary and low proximity, Explore 'recommends' a flattened roof",
                 fontsize=11.5)
    return []
frame(0); fig.savefig(f"{U}/recommend_flattened.png", bbox_inches="tight")
FuncAnimation(fig, frame, frames=60).save(f"{U}/recommend_flattened.gif", writer=PillowWriter(fps=12))
print("ok", mv.max())
