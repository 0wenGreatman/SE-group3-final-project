# JoinPal full application on Railway

React is built with Vite and served by FastAPI on the same HTTPS origin. API
requests use `/api`; page navigation uses hash routes. MySQL uses Railway's
private network and a persistent volume. The backend sends account messages
through the owner's Gmail API authorization (`gmail.send` only).

## Deployment

- Project: `JoinPal` (`08e8d077-20d7-4113-8d1e-5f9f3850a649`).
- Environment: `production` (`2faa901b-eb1b-4e55-9b4e-3fd052d87744`).
- Web: `joinpal-public` (`06597b0a-3ee0-4256-8a31-9f1de05eeb37`).
- URL: https://joinpal-public-production.up.railway.app/
- MySQL: `d5b74a4e-f186-4e12-8214-7ccc191b8a6a`, private host
  `mysql.railway.internal`, volume mounted at `/var/lib/mysql`.
- Original `Soul` service is retained offline. This deployment uses CLI upload;
  GitHub pushes do not automatically deploy the service.

Generate an allowlisted source package from the repository root:

```powershell
node deploy/app/package.mjs
docker build -t joinpal-app:deployment <printed-directory>
```

The package contains frontend source/assets and locked dependencies, backend
Python source and locked dependencies, the database schema, Dockerfile and
startup script. It excludes `.env`, `.secrets`, local databases, demo seed JSON,
tests, logs and Git history. Never upload the repository root as a substitute.

From the generated directory, using the official Railway CLI:

```powershell
railway link --project 08e8d077-20d7-4113-8d1e-5f9f3850a649 --environment production --service joinpal-public
railway up . --path-as-root --service joinpal-public --environment production --detach
```

Keep build/start overrides empty so Dockerfile controls execution. Set the web
healthcheck to `/api/health`, timeout 300 seconds, and port `8080`. Startup waits
for MySQL and runs the existing non-destructive, locked migration before
starting one Uvicorn worker as a non-root user. It never runs the development
seed. Existing accounts and activities survive redeployment. Runtime access
logging is disabled to avoid logging sensitive request URLs.

## Environment variables

Set these on the web service, never in frontend builds or committed files:

```dotenv
APP_ENV=production
DEV_TOOLS=false
COOKIE_SECURE=true
PORT=8080
FRONTEND_URL=https://joinpal-public-production.up.railway.app
ALLOWED_ORIGINS=https://joinpal-public-production.up.railway.app
DATABASE_URL=mysql+pymysql://${{MySQL.MYSQLUSER}}:${{MySQL.MYSQLPASSWORD}}@${{MySQL.MYSQLHOST}}:${{MySQL.MYSQLPORT}}/${{MySQL.MYSQLDATABASE}}?charset=utf8mb4&connect_timeout=5
MAIL_TRANSPORT=gmail
GMAIL_SENDER=joinpalsystem@gmail.com
GMAIL_CLIENT_ID=<owner-authorized client ID>
GMAIL_CLIENT_SECRET=<secret>
GMAIL_REFRESH_TOKEN=<secret>
```

Leave `GMAIL_CREDENTIALS_FILE` unset in Railway; its local path is not packaged.
Railway variable references provide the database credentials. Gmail credentials
are transferred directly to backend service variables, not source files or
deployment logs. Local `.env` and local Gmail credential files stay unchanged.

## Resource settings

The Free workspace permits three services and one 500 MB volume. Both active
services use Serverless. The MySQL template's 1 GB buffer pool exceeded the
512 MB service memory limit, so its start command is:

```text
docker-entrypoint.sh mysqld --innodb-use-native-aio=0 --disable-log-bin --performance_schema=0 --innodb-buffer-pool-size=64M --innodb-redo-log-capacity=64M --max-connections=30 --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci
```

