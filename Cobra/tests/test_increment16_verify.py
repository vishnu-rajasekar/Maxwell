"""Increment 16: the independent verifier for the held-out dome patch (scripts/increment16_verify.py)."""
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import increment15_verify as vf  # noqa: E402
import increment16_verify as dv  # noqa: E402


def ring_meridian(nt=24, nr=16, rho=(dv.RHO0, dv.RHO1)):
    th = np.linspace(dv.TH0, dv.TH1, nt + 1)
    rh = np.linspace(*rho, nr + 1)
    T, R = np.meshgrid(th, rh, indexing="ij")
    V = dv.patch_point(T, R).reshape(-1, 3)
    ids = np.arange((nt + 1) * (nr + 1)).reshape(nt + 1, nr + 1)
    # (i, j), (i, j+1), (i+1, j+1), (i+1, j): faces the upper normal
    F = np.stack((ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]), -1).reshape(-1, 4)
    return V, F


def bump(V, F, i=9, j=6, nr=16, height=0.5):
    """Lift one interior vertex along the patch normal by height * h."""
    h = vf.median_edge(V, F)
    k = (nr + 1) * i + j
    th, rho = dv.TH0 + i * (dv.TH1 - dv.TH0) / 24, dv.RHO0 + j * (dv.RHO1 - dv.RHO0) / nr
    W = V.copy()
    W[k] += height * h * dv.patch_normal(th, rho)
    return W, h


def brute_patch_to_panels(V, F, n=500):
    tt, rr = np.meshgrid(np.linspace(dv.TH0, dv.TH1, n), np.linspace(dv.RHO0, dv.RHO1, n), indexing="ij")
    T = V[vf.triangles(F)]
    c, rad = vf._centroid_radius(T)
    return float(dv.panel_distance(dv.patch_point(tt, rr).reshape(-1, 3), T, cKDTree(c), rad)[1].max())


# --- distance to the bounded patch -----------------------------------------------------------------

def test_exact_distance_against_brute_force():
    rng = np.random.default_rng(1)
    P = dv.patch_point(rng.uniform(-0.3, 1.9, 300), rng.uniform(4, 18, 300)) + rng.normal(size=(300, 3)) * 0.8
    d = dv.patch_closest(P)[0]
    tt, rr = np.meshgrid(np.linspace(dv.TH0, dv.TH1, 1200), np.linspace(dv.RHO0, dv.RHO1, 1200), indexing="ij")
    bd, _ = cKDTree(dv.patch_point(tt, rr).reshape(-1, 3)).query(P)
    assert (d <= bd + 1e-12).all() and (bd - d).max() < 5e-3


def test_points_along_the_normal_are_at_their_offset():
    rng = np.random.default_rng(2)
    t, r, s = rng.uniform(0.1, 1.4, 50), rng.uniform(7, 15, 50), rng.uniform(-0.5, 0.5, 50)
    Q = dv.patch_point(t, r) + s[:, None] * dv.patch_normal(t, r)
    assert np.abs(dv.patch_closest(Q)[0] - np.abs(s)).max() < 1e-13


def test_edges_corners_and_the_inner_chord():
    t = np.linspace(dv.TH0, dv.TH1, 7)
    r = np.linspace(dv.RHO0, dv.RHO1, 7)
    edges = np.vstack([dv.patch_point(t, dv.RHO0), dv.patch_point(t, dv.RHO1),
                       dv.patch_point(dv.TH0, r), dv.patch_point(dv.TH1, r)])
    assert dv.patch_closest(edges)[0].max() < 1e-13
    # the first inner-ring chord's midpoint: its nearest point on the extended surface lies outside the patch
    # (diagnostic only), while its distance to the bounded patch is about 3.212 mm
    a, b = dv.patch_point(0.0, 6.0), dv.patch_point(np.radians(3.75), 6.0)
    m = (a + b)[None] / 2
    assert dv.extended_outside(m)[0]
    assert dv.patch_closest(m)[0][0] == pytest.approx(3.212475e-3, rel=1e-5)
    # outside the angular range the nearest point is on a meridian edge; beyond a corner it is the corner
    d, th, rho = dv.patch_closest(dv.patch_point(-0.2, 10.0)[None])
    assert th[0] == dv.TH0 and d[0] > 0
    # beyond the corner (theta 0, rho 16): outward along the meridian and across it
    corner = dv.patch_point(dv.TH0, dv.RHO1)
    t = np.array([1.0, 0.0, dv.RHO1 / dv.C_PAR]) / np.hypot(1.0, dv.RHO1 / dv.C_PAR)
    far = (corner + 0.5 * t + np.array([0.0, -0.5, 0.0]))[None]
    d, th, rho = dv.patch_closest(far)
    assert th[0] == dv.TH0 and rho[0] == dv.RHO1
    assert d[0] == pytest.approx(np.linalg.norm(far[0] - corner), rel=1e-14)


