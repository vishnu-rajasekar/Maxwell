"""Increment 14, P5c: does libigl's MIQ reach a fold-free map on the same triangulations and fields as P5a?

Spec: INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md (draft 3, frozen). No mesh is extracted. Each case runs once; K_T1 runs one extra time as a
determinism probe. The planar check comes first in every folder, and a failure stops the run before any planned case.

  python scripts/increment14_p5c.py --out runs/increment14_p5c_<date>
  python scripts/increment14_p5c.py --out runs/increment14_p5c_roof_<date> --plan roof       (local only)
  python scripts/increment14_p5c.py --verify <folder> [--already-offline] [--replay [--probe-from <public folder>]]

`--verify` has a deliberately narrow job: the saved inputs are the right ones, the code is the right code, and the fold and seam
counts recompute from the saved map. A folder hand-edited consistently, with every hash refreshed, is not something it can detect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from facade_copilot import field_mesh as fm  # noqa: E402

TOOLS = ROOT / "runs/_tools/libigl_eval"
DRIVER = TOOLS / "bin/miq_driver"
BUILD_RECORD = TOOLS / "bin/build_record.txt"
ACQUISITION = TOOLS / "acquisition.json"
HERE_P5C = ROOT / "scripts/exploratory/p5c"
SOURCES = {"increment14_p5c.py": Path(__file__).resolve(), "field_mesh.py": ROOT / "src/facade_copilot/field_mesh.py",
           "miq_driver.cpp": HERE_P5C / "miq_driver.cpp", "build.sh": HERE_P5C / "build.sh", "acquire.py": HERE_P5C / "acquire.py"}

NO_NETWORK = "(version 1)(allow default)(deny network*)"
BUDGET_S = 900.0
PROBE_CASE = "K_T1"
PLANAR_TOL = 1e-6
SETTINGS = dict(stiffness=5.0, directRound=False, iter=5, localIter=5, doRound=True, singularityRound=True, roundVertices=[], hardFeatures=[],
                budget_s=BUDGET_S, field="the first two vectors of each line of raw.rawfield, as they are", gradientSize="1 / prepare.json's length_ratio")

REFERENCES = dict(public=(ROOT / "runs/increment12_p5a_20261030c", "be44abae11044bf15a67341e3c3dae97cb7968931c5a831223ccfd8dec6b0934"),
                  roof=(ROOT / "runs/increment12_p5a_roof_20261030", "e5184725c2a7f03bd43e4410282921fd744129001c33647fe7f24002136e66fc"))
PLANS = dict(public=["K_T1", "K_T2", "K_T3", "K_T4", "K_T5", "C_T2", "C_T3", "C_T4", "C_T5", "C_T6"], roof=["C_roof", "B_roof"])
REFERENCE_FILES = ("triangulation.npz", "raw.rawfield", "prepare.json", "case.json")

HELPERS = ("mmatch.txt", "singular.txt", "seams.txt", "pd1c.txt", "pd2c.txt")
MAP_FILES = ("uv.txt", "fuv.txt")
FINISHED = ("FOLD_FREE", "FOLDS", "SEAM_ERROR")
FAILED = ("MIQ_ERROR", "MIQ_TIMEOUT", "INTERRUPTED", "ERROR")


class Stop(Exception):
    """The harness cannot go on, for a reason that says nothing about the method."""


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _same(a, b) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _dump(path, data):
    Path(path).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


def _load(path):
    return json.loads(Path(path).read_text())


# --- launching the driver ----------------------------------------------------------------------------

def _prefix(already_offline=False):
    """Every child runs with the network denied. Only --verify on a confirmed public folder can leave this out."""
    return [] if already_offline else ["sandbox-exec", "-p", NO_NETWORK]


def network_denial_works() -> bool:
    try:
        return subprocess.run(_prefix() + ["/usr/bin/true"], capture_output=True).returncode == 0
    except OSError:
        return False


def _launch(cmd, log, already_offline=False, budget=None):
    """Returns (exit code or None if it ran out of time, seconds)."""
    budget = BUDGET_S if budget is None else budget
    t0 = time.monotonic()
    with open(log, "w") as f:
        p = subprocess.Popen(_prefix(already_offline) + [str(c) for c in cmd], stdout=f, stderr=subprocess.STDOUT)
        try:
            rc = p.wait(timeout=budget)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            return None, time.monotonic() - t0
        except BaseException:
            p.kill()
            p.wait()
            raise
    seconds = time.monotonic() - t0
    if "sandbox_apply" in Path(log).read_text(errors="replace"):
        raise Stop("the network-denying launcher failed")
    return rc, seconds


# --- reading and judging a map -----------------------------------------------------------------------

def read_ints(path, columns):
    """A table of whole numbers, or None if the file is absent, empty or anything else."""
    path = Path(path)
    if not path.exists():
        return None
    rows = [line.split() for line in path.read_text().splitlines() if line.strip()]
    if not rows or any(len(r) != columns for r in rows):
        return None
    try:
        return np.array([[int(x) for x in r] for r in rows], np.int64)
    except ValueError:
        return None


def read_floats(path, columns):
    path = Path(path)
    if not path.exists():
        return None
    rows = [line.split() for line in path.read_text().splitlines() if line.strip()]
    if not rows or any(len(r) != columns for r in rows):
        return None
    try:
        return np.array([[float(x) for x in r] for r in rows], float)
    except ValueError:
        return None


def corners_from(uv, fuv):
    return uv[fuv].reshape(-1, 6)


def signed_areas(c):
    with np.errstate(over="ignore", invalid="ignore"):
        return 0.5 * ((c[:, 2] - c[:, 0]) * (c[:, 5] - c[:, 1]) - (c[:, 3] - c[:, 1]) * (c[:, 4] - c[:, 0]))


def _gradient_lengths(V, F, c, target_edge):
    """Lengths of the map's two gradients, times the target edge: 1 means the map has the intended density."""
    p = V[F]
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    n = np.cross(e1, e2)
    nn = (n * n).sum(axis=1)
    out = {}
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        for name, k in (("u", 0), ("v", 1)):
            d1, d2 = c[:, 2 + k] - c[:, k], c[:, 4 + k] - c[:, k]
            g = (np.cross(n, e2) * d1[:, None] - np.cross(n, e1) * d2[:, None]) / nn[:, None]
            s = np.linalg.norm(g, axis=1) * target_edge
            out[name] = [float(x) for x in np.percentile(s, (5, 50, 95))]
    return out


