"""
Increment 01: implicit saddle and conjugate-field experiment.

Question: does adjusting a supplied direction pair into a CONJUGATE field
before meshing make valid planar-quad meshing easier than planarizing the
supplied network directly? See Cobra/INCREMENT_01.md for the approved scope.

Surface
-------
F(x, y, z) = z - a (x^2 - y^2) = 0, a = 0.25, model units (dimensionless),
design domain (x, y) in [-1, 1]^2. It is also the graph of h = a (x^2 - y^2),
which gives an independent analytic parameterization S(x, y) = (x, y, h).

The coordinate net is the known answer. h is a translation surface,
f(x) + g(y), so S_xy = 0, the second fundamental form has M = 0, and the
x- and y-coordinate lines are conjugate. A coordinate grid on a translation
surface is made of exact parallelograms, hence exactly planar quads. Note
these are NOT the principal directions away from the axes: the control also
illustrates that conjugacy is not principal alignment.

Conventions
-----------
* Directions are unoriented lines in the tangent plane; angles are line
  angles in [0, 90] degrees.
* II(u, v) = -u^T Hess(F) v / |grad F| for tangent u, v (implicit form).
  Only II = 0 matters for conjugacy, so the global sign convention is
  irrelevant, but it is chosen to match S_xx . n of the parameterization.
* Dimensionless conjugacy residual of a direction pair:
      c(u, v) = |II(u_hat, v_hat)| / kappa_max,
  where u_hat, v_hat are 3D unit tangents and kappa_max = max(|k1|, |k2|).
  c = 0 means conjugate; c = 1 is the largest possible value.
  - near-zero curvature: if kappa_max < CURVATURE_FLOOR, every pair is
    conjugate at that point; c is reported as 0 and the point is counted as
    "flat" rather than silently divided by ~0.
  - dependent directions: if sin(angle(u, v)) < sin(DEPENDENT_ANGLE_DEG) the
    pair does not span the tangent plane. c is reported as NaN and the point
    is counted as "dependent"; a dependent pair can never be a valid net.

Nothing here touches the production surface API. The surface class below
implements only the project/project_batch interface the existing guided
projection solver already consumes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from ..panel_quality import BuildLimits, panel_quality
from ..planarize.surface_geometry import QuadMesh
from ..rhino_io import boundary_loop_edges, boundary_vertices

A_SADDLE = 0.25
DOMAIN = (-1.0, 1.0)
CURVATURE_FLOOR = 1e-12
DEPENDENT_ANGLE_DEG = 10.0


# ---------------------------------------------------------------------------
# Implicit surface: values and analytic derivatives of F
# ---------------------------------------------------------------------------

def F_value(P: np.ndarray, a: float = A_SADDLE) -> np.ndarray:
    P = np.atleast_2d(P)
    return P[:, 2] - a * (P[:, 0] ** 2 - P[:, 1] ** 2)


def F_grad(P: np.ndarray, a: float = A_SADDLE) -> np.ndarray:
    P = np.atleast_2d(P)
    g = np.empty_like(P, dtype=float)
    g[:, 0] = -2.0 * a * P[:, 0]
    g[:, 1] = 2.0 * a * P[:, 1]
    g[:, 2] = 1.0
    return g


def F_hess(a: float = A_SADDLE) -> np.ndarray:
    """Constant for this quadric."""
    return np.diag([-2.0 * a, 2.0 * a, 0.0])


def implicit_normal(P: np.ndarray, a: float = A_SADDLE) -> np.ndarray:
    g = F_grad(P, a)
    return g / np.linalg.norm(g, axis=1, keepdims=True)


def implicit_II(P: np.ndarray, U: np.ndarray, W: np.ndarray,
                a: float = A_SADDLE) -> np.ndarray:
    """Second fundamental form II(u, w) at points P for tangent vectors U, W
    (all (n, 3)), from the implicit F only."""
    g = F_grad(P, a)
    H = F_hess(a)
    return -np.einsum("ni,ij,nj->n", U, H, W) / np.linalg.norm(g, axis=1)


def tangent_basis(N: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Orthonormal tangent frame (t1, t2) with t1 x t2 = n."""
    ref = np.tile(np.array([1.0, 0.0, 0.0]), (len(N), 1))
    near = np.abs(N[:, 0]) > 0.9
    ref[near] = np.array([0.0, 1.0, 0.0])
    t1 = ref - np.einsum("ni,ni->n", ref, N)[:, None] * N
    t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(N, t1)
    return t1, t2


def shape_operator_2x2(P: np.ndarray, a: float = A_SADDLE):
    """II restricted to the orthonormal frame: symmetric (n, 2, 2), plus the
    frame and normals."""
    N = implicit_normal(P, a)
    t1, t2 = tangent_basis(N)
    W = np.empty((len(P), 2, 2))
    W[:, 0, 0] = implicit_II(P, t1, t1, a)
    W[:, 0, 1] = W[:, 1, 0] = implicit_II(P, t1, t2, a)
    W[:, 1, 1] = implicit_II(P, t2, t2, a)
    return W, t1, t2, N


def kappa_max(P: np.ndarray, a: float = A_SADDLE) -> np.ndarray:
    W, *_ = shape_operator_2x2(P, a)
    return np.abs(np.linalg.eigvalsh(W)).max(axis=1)


# ---------------------------------------------------------------------------
# Independent analytic parameterization S(x, y) = (x, y, h(x, y))
# ---------------------------------------------------------------------------

def S_point(x, y, a: float = A_SADDLE) -> np.ndarray:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    return np.stack([x, y, a * (x * x - y * y)], axis=-1)


