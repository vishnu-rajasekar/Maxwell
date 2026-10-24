"""Increment 03 (application demo): the supplied-grid comparison workflow.

Units, explicit supports, bracing, failure handling, feasibility filtering,
the geometry adapter, iterate recording, the fixed boundary mode, projected
outlines and the export schema. Fast synthetic fixtures; the full gridshell
run and its reference checks live in scripts/run_demo.py.
"""
import csv
import json
from types import SimpleNamespace

import numpy as np
import pytest

from facade_copilot.workflow import (FabricationLimits, StructuralInputs, SupportSpec,
                                     apply_overrides, demo_preset, from_arrays, run_workflow,
                                     unit_scale_to_m)
from facade_copilot.workflow.evaluate import (fabrication_report, feasibility,
                                              geometric_validity, members_for,
                                              resolve_supports, structural_report)
from facade_copilot.workflow.export import projected_outlines, write_bundle
from facade_copilot.workflow.inputs import DeviationLimits
from facade_copilot.workflow.run import select


def _saddle_grid(n=5, size_mm=10000.0, rise_mm=600.0):
    """n x n quads on a hyperbolic paraboloid, delivered the way the gridshell is: every quad
    split into two triangles, with the splitting diagonal given as a line."""
    xs = np.linspace(-size_mm / 2, size_mm / 2, n + 1)
    # z = a*x*y: NOT a translation surface, so its grid quads are genuinely warped
    # (a z = f(x) + g(y) grid would be exactly planar and never fail flatness)
    V = np.array([[x, y, rise_mm * (x / xs[-1]) * (y / xs[-1])] for y in xs for x in xs])
    faces, lines = [], []
    w = n + 1
    for j in range(n):
        for i in range(n):
            a, b, c, d = j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i
            faces += [[a, b, c], [a, c, d]]
            lines.append((V[a], V[c]))
    return V, faces, lines


@pytest.fixture(scope="module")
def design():
    V, faces, lines = _saddle_grid()
    return from_arrays(V, faces, lines, units="mm")


def _quick_inputs(**over):
    base = {"search.planarize_iters": 4, "search.boundary_modes": ["fixed"],
            "search.bracing": ["retain", "remove"]}
    base.update(over)
    return apply_overrides(demo_preset(), base)


# --- geometry adapter --------------------------------------------------------------

def test_adapter_recovers_quads_and_diagonals(design):
    assert design.recovery["n_quads"] == 25 and design.recovery["leftover_triangles"] == 0
    assert design.recovery["n_diagonals"] == 25
    # each diagonal joins opposite corners of its quad
    quads = {frozenset((int(q[0]), int(q[2]))) for q in design.F} | {frozenset((int(q[1]), int(q[3]))) for q in design.F}
    assert all(frozenset(map(int, d)) in quads for d in design.diagonals)


def test_adapter_rejects_unmerged_triangles():
    V, faces, lines = _saddle_grid(n=2)
    with pytest.raises(ValueError, match="could not be merged"):
        from_arrays(V, faces, lines[:-1], units="mm")


def test_in_memory_path_matches_file_path(tmp_path):
    """The Hops path (arrays) and the file path give identical designs."""
    r3 = pytest.importorskip("rhino3dm")
    from facade_copilot.workflow import from_3dm, from_rhino3dm_mesh
    V, faces, lines = _saddle_grid(n=3)
    model = r3.File3dm()
    model.Settings.ModelUnitSystem = r3.UnitSystem.Millimeters
    mesh = r3.Mesh()
    for x in V:
        mesh.Vertices.Add(*map(float, x))
    for f in faces:
        mesh.Faces.AddFace(*f)
    lay = r3.Layer(); lay.Name = "Diagonals"
    li = model.Layers.Add(lay)
    model.Objects.AddMesh(mesh)
    for a, b in lines:
        attr = r3.ObjectAttributes(); attr.LayerIndex = li
        model.Objects.AddLine(r3.Point3d(*map(float, a)), r3.Point3d(*map(float, b)), attr)
    path = tmp_path / "grid.3dm"
    model.Write(str(path), 8)
    from_file = from_3dm(path, diagonal_layer="Diagonals")
    read_mesh = next(o.Geometry for o in r3.File3dm.Read(str(path)).Objects if isinstance(o.Geometry, r3.Mesh))
    rl = [r3.Line(r3.Point3d(*map(float, a)), r3.Point3d(*map(float, b))) for a, b in lines]
    from_mem = from_rhino3dm_mesh(read_mesh, rl, units="mm")
    assert np.array_equal(from_file.F, from_mem.F)
    assert np.array_equal(from_file.V, from_mem.V)
    assert np.array_equal(np.sort(from_file.diagonals, axis=1), np.sort(from_mem.diagonals, axis=1))


