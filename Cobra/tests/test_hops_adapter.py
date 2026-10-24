"""Hops adapter: study isolation, browsing, stale-input protection and the
separate reference mesh, exercised over HTTP (Flask test client, Hops' own
server code and payload format) and through the Python API.
"""
import json
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("ghhops_server")
r3 = pytest.importorskip("rhino3dm")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hops"))

import component  # noqa: E402  (hops/component.py)

from facade_copilot.workflow import demo_preset, apply_overrides, from_arrays, run_workflow  # noqa: E402
from facade_copilot.workflow.studies import StudyCache, study_signature  # noqa: E402

FAST = json.dumps({"search": {"planarize_iters": 3, "boundary_modes": ["fixed"], "bracing": ["retain"]}})


def _grid(n=3, size=6000.0, rise=400.0, dz=0.0):
    xs = np.linspace(-size / 2, size / 2, n + 1)
    V = np.array([[x, y, rise * (x / xs[-1]) * (y / xs[-1]) + dz] for y in xs for x in xs])
    faces, lines, w = [], [], n + 1
    for j in range(n):
        for i in range(n):
            a, b, c, d = j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i
            faces += [[a, b, c], [a, c, d]]
            lines.append((V[a], V[c]))
    return V, faces, lines


def _mesh(V, faces):
    m = r3.Mesh()
    for x in V:
        m.Vertices.Add(*map(float, x))
    for f in faces:
        m.Faces.AddFace(*f)
    return m


def _item(type_, data):
    return {"type": type_, "data": data}


def _param(name, items):
    return {"ParamName": name, "InnerTree": {"{0}": items}}


def _payload(mesh, lines, *, reference=None, units="mm", settings=FAST, supports=(), select=0, run=True):
    enc = lambda m: _item("Rhino.Geometry.Mesh", json.dumps(m.Encode()))
    pt = lambda p: {"X": float(p[0]), "Y": float(p[1]), "Z": float(p[2])}
    return {"pointer": "/cobra_compare", "values": [
        _param("Mesh", [enc(mesh)]),
        _param("Diagonals", [_item("Rhino.Geometry.Line", json.dumps({"From": pt(a), "To": pt(b)})) for a, b in lines]),
        _param("ReferenceMesh", [enc(reference)] if reference is not None else []),
        _param("Supports", [_item("Rhino.Geometry.Point3d", json.dumps(pt(p))) for p in supports]),
        _param("Units", [_item("System.String", json.dumps(units))]),
        _param("Settings", [_item("System.String", json.dumps(settings))]),
        _param("OutDir", [_item("System.String", json.dumps(""))]),
        _param("Select", [_item("System.Int32", json.dumps(select))]),
        _param("Run", [_item("System.Boolean", json.dumps(run))]),
    ]}


def _solve(client, payload):
    r = client.post("/solve", data=json.dumps(payload), content_type="application/json")
    assert r.status_code == 200, r.data.decode()[:800]
    out = {}
    for v in json.loads(r.data.decode())["values"]:
        items = []
        for it in v["InnerTree"]["0"]:
            raw = json.loads(it["data"])
            items.append(r3.CommonObject.Decode(raw) if isinstance(raw, dict) and "archive3dm" in raw else raw)
        out[v["ParamName"]] = items
    out["report"] = json.loads(out["Report"][0])
    return out


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(component, "STUDIES", StudyCache(max_studies=4))
    return component.app.test_client()


def _vertices(mesh):
    return np.array([[p.X, p.Y, p.Z] for p in mesh.Vertices])


# --- study isolation -----------------------------------------------------------------