def S_derivatives(x, y, a: float = A_SADDLE):
    x = np.atleast_1d(np.asarray(x, float))
    y = np.atleast_1d(np.asarray(y, float))
    n = len(x)
    Sx = np.stack([np.ones(n), np.zeros(n), 2 * a * x], axis=1)
    Sy = np.stack([np.zeros(n), np.ones(n), -2 * a * y], axis=1)
    Sxx = np.tile([0.0, 0.0, 2 * a], (n, 1))
    Sxy = np.zeros((n, 3))
    Syy = np.tile([0.0, 0.0, -2 * a], (n, 1))
    return Sx, Sy, Sxx, Sxy, Syy


def param_normal(x, y, a: float = A_SADDLE) -> np.ndarray:
    Sx, Sy, *_ = S_derivatives(x, y, a)
    n = np.cross(Sx, Sy)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def param_II(x, y, coeffs_u: np.ndarray, coeffs_w: np.ndarray,
             a: float = A_SADDLE) -> np.ndarray:
    """II from the parameterization: L u1 w1 + M (u1 w2 + u2 w1) + N u2 w2
    for u = u1 S_x + u2 S_y and w = w1 S_x + w2 S_y."""
    Sx, Sy, Sxx, Sxy, Syy = S_derivatives(x, y, a)
    n = param_normal(x, y, a)
    L = np.einsum("ni,ni->n", Sxx, n)
    M = np.einsum("ni,ni->n", Sxy, n)
    Nn = np.einsum("ni,ni->n", Syy, n)
    u1, u2 = coeffs_u[:, 0], coeffs_u[:, 1]
    w1, w2 = coeffs_w[:, 0], coeffs_w[:, 1]
    return L * u1 * w1 + M * (u1 * w2 + u2 * w1) + Nn * u2 * w2


def param_dirs_to_3d(x, y, p: np.ndarray, a: float = A_SADDLE) -> np.ndarray:
    """Parameter-plane direction p = (p1, p2) -> unit 3D tangent p1 S_x + p2 S_y."""
    Sx, Sy, *_ = S_derivatives(x, y, a)
    t = p[:, :1] * Sx + p[:, 1:2] * Sy
    return t / np.linalg.norm(t, axis=1, keepdims=True)


# ---------------------------------------------------------------------------
# Conjugacy residual
# ---------------------------------------------------------------------------

@dataclass
class ConjugacyReport:
    residual: np.ndarray        # c per point; 0 at flat points, NaN if dependent
    flat: np.ndarray            # bool
    dependent: np.ndarray       # bool

    def stats(self) -> Dict:
        ok = np.isfinite(self.residual)
        r = self.residual[ok]
        return dict(
            rms=float(np.sqrt(np.mean(r ** 2))) if r.size else float("nan"),
            max=float(r.max()) if r.size else float("nan"),
            mean=float(r.mean()) if r.size else float("nan"),
            n_points=int(len(self.residual)),
            n_flat=int(self.flat.sum()),
            n_dependent=int(self.dependent.sum()),
        )


def conjugacy_residual(P: np.ndarray, U: np.ndarray, W: np.ndarray,
                       a: float = A_SADDLE,
                       curvature_floor: float = CURVATURE_FLOOR,
                       dependent_angle_deg: float = DEPENDENT_ANGLE_DEG
                       ) -> ConjugacyReport:
    """Dimensionless residual c = |II(u_hat, w_hat)| / kappa_max.

    U, W are projected onto the tangent plane and normalized explicitly
    first, so the residual cannot be made small by passing short vectors or
    vectors with a normal component."""
    N = implicit_normal(P, a)
    Ut = U - np.einsum("ni,ni->n", U, N)[:, None] * N
    Wt = W - np.einsum("ni,ni->n", W, N)[:, None] * N
    nu = np.linalg.norm(Ut, axis=1)
    nw = np.linalg.norm(Wt, axis=1)
    bad = (nu < 1e-15) | (nw < 1e-15)
    Ut = Ut / np.maximum(nu, 1e-300)[:, None]
    Wt = Wt / np.maximum(nw, 1e-300)[:, None]
    sin_angle = np.linalg.norm(np.cross(Ut, Wt), axis=1)
    dependent = bad | (sin_angle < np.sin(np.radians(dependent_angle_deg)))
    km = kappa_max(P, a)
    flat = km < curvature_floor
    c = np.abs(implicit_II(P, Ut, Wt, a)) / np.maximum(km, 1e-300)
    c = np.where(flat, 0.0, c)
    c = np.where(dependent, np.nan, c)
    return ConjugacyReport(c, flat, dependent)


