#!/usr/bin/env python3
"""
Adapter check for the Hops component (INCREMENT_03_DEMO.md, acceptance 5).

    python scripts/check_hops_adapter.py           # in-process WSGI (Flask test client)
    python scripts/check_hops_adapter.py --live    # also a real HTTP server on localhost

Sends `/cobra_compare` the payload Grasshopper's Hops client sends: each input
as {"ParamName", "InnerTree": {"{0}": [{"type", "data"}]}}, with the
gridshell's ORIGINAL triangulated mesh encoded via rhino3dm and its diagonal
lines in Hops' Line format. It then checks that the response decodes back to
geometry and that the result equals the file-based run (scripts/run_demo.py).

What this verifies: the adapter's input parsing, the in-memory geometry path,
the computation and the output serialization, through Hops' own server code.
What it cannot verify: Grasshopper's client, Rhino's decoding of the returned
JSON, and the user's Hops installation. Those need an interactive Rhino run.
"""
import argparse
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "hops"))

import numpy as np
import rhino3dm as r3

REF = ROOT / "tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm"
LAYER = "EOC::vr::2.5m x 2.5m Arch mesh::"


def _item(type_, data):
    return {"type": type_, "data": data}


def _param(name, items):
    return {"ParamName": name, "InnerTree": {"{0}": items}}


def reference_payload(select=0, run=True, reference_items=None, settings=""):
    model = r3.File3dm.Read(str(REF))
    paths = {l.Index: l.FullPath for l in model.Layers}
    mesh = next(o.Geometry for o in model.Objects
                if isinstance(o.Geometry, r3.Mesh) and paths[o.Attributes.LayerIndex] == LAYER + "Mesh")
    diag = [o.Geometry for o in model.Objects
            if isinstance(o.Geometry, r3.LineCurve) and paths[o.Attributes.LayerIndex] == LAYER + "Diagonals"]
    lines = [_item("Rhino.Geometry.Line", json.dumps(
        {"From": {"X": l.PointAtStart.X, "Y": l.PointAtStart.Y, "Z": l.PointAtStart.Z},
         "To": {"X": l.PointAtEnd.X, "Y": l.PointAtEnd.Y, "Z": l.PointAtEnd.Z}})) for l in diag]
    values = [
        _param("Mesh", [_item("Rhino.Geometry.Mesh", json.dumps(mesh.Encode()))]),
        _param("Diagonals", lines),
        _param("ReferenceMesh", reference_items if reference_items is not None else []),
        _param("Supports", []),
        _param("Units", [_item("System.String", json.dumps("mm"))]),
        _param("Settings", [_item("System.String", json.dumps(settings))]),
        _param("OutDir", [_item("System.String", json.dumps(""))]),
        _param("Select", [_item("System.Int32", json.dumps(select))]),
        _param("Run", [_item("System.Boolean", json.dumps(run))]),
    ]
    return {"pointer": "/cobra_compare", "values": values}, len(diag), mesh


def decode(response_text):
    data = json.loads(response_text)
    out = {}
    for v in data["values"]:
        items = v["InnerTree"]["0"]
        decoded = []
        for it in items:
            raw = json.loads(it["data"])
            decoded.append(r3.CommonObject.Decode(raw) if isinstance(raw, dict) and "archive3dm" in raw else raw)
        out[v["ParamName"]] = decoded
    return out


