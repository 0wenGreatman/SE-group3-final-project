import { test, expect } from "../playwright.js";

// 「我的報名」每一列先顯示活動狀態，再顯示自己的報名狀態。
test("my registrations show the event status before the registration status", async ({ page }) => {
  const at = Date.now(), hour = 3600000, day = 24 * hour;
  const base = { ownerId: "host", visibility: "PUBLIC", cohostIds: [], categories: [], art: "custom", region: "臺北市" };
  const events = [
    { ...base, id: "open", title: "報名中的活動", status: "SCHEDULED", publishedAt: at - day, regStartAt: at - day, regEndAt: at + day, startAt: at + 3 * day, endAt: at + 3 * day + hour },
    { ...base, id: "ended", title: "已結束的活動", status: "SCHEDULED", publishedAt: at - 9 * day, regStartAt: at - 9 * day, regEndAt: at - 5 * day, startAt: at - 2 * day, endAt: at - 2 * day + hour },
    { ...base, id: "cancelled", title: "被取消的活動", status: "CANCELLED", cancelledAt: at - hour, publishedAt: at - day, regStartAt: at - day, regEndAt: at + day, startAt: at + 3 * day, endAt: at + 3 * day + hour },
  ];
  const registrations = [
    { id: "r1", userId: "member", eventId: "open", status: "PENDING", closedAt: null, appliedAt: at - 3 * hour },
    { id: "r2", userId: "member", eventId: "ended", status: "APPROVED", closedAt: null, appliedAt: at - 8 * day },
    { id: "r3", userId: "member", eventId: "cancelled", status: "CANCELLED", closedResult: "EVENT_CANCELLED", closedAt: at - hour, appliedAt: at - 2 * hour },
  ];
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    const json = path === "/api/state"
      ? { user: { id: "member", nickname: "會員", active: true, verified: true, role: "USER" }, users: [], events, registrations,
          invitations: [], notifications: [], cancellationRequests: [], offers: [], serverTime: at, devTools: false }
      : path === "/api/notifications" ? { userId: "member", notifications: [] } : {};
    return route.fulfill({ json });
  });
  await page.goto("/#/registrations");
  const tags = (title) => page.locator(".registration-row", { hasText: title }).locator(".registration-tags .status");

  await expect(tags("報名中的活動")).toHaveText(["活動報名中", "待審核"]);
  await expect(tags("已結束的活動")).toHaveText(["活動已結束", "已核准", "未簽到"]);
  // The old separate「活動已取消」tag is now the event-status tag, so it is not shown twice.
  await expect(tags("被取消的活動")).toHaveText(["活動已取消", "已取消"]);
  await expect(page.locator(".registration-tags .event-phase")).toHaveCount(3);
  // Upcoming events first, then finished/cancelled ones by most recent event time.
  await expect(page.locator(".registration-row h2")).toHaveText(["報名中的活動", "被取消的活動", "已結束的活動"]);
});
