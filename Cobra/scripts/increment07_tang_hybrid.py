#!/usr/bin/env python3
"""Increment 07 (INCREMENT_07_TANG_HYBRID.md): planar + circular + fair.

    python scripts/increment07_tang_hybrid.py --gate H1|H2|H3 [--out runs/increment07]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from facade_copilot.panel_quality import BuildLimits, panel_quality  # noqa: E402
from facade_copilot.planarity import planarity_residuals, shape_state  # noqa: E402
from facade_copilot.planarize.tang_hybrid import (HybridConfig, circularity_residuals,  # noqa: E402
                                                  fairness_measures, grid_polylines, solve_hybrid)
from facade_copilot.workflow.export import _write_obj  # noqa: E402

GATES = dict(planarity=1e-10, circularity=1e-10, edge_min_mm=750.0, edge_max_mm=4000.0, aspect=3.0,
             corner_deg=30.0, turn_deg=20.0, length_ratio=1.5, dev_cap_mm=500.0)


def grid_faces(ni, nj):
    idx = np.arange(ni * nj).reshape(ni, nj)
    return np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)


def judge(V_mm, F, seed_mm, polylines, dev_fn, control_spacing_mm=None, normal_fn=None):
    pr = planarity_residuals(V_mm, F)
    cr = circularity_residuals(V_mm, F)
    q0 = seed_mm[F]
    Nref = np.zeros((len(F), 3))
    for k in range(4):
        Nref += np.cross(q0[:, k], q0[:, (k + 1) % 4])
    Nref /= np.linalg.norm(Nref, axis=1)[:, None]
    emin = GATES["edge_min_mm"] if control_spacing_mm is None else 0.3 * control_spacing_mm
    ok, why = shape_state(V_mm, F, Nref, emin, GATES["corner_deg"])
    q = V_mm[F]
    e = np.linalg.norm(np.roll(q, -1, axis=1) - q, axis=2)
    asp = np.asarray(panel_quality(V_mm * 1e-3, F, BuildLimits(max_rms_mm=np.inf, max_aspect=np.inf, min_edge_mm=0.0,
                                                               require_convex=False), units_per_m=1000.0).aspect)
    fm = fairness_measures(V_mm, polylines, normals=normal_fn(V_mm) if normal_fn else None)
    P = np.vstack([V_mm, 0.5 * (q + np.roll(q, -1, axis=1)).reshape(-1, 3), q.mean(axis=1)])
    dev = dev_fn(P)
    m = dict(planarity_norm_max=pr["norm_max"], circularity_norm_max=cr["norm_max"], invalid=int((~ok).sum()),
             invalid_why=why, edge_min_mm=float(e.min()), edge_max_mm=float(e.max()), aspect_max=float(asp.max()),
             dev_mm_max=float(dev.max()), dev_mm_p95=float(np.percentile(dev, 95)), **fm)
    g = dict(planarity=m["planarity_norm_max"] <= GATES["planarity"],
             circularity=m["circularity_norm_max"] <= GATES["circularity"],
             valid=m["invalid"] == 0, turn=fm["turn_deg_max"] <= GATES["turn_deg"],
             length_ratio=fm["length_ratio_max"] <= GATES["length_ratio"])
    if control_spacing_mm is None:
        g.update(edges=GATES["edge_min_mm"] <= m["edge_min_mm"] and m["edge_max_mm"] <= GATES["edge_max_mm"],
                 aspect=m["aspect_max"] <= GATES["aspect"], deviation_cap=m["dev_mm_max"] <= GATES["dev_cap_mm"])
    else:
        g.update(deviation=m["dev_mm_max"] <= 0.05 * control_spacing_mm)
    return m, g


def gate_h1(out):
    import increment05_validation as iv
    c = iv.CONTROLS["C2_hyperboloid_principal"]
    ni, nj = c["ni"], c["nj"]
    V = iv.param_grid(c["fn"], np.linspace(*c["ulim"], ni), np.linspace(*c["vlim"], nj)) * 1000.0   # mm
    F = grid_faces(ni, nj)
    surf = iv.fine_surface(lambda U, W: c["fn"](U, W) * 1000.0, c["ulim"], c["vlim"], n=121)
    tri_n = np.cross(surf._B - surf._A, surf._C - surf._A); tri_n /= np.linalg.norm(tri_n, axis=1)[:, None]

    def project_m(Pm):
        T = surf.project_batch(Pm * 1000.0)
        _, t = surf._tree.query(T)
        return T * 1e-3, tri_n[t]

    dev_fn = lambda P: np.linalg.norm(surf.project_batch(P) - P, axis=1)
    pls = grid_polylines(ni, nj)
    E = iv.edges_of(F)
    spacing = float(np.median(np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)))
    print("H1 control exact: planarity %.1e circularity %.1e" % (planarity_residuals(V, F)["norm_max"],
                                                                  circularity_residuals(V, F)["norm_max"]))
    rows = []
    rng = np.random.default_rng(5)
    interior = np.array([i * nj + j for i in range(1, ni - 1) for j in range(1, nj - 1)])
    boundary = np.setdiff1d(np.arange(ni * nj), interior)
    for amp in (0.0, 0.05, 0.15):
        Vs = V.copy()
        if amp:
            Vs[interior] += rng.normal(0, amp * spacing, (len(interior), 3))
            Vs[interior] = surf.project_batch(Vs[interior])
        t0 = time.perf_counter()
        res = solve_hybrid(Vs * 1e-3, F, pls, project_m,
                           HybridConfig(edge_min=0.3 * spacing * 1e-3, w_prox=1.0, w_fair=0.01),
                           fixed_ids=boundary)
        Vf = res.V * 1e3
        m, g = judge(Vf, F, V, pls, dev_fn, control_spacing_mm=spacing)
        passed = all(g.values())
        rows.append(dict(perturbation=amp, stop=res.stop_reason, iterations=res.iterations,
                         seconds=round(time.perf_counter() - t0, 1), measures=m, gates=g, passed=passed))
        _write_obj(out / f"H1_amp{int(amp * 100):02d}_final.obj", Vf, F, "H1 final (mm)")
        print(f"H1 amp {amp:.2f}: {res.stop_reason} it={res.iterations} plan={m['planarity_norm_max']:.1e} "
              f"circ={m['circularity_norm_max']:.1e} inv={m['invalid']} turn={m['turn_deg_max']:.1f} "
              f"ratio={m['length_ratio_max']:.2f} dev={m['dev_mm_max'] / spacing:.3f}xS {'PASS' if passed else 'FAIL'} {g}",
              flush=True)
    return dict(rows=rows, passed=all(r["passed"] for r in rows))


def roof_setup(cells_i, cells_j, rhino_dir=None):
    """rhino_dir: the folder holding the two roof files (default tests/rhino; a later
    evidence check passes its own saved copies)."""
    from facade_copilot.curvature_grammar import structured_quad_grid
    from facade_copilot.explore.reference import NurbsReference
    from facade_copilot.workflow import from_3dm
    rhino_dir = Path(rhino_dir) if rhino_dir is not None else ROOT / "tests/rhino"
    R = NurbsReference.from_3dm(rhino_dir / "BaseSrf.3dm")
    L = "EOC::vr::2.5m x 2.5m Arch mesh::"
    d = from_3dm(rhino_dir / "2026.05.14 EOC BBX Grid-shell arched right edge.3dm", mesh_layer=L + "Mesh",
                 diagonal_layer=L + "Diagonals", line_layers=(L + "Main elements", L + "Diagonals"))
    G = structured_quad_grid(d.quad_mesh(1.0))
    sub = G[cells_i[0]:cells_i[1] + 1, cells_j[0]:cells_j[1] + 1]
    return R, d, G, sub


def roof_projectors(R):
    def project_m(Pm):
        uv = R.closest_uv(Pm * 1000.0)
        fr = R.frame(uv[:, 0], uv[:, 1])
        return fr.P * 1e-3, fr.N

    def outline_m(Pm):          # the v = 0 boundary curve of the NURBS
        uv = R.closest_uv(Pm * 1000.0)
        uv[:, 1] = R.domain[1][0]
        for _ in range(6):     # 1D closest point along u on the v0 curve
            P = R(uv[:, 0], uv[:, 1]); Su = R._eval(uv[:, 0], uv[:, 1], 1, 0); Suu = R._eval(uv[:, 0], uv[:, 1], 2, 0)
            r = P - Pm * 1000.0
            g = (r * Su).sum(1); h = (Su * Su).sum(1) + (r * Suu).sum(1)
            uv[:, 0] = np.clip(uv[:, 0] - g / np.where(np.abs(h) > 1e-12, h, 1e-12), *R.domain[0])
        P = R(uv[:, 0], uv[:, 1]); Su = R._eval(uv[:, 0], uv[:, 1], 1, 0)
        return P * 1e-3, Su / np.linalg.norm(Su, axis=1)[:, None]

    return project_m, outline_m


def run_roof(out, tag, Vs_mm, ni, nj, outline_local, R, cfg):
    project_m, outline_m = roof_projectors(R)
    F = grid_faces(ni, nj)
    pls = grid_polylines(ni, nj)
    t0 = time.perf_counter()
    idx = np.arange(ni * nj).reshape(ni, nj)
    corners = np.array([idx[0, 0], idx[-1, 0], idx[0, -1], idx[-1, -1]])
    cfg.boundary_ids = np.unique(np.r_[idx[0, :], idx[-1, :], idx[:, 0], idx[:, -1]])
    res = solve_hybrid(Vs_mm * 1e-3, F, pls, project_m, cfg, outline_ids=outline_local, outline_project=outline_m,
                       fixed_ids=corners)
    Vf = res.V * 1e3
    nfn = lambda P: R.frame(*R.closest_uv(P).T).N
    m, g = judge(Vf, F, Vs_mm, pls, R.distance, normal_fn=nfn)
    m0, _ = judge(Vs_mm, F, Vs_mm, pls, R.distance, normal_fn=nfn)
    accepted = all(g.values())
    _write_obj(out / f"{tag}_seed.obj", Vs_mm, F, tag + " seed (mm)")
    _write_obj(out / f"{tag}_final.obj", Vf, F, tag + " final (mm)")
    try:
        from increment05_validation import render
        bad = np.zeros(len(F), bool)
        render(out / f"{tag}.png", [("seed", Vs_mm * 1e-3, F, bad), ("final", Vf * 1e-3, F, bad)],
               f"{tag}: {res.stop_reason}; plan {m['planarity_norm_max']:.0e} circ {m['circularity_norm_max']:.0e} "
               f"dev max {m['dev_mm_max']:.0f} mm; accepted={accepted}")
    except Exception as exc:   # images are evidence, not a gate
        print("render failed:", exc)
    print(f"{tag:40s} {res.stop_reason:24s} it={res.iterations:3d} plan={m['planarity_norm_max']:.1e} "
          f"circ={m['circularity_norm_max']:.1e} inv={m['invalid']} edges={m['edge_min_mm']:.0f}-{m['edge_max_mm']:.0f} "
          f"asp={m['aspect_max']:.2f} turn={m['turn_deg_max']:.1f} (seed {m0['turn_deg_max']:.1f}) "
          f"gturn={m.get('geodesic_turn_deg_max', float('nan')):.1f} (seed {m0.get('geodesic_turn_deg_max', float('nan')):.1f}) "
          f"ratio={m['length_ratio_max']:.2f} (seed {m0['length_ratio_max']:.2f}) dev={m['dev_mm_p95']:.0f}/{m['dev_mm_max']:.0f} "
          f"accepted={accepted} failed={[k for k, v in g.items() if not v]}", flush=True)
    return dict(tag=tag, stop=res.stop_reason, iterations=res.iterations, seconds=round(time.perf_counter() - t0, 1),
                config={k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in cfg.__dict__.items()}, measures=m, seed_measures=m0, gates=g, accepted=accepted,
                history=[h[:3] for h in res.history])


def gate_h2(out, cells_i=(14, 26), prefix="H2"):
    from facade_copilot.conjugate_regrid import RegridConfig, SplineChart, reparameterize
    R, d, G, sub = roof_setup(cells_i, (0, 7))
    ni, nj = sub.shape
    seeds = {"design": d.V[sub].reshape(-1, 3)}
    V0m = d.V * 1e-3
    chart = SplineChart(V0m[G])
    UV0 = np.stack(np.meshgrid(np.arange(G.shape[0], dtype=float), np.arange(G.shape[1], dtype=float), indexing="ij"), -1)
    rr = reparameterize(chart, UV0, RegridConfig(boundary="fixed"))
    seeds["regridC"] = rr.V.reshape(*G.shape, 3)[cells_i[0]:cells_i[1] + 1, 0:8].reshape(-1, 3) * 1e3
    outline_local = np.arange(ni) * nj
    rows = []
    for sname, Vs in seeds.items():
        for wf in (0.1, 1.0):
            rows.append(run_roof(out, f"{prefix}_{sname}_fair{wf}", Vs, ni, nj, outline_local, R,
                                 HybridConfig(w_fair=wf, w_prox=0.01)))
    return dict(rows=rows, n_accepted=sum(r["accepted"] for r in rows))


def gate_h2d(out):
    """EXPLORATORY sweep (labelled, not pre-registered): principal seed on a larger
    umbilic-free window; spacing x fairness x proximity."""
    from facade_copilot.explore.methods import principal_fields
    from facade_copilot.explore.networks import integrate_network, structured_lattice
    R, d, G, sub = roof_setup((8, 24), (0, 9))
    uv = R.closest_uv(d.V[sub].reshape(-1, 3)).reshape(*sub.shape, 2)
    window = (float(uv[0, :, 0].mean()), float(uv[-1, :, 0].mean()), float(R.domain[1][0]), float(uv[:, -1, 1].mean()))
    rows = []
    for h in (2000.0, 2500.0):
        net = integrate_network(R, window, principal_fields(R), h)
        lat = structured_lattice(R, net)
        if lat is None:
            continue
        Vs, ni, nj, _ = lat
        print(f"H2d seed h={h}: {ni}x{nj} vertices, folds {net['fold_fraction']:.3f}", flush=True)
        for wf in (0.3, 1.0):
            for wp in (0.1, 0.3):
                rows.append(run_roof(out, f"H2d_h{int(h)}_fair{wf}_prox{wp}", Vs, ni, nj, np.zeros(0, int), R,
                                     HybridConfig(w_fair=wf, w_prox=wp)))
    return dict(window=window, exploratory=True, rows=rows, n_accepted=sum(r["accepted"] for r in rows))


def gate_h2c(out, cells_i=(10, 22), cells_j=(0, 7)):
    """Principal-network seed (Increment 06 integrator) as a structured grid on
    the umbilic-free window; hybrid with tangential fairness evens the spacing."""
    from facade_copilot.explore.methods import principal_fields
    from facade_copilot.explore.networks import integrate_network, structured_lattice
    R, d, G, sub = roof_setup(cells_i, cells_j)
    uv = R.closest_uv(d.V[sub].reshape(-1, 3)).reshape(*sub.shape, 2)
    window = (float(uv[0, :, 0].mean()), float(uv[-1, :, 0].mean()), float(R.domain[1][0]), float(uv[:, -1, 1].mean()))
    rows = []
    for h in (2500.0,):
        net = integrate_network(R, window, principal_fields(R), h)
        lat = structured_lattice(R, net)
        if lat is None:
            continue
        Vs, ni, nj, UVs = lat
        print(f"H2c principal seed h={h}: {ni}x{nj} vertices, folds {net['fold_fraction']:.3f}", flush=True)
        for wf in (0.1, 1.0):
            rows.append(run_roof(out, f"H2c_principal_h{int(h)}_fair{wf}", Vs, ni, nj, np.zeros(0, int), R,
                                 HybridConfig(w_fair=wf, w_prox=0.01)))
    return dict(window=window, rows=rows, n_accepted=sum(r["accepted"] for r in rows))


def gate_h3(out, cfg_row):
    R, d, G, sub = roof_setup((0, 40), (0, 14))
    ni, nj = sub.shape
    cfg = HybridConfig(**{k: v for k, v in cfg_row["config"].items()})
    return dict(rows=[run_roof(out, "H3_full_roof_design", d.V[sub].reshape(-1, 3), ni, nj, np.arange(ni) * nj, R, cfg)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default="H1")
    ap.add_argument("--out", default="runs/increment07")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    if args.gate == "H1":
        res = gate_h1(out); print("H1", "PASS" if res["passed"] else "FAIL")
    elif args.gate == "H2":
        res = gate_h2(out); print("H2 accepted", res["n_accepted"], "of", len(res["rows"]))
    elif args.gate == "H2b":
        res = gate_h2(out, cells_i=(10, 22), prefix="H2b"); print("H2b accepted", res["n_accepted"], "of", len(res["rows"]))
    elif args.gate == "H2e":
        R, d, G, sub = roof_setup((10, 22), (0, 7)); ni, nj = sub.shape
        rows = []
        for cells, tag in (((10, 22), "umbilicfree"), ((14, 26), "H2patch")):
            R, d, G, sub = roof_setup(cells, (0, 7)); ni, nj = sub.shape
            for wf in (0.1, 1.0):
                rows.append(run_roof(out, f"H2e_{tag}_design_ramp_fair{wf}", d.V[sub].reshape(-1, 3), ni, nj,
                                     np.arange(ni) * nj, R,
                                     HybridConfig(w_fair=wf, w_prox=0.1, circ_ramp_iters=50, iters_main=80, iters_polish=150)))
        res = dict(exploratory=True, rows=rows, n_accepted=sum(r["accepted"] for r in rows))
        print("H2e accepted", res["n_accepted"], "of", len(rows))
    elif args.gate == "H2f":
        from facade_copilot.explore.networks import traced_principal_grid
        from facade_copilot.explore.reference import NurbsReference
        R = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
        window = (40.0, 195.0, 0.0, 60.0)          # umbilic-free (see the umbilic map in the spec)
        rows = []
        for hsp in (2500.0,):
            t0 = time.perf_counter()
            lat = traced_principal_grid(R, window, hsp)
            Vs, ni, nj, _ = lat
            print(f"H2f traced curvature-line seed h={hsp}: {ni}x{nj} vertices ({time.perf_counter() - t0:.0f}s)", flush=True)
            for wf in (0.1, 0.3, 1.0):
                for wp in (0.1, 0.3, 1.0):
                    rows.append(run_roof(out, f"H2f_traced_h{int(hsp)}_fair{wf}_prox{wp}", Vs, ni, nj, np.zeros(0, int), R,
                                         HybridConfig(w_fair=wf, w_prox=wp)))
        res = dict(exploratory=True, window=window, rows=rows, n_accepted=sum(r["accepted"] for r in rows))
        print("H2f accepted", res["n_accepted"], "of", len(rows))
    elif args.gate == "H2g":
        from facade_copilot.explore.networks import traced_principal_grid
        from facade_copilot.explore.reference import NurbsReference
        R = NurbsReference.from_3dm(ROOT / "tests/rhino/BaseSrf.3dm")
        rows = []
        for window in ((5.0, 200.0, 0.0, 75.0), (5.0, 200.0, 0.0, 90.257)):
            t0 = time.perf_counter()
            Vs, ni, nj, _ = traced_principal_grid(R, window, 2500.0)
            print(f"H2g window {window}: traced seed {ni}x{nj} vertices ({time.perf_counter() - t0:.0f}s)", flush=True)
            rows.append(run_roof(out, f"H2g_u{int(window[0])}-{int(window[1])}_v{int(window[3])}", Vs, ni, nj,
                                 np.zeros(0, int), R, HybridConfig(w_fair=1.0, w_prox=1.0)))
        res = dict(exploratory=True, rows=rows, n_accepted=sum(r["accepted"] for r in rows))
        print("H2g done")
    elif args.gate == "H2d":
        res = gate_h2d(out); print("H2d accepted", res["n_accepted"], "of", len(res["rows"]))
    elif args.gate == "H2c":
        res = gate_h2c(out); print("H2c accepted", res["n_accepted"], "of", len(res["rows"]))
    elif args.gate == "H3":
        h2 = json.loads((out / "results_H2.json").read_text())
        acc = [r for r in h2["rows"] if r["accepted"]]
        if not acc:
            print("H3 not run: no accepted H2 configuration"); return
        best = min(acc, key=lambda r: r["measures"]["dev_mm_p95"])
        res = gate_h3(out, best)
    (out / f"results_{args.gate}.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (bool(o) if isinstance(o, np.bool_) else str(o))) + "\n")


if __name__ == "__main__":
    main()
