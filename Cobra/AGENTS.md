# AGENTS.md — Facade Copilot

Shared conventions for any agent (Claude Code, Codex, or otherwise) working
in this repo. See README.md for what this project is, ARCHITECTURE.md for
the frontend-agnostic layering rationale, and TASKS.md for the actual
ordered task plan — this file is the operating discipline, not a task list.

See also `IMPLEMENTER_REVIEWER_PROTOCOL.md`, which supplements this file
with the specifics of how the Claude-implements/Codex-reviews split should
operate (self-check requirements, review-quality bar, multi-run reliability)
without replacing the Class A/B/C boundaries or stop conditions below.

## Pacing discipline

Work here is explicitly NOT meant to run as one unattended overnight batch
until TASKS.md says otherwise (currently only Task 4, topology enumeration,
is scoped to run unattended, and only after Tasks 1-3 are individually
verified). TASKS.md's "Pacing note" section is the source of truth for the
Class A/B/C system (mechanical / scoped-with-checkpoint / needs-approval) —
don't restate or fork that definition here, just follow it.

Do not skip ahead to a later task before an earlier one's stop-and-report
checkpoint has actually been reviewed. If a stage's real API/behavior turns
out to be structurally different from what the code currently assumes
(not just a rename), stop and report rather than improvising a workaround.

## Verification discipline

Stage trust levels differ (see ARCHITECTURE.md's table) — don't assume a
stage works because a neighboring stage does. Run the existing smoke suite
(`pytest tests/ -v`) after any change and don't loosen test tolerances to
make a regression pass; report the regression instead.

## Commits

Do not commit, push, or open a PR without explicit approval.

## Automatic review

A Stop-hook-driven Codex review runs automatically after edits in this
repo (see `.agents/review-log.md` for the running history). It reviews
uncommitted changes for correctness/quality issues; findings get fed back
into the same turn. This supplements, not replaces, the verification
discipline above.
