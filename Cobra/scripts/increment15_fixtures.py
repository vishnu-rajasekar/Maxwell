#!/usr/bin/env python3
"""Increment 15 (INCREMENT_15_ROTATED_TORUS.md), part 1: the benchmark fixtures and labels.

    PY scripts/increment15_fixtures.py --out /absolute/new/folder
    PY scripts/increment15_fixtures.py --compare FOLDER_A FOLDER_B

Builds the seven whole-surface sweep layouts (A00-A90) and the three paired
local-twist layouts (B15, B30, B45) of ROTATED_TORUS_BENCHMARK.md on the ring
torus R = 6 m, r = 2 m, plus the three paired witnesses. Labels for the 20 cases
come only from the independent verifier (scripts/increment15_verify.py). Inputs
go to inputs/, witnesses to witnesses/ and lattice data to layout/: the run reads
only inputs/. Everything is analytic and public. Nothing from facade_copilot is
used here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import deque
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_verify as vf  # noqa: E402

R_MAJOR, R_MINOR = 6.0, 2.0
N_PANELS = 1024
# the specification's period matrices (rows), its step directions at the outer equator, h and the
# largest exact-flatness movement lower bound (percent of h), as tabled
SWEEP = {0: ((64, 0), (0, 16)), 15: ((56, 4), (-18, 17)), 30: ((51, 7), (-37, 15)), 45: ((38, 10), (-53, 13)),
         60: ((37, 15), (-51, 7)), 75: ((18, 17), (-56, 4)), 90: ((0, 16), (-64, 0))}
SPEC_DIRS = {0: (0.0, 90.0), 15: (14.83, 105.95), 30: (31.66, 118.77), 45: (45.55, 136.47), 60: (61.23, 148.34),
             75: (74.05, 165.17), 90: (90.0, 180.0)}
SPEC_H = {0: 0.780, 15: 0.698, 30: 0.682, 45: 0.699, 60: 0.682, 75: 0.698, 90: 0.780}
SPEC_BOUND_PCT = {0: 0.0, 15: 3.07, 30: 5.75, 45: 6.09, 60: 5.75, 75: 3.07, 90: 0.0}
H_TWIST = np.pi / 4
TWIST = {15: dict(bound=0.02516, witness_move=0.47044, tight=0.020, loose=0.50),
         30: dict(bound=0.05783, witness_move=0.93067, tight=0.040, loose=1.00),
         45: dict(bound=0.09585, witness_move=1.37172, tight=0.070, loose=1.45)}
SWEEP_CAPS = (0.02, 0.25)
CONTINUOUS_FIT_BOUND_M = 0.0482     # the spec's bound on the aligned grid's departure (rounded up)


def layout_ids():
    return [f"A{a:02d}" for a in SWEEP] + [f"B{a}" for a in TWIST]


def cases():
    """The 20 cases with their expected outcome (frozen here; the verifier must confirm each)."""
    out = []
    for a in SWEEP:
        for cap in SWEEP_CAPS:
            expected = "feasible" if a in (0, 90) else ("infeasible" if cap == 0.02 else "open")
            out.append(dict(id=f"A{a:02d}_c{int(round(cap * 100)):02d}", layout=f"A{a:02d}", cap_over_h=cap,
                            expected=expected))
    for a, t in TWIST.items():
        out.append(dict(id=f"B{a}_tight", layout=f"B{a}", cap_over_h=t["tight"], expected="infeasible"))
        out.append(dict(id=f"B{a}_loose", layout=f"B{a}", cap_over_h=t["loose"], expected="feasible"))
    return out


def torus(u, v):
    return np.stack(((R_MAJOR + R_MINOR * np.cos(v)) * np.cos(u), (R_MAJOR + R_MINOR * np.cos(v)) * np.sin(u),
                     R_MINOR * np.sin(v)), axis=-1)


# --- A: whole-surface sweep -----------------------------------------------------------------------

def sweep_layout(rows):
    """Lattice Z^2 modulo the columns of P. Vertices numbered in breadth-first order from k = (0, 0),
    neighbours +e1, +e2, -e1, -e2; face i = (k, k+e1, k+e1+e2, k+e2) for vertex i's lattice point k."""
    P = np.array(rows, dtype=np.int64)
    det = int(P[0, 0] * P[1, 1] - P[0, 1] * P[1, 0])
    assert det == N_PANELS, det
    adj = np.array([[P[1, 1], -P[0, 1]], [-P[1, 0], P[0, 0]]], dtype=np.int64)

    def key(k):
        a = adj @ k
        return int(a[0] % det), int(a[1] % det)

    index, rep = {}, []
    queue = deque([np.array([0, 0], dtype=np.int64)])
    steps = [np.array(s, dtype=np.int64) for s in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    while queue:
        k = queue.popleft()
        kk = key(k)
        if kk in index:
            continue
        index[kk] = len(rep)
        rep.append(k)
        for s in steps:
            if key(k + s) not in index:
                queue.append(k + s)
    assert len(rep) == N_PANELS
    K = np.array(rep, dtype=np.int64)
    Pinv = np.linalg.inv(P.astype(float))
    offsets = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=np.int64)
    F = np.array([[index[key(k + o)] for o in offsets] for k in K], dtype=np.int64)
    lifted = 2 * np.pi * np.einsum("ij,fcj->fci", Pinv, (K[:, None, :] + offsets[None]).astype(float))
    uv = 2 * np.pi * (K.astype(float) @ Pinv.T)
    V = torus(uv[:, 0], uv[:, 1])
    d = np.diag([R_MAJOR + R_MINOR, R_MINOR]) @ Pinv
    dirs = [float(np.degrees(np.arctan2(d[1, c], d[0, c]))) for c in range(2)]
    return V, F, dict(period_rows=P.tolist(), determinant=det, lattice_point=K.tolist(),
                      face_lifted_uv=lifted.tolist(), step_directions_outer_equator_deg=dirs)