# --- units --------------------------------------------------------------------------

def test_unit_scale_and_rejection():
    assert unit_scale_to_m("mm") == 1e-3 and unit_scale_to_m("Millimeters") == 1e-3
    assert unit_scale_to_m("ft") == pytest.approx(0.3048)
    with pytest.raises(ValueError):
        unit_scale_to_m("furlongs")


def test_results_are_unit_invariant(design):
    """The same physical design in mm and in m gives the same fabrication and
    structural results."""
    mm = run_workflow(design, _quick_inputs(**{"search.boundary_modes": ["fixed"]}))
    from facade_copilot.workflow import from_arrays as fa
    V, faces, lines = _saddle_grid()
    design_m = fa(V / 1000.0, faces, [(a / 1000.0, b / 1000.0) for a, b in lines], units="m")
    inp = _quick_inputs(**{"units": "m", "structure.supports.tolerance": 1e-3})
    m = run_workflow(design_m, inp)
    for a, b in zip(mm.candidates, m.candidates):
        assert a.fabrication["n_pass"] == b.fabrication["n_pass"]
        # planarized candidates pass through an iterative sparse solve, so the two
        # unit systems agree to floating-point accuracy (~1e-8 rel), not exactly
        assert np.allclose(a.fabrication["rms_mm"], b.fabrication["rms_mm"], rtol=1e-6, atol=1e-9)
        assert a.structure["max_deflection_mm"] == pytest.approx(b.structure["max_deflection_mm"], rel=1e-6)
        assert np.allclose(a.V_model / 1000.0, b.V_model, rtol=1e-6, atol=1e-9)


# --- supports and restraints ----------------------------------------------------------

def test_supports_boundary_indices_points(design):
    b = resolve_supports(SupportSpec(kind="boundary"), design.V, design.boundary)
    assert set(map(int, b)) == set(map(int, design.boundary))
    i = resolve_supports(SupportSpec(kind="indices", indices=(0, 5)), design.V, design.boundary)
    assert list(i) == [0, 5]
    p = resolve_supports(SupportSpec(kind="points", points=(tuple(design.V[3] + 0.4),), tolerance=1.0),
                         design.V, design.boundary)
    assert list(p) == [3]


def test_support_point_out_of_tolerance_is_an_error(design):
    with pytest.raises(ValueError, match="farther than"):
        resolve_supports(SupportSpec(kind="points", points=((1e6, 0, 0),), tolerance=1.0),
                         design.V, design.boundary)


def test_fixed_restraint_is_stiffer_than_pinned(design):
    V_m = design.V * 1e-3
    M, _ = members_for(design.edges, design.diagonals, "retain")
    pinned = structural_report(V_m, M, StructuralInputs(supports=SupportSpec(restraint="pinned")),
                               design.boundary, check_truss=False)
    fixed = structural_report(V_m, M, StructuralInputs(supports=SupportSpec(restraint="fixed")),
                              design.boundary, check_truss=False)
    assert pinned["status"] == fixed["status"] == "ok"
    assert fixed["max_deflection_mm"] < pinned["max_deflection_mm"]


def test_reactions_balance_applied_load(design):
    M, _ = members_for(design.edges, design.diagonals, "retain")
    st = structural_report(design.V * 1e-3, M, StructuralInputs(), design.boundary, check_truss=False)
    assert st["equilibrium_residual_kN"] < 1e-6 * st["applied_vertical_load_kN"]


# --- bracing --------------------------------------------------------------------------

