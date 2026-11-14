---
title: Fix account verification context and Profile form feedback
type: bugfix
created: 2026-11-14
status: done
route: dispatch
baseline_commit: 77ef4e308bcd832894881a051244071ec6ad3d1b
context:
  - C:/Users/apple/.codex/skills/design-taste-frontend/SKILL.md
  - C:/Users/apple/.codex/skills/design-taste-frontend/references/app-screens.md
  - C:/Code/SE-group3-final-project-account-issues/_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md
---
<frozen-after-approval>
## Intent
Resolve the current owner-reported followups in GitHub issues 14 and 7 together as explicitly requested. User explicitly chose automatic verification: opening a token link first signs out the current browser session, then verifies the token owner and directly shows completion with a login action. Remove the token confirmation page. Profile currently shows submission failures far above the originating action and permits submission of cleared required fields; make these three existing forms give local feedback and disabled actions.
## Boundaries & Constraints
The user explicitly overrides the former confirmation workflow: first revoke the current browser session and clear its shared HttpOnly cookie, including on verification failure; then consume the link automatically through POST, never backend GET. Other devices/sessions must remain intact. Successful REGISTRATION and EMAIL_CHANGE verify the token owner and lead to login; no automatic login/account switch. Invalid, expired and reused tokens show actionable failure, never false success. Keep token expiry, purpose, account and uniqueness checks. StrictMode and overlapping same-token mounts must not duplicate consume; switching tokens must not apply stale results or suppress the new token. Keep no-token resend entry available with a check-your-inbox title, never confirmation/completed text; no token confirmation action. Deduplicate only in-flight requests, not permanently settled results: revisiting a consumed link after login must sign out and fail normally. Never put secrets into query-string API routes/logs or expose another account identity. Existing password rules preserve raw input and do not reapply new-password policy to current-password confirmation.
Limit issue 7 to Profile's public profile, real-name and email-change forms, not every application form. Empty/whitespace-only nickname and real name disable the corresponding submit; empty new Email or empty current password disables email action. Keep optional fields clearable and partial-update semantics, account-identity stale-response protection and password clearing. Errors (including field errors) belong beside/below the submitting action, with accessible relationship/announcement and no irrelevant form error. Preserve JoinPal's approved palette/type/layout, using design-taste-frontend for these local corrections only.
Work only in C:/Code/SE-group3-final-project-account-issues. Preserve original dirty workspace and previous governance worktree. No production operations or real email. Coordinator handles final commit/push/PR; implementation agent does not push or deploy. Both issues are authorized together and no additional approval is needed for the bounded fixes.
## I/O & Edge-Case Matrix
| State | Expected behavior |
| --- | --- |
| A logged in; B valid verification token | Automatically sign out current browser A, verify B, show completed/login; other-device sessions remain |
| Same account / signed out | Automatic verification then completion/login, no identity leak or automatic sign-in |
| Invalid/expired/used/wrong-purpose token | Current browser signed out; safe verification failure without account/token mutation; other devices unchanged |
| StrictMode, concurrent mounts, token/route/session changes | Deduplicate one in-flight operation; ignore obsolete UI completion; a new token still runs; GET never consumes |
| Cleared required Profile field | Only corresponding action disabled; optional empty values allowed; keyboard submit cannot bypass guard |
| Profile/name/email request fails | Relevant button-adjacent error remains visible, accessible; fields preserve useful non-secret edits and passwords clear |
</frozen-after-approval>
## Code Map
- backend app/service.py: consume token validation and logout existing session. main.py /api/auth/verify currently throttles token requests. Use existing logout endpoint first and await its cookie-clearing response, then POST verify. Verification responses must not delete cookies after long consumption; preserve existing backend consume semantics. Do not add preflight endpoint. No migration needed.
- frontend src/pages/Account.jsx: AuthPage route/token state, verification/done, api.verify submit. repository.js adds adapter. App.jsx keys routes/identity; useRequestScope.js offers mounted-request guard. Implement automatic verification, in-flight deduplication and stale-result guards without losing completion when refresh changes identity.
- frontend src/pages/Profile.jsx: one shared error/fields/busy currently serves three forms, top Notice is far from action. Scope local feedback per form and guard submit. ui.jsx Field currently renders inline errors; avoid global UI behavior changes for this task.
- backend tests/test_week_two_gaps.py and test_api.py: two-client verification regression and disposable MySQL fixture. frontend tests/browser/profile-polls.spec.js and week-two-gaps.spec.js existing mocked API browser harness and identity-change guards.
## Tasks & Acceptance
- [x] Implement automatic verification after current-browser logout, completion/login and error paths; regression tests for other-session preservation, token lifecycle, StrictMode and token changes.
- [x] Implement local Profile error feedback and disabled/guarded required inputs, browser regressions for each form and preserved optional clearing.
- [x] Apply frontend skill with actual local production before/after screenshots at 1440/768/390 for relevant verification/Profile states; keep existing palette/type, inspect and visually review, explain genuine modal/metric exceptions without hiding reports.
- [x] Run focused backend and browser tests, unit tests and production build; provide evidence doc with exact commands/results/limitations. Coordinator performs independent review then final full regressions.
Given valid different-account token, when the token page loads, then the current browser signs out first and the token owner verifies automatically, completion offers login, and other devices stay logged in. Given cleared required Profile fields, when interacted with or keyboard submitted, then no API request occurs until required values exist. Given backend failure, when the relevant form settles, then its error is beside its action, other forms remain usable and no stale identity response is applied.
## Implementation Notes
Dependencies: npm ci started in worktree frontend by coordinator. Use existing venv C:/Code/SE-group3-final-project/code/backend/.venv/Scripts/python.exe; dedicated joinpal-governance-mysql/Mailpit may be restarted. Copy/adapt ignored runner from prior worktree tmp/run-tests.ps1 (update cwd) which reads only dedicated container password in-process, DATABASE_URL bootstrap mysql at127.0.0.1:3310, APP_ENV=development DEV_TOOLS=true COOKIE_SECURE=false. Tests create/drop joinpal_test_UUID; never read original .env. Include comprehensive but bounded fixtures; do not send real mail. Read full frontend skill and applicable app reference (already listed as context), use app draw --keep palette,type and final production inspect --app; partial fixes do not authorize full redesign.
## Verification
Focused pytest for touched auth behavior, then coordinator full tests. Frontend npm test, npm run test:browser, npm run build. Persist logs/screenshots under ignored output/. Add tracked account-issues-verification.md. No production acceptance claim.
## Spec Change Log
- 2026-11-14: User explicitly selected automatic verification with first current-browser logout and direct completion/login. Replaced prior minimal preflight/confirmation intent before implementation completion. Keep token ownership, privacy, other-device sessions and Profile corrections.
## Review Triage Log




