# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
"""Direction fields on the roof NURBS (exact evaluation via Cobra's NurbsReference), traced as
evenly spaced streamlines. Output in model units (mm). Local only: project geometry."""
import json, sys, time
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.interpolate import RegularGridInterpolator

sys.path.insert(0, "/Users/apple/Desktop/DEV/maxwell/Cobra/src")
from facade_copilot.explore.reference import NurbsReference

SRC, OUT = sys.argv[1], sys.argv[2]
H = float(sys.argv[3]) if len(sys.argv) > 3 else 3000.0      # line spacing, mm
DS = 400.0                                                     # trace step, mm
R = NurbsReference.from_3dm(SRC)
(u0, u1), (v0, v1) = R.domain
eps_u, eps_v = 1e-6 * (u1 - u0), 1e-6 * (v1 - v0)
U0, U1, V0, V1 = u0 + eps_u, u1 - eps_u, v0 + eps_v, v1 - eps_v
Z = np.array([0.0, 0.0, 1.0])


def unit(a):
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return a / n


def frame(uv):
    return R.frame(uv[:, 0], uv[:, 1])


def conj_to(fr, t):
    """3D unit direction conjugate to tangent t: II(t, w) = 0."""
    ab = R.to_chart(fr.Su, fr.Sv, t)
    p = np.einsum("nij,nj->ni", fr.II, ab)
    cd = np.stack([-p[:, 1], p[:, 0]], -1)
    return unit(cd[:, :1] * fr.Su + cd[:, 1:] * fr.Sv)


aniso_ref = None


def fam_principal(k):
    def f(fr):
        d = (fr.d1 if k == 0 else fr.d2).copy()
        d[(fr.k2 - fr.k1) < 0.03 * aniso_ref] = np.nan             # near an umbilic: undefined
        return d[:, None, :]
    return f


def fam_asymptotic(fr):
    k1, k2 = fr.k1, fr.k2
    ok = (k1 < 0) & (k2 > 0) & (-k1 * k2 > (0.02 * aniso_ref) ** 2)
    th = np.arctan(np.sqrt(np.clip(-k1 / np.where(k2 > 0, k2, np.nan), 0, None)))
    a = np.cos(th)[:, None] * fr.d1 + np.sin(th)[:, None] * fr.d2
    b = np.cos(th)[:, None] * fr.d1 - np.sin(th)[:, None] * fr.d2
    a[~ok] = np.nan; b[~ok] = np.nan
    return np.stack([a, b], 1)


def _slope(fr):
    g = Z - (fr.N @ Z)[:, None] * fr.N
    t = -unit(g)
    t[np.linalg.norm(g, axis=1) < 0.02] = np.nan
    return t


def fam_iso(k):
    return lambda fr: unit(fr.Su if k == 0 else fr.Sv)[:, None, :]


def fam_conj_iso(fr):                       # conjugate to the u-direction (iso-v lines)
    su = unit(fr.Su); w = conj_to(fr, su)
    w[np.abs((w * su).sum(1)) > 0.97] = np.nan                     # u-direction asymptotic: net degenerates
    return w[:, None, :]


def fam_descent(fr):
    return _slope(fr)[:, None, :]


def fam_contour(fr):
    return unit(np.cross(fr.N, _slope(fr)))[:, None, :]


def fam_conj_descent(fr):
    t = _slope(fr); w = conj_to(fr, np.nan_to_num(t))
    w[np.isnan(t[:, 0]) | (np.abs((w * np.nan_to_num(t)).sum(1)) > 0.97)] = np.nan
    return w[:, None, :]


