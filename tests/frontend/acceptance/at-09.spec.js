import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test as base } from "../playwright.js";
import { applyPath, day, eventRoute, hour, readState, signIn, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

const fixturePath = fileURLToPath(new URL("./ownership_fixture.py", import.meta.url));
const nominationsPath = "/api/ownership-nominations";
const eventAPI = (id) => `/api/admin/events/${id}`;
const memberAPI = (id) => `/api/admin/members/${id}`;
const respondPath = (id) => `${nominationsPath}/${id}/respond`;
const button = (root, name) => root.getByRole("button", { name, exact: true });
const panel = (page) => page.getByRole("region", { name: "帳號與活動治理", exact: true });
const governance = (reason) => ({ reason, confirmed: true });
const confirmation = (nominationId) => ({ nominationId, confirmed: true });
const eventOf = (state, id) => state.events.find((item) => item.id === id);
const rowOf = (state, id) => state.registrations.find((item) => item.id === id);

function fixture(...args) {
  return execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], { encoding: "utf8" });
}

const evidence = (event) => JSON.parse(fixture("event", event.id));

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
        await api(page, "POST", "/api/auth/login", 200, { email: `${account}@example.com`, password: DEMO_PASSWORD });
        expect((await readState(page)).user.role).toBe(role);
        return page;
      });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

test.beforeAll(({ browser }) => {
  fixture("prepare");
  console.log(`Chromium ${browser.version()}`);
});

async function createEvent(owner, label, { publish = true, visibility = "PUBLIC", capacity = 6 } = {}) {
  const { serverTime } = await readState(owner);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-09 ${label} ${randomUUID().slice(0, 8)}`,
    description: "驗收治理活動的受限詳情及主辦權移轉。",
    location: "只供合法成員存取的驗收場地", region: "臺北市", type: "SOCIAL", categories: ["CAT-006"],
    visibility, approvalMode: "AUTO", capacity: visibility === "INVITATION_ONLY" ? "" : String(capacity),
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await api(owner, "POST", "/api/events", 201, { values, publish });
  return { id, title: values.title, values };
}

async function register(member, event, status = "APPROVED") {
  const result = await api(member, "POST", applyPath(event.id), 201, {});
  expect(result.status).toBe(status);
  return result.id;
}

const lookupEvent = (admin, event) => api(admin, "POST", "/api/admin/events/lookup", 200, { reference: event.id });
const lookupMember = (admin, id) => api(admin, "GET", `${memberAPI(id)}/governance`, 200);

async function openGovernance(admin, kind, id) {
  await admin.goto(`/#/admin/${kind === "event" ? "events" : "members"}`);
  const form = panel(admin);
  await form.getByLabel(kind === "event" ? "活動 ID" : "治理會員完整 Email 或 ID", { exact: true }).fill(id);
  const path = kind === "event" ? "/api/admin/events/lookup" : `${memberAPI(id)}/governance`;
  await submitThroughUI(admin, path, kind === "event" ? "POST" : "GET", 200, () => button(form, "查詢管理目標").click());
  await expect(form.getByLabel("管理原因（1～1,000 字）")).toBeVisible();
  return form;
}

async function execute(admin, label, dialogName, path, status, ...contents) {
  await button(panel(admin), label).click();
  const dialog = admin.getByRole("dialog", { name: dialogName, exact: true });
  for (const content of contents) await expect(dialog).toContainText(content);
  const result = await submitThroughUI(admin, path, "POST", status, () => button(dialog, "確認執行").click());
  if (status < 400) {
    await expect(dialog).toHaveCount(0);
  } else {
    await expect(dialog.getByText(result.message, { exact: true })).toBeVisible();
  }
  return result;
}

async function governMember(admin, id, action, label, reason) {
  await panel(admin).getByLabel("管理原因（1～1,000 字）").fill(reason);
  return execute(admin, label, `確認${label}`, `${memberAPI(id)}/${action}`, 200, id, reason);
}

async function nominate(admin, event, id, basis, reason) {
  const form = panel(admin);
  await form.getByLabel("交接依據", { exact: true }).selectOption(basis);
  await form.getByLabel("接任候選人", { exact: true }).selectOption(id);
  await form.getByLabel("管理原因（1～1,000 字）").fill(reason);
  const result = await execute(admin, "提名接任主辦", "確認提名接任主辦", `${eventAPI(event.id)}/nominations`,
    201, event.title, reason, "候選人會收到接任提名");
  expect(result).toMatchObject({ candidateId: id, eventId: event.id, status: "PENDING", basis, reason });
  return result;
}

