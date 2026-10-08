#!/usr/bin/env python3
"""
Increment 01 evidence script: implicit saddle and conjugate-field experiment.

    python scripts/run_implicit_saddle.py          (from Cobra/)

Deterministic. Writes runs/implicit_saddle/{metrics.json, comparison.png,
geometry_3d.png, geometry.npz, *.obj}. Failures are recorded as failures in
metrics.json; the script never raises on a failed acceptance check, so the
artifacts of a failed run are always available for review.

PRE-REGISTRATION. Every fixture, threshold and solver budget below was fixed
before the direct-versus-field comparison was run for the first time, and
must not be tuned after seeing results (INCREMENT_01.md). Component-level
development checks (that the integrator reproduces the coordinate grid, that
the field solver reaches the brute-force optimum) were run beforehand; the
comparison itself was not.
"""
import dataclasses
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from facade_copilot.experiments import implicit_saddle as ex
from facade_copilot.planarize.guided_projection import GPConfig, GuidedProjection
from facade_copilot.rhino_io import boundary_loop_edges

OUT = ROOT / "runs" / "implicit_saddle"

# ============================ PRE-REGISTERED ================================
SURFACE_A = 0.25                       # F = z - a (x^2 - y^2), model units
DOMAIN = (-1.0, 1.0)                   # design domain in x and y
N_CELLS = 12                           # control grid 12 x 12 -> h = 1/6
H = (DOMAIN[1] - DOMAIN[0]) / N_CELLS  # nominal spacing for every network
FINE_NODES = 161                       # integration grid
FINE_EXTENT = 1.15                     # integration grid covers [-1.15, 1.15]^2
STRONG_WEIGHT = 100.0                  # along-curve rows vs scale rows
CHECK_GRID = 41                        # field statistics on a 41 x 41 grid
RNG_SEED = 20261005

TOL_DIFFGEO = 1e-10                    # criterion 2
TOL_FD_GRAD = 1e-8                     # finite-difference sanity only
TOL_FD_HESS = 1e-5
PERTURB_RMS_MIN = 1e-3                 # criterion 3
FIELD_REDUCTION_MIN = 100.0            # criterion 3
FLAT_TARGET_REL = 1e-8                 # criterion 5, x L
VALIDITY = ex.ValidityLimits()         # 0.25 h edge, 0.25 h^2 area, 1e-9 h^2 overlap
COMPARABLE_FACE_RATIO = 0.20           # supplied vs adjusted face counts
COMPARABLE_MIN_COVERAGE = 0.75
COMPARABLE_MAX_COVERAGE_DIFF = 0.10
TIE_BAND = 0.10                        # criterion 6: within 10% is a tie

# Identical budget and settings for direct and field-assisted planarization.
# Phase A: guided projection with fairness, soft proximity to the analytic
# surface and soft edge-length targets (anti-collapse). Phase B: the paper's
# own final rule -- no fairness -- here also without proximity, so the last
# iterations are a minimal-movement projection onto the planarity manifold.
# Boundary vertices of each network glide on that network's own initial
# outline in both phases (hard rows), so the domain cannot shrink.
PHASE_A = GPConfig(max_iters=20, epsilon=1e-3, w_planarity=1.0, w_unit_normal=1.0,
                   w_boundary=1.0, w_proximity=0.5, eps_fair=0.05, fair_decay=0.8,
                   w_edge_length=1.0, w_edge_target=0.5, tol_planarity=1e-13)
PHASE_B = GPConfig(max_iters=40, epsilon=1e-3, w_planarity=1.0, w_unit_normal=1.0,
                   w_boundary=1.0, w_proximity=0.0, eps_fair=0.0, fair_decay=1.0,
                   w_edge_length=0.0, w_edge_target=0.0, tol_planarity=1e-13)
# ============================================================================


