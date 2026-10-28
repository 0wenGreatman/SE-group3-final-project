---
title: 'Complete survey creation and make sharing demonstrable in prototype v0.3'
type: 'feature'
created: '2026-10-28'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="explicitly requested local prototype update">

## Intent

**Problem:** The user asked whether v0.2 demonstrates FR-043 survey creation and sharing, and requested v0.3 if anything is missing. Inspection found only a hard-coded survey, with no creation/configuration flow. Post-event rating/public sharing already exists, but editing and a discoverable end-to-end entry are missing.

**Approach:** Extend the existing offline artifact with a survey hub, creation/draft/confirmation/opening flow, 1–5 distinct candidate dates, daily 30-minute ranges, deadline and three access modes. Connect created surveys to authorized reply, aggregate statistics and creator-only event-draft creation after deadline. Lock every setting except title/description on opening. Add an explicit sharing entry, eligible-activity selection, rating/text preview, publication, own editing/deletion and a clearly labeled optional simulation fixture. Preserve private information masking, one effective post per event/user, Admin deletion restrictions, all account/Admin flows and prior v0.2 archive. Package v0.3 and update UX coverage and walkthroughs. No production backend, external publication or VCS writes.

</frozen-after-approval>

## Implementation Notes

- Baseline: clean `doc-owen`, revision `68935b3313130bb506eab7da8da3d5986462d66c`. User previously declined Git mutation; do not stage, commit or ask again.
- `mockups/app.js` contains a fixed survey grid/reply map and activity-detail sharing. `account-admin.js` provides member gates, role switching, Admin operations and existing audit. Reuse them; add focused `poll-sharing.js` with router/form/action integration and preserve old survey links/state.
- FR-043–049 constrain survey behavior; FR-055–059 govern sharing. PRD/SRS remain untouched. Survey access never grants aggregate or individual-reply privileges. Creator/Admin may read only aggregates and a separate participant list. Admin cannot create an event from another creator's survey. Room codes share the local activity/poll allocation namespace and are not recycled.
- No intent gaps or irreversible changes: this is a bounded extension of the local demonstration, not a production feature release. Keep existing visuals as draft, use Chinese UI, and clearly label seeded/demo shortcuts.
- Verification: retain the prior 34 Node VM checks, add positive/negative cases for creation limits, locks, access, isolation and share publish/edit/delete/masking. Check JS/assets, inspect archive contents, perform one independent review and record actual browser-validation limits.
- Added `mockups/poll-sharing.js`, integrated routing/forms/actions and shared room allocations, and updated the static guide and draft UX documents. v0.2 source files were confirmed byte-identical to their archived counterparts before editing.
- Added 22 survey/sharing checks alongside the original 13 and account/Admin 21 (56 distinct scenarios); retained all existing journeys. Node VM checks are model checks with DOM substitutes, not real-browser or touch-device QA.
- Added a clearly labeled per-survey deadline clock that changes global simulated time and displays that time in the toolbar. Default survey dates/deadline are future-relative to the current simulated clock. Created surveys retain independent replies and survive refresh.
- Sharing now has eligible-event selection, explicit public preview/confirmation, scoped star/text drafts, own editing/cancel, soft deletion history and re-post eligibility; Admin deletion still bans re-posting. Dummy sharing fixtures are per-account and never rewrite existing activities.
- Preserve prior archives and source PRD/SRS. Package v0.3 locally; honor the earlier refusal of Git writes without prompting again. No remote deployment or VCS mutation.

## Review Triage Log

One independent Blind Hunter layer ran; all eight findings were reproduced/checked and patched. No findings deferred.

| Finding | Verdict and evidence | Resolution |
| --- | --- | --- |
| Refresh restores the seed selection for an active custom survey | high: a subsequent submission can replace the user's correct reply with the wrong/empty set | Hydrate from the persisted active survey; fresh-VM reload regression |
| Selecting a slot destroys its visible time label | medium: whole-button text replacement removed the new internal time spans | Update only the status child; preserve time text and accessible label |
| Global rating leaks between event composers | medium: a second event inherits a prior star choice without being rated | Per-event/per-account rating drafts; switching-composer regression |
| Replacing a private event draft leaves its old code reusable | medium: allocation remained attached to the account draft slot | Retire old draft allocations before creating from a survey; allocation regression |
| Statistics have counts but no FR-047 heatmap | medium: every nonzero/zero slot had identical treatment | Five proportional heat levels, legend and numeric/accessible totals |
| Self-delete removes history entirely | medium: FR-057 deletion state was lost | Soft-delete state/time, effective-record lookup, Admin history and legitimate re-post |
| Late-created survey cannot reach its default deadline | medium: available fixed time presets stopped before the new deadline | Future-relative defaults and a labeled survey-deadline clock; persisted custom time |
| Touch drag permits panning and lacks cancellation handling | medium: advertised gesture could cancel/scroll or select text | Slot-specific touch policy and pointercancel reset; model/static checks, actual touch QA remains unperformed |
