"""The rules around the field-to-mesh pipeline (Increment 12, P5a), without the C++ drivers."""
import numpy as np
import pytest

from facade_copilot import field_mesh as fm
from facade_copilot import test_surfaces as ts


class Plane(ts.Graph):
    id, name, character = "P", "flat plane", "flat"
    domain = (0.0, 6.0, 0.0, 6.0)
    h = staticmethod(lambda x, y: np.zeros_like(x))
    hx = staticmethod(lambda x, y: np.zeros_like(x))
    hy = staticmethod(lambda x, y: np.zeros_like(x))
    hxx = staticmethod(lambda x, y: np.zeros_like(x))
    hxy = staticmethod(lambda x, y: np.zeros_like(x))
    hyy = staticmethod(lambda x, y: np.zeros_like(x))


PLANE = Plane()
TRI = fm.triangulation(PLANE)


# --- step 1 ---------------------------------------------------------------------------------------

def test_counts_follow_the_mean_line_length():
    assert fm.grid_counts(PLANE) == (11, 11)                # 6 m / 0.6 m + 1
    s = ts.SURFACES["T1"]
    Lu = np.mean([fm.line_length(s, v, "u") for v in (-9.0, 0.0, 9.0)])
    assert fm.grid_counts(s)[0] == int(np.ceil(Lu / 0.6)) + 1


