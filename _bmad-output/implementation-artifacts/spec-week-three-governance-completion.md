---
title: Complete week-three high-priority platform governance
type: feature
created: 2026-11-13
status: done
route: dispatch
baseline_commit: c7a3c08226edf8810037dc32809d58e20256c895
context:
  - C:/Users/apple/.codex/skills/design-taste-frontend/SKILL.md
  - C:/Users/apple/.codex/skills/design-taste-frontend/references/app-screens.md
  - C:/Code/SE-group3-final-project-admin-governance/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/prd.md
  - C:/Code/SE-group3-final-project-admin-governance/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md
---
<frozen-after-approval>
## Intent
Complete all remaining high-priority requirements assigned to Shane Guo: FR-060/061/064/065/067/073, BR-002/003, and the related completion of FR-066/068. Preserve the existing governance checkpoint and original workspace changes. User explicitly requested all remaining high-priority work together, implementation and tests without push/merge/deploy.
## Boundaries & Constraints
Work only in C:/Code/SE-group3-final-project-admin-governance, branch codex/admin-governance. Base checkpoint is committed and clean. Follow PRD and F23/F24/F25 precisely; user-visible copy is Traditional Chinese. Preserve prior approved visuals and existing workflows. No favorites, announcements, full cohost-management UI, optional emails/uploads/swiper, external messages or production operations.
Reports: valid members may report exactly one visible activity or review, using one active applicable reason and 1–1000 code-point explanation; never leak inaccessible targets. Admin lists cases, changes PENDING/IN_PROGRESS/CLOSED and records result/handling note; CLOSED requires SUBSTANTIATED/UNSUBSTANTIATED plus 1–1000 note. Case conclusion never implicitly deletes, suspends or takes down. Admin review removal requires confirmed reason, soft-deletes with audit, prevents author repost/edit for same event and preserves history.
Options: Admin creates/renames/enables/disables category and report-reason records with stable IDs, trimmed unique names (1–30 code points, including inactive records), valid boolean state and at least one reason target type. Preserve historical relations and G09 handling; existing selections may remain when allowed, but new selection must use active options. No permanent fixed nine-category assumption.
Succession: only OWNER_SUSPENDED takedown, before original end, with one selected active verified existing cohost; no automatic succession. Assign and reopen atomically, preserve created_by, original schedule/deadlines/check-ins/valid relationships and former Owner suspension. Settle elapsed deadlines without resurrecting expired qualification or overbooking. Original published activities reopen to current scheduled/open/closed/checkin/ongoing phase; eligible unpublished drafts remain DRAFT. Reject ended/other-reason/ineligible candidates; keep original state/roles and record failed-attempt audit. Preserve one Owner/max five team members and role history. Successor gains only PRD-authorized Owner powers: existing common editing/review/checkin plus repeat/cancel; do not grant original-only delete/invite/change-room/early-close/extend-deadline. Co-host appointment UI remains deferred but succession uses existing valid cohost records.
Audit all new management actions with actor/time/target/reason/before-after, preserve histories; notifications for reopen exactly follow PRD dedup/privacy. No implicit restoration of accounts or expired registrations.
## I/O & Edge-Case Matrix
| Scenario | Input | Expected | Refusal |
|---|---|---|---|
| Report | visible target + applicable reason + explanation | one persisted case | guest/inactive/unverified/inaccessible/deleted target/wrong reason/extra target |
| Case handling | admin + valid state/result/note | case and audit update only | invalid enums/missing close result/overlong note/nonadmin |
| Admin delete | visible or selected retained review + confirmed reason | ADMIN tombstone, no repost, history intact | unauthorized/duplicate/invalid reason |
| Options | valid new/edit values | stable ID and history, active UI refreshed | duplicate including disabled/invalid targets/nonadmin |
| Reopen | eligible existing cohost + confirmed reason | atomic transfer/reopen using original deadlines; one event notification per recipient | ended/other reason/invalid cohost/race; no partial changes |
| Failure | injected DB/audit/notification error | no partial successful mutation | retain failure evidence safely where specified |
</frozen-after-approval>
## Code Map
- app/governance.py (backend): reuse admin, reason validation, governance_audit, bounded deadlock retry. Extend or add moderation.py for reports/options; avoid unrelated rewrite.
- app/service.py: current/has_access/event_locked/host_ids, create_share/update_share/delete_share/board and snapshot; verify visibility equivalence and authorization on every write.
- app/registrations.py: settle_event/sweep and held-seat deadlines must run under event lock before reopening; no promotion while taken down.
- app/main.py, frontend repository.js: validated routes and adapters.
- frontend pages Board.jsx/Explore.jsx: report entry from visible content; categories currently reference static domain categories/icons, reconcile dynamic options without breaking existing render/search/hosting selections.
- frontend pages AdminMembers.jsx/App.jsx/ui.jsx: existing governance UI; add navigable case/options controls and eligible-successor action without redesign.
- database schema.sql: report, report_reason, category, review, ownership_transfer, event_organizer and audit_log exist. report lacks explicit handling-note column; retain complete note in audit JSON and expose safely, or additive migration if needed. Never destructive existing DB reset.
- Prior spec-admin-governance.md and admin-governance-verification.md record checkpoint semantics; preserve its 220 backend/29 unit/24 mocked browser behaviors.
## Tasks & Acceptance
- [x] Backend report submission/handling/admin-removal and corresponding UI/API, tests.
- [x] Backend option CRUD without physical delete and dynamic consumer option/history handling, tests.
- [x] Atomic eligible succession/reopen, limited successor rights, failure audit and original-time/role preservation, UI and tests.
- [x] Verify FR-068 audit for every new action and regression of prior FR004/005/066/077; maintain cancellation_request additive migrations.
- [x] Run focused/full backend, frontend unit/browser/build; write per-FR evidence and remaining limitations, then local commit only.
Acceptance: Given valid role/target, when each matrix action succeeds, then persisted state, privacy, notification and audit match PRD. Given rejected/concurrent/failed action, when evaluated, then no partial successful state remains. Given new/disabled/renamed options, when existing activities/history and new forms render, then G09 is respected. Given old checkpoint, when regression runs, then prior governance and user flows remain valid.
## Frontend skill requirement
User explicitly requires design-taste-frontend. Read the full SKILL.md and full 1199-line references/app-screens.md in chunks without truncation. This is an app run: inspect before, use draw.mjs --app --keep palette,type, retain current JoinPal brand/type/approved visual language and PRD, production-build inspect.mjs --app at 1440/768/390, open every resulting screenshot, critique/look-fix and record evidence. Do not redesign unrelated pages or add invented metrics/features to satisfy a dealt composition. Apply the app-screen rather than marketing-page run. Include direction seed, allowances with reasons, screenshots and final measurements in verification. Only use explicit existing-brand allowances; cannot claim visual checks not performed.

