import test from "node:test";
import assert from "node:assert/strict";
import { latestDeadline, validateEvent } from "../../code/frontend/src/domain.js";

const draft = (times) => ({ title: "", description: "", location: "", region: "", categories: [], type: "SOCIAL",
  visibility: "PUBLIC", roomCode: "", approvalMode: "AUTO", capacity: "", startAt: "", endAt: "", regStartAt: "",
  regEndAt: "", ...times });

test("the deadline is filled 90 minutes before the chosen start", () => {
  assert.equal(latestDeadline("2026-12-20T14:00"), "2026-12-20T12:30");
  // Taiwan time, across midnight and month or year ends.
  assert.equal(latestDeadline("2026-12-20T01:00"), "2026-12-19T23:30");
  assert.equal(latestDeadline("2027-01-01T00:30"), "2026-12-31T23:00");
});

test("an incomplete or invalid start leaves the deadline alone", () => {
  for (const value of ["", "2026-12-20", "2026-02-30T10:00", "not a time"]) assert.equal(latestDeadline(value), "");
});

test("the filled deadline passes the 90-minute rule, an earlier one does too, a later one does not", () => {
  const times = { startAt: "2026-12-20T14:00", endAt: "2026-12-20T16:00", regStartAt: "2026-12-10T09:00" };
  const deadlineError = (regEndAt) => validateEvent(draft({ ...times, regEndAt }), false).regEndAt;
  assert.equal(deadlineError(latestDeadline(times.startAt)), undefined);
  assert.equal(deadlineError("2026-12-19T20:00"), undefined);
  assert.equal(deadlineError("2026-12-20T12:31"), "報名須在活動開始至少 90 分鐘前截止");
});
