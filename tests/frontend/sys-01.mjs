import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { createRequire } from "node:module";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const usage = `Usage: node tests/frontend/sys-01.mjs --url https://JOINPAL_HOST
       [--run --host-email ADDRESS --member-email ADDRESS --project PROJECT --region REGION --service SERVICE]

Without --run, performs deployment checks using HTTP GET.
With --run, creates two test accounts and one public test event and sends test mail.
Use two fresh, distinct addresses routed to a controlled Gmail inbox.
During the run, an operator opens the mail links and starts a new Cloud Run revision.`;

async function call(context, path, { data, status = 200 } = {}) {
  const response = await context.fetch(path, {
    method: data === undefined ? "GET" : "POST",
    data,
    headers: data === undefined ? undefined : { "X-JoinPal-Request": "1" },
    maxRedirects: 0,
    timeout: 20_000,
  });
  assert.equal(response.status(), status, `Unexpected HTTP status for ${path}`);
  return response;
}

async function snapshot(context) {
  return (await call(context, "/api/state")).json();
}

async function checkHealth(context) {
  const health = await (await call(context, "/api/health")).json();
  assert.equal(health.status, "ok", "Health check failed");
  assert.equal(health.database, "mysql", "Health check did not report MySQL");
}

async function checkDeployment(context, origin) {
  await checkHealth(context);
  const html = await (await call(context, "/")).text();
  const script = html.match(/<script\b[^>]*\bsrc=["']([^"']+)["']/i)?.[1];
  assert(script, "The React entry script is missing");
  const asset = new URL(script, origin);
  assert.equal(asset.origin, origin, "React entry script is not same-origin");
  await call(context, asset.href);
  assert.equal((await snapshot(context)).devTools, false, "Dev tools must be disabled");
  console.log("PASS: HTTPS React and API, MySQL health, dev tools disabled");
}

async function login(context, account, status = 200) {
  const response = await call(context, "/api/auth/login", {
    data: { email: account.email, password: account.password },
    status,
  });
  if (status === 200) {
    const cookie = response.headersArray().find(({ name, value }) =>
      name.toLowerCase() === "set-cookie" && value.startsWith("joinpal_session="))?.value;
    assert(cookie && /;\s*HttpOnly\b/i.test(cookie) && /;\s*Secure\b/i.test(cookie)
      && /;\s*SameSite=Lax\b/i.test(cookie), "Login session cookie attributes do not match SYS-01");
  }
}

async function register(context, account) {
  const { name, email, password } = account;
  await call(context, "/api/auth/register", {
    data: { name, nickname: name, email, password, confirmPassword: password, birthday: "1998-01-01", gender: "OTHER" },
    status: 201,
  });
}

function eventForm(title, category) {
  const now = Date.now();
  const start = now + 10 * 24 * 60 * 60_000;
  const inTaipei = (time) => new Date(time + 8 * 60 * 60_000).toISOString().slice(0, 16);
  return {
    title, description: "SYS-01 驗收使用，請勿報名或前往。", location: "線上測試，無實體集合地點",
    region: "臺北市", type: "SOCIAL", approvalMode: "MANUAL", categories: [category],
    capacity: 1, visibility: "PUBLIC", startAt: inTaipei(start), endAt: inTaipei(start + 120 * 60_000),
    regStartAt: inTaipei(now - 60 * 60_000), regEndAt: inTaipei(start - 90 * 60_000),
  };
}