def test_bracing_retain_and_remove(design):
    Mr, roles_r = members_for(design.edges, design.diagonals, "retain")
    Mx, roles_x = members_for(design.edges, design.diagonals, "remove")
    assert len(Mr) == len(design.edges) + len(design.diagonals) and roles_r.count("diagonal") == 25
    assert len(Mx) == len(design.edges) and "diagonal" not in roles_x


def test_retained_bracing_keeps_connectivity_in_candidates(design):
    res = run_workflow(design, _quick_inputs())
    base = res.candidate("baseline")
    for c in res.candidates:
        if c.bracing == "retain":
            assert np.array_equal(c.members, base.members)       # same vertex pairs
            assert c.member_roles == base.member_roles
        else:
            assert "diagonal" not in c.member_roles


def test_removing_bracing_reduces_stiffness_here(design):
    """Holds for this fixture; the gridshell's 88% figure is not generalised."""
    res = run_workflow(design, _quick_inputs())
    assert (res.candidate("baseline_unbraced").structure["max_deflection_mm"]
            > res.candidate("baseline").structure["max_deflection_mm"])


# --- failure classification ---------------------------------------------------------------

def test_frame_solve_failure_is_classified_not_raised(design):
    """One pinned node cannot restrain a frame: the frame solve fails and is
    reported as frame_solve_failed, with no response values."""
    M, _ = members_for(design.edges, design.diagonals, "retain")
    st = structural_report(design.V * 1e-3, M, StructuralInputs(supports=SupportSpec(restraint="pinned")),
                           np.array([0]), check_truss=False)
    assert st["status"] == "frame_solve_failed"
    assert st["max_deflection_mm"] is None and st["strain_energy_J"] is None
    assert "singular" in st["failure"]


def test_frame_singularity_is_detected_even_when_output_is_finite(design):
    """Regression: the solver used to return finite garbage (1.6e16 mm) for
    this mechanism and report it as a valid result."""
    from facade_copilot.statics import FrameModel
    M, _ = members_for(design.edges, design.diagonals, "retain")
    frame = FrameModel(design.V * 1e-3, M)
    with pytest.raises(RuntimeError, match="singular"):
        frame.solve(np.array([0]), frame.area_load(1500.0), fix_rotations=False)


def test_truss_mechanism_is_not_a_frame_failure(design):
    """An unbraced quad grid is a pin-jointed MECHANISM but a perfectly
    solvable rigid-jointed frame: the two must be reported separately."""
    M, _ = members_for(design.edges, design.diagonals, "remove")
    st = structural_report(design.V * 1e-3, M, StructuralInputs(), design.boundary, check_truss=True)
    assert st["status"] == "ok"
    assert st["truss_mechanisms"] > 0
    assert "not a frame-stability certificate" in st["truss_mechanisms_note"]


def test_invalid_geometry_detected():
    V, faces, lines = _saddle_grid(n=2)
    d = from_arrays(V, faces, lines, units="mm")
    V_m = d.V * 1e-3
    bad = V_m.copy()
    q = d.F[0]
    bad[q[1]], bad[q[2]] = V_m[q[2]].copy(), V_m[q[1]].copy()    # bowtie one panel
    g = geometric_validity(bad, d.F, V_m)
    assert not g["all_valid"] and not g["valid"][0]
    nan = V_m.copy(); nan[0, 0] = np.nan
    assert not geometric_validity(nan, d.F, V_m)["all_valid"]


# --- feasibility gating -------------------------------------------------------------------

def _gate(**k):
    """Deviation limits are declared by default (generous); pass surf_lim=None or
    bnd_lim=None to leave one undeclared (REPAIR_D3_D4.md, D4)."""
    geo = dict(finite=np.ones(2, bool), all_valid=k.get("valid", True))
    fab = dict(n_pass=k.get("n_pass", 2), n_panels=2)
    st = dict(status=k.get("status", "ok"), max_deflection_mm=k.get("defl", 10.0))
    dev = dict(surface_mm_max=k.get("surf", 1.0), boundary_off_outline_mm_max=k.get("bnd", 0.0))
    return feasibility(geo, fab, st, dev, StructuralInputs(max_deflection_mm=k.get("defl_lim")),
                       DeviationLimits(max_surface_mm=k.get("surf_lim", 1e6),
                                       max_boundary_mm=k.get("bnd_lim", 1e6)))