# --- smooth cross field (4-RoSy): curvature-weighted principal data + boundary alignment ---
def cross_field(ell=4000.0):
    nu, nv = 181, 61
    uu, vv = np.linspace(U0, U1, nu), np.linspace(V0, V1, nv)
    UU, VV = np.meshgrid(uu, vv, indexing="ij")
    fr = frame(np.c_[UU.ravel(), VV.ravel()])
    t1 = unit(fr.Su); t2 = np.cross(fr.N, t1)
    phi = np.arctan2((fr.d1 * t2).sum(1), (fr.d1 * t1).sum(1))
    a = (fr.k2 - fr.k1) / aniso_ref
    zdat = np.exp(4j * phi)
    P = fr.P.reshape(nu, nv, 3)
    idx = np.arange(nu * nv).reshape(nu, nv)
    rows, cols, vals = [], [], []
    def edge(i, j, w):
        rows.extend([i, j, i, j]); cols.extend([i, j, j, i]); vals.extend([w, w, -w, -w])
    hu = np.linalg.norm(P[1:] - P[:-1], axis=2); hv = np.linalg.norm(P[:, 1:] - P[:, :-1], axis=2)
    for (i, j), w in zip(zip(idx[:-1].ravel(), idx[1:].ravel()), (1 / hu ** 2).ravel()): edge(i, j, w)
    for (i, j), w in zip(zip(idx[:, :-1].ravel(), idx[:, 1:].ravel()), (1 / hv ** 2).ravel()): edge(i, j, w)
    n = nu * nv
    Lap = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    wd = np.clip(a, 0, None) / ell ** 2
    rhs = wd * zdat
    bnd = np.zeros((nu, nv), bool); bnd[[0, -1], :] = True; bnd[:, [0, -1]] = True
    phib = np.zeros((nu, nv))
    sv = unit(fr.Sv).reshape(nu, nv, 3)
    phib[[0, -1], :] = np.arctan2((sv * t2.reshape(nu, nv, 3)).sum(2), (sv * t1.reshape(nu, nv, 3)).sum(2))[[0, -1], :]
    wb = np.where(bnd.ravel(), 50.0 / ell ** 2, 0.0)
    rhs = rhs + wb * np.exp(4j * phib.ravel())
    from scipy.sparse import diags
    A = Lap + diags(wd + wb)
    zr = spsolve(A.tocsc(), rhs.real); zi = spsolve(A.tocsc(), rhs.imag)
    zg = (zr + 1j * zi).reshape(nu, nv)
    ire = RegularGridInterpolator((uu, vv), zg.real); iim = RegularGridInterpolator((uu, vv), zg.imag)
    # singularities: winding of z around each cell / 4
    ang = np.angle(zg)
    def wrap(x): return (x + np.pi) % (2 * np.pi) - np.pi
    w = (wrap(ang[1:, :-1] - ang[:-1, :-1]) + wrap(ang[1:, 1:] - ang[1:, :-1])
         + wrap(ang[:-1, 1:] - ang[1:, 1:]) + wrap(ang[:-1, :-1] - ang[:-1, 1:])) / (2 * np.pi)
    sing = []
    for i, j in zip(*np.nonzero(np.abs(w) > 0.5)):
        uvc = np.array([[(uu[i] + uu[i + 1]) / 2, (vv[j] + vv[j + 1]) / 2]])
        sing.append(dict(uv=uvc[0].tolist(), P=R(uvc[:, 0], uvc[:, 1])[0].tolist(), index=float(np.round(w[i, j]) / 4)))
    def f(fr):
        uvq = fr._uv
        zq = ire(uvq) + 1j * iim(uvq)
        th = np.angle(zq) / 4
        t1 = unit(fr.Su); t2 = np.cross(fr.N, t1)
        a = np.cos(th)[:, None] * t1 + np.sin(th)[:, None] * t2
        b = -np.sin(th)[:, None] * t1 + np.cos(th)[:, None] * t2
        bad = np.abs(zq) < 0.05
        a[bad] = np.nan; b[bad] = np.nan
        return np.stack([a, b], 1)
    return f, sing


def umbilics(nu=613, nv=181):
    uu, vv = np.linspace(U0, U1, nu), np.linspace(V0, V1, nv)
    UU, VV = np.meshgrid(uu, vv, indexing="ij")
    fr = frame(np.c_[UU.ravel(), VV.ravel()])
    t1 = unit(fr.Su); t2 = np.cross(fr.N, t1)
    phi = np.arctan2((fr.d1 * t2).sum(1), (fr.d1 * t1).sum(1)).reshape(nu, nv)
    def wl(x): return (x + np.pi / 2) % np.pi - np.pi / 2            # line-field difference
    w = (wl(phi[1:, :-1] - phi[:-1, :-1]) + wl(phi[1:, 1:] - phi[1:, :-1])
         + wl(phi[:-1, 1:] - phi[1:, 1:]) + wl(phi[:-1, :-1] - phi[:-1, 1:])) / (2 * np.pi)
    an = ((fr.k2 - fr.k1) / aniso_ref).reshape(nu, nv)
    out = []
    for i, j in zip(*np.nonzero(np.abs(w) > 0.25)):
        uvc = np.array([[(uu[i] + uu[i + 1]) / 2, (vv[j] + vv[j + 1]) / 2]])
        out.append(dict(uv=uvc[0].tolist(), P=R(uvc[:, 0], uvc[:, 1])[0].tolist(),
                        index=float(np.round(2 * w[i, j]) / 2), anisotropy=float(an[i:i + 2, j:j + 2].min())))
    return out


