import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test as base } from "../playwright.js";
import { applyPath, day, eventRoute, hour, readState, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

const fixturePath = fileURLToPath(new URL("./registration_fixture.py", import.meta.url));
const hostRoute = (id) => `/#/hosting/${id}`;
const eventAPI = (id) => `/api/events/${id}`;
const cancelPath = (id) => `/api/registrations/${id}/cancel`;
const reviewPath = (id) => `/api/cancellation-requests/${id}/review`;
const offerPath = (id, action) => `/api/offers/${id}/${action}`;
const button = (on, name) => on.getByRole("button", { name, exact: true });
const dialog = (page, name) => page.getByRole("dialog", { name, exact: true });
const roster = (page, nickname) => page.getByRole("row").filter({ hasText: nickname });
const rowOf = (state, id) => state.registrations.find((row) => row.id === id);
const eventOf = (state, id) => state.events.find((event) => event.id === id);
const offersOf = (state, id) => state.offers.filter((offer) => offer.eventId === id);
const openOffers = (state, id) => offersOf(state, id).filter((offer) => offer.status === "OFFERED");
const reason = "驗收用取消申請，因行程調整無法出席。";

function fixture(...args) {
  return execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], {
    encoding: "utf8", timeout: 10_000,
  });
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
      await use(async (account) => {
        const context = await browser.newContext({ baseURL });
        contexts.push(context);
        const page = await context.newPage();
        page.setDefaultTimeout(20_000);
        await api(page, "POST", "/api/auth/login", 200, { email: `${account}@example.com`, password: DEMO_PASSWORD });
        return page;
      });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

