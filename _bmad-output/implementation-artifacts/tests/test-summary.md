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

## AT-03 availability poll and event drafts

One Chromium acceptance scenario passed against FastAPI and MySQL. Four independent browser sessions covered poll creation with two nonconsecutive dates, two members' reply edits and reloads, creator and Admin aggregates, the error shown when a stale page submits after the deadline, and two separate drafts with the selected times and no registrations. The original poll, replies, and counts persisted. The profile and poll integration file passed all 14 cases. AT-01 also passed through its original runner entry point after the shared test helper change.

[AT-03 test](../../../tests/frontend/acceptance/at-03.spec.js) · [AT-03 report](../../../output/documents/JoinPal-AT-03-local-20261206-232823-808c05.md) · [IT-07 report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-231336-5f1037.md) · [AT-01 rerun](../../../output/documents/JoinPal-AT-01-local-20261206-232554-8335de.md)

## AT-04 check-in and post-event sharing

Three Chromium scenarios passed against FastAPI and MySQL. The public event covered login continuation at mobile width, one self check-in, one cohost check-in with a matching audit record, preserved timestamps on retry, and rejection of ineligible or expired actions. On desktop, the author published, edited, deleted, and reposted a review. Separate Private Room and Invitation-only scenarios confirmed masking for visitors. A first-run trace records a pointer interception on the edit button at 390 pixels. The targeted backend baseline passed 23 cases and the AT-03 regression passed.

[AT-04 test](../../../tests/frontend/acceptance/at-04.spec.js) · [AT-04 report](../../../output/documents/JoinPal-AT-04-local-20261206-234947-21fc09.md) · [IT-08 and IT-09 baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-233436-99dd2f.md) · [AT-03 regression](../../../output/documents/JoinPal-AT-03-local-20261206-234817-b5bd79.md)
