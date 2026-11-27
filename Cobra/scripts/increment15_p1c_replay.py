#!/usr/bin/env python3
"""Increment 15, exit 2.1: without a movement cap, the solver must give exactly what it gave before.

    PY scripts/increment15_p1c_replay.py --out /absolute/new/folder [CASE ...]

Re-solves P1c cases with today's code (scripts/increment10c_p1c.py --run-case, each in its own process) and
compares seed.obj and final.obj byte for byte with the saved run runs/increment10c_p1c_20261028b, which was
made before ConstrainedConfig.move_max existed. Default cases cover a converged known-answer case, a
stalled turned-grid case and a blocking-rule case.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "runs/increment10c_p1c_20261028b/cases"
DEFAULT = ["T4_k_off", "T2_r_off", "T6_k_on"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("cases", nargs="*", default=DEFAULT)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"refusing to write into existing {a.out}")
    a.out.mkdir(parents=True)
    rec = {}
    for cid in a.cases:
        d = a.out / cid
        d.mkdir()
        t = time.perf_counter()
        p = subprocess.run([sys.executable, str(ROOT / "scripts/increment10c_p1c.py"), "--run-case", cid, "--plan", "p1c",
                            "--case-dir", str(d)], capture_output=True, text=True)
        same = {f: hashlib.sha256((d / f).read_bytes()).hexdigest() == hashlib.sha256((SAVED / cid / f).read_bytes()).hexdigest()
                for f in ("seed.obj", "final.obj")} if p.returncode == 0 else {}
        old = json.loads((SAVED / cid / "case.json").read_text())["solver"]
        new = json.loads((d / "case.json").read_text())["solver"] if p.returncode == 0 else {}
        rec[cid] = dict(returncode=p.returncode, seconds=round(time.perf_counter() - t, 2), byte_identical=same,
                        stop=(old.get("stop"), new.get("stop")), iterations=(old.get("iterations"), new.get("iterations")))
        print(cid, rec[cid], flush=True)
    ok = all(r["returncode"] == 0 and r["byte_identical"] and all(r["byte_identical"].values()) for r in rec.values())
    (a.out / "replay.json").write_text(json.dumps(dict(saved=str(SAVED.relative_to(ROOT)), cases=rec, all_identical=ok),
                                                  indent=1) + "\n")
    print("all identical:", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
