import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { expect, test } from "../playwright.js";
import { day, hour, readState, signIn, submitThroughUI, taipeiDateTime } from "./helpers.js";

const halfHour = hour / 2;
const fixturePath = fileURLToPath(new URL("./poll_fixture.py", import.meta.url));
const ownGrid = (page) => page.getByRole("group", { name: "可參與時段", exact: true });
const slotLabel = (slot) => `${slot.date} ${taipeiDateTime(slot.start).slice(11)} 至 ${taipeiDateTime(slot.end).slice(11)}`;
const button = (target, name) => target.getByRole("button", { name, exact: true });

function runFixture(...args) {
  execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], { timeout: 10_000 });
}

async function pollDetail(page, path) {
  const response = await page.request.get(path, { maxRetries: 1 });
  expect(response.status()).toBe(200);
  return response.json();
}

async function createPoll(owner, title, dates, deadline) {
  await owner.goto("/#/polls/create");
  await owner.getByLabel("主題名稱 *").fill(title);
  await owner.getByLabel("描述", { exact: true }).fill("由兩個不連續日期驗收時段回覆與活動草稿。");
  await owner.getByLabel("候選日期 1", { exact: true }).fill(dates[0]);
  await button(owner, "新增候選日期").click();
  await owner.getByLabel("候選日期 2", { exact: true }).fill(dates[1]);
  const starts = owner.getByRole("combobox", { name: "開始", exact: true });
  const ends = owner.getByRole("combobox", { name: "結束", exact: true });
  await starts.nth(0).selectOption("18:00");
  await ends.nth(0).selectOption("20:00");
  await starts.nth(1).selectOption("10:00");
  await ends.nth(1).selectOption("12:00");
  await owner.getByLabel("調查截止 *").fill(taipeiDateTime(deadline));
  await owner.getByLabel("存取模式 *").selectOption("PUBLIC");
  return submitThroughUI(owner, "/api/polls", "POST", 201, () => button(owner, "提交並開放調查").click());
}

async function dragSlots(page, first, last) {
  await first.scrollIntoViewIfNeeded();
  await last.scrollIntoViewIfNeeded();
  const from = await first.boundingBox();
  const to = await last.boundingBox();
  expect(from).not.toBeNull();
  expect(to).not.toBeNull();
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  try {
    await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 4 });
  } finally {
    await page.mouse.up();
  }
}

async function submitReply(page, path) {
  await submitThroughUI(page, `${path}/reply`, "PUT", 200, () => button(page, "儲存我的回覆").click());
  await expect(page.getByText("回覆已儲存", { exact: true })).toBeVisible();
}

async function expectOwnReply(page, path, slots) {
  const data = await pollDetail(page, path);
  expect([...data.ownReply.slotIds].sort()).toEqual(slots.map((slot) => slot.id).sort());
  for (const field of ["counts", "respondents", "responses", "availability"]) {
    expect(data).not.toHaveProperty(field);
  }
  const selected = ownGrid(page).getByRole("button", { pressed: true });
  await expect(selected).toHaveCount(slots.length);
  for (const slot of slots) {
    await expect(button(ownGrid(page), slotLabel(slot))).toHaveAttribute("aria-pressed", "true");
  }
  await expect(page.getByRole("heading", { name: "時段統計", exact: true })).toHaveCount(0);
  return data.ownReply;
}

async function expectAggregate(page, path, slots, counts) {
  const data = await pollDetail(page, path);
  expect(data.canManage).toBe(true);
  expect(data.ownReply).toBeNull();
  expect(data.counts).toEqual(counts);
  expect([...data.respondents].sort((a, b) => a.id.localeCompare(b.id))).toEqual([
    { id: "nami", nickname: "娜美" },
    { id: "zoro", nickname: "索隆" },
  ]);
  expect(data).not.toHaveProperty("responses");
  expect(data).not.toHaveProperty("availability");
  await expect(page.getByRole("heading", { name: "時段統計", exact: true })).toBeVisible();
  const grid = page.getByRole("group", { name: "各時段可參與人數", exact: true });
  for (const slot of slots) {
    await expect(button(grid, `${slotLabel(slot)}，${counts[slot.id]} 人可參加`)).toBeVisible();
  }
  const names = page.getByRole("list").filter({ has: page.getByRole("listitem").filter({ hasText: /^索隆$/ }) });
  await expect(names.getByRole("listitem")).toHaveText(data.respondents.map(({ nickname }) => nickname));
  return data;
}

