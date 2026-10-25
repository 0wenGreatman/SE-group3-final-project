---
title: 'Extend the offline prototype with account screens and Admin operations'
type: 'feature'
created: '2026-10-25'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="user-requested prototype extension">

## Intent

**Problem:** The existing clickable prototype lacks registration/login screens and an Admin persona with actionable management flows.

**Approach:** Extend the same offline prototype with registration, simulated email verification, login/logout and return-to-task behavior, plus an Admin workspace for reports, takedown, suspension/recovery, owner reassignment/reopening, category/reason maintenance and audit records. Use existing PRD authorization, privacy and time rules. Keep all accounts, credentials and operations demonstrative and browser-local; do not send email, collect real credentials, deploy or change source requirements. Synchronize the UX coverage, instructions and downloadable package.

</frozen-after-approval>

## Implementation Notes

- Existing branch `doc-owen` was clean; baseline `e87c566d2c3cdec105d22d7bf09ade53dee89cea`.
- This is a bounded extension to the existing design artifact, not production identity or administration. No intent gaps or irreversible operations; keep both explicitly requested surfaces in this iteration.
- Reuse `mockups/app.js` state/render/forms, `index.html`, `styles.css`, and the existing Node VM state checks. Add one buildless account/admin module for focused screen and operation logic; keep the four existing journeys working.
- Requirements: registration age uses Taipei day, one email, required profile/identity fields; unverified/suspended users cannot perform member writes; no persisted plaintext password. Admin-only actions record reasons/audit and update visible state. Owner suspension requires all unfinished owned events down; eligible existing co-organizer and original deadlines govern atomic reopen. Taken-down activity is hidden from exploration/discussion and all participant writes stop. Admin deletion prevents review repost. New demonstration choices remain labeled, not adopted product requirements.
- Verification: Node syntax, original 13 regression checks, targeted account/admin success and refusal cases, local asset links. Attempt browser inspection with the currently available tool; record any concrete unavailability without claiming browser validation.
- Implemented `mockups/account-admin.js`, integrated the existing router/actions and category/roster rendering, added account/Admin layouts and guide, and synchronized UX coverage plus a v0.2 package. Retained the original four demo journeys and all 77 product requirements.
- Added explicit governance refusal paths, private-data rendering, one-time verification, safe login return, candidate validation, original-deadline reopening, and waitlist reservation after suspension. Existing account drafts remain separate when roles change.
- Passed 13 original model checks and 21 account/Admin checks, plus JavaScript syntax and asset/document references. Node checks use DOM stubs, not a browser. Chrome was discovered but the UI tool returned `Computer Use app approval timed out`; visual/real-click QA remains unverified.
- Packaged and inspected `prototype-v0.2.zip` with all five offline files. Git staging initially failed on `.git/index.lock`; the escalation request was rejected by the user. Stopped all Git mutations: no staging or commit was completed. Local artifacts remain available.

## Review Triage Log

One configured independent Blind Hunter review ran. All ten findings were checked against reachable prototype paths and patched; none deferred.

| Finding | Verdict and evidence | Resolution |
| --- | --- | --- |
| Invented registration fields in organizer roster | medium: new accounts used generated email/fixed gender instead of their entered fields | Render the authorized real name/email/gender from `s.users`; regression checks distinct values |
| Disabled default category remains selectable | medium: default draft and category union reintroduced disabled categories | Enabled-only defaults/options and submission validation; regression checks new drafts |
| Category labels/values interpreted as HTML | medium: Admin-entered `<` and quotes were interpolated into new fields | Escape text and attribute values; regression checks special characters |
| Disabled selected category leaves hidden filter | medium: the checkbox vanished while `filters.cats` remained | Clear inactive filter values on exploration |
| Host login loses return destination | low, accepted simple fix: supported protected `host` was omitted | Add protected destinations and test login return |
| Non-recipient new identities see recipient invitation buttons | medium: old branch assumed all remaining identities were Zoro | Recipient mismatch for every non-recipient/non-organizer |
| Admin aggregate statistics has no entrance | medium: permission existed but the visible link was creator-only | Add workspace and poll-page links; retain creator-only draft creation |
| Takedown leaves enabled offer acceptance controls | medium: handler refused while My Activities still advertised acceptance | Show unavailable offer state while retaining original expiry |
| Suspension releases a seat ahead of existing waiters | high: new registration could consume a seat before a waiting member | Process legal automatic waiters first, reserve per event/recipient, and test multiple events and acceptance/decline |
| Existing option names cannot be corrected | medium: FR-067 update behavior had no operation | Add audited name editing with explicit illustrative historical policy |
