import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD, formatTime } from "../../../code/frontend/src/domain.js";
import { expect, test } from "../playwright.js";
import { day, hour, readState, signIn, submitLogin, submitThroughUI, taipeiDateTime } from "./helpers.js";

const fixturePath = fileURLToPath(new URL("./check_in_fixture.py", import.meta.url));
const boardRoute = "/#/board";
const eventRoute = (id) => `/#/events/${id}`;
const hostRoute = (id) => `/#/hosting/${id}`;
const checkInRoute = (id) => `/#/checkin/${id}`;
const selfPath = (id) => `/api/events/${id}/check-in`;
const manualPath = (id) => `/api/registrations/${id}/check-in`;
const reviewPath = (id) => `/api/events/${id}/reviews`;
const button = (target, name) => target.getByRole("button", { name, exact: true });

function fixture(...args) {
  return execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], {
    encoding: "utf8", timeout: 10_000,
  });
}

const checkIns = (eventId) => JSON.parse(fixture("check-ins", eventId));

const browserTest = test.extend({
  actor: async ({ browser, baseURL }, use) => {
    const contexts = [];
    try {
      await use(async (options = {}) => {
        const context = await browser.newContext({ baseURL, ...options });
        contexts.push(context);
        const page = await context.newPage();
        page.setDefaultTimeout(20_000);
        return page;
      });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

async function requestJSON(page, method, path, status, data) {
  const response = await page.request.fetch(path, {
    method, data, headers: { "X-JoinPal-Request": "1" }, maxRetries: method === "GET" ? 1 : 0,
  });
  const result = await response.json();
  expect(response.status(), `${method} ${path} ${result.message || ""}`).toBe(status);
  return result;
}

const board = (page) => requestJSON(page, "GET", "/api/board", 200);

async function establishSession(page, account) {
  await requestJSON(page, "POST", "/api/auth/login", 200, {
    email: `${account}@example.com`, password: DEMO_PASSWORD,
  });
  expect((await readState(page)).user?.id).toBe(account);
}

async function publishFixture(owner, visibility, roomCode = "") {
  const { serverTime } = await readState(owner);
  const suffix = randomUUID().slice(0, 8);
  const start = serverTime + 5 * day;
  const values = {
    title: `AT-04 ${visibility} ${suffix}`,
    description: `驗收活動的詳細介紹 ${suffix}`, location: `驗收活動的詳細地點 ${suffix}`,
    region: "臺北市", type: "SOCIAL", categories: ["CAT-006"], visibility, roomCode,
    approvalMode: "AUTO", capacity: visibility === "INVITATION_ONLY" ? "" : "3",
    startAt: taipeiDateTime(start), endAt: taipeiDateTime(start + 2 * hour),
    regStartAt: taipeiDateTime(serverTime - day), regEndAt: taipeiDateTime(start - 3 * hour),
  };
  const { id } = await requestJSON(owner, "POST", "/api/events", 201, { values, publish: true });
  return { id, ...values };
}

async function apply(page, eventId, status = "APPROVED") {
  const result = await requestJSON(page, "POST", `/api/events/${eventId}/registrations`, 201, {});
  expect(result.status).toBe(status);
  return result.id;
}

async function moveToEnd(owner, eventId) {
  fixture("end", eventId);
  await expect.poll(async () => (await readState(owner)).events.find(({ id }) => id === eventId)?.status)
    .toBe("ENDED");
}

async function openCheckIn(page, eventId, status) {
  return submitThroughUI(page, selfPath(eventId), "POST", status, () => page.goto(checkInRoute(eventId)));
}

const rosterRow = (page, nickname) => page.getByRole("row").filter({ hasText: nickname });
const shareCard = (page, title) => page.getByRole("article")
  .filter({ has: page.getByRole("heading", { name: title, exact: true }) });

async function postShare(author, event, rating, text, fromEvent = true) {
  if (fromEvent) {
    await author.goto(eventRoute(event.id));
    await author.reload();
    await author.getByRole("link", { name: "到分享討論發表評價", exact: true }).click();
  } else {
    await button(author, "發表評價").click();
  }
  const dialog = author.getByRole("dialog", { name: "發表評價" });
  const activity = dialog.getByLabel("活動 *");
  if (fromEvent) {
    await expect(activity).toHaveValue(event.id);
  } else {
    await activity.selectOption(event.id);
  }
  await dialog.getByRole("radio", { name: `${rating} 顆星`, exact: true }).click();
  await dialog.getByLabel("心得", { exact: true }).fill(text);
  const { id } = await submitThroughUI(author, reviewPath(event.id), "POST", 201, () => button(dialog, "發表評價").click());
  await expect(shareCard(author, event.title).getByText(text, { exact: true })).toBeVisible();
  return id;
}

browserTest("AT-04 公開活動｜登入接續、自助與共辦簽到、評價編刪與重發", async ({ actor }) => {
  browserTest.setTimeout(180_000);
  const owner = await actor();
  const cohost = await actor();
  const self = await actor({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const manual = await actor();
  const missed = await actor();
  const waiting = await actor();
  const guest = await actor();
  const health = await requestJSON(guest, "GET", "/api/health", 200);
  expect(health).toMatchObject({ status: "ok", database: "mysql" });

  let event, selfId, manualId, missedId, waitingId, selfTime, manualTime;

  await browserTest.step("準備公開活動和報名，Owner 在 UI 任命共同主辦人", async () => {
    fixture("prepare");
    await establishSession(owner, "luffy");
    await establishSession(cohost, "sanji");
    await establishSession(self, "zoro");
    await establishSession(manual, "nami");
    await establishSession(missed, "at04-missed");
    await establishSession(waiting, "at04-waiting");
    event = await publishFixture(owner, "PUBLIC");
    selfId = await apply(self, event.id);
    manualId = await apply(manual, event.id);
    missedId = await apply(missed, event.id);
    waitingId = await apply(waiting, event.id, "WAITLISTED");
    await owner.goto(hostRoute(event.id));
    await owner.getByLabel("共同主辦完整 Email 或會員 ID").fill("sanji@example.com");
    const path = `/api/events/${event.id}/cohosts`;
    await submitThroughUI(owner, `${path}/preview`, "POST", 200, () => button(owner, "查詢共同主辦人").click());
    await expect(owner.getByText("已選取：香吉士", { exact: true })).toBeVisible();
    await button(owner, "任命共同主辦人").click();
    await submitThroughUI(owner, path, "POST", 201, () =>
      button(owner.getByRole("dialog", { name: "確認任命共同主辦人" }), "確認任命").click());
    await expect(owner.getByText("共同主辦人已更新", { exact: true })).toBeVisible();
    const qr = owner.getByRole("img", { name: `${event.title} 的簽到 QR 碼`, exact: true });
    await expect(qr).toHaveAttribute("src", /^data:image\/png;base64,/);
    expect((await openCheckIn(self, event.id, 400)).message).toBe("簽到尚未開放");
    await expect(self.getByRole("alert")).toContainText("簽到尚未開放");
    expect(checkIns(event.id)).toHaveLength(0);
  });

  await browserTest.step("手機寬度開啟簽到連結，登入接續後只寫一次自助簽到", async () => {
    fixture("open", event.id);
    await establishSession(missed, "at04-missed");
    expect(checkIns(event.id)).toEqual([]);
    await self.goto("about:blank");
    await self.context().clearCookies();
    await self.goto(checkInRoute(event.id));
    await expect(self.getByRole("heading", { name: "登入後完成簽到", exact: true })).toBeVisible();
    expect(checkIns(event.id)).toEqual([]);
    await button(self, "登入").click();
    await expect(self).toHaveURL(new RegExp(`#/login\\?next=/checkin/${event.id}$`));
    const checkIn = self.waitForResponse((response) => new URL(response.url()).pathname === selfPath(event.id)
      && response.request().method() === "POST");
    await submitLogin(self, "zoro");
    const first = await checkIn;
    expect(first.status()).toBe(200);
    const result = await first.json();
    expect(result.status).toBe("CHECKED_IN");
    selfTime = result.checkedAt;
    await expect(self).toHaveURL(new RegExp(`#/checkin/${event.id}$`));
    await expect(self.getByRole("heading", { name: "簽到完成", exact: true })).toBeVisible();
    await expect(self.getByText(event.title, { exact: true })).toBeVisible();
    await expect(self.getByText(`簽到時間：${formatTime(selfTime, { year: "numeric" })}`, { exact: true })).toBeVisible();

    const original = checkIns(event.id);
    expect(original).toEqual([expect.objectContaining({
      userId: "zoro", operatorId: "zoro", checkedAt: selfTime, method: "SELF",
    })]);
    const repeated = await submitThroughUI(self, selfPath(event.id), "POST", 200, () => self.reload());
    expect(repeated).toEqual({ status: "ALREADY", checkedAt: selfTime });
    await expect(self.getByRole("heading", { name: "你已經簽到過了", exact: true })).toBeVisible();
    expect(checkIns(event.id)).toEqual(original);
  });

  await browserTest.step("候補與越權操作被拒，共同主辦人工簽到後兩端名單一致", async () => {
    const denied = await openCheckIn(waiting, event.id, 403);
    expect(denied.message).toBe("你沒有這場活動的已核准報名，無法簽到");
    await expect(waiting.getByRole("heading", { name: "無法完成簽到", exact: true })).toBeVisible();
    await expect(waiting.getByRole("alert")).toContainText(denied.message);
    expect(await requestJSON(self, "POST", manualPath(manualId), 403, {}))
      .toMatchObject({ message: "你沒有此活動的管理權限" });
    expect(await requestJSON(cohost, "POST", manualPath(waitingId), 400, {}))
      .toMatchObject({ message: "只有已核准的參與者可以簽到" });

    await cohost.goto(hostRoute(event.id));
    await cohost.reload();
    const target = rosterRow(cohost, "娜美");
    await button(target, "人工簽到").click();
    const dialog = cohost.getByRole("dialog", { name: "確認人工簽到", exact: true });
    const result = await submitThroughUI(cohost, manualPath(manualId), "POST", 200, () => button(dialog, "確認簽到").click());
    manualTime = result.checkedAt;
    await expect(target.getByText("已簽到", { exact: true })).toBeVisible();
    const records = checkIns(event.id);
    expect(records).toEqual([
      expect.objectContaining({ userId: "nami", operatorId: "sanji", method: "MANUAL", checkedAt: manualTime,
        auditActor: "sanji", auditOutcome: "SUCCESS", auditAt: manualTime }),
      expect.objectContaining({ userId: "zoro", operatorId: "zoro", method: "SELF", checkedAt: selfTime }),
    ]);
    expect(await requestJSON(cohost, "POST", manualPath(manualId), 409, {}))
      .toMatchObject({ message: "這位參與者已完成簽到" });
    expect(await openCheckIn(manual, event.id, 200)).toEqual({ status: "ALREADY", checkedAt: manualTime });
    await expect(manual.getByRole("heading", { name: "你已經簽到過了", exact: true })).toBeVisible();

    await owner.reload();
    await expect(rosterRow(owner, "索隆").getByText(`${formatTime(selfTime)} · 自助`, { exact: true })).toBeVisible();
    await expect(rosterRow(owner, "娜美").getByText(`${formatTime(manualTime)} · 人工`, { exact: true })).toBeVisible();
    const roster = (await readState(owner)).registrations;
    expect(roster.find((row) => row.id === selfId)).toMatchObject({ checkedInAt: selfTime, checkInMethod: "SELF" });
    expect(roster.find((row) => row.id === manualId)).toMatchObject({ checkedInAt: manualTime, checkInMethod: "MANUAL" });
    expect(checkIns(event.id)).toEqual(records);
  });

  await browserTest.step("截止後拒絕首次簽到，評價須同時符合結束、核准與簽到", async () => {
    const review = { rating: 4, text: "資格檢查" };
    expect(await requestJSON(self, "POST", reviewPath(event.id), 400, review))
      .toMatchObject({ message: "活動結束後才能發表評價" });
    expect((await board(self)).eligible).not.toContainEqual(expect.objectContaining({ eventId: event.id }));
    await moveToEnd(owner, event.id);
    const late = await openCheckIn(missed, event.id, 400);
    expect(late.message).toBe("活動已結束，簽到已關閉");
    await expect(missed.getByRole("alert")).toContainText(late.message);
    expect(await requestJSON(cohost, "POST", manualPath(missedId), 400, {}))
      .toMatchObject({ message: late.message });
    for (const ineligible of [missed, waiting]) {
      expect(await requestJSON(ineligible, "POST", reviewPath(event.id), 403, review))
        .toMatchObject({ message: "只有已核准並完成簽到的參與者可以發表評價" });
      expect((await board(ineligible)).eligible).not.toContainEqual(expect.objectContaining({ eventId: event.id }));
    }
    expect((await board(self)).eligible).toContainEqual({ eventId: event.id, title: event.title });
    expect(checkIns(event.id)).toHaveLength(2);
  });

  await browserTest.step("訪客可看公開分享，作者修改、自刪並重發，其他人無權修改", async () => {
    const author = await actor();
    await establishSession(author, "zoro");
    const firstText = "簽到和活動流程很順利。";
    const revisedText = "更新心得：場地動線清楚。";
    const finalText = "重發心得：謝謝主辦安排。";
    const first = await postShare(author, event, 4, firstText);
    await guest.goto(boardRoute);
    const publicCard = shareCard(guest, event.title);
    await expect(publicCard.getByText(firstText, { exact: true })).toBeVisible();
    await expect(publicCard.getByRole("link", { name: event.title, exact: true })).toHaveAttribute("href", `#/events/${event.id}`);
    await expect(publicCard.getByLabel("5 顆星中的 4 顆", { exact: true })).toBeVisible();
    await expect(button(publicCard, "修改")).toHaveCount(0);
    await requestJSON(manual, "PUT", `/api/reviews/${first}`, 403, { rating: 1, text: "無權修改" });
    await requestJSON(author, "POST", reviewPath(event.id), 409, { rating: 4, text: firstText });

    const authorCard = shareCard(author, event.title);
    await button(authorCard, "修改").click();
    const editor = author.getByRole("dialog", { name: `修改評價：${event.title}`, exact: true });
    await editor.getByRole("radio", { name: "5 顆星", exact: true }).click();
    await editor.getByLabel("心得", { exact: true }).fill(revisedText);
    await submitThroughUI(author, `/api/reviews/${first}`, "PUT", 200, () => button(editor, "儲存修改").click());
    await guest.reload();
    await expect(publicCard.getByText(revisedText, { exact: true })).toBeVisible();
    await expect(publicCard.getByLabel("5 顆星中的 5 顆", { exact: true })).toBeVisible();

    await button(authorCard, "刪除").click();
    await submitThroughUI(author, `/api/reviews/${first}/delete`, "POST", 200, () =>
      button(author.getByRole("dialog", { name: "刪除這篇評價", exact: true }), "確認刪除").click());
    await expect(authorCard).toHaveCount(0);
    await guest.reload();
    expect((await board(guest)).shares).not.toContainEqual(expect.objectContaining({ id: first }));
    await expect(publicCard).toHaveCount(0);
    const second = await postShare(author, event, 5, finalText, false);
    expect(second).not.toBe(first);
    await guest.reload();
    await expect(publicCard.getByText(finalText, { exact: true })).toBeVisible();
    expect((await board(guest)).shares.filter(({ event: entry }) => entry.id === event.id)).toEqual([
      expect.objectContaining({ id: second, rating: 5, text: finalText, mine: false }),
    ]);
  });
});

for (const mode of [
  { visibility: "PRIVATE_ROOM", label: "私人活動", roomCode: "007504" },
  { visibility: "INVITATION_ONLY", label: "指定名單活動", roomCode: "" },
]) {
  browserTest(`AT-04 ${mode.label}｜訪客看得到合法評價，受限活動資料保持遮罩`, async ({ actor }) => {
    const owner = await actor();
    const author = await actor();
    const guest = await actor();
    await signIn(owner, "luffy");
    await signIn(author, "zoro");
    const event = await publishFixture(owner, mode.visibility, mode.roomCode);

    await browserTest.step("依活動存取模式取得資格，報名、簽到及發表評價", async () => {
      if (mode.roomCode) {
        expect(await requestJSON(author, "POST", "/api/rooms/verify", 200, { code: mode.roomCode }))
          .toEqual({ eventId: event.id });
      } else {
        const invitation = await requestJSON(owner, "POST", `/api/events/${event.id}/invitations`, 201, { userId: "zoro" });
        await requestJSON(author, "POST", `/api/invitations/${invitation.id}/accept`, 200, {});
      }
      await apply(author, event.id);
      fixture("open", event.id);
      expect(await openCheckIn(author, event.id, 200)).toMatchObject({ status: "CHECKED_IN", checkedAt: expect.any(Number) });
      await expect(author.getByRole("heading", { name: "簽到完成", exact: true })).toBeVisible();
      await moveToEnd(owner, event.id);
    });

    await browserTest.step("訪客的分享畫面及 API 僅投影允許公開的欄位", async () => {
      const text = `本次${mode.label}進行順利。`;
      const id = await postShare(author, event, 4, text);
      await guest.goto(boardRoute);
      const card = shareCard(guest, event.title);
      await expect(card.getByText(text, { exact: true })).toBeVisible();
      await expect(card.getByText(`${mode.label}・魯夫 發起`, { exact: true })).toBeVisible();
      await expect(card.getByRole("link", { name: "魯夫", exact: true })).toBeVisible();
      await expect(card.getByLabel("5 顆星中的 4 顆", { exact: true })).toBeVisible();
      await expect(card.getByRole("link", { name: event.title, exact: true })).toHaveCount(0);
      await expect(card).not.toContainText(event.region);
      await expect(card).not.toContainText(event.location);
      await expect(card).not.toContainText(event.description);
      const shared = (await board(guest)).shares.find((entry) => entry.id === id);
      expect(shared).toMatchObject({ rating: 4, text, authorNickname: "索隆", mine: false });
      expect(shared.event).toEqual({
        id: null, title: event.title, hostId: "luffy", hostNickname: "魯夫", region: null, visibility: mode.visibility,
      });
      expect(JSON.stringify(shared)).not.toContain(event.location);
      expect(JSON.stringify(shared)).not.toContain(event.description);
      await guest.goto(eventRoute(event.id));
      await expect(guest.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    });
  });
}