def test_distance_is_stable_near_an_edge_and_an_end():
    # 1e-8 m off the theta = 0 meridian: subtracting nearly equal squares would give 0
    d, th, rho = dv.patch_closest(np.array([[10.0, -1e-8, 5.0]]))
    assert d[0] == pytest.approx(1e-8, rel=1e-6) and th[0] == dv.TH0 and rho[0] == pytest.approx(10.0, abs=1e-12)
    # nearest point just inside the inner ring, and one just outside it (then the ring itself is nearest)
    for rho0, expect_rho in ((dv.RHO0 + 1e-12, dv.RHO0 + 1e-12), (dv.RHO0 + 1e-3, dv.RHO0 + 1e-3)):
        Q = dv.patch_point(0.5, rho0) + 0.1 * dv.patch_normal(0.5, rho0)
        d, th, rho = dv.patch_closest(Q[None])
        assert d[0] == pytest.approx(0.1, abs=1e-13) and rho[0] == pytest.approx(expect_rho, abs=1e-9)
    t = np.array([1.0, 0.0, dv.RHO0 / dv.C_PAR]) / np.hypot(1.0, dv.RHO0 / dv.C_PAR)
    out = dv.patch_point(0.0, dv.RHO0) - 0.01 * t                       # 1 cm inside the hole, along the meridian
    assert dv.patch_closest(out[None])[0][0] == pytest.approx(0.01, rel=1e-6)
    # metres and millimetres agree
    rng = np.random.default_rng(3)
    P = dv.patch_point(rng.uniform(0, 1.6, 100), rng.uniform(6, 16, 100)) + rng.normal(size=(100, 3)) * 0.1
    assert np.allclose(dv.patch_closest(P * 1000.0 / 1000.0)[0], dv.patch_closest(P)[0], rtol=1e-12, atol=1e-15)


def test_a_point_with_two_equally_near_patch_points():
    # at polar angle 225 degrees both meridian edges are equally near
    P = np.array([[-5.0, -5.0, 3.0]])
    d = dv.patch_closest(P)[0][0]
    r = np.linspace(dv.RHO0, dv.RHO1, 200001)
    for th in (dv.TH0, dv.TH1):
        brute = np.linalg.norm(dv.patch_point(th, r) - P, axis=1).min()
        assert d == pytest.approx(brute, abs=1e-9)


# --- the record -------------------------------------------------------------------------------------

def test_strict_reader_refuses_anything_but_plain_vertices_and_quads(tmp_path):
    good = "# grid\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n\nf 1 2 3 4\n"
    p = tmp_path / "g.obj"
    p.write_text(good)
    V, F = dv.read_obj_strict(p)
    assert V.shape == (4, 3) and F.tolist() == [[0, 1, 2, 3]]
    for bad in ("f 1/1 2/2 3/3 4/4", "f 1 2 3", "f 1 2 3 4 1", "f 0 1 2 3", "f -1 2 3 4", "vn 0 0 1", "v 1 2",
                "v nan 0 0", "v inf 0 0", "o name", "f 1 2 3 9"):
        p.write_text(good + bad + "\n")
        with pytest.raises(dv.RecordError):
            dv.read_obj_strict(p)


