import { randomUUID } from "node:crypto";
import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test } from "../playwright.js";

const hour = 3_600_000;
const day = 24 * hour;
const eventRoute = (id) => `/#/events/${id}`;
const applyPath = (id) => `/api/events/${id}/registrations`;
const reviewPath = (id) => `/api/registrations/${id}/review`;

function taipeiDateTime(ms) {
  return new Date(ms + 8 * hour).toISOString().slice(0, 16);
}

async function readState(page) {
  const response = await page.request.get("/api/state");
  expect(response.status()).toBe(200);
  return response.json();
}

async function submitThroughUI(page, path, method, status, click) {
  const [response] = await Promise.all([
    page.waitForResponse((response) => new URL(response.url()).pathname === path &&
      response.request().method() === method),
    click(),
  ]);
  const result = await response.json();
  expect(response.status(), `${method} ${path} ${result.message || ""}`).toBe(status);
  return result;
}

async function signIn(page, account) {
  await page.goto("/#/login");
  await page.getByLabel("Email *").fill(`${account}@example.com`);
  await page.getByLabel("密碼 *", { exact: true }).fill(DEMO_PASSWORD);
  await submitThroughUI(page, "/api/auth/login", "POST", 200, () =>
    page.getByRole("button", { name: "登入", exact: true }).click());
  await expect(page).not.toHaveURL(/#\/login/);
  expect((await readState(page)).user?.id).toBe(account);
}

function titledArticle(page, title) {
  return page.getByRole("article").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

async function saveDraft(owner, title) {
  await owner.goto("/#/create");
  await owner.getByLabel("活動名稱 *").fill(title);
  const draft = await submitThroughUI(owner, "/api/events", "POST", 201, () =>
    owner.getByRole("button", { name: "儲存草稿" }).click());
  await expect(titledArticle(owner, title).getByRole("link", { name: "繼續編輯" })).toBeVisible();
  return draft.id;
}

async function publish(owner, event, now) {
  await owner.goto("/#/hosting");
  await titledArticle(owner, event.title).getByRole("link", { name: "繼續編輯" }).click();
  await owner.getByLabel("活動介紹 *").fill("用於公開招募驗收的活動與介紹。");
  await owner.getByLabel("活動類型 *").selectOption(event.type);
  await owner.getByLabel("存取模式 *").selectOption("PUBLIC");
  for (const category of event.categories) {
    await owner.getByRole("checkbox", { name: category, exact: true }).check();
  }
  await owner.getByLabel("活動地區 *").selectOption(event.region);
  await owner.getByLabel("活動地點 *").fill("驗收活動集合處");
  await owner.getByLabel("活動開始 *").fill(taipeiDateTime(event.start));
  await owner.getByLabel("活動結束 *").fill(taipeiDateTime(event.start + 2 * hour));
  await owner.getByLabel("報名開始 *").fill(taipeiDateTime(now - day));
  await owner.getByLabel("報名截止 *").fill(taipeiDateTime(event.start - 3 * hour));
  await owner.getByLabel("人數上限 *").fill("1");
  await owner.getByLabel("審核方式 *").selectOption(event.mode);
  await owner.getByRole("button", { name: "確認發布資訊" }).click();
  await expect(owner.getByRole("heading", { name: "確認活動資訊" })).toBeVisible();
  const saved = await submitThroughUI(owner, `/api/events/${event.id}`, "PUT", 200, () =>
    owner.getByRole("button", { name: "確認資訊並發布" }).click());
  expect(saved.id).toBe(event.id);
  await expect(owner.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
}

async function apply(page, event, action, status, feedback) {
  await page.goto(eventRoute(event.id));
  await page.getByRole("button", { name: action, exact: true }).click();
  const result = await submitThroughUI(page, applyPath(event.id), "POST", 201, () =>
    page.getByRole("dialog").getByRole("button", { name: "確認送出" }).click());
  expect(result.status).toBe(status);
  await expect(page.getByText(feedback, { exact: true })).toBeVisible();
  return result.id;
}

async function denied(page, path, status, reason, data = {}) {
  const response = await page.request.post(path, { headers: { "X-JoinPal-Request": "1" }, data });
  expect(response.status()).toBe(status);
  expect(await response.json()).toMatchObject({ message: reason });
}

async function checkNotification(page, event, title, body) {
  await page.goto("/#/notifications");
  const notice = page.getByRole("article").filter({ hasText: event.title });
  await expect(notice.filter({ hasText: body }).getByText(title, { exact: true })).toBeVisible();
  const response = await page.request.get("/api/notifications");
  expect(response.status()).toBe(200);
  const { notifications } = await response.json();
  expect(notifications.filter((note) => note.eventId === event.id && note.title === title))
    .toEqual([expect.objectContaining({ body: expect.stringContaining(body) })]);
}

test("AT-01 公開招募與報名｜發布、探索、Auto 候補、Manual 審核及拒絕", async ({ browser, baseURL }) => {
  const contexts = await Promise.all(Array.from({ length: 5 }, () => browser.newContext({ baseURL })));
  try {
    const [guest, owner, zoro, nami, sanji] = await Promise.all(contexts.map((context) => context.newPage()));
    const health = await guest.request.get("/api/health");
    expect(health.status()).toBe(200);
    expect(await health.json()).toMatchObject({ status: "ok", database: "mysql" });

    const keyword = `AT-01 ${randomUUID().slice(0, 8)}`;
    const { serverTime, user } = await readState(guest);
    expect(user).toBeNull();
    const auto = {
      title: `${keyword} 自動核准`, mode: "AUTO", type: "SOCIAL",
      categories: ["戶外", "聚會"], region: "臺北市", start: serverTime + 5 * day,
    };
    const manual = {
      title: `${keyword} 人工審核`, mode: "MANUAL", type: "FORMAL",
      categories: ["聚會"], region: "新北市", start: serverTime + 8 * day,
    };

    await test.step("主辦在 UI 儲存草稿並發布，訪客看不到草稿和受限活動", async () => {
      await signIn(owner, "luffy");
      auto.id = await saveDraft(owner, auto.title);
      manual.id = await saveDraft(owner, manual.title);
      await guest.goto("/#/");
      const search = guest.getByRole("textbox", { name: "搜尋活動" });
      await search.fill(keyword);
      await expect(guest.getByRole("heading", { name: "還沒找到合適的活動" })).toBeVisible();
      await search.fill("草帽團");
      await expect(guest.getByRole("heading", { name: "還沒找到合適的活動" })).toBeVisible();
      const hidden = new Set([auto.id, manual.id, "crew", "voyage"]);
      expect((await readState(guest)).events.filter((event) => hidden.has(event.id))).toEqual([]);
      await publish(owner, auto, serverTime);
      const publishedAt = (await readState(owner)).events.find((event) => event.id === auto.id).publishedAt;
      await expect.poll(async () => (await readState(guest)).serverTime).toBeGreaterThan(publishedAt);
      await publish(owner, manual, serverTime);
    });

    await test.step("訪客用分類 OR、日期、地區、類型及兩種時間排序查找", async () => {
      await guest.reload();
      await guest.getByRole("textbox", { name: "搜尋活動" }).fill(keyword);
      const results = guest.getByRole("heading", { level: 2, name: new RegExp(keyword) });
      const outdoor = guest.getByRole("button", { name: "戶外", exact: true });
      await outdoor.click();
      await expect(results).toHaveText([auto.title]);
      await guest.getByRole("button", { name: "聚會", exact: true }).click();
      await expect(results).toHaveText([auto.title, manual.title]);
      const sort = guest.getByRole("combobox", { name: "活動排序" });
      await sort.selectOption("newest");
      await expect(results).toHaveText([manual.title, auto.title]);
      await sort.selectOption("oldest");
      await expect(results).toHaveText([auto.title, manual.title]);
      await sort.selectOption("dateDesc");
      await expect(results).toHaveText([manual.title, auto.title]);
      await guest.getByRole("button", { name: "篩選", exact: true }).click();
      const activityDate = taipeiDateTime(manual.start).slice(0, 10);
      await guest.getByLabel("活動日期起").fill(activityDate);
      await guest.getByLabel("活動日期迄").fill(activityDate);
      await expect(results).toHaveText([manual.title]);
      const region = guest.getByRole("search").getByRole("combobox", { name: "活動地區" });
      await region.selectOption(auto.region);
      await expect(results).toHaveCount(0);
      await region.selectOption(manual.region);
      await expect(results).toHaveText([manual.title]);
      const type = guest.getByLabel("活動類型");
      await type.selectOption("SOCIAL");
      await expect(results).toHaveCount(0);
      await type.selectOption("FORMAL");
      await expect(results).toHaveText([manual.title]);
      await titledArticle(guest, manual.title).getByRole("link", { name: manual.title }).click();
      await expect(guest.getByRole("button", { name: "登入後報名" })).toBeVisible();
    });

    let manualAccepted;
    let manualRejected;
    await test.step("Auto 正式報名與額滿候補，Manual 兩筆待審且不占名額", async () => {
      await Promise.all([signIn(zoro, "zoro"), signIn(nami, "nami"), signIn(sanji, "sanji")]);
      await apply(zoro, auto, "我要參加", "APPROVED", "你已正式加入這場活動。");
      await apply(nami, auto, "加入候補", "WAITLISTED", "候補順位 1，尚未取得正式名額。");
      manualAccepted = await apply(zoro, manual, "申請報名", "PENDING", "申請已送出，請等候主辦審核。");
      manualRejected = await apply(nami, manual, "申請報名", "PENDING", "申請已送出，請等候主辦審核。");
      const state = await readState(owner);
      expect(state.events.find((event) => event.id === manual.id).approvedCount).toBe(0);
      expect(state.registrations.filter((row) => row.eventId === manual.id).map((row) => row.status))
        .toEqual(["PENDING", "PENDING"]);
    });

    await test.step("阻擋主辦自報、重複報名、逾期報名及無權審核", async () => {
      await owner.goto(eventRoute(auto.id));
      await expect(owner.getByText("主辦團隊不能報名自己管理的活動。", { exact: true })).toBeVisible();
      await denied(owner, applyPath(auto.id), 403, "主辦團隊不能報名自己管理的活動");
      await zoro.goto(eventRoute(auto.id));
      await expect(zoro.getByRole("button", { name: "查看我的報名" })).toBeVisible();
      await denied(zoro, applyPath(auto.id), 409, "你已經報名此活動");
      await sanji.goto(eventRoute("lighthouse"));
      await expect(sanji.getByRole("button", { name: "已結束", exact: true })).toBeDisabled();
      await denied(sanji, applyPath("lighthouse"), 400, "目前不在報名期間");
      await sanji.goto(`/#/hosting/${manual.id}`);
      await expect(sanji.getByText("你沒有這場活動的管理權限。", { exact: true })).toBeVisible();
      await denied(sanji, reviewPath(manualAccepted), 403, "你沒有此活動的管理權限", { decision: "APPROVED" });
      const state = await readState(owner);
      expect(state.registrations.filter((row) => row.eventId === auto.id).map((row) => row.status).sort())
        .toEqual(["APPROVED", "WAITLISTED"]);
      expect(state.registrations.find((row) => row.id === manualAccepted).status).toBe("PENDING");
      expect((await readState(sanji)).registrations.filter((row) => row.eventId === "lighthouse")).toEqual([]);
    });

    const rejection = "驗收案例：本次活動資格未符合。";
    await test.step("主辦核准與附理由拒絕，重新載入後核對兩端狀態與通知", async () => {
      await owner.goto(`/#/hosting/${manual.id}`);
      const approved = owner.getByRole("row").filter({ hasText: "索隆" });
      const rejected = owner.getByRole("row").filter({ hasText: "娜美" });
      await approved.getByRole("button", { name: "核准", exact: true }).click();
      let result = await submitThroughUI(owner, reviewPath(manualAccepted), "POST", 200, () =>
        owner.getByRole("dialog").getByRole("button", { name: "確認核准" }).click());
      expect(result.status).toBe("APPROVED");
      await rejected.getByRole("button", { name: "拒絕", exact: true }).click();
      await owner.getByRole("dialog").getByLabel("拒絕原因").fill(rejection);
      result = await submitThroughUI(owner, reviewPath(manualRejected), "POST", 200, () =>
        owner.getByRole("dialog").getByRole("button", { name: "確認拒絕" }).click());
      expect(result.status).toBe("REJECTED");

      await owner.reload();
      await expect(approved.getByText("已核准", { exact: true })).toBeVisible();
      await expect(rejected.getByText("未通過", { exact: true })).toBeVisible();
      const state = await readState(owner);
      for (const event of [auto, manual]) {
        expect(state.events.find((entry) => entry.id === event.id).approvedCount).toBe(1);
      }
      expect(state.registrations.find((row) => row.id === manualRejected)).toMatchObject({
        status: "REJECTED", reason: rejection,
      });
      const waiting = state.registrations.find((row) => row.eventId === auto.id && row.userId === "nami");
      expect(waiting).toMatchObject({ status: "WAITLISTED", rank: 1 });

      await Promise.all([zoro.goto("/#/registrations"), nami.goto("/#/registrations")]);
      await Promise.all([zoro.reload(), nami.reload()]);
      await expect(titledArticle(zoro, manual.title).getByText("已核准", { exact: true })).toBeVisible();
      await expect(titledArticle(nami, manual.title).getByText("未通過", { exact: true })).toBeVisible();
      await expect(titledArticle(nami, auto.title).getByText(/候補順位 1/)).toBeVisible();
      await checkNotification(zoro, auto, "報名已核准", "報名已核准");
      await checkNotification(nami, auto, "已加入候補", "已加入候補");
      await checkNotification(zoro, manual, "報名已核准", "報名已核准");
      await checkNotification(nami, manual, "報名未通過", rejection);
    });
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
