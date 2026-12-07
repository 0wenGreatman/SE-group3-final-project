import { test, expect } from "../playwright.js";

async function fixture(page, role = "USER") {
  let identity = "one", notes = [], snapshots = 0, polls = 0, failure = false;
  const held = new Map(), corrections = [], invites = [];
  let target = { id: "target", nickname: "待更正會員", gender: "OTHER", birthday: "1990-01-01" };
  let event = null, invitations = [];
  const user = () => ({ id: identity, nickname: identity === "one" ? "會員甲" : "會員乙", role, verified: true, active: true });
  const state = () => ({ user: user(), users: [], events: event ? [event] : [], registrations: [], notifications: structuredClone(notes.filter(n => n.userId === identity)), invitations, serverTime: Date.now(), devTools: false });
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname, method = route.request().method();
    const key = `${method} ${path}`, pending = held.get(key);
    let status = 200, json;
    if (path === "/api/state") { snapshots++; json = state(); }
    else if (path === "/api/ownership-nominations") json = { userId: identity, nominations: [] };
    else if (path === "/api/notifications") { polls++; json = failure ? { message: "暫時無法載入" } : { userId: identity, notifications: state().notifications }; status = failure ? 503 : 200; }
    else if (path.startsWith("/api/notifications/") && method === "POST") {
      const id = path.endsWith("read-all") ? null : path.split("/")[3];
      if (!pending?.fail) notes = notes.map(n => n.userId === identity && (!id || n.id === id) ? { ...n, readAt: Date.now() } : n);
      json = { ok: true };
    } else if (path === "/api/admin/members/lookup") json = target;
    else if (path === "/api/admin/members/target" && method === "PATCH") {
      const body = route.request().postDataJSON(); corrections.push(body); target = { ...target, ...(body.gender ? { gender: body.gender } : {}), ...(body.birthday ? { birthday: body.birthday } : {}) }; json = target;
    } else if (path.endsWith("/invitations/preview")) json = { id: "stable-id", nickname: "原會員" };
    else if (path === "/api/events/event/invitations") { invites.push(route.request().postDataJSON()); status = 201; json = { id: "invitation", nickname: "原會員" }; }
    else { status = 404; json = { message: `Unexpected ${key}` }; }
    if (pending) {
      held.delete(key); pending.started(); await pending.wait;
      if (pending.fail) { status = 503; json = { message: "測試操作失敗" }; }
    }
    await route.fulfill({ status, json });
    pending?.done();
  });
  return {
    corrections, invites,
    add(id, userId = identity) { notes.push({ id, userId, eventId: "event", title: `通知${id}`, body: `內容${id}`, createdAt: Date.now(), readAt: null }); },
    updateTarget(values) { target = { ...target, ...values }; },
    addInvitation() {
      this.setEvent();
      invitations = [{ id: "arrival-invite", eventId: "event", inviteeId: identity, status: "ISSUED", issuedAt: Date.now() }];
      notes.push({ id: "invitation-note", userId: identity, eventId: "event", invitationId: "arrival-invite", title: "新活動邀請", body: "請回覆邀請", createdAt: Date.now(), readAt: null });
    },
    counts: () => ({ snapshots, polls }),
    failPoll(value) { failure = value; },
    setEvent() { const now = Date.now(); event = { id: "event", title: "指定活動", ownerId: "one", createdBy: "one", publishedAt: now - 10000, startAt: now + 86400000, endAt: now + 90000000, regStartAt: now - 10000, regEndAt: now + 80000000, visibility: "INVITATION_ONLY", status: "OPEN", cohostIds: [], categories: [], capacity: null, approvalMode: "AUTO" }; },
    async switchIdentity() { identity = "two"; await page.evaluate(() => window.dispatchEvent(new Event("storage"))); await expect(page.locator(".user-row strong")).toHaveText("會員乙"); },
    hold(key, fail = false) {
      let release, started, done;
      const wait = new Promise(r => { release = r; }), began = new Promise(r => { started = r; }), finished = new Promise(r => { done = r; });
      held.set(key, { wait, started, done, fail }); return { release, began, finished };
    },
  };
}