def test_triangulation_repeats_and_keeps_corners_and_sides():
    again = fm.triangulation(PLANE)
    assert np.array_equal(TRI.UV, again.UV) and np.array_equal(TRI.F, again.F)
    u0, u1, v0, v1 = PLANE.domain
    assert np.array_equal(TRI.UV[TRI.corners], [[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
    assert (TRI.UV[TRI.side == 0, 1] == v0).all() and (TRI.UV[TRI.side == 1, 0] == u1).all()
    assert (TRI.UV[TRI.side == 2, 1] == v1).all() and (TRI.UV[TRI.side == 3, 0] == u0).all()


def test_jitter_is_the_declared_draws_in_the_declared_order():
    nu, nv = TRI.nu, TRI.nv
    du, dv = 6.0 / (nu - 1), 6.0 / (nv - 1)
    rng = np.random.default_rng(17)
    idx = np.arange(nu * nv).reshape(nu, nv)
    for i in range(1, nu - 1):
        for j in range(1, nv - 1):
            d = rng.uniform(-0.25, 0.25, 2)
            assert np.allclose(TRI.UV[idx[i, j]], [i * du + d[0] * du, j * dv + d[1] * dv], atol=1e-14)
    for i in range(1, nu - 1):
        assert TRI.UV[idx[i, 0], 0] == pytest.approx(i * du + rng.uniform(-0.25, 0.25) * du)
    for j in range(1, nv - 1):
        assert TRI.UV[idx[-1, j], 1] == pytest.approx(j * dv + rng.uniform(-0.25, 0.25) * dv)
    for i in range(nu - 2, 0, -1):
        assert TRI.UV[idx[i, -1], 0] == pytest.approx(i * du + rng.uniform(-0.25, 0.25) * du)
    for j in range(nv - 2, 0, -1):
        assert TRI.UV[idx[0, j], 1] == pytest.approx(j * dv + rng.uniform(-0.25, 0.25) * dv)


def test_triangles_face_the_surface_normal_on_every_control():
    for name in ("T1", "T2", "T3", "T4", "T5", "T6"):
        s = ts.SURFACES[name]
        tri = fm.triangulation(s)
        n3 = np.cross(tri.V[tri.F[:, 1]] - tri.V[tri.F[:, 0]], tri.V[tri.F[:, 2]] - tri.V[tri.F[:, 0]])
        cen = tri.UV[tri.F].mean(axis=1)
        assert ((n3 * s.normal(cen[:, 0], cen[:, 1])).sum(axis=1) > 0).all(), name
        assert (tri.V == s.S(tri.UV[:, 0], tri.UV[:, 1])).all(), name


# --- step 2 ---------------------------------------------------------------------------------------

def test_k_field_is_the_parameter_directions():
    s = ts.SURFACES["T1"]
    tri = fm.triangulation(s)
    faces, vecs, w = fm.constraints(s, tri, "K")
    assert len(faces) == 2 * len(tri.F) and (w == 1).all()
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0)
    n = np.cross(tri.V[tri.F[:, 1]] - tri.V[tri.F[:, 0]], tri.V[tri.F[:, 2]] - tri.V[tri.F[:, 0]])
    assert np.abs((vecs[:len(tri.F)] * n).sum(axis=1)).max() < 1e-12    # in the triangle's plane


def test_the_saddle_known_net_is_not_its_curvature_net():
    """Readiness review 1's point: at (6, 6) T2's parameter directions are not principal directions."""
    s = ts.SURFACES["T2"]
    k1, k2, d1, d2 = fm.principal(s, np.array([6.0]), np.array([6.0]))
    Su = s.derivs(np.array([6.0]), np.array([6.0]))[0]
    Su = Su / np.linalg.norm(Su)
    assert max(abs((Su * d1).sum()), abs((Su * d2).sum())) < 1 - 1e-4      # about 2.4 degrees apart there


def test_c_field_weight_and_the_sphere_rule():
    s = ts.SURFACES["T5"]
    tri = fm.triangulation(s)
    faces, _, w = fm.constraints(s, tri, "C")
    cen = tri.UV[tri.F].mean(axis=1)
    k1, k2, _, _ = fm.principal(s, cen[:, 0], cen[:, 1])
    a = fm.clarity(k1, k2)
    kept = np.flatnonzero(a >= 0.05)
    assert np.array_equal(faces, np.r_[kept, kept])
    assert np.allclose(w, np.r_[a[kept] ** 2, a[kept] ** 2])
    sph = ts.SURFACES["T3"]
    t3 = fm.triangulation(sph)
    fc, vc, wc = fm.constraints(sph, t3, "C")
    fk, vk, wk = fm.constraints(sph, t3, "K")
    assert np.array_equal(fc, fk) and np.array_equal(vc, vk) and np.array_equal(wc, wk)


def test_clarity_is_zero_when_there_is_no_curvature():
    assert fm.clarity(np.array([0.0, 1.0, 2.0]), np.array([0.0, -1.0, 2.0])).tolist() == [0.0, 1.0, 0.0]


def test_b_field_adds_a_tangent_and_perpendicular_per_touched_side():
    s = ts.SURFACES["T5"]
    tri = fm.triangulation(s)
    fc, _, _ = fm.constraints(s, tri, "C")
    fb, vb, wb = fm.constraints(s, tri, "B")
    extra = fb[len(fc):]
    assert len(extra) > 0 and (wb[len(fc):] == 1).all()
    corner = np.flatnonzero((tri.F == tri.corners[0]).any(axis=1))[0]
    assert (extra == corner).sum() == 4                     # touches two sides: two pairs
    n = np.cross(tri.V[tri.F[fb, 1]] - tri.V[tri.F[fb, 0]], tri.V[tri.F[fb, 2]] - tri.V[tri.F[fb, 0]])
    assert np.abs((vb * n).sum(axis=1)).max() < 1e-9


# --- step 3 ---------------------------------------------------------------------------------------

def _tri_corners(*areas):
    """One triangle per area, (0,0), (1,0), (0, 2A), so its signed area is A."""
    return np.array([[0, 0, 1, 0, 0, 2 * a] for a in areas], float)


def test_fold_count_correct_map():
    r = fm.fold_count(_tri_corners(1.0, 1.0, 1.0))
    assert r["score"] == 0


def test_fold_count_reversed_map_is_all_folded():
    r = fm.fold_count(_tri_corners(-1.0, -1.0))
    assert len(r["folded"]) == 2 and r["score"] == 2


def test_fold_count_does_not_let_a_fold_cancel():
    r = fm.fold_count(_tri_corners(1.0, -1.0))
    assert r["folded"].tolist() == [1] and r["score"] == 1


def test_fold_count_near_zero_and_disjoint_categories():
    r = fm.fold_count(_tri_corners(1.0, 1.0, 1.0, 5e-13, 0.0, -1e-20))
    assert r["zero_area"].tolist() == [3, 4] and r["folded"].tolist() == [5] and r["score"] == 3


@pytest.mark.parametrize("bad", [np.zeros((0, 6)), np.zeros((3, 5)), np.array([[0, 0, 1, 0, 0, np.nan]])])
def test_fold_count_refuses_bad_arrays(bad):
    with pytest.raises(fm.ParamError):
        fm.fold_count(bad)


SQUARE = np.array([[0, 1, 2], [0, 2, 3]])


def test_seam_check_passes_whole_shift_and_quarter_turn():
    a = np.array([[0.2, 0.3], [1.2, 0.3], [1.2, 1.3]])
    b = np.array([[0.2, 0.3], [1.2, 1.3], [0.2, 1.3]])
    assert len(fm.seam_check(SQUARE, np.c_[a.ravel()[None], b.ravel()[None]].reshape(2, 6))) == 0
    R = np.array([[0, -1], [1, 0]])
    moved = b @ R.T + np.array([3.0, -2.0])
    assert len(fm.seam_check(SQUARE, np.vstack([a.ravel(), moved.ravel()]))) == 0


def test_seam_check_catches_a_fractional_shift_and_a_tear():
    a = np.array([[0.2, 0.3], [1.2, 0.3], [1.2, 1.3]])
    b = np.array([[0.2, 0.3], [1.2, 1.3], [0.2, 1.3]])
    assert len(fm.seam_check(SQUARE, np.vstack([a.ravel(), (b + 0.5).ravel()]))) == 1
    torn = b.copy()
    torn[1] += [0.0, 1e-6]                                  # one shared vertex off by more than the tolerance
    assert len(fm.seam_check(SQUARE, np.vstack([a.ravel(), torn.ravel()]))) == 1


FAN = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6]])
FE = np.array([[0, 1, 2], [2, 3, 4], [5, 6, 7]])


