const { test } = require("node:test"),
  assert = require("node:assert/strict");
const { fixture } = require("../helpers/runtime.cjs");
const flush = () => new Promise(setImmediate);
for (const [name, change] of Object.entries({
  group: { libraryID: 2 },
  deleted: { deleted: true },
  feed: { isFeedItem: true },
  attachment: { isRegularItem: () => false },
}))
  test("skip " + name, async () => {
    const { item, api, calls } = fixture();
    Object.assign(item, change);
    await api.translate(1, true);
    assert.equal(calls.length, 0);
  });
for (const action of [
  "source",
  "manual",
  "config",
  "shutdown",
  "extra",
  "deleted",
])
  test("in flight " + action, async () => {
    const d = Promise.withResolvers();
    const { api, item, meta, saves, response, config } = fixture({
      fetch: () => d.promise,
    });
    const p = api.translate(1, false);
    await flush();
    if (action === "source") meta.title = "Changed";
    if (action === "manual") meta.extra += "\ntitleTranslation: 用户";
    if (action === "extra") meta.extra += "\ncustom: keep";
    if (action === "config") await api.save({ ...config, auto: false }, "");
    if (action === "shutdown") api.shutdown();
    if (action === "deleted") item.deleted = true;
    d.resolve(response);
    await p;
    assert.equal(saves.length, action === "extra" ? 1 : 0);
    if (action === "extra")
      assert.equal(
        meta.extra,
        "arXiv:123\ncustom: keep\ntitleTranslation: 标题",
      );
  });
test("queue debounce and late abstract", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { api, meta, calls, saves } = fixture();
  api.notify("modify", "item", [2]);
  api.notify("add", "item", [1]);
  api.notify("modify", "item", [1]);
  t.mock.timers.tick(1799);
  await flush();
  assert.equal(calls.length, 0);
  t.mock.timers.tick(1);
  await flush();
  assert.equal(saves.length, 1);
  meta.abstractNote = "Late";
  api.notify("modify", "item", [1]);
  t.mock.timers.tick(1800);
  await flush();
  assert.equal(calls.length, 2);
  assert.deepEqual(
    JSON.parse(JSON.parse(calls[1].options.body).messages[1].content),
    { title: "", abstract: "Late" },
  );
  api.notify("add", "item", [1]);
  api.shutdown();
  t.mock.timers.tick(2000);
  await flush();
  assert.equal(calls.length, 2);
});
for (const status of [401, 429, 500])
  test("retry " + status, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let count = 0;
    const { api, saves, logs } = fixture({
      fetch: async () => {
        count++;
        return { ok: false, status };
      },
    });
    api.add(1);
    await flush();
    t.mock.timers.tick(1500);
    await flush();
    t.mock.timers.tick(3000);
    await flush();
    assert.equal(count, status === 401 ? 1 : 3);
    assert.equal(saves.length, 0);
    assert.equal(logs.length, 1);
  });
test("timeout abort and transport policy", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { api, config } = fixture({
    fetch: async (_, options) => {
      assert.equal(options.redirect, "error");
      assert.equal(options.credentials, "omit");
      assert.equal(options.headers.Authorization, "Bearer fixture");
      return new Promise((_, reject) =>
        options.signal.addEventListener("abort", () =>
          reject(Error("timeout")),
        ),
      );
    },
  });
  const p = api.request(config, "fixture", { title: "Demo" });
  t.mock.timers.tick(60000);
  await assert.rejects(p, /timeout/);
});
test("disabled and unrelated notifications never enqueue work", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { api, config, calls } = fixture();
  api.notify("delete", "item", [1]);
  api.notify("add", "collection", [1]);
  config.auto = false;
  api.notify("add", "item", [1]);
  config.auto = true;
  api.notify("add", "item", [2]);
  await api.save({ ...config, auto: false }, "");
  t.mock.timers.tick(2000);
  await flush();
  assert.equal(calls.length, 0);
});
test("drain serializes pending work and preserves forced requests", async () => {
  const gate = Promise.withResolvers();
  let count = 0;
  const { api, response, saves, createItem } = fixture({
    fetch: async () => {
      count++;
      await gate.promise;
      return response;
    },
  });
  api.add(1);
  createItem(2, { title: "Second", extra: "titleTranslation: 原译" });
  api.add(2, true);
  api.add(2);
  await flush();
  assert.equal(count, 1);
  gate.resolve();
  await flush();
  assert.equal(saves.length, 2);
});

