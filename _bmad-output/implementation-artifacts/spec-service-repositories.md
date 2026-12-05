---
title: 'Separate JoinPal service rules from persistence'
type: 'refactor'
created: '2026-12-03'
status: 'in-review'
baseline_commit: 'e47566abd98a0b1ba75b664f4c9b3713ccdae2cf'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent">

## Intent

Separate the business rules and workflow coordination defined in `code/backend/app/service.py` from SQLAlchemy persistence. Keep the existing Service entry point usable by FastAPI, the CLI and the other backend modules. Organize the extracted code around the features students will look for when changing a rule or a query.

## Boundaries & Constraints

Use the isolated team-main checkout starting at `e47566abd98a0b1ba75b664f4c9b3713ccdae2cf`. Cover every method defined in the original service file, including authentication, event access and editing, rooms, invitations, registration, check-in, sharing, notifications, and the aggregate snapshot. Independently implemented methods in the nine existing service mixins stay outside the change. Preserve their shared calling conventions, response fields, errors, transaction boundaries, lock ordering, audit/notification hooks, and public imports. Keep API routes, database schema, deployment and frontend outside this refactor.

## I/O & Edge-Case Matrix

| Scenario | Input or state | Expected behavior |
|---|---|---|
| Registration | Manual approval or last available seat | Same status, capacity accounting and notifications under the event lock. Duplicate applications retain their existing error. |
| Failed write | Notification fails during a transactional action | Roll back that action's writes together. |
| Private access | Wrong room code or forwarded invitation | Existing denial and disclosure rules apply. A failed room-code attempt is recorded before returning the error. |
| Account change | Verified session check concurrent with suspension or token use | Keep the existing account lock and token checks, responses and session invalidation. |
| Snapshot | History, handed-over drafts, restricted events and anonymous viewers | Run the deadline sweep first. Build all related collections in a single repeatable-read snapshot and retain per-viewer redaction. |

</frozen-after-approval>

## Code Map

- `code/backend/app/service.py` defines Service plus helper and demo exports imported by CLI, tests and mixins. Retain runtime dispatch through the instance for shared hooks. Tests patch the clock at `app.service.now`.
- `code/backend/app/domain.py` already owns pure validation and event-state functions. Reuse them. Follow the course's distinction between fetching data and deciding what the data allows.
- `code/backend/app/db.py` provides reflected tables and the engine. Table-based repositories can reuse the current connection. Existing independent rate-limit transactions and full-use-case deadlock retries have distinct boundaries.
- `code/backend/app/main.py`, `cli.py` and the existing service mixins are compatibility consumers. The separately defined `registrations.py` remains an existing feature module.

## Tasks & Acceptance

- [x] In `code/backend/tests/`, record baseline behavior and inspect API, registration, account verification, week-two gaps, governance, moderation and cohost suites. Add focused tests for behavior or architecture the existing suite cannot detect.
- [x] Under `code/backend/app/repositories/`, extract named account, event/room/invitation, participation, notification and snapshot data operations. Return rows, counts or stored identifiers. Keep SQLAlchemy statements, joins, filters and lock clauses together with the relevant data operations.
- [x] Under `code/backend/app/services/`, organize existing workflows by feature. Keep rule decisions visible, reuse existing domain functions and preserve the sequence of database calls when ordering matters. Provide a lightweight way to test rules independently of MySQL.
- [x] In `code/backend/app/service.py`, preserve the constructor, public names, shared methods and behavior of the existing method-resolution order. Confirm that both FastAPI and out-of-scope mixins continue to use the refactored implementation.
- [x] Verify the new boundary and run regression tests on the isolated checkout. Record commands, actual outcomes and environmental limitations.

**Acceptance criteria**

- Given the original service-method inventory, when the refactor is inspected, then every workflow and shared method is accounted for and its SQL is behind named repository operations.
- Given the same API request and database state, when it runs through the existing FastAPI entry point, then response shape, status, side effects and ordering match the baseline.
- Given simultaneous writes or an exception inside a use case, when transaction tests exercise the feature, then capacity, rollback, locking and retry behavior match the baseline.
- Given the extracted business rules, when tested without a database, then decisions can be verified independently of SQLAlchemy queries.

## Implementation Notes

