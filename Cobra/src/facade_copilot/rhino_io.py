"""
Reading real design geometry out of a Rhino .3dm file.

Frontend-agnostic in the sense that matters (see ARCHITECTURE.md): this
module converts Rhino data into the plain `QuadMesh` / numpy arrays the
pipeline already speaks, and nothing downstream learns that Rhino exists.
`rhino3dm` is imported lazily so the dependency is only required when a
.3dm is actually read.

Quad recovery
-------------
A gridshell is often delivered as a TRIANGULATED mesh plus a layer naming
which edges are bracing diagonals, because the underlying quad panels are
not planar enough to build flat. The quad design intent is still fully
recoverable: each diagonal splits exactly one quad, so merging the two
triangles adjacent to every diagonal edge reconstructs the quad grid.

That is what `load_quad_mesh` does, and it is checked rather than assumed
-- `QuadRecovery.leftover_triangles` reports any triangle not consumed, so
a file that does not follow this convention is visible instead of silently
producing a partial mesh.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .planarize.surface_geometry import QuadMesh


def _require_rhino3dm():
    try:
        import rhino3dm  # noqa: F401
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise ImportError(
            "Reading .3dm files requires rhino3dm. Install it with "
            "`pip install rhino3dm` into the project environment."
        ) from exc
    return rhino3dm


@dataclass
class QuadRecovery:
    """A quad mesh recovered from a Rhino file, with the evidence needed to
    judge whether the recovery actually worked."""

    mesh: QuadMesh
    target_vertices: np.ndarray          # (n, 3) vertices of the original mesh
    target_triangles: np.ndarray         # (t, 3) EVERY face of the original mesh,
                                          # triangulated -- native quads included,
                                          # so the projection target covers the
                                          # whole design surface and not just the
                                          # part that arrived triangulated
    n_native_quads: int = 0              # quads already present as quads
    n_merged_quads: int = 0              # quads rebuilt from triangle pairs
    leftover_triangles: int = 0          # triangles no diagonal could pair
    edge_roles: Dict[Tuple[int, int], str] = field(default_factory=dict)
    # the diagonal edges that were merged into quads, as (a, b) vertex pairs:
    # the bracing members of the as-designed structure
    diagonal_edges: np.ndarray = field(default_factory=lambda: np.zeros((0, 2), dtype=np.intp))
    units: str = ""
    n_lines_off_mesh: int = 0            # line endpoints that matched no mesh
                                          # vertex within tolerance -- nonzero
                                          # means the file holds geometry
                                          # besides the mesh being read
    mesh_layer: str = ""                 # full path of the layer read from

    @property
    def fully_recovered(self) -> bool:
        return self.leftover_triangles == 0

    def summary(self) -> str:
        extra = (f", {self.n_lines_off_mesh} lines off-mesh (other geometry "
                 f"in the file)" if self.n_lines_off_mesh else "")
        layer = f", layer={self.mesh_layer!r}" if self.mesh_layer else ""
        return (f"{self.mesh.n_vertices()} vertices, {self.mesh.n_faces()} quads "
                f"({self.n_native_quads} native + {self.n_merged_quads} merged), "
                f"{self.leftover_triangles} leftover triangles, "
                f"units={self.units}{layer}{extra}")


def _mesh_faces(rh_mesh) -> Tuple[List[List[int]], List[List[int]]]:
    """Split a Rhino mesh's faces into (quads, triangles) of vertex indices."""
    quads, tris = [], []
    for i in range(len(rh_mesh.Faces)):
        face = rh_mesh.Faces[i]
        idx = [int(v) for v in face[:4]]
        if idx[2] == idx[3]:
            tris.append(idx[:3])
        else:
            quads.append(idx)
    return quads, tris


def _unique_edges(faces: Sequence[Sequence[int]]) -> np.ndarray:
    edges = set()
    for f in faces:
        k = len(f)
        for i in range(k):
            a, b = int(f[i]), int(f[(i + 1) % k])
            edges.add((a, b) if a < b else (b, a))
    return np.array(sorted(edges), dtype=np.intp)


def boundary_vertices(F: np.ndarray) -> np.ndarray:
    """Vertices on the mesh boundary: endpoints of edges used by one face."""
    count = collections.Counter()
    for f in F:
        k = len(f)
        for i in range(k):
            a, b = int(f[i]), int(f[(i + 1) % k])
            count[(a, b) if a < b else (b, a)] += 1
    bnd = {v for e, c in count.items() if c == 1 for v in e}
    return np.array(sorted(bnd), dtype=np.intp)