def assess_map(cdir, V, F, target_edge):
    """What a saved map shows, whatever the status of its attempt: (measures, None) or (None, the reason it supports no claim)."""
    uv, fuv = read_floats(Path(cdir) / "uv.txt", 2), read_ints(Path(cdir) / "fuv.txt", 3)
    if uv is None or fuv is None:
        return None, "uv.txt or fuv.txt is missing or is not a complete table"
    if fuv.shape != F.shape:
        return None, f"fuv.txt has shape {fuv.shape}, expected {F.shape}"
    if fuv.min() < 0 or fuv.max() >= len(uv):
        return None, "fuv.txt has an id out of range"
    if not np.isfinite(uv).all():
        return None, "uv.txt has a non-finite value"
    owner = np.full(len(uv), -1, np.int64)
    owner[fuv.ravel()] = F.ravel()
    if not (owner[fuv.ravel()] == F.ravel()).all():
        return None, "a UV id belongs to more than one original vertex"
    c = corners_from(uv, fuv)
    A = signed_areas(c)
    if not np.isfinite(A).all():                  # NaN would count as neither folded nor zero-area in fold_count
        return None, "a signed area overflowed"
    fc = fm.fold_count(c)
    with np.errstate(over="ignore", invalid="ignore"):
        seams = fm.seam_check(F, c)
    assessment = "SEAM_ERROR" if len(seams) else "FOLDS" if fc["score"] else "FOLD_FREE"
    return dict(assessment=assessment, folded=len(fc["folded"]), zero_area=len(fc["zero_area"]), score=fc["score"], reversed=int((A > 0).sum()),
                seam_failures=len(seams), area_le_zero=int((A <= 0).sum()), uv_rows=len(uv), triangles=len(F),
                gradient_length_times_target_edge=_gradient_lengths(V, F, c, target_edge)), None


def _helpers_valid(cdir, nv, nf) -> bool:
    cdir = Path(cdir)
    for name, table, cols, rows in (("mmatch.txt", read_ints, 3, nf), ("singular.txt", read_ints, 2, nv), ("seams.txt", read_ints, 3, nf),
                                    ("pd1c.txt", read_floats, 3, nf), ("pd2c.txt", read_floats, 3, nf)):
        t = table(cdir / name, cols)
        if t is None or len(t) != rows or not np.isfinite(t).all():
            return False
    return True


