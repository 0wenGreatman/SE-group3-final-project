import { DEMO_PASSWORD } from "../../../code/frontend/src/domain.js";
import { expect } from "../playwright.js";

export const hour = 3_600_000;
export const day = 24 * hour;
export const applyPath = (id) => `/api/events/${id}/registrations`;
export const eventRoute = (id) => `/#/events/${id}`;

export function taipeiDateTime(ms) {
  return new Date(ms + 8 * hour).toISOString().slice(0, 16);
}

export async function readState(page) {
  const response = await page.request.get("/api/state", { maxRetries: 1 });
  expect(response.status()).toBe(200);
  return response.json();
}

export async function submitThroughUI(page, path, method, status, click) {
  const [response] = await Promise.all([
    page.waitForResponse((response) => new URL(response.url()).pathname === path &&
      response.request().method() === method),
    click(),
  ]);
  const result = await response.json();
  expect(response.status(), `${method} ${path} ${result.message || ""}`).toBe(status);
  return result;
}

export async function submitLogin(page, account) {
  await page.getByLabel("Email *").fill(`${account}@example.com`);
  await page.getByLabel("密碼 *", { exact: true }).fill(DEMO_PASSWORD);
  await submitThroughUI(page, "/api/auth/login", "POST", 200, () =>
    page.getByRole("button", { name: "登入", exact: true }).click());
}

export async function signIn(page, account) {
  await page.goto("/#/login");
  await submitLogin(page, account);
  await expect(page).not.toHaveURL(/#\/login/);
  expect((await readState(page)).user?.id).toBe(account);
}

export function titledArticle(page, title) {
  return page.getByRole("article").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

export async function apply(page, event, action, status, feedback) {
  await page.goto(eventRoute(event.id));
  await page.getByRole("button", { name: action, exact: true }).click();
  const result = await submitThroughUI(page, applyPath(event.id), "POST", 201, () =>
    page.getByRole("dialog").getByRole("button", { name: "確認送出" }).click());
  expect(result.status).toBe(status);
  await expect(page.getByText(feedback, { exact: true })).toBeVisible();
  return result.id;
}