def compare_with_file_run(out):
    from facade_copilot.workflow import apply_overrides, demo_preset, from_3dm, run_workflow
    design = from_3dm(REF, mesh_layer=LAYER + "Mesh", diagonal_layer=LAYER + "Diagonals",
                      line_layers=(LAYER + "Main elements", LAYER + "Diagonals"))
    result = run_workflow(design, apply_overrides(demo_preset(), {"units": "mm"}, source="file"))
    checks = {}
    checks["candidate_ids_match"] = out["Ids"] == [c.candidate_id for c in result.candidates]
    worst = 0.0
    for mesh, c in zip(out["Candidates"], result.candidates):
        V = np.array([[p.X, p.Y, p.Z] for p in mesh.Vertices])
        # Rhino meshes store single-precision vertices by default, hence the tolerance
        worst = max(worst, float(np.abs(V - c.V_model).max()))
    checks["candidate_geometry_max_abs_diff_model_units"] = worst
    checks["candidate_geometry_matches"] = worst < 1e-2
    report = json.loads(out["Report"][0])
    sel = report["selected"]
    base = result.candidates[0]
    checks["selected_metrics_match"] = (
        sel["panels_passing"] == base.fabrication["n_pass"]
        and abs(sel["max_deflection_mm"] - base.structure["max_deflection_mm"]) <= 1e-9 * base.structure["max_deflection_mm"])
    checks["outcome_matches"] = report["outcome"] == result.summary()["outcome_text"]
    checks["assumptions_reported"] = len(report["assumed_inputs"]) > 0
    n_pass_faces = len(out["Passing"][0].Faces) if out["Passing"] else 0
    n_fail_faces = len(out["Failing"][0].Faces) if out["Failing"] else 0
    checks["passing_plus_failing_is_all_panels"] = (n_pass_faces + n_fail_faces) == len(design.F)
    checks["members_returned"] = len(out["Members"]) == base.structure["n_members"]
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="also test a real HTTP server on localhost")
    ap.add_argument("--port", type=int, default=5057)
    args = ap.parse_args()

    import component  # hops/component.py
    payload, n_diag, design_mesh = reference_payload()
    body = json.dumps(payload)
    print(f"payload: {len(body) / 1e6:.2f} MB, {n_diag} diagonal lines")

    client = component.app.test_client()
    meta = client.get("/cobra_compare")
    print("GET /cobra_compare:", meta.status_code, [i["Name"] for i in json.loads(meta.data)["Inputs"]])
    t = time.perf_counter()
    resp = client.post("/solve", data=body, content_type="application/json")
    print(f"POST /solve (WSGI): {resp.status_code} in {time.perf_counter() - t:.1f}s")
    if resp.status_code != 200:
        print(resp.data.decode()[:2000]); sys.exit(1)
    out = decode(resp.data.decode())
    checks = {"wsgi": compare_with_file_run(out)}

    def post(p):
        r = client.post("/solve", data=json.dumps(p), content_type="application/json")
        assert r.status_code == 200, r.data.decode()[:500]
        return decode(r.data.decode())

    # --- cache: browse a cached study without recomputing -------------------
    n0 = component.STUDIES.computations
    browse = post(reference_payload(select=2, run=False)[0])
    rep = json.loads(browse["Report"][0])
    checks["cache"] = dict(
        browse_returns_computed_study=rep["status"] == "computed",
        browse_did_not_recompute=component.STUDIES.computations == n0,
        browse_selects_requested_candidate=rep["selected"]["candidate_id"] == out["Ids"][2],
        same_study_id_as_run=rep["study_id"] == json.loads(out["Report"][0])["study_id"])
    # changed input with Run=False must not return the cached (now stale) study
    stale = post(reference_payload(run=False, settings='{"fabrication": {"max_flatness_mm": 15}}')[0])
    checks["cache"]["changed_settings_without_run_is_not_computed"] = (
        json.loads(stale["Report"][0])["status"] == "not_computed" and stale["Ids"] == [])

    # --- reference: the design mesh supplied explicitly as ReferenceMesh -----
    # A different signature (a reference is now given) and recorded as a
    # supplied reference, but numerically identical to the default target.
    ref_item = [_item("Rhino.Geometry.Mesh", json.dumps(design_mesh.Encode()))]
    ref_out = post(reference_payload(reference_items=ref_item)[0])
    ref_rep = json.loads(ref_out["Report"][0])
    default_rep = json.loads(out["Report"][0])
    checks["reference"] = dict(
        recorded_as_supplied=ref_rep["reference_surface"]["source"] == "supplied reference mesh",
        default_recorded_as_design_mesh=default_rep["reference_surface"]["source"].startswith("design mesh"),
        distinct_study=ref_rep["study_id"] != default_rep["study_id"],
        same_results_as_default=all(
            a == b for a, b in zip(ref_out["Status"], out["Status"])),
        same_baseline_deviation=(ref_rep["selected"]["deviation_surface_mm_max"]
                                 == default_rep["selected"]["deviation_surface_mm_max"]))

    if args.live:
        server = threading.Thread(target=lambda: component.app.run(port=args.port, use_reloader=False),
                                  daemon=True)
        server.start()
        time.sleep(1.5)
        req = urllib.request.Request(f"http://127.0.0.1:{args.port}/solve", data=body.encode(),
                                     headers={"Content-Type": "application/json"})
        n_before = component.STUDIES.computations
        t = time.perf_counter()
        with urllib.request.urlopen(req, timeout=600) as r:
            live = r.read().decode()
            print(f"POST /solve (live HTTP 127.0.0.1:{args.port}): {r.status} in {time.perf_counter() - t:.1f}s")
        checks["live_http"] = compare_with_file_run(decode(live))
        # same signature as the WSGI run, so the live server answers from the
        # cache: this proves serialization and caching over a real socket, not
        # a fresh computation over it (an earlier, pre-cache run did that: 15.9 s)
        checks["live_http"]["served_from_cache"] = component.STUDIES.computations == n_before

    print(json.dumps(checks, indent=2))
    ok = all(v for c in checks.values() for k, v in c.items() if isinstance(v, bool))
    print("ADAPTER CHECK:", "PASS" if ok else "FAIL")
    (ROOT / "runs/demo_gridshell").mkdir(parents=True, exist_ok=True)
    (ROOT / "runs/demo_gridshell/adapter_check.json").write_text(json.dumps(dict(
        checks=checks, passed=ok,
        verifies=("Hops server input parsing, in-memory geometry path, computation, output serialization, "
                  "study cache (browse without recompute, stale-input miss), explicit ReferenceMesh"),
        does_not_verify="Grasshopper client, Rhino-side decoding, user's Hops installation"), indent=2) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