def test_record_problems_before_any_geometry():
    V, F = ring_meridian(4, 3)
    assert dv.record_problems(V, F) == []
    assert dv.record_problems(V, F[:0])                           # no faces
    G = F.copy(); G[0, 0] = -1
    assert dv.record_problems(V, G)                               # negative index
    assert dv.record_problems(np.vstack([V, [[0, 0, 0]]]), F)      # an unused vertex
    W = V.copy(); W[3, 1] = np.nan
    assert dv.record_problems(W, F)                               # not finite
    assert dv.record_problems(V[:, :2], F)                        # wrong shape
    assert not dv.check(np.vstack([V, [[0, 0, 0]]]), F, V, F, dv.Limits())["passed"]


def test_bit_identity_tells_minus_zero_from_zero():
    V, F = ring_meridian(4, 3)
    k = int(np.flatnonzero(V[:, 1] == 0.0)[0])                     # on the theta = 0 meridian, y is exactly 0.0
    W = V.copy()
    W[k, 1] = -0.0
    assert np.array_equal(W, V) and not dv.same_bits(W, V)
    assert not dv.perimeter(W, V, F)["passed"]


# --- topology and winding -------------------------------------------------------------------------

def test_the_ring_meridian_grid_is_flat_valid_and_inside_the_fit_limit():
    V, F = ring_meridian()
    h = vf.median_edge(V, F)
    r = dv.check(V, F, V, F, dv.Limits(cap_ratio=0.02))
    assert r["passed"], r.get("failed")
    assert r["flatness"]["normalized_max"] < 1e-14
    assert r["topology"]["euler"] == 1 and r["topology"]["boundary_loops"] == 1
    assert r["fit"]["upper_over_h"] < 0.15 and r["fit"]["lower_over_h"] < 0.02
    assert dv.check_input(V, F)["passed"]


def test_wrong_winding_a_hole_a_pinch_and_a_moved_perimeter_are_caught():
    V, F = ring_meridian(8, 6)
    assert not dv.winding(V, F[:, ::-1])["passed"]
    # a consistently reversed input is admitted on the lower side; mixed sides are refused
    assert dv.input_side(V, F[:, ::-1]) == -1 and dv.check_input(V, F[:, ::-1])["passed"]
    G = F.copy()
    G[:3] = G[:3, ::-1]
    assert dv.input_side(V, G) == 0 and not dv.check_input(V, G)["passed"]
    assert not dv.topology_open(np.delete(F, 20, axis=0))["passed"]            # a hole: two boundary loops
    G = F.copy()
    a, b = G[10, 2], G[40, 2]                                                  # two interior vertices merged
    G[G == b] = a
    assert not dv.topology_open(G)["passed"]
    W = V.copy()
    W[0] += [0, 0, 1e-12]
    assert not dv.perimeter(W, V, F)["passed"]


def test_contact_rule_is_the_fractional_trim():
    # Increment 15's rule is adopted explicitly: edges leaving a shared corner are trimmed by 2^-20 of their length
    assert vf.TRIM_FRACTION == 2.0 ** -20 and vf.SHARED_ZONE_RATIO == 1e-6 and vf.CONTACT_TOL_RATIO == 1e-9


# --- the fit bound ----------------------------------------------------------------------------------

def test_a_peak_between_coarse_samples_is_inside_the_bound():
    V, F = ring_meridian()
    W, h = bump(V, F)
    truth = brute_patch_to_panels(W, F)
    coarse = dv.patch_to_panels(W, F, limit=1e9, allow=0.0, n0=4, halvings=0)      # no refinement
    assert coarse["lower_m"] < 0.5 * truth                                          # the samples miss the peak
    assert coarse["lower_m"] <= truth <= coarse["upper_m"]
    # panel side: with only the corners sampled every corner is on the patch, yet the panels bow away from it
    P = dv.panels_to_patch(V, F, limit=1e9, allow=0.0, n0=1, n_max=1)
    fine = dv.panels_to_patch(V, F, limit=1e9, allow=0.0, n0=64, n_max=64)
    assert P["lower_m"] < 1e-12 < fine["lower_m"] <= P["upper_m"]


