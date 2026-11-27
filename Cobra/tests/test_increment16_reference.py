"""Increment 16, part 2: rational NURBS in NurbsReference (non-held-out surfaces only)."""
import numpy as np
import pytest

r3 = pytest.importorskip("rhino3dm")

from facade_copilot.explore.reference import NurbsReference


def _revolve(points, knots, path, sweep=np.pi / 2):
    crv = r3.NurbsCurve(3, False, min(len(points), 3), len(points))     # order 2 for a line, 3 for a parabola
    for i, (x, z) in enumerate(points):
        crv.Points[i] = r3.Point4d(x, 0, z, 1)
    for i, k in enumerate(knots):
        crv.Knots[i] = k
    ns = r3.RevSurface.Create(crv, r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), 0.0, sweep).ToNurbsSurface()
    f = r3.File3dm()
    f.Objects.AddSurface(ns)
    assert f.Write(str(path), 8)
    return ns


def test_a_rational_cylinder_is_exact_and_its_derivatives_match(tmp_path):
    ns = _revolve([(3, 0), (3, 2)], [0, 1], tmp_path / "cyl.3dm")
    assert ns.IsRational
    ref = NurbsReference.from_3dm(tmp_path / "cyl.3dm")
    assert ref.W is not None
    U, V = np.meshgrid(np.linspace(*ref.domain[0], 9), np.linspace(*ref.domain[1], 5), indexing="ij")
    u, v = U.ravel(), V.ravel()
    P = ref(u, v)
    assert np.abs(np.hypot(P[:, 0], P[:, 1]) - 3).max() < 1e-14
    G = np.array([[ns.PointAt(a, b).X, ns.PointAt(a, b).Y, ns.PointAt(a, b).Z] for a, b in zip(u, v)])
    assert np.abs(P - G).max() < 1e-13
    inner = ((u > ref.domain[0][0] + 1e-4) & (u < ref.domain[0][1] - 1e-4)
             & (v > ref.domain[1][0] + 1e-4) & (v < ref.domain[1][1] - 1e-4))   # differences are clipped at the edges
    e = 1e-6
    for du, dv, lower in ((1, 0, (0, 0)), (0, 1, (0, 0)), (2, 0, (1, 0)), (1, 1, (1, 0))):
        d = ref._eval(u, v, du, dv)
        step = (e, 0) if du > lower[0] else (0, e)
        fd = (ref._eval(u + step[0], v + step[1], *lower) - ref._eval(u - step[0], v - step[1], *lower)) / (2 * e)
        assert np.abs(d - fd)[inner].max() < 1e-7, (du, dv)
    fr = ref.frame(u[inner], v[inner])
    assert np.allclose(np.sort(np.abs([fr.k1, fr.k2]), axis=0), [[0] * inner.sum(), [1 / 3] * inner.sum()], atol=1e-9)


def test_a_revolved_parabola_matches_its_formula(tmp_path):
    # z = rho^2 / (2 c) with c = 4 between rho = 1 and 3 (not the held-out surface)
    c, r1, r2 = 4.0, 1.0, 3.0
    pts = [(r1, r1 * r1 / (2 * c)), ((r1 + r2) / 2, r1 * r1 / (2 * c) + (r1 / c) * (r2 - r1) / 2), (r2, r2 * r2 / (2 * c))]
    _revolve(pts, [0, 0, 1, 1], tmp_path / "par.3dm", sweep=np.pi / 3)
    ref = NurbsReference.from_3dm(tmp_path / "par.3dm")
    U, V = np.meshgrid(np.linspace(*ref.domain[0], 11), np.linspace(*ref.domain[1], 11), indexing="ij")
    P = ref(U.ravel(), V.ravel())
    rho = np.hypot(P[:, 0], P[:, 1])
    assert np.abs(P[:, 2] - rho * rho / (2 * c)).max() < 1e-13
    T, N = ref.project(P + 0.01 * np.array([0.3, -0.2, 1.0]))
    assert np.abs(T[:, 2] - np.hypot(T[:, 0], T[:, 1]) ** 2 / (2 * c)).max() < 1e-12


