import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test as base } from "../playwright.js";
import { applyPath, day, eventRoute, hour, readState, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

const eventAPI = (id) => `/api/events/${id}`;
const hostRoute = (id) => `/#/hosting/${id}`;
const invitationAPI = (id, action) => `/api/invitations/${id}/${action}`;
const announcementAPI = (id) => `${eventAPI(id)}/announcements`;
const notificationAPI = "/api/notifications";
const readPath = (id) => `${notificationAPI}/${id}/read`;
const button = (parent, name) => parent.getByRole("button", { name, exact: true });
const dialog = (page, name) => page.getByRole("dialog", { name, exact: true });
const eventOf = (state, id) => state.events.find((event) => event.id === id);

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
        if (account) {
          await api(page, "POST", "/api/auth/login", 200, { email: `${account}@example.com`, password: DEMO_PASSWORD });
        }
        return page;
      });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

async function createEvent(owner, label, visibility = "PUBLIC") {
  const { serverTime } = await readState(owner);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-07 ${label} ${randomUUID().slice(0, 8)}`,
    description: "驗收活動收藏、活動公告與通知權限。",
    location: "驗收場地", region: "臺北市", type: "SOCIAL", categories: ["CAT-006"],
    visibility, approvalMode: "MANUAL", capacity: visibility === "PUBLIC" ? "1" : "",
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await api(owner, "POST", "/api/events", 201, { values, publish: true });
  return { id, title: values.title };
}

async function invite(owner, eventId, userId) {
  const { id } = await api(owner, "POST", `${eventAPI(eventId)}/invitations`, 201, { userId });
  return id;
}

async function register(page, eventId) {
  const result = await api(page, "POST", applyPath(eventId), 201, {});
  expect(result.status).toBe("PENDING");
  return result.id;
}

async function review(owner, registrationId, decision, status, reason = "") {
  const result = await api(owner, "POST", `/api/registrations/${registrationId}/review`, 200, { decision, reason });
  expect(result.status).toBe(status);
}

async function announce(owner, event, title, recipientCount) {
  const body = "請留意活動時間，並在出發前查看交通資訊。";
  const path = announcementAPI(event.id);
  await owner.goto(hostRoute(event.id));
  await button(owner, "撰寫公告").click();
  const form = dialog(owner, "撰寫活動公告");
  await form.getByLabel("公告標題").fill(title);
  await form.getByLabel("公告內容").fill(body);
  const preview = await submitThroughUI(owner, `${path}/preview`, "POST", 200, () => button(form, "預覽公告").click());
  expect(preview).toMatchObject({ title, body, recipientCount, confirmationId: expect.any(String) });
  const confirmation = dialog(owner, "預覽活動公告");
  await expect(confirmation.getByRole("heading", { name: title, exact: true })).toBeVisible();
  await expect(confirmation.getByText(`目前符合資格 ${recipientCount} 人。`, { exact: false })).toBeVisible();
  const sent = await submitThroughUI(owner, path, "POST", 201, () => button(confirmation, "確認發送").click());
  expect(sent).toMatchObject({ id: preview.confirmationId, title, body, recipientCount });
  await expect(owner.getByText(`${title} · 已送達 ${recipientCount} 人，已讀 0 人`, { exact: true })).toBeVisible();
  return { ...sent, confirmationId: preview.confirmationId };
}

async function notifications(page, account) {
  const result = await api(page, "GET", notificationAPI, 200);
  expect(result.userId).toBe(account);
  expect(result.notifications.every((note) => note.userId === account)).toBe(true);
  return result.notifications;
}

async function deliveredNotice(page, account, event, announcement) {
  const matches = (await notifications(page, account)).filter((note) => note.announcementId === announcement.id);
  expect(matches).toHaveLength(1);
  expect(matches[0]).toMatchObject({
    eventId: event.id, title: announcement.title, body: announcement.body, readAt: null,
  });
  return matches[0];
}

test("AT-07 收藏歸本人，撤銷邀請後重載清單與詳情一致", async ({ actor }) => {
  const owner = await actor("luffy");
  const member = await actor("zoro");
  const other = await actor("nami");
  const guest = await actor();
  const event = await createEvent(owner, "邀請收藏", "INVITATION_ONLY");
  const invitation = await invite(owner, event.id, "zoro");
  const otherInvitation = await invite(owner, event.id, "nami");
  await api(member, "POST", invitationAPI(invitation, "accept"), 200);
  await api(other, "POST", invitationAPI(otherInvitation, "accept"), 200);
  const favorite = `${eventAPI(event.id)}/favorite`;

  await test.step("收藏、取消與重載，另一位有存取權的會員沒有相同收藏", async () => {
    await member.goto(eventRoute(event.id));
    await expect(button(member, "收藏活動")).toHaveAttribute("aria-pressed", "false");
    const saved = await submitThroughUI(member, favorite, "PUT", 200, () => button(member, "收藏活動").click());
    expect(saved.isFavorite).toBe(true);
    await expect(button(member, "取消收藏")).toHaveAttribute("aria-pressed", "true");
    await member.goto("/#/favorites");
    await member.reload();
    await expect(titledArticle(member, event.title)).toBeVisible();
    expect(eventOf(await readState(member), event.id)).toMatchObject({ isFavorite: true, canFavorite: true });

    await other.goto(eventRoute(event.id));
    await expect(button(other, "收藏活動")).toHaveAttribute("aria-pressed", "false");
    expect(eventOf(await readState(other), event.id)).toMatchObject({ isFavorite: false, canFavorite: true });
    await other.goto("/#/favorites");
    await expect(other.getByRole("heading", { name: "我的收藏", exact: true })).toBeVisible();
    await expect(titledArticle(other, event.title)).toHaveCount(0);
    await api(guest, "PUT", favorite, 401);

    await member.goto(eventRoute(event.id));
    const removed = await submitThroughUI(member, favorite, "DELETE", 200, () => button(member, "取消收藏").click());
    expect(removed.isFavorite).toBe(false);
    await expect(button(member, "收藏活動")).toHaveAttribute("aria-pressed", "false");
    await member.goto("/#/favorites");
    await expect(titledArticle(member, event.title)).toHaveCount(0);
    await member.goto(eventRoute(event.id));
    await submitThroughUI(member, favorite, "PUT", 200, () => button(member, "收藏活動").click());
    await member.goto("/#/favorites");
    await expect(titledArticle(member, event.title)).toBeVisible();
  });

  await test.step("主辦撤銷邀請後，會員刷新收藏並嘗試直接存取", async () => {
    await owner.goto(hostRoute(event.id));
    const response = await readState(owner);
    const nickname = response.users.find((user) => user.id === "zoro").nickname;
    const invitee = owner.getByRole("listitem").filter({ hasText: nickname });
    await button(invitee, "撤銷").click();
    await submitThroughUI(owner, invitationAPI(invitation, "revoke"), "POST", 200, () =>
      button(dialog(owner, "撤銷這筆邀請"), "確認撤銷").click());
    await expect(owner.getByText("邀請已撤銷", { exact: true })).toBeVisible();
    await member.reload();
    await expect(member.getByRole("heading", { name: "我的收藏", exact: true })).toBeVisible();
    await expect(titledArticle(member, event.title)).toHaveCount(0);
    await member.goto(eventRoute(event.id));
    await expect(member.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    expect(eventOf(await readState(member), event.id)).toBeUndefined();
    await api(member, "PUT", favorite, 404);
    await api(member, "DELETE", favorite, 404);
    expect(eventOf(await readState(other), event.id)).toMatchObject({ isFavorite: false, canFavorite: true });
  });
});

test("AT-07 公告只送三種有效狀態，通知按帳號隔離且已讀能重載", async ({ actor }) => {
  const fixture = fileURLToPath(new URL("./engagement_fixture.py", import.meta.url));
  execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixture], { timeout: 10_000 });
  const owner = await actor("luffy");
  const approved = await actor("zoro");
  const waitlisted = await actor("nami");
  const pending = await actor("sanji");
  const rejected = await actor("at07-rejected");
  const cancelled = await actor("at07-cancelled");
  const guest = await actor();
  const event = await createEvent(owner, "公開公告");
  const path = announcementAPI(event.id);

  await test.step("用實際報名、審核及取消建立五種報名狀態", async () => {
    const approvedId = await register(approved, event.id);
    const waitlistedId = await register(waitlisted, event.id);
    const pendingId = await register(pending, event.id);
    const rejectedId = await register(rejected, event.id);
    const cancelledId = await register(cancelled, event.id);
    await review(owner, approvedId, "APPROVED", "APPROVED");
    await review(owner, waitlistedId, "APPROVED", "WAITLISTED");
    await review(owner, rejectedId, "REJECTED", "REJECTED", "本次活動名單已安排");
    const result = await api(cancelled, "POST", `/api/registrations/${cancelledId}/cancel`, 200, { confirmed: true });
    expect(result.result).toBe("CANCELLED");
    const expected = [
      [approvedId, "APPROVED"], [waitlistedId, "WAITLISTED"], [pendingId, "PENDING"],
      [rejectedId, "REJECTED"], [cancelledId, "CANCELLED"],
    ];
    const rows = new Map((await readState(owner)).registrations.map((row) => [row.id, row.status]));
    expect(expected.map(([id]) => [id, rows.get(id)])).toEqual(expected);
    const otherEvent = await createEvent(rejected, "跨活動主辦");
    expect(eventOf(await readState(rejected), otherEvent.id).ownerId).toBe("at07-rejected");
  });

  const title = `${event.title}行前公告`;
  const sent = await announce(owner, event, title, 3);
  const { body, confirmationId } = sent;
  const payload = { title, body, confirmationId, confirmed: true };
  let approvedNote;
  let waitlistedNote;
  let extraUnread;

  await test.step("確認重送不增加紀錄，驗證對象、跨活動主辦及訪客權限", async () => {
    const duplicate = await api(owner, "POST", path, 201, payload);
    expect(duplicate).toMatchObject({ id: sent.id, recipientCount: 3, publishedAt: sent.publishedAt });
    const { records } = await api(owner, "GET", path, 200);
    expect(records).toEqual([expect.objectContaining({ id: sent.id, title, body, delivered: 3, read: 0 })]);
    approvedNote = await deliveredNotice(approved, "zoro", event, sent);
    waitlistedNote = await deliveredNotice(waitlisted, "nami", event, sent);
    await deliveredNotice(pending, "sanji", event, sent);

    for (const [page, account] of [[rejected, "at07-rejected"], [cancelled, "at07-cancelled"], [owner, "luffy"]]) {
      expect((await notifications(page, account)).filter((note) => note.announcementId === sent.id)).toEqual([]);
    }
    await api(rejected, "GET", path, 403);
    await api(rejected, "POST", `${path}/preview`, 403, { title, body });
    await api(rejected, "POST", path, 403, payload);
    await api(guest, "GET", notificationAPI, 401);
    await api(guest, "POST", readPath(approvedNote.id), 401);

    for (const [page, account] of [[waitlisted, "nami"], [rejected, "at07-rejected"]]) {
      expect((await notifications(page, account)).some((note) => note.id === approvedNote.id)).toBe(false);
      // This endpoint acknowledges the request while limiting updates to the authenticated account.
      const attempted = await api(page, "POST", readPath(approvedNote.id), 200);
      expect(attempted.ok).toBe(true);
      expect((await notifications(approved, "zoro")).find((note) => note.id === approvedNote.id).readAt).toBeNull();
    }
    extraUnread = (await notifications(approved, "zoro")).find((note) =>
      note.eventId === event.id && !note.announcementId && note.readAt === null);
    expect(extraUnread).toBeDefined();
  });

  await test.step("收件人標記單筆與全部已讀，重載後與主辦發送紀錄一致", async () => {
    await approved.goto("/#/notifications");
    const card = titledArticle(approved, title);
    await expect(card).toBeVisible();
    await expect(card.getByText(body, { exact: true })).toBeVisible();
    await approved.getByRole("button", { name: /^未讀\s/ }).click();
    await submitThroughUI(approved, readPath(approvedNote.id), "POST", 200, () =>
      button(card, `將${title}標為已讀`).click());
    await expect(card).toHaveCount(0);
    await approved.reload();
    await expect(card).toBeVisible();
    await expect(button(card, `將${title}標為已讀`)).toHaveCount(0);
    const afterOne = await notifications(approved, "zoro");
    const readAt = afterOne.find((note) => note.id === approvedNote.id).readAt;
    expect(readAt).toEqual(expect.any(Number));
    expect(afterOne.find((note) => note.id === extraUnread.id).readAt).toBeNull();

    await submitThroughUI(approved, `${notificationAPI}/read-all`, "POST", 200, () => button(approved, "全部已讀").click());
    await approved.reload();
    await expect(card).toBeVisible();
    await expect(button(approved, "全部已讀")).toBeDisabled();
    await button(approved, "未讀 0").click();
    await expect(approved.getByRole("heading", { name: "所有消息都看過了", exact: true })).toBeVisible();
    const afterAll = await notifications(approved, "zoro");
    expect(afterAll.find((note) => note.id === approvedNote.id).readAt).toBe(readAt);
    expect(afterAll.find((note) => note.id === extraUnread.id).readAt).toEqual(expect.any(Number));
    expect(afterAll.filter((note) => note.readAt === null)).toEqual([]);
    expect((await notifications(waitlisted, "nami")).find((note) => note.id === waitlistedNote.id).readAt).toBeNull();

    await owner.reload();
    await submitThroughUI(owner, path, "GET", 200, () => button(owner, "查看發送紀錄").click());
    await expect(owner.getByText(`${title} · 已送達 3 人，已讀 1 人`, { exact: true })).toBeVisible();
    expect((await api(owner, "GET", path, 200)).records)
      .toEqual([expect.objectContaining({ id: sent.id, delivered: 3, read: 1 })]);
  });
});

test("AT-07 僅受邀而尚未報名的會員收不到活動公告", async ({ actor }) => {
  const owner = await actor("luffy");
  const registered = await actor("zoro");
  const invitee = await actor("nami");
  const event = await createEvent(owner, "邀請公告", "INVITATION_ONLY");
  const acceptedId = await invite(owner, event.id, "zoro");
  const issuedId = await invite(owner, event.id, "nami");
  await api(registered, "POST", invitationAPI(acceptedId, "accept"), 200);
  await register(registered, event.id);
  const before = await readState(invitee);
  expect(before.invitations.find((invitation) => invitation.id === issuedId)).toMatchObject({ status: "ISSUED" });
  expect(before.registrations.filter((row) => row.eventId === event.id)).toEqual([]);
  const invitationNotices = await notifications(invitee, "nami");
  expect(invitationNotices.filter((note) => note.invitationId === issuedId)).toHaveLength(1);

  const sent = await announce(owner, event, `${event.title}行前公告`, 1);
  await deliveredNotice(registered, "zoro", event, sent);
  expect((await notifications(invitee, "nami")).filter((note) => note.eventId === event.id))
    .toEqual(invitationNotices.filter((note) => note.eventId === event.id));
  await invitee.goto("/#/notifications");
  await expect(invitee.getByRole("link", { name: "邀請連結", exact: true })
    .and(invitee.locator(`[href="#/invitations/${issuedId}"]`))).toBeVisible();
  await expect(titledArticle(invitee, sent.title)).toHaveCount(0);
});
