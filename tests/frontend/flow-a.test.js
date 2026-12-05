import test from "node:test";
import assert from "node:assert/strict";
import { createRepository, STORAGE_KEY } from "../../code/frontend/src/mock-repository.js";
import {
  DEMO_PASSWORD,
  MINUTE,
  approvedCount,
  canCancelEvent,
  cancelMode,
  canCheckIn,
  canCloseEarly,
  freeSeats,
  hostTab,
  handedOverDraft,
  inviteeRows,
  manualOfferWindow,
  openOffer,
  invitationStatus,
  validateShare,
  canReview,
  eventStatus,
  exploreStatus,
  filterEvents,
  taipeiInput,
  timestamp,
  validateEvent,
  validateRegistration,
  waitlistRank,
  sortRegistrations,
} from "../../code/frontend/src/domain.js";

function memory() {
  const data = new Map();
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, val) => data.set(key, val),
    removeItem: (key) => data.delete(key),
  };
}
function setup() {
  let now = Date.parse("2026-11-01T10:00:00+08:00");
  const storage = memory(),
    session = memory();
  const api = createRepository(storage, session, () => now);
  return {
    api,
    storage,
    session,
    time: (value) => {
      now = value;
    },
    now: () => now,
    login: (name) => api.login(`${name}@example.com`, DEMO_PASSWORD),
    edit: (fn) => {
      const data = JSON.parse(storage.getItem(STORAGE_KEY));
      fn(data);
      storage.setItem(STORAGE_KEY, JSON.stringify(data));
    },
  };
}
const registration = {
  name: "測試會員",
  nickname: "小林",
  email: "person@example.com",
  password: "這是有效的測試密碼12345678",
  confirmPassword: "這是有效的測試密碼12345678",
  birthday: "2000-01-01",
  gender: "OTHER",
};
const form = {
  title: "週末散步",
  description: "一起散步，帶好水壺。",
  location: "車站廣場",
  region: "臺北市",
  type: "SOCIAL",
  approvalMode: "AUTO",
  categories: ["CAT-006"],
  capacity: "2",
  startAt: "2026-11-10T10:00",
  endAt: "2026-11-10T15:00",
  regStartAt: "2026-11-01T00:00",
  regEndAt: "2026-11-10T08:30",
};

