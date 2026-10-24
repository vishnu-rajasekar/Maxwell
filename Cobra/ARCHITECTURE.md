# ARCHITECTURE.md — Cobra

Updated 2026-10-20. This distinguishes the implementation that exists from
the target design in [ROADMAP.md](ROADMAP.md). Proposed interfaces below are
not claims of implemented capability. Maxwell's root product boundary is
unchanged; this document concerns the Cobra experiment only.

## Current implementation: three paths, not yet one product engine

| Path | Entry points | What is implemented / limit |
|---|---|---|
| Analytic research pipeline | `pipeline.run_pipeline`, `service/api.py`, `web/viewer.html`, Hops `/pipeline_run` | Topology → densify → smooth → FDM → older local/global planarizer → metrics. The HTTP/browser demo is not the latest Tang hybrid explorer. |
| Supplied-grid comparison | `workflow.run_workflow`, `workflow/frontend.py`, `scripts/run_demo.py`, Hops `/cobra_compare`, `rhino/cobra_rhino.py` | Explicit inputs, comparison, study cache and export. Uses the pattern-explorer path, not automatically the latest hybrid solver. Integration/deployment review remains scoped separately. |
| Method experiments | `explore/`, `planarize/tang_hybrid.py`, increment runners | NURBS-backed experiments and a sparse hybrid quad solver, with independent evaluation. Bounded controls reviewed; no general roof, arbitrary n-gon or full-coverage guarantee. |

Keep these paths working while consolidating. A function named
`run_workflow` does not establish that every frontend already calls it or
uses identical numerics. Cross-adapter replay must demonstrate parity.

## Target layering

```text
Web tool        Rhino dockable panel        Grasshopper        CLI/tests
    \                  |                       |                  /
          versioned study request / progress / result
                              |
                 shared workflow and job orchestration
                /                |                    \
      candidate generation    geometry solve      independent evaluation
      field/layout/grammar    vertices/surface    gates + diagnostic metrics
                \                |                    /
                 immutable study store + lossless export
```

Frontends translate input, display state and request actions. They do not
implement solver equations, duplicate acceptance tests, choose hidden
supports or invent units. Reuse `workflow/` as the application seam and
`explore/` as a method-adapter seam, subject to P0/P3 interface review;
preserve legacy entry points until migration checks pass.

Start the web pilot with a local service calling the same Python engine.
Rhino and GH may call that service or a qualified in-process adapter.
Whether a compiled host shell, Script Editor packaging or another supported
route best supplies a dockable panel is a P3/P7 decision, not an already-built
plugin. A browser-only numerical port, public hosting and automatic uploads
are not prerequisites and are not authorized by this architecture.

## Shared study contract (target)

**Input** contains an immutable original reference, supplied layout if any,
explicit units and local coordinate transform, constraint provenance
(`user` / `file` / `assumed`), allowed levers, panel family, solve/search
budget and seed. Represent supported NURBS data or meshes in portable data;
no Rhino-, GH- or browser-specific object enters the numerical core.

Distinguish four things that are easy to conflate:

- physical structural supports and their restraint directions;
- geometric locks on points or curves;
- computational patch boundaries versus the actual design perimeter;
- hard requirements versus preference weights.

**Candidate** contains stable IDs, parent/operation provenance, shared vertex
and face incidence, seed and final geometry, an optional edited surface,
effective method settings, solver termination and a separate validation result.
One failed solve cannot overwrite a previously validated candidate.

**Result** contains per-gate and per-panel diagnostics, sampled deviation and
coverage definitions, fairness/size metrics, optional engineering response,
timings, evidence identity and export checks. Missing physics is `not_evaluated`,
not an implied pass. Contract changes produce new studies; cache identity must
include reference versions, constraints, method/configuration and code/schema
version. Cancellation and incomplete results are explicit.

Existing `QuadMesh` and coarse topology dataclasses remain supported. General
polygon faces need an explicit variable-length incidence representation and
independent n-gon checks; do not pad them into fake quads or silently triangulate
away the intended panels. `compas_quad` stays behind the topology adapter;
its internal datastructures do not leak into the solver.

## Geometry engine (proposed P1/P2)

