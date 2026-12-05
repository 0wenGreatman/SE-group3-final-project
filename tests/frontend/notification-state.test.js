import test from "node:test";
import assert from "node:assert/strict";
import { createReadTracker } from "../../code/frontend/src/notification-state.js";
const notes = [{ id: "a", userId: "one", readAt: null }, { id: "b", userId: "one", readAt: null }];

test("failed read reverts only its own pending changes across refreshes", () => {
  const tracker = createReadTracker(); tracker.identity("one");
  const a = tracker.begin(notes, "a"), b = tracker.begin(notes, "b");
  assert.ok(tracker.project(notes).every(n => n.readAt));
  b(true); a(false);
  assert.equal(tracker.project(notes)[0].readAt, null);
  assert.ok(tracker.project(notes)[1].readAt);
});

test("overlapping read-all failure preserves successful single read and server reads", () => {
  const tracker = createReadTracker(); tracker.identity("one");
  const all = tracker.begin(notes), a = tracker.begin(notes, "a");
  a(true); all(false);
  assert.ok(tracker.project(notes)[0].readAt);
  assert.equal(tracker.project(notes)[1].readAt, null);
  assert.equal(tracker.project([{ ...notes[1], readAt: 123 }])[0].readAt, 123);
});

test("late completion cannot resurrect another identity or an earlier same-identity session", () => {
  const tracker = createReadTracker(); tracker.identity("one");
  const finish = tracker.begin(notes);
  tracker.identity("two");
  assert.equal(finish(false), false);
  assert.deepEqual(tracker.project(notes), []);
  tracker.identity("one");
  assert.equal(finish(true), false);
  assert.ok(tracker.project(notes).every(n => !n.readAt));
});