# --- B: paired local twists -----------------------------------------------------------------------

def aligned_indexing():
    i, j = np.meshgrid(np.arange(64), np.arange(16), indexing="ij")
    ids = 16 * i + j
    F = np.stack((ids, np.roll(ids, -1, axis=0), np.roll(np.roll(ids, -1, axis=0), -1, axis=1),
                  np.roll(ids, -1, axis=1)), axis=-1).reshape(-1, 4)
    x = (((i + 32) % 64) - 32) * H_TWIST
    y = (((j + 8) % 16) - 8) * H_TWIST
    return x.ravel(), y.ravel(), F.astype(np.int64)


def twist_layout(deg):
    x, y, F = aligned_indexing()
    a = np.radians(deg)
    r = np.hypot(x, y)
    s = np.clip((r / H_TWIST - 1.5) / 2.5, 0.0, 1.0)
    th = a * (1 - 3 * s ** 2 + 2 * s ** 3)
    xp = np.cos(th) * x - np.sin(th) * y
    yp = np.sin(th) * x + np.cos(th) * y
    V = torus(xp / 8, yp / 2)
    W = torus(x / 8, y / 2)
    moved = np.flatnonzero(th != 0)
    return V, W, F, dict(H_m=H_TWIST, twisted_vertices=moved.tolist(), full_turn_vertices=np.flatnonzero(s == 0).tolist(),
                         xy=np.column_stack((x, y)).tolist())


# --- writing --------------------------------------------------------------------------------------

def write_obj(path, V, F, title):
    with open(path, "w") as fh:
        fh.write(f"# {title}\n# units: metres; coordinates printed with %.17g\n")
        for p in V:
            fh.write("v " + " ".join(format(float(c), ".17g") for c in p) + "\n")
        for f in F:
            fh.write("f " + " ".join(str(int(k) + 1) for k in f) + "\n")


