"""P5c's harness and checker (INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md). Controls and attacks use a small stand-in program in a temporary
folder: it exercises file handling and refusal rules, and it cannot satisfy the build, planar or case gates of a real run. Tests of the
real driver skip when it has not been built. The suite never builds it."""
import json
import os
import re
import stat
import sys
import textwrap
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import increment14_p5c as p5c  # noqa: E402

REAL_DRIVER = p5c.DRIVER
REAL_PREFIX = p5c._prefix
needs_real_driver = pytest.mark.skipif(not REAL_DRIVER.exists(), reason="the P5c driver is not built")

STAND_IN = """\
#!{python}
# Writes a correct-looking map from the coordinates. STANDIN_MODE changes what it does on planned cases only.
import os, sys, time
import numpy as np
a = sys.argv[1:]
helpers = a[0] == "--helpers-only"
if helpers: a = a[1:]
off, raw, g, d = a[0], a[1], float(a[2]), a[3]
mode = os.environ.get("STANDIN_MODE", "") if "planar" not in d else os.environ.get("STANDIN_PLANAR", "")
L = open(off).read().splitlines()
nv, nf = map(int, L[1].split()[:2])
V = np.array([l.split() for l in L[2:2 + nv]], float)
F = np.array([l.split()[1:] for l in L[2 + nv:2 + nv + nf]], int)
s = g / np.linalg.norm(V.max(axis=0) - V.min(axis=0))
uv = (V[:, :2] - V[0, :2]) * s
if mode == "bad_scale": uv = uv * 1.5
if mode == "collapse": uv = np.repeat(np.arange(float(nv))[:, None], 2, axis=1)
if mode == "large": uv = 1e200 * np.repeat(np.arange(float(nv))[:, None], 2, axis=1)
if mode == "fold": uv[:, 1] = -uv[:, 1]
if mode == "differs" and not helpers: uv = uv + (int.from_bytes(os.urandom(2), "big") + 1) * 1e-9
np.savetxt(d + "/mmatch.txt", np.zeros((nf, 3), int), fmt="%d")
np.savetxt(d + "/singular.txt", np.zeros((nv, 2), int), fmt="%d")
np.savetxt(d + "/seams.txt", np.zeros((nf, 3), int), fmt="%d")
np.savetxt(d + "/pd1c.txt", np.tile([1.0, 0, 0], (nf, 1)), fmt="%.17g")
np.savetxt(d + "/pd2c.txt", np.tile([0, -1.0, 0], (nf, 1)), fmt="%.17g")
if not helpers:
    if mode == "sleep": time.sleep(60)
    if mode == "no_map": sys.exit(3)
    if mode != "no_map_exit0":
        np.savetxt(d + "/uv.txt", uv, fmt="%.17g")
        np.savetxt(d + "/fuv.txt", F, fmt="%d")
    c = uv[F]
    with np.errstate(all="ignore"):
        A = (c[:, 1, 0] - c[:, 0, 0]) * (c[:, 2, 1] - c[:, 0, 1]) - (c[:, 1, 1] - c[:, 0, 1]) * (c[:, 2, 0] - c[:, 0, 0])
    print("**** END OPTIMIZING #FLIPS %d  ****" % (A <= 0).sum())
print("driver_seconds 0.1")
if mode == "exit5" and not helpers: sys.exit(5)
"""


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    """A stand-in program, a small public reference with two cases, and a build record that names the stand-in."""
    tools = tmp_path / "tools"
    tools.mkdir()
    driver = tools / "stand_in"
    driver.write_text(STAND_IN.format(python=sys.executable))
    driver.chmod(driver.stat().st_mode | stat.S_IEXEC)
    record = tools / "build_record.txt"
    acquisition = tools / "acquisition.json"
    acquisition.write_text("{}\n")
    sources = "".join(f"{p5c.sha256(p5c.SOURCES[n])}  {n}\n" for n in ("miq_driver.cpp", "build.sh", "acquire.py"))
    record.write_text(f"flags x\nsources:\n{sources}acquisition: {p5c.sha256(acquisition)}\nprogram:\n{p5c.sha256(driver)}  stand_in\n")

    ref = tmp_path / "ref"
    V, F = p5c.planar_mesh()
    diag = float(np.linalg.norm(V.max(axis=0) - V.min(axis=0)))
    line = " ".join(f"{x:.17g}" for x in (1, 0, 0, 0, 1, 0, -1, 0, 0, 0, -1, 0))
    files = {}
    for cid in ("S1", "S2"):
        d = ref / "cases" / cid
        d.mkdir(parents=True)
        np.savez(d / "triangulation.npz", V=V, F=F)
        (d / "raw.rawfield").write_text(f"4 {len(F)}\n" + (line + "\n") * len(F))
        (d / "prepare.json").write_text(json.dumps(dict(target_edge=2.0, length_ratio=2.0 / diag)))
        (d / "case.json").write_text(json.dumps(dict(status="FOLDS", rounds=[dict(round=0, folded=3, zero_area=1)])))
        for name in p5c.REFERENCE_FILES:
            files[f"cases/{cid}/{name}"] = p5c.sha256(d / name)
    (ref / "manifest.json").write_text(json.dumps(dict(files=files)))

    monkeypatch.setattr(p5c, "DRIVER", driver)
    monkeypatch.setattr(p5c, "BUILD_RECORD", record)
    monkeypatch.setattr(p5c, "ACQUISITION", acquisition)
    monkeypatch.setattr(p5c, "PROBE_CASE", "S1")
    monkeypatch.setattr(p5c, "REFERENCES", dict(public=(ref, p5c.sha256(ref / "manifest.json")), roof=(ref, p5c.sha256(ref / "manifest.json"))))
    monkeypatch.setattr(p5c, "PLANS", dict(public=["S1", "S2"], roof=["S2"]))
    monkeypatch.setattr(p5c, "_prefix", lambda already_offline=False: [])
    monkeypatch.setattr(p5c, "network_denial_works", lambda: True)
    monkeypatch.delenv("STANDIN_MODE", raising=False)
    monkeypatch.delenv("STANDIN_PLANAR", raising=False)
    return tmp_path


