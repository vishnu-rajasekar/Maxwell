"""
Builds example topology "runs" (generations) using the real, verified
compas_quad strip-mutation operations (add_strip via facade_copilot's own
mesh-construction helper so the old_vkeys_to_new_vkeys mapping is available
for target highlighting; delete_strip via facade_copilot.topology directly),
and records each run's step-by-step trace to JSON so
scripts/view_topology_runs.py can play it back with the same arrow-key
generation/step navigation ported from Bonobo's kernel-run viewer
(bonobo/scripts/view_vector_gs_kernel_run.py -- KernelRunViewer).

These are hand-authored example sequences for visually evaluating the
Task 0/1 strip-mutation work -- NOT Task 4's (not yet built) topology
enumeration/search. Once Task 4 exists, its search output can be recorded
through record_run() below instead of these examples.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from facade_copilot.topology import (  # noqa: E402
    seed_from_grid, delete_strip, list_strips, CoarseQuadTopology, _to_coarse_quad_mesh,
)
from facade_copilot.planarize.surface_geometry import saddle_surface  # noqa: E402
from compas_quad.grammar.addition import add_strip as _cq_add_strip  # noqa: E402

RUNS_DIR = Path(__file__).parent.parent / "runs" / "topology"


def _topo_to_dict(topo: CoarseQuadTopology) -> dict:
    return {"V": topo.V.tolist(), "F": topo.F.tolist()}


def record_run(run_name: str, seed_params: dict, edits: list[tuple[str, dict]]) -> CoarseQuadTopology:
    """seed_params: {"nu": int, "nv": int} for seed_from_grid -- the run's
    fencepost "before any rule" state (like Bonobo's assembly_before of
    trace[0], not a trace entry itself).

    edits: list of (rule, params), rule in {"add_strip", "delete_strip"}.
    "add_strip": params = {"polyedge": [vkey, ...]}
    "delete_strip": params = {"skey": int} OR {"pick_index": int} to
        resolve dynamically via list_strips(topo)[pick_index] at record time
        (strip keys depend on mesh state, so this is safer than hardcoding).

    N edits produce N+1 displayable states: seed, then after each edit --
    matching the fencepost indexing view_topology_runs.py expects.
    """
    surface = saddle_surface()
    topo = seed_from_grid(surface, **seed_params)
    trace = []

    for rule, params in edits:
        before = _topo_to_dict(topo)

        if rule == "add_strip":
            # Not facade_copilot.topology.add_strip: that wrapper discards
            # compas_quad's old_vkeys_to_new_vkeys mapping. add_strip DELETES
            # every polyedge vertex and replaces each with two new ones
            # (left/right of the inserted strip) -- the original polyedge
            # indices are gone from topology_after (possibly reused by
            # unrelated vertices), so highlighting must use the new keys.
            polyedge = list(params["polyedge"])
            # add_strip mutates its polyedge argument in place (repeated
            # .pop(0)) -- snapshot before the call, use the snapshot after.
            polyedge_snapshot = list(polyedge)
            cqm = _to_coarse_quad_mesh(topo)
            _n, old_to_new = _cq_add_strip(cqm, polyedge)
            # to_vertices_and_faces() compacts raw (gapped, post-deletion)
            # mesh vertex keys into a dense 0-indexed array via
            # mesh.vertex_index() -- old_to_new's keys are raw mesh keys,
            # so they must go through the same mapping before indexing V.
            vertex_index = cqm.vertex_index()
            V, F = cqm.to_vertices_and_faces()
            topo = CoarseQuadTopology(V=np.array(V), F=np.array(F),
                                       source=f"{topo.source}->strip_add:{polyedge_snapshot}")
            resolved_params = {"polyedge": polyedge_snapshot}
            # the new strip's two boundary vertices for each original polyedge vertex
            raw_targets = {vkey for pair in old_to_new.values() for vkey in pair}
            targets = sorted(vertex_index[vkey] for vkey in raw_targets)
        elif rule == "delete_strip":
            if "skey" in params:
                skey = params["skey"]
            else:
                strips = list_strips(topo)
                skey = strips[params["pick_index"]]
            topo = delete_strip(topo, skey)
            resolved_params, targets = {"skey": skey}, [skey]
        else:
            raise ValueError(f"unknown rule: {rule}")

        trace.append({
            "rule": rule,
            "params": resolved_params,
            "targets": targets,
            "topology_before": before,
            "topology_after": _topo_to_dict(topo),
        })

    run_dir = RUNS_DIR / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_name": run_name,
        "seed_params": seed_params,
        "topology": _topo_to_dict(topo),
        "trace": trace,
    }
    with open(run_dir / "topology_run.json", "w") as f:
        json.dump(payload, f, indent=2)
    print(f"recorded {run_name}: seed + {len(trace)} edits -> {run_dir / 'topology_run.json'}")
    return topo


def main():
    record_run("A_two_strip_adds", {"nu": 3, "nv": 3}, [
        ("add_strip", {"polyedge": [0, 1]}),
        ("add_strip", {"polyedge": [4, 5]}),
    ])

    record_run("B_add_then_delete", {"nu": 3, "nv": 3}, [
        ("add_strip", {"polyedge": [0, 1]}),
        ("delete_strip", {"pick_index": -1}),
    ])

    record_run("C_two_strip_deletes", {"nu": 4, "nv": 4}, [
        ("delete_strip", {"pick_index": -1}),
        ("delete_strip", {"pick_index": 0}),
    ])


if __name__ == "__main__":
    main()