| Finding | Verdict | Evidence / route |
| --- | --- | --- |
| Blind 1 refresh failure masquerades as verification failure | medium | Promise chain catches refresh rejection as token failure after consume succeeded. Patch separate verification result from UI refresh failure; success remains accurate. |
| Blind 2 delayed verify erases newly logged-in cookie | medium | Middleware unconditionally clears cookie after await call_next. Patch existing logout-response-first client sequence and remove delayed verify cookie write. |
| Blind 3 editing bio clears nickname error | medium | bind clears whole form feedback, including unrelated invalid field. Patch clear only changed field error and preserve unresolved field evidence. |
| Blind 4 pending input edits receive obsolete feedback | medium | Controls remain editable during pending request and returned errors apply to later values. Patch disable only submitting form controls until settlement; other forms remain usable. |
| Blind 5 Email-change other-device coverage missing | medium | Existing email-change tests check identity/uniqueness but not initiating-vs-other-device sessions. Patch explicit logout-then-verify success/collision integration assertions. |
| Blind 6 throttled verification logout coverage missing | medium | 429 route rejection not covered by new workflow tests. Patch client-sequence logout then throttle refusal, no token mutation and other-device preservation. |
| Blind 7 duplicate valid pending submit untested | medium | Existing held tests only check other action enabled. Patch repeated programmatic/keyboard submission and post-settlement retry. |
| Edge 1 middleware logout DB exception bypasses existing handlers | medium | Await logout is outside route error handlers. Removal of new middleware logout in race patch restores existing logout endpoint error handling. |
| Edge 2 delayed cookie deletion race | medium | Same verified race as Blind 2; existing endpoint sequencing patch. |
| Verification 1 pending guard regression gap | medium | Verified gap report demonstrates guard removal would pass current tests. Same focused duplicate-submit regression as Blind 7. |

Technical resolution uses the existing logout request followed by verify rather than new logout middleware. This preserves the user's first-logout workflow and makes cookie deletion complete before long verification, without a new endpoint or product rule. Final focused/full results will supersede initial 74 backend/12 browser counts.

Resolution: all ten accepted findings were patched and verified. Final full regression after review fixes: 261 backend tests, 29 frontend unit tests and 50 browser tests passed; production build passed. No unresolved accepted finding or deferred implementation remains. Final behavior/evidence is recorded in account-issues-verification.md. Original workspace dirty changes preserved; dedicated local test/visual services stopped. No production deployment in this implementation task.

