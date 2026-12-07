import isEmail from "validator/lib/isEmail.js";

export const CATEGORIES = [
  "工作坊",
  "講座",
  "課程",
  "桌遊",
  "運動",
  "戶外",
  "聚會",
  "讀書會",
  "其他",
].map((name, i) => ({ id: `CAT-00${i + 1}`, name }));
export const REGIONS = [
  "臺北市",
  "新北市",
  "桃園市",
  "臺中市",
  "臺南市",
  "高雄市",
  "基隆市",
  "新竹市",
  "嘉義市",
  "新竹縣",
  "苗栗縣",
  "彰化縣",
  "南投縣",
  "雲林縣",
  "嘉義縣",
  "屏東縣",
  "宜蘭縣",
  "花蓮縣",
  "臺東縣",
  "澎湖縣",
  "金門縣",
  "連江縣",
  "其他地區",
];
export const STATUS = {
  DRAFT: "草稿",
  SCHEDULED: "即將開放",
  OPEN: "報名中",
  CLOSED: "報名截止",
  CHECKIN_OPEN: "開放簽到",
  ONGOING: "進行中",
  ENDED: "已結束",
  CANCELLED: "已取消",
  ISSUED: "等待回應",
  ACCEPTED: "已同意",
  DECLINED: "已拒絕",
  REVOKED: "已撤銷",
  EXPIRED: "已過期",
  OFFERED: "遞補邀請中",
  TAKEN_DOWN: "已下架",
  PENDING: "待審核",
  APPROVED: "已核准",
  WAITLISTED: "候補中",
  REJECTED: "未通過",
};
export const ACTIVE = ["PENDING", "WAITLISTED", "APPROVED"];
export const OWNERSHIP_NOMINATION_STATUS = {
  PENDING: "等待本人回覆",
  ACCEPTED: "已同意，等待移轉",
  DECLINED: "已拒絕",
  TRANSFERRED: "已完成移轉",
  SUPERSEDED: "已失效",
};
export const MINUTE = 60000;
export const DEMO_PASSWORD = "JoinPal-demo-2026!";
export const length = (s) => [...String(s ?? "")].length;
export const normalizeText = (s) =>
  String(s ?? "")
    .replace(/\r\n?/g, "\n")
    .trim();
export const emailKey = (s) =>
  String(s ?? "")
    .trim()
    .toLowerCase();
export const validEmail = (s) =>
  length(s) <= 254 &&
  isEmail(s, { allow_display_name: false, allow_utf8_local_part: true });
export function taipeiInput(time = Date.now()) {
  return new Date(time + 8 * 3600000).toISOString().slice(0, 16);
}
export function timestamp(value) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value ?? "")) return NaN;
  const ms = Date.parse(`${value}:00+08:00`);
  return Number.isFinite(ms) && taipeiInput(ms) === value ? ms : NaN;
}
// Registration must close at least this long before the event starts.
export const REGISTRATION_LEAD = 90 * MINUTE;
// The latest allowed registration deadline for a start time typed in the form, or "" while the start is incomplete.
export function latestDeadline(startAt) {
  const start = timestamp(startAt);
  return Number.isFinite(start) ? taipeiInput(start - REGISTRATION_LEAD) : "";
}
export function formatTime(time, options = {}) {
  return new Intl.DateTimeFormat("zh-TW", {
    timeZone: "Asia/Taipei",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    ...options,
  }).format(new Date(time));
}
export function eventStatus(event, now = Date.now()) {
  if (!event.publishedAt) return "DRAFT";
  if (["CANCELLED", "TAKEN_DOWN"].includes(event.status)) return event.status;
  if (now >= event.endAt) return "ENDED";
  if (now >= event.startAt) return "ONGOING";
  if (now >= event.startAt - 30 * MINUTE) return "CHECKIN_OPEN";
  if (event.registrationClosedEarlyAt || now >= event.regEndAt) return "CLOSED";
  if (now < event.regStartAt) return "SCHEDULED";
  return "OPEN";
}
// My Registrations order: events still to come (soonest first), then ended,
// cancelled or taken-down events (most recent first). Ties: newest application.
export function sortRegistrations(rows, events, now = Date.now()) {
  const byId = new Map(events.map((e) => [e.id, e]));
  const rank = (row) => {
    const event = byId.get(row.eventId);
    if (!event) return [2, 0];
    const over = ["ENDED", "CANCELLED", "TAKEN_DOWN"].includes(
      eventStatus(event, now),
    );
    return over ? [1, -event.startAt] : [0, event.startAt];
  };
  return [...rows].sort((a, b) => {
    const [ga, ta] = rank(a), [gb, tb] = rank(b);
    return ga - gb || ta - tb || b.appliedAt - a.appliedAt;
  });
}
export const canReview = (event, now = Date.now()) =>
  Boolean(event.publishedAt) &&
  !["CANCELLED", "TAKEN_DOWN"].includes(event.status) &&
  now < event.startAt - 30 * MINUTE;
