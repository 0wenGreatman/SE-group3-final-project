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

The initial local frontend demo has now been connected to the Python API and MySQL. Authorization and capacity checks run on the server; the local adapter remains test-only. Email is delivered via SMTP into the local Mailpit inbox. The original prototype remains unchanged.
Scope follows the user-approved week-one slice; Profile editing, email changes and full waitlist invitation processing are deferred.

Initial verification: inspected desktop (1440 × 900), tablet (768 × 1024) and mobile (390 × 844) screenshots. The automated visual pass had 0 failures and warned about small metadata, content continuing below the fold, and the 31px mobile greeting. No inspection rules were disabled.

Readability revision, based on user feedback: body text, navigation and form inputs now use 16px, supporting copy 14px, and compact metadata a minimum of 13px. These sizes use rem units to respect the browser's default font size. Event titles are 18px on desktop and 20px on mobile. The mobile search placeholder is shorter so it remains readable at 16px. Rechecked the three viewport widths and the mobile event form: no horizontal page overflow. The larger greeting and scrolling event catalogue retain their original visual hierarchy.

Source lint has 0 failures. Its warnings identify the three actual form sections and demo instructions, the decorative intro kicker, hex conversion in password hashing, and shadows limited to transient dialogs/toasts. These do not add fake hierarchy or resting card elevation.

Browser verification covers registration and email verification, publishing a new event, finding it and receiving Auto approval, Manual pending/approval/rejection and notifications, and a full event's waitlist rank. The mobile registration list was also inspected. `npm test` passes all 13 domain/repository scenarios and `npm run build` succeeds. The browser console reported zero errors and zero warnings.
