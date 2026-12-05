# Fresh JoinPal on Google Cloud

This release starts with a new database. Do not read, change, delete or migrate
Railway resources or import old users/events. Do not run the demo seed command.
The container's `start.py` calls the existing locked, additive `Database.migrate()`;
it creates schema and category/reason reference records. Never execute
`code/database/schema.sql` directly: its prologue drops a database.

## Automatic releases from main

`.github/workflows/cloud-run.yml` runs backend tests with disposable MySQL and
Mailpit, then frontend unit tests and the frontend build on pull requests and
pushes to `main`. Only a tested push to `main` can deploy to the existing
`joinpal-public` Cloud Run service in `asia-east1`. Production deploys are
serialized. Each run packages the application with the existing allowlist,
publishes an image tagged with the Git SHA, creates a revision using the image
digest, moves traffic to that revision and checks `/api/health`.

Before merging the workflow, run `./deploy/gcp/setup-github-deploy.ps1` in
Windows PowerShell with an authorized `gcloud` account and GitHub CLI session.
The script addresses the documented JoinPal project explicitly, takes the
registry repository from the live service, and sets three non-secret GitHub
repository variables. It requires the operator to be able to create the
dedicated deployer, configure Workload Identity Federation and resource IAM,
and write GitHub repository variables. The trust condition accepts only push
tokens for this repository, workflow path and `refs/heads/main`.

The deployer can push to the existing Artifact Registry repository, update
the existing Cloud Run service and attach its runtime service account.
Deploys reuse the current runtime configuration, including database and
Secret Manager references. The original workflow in `deploy.yml` deploys
the GitHub Pages mockups. The first Cloud Run deployment can be verified
under **Actions → JoinPal CI and Cloud Run** after the workflow lands on
`main`. The deploy job summary lists the revision and digest.

## Release settings

Use the owner's project and existing trial billing only (reported balance
TWD 9727, expiry 2027-02-01; verify in billing before provisioning). Do not upgrade
to paid billing. Region: `asia-east1` (Taiwan). Cloud SQL: MySQL 8.0 Enterprise,
single-zone `db-f1-micro`, 10 GB SSD, automatic storage increase capped at 20 GB,
daily automated backups with seven retained backups, deletion protection on.
Use a new `joinpal` database with `utf8mb4` / `utf8mb4_unicode_ci`.

Cloud Run: gen2, 1 vCPU, 512 MiB, service minimum/maximum 1, revision maximum 1,
concurrency 20, 60-second request timeout, CPU throttling disabled, startup boost
disabled. The five-second durable mail worker requires CPU while idle. Keep the
existing single Uvicorn worker and `--no-proxy-headers --no-access-log`.
Use only the direct HTTPS `run.app` URL, without a load balancer, CDN or extra proxy.
Scaling caps are operational targets, not hard billing caps; deployments can
briefly overlap instances. Avoid traffic splitting and tagged idle revisions.

## Authentication and least privilege

Authenticate interactively with `gcloud auth login`, select the owner's project
explicitly, and confirm the active account/project. Never create service-account
keys. The implementer does not provision resources or inspect production secrets;
these steps belong to the authenticated deployment operator.

Enable `run.googleapis.com`, `sqladmin.googleapis.com`,
`secretmanager.googleapis.com`, `artifactregistry.googleapis.com`,
`cloudbuild.googleapis.com`, `iam.googleapis.com`, `cloudresourcemanager.googleapis.com`,
`billingbudgets.googleapis.com`, and `logging.googleapis.com`.
Preserve the existing Gmail OAuth sender authorization and its original OAuth
client project; Gmail API must remain enabled there. Do not request new scopes.

Create separate `joinpal-runtime` and `joinpal-build` service accounts. Runtime
needs `roles/cloudsql.client` in this project and
`roles/secretmanager.secretAccessor` on only the four named secrets below.
Build needs `roles/artifactregistry.writer` on the target Docker repository,
`roles/logging.logWriter`, and read access only to its source staging bucket.
Grant source upload access to the deploying operator, not the runtime account.
Do not grant either service account Owner/Editor, deploy permissions, or keys.
The operator needs resource creation/deployment permissions and service-account
user permission on the identities it attaches. Cloud Run's service agent needs
image read access if the repository is in a different project; keep everything
in this project. Keep Cloud Run IAM invocation private until validation finishes.

