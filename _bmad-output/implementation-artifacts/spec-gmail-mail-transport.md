---
title: 'Gmail API transport and local sender authorization'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent">
## Intent

Use the existing system Gmail account to send verification and password-reset email from Python. Add an opt-in Gmail API transport and a one-time local desktop OAuth helper, keeping existing SMTP/Mailpit and all outbox, account, expiration and resend behavior. Request only gmail.send; never publish credentials or push GitHub. Default transport stays SMTP until credentials and the queued recipients are checked. Google Cloud actions and actual sender consent are handled separately under explicit user authorization.
</frozen-after-approval>

## Implementation Notes

- Baseline: f298bc479f1c2c1f109e960c351b34dcdaf07723. Preserve preexisting deleted code/database/hello.txt and untracked swipe-discovery proposal.
- Local code-only preparation is reversible, with no schema change or intent gaps. Cloud publishing, OAuth creation and sending are separate operations. User explicitly confirmed OAuth client creation and local credential storage.
- Code map: app/mail.py owns locked durable outbox; retain batch/attempt cap/body clearing. app/config.py owns settings; app/main.py only catches SQLAlchemy failures, so normalize transport failures locally. app/service.py builds existing 30-minute links and is unchanged.
- Add Gmail REST transport using existing httpx; fixed Google endpoints, bounded timeouts, redacted errors, no implicit SMTP fallback. Credentials must not appear in settings repr.
- Add scripts/authorize_gmail.py: loopback-only listener, state + PKCE S256, finite timeout, fixed Google endpoints, offline gmail.send consent. Save tokens atomically to ignored .secrets/gmail-token.json, without enabling the worker or changing .env automatically.
- Pin integration tests to local SMTP before any live Gmail activation. Add offline transport/error/outbox/config tests and OAuth state/PKCE/storage tests.
- Keep FRONTEND_URL local: current Railway service serves information pages only, not account verification routes. Do not dispatch old queued development mail when enabling Gmail.
- Google branding saved and publishing status verified as Production; this does not mean Google app verification has passed.
- Implemented transport/config, local authorization helper, ignored private files, SMTP-pinned test bootstrap and operational documentation. No database or signup/reset behavior changes.
- Owner completed Google warning and consent personally. Local credential files are Git-ignored; directory ACL restricted to current Windows user and SYSTEM. OAuth helper now restricts each empty token file before writing and publishes via atomic no-clobber hard link.
- Checked live outbox: zero pending and zero exhausted messages. Gmail API accepted an explicitly approved test message sent to joinpalsystem@gmail.com. This proves API acceptance, not inbox receipt.
- Enabled Gmail only in local ignored .env, restarted the local API, and verified backend health and frontend /api/state proxy both return 200. FRONTEND_URL remains local. Nothing was uploaded to Railway backend or pushed to GitHub.
- Verification: 33 tests passed (12 MySQL/Mailpit integration plus 21 offline Gmail/OAuth tests); one existing Starlette/httpx deprecation warning. After local Gmail activation, integration test collection succeeded with test transport overrides. git diff --check passed.

## Review Triage Log

- medium, patched: HTTP client construction occurred outside normalization and an invalid proxy could stop the mail worker. Moved construction/teardown inside the sanitized exception boundary; regression test passes.
- medium, patched: app.main import validated developer Gmail configuration before fixture overrides. Added tests/conftest.py to pin SMTP and clear Gmail credentials before collection; checked collection with live local Gmail enabled.
- medium, patched: accepted loopback connections were not bounded by the consent deadline. Added per-connection timeout of at most two seconds and remaining deadline.
- medium, patched: output could appear during consent and be overwritten. Replaced atomic replacement with atomic no-clobber link; race test preserves preexisting contents.
- medium, patched: chmod did not protect Windows token files. Apply explicit current-user/SYSTEM ACL on the empty temporary file before writing, fail closed if ACL setup fails; POSIX keeps 0600.
- medium, patched: non-string Google scope could escape sanitized handling. Validate type before splitting; malformed-scope test passes.
- medium, patched: orchestration lacked direct tests. Added offline success, denial, timeout, missing token, invalid scope, network failure and concurrently-created output scenarios. No findings deferred.
