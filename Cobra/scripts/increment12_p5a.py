"""Increment 12, P5a: from a direction field to a quad mesh, then the frozen P1 solver.

Spec: INCREMENT_12_P5A_FIELD_TO_MESH.md (draft 6, frozen, Amendments 1 and 2). Twelve cases, each run once:
K (the known net) on T1-T5; C (curvature directions) on T2-T6 and the roof; B (curvature plus the roof's sides).
The ten public cases go in one folder, the two roof cases in a separate folder that stays local.

  python scripts/increment12_p5a.py --out runs/increment12_p5a_<date> --plan public
  python scripts/increment12_p5a.py --out runs/increment12_p5a_roof_<date> --plan roof
  python scripts/increment12_p5a.py --verify <folder>

Each stage runs in its own child process and is killed at its slot. The drivers are built by
scripts/exploratory/p5a/build.sh into runs/_tools/bin (git-ignored).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import increment09_preflight as pf  # noqa: E402
import increment10_comparison as cmp  # noqa: E402
import increment10b_p1b as p1b  # noqa: E402
from facade_copilot import field_mesh as fm  # noqa: E402
from facade_copilot import test_surfaces as ts  # noqa: E402
from facade_copilot.coverage import coverage_refinement, fixed_corner_conflicts, self_intersections  # noqa: E402
from facade_copilot.planarity import planarity_residuals, shape_state  # noqa: E402
from facade_copilot.planarize.constrained import (ConstrainedConfig, Problem, initial_normals,  # noqa: E402
                                                  solve_constrained)
from facade_copilot.planarize.tang_hybrid import fairness_measures  # noqa: E402

DRIVERS = ROOT / "scripts/exploratory/p5a"
BIN = ROOT / "runs/_tools/bin"
SLOTS = dict(field=120.0, integration=300.0, mesher=300.0, cleanup=60.0, solve=600.0)
SOLVE_ALLOWANCE_S = 660.0      # parent's elapsed time only; the solver itself stops at 600 s
OVERRUN = 1.1                  # a stage's elapsed time above its slot and within this factor is flagged
W_SMOOTH, W_ROSY = 1.0, 0.0
FLAT_GATE = 1e-10
RATIO_MAX = 1.5
TURN_MAX_DEG = 20.0
ANGLE_MIN_DEG = 30.0
W_FAIR = 1.0
FIXED_TOL_MM = 1e-9
CURVE_TOL_MM = 1.0
ORDER_TOL_MM = 1e-3
COVERED_MIN = 0.99
GAP_MAX_MM = 250.0
H_DIVISOR = 8
TRI_AREA_MIN = 1e-12           # m^2
COMPARE_REL = 1e-12            # replay: floats agree to this share of each array's largest magnitude
ROOF_EDGE = 2.5
ROOF_LIMITS = dict(edge_min=0.75, edge_max=4.0, departure_max=0.5, aspect_max=3.0)
INTERRUPTED_NOTE = "end time unknown: the running stage is charged its full slot (a conservative charge)"
EIGEN = ROOT / "runs/_tools/Directional/external/eigen"
NOTICES = ("COPYING.README", "COPYING.MPL2", "COPYING.APACHE", "COPYING.BSD", "COPYING.MINPACK")
GEOMETRIC = ("SOLVED", "QUALIFYING_ONLY", "NOT_SOLVED")
STATUSES = ("FIELD_ERROR", "FIELD_INDEX_ERROR", "INTEGRATION_ERROR", "SEAM_ERROR", "FOLDS", "MESHER_FAILED",
            "BOUNDARY_ERROR", "NO_CORNER", "SPLIT_ERROR", "TOPOLOGY_ERROR", "NO_QUADS", "IMPOSSIBLE_SETUP", "SOLVED",
            "QUALIFYING_ONLY", "NOT_SOLVED", "TIMEOUT", "INTERRUPTED", "ERROR")


class D0(ts.Graph):
    """A shallow paraboloid outside the case list: the tests' surface. Never evidence for a planned case."""
    id, name, character = "D0", "throwaway paraboloid", "dome-like"
    domain = (-6.0, 6.0, -6.0, 6.0)
    h = staticmethod(lambda x, y: (x * x + y * y) / 60)
    hx = staticmethod(lambda x, y: x / 30)
    hy = staticmethod(lambda x, y: y / 30)
    hxx = staticmethod(lambda x, y: np.full_like(x, 1 / 30))
    hxy = staticmethod(lambda x, y: np.zeros_like(x))
    hyy = staticmethod(lambda x, y: np.full_like(x, 1 / 30))


class RoofSurface(ts.Surface):
    """The private roof NURBS, in metres. Local only: nothing derived from it leaves its folder."""
    id, name, character = "roof", "the roof", "private"
    known = False

    def __init__(self):
        from increment07_tang_hybrid import roof_projectors
        self.R = cmp._reference()
        (u0, u1), (v0, v1) = self.R.domain
        self.domain = (u0, u1, v0, v1)
        self._project = roof_projectors(self.R)[0]

    def S(self, u, v):
        return self.R(u, v) * 1e-3

    def derivs(self, u, v):
        e = self.R._eval
        return tuple(e(u, v, a, b) * 1e-3 for a, b in ((1, 0), (0, 1), (2, 0), (1, 1), (0, 2)))

    def principal(self, u, v):
        fr = self.R.frame(u, v)
        return fr.k1 * 1e3, fr.k2 * 1e3, fr.d1, fr.d2

    def project(self, P):
        return self._project(np.atleast_2d(P))


_CACHE = {}


def surface(name):
    if name not in _CACHE:
        _CACHE[name] = D0() if name == "D0" else RoofSurface() if name == "roof" else ts.SURFACES[name]
    return _CACHE[name]


def limits(name):
    return dict(ROOF_LIMITS) if name == "roof" else ts.limits(surface(name))


def target_edge(name):
    s = surface(name)
    return ROOF_EDGE if name == "roof" else ts.median_edge(ts.known_grid(s), ts.faces())


def _case(field, name):
    return dict(id=f"{field}_{name}", field=field, surface=name)


PLANS = dict(public=[_case("K", t) for t in ("T1", "T2", "T3", "T4", "T5")] + [_case("C", t) for t in ("T2", "T3", "T4", "T5", "T6")],
             roof=[_case("C", "roof"), _case("B", "roof")],
             synthetic=[_case("K", "D0")])


def config(name):
    return ConstrainedConfig(w_fair=W_FAIR, angle_min_deg=ANGLE_MIN_DEG, length_ratio_max=RATIO_MAX, turn_max_deg=TURN_MAX_DEG,
                             circularity=False, blocking_limit=False, **limits(name))


def _plan_record(plan):
    return pf.jsonable(dict(plan=plan, cases=PLANS[plan], slots_s=SLOTS, solve_allowance_s=SOLVE_ALLOWANCE_S, overrun=OVERRUN,
                            limits={c["surface"]: limits(c["surface"]) for c in PLANS[plan]},
                            solver_config={c["surface"]: cmp._cfg(config(c["surface"])) for c in PLANS[plan]},
                            target_edge={c["surface"]: target_edge(c["surface"]) for c in PLANS[plan]},
                            field=dict(w_smooth=W_SMOOTH, w_rosy=W_ROSY, clarity_min=fm.CLARITY_MIN, grid_edge=fm.GRID_EDGE,
                                       jitter=fm.JITTER, jitter_seed=fm.JITTER_SEED),
                            stiffening=dict(rounds=fm.ROUNDS, factor=fm.STIFFEN, cap=fm.WEIGHT_CAP),
                            gates=dict(flat=FLAT_GATE, ratio_max=RATIO_MAX, turn_max_deg=TURN_MAX_DEG, angle_min_deg=ANGLE_MIN_DEG,
                                       w_fair=W_FAIR, fixed_tol_mm=FIXED_TOL_MM, curve_tol_mm=CURVE_TOL_MM,
                                       order_tol_mm=ORDER_TOL_MM, covered_min=COVERED_MIN, gap_max_mm=GAP_MAX_MM,
                                       h_divisor=H_DIVISOR, tri_area_min=TRI_AREA_MIN, compare_rel=COMPARE_REL)))


def _source_paths():
    return pf.source_files() + [ROOT / f"scripts/{n}" for n in ("increment07_tang_hybrid.py", "increment10_comparison.py", "increment10b_p1b.py",
                                                                 "increment12_p5a.py")] + sorted(p for p in DRIVERS.glob("*") if p.is_file())


# --- small file helpers -----------------------------------------------------------------------------

def _txt(path):
    return np.loadtxt(path, ndmin=2)


def _ints(path):
    """Whole numbers from a text file; an empty file is an empty array."""
    text = Path(path).read_text().split()
    return np.array([int(x) for x in text], np.int64)


def _triplets(path):
    with open(path) as f:
        shape = tuple(int(x) for x in f.readline().split())
    t = np.loadtxt(path, skiprows=1, ndmin=2)
    return shape, t[np.lexsort((t[:, 0], t[:, 1]))]


def _save_tri(path, tri):
    np.savez(path, V=tri.V, F=tri.F, UV=tri.UV, side=tri.side, corners=tri.corners, edge=tri.edge,
             edge_side=tri.edge_side, nu=tri.nu, nv=tri.nv)


def _load_tri(path):
    z = np.load(path)
    return fm.Triangulation(z["V"], z["F"], z["UV"], z["side"], z["corners"], z["edge"], z["edge_side"], int(z["nu"]), int(z["nv"]))


def _write_off(path, tri):
    with open(path, "w") as f:
        f.write(f"OFF\n{len(tri.V)} {len(tri.F)} 0\n")
        np.savetxt(f, tri.V, fmt="%.17g")
        np.savetxt(f, np.c_[np.full(len(tri.F), 3), tri.F], fmt="%d")


def _write_constraints(path, faces, vecs, weights):
    np.savetxt(path, np.c_[faces, vecs, weights], fmt=["%d", "%.17g", "%.17g", "%.17g", "%.17g"])


def _same(a, b):
    """The frozen replay rule: integer arrays identical, floats within 1e-12 of the larger array's largest magnitude."""
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.size == 0:
        return True
    if np.issubdtype(a.dtype, np.integer) or np.issubdtype(b.dtype, np.integer):     # whole numbers: both, and equal
        return bool(np.issubdtype(a.dtype, np.integer) and np.issubdtype(b.dtype, np.integer) and (a == b).all())
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        return False
    return bool(np.abs(a - b).max() <= COMPARE_REL * max(np.abs(a).max(), np.abs(b).max()))


# --- the stages (each its own child process) ----------------------------------------------------------

def stage_prepare(case, cdir):
    s = surface(case["surface"])
    tri = fm.triangulation(s)
    _save_tri(cdir / "triangulation.npz", tri)
    _write_off(cdir / "mesh.off", tri)
    _write_constraints(cdir / "constraints.txt", *fm.constraints(s, tri, case["field"]))
    pf.jdump(cdir / "prepare.json", prepare_record(case, tri))


def prepare_record(case, tri):
    diag = float(np.linalg.norm(tri.V.max(axis=0) - tri.V.min(axis=0)))
    return dict(target_edge=target_edge(case["surface"]), length_ratio=target_edge(case["surface"]) / diag,
                edges=len(fm.own_edges([], tri.F.tolist())), triangles=len(tri.F), vertices=len(tri.V), nu=tri.nu, nv=tri.nv)


