# Account issues 14 and 7 verification

Verified locally on 2026-11-14 in `C:/Code/SE-group3-final-project-account-issues`, against baseline `77ef4e308bcd832894881a051244071ec6ad3d1b`. No production operations or external email were performed.

## Final behavior

Opening a token link starts one pending operation per token: await the existing `POST /api/auth/logout` response, broadcast an auth-state change to other same-origin tabs, then send the token in the body of `POST /api/auth/verify`. Logout failure prevents consumption. The logout endpoint revokes only the browser's existing session and clears its shared HttpOnly cookie. The verify response does not write a cookie, so a newer login made while consume is pending survives. Other devices remain signed in. The existing verification API and server-side token owner, expiry, purpose, uniqueness and account checks are unchanged; a direct API consume alone is not the two-step UI workflow.

Only pending operations are shared across StrictMode/overlapping mounts. Results are not permanently cached: revisiting a consumed link runs the workflow again and reports failure. Changing tokens starts the new operation and ignores obsolete UI results. Success offers login without automatic sign-in. A failed session snapshot after successful consumption is a separate notice, not a false token failure. `App.refresh` has an opt-in quiet failure mode for this case; other callers retain existing behavior. The no-token route says「請查收驗證信」and retains resend, with no automatic consume or false success.

Profile's three forms independently hold pending and feedback state. Missing required values disable and guard their action, optional fields remain clearable, and current passwords are transmitted unchanged. Only a submitting form's controls are disabled. All field and request messages appear in the corresponding action summary with announcement and ARIA relationships; editing one field leaves other unresolved field errors intact. Email requests clear the password after settling. Existing identity/unmount guards remain in place.

## Final focused checks

Commands run from the worktree root unless indicated. Logs are ignored local artifacts under `output/playwright/account-issues/`.

| Check | Exact command | Result |
| --- | --- | --- |
| Backend workflow, disposable MySQL | `./tmp/run-tests.ps1 -Tests tests/test_account_verification.py` | 15 passed in 27.78s; one existing Starlette/httpx deprecation warning; `backend-final-focused.log` |
| Browser regressions, cwd `code/frontend` | `npm run test:browser -- account-feedback.spec.js account-verification.spec.js` | 17 passed in 20.9s; `browser-final-focused.log` |
| Production build, cwd `code/frontend` | `npm run build` | Passed in 3.40s; `build-final.log` |
| Whitespace | `git diff --check` | Passed |

Backend cases cover same/different/no session, explicit logout-before-consume order, another device of the initiating account, token-owner session preservation, invalid/expired/used/wrong-purpose/suspended/mismatched/malformed tokens, GET non-consumption, email-change success and collision, rate-limited consumption, and existing logout SQL error handling. Browser cases cover StrictMode, overlapping mounts, token switches, revisit after login, shared tabs, newer login during delayed consume, logout failure, snapshot failure after success, resend, required blanks, optional clears, raw current password, local errors, identity changes, in-flight form locking, duplicate submission and resubmission.

Final full regression after all review corrections: **261 backend passed** (255.68s, one existing Starlette warning), **29 frontend unit passed**, **50 browser passed** (1.3m), and production build passed (2.86s). Commands: `./tmp/run-tests.ps1 -Tests tests`, frontend `npm test`, `npm run test:browser`, `npm run build`. Logs: `final-backend.log`, `final-unit.log`, `final-browser.log`, `final-build.log` in the same ignored artifact directory. Earlier `backend-focused.log` and `browser-focused.log` describe superseded implementation stages; use the `*-final-focused.log` files for this implementation.

The ignored runner reads only the dedicated `joinpal-governance-mysql` container password in process, points at localhost port 3310 and passes development settings. Tests create/drop unique `joinpal_test_UUID` databases. It does not load the original workspace's `.env`.

## Production visual evidence

The baseline production bundle was saved before source edits as `output/playwright/account-issues/before-dist`. Final screenshots use the actual final Vite production bundle, `dist/assets/index-5a-V0V7a.js`, SHA256 `EBC4B097CE8DB20C91E0FEC1E90042CA662AFF8DEA9006527A67A3F0605D85C6`.

