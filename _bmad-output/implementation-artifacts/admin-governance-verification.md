# Admin governance verification — 2026-11-13

Base: `998edc68b7041cd44e72927efa8037349f92049a` (latest main at branch creation).
Branch/worktree: `codex/admin-governance`, `C:/Code/SE-group3-final-project-admin-governance`.

## Final verification

- Backend `python -m pytest -q`: **220 passed**, one existing Starlette/httpx deprecation warning, 146.36 seconds.
- Frontend `npm test`: **29 passed**.
- Frontend `npm run test:browser`: **24 passed**, 28.9 seconds. These browser tests use mocked APIs; they are not production browser acceptance.
- Frontend `npm run build`: passed.
- `git diff --check`: passed.
- Three independent review lenses completed. All confirmed findings fixed; no deferred findings.

Final logs (ignored local artifacts): `output/governance-final-backend.log`, `output/governance-final-unit.log`, `output/governance-final-browser.log`, `output/governance-final-build.log`.

## Environment and safety

Backend execution used the existing local Python venv with explicit APP_ENV=development, DEV_TOOLS=true, COOKIE_SECURE=false, DATABASE_URL pointing only to 127.0.0.1:3310, and a root credential read in-process from the dedicated test container without printing it. The connection's bootstrap database was mysql; each test module created its own joinpal_test_UUID schema and removed it on completion. Mail transport was forced to local SMTP/Mailpit. No production configuration, database, OAuth token, or real email was used.

The first final-run attempt used an unset APP_ENV, and the next used a nonexistent bootstrap joinpal database. Test fixtures rejected/failed setup before test actions. Correcting the explicit test environment produced the complete passing final run above. Earlier feature-test failures were test fixture mistakes (seed Owner precondition and duplicate cookie domains), corrected before the final run.

## Migration and deployment

Existing `Database.migrate()` already adds nullable VARCHAR(500) columns `cancellation_request.request_reason` and `review_note` when missing. No duplicate migration was added. Real MySQL tests verified both missing, either one missing, rerun idempotence, and preservation of existing rows and values.

`deploy/app/start.py` runs db.migrate() before starting uvicorn. Keep this order. Do not run the destructive schema.sql prologue on an existing database. Validate backup/isolated-copy upgrade before production release. No migration was applied to production and this change was not deployed or pushed.

## Covered governance behavior

Admin authorization, reason/confirmation validation, normal and Owner-preparation takedown, draft publication blocking after takedown, suspension/restoration, legal release of future registrations, ongoing/ended history preservation, check-in preservation, pending request/offer closure, original deadlines continuing during takedown, exact private notifications, audit and transaction rollback, bounded MySQL deadlock-only retries and deterministic concurrent interleavings. UI tests cover confirmation, role hiding, Unicode limits, refresh-failure recovery and cancellation-history text.

Original workspace's uncommitted deletion, HANDOFF.md, and swipe proposal were preserved without modification. Dedicated test containers are stopped after verification and retained for repeat testing; no volumes were deleted.