def clean_mesh(case, tri, Vm, D, Fm):
    """Step 4 from the mesher's output, then step 5's input and set-up checks. A pure function of its inputs, so
    --verify replays it. Returns a dict; 'status' names any stop, and is None when the case may be solved. 'steps'
    keeps each stage's result, whatever happens later."""
    s, L = surface(case["surface"]), limits(case["surface"])
    faces = [[int(v) for v in r[:k]] for r, k in zip(Fm, D)]
    sides = {}
    for f in faces:
        sides[str(len(f))] = sides.get(str(len(f)), 0) + 1
    out = dict(status=None, why="", counts=dict(mesher_by_sides=sides), steps={})
    try:
        tags = fm.tag_boundary(s, tri, Vm)
        out["steps"].update(mesher_tag_side=tags.side, mesher_tag_corner=tags.corner, mesher_tag_run=tags.run)
        Vr, faces, tags, restored = fm.restore_corners(s, tri, Vm, faces, tags)
        out["counts"]["restored_corners"] = restored
        out["steps"].update(restored_positions=Vr, restored_faces_flat=np.array([v for f in faces for v in f], np.intp),
                            restored_faces_sides=np.array([len(f) for f in faces], np.intp))
        fm.check_boundary(tags, faces)
        P, UV = fm.place(s, tri, Vr, tags)
        out["steps"].update(placed_positions=P, placed_uv=UV)
        quads, tris, oq, ot, counts = fm.clean_faces(faces, P, L)
        out["counts"].update(counts)
        out["steps"].update(split_quads=np.array(quads, np.intp).reshape(-1, 4), split_tris=np.array(tris, np.intp).reshape(-1, 3),
                            split_origin_q=np.array(oq, np.intp), split_origin_t=np.array(ot, np.intp))
        fm.check_topology(s, quads, tris, P)
    except fm.NoCorner as e:
        return dict(out, status="NO_CORNER", why=str(e))
    except fm.BoundaryError as e:
        return dict(out, status="BOUNDARY_ERROR", why=str(e))
    except fm.SplitError as e:
        return dict(out, status="SPLIT_ERROR", why=str(e))
    except fm.NoQuads as e:
        return dict(out, status="NO_QUADS", why=str(e))
    except fm.TopologyError as e:
        return dict(out, status="TOPOLOGY_ERROR", why=str(e))
    V, Q, T, tg, UVc, old = fm.compact(P, quads, tris, tags, UV)
    if sorted(tg.corner[tg.corner >= 0].tolist()) != [0, 1, 2, 3]:
        return dict(out, status="NO_CORNER", why="a domain corner is used by no face")
    fixed, sliding, side_of = fm.fixed_and_sliding(len(V), Q, tg)
    chains = fm.chains(Q.tolist(), T.tolist(), tg)
    curves = [fm.side_curve(s, k) for k in range(4)]
    why = fm.setup_checks(V, Q.tolist(), T.tolist(), tg, fixed, curves, L["edge_min"],
                          lambda q: planarity_residuals(V, np.array([q]))["norm_max"] <= FLAT_GATE)
    out["counts"].update(quads=len(Q), triangles=len(T), vertices=len(V), fixed=len(fixed), sliding=len(sliding), chains=len(chains),
                         irregular=fm.irregular_vertices(Q.tolist() + T.tolist(), tg),
                         boundary_by_side=[int((tg.side == k).sum()) for k in range(4)])
    out["input"] = dict(V=V, Q=Q, T=T, UV=UVc, tag_side=tg.side, tag_corner=tg.corner, tag_run=tg.run, old=old, fixed=fixed,
                        sliding=sliding, side_of=side_of, origin_q=np.array(oq, np.intp), origin_t=np.array(ot, np.intp))
    out["chains"] = chains
    if why:
        return dict(out, status="IMPOSSIBLE_SETUP", why="; ".join(why))
    return out


def _save_clean(cdir, r):
    np.savez(cdir / "clean_steps.npz", **r["steps"])
    if "input" in r:
        np.savez(cdir / "solver_input.npz", **r["input"])
    pf.jdump(cdir / "clean.json", pf.jsonable(dict(status=r["status"], why=r["why"], counts=r["counts"], chains=r.get("chains"))))


def _mesher_output(rdir):
    return _txt(rdir / "mesh_vertices.txt"), np.loadtxt(rdir / "mesh_degrees.txt", dtype=int, ndmin=1), np.loadtxt(rdir / "mesh_faces.txt", dtype=int, ndmin=2)


def stage_clean(case, cdir, rdir):
    _save_clean(cdir, clean_mesh(case, _load_tri(cdir / "triangulation.npz"), *_mesher_output(rdir)))


def load_input(cdir):
    z = np.load(cdir / "solver_input.npz")
    return {k: z[k] for k in z.files}, json.loads((cdir / "clean.json").read_text())["chains"]


def _tags(inp):
    return fm.Tags(inp["tag_side"], inp["tag_corner"], inp["tag_run"])


def outline_projector(name, side_of):
    """Each sliding vertex to the nearest point of its own side's curve, through P1b's poly_nearest in millimetres."""
    s = surface(name)
    curves = [fm.side_curve(s, k) * 1e3 for k in range(4)]

    def proj(Pm):
        C, T = np.empty_like(Pm), np.empty_like(Pm)
        for k in range(4):
            m = side_of == k
            if m.any():
                c, t, _ = p1b.poly_nearest(Pm[m] * 1e3, curves[k])
                C[m], T[m] = c * 1e-3, t
        return C, T
    return proj


def stage_solve(case, cdir):
    inp, chains = load_input(cdir)
    name = case["surface"]
    s = surface(name)
    t0 = time.perf_counter()
    stamps, hit = [], [False]

    def progress(it, *a):
        stamps.append(round(time.perf_counter() - t0, 3))
        hit[0] = stamps[-1] >= SLOTS["solve"]              # the solver's own deadline; the numerics are untouched
        return not hit[0]

    res = solve_constrained(inp["V"], inp["Q"], chains, s.project, config(name), outline_ids=inp["sliding"],
                            outline_project=outline_projector(name, inp["side_of"]), fixed_ids=inp["fixed"], progress=progress, accept=None)
    secs = round(time.perf_counter() - t0, 2)
    np.savetxt(cdir / "final.txt", res.V, fmt="%.17g")
    pf.jdump(cdir / "solver.json", pf.jsonable(dict(p1b._solver_record(res, secs, stamps), deadline_hit=hit[0])))


# --- the gates (run again by --verify) ---------------------------------------------------------------

def rows_at(case, inp, chains, V):
    """Exact, outline and limit rows at V with fresh targets, from a Problem built as the solve builds it."""
    name = case["surface"]
    s, cfg = surface(name), config(name)
    Q, V0 = inp["Q"], inp["V"]
    N0, flipped = initial_normals(V0, Q, s.project(V0)[1][Q].mean(axis=1))
    Fw = Q[:, ::-1] if flipped else Q
    if flipped:
        N0, _ = initial_normals(V0, Fw, s.project(V0)[1][Fw].mean(axis=1))
    pb = Problem(V0, Fw, chains, cfg, inp["sliding"], nref=N0.copy(), triangle_faces=inp.get("triangle_faces"))
    Nv, _ = initial_normals(V, Fw, N0)
    x = np.concatenate([V.ravel(), Nv.ravel()])
    T, Ns = s.project(V)
    ps = s.project(pb.sample_points(V))
    Po, To = outline_projector(name, inp["side_of"])(V[pb.outline_ids])
    a = np.cross(To, Ns[pb.outline_ids])
    a /= np.linalg.norm(a, axis=1)[:, None]
    _, c = pb.eq(x, (Po, (a, Ns[pb.outline_ids])))
    _, g = pb.lim(x, (T, Ns, np.ones(len(V), bool)), (ps[0], ps[1], np.ones(len(ps[0]), bool)), Ns)
    core = float(np.abs(c[:pb.n_eq_core]).max())
    out = float(np.abs(c[pb.n_eq_core:]).max()) if len(c) > pb.n_eq_core else 0.0
    return dict(core=core, outline=out, min_limit=float(g.min()), broken=int((g < -cfg.limit_slack).sum()), winding_flipped=bool(flipped),
                ok=bool(core <= cfg.tol_feasible and out <= cfg.tol_feasible and g.min() >= -cfg.limit_slack))


def judge(case, inp, chains, V, tri):
    """Every gate at V (metres), from the saved start. Returns (measures, gates, coverage)."""
    name = case["surface"]
    s, L = surface(name), limits(name)
    Q, T, V0 = inp["Q"], inp["T"], inp["V"]
    Nref = initial_normals(V0, Q, s.project(V0)[1][Q].mean(axis=1))[0]
    ok, why = shape_state(V, Q, Nref, L["edge_min"], ANGLE_MIN_DEG)
    E = fm.own_edges(Q.tolist(), [])
    le = np.linalg.norm(V[E[:, 1]] - V[E[:, 0]], axis=1)
    fair = fairness_measures(V, chains, normals=s.project(V)[1]) if chains else None
    m = dict(flatness=float(planarity_residuals(V, Q)["norm_max"]), invalid=int((~ok).sum()), invalid_reasons=why,
             edge_min=float(le.min()), edge_max=float(le.max()), aspect_max=ts.panel_aspect(V, Q), departure_max=ts.departure(s, V, Q),
             length_ratio_max=fair["length_ratio_max"] if fair else None, turn_within_surface_deg_max=fair["geodesic_turn_deg_max"] if fair else None,
             turn_3d_deg_max=fair["turn_deg_max"] if fair else None)
    g = dict(flatness=m["flatness"] <= FLAT_GATE, valid=m["invalid"] == 0, edges=L["edge_min"] <= m["edge_min"] and m["edge_max"] <= L["edge_max"],
             aspect=m["aspect_max"] <= L["aspect_max"], departure=m["departure_max"] <= L["departure_max"])
    if fair:
        g.update(length_ratio=m["length_ratio_max"] <= RATIO_MAX, turning=m["turn_within_surface_deg_max"] <= TURN_MAX_DEG)
    # fixed and sliding vertices, side order
    moved = np.linalg.norm(V[inp["fixed"]] - V0[inp["fixed"]], axis=1).max() * 1e3
    tags = _tags(inp)
    curves = [fm.side_curve(s, k) * 1e3 for k in range(4)]
    Vmm = V * 1e3
    steps, dist = [], [0.0]
    for k in range(4):
        order = fm.side_order(tags, k)
        steps.append(float(np.diff(p1b.poly_nearest(Vmm[order], curves[k])[2]).min()))
        ids = inp["sliding"][inp["side_of"] == k]
        if len(ids):
            dist.append(float(np.linalg.norm(p1b.poly_nearest(Vmm[ids], curves[k])[0] - Vmm[ids], axis=1).max()))
    m.update(fixed_moved_mm=float(moved), curve_distance_max_mm=max(dist), order_min_step_mm=min(steps))
    g.update(fixed=moved <= FIXED_TOL_MM, curve_distance=max(dist) <= CURVE_TOL_MM, order=min(steps) > ORDER_TOL_MM)
    # all faces
    tp = V[T]
    if len(T):
        n3 = np.cross(tp[:, 1] - tp[:, 0], tp[:, 2] - tp[:, 0])
        Ns = s.project(tp.mean(axis=1))[1]
        area = 0.5 * np.linalg.norm(n3, axis=1)
        m.update(triangle_area_min=float(area.min()), triangle_facing_min=float((n3 * Ns).sum(axis=1).min()))
        g.update(triangle_area=area.min() > TRI_AREA_MIN, triangle_facing=(n3 * Ns).sum(axis=1).min() > 0)
    Tc, _ = fm.faces_as_triangles(Q.tolist(), T.tolist())
    nx = int(len(self_intersections(Vmm, Tc)))
    m.update(crossings=nx, crossings_scope="coverage.self_intersections: skips pairs that share a vertex and coplanar overlaps")
    g.update(finite=bool(np.isfinite(V).all()), no_crossings=nx == 0)
    # coverage: h from the start's own edges, reach from the final's own edges
    Eo = fm.own_edges(Q.tolist(), T.tolist())
    h = float(np.median(np.linalg.norm(V0[Eo[:, 1]] - V0[Eo[:, 0]], axis=1))) * 1e3 / H_DIVISOR
    reach = float(np.linalg.norm(Vmm[Eo[:, 1]] - Vmm[Eo[:, 0]], axis=1).max())
    cov = coverage_refinement(Vmm, Tc, tri.V * 1e3, tri.F, 4 * h, levels=3, reach=reach)
    fin = cov["final"]
    m.update(h_mm=h, reach_mm=reach, covered_fraction=fin["covered_fraction"], gap_max_mm=fin["gap_max"])
    g.update(coverage=bool(fin["covered_fraction"] >= COVERED_MIN and fin["gap_max"] <= GAP_MAX_MM))
    dd = ts.diagonal_distance(V, Q)
    m.update(diagonal=[None if not np.isfinite(x) else float(x) for x in dd], valid=[bool(x) for x in ok],
             invalid_panels=[int(i) for i in np.flatnonzero(~ok)],
             diagonal_max=None if not np.isfinite(dd).any() else float(np.nanmax(dd)))
    return pf.jsonable(m), {k: bool(v) for k, v in g.items()}, pf.jsonable(cov)


