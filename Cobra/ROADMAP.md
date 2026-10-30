# Cobra roadmap

## Current strategy — 2026-10-19

**Build a guided panelisation explorer, not a single roof script.** Given a
reference surface, an optional proposed grid and explicit project constraints,
help a designer inspect the problem, explore alternatives, understand the
trade-offs and export the geometry they choose. Useful workflows will evolve;
each new workflow must earn its place through a demonstrated design task.

The product has three intended interfaces: **a working web tool, a small
dockable Rhino panel, and Grasshopper components**, sharing one computational
core and acceptance policy. A portfolio page or saved-result viewer alone is
not the web tool. None of these interfaces is currently a qualified release.

This strategy supersedes the execution order of the October 9–10 roadmap
archived below, including “browser later” and “zone B next.” It does not change
historical experiment gates, approve a roof solution, or expand Maxwell's
separate product boundary. [TASKS.md](TASKS.md) owns the active work queue;
[ARCHITECTURE.md](ARCHITECTURE.md) owns the shared-core design;
[DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) records the evidence and caveats.

### The designer's order of intervention

First show the existing design and its failures. Then offer the following
levers in order, with the designer able to lock or skip any lever. Do not
silently change topology because the preferred mode failed.

| Mode | What may change | What remains fixed | Useful result |
|---|---|---|---|
| Analyze | Nothing | Input geometry | Panel failures, coverage, dimensions, fairness, and declared structural response |
| Shape | A bounded, smooth deformation of the reference surface | Mesh connectivity and parameter-space grid; prescribed supports, guides and boundary conditions | “Can this pattern work if the shape changes slightly?” |
| Layout | Bounded sliding/redirection of the grid, spacing parameters | Connectivity; the chosen reference version and locked constraints | “What is the smallest useful grid adjustment?” |
| Topology | Field singularities, connectivity, strips and density | Project constraints and required coverage, unless explicitly revised | “What alternative patterns make the trade-off better?” |

The immutable original surface is always retained as the design reference.
An edited surface is a separate candidate, never a replacement measuring
target that makes its own deviation vanish. Shape mode preserves UV layout,
not every world-space grid angle or panel dimension; those changes must be
shown and bounded. Shape and layout can eventually be combined, but the first
studies isolate them so their benefits and costs can be identified.

**Example:** “Keep my grid, supports and perimeter; allow up to 50 mm of
surface change” is one study. The 50 mm is an illustrative design allowance,
not a project-approved limit or a cold-bending allowance. If it yields no
acceptable option, show why and let the designer choose whether to move the
grid or try a different pattern. A failed local solve is not an impossibility
certificate.

### Numerical and product boundaries

- Use coupled numerical optimisation for geometry. Start with the existing
  sparse Tang-style engine, but select the constraint-handling method by
  reproducible tests, not a claim that only Tang can achieve numerical
  planarity. Search proposes layouts; every proposal goes through the same
  solve and independent validation. Learning is a later acceleration option.
- First qualify **plain planar quads**. Circular quads are a separate, stricter
  contract, not an unnoticed solver default. Triangles are useful controls
  and a separately labelled option; general n-gons require their own
  representation, validity tests and release increment. The current hybrid
  solver is quad-only.
- Preserve the existing flat-panel gate: maximum normalized plane residual
  **≤ 1e-10 per panel after lossless export/reload**, within its documented
  coordinate-range limits. This is numerical planarity, not symbolic
  exactness. Report absolute residuals too.
- A **cold-bent** mode is a different contract. Geometric warp is not stress
  or fabrication approval. Material, thickness, panel dimensions, restraints
  and a validated bending model are needed for engineering claims. Keep
  surface departure, panel warp and cold-bending response as separate values.
- Hard gates cannot be traded away through weights: supports, declared
  boundary/guide rules, size/shape limits, coverage, permitted deviation and
  the selected panel contract still apply in the final polishing step.
  Fairness is an objective and, where specified, also a bounded requirement.
  Retaining soft penalty rows alone is not a solution to this distinction.
- Geometry acceptance and engineering assessment are separate statuses.
  Report structural response under recorded assumptions; do not infer
  structural adequacy, remove bracing or invent supports from panel flatness.
  A project contract may additionally require a successful structural solve
  and supplied limits. Historical contracts remain unchanged.

