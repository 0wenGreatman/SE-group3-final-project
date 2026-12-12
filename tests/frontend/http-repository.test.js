import assert from "node:assert/strict";
import test from "node:test";

import { createRepository } from "../../code/frontend/src/repository.js";

test("HTTP adapter encodes the ID and sends same-origin JSON with a ten-second timeout", async (t) => {
  const signal = new AbortController().signal;
  const timeout = t.mock.method(AbortSignal, "timeout", () => signal);
  const request = t.mock.method(globalThis, "fetch", async () => Response.json({ status: "APPROVED" }));

  const result = await createRepository().review("one/slash ?中文字", "APPROVED", "");
  assert.deepEqual(result, { status: "APPROVED" });
  assert.deepEqual(timeout.mock.calls[0].arguments, [10_000]);
  assert.deepEqual(request.mock.calls[0].arguments, [
    "/api/registrations/one%2Fslash%20%3F%E4%B8%AD%E6%96%87%E5%AD%97/review",
    {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-JoinPal-Request": "1" },
      body: '{"decision":"APPROVED","reason":""}',
      signal,
    },
  ]);
});

for (const status of [403, 409, 422]) {
  test(`HTTP adapter preserves the server's status, message and fields for ${status}`, async (t) => {
    t.mock.method(globalThis, "fetch", async () =>
      Response.json({ message: "操作遭拒", fields: { title: "請修正內容" } }, { status }),
    );
    await assert.rejects(createRepository().checkIn("event"), {
      message: "操作遭拒", status, fields: { title: "請修正內容" },
    });
  });
}

test("HTTP adapter reports a non-JSON response", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("<html>Gateway</html>", { status: 502 }));
  await assert.rejects(createRepository().snapshot(), { message: /伺服器暫時沒有回應/ });
});

test("HTTP adapter reports a network failure", async (t) => {
  t.mock.method(globalThis, "fetch", async () => { throw new TypeError("Network error"); });
  await assert.rejects(createRepository().snapshot(), { message: /無法連線到伺服器/ });
});

test("HTTP adapter reports when the supplied network request is aborted", async (t) => {
  const controller = new AbortController();
  t.mock.method(AbortSignal, "timeout", () => controller.signal);
  t.mock.method(globalThis, "fetch", (_url, { signal }) => new Promise((_, reject) => {
    signal.addEventListener("abort", () => reject(signal.reason), { once: true });
  }));
  const request = createRepository().snapshot();
  controller.abort(new DOMException("Timed out", "TimeoutError"));
  await assert.rejects(request, { message: /無法連線到伺服器/ });
});
