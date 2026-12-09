import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect, test } from "../playwright.js";
import { readState, submitThroughUI } from "./helpers.js";

const registerSubject = "驗證你的 JoinPal 電子信箱";
const emailChangeSubject = "驗證新的 JoinPal 電子信箱";
const emailChangedSubject = "你的 JoinPal 登入信箱已變更";
const resetSubject = "重設你的 JoinPal 密碼";
const resetDoneSubject = "你的 JoinPal 密碼已重設";
const expiredMessage = "連結無效、已使用或已過期，請重新申請";
const fixturePath = fileURLToPath(new URL("./account_fixture.py", import.meta.url));
const button = (page, name) => page.getByRole("button", { name, exact: true });
const heading = (page, name) => page.getByRole("heading", { name, exact: true });

// Keep actual mail credentials out of browser trace archives. Capture the verified UI outcomes below.
test.use({ trace: "off" });

const accountTest = test.extend({
  actor: async ({ browser, baseURL }, use) => {
    const contexts = [];
    try {
      await use(async () => {
        const context = await browser.newContext({ baseURL });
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

function fixture(...args) {
  execFileSync(process.env.JOINPAL_ACCEPTANCE_PYTHON, [fixturePath, ...args], { timeout: 10_000 });
}

async function api(page, method, path, status, data) {
  const response = await page.request.fetch(path, {
    method, data, headers: { "X-JoinPal-Request": "1" }, maxRetries: method === "GET" ? 1 : 0,
  });
  const result = await response.json();
  expect(response.status(), `${method} ${path} ${result.message || ""}`).toBe(status);
  return result;
}

async function mailpit(path) {
  const origin = process.env.MAILPIT_URL;
  if (origin !== "http://127.0.0.1:18025") throw new Error("AT-05 requires its isolated Mailpit.");
  const response = await fetch(origin + path, { redirect: "error", signal: AbortSignal.timeout(5_000) });
  if (!response.ok) throw new Error(`Mailpit returned HTTP ${response.status}.`);
  return response.json();
}

async function matchingMessages(address, subject) {
  const { messages } = await mailpit("/api/v1/messages?limit=100");
  return messages.filter((message) => message.Subject === subject && message.To.some((to) => to.Address === address));
}

async function waitForMail(address, subject) {
  let messages;
  await expect.poll(async () => {
    messages = await matchingMessages(address, subject);
    return messages.length;
  }, { message: `Mailpit delivery for ${subject}`, timeout: 25_000 }).toBe(1);
  return messages[0];
}

async function mailLink(baseURL, address, subject, route) {
  const message = await waitForMail(address, subject);
  const { Text } = await mailpit(`/api/v1/message/${encodeURIComponent(message.ID)}`);
  const expectedPrefix = `${baseURL}/#/${route}/`;
  const links = Text.split(/\r?\n/).map((line) => line.trim()).filter((line) => line.includes(`/#/${route}/`));
  if (links.length !== 1 || !links[0].startsWith(expectedPrefix)
      || !/^[\w-]{43}$/.test(links[0].slice(expectedPrefix.length))) {
    throw new Error("Expected exactly one well-formed link to the local acceptance origin.");
  }
  return links[0];
}

async function screenshot(page, testInfo, name) {
  await page.screenshot({ path: testInfo.outputPath(`${name}.png`) });
}

async function verify(page, link, status, navigate = () => page.goto(link)) {
  const result = await submitThroughUI(page, "/api/auth/verify", "POST", status, navigate);
  if (status === 200) {
    await expect(heading(page, "信箱驗證完成")).toBeVisible();
    await expect(page.getByText("Email 已成功驗證。", { exact: true })).toBeVisible();
  } else {
    expect(result.message).toBe(expiredMessage);
    await expect(heading(page, "信箱驗證未完成")).toBeVisible();
    await expect(page.getByRole("alert")).toContainText(expiredMessage);
  }
  return result;
}

async function login(page, email, password, status = 200) {
  await page.goto("/#/login");
  await page.getByLabel("Email *").fill(email);
  await page.getByLabel("密碼 *", { exact: true }).fill(password);
  const result = await submitThroughUI(page, "/api/auth/login", "POST", status, () => button(page, "登入").click());
  if (status === 200) {
    await expect(page).not.toHaveURL(/#\/login/);
  } else {
    await expect(page.getByRole("alert")).toContainText(result.message);
  }
  return result;
}

async function requestReset(page, address) {
  await page.goto("/#/forgot");
  await page.reload();
  await page.getByLabel("Email *").fill(address);
  const result = await submitThroughUI(page, "/api/auth/password-email", "POST", 200, () =>
    button(page, "寄送重設連結").click());
  await expect(page.getByText("若此 Email 符合寄送條件，將收到信件。請稍候並檢查收件匣。", { exact: true }))
    .toBeVisible();
  return result;
}

async function reset(page, password, confirmation, status) {
  await page.getByLabel("新密碼 *").fill(password);
  await page.getByLabel("確認密碼 *").fill(confirmation);
  return submitThroughUI(page, "/api/auth/reset-password", "POST", status, () => button(page, "更新密碼").click());
}

accountTest("AT-05 註冊、換信箱與重設｜Mailpit、公開資料與跨工作階段", async ({ actor, baseURL }, testInfo) => {
  accountTest.setTimeout(240_000);
  const member = await actor();
  const second = await actor();
  const reader = await actor();
  const tag = randomUUID().slice(0, 12);
  const original = `at05-${tag}-original@example.com`;
  const expired = `at05-${tag}-expired@example.com`;
  const replacement = `at05-${tag}-new@example.com`;
  const originalPassword = "AT05 original passphrase 2026!";
  const newPassword = "AT05 updated passphrase 2026!";
  const name = `驗收私人姓名 ${tag}`;
  const birthday = "1998-04-13";
  let userId;

  await accountTest.step("註冊並收到驗證信，待驗證帳號不能進行會員操作", async () => {
    expect(await api(reader, "GET", "/api/health", 200)).toMatchObject({ status: "ok", database: "mysql" });
    await member.goto("/#/register");
    await member.getByLabel("真實姓名 *").fill(name);
    await member.getByLabel("公開暱稱 *").fill("驗收新會員");
    await member.getByLabel("Email *").fill(original);
    await member.getByLabel("密碼 *", { exact: true }).fill(originalPassword);
    await member.getByLabel("確認密碼 *").fill(newPassword);
    await member.getByLabel("生日 *").fill(birthday);
    await member.getByLabel("性別 *").selectOption("OTHER");
    const submit = () => button(member, "註冊並寄送驗證信").click();
    const mismatch = await submitThroughUI(member, "/api/auth/register", "POST", 422, submit);
    expect(mismatch.fields.confirmPassword).toBe("兩次密碼不一致");
    expect((await readState(member)).user).toBeNull();
    await member.getByLabel("確認密碼 *").fill(originalPassword);
    await submitThroughUI(member, "/api/auth/register", "POST", 201, submit);
    await expect(heading(member, "請查收驗證信")).toBeVisible();
    const { user } = await readState(member);
    expect(user).toMatchObject({ email: original, verified: false });
    userId = user.id;
    await member.goto("/#/create");
    await expect(heading(member, "還差一步，驗證你的 Email")).toBeVisible();
    expect(await api(member, "POST", "/api/events/sea/registrations", 403, {}))
      .toMatchObject({ message: "請先完成 Email 驗證" });

    const link = await mailLink(baseURL, original, registerSubject, "verify");
    expect(await verify(member, link, 200)).toMatchObject({ purpose: "REGISTRATION" });
    expect((await readState(member)).user).toBeNull();
    await screenshot(member, testInfo, "email-verified");
    await verify(member, link, 400, () => member.reload());
  });

  await accountTest.step("更新 Profile，公開頁只揭露公開欄位", async () => {
    await login(member, original, originalPassword);
    expect((await readState(member)).user).toMatchObject({ id: userId, email: original, verified: true });
    await member.goto("/#/profile");
    const nickname = "驗收公開暱稱";
    const bio = "這段公開介紹用於 AT-05。";
    await member.getByLabel("公開暱稱 *").fill(nickname);
    await member.getByLabel("自我介紹", { exact: true }).fill(bio);
    await member.getByLabel("所在地", { exact: true }).selectOption("臺北市");
    await submitThroughUI(member, "/api/profile", "PATCH", 200, () => button(member, "儲存公開 Profile").click());
    await member.reload();
    await expect(member.getByLabel("公開暱稱 *")).toHaveValue(nickname);
    await reader.goto(`/#/profiles/${userId}`);
    await expect(heading(reader, nickname)).toBeVisible();
    await expect(reader.getByText(bio, { exact: true })).toBeVisible();
    await expect(reader.getByText("臺北市", { exact: true })).toBeVisible();
    expect(await api(reader, "GET", `/api/profiles/${userId}`, 200))
      .toEqual({ id: userId, nickname, bio, city: "臺北市", tint: expect.any(String) });
    for (const privateValue of [name, birthday, original]) {
      await expect(reader.getByText(privateValue, { exact: false })).toHaveCount(0);
    }
    await screenshot(reader, testInfo, "public-profile");
  });

  await accountTest.step("換信箱過期被拒，新信箱驗證前仍用舊地址登入", async () => {
    const change = async (address) => {
      await member.getByLabel("新的 Email *").fill(address);
      await member.getByLabel("目前密碼 *").fill(originalPassword);
      await submitThroughUI(member, "/api/account/email-change", "POST", 200, () =>
        button(member, "寄送新信箱驗證信").click());
      await expect(member.getByText(`目前 Email：${original}`, { exact: true })).toBeVisible();
    };
    await change(expired);
    const invalidLink = await mailLink(baseURL, expired, emailChangeSubject, "verify");
    fixture("expire-email-change", expired);
    await verify(reader, invalidLink, 400);
    expect((await readState(member)).user.email).toBe(original);

    await change(replacement);
    const newLink = await mailLink(baseURL, replacement, emailChangeSubject, "verify");
    const session = { email: original, password: originalPassword };
    await api(second, "POST", "/api/auth/login", 401, { ...session, email: replacement });
    await api(second, "POST", "/api/auth/login", 200, session);
    expect((await readState(second)).user).toMatchObject({ id: userId, email: original });
    expect(await verify(reader, newLink, 200)).toMatchObject({ purpose: "EMAIL_CHANGE" });
    await waitForMail(original, emailChangedSubject);
    await api(reader, "POST", "/api/auth/login", 401, session);
    expect((await readState(member)).user).toMatchObject({ id: userId, email: replacement, verified: true });
    expect((await readState(second)).user).toMatchObject({ id: userId, email: replacement, verified: true });
  });

  await accountTest.step("重設信只寄到已驗證新信箱，成功後兩個舊工作階段失效", async () => {
    const oldReply = await requestReset(reader, original);
    expect(await requestReset(reader, replacement)).toEqual(oldReply);
    const link = await mailLink(baseURL, replacement, resetSubject, "reset");
    expect(await matchingMessages(original, resetSubject)).toHaveLength(0);
    await reader.goto(link);
    const mismatch = await reset(reader, newPassword, originalPassword, 422);
    expect(mismatch.fields.confirmPassword).toBe("兩次密碼不一致");
    expect((await readState(second)).user?.id).toBe(userId);
    await reset(reader, newPassword, newPassword, 200);
    await expect(reader.getByText("密碼已更新，先前的登入已失效。", { exact: true })).toBeVisible();
    await waitForMail(replacement, resetDoneSubject);
    expect(await matchingMessages(original, resetSubject)).toHaveLength(0);
    for (const page of [reader, member, second]) {
      expect((await readState(page)).user).toBeNull();
    }
    await second.goto("/#/profile");
    await second.reload();
    await expect(heading(second, "登入，讓相遇開始")).toBeVisible();
    await screenshot(second, testInfo, "previous-session-revoked");
    await reader.reload();
    expect(await reset(reader, newPassword, newPassword, 400)).toMatchObject({ message: expiredMessage });
    await expect(reader.getByRole("alert")).toContainText(expiredMessage);
    expect(await login(reader, replacement, originalPassword, 401)).toMatchObject({ message: "Email 或密碼不正確" });
    await login(reader, replacement, newPassword);
    expect((await readState(reader)).user).toMatchObject({ id: userId, email: replacement, verified: true });
  });
});

accountTest("AT-05 停權帳號可重設密碼，重新登入仍受阻", async ({ actor, baseURL }, testInfo) => {
  const visitor = await actor();
  fixture("suspend-demo");
  const email = "sanji@example.com";
  const password = "AT05 suspended passphrase 2026!";
  await requestReset(visitor, email);
  const link = await mailLink(baseURL, email, resetSubject, "reset");
  await visitor.goto(link);
  await reset(visitor, password, password, 200);
  await expect(visitor.getByText("密碼已更新，先前的登入已失效。", { exact: true })).toBeVisible();
  expect((await readState(visitor)).user).toBeNull();
  expect(await login(visitor, email, DEMO_PASSWORD, 401)).toMatchObject({ message: "Email 或密碼不正確" });
  expect(await login(visitor, email, password, 403)).toMatchObject({ message: "帳號目前無法登入" });
  expect((await readState(visitor)).user).toBeNull();
  await screenshot(visitor, testInfo, "suspended-login-refused");
});
