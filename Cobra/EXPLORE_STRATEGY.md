# Explore strategy: a general, pluggable panel explorer

**Execution-order update, 2026-10-21:** this is the October 9 method-catalogue
proposal, retained as background. The current [roadmap](ROADMAP.md) and
[architecture](ARCHITECTURE.md) supersede its “density next / frontend last”
ordering. Surface-first exploration is now a first-class mode. Finite traced
panels still need validation; cold-bend d/52 is screening, not engineering
acceptance. Existing adapters are not automatically qualified product features.

Status: proposed design, 2026-10-09; awaits review. Code skeleton:
`src/facade_copilot/explore/`. Evidence: `INCREMENT_05_*`,
`INCREMENT_06_*`.

## Purpose

Given a design surface and the designer's intent, Explore proposes a few
**named construction strategies**. It then shows, using independent checks,
which of them are buildable and what each one costs:
- fidelity to the design surface;
- panel shapes and sizes;
- structural response;
- connection consequences.

Explore is not a parameter sweep, and it never presents a failed solver
output as a design option.

## The organising idea (Schling; Pottmann and Wallner)

**Every curve family on a surface simplifies a particular kind of
construction:**

| Curve family | What it simplifies | Typical panel/structure system |
|---|---|---|
| Principal lines (orthogonal and conjugate) | torsion-free nodes, planar quads | flat-glass PQ façade; cladding over another structure |
| Conjugate nets (non-orthogonal) | planar quads with a chosen design family | PQ with design-driven lines |
| Geodesics | straight flat strips laid tangentially; straight press-strips | developable strip cladding, plank shells, mullions |
| Asymptotic lines | straight flat lamellas standing normal to the surface; assembled flat and bent into place | elastic lath gridshells (AGG/AAG webs) |
| Supplied / feature-driven layouts | the designer's intent; supports and openings | baseline; coarse layouts with irregular vertices |

**Structure and cladding can follow different families.** Schling's
asymptotic envelope, and the AAG façade with geodesic mullions, are
examples. A method is therefore a combination:

**curve network × panel system × structure system**

## Architecture

```
ExploreContext ── NurbsReference (exact surface), chart window, supplied grid,
                  outline, supports/features, spacing, limits
      │
      ▼
LayoutMethod adapters (registry)  ── each declares: rationale + references,
      │                               panel_system, structure_system,
      │                               scenario, required inputs
      ▼  propose()
Proposal(s) ── panels (V, F), optional separate structure, the seed,
      │        held outline vertices, parameters, notes
      ▼
Finisher (shared, validated)  ── planarize_safe for flat quads (G1-validated);
      │                          other panel systems get their own finisher
      ▼
Evaluator (shared, independent) ── the contract for the declared panel system
      │                            (flat_quad: planarity 1e-10, validity, sizes,
      │                            sampled fidelity); coverage; regularity;
      │                            design similarity; structure; brackets
      ▼
Scenario ranking (pre-registered) ── per scenario: accepted proposals only;
                                     "no solution" when there are none
```

**Rules:**
1. **No self-scoring.** A method never scores itself.
2. **A contract per panel system.** Each panel system has its own
   acceptance contract: flat quads use numerical planarity; cold-bent
   quads use the d/52 screen; developable strips need a developability
   gate.
3. **Validated before use.** Every new method or finisher first passes a
   positive control with a known solution (as G1 did).
4. **Everything is kept.** Seeds, finals, histories and images are saved
   for every proposal.
5. **Assumptions stay labelled.** Limits are labelled `assumed` until the
   user supplies project values.

## Adapter catalogue

| Adapter | Status | Panel system | Structure | Scenario |
|---|---|---|---|---|
| `supplied` | implemented | flat_quad | panel_network | baseline |
| `principal` | implemented; needs density control and singularities | flat_quad | panel_network | S1: flat glass, new grid |
| `conjugate_to_design_u` / `_v` | implemented; limited where the kept lines are asymptotic | flat_quad | panel_network | S3: keep the line character |
| `structure_plus_cladding` | implemented (principal cladding + supplied laths, bracket metric) | flat_quad | separate_network | S2: keep the laths |
| `principal_density_controlled` | **next**: strip insertion/termination plus an umbilic vertex | flat_quad | panel_network | S1 |
| `geodesic_strips` | planned | developable_strip | either | developable cladding, plank shells |
| `asymptotic_lamellas` (AGG/AAG) | planned | separate | separate_network | elastic lath gridshell |
| `cold_bent_quads` | planned (the d/52 screen exists) | cold_bent_quad | panel_network | glass cold bending |
| `feature_coarse_layout` | planned; needs declared supports and openings | flat_quad | panel_network | supports and openings drive the topology |

## Selection

**Scenarios are declared before running.** Currently:
- S1: flat glass, new grid;
- S2: keep the supplied laths;
- S3: keep the design's line character.

For each scenario, the explorer reports either a ranked list of accepted
proposals or "no solution within the bounded search", with each method's
blocking gates. Different winners for different scenarios are the
expected, useful outcome. That is why methods are adapters, not
alternatives to choose between once.

## Roadmap (each item its own pre-registered increment)

1. **Density control and singularities** for network methods, on the
   patch. Then the full roof.
2. **The panel/joint construction check** on the best accepted patch
   (four panels and a node, with thickness and clearances).
3. **Geodesic-strip and cold-bent contracts and adapters.**
4. **The asymptotic-lamella structure adapter**, with structural scoring.
5. **Frontend.** Only after the above: Script Editor/Yak packaging of the
   explorer (on hold by user decision).

## Sources

- E. Schling, M. Kilian, H. Wang, J. Schikore, H. Pottmann, *Design and
  Construction of Curved Support Structures with Repetitive Parameters*,
  AAG 2018 —
  https://www.geometrie.tuwien.ac.at/ig/publications/curvedsupport/curvedsupport.pdf
- E. Schling, H. Wang, S. Hoyer, H. Pottmann, *Designing asymptotic
  geodesic hybrid gridshells*, CAD 2022 —
  https://www.geometrie.tuwien.ac.at/ig/publications/asymgeogridshell/asymgeogridshell.pdf
- E. Schling, *Repetitive Structures*, TUM thesis / project —
  https://webarchiv.typo3.tum.de/AR/ls-lt/en/lt/research/former-research-projects/repetitive-surface-structures/index.html
- M. Zadravec, A. Schiftner, J. Wallner, *Designing quad-dominant meshes
  with planar faces*, 2010; Pottmann et al., *Architectural Geometry*, 2015;
  Tang et al. 2014; Oval et al. 2018/2019/2024; Piker (McNeel forum and
  Kangaroo). See the citations in
  `reports/Buildable panelisation for Cobra.md`.