def _helper_summary(cdir, F, nv):
    if not _helpers_valid(cdir, nv, len(F)):
        return None
    sing = read_ints(Path(cdir) / "singular.txt", 2)
    inner = sing[sing[:, 0] != 0, 1]
    flags = read_ints(Path(cdir) / "seams.txt", 3) != 0
    edges = np.sort(np.stack([F, np.roll(F, -1, axis=1)], axis=2)[flags], axis=1)
    return dict(interior_singular=len(inner), indices={str(int(k)): int(n) for k, n in zip(*np.unique(inner, return_counts=True))},
                seam_flags=int(flags.sum()), seam_edges=len(np.unique(edges, axis=0)))


def _field_angles(raw):
    a = np.array([line.split() for line in Path(raw).read_text().splitlines()[1:] if line.strip()], float)
    u, v = a[:, :3], a[:, 3:6]
    cos = (u * v).sum(axis=1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1))
    deg = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    return dict(min=float(deg.min()), median=float(np.median(deg)), max=float(deg.max()))


def _log_int(log, pattern):
    hits = re.findall(pattern, Path(log).read_text(errors="replace")) if Path(log).exists() else []
    return hits[-1] if hits else None


def printed_flips(log):
    hit = _log_int(log, r"END OPTIMIZING #FLIPS (\d+)")
    return None if hit is None else int(hit)


def driver_seconds(log):
    hit = _log_int(log, r"driver_seconds ([0-9.e+-]+)")
    return None if hit is None else float(hit)


def decide(rc, timed_out, mp, why_no_map, cdir, nv, nf):
    """How an attempt ended, from what is on disk: (status, reason). A failure stays a failure even with a valid map."""
    if timed_out:
        return "MIQ_TIMEOUT", f"the {BUDGET_S:.0f} s ran out"
    if rc != 0:
        return "MIQ_ERROR", f"driver exit {rc}"
    if mp is None:
        return "MIQ_ERROR", why_no_map
    if not _helpers_valid(cdir, nv, nf):
        return "MIQ_ERROR", "a helper array is missing or invalid"
    return mp["assessment"], ""


# --- reference inputs --------------------------------------------------------------------------------

def reference_of(plan):
    """The pinned reference folder, after checking its manifest against the pin."""
    ref, pin = REFERENCES[plan]
    if sha256(ref / "manifest.json") != pin:
        raise Stop(f"the {plan} reference's manifest differs from its pin")
    return ref, _load(ref / "manifest.json")["files"]


def reference_case(ref, files, cid):
    """A reference case's arrays and values, each file checked against the reference's manifest."""
    d = ref / "cases" / cid
    for name in REFERENCE_FILES:
        if sha256(d / name) != files.get(f"cases/{cid}/{name}"):
            raise Stop(f"{cid}: the reference's {name} differs from its manifest")
    z = np.load(d / "triangulation.npz")
    prep = _load(d / "prepare.json")
    return dict(V=np.array(z["V"], float), F=np.array(z["F"], np.intp), raw=d / "raw.rawfield", prep=prep, target_edge=float(prep["target_edge"]),
                gradient=1.0 / float(prep["length_ratio"]), p5a=_p5a_summary(_load(d / "case.json")))


def _p5a_summary(c):
    rounds = c.get("rounds") or []
    pick = lambda r: dict(folded=r["folded"], zero_area=r["zero_area"])
    return dict(status=c.get("status"), rounds=len(rounds), first=pick(rounds[0]) if rounds else None, last=pick(rounds[-1]) if rounds else None)


def off_text(V, F) -> str:
    lines = ["OFF", f"{len(V)} {len(F)} 0"]
    lines += [f"{x:.17g} {y:.17g} {z:.17g}" for x, y, z in V]
    lines += [f"3 {a} {b} {c}" for a, b, c in F]
    return "\n".join(lines) + "\n"


# --- the planar check --------------------------------------------------------------------------------

