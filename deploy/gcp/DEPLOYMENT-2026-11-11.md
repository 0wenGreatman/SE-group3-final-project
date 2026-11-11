# Fresh GCP deployment acceptance — 2026-11-11

## Deployment

- Public canonical URL: https://joinpal-public-wsi3qkhqva-de.a.run.app/
- Project: `project-663e79c1-6672-4984-baf`; region: `asia-east1`.
- Cloud Run service: `joinpal-public`; Cloud SQL instance: `joinpal-mysql`.
- New MySQL database `joinpal`, created empty. Startup migration produced zero users,
  events and registrations, plus 9 categories and 6 report reasons before acceptance.
- Railway resources were not changed, exported, restored or deleted. Its original
  disk remains outside this deployment. Existing members must register again.
- Runtime identity `joinpal-runtime` has Cloud SQL Client and access to four specific
  Secret Manager secrets. SQL account `joinpal_app` has only schema-scoped DML/DDL.
- One minimum/maximum Cloud Run instance, 1 CPU, 512 MiB, CPU always allocated,
  concurrency 20. Secure cookies enabled; developer endpoints disabled.
- MySQL `db-f1-micro`, single zone, 10 GB SSD with automatic growth capped at 20 GB;
  encrypted connector access, no authorized public networks, deletion protection.
- Daily backups retain seven copies. On-demand backup `1794367366264` succeeded.
- Monthly TWD 3000 alerts at 50%, 80% and 100%, excluding credits from usage totals.
  This alert budget does not stop spending. No billing-account upgrade was made.

## Verification

- 155 backend tests passed in disposable Cloud Build MySQL/Mailpit containers,
  including the new application-level Cloud Run quota case. Build:
  `1e8c7f8a-9e3c-4da6-af70-2622e9422c73`.
- 19 Playwright frontend interaction tests passed with mocked APIs; frontend unit
  tests and production build passed. These are separate from live acceptance.
- Two fresh controlled Gmail aliases registered; both actual messages arrived and
  both verification links were completed through Chrome. Outbox delivery completed
  on the first attempt while the site received no further test HTTP requests.
- Live API acceptance passed Profile persistence/private-field filtering, private
  room access, account-bound invitations/wrong-account refusal, Auto registration,
  Manual pending/approval, notifications, poll reply privacy/statistics/participants,
  natural cutoff and exact draft times, early/self/idempotent/manual check-in, and
  ended-event review editing/deletion with restricted-event details masked.
- Five invalid room codes locked only the tested account; a different account was
  unaffected. Production secret paths and developer endpoints returned 404.
- Chrome also loaded actual poll statistics and created a second draft through the
  UI, preserving 2026-11-16 12:00–13:00. The test account was logged out afterward.
- Same-source spoofed XFF prefixes, duplicate XFF fields, X-Real-IP and Forwarded
  shared the 15/60 quota. Fifteen requests returned 200 and the next returned 429.
- At `2026-11-11T03:14:08Z`, Cloud Build's independently observed egress returned
  200 while nearby local requests returned 429. Cloud Run remote IPs were distinct;
  both matched the application's stored quota hashes. Temporary build invocation
  and self OIDC-token permissions were removed afterward. No raw IPs are recorded here.
- A same-image redeployment preserved counts and login: 2 controlled users,
  5 private/draft test events, 3 registrations, 1 poll and 2 delivered mail rows.

## Release provenance and limits

The initial image was built from main `8b1856691abda91b93f1f1a6408b68be18c3cc3d`
plus the reviewed Cloud Run IP change. Final packaging additionally updates the
privacy page to identify Google Cloud and the retained Railway disk. The allowlist
contains 53 application files; credentials and demo fixtures are excluded.

Final revision: `joinpal-public-final-20261111` (100% traffic).
Final image digest: `sha256:d47fd0be7cff3ad72b77d69b78459b2969e9b68efc160183c87d6305e5f4b992`.
Final build: `37730516-fd42-42e1-bbdd-1bdabc389d8b`.
All 53 deployed source files matched the working tree. Source manifest SHA256:
`7f643f6462076fa89de5377c61f5c3569b48c4517c6471858c5eebeb4d9686aa`.
Final health, privacy text, empty public activity listing and retained data counts passed.

No old-data migration, physical-phone QR scan, backup restore drill, or load test
was performed. Only the new private acceptance events had their lifecycle times
adjusted for check-in/review testing, with owner/title/visibility checks. Test
accounts and private fixtures remain for audit; no public demo activity was seeded.
Gmail failure/retry behavior is covered by automated tests, not an induced live
provider outage. The first two backend CI attempts lacked test bootstrap inputs;
those isolated test-runner omissions were corrected before the passing run.

Local detailed evidence is under ignored `output/gcp-*` and `output/playwright/`.
Credentials remain only in ignored local settings and Secret Manager. GitHub was
not pushed as part of this deployment.
