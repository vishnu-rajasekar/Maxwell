"""Increment 16, part 3: the blind runner scripts/increment16_dome.py on a small non-held-out fixture."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

r3 = pytest.importorskip("rhino3dm")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_torus as r15  # noqa: E402
import increment16_dome as rd  # noqa: E402
import increment16_verify as dv  # noqa: E402
from test_increment16_command import cylinder, grid  # noqa: E402


def mini_fixture(d: Path):
    (d / "inputs").mkdir(parents=True)
    (d / "witnesses").mkdir()
    cylinder(d / "inputs" / "surface.3dm")
    grid(d / "inputs" / "G.obj")
    V, F = dv.read_obj_strict(d / "inputs" / "G.obj")
    h = 1.0
    cases = [dict(id="G_a", layout="G", cap_over_h=0.5), dict(id="G_b", layout="G", cap_over_h=0.25)]
    r15.jdump(d / "cases.json", dict(cases=cases, limits=dict(fit="0.15h", edge_min="0.25h", angle_min="20",
                                                              flatness="1e-10", perimeter="fixed", units="m")))
    labels = {c["id"]: dict(label="open", certificate=dict(faces=dv.certificate(
        V, F, c["cap_over_h"] * __import__("increment15_verify").median_edge(V, F),
        __import__("increment15_verify").median_edge(V, F), 1e-10, 1e-8)["faces"])) for c in cases}
    r15.jdump(d / "labels.json", dict(cases=labels))
    (d / "witnesses" / "none.txt").write_text("no witness")
    files = {str(p.relative_to(d)): r15.sha256(p) for p in sorted(d.rglob("*")) if p.is_file()}
    r15.jdump(d / "manifest.json", dict(files=files))
    return d


@pytest.fixture(scope="module")
def sealed(tmp_path_factory):
    base = tmp_path_factory.mktemp("blind")
    fx = mini_fixture(base / "fx")
    hidden = base / "hidden"
    hidden.mkdir()
    for name in ("labels.json", "witnesses"):                 # freezing never needs these
        shutil.move(str(fx / name), str(hidden / name))
    run = base / "run"
    rd.freeze(run, fx)
    for name in ("labels.json", "witnesses"):
        shutil.move(str(hidden / name), str(fx / name))
    seen = []
    real = rd.subprocess.run

    def spy(*a, **k):                                         # while a case runs, the answers are not in place
        seen.append((fx / "labels.json").exists() or (fx / "witnesses").exists())
        return real(*a, **k)

    rd.subprocess.run = spy
    try:
        rd.run_all(run)
    finally:
        rd.subprocess.run = real
    assert seen and not any(seen)
    assert (fx / "labels.json").exists() and not list(fx.parent.glob(".held-*"))    # put back afterwards
    shutil.move(str(fx / "labels.json"), str(hidden / "labels.json"))
    with pytest.raises(SystemExit):                           # sealing needs the labels, checked by their hash
        rd.seal(run)
    shutil.move(str(hidden / "labels.json"), str(fx / "labels.json"))
    res = rd.seal(run)
    return run, fx, res


def test_freeze_run_seal_and_verify(sealed):
    run, fx, res = sealed
    plan = rd.frozen_plan(run)
    assert [c["id"] for c in plan["cases"]] == ["G_a", "G_b"]
    assert plan["cases"][0]["argv"][plan["cases"][0]["argv"].index("--cap") + 1] == "0.5h"
    assert plan["supervisor"]["solve_limit_s"] == 300.0 and plan["check_work"]["pair_budget"] == dv.PAIR_BUDGET
    assert res["complete"] and res["record_ok"] and res["certificate_lists_agree"]
    assert all(r["rule"] in (8, 13) for r in res["rows"])        # no independent check off the dome
    v = rd.verify(run)
    assert v["ok"], v["errors"]


def test_no_case_is_rerun(sealed):
    run, fx, res = sealed
    before = (run / "attempts.json").read_bytes()
    rd.run_all(run)
    assert (run / "attempts.json").read_bytes() == before


def test_tampering_is_found(sealed, tmp_path):
    run, fx, res = sealed
    copy = tmp_path / "copy"
    shutil.copytree(run, copy)
    p = copy / "cases" / "G_a" / "out" / "report.json"
    rep = json.loads(p.read_text())
    rep["rule"] = 6
    p.write_text(json.dumps(rep))
    v = rd.verify(copy)
    assert not v["ok"] and any("G_a" in e for e in v["errors"])


def test_an_incomplete_ledger_is_refused_before_the_labels_are_read(tmp_path):
    fx = mini_fixture(tmp_path / "fx")
    run = tmp_path / "run"
    rd.freeze(run, fx)
    (fx / "labels.json").write_text("{}")                     # a changed label file must not even be reached
    with pytest.raises(SystemExit, match="not attempted"):
        rd.seal(run)


def test_a_changed_input_stops_the_run(tmp_path):
    fx = mini_fixture(tmp_path / "fx")
    run = tmp_path / "run"
    rd.freeze(run, fx)
    g = run / "cases" / "G_a" / "input" / "grid.obj"
    g.write_text(g.read_text() + "# changed\n")
    with pytest.raises(SystemExit, match="changed"):
        rd.run_all(run)



def test_a_report_that_disagrees_with_the_ledger_or_its_files_is_refused(sealed, tmp_path):
    run, fx, res = sealed
    for edit in ("state", "attempt"):
        copy = tmp_path / f"copy_{edit}"
        shutil.copytree(run, copy)
        p = copy / "cases" / "G_b" / "out" / "report.json"
        rep = json.loads(p.read_text())
        if edit == "state":
            rep["state"] = "Verified repair"                   # display text that its rule does not give
        else:
            rep["attempt"]["status"] = "error"
        p.write_text(json.dumps(rep))
        a = json.loads((copy / "attempts.json").read_text())             # even with every hash rewritten
        a["G_b"]["files"]["report.json"] = r15.sha256(p)
        (copy / "attempts.json").write_text(json.dumps(a))
        man = json.loads((copy / "manifest.json").read_text())
        man["files"]["cases/G_b/out/report.json"] = r15.sha256(p)
        man["files"]["attempts.json"] = r15.sha256(copy / "attempts.json")
        (copy / "manifest.json").write_text(json.dumps(man))
        v = rd.verify(copy)
        assert not v["ok"] and any("G_b" in e for e in v["errors"]), edit