async function respond(candidate, event, nomination, accept) {
  await candidate.goto("/#/notifications");
  await candidate.reload();
  const inbox = candidate.getByRole("region", { name: "主辦接任提名", exact: true });
  const row = inbox.getByRole("listitem").filter({ hasText: event.title });
  await expect(row).toContainText("等待本人回覆");
  const result = await submitThroughUI(candidate, respondPath(nomination.id), "POST", 200, () =>
    button(row, accept ? "接受提名" : "拒絕提名").click());
  expect(result).toMatchObject({
    id: nomination.id, eventId: event.id, status: accept ? "ACCEPTED" : "DECLINED", respondedAt: expect.any(Number),
  });
  await expect(row).toContainText(accept ? "已同意，等待移轉" : "已拒絕");
  await candidate.reload();
  await expect(row).toContainText(accept ? "已同意，等待移轉" : "已拒絕");
}

async function transfer(admin, event, status = 200) {
  return execute(admin, "確認主辦權移轉", "確認主辦權移轉", `${eventAPI(event.id)}/transfer`, status,
    event.title, "活動維持原狀態", "請重新確認交接依據仍有效");
}

async function audit(admin, targetId, action) {
  const { logs } = await api(admin, "GET", "/api/admin/audit", 200);
  return logs.filter((log) => log.targetId === targetId && log.action === action);
}

async function expectAudit(admin, targetId, action, actorId, summary, targetType = "EVENT") {
  const successful = (await audit(admin, targetId, action)).filter((log) => log.outcome === "SUCCESS");
  expect(successful).toEqual([expect.objectContaining({
    actorId, targetId, targetType, action, summary, occurredAt: expect.any(Number),
  })]);
}

async function expectNoTransfer(admin, event, ownerId, status) {
  expect(await lookupEvent(admin, event)).toMatchObject({ ownerId, status });
  const snapshot = evidence(event);
  expect(snapshot.transfers).toEqual([]);
  expect(snapshot.notices.filter((note) => ["主辦權已移轉", "活動已重新開啟"].includes(note.title))).toEqual([]);
  expect((await audit(admin, event.id, "TRANSFER_OWNER")).filter((log) => log.outcome === "SUCCESS")).toEqual([]);
}

function expectNominationNotice(event, nomination, candidateId) {
  const notices = evidence(event).notices.filter((note) => note.nominationId === nomination.id);
  expect(notices).toEqual([expect.objectContaining({ userId: candidateId, title: "主辦接任提名", eventId: null })]);
  expect(notices[0].body).not.toContain(nomination.reason);
}

function expectTransferRecords(event, before, fromOwner, toOwner, recipients) {
  const after = evidence(event);
  expect(after.event).toEqual({ ...before.event, ownerId: toOwner });
  expect(after.transfers).toEqual([{
    fromOwner, toOwner, adminId: "sanji", transferredAt: expect.any(String), outcome: "SUCCESS",
  }]);
  const notices = after.notices.filter((note) => note.title === "主辦權已移轉");
  expect(notices.map((note) => note.userId)).toEqual([...recipients].sort());
  expect(after.notices.filter((note) => note.title === "活動已重新開啟")).toEqual([]);
  return after;
}

