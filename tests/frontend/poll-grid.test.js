import test from "node:test";
import assert from "node:assert/strict";
import { paintSlots, continuousSelection, halfHourTimes, slotTime } from "../../code/frontend/src/poll-grid.js";

test("半小時終點與台灣時區不受裝置時區影響", () => {
  assert.equal(halfHourTimes.length, 49);
  assert.equal(halfHourTimes.at(-1), "24:00");
  assert.equal(slotTime(Date.parse("2030-01-01T23:30:00+08:00")), "23:30");
});
test("拖曳塗選及清除維持整份選擇，重複經過不反覆切換", () => {
  const original = ["a"];
  assert.deepEqual(paintSlots(paintSlots(original, ["b"], true), ["b", "c"], true), ["a", "b", "c"]);
  assert.deepEqual(paintSlots(["a", "b", "c"], ["a", "b"], false), ["c"]);
  assert.deepEqual(original, ["a"]);
});
test("轉草稿必須同日、連續、屬於候選格點；跨午夜終點有效", () => {
  const slots = [0, 1, 2].map(n => ({ id: String(n), date: "2030-01-01", start: n * 30, end: (n + 1) * 30 }));
  slots.push({ id: "next", date: "2030-01-02", start: 90, end: 120 });
  assert.equal(continuousSelection(slots, ["2", "1"]), true);
  for (const ids of [[], ["0", "2"], ["0", "0"], ["missing"], ["2", "next"]]) assert.equal(continuousSelection(slots, ids), false);
});