def boundary_loop_edges(F: np.ndarray) -> np.ndarray:
    """The (e, 2) boundary edges themselves, for projecting onto the outline."""
    count = collections.Counter()
    for f in F:
        k = len(f)
        for i in range(k):
            a, b = int(f[i]), int(f[(i + 1) % k])
            count[(a, b) if a < b else (b, a)] += 1
    return np.array([e for e, c in count.items() if c == 1], dtype=np.intp)


def load_quad_mesh(path, diagonal_layers: Sequence[str] = ("Diagonals",),
                   mesh_index: int = 0, mesh_layer: Optional[str] = None,
                   line_layers: Optional[Sequence[str]] = None,
                   tolerance: float = 1e-6) -> QuadRecovery:
    """Load a .3dm and recover its quad design intent.

    `diagonal_layers` names the layer(s) whose line curves mark bracing
    diagonals. Each such line is matched to a mesh edge, and the two
    triangles sharing that edge are merged back into the quad they came
    from. A file whose mesh is already quad-dominant works too -- native
    quads are kept as-is and the merge simply finds nothing to do.

    Layer names match either a leaf name ("Diagonals") or a full path
    ("EOC::vr::Arch mesh::Diagonals"). Prefer full paths when the file may
    contain more than one layer with the same leaf name -- importing a
    result back into the source model is the usual way that happens, and
    a leaf-name match would then silently mix the two.

    `tolerance` (model units) is how close a line endpoint must be to a
    mesh vertex to count as that vertex. It exists because a nearest-point
    query always returns SOMETHING: without a distance limit, lines
    belonging to different geometry in the same file snap onto whichever
    mesh vertex happens to be closest and corrupt the edge roles. Lines
    that match nothing are counted in `n_lines_off_mesh` instead.

    `mesh_layer` selects which mesh to read when the file holds several;
    without it the `mesh_index`-th mesh is used.
    """
    rh = _require_rhino3dm()
    path = Path(path)
    model = rh.File3dm.Read(str(path))
    if model is None:
        raise ValueError(f"could not read {path}")

    layer_path = {l.Index: l.FullPath for l in model.Layers}
    layer_leaf = {l.Index: l.Name for l in model.Layers}

    def _layer_matches(index, wanted):
        return (layer_path.get(index, "") in wanted
                or layer_leaf.get(index, "") in wanted)

    mesh_objs = [o for o in model.Objects if isinstance(o.Geometry, rh.Mesh)]
    if not mesh_objs:
        raise ValueError(f"{path.name} contains no mesh geometry")
    if mesh_layer is not None:
        wanted = {mesh_layer}
        mesh_objs = [o for o in mesh_objs
                     if _layer_matches(o.Attributes.LayerIndex, wanted)]
        if not mesh_objs:
            raise ValueError(
                f"{path.name}: no mesh on layer {mesh_layer!r}. Available: "
                + ", ".join(sorted({layer_path.get(o.Attributes.LayerIndex, '?')
                                    for o in model.Objects
                                    if isinstance(o.Geometry, rh.Mesh)})))
    chosen = mesh_objs[mesh_index]
    rh_mesh = chosen.Geometry
    chosen_layer = layer_path.get(chosen.Attributes.LayerIndex, "")

    V = np.array([[p.X, p.Y, p.Z] for p in rh_mesh.Vertices], dtype=float)
    faces = _mesh_face_lists(rh_mesh)

    diag_set = set(diagonal_layers)
    line_set = set(line_layers) if line_layers is not None else None
    lines = []
    for obj in model.Objects:
        geom = obj.Geometry
        if not isinstance(geom, rh.LineCurve):
            continue
        li = obj.Attributes.LayerIndex
        if line_set is not None and not _layer_matches(li, line_set):
            continue
        a, b = geom.PointAtStart, geom.PointAtEnd
        lines.append(((a.X, a.Y, a.Z), (b.X, b.Y, b.Z),
                      layer_leaf.get(li, ""), _layer_matches(li, diag_set)))
    return recover_quads(
        V, faces, lines, tolerance=tolerance,
        units=str(model.Settings.ModelUnitSystem).split(".")[-1],
        mesh_layer=chosen_layer, source_name=path.name,
        diagonal_layers=tuple(diagonal_layers))


def _mesh_face_lists(rh_mesh) -> List[List[int]]:
    """Faces of a rhino3dm mesh as index lists: 3 for a triangle, 4 for a quad."""
    out = []
    for i in range(len(rh_mesh.Faces)):
        idx = [int(v) for v in rh_mesh.Faces[i][:4]]
        out.append(idx[:3] if idx[2] == idx[3] else idx)
    return out