def test_stiffening_takes_the_union_of_edges_of_vertex_neighbours_once():
    e = fm.affected_edges(FAN, FE, np.array([0]))
    assert e.tolist() == [0, 1, 2, 3, 4]                    # triangle 1 shares vertices; triangle 2 does not
    w = fm.next_weights(np.ones(8), FAN, FE, np.array([0, 1]))
    assert w.tolist() == [10, 10, 10, 10, 10, 1, 1, 1]      # edge 2 belongs to both, multiplied once


def test_stiffening_caps_the_weight_and_ignores_no_folds():
    w = fm.next_weights(np.full(8, 5e5), FAN, FE, np.array([0]))
    assert w[0] == 1e6 and w[7] == 5e5
    assert fm.next_weights(np.ones(8), FAN, FE, np.zeros(0, int)).tolist() == [1.0] * 8


# --- step 4 ---------------------------------------------------------------------------------------

def test_a_chord_vertex_stays_on_its_side_where_the_projector_would_move_it():
    """Readiness review 2's T3 example: a midpoint of a boundary chord, on the curved side u = u0."""
    s = ts.SURFACES["T3"]
    tri = fm.triangulation(s)
    k = np.flatnonzero(tri.edge_side == 3)[0]
    a, b = tri.edge[k]
    mid = 0.5 * (tri.V[a] + tri.V[b])
    tags = fm.tag_boundary(s, tri, mid[None])
    assert tags.side[0] == 3 and tags.corner[0] == -1
    P, UV = fm.place(s, tri, mid[None], tags)
    assert UV[0, 0] == s.domain[0]                          # exactly on the side
    assert UV[0, 1] == pytest.approx(0.5 * (tri.UV[a, 1] + tri.UV[b, 1]))
    assert np.allclose(P[0], s.S(UV[:, 0], UV[:, 1])[0])
    off = s.project(mid[None])[0][0]
    assert np.linalg.norm(off - P[0]) > 0                   # the projector alone would have left the side


def _tags_of(V, tri=TRI):
    return fm.tag_boundary(PLANE, tri, V)


def test_tags_find_corners_sides_and_interior():
    V = np.array([[0, 0, 0], [6, 6, 0], [3.1, 0, 0], [6, 2.2, 0], [2.0, 2.0, 0]], float)
    t = _tags_of(V)
    assert t.corner.tolist()[:2] == [0, 2] and t.side.tolist() == [-2, -2, 0, 1, -1]
    assert t.run[2] == pytest.approx(3.1) and t.run[3] == pytest.approx(2.2)


