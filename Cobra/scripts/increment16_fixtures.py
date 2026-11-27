#!/usr/bin/env python3
"""Increment 16 (INCREMENT_16_SUPPLIED_GRID_DEMO.md), part 1: the held-out dome's fixtures and labels.

    PY scripts/increment16_fixtures.py --out /absolute/new/folder
    PY scripts/increment16_fixtures.py --compare FOLDER_A FOLDER_B

The patch z = rho^2 / (2 c), c = 10 m, 6 <= rho <= 16 m, 0 <= theta <= 90 degrees. Layouts: D00 (the ring-meridian
grid, flat), D15/D30/D45 (smooth local twists of it), W (a whole-patch twist with the perimeter unmoved). Labels come
only from the independent verifier (scripts/increment16_verify.py). Inputs go to inputs/ (exact OBJ plus, per
layout, a .3dm holding exactly one NURBS surface on layer "Cobra surface" and one display grid on "Cobra grid"),
witnesses to witnesses/, lattice data to layout/. Nothing from facade_copilot is used here.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_fixtures as fx15  # noqa: E402
import increment15_verify as vf  # noqa: E402
import increment16_verify as dv  # noqa: E402

NT, NR = 24, 16
THC, RHOC = np.pi / 4, 11.0
TWISTS = (15, 30, 45)
W_TURN = 30.0
SWEEP_CAPS = (0.02, 0.25)
TIGHT_STEP, TIGHT_SHARE = 0.0005, 0.75
LOOSE_STEP, LOOSE_MARGIN = 0.05, 0.01


def grid():
    th = np.linspace(dv.TH0, dv.TH1, NT + 1)
    rh = np.linspace(dv.RHO0, dv.RHO1, NR + 1)
    T, R = np.meshgrid(th, rh, indexing="ij")
    ids = np.arange((NT + 1) * (NR + 1)).reshape(NT + 1, NR + 1)           # vertex (i, j) has index 17 i + j
    F = np.stack((ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]), -1).reshape(-1, 4)   # upward winding
    return T.ravel(), R.ravel(), F.astype(np.int64)


def chart():
    k = math.sqrt(1 + (RHOC / dv.C_PAR) ** 2)
    return k


def turned(T, R, angle):
    """Turn (theta, rho) by `angle` (radians, per vertex) in the chart orthonormal at the centre. A vertex whose turn
    is exactly zero is returned unchanged (no round trip through the chart)."""
    k = chart()
    x, y = RHOC * (T - THC), k * (R - RHOC)
    xp = np.cos(angle) * x - np.sin(angle) * y
    yp = np.sin(angle) * x + np.cos(angle) * y
    Tn, Rn = THC + xp / RHOC, RHOC + yp / k
    keep = angle == 0
    return np.where(keep, T, Tn), np.where(keep, R, Rn)


def layouts():
    T, R, F = grid()
    V0 = dv.patch_point(T, R)
    H = vf.median_edge(V0, F)
    out = {"D00": dict(V=V0, F=F, kind="ring-meridian grid", turned=[])}
    k = chart()
    x, y = RHOC * (T - THC), k * (R - RHOC)
    r = np.hypot(x, y)
    for deg in TWISTS:
        s = np.clip((r / H - 1.5) / 2.5, 0.0, 1.0)
        ang = math.radians(deg) * (1 - 3 * s ** 2 + 2 * s ** 3)
        Tn, Rn = turned(T, R, ang)
        out[f"D{deg}"] = dict(V=dv.patch_point(Tn, Rn), F=F, kind=f"local twist {deg} deg", turned=np.flatnonzero(ang != 0).tolist(),
                              witness=V0, theta=Tn, rho=Rn)
    u = 2 * np.minimum(T - dv.TH0, dv.TH1 - T) / (dv.TH1 - dv.TH0)
    v = 2 * np.minimum(R - dv.RHO0, dv.RHO1 - R) / (dv.RHO1 - dv.RHO0)
    t = np.clip(np.minimum(u, v), 0.0, 1.0)
    w = 3 * t ** 2 - 2 * t ** 3
    Tn, Rn = turned(T, R, math.radians(W_TURN) * w)
    out["W"] = dict(V=dv.patch_point(Tn, Rn), F=F, kind=f"whole-patch twist {W_TURN:.0f} deg", turned=np.flatnonzero(w != 0).tolist(),
                    theta=Tn, rho=Rn)
    return out, H


def cases(bounds, moves):
    """The 10 cases with their caps (in h, from the rules) and expected outcomes."""
    out = []
    for cap in SWEEP_CAPS:
        out.append(dict(id=f"D00_c{int(round(cap * 100)):02d}", layout="D00", cap_over_h=cap, expected="feasible"))
    for deg in TWISTS:
        L = f"D{deg}"
        tight = math.floor(TIGHT_SHARE * bounds[L] / TIGHT_STEP + 1e-9) * TIGHT_STEP
        loose = math.ceil((moves[L] + LOOSE_MARGIN) / LOOSE_STEP - 1e-9) * LOOSE_STEP
        out.append(dict(id=f"{L}_tight", layout=L, cap_over_h=round(tight, 6), expected="infeasible"))
        out.append(dict(id=f"{L}_loose", layout=L, cap_over_h=round(loose, 6), expected="feasible"))
    for cap in SWEEP_CAPS:
        out.append(dict(id=f"W_c{int(round(cap * 100)):02d}", layout="W", cap_over_h=cap, expected=None))  # set below
    return out


def nurbs_surface():
    import rhino3dm as r3
    c, r1, r2 = dv.C_PAR, dv.RHO0, dv.RHO1
    crv = r3.NurbsCurve(3, False, 3, 3)
    pts = [(r1, r1 * r1 / (2 * c)), ((r1 + r2) / 2, r1 * r1 / (2 * c) + (r1 / c) * (r2 - r1) / 2), (r2, r2 * r2 / (2 * c))]
    for i, (x, z) in enumerate(pts):
        crv.Points[i] = r3.Point4d(x, 0, z, 1)
    for i, kv in enumerate((0, 0, 1, 1)):
        crv.Knots[i] = kv
    return r3.RevSurface.Create(crv, r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), dv.TH0, dv.TH1).ToNurbsSurface()


def nurbs_agreement(ns, n=41):
    du, dw = ns.Domain(0), ns.Domain(1)
    err = 0.0
    for a in np.linspace(du.T0, du.T1, n):
        for b in np.linspace(dw.T0, dw.T1, n):
            P = ns.PointAt(a, b)
            err = max(err, float(dv.patch_closest(np.array([[P.X, P.Y, P.Z]]))[0][0]))
    return err


def write_surface_3dm(path, ns):
    """The command's surface file: exactly one object, the NURBS surface, model units metres."""
    import rhino3dm as r3
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    m.Objects.AddSurface(ns)
    assert m.Write(str(path), 8)