## Implementation Notes
No unresolved intent gaps; technical persistence decisions follow existing schema/patterns. All production mutations excluded. Dedicated local MySQL/Mailpit containers from previous round may be restarted; read root password in-process from docker inspect without printing it, DATABASE_URL bootstrap mysql at 127.0.0.1:3310, APP_ENV=development, DEV_TOOLS=true, COOKIE_SECURE=false. Per-module test fixtures create/drop joinpal_test_UUID. Existing venv path C:/Code/SE-group3-final-project/code/backend/.venv/Scripts/python.exe. Frontend node_modules is installed in worktree. Do not read original .env. Keep a reusable ignored runner to avoid configuration drift.
## Verification
Backend pytest on dedicated containers; frontend npm test, npm run test:browser (mocked), npm run build. Add meaningful real-DB authorization/privacy/transaction/edge tests plus browser workflows. Record exact commands/results and per-FR coverage. No production acceptance claims. Stop dedicated containers at final completion.
## Spec Change Log
## Review Triage Log
All three independent layers completed before triage. Reviewer-suggested new product rules were checked against PRD rather than adopted automatically.

| Finding | Verdict | Evidence and route |
| --- | --- | --- |
| Blind 1: disabled draft category cannot be cleared | medium | Hosting hides disabled choices while retaining their IDs, so validation prevents progress. Patch existing choice rendering/removal. |
| Blind 2: replacement review remains after removal of older SELF tombstone | false | FR056/061 prohibit reposting after Admin removal, not retroactive deletion of a replacement already published. The removed row cannot be edited and future create is already blocked. No new same-event editing prohibition or automatic removal. |
| Blind 3: case omits target identification | medium | Case contains title only; existing separate governance lookup requires an ID. Patch display of persisted target ID without adding actions. |
| Blind 4: rating-only target cannot be judged | medium | Serializer omits rating and dialog substitutes only a text placeholder. Patch existing rating serialization/display. |
| Blind 5: case lacks provenance | low | Existing case ID/time/handler data are not presented in detail. Patch those existing fields; reporter personal data is not necessary for required handling. |
| Blind 6: concurrent admin decisions overwrite | false | Row locking serializes explicitly authorized state updates and each update is audited. PRD defines editable case state, not first-writer-wins or a version contract; no lost history is demonstrated. |
| Blind 7: retry can submit another report | low | A repeated POST creates another case; PRD intentionally defines no report uniqueness/idempotency rule. User intent explicitly excludes adding functionality; reject proposed new token/duplicate-report policy. |
| Blind 8: target can change after report | low | Cases resolve the current retained target. PRD requires review soft-delete history and case handling, not report-time immutable snapshots; user excludes new functionality. Reject new evidence-versioning product behavior. |
| Blind 9: failed succession audit claims globally unchanged state | medium | Separate transaction may observe another committed attempt. Patch wording/payload provenance to describe this failed attempt and the post-failure observation accurately. |
| Blind 10: list has per-case queries and no pagination | low | Per-case target reads are real but no workload failure demonstrated. Server paging introduces a new public interaction absent PRD; user excludes new features. Reject pagination scope; current functional verification remains bounded and this is not a claim of load testing. |
| Edge 1: disabled draft selection dead-end | medium | Independently confirms Blind 1; same rendering patch. |
| Verification 1: dynamic editor categories untested | medium | Existing browser tests cover option administration but not non-seed publishing preview or historical selection cleanup. Patch browser coverage with the category rendering correction. |
| Verification 2: successor participation conflicts untested | medium | Existing refusal parameterization omits registration/check-in/live offer conflicts. Patch real-DB lookup/refusal tests for all three. |

Resolution: all accepted patches completed by the original implementation agent and inspected by coordinator. Final full verification: 244 backend, 29 frontend unit and 33 browser tests passed; production build passed. No accepted code-review finding remains unresolved. Production visual list inspections pass at three widths; real-modal meter false positives are preserved and explained in week-three-governance-verification.md. No additional product rules were introduced for rejected findings.