def test_a_non_rational_surface_reads_and_evaluates_as_before(tmp_path):
    ns = r3.NurbsSurface.Create(3, False, 3, 3, 3, 3)
    rng = np.random.default_rng(4)
    for i in range(3):
        for j in range(3):
            ns.Points[i, j] = r3.Point4d(i, j, float(rng.normal()), 1)
    for axis, kn in ((ns.KnotsU, [0, 0, 1, 1]), (ns.KnotsV, [0, 0, 1, 1])):
        for i, k in enumerate(kn):
            axis[i] = k
    f = r3.File3dm()
    f.Objects.AddSurface(ns)
    f.Write(str(tmp_path / "plain.3dm"), 8)
    ref = NurbsReference.from_3dm(tmp_path / "plain.3dm")
    assert ref.W is None
    U, V = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 6), indexing="ij")
    P = ref(U.ravel(), V.ravel())
    G = np.array([[ns.PointAt(a, b).X, ns.PointAt(a, b).Y, ns.PointAt(a, b).Z] for a, b in zip(U.ravel(), V.ravel())])
    assert np.abs(P - G).max() < 1e-13


# --- one-sided basis, closed surfaces, kinks and the checked local projection (non-held-out surfaces) ---------

from scipy.interpolate import BSpline  # noqa: E402

from facade_copilot.explore.reference import ProjectionError, cox_de_boor  # noqa: E402


def _torus(path):
    c = r3.Circle(2.0)
    c.Plane = r3.Plane(r3.Point3d(6, 0, 0), r3.Vector3d(1, 0, 0), r3.Vector3d(0, 0, 1))
    ns = r3.RevSurface.Create(c.ToNurbsCurve(), r3.Line(r3.Point3d(0, 0, 0), r3.Point3d(0, 0, 1)), 0, 2 * np.pi).ToNurbsSurface()
    f = r3.File3dm()
    f.Objects.AddSurface(ns)
    assert f.Write(str(path), 8)
    return NurbsReference.from_3dm(path)


def _torus_points(n, seed, offset=0.3, angles=None):
    rng = np.random.default_rng(seed)
    a = rng.uniform(0, 2 * np.pi, n) if angles is None else angles
    b, off = rng.uniform(0, 2 * np.pi, n), rng.uniform(-offset, offset, n)
    rho = 6 + (2 + off) * np.cos(b)
    return np.stack([rho * np.cos(a), rho * np.sin(a), (2 + off) * np.sin(b)], 1), np.abs(off)


def test_cox_de_boor_agrees_with_scipy_on_simple_knots():
    t = np.r_[[0.0] * 4, 0.2, 0.5, 0.7, [1.0] * 4]
    x = np.linspace(0, 1, 101)
    for nu in (0, 1, 2):
        b = BSpline(t, np.eye(len(t) - 4), 3, extrapolate=False)
        ref = np.nan_to_num((b.derivative(nu) if nu else b)(x))
        assert np.abs(cox_de_boor(t, 3, x, nu) - ref).max() < 1e-12
    assert np.abs(cox_de_boor(t, 3, x).sum(1) - 1).max() < 1e-15