def test_restore_puts_back_a_corner_with_one_open_edge_wound_against_its_face():
    V = np.array([[5, 0, 0], [6, 1, 0], [3, 3, 0]], float)     # the edge (0, 1) cuts corner 1 at (6, 0)
    t = _tags_of(V)
    Vr, faces, tr, done = fm.restore_corners(PLANE, TRI, V, [[0, 1, 2]], t)
    assert done == [1]
    assert np.array_equal(Vr[3], TRI.V[TRI.corners[1]]) and tr.corner[3] == 1
    assert faces[-1] == [1, 0, 3]                              # traverses (0, 1) the other way


def test_restore_takes_corners_in_order_whatever_the_vertex_numbers():
    V = np.array([[5, 0, 0], [6, 1, 0], [6, 5, 0], [5, 6, 0], [1, 6, 0], [0, 5, 0], [0, 1, 0], [1, 0, 0]], float)
    faces = [[0, 1, 2, 3, 4, 5, 6, 7]]
    a = fm.restore_corners(PLANE, TRI, V, faces, _tags_of(V))
    assert a[3] == [0, 1, 2, 3]
    perm = np.array([5, 2, 7, 0, 3, 6, 1, 4])
    Vp = np.empty_like(V)
    Vp[perm] = V
    fp = [[int(perm[v]) for v in faces[0]]]
    b = fm.restore_corners(PLANE, TRI, Vp, fp, _tags_of(Vp))
    assert b[3] == [0, 1, 2, 3]
    assert np.array_equal(a[0][8:], b[0][8:])                  # the same corners, appended in the same order


def test_restore_refuses_two_candidate_edges():
    V = np.array([[5, 0, 0], [6, 1, 0], [3, 3, 0], [4, 0, 0], [6, 2, 0], [3, 2, 0]], float)
    with pytest.raises(fm.BoundaryError, match="could close domain corner 1"):
        fm.restore_corners(PLANE, TRI, V, [[0, 1, 2], [3, 4, 5]], _tags_of(V))


def test_a_corner_with_no_such_edge_stays_missing():
    V = np.array([[5, 0, 0], [5, 1, 0], [6, 1, 0], [3, 3, 0]], float)    # a detour through an interior vertex
    t = _tags_of(V)
    _, faces, tr, done = fm.restore_corners(PLANE, TRI, V, [[0, 1, 2, 3]], t)
    assert done == []
    with pytest.raises(fm.NoCorner):
        fm.check_boundary(tr, faces)


def _all_corner_mesh():
    return np.array([[0, 0, 0], [6, 0, 0], [6, 6, 0], [0, 6, 0]], float)


def test_check_boundary_refuses_an_open_edge_with_no_common_side():
    V = np.r_[_all_corner_mesh(), [[3, 0, 0], [3, 6, 0], [3, 3, 0]]]
    t = _tags_of(V)
    # the open edge (4, 5) crosses from side 0 to side 2
    faces = [[0, 4, 5, 3], [4, 1, 2, 5]]
    fm.check_boundary(t, faces)                                # (4, 5) is interior here, used twice
    with pytest.raises(fm.BoundaryError):
        fm.check_boundary(t, [[0, 4, 5, 3], [1, 2, 6]])


def test_ear_clip_starts_at_the_lowest_vertex_and_handles_a_concave_polygon():
    V = np.array([[0, 0, 0], [4, 0, 0], [4, 4, 0], [2, 1, 0], [0, 4, 0]], float)
    T = fm.ear_clip([2, 3, 4, 0, 1], V)
    assert len(T) == 3
    areas = sum(0.5 * abs(np.cross(V[b] - V[a], V[c] - V[a])[2]) for a, b, c in T)
    assert areas == pytest.approx(10.0)                        # a 4 x 4 square less the 2 x 3 notch
    for a, b, c in T:
        assert np.cross(V[b] - V[a], V[c] - V[a])[2] > 0       # winding kept


COLLINEAR = np.array([[0, 0, 0], [3, 0, 0], [4, 0, 0], [4, 2, 0], [2, 3, 0], [0, 2, 0]], float)    # 0, 1, 2 are in a line


