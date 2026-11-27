#!/usr/bin/env python3
"""Increment 15, exit criterion 1.4: the legacy exploratory measures against the new verifier.

    PY scripts/increment15_reconcile.py --fixtures FIXTURE_FOLDER --out /absolute/new/folder

Two meshes are measured both ways:
  * the historical 216-face diagrid (runs/critic_graphics_20261124_i1KCzR/diagrid/supplied-diagrid.obj), made on
    an R = 3 m, r = 1 m torus. It is scaled by 2, which puts it exactly on the benchmark torus (R = 6 m, r = 2 m)
    and leaves every measure divided by h unchanged; the legacy values recorded in its results.json are
    reproduced first to show that;
  * the A45 sweep input from the fixture folder.
The legacy measures come from `quality()` in the exploratory run folder's closed.py, unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_verify as vf  # noqa: E402

LEGACY_RUN = ROOT / "runs/critic_graphics_20261124_i1KCzR"


def load_legacy():
    spec = importlib.util.spec_from_file_location("legacy_closed", LEGACY_RUN / "closed.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def legacy_reference(closed, m, n, scale):
    from facade_copilot.coverage import triangulate
    rv, rq = closed.torus(m, n)          # R = 3, r = 1
    return rv * scale, triangulate(rq)


def measure(closed, V, F, ref, h):
    rv, rf = ref
    leg = closed.quality(V, F, rv, rf, h)
    new = vf.check(V, F, V, F, cap=None, h=h, require_flat=False)
    cert = vf.certificate(V, F, 0.0, h)
    return leg, new, cert


def centre_offsets(V, F, h):
    """For a non-flat quad the legacy 'centre' (corner average) is not on the panel's two triangles.
    Returns its largest distance to the torus and to the 0-2 split triangles, both / h."""
    c = V[F].mean(axis=1)
    T = vf.triangles(F)
    off = np.minimum(vf.point_triangle_distance(c, *(V[T[0::2, k]] for k in range(3))),
                     vf.point_triangle_distance(c, *(V[T[1::2, k]] for k in range(3))))
    return float(vf.torus_distance(c).max() / h), float(off.max() / h)


def rows(name, leg, new, cert, h, V, F):
    fit = new["fit"]
    c_torus, c_off = centre_offsets(V, F, h)
    p2t = max(x["max_over_h"] for x in fit["panels_to_torus"].values())
    t2p = max(x["max_over_h"] for x in fit["torus_to_panels"].values())
    return [
        dict(mesh=name, measure="flatness", legacy="largest corner distance to best-fit plane / larger diagonal "
             "(planarity_residuals)", legacy_value=leg["normalized_flatness"],
             contract="same definition, own code", contract_value=new["flatness"]["normalized_max"],
             agree=abs(leg["normalized_flatness"] - new["flatness"]["normalized_max"]) <= 1e-12,
             note="Same measure; agreement to rounding is expected."),
        dict(mesh=name, measure="fourth corner off the plane of the other three, / h",
             legacy="corner 3 to the plane of corners 0, 1, 2", legacy_value=leg["worst_fourth_corner_to_plane_over_target"],
             contract="not used (depends on which corner is chosen); the certificate uses the best-fit-plane RMS r0",
             contract_value=cert["lower_bound_over_h"], agree=None,
             note="Different quantities. r0 is the smallest RMS corner move to any plane, so the legacy value is "
                  "not a movement bound."),
        dict(mesh=name, measure="panels to surface, / h", legacy="95th percentile and maximum at corners, centres "
             "and edge midpoints, to a triangulated reference mesh", legacy_value=leg["panel_to_ref_over_target"],
             contract="maximum over barycentric samples of both triangles (8 and 16 steps), exact torus distance",
             contract_value=p2t, agree=None,
             note=f"Different sample sets. The legacy centre is the corner average, which on a non-flat quad is not "
                  f"on the panel's two triangles (here up to {c_off:.4f} h off them, and {c_torus:.4f} h from the "
                  f"torus); the contract samples the triangles themselves densely against the exact torus. For flat "
                  f"panels the centre lies on the panel and this difference disappears."),
        dict(mesh=name, measure="surface to panels, / h", legacy="95th percentile and maximum from reference-mesh "
             "vertices and triangle centres to the panels", legacy_value=leg["ref_to_panel_over_target"],
             contract="maximum from exact torus points on 256 x 64 and 512 x 128 grids to the panels",
             contract_value=t2p, agree=None,
             note="Contract samples the exact surface; the legacy samples lie on the reference mesh."),
        dict(mesh=name, measure="panel shape", legacy="shape_state: edges >= 0.15 h, angles 20-160 deg, corner turns "
             "against the panel's own seed normal", legacy_value=dict(passing=leg["shape_pass"],
                                                                      reasons=leg["shape_fail_reasons"]),
             contract="edges >= 0.25 h, angles 20-160 deg, convex in the best-fit plane, nondegenerate area",
             contract_value=dict(passed=new["shape"]["passed"], angle_min=new["shape"]["angle_min"],
                                 angle_max=new["shape"]["angle_max"], edge_min_over_h=new["shape"]["edge_min_over_h"]),
             agree=None, note="The contract's edge limit is stricter (0.25 h against 0.15 h)."),
        dict(mesh=name, measure="crossings and contacts", legacy="transverse crossings of non-neighbouring faces",
             legacy_value=leg["transverse_nonadjacent_crossings"],
             contract="crossings plus any non-neighbouring faces closer than 1e-9 h",
             contract_value=len(new["contacts"]["face_pairs"]),
             agree=leg["transverse_nonadjacent_crossings"] == len(new["contacts"]["face_pairs"]),
             note="The contract also catches touching faces that do not cross."),
        dict(mesh=name, measure="winding", legacy="faces wound against the majority (minority count)",
             legacy_value=leg["minority_winding"], contract="faces whose normal does not point away from the torus core",
             contract_value=len(new["orientation"]["flipped_faces"]),
             agree=leg["minority_winding"] == len(new["orientation"]["flipped_faces"]),
             note="Both zero on a consistently outward mesh; the contract fixes the side instead of taking a vote."),
    ]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"refusing to write into existing {a.out}")
    a.out.mkdir(parents=True)
    closed = load_legacy()
    out = dict(legacy_script=str((LEGACY_RUN / "closed.py").relative_to(ROOT)),
               legacy_script_sha256=hashlib.sha256((LEGACY_RUN / "closed.py").read_bytes()).hexdigest(),
               verifier=vf.VERSION, rows=[])
    # 1. the historical diagrid: reproduce its recorded legacy values at the original scale first
    rec = json.loads((LEGACY_RUN / "diagrid/results.json").read_text())
    Vd, Fd = closed.obj(LEGACY_RUN / "diagrid/supplied-diagrid.obj")
    h1 = rec["median_input_edge"]
    leg1 = closed.quality(Vd, Fd, *legacy_reference(closed, 108, 48, 1.0), h1)
    recorded = rec["cases"]["supplied-diagrid"]
    keys = ("normalized_flatness", "worst_fourth_corner_to_plane_over_target", "panel_to_ref_over_target",
            "ref_to_panel_over_target", "transverse_nonadjacent_crossings", "minority_winding", "shape_pass")
    repro = {k: dict(recorded=recorded[k], now=leg1[k],
                     same=bool(np.allclose(recorded[k], leg1[k], rtol=1e-12, atol=1e-15))) for k in keys}
    out["historical_reproduced"] = repro
    V2 = 2.0 * Vd
    h2 = vf.median_edge(V2, Fd)
    leg2, new2, cert2 = measure(closed, V2, Fd, legacy_reference(closed, 108, 48, 2.0), h2)
    out["historical_scale_invariance"] = {k: dict(original=leg1[k], scaled=leg2[k],
                                                  same=bool(np.allclose(leg1[k], leg2[k], rtol=1e-9, atol=1e-12)))
                                          for k in keys}
    out["rows"] += rows("historical 216-face diagrid (scaled x2)", leg2, new2, cert2, h2, V2, Fd)
    out["historical_certificate_at_0.02h"] = {k: v for k, v in vf.certificate(V2, Fd, 0.02 * h2, h2).items()
                                              if k != "faces"}
    # 2. the A45 sweep input
    Va, Fa = vf.read_obj(a.fixtures / "inputs/A45.obj")
    ha = vf.median_edge(Va, Fa)
    lega, newa, certa = measure(closed, Va, Fa, legacy_reference(closed, 256, 64, 2.0), ha)
    out["rows"] += rows("A45 input", lega, newa, certa, ha, Va, Fa)
    out["inputs_sha256"] = {"A45.obj": hashlib.sha256((a.fixtures / "inputs/A45.obj").read_bytes()).hexdigest(),
                            "supplied-diagrid.obj": hashlib.sha256(
                                (LEGACY_RUN / "diagrid/supplied-diagrid.obj").read_bytes()).hexdigest()}
    (a.out / "reconciliation.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    md = ["| Mesh | Measure | Legacy | Legacy value | Contract | Contract value | Agree | Note |",
          "|---|---|---|---|---|---|---|---|"]
    fmt = lambda x: json.dumps(x, default=float) if not isinstance(x, float) else f"{x:.6g}"
    for r in out["rows"]:
        md.append("| " + " | ".join([r["mesh"], r["measure"], r["legacy"], fmt(r["legacy_value"]), r["contract"],
                                     fmt(r["contract_value"]), {True: "yes", False: "no", None: "n/a"}[r["agree"]],
                                     r["note"]]) + " |")
    (a.out / "reconciliation.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print("historical values reproduced:", all(v["same"] for v in repro.values()))
    print("scale invariance:", all(v["same"] for v in out["historical_scale_invariance"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
