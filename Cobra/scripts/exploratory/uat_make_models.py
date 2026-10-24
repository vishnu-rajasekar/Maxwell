# Recovered 2026-10-24 from the 2026-10-19 Claude session transcript (scratchpad was cleared).
# EXPLORATORY probe, not a qualified tool or regression. Scratch paths redirected to
# runs/exploratory_2026-10-19/. See HANDOFF.md section 'Recovered session evidence'.
"""Stand-in user models (no project geometry). Each .3dm has layer Model::Mesh."""
import sys, numpy as np, rhino3dm as r
out = sys.argv[1]

def grid(fz, ni=12, nj=9, h=2500.0, rot=0.0):
    t = np.radians(rot)
    I, J = np.meshgrid(np.arange(ni)-(ni-1)/2, np.arange(nj)-(nj-1)/2, indexing="ij")
    x, y = h*I, h*J
    X, Y = np.cos(t)*x-np.sin(t)*y, np.sin(t)*x+np.cos(t)*y
    V = np.c_[X.ravel(), Y.ravel(), fz(X.ravel(), Y.ravel())]
    idx = np.arange(ni*nj).reshape(ni, nj)
    F = np.c_[idx[:-1,:-1].ravel(), idx[1:,:-1].ravel(), idx[1:,1:].ravel(), idx[:-1,1:].ravel()]
    return V, F

def save(name, V, F, unit=r.UnitSystem.Millimeters, layer="Model::Mesh"):
    m = r.File3dm(); m.Settings.ModelUnitSystem = unit
    parent = r.Layer(); parent.Name = "Model"; pi = m.Layers.Add(parent)
    L = r.Layer(); L.Name = "Mesh"; L.ParentLayerId = m.Layers[pi].Id; li = m.Layers.Add(L)
    mesh = r.Mesh()
    for p in V: mesh.Vertices.Add(*map(float, p))
    for f in F: mesh.Faces.AddFace(*map(int, f))
    a = r.ObjectAttributes(); a.LayerIndex = li
    m.Objects.AddMesh(mesh, a); m.Write(f"{out}/{name}.3dm", 7); print(name, len(V), len(F))

transl = lambda x, y: 4e-5*x**2/2 + 2e-5*y**2/2 * 0 + 3000*np.sin(y/12000)   # translational: f(x)+g(y): exactly planar quads
V, F = grid(transl); save("A_planar_translational", V, F)
save("B_planar_reversed", V, F[:, ::-1])
sad = lambda x, y: (x**2 - y**2)/(2*40000)
V, F = grid(sad, rot=30); save("C_warped_saddle_rot30", V, F)
save("D_warped_saddle_metres", V*1e-3, F, unit=r.UnitSystem.Meters)
V, F = grid(transl, h=500.0); save("E_small_panels", V, F)
