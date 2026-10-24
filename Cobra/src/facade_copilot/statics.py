"""
Linear-elastic 3D frame analysis, for scoring the STATICS side of the
fabrication/structure trade-off.

Why this exists rather than a COMPAS package
--------------------------------------------
COMPAS's structural packages are form-finding (compas_fd, compas_cem,
compas_dr, compas_tna), not analysis of a given structure under load.
`compas_fea2` is the analysis one, but it is explicitly a bridge to
external FEA software rather than a solver: its mature backend is Abaqus
(commercial), its OpenSees backend is documented as early-development with
limited result extraction, and each analysis means writing model files and
invoking an external process. For a topology search that must score
hundreds of candidates, that is the wrong shape. This module solves in
process with scipy (already a dependency) in milliseconds per candidate.

Why FRAME and not TRUSS
-----------------------
The question this has to answer is "what does removing the bracing
diagonals cost?". Under a pin-jointed truss model that question has a
degenerate answer: an unbraced quad grid is a MECHANISM, its stiffness
matrix is singular, and the model says the roof collapses. Real gridshell
nodes are moment-connected, so the roof does not collapse -- it gets less
stiff, by an amount worth measuring. Beam elements carry that bending, so
they can represent both the braced and the unbraced structure.
`mechanism_check` still reports the truss-model singularity separately,
because "this grid stands up only through node fixity" is itself a
finding an engineer would want stated.

Scope and honesty about it
--------------------------
Linear elastic, small displacement, Euler-Bernoulli (no shear
deformation), prismatic members, rigid joints, static loads. That is
enough to COMPARE topology candidates on stiffness, which is what the
search loop needs. It is not a code-checking tool: no buckling, no
second-order effects, no member capacity checks, no dynamic response.
Absolute deflections from it should be treated as comparative, not as a
verified design value.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

DOF_PER_NODE = 6  # ux uy uz rx ry rz
# Below this pivot ratio the LU factor is treated as singular: double
# precision resolves ~1e-16, and a well-posed frame here sits far above it.
SINGULAR_PIVOT_RATIO = 1e-13
SOLVE_RESIDUAL_LIMIT = 1e-8


@dataclass(frozen=True)
class Section:
    """Prismatic member properties, SI units (N, m).

    Defaults are a circular hollow section of the kind a 2 m gridshell
    module would plausibly use (roughly CHS 139.7 x 8), in steel. They are
    a stand-in for real section data, and every absolute result scales with
    them -- comparisons between topologies under the SAME section are the
    meaningful output.
    """
    E: float = 210e9            # Young's modulus, Pa
    G: float = 81e9             # shear modulus, Pa
    A: float = 3.31e-3          # area, m^2
    Iy: float = 7.29e-6         # second moment of area, m^4
    Iz: float = 7.29e-6
    J: float = 1.46e-5          # torsion constant, m^4
    density: float = 7850.0     # kg/m^3


@dataclass
class FrameResult:
    displacements: np.ndarray       # (n_nodes, 6)
    strain_energy: float            # J -- 0.5 * u.f, the stiffness scalar
    max_displacement: float         # m, translational magnitude
    max_displacement_node: int
    reactions: np.ndarray           # (n_nodes, 6), nonzero at supports only
    axial_forces: np.ndarray        # (n_members,) N, +tension
    total_mass: float               # kg
    n_free_dof: int
    condition_hint: float           # smallest pivot seen; tiny => near-mechanism

    def summary(self) -> str:
        return (f"strain energy {self.strain_energy:.4g} J, "
                f"max deflection {self.max_displacement * 1000:.2f} mm "
                f"at node {self.max_displacement_node}, "
                f"mass {self.total_mass:.0f} kg")


def _element_stiffness(L: float, sec: Section) -> np.ndarray:
    """12x12 local stiffness for a 3D Euler-Bernoulli beam."""
    E, G, A, Iy, Iz, J = sec.E, sec.G, sec.A, sec.Iy, sec.Iz, sec.J
    k = np.zeros((12, 12))
    # axial
    ax = E * A / L
    k[0, 0] = k[6, 6] = ax
    k[0, 6] = k[6, 0] = -ax
    # torsion
    to = G * J / L
    k[3, 3] = k[9, 9] = to
    k[3, 9] = k[9, 3] = -to
    # bending about z (in local x-y plane): dofs uy(1,7), rz(5,11)
    a = 12 * E * Iz / L ** 3
    b = 6 * E * Iz / L ** 2
    c = 4 * E * Iz / L
    d = 2 * E * Iz / L
    idx = [1, 5, 7, 11]
    kb = np.array([[a, b, -a, b],
                   [b, c, -b, d],
                   [-a, -b, a, -b],
                   [b, d, -b, c]])
    for i, ii in enumerate(idx):
        for j, jj in enumerate(idx):
            k[ii, jj] += kb[i, j]
    # bending about y (in local x-z plane): dofs uz(2,8), ry(4,10); signs flip
    a = 12 * E * Iy / L ** 3
    b = 6 * E * Iy / L ** 2
    c = 4 * E * Iy / L
    d = 2 * E * Iy / L
    idx = [2, 4, 8, 10]
    kb = np.array([[a, -b, -a, -b],
                   [-b, c, b, d],
                   [-a, b, a, b],
                   [-b, d, b, c]])
    for i, ii in enumerate(idx):
        for j, jj in enumerate(idx):
            k[ii, jj] += kb[i, j]
    return k


def _transformation(p1: np.ndarray, p2: np.ndarray) -> Tuple[np.ndarray, float]:
    """12x12 rotation from local to global, and the member length."""
    d = p2 - p1
    L = float(np.linalg.norm(d))
    if L < 1e-12:
        raise ValueError("zero-length member")
    x = d / L
    # pick a reference that is not parallel to the member
    up = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(x, up))) > 0.999:
        up = np.array([0.0, 1.0, 0.0])
    z = np.cross(x, up)
    z /= np.linalg.norm(z)
    y = np.cross(z, x)
    R = np.vstack([x, y, z])          # rows are local axes in global coords
    T = np.zeros((12, 12))
    for b in range(4):
        T[3 * b:3 * b + 3, 3 * b:3 * b + 3] = R
    return T, L


class FrameModel:
    """A pin-free (rigid-jointed) 3D frame over a node/member network."""

    def __init__(self, nodes: np.ndarray, members: np.ndarray,
                 section: Section = Section()):
        self.nodes = np.asarray(nodes, dtype=float)
        self.members = np.asarray(members, dtype=np.intp)
        if self.nodes.ndim != 2 or self.nodes.shape[1] != 3:
            raise ValueError("nodes must be (n, 3)")
        if self.members.ndim != 2 or self.members.shape[1] != 2:
            raise ValueError("members must be (m, 2) node indices")
        if len(self.members) and (self.members.min() < 0
                                  or self.members.max() >= len(self.nodes)):
            raise ValueError("member references a node index out of range")
        self.section = section
        self.n = len(self.nodes)
        self._lengths = np.linalg.norm(
            self.nodes[self.members[:, 1]] - self.nodes[self.members[:, 0]], axis=1)

    @property
    def lengths(self) -> np.ndarray:
        return self._lengths

    def total_mass(self) -> float:
        return float(self._lengths.sum() * self.section.A * self.section.density)

    def assemble(self) -> sp.csr_matrix:
        ndof = self.n * DOF_PER_NODE
        rows, cols, data = [], [], []
        for (a, b), L in zip(self.members, self._lengths):
            T, _ = _transformation(self.nodes[a], self.nodes[b])
            k = T.T @ _element_stiffness(L, self.section) @ T
            dofs = np.concatenate([np.arange(a * 6, a * 6 + 6),
                                   np.arange(b * 6, b * 6 + 6)])
            rows.append(np.repeat(dofs, 12))
            cols.append(np.tile(dofs, 12))
            data.append(k.ravel())
        if not rows:
            return sp.csr_matrix((ndof, ndof))
        K = sp.coo_matrix((np.concatenate(data),
                           (np.concatenate(rows), np.concatenate(cols))),
                          shape=(ndof, ndof)).tocsr()
        return K

    def self_weight_load(self, g: float = 9.81) -> np.ndarray:
        """Lumped self weight, half of each member's mass to each end node."""
        f = np.zeros((self.n, DOF_PER_NODE))
        w = self._lengths * self.section.A * self.section.density * g
        np.add.at(f[:, 2], self.members[:, 0], -w / 2.0)
        np.add.at(f[:, 2], self.members[:, 1], -w / 2.0)
        return f

    def area_load(self, pressure: float) -> np.ndarray:
        """A downward area load (Pa) distributed to nodes by tributary member
        length -- a stand-in for cladding plus imposed load, so candidates
        are compared under the same applied load rather than self weight
        alone (self weight would reward simply deleting members)."""
        f = np.zeros((self.n, DOF_PER_NODE))
        share = self._lengths / 2.0
        trib = np.zeros(self.n)
        np.add.at(trib, self.members[:, 0], share)
        np.add.at(trib, self.members[:, 1], share)
        total_trib = trib.sum()
        if total_trib <= 0:
            return f
        # scale so the total applied force equals pressure * plan area
        plan = self._plan_area()
        f[:, 2] = -pressure * plan * (trib / total_trib)
        return f

    def _plan_area(self) -> float:
        xy = self.nodes[:, :2]
        lo, hi = xy.min(axis=0), xy.max(axis=0)
        return float((hi[0] - lo[0]) * (hi[1] - lo[1]))

    def solve(self, supports: np.ndarray, load: np.ndarray,
              fix_rotations: bool = True,
              restrained: Optional[np.ndarray] = None) -> FrameResult:
        """Solve K u = f with `supports` (node indices) restrained.

        `fix_rotations=True` makes supports fully fixed; False makes them
        pinned (translations only), the usual gridshell-perimeter
        idealisation. `restrained`, an (n_supports, 6) boolean mask,
        overrides both and sets each support's degrees of freedom
        individually.

        Real support conditions are per-degree-of-freedom, and the coarse
        version is not merely inconvenient -- it can leave a genuine
        mechanism. A run of collinear pinned members has no restraint
        against twisting about its own axis, so K is singular even though
        every translation is held. In a real grid other members framing
        into each node supply that restraint; an isolated line of them does
        not.
        """
        supports = np.asarray(supports, dtype=np.intp).ravel()
        load = np.asarray(load, dtype=float)
        if load.shape != (self.n, DOF_PER_NODE):
            raise ValueError(f"load must be ({self.n}, {DOF_PER_NODE})")

        K = self.assemble()
        ndof = self.n * DOF_PER_NODE
        fixed = np.zeros(ndof, dtype=bool)
        if restrained is not None:
            restrained = np.asarray(restrained, dtype=bool)
            if restrained.shape != (len(supports), DOF_PER_NODE):
                raise ValueError(
                    f"restrained must be ({len(supports)}, {DOF_PER_NODE})")
            for s, mask in zip(supports, restrained):
                fixed[s * 6:s * 6 + 6] = mask
        else:
            for s in supports:
                fixed[s * 6:s * 6 + (6 if fix_rotations else 3)] = True
        free = ~fixed
        if not free.any():
            raise ValueError("every degree of freedom is restrained")

        Kff = K[free][:, free].tocsc()
        f = load.ravel()[free]
        # A singular frame (a mechanism under these supports) does NOT reliably
        # produce non-finite output: spsolve returned finite garbage for a
        # frame pinned at one node (max deflection 1.6e16 mm, no warning).
        # So singularity is tested directly -- LU pivot ratio, then the
        # residual of the returned solution -- rather than inferred from
        # non-finite values alone.
        try:
            lu = spla.splu(Kff)
        except RuntimeError as exc:
            raise RuntimeError(
                "frame solve failed: the stiffness matrix is exactly singular -- "
                "the frame is a mechanism under this support condition") from exc
        pivots = np.abs(lu.U.diagonal())
        if pivots.size and pivots.min() <= SINGULAR_PIVOT_RATIO * pivots.max():
            raise RuntimeError(
                f"frame solve failed: stiffness matrix is numerically singular "
                f"(pivot ratio {pivots.min() / pivots.max():.1e}) -- the frame is a "
                "mechanism under this support condition")
        u_free = lu.solve(f)
        if not np.isfinite(u_free).all():
            raise RuntimeError(
                "frame solve produced non-finite displacements: the structure "
                "is singular (a mechanism) under this support condition.")
        f_norm = float(np.linalg.norm(f))
        if f_norm > 0:
            rel_residual = float(np.linalg.norm(Kff @ u_free - f)) / f_norm
            if rel_residual > SOLVE_RESIDUAL_LIMIT:
                raise RuntimeError(
                    f"frame solve failed: relative residual {rel_residual:.1e} -- the "
                    "stiffness system is singular or too ill-conditioned to trust")

        u = np.zeros(ndof)
        u[free] = u_free
        U = u.reshape(self.n, DOF_PER_NODE)

        reactions = (K @ u).reshape(self.n, DOF_PER_NODE) - load
        reactions[~fixed.reshape(self.n, DOF_PER_NODE)] = 0.0

        trans = np.linalg.norm(U[:, :3], axis=1)
        strain_energy = 0.5 * float(u @ (K @ u))

        axial = np.zeros(len(self.members))
        for i, ((a, b), L) in enumerate(zip(self.members, self._lengths)):
            T, _ = _transformation(self.nodes[a], self.nodes[b])
            ue = np.concatenate([U[a], U[b]])
            local = T @ ue
            axial[i] = self.section.E * self.section.A / L * (local[6] - local[0])

        diag = Kff.diagonal()
        return FrameResult(
            displacements=U,
            strain_energy=strain_energy,
            max_displacement=float(trans.max()),
            max_displacement_node=int(np.argmax(trans)),
            reactions=reactions,
            axial_forces=axial,
            total_mass=self.total_mass(),
            n_free_dof=int(free.sum()),
            condition_hint=float(diag.min()) if diag.size else 0.0,
        )