### Execution milestones

These are capability gates, not dates or permission for an unattended batch.
Only P0 is specified for the next bounded handoff. Later entries need their
own frozen specification and review before implementation. Class A/B/C rules
and the two-repair limit remain in force.

| ID | Deliverable and user benefit | Exit evidence / negative-result decision |
|---|---|---|
| **P0 — evidence and constraints** | [Increment 09 preflight](INCREMENT_09_CONSTRAINT_PREFLIGHT.md): durable controls/failures, explicit constraint semantics, one proposed solver design | Reproduce or explicitly flag each baseline; validate measurements; freeze the next experiment. Missing provenance stays unresolved, not silently reconstructed. |
| **P1 — feasibility-aware geometry engine** | Solve a fixed layout without dropping fidelity constraints or stopping merely because one trial step crosses a bound | All known-feasible controls qualify, contradictory/degenerate cases cannot be accepted, active-bound test demonstrates a feasible recovery step, historical controls remain intact. Real-roof failures are reported, not required to become passes. |
| **P2 — surface-first exploration** | Keep connectivity and UV samples; vary a low-dimensional smooth surface deformation within explicit limits | A nontrivial positive control plus a matched roof study with original/edited surface, fixed-point checks, full-region fairness and coverage, and post-export panel checks. If the roof does not qualify, retain the negative result and offer the next lever. |
| **P3 — shared visual pilot** | Run Analyze and the qualified Shape workflow through a shared study API; preview and compare geometry in a browser and a compact Rhino panel; exercise a GH adapter | Same study IDs, geometry and acceptance across adapters; baseline overlay, linked plots/heatmaps, cancellation, saved studies and lossless export. Test an actual solve, not only an offline gallery. Older workflow/cache review closes before reuse is called qualified. |
| **P4 — modest layout adjustment** | Controlled grid sliding, orientation/guidance and spacing changes with the same connectivity | Matched comparison against locked-layout P2, with grid displacement and fairness limits, stable IDs and no hidden surface/topology change. Bound the parameter sweep. |
| **P5 — field-to-mesh integration** | Principal/conjugate guidance becomes an actual mesh, including declared irregular vertices and boundaries | Verify field quality, singularity/index accounting, integration, orientation, coverage and valid connectivity on appropriate fixtures before planarisation. A regular grid with field arrows is not this milestone. Choose implementation/library and licence in a separate Class C decision. |
| **P6 — grammar and density search** | Oval-style coarse pattern alternatives and density allocation; a visual gallery of feasible trade-offs | Compare bounded enumeration first, then evolutionary search only if needed, at equal solve budgets. Test strip edits and geometric validity independently. Include zone B, singularity regions and assembled interfaces; do not infer full-roof success from a clean patch. |
| **P7 — qualify and distribute** | A supported web application, Rhino dockable tool and GH components, released capability by capability | Representative positive/negative cases, cross-interface parity, interactive bake/export, clean installation, licences, privacy and numerical round trips. The real gridshell remains the target; a narrower Analyze-only or patch pilot requires an explicit scope decision. |
| **P8 — learning, conditional** | Faster initialization, ranking or suggestions when measured latency justifies it | Beat the non-learning baseline on held-out surfaces at equal validation/solve budget; disclose prediction errors and unsupported cases; independently validate every accepted geometry. RL needs a demonstrated advantage over simpler search. |

**Additions decided by the user, 2026-10-25** (details in `../.agents/RUN_PLAN.md`):