// FR-018: the Owner may cancel a published event until check-in opens.
export const canCancelEvent = (event, now = Date.now()) =>
  ["SCHEDULED", "OPEN", "CLOSED"].includes(eventStatus(event, now));
// FR-069: only while registration is open; it can never be reopened.
export const canCloseEarly = (event, now = Date.now()) =>
  eventStatus(event, now) === "OPEN";
// Manager list tabs: cancelled events get their own tab, apart from published ones.
// A draft an admin handed to a successor: its creator, no longer on the team, may only delete it (FR-019).
export const handedOverDraft = (event, userId) =>
  Boolean(userId) &&
  !event.publishedAt &&
  event.createdBy === userId &&
  event.ownerId !== userId &&
  !event.cohostIds.includes(userId);
export const hostTab = (event) =>
  !event.publishedAt
    ? "DRAFT"
    : event.status === "CANCELLED"
      ? "CANCELLED"
      : "PUBLISHED";
// Midnight Taiwan time on the event's start date (BR-016): no new cancellation from then on.
export const eventDayStart = (event) =>
  timestamp(
    new Date(event.startAt + 8 * 60 * MINUTE).toISOString().slice(0, 10) +
      "T00:00",
  );
// FR-039, mirrors the server, which always decides: FREE, REQUEST, REQUESTED, REJECTED,
// DAY (event day, no new cancellation) or null (nothing to cancel / check-in has opened).
export function cancelMode(event, row, request, now = Date.now()) {
  if (!row || !ACTIVE.includes(row.status) || row.closedResult) return null;
  if (["CANCELLED", "TAKEN_DOWN"].includes(event.status)) return null;
  if (request?.status === "PENDING") return "REQUESTED";
  if (request?.status === "REJECTED") return "REJECTED";
  if (now >= event.startAt - 30 * MINUTE || row.checkedInAt) return null;
  if (row.status !== "APPROVED") return "FREE";
  if (now >= eventDayStart(event)) return "DAY";
  return now < event.startAt - 48 * 60 * MINUTE ? "FREE" : "REQUEST";
}
// A waitlist or manual join offer the user can still answer (FR-071, FR-072).
export const openOffer = (state, eventId, userId, now = Date.now()) =>
  (state.offers || []).find(
    (o) =>
      o.eventId === eventId &&
      o.inviteeId === userId &&
      o.status === "OFFERED" &&
      now < o.expiresAt,
  );
// FR-072: from the automatic cutoff (start − 24h) until check-in, hosts pick who gets a free seat.
export const manualOfferWindow = (event, now = Date.now()) =>
  event.capacity != null &&
  Boolean(event.publishedAt) &&
  !["CANCELLED", "TAKEN_DOWN"].includes(event.status) &&
  now >= event.startAt - 24 * 60 * MINUTE &&
  now < event.startAt - 30 * MINUTE;
// Seats neither approved nor held by an open offer (BR-027).
export const freeSeats = (state, event, now = Date.now()) =>
  event.capacity == null
    ? 0
    : event.capacity -
      approvedCount(state, event.id) -
      (state.offers || []).filter(
        (o) =>
          o.eventId === event.id && o.status === "OFFERED" && now < o.expiresAt,
      ).length;
export const canEdit = (event, now = Date.now()) =>
  !event.publishedAt || canReview(event, now);
export const approvedCount = (state, eventId) =>
  state.events?.find((e) => e.id === eventId)?.approvedCount ??
  state.registrations.filter(
    (r) => r.eventId === eventId && r.status === "APPROVED",
  ).length;