def line_angle_deg(U: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Angle between unoriented lines, degrees in [0, 90]."""
    Un = U / np.linalg.norm(U, axis=1, keepdims=True)
    Wn = W / np.linalg.norm(W, axis=1, keepdims=True)
    return np.degrees(np.arccos(np.clip(np.abs(np.einsum("ni,ni->n", Un, Wn)), 0, 1)))


# ---------------------------------------------------------------------------
# Supplied (perturbed) direction field
# ---------------------------------------------------------------------------

def supplied_param_angles(x, y) -> Tuple[np.ndarray, np.ndarray]:
    """Deterministic, spatially varying perturbation of the coordinate pair.

    Family 1 is e_x rotated by theta1, family 2 is e_y rotated by theta2,
    both in the parameter plane, counter-clockwise, radians. Chosen so the
    supplied pair is far from conjugate (on this surface the pair is
    conjugate when theta1 + theta2 = 0) and NOT a global rotation."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    th1 = 0.45 + 0.12 * np.sin(0.5 * np.pi * x) * np.cos(0.5 * np.pi * y)
    th2 = -0.15 + 0.10 * np.cos(0.5 * np.pi * x) * np.sin(0.5 * np.pi * y)
    return th1, th2


def supplied_field(x, y, a: float = A_SADDLE) -> Tuple[np.ndarray, np.ndarray]:
    th1, th2 = supplied_param_angles(x, y)
    p1 = np.stack([np.cos(th1), np.sin(th1)], axis=-1).reshape(-1, 2)
    p2 = np.stack([-np.sin(th2), np.cos(th2)], axis=-1).reshape(-1, 2)
    xr, yr = np.ravel(x), np.ravel(y)
    return param_dirs_to_3d(xr, yr, p1, a), param_dirs_to_3d(xr, yr, p2, a)


def coordinate_field(x, y, a: float = A_SADDLE):
    xr, yr = np.ravel(np.asarray(x, float)), np.ravel(np.asarray(y, float))
    n = len(xr)
    e1 = np.tile([1.0, 0.0], (n, 1))
    e2 = np.tile([0.0, 1.0], (n, 1))
    return param_dirs_to_3d(xr, yr, e1, a), param_dirs_to_3d(xr, yr, e2, a)


# ---------------------------------------------------------------------------
# Field adjustment: nearest conjugate pair to the supplied intent
# ---------------------------------------------------------------------------

@dataclass
class FieldAdjustment:
    U: np.ndarray           # adjusted family-1 unit tangents
    W: np.ndarray           # adjusted family-2 unit tangents
    cost: np.ndarray        # sin^2 change of family 1 + sin^2 change of family 2
    flat: np.ndarray
    no_valid_pair: np.ndarray


def adjust_to_conjugate(P: np.ndarray, D1: np.ndarray, D2: np.ndarray,
                        a: float = A_SADDLE, n_scan: int = 1440,
                        dependent_angle_deg: float = DEPENDENT_ANGLE_DEG,
                        golden_iters: int = 80, chunk: int = 2048) -> FieldAdjustment:
    """For each point, the conjugate direction pair closest to the supplied
    pair (D1, D2), in intrinsic tangent-plane angles.

    Every conjugate pair is (u(alpha), conj(u(alpha))) for alpha in [0, pi):
    the conjugate of u is the line orthogonal to W u, where W is the shape
    operator. So the returned pair is conjugate by construction, to rounding,
    whatever the accuracy of alpha; alpha only controls OPTIMALITY. The
    objective sin^2 angle(u, D1) + sin^2 angle(conj u, D2) is smooth and
    invariant to line orientation. It is minimized by a dense deterministic
    scan followed by golden-section refinement in the winning bracket.
    Dependent pairs (separation below the floor) are excluded, so conjugacy
    cannot be bought by collapsing both families onto an asymptotic line.

    Pointwise: no smoothness is enforced across points. The experiment
    reports neighbour-to-neighbour angular jumps so a branch switch would be
    visible rather than hidden."""
    Wm, t1, t2, N = shape_operator_2x2(P, a)
    km = np.abs(np.linalg.eigvalsh(Wm)).max(axis=1)
    flat = km < CURVATURE_FLOOR
    d1 = np.stack([np.einsum("ni,ni->n", D1, t1), np.einsum("ni,ni->n", D1, t2)], 1)
    d2 = np.stack([np.einsum("ni,ni->n", D2, t1), np.einsum("ni,ni->n", D2, t2)], 1)
    d1 /= np.linalg.norm(d1, axis=1, keepdims=True)
    d2 /= np.linalg.norm(d2, axis=1, keepdims=True)
    sin_floor = np.sin(np.radians(dependent_angle_deg))
    alphas = np.linspace(0.0, np.pi, n_scan, endpoint=False)
    step = alphas[1] - alphas[0]
    gr = 0.5 * (np.sqrt(5.0) - 1.0)

    def pair(Wc, alpha):
        u = np.stack([np.cos(alpha), np.sin(alpha)], axis=-1)          # (c,S,2)
        wu = np.einsum("cij,csj->csi", Wc, u)
        v = np.stack([-wu[..., 1], wu[..., 0]], axis=-1)
        nv = np.linalg.norm(v, axis=-1)
        v = v / np.maximum(nv, 1e-300)[..., None]
        return u, v, nv

    def objective(Wc, d1c, d2c, alpha):
        u, v, nv = pair(Wc, alpha)
        c1 = np.einsum("csi,ci->cs", u, d1c)
        c2 = np.einsum("csi,ci->cs", v, d2c)
        sep = np.abs(u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0])
        cost = (1.0 - c1 ** 2) + (1.0 - c2 ** 2)
        return np.where((sep < sin_floor) | (nv < 1e-14), np.inf, cost)

    best = np.zeros(len(P))
    cost = np.full(len(P), np.nan)
    no_pair = np.zeros(len(P), bool)
    for c0 in range(0, len(P), chunk):
        sl = slice(c0, min(c0 + chunk, len(P)))
        Wc, d1c, d2c = Wm[sl], d1[sl], d2[sl]
        n = Wc.shape[0]
        vals = objective(Wc, d1c, d2c, np.broadcast_to(alphas, (n, n_scan)))
        j = np.argmin(vals, axis=1)
        vmin = vals[np.arange(n), j]
        a0 = alphas[j]
        lo, hi = a0 - step, a0 + step
        cc = hi - gr * (hi - lo)
        dd = lo + gr * (hi - lo)
        fc = objective(Wc, d1c, d2c, cc[:, None])[:, 0]
        fd = objective(Wc, d1c, d2c, dd[:, None])[:, 0]
        for _ in range(golden_iters):
            # standard golden section, vectorized: when f(c) < f(d) the
            # minimum is in [lo, d], old c becomes the new d; otherwise it
            # is in [c, hi] and old d becomes the new c. Old values are
            # captured first so no branch reads an already-updated array.
            left = fc < fd
            old_c, old_d, old_fc, old_fd = cc, dd, fc, fd
            hi = np.where(left, old_d, hi)
            lo = np.where(left, lo, old_c)
            probe_c = hi - gr * (hi - lo)
            probe_d = lo + gr * (hi - lo)
            cc = np.where(left, probe_c, old_d)
            dd = np.where(left, old_c, probe_d)
            f_probe_c = objective(Wc, d1c, d2c, probe_c[:, None])[:, 0]
            f_probe_d = objective(Wc, d1c, d2c, probe_d[:, None])[:, 0]
            fc = np.where(left, f_probe_c, old_fd)
            fd = np.where(left, old_fc, f_probe_d)
        mid = 0.5 * (lo + hi)
        fm = objective(Wc, d1c, d2c, mid[:, None])[:, 0]
        use_mid = fm <= vmin
        best[sl] = np.where(use_mid, mid, a0)
        cost[sl] = np.where(use_mid, fm, vmin)
        no_pair[sl] = ~np.isfinite(vmin)

    u, v, _ = pair(Wm, best[:, None])
    u, v = u[:, 0], v[:, 0]
    keep = flat | no_pair
    u[keep], v[keep] = d1[keep], d2[keep]
    cost[flat] = 0.0
    U = u[:, :1] * t1 + u[:, 1:2] * t2
    W = v[:, :1] * t1 + v[:, 1:2] * t2
    # keep each family's orientation sense so families never flip sign
    U *= np.where(np.einsum("ni,ni->n", U, D1) < 0, -1.0, 1.0)[:, None]
    W *= np.where(np.einsum("ni,ni->n", W, D2) < 0, -1.0, 1.0)[:, None]
    return FieldAdjustment(U, W, cost, flat, no_pair)


