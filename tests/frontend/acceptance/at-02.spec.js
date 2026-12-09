import { randomUUID } from "node:crypto";
import { formatTime } from "../../../code/frontend/src/domain.js";
import { expect, test as base } from "../playwright.js";
import {
  apply, applyPath, day, eventRoute, hour, readState, signIn, submitThroughUI, taipeiDateTime, titledArticle,
} from "./helpers.js";

const initialCode = "007142";
const replacementCode = "007143";
const wrongCode = "007144";
const invalidCode = "房間碼不正確或已失效";

const test = base.extend({
  actors: async ({ browser, baseURL }, use) => {
    const contexts = [];
    try {
      for (let index = 0; index < 4; index += 1) {
        contexts.push(await browser.newContext({ baseURL }));
      }
      const [guest, owner, member, observer] = await Promise.all(contexts.map((context) => context.newPage()));
      const health = await guest.request.get("/api/health");
      expect(health.status()).toBe(200);
      expect(await health.json()).toMatchObject({ status: "ok", database: "mysql" });
      await use({ guest, owner, member, observer });
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  },
});

async function publish(owner, now, visibility) {
  const suffix = randomUUID().slice(0, 8);
  const room = visibility === "PRIVATE_ROOM";
  const title = `AT-02 ${room ? "私人房間" : "指定名單"} ${suffix}`;
  const description = `僅供獲授權的參與者查看的活動內容 ${suffix}`;
  const location = `受限集合處 ${suffix}`;
  const start = now + 5 * day;

  await owner.goto("/#/create");
  await owner.getByLabel("活動名稱 *").fill(title);
  await owner.getByLabel("活動介紹 *").fill(description);
  await owner.getByLabel("活動類型 *").selectOption("SOCIAL");
  await owner.getByLabel("存取模式 *").selectOption(visibility);
  await owner.getByRole("checkbox", { name: "聚會", exact: true }).check();
  await owner.getByLabel("活動地區 *").selectOption("臺北市");
  await owner.getByLabel("活動地點 *").fill(location);
  await owner.getByLabel("活動開始 *").fill(taipeiDateTime(start));
  await owner.getByLabel("活動結束 *").fill(taipeiDateTime(start + 2 * hour));
  await owner.getByLabel("報名開始 *").fill(taipeiDateTime(now - day));
  await owner.getByLabel("報名截止 *").fill(taipeiDateTime(start - 3 * hour));
  await owner.getByLabel("審核方式 *").selectOption(room ? "MANUAL" : "AUTO");
  if (room) {
    await owner.getByLabel("六位房間碼 *").fill(initialCode);
    await owner.getByLabel("人數上限 *").fill("2");
  } else {
    await expect(owner.getByLabel("人數上限 *")).toHaveCount(0);
  }
  await owner.getByRole("button", { name: "確認發布資訊" }).click();
  await expect(owner.getByRole("heading", { name: "確認活動資訊" })).toBeVisible();
  const { id } = await submitThroughUI(owner, "/api/events", "POST", 201, () =>
    owner.getByRole("button", { name: "確認資訊並發布" }).click());
  await expect(owner.getByRole("heading", { name: title, exact: true })).toBeVisible();
  return { id, title, description, location };
}

async function absentFromExplore(page, event) {
  await page.goto("/#/");
  await page.getByRole("textbox", { name: "搜尋活動" }).fill(event.title);
  await expect(page.getByRole("heading", { name: "還沒找到合適的活動" })).toBeVisible();
  await expect(page.getByRole("heading", { name: event.title, exact: true })).toHaveCount(0);
}

async function hiddenDetail(page, event, url = eventRoute(event.id)) {
  await page.goto(url);
  await expect(page.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: event.title, exact: true })).toHaveCount(0);
  await expect(page.getByText(event.description, { exact: true })).toHaveCount(0);
  await expect(page.getByText(event.location, { exact: true })).toHaveCount(0);
}

async function rejectedPost(page, path, status, message) {
  const response = await page.request.post(path, { headers: { "X-JoinPal-Request": "1" }, data: {} });
  expect(response.status()).toBe(status);
  expect(await response.json()).toEqual({ message, fields: {} });
}

