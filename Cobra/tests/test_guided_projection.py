import numpy as np

from facade_copilot.planarize.guided_projection import GPConfig, GuidedProjection
from facade_copilot.planarize.surface_geometry import QuadMesh


def _saddle_mesh(n=3):
    uv = np.linspace(-1.0, 1.0, n)
    V = np.array([[u, v, 0.25 * u * v] for v in uv for u in uv], dtype=float)
    F = []
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            F.append([a, a + 1, a + n + 1, a + n])
    edges = sorted({tuple(sorted((f[k], f[(k + 1) % 4])))
                    for f in F for k in range(4)})
    boundary = np.array(sorted({v for e in edges for v in e
                                if sum(v in f for f in F) == 1}), dtype=int)
    return QuadMesh(V, np.asarray(F, dtype=int), boundary, np.zeros(len(V), bool),
                    np.asarray(edges, dtype=int))


def test_edge_variables_keep_dimensions_and_reduce_planarity():
    mesh = _saddle_mesh()
    cfg = GPConfig(max_iters=8, w_proximity=0.0, eps_fair=0.1,
                   w_edge_length=1.0, w_edge_target=2.0)
    solver = GuidedProjection(mesh, config=cfg)
    result = solver.solve()

    assert result.shape == mesh.V.shape
    assert np.isfinite(result).all()
    assert len(solver.history) == cfg.max_iters
    assert solver.history[-1].mean_planarity < solver.history[0].mean_planarity

    lengths0 = np.linalg.norm(mesh.V[mesh.edges[:, 0]] - mesh.V[mesh.edges[:, 1]], axis=1)
    lengths1 = np.linalg.norm(result[mesh.edges[:, 0]] - result[mesh.edges[:, 1]], axis=1)
    assert np.min(lengths1) > 0.25 * np.min(lengths0)

