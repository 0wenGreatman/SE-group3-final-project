---
title: Admin takedown and account suspension governance
type: feature
created: 2026-11-13
status: done
route: dispatch
baseline_commit: 998edc68b7041cd44e72927efa8037349f92049a
context:
  - C:/Code/SE-group3-final-project-admin-governance/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/prd.md
  - C:/Code/SE-group3-final-project-admin-governance/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md
---
<frozen-after-approval>
## Intent
Implement the user's explicitly authorized next delivery: Admin activity takedown, account suspension/restoration and suspension-related registration handling according to existing PRD FR-004/005/066/068/077. Preserve original workspace uncommitted changes. Work exclusively in C:/Code/SE-group3-final-project-admin-governance on codex/admin-governance based on latest main. Verify before reporting; do not deploy or push.
## Boundaries & Constraints
Always: verified active Admin authorization enforced server-side; reason 1–1000 Unicode code points and explicit confirmation per F24. Owner suspension requires every not-yet-ended owned activity first taken down; only the owner-suspension preparation flow can generate OWNER_SUSPENDED, while ordinary takedown uses OTHER_VIOLATION. No automatic successor or reopening. Suspended members cannot execute valid member operations. Cancel their active registrations/waitlists for not-yet-started activities, release seats only under existing legal rules, preserve ended/check-in/review history. Restoration never restores registrations or events. Preserve original deadlines/registrations during takedown, hide public reviews. Governance notifications follow PRD recipients, deduplication and privacy; don't disclose Owner suspension to participants. Audit actor/time/target/reason/before-after state transactionally; rejected operations have no successful effects.
Never: new report/case management, category management, successor assignment/reopening, favorites, cohost management, announcements, email expansion, changing prototype design, changing PRD, production DB operations, schema.sql DROP execution against existing databases. User requests continuing through implementation/testing, so no redundant approval is required for this scoped work.
## I/O & Edge-Case Matrix
| Scenario | Input/state | Behavior | Error |
|---|---|---|---|
| Admin takedown | Confirmed reason, published event including check-in/ongoing/ended | TAKEN_DOWN, notifications and audit; preserve records and hide reviews | Reject non-admin, missing confirmation/reason, duplicate transition |
| Owner suspension preparation | Owner has unended activities | Admin can take down required activities using controlled owner-preparation flow | No spoofed reason code or half-completed suspension |
| Suspend participant | Future active registrations including check-in-open but not started | Cancel and close related pending requests/offers, legally release seats; block account | Ordinary cancellation cutoff must not prevent administrative action |
| Restore | Suspended member | ACTIVE with audit; no restored registrations, privileges or events | Reject redundant operation and unauthorized actor |
| Migration | Existing cancellation_request missing request_reason/review_note | Add nullable VARCHAR(500) columns; preserve data, rerun safely | Fail clearly without destructive schema reset |
</frozen-after-approval>
## Code Map
- code/backend/app/main.py: FastAPI routes and schema validation; register governance endpoints.
- code/backend/app/service.py: composed services, current active-account check, snapshot/private access, review visibility.
- code/backend/app/hosting.py: event locking and audit patterns; do not reuse cancellation semantics for takedown.
- code/backend/app/registrations.py: close_registration_row, seat_released, settle_event/sweep; ensure takedown deadline semantics and admin handling integrate safely.
- code/backend/app/gaps.py: admin member lookup/correction; extend selected-member data only as necessary.
- code/backend/app/db.py: existing additive migrations already add request_reason/review_note. Verify upgrade from legacy schema, repeat run, and preserve sentinel rows. No production access.
- code/frontend/src/pages/AdminMembers.jsx, repository.js, App.jsx, ui.jsx: existing Admin entry, API adapter and UI patterns; add accessible confirmed governance operations while preserving correction.
- code/database/schema.sql: governance fields and existing constraints; use existing schema whenever possible.
- deploy/gcp/README.md and deploy/app: document migration requirement and verify deployment startup applies migrate before serving.
## Tasks & Acceptance
- [x] code/backend/app/governance.py plus service/main integration: transactional authorized governance operations and bounded selected-target discovery.
- [x] code/backend/app/registrations.py and existing access paths: close suspension relationships without ordinary cutoff, preserve takedown deadlines and history.
- [x] code/frontend/src/pages/AdminMembers.jsx and repository/navigation: complete usable confirmation, reason and affected-event/member UI, privacy and busy/error handling.
- [x] code/backend/tests/test_governance.py and relevant frontend tests: cover matrix plus role/privacy/race/rollback and restoration regressions.
- [x] code/backend/tests migration coverage and deploy/gcp documentation: verify both new cancellation columns, idempotent upgrade and preserved rows, record safe deploy order.
Acceptance: Given latest main, when governance actions execute, then their results match all matrix rows and unchanged workflows pass regression checks. Given original workspace dirty files, when development completes, then those remain untouched. Given local isolated test DB/Mailpit, when tests run, then no real email or production data is used.
## Implementation Notes
Scope authorized by user's repeated request to implement and test. Original workspace retained; sibling worktree created. No intent gaps; irreversible production actions excluded. Read existing PRD precise details rather than inventing business decisions. Technical choices may follow repository patterns.
## Verification
Run backend pytest against isolated disposable local MySQL (tests may reset data; inspect fixture/environment first), frontend npm test and npm run build. Add meaningful frontend/browser integration coverage for governance flow where available. Validate migration old-schema upgrade/rerun and startup packaging. Report exact commands, counts and any unavailable checks.
## Spec Change Log
## Review Triage Log