test("註冊生日18歲邊界、Unicode密碼與不裁切", () => {
  const now = Date.parse("2026-11-01T00:00:00+08:00");
  assert.deepEqual(
    validateRegistration({ ...registration, birthday: "2008-11-01" }, now),
    {},
  );
  assert.ok(
    validateRegistration({ ...registration, birthday: "2008-11-02" }, now)
      .birthday,
  );
  assert.ok(
    validateRegistration({ ...registration, birthday: "2000-02-30" }, now)
      .birthday,
  );
  assert.ok(
    validateRegistration({ ...registration, password: "短密碼" }, now).password,
  );
});
test("未驗證會員被阻擋；Email驗證只成功一次；Email不分大小寫唯一", async () => {
  const s = setup();
  await s.api.register(registration);
  assert.throws(() => s.api.apply("sea"), /驗證/);
  const token = s.api.snapshot().mails[0].token;
  s.api.verify(token);
  assert.equal(s.api.snapshot().user.verified, true);
  assert.throws(() => s.api.verify(token), /已使用/);
  await assert.rejects(
    s.api.register({ ...registration, email: "PERSON@example.com" }),
    /已註冊/,
  );
  assert.equal(s.api.apply("sea").status, "APPROVED");
});
test("Auto成功、有效報名唯一、禁止主辦與共辦自報", async () => {
  const s = setup();
  await s.login("zoro");
  const row = s.api.apply("sea");
  assert.equal(row.status, "APPROVED");
  assert.equal(approvedCount(s.api.snapshot(), "sea"), 3);
  assert.throws(() => s.api.apply("sea"), /已經報名/);
  await s.login("luffy");
  assert.throws(() => s.api.apply("sea"), /主辦團隊/);
  s.edit((d) => d.events.find((e) => e.id === "sea").cohostIds.push("zoro"));
  await s.login("zoro");
  assert.throws(() => s.api.apply("sea"), /主辦團隊/);
});
test("Manual待審不佔名額、他人無權審核、核准後本人通知", async () => {
  const s = setup();
  await s.login("zoro");
  const row = s.api.apply("workshop");
  assert.equal(row.status, "PENDING");
  assert.equal(approvedCount(s.api.snapshot(), "workshop"), 0);
  assert.throws(() => s.api.review(row.id, "APPROVED"), /管理權限/);
  await s.login("luffy");
  assert.equal(s.api.review(row.id, "APPROVED"), "APPROVED");
  assert.throws(() => s.api.review(row.id, "APPROVED"), /已經處理/);
  assert.equal(
    s.api
      .snapshot()
      .notifications.filter(
        (n) => n.userId === "zoro" && n.source === `review:${row.id}`,
      ).length,
    1,
  );
});
test("額滿Auto及Manual轉候補，順位使用原始申請時間", async () => {
  const s = setup();
  await s.login("zoro");
  const row = s.api.apply("hike");
  assert.equal(row.status, "WAITLISTED");
  assert.equal(waitlistRank(s.api.snapshot(), row), 1);
  s.edit((d) => (d.events.find((e) => e.id === "workshop").capacity = 1));
  const zoro = s.api.apply("workshop");
  await s.login("luffy");
  assert.equal(s.api.review(zoro.id, "APPROVED"), "APPROVED");
  assert.equal(s.api.review("seed-5", "APPROVED"), "WAITLISTED");
  assert.equal(approvedCount(s.api.snapshot(), "workshop"), 1);
});
test("拒絕原因必填、儲存給本人、歷史保留且允許重新申請", async () => {
  const s = setup();
  await s.login("zoro");
  const row = s.api.apply("workshop");
  await s.login("luffy");
  assert.throws(() => s.api.review(row.id, "REJECTED", "  "), /1～500/);
  assert.equal(
    s.api.review(row.id, "REJECTED", "名單調整，歡迎下次參加"),
    "REJECTED",
  );
  await s.login("zoro");
  const next = s.api.apply("workshop");
  assert.notEqual(next.id, row.id);
  assert.equal(
    s.api.snapshot().registrations.find((r) => r.id === row.id).reason,
    "名單調整，歡迎下次參加",
  );
});
test("報名截止與審核截止分開；恰好簽到開啟時不可核准", async () => {
  const s = setup();
  await s.login("zoro");
  const row = s.api.apply("workshop");
  const event = s.api.snapshot().events.find((e) => e.id === "workshop");
  s.time(event.regEndAt);
  assert.throws(() => s.api.apply("workshop"), /報名期間/);
  assert.equal(eventStatus(event, s.now()), "CLOSED");
  assert.ok(canReview(event, s.now()));
  await s.login("luffy");
  assert.equal(s.api.review(row.id, "APPROVED"), "APPROVED");
  s.time(event.startAt - 30 * MINUTE);
  assert.equal(eventStatus(event, s.now()), "CHECKIN_OPEN");
  assert.throws(() => s.api.review("seed-5", "APPROVED"), /簽到/);
});
test("草稿名稱最低必填，發布完整欄位、分類及90分鐘邊界", async () => {
  const s = setup();
  await s.login("luffy");
  assert.deepEqual(validateEvent(form), {});
  assert.ok(validateEvent({ ...form, categories: [] }).categories);
  assert.ok(
    validateEvent({
      ...form,
      categories: ["CAT-001", "CAT-002", "CAT-003", "CAT-004"],
    }).categories,
  );
  assert.ok(validateEvent({ ...form, capacity: "1e2" }).capacity);
  assert.ok(validateEvent({ ...form, regEndAt: "2026-11-10T08:31" }).regEndAt);
  const draft = s.api.saveEvent(
    { title: "待整理的想法", categories: [], capacity: "" },
    undefined,
    false,
  );
  assert.ok(s.api.snapshot().events.find((e) => e.id === draft));
  assert.throws(() =>
    s.api.saveEvent(
      { title: "待整理的想法", categories: [], capacity: "" },
      draft,
      true,
    ),
  );
  const id = s.api.saveEvent(form, undefined, true);
  assert.equal(
    eventStatus(
      s.api.snapshot().events.find((e) => e.id === id),
      s.now(),
    ),
    "OPEN",
  );
});
test("發布後時間及模式鎖定、容量不可低於核准數、地點異動只通知有效報名", async () => {
  const s = setup();
  await s.login("luffy");
  const event = s.api.snapshot().events.find((e) => e.id === "sea");
  const values = {
    ...event,
    capacity: String(event.capacity),
    ...Object.fromEntries(
      ["startAt", "endAt", "regStartAt", "regEndAt"].map((k) => [
        k,
        taipeiInput(event[k]),
      ]),
    ),
  };
  assert.throws(
    () => s.api.saveEvent({ ...values, approvalMode: "MANUAL" }, "sea", true),
    /發布後/,
  );
  assert.throws(
    () => s.api.saveEvent({ ...values, capacity: "1" }, "sea", true),
    /人數上限/,
  );
  s.api.saveEvent({ ...values, location: "新集合處" }, "sea", true);
  assert.equal(
    s.api.snapshot().notifications.filter((n) => n.title === "活動地點更新")
      .length,
    2,
  );
});
test("分類OR、結果去重、私人/草稿/下架排除、日期含兩端", () => {
  const s = setup();
  const events = s.api.snapshot().events;
  const result = filterEvents(
    events,
    { categories: ["CAT-001", "CAT-006"] },
    s.now(),
  );
  assert.equal(result.length, 3);
  assert.equal(new Set(result.map((e) => e.id)).size, 3);
  assert.equal(
    filterEvents([
      { ...events[0], visibility: "PRIVATE_ROOM" },
      { ...events[0], publishedAt: null },
      { ...events[0], status: "TAKEN_DOWN" },
    ]).length,
    0,
  );
  const day = taipeiInput(events[0].startAt).slice(0, 10);
  assert.equal(filterEvents(events, { from: day, to: day }, s.now()).length, 1);
});
test("密碼重設錯誤不消耗連結、成功撤銷跨session登入、舊密碼與舊連結不可用", async () => {
  const s = setup();
  await s.login("zoro");
  const session2 = memory();
  const second = createRepository(s.storage, session2, s.now);
  await second.login("zoro@example.com", DEMO_PASSWORD);
  s.api.requestMail("zoro@example.com", "RESET");
  const token = s.api.snapshot().mails[0].token;
  await assert.rejects(s.api.resetPassword(token, "invalid", "invalid"));
  assert.equal(s.api.snapshot().mails[0].usedAt, null);
  const password = "更新的密碼1234567890";
  await s.api.resetPassword(token, password, password);
  assert.equal(second.snapshot().user, null);
  await assert.rejects(s.api.login("zoro@example.com", DEMO_PASSWORD));
  await s.api.login("zoro@example.com", password);
  await assert.rejects(s.api.resetPassword(token, password, password));
});
test("驗證連結30分鐘到期，重設重寄撤銷舊鏈，通知只能標記本人", async () => {
  const s = setup();
  await s.api.register(registration);
  const token = s.api.snapshot().mails[0].token;
  s.time(s.now() + 30 * MINUTE);
  assert.throws(() => s.api.verify(token), /過期/);
  s.api.requestMail(registration.email, "VERIFY");
  s.api.verify(s.api.snapshot().mails[0].token);
  s.api.apply("sea");
  const hostNotice = s.api
    .snapshot()
    .notifications.find((n) => n.userId === "luffy");
  s.api.markRead(hostNotice.id);
  assert.equal(
    s.api.snapshot().notifications.find((n) => n.id === hostNotice.id).readAt,
    null,
  );
  s.api.requestMail(registration.email, "RESET");
  const old = s.api.snapshot().mails[0].token;
  s.time(s.now() + MINUTE);
  s.api.requestMail(registration.email, "RESET");
  await assert.rejects(
    s.api.resetPassword(
      old,
      "新的有效密碼1234567890",
      "新的有效密碼1234567890",
    ),
    /無效/,
  );
});
test("台灣時間不依瀏覽器時區漂移，非法日期拒絕", () => {
  assert.equal(
    taipeiInput(Date.parse("2026-11-01T00:00:00Z")),
    "2026-11-01T08:00",
  );
  assert.equal(
    timestamp("2026-11-01T08:00"),
    Date.parse("2026-11-01T00:00:00Z"),
  );
  assert.ok(Number.isNaN(timestamp("2026-02-30T08:00")));
});

