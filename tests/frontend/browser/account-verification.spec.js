import { test, expect } from "../playwright.js";

async function fixture(page) {
  let identity = "one";
  const calls = [], used = new Set(), held = new Map();
  await page.context().route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    let json = { ok: true }, status = 200;
    if (path === "/api/state") json = { user: identity ? { id: identity, nickname: "會員甲", verified: true, role: "USER", email: "member@example.test" } : null, users: [], events: [], registrations: [], notifications: [], invitations: [], serverTime: Date.now(), devTools: false };
    else if (path === "/api/notifications") json = { userId: identity, notifications: [] };
    else if (path === "/api/auth/logout") { identity = null; }
    else if (path === "/api/auth/verify") {
      const { token } = route.request().postDataJSON(); calls.push(token);
      const pending = held.get(token); if (pending) { held.delete(token); pending.started(); await pending.wait; }
      if (token === "bad" || used.has(token)) { status = 400; json = { message: "連結無效、已使用或已過期，請重新申請" }; }
      else { used.add(token); json = { ok: true, purpose: "REGISTRATION", sessionMatch: "none" }; }
    } else if (path !== "/api/auth/verification-email") { status = 404; json = { message: `Unexpected ${path}` }; }
    await route.fulfill({ status, json });
  });
  return { calls,
    hold(token) { let started, release; const began = new Promise(r => { started = r; }), wait = new Promise(r => { release = r; }); held.set(token, { started, wait }); return { began, release }; },
    async login() { identity = "one"; await page.evaluate(() => window.dispatchEvent(new Event("storage"))); await expect(page.locator(".user-row strong")).toHaveText("會員甲"); },
  };
}

const navigate = (page, route) => page.evaluate(route => { location.hash = route; }, route);

test("token link automatically verifies once under StrictMode and completion survives logout refresh", async ({ page }) => {
  const api = await fixture(page), held = api.hold("valid"); await page.goto("/#/verify/valid"); await held.began;
  await expect(page.getByRole("heading", { name: "正在驗證電子信箱" })).toBeVisible();
  await expect(page.getByRole("button", { name: "確認驗證 Email" })).toHaveCount(0);
  held.release();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  await expect(page.getByRole("button", { name: "前往登入" })).toBeVisible();
  await expect(page.locator(".user-row")).toHaveCount(0);
  expect(api.calls).toEqual(["valid"]);
});

test("invalid token signs out and shows actionable failure without false success", async ({ page }) => {
  const api = await fixture(page); await page.goto("/#/verify/bad");
  await expect(page.getByRole("heading", { name: "信箱驗證未完成" })).toBeVisible();
  await expect(page.getByRole("link", { name: "重新申請驗證信" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toHaveCount(0);
  await expect(page.locator(".user-row")).toHaveCount(0); expect(api.calls).toEqual(["bad"]);
});

test("new token runs while old token pending and obsolete failure is ignored", async ({ page }) => {
  const api = await fixture(page), old = api.hold("bad"); await page.goto("/#/verify/bad"); await old.began;
  await navigate(page, "/verify/new"); await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  const response = page.waitForResponse(r => r.url().endsWith("/api/auth/verify")); old.release(); await (await response).finished();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible(); await expect(page.getByRole("alert")).toHaveCount(0);
  expect(api.calls).toEqual(["bad", "new"]);
});

test("overlapping same-token mounts share pending operation but revisit after login is not cached success", async ({ page }) => {
  const api = await fixture(page), held = api.hold("valid"); await page.goto("/#/verify/valid"); await held.began;
  await navigate(page, "/verify"); await expect(page.getByRole("heading", { name: "請查收驗證信" })).toBeVisible();
  await navigate(page, "/verify/valid"); await expect(page.getByRole("heading", { name: "正在驗證電子信箱" })).toBeVisible();
  expect(api.calls).toEqual(["valid"]); held.release(); await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  await navigate(page, "/login"); await api.login(); await navigate(page, "/verify/valid");
  await expect(page.getByRole("heading", { name: "信箱驗證未完成" })).toBeVisible();
  await expect(page.locator(".user-row")).toHaveCount(0); expect(api.calls).toEqual(["valid", "valid"]);
});

test("no-token entry keeps check-mail and resend without consumption or false completion", async ({ page }) => {
  const api = await fixture(page); await page.goto("/#/verify");
  await expect(page.getByRole("heading", { name: "請查收驗證信" })).toBeVisible();
  await page.getByRole("button", { name: "重新寄送驗證信" }).click();
  await expect(page.getByText("若此 Email 符合寄送條件，將收到信件。請稍候並檢查收件匣。")).toBeVisible();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toHaveCount(0); expect(api.calls).toEqual([]);
});


test("automatic verification refreshes signed-out identity in another shared browser tab", async ({ page }) => {
  const api = await fixture(page), other = await page.context().newPage();
  await page.goto("/#/"); await other.goto("http://127.0.0.1:5184/#/");
  await expect(other.locator(".user-row strong")).toHaveText("會員甲");
  await navigate(page, "/verify/valid");
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  await expect(other.locator(".user-row")).toHaveCount(0);
  await expect(other.locator(".guest-actions")).toBeVisible();
  expect(api.calls).toEqual(["valid"]); await other.close();
});


test("new login during delayed consume survives verification response", async ({ page }) => {
  const api = await fixture(page), held = api.hold("valid"); await page.goto("/#/verify/valid"); await held.began;
  await api.login(); held.release();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  await expect(page.locator(".user-row strong")).toHaveText("會員甲");
  expect(api.calls).toEqual(["valid"]);
});

test("logout failure prevents any token consumption", async ({ page }) => {
  const api = await fixture(page);
  await page.route("**/api/auth/logout", route => route.fulfill({ status: 503, json: { message: "登出暫時無法完成" } }));
  await page.goto("/#/verify/valid");
  await expect(page.getByRole("alert")).toContainText("登出暫時無法完成");
  expect(api.calls).toEqual([]);
});


test("successful verification remains truthful when subsequent session refresh fails", async ({ page }) => {
  const api = await fixture(page), held = api.hold("valid"); await page.goto("/#/verify/valid"); await held.began;
  await page.route("**/api/state", route => route.fulfill({ status: 503, json: { message: "快照暫時無法讀取" } }));
  held.release();
  await expect(page.getByRole("heading", { name: "信箱驗證完成" })).toBeVisible();
  await expect(page.getByText("登入狀態暫時無法更新，請重新整理頁面後登入。")).toBeVisible();
  await expect(page.getByRole("button", { name: "前往登入" })).toBeVisible();
  await expect(page.getByRole("link", { name: "重新申請驗證信" })).toHaveCount(0);
  expect(api.calls).toEqual(["valid"]);
});