export function waitlistRank(state, row) {
  if (row.status !== "WAITLISTED") return null;
  if (row.rank != null) return row.rank;
  return (
    state.registrations
      .filter((r) => r.eventId === row.eventId && r.status === "WAITLISTED")
      .sort((a, b) => a.appliedAt - b.appliedAt || a.id.localeCompare(b.id))
      .findIndex((r) => r.id === row.id) + 1
  );
}
export function textError(value, min, max, multiline = false) {
  const s = normalizeText(value);
  if (length(s) < min || length(s) > max)
    return `請輸入 ${min}～${max.toLocaleString()} 字`;
  if (
    /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(s) ||
    (!multiline && s.includes("\n"))
  )
    return "請移除換行或不支援的控制字元";
  return "";
}
export function passwordError(value) {
  return length(value) < 15 || length(value) > 64 || !value.trim()
    ? "密碼須為 15～64 字，且不能全部是空白；空格會保留。"
    : "";
}
export function validateRegistration(values, now = Date.now()) {
  const errors = {};
  for (const [key, max] of [
    ["name", 50],
    ["nickname", 30],
  ]) {
    const error = textError(values[key], 1, max);
    if (error) errors[key] = error;
  }
  if (!validEmail(String(values.email ?? "").trim()))
    errors.email = "請輸入有效的單一 Email（最多 254 字）";
  if (passwordError(values.password ?? ""))
    errors.password = passwordError(values.password ?? "");
  if (values.password !== values.confirmPassword)
    errors.confirmPassword = "兩次密碼不一致";
  if (!["MALE", "FEMALE", "OTHER"].includes(values.gender))
    errors.gender = "請選擇性別";
  const birthday = timestamp(`${values.birthday}T00:00`);
  const today = taipeiInput(now).slice(0, 10);
  const threshold = `${Number(today.slice(0, 4)) - 18}${today.slice(4)}`;
  if (!Number.isFinite(birthday) || values.birthday > threshold)
    errors.birthday = "請填寫有效生日；註冊當日須年滿 18 歲";
  return errors;
}
export function validateShare(values, needsEvent = true) {
  const errors = {};
  if (needsEvent && !values.eventId) errors.eventId = "請選擇要評價的活動";
  if (!Number.isInteger(values.rating) || values.rating < 1 || values.rating > 5)
    errors.rating = "請選擇 1～5 顆星";
  const error = textError(values.text ?? "", 0, 300, true);
  if (error) errors.text = error;
  return errors;
}
// Matches the server: an invitation can be answered until registration closes.
// A cancelled event closes every unanswered invitation with it (FR-018).
export const invitationStatus = (invitation, event, now = Date.now()) =>
  invitation.status === "ISSUED" &&
  event &&
  !["SCHEDULED", "OPEN"].includes(eventStatus(event, now))
    ? eventStatus(event, now) === "CANCELLED"
      ? "CANCELLED"
      : "EXPIRED"
    : invitation.status;
// One row per invitee: re-invites add records (BR-008) but the host sees the
// latest one, newest first, with earlier records kept as history.
export function inviteeRows(invitations, eventId) {
  const newer = (a, b) => b.issuedAt - a.issuedAt || (b.id < a.id ? -1 : b.id > a.id ? 1 : 0);
  const groups = new Map();
  for (const row of invitations.filter((i) => i.eventId === eventId).sort(newer)) {
    if (!groups.has(row.inviteeId)) groups.set(row.inviteeId, []);
    groups.get(row.inviteeId).push(row);
  }
  return [...groups.values()].map(([latest, ...history]) => ({ latest, history }));
}
export const canCheckIn = (event, now = Date.now()) =>
  ["CHECKIN_OPEN", "ONGOING"].includes(eventStatus(event, now));
export const isFull = (event, count) =>
  event.capacity != null && count >= event.capacity;
export const canManageInvitations = (event, now) =>
  !["CANCELLED", "TAKEN_DOWN"].includes(event.status) &&
  (!event.startAt || now < event.startAt - 30 * MINUTE);
export const ROOM_CODE_ERROR = "房間碼須為 6 位數字";
export const isRoomCode = (value) =>
  /^[0-9]{6}$/.test(String(value ?? "").trim());