# ---------------------------------------------------------------------------
# Integration of a direction pair into a quad network
# ---------------------------------------------------------------------------

@dataclass
class SampledField:
    """A direction pair on a fine regular grid in the parameter plane, as
    unit parameter-plane vectors, sampled where the integrator needs them:
    cell centres (along-curve rows) and the midpoints of horizontal and
    vertical grid edges (scale rows)."""
    xs: np.ndarray          # fine node coordinates (N,)
    p1c: np.ndarray; p2c: np.ndarray    # (N-1, N-1, 2) cell centres
    p1h: np.ndarray; p2h: np.ndarray    # (N-1, N, 2)   edges (i,j)-(i+1,j)
    p1v: np.ndarray; p2v: np.ndarray    # (N, N-1, 2)   edges (i,j)-(i,j+1)


def _param_unit(U):
    p = U[:, :2]
    return p / np.linalg.norm(p, axis=1, keepdims=True)


def sample_field(field_fn, n_nodes: int, extent: float) -> SampledField:
    xs = np.linspace(-extent, extent, n_nodes)
    cx = 0.5 * (xs[:-1] + xs[1:])
    m, n = len(cx), len(xs)
    Xc, Yc = np.meshgrid(cx, cx, indexing="ij")
    Xh, Yh = np.meshgrid(cx, xs, indexing="ij")
    Xv, Yv = np.meshgrid(xs, cx, indexing="ij")
    X = np.concatenate([Xc.ravel(), Xh.ravel(), Xv.ravel()])
    Y = np.concatenate([Yc.ravel(), Yh.ravel(), Yv.ravel()])
    U, W = field_fn(X, Y)
    p1, p2 = _param_unit(U), _param_unit(W)
    a_, b_ = m * m, m * m + m * n
    return SampledField(xs,
                        p1[:a_].reshape(m, m, 2), p2[:a_].reshape(m, m, 2),
                        p1[a_:b_].reshape(m, n, 2), p2[a_:b_].reshape(m, n, 2),
                        p1[b_:].reshape(n, m, 2), p2[b_:].reshape(n, m, 2))


def _oriented_normal(p_along, p_across):
    pa = p_along.reshape(-1, 2)
    pc = p_across.reshape(-1, 2)
    nrm = np.stack([-pa[:, 1], pa[:, 0]], 1)
    nrm[np.einsum("ni,ni->n", nrm, pc) < 0] *= -1.0
    return nrm