def jsonable(o):
    if isinstance(o, dict):
        return {k: jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else (str(v))
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    return o


def stats(a):
    a = np.asarray(a, float)
    return dict(mean=float(a.mean()), p95=float(np.percentile(a, 95)), max=float(a.max()))


def point_to_polyline(P, segs):
    P0, P1 = segs[:, 0], segs[:, 1]
    D = P1 - P0
    den = np.maximum(np.einsum("ij,ij->i", D, D), 1e-300)
    t = np.clip(np.einsum("bsj,sj->bs", P[:, None, :] - P0[None], D) / den, 0, 1)
    proj = P0[None] + t[:, :, None] * D[None]
    return np.sqrt(np.einsum("bsj,bsj->bs", proj - P[:, None], proj - P[:, None]).min(1))


# ---------------------------------------------------------------------------
def check_differential_geometry():
    """Criterion 2: implicit quantities from F versus the independent analytic
    parameterization, plus the handling of flat points and dependent pairs."""
    g = np.linspace(DOMAIN[0], DOMAIN[1], CHECK_GRID)
    X, Y = np.meshgrid(g, g, indexing="ij")
    x, y = X.ravel(), Y.ravel()
    P = ex.S_point(x, y, SURFACE_A)
    Sx, Sy, *_ = ex.S_derivatives(x, y, SURFACE_A)
    grad = ex.F_grad(P, SURFACE_A)
    gn = np.linalg.norm(grad, axis=1)
    on_surface = float(np.abs(ex.F_value(P, SURFACE_A)).max())
    tang = float(max(np.abs(np.einsum("ni,ni->n", grad, Sx) / (gn * np.linalg.norm(Sx, axis=1))).max(),
                     np.abs(np.einsum("ni,ni->n", grad, Sy) / (gn * np.linalg.norm(Sy, axis=1))).max()))
    normal_diff = float(np.abs(ex.implicit_normal(P, SURFACE_A) - ex.param_normal(x, y, SURFACE_A)).max())
    rng = np.random.default_rng(RNG_SEED)
    cu = np.vstack([rng.normal(size=(len(x), 2)), np.tile([1, 0], (len(x), 1)), np.tile([0, 1], (len(x), 1))])
    cw = np.vstack([rng.normal(size=(len(x), 2)), np.tile([0, 1], (len(x), 1)), np.tile([0, 1], (len(x), 1))])
    xx, yy, PP = np.tile(x, 3), np.tile(y, 3), np.vstack([P, P, P])
    Sxx, Syy, *_ = ex.S_derivatives(xx, yy, SURFACE_A)
    U = cu[:, :1] * Sxx + cu[:, 1:] * Syy
    W = cw[:, :1] * Sxx + cw[:, 1:] * Syy
    km = ex.kappa_max(PP, SURFACE_A)
    II_diff = float(np.abs((ex.implicit_II(PP, U, W, SURFACE_A) - ex.param_II(xx, yy, cu, cw, SURFACE_A))
                           / (km * np.linalg.norm(U, axis=1) * np.linalg.norm(W, axis=1))).max())
    control = ex.conjugacy_residual(P, Sx, Sy, SURFACE_A).stats()

    # finite-difference sanity of the analytic derivatives (not the 1e-10 test)
    eps = 1e-5
    E = np.eye(3)
    fd_grad = np.stack([(ex.F_value(P + eps * E[k], SURFACE_A) - ex.F_value(P - eps * E[k], SURFACE_A)) / (2 * eps)
                        for k in range(3)], 1)
    fd_grad_err = float(np.abs(fd_grad - grad).max())
    p0 = P[:50]
    Hfd = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            Hfd[i, j] = np.max(np.abs(
                (ex.F_value(p0 + eps * (E[i] + E[j]), SURFACE_A) - ex.F_value(p0 + eps * (E[i] - E[j]), SURFACE_A)
                 - ex.F_value(p0 - eps * (E[i] - E[j]), SURFACE_A) + ex.F_value(p0 - eps * (E[i] + E[j]), SURFACE_A))
                / (4 * eps * eps) - ex.F_hess(SURFACE_A)[i, j]))
    fd_hess_err = float(Hfd.max())

    # conjugate control is NOT principal alignment away from the axes
    Wm, t1, t2, N = ex.shape_operator_2x2(P, SURFACE_A)
    _, evec = np.linalg.eigh(Wm)
    prin = evec[:, 0, :1] * t1 + evec[:, 1, :1] * t2
    ang_to_principal = ex.line_angle_deg(Sx, prin)
    ang_to_principal = np.minimum(ang_to_principal, 90 - ang_to_principal)

    # handling: flat surface (a = 0) and dependent directions
    flat_rep = ex.conjugacy_residual(ex.S_point(x, y, 0.0), Sx * [1, 1, 0], Sy * [1, 1, 0], 0.0).stats()
    dep_rep = ex.conjugacy_residual(P, Sx, Sx + 1e-3 * Sy, SURFACE_A).stats()

    checks = dict(
        on_surface=on_surface <= TOL_DIFFGEO,
        tangency=tang <= TOL_DIFFGEO,
        normals_agree=normal_diff <= TOL_DIFFGEO,
        second_fundamental_form_agrees=II_diff <= TOL_DIFFGEO,
        conjugate_control_residual=control["max"] <= TOL_DIFFGEO,
        fd_gradient_sanity=fd_grad_err <= TOL_FD_GRAD,
        fd_hessian_sanity=fd_hess_err <= TOL_FD_HESS,
        flat_points_reported_not_divided=(flat_rep["n_flat"] == flat_rep["n_points"]
                                          and flat_rep["max"] == 0.0),
        dependent_pairs_flagged=(dep_rep["n_dependent"] == dep_rep["n_points"]),
    )
    return dict(
        values=dict(max_abs_F_on_S=on_surface, max_tangency=tang, max_normal_diff=normal_diff,
                    max_II_relative_diff=II_diff, control_residual=control,
                    fd_grad_max_err=fd_grad_err, fd_hess_max_err=fd_hess_err,
                    coordinate_vs_principal_angle_deg=stats(ang_to_principal),
                    flat_surface_handling=flat_rep, dependent_pair_handling=dep_rep),
        checks=checks, passed=all(checks.values()))


def check_field(adjust_fn):
    """Criterion 3: the supplied pair is far from conjugate; adjustment
    reduces the RMS defect by >= 100x. Also intent change and smoothness."""
    g = np.linspace(DOMAIN[0], DOMAIN[1], CHECK_GRID)
    X, Y = np.meshgrid(g, g, indexing="ij")
    x, y = X.ravel(), Y.ravel()
    P = ex.S_point(x, y, SURFACE_A)
    D1, D2 = ex.supplied_field(x, y, SURFACE_A)
    adj = adjust_fn(P, D1, D2)
    sup = ex.conjugacy_residual(P, D1, D2, SURFACE_A).stats()
    out = ex.conjugacy_residual(P, adj.U, adj.W, SURFACE_A).stats()
    reduction = sup["rms"] / out["rms"] if out["rms"] > 0 else float("inf")
    ch1 = ex.line_angle_deg(adj.U, D1)
    ch2 = ex.line_angle_deg(adj.W, D2)
    sep = ex.line_angle_deg(adj.U, adj.W)

    def jumps(Uf):
        G = Uf.reshape(CHECK_GRID, CHECK_GRID, 3)
        a1 = ex.line_angle_deg(G[1:].reshape(-1, 3), G[:-1].reshape(-1, 3))
        a2 = ex.line_angle_deg(G[:, 1:].reshape(-1, 3), G[:, :-1].reshape(-1, 3))
        return float(max(a1.max(), a2.max()))

    checks = dict(supplied_defect_nontrivial=sup["rms"] >= PERTURB_RMS_MIN,
                  defect_reduced_100x=reduction >= FIELD_REDUCTION_MIN,
                  no_point_without_valid_pair=int(adj.no_valid_pair.sum()) == 0)
    return dict(values=dict(
        supplied_residual=sup, adjusted_residual=out, rms_reduction_factor=reduction,
        intent_change_family1_deg=stats(ch1), intent_change_family2_deg=stats(ch2),
        adjusted_family_separation_deg=dict(min=float(sep.min()), max=float(sep.max())),
        neighbour_jump_supplied_deg=dict(family1=jumps(D1), family2=jumps(D2)),
        neighbour_jump_adjusted_deg=dict(family1=jumps(adj.U), family2=jumps(adj.W)),
        n_flat=int(adj.flat.sum()), n_no_valid_pair=int(adj.no_valid_pair.sum())),
        checks=checks, passed=all(checks.values()))


def describe(net, V, surface, L, target_field, supplied_fn, segs0=None, V_pre=None, cov_pre=None):
    flat = ex.face_flatness(V, net.F)
    validity = ex.network_validity(V, net.F, net.h, surface, VALIDITY, DOMAIN)
    conj = ex.network_conjugacy(V, net.F, surface).stats()
    dev = surface.distance(V)
    cen = surface.distance(V[net.F].mean(axis=1))
    d = dict(
        n_vertices=int(len(V)), n_faces=int(len(net.F)),
        flatness_abs=stats(flat), flatness_rel_L=stats(flat / L),
        validity=validity,
        accepted_pq=bool(validity["valid"] and flat.max() <= FLAT_TARGET_REL * L),
        discrete_conjugacy=conj,
        surface_deviation_vertices_abs=stats(dev), surface_deviation_vertices_rel_L=stats(dev / L),
        surface_deviation_face_centroids_abs=stats(cen),
        fairness=ex.network_fairness(V, net.lattice, net.h),
        direction_error_vs_own_field_deg=ex.direction_error_deg(V, net.lattice, target_field, surface),
        direction_error_vs_supplied_intent_deg=ex.direction_error_deg(V, net.lattice, supplied_fn, surface),
    )
    if segs0 is not None:
        bv = np.unique(boundary_loop_edges(net.F).ravel())
        d["boundary_max_distance_from_initial_outline"] = float(point_to_polyline(V[bv], segs0).max())
        d["boundary_max_vertex_displacement"] = float(np.linalg.norm(V[bv] - V_pre[bv], axis=1).max())
        d["displacement_over_h"] = stats(np.linalg.norm(V - V_pre, axis=1) / net.h)
        d["coverage_change"] = (validity["coverage"] - cov_pre
                                if isinstance(validity["coverage"], float) and np.isfinite(validity["coverage"])
                                else float("nan"))
    return d


def run_budget(net, surface, trace=True):
    mesh = net.quad_mesh()
    be = boundary_loop_edges(mesh.F)
    segs = np.stack([mesh.V[be[:, 0]], mesh.V[be[:, 1]]], axis=1)
    t0 = time.perf_counter()
    gpA = GuidedProjection(mesh, surface, PHASE_A, boundary_segments=segs)
    VA = gpA.solve(mesh.V)
    gpB = GuidedProjection(net.quad_mesh(VA), None, PHASE_B, boundary_segments=segs)
    VB = gpB.solve(VA)
    runtime = time.perf_counter() - t0
    out = dict(V=VB, segs=segs, runtime_s=runtime, iters_A=len(gpA.history), iters_B=len(gpB.history),
               solver_reported_final_planarity=float(gpB.history[-1].max_planarity)
               if gpB.history else float("nan"))
    if trace:
        # independent flatness AND geometric validity after k iterations: the
        # same algorithm truncated. Validity is recorded at every iteration
        # so convergence can be credited only to valid outputs (criterion 6).
        def measure(Vk):
            v = ex.network_validity(Vk, net.F, net.h, surface, VALIDITY, DOMAIN)
            return float(ex.face_flatness(Vk, net.F).max()), bool(v["valid"])
        tr, va = [], []
        f0, v0 = measure(mesh.V)
        tr.append(f0); va.append(v0)
        for k in range(1, PHASE_A.max_iters + 1):
            g = GuidedProjection(net.quad_mesh(), surface, dataclasses.replace(PHASE_A, max_iters=k),
                                 boundary_segments=segs)
            f, v = measure(g.solve(mesh.V)); tr.append(f); va.append(v)
        for k in range(1, PHASE_B.max_iters + 1):
            g = GuidedProjection(net.quad_mesh(VA), None, dataclasses.replace(PHASE_B, max_iters=k),
                                 boundary_segments=segs)
            f, v = measure(g.solve(VA)); tr.append(f); va.append(v)
        out["trace_max_flatness"] = tr
        out["trace_valid"] = va
    return out


def first_reach(trace, target):
    return ex.first_flatness_reach(trace, target)


def compare_validity_qualified(direct, field, L):
    """Criterion 6 as the spec states it: among VALID outputs. Corrects the
    pre-registered convergence axis, which credited an invalid crossing
    (Codex review, finding 1). Thresholds, budgets and the other axes are
    unchanged; only the convergence axis now requires validity at the
    crossing iteration. Fidelity and intent are gated symmetrically on the
    validity of both final outputs (Codex review, round 2)."""
    tgt = FLAT_TARGET_REL * L
    kd = ex.first_valid_reach(direct["trace_max_flatness"], direct["trace_valid"], tgt)
    kf = ex.first_valid_reach(field["trace_max_flatness"], field["trace_valid"], tgt)
    acc_d, acc_f = direct["post"]["accepted_pq"], field["post"]["accepted_pq"]
    conv = ex.convergence_winner(kd, kf, TIE_BAND)
    hist = compare(direct, field, L)
    vd, vf = bool(direct["post"]["validity"]["valid"]), bool(field["post"]["validity"]["valid"])
    fid = ex.validity_gated_winner(hist["surface_fidelity_winner"], vd, vf)
    intent = ex.validity_gated_winner(hist["intent_retention_winner"], vd, vf)
    adds_value = bool(acc_f and ((not acc_d) or conv == "field" or fid == "field"))
    return dict(direct_accepted=acc_d, field_accepted=acc_f,
                iterations_to_valid_target=dict(direct=kd, field=kf),
                n_valid_iterations=dict(direct=int(sum(direct["trace_valid"])),
                                        field=int(sum(field["trace_valid"]))),
                convergence_winner=conv,
                convergence_basis="first iteration that is both at or below the flatness target and valid",
                surface_fidelity_winner=fid, intent_retention_winner=intent,
                field_adds_value=adds_value,
                proceed_to_real_facade_recommended=adds_value,
                final_output_valid=dict(direct=vd, field=vf),
                note=("Every axis is gated symmetrically on validity: scores are compared "
                      "only if both outputs are valid; a sole valid output wins; if neither "
                      "is valid the axis is 'neither'. Acceptance and field_adds_value use "
                      "the same rule as the historical comparison, so the verdict is unchanged."))


def compare(direct, field, L):
    """HISTORICAL. Criterion 6 decision rule exactly as pre-registered. Its
    convergence axis counts flatness crossings without validity; kept
    verbatim for the record, superseded by compare_validity_qualified."""
    def axis(a, b, lower_better=True):
        if a is None and b is None:
            return "neither"
        if a is None:
            return "field"
        if b is None:
            return "direct"
        if max(abs(a), abs(b)) == 0:
            return "tie"
        rel = (a - b) / max(abs(a), abs(b))
        if abs(rel) <= TIE_BAND:
            return "tie"
        return "field" if (rel > 0) == lower_better else "direct"

    tgt = FLAT_TARGET_REL * L
    kd, kf = first_reach(direct["trace_max_flatness"], tgt), first_reach(field["trace_max_flatness"], tgt)
    if kd is None and kf is None:
        conv = axis(direct["trace_max_flatness"][-1], field["trace_max_flatness"][-1])
        conv_basis = "final max flatness (neither reached the target)"
    else:
        conv = axis(kd, kf)
        conv_basis = "iterations to reach the flatness target"
    fid = axis(direct["post"]["surface_deviation_vertices_abs"]["max"],
               field["post"]["surface_deviation_vertices_abs"]["max"])
    dd = direct["post"]["direction_error_vs_supplied_intent_deg"]
    df = field["post"]["direction_error_vs_supplied_intent_deg"]
    intent = axis(0.5 * (dd["family1_mean_deg"] + dd["family2_mean_deg"]),
                  0.5 * (df["family1_mean_deg"] + df["family2_mean_deg"]))
    acc_d, acc_f = direct["post"]["accepted_pq"], field["post"]["accepted_pq"]
    adds_value = bool(acc_f and ((not acc_d) or conv == "field" or fid == "field"))
    return dict(direct_accepted=acc_d, field_accepted=acc_f,
                iterations_to_target=dict(direct=kd, field=kf),
                convergence_winner=conv, convergence_basis=conv_basis,
                surface_fidelity_winner=fid, intent_retention_winner=intent,
                field_adds_value=adds_value,
                proceed_to_real_facade_recommended=adds_value,
                rule=("field_adds_value = field-assisted output accepted AND (direct not "
                      "accepted OR field wins convergence or surface fidelity by > "
                      f"{TIE_BAND:.0%}). Intent retention is reported, not gating."))


# ---------------------------------------------------------------------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()
    surface = ex.ImplicitSaddleSurface(SURFACE_A)
    L = ex.domain_diagonal(SURFACE_A, DOMAIN)
    print(f"L = {L:.6f}; flatness target = {FLAT_TARGET_REL * L:.3e}")

    dg = check_differential_geometry()
    print("criterion 2 (differential geometry):", "PASS" if dg["passed"] else "FAIL", dg["checks"])

    adjust_fn = lambda P, D1, D2: ex.adjust_to_conjugate(P, D1, D2, SURFACE_A)
    fc = check_field(adjust_fn)
    print("criterion 3 (field):", "PASS" if fc["passed"] else "FAIL",
          f"supplied rms {fc['values']['supplied_residual']['rms']:.3e} -> "
          f"adjusted rms {fc['values']['adjusted_residual']['rms']:.3e}")

    supplied_fn = lambda x, y: ex.supplied_field(x, y, SURFACE_A)

    def adjusted_fn(x, y):
        x = np.ravel(x); y = np.ravel(y)
        P = ex.S_point(x, y, SURFACE_A)
        D1, D2 = ex.supplied_field(x, y, SURFACE_A)
        a = adjust_fn(P, D1, D2)
        return a.U, a.W

    coord_fn = lambda x, y: ex.coordinate_field(x, y, SURFACE_A)

    t0 = time.perf_counter()
    control = ex.coordinate_network(N_CELLS, DOMAIN, SURFACE_A)
    supplied = ex.integrate_network("supplied_network",
                                    ex.sample_field(supplied_fn, FINE_NODES, FINE_EXTENT), H,
                                    DOMAIN, STRONG_WEIGHT, SURFACE_A)
    adjusted = ex.integrate_network("field_adjusted_network",
                                    ex.sample_field(adjusted_fn, FINE_NODES, FINE_EXTENT), H,
                                    DOMAIN, STRONG_WEIGHT, SURFACE_A)
    t_int = time.perf_counter() - t0
    nets = dict(control=(control, coord_fn), supplied=(supplied, supplied_fn), adjusted=(adjusted, adjusted_fn))

    pre = {k: describe(n, n.V, surface, L, f, supplied_fn) for k, (n, f) in nets.items()}
    for k in pre:
        pre[k]["integration_meta"] = nets[k][0].meta
    print(f"integration {t_int:.1f}s; faces: " +
          ", ".join(f"{k}={pre[k]['n_faces']}" for k in pre))

    # criterion 4: network validity + comparability
    ps, pa = pre["supplied"], pre["adjusted"]
    cs, ca = ps["validity"]["coverage"], pa["validity"]["coverage"]
    comparable = dict(
        face_count_ratio=abs(ps["n_faces"] - pa["n_faces"]) / max(ps["n_faces"], pa["n_faces"]),
        coverage_supplied=cs, coverage_adjusted=ca)
    comparable["passed"] = bool(
        comparable["face_count_ratio"] <= COMPARABLE_FACE_RATIO
        and np.isfinite(cs) and np.isfinite(ca)
        and cs >= COMPARABLE_MIN_COVERAGE and ca >= COMPARABLE_MIN_COVERAGE
        and abs(cs - ca) <= COMPARABLE_MAX_COVERAGE_DIFF)
    crit4 = dict(control_valid=pre["control"]["validity"]["valid"],
                 supplied_valid=ps["validity"]["valid"], adjusted_valid=pa["validity"]["valid"],
                 comparable=comparable["passed"])
    print("criterion 4 (networks):", crit4)

    # planarization, identical budgets
    runs = {}
    for k in ("control", "supplied", "adjusted"):
        n, f = nets[k]
        r = run_budget(n, surface, trace=True)
        r["post"] = describe(n, r["V"], surface, L, f, supplied_fn,
                             segs0=r["segs"], V_pre=n.V, cov_pre=pre[k]["validity"]["coverage"])
        runs[k] = r
        print(f"  {k:9s}: {r['iters_A']}+{r['iters_B']} its, {r['runtime_s']:.2f}s, "
              f"max flatness/L = {r['post']['flatness_rel_L']['max']:.3e}, "
              f"valid = {r['post']['validity']['valid']}, accepted = {r['post']['accepted_pq']}")

    decision_hist = compare(runs["supplied"], runs["adjusted"], L)
    decision = compare_validity_qualified(runs["supplied"], runs["adjusted"], L)
    print("criterion 6 (historical, as pre-registered):", decision_hist)
    print("criterion 6 (validity-qualified, current):", decision)

    # ---- geometry --------------------------------------------------------
    arrays = {}
    for k, (n, _) in nets.items():
        ex.write_obj(OUT / f"{k}_network.obj", n.V, n.F, f"Increment 01 {n.name} (pre-planarization)")
        ex.write_obj(OUT / f"{k}_planarized.obj", runs[k]["V"], n.F, f"Increment 01 {n.name} after the matched budget")
        arrays[f"{k}_F"] = n.F
        arrays[f"{k}_V_pre"] = n.V
        arrays[f"{k}_V_post"] = runs[k]["V"]
        arrays[f"{k}_lattice"] = n.lattice
    np.savez(OUT / "geometry.npz", **arrays)

    metrics = dict(
        increment="01 implicit saddle and conjugate-field experiment",
        preregistered=dict(
            surface=f"F = z - {SURFACE_A} (x^2 - y^2), model units",
            domain=list(DOMAIN), n_cells_control=N_CELLS, h=H, L=L,
            flat_target_abs=FLAT_TARGET_REL * L, fine_nodes=FINE_NODES, fine_extent=FINE_EXTENT,
            strong_weight=STRONG_WEIGHT, check_grid=CHECK_GRID, rng_seed=RNG_SEED,
            tol_diffgeo=TOL_DIFFGEO, perturb_rms_min=PERTURB_RMS_MIN,
            field_reduction_min=FIELD_REDUCTION_MIN, flat_target_rel=FLAT_TARGET_REL,
            validity=dataclasses.asdict(VALIDITY),
            comparable=dict(face_ratio=COMPARABLE_FACE_RATIO, min_coverage=COMPARABLE_MIN_COVERAGE,
                            max_coverage_diff=COMPARABLE_MAX_COVERAGE_DIFF),
            tie_band=TIE_BAND, phase_A=dataclasses.asdict(PHASE_A), phase_B=dataclasses.asdict(PHASE_B),
            boundary="each network's boundary vertices glide on its own initial outline (hard rows)",
            supplied_field="family1 = e_x rotated 0.45 + 0.12 sin(pi x/2) cos(pi y/2); "
                           "family2 = e_y rotated -0.15 + 0.10 cos(pi x/2) sin(pi y/2) (parameter plane, rad)"),
        criterion2_differential_geometry=dg,
        criterion3_field=fc,
        criterion4_networks=dict(checks=crit4, comparable=comparable, pre=pre,
                                 integration_seconds=t_int),
        criterion5_planarization={k: dict(iters_A=r["iters_A"], iters_B=r["iters_B"], runtime_s=r["runtime_s"],
                                          solver_reported_final_planarity=r["solver_reported_final_planarity"],
                                          trace_max_flatness=r["trace_max_flatness"],
                                          trace_valid=r["trace_valid"], post=r["post"])
                                  for k, r in runs.items()},
        criterion6_comparison=dict(
            current_validity_qualified=decision,
            historical_preregistered=dict(
                label=("HISTORICAL: the comparison exactly as pre-registered. Its "
                       "convergence axis credited the direct candidate at iteration 26, "
                       "which failed all seven validity checks. Superseded by "
                       "current_validity_qualified (Codex review, finding 1)."),
                **decision_hist)),
        total_seconds=time.perf_counter() - t_start,
    )
    (OUT / "metrics.json").write_text(json.dumps(jsonable(metrics), indent=2) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}/metrics.json")

    from facade_copilot.experiments.implicit_saddle_figures import render_all
    render_all(OUT, nets, pre, runs, L, FLAT_TARGET_REL, PHASE_A.max_iters, fc, decision, adjust_fn, SURFACE_A)
    print(f"done in {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()