async function enterRoom(page, code, status) {
  await page.goto("/#/room");
  const field = page.getByLabel("房間碼 *");
  await field.fill(code);
  await expect(field).toHaveValue(code);
  return submitThroughUI(page, "/api/rooms/verify", "POST", status, () =>
    page.getByRole("button", { name: "查看活動", exact: true }).click());
}

async function changeCode(owner, event, code, status) {
  await owner.getByRole("button", { name: "更換房間碼", exact: true }).click();
  const dialog = owner.getByRole("dialog", { name: "更換房間碼" });
  await dialog.getByLabel("新的房間碼 *").fill(code);
  return submitThroughUI(owner, `/api/events/${event.id}/room-code`, "POST", status, () =>
    dialog.getByRole("button", { name: "確認更換" }).click());
}

async function issueInvitation(owner, event) {
  const path = `/api/events/${event.id}/invitations`;
  await owner.getByLabel("受邀者 Email 或會員 ID").fill("nami@example.com");
  const member = await submitThroughUI(owner, `${path}/preview`, "POST", 200, () =>
    owner.getByRole("button", { name: "查詢會員", exact: true }).click());
  expect(member).toEqual({ id: "nami", nickname: "娜美" });
  const result = await submitThroughUI(owner, path, "POST", 201, () =>
    owner.getByRole("button", { name: "確認邀請", exact: true }).click());
  await expect(owner.getByText("已邀請 娜美", { exact: true })).toBeVisible();
  return result.id;
}