def write_display_3dm(path, ns, V, F):
    """For looking at only (never a command input): the surface and the grid as a display mesh."""
    import rhino3dm as r3
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    for name in ("Cobra surface", "Cobra grid (display only)"):
        L = r3.Layer()
        L.Name = name
        m.Layers.Add(L)
    a = r3.ObjectAttributes()
    a.LayerIndex = 0
    m.Objects.AddSurface(ns, a)
    mesh = r3.Mesh()
    for q in V:
        mesh.Vertices.Add(*map(float, q))
    for f in F:
        mesh.Faces.AddFace(*map(int, f))
    mesh.Normals.ComputeNormals()
    b = r3.ObjectAttributes()
    b.LayerIndex = 1
    b.Name = "display only: the exact grid is inputs/<layout>.obj"
    m.Objects.AddMesh(mesh, b)
    assert m.Write(str(path), 8)


LIMITS = dv.Limits()                 # the frozen output limits (fit 0.15h, edges 0.25h, angles 20-160, eps 1e-10, guard 1e-8h)


def build(out: Path):
    if out.exists():
        raise SystemExit(f"refusing to write into existing {out}")
    for sub in ("inputs", "witnesses", "layout", "preview"):
        (out / sub).mkdir(parents=True)
    L, H = layouts()
    ns = nurbs_surface()
    agree = nurbs_agreement(ns)
    assert agree < 1e-12, agree
    write_surface_3dm(out / "inputs" / "surface.3dm", ns)
    matched, match_rec = dv.match_reference(out / "inputs" / "surface.3dm", "m")
    assert matched == "dome", match_rec
    fixtures = dict(surface=dict(c_m=dv.C_PAR, rho_m=[dv.RHO0, dv.RHO1], theta_deg=[0, 90],
                                 nurbs_max_distance_to_formula_m=agree, reference_match=match_rec),
                    verifier=dv.VERSION, limits=dict(vars(LIMITS)), H_m=H, layouts={})
    checks, bounds, moves = {}, {}, {}
    D00 = None
    for name, lay in L.items():
        fx15.write_obj(out / "inputs" / f"{name}.obj", lay["V"], lay["F"], f"{name}: {lay['kind']} on the dome patch")
        V, F = dv.read_obj_strict(out / "inputs" / f"{name}.obj")
        D00 = V if name == "D00" else D00
        write_display_3dm(out / "preview" / f"{name}.3dm", ns, V, F)
        h = vf.median_edge(V, F)
        as_input = dv.check_input(V, F, "m", LIMITS)
        bounds[name] = dv.certificate(V, F, 0.0, h, LIMITS.eps_flat, LIMITS.guard_ratio)["lower_bound_over_h"]
        rec = dict(kind=lay["kind"], h_m=h, turned_vertices=len(lay["turned"]), lower_bound_over_h=bounds[name],
                   input_valid=as_input["passed"], input_failed=as_input.get("failed", []),
                   input_side=as_input["winding"]["side"],
                   input_angle_range=[as_input["panels"]["angle_min"], as_input["panels"]["angle_max"]],
                   input_angle_faces_outside_limits=as_input["panels"]["angle_faces"],
                   input_edge_min_over_h=as_input["panels"]["edge_min_over_h"])
        if "theta" in lay:
            rec["inside_patch"] = bool((lay["theta"] >= dv.TH0).all() and (lay["theta"] <= dv.TH1).all()
                                       and (lay["rho"] >= dv.RHO0).all() and (lay["rho"] <= dv.RHO1).all())
        bnd = dv.boundary_vertices(F)
        rec["perimeter_bits_equal_to_D00"] = bool(dv.same_bits(V[bnd], D00[bnd]))
        if "witness" in lay:
            fx15.write_obj(out / "witnesses" / f"{name}.obj", lay["witness"], lay["F"], f"{name}: witness (the ring-meridian grid)")
            Wv, Wf = dv.read_obj_strict(out / "witnesses" / f"{name}.obj")
            moves[name] = float(np.linalg.norm(Wv - V, axis=1).max() / h)
            rec["witness_move_over_h"] = moves[name]
            rec["witness_same_faces_and_perimeter_bits"] = bool(np.array_equal(Wf, F) and dv.same_bits(Wv[bnd], V[bnd]))
        fx15.jdump(out / "layout" / f"{name}.json", dict(turned_vertices=lay["turned"], chart=dict(theta_c=THC, rho_c=RHOC, k=chart(), H_m=H)))
        fixtures["layouts"][name] = rec
        checks[name] = dict(V=V, F=F, h=h)
    labels = {}
    for case in cases(bounds, moves):
        c = checks[case["layout"]]
        lay = fixtures["layouts"][case["layout"]]
        cap = case["cap_over_h"] * c["h"]
        cert = dv.certificate(c["V"], c["F"], cap, c["h"], LIMITS.eps_flat, LIMITS.guard_ratio)
        rec = dict(case, cap_m=cap, certificate=cert)
        if case["layout"] == "W":
            rec["expected"] = "infeasible" if cert["obstructed"] else "open"
        if rec["expected"] == "feasible":
            if case["layout"] == "D00":
                Wv, Wf, src = c["V"], c["F"], "the input itself"
            else:
                Wv, Wf = dv.read_obj_strict(out / "witnesses" / f"{case['layout']}.obj")
                src = f"witnesses/{case['layout']}.obj"
            wc = dv.check(Wv, Wf, c["V"], c["F"], dv.Limits(**{**vars(LIMITS), "cap_ratio": case["cap_over_h"]}), "m", c["h"])
            wc.pop("completed_at", None)                     # clock readings: the labels must be reproducible
            rec.update(witness=src, witness_check=wc, confirmed=bool(wc["passed"] and not cert["obstructed"]))
        elif rec["expected"] == "infeasible":
            rec["confirmed"] = bool(cert["obstructed"])
        else:
            rec["confirmed"] = bool(not cert["obstructed"])         # "open": no expected answer, nothing to confirm
        rec["confirmed"] = bool(rec["confirmed"] and lay["input_valid"])
        rec["label"] = (rec["expected"] if rec["confirmed"] else "unlabelled") if rec["expected"] != "open" else "open"
        labels[case["id"]] = rec
    labelled = {cid: r for cid, r in labels.items() if r["label"] in ("feasible", "infeasible")}
    minimum = dict(control=any(cid.startswith("D00") for cid in labelled),
                   loose_witness=any(cid.endswith("_loose") for cid in labelled),
                   certified_tight=any(cid.endswith("_tight") for cid in labelled))
    # what the blind run may read: each case's id, layout and cap, and nothing about its expected answer
    fx15.jdump(out / "cases.json", dict(cases=[dict(id=cid, layout=r["layout"], cap_over_h=r["cap_over_h"])
                                               for cid, r in labels.items()],
                                        limits=dict(fit="0.15h", edge_min="0.25h", angle_min="20", flatness="1e-10",
                                                    perimeter="fixed", units="m")))
    fx15.jdump(out / "labels.json", dict(cases=labels, minimum_labelled_set=minimum,
                                         unlabelled=[cid for cid, r in labels.items() if r["label"] == "unlabelled"],
                                         open=[cid for cid, r in labels.items() if r["label"] == "open"]))
    fx15.jdump(out / "fixtures.json", fixtures)
    write_preview(out, checks)
    manifest = {str(q.relative_to(out)): fx15.sha256(q) for q in sorted(out.rglob("*")) if q.is_file()}
    fx15.jdump(out / "manifest.json", dict(files=manifest, created_by="scripts/increment16_fixtures.py",
                                           script_sha256=fx15.sha256(__file__), verifier_sha256=fx15.sha256(dv.__file__)))
    return labels, minimum