def planar_mesh(scale=1.0):
    """A 12 m by 8 m rectangle in the XY plane: 20 vertices, the 6 interior ones moved by fixed amounts, anticlockwise faces. Frozen."""
    xs, ys = (0.0, 3.0, 6.0, 9.0, 12.0), (0.0, 8.0 / 3.0, 16.0 / 3.0, 8.0)
    moved = {(1, 1): (0.31, -0.22), (2, 1): (-0.27, 0.18), (3, 1): (0.19, 0.29), (1, 2): (-0.23, 0.26), (2, 2): (0.34, -0.17), (3, 2): (-0.21, -0.28)}
    V = [(xs[i] + moved.get((i, j), (0, 0))[0], ys[j] + moved.get((i, j), (0, 0))[1], 0.0) for j in range(len(ys)) for i in range(len(xs))]
    F = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            a, b, c, d = j * 5 + i, j * 5 + i + 1, (j + 1) * 5 + i + 1, (j + 1) * 5 + i
            F += [(a, b, c), (a, c, d)] if (i + j) % 2 == 0 else [(a, b, d), (b, c, d)]
    return np.array(V, float) * scale, np.array(F, np.intp)


def _planar_run(d, scale, target_edge, already_offline=False):
    d.mkdir(parents=True)
    V, F = planar_mesh(scale)
    (d / "input.off").write_text(off_text(V, F))
    line = " ".join(f"{x:.17g}" for x in (1, 0, 0, 0, 1, 0, -1, 0, 0, 0, -1, 0))
    (d / "raw.rawfield").write_text(f"4 {len(F)}\n" + (line + "\n") * len(F))
    gradient = float(np.linalg.norm(V.max(axis=0) - V.min(axis=0))) / target_edge
    rc, seconds = _launch([DRIVER, d / "input.off", d / "raw.rawfield", repr(gradient), d], d / "log.txt", already_offline)
    return dict(rc=rc, seconds=seconds, gradient=gradient, target_edge=target_edge, scale=scale)


def _planar_jacobian_error(V, F, c, t):
    """The largest distance of any triangle's Jacobian from (1/t) R, with R the quarter turn fixed by the first triangle."""
    p = V[F][:, :, :2]
    X = np.stack([p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]], axis=2)
    q = c.reshape(-1, 3, 2)
    U = np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]], axis=2)
    J = U @ np.linalg.inv(X)
    turns = [np.array(r, float) for r in (((1, 0), (0, 1)), ((0, -1), (1, 0)), ((-1, 0), (0, -1)), ((0, 1), (-1, 0)))]
    R = min(turns, key=lambda r: np.abs(J[0] - r / t).max())
    return float(np.abs(J - R / t).max())


def planar_verdict(root):
    """The three requirements, from saved outputs only."""
    out, maps = dict(passed=False), {}
    for name, scale, t in (("P1", 1.0, 2.0), ("P2", 3.0, 6.0)):
        V, F = planar_mesh(scale)
        d = Path(root) / name
        mp, why = assess_map(d, V, F, t)
        if mp is None:
            out[name] = dict(no_map=why)
            continue
        uv, fuv = read_floats(d / "uv.txt", 2), read_ints(d / "fuv.txt", 3)
        maps[name] = (uv, fuv)
        A = signed_areas(corners_from(uv, fuv))
        out[name] = dict(score=mp["score"], seam_failures=mp["seam_failures"], smallest_area=float(A.min()), jacobian_error=_planar_jacobian_error(V, F, corners_from(uv, fuv), t))
    if len(maps) != 2:
        return out
    (u1, f1), (u2, f2) = maps["P1"], maps["P2"]
    out["uv_difference"] = float(np.abs(u1 - u2).max()) if u1.shape == u2.shape and np.array_equal(f1, f2) else None
    out["passed"] = (all(out[n]["score"] == 0 and out[n]["seam_failures"] == 0 and out[n]["smallest_area"] > 0 and out[n]["jacobian_error"] <= PLANAR_TOL for n in ("P1", "P2"))
                     and out["uv_difference"] is not None and out["uv_difference"] <= PLANAR_TOL)
    return out


# --- one case ----------------------------------------------------------------------------------------

def _fill_map(rec, cdir, r):
    mp, why = assess_map(cdir, r["V"], r["F"], r["target_edge"])
    rec.update(map=mp, no_map_reason=None if mp else why, helpers=_helper_summary(cdir, r["F"], len(r["V"])), printed_flips=printed_flips(cdir / "log.txt"),
               driver_seconds=driver_seconds(cdir / "log.txt"))
    return mp, why