There is no public database endpoint. This is a course-project first deployment,
not a high-availability installation: one MySQL instance, a small volume, no
configured automated backup, and the Free plan's monthly usage allowance.
Watch usage and storage before a live demonstration; sleeping services can
take longer on the first request. The mail worker polls MySQL every five seconds,
so Serverless alone does not guarantee low idle usage. Never upgrade a paid
plan or delete data as an automatic response to a quota error.

Google OAuth is External / Production for the system sender. This does not
mean Google brand/app verification has been completed. Members register with
email/password and do not authorize Gmail access.

## Verification and rollback

### Railway client IP and rate limits

The deployment image sets `CLIENT_IP_SOURCE=railway` and starts Uvicorn with
`--no-proxy-headers`. Application limits use the single, validated `X-Real-IP`
provided by Railway's HTTP edge, never a client-supplied `X-Forwarded-For` chain.
IPv6 and IPv4-mapped addresses are canonicalized. Missing, duplicate, or invalid
edge identities fail closed on rate-limited operations. Local serving defaults
to `CLIENT_IP_SOURCE=direct` and ignores forwarding headers.

This mode is only for Railway HTTP domains. Do not expose the app through a TCP
proxy or an alternate ingress that preserves user-supplied `X-Real-IP`. Verify
edge overwriting after deployment by varying both forwarding headers and checking
that 16 unknown-email requests still hit the shared 15-per-60-second IP gate.
Unknown-email requests send no email. Also verify a second real egress IP receives
an independent quota; a forged header is not a second visitor.

Reference: [Railway request headers](https://docs.railway.com/networking/public-networking/specs-and-limits).

Verified on 2026-11-02:

- Live application deployment `821cc416-560d-46eb-8333-29339c80f39b` succeeded
  with `/api/health`; MySQL deployment `2bdb7ae7-608e-4712-ade8-5e2a1ef731e2`
  is running. Initial application deployment was
  `a5f32dd8-d412-4e2e-8cd3-f31c28bab5ff`.
- Built the pinned multi-stage image locally; booted it against an isolated,
  empty MySQL container with a 512 MB memory limit. Migration, health, API state
  and all public pages passed; the smoke containers were stopped afterward.
- The public HTTPS origin returns 200 for the application, database health, API
  state and policy pages, and 404 for credential paths. The live React homepage
  was inspected in the built-in browser.
- Registered one explicitly named deployment-test account using a plus alias of
  the authorized system Gmail mailbox. Its session cookie has Secure, HttpOnly
  and SameSite=Lax. The actual verification email arrived in Gmail; its public
  link opened the React page and completed verification. Login/logout passed.
- Re-deployment preserved the account and its verified state. No local demo
  accounts or activities were imported.
- A subsequent live Computer Use acceptance run created two clearly labeled
  test activities and verified the Public Auto and Manual workflows against
  production MySQL. See [week-one acceptance](WEEK-ONE-ACCEPTANCE.md) for evidence,
  test boundaries and outstanding requirements; see [architecture](ARCHITECTURE.md).

The deployment-test account credentials are stored only in the Git-ignored
backend `.secrets` directory. Its address uses `+deploycheck`, so it does not
occupy the normal system email address for future account registration.

Check `/api/health`, `/api/state`, `/`, `/about/`, `/privacy/`, `/terms/`.
Anonymous state must have `devTools=false`, no demo accounts and no Mailpit URL.
Check that `/.env` and `/.secrets/gmail-token.json` return 404. Register a test
account only using an authorized mailbox, receive its email, and confirm its
verification link uses the public HTTPS origin. Never log passwords or tokens.

For code rollback, redeploy the previous known-good application deployment in
Railway; keep the MySQL service and volume. The old static-only image cannot
serve `/api/health`, so rolling all the way back to that image also requires
restoring its healthcheck to `/about/`. Do not restore the database schema by
executing `schema.sql` directly: its original prologue drops the database.

References: [Railway MySQL](https://docs.railway.com/databases/mysql),
[healthchecks](https://docs.railway.com/deployments/healthchecks).
