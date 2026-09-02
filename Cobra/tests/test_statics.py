"""
Validation of the frame solver against closed-form results.

An Euler-Bernoulli beam element is EXACT for loads applied at nodes, so a
single-element cantilever must reproduce the textbook deflection to
machine precision, not approximately. Anything less means the element,
the transformation, or the assembly is wrong.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np
import pytest

from facade_copilot.statics import FrameModel, Section, mechanism_check

SEC = Section(E=210e9, G=81e9, A=1e-2, Iy=1e-5, Iz=1e-5, J=2e-5, density=7850.0)
L = 3.0


def _cantilever(axis=0):
    """One element of length L from the origin along the given axis."""
    p1 = np.zeros(3)
    p2 = np.zeros(3)
    p2[axis] = L
    return FrameModel(np.array([p1, p2]), np.array([[0, 1]]), SEC)


def test_axial_extension():
    """delta = P L / (A E)"""
    model = _cantilever(axis=0)
    P = 5e4
    load = np.zeros((2, 6))
    load[1, 0] = P
    res = model.solve(supports=np.array([0]), load=load)
    assert res.displacements[1, 0] == pytest.approx(P * L / (SEC.A * SEC.E), rel=1e-10)


def test_cantilever_tip_load_bending():
    """delta = P L^3 / (3 E I)"""
    model = _cantilever(axis=0)
    P = 1e3
    load = np.zeros((2, 6))
    load[1, 2] = -P                      # downward at the tip
    res = model.solve(supports=np.array([0]), load=load)
    expected = -P * L ** 3 / (3 * SEC.E * SEC.Iy)
    assert res.displacements[1, 2] == pytest.approx(expected, rel=1e-10)


def test_cantilever_tip_moment():
    """theta = M L / (E I), delta = M L^2 / (2 E I)"""
    model = _cantilever(axis=0)
    M = 2e3
    load = np.zeros((2, 6))
    load[1, 4] = M                        # moment about y
    res = model.solve(supports=np.array([0]), load=load)
    assert res.displacements[1, 4] == pytest.approx(M * L / (SEC.E * SEC.Iy), rel=1e-10)
    assert abs(res.displacements[1, 2]) == pytest.approx(
        M * L ** 2 / (2 * SEC.E * SEC.Iy), rel=1e-10)


def test_torsion():
    """theta = T L / (G J)"""
    model = _cantilever(axis=0)
    T = 1e3
    load = np.zeros((2, 6))
    load[1, 3] = T
    res = model.solve(supports=np.array([0]), load=load)
    assert res.displacements[1, 3] == pytest.approx(T * L / (SEC.G * SEC.J), rel=1e-10)


def test_result_is_orientation_independent():
    """The same cantilever along x, y and z must give the same tip
    deflection -- this is what catches a bad local-axis construction."""
    P = 1e3
    mags = []
    for axis in (0, 1, 2):
        model = _cantilever(axis=axis)
        load = np.zeros((2, 6))
        # load perpendicular to the member in every case
        load[1, (axis + 1) % 3] = -P
        res = model.solve(supports=np.array([0]), load=load)
        mags.append(np.linalg.norm(res.displacements[1, :3]))
    expected = P * L ** 3 / (3 * SEC.E * SEC.Iy)
    assert all(m == pytest.approx(expected, rel=1e-9) for m in mags), mags


def test_simply_supported_central_point_load():
    """delta = P L^3 / (48 E I), with the span modelled as two elements."""
    span = 6.0
    nodes = np.array([[0., 0., 0.], [span / 2, 0., 0.], [span, 0., 0.]])
    members = np.array([[0, 1], [1, 2]])
    model = FrameModel(nodes, members, SEC)
    P = 2e3
    load = np.zeros((3, 6))
    load[1, 2] = -P
    # Pinned: translations only. One support must also hold rx, or the beam
    # is free to twist about its own axis and K is singular -- a real
    # mechanism, not a numerical artefact, and the reason `restrained`
    # exists alongside the coarse fix_rotations flag.
    restrained = np.array([[True, True, True, True, False, False],
                           [True, True, True, False, False, False]])
    res = model.solve(supports=np.array([0, 2]), load=load, restrained=restrained)
    expected = -P * span ** 3 / (48 * SEC.E * SEC.Iy)
    assert res.displacements[1, 2] == pytest.approx(expected, rel=1e-9)


def test_pinned_collinear_beam_without_torsional_restraint_is_singular():
    """Pins the mechanism above, so the failure mode stays documented rather
    than being rediscovered as a mysterious solver error."""
    span = 6.0
    nodes = np.array([[0., 0., 0.], [span / 2, 0., 0.], [span, 0., 0.]])
    model = FrameModel(nodes, np.array([[0, 1], [1, 2]]), SEC)
    load = np.zeros((3, 6))
    load[1, 2] = -2e3
    with pytest.raises(RuntimeError, match="singular|mechanism"):
        model.solve(supports=np.array([0, 2]), load=load, fix_rotations=False)


def test_strain_energy_equals_half_work_done():
    """U = 0.5 * f . u for a linear system -- an internal consistency check
    independent of any textbook formula."""
    model = _cantilever(axis=0)
    load = np.zeros((2, 6))
    load[1, 2] = -1500.0
    res = model.solve(supports=np.array([0]), load=load)
    work = 0.5 * float(load.ravel() @ res.displacements.ravel())
    assert res.strain_energy == pytest.approx(work, rel=1e-9)


def test_reactions_balance_applied_load():
    model = _cantilever(axis=0)
    load = np.zeros((2, 6))
    load[1, 2] = -1500.0
    res = model.solve(supports=np.array([0]), load=load)
    assert res.reactions[0, 2] == pytest.approx(1500.0, rel=1e-9)
    assert float(res.reactions[:, :3].sum(axis=0)[2] + load[:, 2].sum()) == \
        pytest.approx(0.0, abs=1e-6)


def test_axial_force_sign_and_magnitude():
    """Tension positive."""
    model = _cantilever(axis=0)
    P = 5e4
    load = np.zeros((2, 6))
    load[1, 0] = P
    res = model.solve(supports=np.array([0]), load=load)
    assert res.axial_forces[0] == pytest.approx(P, rel=1e-9)
    load[1, 0] = -P
    res = model.solve(supports=np.array([0]), load=load)
    assert res.axial_forces[0] == pytest.approx(-P, rel=1e-9)


def test_mass_is_length_times_area_times_density():
    model = _cantilever(axis=0)
    assert model.total_mass() == pytest.approx(L * SEC.A * SEC.density, rel=1e-12)


# ---------------------------------------------------------------------------
# The braced/unbraced question this module exists to answer
# ---------------------------------------------------------------------------

def _flat_quad():
    nodes = np.array([[0., 0., 0.], [1., 0., 0.], [1., 1., 0.], [0., 1., 0.]])
    members = np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    return nodes, members


def test_unbraced_quad_is_a_truss_mechanism():
    """The premise of using a frame model rather than a truss one: a quad
    without its diagonal is a mechanism when pin-jointed."""
    nodes, members = _flat_quad()
    chk = mechanism_check(nodes, members, supports=np.array([0, 1]))
    assert not chk["is_truss_stable"]
    assert chk["n_mechanisms"] >= 1


def test_diagonal_braces_the_quad_in_plane():
    """Adding the diagonal removes the in-plane mechanism."""
    nodes, members = _flat_quad()
    braced = np.vstack([members, [[0, 2]]])
    plain = mechanism_check(nodes, members, supports=np.array([0, 1]))
    with_diag = mechanism_check(nodes, braced, supports=np.array([0, 1]))
    assert with_diag["n_mechanisms"] < plain["n_mechanisms"]
    assert with_diag["rank"] > plain["rank"]


def test_frame_model_still_solves_the_unbraced_quad():
    """The whole reason for beam elements: the unbraced grid is singular as
    a truss but perfectly solvable as a rigid-jointed frame."""
    nodes, members = _flat_quad()
    model = FrameModel(nodes, members, SEC)
    load = np.zeros((4, 6))
    load[2, 2] = -1e3
    res = model.solve(supports=np.array([0, 1]), load=load)
    assert np.isfinite(res.displacements).all()
    assert res.max_displacement > 0


def test_bracing_makes_the_frame_stiffer():
    """The trade-off this module measures: the diagonal buys stiffness.
    Same load, same sections -- adding it must lower strain energy."""
    nodes, members = _flat_quad()
    load = np.zeros((4, 6))
    load[2, 0] = 1e3                      # in-plane shear, what a diagonal resists
    plain = FrameModel(nodes, members, SEC).solve(np.array([0, 1]), load)
    braced = FrameModel(nodes, np.vstack([members, [[0, 2]]]), SEC).solve(
        np.array([0, 1]), load)
    assert braced.strain_energy < plain.strain_energy
    assert braced.max_displacement < plain.max_displacement


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

def test_rejects_bad_inputs():
    nodes, members = _flat_quad()
    with pytest.raises(ValueError, match=r"nodes must be"):
        FrameModel(np.zeros((4, 2)), members, SEC)
    with pytest.raises(ValueError, match=r"members must be"):
        FrameModel(nodes, np.zeros((3, 3), dtype=int), SEC)
    with pytest.raises(ValueError, match="out of range"):
        FrameModel(nodes, np.array([[0, 99]]), SEC)
    model = FrameModel(nodes, members, SEC)
    with pytest.raises(ValueError, match="load must be"):
        model.solve(np.array([0]), np.zeros((4, 3)))
    with pytest.raises(ValueError, match="every degree of freedom"):
        model.solve(np.arange(4), np.zeros((4, 6)))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