For a fixed mesh, shared vertex positions and auxiliary face planes are
continuous unknowns. Planarity can be written as `n_f · v_i = d_f` for every
corner of face f, with unit face normals. Shared vertices couple the faces.
This formulation extends mathematically to n-gons; the current implementation
and validators do not yet provide that generality.

Separate:

- **equalities:** face incidence, prescribed fixed coordinates, and any exact
  guide conditions;
- **inequalities:** declared dimensional, quality and deviation bounds;
- **objectives:** deformation, fairness, grid movement and other preferences.

Use a sparse, scaled, constrained Gauss–Newton/SQP-like approach as the first
candidate design, subject to the Increment 09 preflight. Its linearized
subproblem should account for active bounds, then validate the nonlinear
trial geometry. Trust-region/step control and a separately labelled restoration
phase are candidates, not promises that arbitrary input is feasible. Compare
one alternative only if a named test exposes a failure. Avoid a new dependency
unless the bounded design cannot be served by the existing stack.

Final refinement must retain fixed/guide conditions and all acceptance bounds.
Do not merely retain decaying soft rows and assume their residual compromise
will satisfy an exact constraint. Nor may a hard-only polish silently release
design requirements. Retain independently qualifying iterates; report active
bounds, residuals and termination separately. Derivative checks, scaling and
linear-system conditioning are part of the implementation tests.

Coverage, self-intersection and closest-feature changes are not necessarily
smooth constraints. Use appropriate local surrogates where needed, but keep
independent geometric validation authoritative. Automatic differentiation,
if later adopted, does not make discrete operations differentiable or remove
the need to verify the mathematical model.

### Surface-first parameterization

For the first supported spline patch, keep knot vectors, weights and grid
parameters `(u_i, v_i)` fixed. Vary control points `C`; sampled vertices obey
`V = B C`, where `B` is the fixed spline/rational basis evaluation matrix.
Attach the same panel equations to these vertices. This gives coherent
surface movement instead of unrelated vertex displacements. Initially support
only the surface types actually implemented and tested by `NurbsReference`;
trimmed/multipatch or arbitrary mesh deformation needs its own contract.

Minimize sampled physical displacement and change in smoothness relative to
the original, not control-point distance alone. Constrain supports, boundary
and guides at their declared locations. Check surface regularity, panel
dimensions, fairness and validity. A small control space may contain no
acceptable solution; increasing its resolution is a distinct, reported design
choice, not unrestricted wiggle room.

Measure both the edited surface and actual panel interiors against the
immutable original. Vertices on the edited surface do not mean each flat panel
lies on it. Export the edited surface separately. Any later surface refit must
be revalidated; it cannot conceal mesh drift. There is no global-minimum or
continuous-distance certificate from a local solve with finite samples.

## Trust and validation boundaries

| Capability | Current evidence boundary |
|---|---|
| Strip mutations/enumeration | Implemented and tested; combinatorial validity is not embedded geometric validity. |
| Densify/smooth/FDM | Unit-tested stages; smoothing does not preserve area and FDM is not a coupled panel/equilibrium optimizer. |
| Mesh/NURBS reference | Mesh input and specific NURBS experiments exist; arbitrary Brep/surface coverage is not established. |
| Hybrid planarization | Qualified Increment 07 evidence, Increment 08 mask repair passed; final-stage fidelity and active-bound handling remain targets. |
| Acceptance/export | Independent planarity metric and float64 outline/JSON/OBJ round trips exist; continuous coverage and global intersection certification are not established. |
| Structure/cold bending | Separate comparative frame analysis and geometric screening; no universal structural or cold-glass fabrication certification. |
| Interfaces | CLI/HTTP and some scripted Rhino checks exist; interactive web/Rhino/GH parity, dockable packaging and clean installation still require verification. |

Reuse the independent metric in `planarity.py` and versioned contracts from
`workflow/`. Verify exported geometry again; display meshes cannot substitute
for a lossless numerical record. Retain observed historical failures alongside
positive controls. See [EXPLORE_CONTRACT.md](EXPLORE_CONTRACT.md) for the existing
quad gate, and [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) for study rules.