@pytest.mark.parametrize("turn", [0.0, 0.7])
@pytest.mark.parametrize("shift", range(6))
def test_ear_clip_handles_a_straight_run_of_vertices(turn, shift):
    """K_T4's polygon: a vertex lying on a straight side must not be stranded in a zero-area last triangle."""
    c, s = np.cos(turn), np.sin(turn)
    R = np.array([[c, 0, s], [s * s, c, -s * c], [-s * c, s, c * c]])  # not axis-aligned when turned
    V = COLLINEAR @ R.T + 0.123
    face = [(i + shift) % 6 for i in range(6)]
    T = fm.ear_clip(face, V)
    assert len(T) == 4
    assert sorted({v for t in T for v in t}) == list(range(6))         # every vertex kept
    n = np.cross(V[1] - V[0], V[3] - V[0])
    n = n / np.linalg.norm(n)
    area = [np.cross(V[b] - V[a], V[d] - V[a]) @ n / 2 for a, b, d in T]
    assert min(area) > 1e-3                                            # none degenerate, all wound the same way
    assert sum(area) == pytest.approx(10.0)                            # the polygon's own area (shoelace)


def test_ear_clip_renumbered_vertices_still_succeed():
    perm = np.array([4, 0, 5, 2, 1, 3])
    V = np.empty_like(COLLINEAR)
    V[perm] = COLLINEAR
    T = fm.ear_clip([int(perm[i]) for i in range(6)], V)
    area = [np.cross(V[b] - V[a], V[d] - V[a])[2] / 2 for a, b, d in T]
    assert min(area) > 1e-3 and sum(area) == pytest.approx(10.0)


def test_best_fit_plane_is_the_least_squares_plane_on_a_warped_polygon():
    """Review 1's polygon: its winding normal and its least-squares normal differ by about 3.25 degrees."""
    P = np.array([[0, 0, 0], [4, 0, 0], [4, 3, 2], [1, 4, -1], [0, 2, 0]], float)
    q = fm.best_fit_2d(P)
    c = P.mean(axis=0)
    n = np.linalg.svd(P - c)[2][2]
    assert np.allclose(np.linalg.norm(q, axis=1), np.linalg.norm((P - c) - np.outer((P - c) @ n, n), axis=1))
    wind = np.cross(P, np.roll(P, -1, axis=0)).sum(axis=0)
    assert np.degrees(np.arccos(abs(n @ wind) / np.linalg.norm(wind))) > 3.0
    assert (fm._cross2(np.roll(q, -1, axis=0) - q, np.roll(q, -2, axis=0) - np.roll(q, -1, axis=0))).sum() > 0   # anticlockwise


def test_best_fit_plane_keeps_the_winding_of_a_reversed_polygon():
    P = np.array([[0, 0, 0], [4, 0, 0], [4, 3, 0], [0, 3, 0]], float)
    for pts in (P, P[::-1]):
        q = fm.best_fit_2d(pts)
        assert (fm._cross2(np.roll(q, -1, axis=0) - q, np.roll(q, -2, axis=0) - np.roll(q, -1, axis=0)) > 0).all()


def test_a_shallow_valid_ear_is_still_the_first_ear():
    """Review 2's polygon: its first ear has a turn of about 1e-9 m^2 and area 5e-10 m^2, and it must not be skipped."""
    V = 100.0 * np.array([[1, 0, 0], [2, 1e-13, 0], [2, 2, 0], [0, 2, 0], [0, 0, 0]], float)
    assert fm.ear_clip([0, 1, 2, 3, 4], V)[0] == [4, 0, 1]


def test_a_vertex_exactly_on_an_ears_boundary_blocks_it_whatever_the_rounding():
    """K_T4's arithmetic: a vertex on the line between two others, at a fraction that does not round cleanly."""
    a, b = np.array([1.1, 0.3, 0.7]), np.array([1.1, 7.9, 0.7])
    on = np.array([1.1, 0.3 + 0.3196563193 * 7.6, 0.7])        # x and z equal, so exactly on the line
    V = np.array([a, b, [1.1, 7.9, 5.0], [1.1, 4.0, 6.5], [1.1, 0.3, 5.0], on])
    T = fm.ear_clip([0, 5, 1, 2, 3, 4], V)
    P = V[np.array(T)]
    area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
    assert area.min() > 1e-3 and {5} <= {v for t in T for v in t}


def test_ear_clip_reports_a_polygon_with_no_ear():
    V = np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0], [4, 0, 0]], float)      # straight: no area at all
    with pytest.raises(fm.SplitError):
        fm.ear_clip([0, 1, 2, 3, 4], V)


LIM = dict(edge_min=1.0, edge_max=3.0, aspect_max=2.5, departure_max=0.1)


