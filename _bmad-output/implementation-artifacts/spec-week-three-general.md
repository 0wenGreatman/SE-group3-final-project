---
title: Complete week-three favorites and host announcements
type: feature
created: 2026-11-14
status: done
route: dispatch
baseline_commit: 3e61d3c8af4d1318c88a81c908278bbc4e25e2eb
context:
  - C:/Code/SE-group3-final-project-week-three-general/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/prd.md
  - C:/Code/SE-group3-final-project-week-three-general/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md
  - C:/Users/apple/.codex/skills/design-taste-frontend/SKILL.md
  - C:/Users/apple/.codex/skills/design-taste-frontend/references/app-screens.md
  - C:/Code/SE-group3-final-project-audit-successor/output/gcp-pr28-acceptance/REPORT.md
---
<frozen-after-approval>
## Intent
Complete Guo Shiyan's three week-three general priorities on top of open PR 28. Preserve prior work and the original dirty workspace. User expressly authorizes all three items together with local verification and commit only. Work in C:/Code/SE-group3-final-project-week-three-general on codex/week-three-general. No push, merge, deploy, production connection or external email.
## Existing behavior, gaps and bounded implementation
| FR | PR 28 baseline | Gap | Action |
| --- | --- | --- | --- |
| FR010 | favorite composite user/event table and access checks already exist | No authenticated favorite add/remove or visible UI | Add verified active member's own accessible event association; duplicate requests converge. No client-supplied identity, score or notes. |
| FR011 | Existing activity snapshot and has_access implement current visibility | No personal favorite list | List only this member's currently accessible favorites, never leak title/ID/detail after revoked invitation, changed room privilege or takedown. Recheck current access server-side; preserve history according to existing database model. |
| FR020 | Owner-only exact-member eligibility/confirmed appointment/remove, 4 cohost limit, soft history, audit and concurrency implemented in cohosts.py/CohostManagement.jsx, confirmed in PR28 acceptance | No demonstrated missing appointment workflow | Preserve and regression-test PR28. Do not reimplement. |
| FR021 | host_ids and host views already allow bounded edits, application and cancellation reviews, manual joining offers, manual check-in. Original-only targeted invitations differ from manual offers. Owner-only operations and cohost removal are already enforced. | Announcement missing; verify actual UI + backend path for each existing power and correct only demonstrated gap | Add announcement to authorized owner/cohost host page. Verify removed cohost denial. Never change FR019 draft deletion, visibility, permissions or hosting.py. Do not add any other Owner rights. |
| FR074/F22/BR035 | announcement/notification tables, source key uniqueness and own notification read/list exist | No send/preview and source/time/delivery/read records for event announcement | Implement authorized owner/current cohost confirmation/preview and atomic send; use existing in-app notification/read model. Preserve source/time and authorized host announcement records (N02). |
## Boundaries & constraints
F22 trimmed title 1–100 code points, single line; body 1–2000 plain text with line breaks; system supplies event/sender/time/recipient set. Reject overposted groups/manual addresses/identities. At send time include only distinct event registrants PENDING, WAITLISTED, APPROVED; exclude rejected, cancelled, invitation-only nonregistrants and other events. No email, group picker, edit/delete/schedule or extra product features. Use event lock and a single transaction for announcement+all notifications, fail atomically. Notification existence is delivery; existing read_at is read. A notification never grants event access. Owner and current cohost may preview/send on published events including ENDED. DRAFT, CANCELLED and TAKEN_DOWN refuse both operations. Preserve existing system cancellation notices and host history reads. Baseline production report covers old PR28 only, not new features.
## I/O & Edge-Case Matrix
- Given valid visible public or authorized restricted event, favorite add/remove survives reload and repeated requests; nonmember/invalid member or unauthorized event is rejected. Favorite list of another identity is never exposed on account changes or after access loss.
- Given eligible current owner/cohost, sending an announcement after preview creates one source and one notification per qualifying user based on the commit-time audience; a recipient status change between preview and send takes effect. No partial writes on failure, no success for unauthorized, removed cohost or taken-down event.
- Given only existing cohost authority, edit/review/cancel-review/manual joining/check-in follow existing status limits; preserve all original-only and current-owner restrictions including no FR019 changes. Confirm FR019 source unchanged relative to baseline.
</frozen-after-approval>
## Code Map
Trace service.py has_access/host_ids/event_locked/snapshot/notify, registrations.py decision/manual_offer and notification read API, cohosts.py, domain.event_status, existing favorite/announcement/notification schema. UI Explore.jsx event list/detail, Hosting.jsx management, CohostManagement.jsx, App.jsx nav, repository.js and notifications. EXPERIENCE.md N02 requires preview and record. Keep local page/component changes small, reuse existing styles and approved brand. Inspect actual project source and correct this map if an assumption differs.
## Tasks & Acceptance
- [x] Implement and test FR010/011; refresh and role-switch privacy checks.
- [x] Preserve FR020 and trace FR021 permission paths; implement and test FR074 authorized announcement, fixed audience, concurrency/rollback, retained delivery/read records.
- [x] Apply design-taste-frontend app run, draw --keep palette,type, before/after production render and inspect at 1440/768/390, open images and document limits. No unrelated redesign.
- [x] Focused real-MySQL and browser tests plus build; coordinator does full backend/unit/browser/build, independent review corrections, local commit only. Record per-FR evidence and explicit scope of local verification.
## Implementation Notes
Use dedicated localhost MySQL port 3310 and Mailpit, previously stopped; coordinator starts these. Original venv C:/Code/SE-group3-final-project/code/backend/.venv/Scripts/python.exe. Adapt prior ignored tmp/run-tests.ps1 with cwd to this worktree. Never load original .env. Store screenshots/logs under ignored output/playwright/week-three-general. No data from production. Inform coordinator when source stable for review.
## Verification
Final whole-suite pytest in disposable UUID schemas, npm test, npm run test:browser, npm run build. Evidence in _bmad-output/implementation-artifacts/week-three-general-verification.md. Compare hosting.py with exact baseline and check UI FR019 controls untouched. Do not claim production acceptance.
## Spec Change Log
## Review Triage Log


