import { test, expect } from "../playwright.js";

const users = {
  creator: { id: "creator", nickname: "主辦甲", name: "甲的私人姓名", email: "creator@example.test", bio: "甲的介紹", city: "臺北市", birthday: "1990-01-01", gender: "OTHER", verified: true, role: "USER" },
  member: { id: "member", nickname: "會員乙", name: "乙的私人姓名", email: "member@example.test", bio: "乙的介紹", city: "臺南市", birthday: "1991-02-02", gender: "OTHER", verified: true, role: "USER" },
};

function slots() {
  return ["2030-01-02", "2030-01-03"].flatMap((date, day) =>
    Array.from({ length: day ? 3 : 4 }, (_, i) => {
      const start = Date.parse(`${date}T18:00:00+08:00`) + (i + (day ? 1 : 0)) * 1800000;
      return { id: `${day}-${i}`, date, start, end: start + 1800000 };
    }),
  );
}

async function fixture(page, { initialSlots = [] } = {}) {
  let identity = "creator";
  let own = { creator: initialSlots.length ? { slotIds: initialSlots, updatedAt: Date.now() } : null, member: null };
  let title = "瀏覽器回歸調查";
  let failReply = false;
  let failRead = false;
  let holdNext = null;
  const savedReplies = [];
  const detail = () => ({
    id: "poll", title, description: "API fixture only", creator: { id: "creator", nickname: "主辦甲" },
    accessMode: "PUBLIC", deadline: Date.parse("2030-01-01T20:00:00+08:00"), closed: false,
    canManage: identity === "creator", canEdit: identity === "creator", canConvert: false,
    canReply: true, slots: slots(), ownReply: own[identity], invitation: null,
    ...(identity === "creator" ? { counts: Object.fromEntries(slots().map(s => [s.id, 1])), respondents: [{ id: "respondent", nickname: "僅管理員可見名單" }], roomCode: "123456", invitees: [] } : {}),
  });
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const method = route.request().method();
    let json;
    let status = 200;
    if (path === "/api/state") json = { user: users[identity] || null, users: [], events: [], registrations: [], notifications: [], invitations: [], serverTime: Date.parse("2029-12-01T12:00:00+08:00"), devTools: false };
    else if (path === "/api/auth/reset-password") { identity = null; json = { ok: true }; }
    else if (path === "/api/polls" && method === "GET") json = { polls: [{ ...detail(), id: identity === "creator" ? "private-manager-poll" : "member-poll", title: identity === "creator" ? "甲的私人調查" : "乙的公開調查" }], invitations: [] };
    else if (path === "/api/polls/poll" && method === "GET") {
      if (failRead) { status = 503; json = { message: "統計暫時無法載入" }; }
      else json = detail();
    } else if (path === "/api/polls/poll" && method === "PATCH") {
      const body = route.request().postDataJSON();
      if (!body.title.trim()) { status = 422; json = { message: "主題不能空白" }; }
      else { title = body.title; json = { ok: true }; }
    } else if (path === "/api/polls/poll/reply") {
      if (failReply) { status = 409; json = { message: "調查已截止，不能修改回覆" }; }
      else {
        const body = route.request().postDataJSON();
        expect(body.confirmed).toBe(true);
        savedReplies.push(body.slotIds);
        own[identity] = { slotIds: body.slotIds, updatedAt: Date.now() };
        json = { ok: true };
      }
    } else {
      // No unhandled API request can leak to a running backend.
      status = 404; json = { message: `Unexpected mocked request: ${method} ${path}` };
    }
    let completed;
    if (holdNext && holdNext.path === path && method === holdNext.method) {
      const held = holdNext;
      holdNext = null;
      completed = held.completed;
      held.started();
      await held.wait;
    }
    await route.fulfill({ status, json });
    completed?.();
  });
  return {
    savedReplies,
    failReply: value => { failReply = value; },
    failRead: value => { failRead = value; },
    async switchIdentity(next) {
      identity = next;
      await page.evaluate(() => window.dispatchEvent(new Event("storage")));
      await expect(page.locator(".user-row strong")).toHaveText(users[next].nickname);
    },
    hold(path, method = "GET") {
      let release, started, completed;
      const wait = new Promise(resolve => { release = resolve; });
      const began = new Promise(resolve => { started = resolve; });
      const fulfilled = new Promise(resolve => { completed = resolve; });
      holdNext = { path, method, wait, started, completed };
      return { release, began, fulfilled };
    },
  };
}

