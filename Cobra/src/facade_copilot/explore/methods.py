"""Layout method adapters (INCREMENT_06_PLUGGABLE_EXPLORE.md)."""
from __future__ import annotations

import numpy as np

from .base import LayoutMethod, Proposal, register
from .networks import extract_lattice, integrate_network


def _orient(c, frame_dir, Su, Sv):
    d = c[:, :1] * Su + c[:, 1:] * Sv
    s = np.sign((d * frame_dir).sum(1)); s[s == 0] = 1
    return c * s[:, None]


def comb_line_fields(da, db, shape, seed_dir):
    """Assign two unordered line fields (da, db: (k, 3) per cell) to families
    consistently by continuity: breadth-first over the cell grid, each cell's
    family-1 direction is the one more parallel to its already-assigned
    neighbour's, with the sign matched. Labelling by a fixed rule (e.g.
    "closer to u") swaps families where the directions pass 45 degrees and
    folds the integrated network."""
    from collections import deque
    m, n = shape
    da = da.reshape(m, n, 3); db = db.reshape(m, n, 3)
    t1 = np.zeros_like(da); t2 = np.zeros_like(da); seen = np.zeros((m, n), bool)
    i0, j0 = m // 2, n // 2
    sd = seed_dir.reshape(m, n, 3)[i0, j0]
    a, b = (da[i0, j0], db[i0, j0]) if abs(da[i0, j0] @ sd) >= abs(db[i0, j0] @ sd) else (db[i0, j0], da[i0, j0])
    t1[i0, j0] = a * np.sign(a @ sd or 1); t2[i0, j0] = b
    seen[i0, j0] = True
    q = deque([(i0, j0)])
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k, l = i + di, j + dj
            if 0 <= k < m and 0 <= l < n and not seen[k, l]:
                ref1 = t1[i, j]
                a, b = (da[k, l], db[k, l]) if abs(da[k, l] @ ref1) >= abs(db[k, l] @ ref1) else (db[k, l], da[k, l])
                t1[k, l] = a * (1 if a @ ref1 >= 0 else -1)
                t2[k, l] = b * (1 if b @ t2[i, j] >= 0 else -1)
                seen[k, l] = True
                q.append((k, l))
    return t1.reshape(-1, 3), t2.reshape(-1, 3)


def principal_fields(ref):
    def fn(fr, U, W, shape=None):
        su = fr.Su / np.linalg.norm(fr.Su, axis=1)[:, None]
        t1, t2 = comb_line_fields(fr.d1, fr.d2, shape, su)
        e1 = _orient(ref.to_chart(fr.Su, fr.Sv, t1), t1, fr.Su, fr.Sv)
        e2 = _orient(ref.to_chart(fr.Su, fr.Sv, t2), t2, fr.Su, fr.Sv)
        # global sign so that family 2 runs with +v on average (only fixes the level direction)
        if np.mean((e2[:, :1] * fr.Su + e2[:, 1:] * fr.Sv) * fr.Sv) < 0:
            e2 = -e2
        if np.mean((e1[:, :1] * fr.Su + e1[:, 1:] * fr.Sv) * fr.Su) < 0:
            e1 = -e1
        return e1, e2
    return fn


def conjugate_fields(keep):
    """keep='u': family 1 = iso-v lines (direction S_u, exactly the design's
    u-lines and the v = 0 outline); family 2 = its conjugate direction X,
    II(S_u, X) = 0  ->  X = (-M, L) in chart coefficients. keep='v' is symmetric."""
    def fn(fr, U, W, shape=None):
        L, M, N = fr.II[:, 0, 0], fr.II[:, 0, 1], fr.II[:, 1, 1]
        one, zero = np.ones_like(L), np.zeros_like(L)
        if keep == "u":
            e1 = np.stack([one, zero], 1)
            e2 = _orient(np.stack([-M, L], 1), fr.Sv, fr.Su, fr.Sv)
        else:
            e2 = np.stack([zero, one], 1)
            e1 = _orient(np.stack([N, -M], 1), fr.Su, fr.Su, fr.Sv)
        return e1, e2
    return fn