def jdump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(out: Path):
    if out.exists():
        raise SystemExit(f"refusing to write into existing {out}: choose a new folder")
    for sub in ("inputs", "witnesses", "layout"):
        (out / sub).mkdir(parents=True)
    meshes, fixtures = {}, dict(torus=dict(R_m=R_MAJOR, r_m=R_MINOR), verifier=vf.VERSION, layouts={})
    for a, rows in SWEEP.items():
        lid = f"A{a:02d}"
        V, F, lay = sweep_layout(rows)
        write_obj(out / "inputs" / f"{lid}.obj", V, F, f"{lid}: whole-surface sweep, requested turn {a} deg")
        jdump(out / "layout" / f"{lid}.json", lay)
        meshes[lid] = dict(input=out / "inputs" / f"{lid}.obj")
        fixtures["layouts"][lid] = dict(kind="sweep", requested_turn_deg=a, period_rows=lay["period_rows"],
                                        step_directions_outer_equator_deg=lay["step_directions_outer_equator_deg"])
    for a in TWIST:
        lid = f"B{a}"
        V, W, F, lay = twist_layout(a)
        write_obj(out / "inputs" / f"{lid}.obj", V, F, f"{lid}: aligned grid with a local twist of {a} deg")
        write_obj(out / "witnesses" / f"{lid}.obj", W, F, f"{lid}: independent planar witness (aligned grid)")
        jdump(out / "layout" / f"{lid}.json", lay)
        meshes[lid] = dict(input=out / "inputs" / f"{lid}.obj", witness=out / "witnesses" / f"{lid}.obj")
        fixtures["layouts"][lid] = dict(kind="local twist", target_turn_deg=a, twisted_vertices=len(lay["twisted_vertices"]))
    # every number below is read back from the written OBJ files
    checks = {}
    for lid, paths in meshes.items():
        V, F = vf.read_obj(paths["input"])
        h = vf.median_edge(V, F)
        as_input = vf.check(V, F, V, F, cap=None, h=h, require_flat=False)
        desc = vf.describe(V, F)
        bounds = vf.certificate(V, F, cap=0.0, h=h)
        fixtures["layouts"][lid].update(h_m=h, input_check=_brief(as_input), description=desc,
                                        lower_bound_over_h=bounds["lower_bound_over_h"])
        checks[lid] = dict(V=V, F=F, h=h, input_ok=as_input["passed"])
    spec = spec_agreement(fixtures)
    labels = {}
    for case in cases():
        c = checks[case["layout"]]
        cap = case["cap_over_h"] * c["h"]
        cert = vf.certificate(c["V"], c["F"], cap, c["h"])
        rec = dict(case, cap_m=cap, certificate=_cert_brief(cert))
        if case["expected"] == "feasible":
            if case["layout"].startswith("A"):
                Vw, Fw, src = c["V"], c["F"], "the input itself (zero movement)"
            else:
                Vw, Fw = vf.read_obj(meshes[case["layout"]]["witness"])
                src = f"witnesses/{case['layout']}.obj"
            w = vf.check(Vw, Fw, c["V"], c["F"], cap, c["h"])
            rec.update(witness=src, witness_check=w, confirmed=bool(w["passed"] and not cert["obstructed"]))
            if case["layout"].startswith("B"):
                rec["continuous_fit_bound_m"] = CONTINUOUS_FIT_BOUND_M
        elif case["expected"] == "infeasible":
            rec["confirmed"] = bool(cert["obstructed"])
        else:
            rec["confirmed"] = bool(not cert["obstructed"])    # open: the bound must not settle it
        rec["input_valid"] = c["input_ok"]
        rec["confirmed"] = bool(rec["confirmed"] and c["input_ok"])
        labels[case["id"]] = rec
    jdump(out / "labels.json", dict(cases=labels, all_confirmed=all(r["confirmed"] for r in labels.values()),
                                    spec_agreement=spec))
    jdump(out / "fixtures.json", fixtures)
    write_previews(out, checks, labels)
    manifest = {str(p.relative_to(out)): sha256(p) for p in sorted(out.rglob("*")) if p.is_file()}
    jdump(out / "manifest.json", dict(files=manifest, created_by="scripts/increment15_fixtures.py",
                                      script_sha256=sha256(__file__), verifier_sha256=sha256(vf.__file__)))
    return labels, spec


