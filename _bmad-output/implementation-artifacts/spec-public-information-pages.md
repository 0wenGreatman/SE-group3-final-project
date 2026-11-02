---
title: 'Public JoinPal information pages for OAuth deployment'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent">

## Intent

Provide a readable public introduction, privacy policy and service terms for JoinPal, accessible without authentication, JavaScript or a database. Preserve the existing React flow A and its visual language. Prepare and locally verify a minimal Railway public-site deployment package so these pages can be published before real email and the full application go live. Use Traditional Chinese for product copy and the confirmed support mailbox joinpalsystem@gmail.com. Describe the current limited launch honestly, including planned system-only Gmail sending; do not claim Google verification, live email or full public app availability. Do not push to GitHub or publish policies without the user's review of the concrete pages. Existing unrelated deletion and proposal files remain untouched.

</frozen-after-approval>

## Implementation Notes

- Base revision: 1354a4ba5ec0d715ba377d771cb548ef3b4e07a6.
- Existing frontend routes use hash navigation and require `/api/state`; policy pages will be ordinary static HTML in `code/frontend/public` so API errors cannot prevent reading them. Vite copies these files into dist; FastAPI already serves directory indexes.
- The public-site container will expose only the three pages and shared assets, without copying the application, secrets or database. Full application deployment remains a later step after mail setup.
- Link the public pages from the React footer and registration screen. Keep registration inputs and flow unchanged.
- Verification: frontend build/tests, container HTTP routing and source isolation, desktop/mobile in-app browser review. No database changes or external email tests in this task.
- `uv` installed into the existing ignored backend venv to restore BMAD rendering. Previously known unrelated worktree changes are preserved under the existing session scope.
- Added static pages and 17px shared styles, React footer/registration links, allowlisted packaging script and pinned Nginx image. Upload package has exactly seven files; root redirects to `/about/` and unknown paths return 404. No database or Gmail changes.
- Frontend build succeeded; existing 13 domain/mock tests passed. HTTP checks verified page bodies, internal links, UTF-8, CSP, relative root/slash redirects, and 404 for `.env`, API, default Nginx index and arbitrary paths. Package allowlist checked directly.
- In-app browser verified desktop homepage and navigation to both policies; narrow viewport policy pages had no horizontal overflow and computed body font was 17px. Viewport restored. Screenshots are ignored in output/playwright.
- Railway login completed during verification. Workspace reports Trial expired; no paid plan selected, project created or package uploaded. User additionally requested deleting all projects except Soul; that separate destructive action is awaiting exact-scope confirmation.
- Latest local deployment package: output/joinpal-public-meqH48. Preview container: joinpal-public-preview on 127.0.0.1:8085. Pages await owner review before external publication; Google OAuth remains Testing.

## Review Triage Log

- high, patched: default Nginx absolute redirects used the container port and broke mapped-port/proxy navigation. Added absolute_redirect off; verified relative Location for `/` and `/privacy`.
- medium, patched: default Nginx index could be exposed under `/index.html`. Moved document root to `/srv/joinpal`; verified 404 for default index.
- low, patched: same-tab app footer links offered no route back to the app from static-only navigation. Open these links in new tabs and label them accordingly, preserving app state.
- medium, patched: terms referred to contacting hosts without an implemented direct-message feature. Added event-description contact method and project mailbox fallback.
- medium, patched: privacy retention omitted failed outbox message bodies. Disclosed full queued body/link storage, 20-attempt retry limit, lack of automatic failed-mail purge, and metadata retained after success.