test("AT-09 下架全部未結束活動後始能停權，解停保留取消歷史", async ({ actor }) => {
  const owner = await actor("at09-owner");
  const otherOwner = await actor("luffy");
  const member = await actor("nami");
  const admin = await actor("sanji", "ADMIN");
  const published = await createEvent(owner, "停權前公開活動");
  const draft = await createEvent(owner, "停權前草稿", { publish: false });
  const approvedEvent = await createEvent(otherOwner, "停權者已核准");
  const waitingEvent = await createEvent(otherOwner, "停權者候補", { capacity: 1 });
  await register(member, published);
  await register(member, waitingEvent);
  const approved = await register(owner, approvedEvent);
  const waiting = await register(owner, waitingEvent, "WAITLISTED");
  const preparationReason = "測試先處理主辦全部未結束活動";
  const suspendReason = "測試具體停權原因";
  const restoreReason = "驗收查核完成後恢復帳號";
  const target = "at09-owner";

  await test.step("檢查公開活動與草稿，直接停權遭拒，先確認下架全部", async () => {
    const form = await openGovernance(admin, "member", target);
    const before = await lookupMember(admin, target);
    expect(before.status).toBe("ACTIVE");
    expect(before.requiredEvents.map(({ id }) => id).sort()).toEqual([draft.id, published.id].sort());
    await expect(form).toContainText(published.title);
    await expect(form).toContainText(draft.title);
    await form.getByLabel("管理原因（1～1,000 字）").fill(suspendReason);
    await expect(button(form, "停權會員")).toBeDisabled();
    expect(await api(admin, "POST", `${memberAPI(target)}/suspend`, 409, governance(suspendReason)))
      .toMatchObject({ message: "請先下架此 Owner 的所有未結束活動" });
    expect(await lookupMember(admin, target)).toEqual(before);
    expect(await governMember(admin, target, "prepare-suspension", "停權前：下架全部未結束活動", preparationReason))
      .toEqual({ takenDown: 2 });
    expect(await lookupMember(admin, target)).toMatchObject({ status: "ACTIVE", requiredEvents: [] });
    for (const event of [published, draft]) {
      expect(await lookupEvent(admin, event)).toMatchObject({ ownerId: target, status: "TAKEN_DOWN", takedownReason: "OWNER_SUSPENDED" });
      await expectAudit(admin, event.id, "TAKE_DOWN_EVENT", "sanji", preparationReason);
    }
    // AT-08-01 tracks the participant history of the taken-down activity itself.
    // AT-09 verifies this member's registrations on other, still visible activities.
    const notes = (await api(member, "GET", "/api/notifications", 200)).notifications
      .filter((note) => note.eventId === published.id && note.title === "活動已下架");
    expect(notes).toHaveLength(1);
    expect(notes[0].body).not.toMatch(new RegExp(`停權|${preparationReason}|${suspendReason}`));
    expect(evidence(published).notices.filter(({ title }) => title === "活動已下架").map(({ userId }) => userId))
      .toEqual([target, "nami"]);
  });

  await test.step("確認停權會撤銷登入並取消未開始活動的核准與候補", async () => {
    expect(await governMember(admin, target, "suspend", "停權會員", suspendReason)).toEqual({ id: target, status: "SUSPENDED" });
    expect((await readState(owner)).user).toBeNull();
    await api(owner, "POST", "/api/events", 401, { values: published.values, publish: false });
    await api(owner, "POST", "/api/auth/login", 403, { email: `${target}@example.com`, password: DEMO_PASSWORD });
    await owner.goto("/#/registrations");
    await owner.reload();
    await expect(owner.getByRole("heading", { name: "登入，讓相遇開始", exact: true })).toBeVisible();
    const hostView = await readState(otherOwner);
    for (const id of [approved, waiting]) {
      expect(rowOf(hostView, id)).toMatchObject({ id, status: "CANCELLED", closedResult: "ACCOUNT_SUSPENDED" });
    }
    await expectAudit(admin, target, "SUSPEND_MEMBER", "sanji", suspendReason, "USER");
    await expectNoTransfer(admin, published, target, "TAKEN_DOWN");
  });

  await test.step("恢復帳號後重載，原報名仍取消，主辦活動仍下架", async () => {
    expect(await governMember(admin, target, "restore", "恢復帳號", restoreReason)).toEqual({ id: target, status: "ACTIVE" });
    await signIn(owner, target);
    await owner.goto("/#/registrations");
    await owner.reload();
    for (const event of [approvedEvent, waitingEvent]) {
      await expect(titledArticle(owner, event.title)).toContainText("解停不會恢復此報名");
    }
    const restored = await readState(owner);
    for (const id of [approved, waiting]) {
      expect(rowOf(restored, id)).toMatchObject({ id, status: "CANCELLED", closedResult: "ACCOUNT_SUSPENDED" });
    }
    expect(restored.notifications.filter((note) => note.title === "帳號已停權")).toHaveLength(1);
    expect(restored.notifications.filter((note) => note.title === "帳號已恢復")).toHaveLength(1);
    for (const event of [published, draft]) await expectNoTransfer(admin, event, target, "TAKEN_DOWN");
    await expectAudit(admin, target, "RESTORE_MEMBER", "sanji", restoreReason, "USER");
  });
});

