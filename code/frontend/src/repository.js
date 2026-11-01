// Local demo adapter. Replace this module with HTTP calls when the Python API is ready.
// Browser storage is editable and provides NO security or cross-device consistency.
import { seedState } from "./seed.js";
import {
  ACTIVE,
  DEMO_PASSWORD,
  MINUTE,
  approvedCount,
  canEdit,
  canReview,
  emailKey,
  eventStatus,
  normalizeText,
  passwordError,
  timestamp,
  validateEvent,
  validateRegistration,
  textError,
  validEmail,
} from "./domain.js";

export const STORAGE_KEY = "joinpal.frontend.v1";
const SESSION_KEY = "joinpal.session.v1";
export class ValidationError extends Error {
  constructor(fields) {
    super(Object.values(fields)[0]);
    this.fields = fields;
  }
}
function assert(condition, message) {
  if (!condition) throw new Error(message);
}
async function hashPassword(password, salt) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(password),
    "PBKDF2",
    false,
    ["deriveBits"],
  );
  const bits = await crypto.subtle.deriveBits(
    {
      name: "PBKDF2",
      salt: new TextEncoder().encode(salt),
      iterations: 100000,
      hash: "SHA-256",
    },
    key,
    256,
  );
  return Array.from(new Uint8Array(bits), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}
