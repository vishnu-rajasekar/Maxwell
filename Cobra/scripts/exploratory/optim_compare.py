# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
"""Same Tang-style coupled equations, four optimisers. Stand-in saddle z = (x^2 - y^2) / 2R (no project geometry).
Variables: vertices V, face normals N, plane offsets d. Residuals: n_f . v - d_f (every corner), |n_f|^2 - 1,
optional surface proximity, tiny anchor to the seed. Metric: Cobra's planarity_residuals (normalised)."""
import json, sys, time
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spla
from scipy.optimize import minimize
sys.path.insert(0, "/Users/apple/Desktop/DEV/maxwell/Cobra/src")
from facade_copilot.planarity import planarity_residuals

RS = 40.0
def surf(x, y): return (x * x - y * y) / (2 * RS)

def grid(rot, ni=12, nj=9, h=2.5):
    t = np.radians(rot)
    I, J = np.meshgrid(np.arange(ni) - (ni - 1) / 2, np.arange(nj) - (nj - 1) / 2, indexing="ij")
    x, y = h * I, h * J
    X, Y = np.cos(t) * x - np.sin(t) * y, np.sin(t) * x + np.cos(t) * y
    V = np.c_[X.ravel(), Y.ravel(), surf(X.ravel(), Y.ravel())]
    idx = np.arange(ni * nj).reshape(ni, nj)
    F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
    return V, F

class Problem:
    def __init__(self, V0, F, w_prox=0.0, w_anchor=1e-10):
        self.V0, self.F, self.n, self.m = V0, F, len(V0), len(F)
        self.sp_, self.sa = np.sqrt(w_prox), np.sqrt(w_anchor)
        p = V0[F]; c = p.mean(1); N = np.linalg.svd(p - c[:, None])[2][:, 2]
        self.x0 = np.r_[V0.ravel(), N.ravel(), (N * c).sum(1)]
    def unpack(self, x):
        n, m = self.n, self.m
        return x[:3 * n].reshape(n, 3), x[3 * n:3 * n + 3 * m].reshape(m, 3), x[3 * n + 3 * m:]
    def res(self, x):
        V, N, d = self.unpack(x); F = self.F
        r1 = (N[:, None, :] * V[F]).sum(2) - d[:, None]
        return np.r_[r1.ravel(), 0.5 * ((N * N).sum(1) - 1), self.sp_ * (V[:, 2] - surf(V[:, 0], V[:, 1])),
                     self.sa * (V - self.V0).ravel()]
    def jac(self, x):
        V, N, d = self.unpack(x); F, n, m = self.F, self.n, self.m
        f = np.repeat(np.arange(m), 4); k = np.tile(np.arange(4), m); row = 4 * f + k; vi = F[f, k]
        R, C, W = [], [], []
        for c in range(3):
            R += [row, row]; C += [3 * vi + c, 3 * n + 3 * f + c]; W += [N[f, c], V[vi, c]]
        R.append(row); C.append(3 * n + 3 * m + f); W.append(-np.ones(4 * m))
        b = 4 * m
        for c in range(3):
            R.append(b + np.arange(m)); C.append(3 * n + 3 * np.arange(m) + c); W.append(N[:, c])
        b += m; iv = np.arange(n)
        R += [b + iv] * 3; C += [3 * iv, 3 * iv + 1, 3 * iv + 2]
        W += [self.sp_ * (-V[:, 0] / RS), self.sp_ * (V[:, 1] / RS), np.full(n, self.sp_)]
        b += n
        R.append(b + np.arange(3 * n)); C.append(np.arange(3 * n)); W.append(np.full(3 * n, self.sa))
        return sp.csr_matrix((np.concatenate(W), (np.concatenate(R), np.concatenate(C))), shape=(b + 3 * n, len(x)))
    def E(self, x):
        r = self.res(x); return 0.5 * r @ r
    def grad(self, x):
        return self.jac(x).T @ self.res(x)
    def planarity(self, x):
        return planarity_residuals(self.unpack(x)[0], self.F)["norm_max"]
    def deviation_mm(self, x):
        V = self.unpack(x)[0]
        q = np.sqrt(1 + (V[:, 0] / RS) ** 2 + (V[:, 1] / RS) ** 2)
        return float(np.abs(V[:, 2] - surf(V[:, 0], V[:, 1])).max() / q.max() * 1e3) if False else \
            float((np.abs(V[:, 2] - surf(V[:, 0], V[:, 1])) / q).max() * 1e3)

