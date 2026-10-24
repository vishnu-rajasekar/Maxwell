# Explore acceptance contract

**Status:** written before the generation experiments, on 2026-10-09
(first-deployment step 2 in [ROADMAP.md](ROADMAP.md)). It awaits manual
Codex review.

**It contains no approved project requirements.** Every numeric shape,
deviation or structural limit below is a **demonstration value, labelled
`assumed`**. The open decisions are listed in §7.

This contract governs **accepted Explore outputs**. It does not promise
that a solution exists for every input. Rejected candidates are kept for
diagnosis, and a search that finds nothing reports *"No accepted
alternative was found within this bounded search."*

Code:
- `src/facade_copilot/planarity.py` (the metric, the tolerance, the
  finisher);
- `src/facade_copilot/workflow/contract.py` (the gates and
  `demo_contract()`).

Tests: `tests/test_planarity.py`.

## 1. The independent planarity metric

For each quad panel with corners p₀…p₃, in **float64**:

| Symbol | Definition |
|---|---|
| c | mean of the four corners; the centred coordinates are q_k = p_k − c |
| n | right singular vector of [q₀…q₃] with the smallest singular value: the orthogonal least-squares best-fit plane |
| **d_abs** | max_k \|n·q_k\|: the **absolute residual**, in model length units |
| **L** | max(\|p₂−p₀\|, \|p₃−p₁\|): the **local scale**, the panel's longer diagonal |
| **d_norm** | d_abs / L: the **normalized residual** (dimensionless) |

**Independence.** The metric shares no code or variables with any solver.
It never uses a solver's normals or auxiliary lengths. It is evaluated on
the geometry actually exported, after reload (§3).

**Reporting.** Every panel reports both d_abs and d_norm. Every panel must
pass; an average or percentile is not enough.

## 2. Tolerance: d_norm ≤ 1×10⁻¹⁰ for every panel

This is a numerical-precision gate, not a fabrication tolerance. It is
never expressed in mm.

**The metric's own noise floor**, measured by `tests/test_planarity.py` on
exactly planar float64 fixtures:
- About ε·\|x\|max / L, where ε = 2.2×10⁻¹⁶ and \|x\|max / L is the
  **coordinate ratio** (the largest coordinate magnitude over the panel
  scale).
- It is independent of uniform scale: 1, 1,250 and 10⁵ model units per
  panel give the same floor.

| Coordinate ratio | Measured d_norm max |
|---|---|
| ≤ 1 | 7×10⁻¹⁶ |
| 10² | 6×10⁻¹⁵ |
| 10⁴ | 5×10⁻¹³ |

**Why 10⁻¹⁰:**
- **Floor.** The tolerance is valid only while the coordinate ratio is at
  most **10⁵**; that guard is itself a gate. At that ratio the floor is
  about 10⁻¹¹, so the tolerance sits at least 10× above it.
- **Model coordinates.** The reference gridshell's coordinate ratio is
  about 20, which gives a floor of about 5×10⁻¹⁵. A model placed far from
  the origin (site coordinates) must be recentred before acceptance is
  claimed.
- **Achievable by a solver.** The exact-planarity finisher reaches
  3×10⁻¹³ to 9×10⁻¹⁵ on the planar positive control (`test_finisher_*`),
  more than 100× inside the tolerance. Floating-point ε alone (2×10⁻¹⁶) is
  not achievable once coordinates are offset, which is why it is not the
  specification.
- **Detects lossy storage.** Single-precision storage gives about 7×10⁻⁷
  at the gridshell's coordinates, so it fails the gate by more than three
  orders of magnitude, and a test pins this.
- **Physical meaning.** For a 3.5 m panel, 10⁻¹⁰ is 0.35 nm: geometry that
  is planar for any downstream purpose. Fabrication flatness (mm) is a
  separate gate.

## 3. Representation: what carries the precision

| Representation | Planarity record? | Verified by |
|---|---|---|
| float64 arrays in memory | yes | the metric |
| JSON numbers (Python `repr`) | yes, exact round trip | `test_json_and_obj_text_round_trip_is_exact` |
| OBJ, written with shortest-exact `repr` (was `%.9g`, about 10⁻⁴ mm loss) | yes, exact round trip | the same test |
| Rhino `PolylineCurve` per panel outline (.3dm, double-precision points) | **yes**, exact round trip through write and read | `test_rhino_polyline_outline_round_trip_is_exact` |
| rhino3dm `Mesh` | **no: display only.** Its vertex accessor returns `Point3f`, even with `UseDoublePrecisionVertices` | `test_rhino3dm_mesh_vertices_are_single_precision` |
| RhinoCommon `Mesh` inside Rhino, with `UseDoublePrecisionVertices` | **yes**: bake, save, reopen gave 0.0 coordinate error | `rhino/verify_in_rhino.py` → `runs/rhino_verify/verify_report.json` (Rhino 8.15) |