async function runAcceptance({ browser, newApi, hostEmail, memberEmail, origin, ask, inspectRevision }) {
  const tag = randomBytes(3).toString("hex");
  const host = { email: hostEmail, password: randomBytes(24).toString("hex"), name: `SYS-01 ${tag} Host` };
  const member = { email: memberEmail, password: randomBytes(24).toString("hex"), name: `SYS-01 ${tag} Member` };
  const title = `【SYS-01 測試請勿報名】${tag}`;
  const hostApi = await newApi();
  const memberBrowser = await browser.newContext({ baseURL: origin });
  const memberApi = memberBrowser.request;

  console.log(`Run started at ${new Date().toISOString()} with Chromium ${browser.version()}`);
  const before = inspectRevision();
  console.log(`Cloud Run revision before test: ${before.revision} (${before.image})`);
  await register(hostApi, host);
  console.log(`Registered ${host.name}`);
  await register(memberApi, member);
  console.log(`Registered ${member.name}`);
  await ask(`In Gmail, open both verification messages for SYS-01 ${tag}. Check they point to ${origin}, verify both accounts, and immediately reopen one link in an incognito window. Type YES only if both verify and reopening is rejected`);
  await login(hostApi, host);
  await login(memberApi, member);
  const hostState = await snapshot(hostApi);
  const memberState = await snapshot(memberApi);
  assert(hostState.user?.verified && memberState.user?.verified, "A test account is not verified");
  console.log("PASS: Gmail verification and verification link reuse (operator observed), secure login cookies");

  const category = hostState.options.categories.find((entry) => entry.active !== false)?.id;
  assert(category, "No active event category is available");
  const event = await (await call(hostApi, "/api/events", {
    data: { values: eventForm(title, category), publish: true }, status: 201,
  })).json();
  console.log(`Created event ${event.id}`);
  assert((await snapshot(memberApi)).events.some((entry) => entry.id === event.id), "Member could not find the published event");
  const registration = await (await call(memberApi, `/api/events/${event.id}/registrations`, {
    data: {}, status: 201,
  })).json();
  assert.equal(registration.status, "PENDING");
  console.log(`Created pending registration ${registration.id}`);

  const page = await memberBrowser.newPage();
  await page.goto("/#/notifications", { timeout: 30_000 });
  const submitted = page.getByRole("article").filter({ hasText: title })
    .filter({ has: page.getByRole("heading", { name: "已送出報名", exact: true }) });
  const approved = page.getByRole("article").filter({ hasText: title })
    .filter({ has: page.getByRole("heading", { name: "報名已核准", exact: true }) });
  await submitted.waitFor({ state: "visible", timeout: 20_000 });
  const documentStartedAt = await page.evaluate(() => performance.timeOrigin);
  assert.equal(await approved.count(), 0, "Approval notification appeared before approval");
  const review = await (await call(hostApi, `/api/registrations/${registration.id}/review`, {
    data: { decision: "APPROVED" },
  })).json();
  assert.equal(review.status, "APPROVED");
  await approved.waitFor({ state: "visible", timeout: 30_000 });
  assert.equal(await page.evaluate(() => performance.timeOrigin), documentStartedAt, "Notification appeared after a document reload");
  const notification = (await snapshot(memberApi)).notifications.find((entry) =>
    entry.eventId === event.id && entry.title === "報名已核准");
  assert(notification?.id, "The approval notification is missing");
  console.log(`PASS: notification ${notification.id} appeared without a reload`);

  assert.equal(inspectRevision().revision, before.revision, "Cloud Run revision changed during the pre-restart checks");
  await ask("After the operator starts a new Cloud Run revision with the same image and settings and shifts traffic, type YES");
  const after = inspectRevision();
  assert.notEqual(before.revision, after.revision, "The Cloud Run revision must change");
  assert.equal(after.image, before.image, "The Cloud Run image digest changed");
  assert(before.runtimeFingerprint === after.runtimeFingerprint, "The Cloud Run revision runtime configuration changed");
  const restartedHost = await newApi();
  const restartedMember = await newApi();
  await checkHealth(restartedHost);
  await login(restartedHost, host);
  await login(restartedMember, member);
  for (const [state, accountId] of [
    [await snapshot(restartedHost), hostState.user.id],
    [await snapshot(restartedMember), memberState.user.id],
  ]) {
    assert.equal(state.user?.id, accountId, "Account identity changed after restart");
    assert(state.events.some((entry) => entry.id === event.id), "Event missing after restart");
    assert(state.registrations.some((entry) => entry.id === registration.id && entry.status === "APPROVED"),
      "Approved registration missing after restart");
  }
  assert((await snapshot(restartedMember)).notifications.some((entry) => entry.id === notification.id),
    "Approval notification missing after restart");
  console.log(`PASS: persistence after restart (${before.revision} -> ${after.revision})`);

  const resetBrowser = await browser.newContext({ baseURL: origin });
  const resetPage = await resetBrowser.newPage();
  await resetPage.goto("/#/login", { timeout: 30_000 });
  await call(restartedHost, "/api/auth/password-email", { data: { email: host.email } });
  await ask(`In Gmail, confirm the Host reset link points to ${origin} and set a new password. Immediately reopen the same link in incognito and submit a different password of 15–64 characters. Confirm the website says the link is invalid, used or expired. In the Playwright login window, sign in as ${host.email} with the password from the successful reset. Type YES only if Gmail delivery and reuse rejection were confirmed`);
  assert.equal((await snapshot(resetBrowser.request)).user?.id, hostState.user.id, "The new password login was not observed in the Playwright window");
  await login(restartedHost, host, 401);
  assert.equal(inspectRevision().revision, after.revision, "Cloud Run revision changed during the post-restart checks");
  console.log("PASS: Gmail reset and reset link reuse (operator observed), new password login and old password rejected");
  console.log(`SYS-01 PASS at ${new Date().toISOString()}`);
}

