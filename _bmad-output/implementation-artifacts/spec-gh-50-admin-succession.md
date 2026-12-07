---
title: 'Issue 50: Owner succession and independent reopening'
type: feature
created: '2026-12-07'
status: done
route: dispatch
review_loop_iteration: 0
baseline_commit: a0df6351619c659625f91d956498f3f66f8b945e
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

Implement Issue #50 against PRD V5.6 FR-073, FR-079, and BR-035. Replace the combined administrative action with separate nomination, candidate response, transfer, and reopening steps.

## Boundaries & Constraints

- Require an auditable transfer basis and authenticated candidate consent. Bind a nomination to its event, candidate, and current Owner. Repeat eligibility and evidence checks at confirmation. Use a qualified active cohost when any cohost serves, and allow an eligible verified member when no cohost serves. Preserve the original creator, event state, and successor-role limits.
- Reopen only a taken-down event before its original end, with an eligible current Owner and an explicit administrative resolution and reason. Preserve IDs, dates, deadlines, valid participation, and independent prior transfer on failure. Settle expired items under the event lock.
- Nomination notices go only to the candidate. Transfer notifies the outgoing Owner, successor, and remaining cohosts. Reopening notifies the current team and eligible registrants. Audit the actions independently and keep private details within existing access boundaries.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
| --- | --- | --- | --- |
| Transfer | Active cohost, or eligible member when no active cohost serves | Nominee accepts and Admin confirms. Only the Owner and successor's cohost seat change | Reject no consent, stale Owner, or ineligible candidate |
| Candidate consent | Another account or repeated response | Only the nominee can respond once. No details access granted by nomination | Deny invalid responses without role changes |
| Reopen | Taken down before end, eligible existing Owner, reason resolved or original decision incorrect | Same event and Owner, original schedule and valid participation | Reject unresolved or ineligible paths and preserve prior transfer |

</frozen-after-approval>

## Code Map

- `code/backend/app/governance.py` and `main.py` contain the existing governance service, locking, audit, and administration routes.
- `code/database/schema.sql` is read by the locked additive migration in `code/backend/app/db.py`.
- `code/frontend/src/pages/AdminMembers.jsx`, `Explore.jsx`, and `repository.js` provide admin actions, member notifications, and API wiring.
- `tests/backend/test_moderation.py`, `tests/database/test_constraints.py`, and frontend browser tests cover existing entry points. Test plan GAP-01 maps to IT-11 and AT-09/10.

## Tasks & Acceptance

- [x] Persist nominations and add the separated authorized API operations.
- [x] Surface admin nomination, confirmation, and reopening, plus nominee accept or decline.
- [x] Update existing regression coverage and validate the normal admin/member path with the isolated MySQL stack.

- Given a member's acceptance and valid evidence, when an admin confirms, then transfer preserves the event state and emits only the transfer audit and recipients.
- Given a taken-down event with an eligible Owner and recorded resolution, when an admin reopens it, then the same event, Owner, dates, and valid participation remain.

## Implementation Notes

- Reuse the existing event version to bind reopening confirmation to the reviewed governance state. Takedown, transfer, and reopening advance it.
- Use the audited takedown explanation in the administrator workflow. Nominee views carry only the nomination and a display title.
- The browser scenario exercises both acceptance IDs through one transfer and reopening journey. Backend integration covers the additional denial and history cases.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Result |
| --- | --- | --- |
| A stale confirmation could reopen a later takedown | high | Bound the confirmation to the event version and tested repeated takedown. |
| The administrator saw the reason code only | medium | Exposed the original audited explanation on the administrator lookup. |
| Reopening locked event before Owner | medium | Changed to account-before-event and verified the current Owner under the event lock. |
| Eligibility could be read from a stale repeatable-read snapshot | false | The configured isolation level is READ COMMITTED and mutation paths hold the candidate and event locks. |
| Settlement and phase used separate clock readings | medium | Reused the same effective time for settlement, capacity, and phase. |
| Invalid authenticated reopening attempts lost their audit | medium | Restored validation inside the authenticated audit boundary. |
| A superseded or deleted nomination could remain actionable in the inbox | medium | Refresh open nominations periodically and show closed status for deleted drafts. |
| Tied notification timestamps could omit a new nomination from the refresh trigger | medium | Trigger refresh when the notification IDs change. |
| Administrator lookup lost prior nomination history after transfer | medium | Return event nomination history and keep superseded rows read-only. |
| Previous combined actions lost the historical audit label | medium | Preserve the label when the historical audit shows an Owner change. |
| Confirmation did not communicate that external evidence must still apply | medium | Show the recorded basis and explicitly require the administrator to verify it before confirming. |
| A later suspension does not exactly match an earlier suspension episode | false | PRD requires current suspension at confirmation and does not bind the decision to an individual suspension episode. |
| Eligible member listing is unpaginated | low | Uses one set-based query without an event row lock. Existing admin lists are unpaginated and the project has no defined paging requirement. |
| Final eligibility and seat-limit refusal lacked direct assertions | medium | Added regressions for registration after consent and combined over-capacity. |
| Audit tests did not assert evidence fields | medium | Asserted the separate transfer basis and reopening resolution. |
| Remaining cohost recipients and canceled activity lacked direct assertions | medium | Added both notification checks and cancellation preservation. |
| Additional alternate scenarios were not covered by a real browser | low | The real browser covers the complete handoff and reopening. Alternative conditions are covered by MySQL integration and UI regression tests. |
| Upgrade documentation quoted the old table count | low | Updated documentation and ran the additive migration twice on a seeded old schema. |

## Verification

- Run the repository's backend, database and frontend tests, Vite build, and targeted Playwright coverage.


**Results**

- Full first pass: 56 isolated backend checks, 295 MySQL/Mailpit integration cases, 32 frontend unit checks, and 5 schema checks passed.
- Final code: 127 affected MySQL/Mailpit cases, 56 isolated backend checks, 32 frontend unit checks, 72 Chromium mock cases, 5 schema checks, and the Vite build passed.
- Final AT-09/AT-10 journey passed through Chromium, FastAPI, and MySQL. Applying the additive migration twice to the previous seeded schema preserved its event and existing transfer record.
