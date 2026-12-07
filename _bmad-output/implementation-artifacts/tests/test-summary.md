# JoinPal Playwright Test Automation Summary

The existing Chromium regressions passed 68 of 68 cases. The new AT-01 acceptance scenario passed on local FastAPI and MySQL 8.4 using independent visitor, owner, and member browser contexts.

| Scope | Evidence |
| --- | --- |
| Draft, publish, and public discovery | The owner created and published a Public Auto event and a Public Manual event. The visitor checked search, category OR and deduplication, date, region, type, and sorting. |
| Registration and review | Auto approval and first-place waitlisting worked at capacity. Two Manual applications stayed pending until the owner approved one and rejected the other with a reason. |
| Rejected operations | Owner self-registration, duplicate registration, registration after the event had ended, and unauthorized review returned the expected HTTP statuses and preserved the prior state. |
| Consistency after reload | The owner and members saw the expected statuses, counts, waitlist position, and notifications after reload. |

[Acceptance test](../../../tests/frontend/acceptance/at-01.spec.js) · [Chromium regression report](../../../output/documents/JoinPal-PLAYWRIGHT-REGRESSION-local-20261204-011056-d6ce95.md) · [AT-01 report](../../../output/documents/JoinPal-AT-01-local-20261204-010947-29612f.md)

## AT-03 availability poll and event drafts

One Chromium acceptance scenario passed against FastAPI and MySQL. Four independent browser sessions covered poll creation with two nonconsecutive dates, two members' reply edits and reloads, creator and Admin aggregates, the error shown when a stale page submits after the deadline, and two separate drafts with the selected times and no registrations. The original poll, replies, and counts persisted. The profile and poll integration file passed all 14 cases. AT-01 also passed through its original runner entry point after the shared test helper change.

[AT-03 test](../../../tests/frontend/acceptance/at-03.spec.js) · [AT-03 report](../../../output/documents/JoinPal-AT-03-local-20261206-232823-808c05.md) · [IT-07 report](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-231336-5f1037.md) · [AT-01 rerun](../../../output/documents/JoinPal-AT-01-local-20261206-232554-8335de.md)

## AT-04 check-in and post-event sharing

Three Chromium scenarios passed against FastAPI and MySQL. The public event covered login continuation at mobile width, one self check-in, one cohost check-in with a matching audit record, preserved timestamps on retry, and rejection of ineligible or expired actions. On desktop, the author published, edited, deleted, and reposted a review. Separate Private Room and Invitation-only scenarios confirmed masking for visitors. A first-run trace records a pointer interception on the edit button at 390 pixels. The targeted backend baseline passed 23 cases and the AT-03 regression passed.

[AT-04 test](../../../tests/frontend/acceptance/at-04.spec.js) · [AT-04 report](../../../output/documents/JoinPal-AT-04-local-20261206-234947-21fc09.md) · [IT-08 and IT-09 baseline](../../../output/documents/JoinPal-LOCAL-INTEGRATION-local-20261206-233436-99dd2f.md) · [AT-03 regression](../../../output/documents/JoinPal-AT-03-local-20261206-234817-b5bd79.md)
