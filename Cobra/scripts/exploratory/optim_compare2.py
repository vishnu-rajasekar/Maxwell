# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
import json, sys, time
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spla
from optim_compare import grid, surf, RS, Problem, run_gd, run_adam, run_lbfgs, first_reach

class P2(Problem):
    """Per-vertex anchor weights (e.g. a fixed outline)."""
    def __init__(self, V0, F, w_prox=0.0, anchor=None):
        super().__init__(V0, F, w_prox, 0.0)
        self.av = np.zeros(len(V0)) if anchor is None else np.sqrt(anchor)
    def res(self, x):
        r = super().res(x); V = self.unpack(x)[0]
        r[-3 * self.n:] = (self.av[:, None] * (V - self.V0)).ravel(); return r
    def jac(self, x):
        J = super().jac(x).tolil(); n = self.n; b = J.shape[0] - 3 * n
        for i in range(n):
            for c in range(3): J[b + 3 * i + c, 3 * i + c] = self.av[i]
        return J.tocsr()

def run_gn_minnorm(P, maxit=60, tmax=60):
    """Tang-style: Newton projection onto the constraint set, minimum-norm step dx = -J^T (J J^T)^-1 r."""
    x, t0, hist = P.x0.copy(), time.perf_counter(), [(0, 0.0, P.planarity(P.x0))]
    for it in range(1, maxit + 1):
        r = P.res(x); J = P.jac(x)
        keep = np.flatnonzero(np.abs(J).sum(1).A.ravel() > 0)          # drop all-zero rows (no anchor)
        J, r = J[keep], r[keep]
        A = (J @ J.T).tocsc(); eps = 1e-14 * abs(A.diagonal()).max()
        x = x - J.T @ spla.spsolve(A + eps * sp.identity(A.shape[0], format="csc"), r)
        hist.append((it, time.perf_counter() - t0, P.planarity(x)))
        if hist[-1][2] < 1e-14 or time.perf_counter() - t0 > tmax: break
    return x, hist

def run_lm(P, maxit=300, tmax=30):
    x, lam = P.x0.copy(), 1e-3
    for it in range(maxit):
        r = P.res(x); J = P.jac(x); g = J.T @ r; A = (J.T @ J).tocsc(); I = sp.identity(len(x), format="csc")
        while True:
            xn = x + spla.spsolve(A + lam * I, -g); rn = P.res(xn)
            if rn @ rn < r @ r: x = xn; lam = max(lam / 3, 1e-12); break
            lam *= 4
            if lam > 1e10: return x
    return x

if __name__ == "__main__":
    V0, F = grid(30)
    P = P2(V0, F)                                                     # planarity only, free shape
    runs = {"Gauss-Newton (Tang-style)": run_gn_minnorm(P), "L-BFGS": run_lbfgs(P),
            "Gradient descent": run_gd(P)}
    best = None
    for lr in (1e-2, 1e-3, 1e-4):
        x, h = run_adam(P, lr)
        if best is None or h[-1][2] < best[1][-1][2]: best = (x, h, lr)
    runs[f"Adam (lr {best[2]:g})"] = best[:2]
    table = []
    for name, (x, h) in runs.items():
        r = dict(method=name, final=h[-1][2], iters=h[-1][0], secs=round(h[-1][1], 2))
        for tol in (1e-3, 1e-6, 1e-10):
            it, t = first_reach(h, tol); r[f"{tol:g}"] = None if it is None else (it, round(t, 3))
        table.append(r); print(r)
    # the price of the layout: stay on the surface with the outline fixed
    ni, nj = 12, 9; idx = np.arange(ni * nj).reshape(ni, nj)
    bnd = np.unique(np.r_[idx[0], idx[-1], idx[:, 0], idx[:, -1]])
    trade = {}
    for rot in (0, 30):
        V0, F = grid(rot); a = np.zeros(len(V0)); a[bnd] = 1e4; pts = []
        for wp in (1e-6, 1e-4, 1e-2, 1.0, 1e2):
            Pp = P2(V0, F, w_prox=wp, anchor=a); x = run_lm(Pp)
            pts.append((wp, Pp.planarity(x), Pp.deviation_mm(x)))
        trade[rot] = pts; print("outline fixed, rot", rot, [(f"{b:.1e}", f"{c:.0f} mm") for _, b, c in pts])
    # free outline, stay on the surface: what moves instead?
    V0, F = grid(30); Pp = P2(V0, F, w_prox=1e2); x = run_lm(Pp); V = Pp.unpack(x)[0]
    q = V[F]; q0 = V0[F]
    def ang(p):
        a_ = np.roll(p, 1, 1) - p; b_ = np.roll(p, -1, 1) - p
        return np.degrees(np.arccos(np.clip((a_ * b_).sum(2) / np.linalg.norm(a_, axis=2) / np.linalg.norm(b_, axis=2), -1, 1)))
    def area(p): return 0.5 * np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1).sum()
    free = dict(planarity=Pp.planarity(x), deviation_mm=Pp.deviation_mm(x),
                max_slide_mm=float(np.linalg.norm((V - V0)[:, :2], axis=1).max() * 1e3),
                outline_slide_mm=float(np.linalg.norm((V - V0)[bnd, :2], axis=1).max() * 1e3),
                corner_angles_seed=[float(ang(q0).min()), float(ang(q0).max())],
                corner_angles_final=[float(ang(q).min()), float(ang(q).max())], area_ratio=float(area(q) / area(q0)))
    print("outline free, on surface:", free)
    json.dump(dict(convergence={k: v[1] for k, v in runs.items()}, table=table, tradeoff=trade, free=free,
                   seed_V=grid(30)[0].tolist(), F=grid(30)[1].tolist(), free_V=V.tolist()), open("results2.json", "w"))