def write_preview(out, checks):
    import os
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    names = list(checks)
    fig = plt.figure(figsize=(4.2 * len(names), 4.6), facecolor="white")
    fig.suptitle("Increment 16 held-out dome inputs, coloured by each panel's smallest possible corner movement (r0 / h)",
                 fontsize=12, weight="bold")
    cmap = plt.get_cmap("viridis")
    vmax = max(vf.certificate(c["V"], c["F"], 0.0, c["h"])["lower_bound_over_h"] for c in checks.values()) or 1.0
    for n, name in enumerate(names):
        c = checks[name]
        _, _, s, _ = vf.best_fit(c["V"], c["F"])
        r0 = s[:, 2] / 2 / c["h"]
        ax = fig.add_subplot(1, len(names), n + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(c["V"][c["F"]], facecolors=cmap(r0 / vmax), edgecolors="#333333", linewidths=0.2))
        ax.set_xlim(0, 16), ax.set_ylim(0, 16), ax.set_zlim(0, 16)
        ax.view_init(elev=30, azim=45)
        ax.set_box_aspect((1, 1, 1), zoom=1.3)
        ax.set_axis_off()
        ax.set_title(f"{name}\nlargest r0 = {r0.max():.5f} h", fontsize=10)
    fig.savefig(out / "preview_inputs.png", dpi=100)
    plt.close(fig)


