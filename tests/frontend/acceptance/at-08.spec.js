import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { expect, test as base } from "../playwright.js";
import { apply, applyPath, day, eventRoute, hour, readState, signIn, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

const fixturePath = fileURLToPath(new URL("./moderation_fixture.py", import.meta.url));
const reportsPath = "/api/admin/reports";
const auditPath = "/api/admin/audit";
const button = (parent, name) => parent.getByRole("button", { name, exact: true });
const dialog = (page, name) => page.getByRole("dialog", { name, exact: true });
const eventIn = (state, id) => state.events.find((event) => event.id === id);
const registrationIn = (state, id) => state.registrations.find((row) => row.id === id);
const governance = (reason) => ({ reason, confirmed: true });

function fixture(...args) {
  return execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], { encoding: "utf8" });
}

async function api(page, method, path, status, data) {
  const response = await page.request.fetch(path, {
    method, data, headers: { "X-JoinPal-Request": "1" }, maxRetries: method === "GET" ? 1 : 0,
  });
  const result = await response.json();
  expect(response.status(), `${method} ${path} ${result.message || ""}`).toBe(status);
  return result;
}

const test = base.extend({
  actor: async ({ browser, baseURL }, use) => {
    const contexts = [];
    try {
      await use(async (account, role = "USER") => {
        const context = await browser.newContext({ baseURL });
        contexts.push(context);
        const page = await context.newPage();
        page.setDefaultTimeout(20_000);
        await signIn(page, account);
        expect((await readState(page)).user.role).toBe(role);
        return page;
      });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

test.beforeAll(() => fixture("admin"));

async function createEvent(owner, label, category = "CAT-006") {
  const { serverTime } = await readState(owner);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-08 ${label} ${randomUUID().slice(0, 8)}`,
    description: "測試平台的檢舉及管理處置。",
    location: "驗收場地", region: "臺北市", type: "SOCIAL", categories: [category],
    visibility: "PUBLIC", approvalMode: "AUTO", capacity: "8",
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await api(owner, "POST", "/api/events", 201, { values, publish: true });
  return { id, title: values.title, values };
}

async function register(member, event) {
  const result = await api(member, "POST", applyPath(event.id), 201, {});
  expect(result.status).toBe("APPROVED");
  return result.id;
}

async function submitReport(member, form, reasonId, explanation) {
  const reason = form.getByLabel("檢舉原因", { exact: true });
  await expect(reason.locator(`option[value="${reasonId}"]`)).toHaveCount(1);
  await form.getByLabel("檢舉說明（1～1,000 字）").fill(explanation);
  await expect(button(form, "送出檢舉")).toBeDisabled();
  await reason.selectOption(reasonId);
  const { id } = await submitThroughUI(member, "/api/reports", "POST", 201, () => button(form, "送出檢舉").click());
  await expect(member.getByText("檢舉已送出，將由管理員處理", { exact: true })).toBeVisible();
  return id;
}

const caseCard = (page, explanation) => page.getByRole("article").filter({ hasText: explanation });

async function reportRecord(admin, id) {
  const { reports } = await api(admin, "GET", reportsPath, 200);
  return reports.find((item) => item.id === id);
}

async function denyPage(member, section) {
  await member.goto(`/#/admin/${section}`);
  await expect(member.getByText("沒有管理權限", { exact: true })).toBeVisible();
  await expect(member.getByRole("navigation", { name: "平台管理" })).toHaveCount(0);
  await expect(member.getByRole("link", { name: "Admin功能", exact: true })).toHaveCount(0);
}

async function denied(member, method, path, data) {
  expect(await api(member, method, path, 403, data)).toMatchObject({ message: "沒有管理權限" });
}

async function logFor(admin, targetId, action) {
  const { logs } = await api(admin, "GET", auditPath, 200);
  return logs.filter((log) => log.targetId === targetId && log.action === action);
}

async function expectAudit(admin, target, action, label, summary) {
  const [entry, ...duplicates] = await logFor(admin, target.id, action);
  expect(duplicates).toEqual([]);
  expect(entry).toMatchObject({
    id: expect.any(String), actorId: "sanji", targetId: target.id, targetType: target.type,
    action, summary, outcome: "SUCCESS", occurredAt: expect.any(Number),
  });
  await admin.goto("/#/admin/audit");
  await admin.reload();
  const row = admin.getByRole("row").filter({
    has: admin.getByRole("cell", { name: `${label}（${target.id}）`, exact: true }),
  });
  await expect(row).toHaveCount(1);
  await expect(row.getByRole("cell", { name: summary, exact: true })).toBeVisible();
  await expect(row.getByRole("cell", { name: entry.actorNickname, exact: true })).toBeVisible();
  await expect(row.getByRole("cell").first()).not.toHaveText("—");
  return entry;
}

async function closeReport(admin, report, note) {
  const path = `${reportsPath}/${report.id}`;
  await admin.goto("/#/admin/reports");
  await admin.reload();
  const card = caseCard(admin, report.explanation);
  await expect(card).toContainText("未處理");
  await button(card, "處理案件").click();
  const form = dialog(admin, "處理檢舉案件");
  await expect(form).toContainText(report.id);
  await expect(form).toContainText(report.reviewId || report.eventId);
  await form.getByLabel("處理狀態", { exact: true }).selectOption("CLOSED");
  await expect(button(form, "儲存案件處理")).toBeDisabled();
  await form.getByLabel("結案判定", { exact: true }).selectOption("SUBSTANTIATED");
  await expect(button(form, "儲存案件處理")).toBeDisabled();
  expect(await api(admin, "PATCH", path, 422, { status: "CLOSED", result: "SUBSTANTIATED" }))
    .toMatchObject({ message: "處理說明須為 0～1,000 字，結案時必填" });
  expect(await reportRecord(admin, report.id)).toMatchObject({ status: "PENDING", note: "" });
  await form.getByLabel("處理說明（最多 1,000 字，結案必填）").fill(note);
  await submitThroughUI(admin, path, "PATCH", 200, () => button(form, "儲存案件處理").click());
  await expect(admin.getByText("案件處理已儲存", { exact: true })).toBeVisible();
  await admin.reload();
  await expect(card).toContainText("已結案");
  expect(await reportRecord(admin, report.id)).toMatchObject({
    ...report, status: "CLOSED", result: "SUBSTANTIATED", note, handledBy: "sanji", handledAt: expect.any(Number),
  });
}

test("AT-08 評論檢舉獨立結案，管理刪文保留稽核並阻止作者重發", async ({ actor }) => {
  const owner = await actor("luffy");
  const author = await actor("zoro");
  const reporter = await actor("nami");
  const admin = await actor("sanji", "ADMIN");
  const event = await createEvent(owner, "評論治理");
  const registrationId = await register(author, event);
  fixture("review", event.id, registrationId);
  const reviewText = `已簽到參與者的評論 ${event.title}`;
  const publishPath = `/api/events/${event.id}/reviews`;
  await author.goto("/#/board");
  await button(author, "發表評價").click();
  const editor = dialog(author, "發表評價");
  await editor.getByLabel("活動 *").selectOption(event.id);
  await editor.getByRole("radio", { name: "4 顆星", exact: true }).click();
  await editor.getByLabel("心得", { exact: true }).fill(reviewText);
  const { id: reviewId } = await submitThroughUI(author, publishPath, "POST", 201, () => button(editor, "發表評價").click());
  const removePath = `/api/admin/reviews/${reviewId}/remove`;
  const reason = "確認評論揭露他人資料，另行執行管理刪文";
  const explanation = `請查核評論中的個資 ${event.title}`;
  const closureNote = "完成案件查核並記錄結果";
  let reportId;

  await test.step("會員檢舉評論，管理入口與寫入 API 對會員拒絕且資料不變", async () => {
    await reporter.goto("/#/board");
    const share = titledArticle(reporter, event.title);
    await expect(share.getByText(reviewText, { exact: true })).toBeVisible();
    await expect(button(share, "管理刪文")).toHaveCount(0);
    await button(share, "檢舉評論").click();
    reportId = await submitReport(reporter, dialog(reporter, "檢舉評論"), "RR-001", explanation);
    await denyPage(reporter, "reports");
    await denied(reporter, "GET", reportsPath);
    await denied(reporter, "PATCH", `${reportsPath}/${reportId}`,
      { status: "CLOSED", result: "SUBSTANTIATED", note: closureNote });
    await denied(reporter, "POST", removePath, governance(reason));
    expect(await reportRecord(admin, reportId)).toMatchObject({ status: "PENDING", reviewDeleted: false });
    expect(await logFor(admin, reportId, "HANDLE_REPORT")).toEqual([]);
    expect(await logFor(admin, reviewId, "REMOVE_REVIEW")).toEqual([]);
  });

  await test.step("Admin 結案後重載，原評論仍公開並有獨立結案稽核", async () => {
    await closeReport(admin, {
      id: reportId, reviewId, eventId: null, explanation, reviewText, reviewRating: 4, reviewDeleted: false,
    }, closureNote);
    await reporter.goto("/#/board");
    await reporter.reload();
    await expect(titledArticle(reporter, event.title).getByText(reviewText, { exact: true })).toBeVisible();
    expect(await logFor(admin, reviewId, "REMOVE_REVIEW")).toEqual([]);
    await expectAudit(admin, { id: reportId, type: "REPORT" }, "HANDLE_REPORT", "更新檢舉案件 · 檢舉案件", closureNote);
  });

  await test.step("Admin 另行確認刪文，重載後保留刪除紀錄，作者無法重發", async () => {
    await admin.goto("/#/admin/reports");
    const content = titledArticle(admin, event.title).filter({ hasText: reviewText });
    await button(content, "管理刪文").click();
    const form = dialog(admin, "確認管理刪文");
    await expect(form).toContainText(event.title);
    await expect(form).toContainText("作者不能再對同場活動發文");
    await expect(button(form, "確認刪除評論")).toBeDisabled();
    expect(await api(admin, "POST", removePath, 422, governance("")))
      .toMatchObject({ message: "管理原因須為 1～1,000 字" });
    expect(await api(admin, "POST", removePath, 422, { reason, confirmed: false }))
      .toMatchObject({ message: "請確認管理處置" });
    expect(await reportRecord(admin, reportId)).toMatchObject({ reviewDeleted: false });
    await form.getByLabel("刪文原因（1～1,000 字）").fill(reason);
    await submitThroughUI(admin, removePath, "POST", 200, () => button(form, "確認刪除評論").click());
    await expect(admin.getByText("已管理刪除評論", { exact: true })).toBeVisible();
    await admin.reload();
    await expect(admin.getByRole("row").filter({ hasText: event.title })).toContainText("管理刪除：本場不可重發");
    const records = await api(admin, "GET", reportsPath, 200);
    expect(records.activeReviews.some((review) => review.id === reviewId)).toBe(false);
    expect(records.deletedReviews.find((review) => review.id === reviewId)).toMatchObject({
      eventId: event.id, authorId: "zoro", deleteSource: "ADMIN", deleteReason: reason, deletedAt: expect.any(Number),
    });
    expect(records.reports.find((report) => report.id === reportId)).toMatchObject({ status: "CLOSED", reviewDeleted: true });
    await expectAudit(admin, { id: reviewId, type: "REVIEW" }, "REMOVE_REVIEW", "管理刪除評論 · 評論", reason);

    await author.reload();
    await expect(author.getByRole("heading", { name: "分享討論", exact: true })).toBeVisible();
    await expect(titledArticle(author, event.title)).toHaveCount(0);
    await button(author, "發表評價").click();
    const chooser = dialog(author, "發表評價").or(dialog(author, "目前沒有可以評價的活動"));
    await expect(chooser).toBeVisible();
    await expect(chooser.locator(`option[value="${event.id}"]`)).toHaveCount(0);
    const board = await api(author, "GET", "/api/board", 200);
    expect(board.shares.some((share) => share.id === reviewId)).toBe(false);
    expect(board.eligible.some((item) => item.eventId === event.id)).toBe(false);
    expect(await api(author, "POST", publishPath, 403, { rating: 5, text: "嘗試重新發表" }))
      .toMatchObject({ message: "你在這場活動的評價已被管理員刪除，不能再發表" });
  });
});

test("AT-08 活動檢舉獨立結案，確認下架後保留既有報名歷史", async ({ actor }) => {
  const owner = await actor("luffy");
  const member = await actor("zoro");
  const admin = await actor("sanji", "ADMIN");
  const event = await createEvent(owner, "活動治理");
  const registrationId = await register(member, event);
  const original = registrationIn(await readState(member), registrationId);
  expect(original).toMatchObject({ eventId: event.id, userId: "zoro", status: "APPROVED", appliedAt: expect.any(Number) });
  const explanation = `請查核活動發布資訊 ${event.title}`;
  const reason = "複核後確認活動資訊違規，另行下架";
  const takeDown = `/api/admin/events/${event.id}/takedown`;

  await test.step("會員檢舉活動，結案重載後內容及有效報名仍在", async () => {
    await member.goto(eventRoute(event.id));
    await button(member, "檢舉活動").click();
    const reportId = await submitReport(member, dialog(member, "檢舉活動"), "RR-001", explanation);
    const closureNote = "完成活動檢舉查核並記錄判定";
    await closeReport(admin, { id: reportId, eventId: event.id, reviewId: null, explanation }, closureNote);
    await member.reload();
    await expect(member.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    expect(eventIn(await readState(member), event.id)).toMatchObject({ id: event.id, status: "OPEN" });
    expect(await logFor(admin, event.id, "TAKE_DOWN_EVENT")).toEqual([]);
    await expectAudit(admin, { id: reportId, type: "REPORT" }, "HANDLE_REPORT", "更新檢舉案件 · 檢舉案件", closureNote);
  });

  await test.step("一般會員無法查詢治理目標或下架，Admin 缺原因及未確認亦遭拒", async () => {
    await denyPage(member, "events");
    await denied(member, "GET", "/api/admin/events");
    await denied(member, "POST", "/api/admin/events/lookup", { reference: event.id });
    await denied(member, "POST", takeDown, governance(reason));
    expect(await api(admin, "POST", "/api/admin/events/lookup", 200, { reference: event.id }))
      .toMatchObject({ status: "OPEN" });
    expect(registrationIn(await readState(member), registrationId)).toEqual(original);
    expect(await api(admin, "POST", takeDown, 422, governance("")))
      .toMatchObject({ message: "管理原因須為 1～1,000 字" });
    expect(await api(admin, "POST", takeDown, 422, { reason, confirmed: false }))
      .toMatchObject({ message: "請確認管理處置" });
    expect(await logFor(admin, event.id, "TAKE_DOWN_EVENT")).toEqual([]);
  });

  await test.step("確認下架、重載管理結果與稽核，會員詳情停止公開", async () => {
    await admin.goto("/#/admin/events");
    const row = admin.getByRole("row").filter({ hasText: event.title });
    await button(row, "管理活動").click();
    await expect(admin.getByLabel("管理原因（1～1,000 字）")).toBeVisible();
    await expect(button(admin, "下架活動")).toBeDisabled();
    await admin.getByLabel("管理原因（1～1,000 字）").fill(reason);
    await button(admin, "下架活動").click();
    const confirmation = dialog(admin, "確認下架活動");
    await expect(confirmation).toContainText(event.title);
    await expect(confirmation).toContainText(reason);
    await expect(confirmation).toContainText("下架後停止報名、審核、遞補與簽到");
    expect(eventIn(await readState(member), event.id)?.status).toBe("OPEN");
    await submitThroughUI(admin, takeDown, "POST", 200, () => button(confirmation, "確認執行").click());
    await expect(confirmation).toHaveCount(0);
    await admin.reload();
    await expect(row).toContainText("已下架");
    const listed = await api(admin, "GET", "/api/admin/events", 200);
    expect(listed.events.find((item) => item.id === event.id)).toMatchObject({
      status: "TAKEN_DOWN", takedownReason: "OTHER_VIOLATION",
    });
    await expectAudit(admin, { id: event.id, type: "EVENT" }, "TAKE_DOWN_EVENT", "下架活動 · 活動", reason);
    await member.goto(eventRoute(event.id));
    await member.reload();
    await expect(member.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    const notices = (await api(member, "GET", "/api/notifications", 200)).notifications
      .filter((notice) => notice.eventId === event.id && notice.title === "活動已下架");
    expect(notices).toHaveLength(1);
    expect(notices[0].body).not.toContain(reason);
  });

  await test.step("主辦和參與者重載後皆可查原報名，並保留 ID、時間及狀態", async () => {
    const ownerRecord = registrationIn(await readState(owner), registrationId);
    expect(ownerRecord).toMatchObject({ id: original.id, appliedAt: original.appliedAt, status: original.status });
    await member.goto("/#/registrations");
    await member.reload();
    const history = registrationIn(await readState(member), registrationId);
    expect.soft(history, "下架後參與者的 /api/state 應保留同一筆報名").toMatchObject({
      id: original.id, eventId: event.id, appliedAt: original.appliedAt, status: original.status,
    });
    const card = titledArticle(member, "活動已下架");
    await expect.soft(card.getByText("已核准", { exact: true }), "下架後參與者應仍可查核准報名").toBeVisible();
  });
});

test("AT-08 停用用過的活動分類與檢舉原因，歷史保留且新操作遭拒", async ({ actor }) => {
  const owner = await actor("luffy");
  const member = await actor("nami");
  const admin = await actor("sanji", "ADMIN");
  const suffix = randomUUID().slice(0, 8);
  const category = { name: `驗收分類 ${suffix}`, active: true, targets: [] };
  const reason = { name: `驗收原因 ${suffix}`, active: true, targets: ["EVENT", "REVIEW"] };
  const { id: categoryId } = await api(admin, "POST", "/api/admin/options/categories", 201, category);
  const { id: reasonId } = await api(admin, "POST", "/api/admin/options/reasons", 201, reason);
  const categoryPath = `/api/admin/options/categories/${categoryId}`;
  const reasonPath = `/api/admin/options/reasons/${reasonId}`;
  const event = await createEvent(owner, "選項歷史", categoryId);
  const newEvent = await createEvent(owner, "新檢舉對照");
  const explanation = `保留原因的舊紀錄 ${event.title}`;
  await member.goto(eventRoute(event.id));
  await button(member, "檢舉活動").click();
  const reportId = await submitReport(member, dialog(member, "檢舉活動"), reasonId, explanation);

  await test.step("一般會員停用選項遭拒，Admin 從維護介面停用兩筆選項", async () => {
    await denyPage(member, "options");
    await denied(member, "PATCH", categoryPath, { ...category, active: false });
    await denied(member, "PATCH", reasonPath, { ...reason, active: false });
    const options = await api(member, "GET", "/api/options", 200);
    expect(options.categories.find((item) => item.id === categoryId)).toMatchObject({ active: true });
    expect(options.reasons.find((item) => item.id === reasonId)).toMatchObject({ active: true });
    expect(await logFor(admin, categoryId, "UPDATE_OPTION")).toEqual([]);
    expect(await logFor(admin, reasonId, "UPDATE_OPTION")).toEqual([]);

    for (const [kind, option, path] of [["categories", category, categoryPath], ["reasons", reason, reasonPath]]) {
      await admin.goto("/#/admin/options");
      await admin.getByLabel("選項類型", { exact: true }).selectOption(kind);
      const card = titledArticle(admin, option.name);
      await button(card, "編輯選項").click();
      const form = dialog(admin, "編輯選項");
      await form.getByLabel("啟用選項", { exact: true }).uncheck();
      await submitThroughUI(admin, path, "PATCH", 200, () => button(form, "儲存選項").click());
      await expect(admin.getByText("選項已儲存", { exact: true })).toBeVisible();
      await admin.reload();
      await admin.getByLabel("選項類型", { exact: true }).selectOption(kind);
      await expect(card).toContainText("已停用");
    }
  });

  await test.step("重載歷史保留同一分類及檢舉原因，新建活動與檢舉不能選用", async () => {
    await admin.goto("/#/admin/reports");
    await admin.reload();
    await expect(caseCard(admin, explanation)).toContainText(`${reason.name}（已停用）`);
    expect(await reportRecord(admin, reportId)).toMatchObject({ reasonId, reasonName: reason.name, reasonActive: false });
    await owner.goto(`/#/edit/${event.id}`);
    await owner.reload();
    await expect(owner.getByRole("checkbox", { name: `${category.name}（已停用）`, exact: true })).toBeChecked();
    expect(eventIn(await readState(owner), event.id)?.categories).toContain(categoryId);
    await owner.goto("/#/create");
    await expect(owner.getByRole("checkbox", { name: "戶外", exact: true })).toBeVisible();
    await expect(owner.getByRole("checkbox", { name: new RegExp(category.name) })).toHaveCount(0);
    const rejectedTitle = `AT-08 拒絕停用分類 ${suffix}`;
    expect(await api(owner, "POST", "/api/events", 422, { values: { ...event.values, title: rejectedTitle }, publish: true }))
      .toMatchObject({ fields: { categories: "請選擇 1～3 個有效的活動分類" } });
    expect((await readState(owner)).events.some((item) => item.title === rejectedTitle)).toBe(false);

    await member.goto(eventRoute(newEvent.id));
    await member.reload();
    await button(member, "檢舉活動").click();
    const report = dialog(member, "檢舉活動");
    const choices = report.getByLabel("檢舉原因", { exact: true });
    await expect(choices.locator('option[value="RR-001"]')).toHaveCount(1);
    await expect(choices.getByRole("option", { name: reason.name, exact: true })).toHaveCount(0);
    const request = { eventId: newEvent.id, explanation: "驗證不可使用已停用原因" };
    expect(await api(member, "POST", "/api/reports", 422, { ...request, reasonId }))
      .toMatchObject({ message: "請選擇有效的檢舉原因" });
    expect(await api(member, "POST", "/api/reports", 422, { ...request, reasonId: "" }))
      .toMatchObject({ message: "請選擇有效的檢舉原因" });
    expect((await api(admin, "GET", reportsPath, 200)).reports.some((report) => report.eventId === newEvent.id)).toBe(false);
    await expectAudit(admin, { id: categoryId, type: "CATEGORY" }, "UPDATE_OPTION", "修改選項 · 活動分類", "維護活動分類");
    await expectAudit(admin, { id: reasonId, type: "REPORT_REASON" }, "UPDATE_OPTION", "修改選項 · 檢舉原因", "維護檢舉原因");
  });
});

test("AT-08 只有 Admin 可確認更正會員資料，重載後保留去敏稽核", async ({ actor }) => {
  const admin = await actor("sanji", "ADMIN");
  const member = await actor("nami");
  const target = await actor("zoro");
  const lookup = "/api/admin/members/lookup";
  const path = "/api/admin/members/zoro";
  const original = await api(admin, "POST", lookup, 200, { reference: "zoro@example.com" });
  const birthday = original.birthday === "1995-02-28" ? "1996-02-29" : "1995-02-28";
  const reason = "會員確認出生日期初次登錄錯誤";
  const loadMember = async () => {
    const section = admin.getByRole("region", { name: "會員資料更正", exact: true });
    await section.getByLabel("完整 Email 或會員 ID", { exact: true }).fill("zoro@example.com");
    await submitThroughUI(admin, lookup, "POST", 200, () => button(section, "查詢會員").click());
    return section;
  };

  await test.step("一般會員無管理入口或資料寫入權，Admin 缺少原因或確認亦被拒絕", async () => {
    await denyPage(member, "members");
    await denied(member, "GET", "/api/admin/members");
    await denied(member, "POST", lookup, { reference: "zoro" });
    await denied(member, "PATCH", path, { birthday, ...governance(reason) });
    await denyPage(member, "audit");
    await denied(member, "GET", auditPath);
    expect(await api(admin, "PATCH", path, 422, { birthday, ...governance("") }))
      .toMatchObject({ message: "更正原因須為 1～500 字" });
    expect(await api(admin, "PATCH", path, 422, { birthday, reason, confirmed: false }))
      .toMatchObject({ message: "請確認更正內容" });
    expect(await api(admin, "POST", lookup, 200, { reference: "zoro" })).toEqual(original);
    expect(await logFor(admin, "zoro", "CORRECT_MEMBER")).toEqual([]);
  });

  await test.step("Admin 核對目標、生日及原因後確認，重載與本人查詢一致", async () => {
    await admin.goto("/#/admin/members");
    const section = await loadMember();
    await section.getByLabel("生日", { exact: true }).fill(birthday);
    await expect(button(section, "確認更正內容")).toBeDisabled();
    await section.getByLabel("更正原因（1～500 字）").fill(reason);
    await button(section, "確認更正內容").click();
    const confirmation = dialog(admin, "確認會員資料更正");
    for (const value of [original.nickname, original.id, birthday, reason]) await expect(confirmation).toContainText(value);
    expect((await readState(target)).user.birthday).toBe(original.birthday);
    expect(await submitThroughUI(admin, path, "PATCH", 200, () => button(confirmation, "確認並儲存").click()))
      .toEqual({ ...original, birthday });
    await expect(admin.getByText("會員資料已更正", { exact: true })).toBeVisible();
    await admin.reload();
    const reloaded = await loadMember();
    await expect(reloaded.getByLabel("生日", { exact: true })).toHaveValue(birthday);
    await expect(reloaded.getByLabel("性別", { exact: true })).toHaveValue(original.gender);
    await target.goto("/#/profile");
    await target.reload();
    expect((await readState(target)).user).toMatchObject({
      id: original.id, birthday, gender: original.gender, active: true, verified: true, role: "USER",
    });
    const entry = await expectAudit(admin, { id: "zoro", type: "USER" }, "CORRECT_MEMBER", "更正會員資料 · 會員", reason);
    expect(JSON.parse(fixture("correction-audit", entry.id))).toEqual({
      before_state: null, after_state: { changedFields: ["birthday"] },
    });
    for (const privateValue of [original.birthday, birthday, "zoro@example.com"]) {
      expect(JSON.stringify(entry)).not.toContain(privateValue);
    }
  });
});

async function publishPublicEvent(owner) {
  const { serverTime } = await readState(owner);
  const suffix = randomUUID().slice(0, 8);
  const title = `AT-08 公開活動 ${suffix}`;
  const description = `活動介紹 ${suffix}`;
  const location = `活動地點 ${suffix}`;
  const start = serverTime + 5 * day;
  await owner.goto("/#/create");
  await owner.getByLabel("活動名稱 *").fill(title);
  await owner.getByLabel("活動介紹 *").fill(description);
  await owner.getByLabel("活動類型 *").selectOption("SOCIAL");
  await owner.getByLabel("存取模式 *").selectOption("PUBLIC");
  await owner.getByRole("checkbox", { name: "聚會", exact: true }).check();
  await owner.getByLabel("活動地區 *").selectOption("臺北市");
  await owner.getByLabel("活動地點 *").fill(location);
  await owner.getByLabel("活動開始 *").fill(taipeiDateTime(start));
  await owner.getByLabel("活動結束 *").fill(taipeiDateTime(start + 2 * hour));
  await owner.getByLabel("報名開始 *").fill(taipeiDateTime(serverTime - day));
  await owner.getByLabel("報名截止 *").fill(taipeiDateTime(start - 3 * hour));
  await owner.getByLabel("人數上限 *").fill("4");
  await owner.getByLabel("審核方式 *").selectOption("AUTO");
  await owner.getByRole("button", { name: "確認發布資訊" }).click();
  const { id } = await submitThroughUI(owner, "/api/events", "POST", 201, () =>
    owner.getByRole("button", { name: "確認資訊並發布" }).click());
  return { id, title, description, location };
}

test("AT-08-01｜下架後仍可唯讀查看本人的已核准報名", async ({ actor, page: guest }) => {
  const owner = await actor("luffy");
  const member = await actor("nami");
  const admin = await actor("sanji", "ADMIN");
  const observer = await actor("zoro");

  const event = await publishPublicEvent(owner);
  const registrationId = await apply(member, event, "我要參加", "APPROVED", "你已正式加入這場活動。");
  const before = registrationIn(await readState(member), registrationId);
  expect(before).toMatchObject({
    id: registrationId, eventId: event.id, userId: "nami", status: "APPROVED", appliedAt: expect.any(Number),
  });
  const { id, eventId, userId, status, appliedAt } = before;

  await admin.goto("/#/admin/events");
  await admin.getByLabel("活動 ID", { exact: true }).fill(event.id);
  await button(admin, "查詢管理目標").click();
  await admin.getByLabel("管理原因（1～1,000 字）").fill("行政下架驗收");
  await submitThroughUI(admin, `/api/admin/events/${event.id}/takedown`, "POST", 200, async () => {
    await button(admin, "下架活動").click();
    await button(dialog(admin, "確認下架活動"), "確認執行").click();
  });

  const memberState = await readState(member);
  expect(memberState.registrations.filter((row) => row.eventId === event.id)).toEqual([
    expect.objectContaining({ id, eventId, userId, status, appliedAt }),
  ]);
  expect(eventIn(memberState, event.id)).toBeUndefined();
  expect(JSON.stringify(memberState)).not.toContain(event.description);
  expect(JSON.stringify(memberState)).not.toContain(event.location);
  for (const outsider of [observer, guest]) {
    expect((await readState(outsider)).registrations.some((row) => row.eventId === event.id)).toBe(false);
  }
  const ownerState = await readState(owner);
  expect(eventIn(ownerState, event.id)).toMatchObject({ status: "TAKEN_DOWN" });
  expect(ownerState.registrations.filter((row) => row.eventId === event.id)).toEqual([before]);

  await member.goto("/#/registrations");
  await member.reload();
  await member.getByRole("button", { name: /^已核准/ }).click();
  const history = titledArticle(member, "活動已下架");
  await expect(history.getByText("已核准", { exact: true })).toBeVisible();
  await expect(history.getByText(/^報名時間：/)).toBeVisible();
  await expect(history.getByRole("link")).toHaveCount(0);
  await expect(history.getByRole("button")).toHaveCount(0);
  await member.goto(eventRoute(event.id));
  await expect(member.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
  expect(await api(member, "POST", `/api/registrations/${registrationId}/cancel`, 400, { confirmed: true }))
    .toMatchObject({ message: "活動已取消或下架，報名已關閉" });
});
