import { test, expect } from "../playwright.js";

// 發布或儲存失敗時，錯誤訊息顯示在按鈕旁邊（使用者剛按的位置），並列出要修正的欄位，可直接跳過去。
async function fixture(page, { saveError } = {}) {
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/events" && route.request().method() === "POST" && saveError)
      return route.fulfill({ status: saveError.status, json: saveError.body });
    const json = path === "/api/state"
      ? { user: { id: "host", nickname: "主辦", active: true, verified: true, role: "USER" }, users: [], events: [],
          registrations: [], invitations: [], notifications: [], cancellationRequests: [], offers: [],
          serverTime: Date.parse("2030-01-01T12:00:00+08:00"), devTools: false }
      : path === "/api/notifications" ? { userId: "host", notifications: [] } : {};
    return route.fulfill({ json });
  });
}

const actionsError = (page) => page.locator(".editor-actions .editor-error");

test("a failed check shows the error next to the buttons and lists the fields to fix", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/create");
  await page.getByRole("button", { name: "確認發布資訊" }).click();

  const error = actionsError(page);
  await expect(error).toContainText("請先完成必填欄位，再確認發布資訊。");
  await expect(error).toBeFocused();
  await expect(error).toBeInViewport();
  // Nothing is left at the top of the form.
  await expect(page.locator(".editor-form > .editor-error")).toHaveCount(0);

  // Each listed field jumps to its input.
  await error.getByRole("button", { name: "活動名稱" }).click();
  await expect(page.getByLabel("活動名稱 *")).toBeFocused();
  await page.getByLabel("活動名稱 *").fill("週末一起走走");
  // The fixed field leaves the list; the rest stay listed next to the buttons.
  await expect(error).toContainText("還有欄位需要修正。");
  await expect(error.getByRole("button", { name: "活動名稱" })).toHaveCount(0);
  await error.getByRole("button", { name: "活動分類" }).click();
  await expect(page.locator("#categories input").first()).toBeFocused();
  await error.getByRole("button", { name: "報名截止" }).click();
  await expect(page.getByLabel("報名截止 *")).toBeFocused();
});

test("an error from the server is shown next to the buttons too", async ({ page }) => {
  await fixture(page, { saveError: { status: 422, body: { message: "報名須在活動開始至少 90 分鐘前截止", fields: { regEndAt: "報名須在活動開始至少 90 分鐘前截止" } } } });
  await page.goto("/#/create");
  await page.getByLabel("活動名稱 *").fill("草稿");
  await page.getByRole("button", { name: "儲存草稿" }).click();

  const error = actionsError(page);
  await expect(error).toContainText("報名須在活動開始至少 90 分鐘前截止");
  await expect(error).toBeFocused();
  await error.getByRole("button", { name: "報名截止" }).click();
  await expect(page.getByLabel("報名截止 *")).toBeFocused();
});