def _network_proposal(method, variant, ctx, field_fn, psi_zero_side, notes):
    net = integrate_network(ctx.reference, ctx.window, field_fn, ctx.spacing_mm, psi_zero_side=psi_zero_side)
    V, F, UV, on_v0 = extract_lattice(ctx.reference, net, psi_zero_side=psi_zero_side)
    # seed hygiene (same rule for every network method): panels already invalid in
    # the integrated network (folds, slivers) are dropped and counted, never finished
    n_dropped = 0
    if len(F):
        from ..planarity import shape_state
        q = V[F]
        Nr = np.zeros((len(F), 3))
        for k in range(4):
            Nr += np.cross(q[:, k], q[:, (k + 1) % 4])
        nb = np.linalg.norm(Nr, axis=1)
        sn = ctx.reference.frame(*ctx.reference.closest_uv(q.mean(axis=1)).T).N
        Nr = sn * np.sign((Nr * sn).sum(1))[:, None]          # orientation from the surface normal
        ok, _ = shape_state(V, F, Nr, 750.0, 30.0)
        ok &= nb > 0
        n_dropped = int((~ok).sum())
        F = F[ok]
        used = np.unique(F)
        remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
        on_v0 = remap[np.intersect1d(on_v0, used)]
        V, UV, F = V[used], UV[used], remap[F]
    p = Proposal(method.id, variant, method.panel_system, method.structure_system, V.copy(), F,
                 seed_V=V.copy(), uv=UV,
                 fixed=on_v0 if psi_zero_side == "v0" else np.zeros(0, int),
                 params=dict(spacing_mm=ctx.spacing_mm, fold_fraction=net["fold_fraction"],
                             min_field_angle_deg=net["min_field_angle_deg"],
                             p05_field_angle_deg=net["p05_field_angle_deg"], seed_panels_dropped=n_dropped),
                 notes=list(notes))
    if net["fold_fraction"] > 0:
        p.notes.append(f"integration folds in {100 * net['fold_fraction']:.1f}% of cells")
    return p


@register
class SuppliedGrid(LayoutMethod):
    id = "supplied"
    name = "Supplied design grid"
    rationale = "Baseline: the designer's own layout, finished to numerical planarity if it can be."
    scenario = "baseline"

    def propose(self, ctx, budget):
        ni, nj = ctx.design_V.shape[:2]
        idx = np.arange(ni * nj).reshape(ni, nj)
        F = np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)
        V = ctx.design_V.reshape(-1, 3)
        return [Proposal(self.id, "as_designed", self.panel_system, self.structure_system, V.copy(), F,
                         seed_V=V.copy(), fixed=idx[:, 0].ravel())]


@register
class PrincipalNetwork(LayoutMethod):
    id = "principal"
    name = "Principal-curvature network"
    rationale = ("Principal lines form an orthogonal conjugate net: planar quads with torsion-free nodes "
                 "approximate the surface without degenerating (no asymptotic collapse).")
    references = ("Zadravec, Schiftner, Wallner 2010", "Pottmann et al., Architectural Geometry 2015",
                  "Schling et al. 2022 (principal lines for PQ panels / torsion-free nodes)")
    scenario = "S1: flat glass, new structural grid allowed"

    def propose(self, ctx, budget):
        return [_network_proposal(self, "h2500", ctx, principal_fields(ctx.reference), None,
                                  ["does not follow the outline: edge panels need trimming"])]


@register
class ConjugateToDesignU(LayoutMethod):
    id = "conjugate_to_design_u"
    name = "Design u-lines kept, conjugate transversals"
    rationale = ("Keeps the design's long lines (iso-v, including the arched outline) and replaces the "
                 "transversals by their conjugate directions, so quads can be planar while the primary "
                 "line character and the outline are preserved.")
    references = ("Zadravec, Schiftner, Wallner 2010 (conjugate direction fields)",)
    scenario = "S3: keep the design's line character"

    def propose(self, ctx, budget):
        return [_network_proposal(self, "h2500", ctx, conjugate_fields("u"), "v0",
                                  ["family 1 = the design's iso-v lines, exactly"])]


@register
class ConjugateToDesignV(LayoutMethod):
    id = "conjugate_to_design_v"
    name = "Design v-lines kept, conjugate longitudinals"
    rationale = "As above with the other family kept; the v-lines run close to asymptotic directions."
    references = ("Zadravec, Schiftner, Wallner 2010",)
    scenario = "S3: keep the design's line character"

    def propose(self, ctx, budget):
        return [_network_proposal(self, "h2500", ctx, conjugate_fields("v"), None,
                                  ["family 2 = the design's iso-u lines, exactly; outline not a lattice line"])]


@register
class StructurePlusCladding(LayoutMethod):
    id = "structure_plus_cladding"
    name = "Supplied laths + separate principal PQ cladding"
    rationale = ("Keep the supplied lath network as the structure (it may follow asymptotic-like lines on "
                 "purpose) and clad it with a separate principal-curvature PQ layer on brackets, as in "
                 "Schling's asymptotic envelope prototype and AAG facade.")
    references = ("Schling & Wan 2022", "Schling, Wang, Hoyer, Pottmann 2022 (AAG webs, geodesic mullions)")
    scenario = "S2: keep the supplied laths"
    structure_system = "separate_network"

    def propose(self, ctx, budget):
        p = _network_proposal(self, "principal_cladding_h2500", ctx, principal_fields(ctx.reference), None,
                              ["cladding = principal network; structure = supplied laths, unchanged"])
        ni, nj = ctx.design_V.shape[:2]
        idx = np.arange(ni * nj).reshape(ni, nj)
        E = np.vstack([np.stack([idx[:-1, :].ravel(), idx[1:, :].ravel()], 1),
                       np.stack([idx[:, :-1].ravel(), idx[:, 1:].ravel()], 1)])
        p.structure_V, p.structure_E = ctx.design_V.reshape(-1, 3).copy(), E
        return [p]


