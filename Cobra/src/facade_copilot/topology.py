"""
Topology stage: coarse quad-mesh generation and strip-level mutation
(add/delete strip), wrapping the vendored, COMPAS-2.x-patched copy of
`compas_quad` at Cobra/vendor/compas_quad (see Task 0 report: neither
compas_quad nor compas_singular is on PyPI or actively maintained upstream,
so the working copy here is vendored + patched, not pip-installed as-is).

Real API (confirmed against vendor/compas_quad, COMPAS 2.15.1), NOT the
`cqm.strip_insert(edge_index)` shape originally guessed here:
    from compas_quad.datastructures import CoarseQuadMesh
    from compas_quad.grammar.addition import add_strip   # module-level fn
    from compas_quad.grammar.deletion import delete_strip  # module-level fn

    cqm = CoarseQuadMesh.from_vertices_and_faces(V, F)
    cqm.collect_strips()          # required before .strips() returns data
    add_strip(cqm, polyedge)      # polyedge = list of vertex keys, mutates in place
    delete_strip(cqm, skey)       # skey from cqm.strips(), mutates in place

compas_singular is NOT wired in here -- nothing in this pipeline currently
needs it (Task 4's isomorphism-dedup plan uses NetworkX instead).
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class CoarseQuadTopology:
    """Coarse (pre-densification) quad topology: vertices + quad faces,
    plus bookkeeping needed for strip operations and provenance."""
    V: np.ndarray             # (n, 3) coarse vertex positions (on/near the surface)
    F: np.ndarray             # (m, 4) coarse quad faces
    strip_ids: Optional[list] = None   # per-edge strip membership, once compas_quad wires in
    source: str = "unknown"            # e.g. "seed_grid", "strip_add:12", "strip_delete:7"


def seed_from_grid(surface, nu: int = 5, nv: int = 5) -> CoarseQuadTopology:
    """Cheapest possible seed topology: a coarse regular grid sampled on the
    surface. Always available even if compas_quad import fails, so the
    pipeline has a fallback path for early smoke-testing."""
    from .planarize.surface_geometry import build_grid_mesh
    mesh = build_grid_mesh(surface, nu=nu, nv=nv)
    return CoarseQuadTopology(V=mesh.V, F=mesh.F, source="seed_grid")


def try_import_compas_quad():
    """Isolated import so the rest of the pipeline can degrade gracefully
    (fall back to seed_from_grid + no mutation) if compas_quad isn't
    installed or its API doesn't match what we expect yet."""
    try:
        import compas_quad  # noqa: F401
        from compas_quad.datastructures import CoarseQuadMesh  # noqa: F401
        return compas_quad
    except ImportError:
        return None
    except Exception as e:
        # API mismatch (wrong class/function names) rather than missing
        # package -- surface this distinctly, it's a different failure mode.
        raise RuntimeError(
            f"compas_quad imported but expected API surface was not found: {e}. "
            "Update this module's TODOs to match the installed version."
        ) from e


def _require_compas_quad():
    if try_import_compas_quad() is None:
        raise RuntimeError(
            "compas_quad is not importable. Install the vendored, patched "
            "copy: pip install -e vendor/compas_quad --no-deps "
            "(run from the repo root; see Task 0 report: it is not on PyPI)."
        )


def _to_coarse_quad_mesh(topology: CoarseQuadTopology):
    from compas_quad.datastructures import CoarseQuadMesh
    cqm = CoarseQuadMesh.from_vertices_and_faces(
        topology.V.tolist(), topology.F.tolist())
    cqm.collect_strips()  # not automatic on construction -- required before
    return cqm             # .strips() / add_strip / delete_strip work


def list_strips(topology: CoarseQuadTopology) -> list:
    """Valid strip keys for `topology`, needed to pick a `skey` for
    `delete_strip` (strip keys are assigned by compas_quad, not the caller)."""
    _require_compas_quad()
    cqm = _to_coarse_quad_mesh(topology)
    return list(cqm.strips())


def add_strip(topology: CoarseQuadTopology, polyedge: List[int]) -> CoarseQuadTopology:
    """Insert a new strip parallel to `polyedge` (a path of vertex keys in
    `topology`, e.g. one side of a quad face). Mutates a fresh compas_quad
    mesh built from `topology` and returns the resulting new topology.
    """
    _require_compas_quad()
    from compas_quad.grammar.addition import add_strip as _add_strip
    cqm = _to_coarse_quad_mesh(topology)
    _add_strip(cqm, list(polyedge))
    V, F = cqm.to_vertices_and_faces()
    return CoarseQuadTopology(V=np.array(V), F=np.array(F),
                               source=f"{topology.source}->strip_add:{list(polyedge)}")


