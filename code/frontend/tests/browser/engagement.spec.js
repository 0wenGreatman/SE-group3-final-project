import { test, expect } from "@playwright/test";

async function fixture(page) {
  const day = 86400000;
  const now = Date.now();
  const event = { id: "sea", ownerId: "owner", createdBy: "owner", cohostIds: ["cohost"], canFavorite: true,
    title: "週末河岸散步", region: "臺北市", location: "河濱入口", art: "sea", capacity: 8, categories: [],
    visibility: "PUBLIC", status: "OPEN", type: "SOCIAL", approvalMode: "AUTO", publishedAt: now - day,
    startAt: now + 4 * day, endAt: now + 5 * day, regStartAt: now - day, regEndAt: now + 3 * day };
  const data = { event, notes: [], member: "cohost", savedBy: new Set(), sends: [], visible: true };
  const records = [];
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const method = route.request().method();
    let json = {};
    if (path === "/api/state") {
      const user = { id: data.member, nickname: data.member, active: true, verified: true, role: "USER" };
      json = { user, users: [user], events: data.visible ? [{ ...event, isFavorite: data.savedBy.has(data.member) }] : [],
        registrations: [], invitations: [], cancellationRequests: [], offers: [], notifications: data.notes, serverTime: Date.now() };
    } else if (path.endsWith("/favorite")) {
      if (method === "PUT") data.savedBy.add(data.member);
      else if (method === "DELETE") data.savedBy.delete(data.member);
      json = { isFavorite: data.savedBy.has(data.member) };
    } else if (path.endsWith("/announcements/preview")) {
      const input = route.request().postDataJSON();
      if (input.title.length > 100) return route.fulfill({ status: 422,
        json: { message: "請檢查公告內容", fields: { title: "標題最多 100 字" } } });
      json = { ...input, recipientCount: 3, confirmationId: "0b7ecbf6-0b81-4444-9886-ce3e0ebccc92" };
    } else if (path.endsWith("/announcements")) {
      if (method === "POST") {
        const body = route.request().postDataJSON();
        data.sends.push(body);
        if (data.event.status === "CANCELLED") return route.fulfill({ status: 409, json: { message: "目前活動狀態無法發送公告" } });
        if (data.denySend) return route.fulfill({ status: 404, json: { message: "找不到活動" } });
        if (data.loseResponse) {
          data.loseResponse = false;
          return route.abort();
        }
        records.push({ ...body, id: "posted", sender: "共辦", delivered: 2, read: 1, publishedAt: now });
        json = { recipientCount: 2 };
      } else json = { records };
    } else if (path === "/api/notifications") json = { userId: data.member, notifications: data.notes };
    await route.fulfill({ json });
  });
  return data;
}