def _brief(rec):
    keep = {k: rec[k] for k in ("passed", "failed", "h_m", "topology") if k in rec}
    if "orientation" in rec:
        keep["orientation"] = dict(flipped=len(rec["orientation"]["flipped_faces"]), passed=rec["orientation"]["passed"])
    if "contacts" in rec:
        c = rec["contacts"]
        keep["contacts"] = dict(face_pairs=len(c["face_pairs"]), pairs_checked=c["pairs_checked"],
                                nearest_nonadjacent_over_h=c["nearest_nonadjacent_over_h"], passed=c["passed"])
    if "shape" in rec:
        keep["shape"] = {k: rec["shape"][k] for k in ("angle_min", "angle_max", "edge_min_over_h", "edge_max_over_h", "passed")}
        keep["shape"].update(nonconvex=len(rec["shape"]["nonconvex_or_degenerate_faces"]),
                             angle_faces=len(rec["shape"]["angle_faces"]), short_edges=len(rec["shape"]["short_edges"]))
    if "flatness" in rec:
        keep["flatness"] = {k: rec["flatness"][k] for k in ("normalized_max", "abs_max_m", "worst_face")}
    if "fit" in rec:
        keep["fit"] = rec["fit"]
    return keep


def _cert_brief(c):
    return {k: c[k] for k in ("cap_m", "cap_over_h", "obstructed", "worst_face", "worst_margin_m", "worst_margin_over_h",
                              "lower_bound_m", "lower_bound_over_h")} | dict(obstructing_faces=len(c["faces"]),
                                                                            face_ids=c["faces"])


def spec_agreement(fixtures):
    """The specification's tabled values against the regenerated fixtures (exit criterion 1.2)."""
    rows = {}
    for a in SWEEP:
        L = fixtures["layouts"][f"A{a:02d}"]
        dirs = L["step_directions_outer_equator_deg"]
        rows[f"A{a:02d}"] = dict(
            directions=dirs, spec_directions=SPEC_DIRS[a],
            directions_ok=bool(all(abs(x - y) <= 0.005 + 1e-12 for x, y in zip(dirs, SPEC_DIRS[a]))),
            h_m=L["h_m"], spec_h_m=SPEC_H[a], h_ok=bool(abs(L["h_m"] - SPEC_H[a]) <= 0.0005 + 1e-12),
            bound_pct=100 * L["lower_bound_over_h"], spec_bound_pct=SPEC_BOUND_PCT[a],
            bound_ok=bool(abs(100 * L["lower_bound_over_h"] - SPEC_BOUND_PCT[a]) <= 0.005 + 1e-12))
    for a, t in TWIST.items():
        L = fixtures["layouts"][f"B{a}"]
        rows[f"B{a}"] = dict(bound_over_h=L["lower_bound_over_h"], spec_bound_over_h=t["bound"],
                             bound_ok=bool(abs(L["lower_bound_over_h"] - t["bound"]) <= 0.000005 + 1e-12))
    return dict(rows=rows, all_ok=all(all(v for k, v in r.items() if k.endswith("_ok")) for r in rows.values()))


# --- previews -------------------------------------------------------------------------------------

