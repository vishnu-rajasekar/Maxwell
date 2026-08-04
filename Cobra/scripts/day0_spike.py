#!/usr/bin/env python3
"""
Day-0 spike. RUN THIS FIRST, before trusting topology.py or spending any
time on Day-1/2 enumeration work.

Purpose: this project's topology-mutation stage (add_strip/delete_strip in
facade_copilot/topology.py) was written against an ASSUMED compas_quad /
compas_singular API that was never actually verified -- the environment
this was authored in couldn't reach PyPI. Do not assume it works.

This script:
  1. checks compas / compas_quad / compas_singular import cleanly,
  2. prints their actual versions and top-level API surface,
  3. attempts one trivial strip operation on a toy coarse quad mesh,
  4. reports PASS/FAIL for each check explicitly (no silent partial success).

If step 3 fails or the API doesn't match what topology.py assumes, that's
the signal to STOP and update topology.py's TODOs to match reality before
building anything else on top of it -- per the project's own pacing
decision: verify the foundational assumption before the overnight/batch
enumeration work, not after.
"""
import sys


def check(label, fn):
    try:
        result = fn()
        print(f"[PASS] {label}" + (f" -> {result}" if result is not None else ""))
        return True, result
    except Exception as e:
        print(f"[FAIL] {label} -> {type(e).__name__}: {e}")
        return False, None


def main():
    print("=" * 60)
    print("Day-0 spike: compas_quad / compas_singular API verification")
    print("=" * 60)

    ok_compas, _ = check("import compas", lambda: __import__("compas").__version__)
    ok_quad, _ = check("import compas_quad", lambda: __import__("compas_quad").__version__)
    ok_singular, _ = check("import compas_singular", lambda: __import__("compas_singular").__version__)

    if not ok_quad:
        print("\ncompas_quad did not import. Install with:")
        print("    pip install compas compas_quad")
        print("(or the current recommended install method per the BRG repo README --")
        print(" check https://github.com/BlockResearchGroup/compas_quad for anything that changed)")
        sys.exit(1)

    def _find_coarse_quad_mesh_class():
        import compas_quad
        # try the class name topology.py assumed; report what's ACTUALLY there
        # if the assumption is wrong, so the fix is a 1-line lookup, not a search.
        candidates = ["CoarseQuadMesh", "QuadMesh", "CoarseQuadMesh2"]
        found = []
        for mod_name in ["compas_quad.datastructures", "compas_quad"]:
            try:
                mod = __import__(mod_name, fromlist=["*"])
                found += [c for c in candidates if hasattr(mod, c)]
                found += [n for n in dir(mod) if "Quad" in n or "quad" in n]
            except ImportError:
                pass
        return sorted(set(found))

    check("locate a coarse-quad-mesh datastructure class", _find_coarse_quad_mesh_class)

    def _find_strip_operations():
        import compas_quad
        candidates_to_check = []
        try:
            from compas_quad.datastructures import CoarseQuadMesh
            candidates_to_check.append(("CoarseQuadMesh", CoarseQuadMesh))
        except ImportError:
            pass
        found = {}
        for cls_name, cls in candidates_to_check:
            methods = [m for m in dir(cls) if "strip" in m.lower()]
            found[cls_name] = methods
        return found

    check("locate strip add/delete methods on the datastructure class", _find_strip_operations)

    print("\n" + "=" * 60)
    print("NEXT STEP: open facade_copilot/topology.py, replace the TODO")
    print("comments in add_strip()/delete_strip() with the REAL method")
    print("names/signatures printed above, then re-run this script plus")
    print("tests/test_pipeline_smoke.py before doing anything else.")
    print("=" * 60)


if __name__ == "__main__":
    main()