test("私人房間碼須為六位 ASCII 數字，草稿可先不填", () => {
  const room = { ...form, visibility: "PRIVATE_ROOM" };
  for (const roomCode of ["", "12345", "1234567", "12a456", "１２３４５６"])
    assert.ok(validateEvent({ ...room, roomCode }).roomCode, roomCode);
  assert.equal(validateEvent({ ...room, roomCode: "012345" }).roomCode, undefined);
  assert.equal(validateEvent({ ...room, roomCode: "" }, false).roomCode, undefined);
  assert.equal(validateEvent({ ...form, roomCode: "" }).roomCode, undefined);
});

test("指定名單活動不檢查人數上限", () => {
  const invite = { ...form, visibility: "INVITATION_ONLY", capacity: "" };
  assert.equal(validateEvent(invite).capacity, undefined);
  assert.ok(validateEvent({ ...form, capacity: "" }).capacity);
});

test("簽到窗口為活動開始前 30 分鐘到活動結束", () => {
  const startAt = Date.parse("2026-12-01T10:00:00+08:00");
  const event = {
    publishedAt: 1,
    startAt,
    endAt: startAt + 120 * MINUTE,
    regStartAt: startAt - 2880 * MINUTE,
    regEndAt: startAt - 120 * MINUTE,
  };
  assert.equal(canCheckIn(event, startAt - 30 * MINUTE - 1), false);
  assert.equal(canCheckIn(event, startAt - 30 * MINUTE), true);
  assert.equal(canCheckIn(event, startAt + 60 * MINUTE), true);
  assert.equal(canCheckIn(event, event.endAt), false);
  assert.equal(canCheckIn({ ...event, status: "TAKEN_DOWN" }, startAt), false);
});

