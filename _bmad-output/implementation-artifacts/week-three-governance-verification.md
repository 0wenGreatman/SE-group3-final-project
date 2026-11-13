# Week-three governance completion verification

Date: 2026-11-13. Implementation, independent review corrections and final regression complete. No production deployment, migration, email, push or merge was performed. Original workspace changes remain untouched; work is on codex/admin-governance from checkpoint c7a3c08226edf8810037dc32809d58e20256c895.

## Requirement evidence

| Requirement | Implementation and evidence |
| --- | --- |
| FR060 / FR064 | Visible event/review report dialogs, fresh applicable active reasons, verified-member checks, exact single target and Unicode limits. Review reporting follows board visibility, returns only report ID. Real-DB privacy/validation tests and mocked browser submission tests. |
| FR065 | Admin case list/filter and handling dialog; status, verdict and handling note persisted. Closed cases require verdict/note; no implicit takedown, suspension or removal. Audit rollback test. |
| FR061 | Confirmed admin soft deletion with reason; preserves review identity and scores/history, blocks repost and editing of the removed review. Includes previously self-deleted review tombstones and rollback on audit failure. |
| FR067 | Stable-ID category/reason create/edit/disable, unique trimmed names including disabled rows, applicable targets; consumers use server options and retain disabled historical references. Rename followed by migrate preserves renamed seed identity. |
| FR073 | Existing eligible cohost selection, reason/confirmation, locked atomic transfer/reopen, original times and creator preserved, original-deadline settlement while down, expired offers not revived, notification deduplication. Six lifecycle phases, refusal/race/rollback and limited successor rights tested. |
| FR068 | New handling, review removal, category/reason creation/edit/disable and succession write before/after governance audits. Failed/rejected succession writes separate FAILED evidence after rollback. Prior member correction, suspension, preparation, event takedown, cancellation-decision and force-cancellation audit regression retained in existing governance suite. |
| FR004 / FR005 / FR066 / FR077; BR002 / BR003 | Existing governance suite passed 28 tests; full suite retained prior flows. Successor cannot extend registration deadline or delete inherited draft; can repeat/cancel without changing original creator. |

## Automated verification

Dedicated MySQL at 127.0.0.1:3310; bootstrap database `mysql`, explicit `APP_ENV=development`. Ignored `tmp/run-tests.ps1` reads only the dedicated container password in-process. Each test fixture uses its own temporary database.

| Command / scope | Result | Log |
| --- | --- | --- |
| `tmp/run-tests.ps1 -Tests tests/test_governance.py` | 28 passed | Execution output (prior focused run) |
| `tmp/run-tests.ps1 -Tests tests` | **244 passed**, 189.53s; one existing Starlette deprecation warning | output/final-backend.log |
| `tmp/run-tests.ps1 -Tests tests/test_moderation.py` | 24 passed, same warning; review-focused run | output/review-backend-focused.log |
| Frontend `npm test` | **29 passed** | output/final-unit.log |
| Frontend `npm run test:browser` | **33 passed**, 41.5s | output/final-browser.log |
| Frontend `npm run build` | Passed, 2.32s | output/final-build.log |
| Design lint, Moderation/AdminMembers | 0 FAIL / 0 WARN | output/completion-lint.log |

These final full runs followed every review code/test correction. No source changes followed the passing run; only evidence and deployment instructions were finalized. Earlier fixture/assertion failures were corrected and are superseded by these results. Three independent review layers were triaged individually in the spec; all accepted findings were patched and verified, with no unresolved accepted code finding or deferred implementation.

## Production visual evidence

Read full design-taste-frontend SKILL and app-screens reference before implementation. Before inspection: `.taste-skill/before`, production bundle, 1440/768/390, all six images opened; 0 FAIL / 1 WARN (existing disabled control contrast 4.4). Draw: Accent ladder, seed **448410218**, smb-admin list/settings/detail, `--app --keep palette,type`; `.taste-skill/direction.json`.

Existing-brand allowance: retain sage palette, Instrument Sans Variable / Noto Sans TC, shell/sidebar and pill buttons. No inspect `--allow` suppression. Dealt statistics/chart compositions were omitted because PRD supplies no usage metrics; actual cases/options/forms carry the screen content.

First after-inspection: reports/reopen 0 FAIL / 0 WARN, options 0 FAIL / 1 WARN (desktop unused strip). Opened all 18 images. Look-fix compacted desktop option rows, made current tabs explicit, separated governance/member sections and darkened disabled-control text. Final production inspections at all three widths each report **0 FAIL / 0 WARN**:

- `.taste-skill/final-reports` and `output/completion-inspect-reports.log`
- `.taste-skill/final-options` and `output/completion-inspect-options.log`
- `.taste-skill/final-reopen` and `output/completion-inspect-reopen.log`

All 18 final fold/full-page images opened individually. Additional eight desktop/mobile case/option/reopen dialog and mobile empty/error screenshots opened under `output/playwright/governance-completion/`. Actual form controls were exercised and page scroll captured. Server 5196 serves the production bundle with synthetic API fixtures, not a real deployment.

App-screen critique after look-fix:

