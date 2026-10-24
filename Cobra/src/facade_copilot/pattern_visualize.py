"""Visual reports for pattern exploration: geometry, plots, and a viewer."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np

# matplotlib is needed only by the static plots; the HTML viewer must also
# work inside Rhino's Python, where matplotlib is not installed.
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
except ImportError:  # pragma: no cover - exercised on Rhino's Python
    matplotlib = None


def _need_matplotlib():
    if matplotlib is None:
        raise ImportError("matplotlib is required for static plots (the HTML viewer does not need it)")

from .panel_quality import panel_quality
from .pattern_explorer import PatternCandidate


def _fit_axes(ax, V):
    lo, hi = V.min(axis=0), V.max(axis=0)
    span = np.maximum(hi - lo, 1e-9)
    pad = 0.04 * span
    ax.set_xlim(lo[0] - pad[0], hi[0] + pad[0])
    ax.set_ylim(lo[1] - pad[1], hi[1] + pad[1])
    ax.set_zlim(lo[2] - pad[2], hi[2] + pad[2])
    ax.set_box_aspect(span)
    ax.view_init(elev=32, azim=-58)
    ax.set_axis_off()


def plot_candidate_atlas(candidates: Sequence[PatternCandidate], path,
                         max_candidates: int = 12):
    """Oval-style geometry atlas, with faces colored by fabrication error."""
    _need_matplotlib()
    ranked = sorted(candidates, key=lambda c: (
        not c.pareto, -c.metrics["buildable_fraction"],
        c.metrics["rms_mm_mean"], c.metrics["envelope_mm_p95"]))
    shown = ranked[:max_candidates]
    cols = min(4, max(1, len(shown)))
    rows = int(np.ceil(len(shown) / cols))
    fig = plt.figure(figsize=(4.2 * cols, 3.8 * rows))
    vmax = max((panel_quality(c.vertices, c.faces).rms_mm.max() for c in shown),
               default=1.0)
    norm = Normalize(0.0, max(vmax, 1e-9))
    cmap = plt.get_cmap("inferno")
    for index, candidate in enumerate(shown, 1):
        ax = fig.add_subplot(rows, cols, index, projection="3d")
        rms = panel_quality(candidate.vertices, candidate.faces).rms_mm
        collection = Poly3DCollection(
            candidate.vertices[candidate.faces],
            facecolors=cmap(norm(rms)), edgecolors=(0.08, 0.08, 0.08, 0.65),
            linewidths=0.24)
        ax.add_collection3d(collection)
        _fit_axes(ax, candidate.vertices)
        tag = "PARETO" if candidate.pareto else ""
        ax.text2D(0.5, 0.96,
            f"{candidate.candidate_id}  {tag}\n"
            f"flat {candidate.metrics['rms_mm_mean']:.1f} mm | "
            f"build {100*candidate.metrics['buildable_fraction']:.0f}%\n"
            f"env p95 {candidate.metrics['envelope_mm_p95']:.0f} mm | "
            f"defl {candidate.metrics['max_deflection_mm']:.1f} mm",
            fontsize=9, ha="center", va="top", transform=ax.transAxes)
    scalar = ScalarMappable(norm=norm, cmap=cmap)
    scalar.set_array([])
    fig.colorbar(scalar, ax=fig.axes, fraction=0.015, pad=0.015,
                 label="panel out-of-plane RMS (mm)")
    fig.suptitle("Quad-grid alternatives: geometry and fabrication error",
                 fontsize=15, y=0.99)
    fig.subplots_adjust(left=0.01, right=0.88, bottom=0.02, top=0.91,
                        wspace=0.02, hspace=0.16)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def plot_tradeoffs(candidates: Sequence[PatternCandidate], path):
    """Metric plots kept separate so trade-offs remain visible."""
    _need_matplotlib()
    x = np.asarray([c.metrics["rms_mm_mean"] for c in candidates])
    env = np.asarray([c.metrics["envelope_mm_p95"] for c in candidates])
    reg = np.asarray([c.metrics["edge_length_cv"] for c in candidates])
    energy = np.asarray([c.metrics["strain_energy_J"] for c in candidates])
    build = np.asarray([c.metrics["buildable_fraction"] for c in candidates])
    pareto = np.asarray([c.pareto for c in candidates])
    labels = [c.candidate_id for c in candidates]
    pareto_indices = np.flatnonzero(pareto)
    pareto_tags = {int(index): f"P{rank + 1}"
                   for rank, index in enumerate(pareto_indices)}

    fig, axes = plt.subplots(1, 3, figsize=(17, 5.4), layout="constrained")
    pairs = [
        (x, env, "Mean panel flatness (mm)", "Envelope deviation p95 (mm)"),
        (x, energy, "Mean panel flatness (mm)", "Frame strain energy (J)"),
        (reg, energy, "Edge-length coefficient of variation", "Frame strain energy (J)"),
    ]
    for ax, (xx, yy, xlabel, ylabel) in zip(axes, pairs):
        finite = np.isfinite(xx) & np.isfinite(yy)
        scatter = ax.scatter(xx[finite], yy[finite], c=build[finite], cmap="viridis",
                             vmin=0, vmax=1, s=np.where(pareto[finite], 120, 55),
                             edgecolors=np.where(pareto[finite], "magenta", "#333333"),
                             linewidths=np.where(pareto[finite], 2.2, 0.6), zorder=3)
        for i in np.flatnonzero(finite & pareto):
            ax.annotate(pareto_tags[int(i)], (xx[i], yy[i]), xytext=(4, 4),
                        textcoords="offset points", fontsize=8, weight="bold")
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.22)
    fig.colorbar(scatter, ax=axes, fraction=0.018, pad=0.02,
                 label="buildable panel fraction")
    handles = [Line2D([], [], linestyle="none", label=f"{pareto_tags[int(i)]}: {labels[i]}")
               for i in pareto_indices]
    fig.legend(handles=handles, loc="outside lower center", ncol=3,
               handlelength=0, handletextpad=0, fontsize=8)
    fig.suptitle("Fabrication / geometry / statics trade-offs (magenta = Pareto)")
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def write_interactive_html(candidates: Sequence[PatternCandidate], path):
    """Write a dependency-free canvas viewer with candidate switching."""
    payload = [candidate.json_dict(include_geometry=True) for candidate in candidates]
    data = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    html = """<!doctype html>
