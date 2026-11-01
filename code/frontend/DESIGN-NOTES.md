# JoinPal frontend design

Visual lead: design-taste-frontend, editorial-greeting, seed 798830356. No redraws.
Face: a pale sage ground from outdoor meetups; a linked J/P mark and stable participant avatar tints.
Signature: each event has a date ticket and a real approved/capacity count, from the same data as host management.
The 12-column canvas uses 16px gutters. At 1100px, (1100 − 11 × 16) / 12 = 77px per column.

Objects: public events, draft events, users, registrations, notifications and demo mail.
Each event has 1–3 of the nine FORM categories, a region, place, four times, approval mode and capacity.
Six seed events illustrate Auto, Manual and full capacity. Counts always derive from registration rows.
Dates are relative to the first initialization, rendered and entered in Asia/Taipei.
Visitors explore; members apply and check outcomes; hosts publish and review.
Explore asks: what would I like to join? Filters and date tickets answer it.
Detail asks: does this activity fit, and can I apply? The event facts and registration panel answer it.
Hosting asks: who is waiting for my decision? Pending counts and review actions answer it.
Builder asks: is this activity ready to publish? Inline constraints and preview answer it.
Inbox asks: what changed for my applications? Unread, personal outcome rows answer it.
Account asks: can I sign in / verify / reset? One form per task answers it.

This is a local frontend demo, not backend authorization or email delivery. The original prototype remains unchanged.
Scope follows the user-approved week-one slice; Profile editing, email changes and full waitlist invitation processing are deferred.

Initial verification: inspected desktop (1440 × 900), tablet (768 × 1024) and mobile (390 × 844) screenshots. The automated visual pass had 0 failures and warned about small metadata, content continuing below the fold, and the 31px mobile greeting. No inspection rules were disabled.

Readability revision, based on user feedback: body text, navigation and form inputs now use 16px, supporting copy 14px, and compact metadata a minimum of 13px. These sizes use rem units to respect the browser's default font size. Event titles are 18px on desktop and 20px on mobile. The mobile search placeholder is shorter so it remains readable at 16px. Rechecked the three viewport widths and the mobile event form: no horizontal page overflow. The larger greeting and scrolling event catalogue retain their original visual hierarchy.

Source lint has 0 failures. Its warnings identify the three actual form sections and demo instructions, the decorative intro kicker, hex conversion in password hashing, and shadows limited to transient dialogs/toasts. These do not add fake hierarchy or resting card elevation.

Browser verification covers registration and email verification, publishing a new event, finding it and receiving Auto approval, Manual pending/approval/rejection and notifications, and a full event's waitlist rank. The mobile registration list was also inspected. `npm test` passes all 13 domain/repository scenarios and `npm run build` succeeds. The browser console reported zero errors and zero warnings.

Visual refinement after checkpoint `1310e90`: keep the sage/teal identity and date-ticket signature, replace the scenic greeting with a compact task title, and make the event cards the primary visual material. Event titles precede their time and location; availability and approval mode are grouped. Mobile categories use an explicit expandable control with multi-selection preserved. Form headings are direct nouns without numbering. Semantic text tokens retain 16px body copy and 13–14px secondary text; headline sizes are consolidated. Four new topic-specific photographs replace unrelated landscapes/illustrations, with attribution at `/image-credits.html`; images remain illustrative demo content. No style redraw or business rule change.

### Refinement verification

ROUND 2
Seen in one second: explore activities, then dated activity photographs.
Idea (one sentence): date tickets and availability make shared activities easy to compare.
Live thing: working category, location and date filters; registration state from the existing repository.
Layout words by section: title / search / categories / event grid / invitation; editor=form/preview.
Scores (subjective): design 7.5 · usability 8 · creativity 6.5 · content 7 → overall 7.4.
Caps applied: no remaining page-only caps are applied to these app screens; the identity is still a familiar community-event approach.
Top three prior problems addressed: (1) first desktop cards move from about y=612 to y=434, and the first mobile card now fits in the 390×844 viewport; (2) equipment, coastal walking, board games and conversation now have topic-specific photographs; (3) mobile has an explicit expandable category selector, with multi-selection and retained state verified in the browser.
Remaining limitations: photographs illustrate the activity types rather than actual events; long location strings truncate within list cards and are fully available on detail pages. No business logic or schema changes.

Production inspector: 0 FAIL, 1 WARN (previously 0 FAIL, 2 WARN). The remaining below-fold warning concerns the continuing event catalogue; the first complete row is visible, so further compression is not needed. Source lint: 0 FAIL, 3 WARN (previously 11): password hex padding and two legitimate overlay shadows. Viewed every production screenshot at 1440/768/390, plus expanded mobile categories, detail and form screens. Node tests: 13/13. Production build succeeds. Browser console: 0 errors, 0 warnings. Final screenshots: `output/playwright/style-refined/`.
