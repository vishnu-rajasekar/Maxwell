#!/usr/bin/env python3
"""Increment 15, checkpoint 3 repair: the visual files for a sealed run, written beside it (the sealed folder is
not touched).

    PY scripts/increment15_visuals.py RUN_FOLDER

Writes RUN_FOLDER_visuals/:
  preview_results.png  every case's returned mesh. Grey: flat to 1e-10, valid, inside the cap and the fit limit.
                       Purple: flat and valid but some point of the panel is farther than 0.15h from the torus
                       (16 subdivisions per triangle edge); a black cross marks the farthest point. Orange: not
                       flat. Red: an invalid panel or a corner over the cap. Each B case is shown twice: a close-up
                       of the twisted region and, in the last rows, the whole mesh turned towards the twist; both
                       outline the affected patch in blue.
  results.3dm          per case, the input and Cobra's result side by side (20 m apart, metres), each with layers
                       for its panels that are not flat, invalid or over the cap, over the fit limit, and (B cases)
                       the twisted patch's outline. Panel outlines are double-precision polylines; meshes are visual.
  check.txt            what was reopened and how closely the outlines match the OBJ files.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_verify as vf  # noqa: E402
import increment15_torus as run15  # noqa: E402

SUBDIV = 16


def face_fit(V, F):
    """Largest panel-to-torus distance per face, and the farthest point of each face (16 subdivisions)."""
    T = vf.triangles(F)
    W = vf.barycentric(SUBDIV)
    P = np.einsum("sk,tkj->tsj", W, V[T])                      # (2 nF, samples, 3)
    d = vf.torus_distance(P)
    k = np.argmax(d, axis=1)
    dmax = d[np.arange(len(T)), k]
    pts = P[np.arange(len(T)), k]
    dmax = dmax.reshape(-1, 2)
    pts = pts.reshape(-1, 2, 3)
    pick = np.argmax(dmax, axis=1)
    return dmax.max(axis=1), pts[np.arange(len(F)), pick]


def patch_outline(F, faces):
    """Edges of the patch faces that belong to only one patch face (its boundary)."""
    from collections import Counter
    c = Counter(tuple(sorted((int(f[k]), int(f[(k + 1) % 4])))) for f in F[faces] for k in range(4))
    return [e for e, n in c.items() if n == 1]


def classify_faces(run, case, verification):
    V0, F = vf.read_obj(run / "inputs" / f"{case['layout']}.obj")
    V, _ = vf.read_obj(run / "cases" / case["id"] / "result.obj")
    h = case["h_m"]
    v = verification
    notflat = set(v["flatness"]["failing_faces"])
    bad = set(v["shape"]["nonconvex_or_degenerate_faces"]) | set(v["shape"]["angle_faces"]) | set(v["orientation"]["flipped_faces"])
    over = set(v["movement"]["over_cap"])
    bad |= {f for f in range(len(F)) if over & set(F[f].tolist())}
    fit, far = face_fit(V, F)
    overfit = set(np.flatnonzero(fit > vf.FIT_RATIO * h).tolist())
    return V0, V, F, notflat, bad, overfit, fit, far


def main(run: Path):
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
    import rhino3dm as r3

    out = run.parent / f"{run.name}_visuals"
    if out.exists():
        raise SystemExit(f"refusing to write into existing {out}")
    out.mkdir()
    plan = run15.frozen_plan(run)
    rows = {r["id"]: r for r in json.loads((run / "results.json").read_text())["cases"]}
    patches = run15.patches(run, plan)
    cases = [c for c in plan["cases"] if rows[c["id"]].get("cobra") is not None]
    whole_b = [c for c in cases if patches.get(c["layout"]) is not None]
    cols = 5
    nrow = -(-(len(cases) + len(whole_b)) // cols)
    fig = plt.figure(figsize=(4.2 * cols, 4.4 * nrow), facecolor="white")
    fig.suptitle("Increment 15: Cobra's returned meshes. Grey: flat, valid, inside cap and fit. Purple: flat and valid "
                 "but over the 0.15h fit limit (x: farthest point). Orange: not flat. Red: invalid or over the cap. "
                 "Blue: the twisted patch. B cases: close-up, then whole mesh (last rows).", fontsize=12,
                 weight="bold")
    model = r3.File3dm()
    model.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    placed = []

    def layer(name, rgb):
        L = r3.Layer()
        L.Name = name
        L.Color = (*rgb, 255)
        return model.Layers.Add(L)

    def add_mesh(V, F, li, name, dx, dy):
        m = r3.Mesh()
        for x, y, z in V:
            m.Vertices.Add(float(x + dx), float(y + dy), float(z))
        for a, b, c, d in F:
            m.Faces.AddFace(int(a), int(b), int(c), int(d))
        m.Normals.ComputeNormals()
        at = r3.ObjectAttributes()
        at.LayerIndex = li
        at.Name = name
        model.Objects.AddMesh(m, at)

    def add_outlines(V, F, faces, li, name, dx, dy):
        for f in sorted(faces):
            pl = r3.Polyline()
            for i in list(F[f]) + [F[f][0]]:
                pl.Add(float(V[i, 0] + dx), float(V[i, 1] + dy), float(V[i, 2]))
            at = r3.ObjectAttributes()
            at.LayerIndex = li
            at.Name = f"{name} face {f}"
            model.Objects.AddPolyline(pl, at)
            placed.append((f"{name} face {f}", V[list(F[f]) + [F[f][0]]], dx, dy))

    def add_edges(V, edges, li, name, dx, dy):
        for a, b in edges:
            pl = r3.Polyline()
            for i in (a, b):
                pl.Add(float(V[i, 0] + dx), float(V[i, 1] + dy), float(V[i, 2]))
            at = r3.ObjectAttributes()
            at.LayerIndex = li
            at.Name = name
            model.Objects.AddPolyline(pl, at)

    def draw(slot, V, F, colour, patch, close, purple, fit, far, title):
        ax = fig.add_subplot(nrow, cols, slot, projection="3d", computed_zorder=False)
        show = np.ones(len(F), bool)
        if close:                                              # close-up of the twisted region at +X
            cen = V[F].mean(axis=1)
            show = (cen[:, 0] > 3.2) & (np.abs(cen[:, 1]) < 4.6)
        ax.add_collection3d(Poly3DCollection(V[F][show], facecolors=colour[show], edgecolors="#444444",
                                             linewidths=0.3 if close else 0.1))
        if patch is not None:
            edges = patch_outline(F, patch["faces"])
            lines = Line3DCollection([V[list(e)] + 0.03 * vf.outward(V[list(e)]) for e in edges], colors="#1239d6",
                                     linewidths=2.6 if close else 1.4)
            lines.set_zorder(5)
            ax.add_collection3d(lines)
        if close:
            ax.set_xlim(3.0, 11.0), ax.set_ylim(-4.0, 4.0), ax.set_zlim(-4.0, 4.0)
            ax.view_init(elev=8, azim=0)
        else:
            lim = plan["torus"]["R_m"] + plan["torus"]["r_m"] + 0.5
            ax.set_xlim(-lim, lim), ax.set_ylim(-lim, lim), ax.set_zlim(-lim, lim)
            ax.view_init(elev=35, azim=-35 if patch is None else -15)
        if purple:
            k = int(np.argmax(fit))
            ax.scatter(*(far[k] + 0.05 * vf.outward(far[k][None])[0]), marker="X", color="black", s=140,
                       depthshade=False, zorder=10)
        ax.set_box_aspect((1, 1, 1), zoom=1.35)
        ax.set_axis_off()
        ax.set_title(title, fontsize=9)

    summary = {}
    later = []
    for n, case in enumerate(cases):
        cid = case["id"]
        r = rows[cid]
        v = json.loads((run / "cases" / cid / "verification.json").read_text())
        V0, V, F, notflat, bad, overfit, fit, far = classify_faces(run, case, v)
        colour = np.tile([0.78, 0.78, 0.78, 1.0], (len(F), 1))
        purple = sorted(overfit - notflat - bad)
        colour[purple] = [0.55, 0.35, 0.75, 1.0]
        colour[sorted(notflat)] = [0.95, 0.6, 0.2, 1.0]
        colour[sorted(bad)] = [0.85, 0.15, 0.15, 1.0]
        patch = patches.get(case["layout"])
        label = f"expected {r['expected']}; Cobra {r['cobra']}\n{r['classification']}"
        draw(n + 1, V, F, colour, patch, patch is not None, purple, fit, far,
             f"{cid} (cap {r['cap_over_h']}h){' — close-up' if patch is not None else ''}\n{label}")
        if patch is not None:
            later.append((V, F, colour, patch, purple, fit, far, f"{cid} (cap {r['cap_over_h']}h) — whole mesh\n{label}"))
        dx, dy = 45.0 * (n % 4), -20.0 * (n // 4)
        add_mesh(V0, F, layer(f"{cid} input", (90, 90, 90)), f"{cid} input", dx, dy)
        add_mesh(V, F, layer(f"{cid} result", (30, 110, 160)), f"{cid} result", dx + 20, dy)
        placed.append((f"{cid} input", V0, dx, dy))
        placed.append((f"{cid} result", V, dx + 20, dy))
        for label, faces, rgb in (("not flat", notflat, (240, 150, 50)), ("invalid or over the cap", bad, (210, 40, 40)),
                                  ("over the fit limit", overfit, (140, 90, 190))):
            if faces:
                add_outlines(V, F, faces, layer(f"{cid} result: {label}", rgb), f"{cid} {label}", dx + 20, dy)
        if patch is not None:
            edges = patch_outline(F, patch["faces"])
            add_edges(V0, edges, layer(f"{cid} twisted patch (input)", (30, 80, 210)), f"{cid} patch", dx, dy)
            add_edges(V, edges, layer(f"{cid} twisted patch (result)", (30, 80, 210)), f"{cid} patch", dx + 20, dy)
        summary[cid] = dict(not_flat=len(notflat), invalid_or_over_cap=len(bad), over_fit=len(overfit),
                            flat_valid_over_fit=len(purple), max_fit_over_h=float(fit.max() / case["h_m"]),
                            max_fit_face=int(np.argmax(fit)))
    for m, (V, F, colour, patch, purple, fit, far, title) in enumerate(later):
        draw(len(cases) + m + 1, V, F, colour, patch, False, purple, fit, far, title)
    fig.savefig(out / "preview_results.png", dpi=100)
    plt.close(fig)
    path = out / "results.3dm"
    assert model.Write(str(path), 8)
    back = r3.File3dm.Read(str(path))
    got = {}
    for o in back.Objects:
        got.setdefault(o.Attributes.Name, []).append(o.Geometry)
    worst_mesh, worst_outline, meshes = 0.0, 0.0, 0
    for name, P, dx, dy in placed:
        g = got[name][0]
        if isinstance(g, r3.Mesh):
            meshes += 1
            Q = np.array([[p.X - dx, p.Y - dy, p.Z] for p in g.Vertices])
            worst_mesh = max(worst_mesh, float(np.abs(Q - P).max()))
        else:
            Q = np.array([[g.Point(i).X - dx, g.Point(i).Y - dy, g.Point(i).Z] for i in range(g.PointCount)])
            worst_outline = max(worst_outline, float(np.abs(Q - P).max()))
    assert back.Settings.ModelUnitSystem == r3.UnitSystem.Meters and worst_outline <= 1e-12
    (out / "check.txt").write_text(
        f"reopened {meshes} meshes ({len(cases)} inputs and {len(cases)} results, side by side) and "
        f"{len(placed) - meshes} failing-panel outlines on {len(back.Layers)} layers.\n"
        f"panel outlines (double precision): largest coordinate difference {worst_outline:.3e} m\n"
        f"shaded meshes (rhino3dm keeps single precision; visual only): largest difference {worst_mesh:.3e} m\n"
        "The OBJ files in the sealed run folder are the numerical evidence.\n")
    (out / "faces.json").write_text(json.dumps(summary, indent=1) + "\n")
    print((out / "check.txt").read_text())
    for cid, s in summary.items():
        if s["flat_valid_over_fit"]:
            print(cid, s)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