def test_a_straddling_case_refines_to_the_right_verdict_or_stays_unresolved():
    V, F = ring_meridian()
    W, h = bump(V, F)
    truth = brute_patch_to_panels(W, F)
    below, above = 0.98 * truth, 1.10 * truth
    assert dv.patch_to_panels(W, F, below, 0.0, n0=4, halvings=8)["lower_m"] > below          # refined to fail
    r = dv.patch_to_panels(W, F, above, 0.0, n0=4, halvings=8)
    assert r["upper_m"] <= above and r["undecided_cells"] == 0                                 # refined to pass
    r = dv.patch_to_panels(W, F, above, 0.0, n0=4, halvings=0)
    assert r["lower_m"] <= above < r["upper_m"] and r["undecided_cells"] > 0                   # cannot decide
    # through fit(): the panel side holds the peak (the lifted corner is 0.5 h off the patch); sampling only the
    # corners without refinement leaves a limit just above it undecided
    f = dv.fit(W, F, h, 0.505, panel=(1, 1), patch=(128, 6))
    assert f["panels_to_patch"]["lower_m"] <= 0.505 * h < f["panels_to_patch"]["upper_m"]
    assert f["verdict"] == "unresolved" and not f["passed"]


def test_a_coverage_gap_fails_patch_to_panels_only():
    V, F = ring_meridian(rho=(dv.RHO0, 15.0))                  # the grid stops 1 m short of the outer ring
    h = vf.median_edge(V, F)
    f = dv.fit(V, F, h, 0.15)
    assert f["panels_to_patch"]["upper_m"] <= 0.15 * h
    assert f["patch_to_panels"]["lower_m"] > 0.9 and f["verdict"] == "fail"
    assert f["patch_to_panels"]["worst_rho_m"] == dv.RHO1


def test_a_mesh_lifted_off_the_patch_fails_and_a_borderline_one_is_never_a_pass():
    V, F = ring_meridian()
    h = vf.median_edge(V, F)
    n = dv.patch_normal(*np.meshgrid(np.linspace(dv.TH0, dv.TH1, 25), np.linspace(dv.RHO0, dv.RHO1, 17),
                                     indexing="ij")).reshape(-1, 3)
    assert dv.fit(V + 0.3 * h * n, F, h, 0.15)["verdict"] == "fail"
    assert dv.fit(V + 0.149 * h * n, F, h, 0.15)["verdict"] in ("fail", "unresolved")


# --- declared limits, units, certificate -----------------------------------------------------------

def test_a_stricter_declared_angle_limit_fails_a_grid_the_defaults_pass():
    V, F = ring_meridian()
    r = dv.check(V, F, V, F, dv.Limits(cap_ratio=0.02))
    assert r["passed"]
    strict = dv.Limits(cap_ratio=0.02, angle_min=180.0 - r["panels"]["angle_max"] + 0.1)
    s = dv.check(V, F, V, F, strict)
    assert not s["passed"] and s["failed"] == ["panels"]


def test_relaxed_flatness_and_invalid_limits():
    V, F = ring_meridian(4, 3)
    V = V.copy()
    V[6] += [0, 0, 0.5]                                            # warp an interior corner
    W = V.copy()
    lim = dv.Limits(cap_ratio=0.01, eps_flat=0.2)                  # the panels already meet this flatness
    h = vf.median_edge(V, F)
    assert not dv.certificate(V, F, 0.01 * h, h, lim.eps_flat, lim.guard_ratio)["obstructed"]
    assert dv.certificate(V, F, 0.01 * h, h, 1e-10, 1e-8)["obstructed"]
    assert dv.flatness(W, F, 0.2)["passed"] and not dv.flatness(W, F, 1e-10)["passed"]
    for bad in (dict(fit_ratio=float("nan")), dict(fit_ratio=-0.1), dict(edge_min_ratio=0.0), dict(angle_min=90.0),
                dict(angle_min=0.0), dict(eps_flat=float("inf")), dict(cap_ratio=0.0), dict(guard_ratio=-1.0)):
        assert dv.Limits(**bad).problems()
        with pytest.raises(ValueError):
            dv.check(V, F, V, F, dv.Limits(**bad))
    assert dv.Limits(angle_min=25.0).angle_max == 155.0            # the range is symmetric, as the solver's is