def compare(a: Path, b: Path):
    ma = json.loads((a / "manifest.json").read_text())["files"]
    mb = json.loads((b / "manifest.json").read_text())["files"]
    visual = lambda k: k.endswith((".png", ".3dm"))          # rhino3dm stamps files; PNGs carry font rendering
    diff = sorted(k for k in set(ma) | set(mb) if not visual(k) and ma.get(k) != mb.get(k))
    # the command's surface file is compared by content: degrees, counts, knots, homogeneous control points, units
    sa, sb = dv.read_nurbs(a / "inputs" / "surface.3dm"), dv.read_nurbs(b / "inputs" / "surface.3dm")
    same_surface = all(sa[k] == sb[k] for k in ("degrees", "counts", "knots", "units", "rational")) and dv.same_bits(sa["H"], sb["H"])
    if not same_surface:
        diff.append("inputs/surface.3dm (content)")
    return dict(identical=not diff, differing=diff, compared=len(set(ma) | set(mb)), surface_content_identical=same_surface)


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
    labels, minimum = build(a.out)
    for cid, r in labels.items():
        print(f"{cid:10s} cap {r['cap_over_h']:<7} label {r['label']:10s} "
              f"obstructing={len(r['certificate']['faces']):3d} bound={r['certificate']['lower_bound_over_h']:.5f}h")
    print("minimum labelled set:", minimum)
    return 0 if all(minimum.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
