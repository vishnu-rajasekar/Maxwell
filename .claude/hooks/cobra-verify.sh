#!/usr/bin/env bash
# Project-local test gate for Claude's Stop hook. The global Codex reviewer
# runs at the repository root, where it cannot auto-detect Cobra/tests.
set -uo pipefail

HOOK_INPUT="$(cat)"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
[ -d "$TARGET_DIR/Cobra" ] || exit 0

state="$(git -C "$TARGET_DIR" status --porcelain=v1 -- Cobra 2>/dev/null)"
[ -n "$state" ] || exit 0

# Invoke the env interpreter by absolute path rather than `conda run -n ...`:
# conda run only prepends the env to PATH, so an already-active virtualenv
# stays ahead of it and bare `python` silently resolves to the wrong
# interpreter (numpy missing -> collection error, not a real test result).
PYBIN="$(conda info --base 2>/dev/null)/envs/facade-copilot/bin/python"
output="$(cd "$TARGET_DIR/Cobra" && "$PYBIN" -m pytest tests/ -q 2>&1)"
status=$?
[ "$status" -eq 0 ] && exit 0

jq -n --arg reason "Cobra canonical verification failed (exit $status). Fix before continuing. Tail of output:
$(printf '%s\n' "$output" | tail -40)" '{decision: "block", reason: $reason}'
exit 0