test("評價為 1～5 顆整數星，文字最多 300 字且可留空", () => {
  assert.deepEqual(validateShare({ eventId: "sea", rating: 5, text: "" }), {});
  assert.ok(validateShare({ eventId: "sea", rating: 0 }).rating);
  assert.ok(validateShare({ eventId: "sea", rating: 4.5 }).rating);
  assert.ok(validateShare({ eventId: "", rating: 3 }).eventId);
  assert.ok(validateShare({ eventId: "sea", rating: 3, text: "好".repeat(301) }).text);
  assert.deepEqual(validateShare({ rating: 3, text: "好".repeat(300) }, false), {});
});


test("邀請在報名截止後顯示為已過期，已回應的維持原狀態", () => {
  const startAt = Date.UTC(2026, 11, 1, 10);
  const event = {
    publishedAt: 1,
    status: "PUBLISHED",
    startAt,
    endAt: startAt + 120 * MINUTE,
    regStartAt: startAt - 2 * 24 * 60 * MINUTE,
    regEndAt: startAt - 120 * MINUTE,
  };
  const issued = { status: "ISSUED" };
  assert.equal(invitationStatus(issued, event, event.regEndAt - 1), "ISSUED");
  assert.equal(invitationStatus(issued, event, event.regEndAt), "EXPIRED");
  assert.equal(invitationStatus(issued, event, event.endAt + 1), "EXPIRED");
  assert.equal(
    invitationStatus({ status: "ACCEPTED" }, event, event.endAt + 1),
    "ACCEPTED",
  );
  assert.equal(invitationStatus(issued, undefined, event.endAt), "ISSUED");
});

