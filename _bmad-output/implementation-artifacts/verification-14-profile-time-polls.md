# Issue #14 / Profile / Time polls implementation verification

Date: 2026-11-10. Scope: `spec-14-profile-time-polls.md` and its frozen FORM-1.0 context. Local work only; no deployment, real Gmail delivery, push, production migration, or merge.

## Implemented behavior

- Identity-aware verification consumes the token's account only, returns purpose and current-session match, and never signs in that account. The UI preserves the current account and offers an explicit logout/login action for a mismatch.
- Self Profile and private name endpoints use strict allowlists; public Profile includes only public display fields and identity metadata. Email changes preserve the old login until verification, serialize through the account lock, recheck the unique address at consumption, supersede prior pending links, notify the old address, and revoke reset links. Password reset revokes pending Email changes.
- Poll APIs use existing schema tables and authenticated requests. Creation validates complete dates/ranges/access/deadline; opening immediately generates stable half-hour slots. Shared room codes remain permanently reserved; invitations are account-bound and immutable after opening.
- Reply writes lock the poll and enforce deadlines, membership, confirmation, and slot ownership. API detail exposes only the current account's raw selection. Creator/Admin receive slot counts plus a separate respondent list; no other member's slots or response-to-member mapping is serialized.
- React supports list/create/detail, aligned half-hour columns, click/keyboard selection, rectangular mouse drag, explicit saving and empty-response confirmation, count heatmap/legend, invitations, and creator conversion. Profile links appear on event and board host names.
- Conversion locks the poll, requires its creator and a closed deadline, and checks one continuous same-day candidate interval. Each conversion creates a distinct editable draft with source poll and exact Taipei start/end; no registrations transfer.
- Event publication has an information confirmation page and return-to-edit action before any publication mutation. The server validates the final payload again.

## Automated evidence

- Frontend: `npm test` passed 21 tests, including half-hour/24:00 formatting, selection painting, and continuous candidate interval validation. These domain tests are not HTTP evidence.
- Frontend: `npm run build` passed after adding all routes and components.
- Backend: parent ran the final expanded complete suite after review fixes: **82 tests passed** in 70.11 seconds. One existing Starlette/httpx deprecation warning remains. The implementation agent's focused final Profile/poll HTTP run passed all 13 tests. A prior run found an unordered SQL-row assumption in the new test helper; it was corrected before the final passing runs.
- Backend additions exercise cross-account verification with independent clients, Profile privacy/overposting, Email supersession/expiry/collision/reset revocation, poll 0/6 dates and malformed ranges, maximum 240 slots, shared room codes, account-bound invitations, unauthorized payload inspection, explicit empty responses, manager/Admin aggregates, deadline writes, repeated conversion, no registrations, and concurrent reply/room-code/Email claims.
- `git diff --check` passed after implementation and documentation additions.

## Browser evidence and remaining checks

Parent exercised the ChatGPT built-in browser against React/Vite at `127.0.0.1:5173`, Python API at port 8000, and a fresh disposable local MySQL database. SMTP was explicitly overridden to local Mailpit. These checks used real HTTP/database persistence, separately from mocked browser regressions:

- Profile: saved bio and city; opened public Profile and reloaded. Both persisted, while public content omitted private name/Email/birthday. Evidence: `output/playwright/profile-public-saved.png`.
- Poll: created non-contiguous November 20/22 dates with different ranges; mouse-drag selected three half-hours. A second demo account selected via click and keyboard Space, saved, reloaded and retained exactly its own three cells. No statistics or respondent list appeared for the participant.
- Manager: two replies produced 2/1/0-person counts and a separate two-name list. Evidence: `output/playwright/poll-manager-heatmap.png`.
- Deadline: changed only this disposable fixture's cutoff through SQL to exercise the closed state. UI disabled reply changes. Creator selected November 20 18:00–19:00 and created a new editable draft with exact times/title/description.
- Publishing: completed remaining fields, entered information preview, returned to edit with values intact, then confirmed publication. The new local event showed 0/10 registrations; no poll replies became registrations. Evidence: `output/playwright/poll-draft-publish-review.png`.
- Issue #14: registered a separate fixture through the local API and consumed its verification link while logged in as Luffy. UI explicitly said another account was verified, retained Luffy and offered explicit logout/login. Evidence: `output/playwright/verification-account-mismatch.png`.
- Empty reply: saved one slot, cleared it, opened confirmation, cancelled, reloaded and verified the original one slot remained. Confirming the empty reply then saved zero slots while retaining one respondent.

Independent review found identity-refresh/selection-preservation/accessibility and interaction regression gaps. The fixes scope protected page state to authenticated identity, discard stale async responses, preserve unsaved selections on metadata/statistics updates, expose errors inside dialogs, restore selections after pointer cancellation/blur, focus publication preview/return controls, and throttle poll creation with ID-only invitee payloads. Auth pages retain their own lifecycle so password-reset success survives session revocation. Dialog cancellation is controlled through React state, including Escape while saving. List pagination is explicitly deferred.

## Executable browser regression evidence

The frontend now includes locked `@playwright/test` and `playwright.config.js`. `npm run test:browser` launches a separate headless Chromium against a dedicated Vite server at `127.0.0.1:5184`; all `/api` routes are intercepted in the fixture, including unexpected requests. These deterministic tests neither access the user's browser nor contact a database or SMTP, and are separate from the real HTTP/MySQL browser evidence above.

Seven browser regressions passed: real mouse rectangle expansion/shrink, keyboard Space and pointercancel/blur rollback; empty reply cancel/reload and confirm/reload (including pending-save Escape and error recovery); metadata/statistics updates retaining unsaved slots; delayed manager-response identity isolation; Profile/password and delayed poll-list identity isolation; reset-password success after session revocation; publication heading focus and return-button focus. Delayed-response tests wait for route fulfillment, response completion, and subsequent rendering before checking that old identity data is absent. Failure traces are ignored under `output/playwright/profile-polls/`.

No schema migration was needed. General Admin management UI is outside scope; an existing Admin role can view aggregates in the poll interface. Poll lists currently query visible polls without pagination; appropriate for the existing course application, but pagination is a future scale consideration. Mobile users can tap cells; rectangular drag is intended for pointer/mouse use. No physical-device touch-drag verification has been performed.