| Reviewer item | Verdict | Evidence and route |
| --- | --- | --- |
| Blind 1, sibling keys | low | Both siblings used the event ID in the reviewed snapshot. The implementation already prefixes the announcement key. Direct patch verified. |
| Blind 2, send replay | medium | A committed POST returns a fresh source UUID when retried after lost response. Patch by retaining one confirmation identity across retries of the same preview. |
| Blind 3, snapshot cost | medium | The full state refresh iterates private events and re-queries current authorities despite having batched member sets. Patch batched per-visibility eligibility, protecting the history distinction. |
| Blind 4, mobile notification title | medium | The title has no midword wrap and the flex content lacks min-width. A valid 100-character unspaced title can push actions off screen. Patch CSS and test narrow screens. |
| Blind 5, error focus | medium | Network validation sets fields but only renders summary after the inputs without focusing the first invalid field. Patch the existing form. |
| Blind 6, lock test | medium | The test signals the worker before its HTTP request. It can pass under a scheduler that never overlaps the database queries. Patch database-level synchronization. |
| Blind 7, takedown between requests | medium | Newer focused test covers an already taken-down event, but does not preview then take down before send. Patch that existing regression and verify zero writes. |
| Edge 1, sibling keys | low | Confirmed on the staged snapshot, already corrected in the current diff. Same correction as Blind 1. |
| Edge 2, foreign key contention | medium | current(verified=True) locks the recipient user in cancellation before its event, while inserts under the announcement event lock acquire recipient FK locks. Patch only announcement transaction contention with bounded rollback and verify racing operations. |
| Edge 3, confirmation replay | medium | A lost response permits a second UUID/source and therefore a fresh set of deliveries. Same patch as Blind 2. |
| Edge 4, history after authorization loss | medium | Rejected history refresh sets error without clearing records or draft until the unrelated state timer runs. Patch clear on authorization/hidden-resource failure and refresh state. |
| Edge 5, lock test | medium | The HTTP call need not have begun when the other transaction releases its lock. Same test correction as Blind 6. |
| Verification 1, recipient source serialization | medium | Current delivery test queries by notification row ID only, while browser intercept returns no recipient notices. Patch assertions for both serialized APIs plus the real client rendering fixture. |
| Verification 2, database lock proof | medium | Existing assertion only checks final number of recipients. It never demonstrates ownership of the event lock during the membership read. Same test correction as Blind 6. |

2026-11-14: The user resolved the three pending announcement lifecycle decisions. Draft and cancelled events prohibit custom announcements. Cancelled events retain system cancellation notices. Ended events allow custom announcements. Takedown remains prohibited. Apply equally to the current owner and cohosts, with no new post-event cutoff.

Final policy review identified one missing assertion for retained pre-cancellation history. The real cancellation regression now confirms the first delivered announcement remains readable by both host roles, while the second preview cannot be sent and the existing cancellation notification is delivered once. Focused MySQL 18 passed and Chromium 8 passed, with a successful production build and six status comparison screenshots.