## Fresh Cloud SQL and secrets

Create the SQL instance with the settings above, public IPv4 enabled for the
authenticated managed connector, and **no authorized networks**. Require
encrypted connections and use the per-instance managed CA. This does not expose
unauthenticated MySQL access; the application uses Cloud Run's authenticated
Cloud SQL Unix socket. Do not add `0.0.0.0/0`, a workstation range, or public TCP
database ingress. Use Cloud SQL Auth Proxy with interactive IAM credentials for
operator SQL work, bound to loopback only.

Create a dedicated password-authenticated MySQL user with privileges scoped to
`joinpal.*`: SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES.
The startup migration needs these DDL privileges; no global privileges, GRANT
OPTION, or root credentials belong in the runtime. If the console creates a user
with broader defaults, revoke those grants before use. Verify `SHOW GRANTS`.

Install secrets using Secret Manager's console or standard input/temporary files
outside the repository with restrictive permissions. Never put secret values in
command arguments, shell history, logs, tracked YAML, Docker build arguments or
the build context. Delete temporary credential files after installation.

| Secret | Value |
| --- | --- |
| `joinpal-database-url` | `mysql+pymysql://joinpal_app:URL_ENCODED_PASSWORD@/joinpal?unix_socket=/cloudsql/PROJECT:asia-east1:INSTANCE&charset=utf8mb4` |
| `joinpal-gmail-client-id` | Existing sender OAuth client ID |
| `joinpal-gmail-client-secret` | Existing sender OAuth client secret |
| `joinpal-gmail-refresh-token` | Existing sender refresh token |

Percent-encode password special characters. Check that the socket path is under
108 characters. Record numeric secret versions, never secret values. The template
uses pinned versions rather than `latest`; `GMAIL_SENDER` is the authorized sender
address. Do not set `GMAIL_CREDENTIALS_FILE` or copy local credential files.

## Package, build and deploy

1. Run focused tests from `code/backend`:
   `.venv/Scripts/python -m pytest ../../tests/backend/test_client_ip.py -q`.
   Run MySQL regression tests only against disposable local databases.
2. From the repository root run `node deploy/app/package.mjs`. Inspect its printed
   output directory and allowlisted manifest. Upload **only that directory**;
   never submit the repository root, `.env`, backups, tests or credentials.
   The existing pinned Dockerfile builds the frontend and startup migration.
3. Create an Artifact Registry Docker repository in `asia-east1`. Submit that
   packaged directory with Cloud Build using `joinpal-build` explicitly. Copy `cloudbuild.template.yaml` outside the context, replace its image URI,
   and supply that build configuration containing a Docker build/push step,
   the image URI, and `options.logging: CLOUD_LOGGING_ONLY` (required when using
   a custom build identity without a logs bucket). Set an explicit source staging
   bucket to which the build identity has read-only access. The Docker builder
   performs `build -t IMAGE .` and `push IMAGE`; declare IMAGE in `images`.
   Use `gcloud builds submit PACKAGE_DIRECTORY --config BUILD_CONFIG
   --service-account projects/PROJECT/serviceAccounts/BUILD_SA
   --gcs-source-staging-dir gs://STAGING_BUCKET/source --project PROJECT`.
4. Resolve the pushed image digest and record source revision plus any working
   tree patch used. Deploy by `...pkg.dev/PROJECT/REPOSITORY/IMAGE@sha256:...`,
   not a mutable tag. Preserve the exact manifest and build ID for rollback.
5. Copy `service.template.yaml` outside the package and replace every
   `__PLACEHOLDER__`: project ID/number, service name, runtime account prefix,
   SQL instance, image digest URI, numeric secret versions, sender, HTTPS URL.
   The template explicitly overrides the Dockerfile's Railway IP-source default.