def test_a_rhino_torus_evaluates_at_its_doubled_knots(tmp_path):
    S = _torus(tmp_path / "t.3dm")
    assert S.closed_directions() == (True, True) and S.parametric_kinks() == []
    # evaluation works; projection onto it is not supported in this increment (seams, doubled inner knots)
    assert len(S.unsupported()) == 4
    with pytest.raises(ProjectionError):
        S.closest_points(np.array([[8.1, 0.0, 0.0]]))
    (u0, u1), (v0, v1) = S.domain
    U, V = np.meshgrid(np.linspace(u0, u1, 37), np.linspace(v0, v1, 37), indexing="ij")
    fr = S.frame(U.ravel(), V.ravel())                    # SciPy refused these second derivatives
    rho = np.hypot(fr.P[:, 0], fr.P[:, 1])
    cphi = (rho - 6) / 2
    got = np.sort(np.abs(np.stack([fr.k1, fr.k2], 1)), 1)
    want = np.sort(np.abs(np.stack([np.full_like(cphi, 0.5), cphi / (6 + 2 * cphi)], 1)), 1)
    assert np.abs(got - want).max() < 1e-12
    k, vv, e = u0 + (u1 - u0) / 4, v0 + 0.3 * (v1 - v0), 1e-4          # one-sided at a doubled knot
    fd = (S(k + 2 * e, vv) - 2 * S(k + e, vv) + S(k, vv)) / e ** 2
    assert np.abs(S._eval(k, vv, 2, 0) - fd).max() < 1e-2


def test_a_knot_where_curvature_jumps_needs_a_minimum_on_both_sides():
    # degree 2, C1 across the simple knot u = 1: flat to the left, curving up (radius 0.5) to the right
    xs, zs = [0.0, 1.0, 2.0, 3.0], [0.0, 0.0, 0.0, 1.0]
    C = np.array([[[x, y, z] for y in (0.0, 1.0)] for x, z in zip(xs, zs)])
    S = NurbsReference(C, [0, 0, 0, 1, 2, 2, 2], [0, 0, 1, 1], 2, 1)
    assert S.unsupported() == []
    P0 = S(np.array([1.0]), np.array([0.5]))[0]
    uu = np.linspace(0, 2, 200001)
    for h, at_knot in ((0.25, True), (1.0, False)):
        X = (P0 + np.array([0.0, 0.0, h]))[None]
        assert bool(S._qualifies(X, np.array([[1.0, 0.5]]))[0][0]) is at_knot
        brute = np.linalg.norm(S(uu, np.full_like(uu, 0.5)) - X, axis=1).min()
        assert S.closest_points(X)["distance"][0] == pytest.approx(brute, abs=1e-9)


def test_edges_corners_and_competing_minima_on_an_open_patch(tmp_path):
    c, r1, r2 = 4.0, 1.0, 3.0
    pts = [(r1, r1 * r1 / (2 * c)), ((r1 + r2) / 2, r1 * r1 / (2 * c) + (r1 / c) * (r2 - r1) / 2), (r2, r2 * r2 / (2 * c))]
    _revolve(pts, [0, 0, 1, 1], tmp_path / "par.3dm", sweep=np.pi / 3)
    S = NurbsReference.from_3dm(tmp_path / "par.3dm")
    assert S.closed_directions() == (False, False)
    rng = np.random.default_rng(5)
    th, rh = rng.uniform(-0.4, np.pi / 3 + 0.4, 1500), rng.uniform(0.3, 3.8, 1500)
    X = np.stack([rh * np.cos(th), rh * np.sin(th), rh * rh / (2 * c)], 1) + rng.normal(size=(1500, 3)) * 0.3
    got = S.closest_points(X)["distance"]
    tt, rr = np.meshgrid(np.linspace(0, np.pi / 3, 1200), np.linspace(r1, r2, 1200), indexing="ij")
    from scipy.spatial import cKDTree
    brute, _ = cKDTree(np.stack([rr * np.cos(tt), rr * np.sin(tt), rr * rr / (2 * c)], -1).reshape(-1, 3)).query(X)
    assert (got <= brute + 1e-12).all() and (brute - got).max() < 1e-3


