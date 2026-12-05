# JoinPal Playwright Test Automation Summary

The existing Chromium regressions passed 68 of 68 cases. The new AT-01 acceptance scenario passed on local FastAPI and MySQL 8.4 using independent visitor, owner, and member browser contexts.

| Scope | Evidence |
| --- | --- |
| Draft, publish, and public discovery | The owner created and published a Public Auto event and a Public Manual event. The visitor checked search, category OR and deduplication, date, region, type, and sorting. |
| Registration and review | Auto approval and first-place waitlisting worked at capacity. Two Manual applications stayed pending until the owner approved one and rejected the other with a reason. |
| Rejected operations | Owner self-registration, duplicate registration, registration after the event had ended, and unauthorized review returned the expected HTTP statuses and preserved the prior state. |
| Consistency after reload | The owner and members saw the expected statuses, counts, waitlist position, and notifications after reload. |

[Acceptance test](../../../tests/frontend/acceptance/at-01.spec.js) · [Chromium regression report](../../../output/documents/JoinPal-PLAYWRIGHT-REGRESSION-local-20261204-011056-d6ce95.md) · [AT-01 report](../../../output/documents/JoinPal-AT-01-local-20261204-010947-29612f.md)