6. For the first private deployment only, use an HTTPS placeholder origin such as
   `https://pending.invalid`. Apply with `gcloud run services replace RENDERED_YAML
   --region asia-east1 --project PROJECT`. Obtain the actual URL using
   `gcloud run services describe SERVICE --region asia-east1 --project PROJECT
   --format=value(status.url)`. Replace **both** FRONTEND_URL and ALLOWED_ORIGINS
   with that exact URL without a trailing slash and reapply before public use or
   email tests. Confirm all remaining placeholders are gone.
7. Inspect the deployed service, revision and IAM policy: correct digest, runtime
   identity, socket attachment, secret versions, secure cookies, dev tools off,
   Cloud Run mode, min/max scale and CPU always allocated. Probe `/api/health`
   with authenticated invocation and require HTTP 200 plus `database: mysql`.
   Check `/` serves the frontend. Confirm fresh DB user/event counts are zero
   before creating acceptance accounts; required reference records must exist.
8. **Before granting public invocation**, complete the spoofed-header and second
   real-egress acceptance checks below through authenticated invocation on the
   direct service URL. Use an authorized invoker's identity token from each real
   egress; do not make the service public to run these tests. Record both checks
   as passed. If either is incomplete or fails, keep invocation private.
   Only then grant public HTTP invocation separately:
   `gcloud run services add-iam-policy-binding SERVICE --region asia-east1
   --project PROJECT --member=allUsers --role=roles/run.invoker`.
   This is the only public service; no database IAM/public network relaxation.

## Trust boundary and live acceptance

`CLIENT_IP_SOURCE=cloud-run` accepts exactly one X-Forwarded-For header field and
parses only its final hop. Earlier hops and X-Real-IP are untrusted. Missing or
duplicate fields, an empty final hop, non-IP values and zone IDs fail closed with
503 for rate-limited operations. IPv4-mapped IPv6 becomes canonical IPv4. Direct
mode still uses the socket peer; Railway still requires one valid X-Real-IP.

