---
title: 'Protect unsaved event edits when leaving'
type: 'feature'
created: '2026-12-08'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent">

## Intent

Editing an event and navigating away in JoinPal can lose all unsaved changes. Offer continue editing, discard and leave, or save and leave. Leave only after the requested save succeeds, keeping the form and existing validation feedback available on failure. Use the existing draft save flow for new or draft events and the existing update flow for published events.

</frozen-after-approval>

## Implementation Notes

- Keep an editor-local baseline across state refreshes. Reuse the existing server validation and optimistic version check.
- Cover in-app navigation from the form and publish preview, with the browser's native prompt for document unload.
- Reuse the editor's error summary for failed saves and test the user-visible behavior in Chromium.
- Protect sticky form input during transient snapshot errors. A confirmed identity change still unmounts the previous user's form, and stale save completions are ignored.
- Keep the standard snapshot refresh before opening the detail after a regular publish. A follow-up refresh error does not turn a successful save into a failed save.
- Verified with 35 frontend tests, 83 Chromium tests with mocked APIs, and a production frontend build.

## Review Triage Log

- Medium, fixed. The browser-history fallback replaced a destination URL. The router now keeps relative indexes in History API state, which lets it restore the existing editor entry.
- Medium, fixed. Forward navigation to the editor used to leave a stale dialog visible. The pending history departure is now canceled when the user returns to the editor.
- False as a regression. Cross-account snapshot changes intentionally unmount private pages. The async save now follows the existing request-scope guard to keep old session completions from navigating the new session.
- Medium, fixed. The editor compares persistable values, so fields hidden by the selected visibility cannot trigger a false prompt.
- Medium, fixed. Ordinary save refreshes the snapshot before routing to the saved event, preserving the established detail-page behavior.