# --- evenly spaced streamlines (direction-aware Jobard-Lefer) --------------------------------
def frame_at(uv):
    fr = frame(uv); fr._uv = uv; return fr


def pick(c, tprev):
    dots = np.einsum("nmk,nk->nm", np.nan_to_num(c), tprev)
    dots[np.isnan(c[..., 0])] = 0.0
    j = np.argmax(np.abs(dots), 1)
    t = c[np.arange(len(c)), j]
    s = np.sign(dots[np.arange(len(c)), j]); s[s == 0] = 1
    return t * s[:, None], np.abs(dots[np.arange(len(c)), j])


def chart_step(fr, t):
    return R.to_chart(fr.Su, fr.Sv, np.nan_to_num(t))


def trace(fam, seeds_uv, seeds_t, tree, tans, dtest, max_steps=700):
    n = len(seeds_uv)
    uv = np.repeat(seeds_uv, 2, 0); tp = np.repeat(seeds_t, 2, 0) * np.tile([1.0, -1.0], n)[:, None]
    tracks = [[u.copy()] for u in uv]
    alive = np.ones(2 * n, bool)
    cosmax = np.cos(np.radians(25))
    for _ in range(max_steps):
        ids = np.nonzero(alive)[0]
        if not len(ids): break
        p = uv[ids]
        fr = frame_at(p); t, q = pick(fam(fr), tp[ids])
        bad = np.isnan(t[:, 0]) | (q < cosmax)
        c = chart_step(fr, t)
        pm = p + 0.5 * DS * c
        pm[:, 0] = np.clip(pm[:, 0], U0, U1); pm[:, 1] = np.clip(pm[:, 1], V0, V1)
        frm = frame_at(pm); tm, qm = pick(fam(frm), np.nan_to_num(t))
        bad |= np.isnan(tm[:, 0]) | (qm < cosmax)
        pn = p + DS * chart_step(frm, tm)
        bad |= (pn[:, 0] < U0) | (pn[:, 0] > U1) | (pn[:, 1] < V0) | (pn[:, 1] > V1)
        if tree is not None:
            Pn = R(np.clip(pn[:, 0], U0, U1), np.clip(pn[:, 1], V0, V1))
            dd, ii = tree.query(Pn, k=6, distance_upper_bound=dtest)
            ok = ii < len(tans)
            par = np.zeros_like(ok)
            par[ok] = np.abs(np.einsum("nk,nk->n", tans[ii[ok]], np.nan_to_num(tm)[np.nonzero(ok)[0]])) > 0.8
            bad |= par.any(1)
        for k, i in enumerate(ids):
            if bad[k]: alive[i] = False
            else:
                tracks[i].append(pn[k]); uv[i] = pn[k]; tp[i] = tm[k]
    lines = []
    for s in range(n):
        a, b = np.array(tracks[2 * s]), np.array(tracks[2 * s + 1])
        lines.append(np.vstack([b[::-1], a[1:]]))
    return lines


