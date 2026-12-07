import { test, expect } from "../playwright.js";

async function setup(page, path = "/admin/reports", role = "ADMIN", nominationStatus = null) {
  const calls = [];
  const options = { categories: [{ id: "new-category", name: "城市散步", active: true }, { id: "old", name: "舊分類", active: false }], reasons: [{ id: "reason", name: "內容不實", active: true, targets: ["EVENT", "REVIEW"] }] };
  let cases = [{ id: "case", eventId: null, reviewId: "review", title: "週末讀書聚會", reasonName: "內容不實", reasonActive: true, explanation: "評論與實際活動不符，請協助確認。", reviewText: "", reviewRating: 4, createdAt: Date.UTC(2026,10,13), handledAt: Date.UTC(2026,10,13,1), handledBy: "admin-handler", reviewDeleted: false, status: "PENDING", result: null, note: "" }];
  let activeReviews = [{ id: "active-rev", eventId: "event", eventTitle: "海邊散步", authorId: "target", authorNickname: "小明", rating: 4, text: "氣氛不錯但集合遲到。", createdAt: Date.UTC(2026,10,12) }];
  let deletedReviews = [{ id: "deleted-rev", eventId: "event-old", eventTitle: "舊讀書會", authorId: "target", authorNickname: "小明", rating: 3, text: "已撤下內容", deleteSource: "SELF", deleteReason: "", deletedAt: Date.UTC(2026,10,11) }];
  let auditLogs = [{ id: "log-1", actorId: "admin", actorNickname: "管理員", targetType: "REVIEW", targetId: "deleted-rev", action: "HANDLE_REPORT", outcome: "SUCCESS", summary: "先前記錄的稽核項目", occurredAt: Date.UTC(2026,10,13,2) }];
  const adminEvent = { id: "event", title: "海邊散步", ownerId: "host", status: "TAKEN_DOWN", version: 2, published: true, endAt: Date.now()+86400000, ownerNickname: "大壯", takedownReason: "OTHER_VIOLATION" };
  const successors = [{ id: "successor", nickname: "小林" }];
  let nomination = nominationStatus ? { id: "nomination-1", eventId: adminEvent.id, candidateId: "successor", candidateNickname: "小林", status: nominationStatus, basis: "OWNER_CONSENT", reason: "原主辦確認交接", createdAt: Date.now(), respondedAt: nominationStatus === "ACCEPTED" ? Date.now() : null } : null;
  const adminMembers = [{ id: "target", nickname: "小明", email: "target@example.com", status: "ACTIVE", verified: true, role: "USER", gender: "OTHER", birthday: "1999-05-01" }];
  const polls = [{ id: "poll-1", title: "聚餐時間調查", accessMode: "PUBLIC", deadline: Date.now()+86400000, creator: { id: "host", nickname: "大壯" } }];
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url()), method = route.request().method();
    let json = {};
    if (method !== "GET") calls.push({ path: url.pathname, method, ...route.request().postDataJSON() });
    if (url.pathname === "/api/state") json = { user: { id: "admin", nickname: "管理員", active: true, verified: true, role }, options, users: [], events: [], registrations: [], notifications: [], invitations: [], serverTime: Date.now() };
    else if (url.pathname === "/api/notifications") json = { userId: "admin", notifications: [] };
    else if (url.pathname === "/api/options") json = options;
    else if (url.pathname === "/api/admin/reports") json = { reports: cases, activeReviews, deletedReviews };
    else if (url.pathname === "/api/admin/reports/case") cases = [{ ...cases[0], ...route.request().postDataJSON() }];
    else if (url.pathname.startsWith("/api/admin/reviews/") && url.pathname.endsWith("/remove")) {
      const id = url.pathname.split("/")[4];
      const body = route.request().postDataJSON();
      const removed = activeReviews.find(r => r.id === id);
      if (removed) {
        activeReviews = activeReviews.filter(r => r.id !== id);
        deletedReviews = [{ ...removed, deleteSource: "ADMIN", deleteReason: body.reason, deletedAt: Date.now() }, ...deletedReviews];
        auditLogs = [{ id: "log-2", actorId: "admin", actorNickname: "管理員", targetType: "REVIEW", targetId: id, action: "REMOVE_REVIEW", outcome: "SUCCESS", summary: body.reason, occurredAt: Date.now() }, ...auditLogs];
      }
      json = { id, deleteSource: "ADMIN" };
    }
    else if (url.pathname.startsWith("/api/admin/options/")) { const v = route.request().postDataJSON(); options.categories = [{ id: "new-category", ...v }, options.categories[1]]; json = { id: "new-category" }; }
    else if (url.pathname === "/api/admin/events") json = { events: [adminEvent] };
    else if (url.pathname === "/api/admin/events/lookup") json = { ...adminEvent, ownerEligible: true, hasCohosts: true, successors, nominations: nomination ? [nomination] : [] };
    else if (url.pathname === "/api/admin/events/event/nominations") {
      const { basis, reason } = route.request().postDataJSON();
      nomination = { id: "nomination-1", eventId: adminEvent.id, candidateId: "successor", candidateNickname: "小林", status: "PENDING", basis, reason, createdAt: Date.now(), respondedAt: null };
      json = nomination;
    }
    else if (url.pathname === "/api/admin/events/event/transfer") {
      nomination.status = "TRANSFERRED";
      adminEvent.ownerId = "successor";
      adminEvent.ownerNickname = "小林";
      json = { id: adminEvent.id, status: adminEvent.status, ownerId: adminEvent.ownerId };
    }
    else if (url.pathname === "/api/admin/events/event/reopen") {
      adminEvent.status = "OPEN";
      json = { id: adminEvent.id, status: adminEvent.status, ownerId: adminEvent.ownerId };
    }
    else if (url.pathname === "/api/ownership-nominations") json = { userId: "admin", nominations: nomination ? [{ id: nomination.id, eventId: nomination.eventId, title: adminEvent.title, status: nomination.status, createdAt: nomination.createdAt, respondedAt: nomination.respondedAt }] : [] };
    else if (url.pathname === "/api/ownership-nominations/nomination-1/respond") {
      nomination.status = route.request().postDataJSON().accept ? "ACCEPTED" : "DECLINED";
      nomination.respondedAt = Date.now();
      json = { id: nomination.id, eventId: nomination.eventId, title: adminEvent.title, status: nomination.status, createdAt: nomination.createdAt, respondedAt: nomination.respondedAt };
    }
    else if (url.pathname === "/api/admin/members") json = { members: adminMembers };
    else if (url.pathname === "/api/admin/members/lookup") json = adminMembers[0];
    else if (url.pathname === "/api/admin/members/target/governance") json = { id: "target", status: "ACTIVE", requiredEvents: [] };
    else if (url.pathname === "/api/admin/audit") json = { logs: auditLogs };
    else if (url.pathname === "/api/polls") json = { polls };
    else if (url.pathname === "/api/board") json = { eligible: [], shares: [{ id: "review", event: { id: null, title: "私人讀書會", hostId: "host", hostNickname: "小林", visibility: "PRIVATE_ROOM" }, authorNickname: "小周", rating: 5, text: "讀書會心得", createdAt: Date.now(), mine: false }] };
    await route.fulfill({ json });
  });
  await page.goto('/#' + path);
  return calls;
}