The ignored local `visual-server.mjs` serves the baseline on 5198 and final bundle on 5199. It supplies explicit fictional API fixtures (會員甲 / 陳小安 / `member@example.test`) and automatically submits the three Profile forms to show local failure states. This is production frontend rendering with mocked API data, not production backend acceptance. No fixture code was added to the shipped application.

Design skill: `C:/Users/apple/.codex/skills/design-taste-frontend/SKILL.md` and its full app-screen reference. The initial community draw selected dark True-black flat (seed 1577617798), which contradicted the approved light brand. Redrawn once as Editorial greeting, seed 15922968, with `--keep palette,type`; the requested bounded corrections preserve the existing layout, green palette, type, logo and photography. No new imagery, metrics, dialogs or broad redesign were introduced.

Draw command:

```powershell
node C:/Users/apple/.codex/skills/design-taste-frontend/scripts/draw.mjs --app --kind workspace --theme light --style editorial-greeting --brief 'JoinPal account forms local feedback; preserve approved layout' --screens settings --keep palette,type --out output/playwright/account-issues/taste
```

Each of these exact inspect commands rendered 1440, 768 and 390 widths, including fold and scroll contact sheets:

```powershell
node C:/Users/apple/.codex/skills/design-taste-frontend/scripts/inspect.mjs 'http://127.0.0.1:5198/?scenario=profile#/profile' --app --out output/playwright/account-issues/before-profile
node C:/Users/apple/.codex/skills/design-taste-frontend/scripts/inspect.mjs 'http://127.0.0.1:5198/#/verify/visual-token' --app --out output/playwright/account-issues/before-verify
node C:/Users/apple/.codex/skills/design-taste-frontend/scripts/inspect.mjs 'http://127.0.0.1:5199/?scenario=profile#/profile' --app --out output/playwright/account-issues/after-profile
node C:/Users/apple/.codex/skills/design-taste-frontend/scripts/inspect.mjs 'http://127.0.0.1:5199/#/verify/visual-token' --app --out output/playwright/account-issues/after-verify
```

All four reports: **0 FAIL, 0 WARN**, with no allow-list exclusions. Final after inspections ran after the review fixes and final production build. Their complete reports and logs remain in the corresponding directories and `after-profile.log` / `after-verify.log`.

All 24 images were actually opened and visually reviewed: `desktop-fold.jpg`, `desktop-page-01.jpg`, `tablet-fold.jpg`, `tablet-page-01.jpg`, `mobile-fold.jpg`, `mobile-page-01.jpg` in each of the four directories.

App-screen critique:

- Profile's question is which account detail is being saved and what needs correcting. Before, the Email error sits above the unrelated public Profile; after, each error is directly below its own action. Required input labels and normal hints remain legible; errors are not duplicated beneath fields. The cleared password leaves the email action disabled with a reason.
- Verification's question is whether verification finished and what to do next. Before, it asks for confirmation; after, completion and「前往登入」are visible at all three widths and the desktop sidebar shows signed-out actions. No confirmation button remains in the final token state.
- Existing canvas edges, typography and spacing are preserved. At 390px navigation folds and all form controls stay within the viewport; longer messages wrap without collision. The desktop verification photo remains only at the existing large-screen breakpoint. Tablet layout retains the approved sidebar.
- Brand color identifies actions; pale error notices identify failures. No numeric totals, legends, charts, missing-data marks or modal exceptions apply to these states. No inspector results were hidden.
- The retained long Profile page still requires scrolling to lower forms, but their failure feedback now remains next to the originating action. This bounded fix does not redesign the overall settings layout. Screenshots cover settled error/completion states; the browser regressions separately exercise transient processing, failure, disabled, race and resend behavior.

Three independent review layers completed; all ten accepted findings are resolved and covered by passing checks. No implementation was deferred. Dedicated MySQL/Mailpit containers were stopped and retained; the dedicated visual server PID 30232 (5198/5199) was stopped. Original workspace changes remain untouched. No schema migration or backend production-code change is required. This evidence distinguishes real-MySQL API tests, mocked browser regressions and production-bundle fixture rendering; no production acceptance is claimed.

