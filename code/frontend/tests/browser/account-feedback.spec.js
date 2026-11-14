import { test, expect } from "@playwright/test";

export async function accountFixture(page) {
  let identity = "one", failure = null, held = null;
  const calls = [];
  const user = () => identity ? { id: identity, nickname: identity === "one" ? "會員甲" : "會員乙", name: "真實姓名", email: "member@example.test", bio: "原本介紹", city: "臺北市", birthday: "1990-01-01", gender: "OTHER", verified: true, role: "USER" } : null;
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    let json, status = 200;
    if (path === "/api/state") json = { user: user(), users: [], events: [], registrations: [], notifications: [], invitations: [], serverTime: Date.now(), devTools: false };
    else if (path === "/api/notifications") json = { userId: identity, notifications: [] };
    else {
      calls.push({ path, body: route.request().postDataJSON() });
      json = failure || { ok: true }; status = failure ? 422 : 200;
      if (held) { const pending = held; held = null; pending.started(); await pending.wait; }
    }
    await route.fulfill({ status, json });
  });
  return {
    calls,
    fail: value => { failure = value; },
    async switchIdentity() { identity = "two"; await page.evaluate(() => window.dispatchEvent(new Event("storage"))); await expect(page.locator(".user-row strong")).toHaveText("會員乙"); },
    hold() { let release, started; const wait = new Promise(r => { release = r; }), began = new Promise(r => { started = r; }); held = { wait, started }; return { release, began }; },
  };
}

const forms = page => page.locator(".editor-form form");

test("Profile required blanks disable only their action and reject keyboard/programmatic submit", async ({ page }) => {
  const api = await accountFixture(page); await page.goto("/#/profile");
  await page.getByLabel("公開暱稱 *").fill("   ");
  await expect(page.getByRole("button", { name: "儲存公開 Profile" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "儲存真實姓名" })).toBeEnabled();
  await page.getByLabel("公開暱稱 *").press("Enter"); await forms(page).nth(0).dispatchEvent("submit");
  await page.getByLabel("真實姓名 *").fill("　 "); await forms(page).nth(1).dispatchEvent("submit");
  await expect(page.getByRole("button", { name: "儲存真實姓名" })).toBeDisabled();
  await page.getByLabel("新的 Email *").fill("new@example.test"); await forms(page).nth(2).dispatchEvent("submit");
  await expect(page.getByRole("button", { name: "寄送新信箱驗證信" })).toBeDisabled();
  await page.getByLabel("目前密碼 *").fill(" x "); await page.getByLabel("新的 Email *").fill(""); await forms(page).nth(2).dispatchEvent("submit");
  expect(api.calls).toEqual([]);
});

test("Profile optional clears and raw current password are preserved in scoped payloads", async ({ page }) => {
  const api = await accountFixture(page); await page.goto("/#/profile");
  await page.getByLabel("自我介紹").fill(""); await page.getByLabel("所在地").selectOption("");
  await page.getByRole("button", { name: "儲存公開 Profile" }).click();
  await expect.poll(() => api.calls.length).toBe(1);
  expect(api.calls[0]).toEqual({ path: "/api/profile", body: { nickname: "會員甲", bio: "", city: "" } });
  await page.getByLabel("新的 Email *").fill("new@example.test"); await page.getByLabel("目前密碼 *").fill(" x ");
  await page.getByRole("button", { name: "寄送新信箱驗證信" }).click();
  await expect(page.getByLabel("目前密碼 *")).toHaveValue("");
  expect(api.calls[1].body).toEqual({ email: "new@example.test", password: " x " });
});

for (const [index, button, field, value] of [[0, "儲存公開 Profile", "nickname", "暱稱不合法"], [1, "儲存真實姓名", "name", "姓名不合法"], [2, "寄送新信箱驗證信", "email", "Email 已被使用"]]) {
  test(`${button}: local accessible failures preserve edits and leave other forms usable`, async ({ page }) => {
    const api = await accountFixture(page); api.fail({ message: "請檢查輸入", fields: { [field]: value } }); await page.goto("/#/profile");
    await page.getByLabel("新的 Email *").fill("new@example.test"); await page.getByLabel("目前密碼 *").fill(" x ");
    const held = api.hold(); await page.getByRole("button", { name: button }).click(); await held.began;
    await expect(forms(page).nth(index === 0 ? 1 : 0).getByRole("button")).toBeEnabled(); held.release();
    const form = forms(page).nth(index), action = form.getByRole("button");
    await expect(form.getByRole("alert")).toContainText(value);
    const id = await action.getAttribute("aria-describedby"); await expect(page.locator(`#${id}`)).toContainText(value);
    for (let i = 0; i < 3; i++) if (i !== index) await expect(forms(page).nth(i).getByRole("alert")).toHaveCount(0);
    await expect(page.getByLabel("新的 Email *")).toHaveValue("new@example.test");
    if (index === 2) await expect(page.getByLabel("目前密碼 *")).toHaveValue("");
  });
}

test("Profile late failure cannot apply to another account", async ({ page }) => {
  const api = await accountFixture(page); api.fail({ message: "甲的錯誤", fields: { nickname: "甲的私密回應" } }); await page.goto("/#/profile");
  const held = api.hold(); await page.getByRole("button", { name: "儲存公開 Profile" }).click(); await held.began;
  await api.switchIdentity(); held.release();
  await expect(page.getByLabel("公開暱稱 *")).toHaveValue("會員乙");
  await expect(page.getByRole("alert")).toHaveCount(0);
});


test("pending form locks only its controls, ignores repeated submits and can resubmit after settling", async ({ page }) => {
  const api = await accountFixture(page); await page.goto("/#/profile");
  const held = api.hold(); await page.getByRole("button", { name: "儲存公開 Profile" }).click(); await held.began;
  await expect(page.getByLabel("公開暱稱 *")).toBeDisabled(); await expect(page.getByLabel("自我介紹")).toBeDisabled(); await expect(page.getByLabel("所在地")).toBeDisabled();
  await forms(page).nth(0).dispatchEvent("submit"); await forms(page).nth(0).dispatchEvent("submit"); await page.keyboard.press("Enter");
  expect(api.calls).toHaveLength(1); await expect(page.getByLabel("真實姓名 *")).toBeEnabled();
  await page.getByLabel("真實姓名 *").fill("另一張表單"); await page.getByRole("button", { name: "儲存真實姓名" }).click();
  await expect.poll(() => api.calls.length).toBe(2); held.release();
  await expect(page.getByLabel("公開暱稱 *")).toBeEnabled(); await page.getByRole("button", { name: "儲存公開 Profile" }).click();
  await expect.poll(() => api.calls.length).toBe(3);
});

test("editing optional bio keeps the unrelated nickname validation until nickname changes", async ({ page }) => {
  const api = await accountFixture(page); api.fail({ message: "請檢查輸入", fields: { nickname: "暱稱不合法" } }); await page.goto("/#/profile");
  await page.getByRole("button", { name: "儲存公開 Profile" }).click(); await expect(page.getByRole("alert")).toContainText("暱稱不合法");
  await page.getByLabel("自我介紹").fill("新介紹"); await expect(page.getByRole("alert")).toContainText("暱稱不合法");
  await expect(page.getByLabel("公開暱稱 *")).toHaveAttribute("aria-invalid", "true");
  await page.getByLabel("公開暱稱 *").fill("新暱稱"); await expect(page.getByRole("alert")).toHaveCount(0);
});