test("探索頁預設隱藏已結束活動、永遠隱藏已取消活動，可依狀態篩選並切換四種排序", () => {
  const now = Date.parse("2026-12-01T10:00:00+08:00");
  const hour = 60 * MINUTE;
  const make = (id, startAt, publishedAt, extra = {}) => ({
    id,
    title: id,
    description: "",
    location: "",
    region: "臺北市",
    type: "SOCIAL",
    categories: [],
    visibility: "PUBLIC",
    status: "PUBLISHED",
    capacity: 2,
    approvedCount: 0,
    publishedAt,
    startAt,
    endAt: startAt + 2 * hour,
    regStartAt: startAt - 72 * hour,
    regEndAt: startAt - 2 * hour,
    ...extra,
  });
  const events = [
    make("ended", now - 5 * hour, 1),
    make("open", now + 48 * hour, 3),
    make("full", now + 24 * hour, 2, { approvedCount: 2 }),
    make("soon", now + 200 * hour, 4),
    make("cancelled", now + 30 * hour, 5, { status: "CANCELLED" }),
  ];
  const ids = (filters) => filterEvents(events, filters, now).map((e) => e.id);
  // Cancelled events are never listed on Explore, with any filter.
  assert.deepEqual(ids({}), ["full", "open", "soon"]);
  assert.deepEqual(ids({ status: "ENDED" }), ["ended"]);
  assert.deepEqual(ids({ status: "OPEN" }), ["open"]);
  assert.deepEqual(ids({ status: "FULL" }), ["full"]);
  assert.deepEqual(ids({ status: "SCHEDULED" }), ["soon"]);
  assert.deepEqual(ids({ status: "CANCELLED" }), []);
  assert.deepEqual(ids({ status: "ALL" }), ["ended", "full", "open", "soon"]);
  assert.deepEqual(ids({ sort: "dateDesc" }), ["soon", "open", "full"]);
  assert.deepEqual(ids({ sort: "newest" }), ["soon", "open", "full"]);
  assert.deepEqual(ids({ sort: "oldest" }), ["full", "open", "soon"]);
  // Times relative to now for the remaining FR-023 statuses.
  const more = [
    make("closed", now + 1 * hour, 6),
    make("checkin", now + 20 * MINUTE, 7),
    make("ongoing", now - 1 * hour, 8),
  ];
  const all = [...events, ...more];
  const pick = (status) =>
    filterEvents(all, { status }, now).map((e) => e.id);
  assert.deepEqual(pick("CLOSED"), ["closed"]);
  assert.deepEqual(pick("CHECKIN_OPEN"), ["checkin"]);
  assert.deepEqual(pick("ONGOING"), ["ongoing"]);
  assert.deepEqual(
    filterEvents(all, {}, now).map((e) => e.id).sort(),
    ["checkin", "closed", "full", "ongoing", "open", "soon"],
  );
  assert.equal(exploreStatus(events[2], 2, now), "FULL");
  assert.equal(exploreStatus({ ...events[2], capacity: null }, 2, now), "OPEN");
});