test("AT-09 下架活動由在任共辦本人同意後移轉，狀態與原時程保留", async ({ actor }) => {
  const owner = await actor("at09-transfer");
  const candidate = await actor("zoro");
  const member = await actor("luffy");
  const admin = await actor("sanji", "ADMIN");
  const event = await createEvent(owner, "下架後共辦接任");
  const memberRegistration = await register(member, event);
  for (const userId of ["zoro", "nami"]) {
    await api(owner, "POST", `/api/events/${event.id}/cohosts`, 201, { userId, confirmed: true });
  }
  const reason = "現任主辦停權，由既有共辦接任";
  await openGovernance(admin, "member", "at09-transfer");
  await governMember(admin, "at09-transfer", "prepare-suspension", "停權前：下架全部未結束活動", "交接前先下架原主辦活動");
  await governMember(admin, "at09-transfer", "suspend", "停權會員", "交接依據為原主辦已停權");
  await expectNoTransfer(admin, event, "at09-transfer", "TAKEN_DOWN");
  const before = evidence(event);

  let nomination;
  await test.step("有在任共辦時只列合格共辦，未同意不可移轉且提名只送本人", async () => {
    const form = await openGovernance(admin, "event", event.id);
    const eligible = form.getByLabel("接任候選人", { exact: true });
    await expect(eligible.locator('option[value="zoro"]')).toHaveCount(1);
    await expect(eligible.locator('option[value="nami"]')).toHaveCount(1);
    await expect(eligible.locator('option[value="luffy"]')).toHaveCount(0);
    expect(await api(admin, "POST", `${eventAPI(event.id)}/nominations`, 409,
      { successorId: "luffy", basis: "OWNER_SUSPENDED", ...governance(reason) }))
      .toMatchObject({ message: "候選人不符合接任資格，請重新選擇" });
    nomination = await nominate(admin, event, "zoro", "OWNER_SUSPENDED", reason);
    await expect(form).toContainText("等待本人回覆");
    await expect(button(form, "確認主辦權移轉")).toHaveCount(0);
    await api(admin, "POST", `${eventAPI(event.id)}/transfer`, 409, confirmation(nomination.id));
    await expectNoTransfer(admin, event, "at09-transfer", "TAKEN_DOWN");
    expectNominationNotice(event, nomination, "zoro");
    await api(member, "POST", respondPath(nomination.id), 404, { accept: true });
  });

  await test.step("共辦同意並確認交接，留存移轉稽核，活動保持下架", async () => {
    await respond(candidate, event, nomination, true);
    await openGovernance(admin, "event", event.id);
    expect(await transfer(admin, event)).toEqual({ id: event.id, ownerId: "zoro", status: "TAKEN_DOWN" });
    await admin.reload();
    const form = await openGovernance(admin, "event", event.id);
    await expect(form.getByText(/^現任主辦：(索隆|zoro)$/)).toBeVisible();
    await expect(form).toContainText("已完成移轉");
    expect(await lookupEvent(admin, event)).toMatchObject({ id: event.id, ownerId: "zoro", status: "TAKEN_DOWN", endAt: expect.any(Number) });
    const candidateState = await readState(candidate);
    expect(eventOf(candidateState, event.id)).toMatchObject({
      ownerId: "zoro", createdBy: "at09-transfer", cohostIds: ["nami"], status: "TAKEN_DOWN",
    });
    expect(rowOf(candidateState, memberRegistration)).toMatchObject({ id: memberRegistration, status: "APPROVED" });
    const after = expectTransferRecords(event, before, "at09-transfer", "zoro", ["at09-transfer", "nami", "zoro"]);
    expect(after.cohosts).toEqual([{ userId: "nami", active: 1 }, { userId: "zoro", active: 0 }]);
    expect(after.notices.filter((note) => note.title === "主辦權已移轉").every((note) => !note.body.includes(reason))).toBe(true);
    await expectAudit(admin, event.id, "NOMINATE_OWNER", "sanji", reason);
    await expectAudit(admin, event.id, "RESPOND_OWNERSHIP_NOMINATION", "zoro", "接受接任提名");
    await expectAudit(admin, event.id, "TRANSFER_OWNER", "sanji", reason);
    expect(await audit(admin, event.id, "REOPEN_EVENT")).toEqual([]);
    await admin.goto("/#/admin/audit");
    const success = admin.getByRole("row").filter({ hasText: event.id }).filter({ hasText: "移轉主辦權 · 活動" })
      .filter({ has: admin.getByRole("cell", { name: reason, exact: true }) });
    await expect(success).toBeVisible();
  });
});