export function validateEvent(values, publish = true, categoriesAllowed = CATEGORIES) {
  const errors = {};
  for (const [key, max, multiline] of [
    ["title", 100, false],
    ["description", 5000, true],
    ["location", 200, false],
  ]) {
    const needed = key === "title" || publish;
    if (needed || values[key]) {
      const error = textError(values[key], needed ? 1 : 0, max, multiline);
      if (error) errors[key] = error;
    }
  }
  if ((publish || values.region) && !REGIONS.includes(values.region))
    errors.region = "請選擇活動縣市";
  if ((publish || values.type) && !["FORMAL", "SOCIAL"].includes(values.type))
    errors.type = "請選擇活動類型";
  if (
    (publish || values.approvalMode) &&
    !["AUTO", "MANUAL"].includes(values.approvalMode)
  )
    errors.approvalMode = "請選擇審核方式";
  const categories = [...new Set(values.categories ?? [])];
  if (
    (publish && !categories.length) ||
    categories.length > 3 ||
    categories.some((c) => !categoriesAllowed.some((v) => v.id === c))
  )
    errors.categories = "請選擇 1～3 個不同的活動分類";
  if (
    values.visibility !== "INVITATION_ONLY" &&
    (publish || values.capacity !== "") &&
    (!/^\d+$/.test(String(values.capacity)) ||
      Number(values.capacity) < 1 ||
      Number(values.capacity) > 9999)
  )
    errors.capacity = "人數上限須為 1～9,999 的整數";
  if (
    values.visibility === "PRIVATE_ROOM" &&
    (publish || values.roomCode) &&
    !isRoomCode(values.roomCode)
  )
    errors.roomCode = ROOM_CODE_ERROR;
  const times = {};
  for (const key of ["startAt", "endAt", "regStartAt", "regEndAt"]) {
    times[key] = timestamp(values[key]);
    if ((publish || values[key]) && !Number.isFinite(times[key]))
      errors[key] = "請填寫有效的日期與時間";
  }
  if (times.endAt <= times.startAt) errors.endAt = "活動結束須晚於開始時間";
  if (times.regEndAt <= times.regStartAt)
    errors.regEndAt = "報名結束須晚於報名開始";
  if (times.regEndAt > times.startAt - REGISTRATION_LEAD)
    errors.regEndAt = "報名須在活動開始至少 90 分鐘前截止";
  return errors;
}
// Explore status filter options (FR-023 statuses; OPEN splits by capacity).
export const EXPLORE_STATUSES = [
  ["", "全部（不含已結束）"],
  ["OPEN", "開放報名中"],
  ["FULL", "額滿可候補"],
  ["SCHEDULED", "即將開放報名"],
  ["CLOSED", "報名截止"],
  ["CHECKIN_OPEN", "開放簽到"],
  ["ONGOING", "進行中"],
  ["ENDED", "已結束"],
  ["ALL", "全部（含已結束）"],
];
export function exploreStatus(event, count, now = Date.now()) {
  const status = eventStatus(event, now);
  return status === "OPEN" && isFull(event, count) ? "FULL" : status;
}
const SORTS = {
  date: (a, b) => a.startAt - b.startAt,
  dateDesc: (a, b) => b.startAt - a.startAt,
  newest: (a, b) => b.publishedAt - a.publishedAt,
  oldest: (a, b) => a.publishedAt - b.publishedAt,
};
export function filterEvents(
  events,
  filters = {},
  now = Date.now(),
  countOf = (e) => e.approvedCount ?? 0,
) {
  return events
    .filter(
      (e) =>
        e.publishedAt &&
        e.visibility === "PUBLIC" &&
        // Cancelled events never appear on Explore; registrants still reach them from My Registrations.
        !["TAKEN_DOWN", "CANCELLED"].includes(eventStatus(e, now)),
    )
    .filter((e) => {
      // Ended events stay off Explore unless the status filter asks for them.
      const status = exploreStatus(e, countOf(e), now);
      if (filters.status === "ALL") return true;
      if (!filters.status) return status !== "ENDED";
      return status === filters.status;
    })
    .filter(
      (e) =>
        !filters.query ||
        `${e.title} ${e.description} ${e.location}`
          .toLowerCase()
          .includes(filters.query.trim().toLowerCase()),
    )
    .filter((e) => !filters.region || e.region === filters.region)
    .filter((e) => !filters.type || e.type === filters.type)
    .filter(
      (e) =>
        !filters.categories?.length ||
        filters.categories.some((c) => e.categories.includes(c)),
    )
    .filter(
      (e) =>
        !filters.from || taipeiInput(e.startAt).slice(0, 10) >= filters.from,
    )
    .filter(
      (e) => !filters.to || taipeiInput(e.startAt).slice(0, 10) <= filters.to,
    )
    .sort(
      (a, b) =>
        (SORTS[filters.sort] || SORTS.date)(a, b) || a.id.localeCompare(b.id),
    );
}
