# Increment 15: an opt-in switch, "pin only limits near their bound"

**Specification, draft 1 (2026-11-08). Class B. Written before implementation and before the downstream run.**
Branch `cobra-inc15-near-bound-switch`, worktree `DEV/maxwell-inc15`, from `09f2dff`. Owner decision 2026-11-08 (agent
shop, run `20261108T025930-cobra-001-e5aa09`): "add as opt-in switch; revert if not useful downstream".

## Why

The agent-shop study (`agent-shop/reports/cobra/05_result.md`, Codex review in `04_review.md`) found why P5b mode W
stops after 2 iterations on K_T4 and C_T4. In `solve_constrained`'s inner active-set loop, any held limit that the
linearised step would break joins the working set and is solved as an equality at its bound, however far it is from
that bound. Sliver triangles' area rows (g = 0.87) were pinned to "10% of the starting area", which turned the step
uphill. A shop-side prototype that admits only limits already near their bound solved K_T4, C_T4, K_T1 and K_T2 under
mode W, but as a replacement it changed results without triangle rows and failed 3 of 29 solver tests. So it enters
Cobra only as an opt-in setting.

## The change

`ConstrainedConfig.pin_near_bound_only: bool = False`. In `qp()`'s inner loop:

```python
mask = (pred < -1e-10) & held_now
if cfg.pin_near_bound_only:
    mask &= g < cfg.active_margin
viol = [i for i in np.flatnonzero(mask) if i not in W]
```

Off: the same arrays and arithmetic as today. On: a far limit the step would break is left to the line search, which
already accepts a step only if every held limit still holds. No new tolerance; `active_margin` (0.05) is existing.
`increment10_comparison.ADDED_SETTINGS` gains `pin_near_bound_only: False`, as P1b did for `blocking_limit`.

## Exit criteria

1. **Off is unchanged (gated):** the canonical suite passes; P5b mode B and mode W replays are byte-identical to
   `runs/increment13_p5b_20261031c` on K_T4, C_T4, K_T1, K_T2, K_T3.
2. **On equals the reviewed prototype (gated):** with the switch on and mode W's set-up, the finals on K_T4, C_T4, K_T1,
   K_T2 and K_T3 are byte-identical to the agent shop's F1W finals (`agent-shop/runs/cobra/mission_run2`).
3. **Tests:** the default is off; on, three small solves from the existing test helpers still converge and qualify.
4. **Downstream usefulness (pre-registered, decides revert):** mode W with the switch on all ten public P5a meshes (K_T1
   to K_T5, C_T2 to C_T6), against mode W without it (P5b's saved results, replayed byte for byte as the control).
   Judged by P5a's unchanged gates through `judge()`. Status order: SOLVED > QUALIFYING_ONLY > NOT_SOLVED > any error.
   - **Useful:** more meshes SOLVED, and no mesh with a worse status.
   - **Not useful:** anything else. Then the branch and worktree are removed (revert), and the evidence stays in the
     agent shop.
5. **Independent Codex checkpoint** on the uncommitted worktree (read-only). No commit without the owner's approval.

## Known consequence

Saved folders whose `--verify` compares the full solver settings or the solver source (P1b, P5a, P5b, P5c) report a
difference once `constrained.py` changes. (P1b's strict settings check at `scripts/increment10b_p1b.py:721` also sees the
new field; found by the Codex checkpoint.) That is true of any solver change and is not repaired here; their numbers are
unaffected.

## Not in scope

Turning the switch on anywhere by default; the roof; K_T3's separate stall; changing any gate, μ or margin.

## Results (2026-11-08)

Evidence: `agent-shop/runs/cobra/inc15/` (downstream run `20261108T122214-cobra-inc15-downstream-69aed7`, verifier output
`verify.json`, rule output `usefulness.json`, table `downstream/comparison.csv`). Code from this worktree; saved starts and
P5b finals read from the main checkout.

1. **Off is unchanged: met.** All 20 controls (mode B and mode W on the ten public meshes) are byte-identical to
   `runs/increment13_p5b_20261031c`. Suite: see the checkpoint record.
2. **On equals the prototype: met.** K_T1, K_T2, K_T3, K_T4 and C_T4 finals are byte-identical to the agent shop's F1W
   finals.
3. **Tests: met.** `tests/test_increment15_near_bound_switch.py`, 5 passed.
4. **Downstream: USEFUL by the rule set above.** SOLVED goes from 1 (K_T2) to 4 (K_T1, K_T2, K_T4, C_T4); no mesh has a
   worse status. Every status was re-judged by `judge()` in a separate process. K_T4 and C_T4 are the same mesh to
   1.4e-9 m, so in distinct meshes it is 1 to 3.

| Mesh | W | W + switch |
|---|---|---|
| K_T1 | QUALIFYING_ONLY | **SOLVED** |
| K_T2 | SOLVED | SOLVED |
| K_T4 / C_T4 | NOT_SOLVED (stop at it 2) | **SOLVED** (24 it) |
| K_T3, C_T3, C_T5, C_T6 | NOT_SOLVED | NOT_SOLVED, same failed gates |
| K_T5, C_T2 | NOT_SOLVED | NOT_SOLVED, **plus a departure-gate failure** |

**Cost on cases that stay unsolved (not in the rule, reported anyway):** with the switch, the six unsolved meshes run
29 to 69 iterations instead of 9 to 12, end with about the same flatness (5.9e-4 to 9.1e-3), and move vertices much
further (K_T5: 0.66 m to 3.0 m). On K_T5 and C_T2 the final also leaves the declared departure limit. Where no solution
is found, the switch lets the failed attempt drift further from the design surface. The status rule does not count
this; a reviewer may.

## Checkpoint (2026-11-08)

Codex checkpoint review, read-only, one call: **PASS**, no blocking findings (verbatim in
`agent-shop/runs/20261108T130728-codex-review-cobra-inc15-69ded3/codex_last_message.md`). It re-ran the verifier (30/30,
20/20 controls), the usefulness rule (USEFUL), and Cobra's `judge()` on samples itself. One low finding (this note omitted
P1b) is fixed above. Full suite in this worktree: 706 passed, 0 failed, 20 skipped (private Rhino models not present here).
**Not committed:** waiting for the owner.