1. Titles immediately identify cases, options or member/event governance; actual rows/forms dominate, without invented KPIs.
2. Shared content edges remain aligned; compact option columns remove the initial desktop dead strip; mobile rows stack without clipping.
3. Sage accent remains on actions/current navigation; original font appears throughout.
4. Two displayed case rows match the two-case count; filtered empty count is zero. No invented ratios/totals.
5. Empty queue clearly says zero cases and provides a separate empty message; disabled historical options are labeled.
6. No charts/legends were needed. Form labels and action labels do not collide at inspected widths.
7. Mobile navigation folds into the existing menu; forms stay readable and scrollable, including successor confirmation.

## Review notes and limits

- Deploy additive `report.handling_note` migration **before** starting updated server. Migration is idempotent; old report rows and existing cancellation-request upgrade are preserved by tests.
- Real-DB API tests and mocked browser/visual tests are separate; no real-browser-to-real-DB production acceptance claim.
- Existing event lookup exposes raw `TAKEN_DOWN`; no functional restriction depends on that display text. Initial case-load error/loading ambiguity was corrected during review.
- Succession follows PRD's three explicit conditions: `OWNER_SUSPENDED` takedown reason, before original end, eligible existing cohost. It does not add an extra requirement that the former Owner remain currently suspended; an independent account restoration does not automatically reopen the event. Tests exercise prepare then suspend.
- Failure evidence depends on database availability; no system can durably record its failure audit to an unavailable database.
- This covers the approved high-priority governance completion only; general-priority items outside this spec remain out of scope.
- Dedicated MySQL/Mailpit containers were stopped after final verification and retained for reuse. Dedicated visual fixture process was stopped; ports 5195/5196/5197 have no task listeners. No volumes, production resources or original workspace files were deleted.

## Independent-review corrections

- Draft editor displays existing disabled categories with the disabled label until removed; they disappear after removal and cannot be reselected. Publish validation still rejects retained disabled draft selections. Published retained categories remain available. Browser regression also reaches publishing preview with a new non-seed active category and excludes newly disabled choices.
- Case details now display stable case/target IDs, review rating (including rating-only reviews), created/handled timestamps in Taiwan time and handler ID. Initial load failures no longer display a simultaneous loading caption. No reporter personal data was added.
- Failed reopening audit now records `observedAfterFailure` and explicitly says only this attempt committed no change; it no longer claims the original owner/status remained unchanged across concurrent transactions. Concurrent failure assertion checks observation of the successful replacement owner.
- Added candidate lookup/reopen refusal coverage for active registration, historical check-in and unexpired offer, preserving owner/status. Per review correction, no extra same-event edit prohibition was added to retained replacement reviews.
- Focused final: **24 backend passed** (`output/review-backend-focused.log`, 26.40s); **9 browser passed** (`output/review-browser-focused.log`, 12.2s); production build passed (`output/review-build.log`). Full regression is delegated to coordinator.
- Final rebuilt production reports list inspected at 1440/768/390: **0 FAIL / 0 WARN**, `.taste-skill/review-reports-list`, `output/review-inspect-reports-list.log`; all six images opened. Case-dialog inspection `.taste-skill/review-reports` also opened all six images: raw inspector reports two overlay-specific findings (existing dialog shadow and deliberately obscured background title). These are the existing real modal, not a grounded panel or accidental text overlap; retained the original modal design and did not suppress the raw findings. Scrolled-dialog screenshots confirm the bottom actions are accessible.
- Additional production captures at all three widths, each opened: `output/playwright/governance-completion/review-case-scroll-{width}.png` and `review-editor-{width}.png`. Metadata, rating, form actions and removable disabled category labels remain readable without horizontal clipping. Palette/type unchanged. Fixture SVG MIME was corrected before final editor captures.
- Review fixture server on 5197 was stopped at cleanup after verifying its process command matched the dedicated visual-review-server.mjs; previous 5195/5196 were already stopped.

## FR068 evidence across existing work and this completion

| Action family | Persisted implementation | Verification evidence |
| --- | --- | --- |
| Manual check-in | service.check_in_manual records actor, time, registration and action | test_api.test_manual_check_in_is_host_only_and_audited |
| Cancel event / delete draft / early close | hosting.audit and retained event rows | test_hosting audit assertions for CANCEL_EVENT, DELETE_DRAFT, CLOSE_REGISTRATION_EARLY |
| Manual/automatic waitlist offer and cancellation decision | registrations.audit; system actor is null for automatic deadlines | test_registrations.test_cancellation_handling_and_offers_are_audited and MANUAL_OFFER assertion |
| Private member corrections | gaps.CORRECT_MEMBER records changed field names without raw personal values | test_week_two_gaps.test_admin_exact_projection_partial_correction_and_atomic_audit; audit-failure rollback |
| Suspension/restoration and preparatory/ordinary takedown | prior checkpoint governance_audit actor/time/target/before-after/reason, retained registration/check-in history | test_governance success/history and notification/audit rollback regressions |
| Cases, review removal and option maintenance | this completion moderation.governance_audit | test_moderation case/option audit assertions and injected failure rollback |
| Owner transfer/reopen | this completion ownership_transfer plus REOPEN_EVENT audit; rejected attempt separately labelled FAILED with observation provenance | six-phase preservation, concurrency/rollback and candidate refusal tests in test_moderation |

Role appointment administration is not newly implemented here; this scope verifies retained existing cohost records and the explicit Owner transfer path. General-priority favorites/announcements and full cohost-management UI remain unimplemented in this task. All requested remaining high-priority items for this governance scope are represented in the requirement table; this is not a claim that every feature in the entire PRD is complete.