**Policy.**
- Accepted panels are exported as double-precision closed polylines, plus
  JSON and OBJ.
- Meshes are labelled display geometry.
- The planarity gate is re-run on the reloaded export (step 6).

## 4. Gates other than planarity

Each gate is separate, so a failure names its cause. Planarity cannot be
obtained through collapse, because these gates reject collapsed and sliver
panels.

| Gate | Rule | Demo value (assumed) |
|---|---|---|
| validity | finite, distinct corners, non-degenerate area, same orientation as the seed, convex | — |
| min edge | every edge ≥ | 750 mm (demo preset) |
| aspect | `panel_quality` aspect ≤ | 3.0 (demo preset) |
| panel size | every edge ≤ | 4,000 mm (placeholder; the design's longest edge is 3,837 mm) |
| corner angle (anti-sliver) | every corner ≥ | 30° (placeholder) |
| surface deviation | every vertex's distance to the reference surface ≤ | 50 mm (placeholder) |
| boundary | every boundary vertex's distance off the supplied outline polyline ≤ | 10 mm (placeholder) |
| coordinate ratio | \|x\|max / min panel diagonal ≤ | 10⁵ (§2) |

The surface-deviation and boundary gates are what prevent a flattened roof
from passing.

## 5. Structure

**Score on the actual geometry.** Every accepted candidate is scored on its
own geometry, with the demo preset's structural assumptions (all
`assumed`):
- a CHS 139.7×8 steel section;
- 1,500 Pa area load plus self-weight;
- every boundary vertex pinned.

**Bracing policy.**
- **Same connectivity:** the supplied diagonals are retained by vertex
  pair, and the unbraced response is reported alongside.
- **Different connectivity:** a generated alternative whose connectivity
  differs from the design has no supplied diagonals. It is reported
  unbraced, with that stated.

**Required for acceptance:**
- a successful frame solve;
- no frame-solve failure, which is distinct from pin-jointed truss
  mechanisms; those are reported separately, as a property of that
  idealisation.

**No structural limits are supplied**, so the response (deflection, axial
forces, mass) is reported and structural feasibility is never claimed.

## 6. Benchmark, budget, stopping

**Benchmark.** The reference gridshell:
- `tests/rhino/2026.05.14 EOC BBX Grid-shell arched right edge.3dm`, layer
  `EOC::vr::2.5m x 2.5m Arch mesh::`;
- 560 quads, a 41 × 15 vertex grid;
- 502 diagonals;
- the design mesh as its reference surface (no other surface is in the
  file).

It is not to be substituted by an easier benchmark without the user's
decision.

**Routes, reusing existing generators** (`scripts/explore_exact_planarity.py`):

| Route | Seed | Candidates |
|---|---|---|
| R0 | supplied grid | glide and fixed boundary |
| R1 | orientation search (`rotate_grid_on_surface`) | −30°, −15°, +15°, +30° |
| R2 | curvature grammar (`curvature_guided_grammar_seeds`, regenerated) | 16 |
| R3 | integrated principal pattern | glide and fixed |
| R4 | Tang guided projection, 25 iterations, then the finisher | glide and fixed |

**Budget:**
- 26 geometric candidates;
- at most 400 finisher iterations each;
- about 15 minutes wall time.

**Finisher stopping conditions:**
- d_norm max < 10⁻¹² (converged);
- no 0.1% improvement in 60 iterations (stalled);
- 400 iterations;
- cancellation.

A candidate is **accepted** only if every gate in §2 and §4 passes on the
finished geometry, and the structural solve succeeds (§5).

## 7. Decisions open (the user's)

1. **Surface-deviation and boundary limits.** Without a project value, the
   placeholders (50 mm / 10 mm) stand in. The gate's meaning depends on
   them.
2. **Panel-size and anti-sliver limits.** The placeholders are 4,000 mm
   and 30°.
3. **Structural acceptance limits.** None are supplied, so only the
   response is reported.
4. **Method or scope**, if the bounded routes fail. See the results in
   `runs/explore_benchmark/results.json` and the handoff.
