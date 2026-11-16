---
title: Repair cancellation auditing and successor cohost management
type: bugfix
created: 2026-11-14
status: done
route: dispatch
baseline_commit: eecd03c2b342c538a75f9cf081ac84c0d2b5a394
context: []
---
<frozen-after-approval>
## Intent
Repair the user's FR-068 and FR-073 acceptance gaps, retaining all current work. Free cancellation currently commits without actor/action audit. Successor Owners have no usable appointment/removal path for the cohost-management right explicitly granted by FR-073 and PRD's successor-rights table. Implement the necessary shared Owner management path and its existing F11 eligibility rules, not a separate successor-only privilege.

## Boundaries & Constraints
Always use the existing PRD roles, effective-member requirements, stable IDs and F11 confirmation. Preserve one Owner plus at most four cohosts. Appointment must reject the Owner, active cohosts, active PENDING/WAITLISTED/APPROVED participants, any historical check-in, and unexpired OFFERED join invitations. Rejected/cancelled history alone is allowed. Preserve all registrations/invitations, original creator, event times and transfer rules. Owner authority is rechecked under the event lock; lookup returns only selected ID and nickname. Appointment/removal and audit commit or roll back together. Preserve original workspace's three dirty changes; work only in this isolated branch. No push, merge, deployment, production DB calls or real mail.

Never modify FR-019: `hosting.py`, draft-deletion logic, original-creator visibility, or inherited-draft authorization. The known original-creator deletion failure remains assigned to the teammate. Do not add announcements, favorites, global member search, role upgrades, new notifications, automatic participation cancellation, migrations, or a new check-in cutoff for cohost management. Cancelled/down events retain their prohibition. New Owner does not receive original-creator-only rights.

## I/O & Edge-Case Matrix
| Scenario | Expected behavior |
|---|---|
| Successful FREE cancellation, including pending/waitlist withdrawal | Existing cancellation/seat/notification behavior plus one actor/time/event/registration/action audit |
| Refused/repeated cancellation or audit insert failure | No success audit; transaction rollback preserves registration/notifications/offer |
| Original or successor Owner appoints selected valid member | Confirmed operation adds one current cohost and audit, preserving event identity and participation |
| Cohost/outsider/Admin-without-ownership attempts management | Server rejects; private event/member information stays hidden |
| Invalid/ineligible member, duplicate, fifth cohost, fabricated role or missing confirmation | Reject without mutation; generic exact-member refusal; no enumeration |
| Concurrent appointments/removal and participation | Event locking and target-account locking serialize conflicts; bounded deadlock retry; max four and exclusive participation |
| Remove active cohost then reappoint | Soft removal retained in history; authority immediately lost, registration not restored; fresh eligibility check on reappointment |
| Cancelled/down event versus check-in-open/ongoing event | Reject former; no invented time lock on latter |
</frozen-after-approval>

## Code Map
- `code/backend/app/registrations.py`: FREE cancellation branch; add only transactional audit hook.
- `code/backend/app/cohosts.py` (new): strict F11 input, authorized exact-member selection, appointment/removal.
- `code/backend/app/service.py`, `main.py`: mixin and narrow routes; reuse `exact_email`, `current`, `event_locked`, `governance_audit`, `retry_deadlock`.
- `code/frontend/src/CohostManagement.jsx` (new), `repository.js`: selected-ID confirmation and in-place errors with shared controls.
- `code/frontend/src/pages/Hosting.jsx`: only import and mount panel within ManageEvent; leave all draft-list/deletion JSX unchanged.
- `code/backend/tests/test_cohost_audit.py`, `code/frontend/tests/browser/cohosts.spec.js`: new focused regressions. Existing hosting, moderation and registration tests remain intact.