def test_a_cylinder_axis_point_and_a_cone_apex_are_refused(tmp_path):
    _revolve([(3, 0), (3, 2)], [0, 1], tmp_path / "cyl.3dm", sweep=np.pi / 2)   # a quarter cylinder: no inner knots
    S = NurbsReference.from_3dm(tmp_path / "cyl.3dm")
    assert S.unsupported() == []
    with pytest.raises(ProjectionError):                 # on the axis every arc point is equally near
        S.closest_points(np.array([[0.0, 0.0, 1.0]]))
    near = S.closest_points(np.array([[0.0, 0.5, 1.0]]))  # just off the axis: the nearer end of the arc wins
    assert near["distance"][0] == pytest.approx(2.5, abs=1e-12)
    _revolve([(3, 0), (3, 2)], [0, 1], tmp_path / "half.3dm", sweep=np.pi)       # Rhino's half circle doubles a knot
    assert NurbsReference.from_3dm(tmp_path / "half.3dm").unsupported()
    _revolve([(0, 2), (3, 0)], [0, 1], tmp_path / "cone.3dm", sweep=np.pi / 2)
    C = NurbsReference.from_3dm(tmp_path / "cone.3dm")
    with pytest.raises(ProjectionError):                 # the apex: one tangent has zero length
        C.closest_points(np.array([[-0.5, -0.5, 3.0]]))


def test_a_kink_off_the_old_sample_lines_is_found(tmp_path):
    # degree 2 across u with a doubled knot at u = 1; degree 1 in v with three columns. The u-derivative jumps
    # only where column 2 contributes (v in (0.5, 1]).
    ns = r3.NurbsSurface.Create(3, False, 3, 2, 5, 3)
    smooth = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)]
    kinked = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    for j, prof in enumerate((smooth, smooth, kinked)):
        for i, (x, z) in enumerate(prof):
            ns.Points[i, j] = r3.Point4d(x, 1.5 * j, z, 1)
    for i, kv in enumerate((0, 0, 1, 1, 2, 2)):
        ns.KnotsU[i] = kv
    for i, kv in enumerate((0, 0.5, 1)):
        ns.KnotsV[i] = kv
    f = r3.File3dm()
    f.Objects.AddSurface(ns)
    f.Write(str(tmp_path / "k.3dm"), 8)
    S = NurbsReference.from_3dm(tmp_path / "k.3dm")
    kinks = S.parametric_kinks()
    assert ("u", 1.0) in kinks          # (and ("v", 0.5): the piecewise-linear v direction also bends at column 2)
    with pytest.raises(ProjectionError):                 # refused: an inner knot repeated degree times
        S.closest_points(np.array([[1.0, 1.0, 0.5]]))


def test_a_rational_degree_one_direction_and_a_reversed_surface(tmp_path):
    # weights that vary along the degree-1 direction make its pure second derivative non-zero
    C = np.array([[[0, 0, 0], [0, 1, 0]], [[1, 0, 0], [1, 1, 1]]], float)
    W = np.array([[1.0, 3.0], [1.0, 0.5]])
    S = NurbsReference(C, [0, 0, 1, 1], [0, 0, 1, 1], 1, 1, weights=W)
    u, v, e = np.array([0.4]), np.array([0.5]), 1e-5
    fd = (S(u, v + e) - 2 * S(u, v) + S(u, v - e)) / e ** 2
    assert np.abs(S._eval(u, v, 0, 2)).max() > 0.1 and np.abs(S._eval(u, v, 0, 2) - fd).max() < 1e-4
    # reversing u: the same closest points, opposite normals
    c, r1, r2 = 4.0, 1.0, 3.0
    pts = [(r1, r1 * r1 / (2 * c)), ((r1 + r2) / 2, r1 * r1 / (2 * c) + (r1 / c) * (r2 - r1) / 2), (r2, r2 * r2 / (2 * c))]
    _revolve(pts, [0, 0, 1, 1], tmp_path / "par.3dm", sweep=np.pi / 3)
    A = NurbsReference.from_3dm(tmp_path / "par.3dm")
    t = A.tu
    B = NurbsReference(A.C[::-1], (t[0] + t[-1] - t)[::-1], A.tv, A.ku, A.kv, weights=A.W[::-1])
    X = np.array([[1.5, 0.7, 0.9], [2.2, 0.3, 0.2]])
    a, b = A.closest_points(X), B.closest_points(X)
    assert np.abs(a["points"] - b["points"]).max() < 1e-12 and np.abs(a["normals"] + b["normals"]).max() < 1e-12