| ID | Addition |
|---|---|
| P1 | Piker's boundary options in the roof comparison: outline held, slide-off rerun with the new solver, and a **skirt** (one extra ring solved, then removed). |
| P2 | Also offer the **nearest flat-panel-friendly surface** (translational / scale-translational families, flat quads by construction) and report how far it moves the design. |
| P3 | One strict structural self-review of the code at the end (thermo-nuclear checklist); Codex still decides. |
| **P3b — cold-bent glass mode** | Panels allowed a measured twist instead of exact flatness, screened by corner warp against panel size (the d/52 proxy and the shortest-edge/warp ratio from the user's ColdBendRepair script). A screening result, not glass or stress approval. |
| P5 | **Cut edge panels**: a curvature-following grid carried past the roof edge and trimmed, leaving triangles or other shapes along the edge; the solver must handle them. Irregular points on a curvature-line grid must have an even number of edges (Piker). |
| P6 | A hand-drawn coarse grid, subdivided then solved, as an explicit method (Piker / Oval); the even-number rule checked. |
| **P6b — conical meshes and node geometry** | The panel family that gives constant-thickness offsets and beams that meet without twisting; node axes and beam twist become constraints, not only reported numbers. |
| P7 | Panel and node **repetition** for cost (grouping similar panels and nodes). |

P3 is an early usable slice, not a wait for P5–P8. Its interface/schema design
can be specified during P1–P2; exposing a method as validated must wait for
that method's checkpoint. General n-gons, engineered cold bending and coupled
equilibrium are separate extensions, not implicit prerequisites for a plain-PQ
pilot. Record their use cases and dependencies before scheduling them.

### What every comparison must show

1. **Geometry first:** synchronized views of baseline and candidates, original
   and edited surface overlays, support/guide/boundary markers, sections and
   failure locations. Use consistent cameras and colour scales.
2. **Linked evidence:** selecting a point in a deviation/fairness/size trade-off
   plot selects that actual candidate; selecting a failed panel shows its
   measurements. Show local and whole-region results so a fair patch cannot
   hide an unfair remainder.
3. **Explicit eligibility:** accepted under a named contract, rejected with
   failed gates, incomplete/cancelled, or unsupported. Keep solver termination
   separate from acceptance. Pareto-rank only compatible qualifying results;
   rejected diagnostics remain visible in a separate group.
4. **Reproducibility:** input and code hashes (including dirty source), units,
   effective settings, random seed, budget, all seed/final geometry, sampling
   resolution and export rechecks. Private project geometry stays local unless
   the user explicitly authorizes sharing.

Product progress is measured by complete designer workflows, accepted
candidates per benchmark under unchanged gates, retained coverage, failure
explanations, and runtime to a validated preview—not test count alone. Record
hardware and time per solve, Jacobian/linear-solve work and total search cost;
optimizer iteration counts are not equal units of work. Set responsiveness
targets after P0 profiling, rather than promise instant solving now.

### Decision discipline and stopping

For each increment: name the user capability, hypothesis, fixed conditions,
permitted changes, exact run budget, acceptance checks and decision after a
negative result. Implement one bounded task, run the canonical suite and
task-specific replay, independently review, then update status and show the
user geometry. Do not expand a failed run into a larger unrecorded sweep.

Project-specific deviation, size, guide, support, fairness and cold-bend
limits are still choices, not facts supplied by the papers. Research fixtures
may use visibly labelled assumptions; production qualification cannot silently
inherit them. New dependencies, distribution/hosting, licence decisions and
changes to project acceptance require their own authority.

The largest risks are an overconstrained fixed layout, insufficient surface
degrees of freedom, coverage/intersection errors hidden by sampling, and
field integration near singularities. These are separate failure hypotheses.
The observation that would change this ordering is a controlled P1/P2 result
showing that permitted shape freedom cannot meet the design contract while a
small layout change can; that promotes P4, not a universal impossibility claim.

---

## Historical roadmap — October 9–10, 2026

The remainder preserves the earlier release proposal and its status at that
time. Its ordering, delivery choices and pending-review statements are not
current instructions; use the strategy above and the current task queue.

**Product goal: fabrication- and statics-aware panelisation.** Given a
reference surface and a proposed panel grid, help a designer find and
export a fabrication-feasible alternative, while showing its structural
consequences and its deviation from the design.

Milestones are ordered by user benefit. Each has an exit gate, and none has
a date. Research enters only to unblock a named user capability; see
*Research entry rule* below. This file replaces the earlier
research-sequenced plans; their experiments and conclusions stay in
`TASKS.md` and `INCREMENT_01.md` / `INCREMENT_02.md`.

---

## First deployment goal — user decision, 2026-10-09

Ship a Rhino 8 Script Editor tool packaged through Yak with **Analyze** and
**Explore**. Analyze reports fabrication checks, structural response and
design deviation. Every accepted Explore output must have machine-precision
planar panels AND satisfy geometric validity and the declared design limits.
The website portfolio will demonstrate this same deployed capability after
it passes the release gate. The current comparison demo is an intermediate
integration checkpoint, not this completed deployment.

### Numerical-planarity contract

Before implementing the gate, preregister the numerical tolerance, coordinate
precision and normalization. Independently measure each panel's maximum
vertex distance to its orthogonal best-fit plane using centered coordinates,
normalized by that panel's declared characteristic length (for example its
maximum diagonal). Report both the absolute distance and normalized residual,
and require every panel to pass. Choose and justify the tolerance through
double-precision reference fixtures, scale/translation tests and actual
solver residuals; floating-point epsilon alone is not an achievable solver
tolerance specification. Do not describe a fabrication tolerance in mm as
machine precision. Recheck the geometry after Rhino conversion and export;
if representation precision prevents the contract, resolve it before release
rather than silently loosening the gate.