def test_millimetres_give_the_same_verdict():
    V, F = ring_meridian(12, 8)
    W, h = bump(V, F, i=5, j=3, nr=8, height=0.05)
    m = dv.check(W, F, V, F, dv.Limits(cap_ratio=0.1))
    mm = dv.check(W * 1000.0, F, V * 1000.0, F, dv.Limits(cap_ratio=0.1), units="mm")
    assert m["verdict"] == mm["verdict"]
    assert mm["fit"]["upper_over_h"] == pytest.approx(m["fit"]["upper_over_h"], rel=1e-9)


def test_certificate_floor_and_gap():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0.1], [0, 1, 0]], float)      # one warped quad
    F = np.array([[0, 1, 2, 3]])
    _, _, s, _ = vf.best_fit(V, F)
    r0, D0, eps, h = s[0, 2] / 2, vf.diagonals(V, F)[0], 1e-10, 1.0
    floor = (r0 - eps * D0) / (1 + 2 * eps)
    c = dv.certificate(V, F, floor - 1e-6, h, eps, 1e-8)
    assert c["obstructed"] and c["floors"][0] == pytest.approx(floor) and c["gaps"][0] == pytest.approx(1e-6, rel=1e-6)
    assert not dv.certificate(V, F, floor, h, eps, 1e-8)["obstructed"]


# --- which surface is this? --------------------------------------------------------------------------

def _save(ns, path, unit=None):
    import rhino3dm as r3
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = unit if unit is not None else r3.UnitSystem.Meters
    m.Objects.AddSurface(ns)
    assert m.Write(str(path), 8)
    return path


def _dome():
    import increment16_fixtures as fx
    return fx.nurbs_surface()


def test_the_approved_dome_is_recognised_and_a_torus_is_not(tmp_path):
    import rhino3dm as r3
    name, rec = dv.match_reference(_save(_dome(), tmp_path / "d.3dm"), "m")
    assert name == "dome" and rec["sampled_diagnostic_m"] < 1e-12
    c = r3.Circle(2.0)
    c.Plane = r3.Plane(r3.Point3d(6, 0, 0), r3.Vector3d(1, 0, 0), r3.Vector3d(0, 0, 1))
    tor = r3.RevSurface.Create(c.ToNurbsCurve(), r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), 0, 2 * np.pi).ToNurbsSurface()
    assert dv.match_reference(_save(tor, tmp_path / "t.3dm"), "m")[0] is None     # the milestone was narrowed


def test_a_split_knot_is_refused_even_below_the_value_tolerance(tmp_path):
    ns = _dome()
    k = [ns.KnotsV[i] for i in range(len(ns.KnotsV))]
    ns.KnotsV[1] = k[1] + 5e-13 * (k[-1] - k[0])         # [0, 0, 1, 1] -> [0, 5e-13, 1, 1]: no longer clamped
    assert dv.knot_pattern([ns.KnotsV[i] for i in range(4)]) != dv.knot_pattern([0, 0, 1, 1])
    name, rec = dv.match_reference(_save(ns, tmp_path / "split.3dm"), "m")
    assert name is None and "knot multiplicities differ" in rec["dome"]


def test_units_scale_and_domain(tmp_path):
    import rhino3dm as r3
    ns = _dome()
    assert dv.match_reference(_save(ns, tmp_path / "d.3dm"), "mm")[0] is None          # file in metres
    big = _dome()
    for i in range(3):
        for j in range(3):
            p = big.Points[i, j]
            big.Points[i, j] = r3.Point4d(p.X * 1000, p.Y * 1000, p.Z * 1000, p.W)
    assert dv.match_reference(_save(big, tmp_path / "mm.3dm", r3.UnitSystem.Millimeters), "mm")[0] == "dome"
    moved = _dome()
    p = moved.Points[1, 1]
    moved.Points[1, 1] = r3.Point4d(p.X, p.Y, p.Z + 1e-3 * p.W, p.W)                     # 1 mm
    assert dv.match_reference(_save(moved, tmp_path / "m.3dm"), "m")[0] is None
    shifted = _dome()
    shifted.SetDomain(1, r3.Interval(5.0, 7.0))                                          # an affine domain change
    assert dv.match_reference(_save(shifted, tmp_path / "s.3dm"), "m")[0] == "dome"


