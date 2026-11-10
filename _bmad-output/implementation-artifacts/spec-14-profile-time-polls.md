---
title: 'Account identity, Profile, and time-poll flow C'
type: 'feature'
created: '2026-11-10'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'f2b62730538a0bb87347820949ec7c348d396ddd'
context:
  - 'C:/Code/SE-group3-final-project/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md'
---

<frozen-after-approval reason="User explicitly approved this sequence and implementation before tool setup">

## Intent

Fix issue #14, complete FR-002 Profile, then implement FR-043–049 / UJ-5 time polling and issue #10 publication confirmation. The user approved keeping this whole sequence and requested testing. Preserve existing React styling and Traditional Chinese UI. A When2meet-like grid enables selecting availability; group statistics follow JoinPal privacy rules.

## Boundaries & Constraints

**Always:** Use Python/FastAPI, existing MySQL tables and authenticated APIs. Implement account work before poll work. Verify token identity independently of current browser session; explicitly distinguish another account's verification without logging into that account. Profile exposes nickname (1–30), optional biography (100) and city only; real name edits are private. Gender/birthday are read-only with Admin guidance. Email changes require current password, a unique different new email and a single-use 30-minute link; retain old email until verification, recheck uniqueness transactionally, notify old address, invalidate password-reset links. Resending supersedes pending changes; password reset revokes pending email-change links. Members cannot edit roles or other users.

Polls accept 1–5 distinct dates, each one same-day half-hour-aligned range, including 24:00 as endpoint; timezone Asia/Taipei. Opening validates all fields with a future deadline; no server poll drafts. Public, private room and account-bound invitation access are supported. Private room codes share the existing permanent activity/poll namespace. Invitation-only opening requires at least one valid invitee. Once open, only title/description can change. Creator may answer. Empty confirmed replies count as answered. Deadline blocks all reply writes. Only creator/Admin see aggregate per-slot counts and a separate respondent list; never others' raw slots or name-to-slot mapping. Ordinary users see their own selection only, enforced in API responses. Only creator after deadline may choose one continuous candidate interval and create a new activity draft with source_poll_id and selected time. Repeated conversions create distinct drafts; responses never become registrations. Publish uses an information confirmation step and server revalidation.

**Never:** Change or seed production, deploy, send real Gmail, push, alter unrelated dirty files, merge pending PRs #18/#19, or build a general Admin console. Reuse local Mailpit for tests; never print .env/secrets. Admin aggregate access is part of polls even though general Admin UI is not. Prefer existing schema; any unavoidable migration must be non-destructive.

## I/O & Edge-Case Matrix

| Scenario | Input / state | Expected behavior | Failure |
| --- | --- | --- | --- |
| Verification | Session A, valid token B | Verify B only, identify mismatch, retain A until explicit logout | Invalid/expired/reused token rejected |
| Profile | Self valid public/private edits | Persist permitted fields, public projection excludes PII | Foreign/privileged/invalid fields rejected |
| Email change | Correct password and unused address | Old email works until verification; old address notified | Wrong password, collision, superseded/reset-invalidated/expired token rejected |
| Poll creation | Valid dates/access/deadline | Stable half-hour slots, immediate opening | 0/6 dates, bad range/code/invitee/deadline rejected |
| Reply/privacy | Own selection or explicit empty response | Replace own reply; aggregate only to creator/Admin | Foreign slots, foreign identity, deadline and unauthorized results rejected |
| Conversion | Creator, closed poll, continuous candidate range | New draft each time with correct times/source, no registrations | Early, non-creator/Admin-only or invalid interval rejected |
| Publishing | Complete event form | Confirmation preview before mutation, editable return | Server revalidates final submission |

</frozen-after-approval>

## Code Map

- `code/backend/app/service.py`: token `consume`, `current`, `public_user`, `snapshot`, room-code access and activity transactions. Reuse lock ordering, outbox, hash helpers; do not expose database rows wholesale.
- `code/backend/app/domain.py`, `main.py`: strict input models, validation, API registration and CSRF/throttle patterns. Extract focused account/poll modules if useful.
- `code/database/schema.sql`: user bio/city, EMAIL_CHANGE verification, time_poll/poll_date/poll_slot/poll_response/availability/poll_invitation, shared room_code and event.source_poll_id already exist. Never execute schema's destructive prologue on existing data.
- `code/frontend/src/pages/Account.jsx`: currently treats verification success as current-session success; return structured verification context. `App.jsx` owns snapshot/router; `repository.js` owns fetch; `ui.jsx` supplies Field/Dialog/Notice.
- `pages/Hosting.jsx`: event editor and publish action; `pages/Explore.jsx`: room entry and host display; `pages/Board.jsx`: host public identity. Add Profile and Polls pages and focused grid styles.
- Existing prototype profile-recovery.js/poll-sharing.js are references only, not production adapters. Do not copy their mock state or historical workflow instructions.
- `code/backend/tests/test_api.py`: isolated random MySQL + Mailpit fixtures, per-test rate clearing. Frontend `tests/flow-a.test.js` is domain testing, not HTTP evidence.

## Tasks & Acceptance

