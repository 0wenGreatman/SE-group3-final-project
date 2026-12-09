import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test as base } from "../playwright.js";
import { applyPath, day, eventRoute, hour, readState, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

const fixturePath = fileURLToPath(new URL("./reopen_fixture.py", import.meta.url));
const eventAdmin = (id) => `/api/admin/events/${id}`;
const reopenPath = (id) => `${eventAdmin(id)}/reopen`;
const respondPath = (id) => `/api/ownership-nominations/${id}/respond`;
const button = (root, name) => root.getByRole("button", { name, exact: true });
const dialog = (page, name) => page.getByRole("dialog", { name, exact: true });
const panel = (page) => page.getByRole("region", { name: "帳號與活動治理", exact: true });
const reasonField = (page) => panel(page).getByLabel("管理原因（1～1,000 字）");
const resolutionField = (page) => panel(page).getByLabel("復開判定", { exact: true });
const eventOf = (state, id) => state.events.find((item) => item.id === id);
const registrationOf = (state, id) => state.registrations.find((item) => item.id === id);
const confirmed = (reason) => ({ reason, confirmed: true });
const showEnded = "活動已到原訂結束時間。";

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
      await use(async (id, role = "USER") => {
        const context = await browser.newContext({ baseURL });
        contexts.push(context);
        const page = await context.newPage();
        page.setDefaultTimeout(20_000);
        await api(page, "POST", "/api/auth/login", 200, { email: `${id}@example.com`, password: DEMO_PASSWORD });
        expect((await readState(page)).user).toMatchObject({ id, role });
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

async function publish(owner) {
  const { serverTime } = await readState(owner);
  const title = `AT-10 主辦交接 ${randomUUID().slice(0, 8)}`;
  const start = serverTime + 5 * day;
  await owner.goto("/#/create");
  await owner.getByLabel("活動名稱 *").fill(title);
  await owner.getByLabel("活動介紹 *").fill("僅限具備存取權的會員查看。");
  await owner.getByLabel("活動類型 *").selectOption("SOCIAL");
  await owner.getByLabel("存取模式 *").selectOption("INVITATION_ONLY");
  await owner.getByRole("checkbox", { name: "聚會", exact: true }).check();
  await owner.getByLabel("活動地區 *").selectOption("臺北市");
  await owner.getByLabel("活動地點 *").fill("未公開地點");
  await owner.getByLabel("活動開始 *").fill(taipeiDateTime(start));
  await owner.getByLabel("活動結束 *").fill(taipeiDateTime(start + 2 * hour));
  await owner.getByLabel("報名開始 *").fill(taipeiDateTime(serverTime - day));
  await owner.getByLabel("報名截止 *").fill(taipeiDateTime(start - 3 * hour));
  await owner.getByLabel("審核方式 *").selectOption("AUTO");
  await owner.getByRole("button", { name: "確認發布資訊" }).click();
  const { id } = await submitThroughUI(owner, "/api/events", "POST", 201, () =>
    owner.getByRole("button", { name: "確認資訊並發布" }).click());
  return eventOf(await readState(owner), id);
}

async function createPublicEvent(owner, label, approvalMode = "AUTO") {
  const { serverTime } = await readState(owner);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-10 ${label} ${randomUUID().slice(0, 8)}`,
    description: "驗收獨立復開與原截止時間。",
    location: "驗收場地", region: "臺北市", type: "SOCIAL", categories: ["CAT-006"],
    visibility: "PUBLIC", approvalMode, capacity: "1",
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await api(owner, "POST", "/api/events", 201, { values, publish: true });
  return eventOf(await readState(owner), id);
}

async function register(member, event, status) {
  const result = await api(member, "POST", applyPath(event.id), 201, {});
  expect(result.status).toBe(status);
  return result.id;
}

const lookup = (admin, event) => api(admin, "POST", "/api/admin/events/lookup", 200, { reference: event.id });

async function openGovernance(admin, event) {
  await admin.goto("/#/admin/events");
  await panel(admin).getByLabel("活動 ID", { exact: true }).fill(event.id);
  const result = await submitThroughUI(admin, "/api/admin/events/lookup", "POST", 200,
    () => button(panel(admin), "查詢管理目標").click());
  expect(result.id).toBe(event.id);
  await expect(panel(admin).getByRole("heading", { name: event.title, exact: true })).toBeVisible();
  return result;
}

function adminAction(page, path, label, status = 200) {
  return submitThroughUI(page, path, "POST", status, async () => {
    await button(panel(page), label).click();
    await button(dialog(page, label.startsWith("確認") ? label : `確認${label}`), "確認執行").click();
  });
}

async function takeDown(admin, event, reason) {
  await openGovernance(admin, event);
  await reasonField(admin).fill(reason);
  await adminAction(admin, `${eventAdmin(event.id)}/takedown`, "下架活動");
  await expect(panel(admin)).toContainText("狀態：已下架");
  await expect(panel(admin)).toContainText(reason);
}

async function nominateThroughUI(admin, event, nomineeId, reason) {
  await reasonField(admin).fill(reason);
  await panel(admin).getByLabel("交接依據", { exact: true }).selectOption("OWNER_CONSENT");
  await panel(admin).getByLabel("接任候選人", { exact: true }).selectOption(nomineeId);
  const nomination = await adminAction(admin, `${eventAdmin(event.id)}/nominations`, "提名接任主辦", 201);
  expect(nomination).toMatchObject({ candidateId: nomineeId, status: "PENDING" });
  return nomination;
}

async function reopenThroughUI(admin, event, ownerId, status, resolution, reason, label) {
  const prior = await openGovernance(admin, event);
  expect(prior).toMatchObject({ status: "TAKEN_DOWN", ownerId, ownerEligible: true });
  await reasonField(admin).fill(reason);
  await resolutionField(admin).selectOption(resolution);
  await button(panel(admin), "重新開啟活動").click();
  const confirmation = dialog(admin, "確認重新開啟活動");
  for (const content of [event.title, reason, label, "活動將沿用現任主辦、原訂時程及仍有效的參與資格"]) {
    await expect(confirmation).toContainText(content);
  }
  expect(await lookup(admin, event)).toMatchObject({ status: "TAKEN_DOWN", ownerId });
  const response = await submitThroughUI(admin, reopenPath(event.id), "POST", 200,
    () => button(confirmation, "確認執行").click());
  expect(response).toEqual({ id: event.id, status, ownerId });
  await expect(confirmation).toHaveCount(0);
  await expect(admin.getByText("活動已重新開啟", { exact: true })).toBeVisible();
  await admin.reload();
  const refreshed = await openGovernance(admin, event);
  expect(refreshed).toMatchObject({ id: event.id, ownerId, endAt: prior.endAt, status, takedownReason: null });
}

const reopenNotices = (snapshot) => snapshot.notices.filter(({ title }) => title === "活動已重新開啟");
const successfulReopens = (snapshot) => snapshot.logs.filter(({ action, outcome }) => action === "REOPEN_EVENT" && outcome === "SUCCESS");

function expectCommittedReopen(event, before, status, resolution, reason, recipients) {
  const after = evidence(event);
  expect(after.event).toEqual({ ...before.event, takedownReason: null });
  expect(after.transfers).toEqual(before.transfers);
  expect(reopenNotices(after).map(({ userId }) => userId)).toEqual([...recipients].sort());
  for (const notice of reopenNotices(after)) {
    expect(notice.body).not.toContain(reason);
    expect(notice.body).not.toContain("停權");
  }
  expect(successfulReopens(after)).toEqual([{
    actorId: "nami", action: "REOPEN_EVENT", outcome: "SUCCESS", summary: reason,
    beforeState: { ownerId: before.event.ownerId, status: "TAKEN_DOWN", takedownReason: before.event.takedownReason },
    afterState: { ownerId: before.event.ownerId, status, resolution, reason },
  }]);
  return after;
}

test("AT-10 原處置有誤可由原主辦繼續，通知有效報名者與主辦團隊", async ({ actor }) => {
  const owner = await actor("luffy");
  const approved = await actor("zoro");
  const cohost = await actor("sanji");
  const waiting = await actor("at10-waiting");
  const pending = await actor("at10-pending");
  const admin = await actor("nami", "ADMIN");
  const event = await createPublicEvent(owner, "直接復開", "MANUAL");
  await api(owner, "POST", `/api/events/${event.id}/cohosts`, 201, { userId: "sanji", confirmed: true });
  const approvedId = await register(approved, event, "PENDING");
  const waitingId = await register(waiting, event, "PENDING");
  const pendingId = await register(pending, event, "PENDING");
  for (const [id, status] of [[approvedId, "APPROVED"], [waitingId, "WAITLISTED"]]) {
    expect(await api(owner, "POST", `/api/registrations/${id}/review`, 200, { decision: "APPROVED", reason: "" }))
      .toMatchObject({ status });
  }
  const before = await readState(owner);
  const originalReason = "原先依尚未釐清的活動資訊下架";
  const reopenReason = "人工複核原證據確認下架有誤";
  let takenDown;

  await test.step("原因尚未釐清時保留原處置，缺少有效復開判定送不出", async () => {
    await takeDown(admin, event, originalReason);
    const target = await openGovernance(admin, event);
    await reasonField(admin).fill("原下架原因待複核");
    await expect(resolutionField(admin)).toHaveValue("");
    await expect(button(panel(admin), "重新開啟活動")).toBeDisabled();
    const values = { ...confirmed("原下架原因待複核"), version: target.version };
    for (const decision of [{}, { resolution: "UNRESOLVED" }]) {
      expect(await api(admin, "POST", reopenPath(event.id), 422, { ...values, ...decision }))
        .toMatchObject({ fields: { resolution: expect.any(String) } });
    }
    await api(approved, "POST", reopenPath(event.id), 403, { ...values, resolution: "ORIGINAL_DECISION_INCORRECT" });
    expect(await lookup(admin, event)).toMatchObject({ status: "TAKEN_DOWN", ownerId: "luffy", takedownExplanation: originalReason });
    takenDown = evidence(event);
    expect(takenDown.transfers).toEqual([]);
    expect(successfulReopens(takenDown)).toEqual([]);
    expect(reopenNotices(takenDown)).toEqual([]);
    await cohost.goto(eventRoute(event.id));
    await cohost.reload();
    await expect(cohost.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
  });

  await test.step("Admin 確認原處置有誤後復開，原報名、活動期限與通知受眾可核對", async () => {
    await reopenThroughUI(admin, event, "luffy", "OPEN", "ORIGINAL_DECISION_INCORRECT", reopenReason, "原下架處置有誤");
    const result = await readState(owner);
    const { id, createdBy, startAt, endAt, regStartAt, regEndAt } = event;
    expect(eventOf(result, id)).toMatchObject({ id, createdBy, startAt, endAt, regStartAt, regEndAt, ownerId: "luffy", status: "OPEN" });
    for (const id of [approvedId, waitingId, pendingId]) expect(registrationOf(result, id)).toEqual(registrationOf(before, id));
    await approved.goto("/#/registrations");
    await approved.reload();
    await expect(titledArticle(approved, event.title)).toContainText("已核准");
    const own = await api(approved, "GET", "/api/notifications", 200);
    expect(own.notifications.filter((notice) => notice.eventId === event.id && notice.title === "活動已重新開啟")).toHaveLength(1);
    const after = expectCommittedReopen(event, takenDown, "OPEN", "ORIGINAL_DECISION_INCORRECT", reopenReason,
      ["luffy", "sanji", "zoro", "at10-pending", "at10-waiting"]);
    expect(reopenNotices(after).every(({ body }) => !body.includes(originalReason))).toBe(true);
  });
});

test("AT-10 候選人同意後移轉，原因排除後獨立復開並保留原時程", async ({ actor }) => {
  const admin = await actor("nami", "ADMIN");
  const owner = await actor("luffy");
  const nominee = await actor("zoro");
  const event = await publish(owner);
  const transferReason = "原主辦已同意交接，已核對管理紀錄";
  const reopenReason = "複查確認缺漏資料已補齊";
  let nomination;

  await test.step("下架後提名，候選人本人同意且原指定名單詳情保持受限", async () => {
    await takeDown(admin, event, "治理查核缺漏資料，暫停活動");
    nomination = await nominateThroughUI(admin, event, "zoro", transferReason);
    await nominee.goto(eventRoute(event.id));
    await expect(nominee.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    await nominee.goto("/#/notifications");
    const inbox = nominee.getByRole("region", { name: "主辦接任提名", exact: true });
    const row = inbox.getByRole("listitem").filter({ hasText: event.title });
    await expect(row.getByText(event.title, { exact: true })).toBeVisible();
    await expect(row.getByRole("link")).toHaveCount(0);
    const response = await submitThroughUI(nominee, respondPath(nomination.id), "POST", 200,
      () => button(row, "接受提名").click());
    expect(response.status).toBe("ACCEPTED");
    expect(eventOf(await readState(nominee), event.id)).toBeUndefined();
  });

  await test.step("移轉後重查仍下架，另行判定復開與比對兩次通知及稽核", async () => {
    await openGovernance(admin, event);
    const transferred = await adminAction(admin, `${eventAdmin(event.id)}/transfer`, "確認主辦權移轉");
    expect(transferred).toEqual({ id: event.id, ownerId: "zoro", status: "TAKEN_DOWN" });
    const afterTransfer = evidence(event);
    expect(afterTransfer.transfers).toEqual([{ fromOwner: "luffy", toOwner: "zoro", adminId: "nami", outcome: "SUCCESS" }]);
    expect(reopenNotices(afterTransfer)).toEqual([]);
    expect(await lookup(admin, event)).toMatchObject({ status: "TAKEN_DOWN", ownerId: "zoro" });
    await reopenThroughUI(admin, event, "zoro", "OPEN", "REASON_RESOLVED", reopenReason, "下架原因已排除");

    await nominee.goto(eventRoute(event.id));
    await nominee.reload();
    await expect(nominee.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    const { id, createdBy, startAt, endAt, regStartAt, regEndAt } = event;
    expect(eventOf(await readState(nominee), id)).toMatchObject({
      id, createdBy, startAt, endAt, regStartAt, regEndAt, ownerId: "zoro", status: "OPEN", visibility: "INVITATION_ONLY",
    });
    expect(eventOf(await readState(owner), id)).toBeUndefined();
    const after = expectCommittedReopen(event, afterTransfer, "OPEN", "REASON_RESOLVED", reopenReason, ["zoro"]);
    expect(after.notices.filter(({ title }) => title === "主辦權已移轉").map(({ userId }) => userId))
      .toEqual(["luffy", "zoro"]);
    expect(after.logs.filter(({ action }) => action === "TRANSFER_OWNER")).toEqual([expect.objectContaining({
      actorId: "nami", outcome: "SUCCESS", summary: transferReason,
    })]);
  });
});

test("AT-10 原截止與提前截止持續生效，到期候補不復活", async ({ actor }) => {
  const admin = await actor("nami", "ADMIN");
  const owner = await actor("luffy");
  const approved = await actor("zoro");
  const waiting = await actor("at10-waiting");
  const applicant = await actor("sanji");
  const original = await createPublicEvent(owner, "原截止已達");
  const early = await createPublicEvent(owner, "提前截止");
  const approvedId = await register(approved, early, "APPROVED");
  const waitingId = await register(waiting, early, "WAITLISTED");
  const originalReason = "驗收下架期間跨過原報名截止";
  const earlyReason = "驗收提前截止後重新開啟活動";

  await test.step("下架期間到達原報名截止，復開後仍拒絕新申請", async () => {
    await takeDown(admin, original, "查核期間暫停活動");
    fixture("past-cutoff", original.id);
    const before = evidence(original);
    expect(before.event.earlyClosedAt).toBeNull();
    await reopenThroughUI(admin, original, "luffy", "CLOSED", "REASON_RESOLVED", originalReason, "下架原因已排除");
    expectCommittedReopen(original, before, "CLOSED", "REASON_RESOLVED", originalReason, ["luffy"]);
    await applicant.goto(eventRoute(original.id));
    await applicant.reload();
    await expect(applicant.getByRole("heading", { name: original.title, exact: true })).toBeVisible();
    await expect(button(applicant, "我要參加")).toHaveCount(0);
    expect((await readState(applicant)).events.find(({ id }) => id === original.id)?.status).toBe("CLOSED");
    await api(applicant, "POST", applyPath(original.id), 400, {});
  });

  await test.step("原主辦提前截止，下架後到期候補結案，復開仍維持截止", async () => {
    await owner.goto(`/#/hosting/${early.id}`);
    await owner.reload();
    await button(owner, "提前截止報名").click();
    await button(dialog(owner, "提前截止報名"), "下一步").click();
    await submitThroughUI(owner, `/api/events/${early.id}/close-registration`, "POST", 200,
      () => button(dialog(owner, "確定要提前截止報名？"), "確定截止").click());
    expect(eventOf(await readState(owner), early.id)).toMatchObject({
      status: "CLOSED", regEndAt: early.regEndAt, registrationClosedEarlyAt: expect.any(Number),
    });
    await takeDown(admin, early, "治理複查中");
    const before = evidence(early);
    expect(before.event.earlyClosedAt).toEqual(expect.any(String));
    const { offerId } = JSON.parse(fixture("expired-offer", early.id, waitingId));
    await reopenThroughUI(admin, early, "luffy", "CLOSED", "REASON_RESOLVED", earlyReason, "下架原因已排除");
    const after = expectCommittedReopen(early, before, "CLOSED", "REASON_RESOLVED", earlyReason, ["luffy", "zoro"]);
    const final = await readState(owner);
    expect(registrationOf(final, approvedId)).toMatchObject({ id: approvedId, status: "APPROVED", closedResult: null });
    expect(registrationOf(final, waitingId)).toMatchObject({ id: waitingId, status: "CANCELLED", closedResult: "OFFER_EXPIRED" });
    const [offer] = after.offers;
    expect(after.offers).toHaveLength(1);
    expect(offer).toMatchObject({ id: offerId, registrationId: waitingId, status: "EXPIRED" });
    expect(offer.resolvedAt).toBe(offer.expiresAt);
    expect(after.notices.filter(({ title }) => title === "遞補邀請已過期")).toEqual([
      expect.objectContaining({ userId: "at10-waiting" }),
    ]);
    await waiting.goto("/#/registrations");
    await waiting.reload();
    await expect(titledArticle(waiting, early.title)).toContainText("遞補邀請已於");
    await api(applicant, "POST", applyPath(early.id), 400, {});
  });
});

