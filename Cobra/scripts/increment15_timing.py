#!/usr/bin/env python3
"""Increment 15, exit 2.2: how long one capped attempt takes on a non-benchmark closed grid of about the
benchmark's size. Nothing here is tuned; it only shows whether a solve fits the 300 s limit.

    PY scripts/increment15_timing.py --out /absolute/new/folder

The torus (R = 4 m, r = 1.5 m) and the period matrix (rows (40, 8), (-28, 20): 1,024 panels) are
deliberately not the benchmark's (R = 6 m, r = 2 m; the specification's seven matrices).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from facade_copilot.planarize.assess import GridLimits, assess_supplied_grid  # noqa: E402

R_T, r_T = 4.0, 1.5
ROWS = ((40, 8), (-28, 20))          # 1,024 panels (review A asked for exactly the benchmark count)


def project(P):
    P = np.asarray(P, float)
    rho = np.hypot(P[:, 0], P[:, 1])
    core = np.column_stack((R_T * P[:, 0] / rho, R_T * P[:, 1] / rho, np.zeros(len(P))))
    d = P - core
    n = d / np.linalg.norm(d, axis=1)[:, None]
    return core + r_T * n, n


def lattice():
    P = np.array(ROWS, dtype=np.int64)
    det = int(round(np.linalg.det(P)))
    adj = np.array([[P[1, 1], -P[0, 1]], [-P[1, 0], P[0, 0]]])
    key = lambda k: tuple(int(x) % det for x in adj @ k)
    index, rep, stack = {}, [], [np.array([0, 0])]
    while stack:
        k = stack.pop(0)
        if key(k) in index:
            continue
        index[key(k)] = len(rep)
        rep.append(k)
        stack += [k + s for s in (np.array([1, 0]), np.array([0, 1]), np.array([-1, 0]), np.array([0, -1]))]
    K = np.array(rep, float)
    uv = 2 * np.pi * K @ np.linalg.inv(P.astype(float)).T
    V = np.stack(((R_T + r_T * np.cos(uv[:, 1])) * np.cos(uv[:, 0]), (R_T + r_T * np.cos(uv[:, 1])) * np.sin(uv[:, 0]),
                  r_T * np.sin(uv[:, 1])), axis=-1)
    off = [np.array(o) for o in ((0, 0), (1, 0), (1, 1), (0, 1))]
    F = np.array([[index[key(np.array(k, dtype=np.int64) + o)] for o in off] for k in rep])
    return V, F


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"refusing to write into existing {a.out}")
    a.out.mkdir(parents=True)
    V, F = lattice()
    e = np.unique(np.sort(np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1), axis=0)
    h = float(np.median(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)))
    out = dict(torus=dict(R=R_T, r=r_T), period_rows=ROWS, panels=len(F), h_m=h, runs={})
    for cap in (0.02, 0.25):
        lim = GridLimits(move_max=cap * h, departure_max=0.15 * h, edge_min=0.25 * h, guard=1e-8 * h)
        t = time.perf_counter()
        r = assess_supplied_grid(V, F, project, lim, time_limit_s=300.0)
        out["runs"][f"cap_{cap}"] = dict(status=r.status, wall_s=time.perf_counter() - t, seconds=r.seconds,
                                         stop=r.solver["stop"], iterations=r.solver["iterations"],
                                         seconds_per_iteration=r.seconds["solve"] / max(r.solver["iterations"], 1),
                                         obstructed=r.obstruction["obstructed"], checks=r.checks)
        print(cap, out["runs"][f"cap_{cap}"]["status"], out["runs"][f"cap_{cap}"]["wall_s"], r.solver["stop"],
              r.solver["iterations"], flush=True)
    (a.out / "timing.json").write_text(json.dumps(out, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
