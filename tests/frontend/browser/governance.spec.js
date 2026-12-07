import { test, expect } from "../playwright.js";

async function setup(page, role = "ADMIN", failRefresh = false) {
  const calls = [];
  let status = "ACTIVE", pending = [{ id: "e1", title: "待下架活動", status: "OPEN" }];
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    let json, code = 200;
    if (path === "/api/state") json = { user: { id: "admin", nickname: "管理員", verified: true, active: true, role }, users: [], events: [], registrations: [], notifications: [], invitations: [], serverTime: Date.now() };
    else if (path === "/api/notifications") json = { userId: "admin", notifications: [] };
    else if (path === "/api/admin/members/lookup") json = { id: "member", nickname: "目標會員", gender: "OTHER", birthday: "1990-01-01" };
    else if (path.endsWith("/governance")) {
      if (failRefresh && pending.length === 0) { failRefresh = false; code = 503; json = { message: "refresh failed" }; }
      else json = { id: "member", status, requiredEvents: pending };
    }
    else if (path === "/api/admin/events/lookup") json = { id: "e1", title: "待下架活動", status: "OPEN", published: true };
    else if (route.request().method() === "POST") {
      calls.push({ path, ...route.request().postDataJSON() });
      if (path.endsWith("/prepare-suspension")) pending = [];
      if (path.endsWith("/suspend")) status = "SUSPENDED";
      if (path.endsWith("/restore")) status = "ACTIVE";
      json = { id: "member", status };
    } else { code = 404; json = { message: "Unexpected route" }; }
    await route.fulfill({ status: code, json });
  });
  await page.goto("/#/admin/members");
  return calls;
}

test("Admin prepares all owner events, confirms suspension and restores without undo", async ({ page }) => {
  const calls = await setup(page);
  await page.getByLabel("治理會員完整 Email 或 ID").fill("member");
  await page.getByRole("button", { name: "查詢管理目標" }).click();
  await expect(page.getByText("待下架活動（e1 / OPEN）")).toBeVisible();
  await page.getByLabel("管理原因（1～1,000 字）").fill("查證後處置");
  await expect(page.getByRole("button", { name: "停權會員", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "停權前：下架全部未結束活動" }).click();
  expect(calls).toHaveLength(0);
  await expect(page.getByRole("dialog")).toContainText("目標會員");
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByLabel("管理原因（1～1,000 字）").fill("完成前置處置");
  await page.getByRole("button", { name: "停權會員", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("有效報名與候補");
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("button", { name: "恢復帳號", exact: true })).toBeVisible();
  await page.getByLabel("管理原因（1～1,000 字）").fill("已完成審查");
  await page.getByRole("button", { name: "恢復帳號", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("解停後須另行處理活動復開");
  await expect(page.getByRole("dialog")).toContainText("原報名維持處置後的狀態");
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls.map(c => c.path.split("/").at(-1))).toEqual(["prepare-suspension", "suspend", "restore"]);
  expect(calls.every(c => c.confirmed && c.reason && !c.reasonCode)).toBeTruthy();
});

test("Admin event takedown enforces Unicode reason and requires explicit confirmation", async ({ page }) => {
  const calls = await setup(page);
  await page.getByLabel("管理目標", { exact: true }).selectOption("event");
  await page.getByLabel("活動 ID", { exact: true }).fill("e1");
  await page.getByRole("button", { name: "查詢管理目標" }).click();
  await page.getByLabel("管理原因（1～1,000 字）").fill("😀".repeat(1001));
  await expect(page.getByRole("button", { name: "下架活動", exact: true })).toBeDisabled();
  await page.getByLabel("管理原因（1～1,000 字）").fill("😀".repeat(1000));
  await page.getByRole("button", { name: "下架活動", exact: true }).click();
  expect(calls).toHaveLength(0);
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls).toHaveLength(1);
  expect([...calls[0].reason]).toHaveLength(1000);
  await expect(page.getByRole("button", { name: "下架活動", exact: true })).toBeDisabled();
});

test("ordinary member cannot see governance controls", async ({ page }) => {
  await setup(page, "USER");
  await expect(page.getByText("沒有管理權限")).toBeVisible();
  await expect(page.getByRole("button", { name: "查詢管理目標" })).toHaveCount(0);
});


test("committed preparation closes confirmation even if refresh fails and reload recovers", async ({ page }) => {
  const calls = await setup(page, "ADMIN", true);
  await page.getByLabel("治理會員完整 Email 或 ID").fill("member");
  await page.getByRole("button", { name: "查詢管理目標" }).click();
  await page.getByLabel("管理原因（1～1,000 字）").fill("處置原因");
  await page.getByRole("button", { name: "停權前：下架全部未結束活動" }).click();
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByText("處置已完成，但狀態更新失敗，請重新載入管理狀態。")).toBeVisible();
  await expect(page.getByRole("button", { name: "停權前：下架全部未結束活動" })).toBeDisabled();
  expect(calls).toHaveLength(1);
  await page.getByRole("button", { name: "重新載入管理狀態" }).click();
  await expect(page.getByRole("button", { name: "停權前：下架全部未結束活動" })).toHaveCount(0);
  await page.getByLabel("管理原因（1～1,000 字）").fill("下一步");
  await expect(page.getByRole("button", { name: "停權會員", exact: true })).toBeEnabled();
  expect(calls).toHaveLength(1);
});

test("restored member sees suspension closure explanation and time in registration history", async ({ page }) => {
  await setup(page, "USER");
  const at = Date.now(), ended = at - 86400000;
  await page.route("**/api/state", route => route.fulfill({ json: {
    user: { id: "member", nickname: "會員", active: true, verified: true, role: "USER" }, users: [],
    events: [{ id: "e1", title: "歷史活動", ownerId: "host", publishedAt: ended, startAt: at+86400000, endAt: at+90000000, visibility: "PUBLIC", status: "OPEN", cohostIds: [], categories: [], art: "custom" }],
    registrations: [{ id: "r1", userId: "member", eventId: "e1", status: "CANCELLED", closedResult: "ACCOUNT_SUSPENDED", closedAt: ended, appliedAt: ended }],
    invitations: [], notifications: [], cancellationRequests: [], offers: [], serverTime: at,
  } }));
  await page.goto("/#/registrations");
  await page.reload();
  await expect(page.getByText(/因帳號停權，報名已於 .* 取消；解停不會恢復此報名/)).toBeVisible();
});