def test_a_bump_between_sample_rows_is_refused(tmp_path):
    import rhino3dm as r3
    ns = _dome()
    d = ns.Domain(1)
    lo = d.T0 + (d.T1 - d.T0) * 20.2 / 40                     # four new knots strictly between sample rows 20 and 21
    for k in range(4):
        ns.KnotsV.InsertKnot(lo + k * (d.T1 - d.T0) * 0.15 / 40, 1)
    P0 = [ns.PointAt(a, b) for a in np.linspace(ns.Domain(0).T0, ns.Domain(0).T1, 41)
          for b in np.linspace(d.T0, d.T1, 41)]
    j = 3                          # full knots 0,0,0,k1..k4,1,1,1: row 3's support [k1, k3] lies inside that gap
    for i in range(ns.Points.CountU):
        p = ns.Points[i, j]
        ns.Points[i, j] = r3.Point4d(p.X, p.Y, p.Z + 0.5 * p.W, p.W)
    P1 = [ns.PointAt(a, b) for a in np.linspace(ns.Domain(0).T0, ns.Domain(0).T1, 41)
          for b in np.linspace(d.T0, d.T1, 41)]
    assert max(abs(a.Z - b.Z) for a, b in zip(P0, P1)) < 1e-12          # every sample unchanged
    mid = ns.PointAt(0.5 * (ns.Domain(0).T0 + ns.Domain(0).T1), lo + (d.T1 - d.T0) * 0.2 / 40)
    assert dv.patch_closest(np.array([[mid.X, mid.Y, mid.Z]]))[0][0] > 0.05    # yet the surface has moved between them
    name, rec = dv.match_reference(_save(ns, tmp_path / "b.3dm"), "m")
    assert name is None


def test_a_file_with_two_objects_is_refused(tmp_path):
    import rhino3dm as r3
    m = r3.File3dm()
    m.Objects.AddSurface(_dome())
    m.Objects.AddPoint(r3.Point3d(0, 0, 0))
    m.Write(str(tmp_path / "two.3dm"), 8)
    with pytest.raises(dv.RecordError):
        dv.read_nurbs(tmp_path / "two.3dm")


# --- review 4: the reference shift, thin triangles, loader, limits and batching ---------------------------

def test_a_reference_shifted_below_a_nanometre_is_accepted_with_its_shift_in_the_allowance(tmp_path):
    import rhino3dm as r3
    ns = _dome()
    for i in range(3):
        for j in range(3):
            p = ns.Points[i, j]
            ns.Points[i, j] = r3.Point4d(p.X, p.Y, p.Z + 0.9e-9 * p.W, p.W)
    name, rec = dv.match_reference(_save(ns, tmp_path / "s.3dm"), "m")
    assert name == "dome" and rec["control_point_shift_m"] == pytest.approx(0.9e-9, rel=1e-3)
    assert rec["weight_difference"] == 0.0
    assert rec["reference_shift_m"] >= 0.9e-9
    V, F = ring_meridian()
    h = vf.median_edge(V, F)
    f = dv.fit(V, F, h, 0.15, shift_m=rec["reference_shift_m"])
    assert f["allowance_m"] >= 0.9e-9 + 1e-9 * h and f["verdict"] == "pass"
    # the inner corner lies on the analytic patch, yet 0.9 nm from the loaded one: the allowance covers it
    assert dv.patch_closest(dv.patch_point(0.0, 6.0)[None])[0][0] == 0.0
    big = _dome()
    p = big.Points[0, 0]
    big.Points[0, 0] = r3.Point4d(p.X, p.Y, p.Z + 2e-9 * p.W, p.W)
    assert dv.match_reference(_save(big, tmp_path / "b.3dm"), "m")[0] is None        # beyond 1e-9 m: refused


