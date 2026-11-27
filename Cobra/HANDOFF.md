# Cobra — start here (handoff, reading order updated 2026-10-31)

Read this page first in a new session. It links to the canonical documents
rather than repeating them, and it records the only copies of evidence that
used to live in a temporary scratchpad.

## 1. Read in this order (about 15 minutes)

1. **This page**, mainly the "Next" row of the table in section 2.
2. [`../.agents/RUN_PLAN.md`](../.agents/RUN_PLAN.md) — the status table. It is
   the source of truth for order, and it wins over `TASKS.md` and over
   `../.agents/maxwell-cai-handoff.md`, which last changed on 2026-10-24.
3. [`INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md`](INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md)
   — "Results" and "Final status": the latest finished work.
4. [`ROADMAP.md`](ROADMAP.md) — "Current strategy" only.
5. [`DESIGN_DECISIONS.md`](DESIGN_DECISIONS.md) — the strategy evidence audit.
6. If you need the history: the earlier `INCREMENT_*.md` files. Review verdicts
   are in `../.agents/review-log.md`; it is over 600 KB, so read only the end.

## 2. Where the project stands

| Area | Status |
|---|---|
| Solver (`planarize/tang_hybrid.py`) | Reaches planarity 1e-15 on controls. The equations are verified against finite differences. |
| Full-roof panelisation | **Not achieved.** No roof run has passed the pre-registered gates. |
| Increment 07 | Codex: qualified PASS for the solver and bounded evidence. The roof experiment is negative. |
| Increment 08 | 0/4. Repair round 1 passed (A / PASS, 2026-10-18). |
| User-facing tool (Analyze/Explore through the CLI, Hops and Rhino) | Runs, but uses the **older planariser**, not `tang_hybrid` (D5). Without declared deviation limits it now recommends nothing (outcome `limits_not_declared`, D4). |
| D3/D4 repair | Codex: PASS on all 12 criteria after two repair rounds (2026-10-24, [REPAIR_D3_D4.md](REPAIR_D3_D4.md), `.agents/review-log.md`). |
| Increment 09 (P0) | Codex: PASS after three repair rounds (2026-10-25). Ten baselines reproduced; coverage, crossings, winding, cold-bent screen and beam twist measured; the Increment 08 patches slid metres along the roof (37–79% covered). Evidence: `runs/increment09_preflight_20261025g` (solves in `..a`). |
| Increment 10 (P1) | Codex: PASS after two repair rounds (2026-10-25). `planarize/constrained.py` keeps every rule to the end; fixtures pass; on the roof patch with the outline held it gave the first result to pass every original gate, but it covered only 56% of the intended area (it slid). Evidence: `runs/increment10_comparison_20261025a`. |
| Increment 10b (P1b) | Codex: PASS after two repair rounds (2026-10-25). Holding every side on its own curve keeps the roof patch in place (100% covered), but no case passes: solves stop with panels about 2e-2 from flat and the sides 40–105 mm off their curves. The blocking rule alone reproduced P1 on the plain patch and did not fix the remeshes. Finding: rows just below their bound creep towards the slack edge and force ever-shorter steps. Evidence: `runs/increment10b_p1b_20261025a` (inputs attached after the run, hash-matched to P0's copies). |
| Increment 10c (P1c) | **PASSED** independent Codex review (2026-10-29, review 2 after one repair round). Spec frozen after 3 Codex readiness reviews; run 2026-10-28. All 10 known-answer cases (5 public surfaces, 2% disturbed start, blocking off/on) solved and pass every gate; a wrongly oriented grid stalls at 1.5–2.5e-2, like the roof. Three turned-grid cases were infeasible by construction (disclosed plan flaw). Evidence: `runs/increment10c_p1c_20261028b` (repair round 1; `..a` superseded, byte-identical finals). |
| Next | P5a ([INCREMENT_12_P5A_FIELD_TO_MESH.md](INCREMENT_12_P5A_FIELD_TO_MESH.md), draft 6, FROZEN; STOPPED 2026-10-31 under the user's final-round rule: implementation review 3 REPAIR REQUIRED, checkpoint not passed, committed as a record (`78b8fd3`). Evidence `runs/increment12_p5a_20261030c`: exit criterion 1 met, no case SOLVED, roof still folds. Numbers confirmed; the verifier still has false passes. Next: P5b, [INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md](INCREMENT_13_P5B_WHOLE_MESH_AND_ROOF_ROUTE.md), draft 2, FROZEN; STOPPED 2026-10-31, checkpoint NOT PASSED after the last allowed repair round: one false pass left in a check shared with P5a, which P5b's cases never reach; closed by the user on 2026-10-31 and committed as not passed, with the false pass kept as a known gap. Evidence `runs/increment13_p5b_20261031c`: baseline byte-identical, one control SOLVED (K_T2)), moved ahead of P2 by the user on 2026-10-28: conjugate field → fold-free integration → quad mesh → P1 solver. P5c ([INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md](INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md), draft 3, FROZEN) fixed that gap and tried libigl's MIQ on the same fields: all ten public cases fold-free, but neither roof case (16 and 18 bad triangles of 13,158, one seam failure each, almost all at singular vertices). Codex implementation review 2 PASS: the checkpoint passed and the target was not met. **Next: the user chooses the roof route.** Evaluation notes in `../.agents/RUN_PLAN.md`. |
| Rotated-grid torus benchmark (T1, 2026-11-25 to 27) | [`INCREMENT_15_ROTATED_TORUS.md`](INCREMENT_15_ROTATED_TORUS.md) implements the user's [`ROTATED_TORUS_BENCHMARK.md`](ROTATED_TORUS_BENCHMARK.md). Fixtures and all 20 expected outcomes confirmed by an independent verifier; Cobra gained a movement cap, a solve deadline, a per-panel impossibility check and a grid verdict (`planarize/assess.py`). Seven Codex reviews (A–A7) of the checks; the user then ran the blind benchmark with A7's three findings disclosed (they did not touch the run). **Blind run** (`runs/increment15_torus_20261127c`): 8/8 certified failures explained with the right panels; 1 of 3 non-trivial known repairs recovered (B30 and B45 reached flat meshes inside the cap but 0.151h and 0.157h from the torus against a 0.15h fit limit); the 5 whole-surface rotations at the practical 0.25h cap stay open (the solver stalls within 6–7 steps). **Codex checkpoint 3 PASS (2026-11-27); milestone committed.** |
| Product direction | A constraint-first panelisation explorer, with a web tool, a dockable Rhino panel and Grasshopper components sharing one core. Details are in the ROADMAP. |

## 3. Seven lessons that decide success

These are the conclusions most likely to change outcomes. The evidence for
each is in §5 or in the linked documents.

1. **The layout decides feasibility; the optimiser doesn't.**
   - Flat quads need a conjugate net.
   - A conjugate-aligned grid is planar with 0 mm deviation from the start.
   - A misaligned grid can only become planar by leaving the surface,
     shrinking, or collapsing panels.
2. **Gauss-Newton is the right engine. Don't replace it with gradient
   descent, Adam or a neural network.**
   - On identical equations it reached 1e-10 in 4 iterations. L-BFGS needed
     about 7,400 iterations. Adam and plain gradient descent never got there.
   - Learning belongs in layout and field prediction, warm starts, and
     surrogates for exploration, and always behind the solver.
3. **Panel validity must be a hard constraint, not a reject-and-shorten
   check.**
   - Without validity limits, every optimiser "solves" planarity by
     collapsing panels: 62 of 88 had an edge under 0.75 m.
   - With the current check, the solver stops at the first active limit:
     every remeshed roof was blocked within 3–5 iterations.
   - Increment 09 / P1 exists to fix this.
4. **Topology from a field beats regular grids on coverage, but the field
   must be close to conjugate.**
   - Rhino QuadRemesh meshes kept 99% of the roof area (Increments 07–08 lost
     22–34%).
   - But their panels started twisted by 4–5% of the diagonal.
   - Guiding QuadRemesh with principal lines made it worse (slivers, 23
     irregular vertices).
   - A conjugate-field-to-mesh step does not exist in Cobra yet.
5. **Check winding before every solve.** Every QuadRemesh output was wound
   against the NURBS normal. With reversed winding, `solve_hybrid` marks every
   panel invalid, which silently disables its validity guard. This is Finding 1
   of the subagent review and is not yet fixed in code.
6. **"Not assessed" must never count as feasible.** The user tool recommended
   a flattened roof with 4.3 m of deviation as FEASIBLE (§5.1). Every gate
   without a limit has to block a recommendation, or a default limit is
   needed.
7. **Process failures cost more than technical ones.** Earlier increments:
   - changed gates after seeing results;
   - ran unbudgeted solves;
   - never measured coverage;
   - overstated headlines.

   Freeze the criteria and budget before running. Record source hashes, keep
   negative results, and test the tool as a user before claiming progress.

## 4. Known defects and gaps

| # | Defect | Where | Planned in |
|---|---|---|---|
| D1 | Validity line search only shortens the step, then stops ("blocked by validity"). | `src/facade_copilot/planarize/tang_hybrid.py:328-341` | Fixed in the new solver (P1); legacy unchanged |
| D2 | The final hard-only stage drops proximity and outline rows, so surface and outline conformity isn't enforced at the end. | `tang_hybrid.py:304-324` (`w_scale < 1e-3`) | Fixed in the new solver (P1); legacy unchanged |
| D3 | Winding: `Nref` is signed to the surface normal, but validity tests winding. A reversed seed is "all invalid" and the guard is disabled. | `tang_hybrid.py:174`, `planarity.py` `shape_state` | **Fixed 2026-10-24**, Codex PASS ([REPAIR_D3_D4.md](REPAIR_D3_D4.md)) |
| D4 | Workflow "not_assessed" deviation gates still allow FEASIBLE / Recommended. | `src/facade_copilot/workflow/evaluate.py:210-227` | **Fixed 2026-10-24**, Codex PASS ([REPAIR_D3_D4.md](REPAIR_D3_D4.md)) |
| D5 | The user-facing Explore path doesn't use `tang_hybrid`. | `workflow/run.py` (old planariser) vs `explore/methods.py` | P3 integration |
| D6 | `tang_hybrid` is quad-only. Triangles in remeshes can't be solved. | — | Separate panel-family increment |
| D7 | A raw traceback appears when a search exceeds `max_candidates`. | `workflow/inputs.py:142` | Minor |
| D8 | Tests are thin: 9 of 13 single-line solver mutants survive (subagent review). | `tests/` | Alongside P1 |

## 5. Recovered session evidence (2026-10-19)

The session scratchpad was cleared. On 2026-10-24 its scripts were recovered
from the session transcript, and its meshes from Rhino's autosave. **Everything
here is exploratory:** not pre-registered, not reviewed, and not acceptance
evidence. Roof-derived files come from private Gensler geometry. Keep them
local and never publish them.

**Evidence folder:** `runs/exploratory_2026-10-19/`

| File | What it is |
|---|---|
| `session_results.json` | All measured numbers from the session, with their caveats. |
| `quadremesh_recovered.json` | The six Rhino QuadRemesh outputs exactly as produced (mm, faces **not** reoriented). Seed planarity matches the session to 15 significant figures. |
| `session_fields_and_remeshes.3dm` | The Rhino document: the roof, the 10 field layers, singular points, the curvature map, and the remeshes. It is in metres. |
| `results2.json`, `optim_regenerated.log` | The optimiser probe, regenerated. The geometry is deterministic; timings depend on the machine. |
| `recovery_log.txt` | Recovery steps and checks. |

**Scripts:** `scripts/exploratory/`. Each has a header recording its
recovery. They were recovered verbatim, with the scratch paths redirected to
the evidence folder.

| Script | Purpose | How to run |
|---|---|---|
| `uat_make_models.py` | Stand-in user models A–E (.3dm) | `$PY scripts/exploratory/uat_make_models.py <outdir>` |
| `uat_viz_flatten.py` | GIF of the false "Recommended" flattened roof | Needs the demo output folder |
| `fields_compute.py` | 10 direction fields as evenly spaced streamlines, plus umbilics and cross-field singularities | `$PY … <BaseSrf.3dm> <out.json> 3000` (about 2 minutes) |
| `fields_curvature_map.py` | Gaussian-curvature colour mesh | `$PY … <BaseSrf.3dm> <out.json>` |
| `rhino_draw_fields.py`, `rhino_capture_fields.py`, `rhino_draw_result.py` | Draw, capture and colour results inside Rhino | `exec(open(path).read(), globals())` through the Rhino MCP |
| `remesh_tang_probe.py` | Remesh, reorient, extract polylines, then `solve_hybrid` and Increment 08 measures | `$PY … runs/exploratory_2026-10-19 QR_uniform` |
| `optim_compare.py`, `optim_compare2.py` | Gauss-Newton vs L-BFGS vs Adam vs gradient descent, plus the collapse demonstration | Run from the evidence folder with `PYTHONPATH=scripts/exploratory` |

Increment 09 lists the scratch paths as its intake (§A). Use the files above
instead. Replaying the remesh solves belongs to Increment 09's budget of 3
remesh replays. They were not rerun during this handoff.

### 5.1 Results worth remembering

- **User test.**
  - The demo and the Hops adapter reproduce.
  - Units, reversed winding (in the workflow path) and edge limits all behave
    correctly.
  - The flattened-roof false recommendation is D4.
- **Roof facts.**
  - Area 2,435 m².
  - About 80% of sampled points are anticlastic.
  - 14 clear umbilics, clustered at the narrow end. Another 23 weak
    detections in near-flat areas may be numerical.
- **Remesh plus Tang:**

  | Remesh | Quads | Irregular vertices | Planarity, seed → final | Result |
  |---|---|---|---|---|
  | Uniform | 312 | 8 | 5.5e-2 → 4.7e-2 | Blocked by validity |
  | Dense | 526 | 14 | 4.3e-2 → 4.2e-2 | Blocked by validity |
  | Principal-guided | 296 | 23 | 4.8e-2 → 4.7e-2 | Blocked; seed already had 17 invalid panels |

  Area kept was 0.99 or more in all three.

## 6. Rules that always apply

These are condensed; the full text is in `AGENTS.md`, `CLAUDE.md` and the
handoff.

- **Version control and installs:** no commit, push, PR, dependency install,
  network access, or weakening of tests or tolerances without explicit
  approval.
- **Preserve existing work:** keep pre-existing and unrelated changes, and
  never overwrite historical evidence.
- **Review gates:**
  - Class B work does not advance until Codex records a passing checkpoint.
  - Claude self-review is not independent review.
  - At most two repair rounds per failed review.
- **Criteria:** don't silently relax acceptance criteria. Pre-register gates
  and budgets.
- **Private geometry:** `tests/rhino/BaseSrf.3dm` and the gridshell model are
  private. Use stand-ins for anything public, and ask before any upload or
  publication.
- **Design changes:** no topology change without design approval, and
  placeholder values stay labelled as assumed.

## 7. Environment and tools

- **Interpreter:** `/usr/local/Caskroom/miniconda/base/envs/facade-copilot/bin/python`.
- **Test suite** (run from `Cobra/`): `"$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -v`.
  255 passed on 2026-10-21; 272 with the D3/D4 repair (2026-10-24).
- **Rhino 8.15 MCP** (`http://localhost:10500`):
  - Rhino's Python is 3.9.10, with numpy 1.26.4 and scipy 1.13.1.
  - Script **stdout is not returned**. Write results to a file and read it
    with Bash.
  - Use `__rhino_doc__`, not `scriptcontext.doc`.
  - The open document is in metres; Cobra works in mm.
  - `get_viewport_image` at 900×700 exceeds the tool output limit. Use
    `ViewCapture` to PNG inside Rhino instead.
  - Hops is **not installed**.
- **Useful RhinoCommon calls:**
  - `Mesh.QuadRemeshBrep(brep, QuadRemeshParameters[, guides])`, with
    `TargetQuadCount`, `AdaptiveSize`, `GuideCurveInfluence` (0/1/2) and
    `DetectHardEdges`.
  - `doc.WriteFile(path, FileWriteOptions)` saves a document copy.
- **Version control** (user decision, 2026-10-24, replaces the same-day
  "Cobra-only repository" decision):
  - **One repository: `maxwell/`.** Cobra is an ordinary folder in it, as one
    workflow of the facade copilot; Noam is a separate sibling repository.
    There is no nested repository. The short-lived inner `Cobra/.git`
    (baseline `4269ff9`) is retired and kept outside the tree at
    `DEV/cobra-git-backup-2026-10-24`; do not restore it inside `Cobra/`.
  - The folder is **`Cobra`** (capital C), matching the index. macOS is
    case-insensitive, so a lowercase `cobra` path works locally but makes git
    report files under a second, untracked `cobra/` path. Use `Cobra/` in
    commands and docs.
  - Remote: `origin` = `github.com/vishnu-rajasekar/Maxwell`, **private**.
    Branches `main`, `task2-planarizer-vectorization` and the working branch
    `cobra-into-maxwell` are pushed.
  - **History rewritten 2026-10-24** (user decision, before any public
    release): every commit had the private `.3dm`/`.rhl` files and `Cobra/runs/`
    removed, `Co-Authored-By: Claude` / `Claude-Session` lines dropped and the
    author email corrected; the GitHub repository was deleted and recreated
    from the clean history. All commit hashes changed, so hashes quoted in
    older logs (e.g. `6b9949c`, `4269ff9`) no longer exist here. The old
    history survives only in the local backup above; never push it.
  - **No AI attribution** in commit messages or PR descriptions (user
    decision): commits show only the user as author.
  - **Not tracked:** `Cobra/tests/rhino/*.3dm` and `*.3dmbak`, `Cobra/runs/`,
    `Cobra/SIGGRAPH/` (via `Cobra/.gitignore`). They stay local.
  - **Tracked:** `.agents/` (review log and agent handoff) at the repository
    root, so review verdicts have a versioned audit trail. `Cobra/.agents/`
    holds an older (2026-10-04) review log; the root log is current.
  - The automatic Codex review hook is currently **off**
    (`.claude/settings.json`: `disableAllHooks: true`), and Claude's settings
    deny `codex` and subagents. Reviews are started by the user.
  - One commit per reviewed increment or repair, on a branch; commits,
    pushes and history rewrites need explicit approval.

## 8. Decisions

**Made by the user on 2026-10-24:**
- **Repository layout:** Cobra is a folder in the single `maxwell` repository
  (§7). This replaces the earlier same-day Cobra-only repository.
- **`.agents/` is tracked**, no longer ignored.
- **Fix D3 (winding) and D4 (not assessed counts as feasible) before
  Increment 09.** Done: Codex PASS on criteria 1–12 after two repair rounds
  (criterion 9: best-partial viewer label, then untruncated `.3dm` layer
  names). [`REPAIR_D3_D4.md`](REPAIR_D3_D4.md) holds the criteria (written
  first), the implementation return and both rounds; verdicts are in
  `.agents/review-log.md`. D4 changes how new results are reported, not
  historical verdicts.
- **Private history removed** and the repository recreated, still private
  (§7). It goes public only when the user is satisfied with the output.

**Still open:**
1. **The fairness gate for new studies:**
   - the original 3D kink limit;
   - the amended geodesic limit;
   - or both.
2. **The route from a conjugate field to a quad mesh, later (P5):**
   - build it in Cobra;
   - or evaluate libigl, which needs install and network approval, and whose
     mixed-integer quad meshing depends on GPL code.
3. Whether the Codex `REVIEW_INCREMENT_07.md` verdict should be formally
   entered in `.agents/review-log.md`.

## 9. Don't repeat

- Don't run sweeps or "one more setting" after a negative result without a
  declared budget.
- Don't report residual reduction as progress. Report qualifying output,
  coverage and displacement.
- Don't infer that a field is conjugate from a tool's name or its guide
  curves.
- Don't leave evidence in a temporary scratchpad. Write it straight to
  `runs/<study>/`.
- Don't publish or send images of the roof without asking.