@register
class TangHybridCircular(LayoutMethod):
    id = "tang_hybrid_circular"
    name = "Tang hybrid: planar + circular + fair (off-surface allowed)"
    rationale = ("Keep a regular topology; make every panel planar AND circular (hard constraints, Tang et "
                 "al. 2014) with polyline fairness as a soft energy and only weak attraction to the design "
                 "surface. Circular meshes are discrete curvature-line nets (Pottmann & Wallner), with "
                 "offsets and torsion-free nodes; nodes may leave the surface by design.")
    references = ("Tang, Sun, Gomes, Wallner, Pottmann 2014 (guided projection)",
                  "Pottmann & Wallner 2008 (circular/conical meshes)", "INCREMENT_07_TANG_HYBRID.md")
    scenario = "S4: planar, circular and fair panels; surface fidelity traded off"
    panel_system = "flat_circular_quad"

    def propose(self, ctx, budget):
        from ..planarize.tang_hybrid import HybridConfig, grid_polylines, solve_hybrid
        ni, nj = ctx.design_V.shape[:2]
        idx = np.arange(ni * nj).reshape(ni, nj)
        F = np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)
        Vs = ctx.design_V.reshape(-1, 3)
        R = ctx.reference

        def project_m(Pm):
            uv = R.closest_uv(Pm * 1000.0); fr = R.frame(uv[:, 0], uv[:, 1]); return fr.P * 1e-3, fr.N
        cfg = HybridConfig(**budget.get("hybrid", {}))
        res = solve_hybrid(Vs * 1e-3, F, grid_polylines(ni, nj), project_m, cfg)
        p = Proposal(self.id, f"fair{cfg.w_fair}_prox{cfg.w_prox}", self.panel_system, self.structure_system,
                     res.V * 1e3, F, seed_V=Vs.copy(), fixed=np.zeros(0, int),
                     params=dict(config=cfg.__dict__), notes=["finished by its own hybrid solver"])
        p.finisher = dict(stop=res.stop_reason, iterations=res.iterations, converged=bool(res.converged),
                          own_solver=True)
        return [p]


@register
class CurvatureLineHybrid(LayoutMethod):
    id = "curvature_line_hybrid"
    name = "Traced curvature-line net + Tang hybrid (planar, circular, fair)"
    rationale = ("Seed with curvature lines traced on the exact design surface (circular meshes are their "
                 "discrete form), then let Tang-style guided projection make every panel planar and "
                 "circular while tangential fairness evens the line spacing; nodes may leave the surface.")
    references = ("Tang et al. 2014", "Pottmann & Wallner 2008", "Alliez et al. 2003 (curvature-line tracing)",
                  "INCREMENT_07_TANG_HYBRID.md")
    scenario = "S4: planar, circular and fair panels; surface fidelity traded off"
    panel_system = "flat_circular_quad"

    def propose(self, ctx, budget):
        from ..planarize.tang_hybrid import HybridConfig, grid_polylines, solve_hybrid
        from .networks import traced_principal_grid
        R = ctx.reference
        lat = traced_principal_grid(R, ctx.window, ctx.spacing_mm)
        if lat is None:
            return []
        Vs, ni, nj, UV = lat
        idx = np.arange(ni * nj).reshape(ni, nj)
        F = np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)

        def project_m(Pm):
            uv = R.closest_uv(Pm * 1000.0); fr = R.frame(uv[:, 0], uv[:, 1]); return fr.P * 1e-3, fr.N
        cfg = HybridConfig(**budget.get("hybrid", dict(w_fair=1.0, w_prox=1.0)))
        res = solve_hybrid(Vs * 1e-3, F, grid_polylines(ni, nj), project_m, cfg)
        p = Proposal(self.id, f"h{int(ctx.spacing_mm)}", self.panel_system, self.structure_system, res.V * 1e3, F,
                     seed_V=Vs.copy(), uv=UV, fixed=np.zeros(0, int), params=dict(grid=[ni, nj]),
                     notes=["traced curvature-line seed; finished by the hybrid solver"])
        p.finisher = dict(stop=res.stop_reason, iterations=res.iterations, converged=bool(res.converged), own_solver=True)
        return [p]


PLANNED = [
    dict(id="geodesic_strips", panel_system="developable_strip", basis="Schling et al. 2022; Natterer ribbed shells",
         note="straight flat strips along geodesics; needs a developability contract"),
    dict(id="asymptotic_lamellas", panel_system="separate (AGG/AAG webs)", basis="Schling et al. 2018, 2022",
         note="straight lamellas normal to the surface; triangulated by geodesics"),
    dict(id="cold_bent_quads", panel_system="cold_bent_quad", basis="existing d/52 cold-bend screen",
         note="relaxes flatness to a cold-bend allowance; separate contract"),
    dict(id="feature_coarse_layout", panel_system="flat_quad", basis="Piker; Oval et al. 2018/2019",
         note="needs declared supports/openings; irregular vertices placed by the designer"),
]