test("notification arrival is automatic below five seconds with no full snapshot per poll", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知中心" })).toBeVisible();
  const before = api.counts().snapshots, start = Date.now();
  api.add("新到達"); api.add("外人", "other");
  await expect(page.getByRole("heading", { name: "通知新到達" })).toBeVisible({ timeout: 4900 });
  expect(Date.now() - start).toBeLessThan(5000);
  expect(api.counts().snapshots).toBe(before);
  await expect(page.getByText("通知外人")).toHaveCount(0);
  api.failPoll(true);
  await expect.poll(() => api.counts().polls, { timeout: 5000 }).toBeGreaterThan(1);
  await expect(page.getByRole("heading", { name: "通知中心" })).toBeVisible();
  api.failPoll(false); api.add("恢復");
  await expect(page.getByRole("heading", { name: "通知恢復" })).toBeVisible({ timeout: 4900 });
});

test("pending reads survive focused refresh and a failure preserves another successful read", async ({ page }) => {
  const api = await fixture(page); api.add("A"); api.add("B");
  await page.goto("/#/notifications");
  const failed = api.hold("POST /api/notifications/A/read", true);
  await page.getByRole("button", { name: "將通知A標為已讀" }).click(); await failed.began;
  await expect(page.getByRole("button", { name: "將通知A標為已讀" })).toHaveCount(0);
  await expect.poll(() => api.counts().polls, { timeout: 4000 }).toBeGreaterThan(0);
  await expect(page.getByRole("button", { name: "將通知A標為已讀" })).toHaveCount(0);
  await page.getByRole("button", { name: "將通知B標為已讀" }).click();
  await expect(page.getByRole("button", { name: "將通知B標為已讀" })).toHaveCount(0);
  failed.release(); await failed.finished;
  await expect(page.getByRole("button", { name: "將通知A標為已讀" })).toBeVisible();
  await expect(page.getByRole("button", { name: "將通知B標為已讀" })).toHaveCount(0);
});

test("late failed read cannot restore previous identity or its private notification", async ({ page }) => {
  const api = await fixture(page); api.add("私密");
  await page.goto("/#/notifications");
  api.add("A"); await page.evaluate(() => window.dispatchEvent(new Event("storage")));
  const old = api.hold("POST /api/notifications/A/read", true);
  await page.getByRole("button", { name: "將通知A標為已讀" }).click(); await old.began;
  await api.switchIdentity(); old.release(); await old.finished;
  await expect(page.locator(".user-row strong")).toHaveText("會員乙");
  await expect(page.getByText("通知私密")).toHaveCount(0);
  await expect(page.getByText("通知A", { exact: true })).toHaveCount(0);
});

test("slow full snapshot cannot replace newer focused notifications", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知中心" })).toBeVisible();
  const slow = api.hold("GET /api/state");
  await page.evaluate(() => window.dispatchEvent(new Event("storage"))); await slow.began;
  api.add("較新");
  await expect(page.getByRole("heading", { name: "通知較新" })).toBeVisible({ timeout: 4900 });
  slow.release(); await slow.finished;
  await expect(page.getByRole("heading", { name: "通知較新" })).toBeVisible();
});

test("failed focused request cannot suppress fresh data from a slow full snapshot", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知中心" })).toBeVisible();
  api.add("完整刷新");
  const slow = api.hold("GET /api/state");
  await page.evaluate(() => window.dispatchEvent(new Event("storage"))); await slow.began;
  const failed = api.hold("GET /api/notifications", true);
  await failed.began; failed.release(); await failed.finished;
  slow.release(); await slow.finished;
  await expect(page.getByRole("heading", { name: "通知完整刷新" })).toBeVisible();
});

test("late focused response cannot replace a newer successful full snapshot", async ({ page }) => {
  const api = await fixture(page); api.add("原始");
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知原始" })).toBeVisible();
  const slow = api.hold("GET /api/notifications"); await slow.began;
  api.add("完整刷新");
  await page.evaluate(() => window.dispatchEvent(new Event("storage")));
  await expect(page.getByRole("heading", { name: "通知完整刷新" })).toBeVisible();
  slow.release(); await slow.finished;
  await expect(page.getByRole("heading", { name: "通知完整刷新" })).toBeVisible();
});

test("late focused response from a changed identity cannot restore private notifications", async ({ page }) => {
  const api = await fixture(page); api.add("甲私密"); api.add("乙私密", "two");
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知甲私密" })).toBeVisible();
  const slow = api.hold("GET /api/notifications"); await slow.began;
  await api.switchIdentity();
  await expect(page.getByRole("heading", { name: "通知乙私密" })).toBeVisible();
  const before = api.counts().snapshots;
  slow.release(); await slow.finished;
  await expect(page.getByRole("heading", { name: "通知甲私密" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "通知乙私密" })).toBeVisible();
  expect(api.counts().snapshots).toBe(before);
});