def _run(root, monkeypatch, mode="", name="run", plan="public"):
    monkeypatch.setenv("STANDIN_MODE", mode)
    p5c.create(root / name, plan)
    monkeypatch.delenv("STANDIN_MODE")
    return root / name


def _case(b, cid="S1"):
    return json.loads((b / "cases" / cid / "case.json").read_text())


def _edit_case(b, fn, cid="S1"):
    rec = _case(b, cid)
    fn(rec)
    (b / "cases" / cid / "case.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    p5c.seal(b)


def _refused(b, says):
    r = p5c.verify(b)
    text = " | ".join(r["errors"])
    assert not r["ok"] and says in text, text


# --- the normal path ----------------------------------------------------------------------------------

def test_a_clean_run_verifies_and_records_a_fold_free_map(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch)
    r = p5c.verify(b)
    assert r["ok"], r["errors"]
    res = json.loads((b / "results.json").read_text())
    assert res["complete"] and res["planar_passed"] and res["probe"]["identical"]
    assert res["cases"]["S1"]["status"] == "FOLD_FREE" and res["cases"]["S1"]["folded"] == 0
    assert res["cases"]["S1"]["p5a"]["first"] == dict(folded=3, zero_area=1)


def test_a_run_folder_is_never_reused(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch)
    with pytest.raises(SystemExit):
        p5c.create(b)


def test_the_map_is_read_through_fuv_in_the_triangles_order(stand_in):
    V, F = p5c.planar_mesh()
    d = stand_in / "m"
    d.mkdir()
    uv = np.r_[V[:, :2], V[:, :2]]
    fuv = F + len(V) * (np.arange(len(F))[:, None] % 2)      # a seam-like duplication, still one original vertex per id
    np.savetxt(d / "uv.txt", uv, fmt="%.17g")
    np.savetxt(d / "fuv.txt", fuv, fmt="%d")
    mp, why = p5c.assess_map(d, V, F, 2.0)
    assert why is None and mp["folded"] == 0 and mp["uv_rows"] == 2 * len(V)


# --- the planar gate ----------------------------------------------------------------------------------

def test_a_failed_planar_check_stops_before_any_planned_case(stand_in, monkeypatch):
    monkeypatch.setenv("STANDIN_PLANAR", "bad_scale")
    with pytest.raises(p5c.Stop, match="planar check failed"):
        p5c.create(stand_in / "run")
    assert not (stand_in / "run/cases").exists()
    assert json.loads((stand_in / "run/results.json").read_text())["planar_passed"] is False


@pytest.mark.parametrize("mode", ["fold", "bad_scale"])
def test_the_planar_verdict_refuses_the_wrong_sign_and_the_wrong_scale(stand_in, monkeypatch, mode):
    monkeypatch.setenv("STANDIN_PLANAR", mode)
    root = stand_in / "planar"
    p5c._planar_run(root / "P1", 1.0, 2.0)
    p5c._planar_run(root / "P2", 3.0, 6.0)
    assert p5c.planar_verdict(root)["passed"] is False


@needs_real_driver
def test_the_real_driver_meets_the_planar_check(tmp_path, monkeypatch):
    monkeypatch.setattr(p5c, "DRIVER", REAL_DRIVER)
    root = tmp_path / "planar"
    assert p5c._planar_run(root / "P1", 1.0, 2.0, already_offline=True)["rc"] == 0
    assert p5c._planar_run(root / "P2", 3.0, 6.0, already_offline=True)["rc"] == 0
    v = p5c.planar_verdict(root)
    assert v["passed"], v
    assert v["P1"]["jacobian_error"] <= p5c.PLANAR_TOL and v["uv_difference"] <= p5c.PLANAR_TOL


# --- the two records: how the attempt ended, and what the map shows -----------------------------------

def test_a_complete_map_with_a_non_zero_exit_stays_an_error_and_keeps_its_numbers(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="exit5")
    rec = _case(b)
    assert rec["status"] == "MIQ_ERROR" and rec["rc"] == 5 and rec["map"]["assessment"] == "FOLD_FREE"
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_a_parent_fault_after_the_outputs_stays_a_fault_and_keeps_its_numbers(stand_in, monkeypatch):
    real = p5c.decide
    def fault(*a):
        raise RuntimeError("controlled fault")
    monkeypatch.setattr(p5c, "decide", fault)
    b = _run(stand_in, monkeypatch)
    monkeypatch.setattr(p5c, "decide", real)
    rec = _case(b)
    assert rec["status"] == "ERROR" and "controlled fault" in rec["why"] and rec["map"]["assessment"] == "FOLD_FREE"
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_a_failed_attempt_with_no_map_verifies_without_a_map(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="no_map")
    rec = _case(b)
    assert rec["status"] == "MIQ_ERROR" and rec["rc"] == 3 and rec["map"] is None
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_a_normal_exit_with_no_map_is_an_error(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="no_map_exit0")
    assert _case(b)["status"] == "MIQ_ERROR" and _case(b)["rc"] == 0
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_a_real_timeout_kills_the_child_and_verifies(stand_in, monkeypatch):
    monkeypatch.setattr(p5c, "BUDGET_S", 8.0)      # long enough for the stand-in's planar runs, far short of its sleep
    monkeypatch.setattr(p5c, "PLANS", dict(public=["S2"], roof=["S2"]))
    b = _run(stand_in, monkeypatch, mode="sleep")
    rec = _case(b, "S2")
    assert rec["status"] == "MIQ_TIMEOUT" and rec["rc"] is None and rec["map"] is None and rec["seconds"] >= 8.0
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_a_user_stop_ends_the_run_and_verifies(stand_in, monkeypatch):
    real = p5c._launch
    calls = []
    def stop_at_cases(cmd, log, already_offline=False, budget=None):
        if "planar" not in str(log):
            calls.append(log)
            raise KeyboardInterrupt
        return real(cmd, log, already_offline)
    monkeypatch.setattr(p5c, "_launch", stop_at_cases)
    b = _run(stand_in, monkeypatch)
    monkeypatch.setattr(p5c, "_launch", real)
    assert len(calls) == 1 and _case(b)["status"] == "INTERRUPTED"
    assert json.loads((b / "results.json").read_text())["complete"] is False
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_folds_are_counted_and_seam_failures_take_priority(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="fold")
    rec = _case(b)
    assert rec["status"] == "FOLDS" and rec["map"]["folded"] == rec["map"]["triangles"] and rec["map"]["reversed"] == 0
    assert p5c.verify(b)["ok"]
    V, F = p5c.planar_mesh()
    d = stand_in / "seam"
    d.mkdir()
    uv = np.r_[V[:, :2], V[:, :2] + 0.25]
    fuv = F + len(V) * (np.arange(len(F))[:, None] % 2)
    np.savetxt(d / "uv.txt", uv, fmt="%.17g")
    np.savetxt(d / "fuv.txt", fuv, fmt="%d")
    mp, _ = p5c.assess_map(d, V, F, 2.0)
    assert mp["seam_failures"] > 0 and mp["assessment"] == "SEAM_ERROR"


# --- finite areas -------------------------------------------------------------------------------------

def _square(root, uv):
    d = root / "square"
    d.mkdir(exist_ok=True)
    F = np.array([[0, 1, 2], [0, 2, 3]])
    np.savetxt(d / "uv.txt", uv, fmt="%.17g")
    np.savetxt(d / "fuv.txt", F, fmt="%d")
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    return p5c.assess_map(d, V, F, 1.0)


def test_three_fixtures_regular_collapsed_and_collapsed_past_overflow(tmp_path):
    regular = np.array([[0.0, 0], [1, 0], [1, 1], [0, 1]])
    collapsed = np.repeat(np.arange(4.0)[:, None], 2, axis=1)
    mp, _ = _square(tmp_path, regular)
    assert mp["assessment"] == "FOLD_FREE" and mp["zero_area"] == 0
    mp, _ = _square(tmp_path, collapsed)
    assert mp["assessment"] == "FOLDS" and mp["zero_area"] == 2
    mp, why = _square(tmp_path, 1e200 * collapsed)
    assert mp is None and "overflowed" in why


def test_an_overflowing_map_is_an_error_with_no_claim(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="large")
    rec = _case(b)
    assert rec["status"] == "MIQ_ERROR" and rec["rc"] == 0 and rec["map"] is None and "overflowed" in rec["no_map_reason"]
    r = p5c.verify(b)
    assert r["ok"], r["errors"]


def test_recording_zero_counts_for_an_overflowing_map_is_refused(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="large")
    def claim(rec):
        rec.update(status="FOLD_FREE", map=dict(assessment="FOLD_FREE", folded=0, zero_area=0, score=0, seam_failures=0))
    _edit_case(b, claim)
    _refused(b, "recorded map numbers differ")


# --- attacks, each with every hash refreshed ----------------------------------------------------------

@pytest.fixture
def clean(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch)
    assert p5c.verify(b)["ok"]
    return b


def test_a_substituted_field_is_refused(clean):
    f = clean / "cases/S1/raw.rawfield"
    f.write_text(f.read_text().replace("1 0 0 0 1 0", "0 1 0 1 0 0"))
    p5c.seal(clean)
    _refused(clean, "the field differs from the reference's")


def test_a_substituted_helper_array_is_refused(clean):
    (clean / "cases/S1/mmatch.txt").write_text((clean / "cases/S1/mmatch.txt").read_text().replace("0 0 0", "1 0 0", 1))
    p5c.seal(clean)
    _refused(clean, "mmatch.txt differs from its rebuild")


def test_a_wrong_fuv_mapping_is_refused(clean):
    f = clean / "cases/S1/fuv.txt"
    rows = f.read_text().splitlines()
    a = rows[0].split()
    rows[0] = " ".join([a[1], a[2], a[0]])
    f.write_text("\n".join(rows) + "\n")
    p5c.seal(clean)
    _refused(clean, "recorded map numbers differ")


@pytest.mark.parametrize("key,value", [("folded", 7), ("zero_area", 7), ("seam_failures", 7), ("assessment", "FOLDS")])
def test_altered_map_numbers_are_refused(clean, key, value):
    _edit_case(clean, lambda rec: rec["map"].update({key: value}))
    _refused(clean, "recorded map numbers differ")


def test_map_numbers_removed_from_a_failure_record_are_refused(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="exit5")
    _edit_case(b, lambda rec: rec.update(map=None))
    _refused(b, "recorded map numbers differ")


def test_a_failure_label_on_a_normal_finish_is_refused(clean):
    _edit_case(clean, lambda rec: rec.update(status="MIQ_ERROR", why="anything"))
    _refused(clean, "MIQ_ERROR needs a non-zero exit or unusable outputs")


def test_a_success_label_with_a_non_zero_exit_is_refused(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="exit5")
    _edit_case(b, lambda rec: rec.update(status="FOLD_FREE", why=""))
    _refused(b, "needs exit 0")


def test_a_timeout_label_on_a_returned_child_is_refused(clean):
    _edit_case(clean, lambda rec: rec.update(status="MIQ_TIMEOUT", why="anything"))
    _refused(clean, "MIQ_TIMEOUT needs no exit code")


def test_a_printed_flip_count_that_differs_from_the_map_is_refused(clean):
    log = clean / "cases/S1/log.txt"
    log.write_text(log.read_text().replace("#FLIPS 0", "#FLIPS 5"))
    p5c.seal(clean)
    _refused(clean, "MIQ printed 5 flips")


def test_a_wrong_harness_source_is_refused(clean):
    f = clean / "source/field_mesh.py"
    f.write_text(f.read_text() + "\n# changed\n")
    p5c.seal(clean)
    _refused(clean, "source/field_mesh.py differs")


def test_a_wrong_driver_hash_is_refused(clean):
    d = json.loads((clean / "plan.json").read_text())
    d["driver_sha256"] = "0" * 64
    (clean / "plan.json").write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    p5c.seal(clean)
    _refused(clean, "driver program differs")


@pytest.mark.parametrize("target,says", [("miq_driver.cpp", "names miq_driver.cpp"), ("build.sh", "names build.sh"), ("acquire.py", "names acquire.py"),
                                         ("acquisition:", "different acquisition record"), ("stand_in", "different program")])
def test_a_build_record_that_names_other_code_is_refused(clean, target, says):
    f = clean / "build_record.txt"
    lines = f.read_text().splitlines()
    for i, line in enumerate(lines):
        if target in line:
            lines[i] = re.sub(r"[0-9a-f]{64}", "0" * 64, line)
    f.write_text("\n".join(lines) + "\n")
    files = json.loads((clean / "manifest.json").read_text())
    files["files"]["build_record.txt"] = p5c.sha256(f)
    (clean / "manifest.json").write_text(json.dumps(files))
    _refused(clean, says)


def test_a_build_record_missing_an_entry_is_refused(clean):
    f = clean / "build_record.txt"
    f.write_text("".join(l + "\n" for l in f.read_text().splitlines() if "build.sh" not in l))
    p5c.seal(clean)
    _refused(clean, "names build.sh")


def test_no_run_starts_with_a_program_built_from_other_code(stand_in, monkeypatch):
    lines = p5c.BUILD_RECORD.read_text().splitlines()
    p5c.BUILD_RECORD.write_text("".join((re.sub(r"[0-9a-f]{64}", "0" * 64, l) if "miq_driver.cpp" in l else l) + "\n" for l in lines))
    with pytest.raises(p5c.Stop, match="not built from the current code.*names miq_driver.cpp"):
        p5c.create(stand_in / "run")
    assert not (stand_in / "run").exists()


@needs_real_driver
def test_the_real_build_record_names_the_current_code():
    assert p5c.build_record_problems(p5c.BUILD_RECORD.read_text(), p5c.sha256(p5c.ACQUISITION), p5c.sha256(REAL_DRIVER)) == []


def test_distinct_seam_edges_are_counted_once(tmp_path):
    F = np.array([[0, 1, 2], [0, 2, 3]])
    d = tmp_path
    np.savetxt(d / "seams.txt", np.array([[0, 0, 1], [1, 0, 0]]), fmt="%d")   # the shared edge 0-2, from both sides
    np.savetxt(d / "mmatch.txt", np.zeros((2, 3), int), fmt="%d")
    np.savetxt(d / "singular.txt", np.zeros((4, 2), int), fmt="%d")
    np.savetxt(d / "pd1c.txt", np.ones((2, 3)), fmt="%.17g")
    np.savetxt(d / "pd2c.txt", np.ones((2, 3)), fmt="%.17g")
    s = p5c._helper_summary(d, F, 4)
    assert s["seam_flags"] == 2 and s["seam_edges"] == 1


def test_a_changed_driver_program_is_refused(clean):
    with open(p5c.DRIVER, "a") as f:
        f.write("\n# changed\n")
    _refused(clean, "driver program differs")


def test_a_wrong_input_off_is_refused(clean):
    f = clean / "cases/S1/input.off"
    f.write_text(f.read_text().replace("3 0 1", "3 1 0", 1))
    p5c.seal(clean)
    _refused(clean, "input.off differs from the reference's")


def test_a_wrong_size_argument_is_refused(clean):
    _edit_case(clean, lambda rec: rec.update(gradient=rec["gradient"] * 2))
    _refused(clean, "size argument differs")


def test_a_changed_reference_prepare_file_is_refused(clean):
    ref = p5c.REFERENCES["public"][0]
    (ref / "cases/S1/prepare.json").write_text(json.dumps(dict(target_edge=9.0, length_ratio=0.5)))
    _refused(clean, "the reference's prepare.json differs from its manifest")


def test_a_changed_reference_manifest_is_refused(clean):
    with open(p5c.REFERENCES["public"][0] / "manifest.json", "a") as f:
        f.write(" ")
    _refused(clean, "manifest differs from its pin")


def test_a_changed_file_without_a_refreshed_hash_is_refused(clean):
    with open(clean / "cases/S1/log.txt", "a") as f:
        f.write("x")
    _refused(clean, "differs from the manifest")


def test_an_altered_planar_record_is_refused(clean):
    d = json.loads((clean / "planar/planar.json").read_text())
    d["P1"]["jacobian_error"] = 0.0
    (clean / "planar/planar.json").write_text(json.dumps(d))
    p5c.seal(clean)
    _refused(clean, "recorded planar check differs")


def test_an_altered_results_file_is_refused(clean):
    d = json.loads((clean / "results.json").read_text())
    d["cases"]["S1"]["folded"] = 9
    (clean / "results.json").write_text(json.dumps(d))
    files = json.loads((clean / "manifest.json").read_text())
    files["files"]["results.json"] = p5c.sha256(clean / "results.json")
    (clean / "manifest.json").write_text(json.dumps(files))
    _refused(clean, "results.json differs")


# --- the determinism probe and replay -----------------------------------------------------------------

def test_replay_runs_when_the_probe_was_identical_and_finds_a_changed_map(clean):
    r = p5c.verify(clean, replay=True)
    assert r["ok"] and r["replayed"] == 2, r["errors"]
    f = clean / "cases/S2/uv.txt"
    f.write_text(f.read_text().replace("0 0\n", "0 0.5\n", 1))
    _edit_case(clean, lambda rec: rec.update(map=p5c.assess_map(clean / "cases/S2", *p5c.planar_mesh(), 2.0)[0], status="FOLD_FREE"), "S2")
    r = p5c.verify(clean, replay=True)
    assert not r["ok"] and any("replay: uv.txt differs" in e for e in r["errors"])


def test_a_probe_that_differs_keeps_the_first_result_and_refuses_replay(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="differs")
    res = json.loads((b / "results.json").read_text())
    assert res["probe"]["identical"] is False and "uv.txt" in res["probe"]["differ"]
    assert res["cases"]["S1"]["status"] == "FOLD_FREE"
    r = p5c.verify(b)
    assert r["ok"], r["errors"]
    r = p5c.verify(b, replay=True)
    assert not r["ok"] and any("replay refused" in e for e in r["errors"])


def test_an_altered_probe_record_is_refused(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, mode="differs")
    d = json.loads((b / "probe.json").read_text())
    d.update(identical=True, differ=[])
    (b / "probe.json").write_text(json.dumps(d))
    p5c.seal(b)
    _refused(b, "probe's record differs")


def test_the_probe_runs_once_and_only_on_its_case(clean):
    assert (clean / "cases/S1/repeat").is_dir() and not (clean / "cases/S2/repeat").exists()


# --- network denial -----------------------------------------------------------------------------------

def test_every_child_is_wrapped_unless_the_caller_says_offline():
    assert REAL_PREFIX()[:1] == ["sandbox-exec"] and "deny network" in REAL_PREFIX()[2] and REAL_PREFIX(True) == []


def test_a_launcher_failure_is_a_stop_not_a_result(tmp_path, monkeypatch):
    monkeypatch.setattr(p5c, "_prefix", lambda already_offline=False: [])
    with pytest.raises(p5c.Stop, match="launcher failed"):
        p5c._launch(["/bin/sh", "-c", "echo 'sandbox_apply: Operation not permitted'; exit 71"], tmp_path / "log.txt")


def test_nothing_runs_when_the_network_cannot_be_denied(stand_in, monkeypatch):
    monkeypatch.setattr(p5c, "network_denial_works", lambda: False)
    with pytest.raises(p5c.Stop, match="cannot deny the network"):
        p5c.create(stand_in / "run")
    assert not (stand_in / "run").exists()


def test_verify_starts_no_child_when_the_network_cannot_be_denied(clean, monkeypatch):
    monkeypatch.setattr(p5c, "network_denial_works", lambda: False)
    monkeypatch.setattr(p5c, "_launch", lambda *a, **k: pytest.fail("a child was started"))
    _refused(clean, "cannot deny the network")


def test_already_offline_is_refused_for_the_roof_plan_before_any_child(stand_in, monkeypatch):
    b = _run(stand_in, monkeypatch, plan="roof")
    monkeypatch.setattr(p5c, "_launch", lambda *a, **k: pytest.fail("a child was started"))
    r = p5c.verify(b, already_offline=True)
    assert not r["ok"] and any("only for the public plan" in e for e in r["errors"])


def test_already_offline_confirms_the_plan_by_its_cases_not_a_name(clean, monkeypatch):
    d = json.loads((clean / "plan.json").read_text())
    d["cases"] = ["S2"]
    (clean / "plan.json").write_text(json.dumps(d))
    p5c.seal(clean)
    monkeypatch.setattr(p5c, "_launch", lambda *a, **k: pytest.fail("a child was started"))
    r = p5c.verify(clean, already_offline=True)
    assert not r["ok"] and any("differs from this script's plan" in e for e in r["errors"])


def test_a_public_verify_can_run_already_offline(clean):
    r = p5c.verify(clean, already_offline=True)
    assert r["ok"] and r["already_offline"], r["errors"]