def label_from(solver_qualifying, gates):
    if solver_qualifying and all(gates.values()):
        return "SOLVED"
    return "QUALIFYING_ONLY" if solver_qualifying else "NOT_SOLVED"


def qualifying_recheck(case, inp, chains, V):
    rows = rows_at(case, inp, chains, V)
    moved = np.linalg.norm(V[inp["fixed"]] - inp["V"][inp["fixed"]], axis=1).max() * 1e3
    return bool(rows["ok"] and planarity_residuals(V, inp["Q"])["norm_max"] <= FLAT_GATE and moved <= FIXED_TOL_MM), rows


# --- one case: the stages in order, each timed and killed at its slot --------------------------------

def _child(case, stage, cdir, plan, extra=()):
    return [sys.executable, str(Path(__file__).resolve()), "--stage", stage, "--case", case["id"], "--plan", plan,
            "--case-dir", str(cdir), *extra]


def _run(cmd, cap, log):
    """Run to completion or kill at cap. Returns (return code or None on timeout, elapsed s)."""
    t0 = time.perf_counter()
    with open(log, "a") as f:
        try:
            p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=max(cap, 0.001))
            return p.returncode, time.perf_counter() - t0
        except subprocess.TimeoutExpired:
            return None, time.perf_counter() - t0


class Stages:
    """Each stage's start and end, written as they happen, so an interrupted run can still be charged honestly."""

    def __init__(self, cdir):
        self.path, self.done_list = cdir / "stages.jsonl", []

    def _log(self, **e):
        with open(self.path, "a") as f:
            f.write(json.dumps(e) + "\n")

    def begin(self, name):
        self._log(event="start", stage=name)

    def end(self, name, seconds, status="ok", rc=None):
        rec = dict(stage=name, status=status, seconds=round(seconds, 3), rc=rc)
        self._log(event="end", **rec)
        self.done_list.append(rec)


def _round(raw, cdir, r, weights, ratio, st):
    """One stiffening round. Integration and the mesher have their own slots; the marker file separates them, and it
    says whether this round goes on to the mesher at all. Returns (round folder, return code, what was killed)."""
    rdir = cdir / "rounds" / f"r{r:02d}"
    rdir.mkdir(parents=True)
    np.savetxt(rdir / "weights.txt", weights, fmt="%.17g")
    marker = rdir / "integrated.done"
    t0 = time.perf_counter()
    st.begin("integration")
    t_int, meshing = None, False

    def seen(now):
        nonlocal t_int, meshing
        t_int = now
        st.end("integration", now)
        parts = marker.read_text().split()
        meshing = int(parts[1]) + int(parts[3]) == 0
        if meshing:
            st.begin("mesher")

    with open(rdir / "log.txt", "w") as f:
        p = subprocess.Popen([str(BIN / "field_to_mesh"), str(cdir / "mesh.off"), str(raw), str(rdir / "weights.txt"),
                              repr(float(ratio)), str(rdir)], stdout=f, stderr=subprocess.STDOUT)
        while p.poll() is None:
            now = time.perf_counter() - t0
            if t_int is None and marker.exists():
                seen(now)
            if now > (SLOTS["integration"] if t_int is None else t_int + SLOTS["mesher"]):
                p.kill()
                p.wait()
                if t_int is None:
                    st.end("integration", now, "timeout")
                    return rdir, None, "integration"
                st.end("mesher", now - t_int, "timeout")
                return rdir, None, "mesher"
            time.sleep(0.02)
    now = time.perf_counter() - t0
    if t_int is None:
        if marker.exists():
            seen(now)
        else:
            st.end("integration", now, "error", p.returncode)
    if meshing:
        st.end("mesher", now - t_int, "ok" if p.returncode == 0 else "failed", p.returncode)
    return rdir, p.returncode, None


def _function_problem(corners, n):
    """Why saved corner functions cannot be fold-checked, in the words the case records; None when they can."""
    try:
        if len(corners) != n:
            raise fm.ParamError(f"{len(corners)} rows of functions for {n} triangles")
        fm.fold_count(corners)
    except fm.ParamError as e:
        return str(e)
    return None


def _fault(case, cdir, rec, e):
    """A fault in the parent is a recorded stop. The stage it interrupted is ended here and counts its full slot; the
    rounds already recorded are kept."""
    log = cdir / "stages.jsonl"
    events = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    with open(log, "a") as f:
        if not events:
            f.write(json.dumps(dict(event="start", stage="field")) + "\n")
            events = [dict(event="start", stage="field")]
        if events[-1]["event"] == "start":
            f.write(json.dumps(dict(event="end", stage=events[-1]["stage"], status="error", seconds=SLOTS[events[-1]["stage"]], rc=None)) + "\n")
    rec = dict(rec or dict(id=case["id"], field=case["field"], surface=case["surface"], rounds=[]), stages=_stages_from_log(cdir), status="ERROR",
               why=f"{events[-1]['stage']}: {type(e).__name__}: {e}")
    pf.jdump(cdir / "case.json", pf.jsonable(rec))
    return rec


def run_case(case, cdir, plan):
    """All stages of one case. Returns the case record (also written to case.json)."""
    rec = dict(id=case["id"], field=case["field"], surface=case["surface"], stages=[], rounds=[], status=None, why="")
    try:
        return _run_stages(case, cdir, plan, rec)
    except Exception as e:
        return _fault(case, cdir, rec, e)


def _run_stages(case, cdir, plan, rec):
    st = Stages(cdir)
    rec["stages"] = st.done_list

    def stop(status, why=""):
        rec.update(status=status, why=why)
        pf.jdump(cdir / "case.json", pf.jsonable(rec))
        return rec

    st.begin("field")
    rc, t = _run(_child(case, "prepare", cdir, plan), SLOTS["field"], cdir / "log.txt")
    if rc is None:
        st.end("field", t, "timeout")
        return stop("TIMEOUT", "field")
    if rc != 0:
        st.end("field", t, "error", rc)
        return stop("ERROR", "field: prepare failed; see log.txt")
    prep = json.loads((cdir / "prepare.json").read_text())
    rc, t2 = _run([str(BIN / "design_field"), str(cdir / "mesh.off"), str(cdir / "constraints.txt"), repr(W_SMOOTH), repr(W_ROSY), str(cdir)],
                  SLOTS["field"] - t, cdir / "log.txt")
    if rc is None:
        st.end("field", t + t2, "timeout")
        return stop("TIMEOUT", "field")
    if rc != 0:
        st.end("field", t + t2, "error", rc)
        return stop("FIELD_ERROR" if rc == 10 else "ERROR", (cdir / "log.txt").read_text()[-400:] if rc == 10 else f"field: driver exit {rc}")
    st.end("field", t + t2, "ok", 0)
    rec["field_check"] = dict(l.split() for l in (cdir / "field_check.txt").read_text().splitlines())

    raw = cdir / "raw.rawfield"
    tri = _load_tri(cdir / "triangulation.npz")
    weights = np.ones(prep["edges"])
    kept = None
    for r in range(fm.ROUNDS + 1):
        rdir, rc, killed = _round(raw, cdir, r, weights, prep["length_ratio"], st)
        if killed:
            return stop("TIMEOUT", killed)
        if rc == 11:
            return stop("FIELD_INDEX_ERROR", (rdir / "log.txt").read_text()[-300:])
        if rc == 12:
            return stop("INTEGRATION_ERROR", (rdir / "log.txt").read_text()[-300:])
        if not (rdir / "integrated.done").exists():
            return stop("ERROR", f"integration: round {r} driver exit {rc}")
        corners = _txt(rdir / "corners.txt")
        problem = _function_problem(corners, len(tri.F))
        if problem:
            return stop("INTEGRATION_ERROR", problem)
        fc = fm.fold_count(corners)
        parts = (rdir / "integrated.done").read_text().split()
        if (int(parts[1]), int(parts[3])) != (len(fc["folded"]), len(fc["zero_area"])):
            return stop("ERROR", f"integration: round {r}: the driver's fold count differs from the harness's")
        seams = fm.seam_check(tri.F, corners)
        sing = _sing(rdir)
        rec["rounds"].append(dict(round=r, folded=len(fc["folded"]), zero_area=len(fc["zero_area"]), score=fc["score"],
                                  seam_failures=len(seams), seconds=next(x["seconds"] for x in reversed(st.done_list) if x["stage"] == "integration"), raw_sha256=pf.sha256(raw),
                                  folded_ids=fc["folded"].tolist(), zero_ids=fc["zero_area"].tolist()))
        if r == 0:
            rec["singularities"] = _sing_summary(sing)
            rec["cycles"] = _cycle_summary(rdir)
        if len(seams):
            return stop("SEAM_ERROR", f"round {r}: {len(seams)} interior edges break the seam rule")
        if fc["score"] == 0:
            if rc == 13:
                return stop("MESHER_FAILED", (rdir / "log.txt").read_text()[-300:])
            if rc != 0:
                return stop("ERROR", f"mesher: round {r} driver exit {rc}")
            kept = r
            break
        if rc != 0:
            return stop("ERROR", f"integration: round {r} driver exit {rc}")
        if r < fm.ROUNDS:
            weights = fm.next_weights(weights, tri.F, _ints2(rdir / "face_edges.txt"), np.r_[fc["folded"], fc["zero_area"]])
    if kept is None:
        return stop("FOLDS", f"not fold-free after round {fm.ROUNDS}")
    rec["kept_round"] = kept
    rdir = cdir / "rounds" / f"r{kept:02d}"

    st.begin("cleanup")
    rc, t = _run(_child(case, "clean", cdir, plan, ("--round-dir", str(rdir))), SLOTS["cleanup"], cdir / "log.txt")
    if rc is None:
        st.end("cleanup", t, "timeout")
        return stop("TIMEOUT", "cleanup")
    if rc != 0:
        st.end("cleanup", t, "error", rc)
        return stop("ERROR", "cleanup: failed; see log.txt")
    st.end("cleanup", t, "ok", 0)
    clean = json.loads((cdir / "clean.json").read_text())
    rec["counts"] = clean["counts"]
    if clean["status"]:
        return stop(clean["status"], clean["why"])

    inp, chains = load_input(cdir)
    rec["start"] = start_measures(inp)
    st.begin("solve")
    rc, t = _run(_child(case, "solve", cdir, plan), SOLVE_ALLOWANCE_S, cdir / "log.txt")
    if rc is None:
        st.end("solve", t, "timeout")
        return stop("TIMEOUT", "solve")
    if rc != 0:
        st.end("solve", t, "error", rc)
        return stop("ERROR", "solve: failed; see log.txt")
    solver = json.loads((cdir / "solver.json").read_text())
    if solver["deadline_hit"]:
        st.end("solve", t, "timeout", 0)
        return stop("TIMEOUT", "solve")
    st.end("solve", t, "ok", 0)
    V = _txt(cdir / "final.txt")
    m, g, cov = judge(case, inp, chains, V, tri)
    requal, rows = qualifying_recheck(case, inp, chains, V)
    rec.update(measures=m, gates=g, coverage=cov, solver=dict(qualifying=solver["qualifying"], stop=solver["stop"], iterations=solver["iterations"]),
               solver_qualifying_recheck=requal, rows=rows)
    return stop(label_from(requal, g))


