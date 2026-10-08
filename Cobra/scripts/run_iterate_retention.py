#!/usr/bin/env python3
"""
Increment 02 evidence script: valid-iterate retention (Cobra/INCREMENT_02.md).

    python scripts/run_iterate_retention.py          (from Cobra/)

Deterministic. Writes runs/iterate_retention/{metrics.json, comparison.png,
geometry.npz, <case>_<method>_{retained,terminal}.obj}. Never raises on a
failed check; failures are recorded.

Every constant that matters is IMPORTED from Increment 01's evidence script
(surface, integration, budgets, thresholds, validity, boundary rule), so the
only difference from Increment 01 is the retention rule and the extra
direction cases, both fixed in INCREMENT_02.md before this script ran.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np

import run_implicit_saddle as reg
from facade_copilot.experiments import implicit_saddle as ex
from facade_copilot.experiments import iterate_retention as ir

OUT = ROOT / "runs" / "iterate_retention"
INC01_METRICS = ROOT / "runs" / "implicit_saddle" / "metrics.json"


def intent_dev(desc):
    d = desc["direction_error_vs_supplied_intent_deg"]
    return 0.5 * (d["family1_mean_deg"] + d["family2_mean_deg"])


def run_case(case, surface, L):
    sup_fn = lambda x, y: ir.case_field(case, x, y, reg.SURFACE_A)
    adj_fn = ir.adjusted_case_field(case, reg.SURFACE_A)
    t0 = time.perf_counter()
    nets = {
        "direct": ex.integrate_network(f"{case}_supplied", ex.sample_field(sup_fn, reg.FINE_NODES, reg.FINE_EXTENT),
                                       reg.H, reg.DOMAIN, reg.STRONG_WEIGHT, reg.SURFACE_A),
        "field": ex.integrate_network(f"{case}_adjusted", ex.sample_field(adj_fn, reg.FINE_NODES, reg.FINE_EXTENT),
                                      reg.H, reg.DOMAIN, reg.STRONG_WEIGHT, reg.SURFACE_A),
    }
    own = {"direct": sup_fn, "field": adj_fn}
    t_int = time.perf_counter() - t0

    # fixture statistics on the 41 x 41 check grid
    g = np.linspace(reg.DOMAIN[0], reg.DOMAIN[1], reg.CHECK_GRID)
    X, Y = np.meshgrid(g, g, indexing="ij")
    P = ex.S_point(X.ravel(), Y.ravel(), reg.SURFACE_A)
    D1, D2 = sup_fn(X.ravel(), Y.ravel())
    A1, A2 = adj_fn(X.ravel(), Y.ravel())
    fixture = dict(
        supplied_defect=ex.conjugacy_residual(P, D1, D2, reg.SURFACE_A).stats(),
        adjusted_defect=ex.conjugacy_residual(P, A1, A2, reg.SURFACE_A).stats(),
        supplied_separation_min_deg=float(ex.line_angle_deg(D1, D2).min()),
        intent_change_deg=dict(family1=reg.stats(ex.line_angle_deg(A1, D1)),
                               family2=reg.stats(ex.line_angle_deg(A2, D2))))
    fixture["checks"] = dict(
        defect_nontrivial=fixture["supplied_defect"]["rms"] >= reg.PERTURB_RMS_MIN,
        families_separated=fixture["supplied_separation_min_deg"] >= ex.DEPENDENT_ANGLE_DEG)

    pre = {m: reg.describe(n, n.V, surface, L, own[m], sup_fn) for m, n in nets.items()}
    cs, cf = pre["direct"]["validity"]["coverage"], pre["field"]["validity"]["coverage"]
    ratio = abs(pre["direct"]["n_faces"] - pre["field"]["n_faces"]) / max(pre["direct"]["n_faces"], pre["field"]["n_faces"])
    comparable = bool(pre["direct"]["validity"]["valid"] and pre["field"]["validity"]["valid"]
                      and ratio <= reg.COMPARABLE_FACE_RATIO and np.isfinite(cs) and np.isfinite(cf)
                      and cs >= reg.COMPARABLE_MIN_COVERAGE and cf >= reg.COMPARABLE_MIN_COVERAGE
                      and abs(cs - cf) <= reg.COMPARABLE_MAX_COVERAGE_DIFF)

    target = reg.FLAT_TARGET_REL * L
    methods, traces, geom = {}, {}, {}
    for m, n in nets.items():
        tr = ir.traced_run(n, surface, reg.PHASE_A, reg.PHASE_B, reg.VALIDITY, reg.DOMAIN)
        k = ir.retain_first_qualifying(tr.flatness, tr.valid, target)     # the same call for both methods
        Vt = tr.iterates[-1]
        term = reg.describe(n, Vt, surface, L, own[m], sup_fn, segs0=tr.segs, V_pre=n.V,
                            cov_pre=pre[m]["validity"]["coverage"])
        ret = None
        if k is not None:
            Vr = tr.iterates[k]
            ret = reg.describe(n, Vr, surface, L, own[m], sup_fn, segs0=tr.segs, V_pre=n.V,
                               cov_pre=pre[m]["validity"]["coverage"])
        n_qual = int(sum(1 for f, v in zip(tr.flatness, tr.valid) if v and f <= target))
        methods[m] = dict(
            accepted=k is not None, retained_iteration=k,
            phase_of_retention=(None if k is None else ("input" if k == 0 else
                                ("A" if k <= tr.phase_a_len else "B"))),
            retained=ret, terminal=term,
            terminal_qualifies=bool(tr.valid[-1] and tr.flatness[-1] <= target),
            n_qualifying_iterates=n_qual, n_valid_iterates=int(sum(tr.valid)),
            runtime_full_budget_s=tr.runtime_s)
        traces[m] = dict(flatness_abs=list(tr.flatness), flatness_rel_L=[f / L for f in tr.flatness],
                         valid=tr.valid)
        geom[m] = dict(F=n.F, V_pre=n.V, V_terminal=Vt, V_retained=(None if k is None else tr.iterates[k]))
        print(f"  {case:13s} {m:6s}: retained at {k}  (qualifying iterates {n_qual}/61, "
              f"terminal flat/L {tr.flatness[-1] / L:.2e} valid {tr.valid[-1]})")

    def summ(m):
        r = methods[m]
        if not r["accepted"]:
            return dict(accepted=False, retained_iteration=None, surface_dev=float("inf"), intent_dev=float("inf"))
        return dict(accepted=True, retained_iteration=r["retained_iteration"],
                    surface_dev=r["retained"]["surface_deviation_vertices_abs"]["max"],
                    intent_dev=intent_dev(r["retained"]))
    outcome = ir.case_outcome(summ("direct"), summ("field"), reg.TIE_BAND)
    return dict(fixture=fixture, comparable=comparable,
                comparability=dict(face_ratio=ratio, coverage_direct=cs, coverage_field=cf),
                pre=pre, methods=methods, outcome=outcome, traces=traces,
                integration_seconds=t_int), geom


def c1_anchor(c1):
    """Acceptance check 3: C1's terminal outcome reproduces Increment 01."""
    old = json.loads(INC01_METRICS.read_text())["criterion5_planarization"]
    pairs = {"direct": "supplied", "field": "adjusted"}
    keys = ["flatness_rel_L", "surface_deviation_vertices_abs", "surface_deviation_vertices_rel_L",
            "fairness", "direction_error_vs_supplied_intent_deg", "displacement_over_h",
            "boundary_max_distance_from_initial_outline", "accepted_pq"]
    detail = {}
    for m, o in pairs.items():
        new_t = reg.jsonable(c1["methods"][m]["terminal"])
        old_t = old[o]["post"]
        detail[m] = {k: new_t[k] == old_t[k] for k in keys}
        detail[m]["validity"] = all(new_t["validity"][k] == old_t["validity"][k]
                                    for k in old_t["validity"] if k != "failures") and \
                                new_t["validity"]["failures"] == old_t["validity"]["failures"]
        detail[m]["trace_flatness"] = c1["traces"][m]["flatness_abs"] == old[o]["trace_max_flatness"]
        detail[m]["trace_valid"] = c1["traces"][m]["valid"] == old[o]["trace_valid"]
    return dict(passed=all(all(d.values()) for d in detail.values()), detail=detail)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    surface = ex.ImplicitSaddleSurface(reg.SURFACE_A)
    L = ex.domain_diagonal(reg.SURFACE_A, reg.DOMAIN)
    cases, geoms = {}, {}
    for case in ir.CASES:
        print(f"case {case}")
        cases[case], geoms[case] = run_case(case, surface, L)
        print(f"  -> {cases[case]['outcome']['outcome']}  (comparable={cases[case]['comparable']})")

    agg = ir.aggregate_verdict({k: v["outcome"] for k, v in cases.items()},
                               {k: v["comparable"] for k, v in cases.items()})
    anchor = c1_anchor(cases["C1_inc01"])
    fixtures_ok = all(all(v["fixture"]["checks"].values()) for v in cases.values())
    retention_matters = {k: {m: (v["methods"][m]["accepted"] and not v["methods"][m]["terminal_qualifies"])
                             for m in ("direct", "field")} for k, v in cases.items()}
    print("aggregate:", agg)
    print("C1 reproduces Increment 01:", anchor["passed"])

    arrays = {}
    for case, gm in geoms.items():
        for m, g in gm.items():
            arrays[f"{case}_{m}_F"] = g["F"]
            arrays[f"{case}_{m}_V_pre"] = g["V_pre"]
            arrays[f"{case}_{m}_V_terminal"] = g["V_terminal"]
            ex.write_obj(OUT / f"{case}_{m}_terminal.obj", g["V_terminal"], g["F"],
                         f"Increment 02 {case} {m}: terminal iterate (no retention)")
            if g["V_retained"] is not None:
                arrays[f"{case}_{m}_V_retained"] = g["V_retained"]
                ex.write_obj(OUT / f"{case}_{m}_retained.obj", g["V_retained"], g["F"],
                             f"Increment 02 {case} {m}: retained iterate "
                             f"{cases[case]['methods'][m]['retained_iteration']}")
    np.savez(OUT / "geometry.npz", **arrays)

    metrics = dict(
        increment="02 valid-iterate retention",
        spec="Cobra/INCREMENT_02.md",
        inherited_from_increment_01=dict(
            phase_A=reg.dataclasses.asdict(reg.PHASE_A), phase_B=reg.dataclasses.asdict(reg.PHASE_B),
            flat_target_rel=reg.FLAT_TARGET_REL, L=L, h=reg.H, tie_band=reg.TIE_BAND,
            validity=reg.dataclasses.asdict(reg.VALIDITY),
            boundary="each network's boundary vertices glide on its own initial outline"),
        retention_rule="first iterate k in 0..60 that is valid AND max flatness <= 1e-8 L",
        checks=dict(fixtures=fixtures_ok, c1_reproduces_increment_01=anchor["passed"]),
        c1_anchor=anchor,
        aggregate=agg,
        retention_changed_outcome=retention_matters,
        cases=cases,
        total_seconds=time.perf_counter() - t0,
    )
    (OUT / "metrics.json").write_text(json.dumps(reg.jsonable(metrics), indent=2) + "\n")

    from facade_copilot.experiments.iterate_retention_figures import render
    render(OUT, cases, geoms, L, reg.FLAT_TARGET_REL, reg.PHASE_A.max_iters, agg)
    print(f"wrote {OUT.relative_to(ROOT)}  ({time.perf_counter() - t0:.0f}s)")


if __name__ == "__main__":
    main()
