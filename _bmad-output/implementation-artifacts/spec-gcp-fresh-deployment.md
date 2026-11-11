---
title: 'Fresh JoinPal deployment on Google Cloud'
type: 'chore'
created: '2026-11-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '8b1856691abda91b93f1f1a6408b68be18c3cc3d'
context: []
---

<frozen-after-approval reason="user explicitly authorized fresh GCP database, deployment and testing">

## Intent

**Problem:** Railway has stopped the school project after exhausting credit. The owner explicitly requests a new GCP database and deployed site, with no migration of old data. The existing Railway disk must remain untouched.

**Approach:** Reuse the reviewed React/FastAPI container and additive MySQL migrations on Cloud Run and Cloud SQL. Preserve Gmail sending using the existing sender authorization. Add an explicit direct-Cloud-Run client-IP mode, deployment/runbook artifacts and focused tests. The parent agent handles authenticated cloud provisioning and production acceptance; this implementation work produces the local application/configuration artifacts.

## Boundaries & Constraints

**Always:** Keep existing week-two domain rules and UI unchanged. Create fresh application data, with only the migration's required category/reason records. Use the existing non-destructive startup migration. Scope this to the owner's GCP project and available TWD 9727 trial credit ending 2027-02-01. Start with Taiwan asia-east1, a single-zone db-f1-micro MySQL instance, 10 GB storage with a bounded increase, and one small Cloud Run instance. Keep CPU allocated and one minimum instance so the existing durable mail worker continues when no HTTP request is active. Cap service scaling at one for this school workload. Use separate least-privilege runtime/build identities, Secret Manager, an authenticated Cloud SQL connector/socket, and no public authorized MySQL network ranges. Keep production secure cookies and dev tools disabled. Only publish the HTTP application; no extra external load balancer or CDN. Preserve unrelated working-tree changes.

**Never:** Modify or delete Railway resources; restore its data; copy its users/events; seed demo users; expose secrets in Git, logs, frontend, images or build context; create account keys; upgrade the Google billing account to paid; enable MySQL public allow-all access; use fabricated forwarding headers as independent clients in live verification. Do not change functional requirements to make tests pass.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
| --- | --- | --- | --- |
| Direct local mode | Any forwarding headers | Socket client host is used | Existing behavior preserved |
| Railway mode | A valid single X-Real-IP | Canonical address is used | Missing/duplicate/invalid address fails closed |
| Direct Cloud Run mode | A single X-Forwarded-For field, optional untrusted prefix, final valid IP | Use only final edge-appended hop, canonicalize IPv4-mapped IPv6 | Never choose user-controlled first hop or X-Real-IP |
| Malformed Cloud Run identity | Missing/duplicate header, empty final hop, non-IP, zone ID | Rate-limited operation cannot proceed | 503; no fallback to attacker-controlled data |
| Invalid configuration | Unsupported IP-source value | Application refuses startup | Clear non-secret validation error |

</frozen-after-approval>

## Code Map

- `code/backend/app/client_ip.py`: current direct and Railway identity parser; both mail gates and generic throttles already call it through main.py.
- `code/backend/app/config.py`: dataclass environment settings and source allowlist validation.
- `code/backend/tests/test_client_ip.py`: no database required; covers existing IP semantics.
- `code/backend/tests/test_week_two_gaps.py`: isolated MySQL integration coverage for 15-per-minute mail IP gate and account room gates. Reuse existing fixture patterns where useful.
- `code/backend/app/main.py`, `mail.py`, `db.py`: mail loop every five seconds, durable transaction outbox, and additive locked migration. No mail/business rewrite is needed with always-allocated CPU.
- `deploy/app/package.mjs`, `Dockerfile`, `start.py`: existing 53-file allowlisted packaging, pinned image dependencies, one Uvicorn worker with no proxy parsing/access logs. Reuse as-is; explicitly override the Dockerfile's Railway IP-mode default in GCP service variables.
- `deploy/gcp/README.md`: new operational runbook, exact release configuration and platform trust boundary.
- `deploy/gcp/service.template.yaml`: non-secret parameterized Cloud Run v1 template demonstrating scaling, startup probe, CPU allocation, runtime service identity, SQL socket, secrets and production origins. Document substitution of actual project, instance, image, secret versions and HTTPS service URL before application.

## Tasks & Acceptance

