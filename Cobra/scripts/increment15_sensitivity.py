#!/usr/bin/env python3
"""Increment 15: could the known limits named by Codex review A7 have changed this run's verdicts?

    PY scripts/increment15_sensitivity.py RUN_FOLDER

Reads a sealed run folder and writes RUN_FOLDER/../<run>_sensitivity.json (outside the sealed folder):
  1. the contact check on every returned mesh again, with edges leaving a shared corner trimmed by the
     plan's physical shared zone (1e-6 h) instead of the exact fraction 2^-20 of their length; any face pair
     whose verdict differs is listed (A7 finding 1);
  2. which cases reached the solver's deadline or were stopped at the solve limit, where a late operation could
     have used the save margin (A7 finding 2);
  3. which attempts were recorded as stopped at the solve limit without the case process's own timer or the
     supervisor having stopped it (A7 finding 3: an early error reported as a limit stop).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import increment15_verify as vf  # noqa: E402


def physical_trim(zone_ratio):
    def _trim(V, i, j, shared):
        p, q = V[i], V[j]
        L = np.linalg.norm(q - p, axis=1)
        h = _trim.h
        s0 = np.where((i[:, None] == shared).any(axis=1), zone_ratio * h / L, 0.0)
        s1 = np.where((j[:, None] == shared).any(axis=1), 1.0 - zone_ratio * h / L, 1.0)
        d = q - p
        return p + s0[:, None] * d, p + s1[:, None] * d, s0, s1
    return _trim


def main(run: Path):
    plan = json.loads((run / "plan.json").read_text())
    attempts = json.loads((run / "attempts.json").read_text())
    results = {r["id"]: r for r in json.loads((run / "results.json").read_text())["cases"]}
    out = dict(run=run.name, contact_trim=[], deadline_cases=[], unexplained_limit_stops=[])
    original = vf._trim
    for case in plan["cases"]:
        cid = case["id"]
        r = results[cid]
        if r.get("cobra") is not None and r.get("topology_passed"):
            V, F = vf.read_obj(run / "cases" / cid / "result.obj")
            fractional = vf.contacts(V, F, case["h_m"])["face_pairs"]
            t = physical_trim(vf.SHARED_ZONE_RATIO)
            t.h = case["h_m"]
            vf._trim = t
            try:
                physical = vf.contacts(V, F, case["h_m"])["face_pairs"]
            finally:
                vf._trim = original
            out["contact_trim"].append(dict(id=cid, fractional_trim_pairs=len(fractional), physical_trim_pairs=len(physical),
                                            differ=sorted(map(list, {tuple(x) for x in fractional} ^ {tuple(x) for x in physical}))))
        a = attempts[cid]
        if r.get("stop") == "time limit" or a["status"].startswith("stopped at the solve limit"):
            out["deadline_cases"].append(dict(id=cid, attempt=a["status"], stop=r.get("stop"), stopped_by=a.get("stopped_by"),
                                              returncode=a.get("returncode")))
        if a["status"].startswith("stopped at the solve limit") and a.get("stopped_by") not in ("solve limit", "its own timer"):
            out["unexplained_limit_stops"].append(dict(id=cid, attempt=a["status"], stopped_by=a.get("stopped_by"),
                                                       returncode=a.get("returncode")))
    out["contact_verdicts_differ"] = [x["id"] for x in out["contact_trim"] if x["differ"]]
    dest = run.parent / f"{run.name}_sensitivity.json"
    dest.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(dict(contact_verdicts_differ=out["contact_verdicts_differ"],
                          deadline_cases=[x["id"] for x in out["deadline_cases"]],
                          unexplained_limit_stops=out["unexplained_limit_stops"]), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
