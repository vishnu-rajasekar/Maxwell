"""Increment 16, part 2: the supervised command scripts/cobra_assess.py (non-held-out surfaces only)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

r3 = pytest.importorskip("rhino3dm")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import cobra_assess as ca  # noqa: E402
import increment16_verify as dv  # noqa: E402

FAST = (60.0, 2.0, 120.0, 120.0, 150.0)          # solve, save margin, watchdog, check, check kill (tests only)
UNIT = {"m": r3.UnitSystem.Meters, "mm": r3.UnitSystem.Millimeters, "cm": r3.UnitSystem.Centimeters}


def cylinder(path, scale=1.0, units="m", flip_brep=False, extra_object=False):
    R, H = 3.0 * scale, 2.0 * scale
    crv = r3.NurbsCurve(3, False, 2, 2)
    crv.Points[0] = r3.Point4d(R, 0, 0, 1)
    crv.Points[1] = r3.Point4d(R, 0, H, 1)
    crv.Knots[0], crv.Knots[1] = 0, 1
    ns = r3.RevSurface.Create(crv, r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), 0, np.pi / 2).ToNurbsSurface()
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = UNIT[units]
    if flip_brep:
        b = r3.Brep.CreateFromSurface(ns)
        b.Flip()
        m.Objects.AddBrep(b)
    else:
        m.Objects.AddSurface(ns)
    if extra_object:
        m.Objects.AddPoint(r3.Point3d(0, 0, 0))
    assert m.Write(str(path), 8)
    return path


def grid(path, scale=1.0, units="m", twist=12.0, reverse=False, mixed=False, nt=6, nz=3):
    R, H = 3.0 * scale, 2.0 * scale
    th, zz = np.linspace(0, np.pi / 2, nt + 1), np.linspace(0, H, nz + 1)
    TT, ZZ = np.meshgrid(th, zz, indexing="ij")
    x, y = R * (TT - np.pi / 4), ZZ - H / 2
    r = np.hypot(x, y)
    s = np.clip((r / (0.6 * scale) - 0.5) / 1.5, 0, 1)
    ang = np.radians(twist) * (1 - 3 * s ** 2 + 2 * s ** 3)
    ang[[0, -1], :] = 0
    ang[:, [0, -1]] = 0
    xp, yp = np.cos(ang) * x - np.sin(ang) * y, np.sin(ang) * x + np.cos(ang) * y
    T2 = np.where(ang == 0, TT, np.pi / 4 + xp / R)
    Z2 = np.where(ang == 0, ZZ, H / 2 + yp)
    V = np.stack([R * np.cos(T2), R * np.sin(T2), Z2], -1).reshape(-1, 3)
    V[0] = [R, -0.0, 0.0]                                  # a boundary coordinate stored as minus zero
    ids = np.arange((nt + 1) * (nz + 1)).reshape(nt + 1, nz + 1)
    F = np.stack((ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:]), -1).reshape(-1, 4)
    if reverse:
        F = F[:, ::-1]
    if mixed:
        F[:2] = F[:2, ::-1]
    ca.write_obj(path, V, F, "test grid", units)
    return path


def run(tmp_path, name, surface, grid_path, units="m", cap="0.5h", perimeter="fixed", limits=FAST, extra=()):
    out = tmp_path / name
    argv = ["--surface", str(surface), "--grid", str(grid_path), "--units", units, "--cap", cap, "--fit", "0.15h",
            "--edge-min", "0.25h", "--angle-min", "20", "--flatness", "1e-10", "--perimeter", perimeter, "--out",
            str(out), *extra]
    rc = ca.main(argv, limits=limits)
    return rc, out, (json.loads((out / "report.json").read_text()) if (out / "report.json").exists() else None)


@pytest.fixture(scope="module")
def metre_run(tmp_path_factory):
    d = tmp_path_factory.mktemp("cmd")
    rc, out, rep = run(d, "m", cylinder(d / "c.3dm"), grid(d / "g.obj"))
    return rc, out, rep


def test_a_run_writes_a_complete_record(metre_run):
    rc, out, rep = metre_run
    assert rc == 0
    assert rep["attempt"]["status"] == "completed" and rep["attempt"]["result_source"] == "published by the case process"
    assert rep["cobra_status"] == "repair_found" and rep["rule"] == 8          # no independent check off the dome
    assert rep["reference_match"]["approved"] is None and not rep["check_available"]
    assert rep["fixed_bits_unchanged"] is True and rep["side"] in (1, -1)
    V0, F = dv.read_obj_strict(out / "inputs" / "grid.obj")
    V, F2 = dv.read_obj_strict(out / "case" / "result.obj")
    b = dv.boundary_vertices(F)
    assert np.array_equal(F, F2) and dv.same_bits(V[b], V0[b]) and np.signbit(V[0, 1])
    m = r3.File3dm.Read(str(out / "result.3dm"))
    names = {m.Layers[i].Name for i in range(len(m.Layers))}
    assert {"Cobra input", "Cobra result", "Cobra report"} <= names
    req = json.loads((out / "request.json").read_text())
    assert req["solve_limit_s"] == FAST[0] and req["check_work"]["point_budget"] == dv.POINT_BUDGET
    man = json.loads((out / "manifest.json").read_text())["files"]
    assert "report.json" in man and "case/result.obj" in man


def test_millimetres_and_centimetres_give_the_same_answer(tmp_path, metre_run):
    _, mout, mrep = metre_run
    Vm = dv.read_obj_strict(mout / "case" / "result.obj")[0]
    for units, k in (("mm", 1000.0), ("cm", 100.0)):
        rc, out, rep = run(tmp_path, units, cylinder(tmp_path / f"{units}.3dm", k, units),
                           grid(tmp_path / f"{units}.obj", k, units), units=units)
        assert rc == 0 and rep["state"] == mrep["state"] and rep["fixed_bits_unchanged"]
        V = dv.read_obj_strict(out / "case" / "result.obj")[0]
        assert np.abs(V / k - Vm).max() <= 1e-9 * mrep["h"]


def test_refusals_write_nothing(tmp_path):
    c, g = cylinder(tmp_path / "c.3dm"), grid(tmp_path / "g.obj")
    cases = [dict(units="mm"),                                               # the file is in metres
             dict(surface=cylinder(tmp_path / "two.3dm", extra_object=True)),
             dict(cap="-1"), dict(cap="0h"), dict(cap="nan"),
             dict(grid_path=grid(tmp_path / "mixed.obj", mixed=True))]
    tri = tmp_path / "tri.obj"
    tri.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    cases.append(dict(grid_path=tri))
    for i, kw in enumerate(cases):
        surface = kw.pop("surface", c)
        gp = kw.pop("grid_path", g)
        rc, out, rep = run(tmp_path, f"r{i}", surface, gp, **kw)
        assert rc == 2 and not out.exists(), i
    rc, out, rep = run(tmp_path, "ok", c, g)
    assert rc == 0
    assert ca.main(["--surface", str(c), "--grid", str(g), "--units", "m", "--cap", "0.5h", "--fit", "0.15h",
                    "--edge-min", "0.25h", "--angle-min", "20", "--flatness", "1e-10", "--perimeter", "fixed",
                    "--out", str(out)], limits=FAST) == 2                    # an existing folder is never reused


def test_an_unsupported_surface_is_refused(tmp_path):
    crv = r3.NurbsCurve(3, False, 2, 2)
    crv.Points[0] = r3.Point4d(3, 0, 0, 1)
    crv.Points[1] = r3.Point4d(3, 0, 2, 1)
    crv.Knots[0], crv.Knots[1] = 0, 1
    half = r3.RevSurface.Create(crv, r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), 0, np.pi).ToNurbsSurface()
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    m.Objects.AddSurface(half)
    m.Write(str(tmp_path / "half.3dm"), 8)
    rc, out, _ = run(tmp_path, "half", tmp_path / "half.3dm", grid(tmp_path / "g.obj"))
    assert rc == 2 and not out.exists()


def test_a_flipped_brep_and_both_windings_set_the_same_side_convention(tmp_path):
    seen = {}
    for flip in (False, True):
        for reverse in (False, True):
            c = cylinder(tmp_path / f"c{flip}{reverse}.3dm", flip_brep=flip)
            g = grid(tmp_path / f"g{flip}{reverse}.obj", reverse=reverse)
            args = ca.build_parser().parse_args(["--surface", str(c), "--grid", str(g), "--units", "m", "--cap", "0.5h",
                                                 "--fit", "0.15h", "--edge-min", "0.25h", "--angle-min", "20",
                                                 "--flatness", "1e-10", "--perimeter", "fixed", "--out", "/x"])
            args.solve_limit_s, args.save_margin_s, args.kill_s, args.check_limit_s, args.check_kill_s = FAST
            seen[flip, reverse] = ca.prepare(args)["side"]
    assert seen[False, False] == seen[True, False] == -seen[False, True] == -seen[True, True]


def test_an_error_after_publication_is_an_error_not_a_limit_stop(tmp_path):
    rc, out, rep = run(tmp_path, "crash", cylinder(tmp_path / "c.3dm"), grid(tmp_path / "g.obj"),
                       extra=("--fail-after-publish",))
    assert rc == 0 and rep["attempt"]["status"] == "error" and rep["rule"] == 1
    assert rep["attempt"]["stopped_by"] is None and rep["attempt"]["returncode"] == 1
    assert rep["attempt"]["checkpoint_kept"] == "case/checkpoint.npz"
    assert (out / "case" / "incomplete_case.json").exists() and not (out / "case" / "case.json").exists()
    assert "Cobra's record" in rep["unavailable_evidence"]


def test_the_launch_watchdog_and_the_solve_timer_are_told_apart(tmp_path):
    c, g = cylinder(tmp_path / "c.3dm"), grid(tmp_path / "g.obj", twist=20.0, nt=10, nz=5)
    rc, out, rep = run(tmp_path, "never", c, g, limits=(60.0, 2.0, 0.05, 60.0, 90.0))   # watchdog before the start
    assert rep["attempt"]["status"] == "timeout" and rep["attempt"]["stopped_by"].startswith("launch watchdog (the")
    assert rep["rule"] == 2
    rc, out, rep = run(tmp_path, "timer", c, g, cap="2h", limits=(0.5, 0.2, 120.0, 60.0, 90.0))  # a short solve
    assert rep["attempt"]["status"].startswith("stopped at the solve limit")
    assert rep["attempt"]["stopped_by"] in ("its own solve timer", "the supervisor at the solve limit")


# --- the state table ---------------------------------------------------------------------------------

def _state(status="completed", cobra=None, obstructed=False, verdict=None):
    cert = dict(obstructed=obstructed)
    check = None if verdict is None else dict(verdict=verdict)
    return ca.decide_state(dict(status=status), None if cobra is None else dict(status=cobra), cert, check)[0]


@pytest.mark.parametrize("kw,rule", [
    (dict(status="error"), 1), (dict(status="timeout"), 2), (dict(status="stopped at the solve limit, nothing kept"), 2),
    (dict(cobra="contradiction"), 3),
    (dict(cobra="no_repair_found", obstructed=True, verdict="pass"), 4),
    (dict(cobra="repair_found", obstructed=True, verdict="pass"), 4),
    (dict(cobra="repair_found", obstructed=True, verdict="unresolved"), 5),
    (dict(cobra="repair_found", verdict="pass"), 6), (dict(cobra="repair_found", verdict="fail"), 7),
    (dict(cobra="repair_found", verdict="unresolved"), 8), (dict(cobra="repair_found"), 8),
    (dict(cobra="ruled_out", obstructed=True, verdict="fail"), 9),
    (dict(cobra="no_repair_found", obstructed=True, verdict="fail"), 9),
    (dict(cobra="ruled_out", verdict="fail"), 10),
    (dict(cobra="no_repair_found", verdict="pass"), 11), (dict(cobra="no_repair_found", verdict="fail"), 12),
    (dict(cobra="no_repair_found", verdict="unresolved"), 13), (dict(cobra="no_repair_found"), 13)])
def test_every_rule_of_the_state_table(kw, rule):
    assert _state(**kw) == rule


def test_an_interrupted_check_keeps_what_it_finished():
    ok = dict(passed=True)
    # stopped during the fit, after a definite miss elsewhere: a definite miss, so rule 7 / 12 still apply
    rec = dict(topology=ok, winding=ok, panels=dict(passed=False), flatness=ok, completed=["topology", "winding",
               "panels", "flatness"], interrupted=True)
    assert dv.verdict_from_parts(rec)[:2] == ("fail", ["panels"])
    assert ca.decide_state(dict(status="completed"), dict(status="repair_found"), dict(obstructed=False),
                           dict(verdict="fail"))[0] == 7
    # stopped with nothing missed yet: unresolved; a certificate that holds still decides (rules 5 and 9)
    rec = dict(topology=ok, winding=ok, completed=["topology", "winding"], interrupted=True)
    assert dv.verdict_from_parts(rec)[:2] == ("unresolved", [])
    assert ca.decide_state(dict(status="completed"), dict(status="repair_found"), dict(obstructed=True),
                           dict(verdict="unresolved"))[0] == 5
    assert ca.decide_state(dict(status="completed"), dict(status="ruled_out"), dict(obstructed=True),
                           dict(verdict="unresolved"))[0] == 9


def test_rule_13_reports_the_solvers_reason_when_its_end_checks_passed():
    m = ca.cobra_misses(dict(status="no_repair_found", checks=dict(flat_ok=True, move_ok=True, fit_ok=True,
                                                                     panels_ok=True, winding_ok=True, fixed_ok=True),
                             solver=dict(stop="time limit")))
    assert m["missed"] == [] and m["solver_stop"] == "time limit"
    m = ca.cobra_misses(dict(status="no_repair_found", checks=dict(flat_ok=False, move_ok=True)))
    assert m["missed"] == ["flatness"]


# --- the deadlines bind what is accepted (checkpoints 1 and 2 review) -----------------------------------------

def _req(**kw):
    return dict(dict(check_limit_s=600.0, solve_limit_s=300.0, kill_s=360.0), **kw)


def _write(path, obj):
    path.write_text(json.dumps(obj))


def test_a_check_finished_after_its_limit_is_not_accepted(tmp_path):
    ok = dict(passed=True)
    rec = dict(topology=ok, winding=ok, panels=ok, flatness=ok, contacts=ok, fit=dict(passed=True, verdict="pass"),
               verdict="pass", failed=[], completed=["topology", "winding", "panels", "flatness", "contacts", "fit"],
               completed_at=dict(topology=1.0, winding=2.0, panels=3.0, flatness=4.0, contacts=5.0, fit=604.0))
    _write(tmp_path / "check_start.json", dict(monotonic=0.0))
    _write(tmp_path / "check.json", rec)
    _write(tmp_path / "check_done.json", dict(monotonic=604.0))
    r = ca.judge_check_files(tmp_path, _req(), dict(returncode=0, stopped_by=None))
    assert r["interrupted"] and r["verdict"] == "unresolved" and "fit" in r["unfinished"]
    assert "fit" not in r and "after_limit_fit" in r                       # finished too late: not used
    _write(tmp_path / "check_done.json", dict(monotonic=599.0))
    rec["completed_at"]["fit"] = 598.0
    _write(tmp_path / "check.json", rec)
    assert ca.judge_check_files(tmp_path, _req(), dict(returncode=0, stopped_by=None))["verdict"] == "pass"


def test_an_undecided_fit_is_not_listed_as_a_failed_limit(tmp_path):
    ok = dict(passed=True)
    rec = dict(topology=ok, winding=ok, panels=dict(passed=False), flatness=ok, contacts=ok,
               fit=dict(passed=False, verdict="unresolved"),
               completed_at=dict(topology=1.0, winding=1.0, panels=1.0, flatness=1.0, contacts=1.0, fit=599.0))
    _write(tmp_path / "check_start.json", dict(monotonic=0.0))
    _write(tmp_path / "check_partial.json", rec)
    r = ca.judge_check_files(tmp_path, _req(), dict(returncode=-9, stopped_by="the supervisor at the check limit"))
    assert r["verdict"] == "fail" and r["failed"] == ["panels"] and "fit" in r["unresolved_parts"]


def test_a_publication_after_the_launch_watchdog_is_not_accepted(tmp_path):
    for n in ("case.json", "result.obj"):
        (tmp_path / n).write_text("x")
    _write(tmp_path / "solve_start.json", dict(monotonic=100.0))
    _write(tmp_path / "case_done.json", dict(monotonic=300.0))
    req = _req()
    assert ca.result_in_time(tmp_path, req, launched=0.0)                  # before both deadlines
    assert not ca.result_in_time(tmp_path, req, launched=-100.0)           # after the watchdog (260 s)
    _write(tmp_path / "case_done.json", dict(monotonic=401.0))
    assert not ca.result_in_time(tmp_path, req, launched=100.0)            # after the solve timer


def test_an_ineligible_publication_leaves_no_result_in_the_normal_path(tmp_path):
    for n in ca.PUBLISHED:
        (tmp_path / n).write_text("x")
    moved = ca.set_aside(tmp_path, "after_limit_")
    assert sorted(moved) == sorted("after_limit_" + n for n in ca.PUBLISHED)
    assert not any((tmp_path / n).exists() for n in ca.PUBLISHED)
