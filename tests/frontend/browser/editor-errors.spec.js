import { test, expect } from "../playwright.js";

// 發布或儲存失敗時，錯誤訊息顯示在按鈕旁邊（使用者剛按的位置），並列出要修正的欄位，可直接跳過去。
async function fixture(page, { saveError, onSave, events = [] } = {}) {
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.startsWith("/api/events") && ["POST", "PUT"].includes(route.request().method())) {
      if (onSave) return onSave(route);
      if (saveError) return route.fulfill({ status: saveError.status, json: saveError.body });
    }
    const json = path === "/api/state"
      ? { user: { id: "host", nickname: "主辦", active: true, verified: true, role: "USER" }, users: [], events,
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

const leavePrompt = (page) => page.getByRole("dialog", { name: "活動內容尚未儲存" });
const exploreLink = (page) => page.getByRole("navigation", { name: "主要導覽" }).getByRole("link", { name: "探索活動" });
const title = (page) => page.getByLabel("活動名稱 *");

test("an unchanged or reverted form leaves directly; continue and discard make no save request", async ({ page }) => {
  let saves = 0;
  await fixture(page, { onSave: (route) => { saves++; return route.fulfill({ json: { id: "saved" } }); } });
  await page.goto("/#/create");
  await title(page).fill("暫時輸入");
  await title(page).fill("");
  const visibility = page.getByLabel("存取模式 *");
  await visibility.selectOption("PRIVATE_ROOM");
  await page.getByLabel("六位房間碼 *").fill("123456");
  await visibility.selectOption("PUBLIC");
  await exploreLink(page).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(leavePrompt(page)).toHaveCount(0);

  await page.getByRole("link", { name: "發起一場活動" }).click();
  await title(page).fill("還沒存的活動");
  await exploreLink(page).click();
  await expect(page).toHaveURL(/#\/create$/);
  await leavePrompt(page).getByRole("button", { name: "繼續編輯" }).click();
  await expect(title(page)).toHaveValue("還沒存的活動");
  await exploreLink(page).click();
  await leavePrompt(page).getByRole("button", { name: "放棄並離開" }).click();
  await expect(page).toHaveURL(/#\/$/);
  await page.getByRole("link", { name: "發起一場活動" }).click();
  await expect(title(page)).toHaveValue("");
  expect(saves).toBe(0);
});

test("closing the tab triggers the browser's warning and canceling preserves the form", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/create");
  await title(page).click();
  await title(page).fill("取消關閉後保留");
  const warning = page.waitForEvent("dialog");
  await page.close({ runBeforeUnload: true });
  const dialog = await warning;
  expect(dialog.type()).toBe("beforeunload");
  await dialog.dismiss();
  await expect(title(page)).toHaveValue("取消關閉後保留");
});

test("save and leave waits for the draft response and goes to the selected destination", async ({ page }) => {
  const response = Promise.withResolvers();
  await fixture(page, { onSave: async (route) => {
    await response.promise;
    await route.fulfill({ json: { id: "saved", version: 1 } });
  } });
  await page.goto("/#/create");
  await title(page).fill("未發布的活動");
  await exploreLink(page).click();
  const request = page.waitForRequest((req) => req.method() === "POST" && req.url().endsWith("/api/events"));
  await leavePrompt(page).getByRole("button", { name: "儲存草稿並離開" }).click();
  expect((await request).postDataJSON()).toMatchObject({ publish: false, values: { title: "未發布的活動" } });
  await expect(page).toHaveURL(/#\/create$/);
  await expect(leavePrompt(page).getByRole("button", { name: "放棄並離開" })).toBeDisabled();
  response.resolve();
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.getByRole("status")).toContainText("草稿已儲存");
});

test("a failed save keeps the input and shows the server's reason", async ({ page }) => {
  await fixture(page, { saveError: { status: 422, body: { message: "請填寫活動名稱", fields: { title: "必填" } } } });
  await page.goto("/#/create");
  await page.getByLabel("活動介紹 *").fill("這段還沒有儲存");
  await exploreLink(page).click();
  await leavePrompt(page).getByRole("button", { name: "儲存草稿並離開" }).click();
  await expect(page).toHaveURL(/#\/create$/);
  await expect(leavePrompt(page)).toHaveCount(0);
  await expect(page.getByLabel("活動介紹 *")).toHaveValue("這段還沒有儲存");
  await expect(actionsError(page)).toContainText("請填寫活動名稱");
  await expect(actionsError(page)).toBeFocused();
});

test("continuing after browser Back restores the edit entry so Back works again", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/");
  await page.getByRole("link", { name: "發起一場活動" }).click();
  await title(page).fill("保留在原本的歷史項目");
  await page.goBack();
  await leavePrompt(page).getByRole("button", { name: "繼續編輯" }).click();
  await expect(page).toHaveURL(/#\/create$/);
  await expect(title(page)).toHaveValue("保留在原本的歷史項目");
  await page.goBack();
  await expect(leavePrompt(page)).toBeVisible();
  await page.goForward();
  await expect(leavePrompt(page)).toHaveCount(0);
  await expect(title(page)).toHaveValue("保留在原本的歷史項目");
  await page.goBack();
  await leavePrompt(page).getByRole("button", { name: "放棄並離開" }).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(title(page)).toHaveCount(0);
});

test("saving and leaving a published event uses its existing version and update behavior", async ({ page }) => {
  const event = {
    id: "live", ownerId: "host", cohostIds: [], createdBy: "host",
    title: "已發布的活動", categories: [], type: "SOCIAL", visibility: "PUBLIC",
    publishedAt: Date.parse("2029-12-31T12:00:00+08:00"), status: "SCHEDULED",
    startAt: Date.parse("2030-01-20T14:00:00+08:00"), version: 3,
  };
  await fixture(page, { events: [event], onSave: (route) => route.fulfill({ json: { id: event.id, version: 4 } }) });
  await page.goto("/#/edit/live");
  await title(page).fill("更新活動");
  await exploreLink(page).click();
  const request = page.waitForRequest((req) => req.method() === "PUT" && req.url().endsWith("/api/events/live"));
  await leavePrompt(page).getByRole("button", { name: "儲存變更並離開" }).click();
  expect((await request).postDataJSON()).toMatchObject({ version: 3, publish: true, values: { title: "更新活動" } });
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.getByRole("status")).toContainText("活動已更新");
});

test("the publish preview on mobile can leave by updating the existing draft without publishing", async ({ page }) => {
  const draft = {
    id: "draft", ownerId: "host", cohostIds: [], createdBy: "host", art: "custom",
    title: "編輯中的草稿", categories: ["CAT-006"], type: "SOCIAL", visibility: "PUBLIC",
    description: "活動詳細介紹", region: "臺北市", location: "集合處",
    approvalMode: "AUTO", capacity: 8, status: "DRAFT", version: 2,
    startAt: Date.parse("2030-01-20T14:00:00+08:00"),
    endAt: Date.parse("2030-01-20T16:00:00+08:00"),
    regStartAt: Date.parse("2030-01-05T09:00:00+08:00"),
    regEndAt: Date.parse("2030-01-18T20:00:00+08:00"),
  };
  await page.setViewportSize({ width: 375, height: 812 });
  await fixture(page, { events: [draft], onSave: (route) => route.fulfill({ json: { id: draft.id, version: 3 } }) });
  await page.goto("/#/edit/draft");
  await title(page).fill("預覽中的草稿");
  await page.getByRole("button", { name: "確認發布資訊" }).click();
  await expect(page.getByRole("heading", { name: "確認活動資訊" })).toBeVisible();
  await page.getByRole("link", { name: "返回主辦工作台" }).click();
  const request = page.waitForRequest((req) => req.method() === "PUT" && req.url().endsWith("/api/events/draft"));
  await leavePrompt(page).getByRole("button", { name: "儲存草稿並離開" }).click();
  expect((await request).postDataJSON()).toMatchObject({ version: 2, publish: false, values: { title: "預覽中的草稿" } });
  await expect(page).toHaveURL(/#\/hosting$/);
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