This is a **provisional direct-Cloud-Run trust boundary until observed live**.
The one-hop precedent is [Google's Cloud Run sample change](https://github.com/GoogleCloudPlatform/nodejs-docs-samples/pull/3586).
It is not a guarantee for arbitrary proxy chains. Do not enable an additional
proxy or change Uvicorn proxy parsing without redesign and fresh live tests.

Record timestamps, status codes and redacted results for these acceptance checks:

- Using controlled inboxes, register and verify an account, login, reset its
  password, and exercise the week-two mail/room/account gates. Check cookie
  `Secure`, `HttpOnly`, `SameSite=Lax`, and the production origin in mail links.
  No demo accounts may be seeded. Avoid storing verification/reset tokens in logs.
- On one real egress, send requests to the shared 15-per-60-second mail gate,
  varying spoofed X-Forwarded-For prefixes and X-Real-IP. The 16th request must
  still be rejected (429), with the original shared gate unchanged. Avoid the
  per-account cooldown confound by using distinct controlled test identities and
  the same mail-gate operation; first verify each attempt consumes that gate.
  A fabricated forwarding header is never a second client.
- While that first egress is limited, repeat from an independently observed real
  egress (for example a mobile connection). It must have an independent quota.
  Record evidence privately without publishing raw client IPs. If a real second
  egress is unavailable, mark acceptance incomplete, not passed. If forwarding
  behavior differs, keep invocation private and revise the trust model.
- Queue a Gmail message, then stop all HTTP requests, including health polling.
  Inspect Gmail delivery and the durable outbox via an authenticated SQL operator
  connection after a quiet interval. Require `sent_at` and actual inbox receipt
  without a visitor request. The platform startup probe is not a keepalive.
- Restart/redeploy with the same database and verify migration preserves accepted
  data and pending mail. Capture Gmail failure/retry behavior without logging
  tokens or message bodies. Record which tests were not run.

## Operations, cost, backups and rollback

Set billing alerts well below the remaining credit (for example 25%, 50%, 75%,
90% of a chosen project budget). Budgets notify; they do not stop spending.
Review costs and trial expiry regularly; always-allocated CPU, the minimum
instance, SQL, backups, builds, image storage and egress all consume credit.
Keep SQL automatic growth bounded at 20 GB and alert before disk exhaustion.
Do not add HA, replicas, load balancers, CDN, or extra instances for this workload.
Do not automatically upgrade billing when credit expires. Stop this deployment's
resources deliberately when no longer needed, preserving a verified backup first.

To suspend this deployment, stop authenticated callers and health polling, then
run the following commands after substituting this deployment's identifiers:

```powershell
gcloud run services remove-iam-policy-binding SERVICE --region asia-east1 --project PROJECT --member=allUsers --role=roles/run.invoker
gcloud run services update SERVICE --region asia-east1 --project PROJECT --min 0
gcloud sql instances patch SQL_INSTANCE --project PROJECT --activation-policy NEVER
```

No application traffic is needed to apply these settings. Minimum zero allows
Cloud Run to scale down after idle time even with always-allocated CPU; it does
not immediately terminate an active instance or prevent an authorized caller
from starting one. Keep callers stopped. This template has no revision-level
minimum; if one was added later, clear it too before relying on scale-to-zero.
Cloud SQL storage and backups remain billable while stopped, as do retained
images and other stored artifacts. These commands do not delete data.

Verify the effective settings and completed SQL operation with:

```powershell
gcloud run services get-iam-policy SERVICE --region asia-east1 --project PROJECT
gcloud run services describe SERVICE --region asia-east1 --project PROJECT --format=yaml
gcloud sql instances describe SQL_INSTANCE --project PROJECT --format="yaml(state,settings.activationPolicy)"
gcloud sql operations list --instance SQL_INSTANCE --project PROJECT --limit=5
```

Confirm there is no `allUsers` invoker binding, the service minimum is zero,
no revision minimum keeps instances alive, SQL activation policy is `NEVER`,
and the stop operation is `DONE` without errors. SQL's `state` may still read
`RUNNABLE`; check activation policy and operation completion rather than treating
that state alone as proof of running compute. Confirm Cloud Run instance count
falls to zero in Cloud Monitoring after idle time, without sending HTTP probes.
See [SQL stop/start behavior](https://docs.cloud.google.com/sql/docs/mysql/start-stop-restart-instance).

Check daily backups and retention, and take an on-demand backup before releases.
Test restore only into a separate disposable instance, never over this database
or Railway. Backup copies and any exports contain sensitive data; keep them out
of Git and the build package. Disable/delete test resources after the test.

Keep the previous known-good digest, secret versions, service configuration and
revision name. For application rollback, restore the known-good YAML/digest with
100% traffic and the same production URL, SQL connection, CPU and scaling rules.
Additive migrations are not automatically reversed; check schema compatibility
before rollback. Restore data only through a separately reviewed backup recovery.
If this first deployment fails acceptance, remove public invocation and diagnose;
do not fall back to Railway data. Report any missing live evidence honestly.

Platform references: [Cloud Run YAML](https://docs.cloud.google.com/run/docs/reference/yaml/v1),
[Cloud SQL sockets and authentication](https://docs.cloud.google.com/sql/docs/mysql/connect-run),
[minimum instances](https://docs.cloud.google.com/run/docs/configuring/min-instances).


### 治理功能的既有資料庫升級

部署套件的 `deploy/app/start.py` 先執行 `db.migrate()`，成功後才啟動 uvicorn。
此順序不可交換：舊 `cancellation_request` 可能缺少 `request_reason` 或 `review_note`；
遷移逐欄新增 nullable `VARCHAR(500)`，可重跑且保留既有列。遷移失敗時停止啟動並修正錯誤，
不要執行 `schema.sql` 的 DROP/重建前導段，也不要用 demo seed 覆蓋正式資料。
先對備份/隔離副本驗證遷移，再以相同套件啟動服務；治理原因完整記於 audit_log JSON，
既有 500 字 summary 只存摘要，event.takedown_reason 存受控原因碼。

本次檢舉處理另逐欄新增 `report.handling_note VARCHAR(1000) NULL`，保留舊案件且可重跑；
同樣由上述啟動遷移完成，不能先讓新版 API 接收流量再補欄位。分類與檢舉原因沿用穩定 ID，
改名／停用後不重新灌入舊名稱。回退程式時保留新增 nullable 欄位，不做反向 DROP。
此版本目前僅在隔離 MySQL 驗證；正式發布仍須依本文件備份與發布流程另行執行。