def test_two_interleaved_studies_never_mix(client):
    VA, fA, lA = _grid(n=3)
    VB, fB, lB = _grid(n=3, rise=900.0)
    A = _solve(client, _payload(_mesh(VA, fA), lA))
    B = _solve(client, _payload(_mesh(VB, fB), lB))
    assert component.STUDIES.computations == 2
    assert A["report"]["study_id"] != B["report"]["study_id"]
    # browse A, then B, then A again, without recomputing
    for (V, f, l), ref in (((VA, fA, lA), A), ((VB, fB, lB), B), ((VA, fA, lA), A)):
        got = _solve(client, _payload(_mesh(V, f), l, run=False))
        assert got["report"]["status"] == "computed"
        assert got["report"]["study_id"] == ref["report"]["study_id"]
        assert np.allclose(_vertices(got["Candidates"][0]), _vertices(ref["Candidates"][0]))
    assert component.STUDIES.computations == 2


def test_select_browses_without_recomputing(client):
    V, f, l = _grid()
    first = _solve(client, _payload(_mesh(V, f), l, select=0))
    n = component.STUDIES.computations
    second = _solve(client, _payload(_mesh(V, f), l, select=1, run=False))
    third = _solve(client, _payload(_mesh(V, f), l, select=1, run=True))   # Run=True reuses the cached study
    assert component.STUDIES.computations == n
    assert second["report"]["selected"]["candidate_id"] == first["Ids"][1]
    assert third["report"]["selected"]["candidate_id"] == first["Ids"][1]


@pytest.mark.parametrize("change", ["geometry", "reference", "units", "supports", "settings"])
def test_changed_inputs_never_return_a_stale_study(client, change):
    V, f, l = _grid()
    _solve(client, _payload(_mesh(V, f), l))
    kw = {}
    mesh, lines = _mesh(V, f), l
    if change == "geometry":
        V2, f2, l2 = _grid(rise=401.0); mesh, lines = _mesh(V2, f2), l2
    elif change == "reference":
        Vr, fr, _ = _grid(dz=50.0); kw["reference"] = _mesh(Vr, fr)
    elif change == "units":
        kw["units"] = "cm"
    elif change == "supports":
        kw["supports"] = [V[0], V[3]]
    else:
        kw["settings"] = json.dumps({**json.loads(FAST), "fabrication": {"max_flatness_mm": 12}})
    got = _solve(client, _payload(mesh, lines, run=False, **kw))
    assert got["report"]["status"] == "not_computed"
    assert "Run = True" in got["report"]["message"]
    assert got["Ids"] == [] and got["Candidates"] == []


def test_cache_is_bounded_lru():
    cache = StudyCache(max_studies=2)
    for k in ("a", "b", "c"):
        cache.get_or_compute(k, lambda k=k: k.upper())
    assert len(cache) == 2 and cache.get("a") is None and cache.get("c") == "C"