async function createEvent(owner, label, capacity = 2, publish = true) {
  const { serverTime } = await readState(owner);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-06 ${label} ${randomUUID().slice(0, 8)}`,
    description: "驗收使用的取消、候補或主辦管理活動。",
    location: "驗收集合處", region: "臺北市", type: "SOCIAL", categories: ["CAT-006"],
    visibility: "PUBLIC", approvalMode: "AUTO", capacity: String(capacity),
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await api(owner, "POST", "/api/events", 201, { values, publish });
  return { id, ...values };
}

async function apply(page, eventId, status = "APPROVED") {
  const result = await api(page, "POST", applyPath(eventId), 201, {});
  expect(result.status).toBe(status);
  return result.id;
}

async function waitForDistinctRegistrationTime(owner, registrationId) {
  const state = await readState(owner);
  const appliedAt = rowOf(state, registrationId).appliedAt;
  await expect.poll(async () => (await readState(owner)).serverTime).toBeGreaterThan(appliedAt);
}

async function currentPage(page, route) {
  await page.goto(route);
  await page.reload();
}

async function notice(page, event, title, offerId) {
  await currentPage(page, "/#/notifications");
  const card = page.getByRole("article").filter({ hasText: event.title })
    .filter({ has: page.getByRole("heading", { name: title, exact: true }) });
  await expect(card).toBeVisible();
  const matching = (await readState(page)).notifications.filter((note) => note.eventId === event.id
    && note.title === title && (offerId === undefined || note.offerId === offerId));
  expect(matching).toHaveLength(1);
}

async function cancelThroughUI(page, event, registrationId, request = false) {
  await currentPage(page, eventRoute(event.id));
  const label = request ? "申請取消報名" : "取消報名";
  await button(page, label).click();
  const form = dialog(page, request ? label : "確認取消報名");
  if (request) await form.getByLabel("取消原因").fill(reason);
  const result = await submitThroughUI(page, cancelPath(registrationId), "POST", 200, () =>
    button(form, request ? "送出取消申請" : "確認取消報名").click());
  expect(result.result).toBe(request ? "REQUESTED" : "CANCELLED");
}

async function reviewCancellation(owner, event, entry, nickname, decision, note = "") {
  await currentPage(owner, hostRoute(event.id));
  const approved = decision === "APPROVED";
  await button(roster(owner, nickname), approved ? "同意取消" : "拒絕取消").click();
  const form = dialog(owner, approved ? "同意取消報名" : "拒絕取消申請");
  if (!approved) await form.getByLabel("拒絕說明").fill(note);
  const result = await submitThroughUI(owner, reviewPath(entry.id), "POST", 200, () =>
    button(form, approved ? "確認同意取消" : "確認拒絕").click());
  expect(result.status).toBe(decision);
}

async function acceptOffer(page, event, id) {
  await currentPage(page, eventRoute(event.id));
  const result = await submitThroughUI(page, offerPath(id, "accept"), "POST", 200, () => button(page, "接受遞補").click());
  expect(result.status).toBe("ACCEPTED");
  await expect(page.getByText("已接受遞補，你已正式加入活動", { exact: true })).toBeVisible();
}

test("AT-06 自由取消｜按順位保留、放棄後遞補、本人接受", async ({ actor }) => {
  fixture("prepare-member");
  const owner = await actor("luffy");
  const departing = await actor("zoro");
  const staying = await actor("nami");
  const first = await actor("sanji");
  const next = await actor("at06-next");
  expect(await api(owner, "GET", "/api/health", 200)).toMatchObject({ status: "ok", database: "mysql" });
  const event = await createEvent(owner, "自動候補");
  const departingId = await apply(departing, event.id);
  const stayingId = await apply(staying, event.id);
  const firstId = await apply(first, event.id, "WAITLISTED");
  await waitForDistinctRegistrationTime(owner, firstId);
  const nextId = await apply(next, event.id, "WAITLISTED");

  await test.step("自由取消只保留一席給首位，其他人不能接受或搶位", async () => {
    const initial = await readState(owner);
    expect(rowOf(initial, firstId).rank).toBe(1);
    expect(rowOf(initial, nextId).rank).toBe(2);
    await cancelThroughUI(departing, event, departingId);
    await notice(owner, event, "參與者已取消報名");
    const cancelled = await readState(owner);
    expect(rowOf(cancelled, departingId)).toMatchObject({ status: "CANCELLED", closedResult: "SELF_CANCELLED" });
    expect(eventOf(cancelled, event.id).approvedCount).toBe(1);
    expect(openOffers(cancelled, event.id)).toEqual([expect.objectContaining({
      registrationId: firstId, inviteeId: "sanji", type: "WAITLIST", manual: false,
    })]);
    const [offer] = openOffers(cancelled, event.id);
    await notice(first, event, "遞補邀請", offer.id);
    await api(next, "POST", offerPath(offer.id, "accept"), 404, {});
    await apply(departing, event.id, "WAITLISTED");
    const reserved = await readState(owner);
    expect(eventOf(reserved, event.id).approvedCount).toBe(1);
    expect(openOffers(reserved, event.id)).toEqual([offer]);
  });

  await test.step("首位放棄保留履歷，第二位接受，重送不再變更席次", async () => {
    const [offer] = openOffers(await readState(owner), event.id);
    await currentPage(first, eventRoute(event.id));
    await button(first, "放棄").click();
    expect(await submitThroughUI(first, offerPath(offer.id, "decline"), "POST", 200, () =>
      button(dialog(first, "放棄這個名額？"), "確認放棄").click())).toEqual({ status: "DECLINED" });
    const waiting = await readState(owner);
    expect(rowOf(waiting, firstId)).toMatchObject({ status: "CANCELLED", closedResult: "OFFER_DECLINED" });
    expect(openOffers(waiting, event.id)).toEqual([expect.objectContaining({ registrationId: nextId, manual: false })]);
    const [secondOffer] = openOffers(waiting, event.id);
    await notice(next, event, "遞補邀請", secondOffer.id);
    await acceptOffer(next, event, secondOffer.id);
    await api(next, "POST", offerPath(secondOffer.id, "accept"), 409, {});
    await currentPage(next, "/#/registrations");
    await expect(titledArticle(next, event.title).getByText("已核准", { exact: true })).toBeVisible();
    await currentPage(owner, hostRoute(event.id));
    await expect(roster(owner, "驗收候補會員").getByText("已核准", { exact: true })).toBeVisible();
    const final = await readState(owner);
    expect(rowOf(final, stayingId).status).toBe("APPROVED");
    expect(rowOf(final, nextId).status).toBe("APPROVED");
    expect(eventOf(final, event.id).approvedCount).toBe(2);
    expect(openOffers(final, event.id)).toEqual([]);
  });
});

test("AT-06 取消申請｜主辦拒絕與背景工作逾時核准", async ({ actor }) => {
  const owner = await actor("luffy");
  const rejected = await actor("zoro");
  const due = await actor("nami");
  const waiting = await actor("sanji");
  const event = await createEvent(owner, "48 小時取消");
  const rejectedId = await apply(rejected, event.id);
  const dueId = await apply(due, event.id);
  const waitingId = await apply(waiting, event.id, "WAITLISTED");
  fixture("schedule", event.id, "cancellation-request");
  let pending;

  await test.step("48 小時內送出兩份申請，拒絕後報名維持有效", async () => {
    await cancelThroughUI(rejected, event, rejectedId, true);
    await cancelThroughUI(due, event, dueId, true);
    const before = await readState(owner);
    const [firstRequest, secondRequest] = [rejectedId, dueId].map((id) =>
      before.cancellationRequests.find((q) => q.registrationId === id));
    pending = secondRequest;
    for (const entry of [firstRequest, pending]) {
      expect(entry).toMatchObject({ status: "PENDING", reason });
      expect(entry.deadlineAt - entry.requestedAt).toBe(12 * hour);
    }
    expect(eventOf(before, event.id).approvedCount).toBe(2);
    const refusal = "場地已完成最終名單確認。";
    await reviewCancellation(owner, event, firstRequest, "索隆", "REJECTED", refusal);
    await notice(rejected, event, "取消申請未通過");
    await currentPage(rejected, "/#/registrations");
    const history = titledArticle(rejected, event.title);
    await expect(history.getByText("已核准", { exact: true })).toBeVisible();
    await expect(history).toContainText(refusal);
    await api(rejected, "POST", cancelPath(rejectedId), 409, { reason, confirmed: true });
  });

  await test.step("停止瀏覽器流量，以獨立 MySQL 確認背景逾時後才重載", async () => {
    await Promise.all([owner, rejected, due, waiting].map((page) => page.goto("about:blank")));
    const committed = () => JSON.parse(fixture("read-request", event.id, pending.id));
    expect(committed()).toMatchObject({ requestStatus: "PENDING", registrationStatus: "APPROVED" });
    fixture("expire-request", event.id, pending.id);
    await expect.poll(committed, { timeout: 20_000 }).toEqual({
      requestStatus: "AUTO_APPROVED", registrationStatus: "CANCELLED", closedResult: "CANCEL_AUTO_APPROVED",
    });
    await notice(due, event, "取消申請已自動核准");
    await currentPage(due, "/#/registrations");
    await expect(titledArticle(due, event.title).getByText("已取消", { exact: true })).toBeVisible();
    await currentPage(owner, hostRoute(event.id));
    await expect(roster(owner, "娜美").getByText("已取消", { exact: true })).toBeVisible();
    const final = await readState(owner);
    expect(rowOf(final, rejectedId).status).toBe("APPROVED");
    expect(eventOf(final, event.id).approvedCount).toBe(1);
    expect(openOffers(final, event.id)).toEqual([expect.objectContaining({ registrationId: waitingId, manual: false })]);
    await api(owner, "POST", reviewPath(pending.id), 409, { decision: "APPROVED", note: "" });
  });
});

test("AT-06 人工遞補｜指定候補、邀請合格會員與簽到關閉", async ({ actor }) => {
  const owner = await actor("luffy");
  const departing = await actor("zoro");
  const first = await actor("nami");
  const selected = await actor("sanji");
  const event = await createEvent(owner, "人工遞補", 1);
  const departingId = await apply(departing, event.id);
  const firstId = await apply(first, event.id, "WAITLISTED");
  await waitForDistinctRegistrationTime(owner, firstId);
  const selectedId = await apply(selected, event.id, "WAITLISTED");
  const offersPath = `${eventAPI(event.id)}/offers`;
  fixture("schedule", event.id, "cancellation-request");
  await cancelThroughUI(departing, event, departingId, true);
  const request = (await readState(owner)).cancellationRequests.find((row) => row.registrationId === departingId);
  await api(owner, "POST", offersPath, 400, { registrationId: selectedId });

  await test.step("人工期由主辦指定第二位候補，保留一次且逾期不能再接受", async () => {
    fixture("schedule", event.id, "manual-offer");
    await reviewCancellation(owner, event, request, "索隆", "APPROVED");
    expect(openOffers(await readState(owner), event.id)).toEqual([]);
    await button(roster(owner, "香吉士"), "邀請遞補").click();
    const { id } = await submitThroughUI(owner, offersPath, "POST", 201, () =>
      button(dialog(owner, "邀請遞補"), "確認邀請").click());
    expect(openOffers(await readState(owner), event.id)).toEqual([expect.objectContaining({
      id, manual: true, registrationId: selectedId, inviteeId: "sanji",
    })]);
    await api(owner, "POST", offersPath, 409, { registrationId: firstId });
    await api(first, "POST", offerPath(id, "accept"), 404, {});
    await notice(selected, event, "遞補邀請", id);
    fixture("expire-offer", event.id, id);
    await expect.poll(async () => offersOf(await readState(owner), event.id).find((offer) => offer.id === id)?.status).toBe("EXPIRED");
    await notice(selected, event, "遞補邀請已過期");
    await api(selected, "POST", offerPath(id, "accept"), 409, {});
    const expired = await readState(owner);
    expect(rowOf(expired, selectedId)).toMatchObject({ status: "CANCELLED", closedResult: "OFFER_EXPIRED" });
    expect(rowOf(expired, firstId).status).toBe("WAITLISTED");
    expect(openOffers(expired, event.id)).toEqual([]);
  });

  await test.step("邀請合格會員，接受才建立報名，簽到開放後關閉未結案候補", async () => {
    await currentPage(owner, hostRoute(event.id));
    await owner.getByLabel("邀請會員加入：Email 或會員 ID").fill("zoro@example.com");
    await submitThroughUI(owner, `${offersPath}/preview`, "POST", 200, () => button(owner, "查詢會員").click());
    const { id } = await submitThroughUI(owner, offersPath, "POST", 201, () => button(owner, "確認邀請").click());
    const reserved = await readState(owner);
    expect(openOffers(reserved, event.id)).toEqual([expect.objectContaining({
      id, manual: true, type: "MANUAL_JOIN", registrationId: null, inviteeId: "zoro",
    })]);
    expect(eventOf(reserved, event.id).approvedCount).toBe(0);
    await acceptOffer(departing, event, id);
    const accepted = await readState(owner);
    const newRow = accepted.registrations.find((row) => row.eventId === event.id
      && row.userId === "zoro" && row.status === "APPROVED");
    expect(newRow.id).not.toBe(departingId);
    expect(eventOf(accepted, event.id).approvedCount).toBe(1);
    fixture("schedule", event.id, "check-in");
    expect(await api(owner, "POST", offersPath, 400, { registrationId: firstId }))
      .toMatchObject({ message: "簽到開始後不能再邀請加入" });
    await api(first, "POST", cancelPath(firstId), 409, { confirmed: true, reason });
    await notice(first, event, "報名已關閉");
    await currentPage(first, "/#/registrations");
    await expect(titledArticle(first, event.title).getByText("候補中・已關閉", { exact: true })).toBeVisible();
    await currentPage(owner, hostRoute(event.id));
    const final = await readState(owner);
    expect(rowOf(final, firstId)).toMatchObject({ status: "WAITLISTED", closedResult: "CHECKIN_CLOSED" });
    expect(openOffers(final, event.id)).toEqual([]);
    await expect(button(roster(owner, "娜美"), "邀請遞補")).toHaveCount(0);
  });
});

async function appointCohost(owner, event) {
  await currentPage(owner, hostRoute(event.id));
  await owner.getByLabel("共同主辦完整 Email 或會員 ID").fill("sanji@example.com");
  const path = `${eventAPI(event.id)}/cohosts`;
  await submitThroughUI(owner, `${path}/preview`, "POST", 200, () => button(owner, "查詢共同主辦人").click());
  await button(owner, "任命共同主辦人").click();
  await submitThroughUI(owner, path, "POST", 201, () =>
    button(dialog(owner, "確認任命共同主辦人"), "確認任命").click());
  await expect(owner.getByRole("button", { name: "移除共同主辦人 香吉士", exact: true })).toBeVisible();
}

test("AT-06 活動管理｜共辦任免、提前截止、接任權限與再辦", async ({ actor }) => {
  const creator = await actor("luffy");
  const cohost = await actor("sanji");
  const successor = await actor("nami");
  const member = await actor("zoro");
  const cancellation = { reason: "驗收活動改期。", confirmed: true };

  await test.step("原始 Owner 任免共辦及提前截止，報名者名單保留", async () => {
    const event = await createEvent(creator, "主辦與共辦");
    const id = await apply(member, event.id);
    await appointCohost(creator, event);
    await currentPage(cohost, hostRoute(event.id));
    for (const name of ["提前截止報名", "取消活動", "再辦一次"]) {
      await expect(button(cohost, name)).toHaveCount(0);
    }
    const path = eventAPI(event.id);
    await api(cohost, "POST", `${path}/close-registration`, 403, { confirmed: true });
    await api(cohost, "POST", `${path}/cancel`, 403, cancellation);
    await api(cohost, "POST", `${path}/repeat`, 403, {});
    await cohost.getByRole("link", { name: "編輯活動", exact: true }).click();
    const description = "由仍在任的共同主辦更新驗收活動介紹。";
    await cohost.getByLabel("活動介紹 *").fill(description);
    await submitThroughUI(cohost, path, "PUT", 200, () => button(cohost, "儲存變更").click());
    await creator.reload();
    expect(eventOf(await readState(creator), event.id).description).toBe(description);
    const originalEnd = eventOf(await readState(creator), event.id).regEndAt;
    await button(creator, "提前截止報名").click();
    await button(dialog(creator, "提前截止報名"), "下一步").click();
    await submitThroughUI(creator, `${path}/close-registration`, "POST", 200, () =>
      button(dialog(creator, "確定要提前截止報名？"), "確定截止").click());
    await api(successor, "POST", applyPath(event.id), 400, {});
    const closed = await readState(creator);
    expect(eventOf(closed, event.id)).toMatchObject({ status: "CLOSED", regEndAt: originalEnd, registrationClosedEarlyAt: expect.any(Number) });
    expect(rowOf(await readState(member), id).status).toBe("APPROVED");
    await creator.getByRole("button", { name: "移除共同主辦人 香吉士", exact: true }).click();
    await submitThroughUI(creator, `${path}/cohosts/sanji/remove`, "POST", 200, () =>
      button(dialog(creator, "確認移除共同主辦人"), "確認移除").click());
    await currentPage(cohost, hostRoute(event.id));
    await expect(cohost.getByText("你沒有這場活動的管理權限。", { exact: true })).toBeVisible();
  });

  await test.step("交接後原始建立者可刪草稿，接任 Owner 可取消與再辦", async () => {
    const event = await createEvent(creator, "接任活動");
    const draft = await createEvent(creator, "接任草稿", 2, false);
    const memberId = await apply(member, event.id);
    fixture("handoff", event.id);
    fixture("handoff", draft.id);
    const path = eventAPI(event.id);
    await api(creator, "POST", `${path}/cancel`, 404, cancellation);
    await api(successor, "POST", `${path}/close-registration`, 403, { confirmed: true });
    await api(successor, "POST", `${eventAPI(draft.id)}/delete-draft`, 403, { confirmed: true });
    await appointCohost(successor, event);
    await expect(button(successor, "提前截止報名")).toHaveCount(0);

    await currentPage(creator, "/#/hosting");
    const article = titledArticle(creator, draft.title);
    await expect(article.getByText(/你只能刪除，不能再編輯/)).toBeVisible();
    await expect(article.getByRole("link", { name: "繼續編輯" })).toHaveCount(0);
    await button(article, "刪除草稿").click();
    await submitThroughUI(creator, `${eventAPI(draft.id)}/delete-draft`, "POST", 200, () =>
      button(dialog(creator, "刪除草稿"), "確定刪除").click());
    await expect(article).toHaveCount(0);
    expect(eventOf(await readState(successor), draft.id)).toBeUndefined();

    await button(successor, "取消活動").click();
    const form = dialog(successor, "取消活動");
    await form.getByLabel("取消原因").fill(cancellation.reason);
    await button(form, "下一步").click();
    await submitThroughUI(successor, `${path}/cancel`, "POST", 200, () =>
      button(dialog(successor, "確定要取消這場活動？"), "確定取消活動").click());
    await notice(member, event, "活動已取消");
    expect(rowOf(await readState(member), memberId)).toMatchObject({ status: "CANCELLED", closedResult: "EVENT_CANCELLED" });
    await button(successor, "再辦一次").click();
    const { id } = await submitThroughUI(successor, `${path}/repeat`, "POST", 201, () =>
      button(dialog(successor, "再辦一次"), "建立草稿").click());
    expect(id).not.toBe(event.id);
    await expect(successor.getByRole("heading", { name: "編輯活動", exact: true })).toBeVisible();
    await expect(successor.getByLabel("活動開始 *")).toHaveValue("");
    const final = await readState(successor);
    expect(eventOf(final, id)).toMatchObject({ status: "DRAFT", ownerId: "nami", startAt: null, cohostIds: ["sanji"] });
    expect(final.registrations.filter((row) => row.eventId === id)).toEqual([]);
  });
});