def streamlines(fam, h=H):
    dsep, dtest = h, 0.5 * h
    # candidate seeds: grid at ~h/2 in 3D, ordered from the centre outward
    Pu = R(np.linspace(U0, U1, 400), np.full(400, (V0 + V1) / 2)); Pv = R(np.full(400, (U0 + U1) / 2), np.linspace(V0, V1, 400))
    Lu, Lv = np.linalg.norm(np.diff(Pu, axis=0), axis=1).sum(), np.linalg.norm(np.diff(Pv, axis=0), axis=1).sum()
    nu, nv = max(int(2 * Lu / h), 4), max(int(2 * Lv / h), 4)
    UU, VV = np.meshgrid(np.linspace(U0, U1, nu), np.linspace(V0, V1, nv), indexing="ij")
    cand = np.c_[UU.ravel(), VV.ravel()]
    cand = cand[np.argsort(((cand - [(U0 + U1) / 2, (V0 + V1) / 2]) / [U1 - U0, V1 - V0]) @ [1, 1] * 0 +
                           np.linalg.norm((cand - [(U0 + U1) / 2, (V0 + V1) / 2]) / [U1 - U0, V1 - V0], axis=1))]
    frc = frame_at(cand); dirs = fam(frc); Pc = frc.P
    lines, pts, tans = [], np.zeros((0, 3)), np.zeros((0, 3))
    tree = None
    order = [(i, m) for i in range(len(cand)) for m in range(dirs.shape[1]) if not np.isnan(dirs[i, m, 0])]
    pos = 0
    while pos < len(order):
        batch = []
        while pos < len(order) and len(batch) < 8:
            i, m = order[pos]; pos += 1
            t0, P0 = dirs[i, m], Pc[i]
            if tree is not None:
                ii = tree.query_ball_point(P0, dsep)
                if ii and (np.abs(tans[ii] @ t0) > 0.8).any(): continue
            if any(np.linalg.norm(P0 - Pc[j]) < 3 * h and abs(dirs[j, mm] @ t0) > 0.8 for j, mm in batch): continue
            batch.append((i, m))
        if not batch: break
        new = trace(fam, cand[[i for i, _ in batch]], np.array([dirs[i, m] for i, m in batch]), tree, tans, dtest)
        for L in new:
            if len(L) < 3: continue
            P = R(L[:, 0], L[:, 1])
            if np.linalg.norm(np.diff(P, axis=0), axis=1).sum() < h: continue
            T = unit(np.gradient(P, axis=0))
            if len(pts):                                            # drop near-duplicates within the batch
                d, ii = cKDTree(pts).query(P, distance_upper_bound=dtest)
                okk = ii < len(pts)
                if okk.mean() > 0.5 and (np.abs((tans[ii[okk]] * T[okk]).sum(1)) > 0.8).mean() > 0.5: continue
            lines.append(P); pts = np.vstack([pts, P]); tans = np.vstack([tans, T])
        tree = cKDTree(pts) if len(pts) else None
    return lines


if __name__ == "__main__":
    t0 = time.time()
    fr = frame(np.c_[np.random.default_rng(0).uniform(U0, U1, 4000), np.random.default_rng(1).uniform(V0, V1, 4000)])
    aniso_ref = float(np.median(fr.k2 - fr.k1))
    stats = dict(aniso_median_per_mm=aniso_ref, frac_anticlastic=float((fr.k1 * fr.k2 < 0).mean()),
                 frac_synclastic=float((fr.k1 * fr.k2 > 0).mean()))
    cf, cf_sing = cross_field()
    fields = {
        "01 Principal k_min": fam_principal(0), "02 Principal k_max": fam_principal(1),
        "03 Asymptotic": fam_asymptotic,
        "04 Iso u": fam_iso(0), "05 Iso v": fam_iso(1),
        "06 Conjugate to u (pairs with Iso u)": fam_conj_iso,
        "07 Steepest descent": fam_descent, "08 Contours": fam_contour,
        "09 Conjugate to descent (pairs with 07)": fam_conj_descent,
        "10 Smooth cross field": cf,
    }
    out = dict(units="mm", spacing_mm=H, stats=stats, fields={}, umbilics=umbilics(), cross_singularities=cf_sing)
    for name, fam in fields.items():
        ts = time.time(); L = streamlines(fam)
        out["fields"][name] = [l.round(2).tolist() for l in L]
        print(f"{name:42s} {len(L):4d} lines  {time.time() - ts:5.1f} s", flush=True)
    json.dump(out, open(OUT, "w"))
    print("umbilics:", [(round(x['index'], 1), [round(c) for c in x['P']], round(x['anisotropy'], 3)) for x in out["umbilics"]])
    print("cross-field singularities:", len(cf_sing), " stats:", stats, f" total {time.time() - t0:.0f} s")