def run_case(cid, cdir, r):
    cdir.mkdir(parents=True)
    rec = dict(id=cid, status=None, why="", rc=None, seconds=None, gradient=r["gradient"], target_edge=r["target_edge"], p5a=r["p5a"], map=None, no_map_reason=None, helpers=None,
               printed_flips=None, driver_seconds=None, field_angle_degrees=None)
    timed_out = False
    try:
        (cdir / "input.off").write_text(off_text(r["V"], r["F"]))
        shutil.copyfile(r["raw"], cdir / "raw.rawfield")
        rec["field_angle_degrees"] = _field_angles(cdir / "raw.rawfield")
        rec["rc"], rec["seconds"] = _launch([DRIVER, cdir / "input.off", cdir / "raw.rawfield", repr(r["gradient"]), cdir], cdir / "log.txt")
        timed_out = rec["rc"] is None
        mp, why = _fill_map(rec, cdir, r)
        rec["status"], rec["why"] = decide(rec["rc"], timed_out, mp, why, cdir, len(r["V"]), len(r["F"]))
    except Stop:
        raise
    except KeyboardInterrupt:
        _fill_map(rec, cdir, r)
        rec.update(status="INTERRUPTED", why="stopped by the user")
        _dump(cdir / "case.json", rec)
        raise
    except Exception as e:
        _fill_map(rec, cdir, r)
        rec.update(status="ERROR", why=f"{type(e).__name__}: {e}")
    _dump(cdir / "case.json", rec)
    return rec


def run_probe(bundle, r):
    """K_T1's one extra run. Its result is only ever compared; the first run stands whatever this shows."""
    d = bundle / "cases" / PROBE_CASE / "repeat"
    d.mkdir()
    first = bundle / "cases" / PROBE_CASE
    rc, seconds = _launch([DRIVER, first / "input.off", first / "raw.rawfield", repr(r["gradient"]), d], d / "log.txt")
    probe = probe_comparison(first, d)
    probe.update(rc=rc, seconds=seconds)
    _dump(bundle / "probe.json", probe)
    return probe


def probe_comparison(first, repeat):
    names = MAP_FILES + HELPERS
    differ = [n for n in names if not (first / n).exists() or not (repeat / n).exists() or (first / n).read_bytes() != (repeat / n).read_bytes()]
    return dict(case=PROBE_CASE, compared=list(names), differ=differ, identical=not differ)


# --- a run folder ------------------------------------------------------------------------------------

def _source_digests():
    return {n: sha256(p) for n, p in SOURCES.items()}


def build_record_problems(text, acquisition_digest, driver_digest):
    """What is wrong between a build record and the code in use: its sources, its acquisition record and its program."""
    named, section, program = {}, None, None
    acquisition = None
    for line in text.splitlines():
        if line.startswith("acquisition:"):
            acquisition = line.split(":", 1)[1].strip()
        elif line.rstrip().endswith(":"):
            section = line.strip()
        elif re.fullmatch(r"[0-9a-f]{64}  \S+", line.strip()):
            digest, name = line.split()
            if section == "program:":
                program = digest
            else:
                named[name] = digest
    current = _source_digests()
    problems = [f"the build record names {n} with a different hash, or not at all" for n in ("miq_driver.cpp", "build.sh", "acquire.py") if named.get(n) != current[n]]
    if acquisition != acquisition_digest:
        problems.append("the build record names a different acquisition record, or none")
    if program != driver_digest:
        problems.append("the build record names a different program, or none")
    return problems


def build_results(bundle):
    plan = _load(bundle / "plan.json")
    cases = {}
    for cid in plan["cases"]:
        path = bundle / "cases" / cid / "case.json"
        if not path.exists():
            continue
        c = _load(path)
        m = c["map"] or {}
        cases[cid] = dict(status=c["status"], assessment=m.get("assessment", "none"), folded=m.get("folded"), zero_area=m.get("zero_area"), seam_failures=m.get("seam_failures"),
                          reversed=m.get("reversed"), triangles=m.get("triangles"), seconds=c["seconds"], interior_singular=(c["helpers"] or {}).get("interior_singular"), p5a=c["p5a"])
    return dict(plan=plan["name"], complete=len(cases) == len(plan["cases"]) and all(c["status"] != "INTERRUPTED" for c in cases.values()), cases=cases,
                charged_s=sum(c["seconds"] or 0 for c in cases.values()), planar_passed=_load(bundle / "planar/planar.json")["passed"] if (bundle / "planar/planar.json").exists() else None,
                probe=_load(bundle / "probe.json") if (bundle / "probe.json").exists() else None)


def seal(bundle):
    _dump(bundle / "results.json", build_results(bundle))
    files = {str(f.relative_to(bundle)): sha256(f) for f in sorted(bundle.rglob("*")) if f.is_file() and f.name != "manifest.json"}
    _dump(bundle / "manifest.json", dict(files=files, created_by="scripts/increment14_p5c.py"))