def test_gates_require_every_criterion():
    assert _gate()["feasible"]
    assert not _gate(valid=False)["feasible"]
    assert not _gate(n_pass=1)["feasible"]
    assert not _gate(status="frame_solve_failed")["feasible"]
    assert not _gate(defl=50.0, defl_lim=20.0)["feasible"]
    assert not _gate(surf=60.0, surf_lim=50.0)["feasible"]


def test_absent_structural_limit_is_not_assessed_and_not_claimed():
    g = _gate()
    assert g["gates"]["structural_limits"] == "not_assessed"
    assert g["structural_feasibility_claimed"] is False
    assert _gate(defl_lim=20.0)["structural_feasibility_claimed"] is True


@pytest.mark.parametrize("missing", [dict(surf_lim=None), dict(bnd_lim=None),
                                     dict(surf_lim=None, bnd_lim=None)])
def test_undeclared_deviation_limit_blocks_feasibility(missing):
    g = _gate(surf=4300.0, **missing)                                # the flattened-roof case
    names = {"surf_lim": "surface_deviation", "bnd_lim": "boundary_deviation"}
    assert g["feasible"] is False and g["failures"] == []
    assert g["unassessed"] == [names[k] for k in ("surf_lim", "bnd_lim") if k in missing]
    assert all(g["gates"][n] == "not_assessed" for n in g["unassessed"])


def test_declared_deviation_limits_pass_and_fail_as_before():
    assert _gate(surf=40.0, surf_lim=50.0, bnd=5.0, bnd_lim=10.0)["feasible"]
    g = _gate(surf=60.0, surf_lim=50.0)
    assert not g["feasible"] and g["failures"] == ["surface_deviation"] and g["unassessed"] == []
    assert _gate(bnd=11.0, bnd_lim=10.0)["failures"] == ["boundary_deviation"]


def test_blocking_text_separates_failed_and_undeclared_gates():
    from facade_copilot.workflow.evaluate import blocking_text
    g = _gate(n_pass=1, bnd_lim=None)
    assert blocking_text(g) == "fabrication, boundary_deviation (no limit declared)"


def _cand(cid, feasible, surf, defl, valid=True, status="ok", n_pass=1):
    return SimpleNamespace(candidate_id=cid, feasible=feasible, deviation=dict(surface_mm_max=surf),
                           structure=dict(max_deflection_mm=defl, status=status),
                           geometry=dict(all_valid=valid), fabrication=dict(n_pass=n_pass))


def test_infeasible_candidates_never_recommended_despite_better_scores():
    cands = [_cand("feasible_meh", True, surf=50.0, defl=300.0),
             _cand("invalid_but_perfect", False, surf=0.0, defl=1.0, valid=False, n_pass=99),
             _cand("solve_failed_but_perfect", False, surf=0.0, defl=float("nan"), status="frame_solve_failed", n_pass=99)]
    rec, partial = select(cands)
    assert rec == "feasible_meh" and partial is None


def test_no_feasible_candidate_and_best_partial_excludes_invalid():
    cands = [_cand("a", False, surf=10.0, defl=300.0, n_pass=5),
             _cand("b_invalid", False, surf=0.0, defl=1.0, valid=False, n_pass=99),
             _cand("c_failed", False, surf=0.0, defl=None, status="frame_solve_failed", n_pass=99)]
    rec, partial = select(cands)
    assert rec is None and partial == "a"


def test_workflow_returns_no_feasible_candidate_as_normal_outcome(design):
    res = run_workflow(design, _quick_inputs(**{"fabrication.max_flatness_mm": 1e-9}))
    assert res.outcome == "no_feasible_candidate" and res.recommended is None
    assert "No feasible candidate" in res.summary()["outcome_text"]


_LOOSE_FAB = {"fabrication.max_flatness_mm": 1e9, "fabrication.min_edge_mm": 0.0}
_LOOSE_DEV = {"deviation.max_surface_mm": 1e9, "deviation.max_boundary_mm": 1e9}


def test_workflow_recommends_only_feasible(design):
    res = run_workflow(design, _quick_inputs(**_LOOSE_FAB, **_LOOSE_DEV))
    assert res.outcome == "recommended"
    assert res.candidate(res.recommended).feasible


