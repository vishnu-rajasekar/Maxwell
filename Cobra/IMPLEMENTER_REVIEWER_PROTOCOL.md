# IMPLEMENTER_REVIEWER_PROTOCOL.md

Guardrails for the Claude (implementer) / Codex (reviewer) workflow. This
supplements `AGENTS.md` — it doesn't replace the Class A/B/C boundaries or
stop conditions there, it operationalizes *how* the two agents should work
together, grounded in specific, sourced claims from two talks, not vibes.

Sources: Boris Cherny (Anthropic, Claude Code) and Jeff Dean (Google,
Chief Scientist), both at YC Startup School 2026, July 2026.

---

## 1. Verification is the deliverable, not a check on the deliverable

Cherny, on what separates good agentic work from bad: **"The verification
is probably the single most important thing that people do not get
right."** His example — a two-week unattended Electron→Swift port — worked
specifically because the task carried its own check: screenshot the
running app, diff it pixel-by-pixel against the reference, don't stop
until they match. Dean's independent framing of the same idea: the
scientific-method loop (propose → implement → evaluate → iterate) is only
as fast as its evaluator, and cheap/fast evaluators are what make long
autonomous runs viable — his example is a learned surrogate that replaced
a night-long DFT simulation with a 300,000x-faster approximation, turning
a six-month screening campaign into a lunch break.

**Rule:** Every task handed to Claude (implementer) must include a
concrete, runnable self-check — a test, a tolerance, a diff, a pass/fail
script — not just a description of the desired end state. If a task can't
be given a self-check, that's a signal the task is underspecified, not a
reason to skip verification.

This is already how `facade_copilot` and the planarize solver were built
(`scripts/day0_spike.py`, `tests/test_pipeline_smoke.py`, the milestone
tolerances) — keep doing it, and treat "no verification script" as a
blocker on starting a task, not an afterthought to add once it's "done."

---

## 2. Specify the exit criteria, not the steps

Cherny: over-specifying — "do one, then two, then three, then four" — is
"a really, really common failure mode," especially among experienced
engineers, and actively makes modern models perform worse. Dean, on the
same point from the opposite direction: **"The clearer you are on what you
want, the more the agent will have guidelines... whereas if you don't
specify very much, the agent has to infer what you meant."** These aren't
contradictory — the resolution is *what* to specify. Both are describing
clear objective + clear guardrails + clear exit criteria, not a
step-by-step script. Dean's strongest example of this working is
code translation: give the agent the full existing implementation as the
spec (tests included), and it can translate language-to-language reliably
— because "that spec is so clear," not because the steps were spelled out.