def create(out, plan="public"):
    out = Path(out)
    if out.exists():
        raise SystemExit(f"{out} exists: each run is a new folder and a first result stands")
    if not network_denial_works():
        raise Stop("sandbox-exec cannot deny the network here; nothing was run")
    problems = build_record_problems(Path(BUILD_RECORD).read_text(), sha256(ACQUISITION), sha256(DRIVER))
    if problems:
        raise Stop("the program was not built from the current code: " + "; ".join(problems))
    ref, ref_files = reference_of(plan)
    inputs = {cid: reference_case(ref, ref_files, cid) for cid in PLANS[plan]}
    out.mkdir(parents=True)
    (out / "source").mkdir()
    for n, p in SOURCES.items():
        shutil.copyfile(p, out / "source" / n)
    shutil.copyfile(BUILD_RECORD, out / "build_record.txt")
    shutil.copyfile(ACQUISITION, out / "acquisition.json")
    _dump(out / "plan.json", dict(name=plan, cases=PLANS[plan], settings=SETTINGS, reference=ref.name, reference_manifest_sha256=REFERENCES[plan][1],
                                  driver_sha256=sha256(DRIVER), sources=_source_digests()))
    runs = dict(P1=_planar_run(out / "planar/P1", 1.0, 2.0), P2=_planar_run(out / "planar/P2", 3.0, 6.0))
    verdict = planar_verdict(out / "planar")
    _dump(out / "planar/planar.json", dict(verdict, runs=runs))
    if not verdict["passed"]:
        seal(out)
        raise Stop(f"the planar check failed, so no planned case ran: {json.dumps(verdict)}")
    try:
        for cid in PLANS[plan]:
            run_case(cid, out / "cases" / cid, inputs[cid])
            if cid == PROBE_CASE and plan == "public":
                run_probe(out, inputs[cid])
    except KeyboardInterrupt:
        pass
    seal(out)
    return _load(out / "results.json")


# --- verify ------------------------------------------------------------------------------------------

def _check_case(bundle, plan_name, cid, ref, ref_files, errors, flags, already_offline):
    cdir = bundle / "cases" / cid
    rec = _load(cdir / "case.json")
    try:
        r = reference_case(ref, ref_files, cid)
    except Stop as e:
        errors.append(str(e))
        return
    if (cdir / "input.off").exists() and (cdir / "input.off").read_text() != off_text(r["V"], r["F"]):
        errors.append(f"{cid}: input.off differs from the reference's triangulation")
    if (cdir / "raw.rawfield").exists() and sha256(cdir / "raw.rawfield") != sha256(r["raw"]):
        errors.append(f"{cid}: the field differs from the reference's")
    if not _same(rec.get("gradient"), r["gradient"]):
        errors.append(f"{cid}: the size argument differs from 1 / the reference's length_ratio")
    if not _same(rec.get("target_edge"), r["target_edge"]) or not _same(rec.get("p5a"), r["p5a"]):
        errors.append(f"{cid}: the reference's values differ from the record's")
    status, nv, nf = rec.get("status"), len(r["V"]), len(r["F"])
    if status not in FINISHED + FAILED:
        errors.append(f"{cid}: unknown status {status}")
        return
    if status not in ("ERROR", "INTERRUPTED") and not (cdir / "log.txt").exists():
        errors.append(f"{cid}: {status} needs its log")
    if status == "ERROR" and not rec.get("why"):
        errors.append(f"{cid}: ERROR needs the fault's text")

    # The map, whatever the status.
    mp, why = assess_map(cdir, r["V"], r["F"], r["target_edge"])
    if not _same(rec.get("map"), mp):
        errors.append(f"{cid}: the recorded map numbers differ from those recomputed from the saved map")
    if not _same(rec.get("helpers"), _helper_summary(cdir, r["F"], nv)):
        errors.append(f"{cid}: the recorded helper summary differs from the saved arrays")
    rc = rec.get("rc")

    # How the attempt ended.
    normal = decide(0, False, mp, why, cdir, nv, nf)[0]
    if status in FINISHED and (rc != 0 or status != normal):
        errors.append(f"{cid}: {status} needs exit 0, every output, and its map to show the same; found exit {rc}, on disk {normal}")
    if status == "MIQ_ERROR" and (rc is None or (rc == 0 and normal != "MIQ_ERROR")):
        errors.append(f"{cid}: MIQ_ERROR needs a non-zero exit or unusable outputs; found exit {rc}, on disk {normal}")
    if status == "MIQ_TIMEOUT" and (rc is not None or not (rec.get("seconds") or 0) >= BUDGET_S):
        errors.append(f"{cid}: MIQ_TIMEOUT needs no exit code and the whole {BUDGET_S:.0f} s")
    if status == "INTERRUPTED" and rc is not None:
        errors.append(f"{cid}: INTERRUPTED cannot have an exit code")

    # Time: the child's own clock decides; the parent's overhead is only reported.
    own = driver_seconds(cdir / "log.txt")
    if rc is not None and own is not None and own > BUDGET_S:
        errors.append(f"{cid}: the child ran {own} s, over the budget")
    if rc is not None and (rec.get("seconds") or 0) > BUDGET_S:
        flags.append(f"{cid}: {rec['seconds'] - BUDGET_S:.3f} s of parent overhead above the budget")

    # Every valid map: rebuild the helpers and compare MIQ's own count.
    if mp is None:
        return
    flips = printed_flips(cdir / "log.txt")
    if flips is not None and flips != mp["area_le_zero"]:
        errors.append(f"{cid}: MIQ printed {flips} flips, but the saved map has {mp['area_le_zero']} areas at or below zero")
    if not (cdir / "input.off").exists() or not (cdir / "raw.rawfield").exists():
        errors.append(f"{cid}: a map is claimed without its inputs")
        return
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        rc2, _ = _launch([DRIVER, "--helpers-only", cdir / "input.off", cdir / "raw.rawfield", repr(r["gradient"]), t], t / "log.txt", already_offline)
        if rc2 != 0:
            errors.append(f"{cid}: rebuilding the helper arrays failed with exit {rc2}")
            return
        for name in HELPERS:
            if not (cdir / name).exists():
                if status in FINISHED:
                    errors.append(f"{cid}: {name} is missing")
            elif (cdir / name).read_bytes() != (t / name).read_bytes():
                errors.append(f"{cid}: {name} differs from its rebuild")