def test_workflow_without_deviation_limits_recommends_nothing(design):
    """D4 end to end: the same inputs as above minus the deviation limits."""
    from facade_copilot.workflow.export import _status_label
    res = run_workflow(design, _quick_inputs(**_LOOSE_FAB))
    assert res.outcome == "limits_not_declared" and res.recommended is None
    assert not any(c.feasible for c in res.candidates)
    s = res.summary()
    assert "deviation limits were not declared" in s["outcome_text"]
    assert any("Deviation limits not declared" in n for n in s["notes"])
    for c, cs in zip(res.candidates, s["candidates"]):
        assert cs["unassessed"] == ["surface_deviation", "boundary_deviation"]
        assert "surface_deviation (no limit declared)" in cs["blocking"]
        assert "surface_deviation (no limit declared)" in _status_label(res, c)


@pytest.mark.parametrize("declared, missing", [
    ({}, ["surface_deviation", "boundary_deviation"]),
    ({"deviation.max_surface_mm": 1e9}, ["boundary_deviation"])])
def test_best_partial_viewer_label_names_undeclared_limits(design, declared, missing):
    """The viewer payload, not only the summary, explains why the best partial
    is not recommended -- with both limits missing and with one."""
    from facade_copilot.workflow.export import _viewer_payload
    res = run_workflow(design, _quick_inputs(**_LOOSE_FAB, **declared))
    assert res.outcome == "limits_not_declared" and res.best_partial is not None
    view = next(v.json_dict(include_geometry=False) for v in _viewer_payload(res)
                if v.candidate_id == res.best_partial)
    status_row = dict(view["display"])["status"]
    for text in (view["status"], status_row):
        assert text.startswith("best partial (not feasible: ")
        for gate in missing:
            assert f"{gate} (no limit declared)" in text
        for gate in {"surface_deviation", "boundary_deviation"} - set(missing):
            assert gate not in text


_FAB_AND_DEFLECTION_FAIL = {"fabrication.max_flatness_mm": 1e-9, "fabrication.min_edge_mm": 0.0,
                            "structure.max_deflection_mm": 0.001}


@pytest.mark.parametrize("over, failed", [
    (_LOOSE_FAB, []),
    (dict(_LOOSE_FAB, **{"deviation.max_surface_mm": 1e9}), []),
    (_FAB_AND_DEFLECTION_FAIL, ["fabrication", "structural_limits"])])
def test_baked_3dm_layer_names_keep_identity_and_every_gate(design, tmp_path, over, failed):
    """Read back from the written .3dm: each candidate's layer names the
    candidate and every failed and undeclared gate, however many there are."""
    r3 = pytest.importorskip("rhino3dm")
    from facade_copilot.workflow.export import bake_3dm
    res = run_workflow(design, _quick_inputs(**over))
    path = tmp_path / "study.3dm"
    bake_3dm(res, path, 1e-3)
    names = [lay.Name for lay in r3.File3dm.Read(str(path)).Layers]
    bp = res.candidate(res.best_partial)
    assert bp.gates["failures"] == failed and bp.gates["unassessed"]
    for c in res.candidates:
        layer, = [n for n in names if n.startswith(c.candidate_id + " | ")]
        assert layer.startswith(c.candidate_id + " | not feasible: " if c is not bp
                                else c.candidate_id + " | best partial (not feasible: ")
        for gate in c.gates["failures"]:
            assert gate in layer
        for gate in c.gates["unassessed"]:
            assert f"{gate} (no limit declared)" in layer
        assert layer.endswith(f"{c.fabrication['n_pass']}/{c.fabrication['n_panels']} panels")


# --- inputs and assumptions --------------------------------------------------------------------

def test_preset_values_are_labelled_assumed_and_overrides_recorded():
    p = demo_preset()
    assert p.sources["structure.area_load_pa"] == "assumed"
    q = apply_overrides(p, {"structure.area_load_pa": 2000.0, "structure.section.A": 0.004})
    assert q.sources["structure.area_load_pa"] == "user" and q.structure.area_load_pa == 2000.0
    assert q.structure.section.A == 0.004 and q.sources["structure.section.A"] == "user"
    assert "structure.area_load_pa" not in q.to_dict()["assumed_fields"]
    with pytest.raises(KeyError):
        apply_overrides(p, {"structure.not_a_field": 1})


