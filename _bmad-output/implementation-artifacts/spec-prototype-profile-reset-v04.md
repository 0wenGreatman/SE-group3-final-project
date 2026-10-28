---
title: 'Prototype v0.4 account recovery and profile maintenance'
type: 'feature'
created: '2026-10-28'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
---

<frozen-after-approval reason="human-owned intent">
## Intent

Extend the existing offline clickable prototype with FR-078 password recovery and FR-002 public Profile/private account maintenance, including the administrator boundary for gender and birthday corrections. Follow PRD V5.5, SRS 1.1 and FORM-1.0 F01–F07. Deliver v0.4 locally without publishing or committing.
</frozen-after-approval>

## Implementation Notes

- No intent gaps or irreversible effects. Continue the user-authorized existing prototype changes in the dirty worktree; preserve other planning work and archived packages. Prior refusal of Git staging remains effective.
- Bounded footprint: new mockups/profile-recovery.js; integration in account-admin.js, app.js and index.html; supporting CSS, UX docs, transition checks and ZIP. Existing buildless scripts, memberActive/isAdmin, demoPasswordHash, audit/notify, simulated Taipei clock and sessionStorage are reused. No backend, real mail or new support-ticket system.
- Public Profile projects nickname, optional bio and city only. Self forms separately save public fields and real name; reject foreign/private fields. Email change verifies current password then a single-use 30-minute link; old address remains active until confirmation, uniqueness is rechecked, old address notified and reset credentials revoked.
- Gender/birthday appear read-only to members with instructions to contact Admin through an existing channel (no invented in-app ticket workflow). Admin form has explicit selected fields, required correction reason, audit and member notice. Valid under-18 correction does not automatically suspend or change relationships.
- Reset requests have identical generic response for nonexistent/unverified/suspended accounts. Only current verified address receives mail. Demo-only rate limits: 60-second/address cooldown, five requests/source per ten minutes; no claim these are final backend settings. Separate, labelled mock mailbox provides link, expiry and delivery failure controls.
- Credentials have separate purpose, account/email binding, SHA-256 digest, 30-minute expiry and one successful consumption. Fresh resend supersedes predecessors. Reset validation: shared signup policy 15–64 Unicode code points, no trimming, not all whitespace; exact confirmation and different current value. Seed passwords remain valid legacy passwords. On success revoke resets, pending email change and modelled sessions; no automatic login; suspension and relationships preserved. Email switch revokes reset credentials. Failure leaves old password and credentials usable; notification failure does not roll back success.
- Acceptance: Given an effective/expired/replaced/used credential, submission succeeds exactly once or remains unchanged. Given self/other/Admin/guest access, only permitted fields are visible/editable. Given an Email race or a concurrent credential submission, revalidation prevents duplicate success. Given an Admin under-age correction, only chosen fields change, the reason is recorded and membership is not automatically suspended.
- Verification: all existing transition checks plus meaningful new recovery/profile/authorization boundary cases; syntax/assets/link checks; independent Blind Hunter review; ZIP member hashes. Real browser, touch and production security are not claimed by model checks.
- Completed local v0.4 implementation. Added live link preflight without consumption, mailbox expiry/status, account-bound handlers, request sequencing and current-Email recheck on login. Profile saves update status/identity in place so other pending forms remain mounted. Admin unselected fields are disabled and success feedback is scoped to the target member.
- New model suite: 35 cases, combined with 13 existing +21 account/Admin +22 poll/sharing =91 distinct cases. The existing fresh-VM poll refresh test now loads the additional module. Review uses the configured Blind Hunter layer only; none skipped. Git staging/commit is omitted under the user's prior refusal.

## Review Triage Log

| Finding | Verdict and evidence | Disposition |
| --- | --- | --- |
| Login can complete using switched old Email | medium; async password verification previously checked version only | Patched canonical current Email check; deferred verification regression passes |
| Older Email request can replace newer request | medium; deferred verification can reverse completion | Patched per-account/purpose request sequence captured before password check; reverse completion regression passes |
| Stale self form targets active replacement role | medium; retained handler previously resolved current role | Patched binding to rendering account; active-to-active regression passes |
| Invalid links initially show actionable password form | medium; previous availability check happened only at submit | Patched hidden form and async non-consuming opening check; invalid/valid preflight regression passes |
| Mock mailbox lacks expiry/status | medium; old messages were visually indistinguishable | Added exact Taipei expiry and usable/used/revoked/expired states; tests pass |
| Saving one profile section loses other unsaved inputs | medium; full render replaced sibling forms | Save now updates only identity/status; no page remount; regression verifies no render |
| Admin correction feedback leaks to next selected member | low; globally scoped string remained visible | Feedback now carries target ID; selection regression passes |
| Unselected Admin date still participates in native validation | medium; enabled date could reject a gender-only submission | Both controls default disabled; own checkbox enables it. HTML and change-handler checks pass; real browser constraint validation remains unverified |