async function main() {
  const { values } = parseArgs({ options: {
    help: { type: "boolean" }, url: { type: "string" }, run: { type: "boolean" },
    "host-email": { type: "string" }, "member-email": { type: "string" },
    project: { type: "string" }, region: { type: "string" }, service: { type: "string" },
  } });
  if (values.help) {
    console.log(usage);
    return;
  }
  assert(values.url, usage);
  const target = new URL(values.url);
  assert(target.protocol === "https:" && !target.username && !target.password
    && target.pathname === "/" && !target.search && (!target.hash || target.hash === "#/"),
  "Pass the HTTPS site origin without credentials, a non-root path or a query string");
  const origin = target.origin;
  const hostEmail = values["host-email"]?.trim();
  const memberEmail = values["member-email"]?.trim();
  if (values.run) {
    assert(process.stdin.isTTY, "The write-enabled run requires an interactive terminal");
    assert([hostEmail, memberEmail].every((email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email ?? ""))
      && hostEmail.toLowerCase() !== memberEmail.toLowerCase(), "Provide two distinct controlled test addresses");
    assert([values.project, values.region, values.service].every((part) => /^[a-z][a-z0-9-]+$/.test(part ?? "")),
      "Provide the Cloud Run project ID, region and service name");
  }
  const requireFrontend = createRequire(new URL("../../code/frontend/package.json", import.meta.url));
  const { chromium, request } = requireFrontend("@playwright/test");
  const apiContexts = [];
  const newApi = async () => {
    const context = await request.newContext({ baseURL: origin, extraHTTPHeaders: { Origin: origin } });
    apiContexts.push(context);
    return context;
  };
  let browser;
  let prompt;
  try {
    await checkDeployment(await newApi(), origin);
    if (!values.run) return;
    browser = await chromium.launch({ headless: false });
    prompt = createInterface({ input: process.stdin, output: process.stdout });
    const lines = prompt[Symbol.asyncIterator]();
    const ask = async (message) => {
      console.log(`\n${message}.`);
      const { value, done } = await lines.next();
      assert(!done && value.trim() === "YES", "Operator checkpoint was not confirmed");
    };
    const inspectRevision = () => JSON.parse(execFileSync("pwsh", [
      "-NoProfile", "-File", fileURLToPath(new URL("./sys-01-revision.ps1", import.meta.url)),
      "-Project", values.project, "-Region", values.region, "-Service", values.service, "-SiteUrl", origin,
    ], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], timeout: 30_000 }));
    await runAcceptance({ browser, newApi, hostEmail, memberEmail, origin, ask, inspectRevision });
  } finally {
    prompt?.close();
    await Promise.allSettled([browser?.close(), ...apiContexts.map((context) => context.dispose())]);
  }
}

main().catch((error) => {
  console.error(`SYS-01 stopped: ${error.message.split("\n")[0]}`);
  process.exitCode = 1;
});
