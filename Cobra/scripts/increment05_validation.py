#!/usr/bin/env python3
"""Increment 05 (INCREMENT_05_METHOD_VALIDATION.md) — gates G1, G2, G3.

    python scripts/increment05_validation.py [--gate G1|G2|G3|all] [--out runs/increment05]

Every run saves its seed and final geometry (OBJ, float64-exact), its
iteration history and a plan/perspective image, so results can be inspected,
not just scored.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facade_copilot.pattern_explorer import ordered_boundary_loop  # noqa: E402
from facade_copilot.planarity import (ExactPlanarityConfig, SafeConfig, planarity_residuals,  # noqa: E402
                                      planarize_exact, planarize_safe, shape_state)
from facade_copilot.planarize.surface_geometry import MeshSurface  # noqa: E402
from facade_copilot.workflow.export import _write_obj  # noqa: E402


def grid_faces(ni, nj):
    idx = np.arange(ni * nj).reshape(ni, nj)
    return np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)


def edges_of(F):
    return np.unique(np.sort(np.vstack([np.stack([F[:, k], F[:, (k + 1) % 4]], 1) for k in range(4)]), 1), axis=0)


def segments_of(V, F):
    from facade_copilot.rhino_io import boundary_loop_edges
    be = boundary_loop_edges(F)
    return np.stack([V[be[:, 0]], V[be[:, 1]]], axis=1)


def param_grid(fn, us, vs):
    U, W = np.meshgrid(us, vs, indexing="ij")
    return fn(U, W).reshape(-1, 3)


def fine_surface(fn, ulim, vlim, n=121):
    us, vs = np.linspace(*ulim, n), np.linspace(*vlim, n)
    P = param_grid(fn, us, vs)
    T = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1
            T += [[a, b, c], [a, c, d]]
    return MeshSurface(P, np.array(T))


def translation_fn(U, W):
    return np.stack([U, W, 0.02 * U ** 2 - 0.015 * W ** 2], -1)


def hyperboloid_fn(U, W, a=6.0, c=8.0):
    return np.stack([a * np.cosh(W) * np.cos(U), a * np.cosh(W) * np.sin(U), c * np.sinh(W)], -1)


CONTROLS = {
    "C1_translation": dict(fn=translation_fn, ulim=(-10.0, 10.0), vlim=(-10.0, 10.0), ni=9, nj=9),
    "C2_hyperboloid_principal": dict(fn=hyperboloid_fn, ulim=(0.0, 2.0), vlim=(-0.9, 0.9), ni=13, nj=9),
}


def render(path, panels, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(5 * len(panels), 4.6))
    for k, (name, V, F, bad) in enumerate(panels):
        for view, (elev, azim) in enumerate(((90, -90), (28, -58))):
            ax = fig.add_subplot(2, len(panels), k + 1 + view * len(panels), projection="3d")
            colors = np.where(np.asarray(bad)[:, None], [[0.85, 0.25, 0.2, 0.9]], [[0.55, 0.75, 0.6, 0.9]])
            ax.add_collection3d(Poly3DCollection(V[F], facecolors=colors, edgecolors="k", linewidths=0.3))
            lo, hi = V.min(0), V.max(0)
            ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
            ax.set_box_aspect(np.maximum(hi - lo, 1e-9))
            ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
            if view == 0:
                ax.set_title(name, fontsize=8)
    fig.suptitle(title, fontsize=9)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)


def summarise(V, F, seed, surf, edge_min, angle_min=30.0):
    p = seed[F]
    Nref = np.zeros((len(F), 3))
    for k in range(4):
        Nref += np.cross(p[:, k], p[:, (k + 1) % 4])
    Nref /= np.linalg.norm(Nref, axis=1)[:, None]
    ok, why = shape_state(V, F, Nref, edge_min, angle_min)
    dev = np.linalg.norm(surf.project_batch(V) - V, axis=1)
    return dict(planarity_norm_max=planarity_residuals(V, F)["norm_max"], n_invalid=int((~ok).sum()), why=why,
                max_vertex_dev=float(dev.max()), max_move=float(np.linalg.norm(V - seed, axis=1).max())), ok


def gate_g1(out):
    rows = []
    rng = np.random.default_rng(5)
    for name, c in CONTROLS.items():
        ni, nj = c["ni"], c["nj"]
        V = param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj))
        F = grid_faces(ni, nj)
        surf = fine_surface(c["fn"], c["ulim"], c["vlim"])
        E = edges_of(F); loop = ordered_boundary_loop(F); segs = segments_of(V, F)
        spacing = float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))
        diag = float(planarity_residuals(V, F)["scale"].min())
        exact_norm = planarity_residuals(V, F)["norm_max"]
        interior = np.array([i * nj + j for i in range(1, ni - 1) for j in range(1, nj - 1)])
        for amp in (0.0, 0.05, 0.15):
            edge_min = 0.5 * float(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1).min())
            # perturbed seeds must themselves satisfy the shape limits (run 1 used
            # one unchecked draw; at 15% it was invalid, so it tested nothing)
            p_ = V[F]; Nref = np.zeros((len(F), 3))
            for kk in range(4):
                Nref += np.cross(p_[:, kk], p_[:, (kk + 1) % 4])
            Nref /= np.linalg.norm(Nref, axis=1)[:, None]
            for _draw in range(200):
                Vs = V.copy()
                if amp:
                    Vs[interior] += rng.normal(0, amp * spacing, (len(interior), 3))
                    Vs[interior] = surf.project_batch(Vs[interior])
                if shape_state(Vs, F, Nref, edge_min, 30.0)[0].all():
                    break
            else:
                raise RuntimeError(f"no valid perturbed seed for {name} at {amp}")
            for solver in ("old_exact", "safe"):
                t0 = time.perf_counter()
                if solver == "old_exact":
                    res = planarize_exact(Vs, F, E, loop, surf, segs, ExactPlanarityConfig(boundary_mode="fixed"))
                else:
                    res = planarize_safe(Vs, F, E, loop, surf, segs, SafeConfig(boundary_mode="fixed", edge_min=edge_min))
                s, ok = summarise(res.V, F, V, surf, edge_min)
                if amp == 0.0:
                    passed = s["max_move"] <= 1e-6 * diag and s["planarity_norm_max"] <= 1e-10
                else:
                    passed = (s["planarity_norm_max"] <= 1e-10 and s["n_invalid"] == 0
                              and s["max_vertex_dev"] <= 0.05 * spacing)
                tag = f"{name}_amp{int(amp * 100):02d}_{solver}"
                _write_obj(out / f"{tag}_seed.obj", Vs, F, tag + " seed")
                _write_obj(out / f"{tag}_final.obj", res.V, F, tag + " final")
                row = dict(control=name, perturbation=amp, solver=solver, stop=res.stop_reason,
                           iterations=res.iterations, seconds=round(time.perf_counter() - t0, 2),
                           exact_control_norm=exact_norm, spacing=spacing, passed=bool(passed), **s,
                           history=[h[:2] for h in res.history])
                rows.append(row)
                print(f"G1 {tag:46s} {res.stop_reason:9s} it={res.iterations:3d} norm={s['planarity_norm_max']:.1e} "
                      f"invalid={s['n_invalid']} dev={s['max_vertex_dev'] / spacing:.3f}xS move={s['max_move'] / spacing:.3f}xS "
                      f"{'PASS' if passed else 'FAIL'}", flush=True)
                if amp == 0.15:
                    render(out / f"{tag}.png", [("seed", Vs, F, np.zeros(len(F), bool)),
                                                ("final", res.V, F, ~ok)], tag)
    g1_pass = all(r["passed"] for r in rows if r["solver"] == "safe")
    return dict(rows=rows, passed=g1_pass)


REF = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"


def _roof():
    from facade_copilot.curvature_grammar import structured_quad_grid
    from facade_copilot.workflow import from_3dm
    d = from_3dm(REF, mesh_layer=LAYER + "Mesh", diagonal_layer=LAYER + "Diagonals",
                 line_layers=(LAYER + "Main elements", LAYER + "Diagonals"))
    V0 = d.V * 1e-3
    G = structured_quad_grid(d.quad_mesh(1e-3))
    return d, V0, G, MeshSurface(d.target_V * 1e-3, d.target_T)


def gate_g2(out):
    """Direct angles (unordered, so principal families cannot be swapped) from
    each design grid direction to the nearest principal and nearest asymptotic
    direction, on the derived spline. Reported, not gated."""
    from scipy.interpolate import RectBivariateSpline
    d, V0, G, surf = _roof()
    X = V0[G]; ni, nj = G.shape
    sp_ = [RectBivariateSpline(np.arange(ni), np.arange(nj), X[:, :, c], kx=3, ky=3, s=0) for c in range(3)]
    D = lambda u, v, a, b: np.stack([s.ev(u, v, dx=a, dy=b) for s in sp_], -1)
    u, v = (x.ravel() for x in np.meshgrid(np.linspace(0, ni - 1, 4 * (ni - 1) + 1),
                                           np.linspace(0, nj - 1, 4 * (nj - 1) + 1), indexing="ij"))
    Su, Sv, Suu, Suv, Svv = D(u, v, 1, 0), D(u, v, 0, 1), D(u, v, 2, 0), D(u, v, 1, 1), D(u, v, 0, 2)
    N = np.cross(Su, Sv); N /= np.linalg.norm(N, axis=1)[:, None]
    # orthonormal tangent frame (t1 along Su) and the shape operator's matrix in it
    t1 = Su / np.linalg.norm(Su, axis=1)[:, None]; t2 = np.cross(N, t1)
    B = np.stack([np.stack([(Su * t1).sum(1), (Su * t2).sum(1)], -1),
                  np.stack([(Sv * t1).sum(1), (Sv * t2).sum(1)], -1)], -2)          # rows: Su, Sv in (t1, t2)
    IIp = np.stack([np.stack([(Suu * N).sum(1), (Suv * N).sum(1)], -1),
                    np.stack([(Suv * N).sum(1), (Svv * N).sum(1)], -1)], -2)        # II in (u, v)
    Binv = np.linalg.inv(B)
    IIt = np.einsum("nij,njk,nlk->nil", Binv, IIp, Binv)                              # II in the orthonormal frame
    w, Q = np.linalg.eigh(IIt)                                                       # k_min, k_max; directions in (t1, t2)
    k1, k2 = w[:, 0], w[:, 1]
    e1 = Q[:, 0, 0, None] * t1 + Q[:, 1, 0, None] * t2
    out_rows = {}
    for name, S_dir in (("i-lines (Su)", Su), ("j-lines (Sv)", Sv)):
        t = S_dir / np.linalg.norm(S_dir, axis=1)[:, None]
        cphi = (t * e1).sum(1); sphi = (t * np.cross(N, e1)).sum(1)
        phi = np.degrees(np.arctan2(sphi, cphi)) % 180.0                             # line angle from e1
        to_principal = np.minimum(phi % 90.0, 90.0 - phi % 90.0)
        hyp = k1 * k2 < 0
        pa = np.degrees(np.arctan(np.sqrt(np.where(hyp, -k1 / np.where(k2 == 0, 1e-30, k2), 0.0))))
        diff = lambda a, b: np.minimum(np.abs(a - b) % 180.0, 180.0 - np.abs(a - b) % 180.0)
        to_asym = np.where(hyp, np.minimum(diff(phi, pa), diff(phi, 180.0 - pa)), np.nan)
        kn = k1 * np.cos(np.radians(phi)) ** 2 + k2 * np.sin(np.radians(phi)) ** 2
        rel_kn = np.abs(kn) / np.maximum(np.abs(k1), np.abs(k2))
        out_rows[name] = dict(
            angle_to_nearest_principal_deg=dict(mean=float(to_principal.mean()), p10=float(np.percentile(to_principal, 10)),
                                                p50=float(np.median(to_principal)), p90=float(np.percentile(to_principal, 90))),
            angle_to_nearest_asymptotic_deg_where_K_lt_0=dict(
                p10=float(np.nanpercentile(to_asym, 10)), p50=float(np.nanmedian(to_asym)),
                p90=float(np.nanpercentile(to_asym, 90)), frac_within_10deg=float(np.nanmean(to_asym < 10.0))),
            normal_curvature_rel=dict(note="|k_n(line)| / max(|k1|,|k2|); 0 = asymptotic",
                                      p10=float(np.percentile(rel_kn, 10)), p50=float(np.median(rel_kn))))
    res = dict(reference="derived bicubic spline (one fit, not the design intent)",
               anticlastic_fraction=float(np.mean(k1 * k2 < 0)), samples=int(len(u)), families=out_rows)
    print(json.dumps(res, indent=1))
    return res


def sampled_deviation(V, F, surf):
    """Distance to the reference at vertices, edge midpoints and panel centres
    (bilinear), so a chord cannot pass a vertex-only check."""
    p = V[F]
    pts = [V, 0.5 * (p + np.roll(p, -1, axis=1)).reshape(-1, 3), p.mean(axis=1)]
    P = np.vstack(pts)
    return np.linalg.norm(surf.project_batch(P) - P, axis=1)


def gate_g3(out):
    from facade_copilot.pattern_explorer import PatternSearchConfig, planarize_mesh
    from facade_copilot.conjugate_regrid import RegridConfig, SplineChart, reparameterize
    from facade_copilot.workflow.contract import contract_gates, demo_contract
    from facade_copilot.workflow.run import _boundary_segments
    d, V0, G, surf = _roof()
    ni, nj = G.shape
    i0, i1, j0, j1 = 14, 26, 0, 7                      # cells; vertices i0..i1, j0..j1; j = 0 is the arched outline
    sub = G[i0:i1 + 1, j0:j1 + 1]
    pi, pj = sub.shape
    Fp = grid_faces(pi, pj)
    Ep = edges_of(Fp)
    loop = ordered_boundary_loop(Fp)
    outline_local = np.arange(pi) * pj + 0             # the j = 0 row of the patch: the real outline
    segs_full = _boundary_segments(V0, d.F)
    contract = demo_contract()
    # starts
    starts = {"design": V0[sub].reshape(-1, 3)}
    _, Vt = planarize_mesh(d.quad_mesh(1e-3), surf, segs_full, 1.0, PatternSearchConfig(planarize_iters=25),
                           boundary_mode="fixed")
    starts["tang25"] = Vt[sub].reshape(-1, 3)
    chart = SplineChart(V0[G])
    UV0 = np.stack(np.meshgrid(np.arange(ni, dtype=float), np.arange(nj, dtype=float), indexing="ij"), -1)
    rr = reparameterize(chart, UV0, RegridConfig(boundary="fixed"))
    starts["regridC"] = rr.V.reshape(ni, nj, 3)[i0:i1 + 1, j0:j1 + 1].reshape(-1, 3)
    design = starts["design"]
    rows = []
    for sname, Vs in starts.items():
        for policy in ("all_fixed", "outline_fixed_cuts_free"):
            mode, extra = ("fixed", None) if policy == "all_fixed" else ("free", outline_local)
            t0 = time.perf_counter()
            res = planarize_safe(Vs, Fp, Ep, loop, surf, segs_full,
                                 SafeConfig(boundary_mode=mode, edge_min=0.75, angle_min_deg=30.0),
                                 fixed_extra=extra)
            g = contract_gates(res.V, Fp, design, surf, segs_full, contract, boundary=outline_local)
            sdev = sampled_deviation(res.V, Fp, surf) * 1000.0
            accepted = g["accepted"] and sdev.max() <= contract["max_surface_deviation_mm"]["value"]
            tag = f"{sname}_{policy}"
            _write_obj(out / f"{tag}_seed.obj", Vs, Fp, tag + " seed (m)")
            _write_obj(out / f"{tag}_final.obj", res.V, Fp, tag + " final (m)")
            bad = ~(g["per_panel"]["planarity"] & g["per_panel"]["valid"] & g["per_panel"]["min_edge"]
                    & g["per_panel"]["aspect"] & g["per_panel"]["corner_angle"])
            render(out / f"{tag}.png", [("seed", Vs, Fp, np.zeros(len(Fp), bool)), ("final", res.V, Fp, bad)],
                   f"{tag}: {res.stop_reason}, norm {g['measures']['planarity_norm_max']:.1e}, "
                   f"sampled dev max {sdev.max():.0f} mm")
            row = dict(start=sname, policy=policy, stop=res.stop_reason, iterations=res.iterations,
                       seconds=round(time.perf_counter() - t0, 1), accepted=bool(accepted),
                       failed_gates=g["failed"] + ([] if sdev.max() <= 50 else ["sampled_surface_deviation"]),
                       measures=g["measures"], sampled_deviation_mm=dict(max=float(sdev.max()), p95=float(np.percentile(sdev, 95))),
                       seed_planarity_norm_max=planarity_residuals(Vs, Fp)["norm_max"],
                       blockers=getattr(res, "blockers", None), history=[h[:2] for h in res.history])
            rows.append(row)
            m = g["measures"]
            print(f"G3 {tag:34s} {res.stop_reason:10s} it={res.iterations:3d} norm={m['planarity_norm_max']:.1e} "
                  f"invalid={m['n_invalid']} minE={m['min_edge_mm']:.0f} ang={m['min_corner_angle_deg']:.1f} "
                  f"dev(v)={m['surface_deviation_mm_max']:.0f} dev(sampled)={sdev.max():.0f} "
                  f"accepted={accepted} failed={row['failed_gates']}", flush=True)
    return dict(patch=dict(cells_i=[i0, i1], cells_j=[j0, j1], n_panels=int(len(Fp)), outline="j = 0 row"),
                rows=rows, n_accepted=sum(r["accepted"] for r in rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default="G1")
    ap.add_argument("--out", default="runs/increment05")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    if args.gate in ("G1", "all"):
        (out / "G1").mkdir(exist_ok=True)
        result["G1"] = gate_g1(out / "G1")
        print("G1", "PASS" if result["G1"]["passed"] else "FAIL")
    if args.gate in ("G3", "all"):
        (out / "G3").mkdir(exist_ok=True)
        result["G3"] = gate_g3(out / "G3")
        print("G3 accepted:", result["G3"]["n_accepted"], "of", len(result["G3"]["rows"]))
    if args.gate in ("G2", "all"):
        result["G2"] = gate_g2(out)
    (out / f"results_{args.gate}.json").write_text(json.dumps(result, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
