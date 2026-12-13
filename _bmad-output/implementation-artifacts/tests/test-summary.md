# JoinPal Test Automation Summary

## Playwright

The existing Chromium regressions passed 68 of 68 cases. The new AT-01 acceptance scenario passed on local FastAPI and MySQL 8.4 using independent visitor, owner, and member browser contexts.

| Scope | Evidence |
| --- | --- |
| Draft, publish, and public discovery | The owner created and published a Public Auto event and a Public Manual event. The visitor checked search, category OR and deduplication, date, region, type, and sorting. |
| Registration and review | Auto approval and first-place waitlisting worked at capacity. Two Manual applications stayed pending until the owner approved one and rejected the other with a reason. |
| Rejected operations | Owner self-registration, duplicate registration, registration after the event had ended, and unauthorized review returned the expected HTTP statuses and preserved the prior state. |
| Consistency after reload | The owner and members saw the expected statuses, counts, waitlist position, and notifications after reload. |

[Acceptance test](../../../tests/frontend/acceptance/at-01.spec.js) · [Chromium regression report](../../../output/documents/JoinPal-PLAYWRIGHT-REGRESSION-local-20261204-011056-d6ce95.md) · [AT-01 report](../../../output/documents/JoinPal-AT-01-local-20261204-010947-29612f.md)

## IT-05 registration rollback

Six FastAPI and MySQL cases cover failures at the Auto and Manual application writes, the second application notification, the Manual review write, and the review notification. The failure response is HTTP 503. Independent queries check that the failed transaction rolls back, a previous pending application and its notifications remain intact, and retry commits only the expected records. The six new cases and 37 related regressions passed.

[Rollback tests](../../../tests/backend/test_registration_write_failures.py) · [IT-05 run report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261205-212726-c4257f.md)

## IT-14.01 seat release and waitlist reservation

A test-only MySQL trigger rejects the reservation insert after the cancellation transaction closes the approved registration. The API returns HTTP 503. An independent connection confirms that the approved registration, waitlist, notifications, and audit records retain their previous state. A retry creates one valid reservation for the first waitlisted member. A duplicate cancellation returns HTTP 409 and preserves the committed state. The new case and 34 related regressions passed.

