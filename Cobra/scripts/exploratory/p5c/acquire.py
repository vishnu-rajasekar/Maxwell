#!/usr/bin/env python3
"""Stages 1 to 3 of P5c's acquisition, up to the build (INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md, Part 2). It runs nothing it downloads.

  python scripts/exploratory/p5c/acquire.py <quarantine folder>

Stage 1 fetches any part not already in the quarantine folder: source only, hooks off, no submodules. Stage 2 checks the commit,
the tree's SHA-256 and a clean tree, and stops on any difference. Stage 3 copies each tree out of git into
runs/_tools/libigl_eval/src, or, if a copy is already there, requires it to equal the checked tree. It then writes acquisition.json.
"""
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[2] / "runs/_tools/libigl_eval"
PARTS = {
    "libigl": dict(url="https://github.com/libigl/libigl.git", commit="66b3ef2253e765d0ce0db74cec91bd706e5ba176", folder="libigl",
                   tree="07e07ecabae423724f5e997233dcef656d86e453775e4c8cc819266b05c56234", licence=["LICENSE.MPL2", "LICENSE.GPL"],
                   why="MIQ and its helper functions, tag v2.4.0"),
    "comiso": dict(url="https://github.com/libigl/CoMISo.git", commit="536440e714f412e7ef6c0b96b90ba37b1531bb39", folder="CoMISo",
                   tree="086451bd758bfa5ed3946d2b545f848c75a176718a2e1c8603358a372d367fa3", licence=["LICENSE", "COPYING", "ext/gmm-4.2/COPYING"],
                   why="the mixed-integer solver MIQ calls, at the commit libigl's recipe names; bundles gmm 4.2"),
    "eigen": dict(url="https://gitlab.com/libeigen/eigen.git", commit="21ae2afd4edaa1b69782c67a54182d34efe43f9c", folder="eigen",
                  tree="1afd906abe1d476a70535ddaee1ece9325f7650ba7c4aad74324ecafe1109b88", licence=["COPYING.README", "COPYING.MPL2"],
                  why="linear algebra, tag 3.3.7 as libigl's recipe names"),
}


def git(cwd, *args, binary=False):
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "advice.detachedHead=false", *args], cwd=cwd, capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode().strip()


def tree_files(root):
    return {str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(Path(root).rglob("*")) if f.is_file()}


def main():
    q = Path(sys.argv[1]).resolve()
    q.mkdir(exist_ok=True)
    record = dict(purpose="P5c evaluation of libigl MIQ, approved by the user on 2026-10-28; never for the product", parts={})
    for name, p in PARTS.items():
        d = q / name
        fetched = "already in the quarantine folder when this ran"
        if not d.exists():
            d.mkdir()
            git(d, "init", "-q", ".")
            git(d, "remote", "add", "origin", p["url"])
            git(d, "fetch", "-q", "--depth", "1", "origin", p["commit"])
            git(d, "checkout", "-q", "FETCH_HEAD")
            fetched = "fetched by this run"
        commit = git(d, "rev-parse", "HEAD")
        archive = git(d, "archive", "HEAD", binary=True)
        tree = hashlib.sha256(archive).hexdigest()
        if commit != p["commit"] or tree != p["tree"] or git(d, "status", "--porcelain=v1", "--untracked-files=all"):
            raise SystemExit(f"{name}: differs from its pin ({commit}, {tree}); stop for the user")
        final = TOOLS / "src" / p["folder"]
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "a.tar").write_bytes(archive)
            with tarfile.open(Path(t) / "a.tar") as tar:
                tar.extractall(Path(t) / "x", filter="data")
            want = tree_files(Path(t) / "x")
            if not final.exists():
                final.parent.mkdir(parents=True, exist_ok=True)
                with tarfile.open(Path(t) / "a.tar") as tar:
                    tar.extractall(final, filter="data")
                placed = "copied by this run"
            else:
                placed = "copy already in place and equal to the checked tree"
            if tree_files(final) != want:
                raise SystemExit(f"{name}: the promoted copy differs from the checked tree; stop for the user")
        record["parts"][name] = dict(why=p["why"], url=p["url"], commit=commit, tree_sha256=tree, licence_files=p["licence"],
                                     files_sha256=hashlib.sha256(json.dumps(want, sort_keys=True).encode()).hexdigest(), fetched=fetched,
                                     placed=placed, final_location=str(final.relative_to(TOOLS.parents[2])),
                                     checked_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                     outcome="commit, tree hash and clean tree all match the pin")
    record["authenticity"] = ("full commit hash over HTTPS from each project's own repository; CoMISo and Eigen as named in libigl's recipe. "
                              "No signature or separate checksum was available in what was acquired: the commits are unsigned and libigl's tag is lightweight.")
    record["other_downloads"] = "none"
    (TOOLS / "acquisition.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: v["outcome"] for k, v in record["parts"].items()}, indent=1))


if __name__ == "__main__":
    main()