@pytest.mark.parametrize("pts,why", [
    ([[0, 0], [2, 0], [2, 2], [0, 2]], []),
    ([[0, 0], [0.9, 0], [0.9, 1.5], [0, 1.5]], ["edge"]),
    ([[0, 0], [0.5, 0], [0.5, 2], [0, 2]], ["edge", "aspect"]),
    ([[0, 0], [2.9, 0], [2.9, 1.1], [0, 1.1]], ["aspect"]),
    ([[0, 0], [2, 0], [1.0, 0.2], [0, 2]], ["angle", "not convex"]),
])
def test_quad_limits(pts, why):
    V = np.c_[np.array(pts, float), np.zeros(4)]
    assert fm.quad_breaks([0, 1, 2, 3], V, LIM) == why


def test_split_uses_the_shorter_diagonal_and_the_lowest_vertex_on_a_tie():
    V = np.array([[0, 0, 0], [3, 0, 0], [3, 1, 0], [0, 1, 0]], float)
    assert fm.split_quad([0, 1, 2, 3], V) == [[0, 1, 2], [0, 2, 3]]    # equal diagonals, from vertex 0
    assert fm.split_quad([1, 2, 3, 0], V) == [[1, 2, 0], [2, 3, 0]]    # the same tie, listed differently: from vertex 0
    W = np.array([[0, 0, 0], [3, 0, 0], [3.5, 1, 0], [0.5, 1, 0]], float)
    assert fm.split_quad([0, 1, 2, 3], W) == [[0, 1, 3], [1, 2, 3]]    # (1, 3) is shorter


def test_clean_faces_keeps_good_quads_and_counts_the_rest():
    V = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [2.1, 0, 0], [2.1, 2, 0], [4, 1, 0]], float)
    q, t, oq, ot, c = fm.clean_faces([[0, 1, 2, 3], [1, 4, 5, 2], [4, 6, 5]], V, LIM)
    assert q == [[0, 1, 2, 3]] and oq == [0]
    assert len(t) == 3 and ot == [1, 1, 2]
    assert c["split_quads"]["edge"] == 1 and c["ear_triangles"] == 0


def test_topology_refuses_each_broken_rule():
    s = PLANE
    V = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [4, 0, 0], [4, 2, 0]], float)
    good = [[0, 1, 2, 3]]
    fm.check_topology(s, good, [[1, 4, 2]], V)
    with pytest.raises(fm.NoQuads):
        fm.check_topology(s, [], [[1, 4, 2]], V)
    with pytest.raises(fm.TopologyError, match="does not face"):       # face checks come before the zero-quad stop
        fm.check_topology(s, [], [[2, 4, 1]], V)
    with pytest.raises(fm.TopologyError, match="bad face"):
        fm.check_topology(s, [[0, 1, 1, 3]], [], V)
    with pytest.raises(fm.TopologyError, match="repeated"):
        fm.check_topology(s, good + [[1, 2, 3, 0]], [], V)
    with pytest.raises(fm.TopologyError, match="more than two"):
        fm.check_topology(s, good, [[0, 1, 4], [1, 0, 5]], V)
    with pytest.raises(fm.TopologyError, match="does not face"):
        fm.check_topology(s, [[3, 2, 1, 0]], [], V)


# --- step 5 ---------------------------------------------------------------------------------------

def _grid(n):
    idx = np.arange(n * n).reshape(n, n)
    return [[int(idx[i, j]), int(idx[i + 1, j]), int(idx[i + 1, j + 1]), int(idx[i, j + 1])] for i in range(n - 1) for j in range(n - 1)], idx


def _grid_tags(n, idx):
    side = np.full(n * n, -1)
    side[idx[:, 0]], side[idx[-1, :]], side[idx[:, -1]], side[idx[0, :]] = 0, 1, 2, 3
    corner = np.full(n * n, -1)
    for c, v in enumerate([idx[0, 0], idx[-1, 0], idx[-1, -1], idx[0, -1]]):
        corner[v], side[v] = c, -2
    return fm.Tags(side, corner, np.arange(n * n, dtype=float))


def test_chains_run_straight_through_regular_interior_vertices():
    Q, idx = _grid(4)
    chains = fm.chains(Q, [], _grid_tags(4, idx))
    assert sorted(chains) == sorted([idx[:, 1].tolist(), idx[:, 2].tolist(), idx[1, :].tolist(), idx[2, :].tolist()])
    assert all(c[0] < c[-1] for c in chains)                   # lines along the boundary stop at each vertex: dropped


