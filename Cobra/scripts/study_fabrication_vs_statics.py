#!/usr/bin/env python3
"""
The trade-off, on the real gridshell: what does the fabrication win cost
structurally?

The delivered model braces every quad with a diagonal because the quads
are not flat enough to glaze. Planarizing them removes that reason --
502 diagonals become unnecessary for FABRICATION. But those diagonals are
also structure. This script prices that.

Four models, same sections, same applied load:

  1. as_built            design-intent geometry, main + diagonals
  2. as_built_unbraced   design-intent geometry, main only
  3. planarized_braced   planarized geometry,    main + diagonals
  4. planarized_unbraced planarized geometry,    main only   <-- the proposal

(2) is included so the effect of REMOVING BRACING is separated from the
effect of MOVING GEOMETRY; comparing only (1) against (4) would confound
the two.

Note the members are modelled as rigid-jointed beams. As a pin-jointed
truss the unbraced grid is a mechanism outright -- reported by
mechanism_check and printed below, because "this stands up only through
joint fixity" is a design statement, not a solver complaint.

Usage:
    python scripts/study_fabrication_vs_statics.py [--iters 4000]
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.rhino_io import load_quad_mesh, boundary_loop_edges
from facade_copilot.planarize.surface_geometry import MeshSurface, QuadMesh
from facade_copilot.planarize.solver import (GuidedProjectionSolver, SolverConfig,
                                             envelope_error)
from facade_copilot.planarize.constraints import build_constraints
from facade_copilot.statics import FrameModel, Section, mechanism_check

DEFAULT_3DM = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
MM = 1000.0
CACHE = ROOT / "runs/rhino_case/planarized_V.npy"

WEIGHTS = dict(planarity=1.0, proximity=10.0, fairness=0.02, edge_length=0.02,
               aspect_ratio=0.01, boundary=8.0, feature=10.0)
AREA_LOAD_PA = 1500.0     # cladding + imposed, a representative roof value
SECTION = Section()       # same section everywhere: comparison, not design


def panel_rms_mm(V, F):
    pts = V[F]
    cen = pts - pts.mean(axis=1, keepdims=True)
    _, _, Vt = np.linalg.svd(cen)
    d = np.einsum("nij,nj->ni", cen, Vt[:, 2, :])
    return np.sqrt(np.mean(d ** 2, axis=1)) * MM


def planarize(mesh, surface, segments, V_m, iters):
    if CACHE.exists():
        cached = np.load(CACHE)
        if cached.shape == V_m.shape:
            print(f"using cached planarized geometry ({CACHE.name})")
            return cached
    terms = build_constraints(mesh, surface, WEIGHTS, boundary_segments=segments)
    cfg = SolverConfig(
        max_iters=iters, verbose=False, tol_planarity=1e-7, tol_step=1e-12,
        weight_schedule={"planarity": lambda it: 1.0 + min(1.0, it / 500.0) * 400.0})
    t0 = time.perf_counter()
    V = GuidedProjectionSolver(mesh, surface, terms, cfg).solve(V_m.copy())
    print(f"planarized in {time.perf_counter() - t0:.1f}s ({iters} iterations)")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.save(CACHE, V)
    return V


def analyse(name, nodes, members, supports):
    model = FrameModel(nodes, members, SECTION)
    load = model.area_load(AREA_LOAD_PA) + model.self_weight_load()
    res = model.solve(supports=supports, load=load, fix_rotations=False)
    chk = mechanism_check(nodes, members, supports)
    row = dict(
        model=name, n_members=int(len(members)),
        mass_kg=round(res.total_mass, 1),
        strain_energy_J=float(res.strain_energy),
        max_deflection_mm=float(res.max_displacement * MM),
        max_axial_kN=float(np.abs(res.axial_forces).max() / 1e3),
        truss_stable=chk["is_truss_stable"],
        truss_mechanisms=int(chk["n_mechanisms"]),
    )
    print(f"  {name:22s} members={row['n_members']:5d} mass={row['mass_kg']:9.0f}kg "
          f"U={row['strain_energy_J']:11.4g}J  max_defl={row['max_deflection_mm']:8.2f}mm "
          f"truss_stable={str(row['truss_stable']):5s} mech={row['truss_mechanisms']}")
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT_3DM))
    ap.add_argument("--iters", type=int, default=4000)
    ap.add_argument("--out", default="runs/rhino_case/fabrication_vs_statics.json")
    args = ap.parse_args()

    rec = load_quad_mesh(args.file)
    print(rec.summary())

    V_m = rec.mesh.V / MM
    mesh = QuadMesh(V=V_m.copy(), F=rec.mesh.F, boundary=rec.mesh.boundary,
                    feature=rec.mesh.feature, edges=rec.mesh.edges)
    surface = MeshSurface(rec.target_vertices / MM, rec.target_triangles)
    be = boundary_loop_edges(rec.mesh.F)
    segments = np.stack([V_m[be[:, 0]], V_m[be[:, 1]]], axis=1)

    main_edges = rec.mesh.edges.astype(np.intp)
    diagonals = np.array(
        [e for e, role in rec.edge_roles.items() if role == "Diagonals"],
        dtype=np.intp)
    braced = np.vstack([main_edges, diagonals])
    supports = rec.mesh.boundary.astype(np.intp)
    print(f"main={len(main_edges)} diagonals={len(diagonals)} "
          f"supports={len(supports)} (pinned)")

    V_flat = planarize(mesh, surface, segments, V_m, args.iters)

    rms_before = panel_rms_mm(V_m, mesh.F)
    rms_after = panel_rms_mm(V_flat, mesh.F)
    env_after = envelope_error(V_flat, surface) * MM
    print(f"\nFABRICATION")
    print(f"  panel out-of-plane mean {rms_before.mean():.2f} -> {rms_after.mean():.2f} mm"
          f"  (max {rms_before.max():.1f} -> {rms_after.max():.1f})")
    for t in (2.0, 5.0, 10.0, 20.0):
        print(f"    flat to {t:5.1f} mm: {int((rms_before<=t).sum()):4d} -> "
              f"{int((rms_after<=t).sum()):4d} / {len(rms_after)}")
    print(f"  envelope drift: mean {env_after.mean():.1f} mm, max {env_after.max():.1f} mm")

    print(f"\nSTATICS  (area load {AREA_LOAD_PA:.0f} Pa + self weight, pinned perimeter)")
    rows = [
        analyse("as_built", V_m, braced, supports),
        analyse("as_built_unbraced", V_m, main_edges, supports),
        analyse("planarized_braced", V_flat, braced, supports),
        analyse("planarized_unbraced", V_flat, main_edges, supports),
    ]
    by = {r["model"]: r for r in rows}
    base, prop = by["as_built"], by["planarized_unbraced"]

    print(f"\nTRADE-OFF  (as_built -> planarized_unbraced)")
    d_mass = prop["mass_kg"] - base["mass_kg"]
    print(f"  members      {base['n_members']:6d} -> {prop['n_members']:6d} "
          f"({prop['n_members'] - base['n_members']:+d}, {len(diagonals)} diagonals removed)")
    print(f"  steel mass   {base['mass_kg']:9.0f} -> {prop['mass_kg']:9.0f} kg "
          f"({d_mass:+.0f} kg, {100*d_mass/base['mass_kg']:+.1f}%)")
    print(f"  strain energy{base['strain_energy_J']:11.4g} -> "
          f"{prop['strain_energy_J']:11.4g} J "
          f"({100*(prop['strain_energy_J']/base['strain_energy_J']-1):+.1f}%)")
    print(f"  max deflect. {base['max_deflection_mm']:9.2f} -> "
          f"{prop['max_deflection_mm']:9.2f} mm "
          f"({100*(prop['max_deflection_mm']/base['max_deflection_mm']-1):+.1f}%)")
    print(f"\n  isolating the two effects:")
    print(f"    geometry alone (as_built -> planarized_braced): deflection "
          f"{100*(by['planarized_braced']['max_deflection_mm']/base['max_deflection_mm']-1):+.1f}%")
    print(f"    bracing alone  (planarized_braced -> _unbraced): deflection "
          f"{100*(prop['max_deflection_mm']/by['planarized_braced']['max_deflection_mm']-1):+.1f}%")

    payload = dict(
        file=Path(args.file).name, area_load_Pa=AREA_LOAD_PA,
        section=dict(E=SECTION.E, A=SECTION.A, Iy=SECTION.Iy, Iz=SECTION.Iz,
                     J=SECTION.J, density=SECTION.density),
        n_quads=int(mesh.n_faces()), n_diagonals=int(len(diagonals)),
        fabrication=dict(
            rms_mm_before_mean=float(rms_before.mean()),
            rms_mm_after_mean=float(rms_after.mean()),
            rms_mm_before_max=float(rms_before.max()),
            rms_mm_after_max=float(rms_after.max()),
            within_before={str(int(t)): int((rms_before <= t).sum())
                           for t in (2, 5, 10, 20)},
            within_after={str(int(t)): int((rms_after <= t).sum())
                          for t in (2, 5, 10, 20)},
            envelope_mm_mean=float(env_after.mean()),
            envelope_mm_max=float(env_after.max())),
        statics=rows,
        caveat=("Linear elastic, small displacement, rigid joints, one uniform "
                "section throughout. Valid for COMPARING these options; not a "
                "code check (no buckling, no second-order effects, no member "
                "capacity)."),
    )
    dest = ROOT / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"\nwrote {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