def delete_strip(topology: CoarseQuadTopology, strip_id) -> CoarseQuadTopology:
    """Delete the strip keyed `strip_id` (from `list_strips(topology)`).
    Mutates a fresh compas_quad mesh built from `topology` and returns the
    resulting new topology."""
    _require_compas_quad()
    from compas_quad.grammar.deletion import delete_strip as _delete_strip
    cqm = _to_coarse_quad_mesh(topology)
    _delete_strip(cqm, strip_id)
    V, F = cqm.to_vertices_and_faces()
    return CoarseQuadTopology(V=np.array(V), F=np.array(F),
                               source=f"{topology.source}->strip_delete:{strip_id}")


def enumerate_topology_variants(topology: CoarseQuadTopology, max_variants: int = 20,
                                 seed: int = 0,
                                 max_edit_depth: int = 1) -> List[CoarseQuadTopology]:
    """Enumerate a bounded, deterministic family of strip-edit topologies.

    The input is distance zero. Each breadth-first layer applies every valid
    strip deletion and one insertion along every collected polyedge. Graph
    isomorphism with boundary labels removes relabelled duplicates. This is
    deliberately bounded: Oval's topology grammar is combinatorial, so an
    explicit ``max_variants`` is a safety property rather than a tuning hint.

    Geometry is *not* used for deduplication. Two meshes with the same
    connectivity and boundary status are the same topology even if a grammar
    operation assigned different temporary coordinates.
    """
    if max_variants < 1:
        return []
    if max_edit_depth < 0:
        raise ValueError("max_edit_depth must be non-negative")
    _require_compas_quad()

    import networkx as nx

    def graph_of(candidate):
        graph = nx.Graph()
        boundary_edges = set()
        counts = {}
        for face in candidate.F:
            for i in range(4):
                edge = tuple(sorted((int(face[i]), int(face[(i + 1) % 4]))))
                counts[edge] = counts.get(edge, 0) + 1
        boundary_edges = {edge for edge, count in counts.items() if count == 1}
        boundary_vertices = {v for edge in boundary_edges for v in edge}
        graph.add_nodes_from((i, {"boundary": i in boundary_vertices})
                             for i in range(len(candidate.V)))
        graph.add_edges_from(counts)
        return graph

    node_match = nx.algorithms.isomorphism.categorical_node_match(
        "boundary", False)
    accepted = [topology]
    accepted_graphs = [graph_of(topology)]
    frontier = [topology]
    rng = np.random.default_rng(seed)

    def accept(candidate):
        if candidate.F.ndim != 2 or candidate.F.shape[1] != 4:
            return False
        if any(len(set(map(int, face))) != 4 for face in candidate.F):
            return False
        graph = graph_of(candidate)
        for prior in accepted_graphs:
            if (len(graph) == len(prior)
                    and graph.number_of_edges() == prior.number_of_edges()
                    and nx.is_isomorphic(graph, prior, node_match=node_match)):
                return False
        accepted.append(candidate)
        accepted_graphs.append(graph)
        return True

    for _depth in range(1, max_edit_depth + 1):
        next_frontier = []
        for current in frontier:
            operations = [("delete", skey) for skey in list_strips(current)]
            cqm = _to_coarse_quad_mesh(current)
            cqm.collect_polyedges()
            operations.extend(("add", list(polyedge))
                              for _key, polyedge in cqm.polyedges(data=True))
            # A fixed seed varies exploration order reproducibly when the cap
            # is smaller than the available grammar neighbourhood.
            rng.shuffle(operations)
            for operation, argument in operations:
                try:
                    candidate = (delete_strip(current, argument)
                                 if operation == "delete"
                                 else add_strip(current, argument))
                except Exception:
                    # Some grammar moves are undefined at poles or would
                    # collapse a boundary. They are invalid candidates, not a
                    # reason to lose the rest of an overnight batch.
                    continue
                if accept(candidate):
                    next_frontier.append(candidate)
                    if len(accepted) >= max_variants:
                        return accepted
        if not next_frontier:
            break
        frontier = next_frontier
    return accepted