for (const action of ["switch", "manual", "source", "removed", "partial"])
  test("queued " + action, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const gate = Promise.withResolvers(),
      sent = [];
    const f = fixture({
      fetch: async (url, o) => {
        sent.push({ url, o });
        await gate.promise;
        return f.response;
      },
    });
    const second = {
      title: "Second",
      abstractNote: action === "partial" ? "Late" : "",
      extra: "DOI: mock",
    };
    f.createItem(2, second);
    f.api.add(1);
    f.api.add(2, true);
    await flush();
    if (action === "switch") {
      f.api.notify("add", "item", [2]);
      await f.api.save({ ...f.config, base: "https://example.com/v2" }, "");
    }
    if (["manual", "partial"].includes(action))
      second.extra += "\ntitleTranslation: 手工";
    if (action === "source") second.title = "Updated";
    if (action === "removed") f.items.delete(2);
    gate.resolve();
    await flush();
    t.mock.timers.tick(2000);
    await flush();
    if (action === "switch") assert.equal(sent[0].o.signal.aborted, true);
    if (action === "partial") {
      assert.equal(sent.length, 2);
      assert.equal(
        JSON.parse(JSON.parse(sent[1].o.body).messages[1].content).title,
        "",
      );
      assert.equal(
        second.extra,
        "DOI: mock\ntitleTranslation: 手工\nabstractTranslation: 摘要",
      );
    } else assert.equal(sent.length, 1);
    if (action === "manual") assert.match(second.extra, /手工$/);
  });
for (const action of [
  "delete",
  "group",
  "manual",
  "source",
  "shutdown",
  "config",
])
  test("backoff " + action, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let attempts = 0;
    const f = fixture({
      fetch: async () => {
        attempts++;
        return { ok: false, status: 503 };
      },
    });
    const work = f.api.translate(1, false);
    await flush();
    if (action === "delete") f.item.deleted = true;
    if (action === "group") f.item.libraryID = 2;
    if (action === "manual") f.meta.extra += "\ntitleTranslation: 用户";
    if (action === "source") f.meta.title = "Changed";
    if (action === "shutdown") f.api.shutdown();
    if (action === "config") await f.api.save({ ...f.config, auto: false }, "");
    t.mock.timers.tick(1500);
    await flush();
    assert.equal(attempts, 1);
    await work;
  });
test("config invalidates pending debounce and recent modifications", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = fixture();
  f.api.notify("add", "item", [1]);
  await f.api.save({ ...f.config, base: "https://example.com" }, "");
  f.api.notify("modify", "item", [1]);
  t.mock.timers.tick(2000);
  await flush();
  assert.equal(f.calls.length, 0);
});

for (const kind of [
  "filter",
  "invalid",
  "bad-json",
  "redirect",
  "oversize",
  "network",
  "429",
  "503",
  "501",
])
  test("retry policy " + kind, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let attempts = 0;
    const f = fixture({
      fetch: async () => {
        attempts++;
        if (kind === "network") throw new TypeError("fixture");
        if (kind === "redirect") return { ok: false, status: 302 };
        if (kind === "oversize")
          return { ...f.response, headers: { get: () => "99999999" } };
        if (kind === "bad-json")
          return {
            ok: true,
            json: async () => {
              throw new SyntaxError("fixture");
            },
          };
        if (kind === "filter" || kind === "invalid")
          return {
            ok: true,
            json: async () => ({
              choices: [
                {
                  finish_reason: kind === "filter" ? "content_filter" : "stop",
                  message: { content: "bad" },
                },
              ],
            }),
          };
        return { ok: false, status: Number(kind), headers: { get: () => "4" } };
      },
    });
    f.api.add(1);
    await flush();
    t.mock.timers.tick(1500);
    await flush();
    if (kind === "429") assert.equal(attempts, 1);
    for (let i = 0; i < 3; i++) {
      t.mock.timers.tick(4000);
      await flush();
    }
    assert.equal(attempts, ["network", "429", "503"].includes(kind) ? 3 : 1);
    assert.equal(f.saves.length, 0);
    assert.doesNotMatch(f.logs.join(" "), /fixture/);
  });
test("save failure restores only unchanged unsaved Extra", async () => {
  const { item, api, meta } = fixture();
  item.saveTx = async () => {
    throw Error("rollback");
  };
  await assert.rejects(api.translate(1, false), /rollback/);
  assert.equal(meta.extra, "arXiv:123");
  item.saveTx = async () => {
    meta.extra = "edited";
    throw Error("rollback");
  };
  await assert.rejects(api.translate(1, false));
  assert.equal(meta.extra, "edited");
});

test("streamed size limit without content-length", async () => {
  const { api } = fixture({
    fetch: async () => new Response(new Uint8Array(2 * 1024 * 1024 + 1)),
  });
  await assert.rejects(api.translate(1, false), /响应过大/);
});
test("only requested title and abstract enter model data", async () => {
  const f = fixture();
  Object.assign(f.meta, {
    authors: "private",
    notes: "note",
    attachment: "paper",
    abstractNote: "Abstract",
  });
  await f.api.translate(1, false);
  const body = JSON.parse(f.calls[0].options.body);
  assert.deepEqual(JSON.parse(body.messages[1].content), {
    title: "Test",
    abstract: "Abstract",
  });
  assert.equal(body.messages.length, 2);
});
test("long retry-after stops automatic attempts", async () => {
  let calls = 0;
  const f = fixture({
    fetch: async () => {
      calls++;
      return { ok: false, status: 429, headers: { get: () => "120" } };
    },
  });
  await assert.rejects(f.api.translate(1, false), /429/);
  assert.equal(calls, 1);
});
