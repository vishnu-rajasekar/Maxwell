# AGENTS.md — Maxwell orchestration

Shared operating rules for the Maxwell repository. The current implementation
scope is the Cobra experiment under `Cobra/`; Maxwell's future product boundary
in `README.md` remains unchanged.

Before changing Cobra code, read `Cobra/AGENTS.md`, `Cobra/ARCHITECTURE.md`,
`Cobra/IMPLEMENTER_REVIEWER_PROTOCOL.md`, and `Cobra/TASKS.md`.

## Roles

- **Codex is the orchestrator and independent reviewer.** It defines bounded
  exit criteria, reviews the complete uncommitted state, reruns verification
  independently, and records a structured verdict.
- **`maxwell-cai` (Claude) is the primary implementer.** It implements one
  approved task at a time and returns changed files, exact commands and
  results, assumptions, performance evidence, and unresolved risks.
- A Claude self-review is useful evidence but is not independent review.

## Checkpoints

Do not advance past a Class B task until Codex records a passing checkpoint.
For a bounded failed review, Claude performs at most two repair rounds against
the unchanged acceptance criteria. An architectural conflict, or two failed
repair rounds, returns to the human instead of expanding scope.

The canonical Cobra check is:

```bash
"$(conda info --base)/envs/facade-copilot/bin/python" -m pytest tests/ -v
```

run from `Cobra/`. The same command is declared in `.review-test-command` at
the repository root, which the automatic Codex reviewer reads instead of
guessing a runner from `PATH`; keep the two in sync. The reviewer runs under
a `workspace-write` sandbox so it can execute the suite itself rather than
reviewing on inspection alone — it is instructed not to modify files, and
write access exists only so test runners can create their tempfiles.

Invoke the interpreter by absolute path. Do **not** use
`conda run -n facade-copilot python ...`: `conda run` only prepends the env
to `PATH`, so any already-active virtualenv stays ahead of it and bare
`python` resolves to that instead. The failure is silent-looking — pytest
aborts during collection with `ModuleNotFoundError: No module named 'numpy'`,
which reads as a broken environment rather than a wrong interpreter, and
review passes then record "no test runner detected" without ever having run
the suite. Task-specific numerical and performance claims require a
checked-in reproducible test or evidence script in addition to the smoke suite.
Review outcomes are recorded in `.agents/review-log.md`.
When `.agents/maxwell-cai-handoff.md` exists, treat its active checkpoint as
the current bounded repair request and return there before advancing tasks.

## Safety

Do not commit, push, open a pull request, install dependencies, access the
network, or weaken tests or tolerances without explicit human approval.
Preserve unrelated and pre-existing changes.