test("主辦可在簽到前取消活動、報名中提前截止，已取消活動有自己的分頁", () => {
  const startAt = Date.UTC(2026, 11, 1, 10);
  const event = {
    publishedAt: 1,
    status: "SCHEDULED",
    startAt,
    endAt: startAt + 120 * MINUTE,
    regStartAt: startAt - 2 * 24 * 60 * MINUTE,
    regEndAt: startAt - 120 * MINUTE,
  };
  const before = event.regStartAt - 1;
  const open = event.regStartAt;
  const closed = event.regEndAt;
  const checkIn = startAt - 30 * MINUTE;
  assert.deepEqual(
    [before, open, closed, checkIn, event.endAt].map((t) => canCancelEvent(event, t)),
    [true, true, true, false, false],
  );
  assert.deepEqual(
    [before, open, closed].map((t) => canCloseEarly(event, t)),
    [false, true, false],
  );
  const early = { ...event, registrationClosedEarlyAt: open + 1 };
  assert.equal(canCloseEarly(early, open + 2), false);
  assert.equal(canCancelEvent(early, open + 2), true);
  const cancelled = { ...event, status: "CANCELLED" };
  assert.equal(canCancelEvent(cancelled, open), false);
  assert.equal(canCloseEarly(cancelled, open), false);
  assert.equal(canCancelEvent({ ...event, publishedAt: null }, open), false);
  assert.deepEqual(
    [{ ...event, publishedAt: null }, event, cancelled].map(hostTab),
    ["DRAFT", "PUBLISHED", "CANCELLED"],
  );
  // Unanswered invitations close with the cancelled event.
  assert.equal(invitationStatus({ status: "ISSUED" }, cancelled, open), "CANCELLED");
  assert.equal(invitationStatus({ status: "DECLINED" }, cancelled, open), "DECLINED");
});

test("接任後的草稿：原建立者只能刪除，接任者與共辦照常管理", () => {
  const draft = { publishedAt: null, createdBy: "luffy", ownerId: "zoro", cohostIds: ["nami"] };
  assert.equal(handedOverDraft(draft, "luffy"), true);
  assert.equal(handedOverDraft(draft, "zoro"), false);
  assert.equal(handedOverDraft(draft, "nami"), false);
  assert.equal(handedOverDraft(draft, undefined), false);
  assert.equal(handedOverDraft({ ...draft, ownerId: "luffy" }, "luffy"), false);
  assert.equal(handedOverDraft({ ...draft, publishedAt: 1 }, "luffy"), false);
});

test("取消報名：48 小時前自由取消、48 小時內申請、當天與簽到後不能取消", () => {
  // 2026-12-05 10:00 Taiwan time.
  const startAt = Date.UTC(2026, 11, 5, 2);
  const event = { publishedAt: 1, status: "SCHEDULED", startAt, endAt: startAt + 120 * MINUTE };
  const approved = { status: "APPROVED", closedResult: null };
  const hour = 60 * MINUTE;
  const midnight = Date.UTC(2026, 11, 4, 16);
  assert.equal(cancelMode(event, approved, null, startAt - 48 * hour - 1), "FREE");
  assert.equal(cancelMode(event, approved, null, startAt - 48 * hour), "REQUEST");
  assert.equal(cancelMode(event, approved, null, midnight - 1), "REQUEST");
  assert.equal(cancelMode(event, approved, null, midnight), "DAY");
  assert.equal(cancelMode(event, approved, { status: "PENDING" }, midnight - 1), "REQUESTED");
  assert.equal(cancelMode(event, approved, { status: "REJECTED" }, midnight - 1), "REJECTED");
  // Pending and waitlisted registrations hold no seat and withdraw until check-in.
  for (const status of ["PENDING", "WAITLISTED"]) {
    const row = { status, closedResult: null };
    assert.equal(cancelMode(event, row, null, startAt - 31 * MINUTE), "FREE");
    assert.equal(cancelMode(event, row, null, startAt - 30 * MINUTE), null);
  }
  assert.equal(cancelMode(event, { status: "CANCELLED" }, null, midnight - 1), null);
  assert.equal(cancelMode({ ...event, status: "CANCELLED" }, approved, null, midnight - 1), null);
  assert.equal(cancelMode(event, { ...approved, checkedInAt: 1 }, null, startAt - 50 * hour), null);
});

test("遞補邀請只在本人、有效期限內且尚未回覆時可以回覆", () => {
  const offer = { id: "o1", eventId: "e1", inviteeId: "nami", status: "OFFERED", expiresAt: 1000 };
  const state = { offers: [offer, { ...offer, id: "o2", eventId: "e2", status: "DECLINED" }] };
  assert.equal(openOffer(state, "e1", "nami", 999), offer);
  assert.equal(openOffer(state, "e1", "nami", 1000), undefined);
  assert.equal(openOffer(state, "e1", "zoro", 999), undefined);
  assert.equal(openOffer(state, "e2", "nami", 999), undefined);
  assert.equal(openOffer({}, "e1", "nami", 999), undefined);
});

