# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
import json, sys, numpy as np
sys.path.insert(0, "/Users/apple/Desktop/DEV/maxwell/Cobra/src")
from facade_copilot.explore.reference import NurbsReference
R = NurbsReference.from_3dm(sys.argv[1])
(u0, u1), (v0, v1) = R.domain
nu, nv = 241, 81
uu = np.linspace(u0 + 1e-6, u1 - 1e-6, nu); vv = np.linspace(v0 + 1e-6, v1 - 1e-6, nv)
UU, VV = np.meshgrid(uu, vv, indexing="ij")
fr = R.frame(UU.ravel(), VV.ravel())
K = fr.k1 * fr.k2
an = fr.k2 - fr.k1
s = np.sign(K) * np.sqrt(np.abs(K))                     # 1/mm, signed sqrt of Gaussian curvature
lim = np.percentile(np.abs(s), 95)
x = np.clip(s / lim, -1, 1)
col = np.where(x[:, None] < 0, (1 + x[:, None]) * np.array([255, 255, 255]) + (-x[:, None]) * np.array([40, 110, 230]),
               (1 - x[:, None]) * np.array([255, 255, 255]) + x[:, None] * np.array([230, 70, 50]))
idx = np.arange(nu * nv).reshape(nu, nv)
F = np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]
json.dump(dict(V=fr.P.round(2).tolist(), F=F.tolist(), C=col.round().astype(int).tolist(),
               legend=dict(blue="anticlastic (saddle, K<0)", red="synclastic (dome, K>0)", white="near flat",
                           sqrtK_95pct_per_m=float(lim * 1e3)),
               stats=dict(frac_near_flat=float((an < 0.03 * np.median(an)).mean()),
                          radius_typical_m=float(1 / np.median(an) * 1e-3))), open(sys.argv[2], "w"))
print("near-isotropic fraction", float((an < 0.03 * np.median(an)).mean()), "sqrt|K| 95% (1/m)", lim * 1e3)