def test_a_thin_triangle_gets_a_true_interval():
    # 10 m long and 2.03e-7 m high; the point is 2.03e-8 m off the triangle's plane above an interior point
    a, b, c = np.array([0.0, 0, 0]), np.array([10.0, 0, 0]), np.array([5.0, 2.03e-7, 0])
    p = np.array([5.0, 1.0e-7, 2.03e-8])
    lo, hi, n_exact = dv.triangle_interval(p[None], a[None], b[None], c[None])
    assert lo[0] <= 2.03e-8 <= hi[0] and hi[0] - lo[0] < 1e-20 + 1e-15 * 2.03e-8
    # a well-shaped triangle keeps the fast path, and its interval holds the true distance
    A, B, C = np.array([0.0, 0, 0]), np.array([1.0, 0, 0]), np.array([0.0, 1, 0])
    P = np.array([[0.2, 0.2, 0.3], [2.0, 2.0, 0.0], [-1.0, 0.5, 1.0]])
    lo, hi, n_exact = dv.triangle_interval(P, np.tile(A, (3, 1)), np.tile(B, (3, 1)), np.tile(C, (3, 1)))
    truth = np.array([0.3, np.hypot(1.5, 1.5), np.hypot(1.0, 1.0)])
    assert n_exact == 0 and (lo <= truth).all() and (truth <= hi).all() and (hi - lo).max() < 1e-13


def test_a_limit_just_inside_the_interval_is_unresolved():
    V, F = ring_meridian()
    h = vf.median_edge(V, F)
    f = dv.fit(V, F, h, 0.15)
    # with the same samples and no refinement, a limit equal to the largest measured distance can neither pass
    # (upper >= it + allowance) nor fail (lower = it - allowance)
    g = dv.fit(V, F, h, f["largest_sample_m"] / h, panel=(16, 16), patch=(128, 0))
    assert g["verdict"] == "unresolved" and g["lower_m"] < g["limit_m"] < g["upper_m"]
    # with refinement allowed, finer samples find a larger distance than the coarse maximum: a definite miss
    assert dv.fit(V, F, h, f["largest_sample_m"] / h, panel=(16, 64), patch=(128, 2))["verdict"] == "fail"


def test_fit_limits_above_a_metre_and_the_time_limit_leave_it_unresolved():
    import time
    V, F = ring_meridian(8, 6)
    h = vf.median_edge(V, F)
    assert dv.fit(V, F, h, 1.01 / h)["verdict"] == "unresolved"
    r = dv.fit(V, F, h, 0.15, deadline=time.perf_counter() - 1.0)
    assert r["verdict"] == "unresolved" and "time limit" in r["reason"]
    assert r["interrupted"] and r["upper_m"] is None and r["lower_m"] is None     # no bound is shown
    # a tiny h still gets the absolute floor
    assert dv.fit(V * 1e-6, F, h * 1e-6, 0.15)["numerical_allowance_m"] >= dv.ALLOW_FLOOR_M


def test_breps_round_trip_and_a_trimmed_face_is_refused(tmp_path):
    import rhino3dm as r3
    b = r3.Brep.CreateFromSurface(_dome())
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    m.Objects.AddBrep(b)
    m.Write(str(tmp_path / "brep.3dm"), 8)
    assert dv.match_reference(tmp_path / "brep.3dm", "m")[0] == "dome"
    f = r3.Brep.CreateFromSurface(_dome())
    f.Flip()                                                    # a reversed face: same surface, other normal
    m = r3.File3dm()
    m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
    m.Objects.AddBrep(f)
    m.Write(str(tmp_path / "flip.3dm"), 8)
    d = dv.read_nurbs(tmp_path / "flip.3dm")
    assert d["counts"] == (3, 3)
    pl = r3.Plane.WorldXY()
    trimmed = r3.Brep.CreateTrimmedPlane(pl, r3.Circle(1.0).ToNurbsCurve())
    m = r3.File3dm()
    m.Objects.AddBrep(trimmed)
    m.Write(str(tmp_path / "trim.3dm"), 8)
    with pytest.raises(dv.RecordError):
        dv.read_nurbs(tmp_path / "trim.3dm")


