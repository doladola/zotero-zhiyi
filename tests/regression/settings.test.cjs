const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");

function panel() {
  const controls = {};
  const saved = [],
    tested = [];
  const secret = Promise.withResolvers();
  const api = {
    read: () => ({
      base: "https://example.org",
      model: "test",
      auto: true,
      params: "{}",
      prompt: "test",
    }),
    secret: () => secret.promise,
    status: () => "",
    save: (c, key) => saved.push(key),
    test: (c, key) => tested.push(key),
  };
  function get(id) {
    return (controls[id] ??= {
      dataset: {},
      value: "",
      addEventListener(type, fn) {
        this[type] = fn;
      },
      async press() {
        if (!this.disabled) await this.click({ preventDefault() {} });
      },
    });
  }
  const file = path.resolve("src/settings.js");
  vm.runInNewContext(
    fs.readFileSync(file, "utf8"),
    {
      Zotero: { ZhiYiLocal: api },
      document: { getElementById: (id) => get(id.slice(3)) },
      window: { setTimeout: (fn) => fn() },
    },
    { filename: file },
  );
  return { get, secret, saved, tested, api };
}
test("loading credentials cannot save a temporary empty key", async () => {
  const { get, secret, saved, tested } = panel();
  await get("save").press();
  await get("test").press();
  assert.deepEqual(saved, []);
  assert.deepEqual(tested, []);
  secret.resolve("fixture");
  await new Promise(setImmediate);
  await get("save").press();
  assert.deepEqual(saved, ["fixture"]);
  get("key").value = "";
  get("key").input();
  await get("save").press();
  assert.deepEqual(saved, ["fixture", ""]);
});
test("failed read leaves credentials untouched until explicit input", async () => {
  const { get, secret, saved } = panel();
  secret.reject(Error());
  await new Promise(setImmediate);
  await get("save").press();
  assert.deepEqual(saved, []);
  get("key").value = "replacement";
  get("key").input();
  await get("save").press();
  assert.deepEqual(saved, ["replacement"]);
});
test("late credential response cannot replace user input", async () => {
  const { get, secret, saved } = panel();
  get("base").input();
  get("base").change();
  get("key").value = "new";
  get("key").input();
  secret.resolve("old");
  await new Promise(setImmediate);
  await get("save").press();
  assert.deepEqual(saved, ["new"]);
});

test("busy save survives further input and excludes test and save", async () => {
  const { api, get, secret, tested } = panel();
  secret.resolve("mock");
  await new Promise(setImmediate);
  const gate = Promise.withResolvers();
  let writes = 0;
  api.save = async () => {
    writes++;
    await gate.promise;
  };
  const first = get("save").press();
  get("key").input();
  const second = get("save").press();
  await get("test").press();
  gate.resolve();
  await Promise.all([first, second]);
  assert.equal(writes, 1);
  assert.deepEqual(tested, []);
});
test("read responses are scoped to endpoint and failures are redacted", async () => {
  const { api, get, secret } = panel();
  const next = Promise.withResolvers();
  api.secret = () => next.promise;
  get("base").value = "https://example.com";
  get("base").input();
  const loading = get("base").change();
  next.resolve("new");
  await loading;
  secret.resolve("old");
  await new Promise(setImmediate);
  assert.equal(get("key").value, "new");
  api.save = async () => {
    throw Error("sensitive fixture");
  };
  await get("save").press();
  assert.doesNotMatch(get("result").textContent, /sensitive/);
});