def test_a_triangle_stops_a_chain_at_its_vertex():
    Q, idx = _grid(4)
    keep = [q for q in Q if q != Q[4]]                         # the central quad becomes two triangles
    a, b, c, d = Q[4]
    chains = fm.chains(keep, [[a, b, c], [a, c, d]], _grid_tags(4, idx))
    assert all(not (a in ch[1:-1] or c in ch[1:-1]) for ch in chains)


def test_a_closed_chain_includes_its_closing_triples():
    # a ring of four quads around a central hole: every ring vertex has four faces only with the outer ring,
    # so build a band of 3 x 4 quads that closes on itself in the running direction
    n, m = 3, 4
    vid = lambda i, j: i * m + (j % m)
    Q = [[vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)] for i in range(n - 1) for j in range(m)]
    tags = fm.Tags(np.r_[np.full(m, 0), np.full(m, -1), np.full(m, 2)], np.full(n * m, -1), np.zeros(n * m))
    chains = fm.chains(Q, [], tags)
    loop = [c for c in chains if c[0] == c[-2] and c[1] == c[-1]]
    assert len(loop) == 1 and loop[0] == [4, 5, 6, 7, 4, 5]    # lowest vertex first, toward its lower neighbour


def test_no_chains_when_nothing_is_regular():
    assert fm.chains([[0, 1, 2, 3]], [], fm.Tags(np.full(4, 0), np.full(4, -1), np.zeros(4))) == []


def test_fixed_and_sliding():
    Q, idx = _grid(3)
    tags = _grid_tags(3, idx)
    fixed, sliding, side_of = fm.fixed_and_sliding(9, Q[:3], tags)     # the last quad is not used
    assert 8 in fixed                                          # corner, and used by no quad
    assert set(tags.corner[fixed][tags.corner[fixed] >= 0]) == {0, 1, 2, 3}
    assert not set(fixed) & set(sliding)
    assert all(side_of[i] == tags.side[v] for i, v in enumerate(sliding))


def test_setup_checks_the_side_interval_against_its_own_arc_length():
    curves = [fm.side_curve(PLANE, k) for k in range(4)]
    V = np.array([[0, 0, 0], [2, 0, 0], [4, 0, 0], [6, 0, 0], [6, 6, 0], [0, 6, 0]], float)
    side = np.array([-2, 0, 0, -2, -2, -2])
    corner = np.array([0, -1, -1, 1, 2, 3])
    tags = fm.Tags(side, corner, np.array([np.nan, 2.0, 4.0, np.nan, np.nan, np.nan]))
    quad_edges = [[0, 1, 2, 3], [3, 4, 5, 0]]                  # three edges along side 0, with room
    fixed = np.array([0, 3, 4, 5])
    assert fm.setup_checks(V, quad_edges, [], tags, fixed, curves, 1.9, lambda q: True) == []
    why = fm.setup_checks(V, quad_edges, [], tags, fixed, curves, 2.1, lambda q: True)
    assert why and "side 0" in why[0]                          # 3 x 2.1 m > 6 m + 2 x 2 x 1 mm


def test_setup_checks_the_contradictory_fixed_quad():
    curves = [fm.side_curve(PLANE, k) for k in range(4)]
    V = np.array([[0, 0, 0], [6, 0, 0], [6, 6, 0], [0, 6, 0]], float)
    tags = fm.Tags(np.full(4, -2), np.arange(4), np.full(4, np.nan))
    why = fm.setup_checks(V, [[0, 1, 2, 3]], [], tags, np.arange(4), curves, 1.0, lambda q: False)
    assert why and "four fixed vertices" in why[-1]


def test_adapter_splits_quads_along_the_first_diagonal_and_keeps_a_map():
    T, origin = fm.faces_as_triangles([[0, 1, 2, 3]], [[1, 4, 2]])
    assert T.tolist() == [[0, 1, 2], [0, 2, 3], [1, 4, 2]] and origin.tolist() == [0, 0, 1]
    assert fm.own_edges([[0, 1, 2, 3]], [[1, 4, 2]]).tolist() == [[0, 1], [0, 3], [1, 2], [1, 4], [2, 3], [2, 4]]
