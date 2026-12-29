const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { fixture } = require("../helpers/runtime.cjs");
test("fresh preferences require opt-in and preserve existing choices", () => {
  const f = fixture();
  f.Services.prefs.getStringPref = (_, fallback) => fallback;
  assert.equal(vm.runInContext("read().auto", f.api), false);
  for (const auto of [true, false]) {
    f.Services.prefs.getStringPref = () =>
      JSON.stringify({ ...f.config, auto });
    assert.equal(vm.runInContext("read().auto", f.api), auto);
  }
});
test("sensitive parameters never reach credentials, preferences or transport", async () => {
  const f = fixture();
  let touched = false;
  f.Services.logins.searchLoginsAsync = async () => {
    touched = true;
    return [];
  };
  f.Services.prefs.setStringPref = () => {
    touched = true;
  };
  const c = {
    ...f.config,
    params: JSON.stringify({ options: [{ client_secret: "private-fixture" }] }),
  };
  for (const operation of [
    () => f.api.save(c, ""),
    () => f.api.request(c, "", {}),
  ]) {
    await assert.rejects(
      operation(),
      (e) =>
        !e.message.includes("private-fixture") && /额外参数/.test(e.message),
    );
  }
  assert.equal(touched, false);
  assert.equal(f.calls.length, 0);
});
for (const length of [null, "1"])
  test("reject unbounded JSON fallback " + length, async () => {
    let parsed = false;
    const { api } = fixture();
    await assert.rejects(
      api.readResponse({
        headers: { get: () => length },
        json: () => {
          parsed = true;
          return {};
        },
      }),
      /读取/,
    );
    assert.equal(parsed, false);
  });