def mechanism_check(nodes: np.ndarray, members: np.ndarray,
                    supports: np.ndarray) -> dict:
    """Would this network stand as a PIN-JOINTED truss?

    Maxwell's rule as a necessary (not sufficient) count, plus the rank of
    the truss equilibrium matrix, which is the real test. Reported
    separately from the frame solve because "stable only through joint
    fixity" is a meaningful engineering statement about a gridshell, not an
    error -- and it is exactly what removing bracing diagonals provokes.
    """
    nodes = np.asarray(nodes, dtype=float)
    members = np.asarray(members, dtype=np.intp)
    supports = np.asarray(supports, dtype=np.intp).ravel()
    n, m = len(nodes), len(members)
    free_nodes = np.setdiff1d(np.arange(n), supports)
    ndof = 3 * len(free_nodes)
    pos = {int(v): i for i, v in enumerate(free_nodes)}

    rows, cols, data = [], [], []
    for e, (a, b) in enumerate(members):
        d = nodes[b] - nodes[a]
        L = np.linalg.norm(d)
        if L < 1e-12:
            continue
        u = d / L
        for node, sign in ((int(a), 1.0), (int(b), -1.0)):
            if node in pos:
                base = 3 * pos[node]
                for k in range(3):
                    rows.append(base + k)
                    cols.append(e)
                    data.append(sign * u[k])
    A = sp.coo_matrix((data, (rows, cols)), shape=(ndof, max(m, 1))).tocsc()
    rank = int(np.linalg.matrix_rank(A.toarray())) if ndof and m else 0
    return {
        "n_free_dof": ndof,
        "n_members": m,
        "rank": rank,
        "maxwell_count": m - ndof,
        "n_mechanisms": ndof - rank,
        "is_truss_stable": bool(rank == ndof),
    }