test("AT-10 現任主辦失格或已達原結束時間均拒絕復開，保留移轉結果", async ({ actor }) => {
  const admin = await actor("nami", "ADMIN");
  const owner = await actor("luffy");
  const candidate = await actor("at10-ineligible");
  const event = await createPublicEvent(owner, "復開拒絕邊界");
  const takeover = "at10-ineligible";
  const basis = "原主辦確認同意本次交接";
  await takeDown(admin, event, "待複查活動資料");
  const nomination = await api(admin, "POST", `${eventAdmin(event.id)}/nominations`, 201,
    { ...confirmed(basis), successorId: takeover, basis: "OWNER_CONSENT" });
  await api(candidate, "POST", respondPath(nomination.id), 200, { accept: true });
  const transfer = await api(admin, "POST", `${eventAdmin(event.id)}/transfer`, 200,
    { nominationId: nomination.id, confirmed: true });
  expect(transfer).toEqual({ id: event.id, ownerId: takeover, status: "TAKEN_DOWN" });
  const moved = evidence(event);
  const memberPath = `/api/admin/members/${takeover}`;

  await test.step("已完成移轉後現任主辦停權，介面與 API 拒絕復開", async () => {
    await api(admin, "POST", `${memberPath}/suspend`, 200, confirmed("驗收現任主辦資格失效"));
    const target = await openGovernance(admin, event);
    expect(target).toMatchObject({ ownerId: takeover, ownerEligible: false, status: "TAKEN_DOWN" });
    await expect(panel(admin)).toContainText("現任主辦須具管理資格，才能重新開啟活動。");
    await reasonField(admin).fill("活動資料已複核");
    await resolutionField(admin).selectOption("REASON_RESOLVED");
    await expect(button(panel(admin), "重新開啟活動")).toBeDisabled();
    expect(await api(admin, "POST", reopenPath(event.id), 409, {
      ...confirmed("活動資料已複核"), resolution: "REASON_RESOLVED", version: target.version,
    })).toMatchObject({ message: "現任主辦不具管理資格，不能復開" });
  });

  await test.step("主辦恢復資格但已達原結束時間，移轉仍在且無復開成功通知", async () => {
    await api(admin, "POST", `${memberPath}/restore`, 200, confirmed("恢復資格以隔離時間邊界"));
    fixture("past-end", event.id);
    await admin.reload();
    const target = await openGovernance(admin, event);
    expect(target).toMatchObject({ id: event.id, ownerId: takeover, ownerEligible: true, status: "TAKEN_DOWN" });
    await expect(panel(admin)).toContainText(showEnded);
    await reasonField(admin).fill("已排除下架原因，驗證原結束時間");
    await resolutionField(admin).selectOption("REASON_RESOLVED");
    await expect(button(panel(admin), "重新開啟活動")).toBeDisabled();
    expect(await api(admin, "POST", reopenPath(event.id), 409, {
      ...confirmed("已排除下架原因，驗證原結束時間"), resolution: "REASON_RESOLVED", version: target.version,
    })).toMatchObject({ message: "活動已到原訂結束時間，不能復開" });

    await admin.reload();
    expect(await openGovernance(admin, event)).toMatchObject({ id: event.id, ownerId: takeover, status: "TAKEN_DOWN", endAt: target.endAt });
    const after = evidence(event);
    expect(after.transfers).toEqual(moved.transfers);
    expect(after.notices.filter(({ title }) => title === "主辦權已移轉")).toEqual(moved.notices.filter(({ title }) => title === "主辦權已移轉"));
    expect(reopenNotices(after)).toEqual([]);
    expect(successfulReopens(after)).toEqual([]);
    expect(after.logs.filter(({ action, outcome }) => action === "REOPEN_EVENT" && outcome === "FAILED"))
      .toHaveLength(2);
  });
});