### Review pass 1
- Blind 1: high, patch — confirmed event→invitee lock in find_invitee conflicts with new suspension target→event locks. Retry only MySQL deadlock-victim transactions, which are rolled back, and verify interleaving.
- Blind 2: low, patch — ACCOUNT_SUSPENDED is absent from Explore closedNote mapping; restored user sees no closure explanation/time.
- Blind 3: medium, patch — preparation mutation can commit before refresh fails; close successful mutation dialog and explicitly allow target reload rather than retrying committed operation.
- Blind 4: medium, patch — authorization is centralized in admin(), but direct route rejection matrix remains untested; add coverage.
- Blind 5: medium, patch — account suspension transaction rollback is untested; inject failure and assert relationships/sessions unchanged.
- Blind 6: medium, patch — multi-event/draft preparation rollback not covered; add exact scenario.
- Blind 7: medium, patch — suspended reset exception lacks regression; verify recovery does not reactivate account.
- Blind 8: medium, patch — add exact notification recipient set/exclusions/privacy test.
- Edge 1: high, patch — save_event allows unpublished TAKEN_DOWN drafts to overwrite status on publication. Explicitly reject that demonstrated state.
- Edge 2: medium, patch — opposite Admin account locks can deadlock; shared bounded deadlock retry addresses same root as Blind 1.
- Edge 3: medium, patch — event_status tests unpublished before stored TAKEN_DOWN, so governance preview mislabels prepared drafts. Preserve terminal state precedence.
- Edge 4: medium, patch — close_at_check_in leaves status PENDING/WAITLISTED and adds closed_result; takedown recipients must exclude closed rows.
- Verification 1: medium, patch — confirmed suspended reset coverage gap, same correction as Blind 7.
- Verification 2: medium, patch — add ongoing/ended registration preservation under suspension, not only under takedown.
- Verification 3: medium, patch — draft-only Owner prerequisite coverage, shared with draft handling correction.

### Review resolution
All review pass 1 findings were patched and verified. No findings were deferred. New MySQL cases cover draft-only/multi-event preparation, rollback, exact notification recipients, direct endpoint authorization, suspended password recovery, ongoing/ended history, bounded 1213-only transaction retry, and deterministic cross-Admin/invitation deadlocks. Browser cases verify recovery after a successful mutation followed by failed refresh, and administrative cancellation history.

### Execution notes
Development uses a separate worktree based on 998edc68b7041cd44e72927efa8037349f92049a. Original workspace changes were not modified. Tests use dedicated local MySQL on 127.0.0.1:3310 and Mailpit, with per-module disposable joinpal_test_* schemas. No real email, production migration, push, or deployment occurred.

