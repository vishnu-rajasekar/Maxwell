import numpy as np

from facade_copilot.cold_bend import (
    cold_bend_screen,
    corner_warp_mm,
    interpolate_relaxation,
    panel_diagonal_mm,
)


def test_planar_quad_has_zero_corner_warp():
    V = np.array([[0., 0., 0.], [1., 0., 0.],
                  [1., 1., 0.], [0., 1., 0.]])
    F = np.array([[0, 1, 2, 3]])
    assert np.allclose(corner_warp_mm(V, F), 0.0)
    assert np.allclose(panel_diagonal_mm(V, F), np.sqrt(2) * 1000)


def test_corner_warp_detects_out_of_plane_corner():
    V = np.array([[0., 0., 0.1], [1., 0., 0.],
                  [1., 1., 0.], [0., 1., 0.]])
    F = np.array([[0, 1, 2, 3]])
    assert np.isclose(corner_warp_mm(V, F)[0], 100.0)


def test_cold_bend_screen_keeps_shape_and_bend_checks_separate():
    V = np.array([[0., 0., 0.01], [1., 0., 0.],
                  [1., 1., 0.], [0., 1., 0.]])
    F = np.array([[0, 1, 2, 3]])
    metrics = cold_bend_screen(V, F)
    assert metrics["cold_bend_compatible_fraction"] == 1.0
    assert metrics["shape_valid_fraction"] == 1.0


def test_relaxation_interpolates_and_checks_bounds():
    raw = np.zeros((2, 3))
    target = np.ones((2, 3))
    assert np.allclose(interpolate_relaxation(raw, target, 0.75), 0.75)
    try:
        interpolate_relaxation(raw, target, 1.1)
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-range alpha was accepted")
