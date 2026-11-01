---
title: 'PR 5: enforce required database text'
type: 'bugfix'
created: '2026-11-01'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent">

## Intent

Fix the reviewed PR 5 mismatch between the documented database guarantees and
the schema: event titles and report explanations must contain non-whitespace
text. Preserve valid Unicode text, the existing maximum lengths, and partial
event drafts. Verify the schema and relevant constraint boundaries in an
isolated MySQL instance, then update the existing PR through the authenticated
reviewer's account. Merging and submitting a GitHub review are outside this task.

</frozen-after-approval>

## Implementation Notes

- Baseline: `66b02cbc4f5a6d2ed29de8700fde404b08fdbab8` on `db-schema`.
- No unresolved intent choices. Only a disposable database is modified during
  verification; the existing database reset script is not run on a user database.
- Scope: two SQL checks, a standard-library Python/Docker regression runner,
  and README instructions. Existing schema and FORM-1.0 provide the requirements.
- Use a non-whitespace regular expression instead of ASCII-only `TRIM`, so
  tabs, newlines and Unicode whitespace do not satisfy required text.
- Added `.github/workflows/database.yml` to run the same isolated regression
  runner for database PRs and database changes merged to main.
- The regression runner failed on the original schema with 14 accepted blank
  inputs, while schema/seed, valid text and deadline checks passed.
- After adding both checks, all four test methods passed on MySQL 26.10.0.
  They cover blank inserts and updates, NULL, Unicode/emoji length boundaries,
  28 tables, 61 foreign keys, both seed lists, and the 90-minute cutoff.
- Docker test containers were removed after both runs. `git diff --check` and
  workflow YAML parsing passed.
- After the review fix, all four test methods passed again. Separate real-Docker
  probes confirmed cleanup after failure both before container creation and
  after creation with an invalid entrypoint. The reviewer confirmed the fix.

## Review Triage Log

- Low, patched: Docker can create a container and then fail to start it. Cleanup
  was registered too late and could leave that container behind. Register class
  cleanup before creation and tolerate an already absent container; other Docker
  cleanup failures remain visible.