test("AT-09 未下架指定名單活動可由合格會員接任，提名期間保護詳情", async ({ actor }) => {
  const owner = await actor("luffy");
  const candidate = await actor("nami");
  const outsider = await actor("zoro");
  const admin = await actor("sanji", "ADMIN");
  const event = await createEvent(owner, "未下架指定名單", { visibility: "INVITATION_ONLY" });
  const reason = "現任主辦已明確同意交接，驗證資料限管理端";
  const before = evidence(event);
  await openGovernance(admin, "event", event.id);
  expect(await lookupEvent(admin, event)).toMatchObject({ status: "OPEN", hasCohosts: false });
  const nomination = await nominate(admin, event, "nami", "OWNER_CONSENT", reason);

  await test.step("非候選人無提名資訊與回覆權，候選人僅取得回覆所需資料", async () => {
    expectNominationNotice(event, nomination, "nami");
    expect((await api(outsider, "GET", nominationsPath, 200)).nominations.some(({ id }) => id === nomination.id)).toBe(false);
    await api(outsider, "POST", respondPath(nomination.id), 404, { accept: true });
    await api(outsider, "POST", `${eventAPI(event.id)}/transfer`, 403, confirmation(nomination.id));
    const entries = (await api(candidate, "GET", nominationsPath, 200)).nominations;
    expect(entries.find(({ id }) => id === nomination.id)).toEqual({
      id: nomination.id, eventId: event.id, title: event.title, status: "PENDING",
      createdAt: expect.any(Number), respondedAt: null,
    });
    await candidate.goto(eventRoute(event.id));
    await candidate.reload();
    await expect(candidate.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    expect(eventOf(await readState(candidate), event.id)).toBeUndefined();
    await respond(candidate, event, nomination, true);
    await expectNoTransfer(admin, event, "luffy", "OPEN");
    expect(eventOf(await readState(candidate), event.id)).toBeUndefined();
  });

  await test.step("Admin 分開確認移轉後才取得主辦權，保留原狀態與存取模式", async () => {
    await openGovernance(admin, "event", event.id);
    expect(await transfer(admin, event)).toEqual({ id: event.id, ownerId: "nami", status: "OPEN" });
    await candidate.goto(`/#/hosting/${event.id}`);
    await candidate.reload();
    await expect(candidate.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    expect(eventOf(await readState(candidate), event.id)).toMatchObject({
      ownerId: "nami", createdBy: "luffy", status: "OPEN", visibility: "INVITATION_ONLY", cohostIds: [],
    });
    expect(eventOf(await readState(outsider), event.id)).toBeUndefined();
    expectTransferRecords(event, before, "luffy", "nami", ["luffy", "nami"]);
    await expectAudit(admin, event.id, "TRANSFER_OWNER", "sanji", reason);
  });
});

test("AT-09 候選人拒絕或同意後取得同場報名，移轉遭拒且無成功通知", async ({ actor }) => {
  const owner = await actor("luffy");
  const declining = await actor("nami");
  const accepting = await actor("zoro");
  const admin = await actor("sanji", "ADMIN");
  const event = await createEvent(owner, "拒絕及資格重驗");

  await test.step("候選人拒絕後，Admin 不能用舊提名移轉", async () => {
    const form = await openGovernance(admin, "event", event.id);
    const declined = await nominate(admin, event, "nami", "OWNER_CONSENT", "現任主辦同意提名第一位候選人");
    await respond(declining, event, declined, false);
    await openGovernance(admin, "event", event.id);
    await expect(form).toContainText("已拒絕");
    await expect(button(form, "確認主辦權移轉")).toHaveCount(0);
    await api(admin, "POST", `${eventAPI(event.id)}/transfer`, 409, confirmation(declined.id));
    await api(declining, "POST", respondPath(declined.id), 409, { accept: true });
    await expectNoTransfer(admin, event, "luffy", "OPEN");
  });

  await test.step("同意後資格改變，舊頁送出的移轉仍遭拒，保留原 Owner 與報名", async () => {
    const accepted = await nominate(admin, event, "zoro", "OWNER_CONSENT", "現任主辦同意提名第二位候選人");
    await respond(accepting, event, accepted, true);
    await openGovernance(admin, "event", event.id);
    await expect(button(panel(admin), "確認主辦權移轉")).toBeEnabled();
    const registered = await register(accepting, event);
    expect(await transfer(admin, event, 409)).toMatchObject({ message: "候選人資格已變更，請重新確認接任人選" });
    await admin.reload();
    await openGovernance(admin, "event", event.id);
    await expect(panel(admin).getByLabel("接任候選人", { exact: true }).locator('option[value="zoro"]')).toHaveCount(0);
    expect(await lookupEvent(admin, event)).toMatchObject({
      nominations: expect.arrayContaining([expect.objectContaining({ id: accepted.id, status: "ACCEPTED" })]),
    });
    expect(rowOf(await readState(accepting), registered)).toMatchObject({ status: "APPROVED" });
    expect((await audit(admin, event.id, "TRANSFER_OWNER")).some((log) => log.outcome === "FAILED")).toBe(true);
    await expectNoTransfer(admin, event, "luffy", "OPEN");
  });
});
