import { randomUUID } from "node:crypto";
import { expect, test } from "../playwright.js";
import { apply, day, eventRoute, hour, readState, signIn, submitThroughUI, taipeiDateTime, titledArticle } from "./helpers.js";

async function publish(owner) {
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

test("AT-08-01｜下架後仍可唯讀查看本人的已核准報名", async ({ browser, baseURL }) => {
  const contexts = await Promise.all(Array.from({ length: 5 }, () => browser.newContext({ baseURL })));
  try {
    const [owner, member, admin, observer, guest] = await Promise.all(contexts.map((context) => context.newPage()));
    await Promise.all([signIn(owner, "luffy"), signIn(member, "zoro"), signIn(admin, "nami"), signIn(observer, "sanji")]);
    expect((await readState(admin)).user.role).toBe("ADMIN");

    const event = await publish(owner);
    const registrationId = await apply(member, event, "我要參加", "APPROVED", "你已正式加入這場活動。");
    const before = (await readState(member)).registrations.find(({ id }) => id === registrationId);
    expect(before).toMatchObject({ id: registrationId, eventId: event.id, userId: "zoro",
      status: "APPROVED", appliedAt: expect.any(Number) });
    const { id, eventId, userId, status, appliedAt } = before;

    await admin.goto("/#/admin/events");
    await admin.getByLabel("活動 ID", { exact: true }).fill(event.id);
    await admin.getByRole("button", { name: "查詢管理目標", exact: true }).click();
    await admin.getByLabel("管理原因（1～1,000 字）").fill("行政下架驗收");
    await submitThroughUI(admin, `/api/admin/events/${event.id}/takedown`, "POST", 200, async () => {
      await admin.getByRole("button", { name: "下架活動", exact: true }).click();
      await admin.getByRole("dialog").getByRole("button", { name: "確認執行" }).click();
    });

    const memberState = await readState(member);
    expect(memberState.registrations.filter((row) => row.eventId === event.id)).toEqual([
      expect.objectContaining({ id, eventId, userId, status, appliedAt }),
    ]);
    expect(memberState.events.some((row) => row.id === event.id)).toBe(false);
    expect(JSON.stringify(memberState)).not.toContain(event.description);
    expect(JSON.stringify(memberState)).not.toContain(event.location);
    for (const page of [observer, guest]) {
      expect((await readState(page)).registrations.some((row) => row.eventId === event.id)).toBe(false);
    }
    const ownerState = await readState(owner);
    expect(ownerState.events.find((row) => row.id === event.id)).toMatchObject({ status: "TAKEN_DOWN" });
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
    const cancel = await member.request.post(`/api/registrations/${registrationId}/cancel`, {
      headers: { "X-JoinPal-Request": "1" },
      data: { confirmed: true },
    });
    expect(cancel.status()).toBe(400);
    expect(await cancel.json()).toMatchObject({ message: "活動已取消或下架，報名已關閉" });
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