function invitationNotice(page, event, title) {
  return page.getByRole("article").filter({ hasText: event.title })
    .filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

test("AT-02 私人房間｜前導零房碼、待審報名及換碼後的存取", async ({ actors }) => {
  const { guest, owner, member, observer } = actors;
  let event;
  let registrationId;

  await test.step("Owner 發布私人房間，訪客與會員沒有房碼時看不到活動", async () => {
    await signIn(owner, "luffy");
    const { serverTime } = await readState(guest);
    event = await publish(owner, serverTime, "PRIVATE_ROOM");
    await absentFromExplore(guest, event);
    expect((await readState(guest)).events).not.toContainEqual(expect.objectContaining({ id: event.id }));
    await signIn(member, "zoro");
    await signIn(observer, "sanji");
    await hiddenDetail(observer, event);
    await rejectedPost(observer, applyPath(event.id), 404, "找不到活動");
    expect(await enterRoom(observer, wrongCode, 404)).toEqual({ message: invalidCode, fields: {} });
    await expect(observer.getByText(invalidCode, { exact: true })).toBeVisible();
    expect((await readState(observer)).events).not.toContainEqual(expect.objectContaining({ id: event.id }));
  });

  await test.step("正確房碼只開放存取，會員另行申請才建立待審紀錄", async () => {
    expect(await enterRoom(member, initialCode, 200)).toEqual({ eventId: event.id });
    await expect(member.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    await expect(member.getByRole("button", { name: "申請報名", exact: true })).toBeEnabled();
    const snapshot = await readState(member);
    expect(snapshot.events.find((entry) => entry.id === event.id)).toMatchObject({ roomCode: "", approvedCount: 0 });
    expect(snapshot.registrations.filter((row) => row.eventId === event.id)).toEqual([]);
    registrationId = await apply(member, event, "申請報名", "PENDING", "申請已送出，請等候主辦審核。");

    expect(await enterRoom(observer, initialCode, 200)).toEqual({ eventId: event.id });
    await expect(observer.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    expect((await readState(observer)).registrations.filter((row) => row.eventId === event.id)).toEqual([]);
  });

  await test.step("換碼保留有效報名者通行，僅驗過舊碼者失去權限", async () => {
    await owner.goto(`/#/hosting/${event.id}`);
    expect(await changeCode(owner, event, replacementCode, 200)).toEqual({ ok: true });
    await expect(owner.getByText("房間碼已更新，舊碼已失效", { exact: true })).toBeVisible();
    expect(await changeCode(owner, event, initialCode, 409)).toMatchObject({ message: "此房間碼已被使用，請換一組" });
    await expect(owner.getByRole("dialog").getByText("此房間碼已被使用，請換一組", { exact: true })).toBeVisible();
    await owner.getByRole("dialog").getByRole("button", { name: "取消", exact: true }).click();
    await owner.reload();
    expect((await readState(owner)).events.find((entry) => entry.id === event.id).roomCode).toBe(replacementCode);

    await member.reload();
    await expect(member.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    await expect(member.getByRole("button", { name: "查看我的報名", exact: true })).toBeVisible();
    expect((await readState(member)).registrations.find((row) => row.id === registrationId)).toMatchObject({
      eventId: event.id, userId: "zoro", status: "PENDING",
    });
    await observer.reload();
    await expect(observer.getByRole("heading", { name: "找不到這場活動", exact: true })).toBeVisible();
    expect(await enterRoom(observer, initialCode, 404)).toEqual({ message: invalidCode, fields: {} });
    await expect(observer.getByText(invalidCode, { exact: true })).toBeVisible();
    expect(await enterRoom(observer, replacementCode, 200)).toEqual({ eventId: event.id });
    await expect(observer.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
  });
});

test("AT-02 指定名單｜帳號綁定、撤銷後本人歷史及重新邀請", async ({ actors }) => {
  const { guest, owner, member, observer } = actors;
  let event;
  let invitationId;
  let registrationId;
  let invitationURL;

  await test.step("Owner 發布指定名單活動並透過 UI 對指定帳號發邀", async () => {
    await signIn(owner, "luffy");
    const { serverTime } = await readState(guest);
    event = await publish(owner, serverTime, "INVITATION_ONLY");
    await absentFromExplore(guest, event);
    expect((await readState(guest)).events).not.toContainEqual(expect.objectContaining({ id: event.id }));
    await signIn(member, "nami");
    await signIn(observer, "sanji");
    await hiddenDetail(member, event);
    await owner.goto(`/#/hosting/${event.id}`);
    invitationId = await issueInvitation(owner, event);
  });

  await test.step("第三人開轉傳連結無內容，受邀者同意後才可另行報名", async () => {
    await member.goto("/#/notifications");
    const link = invitationNotice(member, event, "活動邀請").getByRole("link", { name: "邀請連結" });
    await expect(link).toHaveAttribute("href", `#/invitations/${invitationId}`);
    invitationURL = new URL(await link.getAttribute("href"), member.url()).href;
    await hiddenDetail(observer, event);
    await hiddenDetail(observer, event, invitationURL);
    await rejectedPost(observer, `/api/invitations/${invitationId}/accept`, 404, "找不到這筆邀請");
    const outsider = await readState(observer);
    expect(outsider.events.filter((entry) => entry.id === event.id)).toEqual([]);
    expect(outsider.invitations.filter((entry) => entry.eventId === event.id)).toEqual([]);
    expect(outsider.notifications.filter((entry) => entry.eventId === event.id)).toEqual([]);

    await link.click();
    await expect(member.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    await expect(member.getByRole("button", { name: "我要參加", exact: true })).toHaveCount(0);
    await rejectedPost(member, applyPath(event.id), 403, "請先取得並同意有效的活動邀請");
    await submitThroughUI(member, `/api/invitations/${invitationId}/accept`, "POST", 200, () =>
      member.getByRole("button", { name: "同意", exact: true }).click());
    await expect(member.getByRole("button", { name: "我要參加", exact: true })).toBeEnabled();
    await expect(member.getByText("指定名單活動不設人數上限與候補。", { exact: true })).toBeVisible();
    await expect(member.getByRole("button", { name: "加入候補", exact: true })).toHaveCount(0);
    await expect(member.getByText(/^\/\s*\d+ 人已加入$/)).toHaveCount(0);
    const accepted = await readState(member);
    expect(accepted.invitations.find((entry) => entry.id === invitationId)).toMatchObject({ status: "ACCEPTED", usable: true });
    expect(accepted.events.find((entry) => entry.id === event.id)).toMatchObject({ capacity: null, approvedCount: 0 });
    expect(accepted.registrations.filter((row) => row.eventId === event.id)).toEqual([]);
    await absentFromExplore(member, event);
    registrationId = await apply(member, event, "我要參加", "APPROVED", "你已正式加入這場活動。");
  });

  await test.step("撤銷取消報名並通知，重載後活動詳情受限且保留本人最小歷史", async () => {
    await owner.getByRole("button", { name: "撤銷", exact: true }).click();
    await submitThroughUI(owner, `/api/invitations/${invitationId}/revoke`, "POST", 200, () =>
      owner.getByRole("dialog", { name: "撤銷這筆邀請" }).getByRole("button", { name: "確認撤銷" }).click());
    await expect(owner.getByText("邀請已撤銷", { exact: true })).toBeVisible();
    await owner.reload();
    const ownerView = await readState(owner);
    const ownerRow = ownerView.registrations.find((row) => row.id === registrationId);
    expect(ownerRow).toMatchObject({
      status: "CANCELLED", closedResult: "INVITATION_REVOKED", appliedAt: expect.any(Number), closedAt: expect.any(Number),
    });
    expect(ownerView.invitations.find((entry) => entry.id === invitationId).status).toBe("REVOKED");

    await member.reload();
    await hiddenDetail(member, event);
    await hiddenDetail(member, event, invitationURL);
    await rejectedPost(member, applyPath(event.id), 404, "找不到活動");
    await member.goto("/#/notifications");
    await expect(invitationNotice(member, event, "活動邀請已撤銷"))
      .toContainText("主辦已撤銷你的邀請，相關報名也已取消。");
    const revoked = await readState(member);
    expect(revoked.notifications.filter((entry) => entry.eventId === event.id && entry.title === "活動邀請已撤銷")).toHaveLength(1);
    expect(revoked.events).not.toContainEqual(expect.objectContaining({ id: event.id }));
    expect(JSON.stringify(revoked)).not.toContain(event.description);
    expect(JSON.stringify(revoked)).not.toContain(event.location);
    const ownHistory = revoked.registrations.filter((row) => row.eventId === event.id);
    expect(ownHistory).toEqual([expect.objectContaining({
      id: registrationId, eventId: event.id, userId: "nami", status: "CANCELLED", closedResult: "INVITATION_REVOKED",
      appliedAt: ownerRow.appliedAt, closedAt: ownerRow.closedAt,
    })]);
    const [row] = ownHistory;

    await member.goto("/#/registrations");
    await member.reload();
    await expect(member.getByRole("heading", { name: "我的報名", exact: true })).toBeVisible();
    // FR-038 with FR-029/FR-030: the cancelled record stays, under a generic title, because the event itself is hidden.
    const history = titledArticle(member, "受邀活動（邀請已撤銷）");
    await expect(history, "本人重新載入我的報名後仍可看見已取消紀錄").toHaveCount(1);
    await expect(history.getByText("已取消", { exact: true })).toBeVisible();
    await expect(history.getByText(`報名時間：${formatTime(row.appliedAt)}`, { exact: true })).toBeVisible();
    await expect(history.getByText(
      `主辦已撤銷邀請，報名已於 ${formatTime(row.closedAt)} 取消，活動內容已無法查看。`, { exact: true },
    )).toBeVisible();
    await expect(history.getByRole("link")).toHaveCount(0);
    await expect(member.getByText(event.title)).toHaveCount(0);
    await expect(member.getByText(event.description)).toHaveCount(0);
    await expect(member.getByText(event.location)).toHaveCount(0);
    await expect(member.locator(`a[href*="${event.id}"]`)).toHaveCount(0);
  });

  await test.step("Owner 對同一會員再邀，新邀請可使用，舊邀請與原取消報名保留", async () => {
    const newInvitationId = await issueInvitation(owner, event);
    expect(newInvitationId).not.toBe(invitationId);
    await member.goto("/#/notifications");
    await member.reload();
    const newLink = member.getByRole("link", { name: "邀請連結" })
      .and(member.locator(`a[href="#/invitations/${newInvitationId}"]`));
    await newLink.click();
    await expect(member.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
    await submitThroughUI(member, `/api/invitations/${newInvitationId}/accept`, "POST", 200, () =>
      member.getByRole("button", { name: "同意", exact: true }).click());
    await expect(member.getByRole("button", { name: "我要參加", exact: true })).toBeEnabled();
    const finalState = await readState(owner);
    expect(finalState.invitations.filter((entry) => entry.eventId === event.id)).toEqual(expect.arrayContaining([
      expect.objectContaining({ id: invitationId, status: "REVOKED" }),
      expect.objectContaining({ id: newInvitationId, status: "ACCEPTED" }),
    ]));
    expect(finalState.registrations.filter((row) => row.eventId === event.id)).toEqual([
      expect.objectContaining({ id: registrationId, status: "CANCELLED" }),
    ]);
  });
});
