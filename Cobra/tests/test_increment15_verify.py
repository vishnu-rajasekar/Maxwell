"""Known-answer tests of the Increment 15 independent verifier (scripts/increment15_verify.py)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import increment15_verify as vf  # noqa: E402


def aligned_torus(m=64, n=16):
    u, v = np.meshgrid(np.arange(m) * 2 * np.pi / m, np.arange(n) * 2 * np.pi / n, indexing="ij")
    V = vf.torus_point(u.ravel(), v.ravel())
    ids = np.arange(m * n).reshape(m, n)
    nx = np.roll(ids, -1, axis=0)
    F = np.stack((ids, nx, np.roll(nx, -1, axis=1), np.roll(ids, -1, axis=1)), axis=-1).reshape(-1, 4)
    return V, F


def test_verifier_imports_no_cobra_code():
    src = Path(vf.__file__).read_text()
    assert "facade_copilot" not in src.replace("never facade_copilot", "")
    assert not [m for m in sys.modules if m.startswith("facade_copilot") and m in vf.__dict__]


def test_flat_quad_has_zero_flatness_and_no_obstruction():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    F = np.array([[0, 1, 2, 3]])
    assert vf.flatness(V, F)["normalized_max"] < 1e-16
    c = vf.certificate(V, F, cap=1e-6, h=1.0)
    assert not c["obstructed"] and c["lower_bound_m"] < 1e-16


def test_twisted_quad_lower_bound_is_the_analytic_rms():
    z = 0.05
    V = np.array([[1, 0, z], [0, 1, -z], [-1, 0, z], [0, -1, -z]], float)
    F = np.array([[0, 1, 2, 3]])
    c = vf.certificate(V, F, cap=0.0, h=1.0)
    assert c["lower_bound_m"] == pytest.approx(z, rel=1e-12)
    # the flatness measure: every corner is z from the best plane z = 0; larger diagonal 2
    assert vf.flatness(V, F)["normalized_max"] == pytest.approx(z / 2, rel=1e-12)


def test_certificate_guard_and_tolerance_term():
    z = 0.05
    V = np.array([[1, 0, z], [0, 1, -z], [-1, 0, z], [0, -1, -z]], float)
    F = np.array([[0, 1, 2, 3]])
    h = 1.0
    D0 = 2.0
    # largest cap the strict inequality still rules out: z = d + eps (D0 + 2d) + guard
    d_star = (z - vf.EPS_FLAT * D0 - vf.CERT_GUARD_RATIO * h) / (1 + 2 * vf.EPS_FLAT)
    assert vf.certificate(V, F, cap=d_star * (1 - 1e-6), h=h)["obstructed"]
    assert not vf.certificate(V, F, cap=d_star * (1 + 1e-6), h=h)["obstructed"]
    # a cap just under z but inside the guard is not a proof
    assert not vf.certificate(V, F, cap=z - 0.5 * vf.CERT_GUARD_RATIO, h=h)["obstructed"]


def _brute_triangle_distance(p, a, b, c, n=400):
    w = vf.barycentric(n)
    pts = w[:, :1] * a + w[:, 1:2] * b + w[:, 2:] * c
    return np.linalg.norm(pts - p, axis=1).min()


def test_point_triangle_distance_against_brute_force():
    rng = np.random.default_rng(5)
    for _ in range(40):
        a, b, c = rng.normal(size=(3, 3))
        p = rng.normal(size=3) * 2
        exact = vf.point_triangle_distance(p[None], a[None], b[None], c[None])[0]
        brute = _brute_triangle_distance(p, a, b, c)
        assert exact <= brute + 1e-12
        assert brute - exact < 0.02 * max(np.linalg.norm(b - a), np.linalg.norm(c - a), 1.0)


def test_point_triangle_distance_exact_regions():
    a, b, c = np.array([0., 0, 0]), np.array([1., 0, 0]), np.array([0., 1, 0])
    P = np.array([[0.2, 0.2, 0.7], [-1, -1, 0], [2, 0, 0], [0.5, -1, 0], [1, 1, 0]])
    want = [0.7, np.sqrt(2), 1.0, 1.0, np.sqrt(0.5)]
    got = vf.point_triangle_distance(P, *(np.repeat(x[None], len(P), 0) for x in (a, b, c)))
    assert np.allclose(got, want, atol=1e-15)


def test_segment_distance_against_brute_force():
    rng = np.random.default_rng(9)
    t = np.linspace(0, 1, 801)
    for _ in range(40):
        p1, q1, p2, q2 = rng.normal(size=(4, 3))
        exact = vf.segment_segment_distance(p1[None], q1[None], p2[None], q2[None])[0]
        A = p1 + t[:, None] * (q1 - p1)
        B = p2 + t[:, None] * (q2 - p2)
        brute = np.linalg.norm(A[:, None] - B[None], axis=2).min()
        assert exact <= brute + 1e-12 and brute - exact < 1e-2


def _two_separate_quads(offset):
    A = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    B = A + offset
    return np.vstack((A, B)), np.array([[0, 1, 2, 3], [4, 5, 6, 7]])


def test_contacts_detect_a_crossing_a_near_touch_and_pass_a_clear_gap():
    h = 1.0
    # B turned upright and pushed through A's middle: a transverse crossing
    A = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    B = np.array([[0.5, -0.5, -0.5], [0.5, 1.5, -0.5], [0.5, 1.5, 0.5], [0.5, -0.5, 0.5]], float)
    V, F = np.vstack((A, B)), np.array([[0, 1, 2, 3], [4, 5, 6, 7]])
    assert not vf.contacts(V, F, h)["passed"]
    # parallel copy at half the contact tolerance: a near touch
    V, F = _two_separate_quads([0, 0, 0.5 * vf.CONTACT_TOL_RATIO * h])
    assert not vf.contacts(V, F, h)["passed"]
    # parallel copy well clear
    V, F = _two_separate_quads([0, 0, 1e-3])
    r = vf.contacts(V, F, h)
    assert r["passed"] and r["nearest_nonadjacent_over_h"] == pytest.approx(1e-3)


def test_contacts_ignore_faces_that_share_a_vertex():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [2, 0, 0], [2, 1, 0]], float)
    F = np.array([[0, 1, 2, 3], [1, 4, 5, 2]])
    assert vf.contacts(V, F, 1.0)["passed"]


def test_torus_distance_is_exact():
    rng = np.random.default_rng(3)
    u, v = rng.uniform(0, 2 * np.pi, (2, 50))
    P = vf.torus_point(u, v)
    assert np.abs(vf.torus_distance(P)).max() < 1e-14
    s = rng.uniform(-0.5, 0.5, 50)
    assert np.allclose(vf.torus_distance(P + s[:, None] * vf.outward(P)), np.abs(s), atol=1e-14)


def test_aligned_grid_is_a_closed_flat_valid_mesh_within_the_analytic_fit_bound():
    V, F = aligned_torus()
    h = vf.median_edge(V, F)
    rec = vf.check(V, F, V, F, cap=0.02 * h, h=h)
    assert rec["passed"], rec.get("failed")
    assert rec["topology"]["euler"] == 0 and rec["topology"]["faces"] == 1024
    assert rec["flatness"]["normalized_max"] < 1e-14
    # the spec's continuous bound on this grid's departure from the torus
    assert rec["fit"]["max_m"] <= 0.0482
    assert rec["movement"]["max_m"] == 0.0


def test_open_mesh_and_changed_faces_fail_topology():
    V, F = aligned_torus(8, 6)
    assert not vf.topology(F[:-1])["passed"]
    G = F.copy()
    G[0] = G[0][::-1]
    assert not vf.topology(G, F)["passed"]


def test_flipped_face_is_reported():
    V, F = aligned_torus(16, 8)
    G = F.copy()
    G[[3, 10]] = G[[3, 10]][:, ::-1]
    assert vf.orientation(V, G)["flipped_faces"] == [3, 10]


def test_movement_cap_is_checked_on_every_vertex():
    V, F = aligned_torus(16, 8)
    W = V.copy()
    W[7] += [0, 0, 0.3]
    m = vf.movement(W, V, 0.29)
    assert not m["passed"] and m["vertex"] == 7 and m["over_cap"] == [7]
    assert vf.movement(W, V, 0.3 + 1e-12)["passed"]     # 0.3 added to a coordinate is 0.3 to rounding


def test_family_windings_of_the_aligned_grid():
    V, F = aligned_torus(64, 16)
    d = vf.describe(V, F)
    assert d["family_1"]["closed_lines"] == 16 and d["family_1"]["windings_u_v"] == [[1, 0]]
    assert d["family_2"]["closed_lines"] == 64 and d["family_2"]["windings_u_v"] == [[0, 1]]
    assert abs(d["family_1"]["angle_to_parallel_deg"]["max"]) < 1e-9
    assert d["family_2"]["angle_to_parallel_deg"]["min"] == pytest.approx(90.0, abs=1e-9)


# --- review A repairs ------------------------------------------------------------------------------

def test_an_edge_piercing_a_face_that_shares_only_a_corner_is_caught():
    A = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0]], float)
    # B shares corner 0 with A, lies in the plane x = y and its edge (1,1,-1)-(1,1,1) passes through A at (1,1,0)
    B = np.array([[1, 1, -1], [1, 1, 1], [0, 0, 1]], float)
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [0, 4, 5, 6]])
    assert vf.flatness(V, F)["normalized_max"] < 1e-15
    r = vf.contacts(V, F, 1.0)
    assert not r["passed"] and r["face_pairs"] == [[0, 1]]


def test_neighbours_folded_through_each_other_across_a_shared_edge_are_caught():
    # two unit squares sharing edge 1-2; the second folded past the first so its far edge cuts through it
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.3, -0.2, 0.4], [0.3, 1.2, -0.4]], float)
    F = np.array([[0, 1, 2, 3], [1, 4, 5, 2]])
    assert not vf.contacts(V, F, 1.0)["passed"]


def cube(n=3):
    pts, faces, index = [], [], {}

    def vid(p):
        key = tuple(np.round(p, 9))
        if key not in index:
            index[key] = len(pts)
            pts.append(p)
        return index[key]

    for axis in range(3):
        for side in (0.0, float(n)):
            a, b = [k for k in range(3) if k != axis]
            for i in range(n):
                for j in range(n):
                    quad = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = np.zeros(3)
                        p[axis], p[a], p[b] = side, i + di, j + dj
                        quad.append(vid(p))
                    P = np.array([pts[q] for q in quad])
                    nrm = np.cross(P[1] - P[0], P[3] - P[0])
                    if np.dot(nrm, P.mean(0) - n / 2) < 0:
                        quad = quad[::-1]
                    faces.append(quad)
    return np.array(pts, float), np.array(faces)


def test_a_pinched_closed_mesh_with_euler_zero_fails_topology():
    V, F = cube()
    assert vf.topology(F)["euler"] == 2 and vf.pinched_vertices(F) == []

    def interior(axis, side):
        return [i for i, p in enumerate(V) if p[axis] == side and all(0 < p[k] < 3 for k in range(3) if k != axis)][0]

    G = F.copy()
    for keep, drop in ((interior(0, 3.0), interior(0, 0.0)), (interior(1, 3.0), interior(1, 0.0))):
        G[G == drop] = keep
    t = vf.topology(G)
    assert t["euler"] == 0 and t["boundary_edges"] == 0 and t["nonmanifold_edges"] == 0 and t["pieces"] == 1
    assert len(t["pinched_vertices"]) == 2 and not t["passed"]


def test_fit_sampling_against_a_plane_both_ways(monkeypatch):
    # replace the torus with the plane z = 0, sampled on [0, 1)^2, to check the sampling and closest points
    monkeypatch.setattr(vf, "torus_distance", lambda P: np.abs(np.asarray(P)[..., 2]))
    monkeypatch.setattr(vf, "torus_point", lambda u, v: np.stack((np.asarray(u) / (2 * np.pi), np.asarray(v) / (2 * np.pi),
                                                                  np.zeros(np.shape(u))), axis=-1))
    flat = np.array([[-0.5, -0.5, 0.3], [1.5, -0.5, 0.3], [1.5, 1.5, 0.3], [-0.5, 1.5, 0.3]])
    F = np.array([[0, 1, 2, 3]])
    for n in vf.SUBDIVISIONS:
        assert vf.fit_panels_to_torus(flat, F, n)[0] == pytest.approx(0.3, abs=1e-15)
    for nu, nv in vf.TORUS_GRIDS:
        assert vf.fit_torus_to_panels(flat, F, nu, nv)[0] == pytest.approx(0.3, abs=1e-15)
    tilted = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0.5], [0, 1, 0.5]], float)
    assert vf.fit_panels_to_torus(tilted, F, 8)[0] == pytest.approx(0.5, abs=1e-15)


def test_crossing_angle_uses_every_corner():
    # a sheared lattice (not a benchmark layout): the families cross at 63-76 degrees everywhere, while
    # half of the corners are obtuse; measured at every corner, the crossing must stay acute
    import increment15_fixtures as fx
    V, F, _ = fx.sweep_layout(((64, 0), (-16, 16)))
    d = vf.describe(V, F)
    assert d["corner_angle_deg"]["max"] > 100
    assert 60 < d["crossing_angle_deg"]["min"] and d["crossing_angle_deg"]["max"] < 80


# --- review A2 repairs -----------------------------------------------------------------------------

def test_coplanar_neighbours_sharing_one_corner_that_overlap_are_caught():
    # both outward-facing convex quads lie in the plane x = 8 and share only (8, 0, 0); B reaches into A
    A = np.array([[8, 0, 0], [8, 1, 0], [8, 1, 1], [8, 0, 1]], float)
    B = np.array([[8, 0.5, 0.2], [8, 0.6, 0.8], [8, -0.5, 0.6]], float)
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [0, 4, 5, 6]])
    assert vf.orientation(V, F)["passed"] and vf.shape(V, F, 0.5)["passed"]
    assert vf.contacts(V, F, 1.0)["face_pairs"] == [[0, 1]]


def test_faces_sharing_two_opposite_corners_are_caught():
    # B shares A's corners 0 and 2 (A's diagonal), so the two faces meet along that diagonal
    A = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    B = np.array([[0.5, 0.5, 1.0], [0.5, 0.5, -1.0]], float)
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [0, 4, 2, 5]])
    assert vf.contacts(V, F, 1.0)["face_pairs"] == [[0, 1]]


def test_valid_neighbours_on_a_torus_grid_are_not_flagged():
    for m, n in ((16, 8), (64, 16)):
        V, F = aligned_torus(m, n)
        r = vf.contacts(V, F, vf.median_edge(V, F))
        assert r["passed"] and r["neighbour_pairs_checked"] > 0


# --- review A3 repairs -----------------------------------------------------------------------------

def test_neighbours_whose_edges_run_almost_together_far_from_the_shared_corner_are_caught():
    # coplanar, outward, convex; they share only (8, 0, 0); B's edge from that corner leaves A's edge at a
    # slope of 1.2e-9, so half a metre along the edges are 6e-10 m apart (h = 1 m, tolerance 1e-9 m)
    A = np.array([[8, 0, 0], [8, 1, 0], [8, 1, 1], [8, 0, 1]], float)
    B = np.array([[8, 0, -1], [8, 1, -1], [8, 1, -1.2e-9]], float)
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [0, 4, 5, 6]])
    assert vf.orientation(V, F)["passed"] and vf.shape(V, F, 1.0)["passed"]
    assert vf.contacts(V, F, 1.0)["face_pairs"] == [[0, 1]]
    # the same pair opened to a clear angle is fine
    V[6] = [8, 1, -0.5]
    assert vf.contacts(V, F, 1.0)["passed"]


def test_edges_meeting_at_a_shared_corner_at_a_small_but_clear_angle_are_not_contact():
    # 1 degree between the two edges leaving the shared corner: they part at once
    a = np.radians(1.0)
    A = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    B = np.array([[np.cos(a), -np.sin(a), 0], [0.5, -1, 0], [0, -1, 0]], float)
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [0, 6, 5, 4]])
    assert vf.contacts(V, F, 1.0)["passed"]


# --- review A4 repair ------------------------------------------------------------------------------

def nearly_parallel_pair(gap=5e-10):
    """Two flat parallelogram faces with no shared corner. Their facing edges are 1 m long and nearly
    parallel; they come closest, `gap`, at their midpoints, and nowhere else is near (each face lies on its
    own side of y = 0)."""
    A = np.array([[0, 0, 0], [1, 0, 0], [1, -1, 0], [0, -1, 0]], float)
    e0, e1 = np.array([0, gap, -0.5e-8]), np.array([1, gap, 0.5e-8])     # 1e-8 rad: crosses z = 0 at the midpoint
    B = np.array([e0, e0 + [0, 1, 0], e1 + [0, 1, 0], e1])
    return np.vstack((A, B)), np.array([[0, 1, 2, 3], [4, 5, 6, 7]])


def test_nearly_parallel_edges_keep_their_distance():
    V, F = nearly_parallel_pair()
    d = vf.segment_segment_distance(V[[0]], V[[1]], V[[4]], V[[7]])[0]
    assert d == pytest.approx(5e-10, rel=1e-6)
    # brute force along both edges agrees
    t = np.linspace(0, 1, 20001)
    a = V[0] + t[:, None] * (V[1] - V[0])
    b = V[4] + t[:, None] * (V[7] - V[4])
    assert np.linalg.norm(a - b, axis=1).min() == pytest.approx(5e-10, rel=1e-3)


def test_faces_whose_nearly_parallel_edges_pass_within_the_tolerance_are_caught():
    V, F = nearly_parallel_pair(5e-10)
    assert vf.contacts(V, F, 1.0)["face_pairs"] == [[0, 1]]
    V, F = nearly_parallel_pair(5e-9)
    r = vf.contacts(V, F, 1.0)
    assert r["passed"] and r["nearest_nonadjacent_over_h"] == pytest.approx(5e-9, rel=1e-6)


def test_segment_distance_on_exactly_parallel_and_degenerate_segments():
    P = lambda *a: np.array([a], float)
    assert vf.segment_segment_distance(P(0, 0, 0), P(1, 0, 0), P(0.5, 1, 0), P(2, 1, 0))[0] == pytest.approx(1.0)
    assert vf.segment_segment_distance(P(0, 0, 0), P(1, 0, 0), P(2, 0, 0), P(3, 0, 0))[0] == pytest.approx(1.0)
    assert vf.segment_segment_distance(P(0.3, 2, 0), P(0.3, 2, 0), P(0, 0, 0), P(1, 0, 0))[0] == pytest.approx(2.0)


# --- review A5 repair: exact arithmetic when double precision cannot decide ------------------------

def _rotation(seed):
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    return q * np.sign(np.linalg.det(q)), rng.normal(size=3) * 3


@pytest.mark.parametrize("seed", range(6))
def test_rotated_and_moved_nearly_parallel_pairs_follow_their_exact_gap(seed):
    Rm, shift = _rotation(seed)
    for gap in (5e-10, 5e-9):
        V, F = nearly_parallel_pair(gap)
        V = V @ Rm.T + shift
        exact_sq = vf.exact_segment_segment_sq(*(vf._Q(V[i]) for i in (0, 1, 4, 7)))
        touching = exact_sq <= vf.Fraction(vf.CONTACT_TOL_RATIO) ** 2
        r = vf.contacts(V, F, 1.0)
        assert (r["face_pairs"] == [[0, 1]]) == touching, (seed, gap, float(exact_sq) ** 0.5)
        assert touching == (gap < 1e-9)


def test_exact_primitives_agree_with_double_precision_on_general_cases():
    rng = np.random.default_rng(17)
    for _ in range(60):
        P = rng.normal(size=(7, 3))
        d = vf.segment_segment_distance(P[[0]], P[[1]], P[[2]], P[[3]])[0]
        assert float(vf.exact_segment_segment_sq(*(vf._Q(P[i]) for i in range(4)))) ** 0.5 == pytest.approx(d, rel=1e-9)
        d = vf.point_triangle_distance(P[[0]], P[[4]], P[[5]], P[[6]])[0]
        assert float(vf.exact_point_triangle_sq(*(vf._Q(P[i]) for i in (0, 4, 5, 6)))) ** 0.5 == pytest.approx(d, rel=1e-9)
        hit = vf.segment_hits_triangle(P[[0]], P[[1]], P[[4]], P[[5]], P[[6]])[0]
        assert (vf.exact_segment_crossing(*(vf._Q(P[i]) for i in (0, 1, 4, 5, 6))) is not None) == hit


def test_a_face_crossing_another_at_a_very_shallow_angle_is_caught():
    # B lies in the plane z = 1e-8 (x - 0.5) over A's middle: it crosses A along x = 0.5, at an angle no
    # double-precision crossing test can trust, and none of its corners or edges comes within the tolerance
    A = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    xs = np.array([0.2, 0.8, 0.8, 0.2])
    ys = np.array([0.2, 0.2, 0.8, 0.8])
    B = np.column_stack((xs, ys, 1e-8 * (xs - 0.5)))
    V = np.vstack((A, B))
    F = np.array([[0, 1, 2, 3], [4, 5, 6, 7]])
    r = vf.contacts(V, F, 1.0)
    assert r["face_pairs"] == [[0, 1]] and r["exact_rechecks"] > 0


# --- review A6 repair: the trim is an exact fraction, rechecked from the original corners ------------

def _shared_corner_pair(gap):
    """Two coplanar faces sharing only the origin. A's edge runs along +x, B's leaves at a small angle t. The
    trimmed edges start TRIM_FRACTION along each 1 m edge, and their closest points are those two starts:
    TRIM_FRACTION * 2 sin(t / 2) = `gap` apart."""
    t = 2 * np.arcsin(gap / (2 * vf.TRIM_FRACTION))
    Rz = np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])
    A = np.array([[0, 0, 0], [0, -1, 0], [1, -1, 0], [1, 0, 0]], float)
    B = np.array([[1, 0, 0], [1, 1, 0], [0, 1, 0]], float) @ Rz.T
    return np.vstack((A, B)), np.array([[0, 1, 2, 3], [0, 4, 5, 6]])


def test_trimmed_edges_either_side_of_the_tolerance_follow_the_exact_trim():
    verdicts = []
    for gap in (0.99999995e-9, 1.00000005e-9):
        V, F = _shared_corner_pair(gap)
        exact = vf._exact_trimmed_within(V[0], V[3], vf.TRIM_FRACTION, 1.0, V[0], V[4], vf.TRIM_FRACTION, 1.0,
                                         vf.Fraction(vf.CONTACT_TOL_RATIO) ** 2)
        r = vf.contacts(V, F, 1.0)
        assert (r["face_pairs"] == [[0, 1]]) == exact, gap
        verdicts.append(exact)
    assert verdicts == [True, False]
