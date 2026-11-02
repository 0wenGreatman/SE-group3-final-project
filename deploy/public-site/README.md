# JoinPal public information site

This document describes the initial static-only deployment. The same service
now hosts the full application; use [the application deployment
guide](../app/README.md) for current deployment steps and environment settings.

This first Railway service serves only the public introduction and policy pages. It does not expose the React app, API, database, registration, development accounts or mail queue. The same HTML is copied into the regular Vite build for later full-app hosting.

## Live deployment (2026-11-02)

- URL: https://joinpal-public-production.up.railway.app/
- Project: `JoinPal` (`08e8d077-20d7-4113-8d1e-5f9f3850a649`), renamed from Soul with owner approval. The original Soul service is retained and remains offline.
- Service: `joinpal-public` (`06597b0a-3ee0-4256-8a31-9f1de05eeb37`), environment `production`.
- Plan: Free; Serverless enabled. The existing project was reused because creating a second project exceeded the Free plan limit.
- Domain targets port `8080`; healthcheck `/about/`. Deployment `1c405930-a246-4def-bfa2-9ce508e991f9` succeeded.
- Uploaded the seven-file allowlisted package through the official CLI. GitHub is not connected to this service, and no Git push was performed.
- Verified HTTPS responses: `/about/`, `/privacy/`, `/terms/`, `/info.css` return 200; `/.env` and `/api/state` return 404. Confirmed the live homepage in the built-in browser.

For updates, generate a new package, link it to this project/environment, then run `railway up . --path-as-root --service joinpal-public --environment production --detach` from that package directory. Full-app hosting and Gmail authorization remain separate, unfinished steps.

## Build and inspect locally

From the repository root:

```powershell
node code/frontend/scripts/package-public-site.mjs
```

The command prints a newly created `output/joinpal-public-<random>` directory. It contains exactly seven allowlisted files: three HTML pages, CSS, favicon, Dockerfile and Nginx configuration. Run the following with that printed path:

```powershell
docker build -t joinpal-public:local <printed-directory>
docker run --rm --name joinpal-public-preview -p 127.0.0.1:8085:8080 joinpal-public:local
```

Visit `http://127.0.0.1:8085/`; it redirects to `/about/`. `/privacy/` and `/terms/` must return readable HTML without JavaScript. Unknown URLs must return 404. Stop the preview with `docker stop joinpal-public-preview`.

## Railway deployment

1. Have the project owner review the actual policy text and contact mailbox before publishing. Confirm the Railway account/plan and any cost before selecting a paid plan.
2. Create an empty service named `joinpal-public` in the intended Railway project. Do not attach the full repository or import a database.
3. Use the official Railway CLI from the generated package directory; link that directory to the intended project/service and run `railway up`. This uploads the reviewed static package without a GitHub push. Never upload from the repository root or use an ignore-bypass option.
4. Use Dockerfile auto-detection. Leave build/start overrides empty. The Nginx image renders the configuration using Railway's `PORT`; its local default is 8080. Configure healthcheck path `/about/` in the dashboard.
5. Generate an HTTPS public domain targeting the service's listening port. Verify all three routes and links over that public URL before entering it into Google Cloud.
6. Use `https://<assigned-host>/about/`, `/privacy/` and `/terms/` for the respective OAuth branding URLs. These are placeholders for deployment instructions, not values to paste before a real domain exists.

A reachable Railway domain alone does not guarantee Google's domain ownership or brand verification. Check Google's actual response and any ownership requirements separately; do not register the provider's parent domain as if it were owned by this project. Never claim OAuth Production or Gmail delivery is complete until verified.

Current Railway documentation deprecates `railway.json` and `railway.toml` for new services, so this package uses Dockerfile plus dashboard settings.

## After Gmail integration

The full application will need a separate backend build, MySQL, a safe pre-deploy migration, production cookie/origin settings, and Gmail API credentials. This package cannot receive OAuth callbacks or serve app routes. The public pages explicitly say the app is not launched and Gmail is being configured; update those statements when the full service actually becomes available. Keep policies and the homepage on the same final public origin.

## References

- [Railway Dockerfiles](https://docs.railway.com/builds/dockerfiles)
- [Railway CLI up](https://docs.railway.com/cli/up)
- [Railway healthchecks](https://docs.railway.com/deployments/healthchecks)
- [Railway config-as-code deprecation](https://docs.railway.com/config-as-code)
- [Google OAuth branding requirements](https://support.google.com/cloud/answer/15549049?hl=en)
- [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy)