**Execution:**
- [x] `code/backend/app/client_ip.py`, `config.py` -- add explicit `cloud-run` mode while preserving all existing modes; fail closed on malformed edge identity.
- [x] `code/backend/tests/test_client_ip.py` -- cover every matrix row, including multiple prefixes, spoofed X-Real-IP, duplicate fields, empty tail, IPv6 canonicalization and unsupported mode validation.
- [x] `deploy/gcp/service.template.yaml` -- provide a safe non-secret template using the existing container and Cloud SQL Unix socket; keep requests available publicly only via Cloud Run IAM configured separately.
- [x] `deploy/gcp/README.md` -- explain fresh data, authentication, APIs, identities, secret installation, Cloud SQL setup, packaging/build/deploy, URL replacement, health checks, Gmail live testing, spoof and second-egress IP tests, cost controls, backups and rollback.

**Acceptance Criteria:**
- Given the existing test suite, when focused tests and configuration validation run, then direct and Railway behavior remains unchanged and the new Cloud Run parser passes its adversarial cases.
- Given a new database, when the original container startup migration runs, then schema and reference data exist without prior users/events or demo fixtures.
- Given a direct run.app ingress, when deployed smoke tests rotate spoofed forwarding headers, then one real client still shares its 15/60 quota; a second real egress has independent quota. Until observed, the IP trust boundary remains provisional and must not be reported verified.
- Given production deployment with no active HTTP requests, when a Gmail message is queued, then the always-allocated worker can deliver without requiring a visitor to keep the instance active.
- Given this local implementation, when credentials are inspected, then no secret or local backup is included in versioned files or packaging.

## Implementation Notes

User already authorized resource creation, a fresh database and deployment/testing. Unrelated deletion of code/database/hello.txt and the swipe proposal are excluded. No additional product/intent decision is needed. Cloud authentication is a separate pending user login; the implementer must not provision cloud resources or access production secrets. Parent performs operational acceptance after local code review.

The one-hop parser is supported by GoogleCloudPlatform/nodejs-docs-samples PR 3586 (Cloud Run trust proxy=1), not a broad promise for arbitrary load balancer chains. Reject duplicate field ambiguity. Do not support extra proxies without redesign and live proof. The active deployment's forwarding behavior must be verified before final success.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Evidence and resolution |
| --- | --- | --- |
| Blind 1: public invocation precedes IP acceptance | medium / patch | Runbook sequence could expose unverified trust. Authenticated spoof and second-egress acceptance are now explicit prerequisites for allUsers. |
| Blind 2: no reviewed Cloud Build configuration | low / patch | Added parameterized cloudbuild.template.yaml; actual submitted config follows it, custom build identity and logging verified by successful build. |
| Blind 3: no Cloud Run application-level quota test | low / patch | Parameterized the existing database-backed Railway quota test for Cloud Run; all 155 backend tests passed. Actual two-egress live acceptance also passed against platform logs and database quota hashes. |
| Blind 4: live trust evidence absent | false | Spec and runbook explicitly label trust provisional and production acceptance pending; neither claims a completed deployment test. Record actual results before completion. |
| Blind 5: shutdown instructions vague | low / patch | Added concrete IAM removal, min0, SQL NEVER and status commands, noting ongoing storage/backup charges. |
| Edge reviewer | no findings | Traced implementation and spec; returned empty finding list. |
| Verification reviewer | no findings | No additional verification gaps found. |

## Verification

- From code/backend: `.venv/Scripts/python -m pytest tests/test_client_ip.py -q`.
- Run relevant MySQL regression tests when local Docker is available; never point tests at production.
- Parse the YAML template and inspect security/scaling/socket/secret settings. `git diff --check`.
- Parent later performs isolated image startup and live HTTPS/Gmail/week-two smoke tests, records exact source revision, image digest, service URL, resource configuration and test limits.

### Executed verification

- 35 focused parser/config cases and 21 Gmail cases passed locally; the full backend suite (including those cases) passed 155 tests in isolated Cloud Build MySQL/Mailpit containers.
- 19 frontend browser tests, frontend unit tests and production build passed.
- Live registration and inbox verification, idle mail delivery, Profile, rooms/invitations, Auto/Manual, polls/privacy/drafts, check-in/reviews, account and real IP gates passed. See deploy/gcp/DEPLOYMENT-2026-11-11.md for evidence and limits.
- Added Cloud Build template, scoped local-output ignore, deployment record and corrected privacy-provider text as operational follow-through.
