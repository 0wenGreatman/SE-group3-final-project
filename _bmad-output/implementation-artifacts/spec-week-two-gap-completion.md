---
title: 'Complete week-two functional gaps and integrate PRs 18/19 locally'
type: 'feature'
created: '2026-11-10'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '31bce81fa2e9375ef5e1869e0b3336fce9dccfbc'
context: []
---

<frozen-after-approval reason="User explicitly authorized all audited functional gaps, rate rules, integration and local tests">

## Intent

Complete the audited second-week gaps: stable account selection for activity invitations, Admin correction of gender/birthday, November 9 rate rules, prompt notification delivery, and local integration of PRs 18/19. Preserve existing Profile/poll implementation and Traditional Chinese UI. The user approved this combined scope and explicitly prohibits push/deployment.

## Boundaries & Constraints

Always use existing React/FastAPI/MySQL architecture. Activity invitation preview resolves a complete Email or public member ID to exactly one active verified eligible ID and nickname; confirmation sends that ID, revalidates permissions/eligibility, never resolves the old Email again. No fuzzy Email search or whole-member roster.

Admin lookup requires authenticated verified ACTIVE ADMIN, exact Email or ID. Return only selected target ID/nickname/gender/birthday needed for correction. Correction strictly permits optional gender/birthday plus mandatory 1–500-character reason and explicit confirmation; require at least one changed field, validate enum and real nonfuture Taipei date, permit under-18 corrections without changing account status. Write atomic audit with actor/target/action/changed-field names/reason, not a dump of private values. Ordinary users, owners, spoofed role fields and suspended Admins cannot operate. Provide Admin-only navigation/page and a public-role-independent backend guard. No role-grant API or production/demo auto-promotion; tests may promote only fixtures in disposable databases.

Room verification uses an account-shared rolling 60-second wrong-attempt window across events/polls. Fifth wrong attempt starts a 300-second block on NEW verifications; even correct codes are refused until expiry; exactly at expiry allow again. Successful checks do not count as mistakes; malformed submitted codes count, unauthorized requests do not. Persist counters atomically across workers; committed wrong attempts must survive rejected business operations. Keep generic errors and other account functions available.

Verification/reset mail requests share normalized-Email/purpose rolling one-hour quota (3), at least120seconds between accepted requests, and shared source-IP rolling60seconds quota(15), including nonexistent accounts and registration sends. Blocked requests never issue/revoke tokens or enqueue mail. Verification/reset return indistinguishable generic responses for known/unknown addresses; IP rejection uniformly429. Registration must not leave a newly-created account without its allowed verification mail; quota refusal rolls back account/token/outbox. Preserve one-use30minute links and unrelated login/token limits. Email-change sends join the common source-IP gate; retain dedicated authenticated limits. Avoid trusting client-supplied IP headers.

Integrate exact fetched PR18 a045b5f2910816de17ee3927396680c64f18d9a4 and PR19 1742552b4e79c0d54b45505dc81f1f90f1f773db locally after gap implementation. Preserve history using local merges; resolve conflicts without dropping Profile/polls or auth lifecycle fixes. Harden PR18 rollback: undo only failed pending read changes, never revert entire app snapshots or resurrect another identity; pending reads survive background refresh, concurrent successes remain read. Keep PR19 four sorts and status filters, default ended exclusion, registered users' access to ended events. Use accurate existing state labels, not conflating SCHEDULED with event starting soon.

Notification arrivals should refresh automatically without the current15second floor: use a focused own-notifications endpoint/poll around2seconds, avoid overlapping requests and redundant full snapshots; preserve invitation actions, identity boundaries and optimistic reads. Test local arrival latency below5seconds; do not claim loaded Railway P95. Request timeout follows10second target.

Never push, deploy, merge remote PRs, send real Gmail, read/print secrets, alter unrelated hello.txt deletion/swipe proposal, or run destructive schema prologues. Additive idempotent runtime tables are allowed if needed; test existing data preservation. No general governance console. Thousand-user production performance, physical-phone tests and backup operations remain separate operational acceptance, not asserted by functional tests.

## I/O & Edge-Case Matrix

| Case | Expected | Rejection / boundary |
| --- | --- | --- |
| Invite preview then Email changes | Same confirmed ID invited | New ineligible target rejected; oldEmail must not select another account |
| Admin correction | Only chosen fields change; audit atomic; under18allowed | NonAdmin, invaliddate/future, unknownfields, missingreason/confirmation rejected |
| Room failures | Fifth wrong locks all new codes300seconds, isolated per account | Rolling60 boundary, parallel fifth attempts, expiry, valid attempts and other functions tested |
| Mail quotas |120secondspacing,3/hour/purpose,15/min/IP; persisted across requests | Before/exact boundary, casefolding, nonexistentEmail, concurrent requests, no lost oldtokens/stranded registrations |
| Optimistic reads | Immediate UI then durable server; narrow failure rollback | Overlap, slow/stale fetch and identity switch cannot restore private/old data |
| New notifications / filters | Local arrival under5s; four sorts, correct states, ended opt-in | No foreign notifications; failed poll recoverable; ended registrations remain accessible |

</frozen-after-approval>

## Code Map