[Rollback case](../../../tests/backend/test_registration_write_failures.py#L191) · [IT-14.01 run report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261205-214158-c20673.md)

## IT-08.01 and IT-14.02 manual check-in rollback

A MySQL trigger rejects the audit insert after the request writes a manual check-in. An independent connection verifies rollback of both records and preservation of the existing registration. Retry commits one check-in and one audit record with the same operator and timestamp. Duplicate manual check-in returns HTTP 409, and self check-in returns `ALREADY` with the original timestamp. The new case and 20 related regressions passed.

[Manual check-in rollback case](../../../tests/backend/test_registration_write_failures.py#L270) · [Run report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261205-214806-e8166f.md)

## IT-08.02 and IT-08.03 check-in response loss

The ASGI test wrapper discards the first successful check-in response and raises a client read error. An independent MySQL connection verifies that the self or manual check-in and any required audit are already committed before retry. The test advances the clock by one minute. Self retry returns `ALREADY` with the original time, manual retry returns HTTP 409, and fresh API reads and SQL queries confirm the original result. Both new cases and 21 related regressions passed.

[Response-loss cases](../../../tests/backend/test_check_in_response_loss.py#L46) · [Run report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261205-220501-486c42.md)

## AT-02 restricted event access

Two Chromium tests run against the built frontend, FastAPI, and MySQL. The Private Room case passed twice, covering a leading-zero access code, a separate application, code rotation, and access after reload. The Invitation-only case covered account-bound delivery, refusal of forwarded access, explicit acceptance and application, revocation, notification, and re-invitation. It failed twice because the invitee's API snapshot and reloaded registration page omitted the cancelled registration that remained visible to the owner. The assertions for retaining minimal participant history and denying event detail both remain in the test.

[AT-02 cases](../../../tests/frontend/acceptance/at-02.spec.js) · [Run report](../../../output/documents/JoinPal-AT-02-local-20261205-223709-301e3d.md)

After the FR-038 merge at `a0df635`, both AT-02 Chromium cases passed. The invitee sees their original cancellation and timestamps in a read-only history card on reload. The event detail remains absent from the snapshot, both detail links remain denied, and a new invitation can be accepted. All 11 dedicated integration tests and seven related tests passed.

[AT-02 recheck](../../../output/documents/JoinPal-AT-02-local-20261207-141957-09c1b1.md) · [FR-038 regressions](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-141805-69a33d.md)

## AT-03 availability poll and event drafts

One Chromium acceptance scenario passed against FastAPI and MySQL. Four independent browser sessions covered poll creation with two nonconsecutive dates, two members' reply edits and reloads, creator and Admin aggregates, the error shown when a stale page submits after the deadline, and two separate drafts with the selected times and no registrations. The original poll, replies, and counts persisted. The profile and poll integration file passed all 14 cases. AT-01 also passed through its original runner entry point after the shared test helper change.

[AT-03 test](../../../tests/frontend/acceptance/at-03.spec.js) · [AT-03 report](../../../output/documents/JoinPal-AT-03-local-20261206-232823-808c05.md) · [IT-07 report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-231336-5f1037.md) · [AT-01 rerun](../../../output/documents/JoinPal-AT-01-local-20261206-232554-8335de.md)

## AT-04 check-in and post-event sharing

Three Chromium scenarios passed against FastAPI and MySQL. The public event covered login continuation at mobile width, one self check-in, one cohost check-in with a matching audit record, preserved timestamps on retry, and rejection of ineligible or expired actions. On desktop, the author published, edited, deleted, and reposted a review. Separate Private Room and Invitation-only scenarios confirmed masking for visitors. A first-run trace records a pointer interception on the edit button at 390 pixels. The targeted backend baseline passed 23 cases and the AT-03 regression passed.

[AT-04 test](../../../tests/frontend/acceptance/at-04.spec.js) · [AT-04 report](../../../output/documents/JoinPal-AT-04-local-20261206-234947-21fc09.md) · [IT-08 and IT-09 baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-233436-99dd2f.md) · [AT-03 regression](../../../output/documents/JoinPal-AT-03-local-20261206-234817-b5bd79.md)

## AT-05 account verification and password reset

Two Chromium scenarios passed against FastAPI, MySQL, and Mailpit. They covered sign-up and verification, public Profile fields, an expired email-change link, verified mailbox routing, one-time reset, invalid password confirmation, and revocation of both existing browser sessions. A suspended verified member received a reset email and changed the password, then remained barred from login. Four screenshots document the UI outcomes. All 23 targeted integration cases passed.

[AT-05 test](../../../tests/frontend/acceptance/at-05.spec.js) · [AT-05 report](../../../output/documents/JoinPal-AT-05-local-20261207-143209-7b2c5f.md) · [IT-01 regression](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-142731-0a48dc.md)

## AT-06 cancellations, waitlist offers, and hosting rights

Four Chromium cases passed twice against FastAPI and MySQL. They covered automatic queue offers and reservation protection, a rejected cancellation, background settlement with only SQL polling, manual offers and expiry, and closure at check-in. Hosting actions verified an active cohost's edit, early closure by the creator, and the creator's and successor's rights after a fixture handoff. The successor cancelled an event and created a new draft without copied registrations. All 49 targeted integration cases passed.

[AT-06 test](../../../tests/frontend/acceptance/at-06.spec.js) · [AT-06 report](../../../output/documents/JoinPal-AT-06-local-20261207-144540-950139.md) · [Integration baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-143852-74ff04.md)

## AT-07 favorites, announcements, and notifications

Three Chromium cases passed against the built frontend, FastAPI, and MySQL. They cover favorite persistence and isolation before and after invitation revocation, exactly one announcement per pending, waitlisted, or approved recipient, exclusion of rejected, cancelled, and invitation-only recipients without a registration, and persistent single and bulk notification reads. The owner saw three deliveries and one read after reload. A member and an unrelated host could neither list another member's notification nor change its read timestamp. The first attempt recorded a fixture SQL error before the public announcement case began. After the fixture correction, all three passed, alongside 27 targeted backend integration cases from the baseline run.

[AT-07 tests](../../../tests/frontend/acceptance/at-07.spec.js) · [AT-07 report](../../../output/documents/JoinPal-AT-07-local-20261207-161549-f2a588.md) · [First attempt](../../../output/documents/JoinPal-AT-07-local-20261207-161316-8b98b5.md) · [Integration baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-160916-2271eb.md)

## AT-08 reports, enforcement, and audit

Three of four Chromium cases passed against the built frontend, FastAPI, and isolated MySQL and Mailpit. Closing a review report preserved the original review. A separate confirmed Admin removal preserved its audit and blocked the author from reposting. Disabled categories and reasons remained on existing records and were rejected for new operations. A confirmed Admin birthday correction persisted and its audit stored the changed field name. Ordinary members received HTTP 403 at the corresponding Admin APIs. Missing reasons and confirmations received HTTP 422.

The event report closed without changing the activity, and the separate takedown persisted with a notification and audit. Both full runs reproduced AT-08-01. The original participant's reloaded registration list and `/api/state` omitted the approved registration. The owner could still read that same registration. Both assertions and the reproduction steps are retained. The 36 targeted backend integration cases passed. The initial browser run was blocked by a reserved Windows port and both full runs used port 15185.

Recheck AT-08 after restoring read-only participant access to takedown history. Continue with AT-09's takedown, suspension, nomination, candidate response, and ownership transfer cases before AT-10's independent reopening cases.

[AT-08 tests](../../../tests/frontend/acceptance/at-08.spec.js) · [Rerun](../../../output/documents/JoinPal-AT-08-local-20261207-174015-77c453.md) · [First full run](../../../output/documents/JoinPal-AT-08-local-20261207-173724-987025.md) · [Blocked attempt](../../../output/documents/JoinPal-AT-08-local-20261207-173535-c561b1.md) · [Integration baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-173024-f6fd81.md)

## AT-09 suspension and ownership transfer

Four Chromium cases passed against FastAPI, isolated MySQL and Mailpit. The Admin had to take down the owner's published event and draft before suspending the account. Suspension revoked the session and cancelled approved and waitlisted registrations on other upcoming activities. Restoration preserved those cancellations.

A current cohost accepted a nomination and took ownership of a taken-down event. An eligible member accepted a separate nomination for an open invitation-only event and gained host access on transfer. The cases verified unchanged event schedules and lifecycle states, exact notification recipients, restricted event details, and distinct audit entries. A declined nomination and a nominee who registered after accepting both prevented transfer and sent no success notification. The backend baseline passed 43 integration cases.

The original transfer-and-reopen smoke test remains available through the AT-10 entry point. AT-08-01 remains tracked in issue #64.

[AT-09 tests](../../../tests/frontend/acceptance/at-09.spec.js) · [Final acceptance report](../../../output/documents/JoinPal-AT-09-local-20261207-231147-17cebe.md) · [Integration baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-225346-7d7439.md)

## AT-10 independent reopening and deadlines

All four Chromium cases passed against FastAPI, isolated MySQL and Mailpit. The original owner retained ownership after an incorrect takedown was reversed. A separate successful transfer kept its event taken down until the Admin explicitly reopened it. Reopening retained the event ID, schedule, current owner and applicable registrations. The exact recipients and separate governance audit records were verified.

Missing or invalid reopening decisions were rejected. An ineligible owner and an event at its end time both prevented reopening while preserving the completed transfer. The original registration deadline and early closure remained in effect. Expired waitlist offers stayed closed and their recipients received no reopening notice. All 26 backend integration cases passed, including clock-controlled equality checks for the event end and the offer expiry. The AT-08-01 follow-up remains tracked separately under issue #64.

[AT-10 tests](../../../tests/frontend/acceptance/at-10.spec.js) · [Acceptance report](../../../output/documents/JoinPal-AT-10-local-20261207-232713-b0bb25.md) · [Integration boundary verification](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261207-232910-cf5258.md)

## Person B final acceptance progress

On 2026-12-10, one of the 17 assigned case IDs passed at the local full scale and one failed. Five case IDs are blocked at the acceptance level because they require an isolated cloud target, and 10 still need their local run or backend additions. The first ST-01 attempt failed and is retained. The successful rerun sets the local result.

| Cases | Status | Evidence |
| --- | --- | --- |
| SMK-01–03 | Cloud `BLOCKED` | All three existing checks passed against the local FastAPI build and MySQL. The isolated revision, HTTPS endpoint, and invocation access are pending. [Local preflight](../../../output/documents/JoinPal-SMOKE-LOCAL-local-20261210-212344-081970.md) · [Cloud preflight](../../../output/documents/JoinPal-CLOUD-PREFLIGHT-cloud-preflight-20261210-212754-bd473f.md) |
| SYS-04 | `BLOCKED` | The isolated source instance, backup policy, independent restore target, and access are pending. [Cloud preflight](../../../output/documents/JoinPal-CLOUD-PREFLIGHT-cloud-preflight-20261210-212754-bd473f.md) |
| PF-01 | Local short pilot `PASS`, full measurement `BLOCKED`, cloud `BLOCKED` | On December 11, the short pilot sent all 60 queries and committed both publications. Both full-scale local attempts fell below the planned send rate. The aiohttp rerun recorded 15,380 Windows connection refusals in the retained partial samples. The independent MySQL query counted 1,000 verified members, 200 seed events, and no test publications at stop. The isolated cloud run supplies primary acceptance evidence. [Short pilot](../../../output/documents/JoinPal-PF-01-local-20261211-123700-6935f9.md) · [Full-scale rerun](../../../output/documents/JoinPal-PF-01-local-20261211-123832-e30228.md) |
| ST-01 | PR #77 local regression `PASS` | On December 12, all 1,000 applications returned HTTP 201. MySQL confirmed 100 approvals, 900 waitlisted members, ranks 1–900, unique applications, and 2,000 correctly attributed notifications. P95 was 46.203 seconds. The previous local passing run measured 21.203 seconds. [Regression](../../../output/documents/JoinPal-ST-01-local-20261212-115612-47eb31.md) · [Previous baseline](../../../output/documents/JoinPal-ST-01-local-20261210-213020-803bf8.md) · [First attempt](../../../output/documents/JoinPal-ST-01-local-20261210-212838-9ee037.md) |
| ST-04 | PR #77 local retest `PASS` | The December 12 retest of `73b1419` passed all 12 subcases using the original assertions. The two Auto capacity edits returned HTTP 200 and 400 as expected. MySQL reported no new deadlocks in either race. Both edits had returned 503 with one deadlock each before the fix. [Retest](../../../output/documents/JoinPal-ST-04-local-20261212-115308-436e31.md) · [Failure before the fix](../../../output/documents/JoinPal-ST-04-local-20261210-220522-328794.md) |
| ST-05 | Original local ladder `FAIL` at 100 users | Two of three rounds passed. Round 3 stopped when the 30-second failure rate reached 5.147%. The original ladder has no verified stable tier, and tiers 200–1,000 are `NOT_RUN`. In follow-up measurements on the same app image, three 100-user retests met the thresholds. Three exploratory 200-user rounds stopped during ramp after two consecutive failed health probes, with 130–156 users active. [Exploratory 200-user runs](../../../output/documents/JoinPal-ST-05-local-200-summary-20261212.md) · [Health check diagnosis](../../../output/documents/JoinPal-ST-05-local-20261212-205459-a28240.md) · [100-user retest](../../../output/documents/JoinPal-ST-05-local-100-retest-20261212.md) · [Original 100-user stage](../../../output/documents/JoinPal-ST-05-local-100-summary-20261212.md) · [SQL diagnosis](../../../output/documents/JoinPal-ST-05-local-20261212-180022-067ec7.md) |
| ST-06 | Formal recovery and reconciliation `PASS`, closure rerun `NOT_RUN` | The original ladder's first unstable round, 100-user round 3, recorded consecutive successful probes 6.562 and 30.359 seconds after unload. MySQL writes and notifications reconciled. Recovery probes and reconciliation also passed in all three exploratory 200-user rounds. Closure requires clean-data PF-01/02 reruns. Person A owns PF-02. [Exploratory 200-user recovery](../../../output/documents/JoinPal-ST-05-local-200-summary-20261212.md) · [Original 100-user recovery report](../../../output/documents/JoinPal-ST-05-local-20261212-171059-2671f5.md) |
| UT-09–10, IT-01/06/09/12–14 additions | `NOT_RUN` | Existing tests are listed in plan §§3–4. The requested additional assertions and reruns are pending. |

SYS-01 passed on the designated public deployment on December 8. Recheck on the isolated revision if the final review requires that evidence. [SYS-01 result](https://github.com/0wenGreatman/SE-group3-final-project/issues/65#issuecomment-7518889929)

Person A was asked to confirm the isolated GCP target, access, and test windows. [Cloud coordination in #71](https://github.com/0wenGreatman/SE-group3-final-project/issues/71#issuecomment-7588461050)