test("favorite from card and detail, reload, account switch and access loss", async ({ page }) => {
  const data = await fixture(page);
  await page.goto("/");
  const card = page.getByRole("article").filter({ hasText: "週末河岸散步" });
  await card.getByRole("button", { name: "收藏活動「週末河岸散步」" }).click();
  await expect(card.getByRole("button", { name: "取消收藏「週末河岸散步」" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("link", { name: "我的收藏" }).click();
  await page.reload();
  await card.getByRole("link", { name: "週末河岸散步" }).click();
  await page.getByRole("button", { name: "取消收藏", exact: true }).click();
  await page.getByRole("button", { name: "收藏活動", exact: true }).click();
  await page.getByRole("link", { name: "我的收藏" }).click();
  await expect(card).toBeVisible();
  data.member = "other";
  await page.evaluate(() => window.dispatchEvent(new Event("storage")));
  await expect(page.getByRole("heading", { name: "目前沒有收藏的活動" })).toBeVisible();
  data.member = "cohost";
  data.visible = false;
  await page.reload();
  await expect(card).toHaveCount(0);
});

test("cohost previews fixed audience, sends once and reads delivery record", async ({ page }) => {
  const data = await fixture(page);
  await page.goto("/#/hosting/sea");
  await page.getByRole("button", { name: "撰寫公告" }).click();
  await page.getByLabel("公告標題").fill("a".repeat(101));
  await page.getByLabel("公告內容").fill("測試");
  await page.getByRole("button", { name: "預覽公告" }).click();
  await expect(page.getByLabel("公告標題")).toBeFocused();
  await expect(page.getByRole("alert")).toContainText("請檢查公告內容");
  await page.getByLabel("公告標題").fill("集合提醒");
  await page.getByLabel("公告內容").fill("請帶水。\n河濱入口集合。");
  await page.getByRole("button", { name: "預覽公告" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("目前符合資格 3 人");
  expect(data.sends).toHaveLength(0);
  data.loseResponse = true;
  await dialog.getByRole("button", { name: "確認發送" }).click();
  await expect(dialog.getByRole("alert")).toBeVisible();
  await dialog.getByRole("button", { name: "確認發送" }).dblclick();
  await expect(dialog).toHaveCount(0);
  expect(data.sends).toHaveLength(2);
  expect(data.sends[0]).toEqual(data.sends[1]);
  expect(data.sends[0]).toEqual({ confirmationId: "0b7ecbf6-0b81-4444-9886-ce3e0ebccc92", title: "集合提醒", body: "請帶水。\n河濱入口集合。", confirmed: true });
  await page.getByText("已送達 2 人，已讀 1 人", { exact: false }).click();
  await expect(page.locator("details[open]")).toContainText("河濱入口集合");
  await page.getByRole("button", { name: "撰寫公告" }).click();
  await page.getByLabel("公告標題").fill("即將失效");
  await page.getByLabel("公告內容").fill("內容");
  await page.getByRole("button", { name: "預覽公告" }).click();
  await expect(dialog).toContainText("目前符合資格");
  data.member = "other";
  data.denySend = true;
  await dialog.getByRole("button", { name: "確認發送" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator("details")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "無法管理這場活動" })).toBeVisible();
  await expect(page.getByRole("button", { name: "撰寫公告" })).toHaveCount(0);
});

test("mobile announcement notification keeps source and multiline text within viewport", async ({ page }) => {
  const data = await fixture(page);
  const title = "W".repeat(100);
  const body = "第一行\n第二行";
  data.notes.push({ id: "n", announcementId: "a", title, body, eventId: "sea", userId: data.member, createdAt: Date.now() });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/notifications");
  const article = page.getByRole("article");
  await expect(article.getByRole("heading")).toHaveText(title);
  await expect(article.locator("small")).toContainText("活動公告");
  expect(await article.locator("p").textContent()).toBe(body);
  expect(await article.locator("p").evaluate(e => getComputedStyle(e).whiteSpace)).toBe("pre-wrap");
  expect(await article.evaluate(e => e.scrollWidth <= e.clientWidth && e.getBoundingClientRect().right <= innerWidth)).toBe(true);
});

for (const status of ["DRAFT", "CANCELLED", "TAKEN_DOWN", "ENDED"]) {
  test(`announcement controls follow ${status} lifecycle and retain host history`, async ({ page }) => {
    const data = await fixture(page);
    data.event.status = status;
    if (status === "CANCELLED") Object.assign(data.event, { cancelledAt: Date.now(), cancelReason: "天候不佳" });
    if (status === "ENDED") {
      data.event.startAt = Date.now() - 2 * 86400000;
      data.event.endAt = Date.now() - 86400000;
    }
    await page.goto("/#/hosting/sea");
    await expect(page.getByRole("button", { name: "查看發送紀錄" })).toBeVisible();
    await expect(page.getByRole("button", { name: "撰寫公告" })).toHaveCount(status === "ENDED" ? 1 : 0);
  });
}

test("server state closes an open preview after cancellation", async ({ page }) => {
  const data = await fixture(page);
  await page.goto("/#/hosting/sea");
  await page.getByRole("button", { name: "撰寫公告" }).click();
  await page.getByLabel("公告標題").fill("出發前提醒");
  await page.getByLabel("公告內容").fill("請準時集合");
  await page.getByRole("button", { name: "預覽公告" }).click();
  await expect(page.getByRole("dialog")).toContainText("目前符合資格");
  Object.assign(data.event, { status: "CANCELLED", cancelledAt: Date.now(), cancelReason: "天候不佳" });
  data.event.canAnnounce = false;
  await page.getByRole("button", { name: "確認發送" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "撰寫公告" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "查看發送紀錄" })).toBeVisible();
});