def recover_quads(V: np.ndarray, faces: Sequence[Sequence[int]], lines=(),
                  tolerance: float = 1e-6, units: str = "",
                  mesh_layer: str = "", source_name: str = "in-memory",
                  diagonal_layers: Sequence[str] = ("Diagonals",)) -> QuadRecovery:
    """Recover the quad design intent from geometry already in memory.

    The file loader and in-memory frontends (Hops) share this function, so
    both paths give identical results for identical geometry.

    `V` is (n, 3); `faces` holds index lists, 3 for a triangle and 4 for a
    quad. `lines` holds (start_xyz, end_xyz, role_name, is_diagonal) tuples.
    A diagonal line splits exactly one quad; the two triangles sharing it are
    merged back into that quad.
    """
    V = np.asarray(V, dtype=float)
    native_quads = [list(map(int, f)) for f in faces if len(f) == 4]
    tris = [list(map(int, f)) for f in faces if len(f) == 3]

    # Which mesh edges are diagonals? Line curves coincide with mesh edges,
    # so match their endpoints back to vertices rather than trusting order.
    edge_roles: Dict[Tuple[int, int], str] = {}
    diagonals: List[Tuple[int, int]] = []
    n_off_mesh = 0
    if len(V) and len(lines):
        from scipy.spatial import cKDTree
        tree = cKDTree(V)
        for a, b, name, is_diag in lines:
            da, ia = tree.query(a)
            db, ib = tree.query(b)
            # a nearest-point query always returns something; without this
            # bound, lines from other geometry in the file snap onto the
            # mesh and silently overwrite real edge roles
            if da > tolerance or db > tolerance:
                n_off_mesh += 1
                continue
            ia, ib = int(ia), int(ib)
            if ia == ib:
                continue
            key = (ia, ib) if ia < ib else (ib, ia)
            prior = edge_roles.get(key)
            if prior is not None and prior != name:
                # two layers claim the same edge: keep the diagonal role,
                # since that is the one the quad merge depends on
                if not is_diag:
                    continue
            edge_roles[key] = name
            if is_diag and key not in diagonals:
                diagonals.append(key)

    # Merge each diagonal's two adjacent triangles back into a quad.
    edge_to_tri: Dict[Tuple[int, int], List[int]] = collections.defaultdict(list)
    for ti, t in enumerate(tris):
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            edge_to_tri[(a, b) if a < b else (b, a)].append(ti)

    merged: List[List[int]] = []
    consumed: set = set()
    for key in diagonals:
        adj = edge_to_tri.get(key, [])
        if len(adj) != 2 or adj[0] in consumed or adj[1] in consumed:
            continue
        t1, t2 = tris[adj[0]], tris[adj[1]]
        a, b = key
        opp1 = [v for v in t1 if v not in key]
        opp2 = [v for v in t2 if v not in key]
        if len(opp1) != 1 or len(opp2) != 1:
            continue
        # a -> opp1 -> b -> opp2 traverses the quad, with (a, b) the diagonal
        merged.append([a, opp1[0], b, opp2[0]])
        consumed.update(adj)

    quads = native_quads + merged
    if not quads:
        raise ValueError(
            f"{source_name}: no quads found. It has {len(tris)} triangles and "
            f"{len(diagonals)} diagonal edges on layers {tuple(diagonal_layers)} "
            "-- check the layer name.")
    F = np.array(quads, dtype=np.intp)

    mesh = QuadMesh(
        V=V.copy(),
        F=F,
        boundary=boundary_vertices(F),
        feature=np.array([], dtype=np.intp),
        edges=_unique_edges(F),
    )
    # The projection target is the ORIGINAL mesh in full: its triangles plus
    # its native quads split into triangles. Using only `tris` would leave
    # the native-quad region uncovered, and vertices there would project to
    # some far-away triangle instead of onto the surface they sit on.
    target_tris = [list(t) for t in tris]
    for q in native_quads:
        target_tris.append([q[0], q[1], q[2]])
        target_tris.append([q[0], q[2], q[3]])

    return QuadRecovery(
        mesh=mesh,
        target_vertices=V.copy(),
        target_triangles=(np.array(target_tris, dtype=np.intp) if target_tris
                          else np.zeros((0, 3), dtype=np.intp)),
        n_native_quads=len(native_quads),
        n_merged_quads=len(merged),
        leftover_triangles=len(tris) - len(consumed),
        edge_roles=edge_roles,
        units=units,
        n_lines_off_mesh=n_off_mesh,
        mesh_layer=mesh_layer,
        diagonal_edges=(np.array([(q[0], q[2]) for q in merged], dtype=np.intp)
                        if merged else np.zeros((0, 2), dtype=np.intp)),
    )


def triangulate_quads(F: np.ndarray) -> np.ndarray:
    """Split quads into triangles, for use as a projection target."""
    if not len(F):
        return np.zeros((0, 3), dtype=np.intp)
    return np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]).astype(np.intp)