async function convertFromUI(owner, path, slots) {
  const grid = owner.getByRole("group", { name: "活動草稿時間", exact: true });
  for (const slot of slots) {
    await button(grid, slotLabel(slot)).click();
  }
  const { id } = await submitThroughUI(owner, `${path}/convert`, "POST", 201, () =>
    button(owner, "建立活動草稿").click());
  await expect(owner).toHaveURL(new RegExp(`#/edit/${id}$`));
  await expect(owner.getByRole("heading", { name: "編輯活動", exact: true })).toBeVisible();
  await expect(owner.getByLabel("活動開始 *")).toHaveValue(taipeiDateTime(slots[0].start));
  await expect(owner.getByLabel("活動結束 *")).toHaveValue(taipeiDateTime(slots.at(-1).end));
  return id;
}

test("AT-03 時間調查轉草稿｜回覆隔離、截止及兩份活動草稿", async ({ browser, baseURL }) => {
  test.setTimeout(180_000);
  const contexts = [];
  try {
    for (let index = 0; index < 4; index += 1) {
      contexts.push(await browser.newContext({ baseURL }));
    }
    const [owner, zoro, nami, admin] = await Promise.all(contexts.map((context) => context.newPage()));
    for (const page of [owner, zoro, nami, admin]) {
      page.setDefaultTimeout(15_000);
    }
    const health = await owner.request.get("/api/health");
    expect(health.status()).toBe(200);
    expect(await health.json()).toMatchObject({ status: "ok", database: "mysql" });

    const title = `AT-03 ${randomUUID().slice(0, 8)} 時間調查`;
    const { serverTime } = await readState(owner);
    const dates = [5, 8].map((days) => taipeiDateTime(serverTime + days * day).slice(0, 10));
    let pollId, path, route, slots, firstReply, secondReply, counts;

    await test.step("建立公開調查，確認兩個不連續候選日的半小時格點", async () => {
      runFixture("prepare-admin");
      await signIn(owner, "luffy");
      await signIn(zoro, "zoro");
      await signIn(nami, "nami");
      await signIn(admin, "sanji");
      expect((await readState(admin)).user.role).toBe("ADMIN");
      ({ id: pollId } = await createPoll(owner, title, dates, serverTime + 2 * hour));
      path = `/api/polls/${pollId}`;
      route = `/#/polls/${pollId}`;
      await expect(owner.getByRole("heading", { name: title, exact: true })).toBeVisible();
      const detail = await pollDetail(owner, path);
      expect(detail).toMatchObject({ id: pollId, title, accessMode: "PUBLIC", canReply: true, canEdit: true });
      slots = detail.slots;
      expect(slots.map((slot) => slot.date)).toEqual(dates.flatMap((date) => Array(4).fill(date)));
      expect(slots.map((slot) => taipeiDateTime(slot.start).slice(11)))
        .toEqual(["18:00", "18:30", "19:00", "19:30", "10:00", "10:30", "11:00", "11:30"]);
      expect(slots.map((slot) => slot.end - slot.start)).toEqual(Array(8).fill(halfHour));
      await expect(ownGrid(owner).getByRole("button")).toHaveCount(8);
      await expect(button(owner, "建立活動草稿")).toHaveCount(0);
    });

    await test.step("兩位會員拖曳或點選後修改，各自重載只看見自己的回覆", async () => {
      await zoro.goto(route);
      const zoroCell = (slot) => button(ownGrid(zoro), slotLabel(slot));
      await dragSlots(zoro, zoroCell(slots[0]), zoroCell(slots[1]));
      await expect(ownGrid(zoro).getByRole("button", { pressed: true })).toHaveCount(2);
      await submitReply(zoro, path);
      await expectOwnReply(zoro, path, [slots[0], slots[1]]);
      await zoroCell(slots[0]).click();
      await zoroCell(slots[4]).click();
      await submitReply(zoro, path);

      await nami.goto(route);
      const namiCell = (slot) => button(ownGrid(nami), slotLabel(slot));
      await namiCell(slots[5]).click();
      await namiCell(slots[6]).click();
      await submitReply(nami, path);
      await expectOwnReply(nami, path, [slots[5], slots[6]]);
      await namiCell(slots[6]).click();
      await namiCell(slots[1]).click();
      await submitReply(nami, path);
      await zoro.reload();
      await nami.reload();
      firstReply = await expectOwnReply(zoro, path, [slots[1], slots[4]]);
      secondReply = await expectOwnReply(nami, path, [slots[1], slots[5]]);
    });

    await test.step("建立者與 Admin 只取得相同的各格人數和獨立回覆名單", async () => {
      counts = Object.fromEntries(slots.map((slot, index) => [slot.id, [0, 2, 0, 0, 1, 1, 0, 0][index]]));
      await owner.reload();
      await admin.goto(route);
      expect((await expectAggregate(owner, path, slots, counts)).canEdit).toBe(true);
      expect((await expectAggregate(admin, path, slots, counts)).canEdit).toBe(false);
    });

    await test.step("已開啟的回覆頁跨過截止後送出會收到 409，重載後停用格點", async () => {
      const staleCell = button(ownGrid(nami), slotLabel(slots[7]));
      await expect(staleCell).toBeEnabled();
      runFixture("expire", pollId, title);
      await staleCell.click();
      const result = await submitThroughUI(nami, `${path}/reply`, "PUT", 409, () => button(nami, "儲存我的回覆").click());
      expect(result.message).toBe("調查已截止，不能修改回覆");
      await expect(nami.getByRole("alert")).toContainText(result.message);
      await nami.reload();
      await expect(nami.getByText("調查已截止，回覆無法再修改。", { exact: true })).toBeVisible();
      await expect(staleCell).toBeDisabled();
      await expect(button(nami, "儲存我的回覆")).toHaveCount(0);
      expect(await expectOwnReply(nami, path, [slots[1], slots[5]])).toEqual(secondReply);
    });

    await test.step("建立者能轉兩份不同時段的活動草稿，原調查與回覆完整保留", async () => {
      await admin.reload();
      await expect(admin.getByText("調查已截止，回覆無法再修改。", { exact: true })).toBeVisible();
      await expect(button(admin, "建立活動草稿")).toHaveCount(0);
      const denied = await admin.request.post(`${path}/convert`, {
        headers: { "X-JoinPal-Request": "1" }, data: { slotIds: [slots[0].id, slots[1].id] },
      });
      expect(denied.status()).toBe(403);
      expect(await denied.json()).toMatchObject({ message: "只有建立者可以轉成活動草稿" });

      await owner.reload();
      const conversionGrid = owner.getByRole("group", { name: "活動草稿時間", exact: true });
      const first = button(conversionGrid, slotLabel(slots[0]));
      const otherDay = button(conversionGrid, slotLabel(slots[4]));
      await first.click();
      await otherDay.click();
      await expect(button(owner, "建立活動草稿")).toBeDisabled();
      await first.click();
      await otherDay.click();

      const firstDraft = await convertFromUI(owner, path, slots.slice(0, 2));
      await owner.goto(route);
      const secondDraft = await convertFromUI(owner, path, slots.slice(6, 8));
      expect(secondDraft).not.toBe(firstDraft);
      const state = await readState(owner);
      const drafts = state.events.filter((event) => event.sourcePollId === pollId);
      expect(drafts).toHaveLength(2);
      expect(drafts).toEqual(expect.arrayContaining([
        expect.objectContaining({ id: firstDraft, title, status: "DRAFT", publishedAt: null, startAt: slots[0].start, endAt: slots[1].end }),
        expect.objectContaining({ id: secondDraft, title, status: "DRAFT", publishedAt: null, startAt: slots[6].start, endAt: slots[7].end }),
      ]));
      expect(state.registrations.filter((row) => [firstDraft, secondDraft].includes(row.eventId))).toEqual([]);

      await owner.goto(route);
      await zoro.reload();
      await nami.reload();
      const original = await expectAggregate(owner, path, slots, counts);
      expect(original).toMatchObject({ id: pollId, title, slots, canReply: false });
      expect(await expectOwnReply(zoro, path, [slots[1], slots[4]])).toEqual(firstReply);
      expect(await expectOwnReply(nami, path, [slots[1], slots[5]])).toEqual(secondReply);
    });
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