def _replay(bundle, plan, probe_from, errors, already_offline):
    source = Path(probe_from) if probe_from else bundle
    probe = _load(source / "probe.json") if (source / "probe.json").exists() else None
    if not probe or not probe.get("identical"):
        errors.append("replay refused: there is no byte-identical determinism probe; results rest on saved outputs")
        return 0
    n = 0
    for cid in plan["cases"]:
        cdir = bundle / "cases" / cid
        rec = _load(cdir / "case.json")
        if rec["status"] not in FINISHED:
            continue
        n += 1
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            rc, _ = _launch([DRIVER, cdir / "input.off", cdir / "raw.rawfield", repr(rec["gradient"]), t], t / "log.txt", already_offline)
            for name in MAP_FILES + HELPERS:
                if rc != 0 or (cdir / name).read_bytes() != (t / name).read_bytes():
                    errors.append(f"{cid}: replay: {name} differs (exit {rc})")
    return n


def verify(bundle, already_offline=False, replay=False, probe_from=None) -> dict:
    bundle = Path(bundle)
    errors, flags = [], []
    result = lambda **kw: dict(ok=not errors, errors=errors, flags=flags, already_offline=already_offline, **kw)

    # 1. Files.
    if not (bundle / "manifest.json").exists():
        errors.append("no manifest")
        return result()
    listed = _load(bundle / "manifest.json")["files"]
    on_disk = {str(f.relative_to(bundle)) for f in bundle.rglob("*") if f.is_file() and f.name != "manifest.json"}
    for f in sorted(on_disk - set(listed)):
        errors.append(f"{f} is not in the manifest")
    for f in sorted(set(listed) - on_disk):
        errors.append(f"{f} is missing")
    for f in sorted(on_disk & set(listed)):
        if sha256(bundle / f) != listed[f]:
            errors.append(f"{f} differs from the manifest")

    # 2. Plan and reference, before any child starts.
    plan = _load(bundle / "plan.json")
    name = plan.get("name")
    if name not in PLANS or plan.get("cases") != PLANS[name] or plan.get("settings") != SETTINGS:
        errors.append("the plan differs from this script's plan and settings")
        return result()
    if plan.get("reference_manifest_sha256") != REFERENCES[name][1] or plan.get("reference") != REFERENCES[name][0].name:
        errors.append("the plan's reference differs from the pin")
        return result()
    if already_offline and name != "public":
        errors.append(f"--already-offline is only for the public plan; this folder's plan is {name}")
        return result()
    try:
        ref, ref_files = reference_of(name)
    except Stop as e:
        errors.append(str(e))
        return result()
    if not already_offline and not network_denial_works():
        errors.append("sandbox-exec cannot deny the network here, so no driver was started")
        return result()

    # 3. Code.
    current = _source_digests()
    if plan.get("sources") != current:
        errors.append("the sources the run recorded differ from the current ones")
    for n, digest in current.items():
        if not (bundle / "source" / n).exists() or sha256(bundle / "source" / n) != digest:
            errors.append(f"source/{n} differs from the current file")
    if plan.get("driver_sha256") != sha256(DRIVER):
        errors.append("the driver program differs from the one the run used")
    if not (bundle / "acquisition.json").exists() or sha256(bundle / "acquisition.json") != sha256(ACQUISITION):
        errors.append("the acquisition record differs from the current one")
    if not (bundle / "build_record.txt").exists():
        errors.append("the build record is missing")
    else:
        errors += build_record_problems((bundle / "build_record.txt").read_text(), sha256(ACQUISITION), plan.get("driver_sha256"))

    # 4. The planar check.
    planar = _load(bundle / "planar/planar.json") if (bundle / "planar/planar.json").exists() else None
    verdict = planar_verdict(bundle / "planar")
    if planar is None or not _same({k: v for k, v in planar.items() if k != "runs"}, verdict):
        errors.append("the recorded planar check differs from the one recomputed from its saved maps")
    if not verdict["passed"]:
        if (bundle / "cases").exists():
            errors.append("planned cases exist although the planar check failed")
        return result(planar_passed=False)

    # 5. Cases, the results file and the probe.
    done = [cid for cid in plan["cases"] if (bundle / "cases" / cid / "case.json").exists()]
    for cid in done:
        _check_case(bundle, name, cid, ref, ref_files, errors, flags, already_offline)
    if not _same(_load(bundle / "results.json"), build_results(bundle)):
        errors.append("results.json differs from the case records")
    if (bundle / "probe.json").exists():
        first, repeat = bundle / "cases" / PROBE_CASE, bundle / "cases" / PROBE_CASE / "repeat"
        saved = _load(bundle / "probe.json")
        if not _same({k: v for k, v in saved.items() if k not in ("rc", "seconds")}, probe_comparison(first, repeat)):
            errors.append("the probe's record differs from comparing its saved files")
    elif name == "public" and PROBE_CASE in done and len(done) == len(plan["cases"]):
        errors.append("the determinism probe is missing")

    replayed = None
    if replay:
        replayed = _replay(bundle, plan, probe_from, errors, already_offline)
    return result(planar_passed=True, cases=len(done), replayed=replayed)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--plan", default="public", choices=sorted(PLANS))
    ap.add_argument("--verify")
    ap.add_argument("--already-offline", action="store_true", help="with --verify, on a public folder only: the caller states the environment is offline")
    ap.add_argument("--replay", action="store_true", help="with --verify: re-run every finished case, if the probe was byte-identical")
    ap.add_argument("--probe-from", help="with --replay: the public folder whose probe decides")
    a = ap.parse_args()
    try:
        if a.verify:
            r = verify(a.verify, a.already_offline, a.replay, a.probe_from)
            for f in r["flags"]:
                print("FLAG", f)
            for e in r["errors"]:
                print("ERROR", e)
            if a.already_offline:
                print("NOTE --already-offline was used: the caller's statement, not something this checks")
            print("VERIFY PASS" if r["ok"] else "VERIFY FAIL", {k: r[k] for k in ("cases", "planar_passed", "replayed") if k in r})
            sys.exit(0 if r["ok"] else 1)
        if not a.out:
            ap.error("--out or --verify")
        res = create(a.out, a.plan)
        for cid, c in res["cases"].items():              # counts only, so this is safe for the roof
            print(cid, c["status"], c["assessment"], "folded", c["folded"], "zero", c["zero_area"], "seam", c["seam_failures"], "of", c["triangles"], f"{c['seconds']:.1f} s")
        print("charged", round(res["charged_s"], 1), "s; probe identical:", (res["probe"] or {}).get("identical"))
    except Stop as e:
        print("STOP", e)
        sys.exit(2)


if __name__ == "__main__":
    main()