**Rule for task-writing (both agents):** State the goal, the constraints
(`AGENTS.md`'s Class A/B/C boundaries, the "don't touch verified stages"
rule in `ARCHITECTURE.md`), and the exit test. Do not prescribe
implementation steps unless the task genuinely requires a specific
algorithm (e.g., "use FDM, not iterative relaxation" is a real constraint;
"first do X, then do Y, then check Z" usually isn't).

---

## 3. The implementer/reviewer split is Dean's multi-agent search pattern — use it as one

Dean, on why long-running agents fail: they drift off-distribution and
degrade. His fix isn't "make the model try harder" — it's **"having
multi-agent systems where you have multiple agents trying different
approaches, and maybe another model or agent that's evaluating which ones
of those seem promising... search the space of possible solutions and
stick to the ones that seem most promising."**

That's structurally what Claude-implements/Codex-reviews already is, but
only if Codex's review is a real evaluator, not a rubber stamp:

**Rule:** Codex's review output must be a structured verdict against
named criteria — which tests pass/fail, which `AGENTS.md` boundaries were
respected or crossed, whether the change matches its stated Class (A/B/C)
— not a prose summary. "Looks reasonable" is not a review. If Codex can't
point to a specific check that passed or failed, the review isn't done.

**Corollary:** prefer re-running the actual test suite over reasoning
abstractly about correctness — this is Dean's "fast evaluator" principle
applied to code review. `pytest tests/ -v` or `scripts/day0_spike.py` are
cheap and authoritative; a paragraph of Codex's reasoning about whether
compas_quad's API "probably" matches is neither.

---

## 4. Ablate the harness itself, periodically

Cherny: Claude Code deletes and rebuilds ~80% of its system prompt every
model generation, and recommends the same discipline to any user — "every
six months, delete your... skills, delete your hooks. See what the model
does." The method matters more than the specific cadence: don't guess
which constraints are still load-bearing, delete and observe.

**Rule:** `AGENTS.md`, `TASKS.md`, and this document are not permanent.
When a milestone closes (Cobra has no `ROADMAP.md` of its own yet — this
references the exit-gate convention from Bonobo, where that pattern
originates), spend one deliberate pass asking "which of these rules were
actually load-bearing this milestone, and which were dead weight copied
from an earlier phase?" This is an explicit task, assigned to a human
review, not something either agent does autonomously — per `AGENTS.md`'s
existing Class C boundary, changing governance docs is an architectural
decision.

---

## 5. Memory vs. context — don't assume continuity that isn't there

Cherny's distinction: loops and routines (repeated, unattended runs)
**don't share context between runs, but may share memory** — i.e., a
routine has no recollection of its own prior conversation, only whatever
state it explicitly wrote down and reads back.

**Rule:** Any task expected to span multiple sessions or multiple
agent invocations (Task 4's enumeration batch, any future overnight run)
must externalize its state — a manifest, a run log, a hash-bound evidence
file — rather than relying on either agent "remembering" prior reasoning.
This mirrors a discipline already established on a sibling project, Bonobo
(hash-bound evidence, manifests, deterministic replay, per *that* project's
own `AGENTS.md` — not this one, and not something to go verify against
Bonobo unless the task actually calls for reusing it). This rule just names
*why* that discipline is load-bearing rather than bureaucratic: it's the
only thing standing in for context that genuinely does not persist.

---

## 6. Build reliability from unreliable single runs, not by trusting one run

Dean's framing, from distributed systems: large-scale reliable systems are
built from individually unreliable parts via redundancy — three copies of
data across three racks, not one perfect disk. He explicitly contrasts
this with chip design, which assumes each part must be near-perfect, and
suggests the systems mindset is the transferable one.

Applied to agent output: **a single Claude implementation pass plus a
single Codex review pass is one unreliable part, not a system.** This is
also exactly the lesson Bonobo (a sibling project, not this one) already
learned the hard way — its ABM closure-reserve results (81/100, 69/100)
were flagged as provisional specifically because they hadn't yet gone
through hash verification, deterministic replay, and independent review.
Cobra has no equivalent results yet; the lesson is imported, the numbers
are not.

**Rule:** For anything feeding a milestone claim (not routine Class A
fixes), require: (a) the test suite passes from a clean process, (b) a
second, independent pass — Codex reviewing Claude's diff, or a repeat run
with a fixed seed — actually reproduces the result, not just approves it
on read-through, (c) the evidence (diff, test output, timings) is saved,
not just asserted in a chat summary.

---

## 7. Pick tasks where general capability is genuinely absent, not almost-there

Dean's 1% rule, stated directly: **"Look for something where the model
succeeds 0% or 1% of the time, not 20%. If it's already at 20%, that's
probably a sign the capability is starting to be present... and likely to
get better [on its own]."** His diagnostic for founders is equally useful
for scoping what's worth Claude/Codex's *careful, gated* attention versus
what to just let them run at:

**Rule:** Tasks like "wire up compas_quad's real API" or "get the
guided-projection solver's convergence rate acceptable" are exactly the
0%-capability case — there's no generic training signal for this specific
library's method names or this specific numerical trade-off, so treat
them as genuinely gated (Task 0/1/2 in `TASKS.md`, human review at each
step). Tasks like "write a pytest wrapper" or "convert this loop to
vectorized numpy" are closer to 20%+ capability — well-trodden, safe to
let Claude execute with a lighter review pass. Don't apply the same
gating weight to both; it wastes review effort on the easy tasks and risks
under-reviewing the genuinely uncertain ones.

---

## 8. Crisp specs are a force multiplier, not busywork

Dean, on managing many agents at once: success is "all about writing
really good, crisp design docs or specs" — and translation-quality tasks
(a full existing implementation as the spec) are where agents are most
reliable, precisely because the spec leaves nothing to infer.

**Rule:** Before handing Claude a Class B/C task, write down what a
"done" implementation would need to satisfy as if translating between two
already-fully-specified things (old behavior → new behavior; assumed API
→ real API), the way `TASKS.md` Task 1 already does ("replace the
NotImplementedError bodies with real calls, using the exact names Task 0
found, add tests mirroring the existing style, run the full suite"). If a
task can't be written that concretely, it likely needs a human decision
first (per `AGENTS.md`'s Class C stop condition), not a vaguer prompt.

---

## Summary checklist (both agents, every task)

- [ ] Does this task have a runnable, specific self-check? (§1)
- [ ] Is the ask stated as goal + guardrails + exit criteria, not a step
      script? (§2)
- [ ] Is Codex's review a structured pass/fail against named criteria,
      backed by actually re-running checks? (§3)
- [ ] If this task spans sessions, is its state externalized to disk
      rather than assumed-remembered? (§5)
- [ ] For milestone-facing claims: independent reproduction done, not
      just read-through approval? (§6)
- [ ] Is the task's uncertainty level (0%/1% vs. 20%+ capability) matched
      to how much gating/review it's getting? (§7)
- [ ] Could this task be written as a translation between two fully
      specified states? If not, does it need a human decision first? (§8)