**Execution:**
- [x] `code/backend/app/{domain,service,main}.py` and focused modules: identity-aware verification, Profile and email changes; preserve auth safety and existing API behavior.
- [x] `code/frontend/src/{App,repository}.jsx/js`, `pages/Account.jsx`, new Profile page: account UI, public projection and explicit mismatch handling.
- [x] `code/backend/app/` focused poll models/service/routes: full access, aggregate privacy, replies, locks/deadline and draft conversion using existing schema.
- [x] `code/frontend/src/pages/Polls.jsx`, grid module/styles, routing/repository: create/list/detail, accessible point/drag half-hour grid, explicit save/empty confirmation, creator/Admin results, invitations and conversion; room entry routes to event or poll safely.
- [x] `code/frontend/src/pages/Hosting.jsx`: review-before-publish screen with final validation and return-to-edit.
- [x] `code/backend/tests/` and `code/frontend/tests/`: meaningful regressions for every matrix row, including independent clients and unauthorized payload inspection.
- [x] `code/backend/README.md` and implementation verification report: actual results, setup and remaining limitations, without claiming production deployment.

**Acceptance Criteria:**
- Given two logged-in identities, when a verification link for B is consumed under A, then B alone is verified and the UI explicitly offers the correct next action.
- Given an ordinary participant and creator/Admin, when each requests the same poll, then only self slots are returned, with aggregate/list available solely to managers and no individual mapping in any manager payload.
- Given a completed poll, when the creator selects a valid interval twice, then two editable activity drafts carry exact Taipei times and no participant registrations.
- Given valid forms and local services, when browser users complete Profile and C workflows, then reload preserves server data and final publish requires confirmation.

## Implementation Notes

- User authorized the entire sequence and local testing before the tool issue; no renewed scope approval is required. No external mutations are part of this run.
- uv 0.13.6 exists in backend .venv; prefix that Scripts directory to PATH for workflow invocations.
- Work on codex/profile-time-polls. Preserve existing deleted code/database/hello.txt and untracked swipe-discovery proposal.

## Spec Change Log

## Review Triage Log

Three independent context-free reviewers examined the same unified diff. Edge-case reviewer reported no confirmed findings. Blind review and verification review were triaged individually:

| Finding | Verdict | Disposition / evidence |
| --- | --- | --- |
| Account-specific poll data survives cross-tab identity refresh | High | Patch component identity boundary and stale async completion; add browser identity regression. Route remount alone does not handle identity changes. |
| Profile retains previous account values after identity refresh | High | Same identity boundary patch; browser regression verifies private name is replaced. |
| Metadata save discards unsaved availability | Medium | Preserve selection on metadata/results refresh. |
| Modal errors rendered behind inert dialog | Medium | Render errors inside active dialog and verify rejection. |
| Touch pan cancels gesture after selection changed | Medium | Restore gesture base on cancellation/blur; synthetic browser cancellation coverage, not physical-device claim. |
| Manager cannot refresh other members' results in place | Medium | Add explicit refresh without replacing own unsaved selection. |
| Create endpoint bypasses invitee Email lookup rate | Medium | Only resolved IDs accepted by create, batch validation and throttle; no invented total invitee cap. |
| Poll listing loads all rows with per-row queries | Low | Deferred scalability work. Existing course-sized listing retained; document no pagination. No authorization bypass in returned projection. |
| Publish preview focus is lost | Medium | Focus preview heading and restore publish control on return. |
| No actual rendered interaction regressions | Medium | Add executable browser tests separate from existing helper/API tests. |
| Empty-reply confirm/cancel persistence not tested in UI | Medium | Parent real IAB verified saved 1 slot survives cancel+reload, confirmation saves 0 slots and counts respondent; add automated regression. |
| Mouse rectangle and Space not verified in component | Medium | Parent real IAB verified drag and Space with persisted reply; add rectangle shrink/keyboard regression. |


### Patch re-review

- Medium: the initial global identity key would remount the password-reset success view when reset revokes the session. Scope identity remounts away from AuthPage; add regression.
- Medium: Escape could natively close a busy modal while React retained open state. Prevent native cancellation and let the controlled onClose handler determine dismissal; verify failed-save recovery.
- Medium: stale conversion/decline continuations could navigate after identity change. Apply request scope guards before navigation; reviewer confirmed guards added.

## Verification

- Backend `.venv/Scripts/python -m pytest -q`: all existing and new tests, local disposable MySQL databases and SMTP Mailpit only.
- Frontend `npm test` and `npm run build`: pass with locked dependencies.
- Browser: identity mismatch, profile save/reload, poll create/reply/manager aggregate/closed conversion, draft publish confirmation. Use local test fixtures for cutoff transitions; no production mutations.
- `git diff --check`: clean; targeted secret/path check before any future commit.

### Final verification result

2026-11-10: all execution tasks and acceptance criteria passed. Complete backend suite: 82 passed (70.11s); frontend domain tests: 21 passed; Chromium browser regressions: 7 passed (17.1s); production build and diff whitespace checks passed. Real ChatGPT built-in browser results are recorded in verification-14-profile-time-polls.md. Reviewer follow-up defects were fixed and covered by the final browser run. Only poll-list pagination remains deferred as a scale concern, with no outstanding correctness finding. General Admin management and physical-device drag are outside this delivery. Local servers use the isolated browser-test database and Mailpit. No production changes or push.