export function createRepository(storage, sessions, clock = () => Date.now()) {
  const id = () => crypto.randomUUID();
  const read = () => {
    const raw = storage.getItem(STORAGE_KEY);
    if (!raw) {
      const state = seedState(clock());
      write(state);
      return state;
    }
    let data;
    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error("本機示範資料無法讀取，請使用「重置示範資料」。");
    }
    assert(
      data.schema === 1 &&
        Array.isArray(data.events) &&
        Array.isArray(data.users),
      "示範資料版本不符，請重置示範資料。",
    );
    return data;
  };
  const write = (data) => storage.setItem(STORAGE_KEY, JSON.stringify(data));
  const current = (data) => {
    let session;
    try {
      session = JSON.parse(sessions.getItem(SESSION_KEY) || "null");
    } catch {
      return null;
    }
    return (
      data.users.find(
        (u) => u.id === session?.userId && u.sessionVersion === session.version,
      ) ?? null
    );
  };
  const member = (data) => {
    const user = current(data);
    assert(user, "請先登入");
    assert(
      user.active && user.verified,
      "請先完成 Email 驗證，才能使用會員功能",
    );
    return user;
  };
  const host = (data, event) => {
    const user = member(data);
    assert(
      event && (event.ownerId === user.id || event.cohostIds.includes(user.id)),
      "你沒有此活動的管理權限",
    );
    return user;
  };
  const notify = (data, userId, eventId, title, body, source) => {
    if (
      !data.notifications.some(
        (n) => n.userId === userId && n.source === source,
      )
    )
      data.notifications.unshift({
        id: id(),
        userId,
        eventId,
        title,
        body,
        source,
        createdAt: clock(),
        readAt: null,
      });
  };
  const issueMail = (data, user, purpose) => {
    data.mails.forEach((m) => {
      if (m.userId === user.id && m.purpose === purpose && !m.usedAt)
        m.revoked = true;
    });
    data.mails.unshift({
      id: id(),
      userId: user.id,
      email: user.email,
      purpose,
      token: id(),
      createdAt: clock(),
      expiresAt: clock() + 30 * MINUTE,
      usedAt: null,
      revoked: false,
    });
    data.mailRequests[`${purpose}:${emailKey(user.email)}`] = clock();
  };
  return {
    snapshot() {
      const data = read();
      const user = current(data);
      const safe = ({ passwordHash, salt, ...u }) => u;
      return {
        ...data,
        users: data.users.map(safe),
        user: user ? safe(user) : null,
      };
    },
    async register(values) {
      const errors = validateRegistration(values, clock());
      if (Object.keys(errors).length) throw new ValidationError(errors);
      let data = read();
      if (data.users.some((u) => emailKey(u.email) === emailKey(values.email)))
        throw new ValidationError({
          email: "此 Email 已註冊，請登入或使用忘記密碼",
        });
      const salt = id();
      const passwordHash = await hashPassword(values.password, salt);
      data = read();
      assert(
        !data.users.some((u) => emailKey(u.email) === emailKey(values.email)),
        "此 Email 已註冊",
      );
      const user = {
        id: id(),
        name: normalizeText(values.name),
        nickname: normalizeText(values.nickname),
        email: values.email.trim(),
        birthday: values.birthday,
        gender: values.gender,
        salt,
        passwordHash,
        verified: false,
        active: true,
        sessionVersion: 0,
        tint: "blue",
      };
      data.users.push(user);
      issueMail(data, user, "VERIFY");
      write(data);
      sessions.setItem(
        SESSION_KEY,
        JSON.stringify({ userId: user.id, version: user.sessionVersion }),
      );
      return user.id;
    },
    async login(email, password) {
      const data = read();
      const user = data.users.find(
        (u) => emailKey(u.email) === emailKey(email),
      );
      const matches =
        user &&
        (user.passwordHash
          ? (await hashPassword(password, user.salt)) === user.passwordHash
          : user.demo && password === DEMO_PASSWORD);
      assert(matches, "Email 或密碼不正確");
      assert(user.active, "帳號目前無法登入");
      sessions.setItem(
        SESSION_KEY,
        JSON.stringify({ userId: user.id, version: user.sessionVersion }),
      );
    },
    logout() {
      sessions.removeItem(SESSION_KEY);
    },
    requestMail(email, purpose) {
      assert(validEmail(email.trim()), "請輸入有效的 Email");
      const data = read();
      const key = `${purpose}:${emailKey(email)}`;
      if (data.mailRequests[key] && clock() - data.mailRequests[key] < MINUTE)
        return;
      data.mailRequests[key] = clock();
      const user = data.users.find(
        (u) => emailKey(u.email) === emailKey(email),
      );
      if (
        user &&
        ((purpose === "RESET" && user.verified) ||
          (purpose === "VERIFY" && !user.verified))
      )
        issueMail(data, user, purpose);
      write(data);
    },
    verify(token) {
      const data = read();
      const mail = data.mails.find(
        (m) => m.token === token && m.purpose === "VERIFY",
      );
      assert(
        mail && !mail.revoked && !mail.usedAt && clock() < mail.expiresAt,
        "驗證連結無效、已使用或已過期，請重新寄送",
      );
      const user = data.users.find(
        (u) => u.id === mail.userId && u.email === mail.email,
      );
      assert(user, "信箱資料已變更，請重新寄送");
      user.verified = true;
      mail.usedAt = clock();
      write(data);
    },
    async resetPassword(token, password, confirmPassword) {
      const error = passwordError(password);
      if (error || password !== confirmPassword)
        throw new ValidationError(
          error ? { password: error } : { confirmPassword: "兩次密碼不一致" },
        );
      const data = read();
      const mail = data.mails.find(
        (m) => m.token === token && m.purpose === "RESET",
      );
      assert(
        mail && !mail.usedAt && !mail.revoked && clock() < mail.expiresAt,
        "重設連結無效、已使用或已過期，請重新申請",
      );
      const user = data.users.find(
        (u) => u.id === mail.userId && u.email === mail.email && u.verified,
      );
      assert(user, "信箱資料已變更，請重新申請");
      const oldMatches = user.passwordHash
        ? (await hashPassword(password, user.salt)) === user.passwordHash
        : user.demo && password === DEMO_PASSWORD;
      assert(!oldMatches, "新密碼不能與目前密碼相同");
      const salt = id();
      const passwordHash = await hashPassword(password, salt);
      const latest = read();
      const activeMail = latest.mails.find((m) => m.id === mail.id);
      assert(
        activeMail &&
          !activeMail.usedAt &&
          !activeMail.revoked &&
          clock() < activeMail.expiresAt,
        "連結已失效，請重新申請",
      );
      const account = latest.users.find(
        (u) =>
          u.id === user.id &&
          u.email === mail.email &&
          u.sessionVersion === user.sessionVersion,
      );
      assert(account, "帳號已變更，請重新申請");
      Object.assign(account, {
        salt,
        passwordHash,
        sessionVersion: account.sessionVersion + 1,
      });
      activeMail.usedAt = clock();
      latest.mails.forEach((m) => {
        if (m.userId === user.id && !m.usedAt) m.revoked = true;
      });
      latest.mails.unshift({
        id: id(),
        userId: user.id,
        email: user.email,
        purpose: "RESET_DONE",
        createdAt: clock(),
        expiresAt: null,
      });
      write(latest);
      sessions.removeItem(SESSION_KEY);
    },
    saveEvent(values, eventId, publish) {
      const data = read();
      const user = member(data);
      const existing = data.events.find((e) => e.id === eventId);
      if (eventId) {
        assert(existing, "找不到活動");
        host(data, existing);
        assert(canEdit(existing, clock()), "已超過可編輯時間或活動無法編輯");
      }
      const errors = validateEvent(
        values,
        publish || Boolean(existing?.publishedAt),
      );
      if (Object.keys(errors).length) throw new ValidationError(errors);
      const event = {
        title: normalizeText(values.title),
        description: normalizeText(values.description),
        location: normalizeText(values.location),
        region: values.region,
        type: values.type,
        approvalMode: values.approvalMode,
        categories: [...new Set(values.categories)],
        capacity: values.capacity === "" ? null : Number(values.capacity),
        visibility: "PUBLIC",
      };
      for (const key of ["startAt", "endAt", "regStartAt", "regEndAt"])
        event[key] = values[key] ? timestamp(values[key]) : null;
      if (publish && !existing?.publishedAt)
        assert(event.regEndAt > clock(), "報名截止已過，請更新日期後再發布");
      if (existing?.publishedAt) {
        for (const key of ["startAt", "endAt", "regStartAt", "approvalMode"])
          assert(
            event[key] === existing[key],
            "發布後不得變更活動時間、報名開始與審核方式",
          );
        if (event.regEndAt !== existing.regEndAt)
          assert(
            user.id === existing.ownerId &&
              eventStatus(existing, clock()) === "OPEN" &&
              event.regEndAt > existing.regEndAt,
            "僅主辦可在報名中延後截止，不得縮短",
          );
        assert(
          event.capacity >= approvedCount(data, existing.id),
          "人數上限不可低於已核准人數",
        );
        if (
          event.location !== existing.location ||
          event.region !== existing.region
        ) {
          const source = id();
          data.registrations
            .filter((r) => r.eventId === eventId && ACTIVE.includes(r.status))
            .forEach((r) =>
              notify(
                data,
                r.userId,
                eventId,
                "活動地點更新",
                `${event.title}：${event.region} ${event.location}`,
                source,
              ),
            );
        }
      }
      if (existing)
        Object.assign(existing, event, {
          publishedAt: existing.publishedAt || (publish ? clock() : null),
        });
      else
        data.events.push({
          ...event,
          id: (eventId = id()),
          ownerId: user.id,
          cohostIds: [],
          art: "custom",
          subtitle: "",
          publishedAt: publish ? clock() : null,
          createdAt: clock(),
        });
      write(data);
      return eventId;
    },
    apply(eventId) {
      const data = read();
      const user = member(data);
      const event = data.events.find((e) => e.id === eventId);
      assert(
        event &&
          event.visibility === "PUBLIC" &&
          eventStatus(event, clock()) === "OPEN",
        "目前不在報名期間",
      );
      assert(
        event.ownerId !== user.id && !event.cohostIds.includes(user.id),
        "主辦團隊不能報名自己管理的活動",
      );
      assert(
        !data.registrations.some(
          (r) =>
            r.eventId === eventId &&
            r.userId === user.id &&
            ACTIVE.includes(r.status),
        ),
        "你已經報名此活動",
      );
      const status =
        event.approvalMode === "MANUAL"
          ? "PENDING"
          : approvedCount(data, eventId) < event.capacity
            ? "APPROVED"
            : "WAITLISTED";
      const row = {
        id: id(),
        eventId,
        userId: user.id,
        status,
        appliedAt: clock(),
        reason: "",
      };
      data.registrations.push(row);
      const message =
        status === "PENDING"
          ? "報名已送出，等待主辦審核。"
          : status === "APPROVED"
            ? "報名已核准，我們活動見！"
            : "你已加入候補，尚未取得正式名額。";
      notify(
        data,
        user.id,
        eventId,
        status === "PENDING"
          ? "已送出報名"
          : status === "APPROVED"
            ? "報名已核准"
            : "已加入候補",
        `${event.title}：${message}`,
        row.id,
      );
      notify(
        data,
        event.ownerId,
        eventId,
        "收到新的報名",
        `${user.nickname} 已報名「${event.title}」。${message}`,
        row.id,
      );
      write(data);
      return row;
    },
    review(registrationId, decision, reason = "") {
      const data = read();
      const row = data.registrations.find((r) => r.id === registrationId);
      assert(row, "找不到報名紀錄");
      const event = data.events.find((e) => e.id === row.eventId);
      host(data, event);
      assert(canReview(event, clock()), "簽到已開啟或活動無法審核");
      assert(row.status === "PENDING", "這筆申請已經處理");
      assert(["APPROVED", "REJECTED"].includes(decision), "不支援的審核結果");
      if (decision === "REJECTED") {
        const error = textError(reason, 1, 500, true);
        if (error) throw new ValidationError({ reason: error });
      }
      row.status =
        decision === "REJECTED"
          ? decision
          : approvedCount(data, event.id) < event.capacity
            ? "APPROVED"
            : "WAITLISTED";
      row.reason = decision === "REJECTED" ? normalizeText(reason) : "";
      row.reviewedAt = clock();
      notify(
        data,
        row.userId,
        event.id,
        row.status === "APPROVED"
          ? "報名已核准"
          : row.status === "WAITLISTED"
            ? "審核通過，已加入候補"
            : "報名未通過",
        `${event.title}：${row.reason || (row.status === "WAITLISTED" ? "目前正取已額滿，請留意候補狀態。" : "期待與你在活動見面。")}`,
        `review:${row.id}`,
      );
      write(data);
      return row.status;
    },
    markRead(notificationId) {
      const data = read();
      const user = member(data);
      data.notifications
        .filter(
          (n) =>
            n.userId === user.id &&
            (!notificationId || n.id === notificationId),
        )
        .forEach((n) => (n.readAt ||= clock()));
      write(data);
    },
    resetDemo() {
      storage.removeItem(STORAGE_KEY);
      sessions.removeItem(SESSION_KEY);
      read();
    },
  };
}