## Tasks & Acceptance
- [x] Add cancellation audit and meaningful rollback/repetition coverage.
- [x] Add Owner/cohost API with locked authority, exact selection, eligibility, capacity and role-history audits.
- [x] Add existing-brand Owner panel with confirm-before-mutate and stable selected member identity.
- [x] Test successor appointment/removal after real transfer, conflicts, refusal, audit failure, concurrency and retained rights.
- [x] Run focused then full isolated MySQL/SMTP and frontend/browser/build verification; inspect actual panel at desktop/tablet/mobile.
- [x] Review diff and confirm FR-019 backend and draft-deletion frontend blocks are byte-identical; local commit only.

Given an allowed free cancellation, when it commits, then exactly one cancellation audit describes its actor, registration and outcome. Given an audit failure, when cancellation/role management attempts to commit, then all related changes roll back. Given an active successor Owner after FR-073 transfer, when managing valid cohosts, then original Owner rules apply without inheriting draft deletion or early-close rights. Given an ineligible candidate or parallel conflicting request, when submitted, then eligibility/unique-team/capacity invariants hold. Given excluded FR-019 work, when this branch is reviewed, then no related function or visibility change is present.

## Implementation Notes
The user explicitly requested completion through tests; this spec records the already-authorized scope. Subagents are prohibited in this side conversation, so implementation and review run inline. Existing PRD/form/UX sections were investigated directly. No unresolved intent questions remain.

## Verification
Use only disposable `joinpal_test_*` databases on local port 3312 and local SMTP. Run backend full suite, frontend unit/browser/build and diff checks. Browser UI tests use mocked APIs and are reported separately from MySQL integration tests. Production remains unchanged. FR-019 remains known outstanding and must not be reported fixed.

Full backend run: 287 passed (254.57 seconds). After collection, one additional duplicate-appointment/removed-authority regression and two unauthorized-read assertions were added; the final focused module passed all 27 tests (22 seconds). These overlap with the full suite and are not 314 distinct tests. The only backend warning is an existing FastAPI/Starlette httpx deprecation. Frontend: 29 unit tests and 56 browser tests passed; Vite production build passed. The production bundle was inspected with the design-taste app inspector and actual screenshots at 1440/768/390: zero findings and zero console errors. Component lint: zero failures/warnings. The component follows existing JoinPal branding; per the single-component rule no style draw or shell redesign was performed. Sample accounts/events are local fixtures only.

FR-019 boundary check: `hosting.py` equals baseline; stripping only the new import and panel mount from `Hosting.jsx` reproduces its baseline text exactly. Original workspace HEAD remains dd49e0b and its deleted hello file plus two untracked documents remain present in Git status. No schema changes are required.

## Review Triage Log

Independent blind/edge-case/verification subagent layers were skipped because this side conversation explicitly prohibits subagents. Direct review covered the complete temporary diff, authorization, target/event locking under READ COMMITTED, transaction rollback, privacy, UI confirmation and pending-operation scope. This is not an independent review.

| Finding | Verdict / route | Resolution and evidence |
|---|---|---|
| Appointment button inside lookup form resubmitted lookup before confirmation | medium / patch | Set explicit `type="button"`; browser test verifies only one preview and no appointment until confirmation. |
| Existing generic hosting audit serializes JSON as a string | medium / patch | The new cancellation hook uses existing native-JSON governance audit without modifying the shared FR-019 hosting module; test checks before/after structures and rollback. |
| New read endpoint could be a MySQL deadlock victim during role changes | medium / patch | Apply the existing bounded transaction retry wrapper to the read operation as well as mutations; no new retry framework. |
| Successor must gain original-creator draft-deletion access | false | PRD successor table excludes that right; original-creator visibility/deletion defect is explicitly assigned to FR-019 and untouched. |

No unresolved finding remains within this change. The known FR-019 acceptance failure remains outside the authorized scope; no claim of repairing it is made.

## Spec Change Log

- 2026-11-14: Corrected disposable database port from the initial planned 3310 to the dedicated container's actual 3312. Functional scope unchanged.