test("incoming invitation hydrates acceptance actions within five seconds", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/notifications");
  await expect(page.getByRole("heading", { name: "通知中心" })).toBeVisible();
  const before = api.counts().snapshots, start = Date.now();
  api.addInvitation();
  await expect(page.getByRole("button", { name: "同意", exact: true })).toBeVisible({ timeout: 4900 });
  expect(Date.now() - start).toBeLessThan(5000);
  await expect(page.getByRole("button", { name: "拒絕", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "邀請連結" })).toHaveAttribute("href", "#/invitations/arrival-invite");
  expect(api.counts().snapshots).toBe(before + 1);
});

test("Admin correction submits only changed fields with confirmation and survives reload", async ({ page }) => {
  const api = await fixture(page, "ADMIN");
  await page.goto("/#/admin/members");
  await expect(page).toHaveTitle("會員資料更正 | JoinPal");
  await expect(page.getByRole("link", { name: "Admin功能" })).toBeVisible();
  await page.getByLabel("完整 Email 或會員 ID").fill("target");
  await page.getByRole("button", { name: "查詢會員" }).click();
  await page.getByLabel("生日", { exact: true }).fill("2020-02-29");
  await page.getByLabel("更正原因（1～500 字）").fill("原資料登錄錯誤");
  await page.getByRole("button", { name: "確認更正內容" }).click();
  await expect(page.getByRole("dialog")).toContainText("待更正會員");
  await page.getByRole("button", { name: "確認並儲存" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(api.corrections).toEqual([{ birthday: "2020-02-29", reason: "原資料登錄錯誤", confirmed: true }]);
  await page.reload(); await page.getByLabel("完整 Email 或會員 ID").fill("target"); await page.getByRole("button", { name: "查詢會員" }).click();
  await expect(page.getByLabel("生日", { exact: true })).toHaveValue("2020-02-29");
});

test("Admin save synchronizes omitted fields changed by another Admin before a subsequent correction", async ({ page }) => {
  const api = await fixture(page, "ADMIN");
  await page.goto("/#/admin/members");
  await page.getByLabel("完整 Email 或會員 ID").fill("target");
  await page.getByRole("button", { name: "查詢會員" }).click();
  await expect(page.getByLabel("性別", { exact: true })).toHaveValue("OTHER");
  api.updateTarget({ gender: "FEMALE" });
  await page.getByLabel("生日", { exact: true }).fill("2000-01-01");
  await page.getByLabel("更正原因（1～500 字）").fill("第一次更正生日");
  await page.getByRole("button", { name: "確認更正內容" }).click();
  await page.getByRole("button", { name: "確認並儲存" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByLabel("性別", { exact: true })).toHaveValue("FEMALE");
  await page.getByLabel("生日", { exact: true }).fill("2000-01-02");
  await page.getByLabel("更正原因（1～500 字）").fill("第二次更正生日");
  await page.getByRole("button", { name: "確認更正內容" }).click();
  await page.getByRole("button", { name: "確認並儲存" }).click();
  await expect.poll(() => api.corrections.length).toBe(2);
  expect(api.corrections).toEqual([
    { birthday: "2000-01-01", reason: "第一次更正生日", confirmed: true },
    { birthday: "2000-01-02", reason: "第二次更正生日", confirmed: true },
  ]);
});

test("ordinary member has no Admin navigation or correction form", async ({ page }) => {
  await fixture(page); await page.goto("/#/admin/members");
  await expect(page.getByText("沒有管理權限")).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin功能" })).toHaveCount(0);
  await expect(page.getByLabel("完整 Email 或會員 ID")).toHaveCount(0);
});

test("invitation confirmation sends the selected stable ID", async ({ page }) => {
  const api = await fixture(page); api.setEvent();
  await page.goto("/#/hosting/event");
  await page.getByLabel("受邀者 Email 或會員 ID").fill("old@example.com");
  await page.getByRole("button", { name: "查詢會員" }).click();
  await expect(page.getByText("原會員", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "確認邀請", exact: true }).click();
  await expect.poll(() => api.invites).toEqual([{ userId: "stable-id" }]);
});