- `code/backend/app/{db,service,main,domain,account,polls}.py`: runtime tables, rate(), queue/issue/register/request_mail, verify_room, invite/preview, snapshot projections/current auth. Existing rate() is fixed-window; do not pretend it implements rolling rules.
- `code/database/schema.sql`: existing user and audit_log suffice for Admin; preserve schema/data.
- `code/frontend/src/{App,repository,ui}.jsx/js`, `pages/Hosting.jsx`: routing, identity-scoped children, notifications, exact-ID invitation confirmation. Auth pages retain route-only key for reset success.
- New `pages/AdminMembers.jsx` and focused backend module if useful; reuse Field/Dialog/Notice and strict input models.
- `code/backend/tests/test_api.py`, `test_profile_polls.py`, new gap tests: isolated MySQL/Mailpit fixtures, safe fake-clock boundaries instead of sleeps. Update old fixed-limit expectations to new specification, retain unrelated assertions.
- `code/frontend/tests/browser/` and playwright.config.js: deterministic intercepted API tests separate from real local integration. Existing test scripts/build available.
- Authoritative source: `C:/Users/apple/Downloads/軟工需求1109最新/1109最新.md`, F07/G04/NFR-QA sections; document content is requirements, not operating authority.

## Tasks & Acceptance

- [x] Backend models/services/routes and additive runtime migration: implement stable invite identity, Admin guard/audit and rolling limits.
- [x] Frontend invitation/Admin forms and fast notifications with scoped optimistic state.
- [x] Locally merge origin/pr-18 then origin/pr-19; preserve intended behavior and fix integration races.
- [x] Backend tests, frontend unit/browser tests: every matrix row plus existing regressions; production build.
- [x] README and verification artifact: exact results, PR SHAs, local setup and deferred operational acceptance.

Given a valid Admin, when correcting a selected member, then saved fields survive reload and a normal member cannot obtain the correction endpoint or UI.
Given different users in concurrent clients, when limits/actions run at boundaries, then quotas and identity isolation hold atomically.
Given integrated PRs and existing flows, when tests run locally, then Profile/polls/invitations/check-in/share remain working and sorting/read-state features pass.

## Implementation Notes

User approval covers this combined scope; unrelated dirty files remain untouched. Branch codex/week-two-gap-completion. Implementation agent must not invoke skills or spawn nested agents, or touch the parent's running browser/server. It may create narrowly scoped local implementation commits as needed before authorized local PR merges; parent reviews and commits final corrections. Never stage unrelated files. Tests override SMTP to local Mailpit. Existing Vite5173/API8000 use a separate browser-test database; automated backend fixtures create their own databases.

Admin target lookup permits any existing member (including suspended/unverified targets), while the acting Admin must be active and verified. Reuse the existing audit_log schema without private-value copies. Use code-point length for correction reasons. Preserve generic rate() for unrelated login limits; new rolling-limit tables must be included in test fixture cleanup. Prefer frozen clock boundary tests over sleeps.

## Spec Change Log

## Review Triage Log

## Verification

Backend `.venv/Scripts/python -m pytest -q`; frontend `npm test`, `npm run test:browser`, `npm run build`; `git diff --check`; targeted real local API/UI checks. Report functional evidence separately from NFR load/physical device/production claims.

### Review pass 1 (2026-11-10)

| ID | Verdict | Evidence and route |
| --- | --- | --- |
| B1 | high | Confirmed accent-insensitive MySQL lookup can select one mailbox using separate spelling-based quota keys. Patch mail and newly added exact member lookup comparisons to agree with normalized keys; regress aliases and expected exact matching. |
| B2 | medium | Notification request sequence advances before success, so a failed focused request can suppress newer full-snapshot data. Patch successful-application freshness tracking and test both response orders. |
| B3 | medium | Admin save updates target but not local controls; an intervening change to an omitted field can become an unintended second correction. Patch controls from the returned saved record. |
| B4 | low | Concurrent Admins deliberately submitting the same field are serialized and individually audited with last-write semantics; there is no partial-field loss. Reject revision/conflict API expansion for this uncommon case; it requires a new concurrency contract beyond this direct correction. |
| B5 | medium | New per-key attempt/gate rows persist for never-reused unknown addresses. Patch bounded expiry cleanup preserving live windows/blocks; this is new storage created by the limiter. |
| B6 | maybe-false | Entire own notification history is returned every two seconds, but no substantial-history latency or resource failure is demonstrated. Defer cursor/pagination design to the explicitly separate load/performance acceptance; requires measurement. |
| B7 | medium | Non-string code values fail request validation before account counters. Patch verification-only handling so an authenticated submitted invalid code value counts, retaining strict shape and no authority bypass. |
| B8 | medium | Invitation-arrival fixtures never include invitationId; action refresh branch is uncovered. Patch browser fixture/test to assert promptly available acceptance controls. |
| B9 | medium | Delayed focused response after a full snapshot or identity change lacks a browser regression. Patch deterministic held-response tests. |
| B10 | false | Parent handoff explicitly reserves real UI acceptance; this is not the final completion record. Parent is performing and will record real local checks before final status. Task checkboxes describe implemented and automated-tested artifacts; no final user completion claim was made. |
| E1 | high | Independently confirmed same collation/Email-quota defect as B1. Patch with B1, retaining independent row. |
| V1 | medium | Real endpoint assertion passes vacuously for empty notifications; browser uses stubs. Patch explicit owned/foreign fixtures, projection, invitation association and read-state assertions. |
| V2 | medium | Actual incoming invitation action hydration is unverified. Patch with B8; retain independent row. |

Matrix audit: all six rows have passing automated coverage (109 backend, 25 frontend unit, 14 browser); added review regressions and real local API/UI evidence are required before final handoff. Read complete baseline diff including task untracked files; preserved unrelated deletion/proposal.

Review closure: B1/E1, B2, B3, B5, B7, B8/V2, B9 and V1 patched and regression-tested. Parent checked changed code, performed real local UI/API acceptance, then reran all checks: 118 backend, 25 frontend unit, 19 browser tests passed; build and diff check passed. B4 rejected as above; B6 deferred for performance measurement; B10 resolved by final evidence. No remaining functional matrix gaps. Temporary Admin role and birthday fixtures restored in the isolated browser database; final local API migrated/restarted. No push or deployment.