Planarity cannot be obtained through collapsed edges, slivers, invalid panels
or undeclared boundary/surface movement. Enforce explicit shape, panel-size,
surface-deviation and boundary limits alongside numerical planarity. Score
actual candidate geometry with the declared bracing, loads and supports.
Require a successful structural solve and any supplied structural limits;
without such limits report response, not structural feasibility.

The guarantee concerns accepted outputs, not finding a solution for every
input. Preserve rejected candidates for diagnostics, distinguish them from
accepted Explore results, and report no solution found within the bounded
search when appropriate. The current reference-gridshell result has not
passed this new gate.

### Delivery sequence and exit gates

1. **Close Increment 03 repair review.** Independently verify cache isolation,
   reference input and numerical reproduction. The implementer reports 202
   tests and HTTP checks passing; this is awaiting manual review. Automatic
   hooks remain disabled. Preserve its historical acceptance criteria.
2. **Fix the release contract and benchmark.** Write the numerical-planarity
   gate above, explicit target-case design limits and bounded search budget.
   Include a known planar positive control and invalid/degenerate negatives.
   Keep assumed engineering inputs visibly labelled.
3. **Obtain an accepted generated alternative.** First evaluate existing
   solver, orientation search and strip/curvature-grammar capabilities against
   that gate. Regenerate stale grammar evidence. Integrate the smallest route
   that succeeds; commission a bounded research increment only for an observed
   blocker. No requirement to implement all candidate approaches. Demonstrate
   at least one nontrivial generated alternative on the agreed target case
   (currently the real gridshell), satisfying all declared geometric limits.
   If none qualifies, record the failed gate and return a concrete scope or
   method decision; do not silently substitute an easier release benchmark.
4. **Integrate Analyze and Explore.** Share inputs, baseline, independent
   acceptance checks, study caching, diagnostic views and exports. Bound and
   cancel searches; save reproducible studies and preserve candidate identity.
5. **Install and exercise the Rhino/Yak tool.** Test dependencies early while
   numerical work proceeds. Verify select -> configure -> analyze/explore ->
   compare -> bake/export in Rhino and install on a clean supported setup.
   Hops remains an optional development adapter; installing Hops is not a
   prerequisite for the chosen Script Editor delivery route.
6. **Release, then portfolio.** Complete manual review, representative positive
   and negative cases, exported-geometry planarity checks, sample model and
   install instructions. After the release gate passes, capture the same tool
   and evidence for the application website. A live browser solver is a later
   deployment choice; an interactive saved-result viewer can present the
   released results first.

**Progress (2026-10-09; details in [DEPLOYMENT_LOG.md](DEPLOYMENT_LOG.md)):**
- **Step 1:** export isolation fixed; awaiting review.
- **Step 2:** the contract is written ([EXPLORE_CONTRACT.md](EXPLORE_CONTRACT.md));
  awaiting review.
- **Step 3:** the bounded comparison found **no accepted alternative**
  (28 candidates, 0 accepted). A method/scope decision is pending.
- **Steps 4–5:** shared frontend core and Rhino glue written; not yet
  exercised in Rhino.

The capability sections below describe reusable work and later extensions;
their lettering does not override this delivery sequence. Only the generation
and hardening needed for these gates belongs in the first deployment.

## A. Current demo — supplied-grid comparison

**Status: implemented, awaiting independent review.** See
[INCREMENT_03_DEMO.md](INCREMENT_03_DEMO.md) and [DEMO.md](DEMO.md).

**User benefit.** Assess an existing design without writing code. See,
for one supplied grid and a small bounded set of alternatives:
- which panels pass the fabrication limits and why the others fail;
- the structural response on each candidate's own geometry, with and
  without bracing;
