#!/usr/bin/env python3
"""
POST-HOC DIAGNOSIS for Increment 01. Not part of the pre-registered result.

The pre-registered run (scripts/run_implicit_saddle.py) left the
field-assisted candidate at 7.6e-8 L, above the 1e-8 L target: phase B
reached 5e-9 L after one step, then rose and plateaued. Hypothesis: the
boundary rule chosen for this increment -- boundary vertices glide on the
network's own initial outline -- is linearized by GuidedProjection as "on the
tangent line of the NEAREST segment". The rotated networks have staircase
outlines, every boundary vertex sits on a corner shared by two segments, so
the chosen line can switch between iterations and the hard rows are not a
consistent target. The control's outline is straight, never switches, and
converges to rounding.

This script tests that hypothesis by holding phase A exactly as
pre-registered and varying ONLY the phase-B boundary treatment. It changes
no threshold and does not replace any pre-registered number: its output is
written separately to runs/implicit_saddle/diagnosis.json.
"""
import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np

import run_implicit_saddle as reg            # the pre-registered constants and helpers
from facade_copilot.experiments import implicit_saddle as ex
from facade_copilot.planarize.guided_projection import GuidedProjection
from facade_copilot.rhino_io import boundary_loop_edges


def nearest_segment(P, segs):
    P0, P1 = segs[:, 0], segs[:, 1]
    D = P1 - P0
    den = np.maximum(np.einsum("ij,ij->i", D, D), 1e-300)
    t = np.clip(np.einsum("bsj,sj->bs", P[:, None, :] - P0[None], D) / den, 0, 1)
    proj = P0[None] + t[:, :, None] * D[None]
    d2 = np.einsum("bsj,bsj->bs", proj - P[:, None], proj - P[:, None])
    return np.argmin(d2, axis=1)


def main():
    out = ROOT / "runs" / "implicit_saddle"
    surface = ex.ImplicitSaddleSurface(reg.SURFACE_A)
    L = ex.domain_diagonal(reg.SURFACE_A, reg.DOMAIN)
    supplied_fn = lambda x, y: ex.supplied_field(x, y, reg.SURFACE_A)

    def adjusted_fn(x, y):
        x = np.ravel(x); y = np.ravel(y)
        P = ex.S_point(x, y, reg.SURFACE_A)
        D1, D2 = ex.supplied_field(x, y, reg.SURFACE_A)
        a = ex.adjust_to_conjugate(P, D1, D2, reg.SURFACE_A)
        return a.U, a.W

    nets = dict(
        control=ex.coordinate_network(reg.N_CELLS, reg.DOMAIN, reg.SURFACE_A),
        supplied=ex.integrate_network("supplied_network", ex.sample_field(supplied_fn, reg.FINE_NODES, reg.FINE_EXTENT),
                                      reg.H, reg.DOMAIN, reg.STRONG_WEIGHT, reg.SURFACE_A),
        adjusted=ex.integrate_network("field_adjusted_network", ex.sample_field(adjusted_fn, reg.FINE_NODES, reg.FINE_EXTENT),
                                      reg.H, reg.DOMAIN, reg.STRONG_WEIGHT, reg.SURFACE_A))
    result = {"note": "POST-HOC diagnosis; phase A as pre-registered, phase B boundary varied only",
              "variants": {}}
    for k, n in nets.items():
        mesh = n.quad_mesh()
        be = boundary_loop_edges(mesh.F)
        segs = np.stack([mesh.V[be[:, 0]], mesh.V[be[:, 1]]], axis=1)
        bv = np.unique(be.ravel())
        VA = GuidedProjection(mesh, surface, reg.PHASE_A, boundary_segments=segs).solve(mesh.V)
        # segment switching under the pre-registered glide rule, per phase-B iteration
        prev = nearest_segment(VA[bv], segs)
        switches, corner_ties = [], 0
        # how many boundary vertices start exactly on a shared corner (two segments at ~0 distance)
        P0, P1 = segs[:, 0], segs[:, 1]
        for p in VA[bv]:
            d = np.minimum(np.linalg.norm(P0 - p, axis=1), np.linalg.norm(P1 - p, axis=1))
            corner_ties += int((d < 1e-6).sum() >= 2)
        for it in range(1, reg.PHASE_B.max_iters + 1):
            Vk = GuidedProjection(n.quad_mesh(VA), None, dataclasses.replace(reg.PHASE_B, max_iters=it),
                                  boundary_segments=segs).solve(VA)
            cur = nearest_segment(Vk[bv], segs)
            switches.append(int((cur != prev).sum())); prev = cur
        variants = {
            "glide_own_outline (pre-registered)": dict(cfg=reg.PHASE_B, segs=segs, fixed=None),
            "boundary_fixed": dict(cfg=dataclasses.replace(reg.PHASE_B, w_boundary=0.0), segs=None, fixed=bv),
            "boundary_free": dict(cfg=dataclasses.replace(reg.PHASE_B, w_boundary=0.0), segs=None, fixed=None),
        }
        result["variants"][k] = {"n_boundary_vertices": int(len(bv)),
                                 "boundary_vertices_on_shared_corners": corner_ties,
                                 "glide_segment_switches_per_phaseB_iteration": switches}
        for name, v in variants.items():
            tr = []
            for it in range(1, v["cfg"].max_iters + 1):
                g = GuidedProjection(n.quad_mesh(VA), None, dataclasses.replace(v["cfg"], max_iters=it),
                                     boundary_segments=v["segs"], fixed=v["fixed"])
                tr.append(float(ex.face_flatness(g.solve(VA), n.F).max() / L))
            Vf = GuidedProjection(n.quad_mesh(VA), None, v["cfg"], boundary_segments=v["segs"],
                                  fixed=v["fixed"]).solve(VA)
            val = ex.network_validity(Vf, n.F, n.h, surface, reg.VALIDITY, reg.DOMAIN)
            flat = ex.face_flatness(Vf, n.F).max() / L
            result["variants"][k][name] = dict(
                final_max_flatness_rel_L=float(flat), valid=val["valid"], failures=val["failures"],
                meets_target=bool(flat <= reg.FLAT_TARGET_REL),
                boundary_max_move=float(np.linalg.norm(Vf[bv] - VA[bv], axis=1).max()),
                surface_dev_max_rel_L=float(surface.distance(Vf).max() / L),
                trace_rel_L=tr)
            print(f"{k:9s} {name:36s} flat/L={flat:.2e} valid={val['valid']} "
                  f"target={'met' if flat <= reg.FLAT_TARGET_REL else 'MISSED'}  "
                  f"bdry move={result['variants'][k][name]['boundary_max_move']:.2e}")
        print(f"{k:9s} boundary verts on shared corners: {corner_ties}/{len(bv)}; "
              f"glide segment switches per phase-B iteration: {switches[:12]}...")
    (out / "diagnosis.json").write_text(json.dumps(reg.jsonable(result), indent=2) + "\n")
    print("wrote runs/implicit_saddle/diagnosis.json")


if __name__ == "__main__":
    main()
