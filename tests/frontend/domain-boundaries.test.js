import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { eventStatus, validateEvent, validateRegistration, validateShare } from "../../code/frontend/src/domain.js";

const cases = JSON.parse(readFileSync(new URL("../fixtures/domain-boundaries.json", import.meta.url), "utf8"));
const taipei = (value) => Date.parse(value + (value.length === 16 ? ":00" : "") + "+08:00");

for (const [name, changes, fields] of cases.registrations) {
  test(`UT-05 browser · ${name}`, () => {
    const password = "Synthetic QA fixture password!";
    const { nicknameCodePoints, ...values } = changes;
    const errors = validateRegistration({
      name: " 測試會員 ", nickname: "𠮷".repeat(nicknameCodePoints ?? 2),
      email: "qa@example.com", password, confirmPassword: password, gender: "OTHER", birthday: "2000-01-01",
      ...values,
    }, taipei(cases.registrationClock));
    assert.deepEqual(Object.keys(errors).sort(), fields);
    if (fields.includes("birthday")) assert.match(errors.birthday, /年滿 18 歲/);
  });
}

for (const [name, publish, changes, fields] of cases.publication) {
  test(`UT-05 browser · ${name}`, () => {
    const base = publish ? cases.event : { capacity: "" };
    const errors = validateEvent({ ...base, ...changes }, publish);
    assert.deepEqual(Object.keys(errors).sort(), fields);
    if (fields.includes("regEndAt")) assert.match(errors.regEndAt, /至少 90 分鐘/);
  });
}

for (const [name, at, status, closedEarly, expected] of cases.phases) {
  test(`UT-06 browser · ${name}`, () => {
    const event = Object.fromEntries(["startAt", "endAt", "regStartAt", "regEndAt"]
      .map((key) => [key, taipei(cases.event[key])]));
    assert.equal(eventStatus({
      ...event, status, registrationClosedEarlyAt: closedEarly ? taipei(at) : null,
      publishedAt: taipei(cases.event.regStartAt) - 1000,
    }, taipei(at)), expected);
  });
}

for (const [name, rating, length, fields] of cases.reviews) {
  test(`UT-08 browser · ${name}`, () => {
    assert.deepEqual(Object.keys(validateShare({ eventId: "sample", rating, text: "𠮷".repeat(length) })).sort(), fields);
  });
}