- how far each alternative departs from the design.

A search that finds nothing feasible says so, as a normal result.

**Exit gate.**
- The reference gridshell runs end to end from Grasshopper through Hops,
  with no Python edited.
- The baseline and the statics reference cases reproduce the earlier
  studies.
- The bundle carries stable IDs, assumptions and failures.
- Interactive Rhino verification is outstanding. The original Hops route
  needs Hops installed; the chosen release route is Script Editor/Yak and
  requires its own interactive verification. HTTP checks prove neither.

## B. Pilot tool

**User benefit.** Use it on real projects other than the reference model,
and trust what it exports.

**Exit gate.** Each of these is a separate, testable item:
- **Model coverage.** Meshes with holes and multiple boundaries; vertical
  façades, which need the solver's proximity normal to come from the
  surface rather than from a +z probe; NURBS reference surfaces; quad
  meshes without diagonals.
- **Reliable exports.** Panel outlines checked against the 3D geometry;
  member schedules; a report of assumptions and failures that a project
  engineer accepts.
- **Structural credibility.** A one-off cross-check of the frame solver
  against an established package (for example Karamba3D) on the reference
  model; per-member sections; load combinations.
- **Settled defaults.** The geometric boundary rule, chosen by a
  pre-registered comparison (glide / fixed / free); the Tang-style
  normal-renormalisation deviation ablated.
- **Installation and UX.** A clean install on a second machine from the
  written instructions; error messages a designer can act on; acceptable
  solve times on the target model sizes.
- **Real-project acceptance.** One complete project workflow (select →
  constraints → compare → inspect → export) carried out by the user, and
  the exported dimensions checked.

## C. Better generation

**User benefit.** Get feasible candidates where repositioning the supplied
grid does not reach the limits. On the reference gridshell, milestone A
found no feasible candidate within its bounded search. That motivates this
milestone; it does not prove that no repositioned grid could succeed.

**Candidate capabilities**, each its own increment:
- **Field-guided regridding.** Re-derive the grid from a conjugate
  direction field adjusted towards the designer's intent. Analytic-surface
  evidence is in Increments 01 and 02. Flattening a mesh surface to a
  parameter domain does **not** by itself make the existing integrator
  correct: distortion and surface geometry must be accounted for. This is
  real work, not a reuse.
- **Bonobo-inspired grammar.** Seeded, rule-based generation of axes or
  singularity layouts on the surface, with separate guidance; Bonobo's
  engine pattern, not its force-based rules. Its reuse must be assessed
  before any reimplementation.
- **Topology alternatives.** The existing Oval-style strip grammar
  (`curvature_grammar`) has not produced a candidate better than the
  design so far.

**Exit gate (per capability).** It beats the milestone A workflow on a
declared benchmark, pre-registered with criteria and budgets, before it
becomes a product feature. A curvature sign change alone is not evidence
that singularities are required; any such claim needs its own test.

## D. Distribution

**User benefit.** Install and update it like any other Rhino tool, without
running a Python server by hand.

**Chosen route (user decision, 2026-10-09).**
- **First:** a Rhino 8 Script Editor plugin, running the workflow in-process
  in Rhino's CPython 3 and published through Yak. Hops remains the
  development frontend.
- **Later:** a browser version (for example Pyodide with rhino3dm.js),
  once the tool has tangible results on real projects.
- No native (compiled) plugin is planned.

**Exit gate.**
- A Rhino 8 Script Editor plugin, installable from Yak.
- Dependencies resolved inside Rhino's Python, including whether
  `compas_quad` is needed at all.
- Versioned releases with sample models.
- CI running the test suite.
- A documented maintenance path for Rhino updates.

---

## Research entry rule

Every experiment must name four things up front:
1. the **blocked user capability**;
2. the **question** being tested;
3. its **acceptance criterion**, fixed in advance;
4. the **decision that follows a negative result**.

Boundary-rule experiments qualify, because the boundary rule changes the
alternatives users receive. General singularity research waits until the
target cases show that topology is the obstacle.

## Deferred, not scheduled

Coupled equilibrium-plus-planarity (Tang's statics variables), other Tang
features (areas, offsets, inequalities), ML surrogates. None blocks A or B.
