#!/usr/bin/env python3
"""
Cobra application demo: compare a supplied panel grid against bounded
alternatives on fabrication, structure and deviation (INCREMENT_03_DEMO.md).

    python scripts/run_demo.py                      # the reference gridshell, demo preset
    python scripts/run_demo.py --settings my.json   # override any input (see DEMO.md)
    python scripts/run_demo.py --file model.3dm --mesh-layer "A::Mesh" --diagonal-layer "A::Diagonals"

Writes a result bundle (default runs/demo_gridshell/). This is the
reproducible, file-based fallback for the Hops component; both call
facade_copilot.workflow.run_workflow. For the reference model it also runs
the acceptance checks and stores them in result.json under "checks".
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.workflow import (FabricationLimits, StructuralInputs, apply_overrides,
                                     demo_preset, from_3dm, run_workflow)
from facade_copilot.workflow.evaluate import (fabrication_report, members_for,
                                              structural_report)
from facade_copilot.workflow.export import write_bundle

REF_FILE = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
REF_LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"
REF_STATICS = ROOT / "runs/rhino_case/fabrication_vs_statics.json"
UNIT_NAMES = {"Millimeters": "mm", "Centimeters": "cm", "Meters": "m", "Inches": "in", "Feet": "ft"}


def reference_checks(design, result):
    """Acceptance checks 2 and 3. Computed under the REFERENCE assumptions,
    independent of whatever inputs the run used, so they test the code path
    rather than the user's settings."""
    checks = {}
    r = design.recovery
    checks["quad_recovery"] = dict(
        expected=dict(n_quads=560, n_native_quads=58, n_merged_quads=502, leftover_triangles=0),
        actual={k: r[k] for k in ("n_quads", "n_native_quads", "n_merged_quads", "leftover_triangles")})
    checks["quad_recovery"]["passed"] = checks["quad_recovery"]["expected"] == checks["quad_recovery"]["actual"]

    V_m = design.V * 1e-3
    fab = fabrication_report(V_m, design.F, FabricationLimits())
    checks["baseline_panel_quality_default_limits"] = dict(
        expected=202, actual=fab["n_pass"], passed=fab["n_pass"] == 202,
        reference="runs/pattern_exploration design_intent n_buildable (BuildLimits defaults)")

    ref = {row["model"]: row for row in json.loads(REF_STATICS.read_text())["statics"]}
    st_in = StructuralInputs()          # reference: default section, 1500 Pa + self weight, boundary pinned
    for bracing, name in (("retain", "as_built"), ("remove", "as_built_unbraced")):
        M, _ = members_for(design.edges, design.diagonals, bracing)
        st = structural_report(V_m, M, st_in, design.boundary, check_truss=True)
        exp = ref[name]
        rel_d = abs(st["max_deflection_mm"] - exp["max_deflection_mm"]) / exp["max_deflection_mm"]
        rel_u = abs(st["strain_energy_J"] - exp["strain_energy_J"]) / exp["strain_energy_J"]
        checks[f"statics_{name}"] = dict(
            expected=dict(max_deflection_mm=exp["max_deflection_mm"], strain_energy_J=exp["strain_energy_J"],
                          n_members=exp["n_members"], truss_mechanisms=exp["truss_mechanisms"]),
            actual=dict(max_deflection_mm=st["max_deflection_mm"], strain_energy_J=st["strain_energy_J"],
                        n_members=st["n_members"], truss_mechanisms=st["truss_mechanisms"]),
            rel_error=dict(max_deflection=rel_d, strain_energy=rel_u),
            passed=bool(rel_d <= 1e-9 and rel_u <= 1e-9 and st["n_members"] == exp["n_members"]
                        and st["truss_mechanisms"] == exp["truss_mechanisms"]),
            reference=f"runs/rhino_case/fabrication_vs_statics.json row {name}; "
                      "valid for this case and these assumptions only")
    checks["all_passed"] = all(v["passed"] for k, v in checks.items() if isinstance(v, dict))
    return checks


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("--file", default=str(REF_FILE))
    ap.add_argument("--mesh-layer", default=REF_LAYER + "Mesh")
    ap.add_argument("--diagonal-layer", default=REF_LAYER + "Diagonals")
    ap.add_argument("--line-layers", nargs="*", default=[REF_LAYER + "Main elements", REF_LAYER + "Diagonals"])
    ap.add_argument("--reference-layer", default=None,
                    help="layer holding a separate reference-surface mesh (default: the design mesh is the target)")
    ap.add_argument("--units", default=None, help="override the model unit (mm, cm, m, in, ft)")
    ap.add_argument("--settings", default=None, help="JSON file or JSON string of input overrides")
    ap.add_argument("--out", default="runs/demo_gridshell")
    ap.add_argument("--no-bake", action="store_true")
    args = ap.parse_args()

    design = from_3dm(args.file, mesh_layer=args.mesh_layer, diagonal_layer=args.diagonal_layer,
                      line_layers=args.line_layers or None, reference_layer=args.reference_layer)
    print(f"design: {design.recovery}")
    inputs = demo_preset()
    file_units = UNIT_NAMES.get(design.units, design.units)
    inputs = apply_overrides(inputs, {"units": args.units or file_units},
                             source="user" if args.units else "file")
    if args.settings:
        text = Path(args.settings).read_text() if Path(args.settings).exists() else args.settings
        inputs = apply_overrides(inputs, json.loads(text), source="user")

    result = run_workflow(design, inputs)
    out = ROOT / args.out if not Path(args.out).is_absolute() else Path(args.out)
    write_bundle(result, out, bake=not args.no_bake)

    summary = json.loads((out / "result.json").read_text())
    print(f"reference surface: {design.recovery['reference']['source']}")
    if Path(args.file).resolve() == REF_FILE.resolve():
        summary["checks"] = reference_checks(design, result)
    else:
        summary["checks"] = "skipped: not the reference model"
    summary["inputs_file"] = "inputs.json"
    from facade_copilot.workflow.export import _clean
    (out / "result.json").write_text(json.dumps(_clean(summary), indent=2) + "\n")

    print(f"\n{summary['outcome_text']}  ({summary['runtime_s']} s)")
    if summary["best_partial"]:
        print(f"best partial (NOT recommended): {summary['best_partial']}")
    for n in summary["notes"]:
        print("note:", n)
    for c in summary["candidates"]:
        d = c["max_deflection_mm"]
        print(f"  {c['candidate_id']:24s} panels {c['panels_passing']:4d}/{c['panels_total']:<4d}"
              f"  surface max {c['deviation_surface_mm_max']:8.1f} mm"
              f"  deflection {('%.1f mm' % d) if d is not None else c['structural_status']:>10s}"
              f"  {'FEASIBLE' if c['feasible'] else 'fails: ' + ','.join(c['failures'])}")
    if isinstance(summary["checks"], dict):
        print("\nacceptance checks:", "ALL PASS" if summary["checks"]["all_passed"] else "FAILURES")
        for k, v in summary["checks"].items():
            if isinstance(v, dict):
                print(f"  {'pass' if v['passed'] else 'FAIL'}  {k}")
    print(f"\nbundle: {out}")


if __name__ == "__main__":
    main()