def test_search_is_bounded():
    with pytest.raises(ValueError, match="max_candidates"):
        apply_overrides(demo_preset(), {"search.edge_target_weights": [0.1, 0.3, 1, 3, 10, 30],
                                        "search.max_candidates": 8})


# --- solver: iterate recording and the fixed boundary mode -------------------------------------

def test_recorded_iterates_equal_truncated_runs(design):
    from facade_copilot.pattern_explorer import PatternSearchConfig, planarize_mesh
    from facade_copilot.planarize.surface_geometry import MeshSurface
    from facade_copilot.rhino_io import boundary_loop_edges
    mesh = design.quad_mesh(1e-3)
    surf = MeshSurface(design.target_V * 1e-3, design.target_T)
    be = boundary_loop_edges(mesh.F)
    segs = np.stack([mesh.V[be[:, 0]], mesh.V[be[:, 1]]], axis=1)
    solver, _ = planarize_mesh(mesh, surf, segs, 1.0, PatternSearchConfig(planarize_iters=5),
                               "glide", record_iterates=True)
    assert len(solver.iterates) == 6 and np.array_equal(solver.iterates[0], mesh.V)
    for k in (1, 3):
        _, Vk = planarize_mesh(mesh, surf, segs, 1.0, PatternSearchConfig(planarize_iters=k), "glide")
        assert np.array_equal(Vk, solver.iterates[k])


def test_fixed_boundary_mode_holds_boundary_exactly(design):
    """Regression: fixed rows used to target the CURRENT iterate, so boundary
    vertices drifted (1.4 m on the gridshell)."""
    res = run_workflow(design, _quick_inputs(**{"search.planarize_iters": 12}))
    for c in res.candidates:
        if c.boundary_mode == "fixed":
            assert c.deviation["boundary_move_mm_max"] == 0.0


# --- export ----------------------------------------------------------------------------------

def test_projected_outline_error_is_the_out_of_plane_distance():
    V = np.array([[0, 0, 0], [1000, 0, 0], [1000, 1000, 2.0], [0, 1000, 0]], float)
    out = projected_outlines(V, np.array([[0, 1, 2, 3]]), 1e-3)[0]
    assert out["projection_error_mm"] == pytest.approx(0.5, rel=1e-3)     # twist 2 mm -> 0.5 mm each corner
    flat = projected_outlines(V * [1, 1, 0], np.array([[0, 1, 2, 3]]), 1e-3)[0]
    assert flat["projection_error_mm"] < 1e-9
    # the outline keeps the panel's true side lengths when flat
    o = np.array(flat["outline_mm"])
    assert np.linalg.norm(o[1] - o[0]) == pytest.approx(1000.0, rel=1e-9)


def test_bundle_schema(design, tmp_path):
    res = run_workflow(design, _quick_inputs())
    out = write_bundle(res, tmp_path / "bundle", bake=False, viewer=True)
    summary = json.loads((out / "result.json").read_text())
    assert summary["schema"] == "cobra.demo.result/1"
    assert summary["outcome"] in ("recommended", "no_feasible_candidate")
    assert {c["candidate_id"] for c in summary["candidates"]} == {c.candidate_id for c in res.candidates}
    inputs = json.loads((out / "inputs.json").read_text())
    assert "assumed_fields" in inputs["inputs"]
    with open(out / "candidates" / "baseline" / "panels.csv") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["panel_id"] for r in rows[:2]] == ["P0001", "P0002"] and len(rows) == len(design.F)
    with open(out / "candidates" / "baseline" / "members.csv") as fh:
        mrows = list(csv.DictReader(fh))
    assert mrows[0]["member_id"] == "M0001" and {r["role"] for r in mrows} == {"main", "diagonal"}
    outlines = json.loads((out / "candidates" / "baseline" / "outlines.json").read_text())
    assert outlines["label"].startswith("PROJECTED") and "projection_error_mm" in outlines["panels"][0]
    assert (out / "viewer.html").stat().st_size > 1000