<html><head><meta charset="utf-8"><title>Cobra pattern explorer</title>
<style>
html,body{margin:0;height:100%;font:14px system-ui;background:#f4f4f2;color:#171717}
#app{display:grid;grid-template-columns:1fr 310px;height:100%}canvas{width:100%;height:100%;cursor:grab}
aside{padding:18px;background:white;border-left:1px solid #ccc;overflow:auto}select{width:100%;padding:8px}
.pareto{color:#d000d0;font-weight:700}.metric{display:flex;justify-content:space-between;border-bottom:1px solid #eee;padding:6px 0}
small{color:#666}h2{margin:10px 0 4px}button{padding:6px 10px;margin-top:10px}
</style></head><body><div id="app"><canvas id="view"></canvas><aside>
<h2>Pattern candidate</h2><select id="pick"></select><div id="status"></div><div id="metrics"></div>
<button id="reset">Reset view</button><p><small>Drag to orbit. Wheel to zoom. Face color is warmer for higher out-of-plane deviation. Metrics are comparative, not a structural code check.</small></p>
</aside></div><script>
const candidates=__DATA__,canvas=document.querySelector('#view'),ctx=canvas.getContext('2d'),pick=document.querySelector('#pick');
let rx=-0.72,ry=0.55,zoom=1,drag=false,last=[0,0],current=0;
candidates.forEach((c,i)=>{let o=document.createElement('option');o.value=i;o.textContent=c.candidate_id+(c.status?' — '+c.status:(c.pareto?' [PARETO]':''));pick.appendChild(o)});
function rms(face,V){let p=face.map(i=>V[i]),c=[0,0,0];p.forEach(q=>q.forEach((v,j)=>c[j]+=v/4));let a=p[1].map((v,j)=>v-p[0][j]),b=p[2].map((v,j)=>v-p[0][j]);let n=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],nn=Math.hypot(...n)||1;n=n.map(v=>v/nn);return 1000*Math.sqrt(p.reduce((s,q)=>s+(q.reduce((z,v,j)=>z+(v-c[j])*n[j],0))**2,0)/4)}
function project(V){let co=Math.cos(ry),so=Math.sin(ry),cx=Math.cos(rx),sx=Math.sin(rx),P=V.map(p=>{let x=co*p[0]+so*p[2],z=-so*p[0]+co*p[2],y=cx*p[1]-sx*z;z=sx*p[1]+cx*z;return[x,y,z]});let lo=[Infinity,Infinity],hi=[-Infinity,-Infinity];P.forEach(p=>{for(let j=0;j<2;j++){lo[j]=Math.min(lo[j],p[j]);hi[j]=Math.max(hi[j],p[j])}});let scale=.84*Math.min(canvas.width/(hi[0]-lo[0]||1),canvas.height/(hi[1]-lo[1]||1))*zoom,c=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2];return P.map(p=>[canvas.width/2+(p[0]-c[0])*scale,canvas.height/2-(p[1]-c[1])*scale,p[2]])}
function draw(){let d=devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight;if(canvas.width!=w*d||canvas.height!=h*d){canvas.width=w*d;canvas.height=h*d}ctx.clearRect(0,0,canvas.width,canvas.height);let c=candidates[current],P=project(c.vertices),faces=c.faces.map((f,fi)=>({f,fi,z:f.reduce((s,i)=>s+P[i][2],0)/4,e:rms(f,c.vertices)})).sort((a,b)=>a.z-b.z);faces.forEach(o=>{let t=Math.min(o.e/40,1),r=Math.round(45+210*t),g=Math.round(160-100*t),b=Math.round(200-150*t);ctx.beginPath();o.f.forEach((i,k)=>k?ctx.lineTo(P[i][0],P[i][1]):ctx.moveTo(P[i][0],P[i][1]));ctx.closePath();ctx.fillStyle=`rgba(${r},${g},${b},.72)`;ctx.fill();let bad=c.panel_fail&&c.panel_fail[o.fi];ctx.strokeStyle=bad?'rgba(200,20,20,.95)':'rgba(20,20,20,.48)';ctx.lineWidth=(bad?1.6:.6)*d;ctx.stroke()})}
function update(){current=+pick.value;let c=candidates[current],m=c.metrics;if(c.display){document.querySelector('#status').innerHTML='<p class="'+(c.pareto?'pareto':'')+'">'+c.status+'</p><p><small>Red outline = panel fails a fabrication limit.</small></p>';document.querySelector('#metrics').innerHTML=c.display.map(r=>`<div class="metric"><span>${r[0]}</span><b>${r[1]}</b></div>`).join('');draw();return}document.querySelector('#status').innerHTML=c.pareto?'<p class="pareto">Pareto-efficient</p>':'<p>Dominated alternative</p>';let rows=[['UV rotation',c.angle_deg+' deg'],['edge target weight',c.edge_target_weight],['flatness mean',m.rms_mm_mean.toFixed(2)+' mm'],['buildable panels',(100*m.buildable_fraction).toFixed(1)+'%'],['envelope p95',m.envelope_mm_p95.toFixed(1)+' mm'],['edge variation',m.edge_length_cv.toFixed(3)],['fairness',m.fairness.toFixed(4)],['strain energy',m.statics_ok?m.strain_energy_J.toPrecision(4)+' J':'failed'],['max deflection',m.statics_ok?m.max_deflection_mm.toFixed(2)+' mm':'failed']];document.querySelector('#metrics').innerHTML=rows.map(r=>`<div class="metric"><span>${r[0]}</span><b>${r[1]}</b></div>`).join('');draw()}
pick.onchange=update;document.querySelector('#reset').onclick=()=>{rx=-.72;ry=.55;zoom=1;draw()};canvas.onpointerdown=e=>{drag=true;last=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)};canvas.onpointerup=()=>drag=false;canvas.onpointermove=e=>{if(!drag)return;ry+=(e.clientX-last[0])*.008;rx+=(e.clientY-last[1])*.008;last=[e.clientX,e.clientY];draw()};canvas.onwheel=e=>{e.preventDefault();zoom*=Math.exp(-e.deltaY*.001);draw()};window.onresize=draw;update();
</script></body></html>""".replace("__DATA__", data)
    Path(path).write_text(html)