test("人工遞補只在開始前 24 小時到簽到前，空位扣掉已核准與保留中的名額", () => {
  const startAt = Date.UTC(2026, 11, 5, 2);
  const event = { id: "e1", publishedAt: 1, status: "SCHEDULED", capacity: 3, startAt, approvedCount: 1 };
  const hour = 60 * MINUTE;
  assert.equal(manualOfferWindow(event, startAt - 24 * hour - 1), false);
  assert.equal(manualOfferWindow(event, startAt - 24 * hour), true);
  assert.equal(manualOfferWindow(event, startAt - 30 * MINUTE - 1), true);
  assert.equal(manualOfferWindow(event, startAt - 30 * MINUTE), false);
  assert.equal(manualOfferWindow({ ...event, capacity: null }, startAt - hour), false);
  assert.equal(manualOfferWindow({ ...event, status: "CANCELLED" }, startAt - hour), false);
  const state = {
    events: [event],
    registrations: [],
    offers: [
      { eventId: "e1", status: "OFFERED", expiresAt: startAt },
      { eventId: "e1", status: "OFFERED", expiresAt: startAt - 2 * hour },
      { eventId: "e1", status: "DECLINED", expiresAt: startAt },
    ],
  };
  assert.equal(freeSeats(state, event, startAt - 3 * hour), 0);
  assert.equal(freeSeats(state, event, startAt - hour), 1);
});

test("invite list shows one row per invitee, latest invitation first", () => {
  const row = (id, inviteeId, issuedAt, status, eventId = "e1") => ({ id, eventId, inviteeId, issuedAt, status });
  const rows = inviteeRows(
    [
      row("c", "zoro", 100, "DECLINED"),
      row("a", "sanji", 200, "ISSUED"),
      row("b", "zoro", 300, "ISSUED"),
      row("d", "nami", 300, "ACCEPTED"),
      row("z", "usopp", 400, "ISSUED", "other"),
    ],
    "e1",
  );
  assert.deepEqual(
    rows.map(({ latest, history }) => [latest.inviteeId, latest.id, history.map((h) => h.id)]),
    [
      ["nami", "d", []],
      ["zoro", "b", ["c"]],
      ["sanji", "a", []],
    ],
  );
});

test("my registrations list upcoming events soonest first, then finished events newest first", () => {
  const now = Date.parse("2026-11-15T12:00:00+08:00"), day = 24 * 60 * MINUTE;
  const event = (id, startIn, extra = {}) => ({
    id, status: "SCHEDULED", publishedAt: now - 30 * day,
    regStartAt: now - 20 * day, regEndAt: now + startIn * day - day,
    startAt: now + startIn * day, endAt: now + startIn * day + 60 * MINUTE, ...extra,
  });
  const events = [
    event("next-week", 7), event("tomorrow", 1), event("last-month", -30),
    event("yesterday", -1), event("cancelled-soon", 3, { status: "CANCELLED" }),
  ];
  const row = (eventId, appliedAt) => ({ id: `r-${eventId}-${appliedAt}`, eventId, appliedAt });
  const rows = [
    row("last-month", 9), row("next-week", 1), row("yesterday", 2),
    row("cancelled-soon", 8), row("tomorrow", 3), row("tomorrow", 5), row("missing", 99),
  ];
  assert.deepEqual(
    sortRegistrations(rows, events, now).map((r) => `${r.eventId}:${r.appliedAt}`),
    [
      "tomorrow:5", "tomorrow:3", "next-week:1", // still to come, soonest first; ties newest application
      "cancelled-soon:8", "yesterday:2", "last-month:9", // finished or cancelled, most recent event first
      "missing:99", // event not visible any more
    ],
  );
  assert.deepEqual(rows[0].eventId, "last-month", "input array is not mutated");
});