def test_simultaneous_requests_for_one_study_compute_once():
    cache = StudyCache(max_studies=4)
    calls = []

    def slow():
        calls.append(1)
        time.sleep(0.2)
        return "result"

    out = []
    threads = [threading.Thread(target=lambda: out.append(cache.get_or_compute("k", slow))) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert out == ["result"] * 5 and len(calls) == 1


def test_simultaneous_http_requests_for_different_studies(client):
    studies = [_grid(rise=r) for r in (300.0, 700.0)]
    results = {}

    def go(i, V, f, l):
        results[i] = _solve(component.app.test_client(), _payload(_mesh(V, f), l))

    threads = [threading.Thread(target=go, args=(i, *s)) for i, s in enumerate(studies)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for i, (V, f, l) in enumerate(studies):
        assert np.allclose(_vertices(results[i]["Candidates"][0]), V, atol=1e-2)
    assert results[0]["report"]["study_id"] != results[1]["report"]["study_id"]


def test_signature_ignores_output_only_choices_but_not_settings_semantics():
    V, f, l = _grid()
    flat = [a.tolist() + b.tolist() for a, b in l]
    s1 = study_signature(V, f, flat, None, "mm", [], '{"a": 1, "b": 2}')
    s2 = study_signature(V, f, flat, None, "MM", [], '{"b": 2, "a": 1}')
    assert s1 == s2                                   # canonical settings, unit spelling
    assert study_signature(V, f, flat, None, "mm", [], "") == study_signature(V, f, flat, None, "mm", [], None)
    with pytest.raises(json.JSONDecodeError):
        study_signature(V, f, flat, None, "mm", [], "{not json")


# --- reference geometry --------------------------------------------------------------

def test_supplied_reference_is_used_python_api():
    V, f, l = _grid()
    Vr, fr, _ = _grid(dz=100.0)                         # same shape, 100 mm higher
    inputs = apply_overrides(demo_preset(), json.loads(FAST))
    own = run_workflow(from_arrays(V, f, l, units="mm"), inputs)
    ref = run_workflow(from_arrays(V, f, l, units="mm", reference=(Vr, fr)), inputs)
    assert own.candidates[0].deviation["surface_mm_max"] == pytest.approx(0.0, abs=1e-9)
    assert ref.candidates[0].deviation["surface_mm_max"] == pytest.approx(100.0, rel=0.05)
    assert ref.summary()["reference_surface"]["source"] == "supplied reference mesh"
    assert own.summary()["reference_surface"]["source"].startswith("design mesh")
    assert any("design mesh itself" in n for n in own.notes)


def test_supplied_reference_is_used_over_http(client):
    V, f, l = _grid()
    Vr, fr, _ = _grid(dz=100.0)
    got = _solve(client, _payload(_mesh(V, f), l, reference=_mesh(Vr, fr)))
    assert got["report"]["reference_surface"]["source"] == "supplied reference mesh"
    assert got["report"]["selected"]["deviation_surface_mm_max"] == pytest.approx(100.0, rel=0.05)
    default = _solve(client, _payload(_mesh(V, f), l))
    assert default["report"]["selected"]["deviation_surface_mm_max"] == pytest.approx(0.0, abs=1e-6)


def test_reference_units_follow_the_declared_units():
    """Design and reference given in metres: deviation is still reported in mm."""
    V, f, l = _grid()
    Vr, fr, _ = _grid(dz=100.0)
    d = from_arrays(V / 1000.0, f, [(a / 1000.0, b / 1000.0) for a, b in l], units="m",
                    reference=(Vr / 1000.0, fr))
    inputs = apply_overrides(demo_preset(), {**json.loads(FAST), "units": "m",
                                             "structure": {"supports": {"tolerance": 1e-3}}})
    res = run_workflow(d, inputs)
    assert res.candidates[0].deviation["surface_mm_max"] == pytest.approx(100.0, rel=0.05)


def test_far_reference_is_flagged():
    V, f, l = _grid()
    Vr, fr, _ = _grid(dz=5000.0)
    res = run_workflow(from_arrays(V, f, l, units="mm", reference=(Vr, fr)),
                       apply_overrides(demo_preset(), json.loads(FAST)))
    assert any(n.startswith("WARNING: the supplied reference mesh is far") for n in res.notes)


@pytest.mark.parametrize("bad, msg", [
    ((np.zeros((3, 3)), [[0, 1, 5]]), "out of range"),
    ((np.zeros((3, 3)), [[0, 1, 2]]), "degenerate"),
    ((np.array([[0, 0, np.nan], [1, 0, 0], [0, 1, 0]]), [[0, 1, 2]]), "non-finite"),
    ((np.zeros((3, 3)), []), "no faces"),
])
def test_reference_validation(bad, msg):
    V, f, l = _grid()
    with pytest.raises(ValueError, match=msg):
        from_arrays(V, f, l, units="mm", reference=bad)


def test_too_many_reference_meshes_rejected(client):
    V, f, l = _grid()
    p = _payload(_mesh(V, f), l)
    enc = _item("Rhino.Geometry.Mesh", json.dumps(_mesh(V, f).Encode()))
    p["values"][2] = _param("ReferenceMesh", [enc, enc])
    r = client.post("/solve", data=json.dumps(p), content_type="application/json")
    # Hops reports handler exceptions as a non-200 response carrying the message
    assert r.status_code != 200
    assert "ReferenceMesh takes at most one mesh" in json.loads(r.data)["errors"][0]


# --- export isolation (review finding: shared OutDir) --------------------------------

def _payload_out(mesh, lines, out, **kw):
    p = _payload(mesh, lines, **kw)
    p["values"][6] = _param("OutDir", [_item("System.String", json.dumps(str(out)))])
    return p


def _bundle_height(path):
    """Max design z recorded in the bundle's baseline mesh: identifies the study."""
    zs = [float(l.split()[3]) for l in (Path(path) / "candidates/baseline/mesh.obj").read_text().splitlines()
          if l.startswith("v ")]
    return max(zs)


def test_shared_export_root_keeps_studies_apart(client, tmp_path):
    VA, fA, lA = _grid(rise=400.0)
    VB, fB, lB = _grid(rise=900.0)
    A = _solve(client, _payload_out(_mesh(VA, fA), lA, tmp_path))
    B = _solve(client, _payload_out(_mesh(VB, fB), lB, tmp_path))
    A2 = _solve(client, _payload_out(_mesh(VA, fA), lA, tmp_path, select=1, run=False))
    assert A["Bundle"][0] != B["Bundle"][0]
    assert A2["Bundle"][0] == A["Bundle"][0]
    assert A2["report"]["bundle_action"] == "reused"
    assert _bundle_height(A2["Bundle"][0]) == pytest.approx(400.0)
    assert _bundle_height(B["Bundle"][0]) == pytest.approx(900.0)
    for out, rep in ((A2, A), (B, B)):
        manifest = json.loads((Path(out["Bundle"][0]) / "cobra_study.json").read_text())
        assert manifest["study_signature"].startswith(rep["report"]["study_id"])
    assert component.STUDIES.computations == 2


@pytest.mark.parametrize("damage", ["delete_file", "change_file", "delete_folder", "foreign_manifest"])
def test_damaged_bundle_is_regenerated_not_returned(client, tmp_path, damage):
    import shutil
    V, f, l = _grid()
    first = _solve(client, _payload_out(_mesh(V, f), l, tmp_path))
    path = Path(first["Bundle"][0])
    target = path / "candidates/baseline/mesh.obj"
    if damage == "delete_file":
        target.unlink()
    elif damage == "change_file":
        target.write_text(target.read_text().replace("v ", "v 1", 1))
    elif damage == "delete_folder":
        shutil.rmtree(path)
    else:
        m = json.loads((path / "cobra_study.json").read_text())
        m["study_signature"] = "0" * 64
        (path / "cobra_study.json").write_text(json.dumps(m))
    n = component.STUDIES.computations
    again = _solve(client, _payload_out(_mesh(V, f), l, tmp_path, run=False))
    assert component.STUDIES.computations == n                 # regenerated from cache, not recomputed
    assert again["Bundle"][0] == str(path)
    assert again["report"]["bundle_action"].startswith("written" if damage == "delete_folder" else "regenerated")
    from facade_copilot.workflow.export import validate_bundle
    sig = json.loads((path / "cobra_study.json").read_text())["study_signature"]
    assert validate_bundle(path, sig) == (True, "ok")
    assert sig.startswith(first["report"]["study_id"])
    if damage != "delete_folder":                              # nothing is deleted: the bad folder is kept aside
        assert (path.parent / f"{path.name}.invalid-1").is_dir()
    assert not list(tmp_path.glob(".*tmp-*"))


def test_existing_files_in_export_root_are_preserved(client, tmp_path):
    (tmp_path / "result.json").write_text("user's own file")
    V, f, l = _grid()
    _solve(client, _payload_out(_mesh(V, f), l, tmp_path))
    assert (tmp_path / "result.json").read_text() == "user's own file"