test("case closure requires result and note and does not silently remove content", async ({ page }) => {
  const calls = await setup(page);
  await page.getByRole("button", { name: "處理案件", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("評分：4 / 5");
  for (const text of ["案件 ID", "case", "評論 ID", "review", "2026/11/13", "admin-handler", "僅評星，未填評論文字"])
    await expect(page.getByRole("dialog")).toContainText(text);
  await page.getByLabel("處理狀態", { exact: true }).selectOption("CLOSED");
  await expect(page.getByRole("button", { name: "儲存案件處理" })).toBeDisabled();
  await page.getByLabel("結案判定", { exact: true }).selectOption("SUBSTANTIATED");
  await page.getByLabel("處理說明（最多 1,000 字，結案必填）").fill("完成確認，案件成立。");
  await page.getByRole("button", { name: "儲存案件處理" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls).toHaveLength(1);
  expect(calls[0].path).toBe("/api/admin/reports/case");
});

test("case initial load failure does not continue showing loading", async ({ page }) => {
  await setup(page);
  await page.route("**/api/admin/reports", route => route.fulfill({ status: 500, json: { detail: "載入失敗" } }));
  await page.reload();
  await expect(page.getByRole("button", { name: "重新載入案件" })).toBeVisible();
  await expect(page.getByText("正在載入案件…")).toHaveCount(0);
});

for (const published of [false, true]) test(`category editor retains removable disabled history: published=${published}`, async ({ page }) => {
  const at=Date.now();
  const event={ id:"draft", ownerId:"admin", createdBy:"admin", title:"城市散步活動", description:"一起散步認識城市", location:"公園入口", region:"臺北市", categories:["old"], type:"SOCIAL", visibility:"PUBLIC", approvalMode:"AUTO", capacity:10, publishedAt:published ? at-10000 : null, status:published ? "OPEN" : "DRAFT", cohostIds:[], startAt:at+86400000*3, endAt:at+86400000*3+7200000, regStartAt:at-3600000, regEndAt:at+86400000*2 };
  await setup(page,"/edit/draft");
  await page.route("**/api/state", route => route.fulfill({json:{user:{id:"admin",nickname:"管理員",active:true,verified:true,role:"ADMIN"}, options:{categories:[{id:"new-category",name:"城市散步",active:true},{id:"old",name:"舊分類",active:false},{id:"disabled-new",name:"不可新選",active:false}],reasons:[]},events:[event], users:[],registrations:[],notifications:[],invitations:[],serverTime:at}}));
  await page.reload();
  await expect(page.getByRole("checkbox",{name:"舊分類（已停用）"})).toBeChecked();
  await expect(page.getByRole("checkbox",{name:"不可新選"})).toHaveCount(0);
  if(published) { await expect(page.getByRole("button",{name:"儲存變更",exact:true})).toBeVisible(); return; }
  await page.getByRole("button",{name:"確認發布資訊",exact:true}).click();
  await expect(page.getByRole("heading",{name:"確認活動資訊"})).toHaveCount(0);
  await page.getByRole("checkbox",{name:"舊分類（已停用）"}).click();
  await expect(page.getByRole("checkbox",{name:"舊分類（已停用）"})).toHaveCount(0);
  await page.getByRole("checkbox",{name:"城市散步",exact:true}).check();
  await page.getByRole("button",{name:"確認發布資訊",exact:true}).click();
  await expect(page.getByRole("heading",{name:"確認活動資訊"})).toBeVisible();
  await expect(page.getByText("社交揪團 · 城市散步",{exact:true})).toBeVisible();
});

test("reason and category editor preserves stable ID and disabled history", async ({ page }) => {
  const calls = await setup(page, "/admin/options");
  await expect(page.getByText("已停用", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "編輯選項" }).first().click();
  await page.getByLabel("選項名稱（1～30 字）").fill("城市漫步");
  await page.getByLabel("啟用選項").uncheck();
  await page.getByRole("button", { name: "儲存選項" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls[0]).toMatchObject({ path: "/api/admin/options/categories/new-category", name: "城市漫步", active: false });
  await page.getByLabel("選項類型").selectOption("reasons");
  await page.getByRole("button", { name: "新增選項" }).click();
  await page.getByLabel("選項名稱（1～30 字）").fill("新原因");
  await page.getByRole("checkbox", { name: "活動", exact: true }).uncheck();
  await page.getByRole("checkbox", { name: "評論", exact: true }).uncheck();
  await expect(page.getByRole("button", { name: "儲存選項" })).toBeDisabled();
});

test("visible private review report has one review target and Unicode explanation bound", async ({ page }) => {
  const calls = await setup(page, "/board", "USER");
  await page.getByRole("button", { name: "檢舉評論" }).click();
  await page.getByLabel("檢舉原因", { exact: true }).selectOption("reason");
  await page.getByLabel("檢舉說明（1～1,000 字）").fill("😀".repeat(1001));
  await expect(page.getByRole("button", { name: "送出檢舉" })).toBeDisabled();
  await page.getByLabel("檢舉說明（1～1,000 字）").fill("請查證評論");
  await page.getByRole("button", { name: "送出檢舉" }).click();
  expect(calls[0]).toMatchObject({ path: "/api/reports", reviewId: "review", reasonId: "reason" });
  expect(calls[0]).not.toHaveProperty("eventId");
});

async function lookupEvent(page) {
  await page.getByLabel("管理目標", { exact: true }).selectOption("event");
  await page.getByLabel("活動 ID", { exact: true }).fill("event");
  await page.getByRole("button", { name: "查詢管理目標" }).click();
}

test("reopening preserves the current Owner and requires a separate reason and decision", async ({ page }) => {
  const calls = await setup(page, "/admin/members");
  await lookupEvent(page);
  const reopen = page.getByRole("button", { name: "重新開啟活動", exact: true });
  await expect(reopen).toBeDisabled();
  await page.getByLabel("管理原因（1～1,000 字）").fill("先前下架誤判");
  await page.getByLabel("復開判定").selectOption("ORIGINAL_DECISION_INCORRECT");
  await reopen.click();
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls.filter(call => call.path.startsWith("/api/admin/events/event/"))).toEqual([
    { path: "/api/admin/events/event/reopen", method: "POST", reason: "先前下架誤判", resolution: "ORIGINAL_DECISION_INCORRECT", confirmed: true, version: 2 },
  ]);
});

test("Admin nomination records the basis without transferring ownership or reopening", async ({ page }) => {
  const calls = await setup(page, "/admin/members");
  await lookupEvent(page);
  const nominate = page.getByRole("button", { name: "提名接任主辦", exact: true });
  await expect(nominate).toBeDisabled();
  await page.getByLabel("接任候選人").selectOption("successor");
  await page.getByLabel("交接依據").selectOption("OWNER_CONSENT");
  await page.getByLabel("管理原因（1～1,000 字）").fill("原主辦確認交接");
  await nominate.click();
  await expect(page.getByRole("dialog")).toContainText("小林");
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls.filter(call => call.path.startsWith("/api/admin/events/event/"))).toEqual([
    { path: "/api/admin/events/event/nominations", method: "POST", successorId: "successor", reason: "原主辦確認交接", basis: "OWNER_CONSENT", confirmed: true },
  ]);
});

test("Admin confirms an accepted transfer independently of reopening", async ({ page }) => {
  const calls = await setup(page, "/admin/members", "ADMIN", "ACCEPTED");
  await lookupEvent(page);
  await page.getByRole("button", { name: "確認主辦權移轉", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("小林");
  await page.getByRole("button", { name: "確認執行" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(calls.filter(call => call.path.startsWith("/api/admin/events/event/"))).toEqual([
    { path: "/api/admin/events/event/transfer", method: "POST", nominationId: "nomination-1", confirmed: true },
  ]);
});

for (const [label, accept] of [["接受提名", true], ["拒絕提名", false]]) {
  test(`logged-in nominee can ${label}`, async ({ page }) => {
    const calls = await setup(page, "/notifications", "USER", "PENDING");
    await page.getByRole("button", { name: label, exact: true }).click();
    await expect(page.getByRole("button", { name: "接受提名", exact: true })).toHaveCount(0);
    expect(calls).toContainEqual({ path: "/api/ownership-nominations/nomination-1/respond", method: "POST", accept });
  });
}

test("ordinary member cannot access case or option administration", async ({ page }) => {
  await setup(page, "/admin/reports", "USER");
  await expect(page.getByText("沒有管理權限")).toBeVisible();
  await page.goto('/#/admin/options');
  await expect(page.getByText("沒有管理權限")).toBeVisible();
});

test("admin review removal requires its own reason and confirmation", async ({ page }) => {
  const calls = await setup(page, "/board");
  await page.getByRole("button", { name: "管理刪文" }).click();
  await expect(page.getByRole("button", { name: "確認刪除評論" })).toBeDisabled();
  await page.getByLabel("刪文原因（1～1,000 字）").fill("查證違規");
  await page.getByRole("button", { name: "確認刪除評論" }).click();
  expect(calls[0]).toMatchObject({ path: "/api/admin/reviews/review/remove", confirmed: true, reason: "查證違規" });
});

test("admin 6-tab workspace keeps sidebar nav and connects tables to governance workflows", async ({ page }) => {
  await setup(page, "/admin/reports");
  await expect(page.getByRole("link", { name: "探索活動" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin功能" })).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "平台管理" });
  for (const label of ["檢舉處理", "活動管理", "會員管理", "分類與原因", "操作稽核", "調查聚合統計"]) {
    await expect(tabs.getByRole("link", { name: label })).toBeVisible();
  }
  await expect(page.getByText("氣氛不錯但集合遲到。")).toBeVisible();
  await expect(page.getByText("本人已刪除：合格時可重發")).toBeVisible();

  await tabs.getByRole("link", { name: "活動管理" }).click();
  await expect(page.getByRole("heading", { name: "活動清單" })).toBeVisible();
  await page.getByRole("button", { name: "管理活動" }).click();
  await expect(page.getByRole("heading", { name: "海邊散步" })).toBeVisible();
  await expect(page.getByLabel("接任候選人")).toBeVisible();

  await tabs.getByRole("link", { name: "會員管理" }).click();
  await expect(page.getByRole("heading", { name: "會員清單" })).toBeVisible();
  await expect(page.getByText("target@example.com")).toBeVisible();
  await page.getByRole("button", { name: "管理會員" }).click();
  await expect(page.getByRole("heading", { name: "小明" })).toHaveCount(2);
  await expect(page.getByLabel("生日", { exact: true })).toHaveValue("1999-05-01");

  await tabs.getByRole("link", { name: "操作稽核" }).click();
  await expect(page.getByRole("heading", { name: "管理操作稽核" })).toBeVisible();
  await expect(page.getByText("先前記錄的稽核項目")).toBeVisible();

  await tabs.getByRole("link", { name: "調查聚合統計" }).click();
  await expect(page.getByText("Admin 查看權只包含統計熱度與參與名單")).toBeVisible();
  await expect(page.getByRole("link", { name: "查看聚合統計" })).toHaveAttribute("href", "#/polls/poll-1");
});

test("admin review removal on reports tab updates deleted history and audit log", async ({ page }) => {
  const calls = await setup(page, "/admin/reports");
  await page.getByRole("button", { name: "管理刪文" }).click();
  await page.getByLabel("刪文原因（1～1,000 字）").fill("違反規定刪文");
  await page.getByRole("button", { name: "確認刪除評論" }).click();
  await expect(page.getByText("管理刪除：本場不可重發")).toBeVisible();
  expect(calls[0]).toMatchObject({ path: "/api/admin/reviews/active-rev/remove", reason: "違反規定刪文", confirmed: true });

  await page.getByRole("navigation", { name: "平台管理" }).getByRole("link", { name: "操作稽核" }).click();
  await expect(page.getByText("管理刪除評論 · 評論（active-rev）")).toBeVisible();
  await expect(page.getByText("違反規定刪文")).toBeVisible();
});
