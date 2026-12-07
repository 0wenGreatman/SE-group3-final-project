import { randomUUID } from "node:crypto";
import { expect, test } from "../playwright.js";
import { day, eventRoute, hour, readState, signIn, submitThroughUI, taipeiDateTime } from "./helpers.js";

async function publish(owner) {
  const { serverTime } = await readState(owner);
  const title = `AT-09 主辦交接 ${randomUUID().slice(0, 8)}`;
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
  return (await readState(owner)).events.find((event) => event.id === id);
}

function adminAction(page, path, label, status = 200) {
  return submitThroughUI(page, path, "POST", status, async () => {
    await page.getByRole("button", { name: label, exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "確認執行" }).click();
  });
}

test("AT-09／AT-10｜候選人同意後移轉，Admin 獨立復開並保留原時程", async ({ browser, baseURL }) => {
  const contexts = [];
  try {
    for (let index = 0; index < 3; index += 1) {
      contexts.push(await browser.newContext({ baseURL }));
    }
    const [admin, owner, nominee] = await Promise.all(contexts.map((context) => context.newPage()));
    await Promise.all([signIn(admin, "nami"), signIn(owner, "luffy"), signIn(nominee, "zoro")]);
    expect((await readState(admin)).user.role).toBe("ADMIN");
    const event = await publish(owner);
    const adminPath = `/api/admin/events/${event.id}`;
    const reason = admin.getByLabel("管理原因（1～1,000 字）");
    let nomination;

    await test.step("下架活動並提名無共辦活動的合格會員", async () => {
      await admin.goto("/#/admin/events");
      await admin.getByLabel("活動 ID", { exact: true }).fill(event.id);
      await admin.getByRole("button", { name: "查詢管理目標", exact: true }).click();
      await reason.fill("處置後確認活動內容，待複查。");
      await adminAction(admin, `${adminPath}/takedown`, "下架活動");
      await reason.fill("主辦已書面同意交接，已核對活動管理紀錄。");
      await admin.getByLabel("交接依據").selectOption("OWNER_CONSENT");
      await admin.getByLabel("接任候選人").selectOption("zoro");
      nomination = await adminAction(admin, `${adminPath}/nominations`, "提名接任主辦", 201);
      expect(nomination.status).toBe("PENDING");
    });

    await test.step("候選人可回覆提名，活動詳情仍受權限保護", async () => {
      await nominee.goto(eventRoute(event.id));
      await expect(nominee.getByRole("heading", { name: "找不到這場活動" })).toBeVisible();
      await nominee.goto("/#/notifications");
      const nominations = nominee.getByRole("region", { name: "主辦接任提名" });
      await expect(nominations.getByText(event.title, { exact: true })).toBeVisible();
      await expect(nominations.getByRole("link")).toHaveCount(0);
      const response = await submitThroughUI(nominee, `/api/ownership-nominations/${nomination.id}/respond`, "POST", 200,
        () => nominations.getByRole("button", { name: "接受提名" }).click());
      expect(response.status).toBe("ACCEPTED");
      expect((await readState(nominee)).events.find(({ id }) => id === event.id)).toBeUndefined();
    });

    await test.step("確認移轉時活動仍維持下架，之後另作判定復開", async () => {
      await admin.getByRole("button", { name: "重新載入管理狀態" }).click();
      const transferred = await adminAction(admin, `${adminPath}/transfer`, "確認主辦權移轉");
      expect(transferred).toMatchObject({ id: event.id, ownerId: "zoro", status: "TAKEN_DOWN" });
      await reason.fill("複查後確認原下架處置有誤。");
      await admin.getByLabel("復開判定").selectOption("ORIGINAL_DECISION_INCORRECT");
      const reopened = await adminAction(admin, `${adminPath}/reopen`, "重新開啟活動");
      expect(reopened).toMatchObject({ id: event.id, ownerId: "zoro", status: "OPEN" });
      await nominee.goto(eventRoute(event.id));
      await expect(nominee.getByRole("heading", { name: event.title, exact: true })).toBeVisible();
      const refreshed = (await readState(nominee)).events.find(({ id }) => id === event.id);
      const { id, createdBy, startAt, endAt, regStartAt, regEndAt } = event;
      expect(refreshed).toMatchObject({ id, createdBy, startAt, endAt, regStartAt, regEndAt, ownerId: "zoro", status: "OPEN" });
    });
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