def _far_quads():
    F = np.array([[0, 1, 2, 3]])
    V = np.array([[0., 0., 0.], [1., -1., 0.], [2., -1., -1.], [1., 0., -1.]])
    z0 = float(2 ** 30 + 1000)
    P = V.copy()
    P[:, 2] = z0 + (1 + np.spacing(z0)) * V[:, 2]          # exactly on one plane in stored values, far from 0
    W = V.copy()
    W[2, 2] += 0.01
    return F, P, W, z0


def test_a_flat_quad_far_from_the_origin_is_not_certified_and_a_warped_one_keeps_its_bound():
    F, P, W, z0 = _far_quads()
    h = vf.median_edge(P, F)
    assert not dv.certificate(P, F, 1e-10 * h, h, 1e-10, 1e-8)["obstructed"]
    assert dv.flatness(P, F, 1e-10)["passed"]
    near = dv.certificate(W, F, 1e-10 * h, h, 1e-10, 1e-8)
    far = dv.certificate(W + [0, 0, z0], F, 1e-10 * h, h, 1e-10, 1e-8)
    assert near["obstructed"] and far["obstructed"]
    assert far["lower_bound_over_h"] == pytest.approx(near["lower_bound_over_h"], rel=1e-5)


def test_small_work_limits_give_the_same_fit(monkeypatch):
    V, F = ring_meridian()
    W, h = bump(V, F)
    ref = dv.fit(W, F, h, 0.4, panel=(16, 64), patch=(16, 3))           # a limit near the bump forces refinement
    monkeypatch.setattr(dv, "POINT_BUDGET", 600)                       # below one triangle's samples at n = 64
    monkeypatch.setattr(dv, "PAIR_BUDGET", 50)                          # a dense candidate query in many pieces
    small = dv.fit(W, F, h, 0.4, panel=(16, 64), patch=(16, 3))
    for k in ("lower_m", "upper_m", "largest_sample_m", "verdict"):
        assert small[k] == ref[k], k
    assert small["panels_to_patch"]["worst_barycentric"] == ref["panels_to_patch"]["worst_barycentric"]


def test_barycentric_chunks_are_the_same_grid():
    for n, size in ((16, 1000), (64, 100), (64, 7), (1, 1)):
        got = np.concatenate(list(dv.barycentric_chunks(n, size)))
        assert np.array_equal(got, vf.barycentric(n))
        assert max(len(c) for c in dv.barycentric_chunks(n, size)) <= size


def test_no_query_exceeds_its_budget_even_while_refining(monkeypatch):
    V, F = ring_meridian(8, 6)
    W, h = bump(V, F, i=3, j=2, nr=6, height=0.5)
    monkeypatch.setattr(dv, "POINT_BUDGET", 18)
    monkeypatch.setattr(dv, "PAIR_BUDGET", 40)
    sizes = dict(patch=[], panel=[], pairs=[])
    pc, pd, ti = dv.patch_closest, dv.panel_distance, dv.triangle_interval
    monkeypatch.setattr(dv, "patch_closest", lambda P: (sizes["patch"].append(len(np.atleast_2d(P))), pc(P))[1])
    # each query batch (the initial sample grid, (n0 + 1)^2 points, is fixed in size and split into these)
    monkeypatch.setattr(dv, "panel_distance", lambda P, *a: (sizes["panel"].append(len(P)), pd(P, *a))[1])
    monkeypatch.setattr(dv, "triangle_interval", lambda p, *a: (sizes["pairs"].append(len(p)), ti(p, *a))[1])
    f = dv.fit(W, F, h, 0.4, panel=(4, 64), patch=(4, 4))           # a limit near the bump forces refinement
    assert f["panels_to_patch"]["undecided_triangles"] >= 0
    assert max(sizes["patch"]) <= 18 and max(sizes["panel"]) <= 18 and max(sizes["pairs"]) <= 40


def test_a_changed_face_order_is_a_definite_fail_and_a_bad_cap_is_refused():
    V, F = ring_meridian(4, 3)
    G = F.copy()
    G[[0, 1]] = G[[1, 0]]
    r = dv.check(V, G, V, F, dv.Limits(cap_ratio=0.02))
    assert r["verdict"] == "fail" and r["failed"] == ["topology"]
    for bad in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            dv.check(V, F, V, F, dv.Limits(), cap=bad)