def write_previews(out, checks, labels):
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["svg.hashsalt"] = "increment15"
    from matplotlib import pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    import rhino3dm as r3

    ids = layout_ids()
    vmax = max(vf.certificate(checks[i]["V"], checks[i]["F"], 0.0, checks[i]["h"])["lower_bound_over_h"] for i in ids)
    fig = plt.figure(figsize=(20, 10), facecolor="white")
    fig.suptitle("Increment 15 inputs: each panel's smallest possible corner movement to become flat (r0 / h)",
                 fontsize=15, weight="bold")
    cmap = plt.get_cmap("viridis")
    for n, lid in enumerate(ids):
        c = checks[lid]
        _, _, s, _ = vf.best_fit(c["V"], c["F"])
        r0 = s[:, 2] / 2 / c["h"]
        ax = fig.add_subplot(2, 5, n + 1, projection="3d")
        poly = c["V"][c["F"]]
        show = np.ones(len(poly), bool)
        if lid.startswith("B"):                      # 3D axes do not clip: draw only the patch in view
            cen = poly.mean(axis=1)
            show = (cen[:, 0] > 4.2) & (np.abs(cen[:, 1]) < 3.4)
        coll = Poly3DCollection(poly[show], facecolors=cmap(r0[show] / max(vmax, 1e-12)), edgecolors="#333333",
                                linewidths=0.15 if lid.startswith("A") else 0.4)
        ax.add_collection3d(coll)
        if lid.startswith("A"):
            ax.set_xlim(-8.5, 8.5), ax.set_ylim(-8.5, 8.5), ax.set_zlim(-8.5, 8.5)
            ax.view_init(elev=38, azim=-35)
            where = "whole torus"
        else:                              # close-up of the twisted patch round the outer equator at +X
            ax.set_xlim(4.0, 10.0), ax.set_ylim(-3.0, 3.0), ax.set_zlim(-3.0, 3.0)
            ax.view_init(elev=8, azim=0)
            where = "close-up at +X"
        ax.set_box_aspect((1, 1, 1), zoom=1.35)
        ax.set_axis_off()
        cap = "0.02h" if lid.startswith("A") else f"{TWIST[int(lid[1:])]['tight']:.3f}h"
        tight = labels[f"{lid}_c02" if lid.startswith("A") else f"{lid}_tight"]["certificate"]
        ax.set_title(f"{lid} ({where})\nlargest r0 = {r0.max():.4f} h\n{tight['obstructing_faces']} faces "
                     f"obstruct a cap of {cap}", fontsize=10)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, vmax))
    fig.colorbar(sm, ax=fig.axes, shrink=0.5, label="r0 / h", location="right")
    fig.savefig(out / "preview_inputs.png", dpi=110, metadata={"Software": None})
    plt.close(fig)

    model = r3.File3dm()
    model.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    spacing = 20.0

    def add_layer(name, rgb):
        layer = r3.Layer()
        layer.Name = name
        layer.Color = (*rgb, 255)
        return model.Layers.Add(layer)

    def add_mesh(V, F, layer, name, dx, dy, outlines=None):
        # rhino3dm keeps mesh vertices in single precision (a visual surface only); panel outlines
        # are closed polylines, which keep double precision
        mesh = r3.Mesh()
        mesh.Vertices.UseDoublePrecisionVertices = True
        for x, y, z in V:
            mesh.Vertices.Add(float(x + dx), float(y + dy), float(z))
        for a, b, cc, d in F:
            mesh.Faces.AddFace(int(a), int(b), int(cc), int(d))
        mesh.Normals.ComputeNormals()
        attrs = r3.ObjectAttributes()
        attrs.LayerIndex = layer
        attrs.Name = name
        model.Objects.AddMesh(mesh, attrs)
        if outlines is not None:
            for k, f in enumerate(F):
                pl = r3.Polyline()
                for i in list(f) + [f[0]]:
                    pl.Add(float(V[i, 0] + dx), float(V[i, 1] + dy), float(V[i, 2]))
                oa = r3.ObjectAttributes()
                oa.LayerIndex = outlines
                oa.Name = f"{name} panel {k}"
                model.Objects.AddPolyline(pl, oa)

    placed = []
    for n, lid in enumerate(ids):
        c = checks[lid]
        dx = spacing * (n % 5)
        dy = -spacing * (n // 5)
        add_mesh(c["V"], c["F"], add_layer(f"{lid} input", (60, 60, 60)), f"{lid} input", dx, dy,
                 outlines=add_layer(f"{lid} input panel outlines (exact)", (20, 20, 20)))
        placed.append((f"{lid} input", c["V"], c["F"], dx, dy))
        tight = labels[f"{lid}_c02" if lid.startswith("A") else f"{lid}_tight"]["certificate"]["face_ids"]
        if tight:
            Fo = c["F"][tight]
            used = np.unique(Fo)
            remap = -np.ones(len(c["V"]), np.int64)
            remap[used] = np.arange(len(used))
            add_mesh(c["V"][used], remap[Fo], add_layer(f"{lid} obstructing faces at the tight cap", (200, 40, 40)),
                     f"{lid} obstructing", dx, dy)
        if lid.startswith("B"):
            Vw, Fw = vf.read_obj(out / "witnesses" / f"{lid}.obj")
            add_mesh(Vw, Fw, add_layer(f"{lid} witness", (30, 120, 130)), f"{lid} witness", dx, dy - 2 * spacing,
                     outlines=add_layer(f"{lid} witness panel outlines (exact)", (10, 70, 80)))
            placed.append((f"{lid} witness", Vw, Fw, dx, dy - 2 * spacing))
    path = out / "inputs_and_witnesses.3dm"
    assert model.Write(str(path), 8)
    back = r3.File3dm.Read(str(path))
    assert back.Settings.ModelUnitSystem == r3.UnitSystem.Meters
    got = {o.Attributes.Name: o.Geometry for o in back.Objects}
    mesh_worst, outline_worst = 0.0, 0.0
    for name, V, F, dx, dy in placed:
        m = got[name]
        P = np.array([[p.X - dx, p.Y - dy, p.Z] for p in m.Vertices])
        mesh_worst = max(mesh_worst, float(np.abs(P - V).max()))
        assert m.IsValid and m.IsClosed and m.Faces.QuadCount == N_PANELS, name
        for k, f in enumerate(F):
            curve = got[f"{name} panel {k}"]
            pts = np.array([[curve.Point(i).X - dx, curve.Point(i).Y - dy, curve.Point(i).Z]
                            for i in range(curve.PointCount)])
            outline_worst = max(outline_worst, float(np.abs(pts - V[list(f) + [f[0]]]).max()))
    assert outline_worst <= 1e-12, outline_worst
    assert mesh_worst <= 1e-5, mesh_worst
    Path(out / "inputs_and_witnesses.3dm.check.txt").write_text(
        f"reopened {len(placed)} meshes and their panel outlines (layout offsets removed).\n"
        f"panel outlines (double precision): largest coordinate difference {outline_worst:.3e} m\n"
        f"shaded meshes (rhino3dm keeps single precision; visual only): largest difference {mesh_worst:.3e} m\n"
        "The OBJ files, not this Rhino file, are the numerical evidence.\n")


def compare(a: Path, b: Path):
    ma = json.loads((a / "manifest.json").read_text())["files"]
    mb = json.loads((b / "manifest.json").read_text())["files"]
    visual = lambda k: k.endswith((".png", ".3dm"))
    diff = sorted(k for k in set(ma) | set(mb) if not visual(k) and ma.get(k) != mb.get(k))
    vis = sorted(k for k in set(ma) | set(mb) if visual(k) and ma.get(k) != mb.get(k))
    return dict(identical=not diff, differing=diff, visual_files_differing=vis, compared=len(set(ma) | set(mb)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--compare", type=Path, nargs=2)
    a = ap.parse_args(argv)
    if a.compare:
        r = compare(*a.compare)
        print(json.dumps(r, indent=1))
        return 0 if r["identical"] else 1
    if not a.out or not a.out.is_absolute():
        raise SystemExit("--out needs an absolute path to a new folder")
    labels, spec = build(a.out)
    for cid, r in labels.items():
        cert = r["certificate"]
        extra = f" witness move {r['witness_check']['movement']['max_m'] / r['witness_check']['h_m']:.5f}h" \
            if "witness_check" in r else ""
        print(f"{cid:11s} expected {r['expected']:10s} confirmed={r['confirmed']} "
              f"obstructing={cert['obstructing_faces']:4d} bound={cert['lower_bound_over_h']:.5f}h{extra}")
    print("spec agreement:", spec["all_ok"])
    return 0 if all(r["confirmed"] for r in labels.values()) and spec["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
