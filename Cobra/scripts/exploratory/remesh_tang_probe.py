# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
"""Field-generated topology (Rhino QuadRemesh) -> Tang hybrid solver, full roof. Exploratory."""
import json, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np
COBRA = Path("/Users/apple/Desktop/DEV/maxwell/Cobra")
sys.path.insert(0, str(COBRA / "src")); sys.path.insert(0, str(COBRA / "scripts"))
from facade_copilot.explore.reference import NurbsReference
from facade_copilot.planarize.tang_hybrid import HybridConfig, circularity_residuals, solve_hybrid
from facade_copilot.planarity import planarity_residuals
from facade_copilot.workflow.export import _write_obj
from increment07_rescore import read_obj
from increment08_boundary_2x2 import GATES, measure

D = Path(sys.argv[1]); TAG = sys.argv[2]; CIRC = len(sys.argv) > 3 and sys.argv[3] == "circular"
R = NurbsReference.from_3dm(COBRA / "tests/rhino/BaseSrf.3dm")
_src = D / "quadremesh_recovered.json" if (D / "quadremesh_recovered.json").exists() else D / "quadremesh.json"
data = json.load(open(_src)); data = data.get("meshes", data)[TAG]
V0 = np.array(data["V"], float); F = np.array(data["F"], int)
assert F.shape[1] == 4, "quads only"

# --- orientation: faces must wind with the reference normal (solver's validity guard assumes it)
q = V0[F]; n = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
uvc = R.closest_uv(q.mean(1)); Ns = R.frame(uvc[:, 0], uvc[:, 1]).N
agree = (np.einsum("ij,ij->i", n, Ns) > 0)
print(f"winding: {agree.sum()} of {len(F)} faces agree with the surface normal")
if agree.sum() < len(F) / 2:
    F = F[:, ::-1]; agree = ~agree
assert agree.all(), "mixed winding"

# --- topology: boundary, valence, singular vertices
E = defaultdict(list)
for fi, f in enumerate(F):
    for k in range(4):
        a, b = f[k], f[(k + 1) % 4]; E[(min(a, b), max(a, b))].append(fi)
bnd_edges = [e for e, fs in E.items() if len(fs) == 1]
bnd = np.unique(np.array(bnd_edges).ravel())
nbr = defaultdict(set)
for a, b in E: nbr[a].add(b); nbr[b].add(a)
val = np.array([len(nbr[i]) for i in range(len(V0))])
isb = np.zeros(len(V0), bool); isb[bnd] = True
sing_int = np.nonzero(~isb & (val != 4))[0]; sing_bnd = np.nonzero(isb & (val != 3) & (val != 2))[0]
corners_b = np.nonzero(isb & (val == 2))[0]
print(f"{len(V0)} vertices, {len(F)} quads, boundary {len(bnd)}; interior singular {len(sing_int)} "
      f"(valences {sorted(set(val[sing_int]))}), boundary irregular {len(sing_bnd)}, boundary valence-2 {len(corners_b)}")

# --- polylines: edge chains continued straight through regular vertices
face_edges = {fi: {(min(f[k], f[(k + 1) % 4]), max(f[k], f[(k + 1) % 4])) for k in range(4)} for fi, f in enumerate(F)}
def opposite(u, v):
    """Edge leaving v that shares no face with (u, v), if v is regular."""
    e0 = (min(u, v), max(u, v))
    if isb[v]:
        if not isb[u] or val[v] != 3: return None
        cand = [w for w in nbr[v] if w != u and isb[w] and len(E[(min(v, w), max(v, w))]) == 1]
        return cand[0] if len(cand) == 1 else None
    if val[v] != 4: return None
    fs = set(E[e0])
    for w in nbr[v]:
        if w == u: continue
        if not (set(E[(min(v, w), max(v, w))]) & fs): return w
    return None
used = set(); pls = []
for (a, b) in E:
    if (a, b) in used: continue
    chain = [a, b]; used.add((a, b))
    for direction in (0, 1):
        while True:
            u, v = (chain[-2], chain[-1]) if direction == 0 else (chain[1], chain[0])
            w = opposite(u, v)
            if w is None or (min(v, w), max(v, w)) in used: break
            used.add((min(v, w), max(v, w)))
            if direction == 0: chain.append(w)
            else: chain.insert(0, w)
    if len(chain) >= 3: pls.append(np.array(chain))
print(f"{len(pls)} polylines (>= 3 vertices)")

# --- projectors: surface, and the whole outline (the four NURBS edges)
def project_m(Pm):
    uv = R.closest_uv(Pm * 1000.0); fr = R.frame(uv[:, 0], uv[:, 1]); return fr.P * 1e-3, fr.N