def _ints2(path):
    """A whole-number table as a 2D integer array, refusing anything that is not a whole number."""
    rows = [[int(x) for x in line.split()] for line in Path(path).read_text().splitlines() if line.strip()]
    return np.array(rows, np.int64).reshape(len(rows), -1) if rows else np.zeros((0, 0), np.int64)


def _sing(rdir):
    return _ints2(rdir / "singularities.txt")


def _sing_summary(sing):
    """Directional stores N x index; the index is that over 4."""
    rows = sing.reshape(-1, 3) if sing.size else np.zeros((0, 3), np.int64)
    return dict(interior=[[int(a), int(b) / 4] for a, b, c in rows if not c], boundary_count=int(rows[:, 2].sum()))


def _cycle_summary(rdir):
    cy = _txt(rdir / "cycles.txt")
    return dict(interior_max_distance=float(cy[cy[:, 0] == 1, 2].max(initial=0.0)), boundary=cy[cy[:, 0] == 0, 1:].tolist())


def start_measures(inp):
    pr = planarity_residuals(inp["V"], inp["Q"])
    return dict(flatness_max=float(pr["norm_max"]), flatness_median=float(np.median(pr["norm"])),
                diagonal_max=float(np.nanmax(ts.diagonal_distance(inp["V"], inp["Q"]))))


# --- the folder: ledger, resume, seal ------------------------------------------------------------------

def _charged(cdir, rec=None):
    """Finished stages at their measured time, except a timed-out one, which counts at least its slot; a stage with a
    start and no end (an interrupted run) counts its full slot."""
    if rec is not None:
        return round(sum(max(s["seconds"], SLOTS[s["stage"]]) if s["status"] == "timeout" else s["seconds"] for s in rec["stages"]), 2)
    total, running = 0.0, None
    log = cdir / "stages.jsonl"
    for line in (log.read_text().splitlines() if log.exists() else []):
        e = json.loads(line)
        if e["event"] == "start":
            running = e["stage"]
        else:
            total += max(e["seconds"], SLOTS[e["stage"]]) if e["status"] == "timeout" else e["seconds"]
            running = None
    return round(total + SLOTS[running or "field"] if (running or not log.exists()) else total, 2)


def _check_resume(bundle, plan, attempts):
    """Everything that must hold before a resume launches anything."""
    bad = []
    saved = json.loads((bundle / "plan.json").read_text())
    if saved != _plan_record(plan):
        bad.append("the plan and settings differ from the frozen ones")
    src = json.loads((bundle / "source_sha256.json").read_text())
    if {str(p.relative_to(ROOT)) for p in _source_paths()} != set(src) or any(pf.sha256(ROOT / r) != h for r, h in src.items() if (ROOT / r).exists()):
        bad.append("the source files differ from this folder's")
    if _program_problems(bundle):
        bad.append("the driver programs differ from this folder's")
    cases = {c["id"]: c for c in PLANS[plan]}
    for cid, a in attempts.items():
        if a.get("status") not in STATUSES + ("running",) or "charged_s" not in a:
            bad.append(f"{cid}: a damaged ledger entry")
        elif a["status"] not in ("running", "INTERRUPTED"):
            _verify_case(bundle, cases[cid], a, bad, [], False)    # the same full check, before anything is launched
    return bad


PROGRAMS = ("design_field", "field_to_mesh")


def _program_problems(bundle):
    """Both drivers listed, with the digests of the actual programs and of the folder's own build record."""
    programs = json.loads((bundle / "programs.json").read_text())
    if set(programs) != set(PROGRAMS):
        return [f"programs.json must list exactly {PROGRAMS}"]
    out = [n for n in PROGRAMS if pf.sha256(BIN / n) != programs[n]]
    record = (bundle / "build_record.txt").read_text() if (bundle / "build_record.txt").exists() else ""
    out += [f"{n} is not in build_record.txt" for n in PROGRAMS if f"{programs[n]}  {n}" not in record]
    return out


def create(bundle: Path, plan="public", resume=False):
    if not (BIN / "build_record.txt").exists():
        raise SystemExit("the drivers are not built: run scripts/exploratory/p5a/build.sh")
    if resume:
        if not bundle.exists() or (bundle / "manifest.json").exists():
            raise SystemExit(f"--resume needs an unfinished folder without a manifest: {bundle}")
        plan = json.loads((bundle / "plan.json").read_text())["plan"]
        attempts = json.loads((bundle / "attempts.json").read_text())
        if set(attempts) - {c["id"] for c in PLANS[plan]}:
            raise SystemExit("the attempt ledger names cases outside the plan: refusing to continue")
        orphans = sorted(p.name for p in (bundle / "cases").iterdir() if p.is_dir() and p.name not in attempts)
        if orphans:
            raise SystemExit(f"case folders without an attempt record {orphans}: refusing to continue")
        bad = _check_resume(bundle, plan, attempts)
        if bad:
            raise SystemExit("refusing to resume: " + "; ".join(bad))
    else:
        if bundle.exists():
            raise SystemExit(f"refusing to write into existing {bundle}: choose a new folder")
        (bundle / "cases").mkdir(parents=True)
        pf.jdump(bundle / "environment.json", pf.environment())
        src = {}
        for p in _source_paths():
            rel = p.relative_to(ROOT)
            (bundle / "source" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, bundle / "source" / rel)
            src[str(rel)] = pf.sha256(p)
        pf.jdump(bundle / "source_sha256.json", src)
        shutil.copyfile(BIN / "build_record.txt", bundle / "build_record.txt")
        (bundle / "notices").mkdir()
        for n in NOTICES:
            shutil.copyfile(EIGEN / n, bundle / "notices" / f"eigen_{n}")
        pf.jdump(bundle / "programs.json", {n: pf.sha256(BIN / n) for n in ("design_field", "field_to_mesh")})
        pf.jdump(bundle / "plan.json", _plan_record(plan))
        pf.jdump(bundle / "attempts.json", {})
        attempts = {}
    for case in PLANS[plan]:
        cid = case["id"]
        cdir = bundle / "cases" / cid
        a = attempts.get(cid)
        if a is not None:
            if a["status"] == "running":
                a.update(status="INTERRUPTED", charged_s=_charged(cdir), charge_note=INTERRUPTED_NOTE)
                pf.jdump(bundle / "attempts.json", attempts)
            continue                                         # never run again
        attempts[cid] = dict(status="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"), charged_s=0.0)
        pf.jdump(bundle / "attempts.json", attempts)
        cdir.mkdir(parents=True)
        try:
            rec = run_case(case, cdir, plan)
        except Exception as e:                               # a fault in the parent is a recorded stop, not a lost attempt
            rec = _fault(case, cdir, None, e)
        attempts[cid] = dict(status=rec["status"], started=attempts[cid]["started"], charged_s=_charged(cdir, rec),
                             files={str(f.relative_to(cdir)): pf.sha256(f) for f in sorted(cdir.rglob("*")) if f.is_file()})
        pf.jdump(bundle / "attempts.json", attempts)
    return _seal(bundle, plan, attempts)


def _stages_from_log(cdir):
    log = cdir / "stages.jsonl"
    out = []
    for line in (log.read_text().splitlines() if log.exists() else []):
        e = json.loads(line)
        if e["event"] == "end":
            out.append({k: e[k] for k in ("stage", "status", "seconds", "rc")})
    return out


def _summary_entry(case, a, bundle):
    entry = dict(id=case["id"], field=case["field"], surface=case["surface"], status=a["status"] if a else "not attempted",
                 charged_s=a["charged_s"] if a else 0.0)
    path = Path(bundle) / "cases" / case["id"] / "case.json"
    if a and path.exists():
        rec = json.loads(path.read_text())
        entry.update({k: rec[k] for k in ("why", "kept_round", "counts", "start", "gates", "solver_qualifying_recheck", "singularities", "cycles")
                      if k in rec})
        if "measures" in rec:
            entry["measures"] = {k: v for k, v in rec["measures"].items() if k not in ("diagonal", "valid")}
        entry["round_scores"] = [r["score"] for r in rec["rounds"]]
    return pf.jsonable(entry)


def pipeline_ok(status, why=""):
    return status in GEOMETRIC or (status == "TIMEOUT" and why == "solve")


def _summary(bundle, plan, attempts):
    results = [_summary_entry(c, attempts.get(c["id"]), bundle) for c in PLANS[plan]]
    k = [r for r in results if r["field"] == "K"]
    return dict(plan=plan, cases=results, charged_s=round(sum(a["charged_s"] for a in attempts.values()), 2),
                complete=all(c["id"] in attempts and attempts[c["id"]]["status"] not in ("running", "INTERRUPTED") for c in PLANS[plan]),
                k_pipeline_passed=(all(pipeline_ok(r["status"], r.get("why", "")) for r in k) if k and plan != "roof" else None))


