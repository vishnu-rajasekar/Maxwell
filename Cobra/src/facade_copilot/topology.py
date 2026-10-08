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


class StripOpeningError(ValueError):
    """The strip cannot be opened without folding a face or leaving one
    near-degenerate. Callers that enumerate candidates (curvature_grammar,
    enumerate_topology_variants) already skip on exceptions."""


# Minimum edge of any face touching the opened strip, as a fraction of the
# shortest input edge at the strip vertex it belongs to. Below this the strip
# is a sliver that densification would inherit.
MIN_OPENING_EDGE_FRACTION = 0.05


def add_strip(topology: CoarseQuadTopology, polyedge: List[int]) -> CoarseQuadTopology:
    """Insert a new strip parallel to `polyedge` (a path of vertex keys in
    `topology`, e.g. one side of a quad face). Mutates a fresh compas_quad
    mesh built from `topology` and returns the resulting new topology.
    """
    _require_compas_quad()
    from compas_quad.grammar.addition import add_strip as _add_strip
    cqm = _to_coarse_quad_mesh(topology)
    path = list(polyedge)
    if len(path) < 2:
        raise ValueError("strip polyedge needs at least two vertices")
    original = np.asarray(topology.V, dtype=float)
    lengths = np.linalg.norm(original[topology.F[:, [1, 2, 3, 0]]]
                             - original[topology.F], axis=2)
    opening = .35 * float(np.median(lengths[lengths > 1e-12]))
    # The grammar operation creates the strip at zero width by duplicating
    # its path. Open those pairs in the local surface tangent plane before
    # densification, which is the geometric post-process the raw rule omits.
    _new_strip, old_to_new = _add_strip(cqm, list(path))
    vertex_normals = np.zeros_like(original)
    for face in topology.F:
        points = original[face]
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        normal += np.cross(points[2] - points[0], points[3] - points[0])
        for vertex in face:
            vertex_normals[int(vertex)] += normal
    vertex_normals /= np.maximum(
        np.linalg.norm(vertex_normals, axis=1), 1e-15)[:, None]
    # A closed polyedge repeats its first vertex at the end. Process each loop
    # vertex exactly once with CYCLIC neighbours; treating the loop as an open
    # path visited the repeated vertex twice with different end tangents, so
    # the second visit overwrote the first and the result depended on which
    # vertex the loop started from.
    closed = len(path) > 2 and path[0] == path[-1]
    loop = path[:-1] if closed else path
    n_loop = len(loop)
    # Which duplicate lies on which side is decided by the faces each one is
    # attached to, not assumed from the grammar's (left, right) labels: the
    # vendored rule assigns them via sort_faces and gives no orientation
    # guarantee, and assuming one inverted a face on closed loops.
    lefts = {old_to_new[k][0] for k in loop if k in old_to_new}
    rights = {old_to_new[k][1] for k in loop if k in old_to_new}
    strip_faces = {fkey for fkey in cqm.faces()
                   if set(cqm.face_vertices(fkey)) & lefts and set(cqm.face_vertices(fkey)) & rights}

    # The vendored rule closes a closed loop with [v1, u1, u2, v2], the reverse
    # cycle of every other strip face [u1, v1, v2, u2], so one face comes back
    # wound backwards (4 directed half-edges then appear twice). Re-propagate
    # a consistent winding from a face the strip never touched, which keeps
    # the input topology's orientation. Done before positioning so the
    # orientation checks below test geometry, not winding.
    untouched = [fkey for fkey in cqm.faces() if fkey not in strip_faces]
    if untouched:
        cqm.unify_cycles(root=untouched[0])

    duplicate_of = {}
    for old_key in loop:
        if old_key in old_to_new:
            for key in old_to_new[old_key]:
                duplicate_of[key] = old_key

    def original_key(key):
        return duplicate_of.get(key, key)

    def side_points(key):
        """Vertices of the non-strip faces a duplicate is attached to,
        excluding duplicates (still at the original position)."""
        pts = []
        for fkey in cqm.vertex_faces(key):
            if fkey in strip_faces:
                continue
            for u in cqm.face_vertices(fkey):
                if u not in duplicate_of:
                    pts.append(original[original_key(u)])
        return np.array(pts) if pts else np.zeros((0, 3))

    directions, halves = {}, {}
    for position, old_key in enumerate(loop):
        if old_key not in old_to_new:
            continue
        if closed:
            previous = loop[(position - 1) % n_loop]
            following = loop[(position + 1) % n_loop]
        else:
            previous = loop[max(0, position - 1)]
            following = loop[min(n_loop - 1, position + 1)]
        tangent = original[following] - original[previous]
        tangent /= max(np.linalg.norm(tangent), 1e-15)
        across = np.cross(vertex_normals[old_key], tangent)
        across /= max(np.linalg.norm(across), 1e-15)
        left, right = old_to_new[old_key]
        # move each duplicate towards the side its own faces lie on
        here = original[old_key]
        pl, pr = side_points(left), side_points(right)
        s_left = float(((pl - here) @ across).mean()) if len(pl) else 0.0
        s_right = float(((pr - here) @ across).mean()) if len(pr) else 0.0
        sign_left = -1.0 if s_left <= s_right else 1.0
        for key, sign, pts in ((left, sign_left, pl), (right, -sign_left, pr)):
            direction = sign * across
            # Local clearance: a single global width (0.35 x median edge) can
            # exceed the distance to the next vertex across the strip where
            # cells are locally small, pushing the duplicate past it and
            # folding the faces in between. Cap by the nearest vertex on
            # this duplicate's own side, measured across the strip.
            reach = (pts - here) @ direction if len(pts) else np.zeros(0)
            reach = reach[reach > 1e-12]
            half = .5 * opening
            if reach.size:
                half = min(half, .35 * float(reach.min()))
            directions[key] = direction
            halves[key] = half

    reference = {}
    for fkey in cqm.faces():
        ns = [vertex_normals[original_key(u)] for u in cqm.face_vertices(fkey)]
        reference[fkey] = np.sum(ns, axis=0)

    def place():
        for key, direction in directions.items():
            xyz = original[duplicate_of[key]] + halves[key] * direction
            cqm.vertex[key]["x"], cqm.vertex[key]["y"], cqm.vertex[key]["z"] = xyz

    def corner_turns(p, normal):
        """Signed turn at every corner, projected on the face's reference
        normal. All positive = convex and consistently oriented."""
        n = len(p)
        return np.array([float(np.cross(p[k] - p[k - 1], p[(k + 1) % n] - p[k]) @ normal)
                         for k in range(n)])

    def bad_faces():
        """Faces touching a moved vertex that are inverted, degenerate, or
        locally folded. Checked on every face, so the guarantee does not rest
        on the clearance heuristic above.

        The total Newell normal alone is not enough: a quad can keep a
        positive overall orientation and area while one corner folds inward
        (Codex reproduced corner turn -8.5e-6 with every Newell z positive).
        So every corner's turn is checked too. A corner that was already
        non-convex in the INPUT is exempt: zero width reproduces the input,
        so penalising it could never be satisfied by backtracking."""
        bad = []
        moved = set(directions)
        for fkey in cqm.faces():
            vs = cqm.face_vertices(fkey)
            if not moved.intersection(vs):
                continue
            p = np.array([cqm.vertex_coordinates(u) for u in vs])
            newell = sum(np.cross(p[k], p[(k + 1) % len(p)]) for k in range(len(p)))
            scale = max(np.linalg.norm(p - p.mean(axis=0), axis=1).max(), 1e-15)
            area = .5 * np.linalg.norm(newell)
            ref = reference[fkey] / max(np.linalg.norm(reference[fkey]), 1e-15)
            if float(newell @ ref) <= 0 or area <= 1e-12 * scale * scale:
                bad.append(fkey)
                continue
            turns = corner_turns(p, ref)
            folded = turns <= 1e-12 * scale * scale
            if folded.any() and fkey not in strip_faces:
                p0 = np.array([original[original_key(u)] for u in vs])
                input_turns = corner_turns(p0, ref)
                folded &= input_turns > 1e-12 * scale * scale
            if folded.any():
                bad.append(fkey)
        return bad

    # Backtrack: halve the opening at the offending vertices until every face
    # is consistently oriented and nondegenerate. Zero width is the valid
    # unopened limit (the input orientation), so halving terminates.
    place()
    for _ in range(60):
        bad = bad_faces()
        if not bad:
            break
        for fkey in bad:
            for u in cqm.face_vertices(fkey):
                if u in halves:
                    halves[u] *= .5
        place()
    else:
        raise StripOpeningError("strip opening could not be made valid by backtracking")

    # Backtracking resolves folds by narrowing the strip, which can succeed
    # only by collapsing it to a sliver (Codex's L-path case: min edge 6e-6
    # against an input minimum of 2.2e-3). Reject that rather than return
    # near-degenerate geometry.
    local_scale = {}
    for old_key in loop:
        incident = [np.linalg.norm(original[old_key] - original[o])
                    for face in topology.F for k, v in enumerate(face) if int(v) == old_key
                    for o in (int(face[k - 1]), int(face[(k + 1) % len(face)]))]
        local_scale[old_key] = min(incident) if incident else 0.0
    moved = set(directions)
    for fkey in cqm.faces():
        vs = cqm.face_vertices(fkey)
        if not moved.intersection(vs):
            continue
        scales = [local_scale[duplicate_of[u]] for u in vs if u in duplicate_of]
        floor = MIN_OPENING_EDGE_FRACTION * min(scales)
        pts = np.array([cqm.vertex_coordinates(u) for u in vs])
        if np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1).min() < floor:
            raise StripOpeningError(
                "strip can only be opened as a near-degenerate sliver here: a face "
                f"edge falls below {MIN_OPENING_EDGE_FRACTION:g} x the local input edge")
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