(u0, u1), (v0, v1) = R.domain
def edge_closest(Pmm, fixed_axis, value):
    uv = R.closest_uv(Pmm); uv[:, fixed_axis] = value; free = 1 - fixed_axis
    for _ in range(8):
        P = R(uv[:, 0], uv[:, 1])
        d1 = R._eval(uv[:, 0], uv[:, 1], *((1, 0) if free == 0 else (0, 1)))
        d2 = R._eval(uv[:, 0], uv[:, 1], *((2, 0) if free == 0 else (0, 2)))
        r = P - Pmm; g = (r * d1).sum(1); h = (d1 * d1).sum(1) + (r * d2).sum(1)
        uv[:, free] = np.clip(uv[:, free] - g / np.where(np.abs(h) > 1e-12, h, 1e-12), *R.domain[free])
    P = R(uv[:, 0], uv[:, 1]); d1 = R._eval(uv[:, 0], uv[:, 1], *((1, 0) if free == 0 else (0, 1)))
    return P, d1 / np.linalg.norm(d1, axis=1)[:, None]
def outline_closest(Pmm):
    best_P, best_T, best_d = None, None, None
    for ax, val_ in ((0, u0), (0, u1), (1, v0), (1, v1)):
        P, T = edge_closest(Pmm, ax, val_); d = np.linalg.norm(P - Pmm, axis=1)
        if best_d is None: best_P, best_T, best_d = P, T, d
        else:
            m = d < best_d; best_P[m], best_T[m], best_d[m] = P[m], T[m], d[m]
    return best_P, best_T, best_d
def outline_m(Pm):
    P, T, _ = outline_closest(Pm * 1000.0); return P * 1e-3, T

# roof corners: fix the boundary vertex nearest each NURBS corner
Cn = R(np.array([u0, u1, u0, u1]), np.array([v0, v0, v1, v1]))
fixed = np.array([bnd[np.argmin(np.linalg.norm(V0[bnd] - c, axis=1))] for c in Cn])
print("corner vertices", fixed.tolist(), "distance to NURBS corners (mm):",
      np.round(np.linalg.norm(V0[fixed] - Cn, axis=1), 1).tolist())

cfg = HybridConfig(w_fair=1.0, w_prox=1.0, circularity=CIRC)
cfg.boundary_ids = bnd
t0 = time.perf_counter()
res = solve_hybrid(V0 * 1e-3, F, pls, project_m, cfg, outline_ids=bnd, outline_project=outline_m, fixed_ids=fixed,
                   progress=lambda *a: print("  progress", *[f"{x:.2e}" if isinstance(x, float) else x for x in a], flush=True))
secs = time.perf_counter() - t0
Vf = res.V * 1e3
tag = f"{TAG}_{'circular' if CIRC else 'plainPQ'}"
_write_obj(D / f"{tag}_seed.obj", V0, F, tag + " seed (mm)")
_write_obj(D / f"{tag}_final.obj", Vf, F, tag + " final (mm)")
Ve, Fe = read_obj(D / f"{tag}_final.obj")
m, m0 = measure(R, Vf, F, V0, pls), measure(R, V0, F, V0, pls)
exp_pl = planarity_residuals(Ve, Fe)["norm_max"]; exp_ci = circularity_residuals(Ve, Fe)["norm_max"]
roof_area = 2435.2
_, _, dO = outline_closest(Vf[bnd]); _, _, dO0 = outline_closest(V0[bnd])
qf = Vf[F]; mids = 0.5 * (Vf[np.array(bnd_edges)[:, 0]] + Vf[np.array(bnd_edges)[:, 1]])
_, _, dM = outline_closest(mids)
g = dict(planarity_after_export=exp_pl <= GATES["planarity"], valid=m["invalid"] == 0,
         edges=GATES["edge_min_mm"] <= m["edge_min_mm"] and m["edge_max_mm"] <= GATES["edge_max_mm"],
         aspect=m["aspect_max"] <= GATES["aspect"], deviation_cap_provisional=m["dev_mm_max"] <= GATES["dev_cap_mm"],
         geodesic_turn_experimental=m["geodesic_turn_deg_max"] <= GATES["geodesic_turn_deg"])
if CIRC: g["circularity_after_export"] = exp_ci <= GATES["circularity"]
summary = dict(tag=tag, stop=res.stop_reason, termination=res.termination, iterations=res.iterations, seconds=round(secs, 1),
               planarity_seed=m0["planarity_norm_max"], planarity_final_export=exp_pl, circularity_final_export=exp_ci,
               invalid=m["invalid"], edge_mm=[m["edge_min_mm"], m["edge_max_mm"]], aspect_max=m["aspect_max"],
               dev_mm_p95_max=[m["dev_mm_p95"], m["dev_mm_max"]], area_kept_vs_roof=m["area_m2"] / roof_area,
               seed_area_vs_roof=m0["area_m2"] / roof_area,
               outline_vertex_gap_mm_max=float(dO.max()), outline_edge_mid_gap_mm_max=float(dM.max()),
               seed_outline_vertex_gap_mm_max=float(dO0.max()),
               geodesic_turn_deg_max=m["geodesic_turn_deg_max"], kink_3d_deg_max=m["kink_3d_deg_max"],
               length_ratio_max=m["length_ratio_max"], gates=g, accepted=all(g.values()),
               n_singular_interior=int(len(sing_int)), n_polylines=len(pls))
json.dump(summary, open(D / f"{tag}_summary.json", "w"), indent=1, default=float)
print(json.dumps(summary, indent=1, default=float))