def _seal(bundle, plan, attempts):
    summary = _summary(bundle, plan, attempts)
    pf.jdump(bundle / "results.json", summary)
    manifest = {str(p.relative_to(bundle)): pf.sha256(p) for p in sorted(bundle.rglob("*")) if p.is_file() and p.name != "manifest.json"}
    pf.jdump(bundle / "manifest.json", dict(files=manifest, created_by="scripts/increment12_p5a.py"))
    return summary


# --- checking a finished folder ------------------------------------------------------------------------

def _same_tree(a, b):
    """Records compared by the frozen rule: whole numbers, text and flags exactly, floats within COMPARE_REL."""
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same_tree(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same_tree(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return a == b
    if isinstance(a, int) or isinstance(b, int):           # a whole number stays one: 85.00000000001 is not 85
        return isinstance(a, int) and isinstance(b, int) and a == b
    return _same(float(a), float(b))


_SEQUENCE = ("field", "integration", "mesher", "cleanup", "solve")
# status -> the stage it stops at, and how that stage may have ended
_STOP_STAGE = dict(FIELD_ERROR=("field", ("error",)), FIELD_INDEX_ERROR=("integration", ("error",)), INTEGRATION_ERROR=("integration", ("error", "ok")),
                   SEAM_ERROR=(("integration", "mesher"), ("ok", "failed")), FOLDS=("integration", ("ok",)), MESHER_FAILED=("mesher", ("failed",)),
                   BOUNDARY_ERROR=("cleanup", ("ok",)), NO_CORNER=("cleanup", ("ok",)), SPLIT_ERROR=("cleanup", ("ok",)), TOPOLOGY_ERROR=("cleanup", ("ok",)),
                   NO_QUADS=("cleanup", ("ok",)), IMPOSSIBLE_SETUP=("cleanup", ("ok",)), SOLVED=("solve", ("ok",)), QUALIFYING_ONLY=("solve", ("ok",)),
                   NOT_SOLVED=("solve", ("ok",)))
_FIELD_FILES = ("reduced_dofs.txt", "coefficients.txt", "field_check.txt", "roots.txt", "raw.rawfield")
_ROUND_FILES = ("weights.txt", "log.txt", "edges.txt", "face_edges.txt", "matching.txt", "cycles.txt", "singularities.txt", "cut_faces.txt", "cut_vertices.txt",
                "n_vertex_function.txt", "corners.txt", "integrated.done")
_MESH_FILES = ("orig2cut.txt", "exact_orig2cut.txt", "integer_vars.txt", "mesher_input.txt", "mesh_vertices.txt", "mesh_degrees.txt", "mesh_faces.txt")
_CLEAN_FILES = ("clean.json", "clean_steps.npz")


def _check_solve_time(cid, s, errors, flags=None):
    """The child's budget and the parent's clock are two things. The parent's timeout fires only once the budget has run
    out, and its clock then also counts the kill and clean-up. So a solve timed out from outside must have reached the
    budget and has no ceiling; the extra is reported, and charged as measured. A child that returned did so within it."""
    sec = s["seconds"]
    if not sec > 0 or not np.isfinite(sec):
        errors.append(f"{cid}: solve has an impossible time, {sec} s")
    elif s["status"] == "timeout" and s.get("rc") is None:
        if sec < SOLVE_ALLOWANCE_S:
            errors.append(f"{cid}: the parent timed the solve out at {sec} s, before its {SOLVE_ALLOWANCE_S} s budget ran out")
        elif flags is not None:
            flags.append(f"{cid}: solve reached its {SOLVE_ALLOWANCE_S} s budget; the parent's timeout and clean-up took {round(sec - SOLVE_ALLOWANCE_S, 3)} s more")
    elif sec > SOLVE_ALLOWANCE_S:
        errors.append(f"{cid}: solve took {sec} s, above what is allowed ({SOLVE_ALLOWANCE_S} s)")
    elif sec > SLOTS["solve"] and flags is not None:
        flags.append(f"{cid}: solve took {sec} s, past its {SLOTS['solve']} s slot")


def _check_stages(rec, cdir, errors, flags=None):
    """The stage record must be a legal sequence that ends where the status says the case stopped, and it must agree
    with the rounds and with the files kept. flags collects a stage that ran past its slot but within its allowance."""
    cid, status, why = rec["id"], rec["status"], rec.get("why", "")
    names = [s["stage"] for s in rec["stages"]]
    if not names:
        errors.append(f"{cid}: no stage was recorded")
        return
    pos = [_SEQUENCE.index(n) for n in names]
    if pos != sorted(pos) or names.count("field") != 1 or names.count("mesher") > 1 or names.count("cleanup") > 1 or names.count("solve") > 1:
        errors.append(f"{cid}: its stages are out of order: {names}")
    if names.count("integration") > fm.ROUNDS + 1:
        errors.append(f"{cid}: more integration rounds than allowed")
    for s in rec["stages"][:-1]:
        if s["status"] != "ok":
            errors.append(f"{cid}: a {s['stage']} stage ended '{s['status']}', but the case went on")
    last = rec["stages"][-1]
    if status == "TIMEOUT":
        if why != last["stage"] or last["status"] != "timeout":
            errors.append(f"{cid}: status TIMEOUT ({why}) does not match its last stage ({last['stage']}, {last['status']})")
    elif status == "ERROR":
        if not why.startswith(last["stage"]):
            errors.append(f"{cid}: status ERROR ({why[:40]}) does not name its last stage ({last['stage']})")
    elif status in _STOP_STAGE:
        stages, ends = _STOP_STAGE[status]
        if last["stage"] not in (stages if isinstance(stages, tuple) else (stages,)) or last["status"] not in ends:
            errors.append(f"{cid}: status {status} but its last stage is {last['stage']}, ended '{last['status']}'")
    rounds = rec.get("rounds", [])
    n_int, kept = names.count("integration"), rec.get("kept_round") is not None
    stops_in_round = status in ("FIELD_INDEX_ERROR", "INTEGRATION_ERROR") or (status == "TIMEOUT" and why == "integration") or status == "ERROR"
    if n_int != len(rounds) and not (stops_in_round and n_int == len(rounds) + 1):
        errors.append(f"{cid}: {n_int} integration stages for {len(rounds)} recorded rounds")
    finished = [s for s in rec["stages"] if s["stage"] == "integration" and s["status"] == "ok"]
    if status == "INTEGRATION_ERROR" and last["status"] == "ok":
        finished = finished[:-1]                               # its functions could not be checked, so that round has no record
    if [s["seconds"] for s in finished] != [r.get("seconds") for r in rounds[:len(finished)]]:
        errors.append(f"{cid}: the rounds' times differ from their integration stages")
    if status in GEOMETRIC and [n for n in _SEQUENCE if n not in names]:
        errors.append(f"{cid}: status {status} but stages are missing: {[n for n in _SEQUENCE if n not in names]}")
    if kept and "mesher" not in names:
        errors.append(f"{cid}: a kept round with no mesher stage")
    if "mesher" in names and (not rounds or rounds[-1].get("score") != 0):
        errors.append(f"{cid}: a mesher stage after a round that was not fold-free")
    if "cleanup" in names and not kept:
        errors.append(f"{cid}: a clean-up stage with no kept round")
    if "solve" in names:
        clean = json.loads((cdir / "clean.json").read_text()) if (cdir / "clean.json").exists() else {"status": "missing"}
        if clean["status"] is not None:
            errors.append(f"{cid}: a solve stage though clean-up says {clean['status']}")
    for path, stage in (("final.txt", "solve"), ("solver.json", "solve"), ("solver_input.npz", "cleanup"), ("clean.json", "cleanup"), ("clean_steps.npz", "cleanup")):
        if (cdir / path).exists() and stage not in names:
            errors.append(f"{cid}: {path} is kept but no {stage} stage is recorded")
    if (cdir / "rounds").exists() and any((d / "mesh_faces.txt").exists() for d in (cdir / "rounds").iterdir()) and "mesher" not in names:
        errors.append(f"{cid}: a mesh is kept but no mesher stage is recorded")
    if status == "TIMEOUT" and why == "solve" and (cdir / "solver.json").exists():
        if last.get("rc") is None:
            errors.append(f"{cid}: an outer timeout cannot have left a solver record")
        elif json.loads((cdir / "solver.json").read_text()).get("deadline_hit") is not True:
            errors.append(f"{cid}: status TIMEOUT (solve), but the solver's record shows no deadline reached")
    for s in rec["stages"]:
        rc, end = s.get("rc"), s["status"]
        fits = dict(ok=rc is None if s["stage"] == "integration" else rc == 0, timeout=rc in (None, 0),
                    error=rc is None or rc != 0, failed=rc not in (None, 0)).get(end, False)
        if not fits:
            errors.append(f"{cid}: {s['stage']} ended '{end}' with return code {rc}")
    for s in rec["stages"]:
        if s["stage"] == "solve":
            _check_solve_time(cid, s, errors, flags)
            continue
        slot = OVERRUN * SLOTS[s["stage"]]
        if not s["seconds"] > 0 or not np.isfinite(s["seconds"]):
            errors.append(f"{cid}: {s['stage']} has an impossible time, {s['seconds']} s")
        elif s["seconds"] > slot:
            errors.append(f"{cid}: {s['stage']} took {s['seconds']} s, above what is allowed ({slot} s)")
        elif s["seconds"] > SLOTS[s["stage"]] and flags is not None:
            flags.append(f"{cid}: {s['stage']} took {s['seconds']} s, past its {SLOTS[s['stage']]} s slot")
    events = [json.loads(l) for l in (cdir / "stages.jsonl").read_text().splitlines()] if (cdir / "stages.jsonl").exists() else []
    if [e["event"] for e in events] != ["start", "end"] * (len(events) // 2) or any(a["stage"] != b["stage"] for a, b in zip(events[0::2], events[1::2])):
        errors.append(f"{cid}: stages.jsonl does not pair each start with its end")
    log = _stages_from_log(cdir)
    if not _same_tree(log, [{k: s.get(k) for k in ("stage", "status", "seconds", "rc")} for s in rec["stages"]]):
        errors.append(f"{cid}: stages.jsonl and the case record disagree")
    needed = {"triangulation.npz", "mesh.off", "constraints.txt", "prepare.json"} if not (status == "ERROR" and len(names) == 1) else set()
    if "integration" in names:
        needed |= set(_FIELD_FILES)
    if status in GEOMETRIC or (status == "TIMEOUT" and why == "solve"):
        needed |= {"solver_input.npz"}
        if status in GEOMETRIC or last.get("rc") is not None:   # a child killed from outside wrote no record
            needed |= {"solver.json"}
    if status in GEOMETRIC:
        needed |= {"final.txt"}
    if status in GEOMETRIC or (status == "TIMEOUT" and why == "solve") or (status in _STOP_STAGE and _STOP_STAGE[status][0] == "cleanup"):
        needed |= set(_CLEAN_FILES)
    for f in sorted(needed):
        if not (cdir / f).exists():
            errors.append(f"{cid}: {f} is required for status {status} and is missing")
    if status == "IMPOSSIBLE_SETUP" and not (cdir / "solver_input.npz").exists():
        errors.append(f"{cid}: status IMPOSSIBLE_SETUP without its solver input")


def _replay_field(cdir, off, tmp, rec, errors, cid):
    out = tmp / "field"
    out.mkdir()
    p = subprocess.run([str(BIN / "design_field"), str(off), str(cdir / "constraints.txt"), repr(W_SMOOTH), repr(W_ROSY), str(out)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        errors.append(f"{cid}: the field replay stopped: {p.stdout.strip()}")
        return
    for f in ("reduced_dofs.txt", "coefficients.txt", "roots.txt"):
        if not _same(_txt(cdir / f), _txt(out / f)):
            errors.append(f"{cid}: {f} differs from the field replay")
    if (cdir / "raw.rawfield").read_text().split("\n", 1)[0] != (out / "raw.rawfield").read_text().split("\n", 1)[0]:
        errors.append(f"{cid}: raw.rawfield's header differs from the field replay")
    if not _same(_raw(cdir / "raw.rawfield"), _raw(out / "raw.rawfield")):
        errors.append(f"{cid}: raw.rawfield differs from the field replay")
    saved = dict(l.split() for l in (cdir / "field_check.txt").read_text().splitlines())
    again = dict(l.split() for l in (out / "field_check.txt").read_text().splitlines())
    if saved.get("roots_converged") != "1" or not float(saved.get("residual", "nan")) <= 1e-8:
        errors.append(f"{cid}: field_check.txt records a failed field check")
    if set(saved) != set(again) or any(not _same(float(saved[k]), float(again[k])) for k in saved):
        errors.append(f"{cid}: field_check.txt differs from the field replay")
    if rec.get("field_check") != saved:
        errors.append(f"{cid}: the case record's field check differs from field_check.txt")


def _raw(path):
    return np.loadtxt(path, skiprows=1, ndmin=2)


def _replay_match(off, cdir, rdirs, tmp, rec, errors, cid, historical=False):
    out = tmp / "match"
    out.mkdir()
    p = subprocess.run([str(BIN / "field_to_mesh"), "--match-only", str(off), str(cdir / "raw.rawfield"), str(out)], capture_output=True, text=True)
    if p.returncode != 0 and rec["status"] != "FIELD_INDEX_ERROR":
        errors.append(f"{cid}: the matching replay failed: {p.stdout.strip()}")
    if not rdirs:
        return
    ref_cy = _txt(out / "cycles.txt")
    for rdir in rdirs:
        for f in ("matching.txt", "singularities.txt"):
            if not np.array_equal(_ints2(out / f), _ints2(rdir / f)):
                errors.append(f"{cid}: {rdir.name}/{f} differs from the matching replay")
        cy = _txt(rdir / "cycles.txt")
        if cy.shape != ref_cy.shape or not np.array_equal(cy[:, 0], ref_cy[:, 0]) or not _same(cy[:, 1:], ref_cy[:, 1:]):
            errors.append(f"{cid}: {rdir.name}/cycles.txt differs from the matching replay")
    if historical:                                         # the first run kept these summaries only for a kept round
        return
    if not _same_tree(rec.get("singularities"), _sing_summary(_sing(rdirs[0]))):
        errors.append(f"{cid}: the case record's singular points differ from the saved ones")
    if not _same_tree(rec.get("cycles"), _cycle_summary(rdirs[0])):
        errors.append(f"{cid}: the case record's cycle check differs from the saved one")


def _read_functions(path):
    """Saved corner functions, or None when the file is absent, empty or not a table of numbers (a stopped driver can leave these)."""
    if not path.exists() or not path.read_text().split():
        return None
    try:
        return _txt(path)
    except ValueError:
        return None


def _exit_12_conflict(pending, log, n):
    """What is wrong between a driver's exit 12 reason and the functions it kept, or None. The driver has four such reasons,
    and where each is raised (field_to_mesh.cpp) fixes what it must have kept. A false return from integrate can leave an
    empty file, because its linear solve can fail before the functions are allocated."""
    lines = log.strip().splitlines()
    reason = lines[-1] if lines else ""
    path = pending / "corners.txt"
    if reason in ("INTEGRATION_ERROR cannot read the field", "INTEGRATION_ERROR weights file too short"):
        return f"'{reason}' stops before any functions exist, but they were kept" if path.exists() else None
    if reason not in ("INTEGRATION_ERROR integrate returned false", "INTEGRATION_ERROR non-finite functions"):
        return f"'{reason}' is not a reason the driver gives for exit 12"
    if not path.exists():
        return f"'{reason}' comes after the functions are written, but none were kept"
    returned_false = reason.endswith("returned false")
    if returned_false and not path.read_text().split():
        return None
    corners = _read_functions(path)
    if corners is None or corners.shape != (n, 6):
        return f"'{reason}' needs complete functions{' or an empty file' if returned_false else ''}"
    if not returned_false and np.isfinite(corners).all():
        return f"'{reason}' but the kept functions are all finite"
    return None


def _check_pending_marker(cid, pending, rec, stage, n, errors):
    """A marker in an unfinished round certifies its functions, whatever the status says. An integration error is one of
    two things: the driver stopped with exit 12 before writing any marker, or the driver finished and its functions could
    not be fold-checked. Each is checked against what it leaves behind."""
    marker, status = pending / "integrated.done", rec["status"]
    if not marker.exists() and status != "INTEGRATION_ERROR":   # a child killed part way may have left half a file; nothing certifies it
        return
    corners = _read_functions(pending / "corners.txt")
    problem = None if corners is None else _function_problem(corners, n)
    if marker.exists():
        if corners is None or (problem and status != "INTEGRATION_ERROR"):
            errors.append(f"{cid}: the unfinished round's marker has no matching functions")
        elif not problem:
            fc = fm.fold_count(corners)
            if marker.read_text().split() != ["folded", str(len(fc["folded"])), "zero_area", str(len(fc["zero_area"]))]:
                errors.append(f"{cid}: the unfinished round's marker differs from its recomputed fold count")
    if status != "INTEGRATION_ERROR":
        return
    if stage.get("status") == "error":
        if stage.get("rc") != 12 or marker.exists():
            errors.append(f"{cid}: INTEGRATION_ERROR from a driver stop needs exit 12 and no marker; found exit {stage.get('rc')}, marker {marker.exists()}")
        if not (pending / "log.txt").exists() or rec.get("why") != (pending / "log.txt").read_text()[-300:]:
            errors.append(f"{cid}: the integration error's reason differs from the driver's log")
        elif (conflict := _exit_12_conflict(pending, (pending / "log.txt").read_text(), n)):
            errors.append(f"{cid}: exit 12: {conflict}")
    elif not marker.exists() or corners is None or not problem:
        errors.append(f"{cid}: INTEGRATION_ERROR after integration finished needs a marker and functions that cannot be fold-checked")
    elif rec.get("why") != problem:
        errors.append(f"{cid}: the integration error's reason differs from what is wrong with its functions: {problem}")


def _check_rounds(case, cdir, rec, tri, errors):
    """Rounds numbered without a gap, unit weights first, every update exact, the first fold-free round kept."""
    cid = case["id"]
    rdirs = sorted((cdir / "rounds").glob("r*")) if (cdir / "rounds").exists() else []
    if [d.name for d in rdirs] != [f"r{i:02d}" for i in range(len(rdirs))]:
        errors.append(f"{cid}: rounds are not numbered without a gap")
    # a final round that began and failed has a folder but no record; it is checked for what it can hold, not as finished
    pending = None
    stages = rec.get("stages") or [{}]
    begun = stages[-1].get("stage") == "integration" and (stages[-1].get("status") != "ok" or rec["status"] == "INTEGRATION_ERROR")
    if begun and len(rdirs) == len(rec["rounds"]) + 1 and (rec["status"] in ("ERROR", "FIELD_INDEX_ERROR", "INTEGRATION_ERROR")
                                                            or (rec["status"] == "TIMEOUT" and rec.get("why") == "integration")):
        pending, rdirs = rdirs[-1], rdirs[:-1]
    if len(rdirs) != len(rec["rounds"]):
        errors.append(f"{cid}: the record has {len(rec['rounds'])} rounds, the folder {len(rdirs)}")
    if [r.get("round") for r in rec["rounds"]] != list(range(len(rec["rounds"]))):
        errors.append(f"{cid}: the record's round numbers are wrong")
    raw_digest = pf.sha256(cdir / "raw.rawfield") if (cdir / "raw.rawfield").exists() else None
    weights = None
    n_edges = len(fm.own_edges([], tri.F.tolist()))
    E0, FE0 = None, None
    for i, (rdir, r) in enumerate(zip(rdirs, rec["rounds"])):
        for f in _ROUND_FILES:
            if not (rdir / f).exists():
                errors.append(f"{cid}: round {i} has no {f}")
        w = _txt(rdir / "weights.txt").ravel()
        if len(w) != n_edges:
            errors.append(f"{cid}: round {i} has {len(w)} weights for {n_edges} edges")
        if r.get("raw_sha256") != raw_digest:
            errors.append(f"{cid}: round {i} did not use the case's one field")
        if i == 0 and not (w == 1.0).all():
            errors.append(f"{cid}: round 0's weights are not all 1")
        if i > 0 and not _same(w, weights):
            errors.append(f"{cid}: round {i}'s weights are not the prescribed update of round {i - 1}'s")
        E, FE = _ints2(rdir / "edges.txt"), _ints2(rdir / "face_edges.txt")
        if E0 is None:
            E0, FE0 = E, FE
            ok_shape = E.shape == (n_edges, 2) and FE.shape == (len(tri.F), 3)
            ok_map = ok_shape and all({*E[e]} <= {*tri.F[f]} for f in range(len(tri.F)) for e in FE[f])
            if not ok_map or sorted(map(tuple, np.sort(E, axis=1).tolist())) != [tuple(x) for x in fm.own_edges([], tri.F.tolist()).tolist()]:
                errors.append(f"{cid}: edges.txt and face_edges.txt do not describe the triangulation")
        elif not np.array_equal(E, E0) or not np.array_equal(FE, FE0):
            errors.append(f"{cid}: round {i}'s edge numbering differs from round 0's")
        corners = _txt(rdir / "corners.txt")
        if corners.shape != (len(tri.F), 6):
            errors.append(f"{cid}: round {i}'s functions are shaped {corners.shape}")
            return rdirs
        fc = fm.fold_count(corners)
        marker = (rdir / "integrated.done").read_text().split() if (rdir / "integrated.done").exists() else []
        if marker != ["folded", str(len(fc["folded"])), "zero_area", str(len(fc["zero_area"]))]:
            errors.append(f"{cid}: round {i}'s marker differs from its recomputed fold count")
        if (fc["score"], len(fc["folded"]), len(fc["zero_area"])) != (r["score"], r["folded"], r["zero_area"]) \
                or fc["folded"].tolist() != r.get("folded_ids") or fc["zero_area"].tolist() != r.get("zero_ids"):
            errors.append(f"{cid}: round {i}'s recorded fold count differs from its saved functions")
        if len(fm.seam_check(tri.F, corners)) != r["seam_failures"]:
            errors.append(f"{cid}: round {i}'s recorded seam check differs from its saved functions")
        if fc["score"] == 0 and i != len(rdirs) - 1:
            errors.append(f"{cid}: round {i} was fold-free but a later round was run")
        if fc["score"] > 0:
            weights = fm.next_weights(w, tri.F, FE, np.r_[fc["folded"], fc["zero_area"]])
    if pending is not None:
        if not (pending / "weights.txt").exists():            # written before the stage starts, so it must be there
            errors.append(f"{cid}: the unfinished round has no weights")
        elif not _same(_txt(pending / "weights.txt").ravel(), weights if rec["rounds"] else np.ones(n_edges)):
            errors.append(f"{cid}: the unfinished round's weights are not the prescribed ones")
        _check_pending_marker(cid, pending, rec, stages[-1], len(tri.F), errors)
    last = rec["rounds"][-1] if rec["rounds"] else None
    if rec["status"] == "FOLDS" and (not last or last["score"] == 0 or len(rdirs) != fm.ROUNDS + 1):
        errors.append(f"{cid}: status FOLDS does not match its rounds")
    if rec.get("kept_round") is not None and (rec["kept_round"] != len(rdirs) - 1 or not last or last["score"] != 0):
        errors.append(f"{cid}: the kept round is not the first fold-free one")
    if rec["status"] in GEOMETRIC and rec.get("kept_round") is None:
        errors.append(f"{cid}: status {rec['status']} without a kept round")
    return rdirs


def _replay_integration(off, cdir, rdir, ratio, tmp, rec, errors, cid, historical=False):
    """Re-run the last round from the saved field and weights: same functions, same mesher input, same mesh."""
    out = tmp / "round"
    out.mkdir()
    p = subprocess.run([str(BIN / "field_to_mesh"), str(off), str(cdir / "raw.rawfield"), str(rdir / "weights.txt"), repr(float(ratio)), str(out)],
                       capture_output=True, text=True)
    if p.returncode not in (0, 13):
        errors.append(f"{cid}: the integration replay failed: {p.stdout.strip()}")
        return
    for f in ("corners.txt", "n_vertex_function.txt", "cut_vertices.txt"):
        if not _same(_txt(rdir / f), _txt(out / f)):
            errors.append(f"{cid}: {f} differs from the integration replay")
    for f in ("cut_faces.txt", "edges.txt", "face_edges.txt"):
        if not np.array_equal(_ints2(rdir / f), _ints2(out / f)):
            errors.append(f"{cid}: {f} differs from the integration replay")
    meshed = rec.get("kept_round") is not None or rec["status"] == "MESHER_FAILED"
    if not meshed:
        return
    for f in _MESH_FILES[:4]:
        if not (rdir / f).exists():
            errors.append(f"{cid}: {f} is required after a fold-free round and is missing")
            return
    for f, whole in (("orig2cut.txt", False), ("exact_orig2cut.txt", True)):
        sa, ta = _triplets(rdir / f)
        sb, tb = _triplets(out / f)
        if whole and not (ta == np.round(ta)).all():
            errors.append(f"{cid}: {f} holds a value that is not a whole number")
        if sa != sb or ta.shape != tb.shape or not np.array_equal(ta[:, :2], tb[:, :2]) \
                or not (np.array_equal(ta[:, 2], tb[:, 2]) if whole else _same(ta[:, 2], tb[:, 2])):
            errors.append(f"{cid}: {f} differs from the mesher-input replay")
    if not np.array_equal(_ints(rdir / "integer_vars.txt"), _ints(out / "integer_vars.txt")):
        errors.append(f"{cid}: integer_vars.txt differs from the mesher-input replay")
    if not historical and (rdir / "mesher_input.txt").read_text() != (out / "mesher_input.txt").read_text():
        errors.append(f"{cid}: mesher_input.txt differs from the mesher-input replay")
    shape, t = _triplets(rdir / "orig2cut.txt")
    x = _txt(rdir / "n_vertex_function.txt").ravel()
    full = np.zeros(shape[0])
    np.add.at(full, t[:, 0].astype(int), t[:, 2] * x[t[:, 1].astype(int)])
    cut = _ints2(rdir / "cut_faces.txt")
    rebuilt = np.stack([full[2 * cut + k] for k in range(2)], axis=-1).reshape(len(cut), 6)
    if not _same(rebuilt, _txt(rdir / "corners.txt")):
        errors.append(f"{cid}: the compressed vector and map do not give the fold-checked corner functions")
    if rec.get("kept_round") is None:
        return
    for f in _MESH_FILES[4:]:
        if not (rdir / f).exists() or not (out / f).exists():
            errors.append(f"{cid}: {f} is required after a successful extraction and is missing")
            return
    for f in ("mesh_faces.txt", "mesh_degrees.txt"):
        if not np.array_equal(_ints(rdir / f), _ints(out / f)):
            errors.append(f"{cid}: the mesh's connections differ from the mesher replay ({f})")
    if not _same(_txt(rdir / "mesh_vertices.txt"), _txt(out / "mesh_vertices.txt")):
        errors.append(f"{cid}: the mesh's vertices differ from the mesher replay")


def _exactly(a, b):
    """The same numbers of the same kind: a whole-number array saved as floats does not count."""
    return a.dtype.kind == b.dtype.kind and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")


def _check_locked_corners(cid, cdir, v, start, errors):
    """The solver stops at once, before any iteration, exactly when the start has a panel with four locked corners that
    are not coplanar, and it hands the start back. Both directions can be checked without rerunning anything."""
    early = v["stop"] == "contradictory locked corners"
    if early and (v["iterations"] != 0 or v["steps"] or v["step_times"] or v["qualifying"] is not False):
        errors.append(f"{cid}: stop '{v['stop']}' happens before any iteration, yet the record has {v['iterations']} iterations, "
                      f"{len(v['steps'])} steps and qualifying {v['qualifying']}")
    if start is None and (cdir / "solver_input.npz").exists():
        start = load_input(cdir)[0]
    if start is None:
        if early:
            errors.append(f"{cid}: stop '{v['stop']}' with no start to check it against")
        return
    conflicts = fixed_corner_conflicts(start["V"], start["Q"], start["fixed"]) if len(start["fixed"]) else []
    if bool(conflicts) != early:
        errors.append(f"{cid}: stop '{v['stop']}', but the start's locked corners conflict in panels {conflicts}")
    if early and (cdir / "final.txt").exists() and not np.array_equal(_txt(cdir / "final.txt"), start["V"]):
        errors.append(f"{cid}: stop '{v['stop']}' returns the start, but the final mesh differs from it")


def _check_solver(case, cdir, rec, errors, start=None):
    """The solver's record against itself, its settings and the measured stage. These are consistency checks: they do
    not reproduce a termination claim, which only rerunning the solve could do. start: the solve's input, for callers
    whose folder does not hold it as solver_input.npz."""
    cid = case["id"]
    v = json.loads((cdir / "solver.json").read_text())
    steps, stamps, stop = v["steps"], v["step_times"], v["stop"]
    cfg = config(case["surface"])
    if v["termination"] != stop or stop not in ("converged", "no acceptable step", "singular step", "max_iters", "cancelled", "contradictory locked corners"):
        errors.append(f"{cid}: the solver's stop reason is not one it can give: {stop}, {v['termination']}")
    budget = cfg.iters_main + cfg.iters_polish
    if not 0 <= v["iterations"] <= budget:
        errors.append(f"{cid}: {v['iterations']} solver iterations is outside its settings")
    if stop == "max_iters" and v["iterations"] != budget:     # one way: another stop may come on the last iteration
        errors.append(f"{cid}: stop '{stop}' does not fit {v['iterations']} iterations of a {budget}-iteration budget")
    if stop == "converged" and v["qualifying"] is not True:   # both of the solver's converged paths need a qualifying iterate
        errors.append(f"{cid}: stop 'converged' with a non-qualifying record")
    _check_locked_corners(cid, cdir, v, start, errors)
    if not all(isinstance(t, (int, float)) and np.isfinite(t) and t >= 0 for t in [v["seconds"], *stamps]):
        errors.append(f"{cid}: the solver's times are not finite and non-negative")
    if [s.get("step") for s in steps] != list(range(1, len(steps) + 1)):
        errors.append(f"{cid}: the solver's steps are not numbered in order")
    rejected_last = stop in ("no acceptable step", "singular step")      # that attempt counts as an iteration, with no step saved
    if stop != "contradictory locked corners" and v["iterations"] != len(steps) + (1 if rejected_last else 0):
        errors.append(f"{cid}: {v['iterations']} iterations do not fit {len(steps)} saved steps and stop '{stop}'")
    if len(stamps) != len(steps) or any(b < a for a, b in zip(stamps, stamps[1:])) or (stamps and (stamps[0] < 0 or stamps[-1] > v["seconds"] + 0.011)):
        errors.append(f"{cid}: the solver's step times are not in order within its {v['seconds']} s")
    solve = [s for s in rec["stages"] if s["stage"] == "solve"]
    if solve and not v["seconds"] <= solve[0]["seconds"] + 0.011:
        errors.append(f"{cid}: the solver took {v['seconds']} s, but its stage is recorded at {solve[0]['seconds']} s")
    if (stop == "cancelled") != bool(v.get("deadline_hit")):
        errors.append(f"{cid}: stop '{stop}' does not fit the deadline record {v.get('deadline_hit')}")
    finite = all(isinstance(t, (int, float)) and np.isfinite(t) for t in stamps)
    if finite and bool(v.get("deadline_hit")) != bool(stamps and stamps[-1] >= SLOTS["solve"]):    # the callback's own test
        errors.append(f"{cid}: the deadline record {v.get('deadline_hit')} does not fit its last step time")


def _verify_clean(case, cdir, rec, tri, rdir, errors):
    cid = case["id"]
    r = clean_mesh(case, tri, *_mesher_output(rdir))
    saved = json.loads((cdir / "clean.json").read_text())
    if r["status"] != saved["status"] or r["why"] != saved["why"] or pf.jsonable(r["counts"]) != saved["counts"] or pf.jsonable(r.get("chains")) != saved.get("chains"):
        errors.append(f"{cid}: the clean-up replay differs from the saved result")
    if pf.jsonable(r["counts"]) != rec.get("counts"):
        errors.append(f"{cid}: the case record's counts differ from the clean-up replay")
    stop = r["status"]
    if stop and (rec["status"] != stop or rec["why"] != r["why"]):
        errors.append(f"{cid}: clean-up stops with {stop}, the case says {rec['status']}")
    if not stop and rec["status"] in _STOP_STAGE and _STOP_STAGE[rec["status"]][0] == "cleanup":
        errors.append(f"{cid}: clean-up does not stop, the case says {rec['status']}")
    z = np.load(cdir / "clean_steps.npz")
    if set(z.files) != set(r["steps"]):
        errors.append(f"{cid}: the saved clean-up steps differ from the replay's")
    for k, v in r["steps"].items():
        if k in z.files and not _exactly(np.asarray(v), z[k]):
            errors.append(f"{cid}: clean-up step {k} differs from the replay")
    if "input" in r:
        if not (cdir / "solver_input.npz").exists():
            errors.append(f"{cid}: no solver input")
            return
        z = np.load(cdir / "solver_input.npz")
        for k, v in r["input"].items():
            if not _exactly(v, z[k]):
                errors.append(f"{cid}: the solver input's {k} differs from the clean-up replay")


def _verify_final(case, cdir, rec, tri, errors):
    cid = case["id"]
    inp, chains = load_input(cdir)
    V = _txt(cdir / "final.txt")
    if V.shape != inp["V"].shape or not np.isfinite(V).all():
        errors.append(f"{cid}: the final mesh does not match the solver input's vertices")
        return
    if rec["status"] not in GEOMETRIC and not any(k in rec for k in ("gates", "measures", "coverage", "rows")):
        return                                                      # kept but never judged, and it claims nothing
    if not _same_tree(rec.get("start"), start_measures(inp)):
        errors.append(f"{cid}: the recorded starting measures differ from the solver input")
    m, g, cov = judge(case, inp, chains, V, tri)
    if g != rec.get("gates"):
        errors.append(f"{cid}: the recorded gates differ from the geometry: {sorted(k for k in g if g[k] != (rec.get('gates') or {}).get(k))}")
    bad = sorted(k for k in m if not _same_tree(m[k], (rec.get("measures") or {}).get(k, "absent")))
    if bad:
        errors.append(f"{cid}: the recorded measures differ from the geometry: {bad}")
    if not _same_tree(cov, rec.get("coverage")):
        errors.append(f"{cid}: the recorded coverage differs from the geometry")
    requal, rows = qualifying_recheck(case, inp, chains, V)
    if requal != rec.get("solver_qualifying_recheck"):
        errors.append(f"{cid}: the record says solver-qualifying is {rec.get('solver_qualifying_recheck')}, the geometry says {requal}")
    if not _same_tree(rows, rec.get("rows")):
        errors.append(f"{cid}: the recorded fresh rows differ from the geometry")
    if rec["status"] in GEOMETRIC and label_from(requal, g) != rec["status"]:
        errors.append(f"{cid}: status {rec['status']} contradicts the geometry ({label_from(requal, g)})")
    solver = json.loads((cdir / "solver.json").read_text())
    if solver.get("deadline_hit") is not False:
        errors.append(f"{cid}: status {rec['status']} but the solver's deadline record says {solver.get('deadline_hit')}")
    for k in ("qualifying", "stop", "iterations"):
        if solver.get(k) != (rec.get("solver") or {}).get(k):
            errors.append(f"{cid}: the case record's solver {k} differs from solver.json")


def _verify_case(bundle, case, a, errors, flags, historical):
    cid, cdir = case["id"], Path(bundle) / "cases" / case["id"]
    if a["status"] == "INTERRUPTED":
        flags.append(f"INTERRUPTED {cid}")
        if a.get("charge_note") != INTERRUPTED_NOTE or a["charged_s"] != _charged(cdir):
            errors.append(f"{cid}: interrupted but charged {a['charged_s']} s (expected {_charged(cdir)} s with the note)")
        return
    if not (cdir / "case.json").exists():
        errors.append(f"{cid}: no case.json")
        return
    rec = json.loads((cdir / "case.json").read_text())
    if rec["status"] != a["status"]:
        errors.append(f"{cid}: the ledger says {a['status']}, the case says {rec['status']}")
    if rec["status"] not in STATUSES:
        errors.append(f"{cid}: unknown status {rec['status']}")
    if any(rec.get(k) != case[k] for k in ("id", "field", "surface")):
        errors.append(f"{cid}: the case record names a different case")
    now = {str(f.relative_to(cdir)): pf.sha256(f) for f in cdir.rglob("*") if f.is_file()}
    if now != a.get("files"):
        errors.append(f"{cid}: its files no longer match the ledger")
    if not historical:
        if abs(_charged(cdir, rec) - a["charged_s"]) > 0.011:
            errors.append(f"{cid}: charged {a['charged_s']} s, its stages add to {_charged(cdir, rec)} s")
        _check_stages(rec, cdir, errors, flags)
        if (cdir / "solver.json").exists():
            _check_solver(case, cdir, rec, errors)
    if not (cdir / "triangulation.npz").exists():
        return
    s = surface(case["surface"])
    built = fm.triangulation(s)
    z = np.load(cdir / "triangulation.npz")
    for k in ("V", "F", "UV", "side", "corners", "edge", "edge_side", "nu", "nv"):      # before any cast
        if not _exactly(np.asarray(getattr(built, k)), z[k]) and not (z[k].dtype.kind == "f" and _same(getattr(built, k), z[k])):
            errors.append(f"{cid}: the triangulation's {k} differs from the rule")
    tri = _load_tri(cdir / "triangulation.npz")
    faces, vecs, w = fm.constraints(s, built, case["field"])
    saved_c = _txt(cdir / "constraints.txt") if (cdir / "constraints.txt").exists() else np.zeros((0, 5))
    if saved_c.shape != (len(faces), 5) or not np.array_equal(saved_c[:, 0], faces) or not _same(saved_c[:, 1:], np.c_[vecs, w]):
        errors.append(f"{cid}: the field constraints differ from the rule")
    prep = json.loads((cdir / "prepare.json").read_text())
    if not _same_tree(prep, prepare_record(case, built)):
        errors.append(f"{cid}: prepare.json differs from the rule")
    rdirs = _check_rounds(case, cdir, rec, tri, errors)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        off = tmp / "rebuilt.off"
        _write_off(off, built)
        if (cdir / "mesh.off").read_bytes() != off.read_bytes():
            errors.append(f"{cid}: mesh.off differs from the rebuilt triangulation")
        if (cdir / "raw.rawfield").exists():
            _replay_field(cdir, off, tmp, rec, errors, cid)
            _replay_match(off, cdir, rdirs, tmp, rec, errors, cid, historical)
            if rdirs and rec["status"] != "FIELD_INDEX_ERROR":
                _replay_integration(off, cdir, rdirs[-1], prep["length_ratio"], tmp, rec, errors, cid, historical)
    if historical or rec.get("kept_round") is None or not rdirs or rec["kept_round"] >= len(rdirs):
        return
    if (cdir / "clean.json").exists():
        _verify_clean(case, cdir, rec, tri, rdirs[rec["kept_round"]], errors)
    if (cdir / "final.txt").exists() and (cdir / "solver_input.npz").exists():
        _verify_final(case, cdir, rec, tri, errors)                 # whatever the status says


def verify(bundle: Path, historical=False) -> dict:
    """historical=True is an explicit mode for a folder made by earlier code: file integrity, its saved sources and the
    field/integration replay only, clearly flagged. It cannot certify clean-up or solves made with that older code."""
    bundle = Path(bundle)
    errors, flags = [], []
    if not (bundle / "manifest.json").exists():
        return dict(ok=False, errors=["no manifest: the run did not finish"], flags=flags)
    man = json.loads((bundle / "manifest.json").read_text())["files"]
    now = {str(p.relative_to(bundle)) for p in bundle.rglob("*") if p.is_file() and p.name != "manifest.json"}
    for f in sorted(now ^ set(man)):
        errors.append(f"{f}: {'not in the manifest' if f in now else 'listed in the manifest but missing'}")
    for f in sorted(now & set(man)):
        if pf.sha256(bundle / f) != man[f]:
            errors.append(f"{f}: hash mismatch")
    try:
        plan = json.loads((bundle / "plan.json").read_text())
        name = plan.get("plan")
        if name not in PLANS:
            return dict(ok=False, errors=errors + [f"unknown plan {name}"], flags=flags)
        src = json.loads((bundle / "source_sha256.json").read_text())
        programs = json.loads((bundle / "programs.json").read_text())
        attempts = json.loads((bundle / "attempts.json").read_text())
        results = json.loads((bundle / "results.json").read_text())
    except (OSError, ValueError) as e:
        return dict(ok=False, errors=errors + [f"a required record cannot be read: {e}"], flags=flags)
    for rel, h in src.items():
        if not (bundle / "source" / rel).exists() or pf.sha256(bundle / "source" / rel) != h:
            errors.append(f"source/{rel}: differs from its recorded digest")
    current = {str(p.relative_to(ROOT)) for p in _source_paths()}
    differs = sorted(r for r in set(src) | current if r not in src or r not in current or pf.sha256(ROOT / r) != src[r])
    changed = _program_problems(bundle)
    if historical:
        flags.append("HISTORICAL MODE: integrity, saved sources and field/integration replay only; clean-up and solves not re-judged")
        if differs:
            flags.append(f"made with earlier code: {len(differs)} source files differ from the current ones")
        if changed:
            flags.append(f"made with earlier programs: {changed}; replay used the current ones")
    else:
        if plan != _plan_record(name):
            errors.append("the plan and settings differ from the frozen ones")
        if differs:
            errors.append(f"the sources differ from the current reviewed files: {differs[:6]}")
        if changed:
            errors.append(f"the driver programs differ from this folder's: {changed}")
        for n in NOTICES:
            if not (bundle / "notices" / f"eigen_{n}").exists():
                errors.append(f"the licence notice eigen_{n} is missing")
        if not (bundle / "build_record.txt").exists() or (bundle / "build_record.txt").read_text() != (BIN / "build_record.txt").read_text():
            errors.append("build_record.txt differs from the current build")
    planned = {c["id"] for c in PLANS[name]}
    if set(attempts) - planned:
        errors.append(f"the ledger names cases outside the plan: {sorted(set(attempts) - planned)}")
    for case in PLANS[name]:
        a = attempts.get(case["id"])
        if a is None or a["status"] == "running":
            flags.append(f"NOT ATTEMPTED {case['id']}")
            continue
        try:
            _verify_case(bundle, case, a, errors, flags, historical)
        except Exception as e:                               # missing or malformed evidence is a failure, never a pass
            errors.append(f"{case['id']}: could not be checked: {type(e).__name__}: {e}")
    if not historical:
        try:
            if not _same_tree(_summary(bundle, name, attempts), results):
                errors.append("results.json differs from the summary rebuilt from the checked records")
        except Exception as e:
            errors.append(f"results.json could not be rebuilt: {type(e).__name__}: {e}")
    return dict(ok=not errors, errors=errors, flags=flags)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--plan", default="public", choices=sorted(PLANS))
    ap.add_argument("--resume")
    ap.add_argument("--verify")
    ap.add_argument("--historical", action="store_true", help="with --verify: a folder made by earlier code")
    ap.add_argument("--stage", choices=("prepare", "clean", "solve"))
    ap.add_argument("--case")
    ap.add_argument("--case-dir")
    ap.add_argument("--round-dir")
    a = ap.parse_args()
    if a.stage:
        case = next(c for c in PLANS[a.plan] if c["id"] == a.case)
        cdir = Path(a.case_dir)
        if a.stage == "prepare":
            stage_prepare(case, cdir)
        elif a.stage == "clean":
            stage_clean(case, cdir, Path(a.round_dir))
        else:
            stage_solve(case, cdir)
    elif a.verify:
        r = verify(Path(a.verify), historical=a.historical)
        print("VERIFY", "PASS" if r["ok"] else "FAIL")
        for e in r["errors"]:
            print("  ERROR", e)
        for f in r["flags"]:
            print("  FLAG", f)
        sys.exit(0 if r["ok"] else 1)
    elif a.resume:
        print(json.dumps(create(Path(a.resume), resume=True)["cases"], indent=1)[:4000])
    else:
        if not a.out:
            ap.error("--out is required")
        s = create(Path(a.out), plan=a.plan)
        for r in s["cases"]:
            print(r["id"], r["status"], r["charged_s"], r.get("why", ""))


if __name__ == "__main__":
    main()
