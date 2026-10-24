"""Design geometry, from a .3dm file or from geometry already in memory.

Both entry points go through `rhino_io.recover_quads`, so a Hops call and a
file run on the same geometry produce identical inputs to the comparison.
Coordinates stay in MODEL units here; the workflow converts to SI once.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

from ..rhino_io import load_quad_mesh, recover_quads
from ..planarize.surface_geometry import QuadMesh


@dataclass
class DesignGeometry:
    V: np.ndarray                 # (n, 3) model units
    F: np.ndarray                 # (m, 4) quad vertex indices
    boundary: np.ndarray          # boundary vertex indices
    edges: np.ndarray             # (e, 2) quad-grid edges ("main" members)
    diagonals: np.ndarray         # (d, 2) supplied bracing diagonals
    target_V: np.ndarray          # reference surface, model units
    target_T: np.ndarray          # reference surface triangles
    units: str
    source: str
    recovery: dict = field(default_factory=dict)

    def quad_mesh(self, scale: float = 1.0) -> QuadMesh:
        return QuadMesh(V=self.V * scale, F=self.F.copy(), boundary=self.boundary.copy(),
                        feature=np.zeros(0, dtype=np.intp), edges=self.edges.copy())


def reference_triangles(V, faces) -> tuple:
    """Validate a reference surface given as a triangle (or quad) mesh, in
    the same model units as the design, and return (V, triangles). Quads are
    split into two triangles. No NURBS evaluation and no remeshing."""
    V = np.asarray(V, float)
    if V.ndim != 2 or V.shape[1] != 3 or not len(V):
        raise ValueError("reference mesh needs (n, 3) vertices")
    if not np.isfinite(V).all():
        raise ValueError("reference mesh has non-finite vertex coordinates")
    tris = []
    for f in faces:
        f = [int(i) for i in f]
        if len(f) == 3:
            tris.append(f)
        elif len(f) == 4:
            tris += [[f[0], f[1], f[2]], [f[0], f[2], f[3]]]
        else:
            raise ValueError("reference mesh faces must be triangles or quads")
    T = np.asarray(tris, dtype=np.intp).reshape(-1, 3)
    if not len(T):
        raise ValueError("reference mesh has no faces")
    if T.min() < 0 or T.max() >= len(V):
        raise ValueError("reference mesh face indices out of range")
    area = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    if not (area > 0).any():
        raise ValueError("reference mesh has only degenerate faces")
    return V, T


def _from_recovery(rec, source: str, units: Optional[str], reference=None) -> DesignGeometry:
    """`reference`: optional (V, faces) of a separate reference surface in the
    same model units. Without it the design mesh itself is the target, and the
    result records that."""
    if rec.leftover_triangles:
        raise ValueError(
            f"{source}: {rec.leftover_triangles} triangles could not be merged into "
            "quads -- every triangle must pair with a supplied diagonal")
    if reference is not None:
        tV, tT = reference_triangles(*reference)
        ref_info = dict(source="supplied reference mesh", n_vertices=int(len(tV)),
                        n_triangles=int(len(tT)))
    else:
        tV, tT = rec.target_vertices.copy(), rec.target_triangles.copy()
        ref_info = dict(source="design mesh (no separate reference supplied)",
                        n_vertices=int(len(tV)), n_triangles=int(len(tT)))
    return DesignGeometry(
        V=rec.mesh.V.copy(), F=rec.mesh.F.copy(), boundary=rec.mesh.boundary.copy(),
        edges=rec.mesh.edges.copy(), diagonals=rec.diagonal_edges.copy(),
        target_V=tV, target_T=tT,
        units=units or rec.units, source=source,
        recovery=dict(n_vertices=int(rec.mesh.n_vertices()), n_quads=int(rec.mesh.n_faces()),
                      n_native_quads=int(rec.n_native_quads), n_merged_quads=int(rec.n_merged_quads),
                      leftover_triangles=int(rec.leftover_triangles),
                      n_diagonals=int(len(rec.diagonal_edges)),
                      n_lines_off_mesh=int(getattr(rec, "n_lines_off_mesh", 0)),
                      mesh_layer=getattr(rec, "mesh_layer", ""),
                      reference=ref_info))


RELATIVE_MATCH_TOLERANCE = 1e-6


def match_tolerance(V, tolerance: Optional[float]) -> float:
    """Distance (model units) within which a line endpoint counts as a mesh
    vertex. Default: 1e-6 x the model's bounding-box diagonal.

    An absolute default is wrong here: rhino3dm stores mesh vertices in
    single precision while curves are double, so on a 70 m model in mm the
    same point differs by ~0.004 model units and an absolute 1e-6 rejects
    every diagonal. Vertices of a panel grid are metres apart, so a relative
    1e-6 cannot merge distinct vertices."""
    if tolerance is not None:
        return float(tolerance)
    V = np.asarray(V, float)
    diag = float(np.linalg.norm(V.max(axis=0) - V.min(axis=0))) if len(V) else 1.0
    return max(RELATIVE_MATCH_TOLERANCE * diag, 1e-12)


def _read_mesh_on_layer(path, layer: str):
    import rhino3dm as r3
    model = r3.File3dm.Read(str(path))
    paths = {l.Index: l.FullPath for l in model.Layers}
    leaf = {l.Index: l.Name for l in model.Layers}
    meshes = [o.Geometry for o in model.Objects if isinstance(o.Geometry, r3.Mesh)
              and layer in (paths.get(o.Attributes.LayerIndex), leaf.get(o.Attributes.LayerIndex))]
    if len(meshes) != 1:
        raise ValueError(f"{path}: expected exactly one mesh on reference layer {layer!r}, found {len(meshes)}")
    return _rhino3dm_vertices_faces(meshes[0])


def _rhino3dm_vertices_faces(mesh):
    V = np.array([[p.X, p.Y, p.Z] for p in mesh.Vertices], float)
    faces = []
    for i in range(len(mesh.Faces)):
        idx = [int(v) for v in mesh.Faces[i][:4]]
        faces.append(idx[:3] if idx[2] == idx[3] else idx)
    return V, faces


def from_3dm(path, mesh_layer: Optional[str] = None,
             diagonal_layer: str = "Diagonals",
             line_layers: Optional[Sequence[str]] = None,
             tolerance: Optional[float] = None,
             reference_layer: Optional[str] = None) -> DesignGeometry:
    if tolerance is None:
        import rhino3dm as r3
        model = r3.File3dm.Read(str(path))
        meshes = [o for o in model.Objects if isinstance(o.Geometry, r3.Mesh)]
        bbox = [o.Geometry.GetBoundingBox() for o in meshes]
        pts = np.array([[b.Min.X, b.Min.Y, b.Min.Z] for b in bbox] + [[b.Max.X, b.Max.Y, b.Max.Z] for b in bbox])
        tolerance = match_tolerance(pts, None)
    rec = load_quad_mesh(path, diagonal_layers=(diagonal_layer,), mesh_layer=mesh_layer,
                         line_layers=line_layers, tolerance=tolerance)
    reference = _read_mesh_on_layer(path, reference_layer) if reference_layer else None
    return _from_recovery(rec, str(path), None, reference)


def from_arrays(V, faces, diagonal_lines=(), units: str = "mm",
                tolerance: Optional[float] = None, source: str = "in-memory",
                reference=None) -> DesignGeometry:
    """`faces`: index lists, 3 (triangle) or 4 (quad). `diagonal_lines`:
    ((x, y, z), (x, y, z)) endpoint pairs in model units, each lying on a mesh
    edge that splits a quad. Lines that match no mesh vertex within
    `tolerance` are ignored and counted (`n_lines_off_mesh`)."""
    lines = [(tuple(map(float, a)), tuple(map(float, b)), "Diagonals", True)
             for a, b in diagonal_lines]
    V = np.asarray(V, float)
    rec = recover_quads(V, faces, lines, tolerance=match_tolerance(V, tolerance),
                        units=units, source_name=source)
    return _from_recovery(rec, source, units, reference)


def from_rhino3dm_mesh(mesh, diagonal_lines=(), units: str = "mm",
                       tolerance: Optional[float] = None, source: str = "Grasshopper",
                       reference_mesh=None) -> DesignGeometry:
    """Adapter for a rhino3dm.Mesh plus rhino3dm.Line objects (what Hops
    hands a component). `reference_mesh`: optional separate reference
    surface (rhino3dm.Mesh) in the same model units."""
    V, faces = _rhino3dm_vertices_faces(mesh)
    pairs = [((l.From.X, l.From.Y, l.From.Z), (l.To.X, l.To.Y, l.To.Z)) for l in diagonal_lines]
    reference = _rhino3dm_vertices_faces(reference_mesh) if reference_mesh is not None else None
    return from_arrays(V, faces, pairs, units=units, tolerance=tolerance, source=source,
                       reference=reference)
