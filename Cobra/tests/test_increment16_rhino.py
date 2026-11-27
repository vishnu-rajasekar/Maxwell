"""Increment 16, part 2: the Rhino script's plain functions (outside Rhino; no RhinoCommon needed)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "rhino"))
import cobra_assess_rhino as cr  # noqa: E402


def test_the_obj_round_trip_keeps_every_bit_including_minus_zero(tmp_path):
    V = [[-0.0, 1.0 / 3.0, 1e-300], [2.0 ** 52 + 1, -7.25, 0.1], [3.0, 3.0, 3.0], [0.0, 1.0, 2.0]]
    F = [[0, 1, 2, 3]]
    cr.write_obj(tmp_path / "g.obj", V, F, "mm")
    V2, F2 = cr.read_obj(tmp_path / "g.obj")
    faces, ok, differ = cr.same_record(V2, F2, V, F)
    assert faces and ok and not differ
    assert cr.bits(V2[0][0]) == cr.bits(-0.0) != cr.bits(0.0)


def test_triangles_and_repeated_corners_are_refused_not_converted(tmp_path):
    with pytest.raises(cr.RecordProblem):
        cr.write_obj(tmp_path / "t.obj", [[0, 0, 0]] * 3, [[0, 1, 2]], "m")
    with pytest.raises(cr.RecordProblem):
        cr.write_obj(tmp_path / "t.obj", [[0, 0, 0]] * 4, [[0, 1, 2, 2]], "m")
    (tmp_path / "bad.obj").write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1/1 2/2 3/3 4/4\n")
    with pytest.raises(cr.RecordProblem):
        cr.read_obj(tmp_path / "bad.obj")


def test_the_command_line_is_the_blind_runs(tmp_path):
    lim = dict(cap="0.02h", fit="0.15h", edge_min="0.25h", angle_min="20", flatness="1e-10", perimeter="fixed")
    argv = cr.command_line("/py", "/s.3dm", "/g.obj", "m", lim, "/out")
    assert argv[1].endswith("scripts/cobra_assess.py") and Path(argv[1]).exists()
    assert argv[2:] == ["--surface", "/s.3dm", "--grid", "/g.obj", "--units", "m", "--cap", "0.02h", "--fit", "0.15h",
                        "--edge-min", "0.25h", "--angle-min", "20", "--flatness", "1e-10", "--perimeter", "fixed",
                        "--out", "/out"]


def test_the_live_check_compares_bits_faces_and_fixed_vertices(tmp_path):
    run = tmp_path / "run"
    (run / "case").mkdir(parents=True)
    (run / "inputs").mkdir()
    V = [[-0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.1], [0.0, 1.0, 0.0]]
    F = [[0, 1, 2, 3]]
    cr.write_obj(run / "case" / "result.obj", V, F, "m")
    cr.write_obj(run / "inputs" / "grid.obj", V, F, "m")
    (run / "request.json").write_text(json.dumps(dict(fixed_ids=[0, 1])))
    assert cr.live_check(str(run), V, F, 1.0)["passed"]
    W = [list(p) for p in V]
    W[0][0] = 0.0                                            # lost its minus sign in the document
    rec = cr.live_check(str(run), W, F, 1.0)
    assert not rec["passed"] and rec["fixed_differing"] == [0] and rec["display_error"] == 0.0
    W = [list(p) for p in V]
    W[2][2] += 1e-3                                          # a free vertex moved more than the display tolerance
    assert not cr.live_check(str(run), W, F, 1.0)["passed"]
    assert not cr.live_check(str(run), V, [[0, 1, 3, 2]], 1.0)["faces_equal"]