def _solve_potential(xs, pa_c, px_c, pa_h, px_h, pa_v, px_v, strong_weight):
    """Scalar potential phi on the fine nodes with grad(phi) . p_along = 0
    (phi constant along curves tangent to p_along), scale fixed weakly by
    grad(phi) ~ unit normal of p_along oriented towards p_across, gauge
    pinned at the centre node. Linear least squares.

    The along-curve rows use the 4-corner gradient at cell centres. The
    scale rows deliberately use EDGE differences instead: the 4-corner
    cell gradient annihilates the alternating checkerboard mode, so with
    only cell-centre rows that mode is undetermined and contaminated the
    potential by ~3e-3 even on exactly consistent data. Edge differences
    see the checkerboard, which removes the null space."""
    N = len(xs)
    dx = xs[1] - xs[0]
    m = N - 1
    idx = np.arange(N * N).reshape(N, N)
    rows, cols, vals, rhs = [], [], [], []
    r = 0
    # strong rows at cell centres
    i, j = np.meshgrid(np.arange(m), np.arange(m), indexing="ij")
    i, j = i.ravel(), j.ravel()
    corners = np.stack([idx[i, j], idx[i + 1, j], idx[i, j + 1], idx[i + 1, j + 1]], 1)
    gx = np.array([-1.0, 1.0, -1.0, 1.0]) / (2 * dx)
    gy = np.array([-1.0, -1.0, 1.0, 1.0]) / (2 * dx)
    pa = pa_c.reshape(-1, 2)
    nc = len(i)
    rr = r + np.arange(nc)
    for k in range(4):
        rows.append(rr); cols.append(corners[:, k])
        vals.append(strong_weight * (gx[k] * pa[:, 0] + gy[k] * pa[:, 1]))
    rhs.append(np.zeros(nc)); r += nc
    # weak scale rows on horizontal edges: (phi[i+1,j] - phi[i,j]) / dx = n_x
    nh = _oriented_normal(pa_h, px_h)
    ih, jh = np.meshgrid(np.arange(m), np.arange(N), indexing="ij")
    ih, jh = ih.ravel(), jh.ravel()
    rr = r + np.arange(len(ih))
    rows += [rr, rr]; cols += [idx[ih + 1, jh], idx[ih, jh]]
    vals += [np.full(len(ih), 1.0 / dx), np.full(len(ih), -1.0 / dx)]
    rhs.append(nh[:, 0]); r += len(ih)
    # weak scale rows on vertical edges: (phi[i,j+1] - phi[i,j]) / dx = n_y
    nv = _oriented_normal(pa_v, px_v)
    iv, jv = np.meshgrid(np.arange(N), np.arange(m), indexing="ij")
    iv, jv = iv.ravel(), jv.ravel()
    rr = r + np.arange(len(iv))
    rows += [rr, rr]; cols += [idx[iv, jv + 1], idx[iv, jv]]
    vals += [np.full(len(iv), 1.0 / dx), np.full(len(iv), -1.0 / dx)]
    rhs.append(nv[:, 1]); r += len(iv)
    # gauge
    rows.append(np.array([r])); cols.append(np.array([idx[N // 2, N // 2]]))
    vals.append(np.array([1.0])); rhs.append(np.array([0.0])); r += 1
    A = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(r, N * N)).tocsr()
    b = np.concatenate(rhs)
    # Normal equations square the condition number (the strong weight makes
    # it large), so refine twice on the same factorization. On exactly
    # consistent data this takes the potential error from ~1e-6 to rounding.
    lu = spla.splu((A.T @ A).tocsc())
    phi = lu.solve(A.T @ b)
    for _ in range(2):
        phi += lu.solve(A.T @ (b - A @ phi))
    return phi.reshape(N, N)


@dataclass
class Network:
    name: str
    V: np.ndarray               # (n, 3) on the surface
    F: np.ndarray               # (m, 4), CCW in the parameter plane
    lattice: np.ndarray         # (n, 2) integer lattice coords (i, j)
    h: float                    # nominal spacing
    meta: Dict = field(default_factory=dict)

    def edges(self) -> np.ndarray:
        e = set()
        for f in self.F:
            for k in range(4):
                a_, b_ = int(f[k]), int(f[(k + 1) % 4])
                e.add((a_, b_) if a_ < b_ else (b_, a_))
        return np.array(sorted(e), dtype=np.intp)

    def quad_mesh(self, V: Optional[np.ndarray] = None) -> QuadMesh:
        F = self.F.astype(np.intp)
        return QuadMesh(V=(self.V if V is None else V).copy(), F=F,
                        boundary=boundary_vertices(F),
                        feature=np.zeros(0, dtype=np.intp), edges=self.edges())


def _bilinear(xs, G, x, y):
    dx = xs[1] - xs[0]
    fx = (x - xs[0]) / dx
    fy = (y - xs[0]) / dx
    i = np.clip(np.floor(fx).astype(int), 0, len(xs) - 2)
    j = np.clip(np.floor(fy).astype(int), 0, len(xs) - 2)
    u = fx - i
    v = fy - j
    g00, g10, g01, g11 = G[i, j], G[i + 1, j], G[i, j + 1], G[i + 1, j + 1]
    val = (1 - u) * (1 - v) * g00 + u * (1 - v) * g10 + (1 - u) * v * g01 + u * v * g11
    dgx = ((1 - v) * (g10 - g00) + v * (g11 - g01)) / dx
    dgy = ((1 - u) * (g01 - g00) + u * (g11 - g10)) / dx
    return val, dgx, dgy


def integrate_network(name: str, sampled: SampledField, h: float,
                      domain=DOMAIN, strong_weight: float = 100.0,
                      a: float = A_SADDLE, max_index: int = 40) -> Network:
    """Integrate the sampled pair into two potentials s, t, place vertices at
    the lattice s = s0 + i h, t = t0 + j h, and keep every quad whose four
    corners lie in the design domain. Family-1 curves (tangent to p1) are
    the level sets of t; family-2 curves are the level sets of s."""
    xs = sampled.xs
    sf = sampled
    t_pot = _solve_potential(xs, sf.p1c, sf.p2c, sf.p1h, sf.p2h, sf.p1v, sf.p2v,
                             strong_weight)
    s_pot = _solve_potential(xs, sf.p2c, sf.p1c, sf.p2h, sf.p1h, sf.p2v, sf.p1v,
                             strong_weight)
    s0 = _bilinear(xs, s_pot, np.array([0.0]), np.array([0.0]))[0][0]
    t0 = _bilinear(xs, t_pot, np.array([0.0]), np.array([0.0]))[0][0]
    lo, hi = domain
    tol = 1e-12

    I, J = np.meshgrid(np.arange(-max_index, max_index + 1),
                       np.arange(-max_index, max_index + 1), indexing="ij")
    I, J = I.ravel(), J.ravel()
    s_tgt = s0 + I * h
    t_tgt = t0 + J * h
    # initial guess from the fine nodes
    S_n, T_n = s_pot.ravel(), t_pot.ravel()
    XN, YN = np.meshgrid(xs, xs, indexing="ij")
    XN, YN = XN.ravel(), YN.ravel()
    x = np.empty(len(I)); y = np.empty(len(I))
    for k in range(len(I)):
        q = int(np.argmin((S_n - s_tgt[k]) ** 2 + (T_n - t_tgt[k]) ** 2))
        x[k], y[k] = XN[q], YN[q]
    converged = np.zeros(len(I), bool)
    for _ in range(60):
        sv, sx, sy = _bilinear(xs, s_pot, x, y)
        tv, tx, ty = _bilinear(xs, t_pot, x, y)
        rs, rt = sv - s_tgt, tv - t_tgt
        det = sx * ty - sy * tx
        dxs = (ty * rs - sy * rt) / np.where(np.abs(det) > 1e-300, det, 1e-300)
        dys = (-tx * rs + sx * rt) / np.where(np.abs(det) > 1e-300, det, 1e-300)
        x -= dxs; y -= dys
        x = np.clip(x, xs[0], xs[-1]); y = np.clip(y, xs[0], xs[-1])
        converged = (np.abs(rs) < 1e-13) & (np.abs(rt) < 1e-13)
        if converged.all():
            break
    inside = converged & (x >= lo - tol) & (x <= hi + tol) & (y >= lo - tol) & (y <= hi + tol)
    key = {(int(i_), int(j_)): k for k, (i_, j_) in enumerate(zip(I, J)) if inside[k]}

    faces = []
    for (i_, j_), k00 in key.items():
        corners = [(i_, j_), (i_ + 1, j_), (i_ + 1, j_ + 1), (i_, j_ + 1)]
        if all(c in key for c in corners):
            faces.append([key[c] for c in corners])
    used = np.unique(np.array(faces).ravel()) if faces else np.zeros(0, int)
    remap = {int(o): n for n, o in enumerate(used)}
    F = np.array([[remap[v] for v in f] for f in faces], dtype=np.intp)
    Vxy = np.stack([x[used], y[used]], 1)
    lat = np.stack([I[used], J[used]], 1)
    V = S_point(Vxy[:, 0], Vxy[:, 1], a)
    # orientation: make faces CCW in the parameter plane
    if len(F):
        p = Vxy[F]
        area = 0.5 * np.sum(p[:, :, 0] * np.roll(p[:, :, 1], -1, 1)
                            - np.roll(p[:, :, 0], -1, 1) * p[:, :, 1], axis=1)
        if np.median(area) < 0:
            F = F[:, ::-1].copy()
    return Network(name, V, F, lat, h, meta=dict(
        n_newton_failed=int((~converged).sum()),
        potential_strong_weight=strong_weight,
        fine_nodes=len(xs), fine_extent=float(xs[-1])))


def coordinate_network(n_cells: int, domain=DOMAIN, a: float = A_SADDLE) -> Network:
    lo, hi = domain
    g = np.linspace(lo, hi, n_cells + 1)
    X, Y = np.meshgrid(g, g, indexing="ij")
    I, J = np.meshgrid(np.arange(n_cells + 1), np.arange(n_cells + 1), indexing="ij")
    idx = np.arange((n_cells + 1) ** 2).reshape(n_cells + 1, n_cells + 1)
    F = np.array([[idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]]
                  for i in range(n_cells) for j in range(n_cells)], dtype=np.intp)
    V = S_point(X.ravel(), Y.ravel(), a)
    lat = np.stack([I.ravel(), J.ravel()], 1)
    return Network("coordinate_control", V, F, lat, (hi - lo) / n_cells)


# ---------------------------------------------------------------------------
# Surface used by the existing guided-projection solver (proximity only)
# ---------------------------------------------------------------------------

class ImplicitSaddleSurface:
    """Exact closest point on z = a (x^2 - y^2) by Newton in (x, y).
    Exposes only project/project_batch, the interface GuidedProjection uses."""

    def __init__(self, a: float = A_SADDLE):
        self.a = a
        self.xlim = DOMAIN
        self.ylim = DOMAIN

    def project_batch(self, P: np.ndarray, iters: int = 50) -> np.ndarray:
        P = np.atleast_2d(np.asarray(P, float))
        a = self.a
        x, y = P[:, 0].copy(), P[:, 1].copy()
        for _ in range(iters):
            z = a * (x * x - y * y)
            rx, ry, rz = x - P[:, 0], y - P[:, 1], z - P[:, 2]
            hx, hy = 2 * a * x, -2 * a * y
            gx = rx + rz * hx
            gy = ry + rz * hy
            Hxx = 1 + hx * hx + rz * 2 * a
            Hyy = 1 + hy * hy - rz * 2 * a
            Hxy = hx * hy
            det = Hxx * Hyy - Hxy * Hxy
            dx = (Hyy * gx - Hxy * gy) / det
            dy = (-Hxy * gx + Hxx * gy) / det
            x -= dx; y -= dy
            if max(np.abs(dx).max(), np.abs(dy).max()) < 1e-15:
                break
        return S_point(x, y, a)

    def project(self, p: np.ndarray, iters: int = 50) -> np.ndarray:
        return self.project_batch(np.asarray(p, float)[None, :], iters)[0]

    def distance(self, P: np.ndarray) -> np.ndarray:
        return np.linalg.norm(self.project_batch(P) - np.atleast_2d(P), axis=1)


# ---------------------------------------------------------------------------
# Independent measurements of the returned geometry
# ---------------------------------------------------------------------------

def domain_diagonal(a: float = A_SADDLE, domain=DOMAIN) -> float:
    """L: bounding-box diagonal of the reference surface over the design
    domain. z = a (x^2 - y^2) spans [-a, a] on [-1, 1]^2."""
    lo, hi = domain
    span = hi - lo
    zr = 2 * a * max(lo * lo, hi * hi)
    return float(np.sqrt(span ** 2 + span ** 2 + zr ** 2))


def face_flatness(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    """Maximum vertex distance to each face's least-squares plane (SVD of
    the centred corners). Independent of any solver normal variables."""
    p = V[F]
    cen = p - p.mean(axis=1, keepdims=True)
    _, _, Vt = np.linalg.svd(cen)
    d = np.einsum("nij,nj->ni", cen, Vt[:, 2, :])
    return np.abs(d).max(axis=1)


def _xy_area(poly: np.ndarray) -> float:
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _clip_convex(subject: np.ndarray, clip: np.ndarray) -> np.ndarray:
    """Sutherland-Hodgman: subject polygon clipped by a CCW convex polygon."""
    out = subject
    n = len(clip)
    for k in range(n):
        if len(out) == 0:
            break
        a_, b_ = clip[k], clip[(k + 1) % n]
        inp = out
        out = []
        def inside(p):
            return (b_[0] - a_[0]) * (p[1] - a_[1]) - (b_[1] - a_[1]) * (p[0] - a_[0]) >= 0
        def inter(p, q):
            d1 = (b_[0] - a_[0]) * (p[1] - a_[1]) - (b_[1] - a_[1]) * (p[0] - a_[0])
            d2 = (b_[0] - a_[0]) * (q[1] - a_[1]) - (b_[1] - a_[1]) * (q[0] - a_[0])
            t = d1 / (d1 - d2)
            return p + t * (q - p)
        for i in range(len(inp)):
            p, q = inp[i], inp[(i + 1) % len(inp)]
            if inside(q):
                if not inside(p):
                    out.append(inter(p, q))
                out.append(q)
            elif inside(p):
                out.append(inter(p, q))
        out = np.array(out) if len(out) else np.zeros((0, 2))
    return np.asarray(out)


@dataclass(frozen=True)
class ValidityLimits:
    min_edge_frac: float = 0.25     # of the nominal spacing h
    min_area_frac: float = 0.25     # of h^2
    overlap_area_frac: float = 1e-9 # of h^2: overlap above this is a self-intersection
    distinct_frac: float = 1e-6     # of h: corners closer than this coincide


def network_validity(V: np.ndarray, F: np.ndarray, h: float,
                     surface: ImplicitSaddleSurface,
                     limits: ValidityLimits = ValidityLimits(),
                     domain=DOMAIN) -> Dict:
    """Geometric validity, not finiteness. Every check is reported; the
    network is valid only if all pass. Self-intersection is tested in the
    parameter-plane projection, which is sufficient for these single-valued
    graph fixtures (the 3D orientation check separately catches folds)."""
    out: Dict = {}
    finite = bool(np.isfinite(V).all())
    out["finite"] = finite
    if not finite or len(F) == 0:
        out["valid"] = False
        out["failures"] = ["non-finite coordinates" if not finite else "no faces"]
        return out
    p = V[F]
    idx_distinct = all(len(set(int(v) for v in f)) == 4 for f in F)
    pair_d = np.min([np.linalg.norm(p[:, i] - p[:, j], axis=1)
                     for i in range(4) for j in range(i + 1, 4)], axis=0)
    distinct = idx_distinct and bool((pair_d > limits.distinct_frac * h).all())
    xy = p[:, :, :2]
    areas_xy = np.array([_xy_area(q) for q in xy])
    ccw = bool((areas_xy > 0).all())
    # 3D: Newell normal agrees with the surface normal at the centroid
    newell = np.zeros((len(F), 3))
    for k in range(4):
        a_, b_ = p[:, k], p[:, (k + 1) % 4]
        newell += np.cross(a_, b_)
    area3 = 0.5 * np.linalg.norm(newell, axis=1)
    cpt = surface.project_batch(p.mean(axis=1))
    sn = implicit_normal(cpt)
    oriented3d = bool((np.einsum("ni,ni->n", newell, sn) > 0).all())
    edges = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2)
    min_edge = float(edges.min())
    min_area = float(area3.min())
    pq = panel_quality(V, F, BuildLimits(), units_per_m=1.0)
    convex = not bool(pq.non_convex.any())
    # self-intersection: pairwise convex overlap area in the parameter plane
    n_overlaps = 0
    if convex and ccw:
        bb_lo = xy.min(axis=1); bb_hi = xy.max(axis=1)
        for i in range(len(F)):
            cand = np.where((bb_lo[:, 0] < bb_hi[i, 0]) & (bb_hi[:, 0] > bb_lo[i, 0]) &
                            (bb_lo[:, 1] < bb_hi[i, 1]) & (bb_hi[:, 1] > bb_lo[i, 1]))[0]
            for j in cand[cand > i]:
                inter = _clip_convex(xy[j], xy[i])
                if len(inter) >= 3 and _xy_area(inter) > limits.overlap_area_frac * h * h:
                    n_overlaps += 1
    lo, hi = domain
    coverage = float(areas_xy.sum() / ((hi - lo) ** 2)) if n_overlaps == 0 else float("nan")
    checks = {
        "distinct_corners": distinct,
        "ccw_orientation_param_plane": ccw,
        "orientation_agrees_with_surface_normal": oriented3d,
        "positive_area_above_floor": min_area >= limits.min_area_frac * h * h,
        "edge_above_floor": min_edge >= limits.min_edge_frac * h,
        "convex": convex,
        "no_self_intersections": (n_overlaps == 0) and convex and ccw,
    }
    out.update(checks)
    out.update(dict(min_edge=min_edge, min_area=min_area, n_overlaps=n_overlaps,
                    coverage=coverage, n_faces=int(len(F)),
                    aspect_max=float(pq.aspect.max()),
                    aspect_p95=float(np.percentile(pq.aspect, 95))))
    out["failures"] = [k for k, v in checks.items() if not v]
    out["valid"] = len(out["failures"]) == 0 and finite
    return out


def network_fairness(V: np.ndarray, lattice: np.ndarray, h: float) -> Dict:
    """Second difference along both lattice directions at interior vertices:
    |v - (a + b)/2| / h. Zero for straight, evenly spaced edge chains."""
    key = {(int(i), int(j)): k for k, (i, j) in enumerate(lattice)}
    vals = []
    for (i, j), k in key.items():
        for (a_, b_) in (((i - 1, j), (i + 1, j)), ((i, j - 1), (i, j + 1))):
            if a_ in key and b_ in key:
                vals.append(np.linalg.norm(V[k] - 0.5 * (V[key[a_]] + V[key[b_]])) / h)
    vals = np.array(vals)
    return dict(mean=float(vals.mean()), max=float(vals.max()), n=int(len(vals)))


def network_directions(V: np.ndarray, lattice: np.ndarray):
    """Edge midpoints and edge vectors per lattice family. Family 1 edges
    step i (s varies, t constant: tangent to p1); family 2 edges step j."""
    key = {(int(i), int(j)): k for k, (i, j) in enumerate(lattice)}
    out = {}
    for fam, (di, dj) in ((1, (1, 0)), (2, (0, 1))):
        mids, vecs = [], []
        for (i, j), k in key.items():
            q = key.get((i + di, j + dj))
            if q is not None:
                mids.append(0.5 * (V[k] + V[q])); vecs.append(V[q] - V[k])
        out[fam] = (np.array(mids), np.array(vecs))
    return out


def direction_error_deg(V, lattice, field_fn, surface: ImplicitSaddleSurface) -> Dict:
    """Angle between each discrete edge (projected into the tangent plane at
    the closest surface point of its midpoint) and the given field there."""
    dirs = network_directions(V, lattice)
    res = {}
    for fam in (1, 2):
        mids, vecs = dirs[fam]
        cp = surface.project_batch(mids)
        n = implicit_normal(cp)
        vt = vecs - np.einsum("ni,ni->n", vecs, n)[:, None] * n
        U, W = field_fn(cp[:, 0], cp[:, 1])
        target = U if fam == 1 else W
        ang = line_angle_deg(vt, target)
        res[f"family{fam}_mean_deg"] = float(ang.mean())
        res[f"family{fam}_max_deg"] = float(ang.max())
    return res


def network_conjugacy(V: np.ndarray, F: np.ndarray, surface: ImplicitSaddleSurface) -> ConjugacyReport:
    """Conjugacy residual of each quad's own discrete edge directions at the
    closest surface point of its centroid."""
    p = V[F]
    a_ = 0.5 * ((p[:, 1] - p[:, 0]) + (p[:, 2] - p[:, 3]))
    b_ = 0.5 * ((p[:, 3] - p[:, 0]) + (p[:, 2] - p[:, 1]))
    cp = surface.project_batch(p.mean(axis=1))
    return conjugacy_residual(cp, a_, b_)


def write_obj(path, V: np.ndarray, F: np.ndarray, comment: str = "") -> None:
    with open(path, "w") as fh:
        if comment:
            for line in comment.splitlines():
                fh.write(f"# {line}\n")
        for v in V:
            fh.write(f"v {v[0]:.17g} {v[1]:.17g} {v[2]:.17g}\n")
        for f in F:
            fh.write("f " + " ".join(str(int(i) + 1) for i in f) + "\n")


# ---------------------------------------------------------------------------
# Validity-qualified convergence (Codex review of Increment 01, finding 1)
# ---------------------------------------------------------------------------

def first_valid_reach(flatness_trace, valid_trace, target):
    """First trace index whose output is BOTH at or below the flatness target
    AND geometrically valid; None if no such iteration exists.

    The pre-registered comparison counted the first flatness crossing alone,
    which credited the direct candidate at iteration 26 although that mesh
    already failed all seven validity checks. Criterion 6 compares valid
    outputs, so an invalid crossing must not count as convergence."""
    if len(flatness_trace) != len(valid_trace):
        raise ValueError("flatness and validity traces must be the same length")
    for k, (f, ok) in enumerate(zip(flatness_trace, valid_trace)):
        if ok and f <= target:
            return k
    return None


def first_flatness_reach(flatness_trace, target):
    """The pre-registered (historical) rule: first crossing, validity ignored."""
    for k, f in enumerate(flatness_trace):
        if f <= target:
            return k
    return None


def convergence_winner(k_direct, k_field, tie_band):
    """Fewer iterations wins; within tie_band (relative) is a tie; a side
    that never reaches loses to one that does."""
    if k_direct is None and k_field is None:
        return "neither"
    if k_direct is None:
        return "field"
    if k_field is None:
        return "direct"
    if max(k_direct, k_field) == 0:
        return "tie"
    rel = (k_direct - k_field) / max(k_direct, k_field)
    if abs(rel) <= tie_band:
        return "tie"
    return "field" if rel > 0 else "direct"


def validity_gated_winner(score_winner, direct_valid, field_valid):
    """Gate a score comparison symmetrically on validity (Codex review,
    round 2): compare scores only if BOTH outputs are valid; if exactly one
    is valid, it wins regardless of the other's (possibly better-looking)
    score; if neither is valid, nobody wins."""
    if direct_valid and field_valid:
        return score_winner
    if direct_valid:
        return "direct"
    if field_valid:
        return "field"
    return "neither"