const grid = page => page.getByRole("group", { name: "可參與時段", exact: true });
const selected = page => grid(page).locator('[aria-pressed="true"]');
async function center(locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

async function releaseAndRender(page, held, path) {
  const response = page.waitForResponse(value => new URL(value.url()).pathname === path);
  held.release();
  await held.fulfilled;
  await (await response).finished();
  // Let the late fetch completion and its possible React state update render
  // before asserting that old identity data did not return.
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

test("real mouse rectangle expands and shrinks; Space toggles; cancellation restores base", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/polls/poll");
  const cells = grid(page).getByRole("button");
  await expect(cells).toHaveCount(7);
  const first = await center(cells.nth(1));
  const far = await center(cells.nth(6));
  const near = await center(cells.nth(5));
  await page.mouse.move(first.x, first.y);
  await page.mouse.down();
  await page.mouse.move(far.x, far.y, { steps: 8 });
  await expect(selected(page)).toHaveCount(6);
  await page.mouse.move(near.x, near.y, { steps: 4 });
  await expect(selected(page)).toHaveCount(4);
  await page.mouse.up();
  await cells.nth(0).focus();
  await page.keyboard.press("Space");
  await expect(selected(page)).toHaveCount(5);
  await cells.nth(0).dispatchEvent("pointerdown", { button: 0, pointerId: 9, pointerType: "touch", bubbles: true });
  await expect(selected(page)).toHaveCount(4);
  await cells.nth(0).dispatchEvent("pointercancel", { pointerId: 9, pointerType: "touch", bubbles: true });
  await expect(selected(page)).toHaveCount(5);
  await page.mouse.move(first.x, first.y);
  await page.mouse.down();
  await expect(selected(page)).toHaveCount(4);
  await page.evaluate(() => window.dispatchEvent(new Event("blur")));
  await expect(selected(page)).toHaveCount(5);
  await page.mouse.up();
});

test("empty response cancel retains persisted choice; confirm persists empty across reload", async ({ page }) => {
  const api = await fixture(page, { initialSlots: ["0-0"] });
  await page.goto("/#/polls/poll");
  await expect(selected(page)).toHaveCount(1);
  await grid(page).getByRole("button").nth(0).click();
  await page.getByRole("button", { name: "儲存我的回覆" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "返回選取" }).click();
  expect(api.savedReplies).toHaveLength(0);
  await page.reload();
  await expect(selected(page)).toHaveCount(1);
  await grid(page).getByRole("button").nth(0).click();
  await page.getByRole("button", { name: "儲存我的回覆" }).click();
  api.failReply(true);
  const pending = api.hold("/api/polls/poll/reply", "PUT");
  await page.getByRole("dialog").getByRole("button", { name: "確認全部無法參加" }).click();
  await pending.began;
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeVisible();
  pending.release();
  await expect(page.getByRole("dialog").getByText("調查已截止，不能修改回覆")).toBeVisible();
  api.failReply(false);
  await page.getByRole("dialog").getByRole("button", { name: "確認全部無法參加" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(api.savedReplies).toEqual([[]]);
  await page.reload();
  await expect(selected(page)).toHaveCount(0);
  await expect(page.getByText(/已回覆 ·/)).toBeVisible();
});

test("metadata save and statistics refresh preserve unsaved reply; errors remain actionable", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/polls/poll");
  await grid(page).getByRole("button").nth(0).click();
  await page.getByRole("button", { name: "修改主題與描述" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("主題名稱 *").fill("");
  await dialog.getByRole("button", { name: "儲存內容" }).click();
  await expect(dialog.getByText("主題不能空白")).toBeVisible();
  await dialog.getByLabel("主題名稱 *").fill("更新後的主題");
  await dialog.getByRole("button", { name: "儲存內容" }).click();
  await expect(page.getByRole("heading", { name: "更新後的主題" })).toBeVisible();
  await expect(selected(page)).toHaveCount(1);
  api.failRead(true);
  await page.getByRole("button", { name: "重新整理統計" }).click();
  await expect(page.getByText("統計暫時無法載入")).toBeVisible();
  await expect(selected(page)).toHaveCount(1);
  api.failRead(false);
  await page.getByRole("button", { name: "重新整理統計" }).click();
  await expect(page.getByText("統計暫時無法載入")).toHaveCount(0);
  await expect(selected(page)).toHaveCount(1);
  expect(api.savedReplies).toHaveLength(0);
});

test("identity refresh removes manager data and discards a late old-identity response", async ({ page }) => {
  const api = await fixture(page, { initialSlots: ["0-0"] });
  await page.goto("/#/polls/poll");
  await expect(page.getByRole("heading", { name: "時段統計" })).toBeVisible();
  const held = api.hold("/api/polls/poll");
  await page.getByRole("button", { name: "重新整理統計" }).click();
  await held.began;
  await api.switchIdentity("member");
  await expect(page.getByRole("heading", { name: "時段統計" })).toHaveCount(0);
  await expect(page.getByText("僅管理員可見名單")).toHaveCount(0);
  await expect(selected(page)).toHaveCount(0);
  await releaseAndRender(page, held, "/api/polls/poll");
  await expect(page.getByText("房間碼：")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "修改主題與描述" })).toHaveCount(0);
  await expect(selected(page)).toHaveCount(0);
});

test("identity refresh clears private Profile edits/passwords and stale poll-list load", async ({ page }) => {
  const api = await fixture(page);
  await page.goto("/#/profile");
  await page.getByLabel("真實姓名 *").fill("尚未儲存的甲私人姓名");
  await page.getByLabel("目前密碼 *").fill("secret-unsaved-password");
  await api.switchIdentity("member");
  await expect(page.getByLabel("真實姓名 *")).toHaveValue("乙的私人姓名");
  await expect(page.getByLabel("目前密碼 *")).toHaveValue("");
  await expect(page.getByLabel("公開暱稱 *")).toHaveValue("會員乙");
  await api.switchIdentity("creator");
  const held = api.hold("/api/polls");
  await page.goto("/#/polls");
  await held.began;
  await api.switchIdentity("member");
  await expect(page.getByRole("link", { name: "乙的公開調查" })).toBeVisible();
  await releaseAndRender(page, held, "/api/polls");
  await expect(page.getByRole("link", { name: "甲的私人調查" })).toHaveCount(0);
});

test("successful password reset retains success after authenticated session becomes guest", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/reset/local-token");
  await page.getByLabel("新密碼 *", { exact: true }).fill("New-password-2030!");
  await page.getByLabel("確認密碼 *", { exact: true }).fill("New-password-2030!");
  await page.getByRole("button", { name: "更新密碼" }).click();
  await expect(page.getByText("密碼已更新，先前的登入已失效。")).toBeVisible();
  await expect(page.getByRole("button", { name: "前往登入" })).toBeVisible();
  await expect(page.getByRole("button", { name: "更新密碼" })).toHaveCount(0);
});

test("publish preview takes heading focus and returning restores the submit control", async ({ page }) => {
  await fixture(page);
  await page.goto("/#/create");
  await page.getByLabel("活動名稱 *").fill("發布焦點測試");
  await page.getByLabel("活動介紹 *").fill("確認資訊並可返回編輯");
  await page.getByLabel("活動地區 *").selectOption("臺北市");
  await page.getByLabel("活動地點 *").fill("測試集合處");
  await page.getByRole("checkbox", { name: "戶外" }).check();
  await page.getByLabel("活動開始 *").fill("2030-01-10T10:00");
  await page.getByLabel("活動結束 *").fill("2030-01-10T12:00");
  await page.getByLabel("報名開始 *").fill("2029-12-01T10:00");
  await page.getByLabel("報名截止 *").fill("2030-01-09T10:00");
  await page.getByLabel("人數上限 *").fill("10");
  await page.getByRole("button", { name: "確認發布資訊" }).click();
  await expect(page.getByRole("heading", { name: "確認活動資訊" })).toBeFocused();
  await page.getByRole("button", { name: "返回編輯" }).click();
  await expect(page.getByRole("button", { name: "確認發布資訊" })).toBeFocused();
  await expect(page.getByLabel("活動名稱 *")).toHaveValue("發布焦點測試");
});

test("poll invitation notification renders in notification center and adds poll only after accept", async ({ page }) => {
  const serverTime = Date.parse("2029-12-01T12:00:00+08:00");
  const deadline = Date.parse("2030-01-01T20:00:00+08:00");
  const actions = [];
  const notifications = [
    {
      id: "note-accept",
      userId: "member",
      eventId: null,
      announcementId: null,
      title: "時間調查邀請",
      body: "主辦甲 邀請你參與時間調查「待接受調查」，請接受或拒絕。",
      invitationId: null,
      offerId: null,
      pollInvitation: { id: "pi-accept", pollId: "poll-accept", status: "ISSUED", deadline },
      createdAt: serverTime - 60000,
      readAt: null,
    },
    {
      id: "note-decline",
      userId: "member",
      eventId: null,
      announcementId: null,
      title: "時間調查邀請",
      body: "主辦甲 邀請你參與時間調查「待拒絕調查」，請接受或拒絕。",
      invitationId: null,
      offerId: null,
      pollInvitation: { id: "pi-decline", pollId: "poll-decline", status: "ISSUED", deadline },
      createdAt: serverTime - 120000,
      readAt: null,
    },
  ];
  const pollTemplates = {
    "poll-accept": {
      id: "poll-accept",
      title: "待接受調查",
      description: "API fixture only",
      creator: { id: "creator", nickname: "主辦甲" },
      accessMode: "INVITATION_ONLY",
      deadline,
      closed: false,
      canManage: false,
      canEdit: false,
      canConvert: false,
      canReply: true,
      slots: slots(),
      ownReply: null,
      invitation: { id: "pi-accept", status: "ACCEPTED" },
    },
  };
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    const method = route.request().method();
    if (path === "/api/state") {
      return route.fulfill({
        json: {
          user: users.member,
          users: [],
          events: [],
          registrations: [],
          notifications,
          invitations: [],
          serverTime,
          devTools: false,
        },
      });
    }
    if (path === "/api/notifications" && method === "GET") {
      return route.fulfill({ json: { userId: "member", notifications } });
    }
    if (path === "/api/ownership-nominations" && method === "GET") {
      return route.fulfill({ json: { userId: "member", nominations: [] } });
    }
    if (path === "/api/polls" && method === "GET") {
      const accepted = notifications.find((n) => n.id === "note-accept").pollInvitation.status === "ACCEPTED";
      return route.fulfill({ json: { polls: accepted ? [pollTemplates["poll-accept"]] : [], invitations: [] } });
    }
    if (path === "/api/polls/poll-accept" && method === "GET") {
      return route.fulfill({ json: pollTemplates["poll-accept"] });
    }
    const respondMatch = path.match(/^\/api\/poll-invitations\/(pi-accept|pi-decline)\/(accept|decline)$/);
    if (respondMatch && method === "POST") {
      const [, id, action] = respondMatch;
      actions.push({ id, action });
      const target = notifications.find((n) => n.pollInvitation.id === id);
      target.pollInvitation = { ...target.pollInvitation, status: action === "accept" ? "ACCEPTED" : "DECLINED" };
      target.readAt = serverTime;
      return route.fulfill({ json: { ok: true } });
    }
    if (/^\/api\/notifications\/[^/]+\/read$/.test(path) && method === "POST") {
      return route.fulfill({ json: { ok: true } });
    }
    return route.fulfill({ status: 404, json: { message: `Unexpected mocked request: ${method} ${path}` } });
  });

  await page.goto("/#/polls");
  await expect(page.getByRole("heading", { name: "我的調查邀請" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "待接受調查" })).toHaveCount(0);

  await page.goto("/#/notifications");
  await expect(page.getByRole("link", { name: "查看相關活動" })).toHaveCount(0);

  const acceptCard = page.locator("article.notification", { hasText: "待接受調查" });
  const declineCard = page.locator("article.notification", { hasText: "待拒絕調查" });
  await expect(acceptCard.getByRole("button", { name: "接受邀請" })).toBeVisible();
  await expect(acceptCard.getByRole("button", { name: "拒絕邀請" })).toBeVisible();

  await acceptCard.getByRole("button", { name: "接受邀請" }).click();
  await expect(acceptCard.getByText("已接受", { exact: true })).toBeVisible();
  const pollLink = acceptCard.getByRole("link", { name: "前往調查" });
  await expect(pollLink).toHaveAttribute("href", "#/polls/poll-accept");

  await declineCard.getByRole("button", { name: "拒絕邀請" }).click();
  await expect(declineCard.getByText("已拒絕", { exact: true })).toBeVisible();
  await expect(declineCard.getByRole("link", { name: "前往調查" })).toHaveCount(0);

  expect(actions).toEqual([
    { id: "pi-accept", action: "accept" },
    { id: "pi-decline", action: "decline" },
  ]);

  await page.goto("/#/polls");
  await expect(page.getByRole("link", { name: "待接受調查" })).toBeVisible();
  await expect(page.getByRole("link", { name: "待拒絕調查" })).toHaveCount(0);
});