- The facade retains the existing mixin order after the extracted workflow classes. Those classes replace only methods that previously lived directly on `Service`. The extracted workflows share the original transaction connection with their repositories and continue to use the replaceable `app.service.now` clock.
- The original `own_share` helper returned a SQLAlchemy table used only by the update and delete workflows. Those workflows now use the repository to write after the helper checks the locked row. The helper's return value is internal.

## Spec Change Log

## Review Triage Log

| Finding | Verdict and disposition |
|---|---|
| Previously defined constants no longer importable from the facade | Low, patched by re-exporting the original constants. |
| Accepted invitation lookup duplicated across repositories | Low, patched by keeping the invitation repository query. |
| Registration recipients returned as a live SQLAlchemy result | Low, patched by materializing IDs before returning. |
| Revocation state and reason chosen inside persistence | Low, patched by passing both from the invitation workflow. |
| Database-free rule coverage missing | Medium, patched with a database-free reserved-capacity test. |
| Invitation response can mark unrelated notifications read if the source filter is lost | Medium coverage gap, patched with an actual workflow test and two other unread notices. |
| Single-notification read can behave like read-all if the ID filter is lost | Medium coverage gap, patched by asserting another unread notice remains. |
| Mixed snapshot versions under a concurrent review | Medium coverage gap. Isolation and transaction-order checks passed. A dedicated test that pauses a MySQL snapshot between queries and commits a review is absent. |
| Same reset token used concurrently | Medium coverage gap. Existing account and concurrency tests passed. A dedicated simultaneous reset-token replay case is absent. |
| Check-in write followed by a failed audit insert | Medium coverage gap. Concurrent check-in and existing audit rollback tests passed. A dedicated injected failure during the manual check-in audit write is absent. |
| Missing baseline method inventory and SQL boundary evidence | Medium, checked all 50 signatures and 10 facade/workflow files against the baseline. |
| Missing verification outcomes in spec | Low, recorded below. |
| Room code collision between draft writes | Pre-existing race. The uniqueness constraint and original check and write sequence remain. |
| Room code retirement during availability check | Pre-existing race. The original code lookup and event-lock order remain. |
| Room code retirement during verification | Pre-existing race. The original live-code lookup and access write remain. |
| `own_share` helper return shape | Low, only original in-repository consumers used the table to issue SQL. Both now delegate that write to the repository. |

## Verification

From `code/backend`, run `python -m compileall -q app` and `python -m pytest -q`. Use the project's disposable local MySQL/Mailpit test environment for integration cases. Inspect the diff and imports for accidental changes to unrelated modules. Report infrastructure failures separately from test assertions.

- Baseline IP and Gmail tests: 53 passed and 3 failed when Windows blocked hard-link creation. Initial registration, notification and invalid-code regression cases: 4 passed before the refactor.
- Refactored backend: compilation passed, all 50 original service method signatures matched, and the facade and extracted workflow files contain no direct SQLAlchemy execution. Application and test imports succeeded. Deployment packaging already traverses the backend directories recursively.
- Full refactored suite: 62 passed, including 9 focused regression cases. The same 3 Gmail cases failed with Windows hard-link permission errors. All 253 integration errors were setup failures because Windows blocked the local MySQL connection with WinError 10013. The Docker daemon was unavailable.
- At that point the full MySQL suite was blocked. The later desktop run below resolved the environment blocker.
- Windows retest: the Gmail helper now publishes its secured temporary file with Windows' non-overwriting rename operation. All 21 Gmail tests passed, including destination collision handling. The full local rerun had 65 passes and no assertion failures. The same 253 MySQL integration cases still reported socket errors during setup. Restarting Docker Desktop did not make the engine reachable.
- The first December 4 desktop PowerShell run reached MySQL but recorded 253 setup errors because the runner omitted `DEV_TOOLS=true`, which the demo fixture requires. The runner now sets development mode, enables demo tools, permits HTTP test cookies, and uses direct IP handling only in the pytest process.
- The corrected desktop PowerShell run on December 4 passed all 318 backend tests in 286.56 seconds, with zero failures, setup errors, or skips. Docker reported both MySQL and Mailpit healthy. The suite emitted one Starlette deprecation warning about using `httpx` with `starlette.testclient`. Verified against `code/backend/.pytest_cache/windows-local-integration.xml`.
