# Manual Codex review — Increment 03 repair — 2026-10-09

Verdict: **B / bounded repair required**. This reviews the integration repair,
not the newly specified first-deployment numerical-planarity capability.

Independent verification: 202 tests passed, one sandbox pytest-cache warning,
62.97 seconds. The default demo replay completed its workflow in 16.67 seconds,
all four reference checks passed and the reported six candidate summaries
reproduced. Replay bundle: `/private/tmp/cobra-repair-review-20261009`.
`git diff --check` passed. No implementation was modified during review.

The original reporting, study-cache and separate-reference-input repairs are
implemented and their tests pass. Interactive Rhino and Yak installation remain
unverified. A real-socket adapter check was not independently rerun this review;
the suite exercises the HTTP handler using Flask's test client.

## Remaining finding: shared export folder breaks study isolation

`hops/component.py:196`: bundle paths are remembered per study, but all studies
can write to the same `out_dir`. Study B overwrites study A's bundle. Browsing A
then skips writing because A remembers that path, returning A's geometry and
report with a Bundle path containing B's files. The lock serializes writes but
does not protect ownership. Deleted export files can likewise be returned as
an apparently cached bundle.

Reproduced through the real Hops handler using two small fixture studies (rise
400 and 900), the same output directory, and an instrumented bundle writer
that records the study's actual design height. Sequence A(run), B(run),
A(browse) returned A's study ID `4c34742e19f1ae2b` with B's recorded height 900.
The real bundle writer also writes fixed filenames under the supplied folder.
Reproduction script: `/private/tmp/cobra_review_export_cache.py`.

Repair: use study-specific export locations and a validated identity manifest,
or safely detect ownership and regenerate without returning another study's
bundle. Preserve prior outputs. Test A/B/A with one requested export root and
test a deleted or changed bundle. Apply this policy to future adapters too.

This is a scoped integration defect. It does not invalidate the numerical demo
results, nor require restarting the implementation. Automatic hooks remain off.
