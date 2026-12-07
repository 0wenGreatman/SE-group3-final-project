import { test, expect } from "../playwright.js";

// 報名截止依活動開始自動填入（開始前 90 分鐘），仍可手動改得更早；開啟草稿時保留已儲存的截止時間。
const at = Date.parse("2030-01-01T12:00:00+08:00");
const taipei = (value) => Date.parse(`${value}:00+08:00`);
const draft = {
  id: "draft", ownerId: "host", createdBy: "host", cohostIds: [], categories: ["CAT-006"], art: "custom", title: "草稿活動",
  description: "草稿介紹", region: "臺北市", location: "集合處", type: "SOCIAL", approvalMode: "AUTO", visibility: "PUBLIC",
  capacity: 10, publishedAt: null, status: "DRAFT", version: 1,
  startAt: taipei("2030-01-20T14:00"), endAt: taipei("2030-01-20T16:00"),
  regStartAt: taipei("2030-01-05T09:00"), regEndAt: taipei("2030-01-18T20:00"),
};

async function fixture(page) {
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    const json = path === "/api/state"
      ? { user: { id: "host", nickname: "主辦", active: true, verified: true, role: "USER" }, users: [], events: [draft],
          registrations: [], invitations: [], notifications: [], cancellationRequests: [], offers: [], serverTime: at, devTools: false }
      : path === "/api/notifications" ? { userId: "host", notifications: [] } : {};
    return route.fulfill({ json });
  });
}

test("choosing the start fills the deadline 90 minutes earlier, and changing it again recalculates", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/create");
  const start = page.getByLabel("活動開始 *");
  const deadline = page.getByLabel("報名截止 *");

  await start.fill("2030-01-20T14:00");
  await expect(deadline).toHaveValue("2030-01-20T12:30");
  // An earlier deadline can still be set by hand.
  await deadline.fill("2030-01-19T20:00");
  await expect(deadline).toHaveValue("2030-01-19T20:00");
  // A new start always recalculates, replacing the manual choice, across midnight too.
  await start.fill("2030-01-21T01:00");
  await expect(deadline).toHaveValue("2030-01-20T23:30");
  // After the recalculation it can be adjusted by hand again.
  await deadline.fill("2030-01-20T18:00");
  await expect(deadline).toHaveValue("2030-01-20T18:00");
});

test("an opened draft keeps its saved deadline until the start is changed", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/edit/draft");
  const deadline = page.getByLabel("報名截止 *");
  await expect(page.getByLabel("活動開始 *")).toHaveValue("2030-01-20T14:00");
  await expect(deadline).toHaveValue("2030-01-18T20:00");
  // Editing other fields does not touch it.
  await page.getByLabel("活動結束 *").fill("2030-01-20T17:00");
  await page.getByLabel("報名開始 *").fill("2030-01-06T09:00");
  await expect(deadline).toHaveValue("2030-01-18T20:00");
  await page.getByLabel("活動開始 *").fill("2030-01-22T10:00");
  await expect(deadline).toHaveValue("2030-01-22T08:30");
});