def run_gn(P, maxit=100, tmax=60):
    x, lam, t0, hist = P.x0.copy(), 1e-3, time.perf_counter(), []
    hist.append((0, 0.0, P.planarity(x)))
    for it in range(1, maxit + 1):
        r = P.res(x); J = P.jac(x); g = J.T @ r; A = (J.T @ J).tocsc(); I = sp.identity(len(x), format="csc")
        while True:
            dx = spla.spsolve(A + lam * I, -g); xn = x + dx; rn = P.res(xn)
            if rn @ rn < r @ r: x = xn; lam = max(lam / 3, 1e-12); break
            lam *= 4
            if lam > 1e10: break
        hist.append((it, time.perf_counter() - t0, P.planarity(x)))
        if hist[-1][2] < 1e-13 or time.perf_counter() - t0 > tmax or lam > 1e10: break
    return x, hist

def run_gd(P, maxit=200000, tmax=60):
    x, a, t0, hist = P.x0.copy(), 1e-2, time.perf_counter(), [(0, 0.0, P.planarity(P.x0))]
    E = P.E(x)
    for it in range(1, maxit + 1):
        g = P.grad(x); gg = g @ g
        while True:
            xn = x - a * g; En = P.E(xn)
            if En <= E - 1e-4 * a * gg: x, E = xn, En; a *= 1.5; break
            a *= 0.5
            if a < 1e-20: break
        if it % 25 == 0:
            hist.append((it, time.perf_counter() - t0, P.planarity(x)))
            if hist[-1][2] < 1e-13 or time.perf_counter() - t0 > tmax: break
    return x, hist

def run_adam(P, lr, maxit=200000, tmax=60, b1=0.9, b2=0.999):
    x, m_, v_, t0 = P.x0.copy(), 0, 0, time.perf_counter()
    hist = [(0, 0.0, P.planarity(x))]
    for it in range(1, maxit + 1):
        g = P.grad(x); m_ = b1 * m_ + (1 - b1) * g; v_ = b2 * v_ + (1 - b2) * g * g
        x = x - lr * (m_ / (1 - b1 ** it)) / (np.sqrt(v_ / (1 - b2 ** it)) + 1e-16)
        if it % 25 == 0:
            hist.append((it, time.perf_counter() - t0, P.planarity(x)))
            if hist[-1][2] < 1e-13 or time.perf_counter() - t0 > tmax: break
    return x, hist

def run_lbfgs(P, tmax=60):
    t0, hist = time.perf_counter(), [(0, 0.0, P.planarity(P.x0))]
    class Stop(Exception): pass
    def cb(xk):
        hist.append((len(hist), time.perf_counter() - t0, P.planarity(xk)))
        if hist[-1][2] < 1e-13 or time.perf_counter() - t0 > tmax: raise Stop
    try:
        r = minimize(P.E, P.x0, jac=P.grad, method="L-BFGS-B", callback=cb,
                     options=dict(maxiter=200000, maxfun=400000, ftol=0, gtol=0, maxcor=30))
        x = r.x
    except Stop:
        x = None
    return x, hist

def first_reach(hist, tol):
    for it, t, p in hist:
        if p <= tol: return it, t
    return None, None

if __name__ == "__main__":
    out = {}
    V0, F = grid(30)
    P = Problem(V0, F, w_prox=0.0, w_anchor=1e-10)
    print(f"seed planarity {P.planarity(P.x0):.2e}  ({len(V0)} vertices, {len(F)} quads)")
    runs = {"Gauss-Newton / LM (Tang-style)": run_gn(P), "L-BFGS": run_lbfgs(P), "Gradient descent (line search)": run_gd(P)}
    best = None
    for lr in (1e-2, 1e-3, 1e-4):
        x, h = run_adam(P, lr)
        if best is None or h[-1][2] < best[1][-1][2]: best = (x, h, lr)
    runs[f"Adam (best lr {best[2]:g})"] = best[:2]
    rows = []
    for name, (x, h) in runs.items():
        r = dict(method=name, final_planarity=h[-1][2], iterations=h[-1][0], seconds=round(h[-1][1], 2))
        for tol in (1e-3, 1e-6, 1e-10):
            it, t = first_reach(h, tol); r[f"reach_{tol:g}"] = None if it is None else [it, round(t, 3)]
        rows.append(r); print(r)
        out[name] = h
    # trade-off: planarity vs staying on the surface, Gauss-Newton optimum, aligned vs misaligned layout
    trade = {}
    for rot in (0, 30):
        V0, F = grid(rot); pts = []
        for wp in (1e-8, 1e-6, 1e-4, 1e-2, 1.0):
            Pp = Problem(V0, F, w_prox=wp, w_anchor=1e-10); x, h = run_gn(Pp, maxit=200, tmax=30)
            pts.append((wp, Pp.planarity(x), Pp.deviation_mm(x)))
        trade[rot] = pts; print("rot", rot, [(f"{a:g}", f"{b:.1e}", f"{c:.0f} mm") for a, b, c in pts])
    json.dump(dict(convergence=out, table=rows, tradeoff=trade), open(sys.argv[1], "w"))
