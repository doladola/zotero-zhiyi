const { test } = require("node:test"),
  assert = require("node:assert/strict");
const { fixture } = require("../helpers/runtime.cjs");
test("register, scope translations, confirm overwrite and dispose", async () => {
  const { api, item, meta, Zotero, calls } = fixture();
  meta.extra = "titleTranslation: 用户";
  let column,
    menu,
    confirmed = false;
  const rows = [];
  Object.assign(Zotero, {
    PreferencePanes: { register() {} },
    ItemTreeManager: { registerColumn: (c) => (column = c) },
    ItemPaneManager: { registerInfoRow: (r) => rows.push(r) },
    MenuManager: { registerMenu: (m) => (menu = m) },
    getMainWindows: () => [],
    getMainWindow: () => ({
      AbortController,
      ZoteroPane: { getSelectedItems: () => [item] },
      confirm: () => confirmed,
    }),
  });
  Zotero.Notifier.registerObserver = () => 1;
  await api.startup({ id: "test" });
  assert.equal(column.dataProvider(item), "用户");
  assert.equal(rows[0].onGetData({ item }), "用户");
  item.libraryID = 2;
  assert.equal(column.dataProvider(item), "");
  assert.equal(rows[0].onGetData({ item }), "");
  rows[0].onItemChange({ item, setEnabled: (v) => assert.equal(v, false) });
  item.libraryID = 1;
  menu.menus[1].onCommand();
  assert.equal(calls.length, 0);
  confirmed = true;
  menu.menus[1].onCommand();
  await new Promise(setImmediate);
  assert.equal(calls.length, 1);
  assert.match(Zotero.ZhiYiLocal.status(), /已保存 1/);
  api.shutdown();
  assert.equal(Zotero.ZhiYiLocal, undefined);
});
test("credential CRUD scoped by normalized endpoint", async () => {
  let old;
  const { api, Services, config } = fixture({
    Components: {
      interfaces: {},
      classes: {
        "@mozilla.org/login-manager/loginInfo;1": {
          createInstance: () => ({
            init(origin, _, realm, name, password) {
              Object.assign(this, { origin, realm, password });
            },
          }),
        },
      },
    },
  });
  Services.logins = {
    searchLoginsAsync: async ({ httpRealm }) =>
      old?.realm === httpRealm ? [old] : [],
    addLoginAsync: (v) => (old = v),
    modifyLoginAsync: (_, v) => (old = v),
    removeLoginAsync: () => (old = null),
  };
  await api.save(config, "mock");
  assert.equal(old.origin, "chrome://zhiyi");
  assert.equal(old.realm, config.base + "/chat/completions");
  assert.equal(await api.login("https://example.org/other"), undefined);
  await api.save(config, "next");
  assert.equal(old.password, "next");
  await api.save(config, "");
  assert.equal(old, null);
});
test("Extra only folds in personal library and restores on unload", (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { api, item, meta } = fixture();
  meta.extra += "\ntitleTranslation: 译文";
  let folded, preview, callback, disposed;
  const ed = {
    value: meta.extra,
    closest: (selector) => (selector.includes("info-box") ? { item } : null),
    matches: () => false,
    classList: {
      toggle: (_, v) => (folded = v),
      contains: () => folded,
      remove: () => (folded = false),
    },
    parentElement: {
      classList: { contains: () => true },
      querySelector: () => preview,
      appendChild: (b) => (preview = b),
    },
  };
  const window = {
    MutationObserver: class {
      constructor(fn) {
        callback = fn;
      }
      observe() {}
      disconnect() {
        disposed = true;
      }
    },
    document: {
      documentElement: { appendChild() {} },
      querySelectorAll: (q) =>
        q.startsWith("[") ? [ed] : q.includes("preview") ? [preview] : [ed],
      createElementNS: () => ({
        append(...children) {
          this.children = children;
        },
        setAttribute() {},
        addEventListener(_, fn) {
          this.click = fn;
        },
        remove() {
          if (this === preview) preview = null;
        },
      }),
    },
  };
  api.onMainWindowLoad({ window });
  api.onMainWindowLoad({ window });
  assert.equal(folded, true);
  const [text, button] = preview.children;
  assert.equal(text.textContent, "arXiv:123");
  button.click();
  assert.equal(folded, false);
  button.click();
  assert.equal(folded, true);
  const original = meta.extra;
  ed.value = meta.extra = original + "\ntitleTranslation: 手工";
  callback([{ target: ed }]);
  t.mock.timers.tick(30);
  assert.equal(folded, false);
  ed.value = meta.extra = original;
  item.libraryID = 2;
  callback([{ target: ed }]);
  t.mock.timers.tick(30);
  assert.equal(folded, false);
  assert.equal(preview, null);
  item.libraryID = 1;
  callback([{ target: ed }]);
  t.mock.timers.tick(30);
  api.onMainWindowUnload({ window });
  assert.equal(disposed, true);
  assert.equal(folded, false);
});

test("concurrent saves are rejected and a failed pref write restores the login", async () => {
  const { api, Services, config } = fixture();
  let stored = { password: "synthetic" };
  Services.logins = {
    searchLoginsAsync: async () => [stored],
    removeLoginAsync: async () => (stored = null),
    addLoginAsync: async (v) => (stored = v),
  };
  const gate = Promise.withResolvers();
  Services.logins.searchLoginsAsync = () => gate.promise;
  const first = api.save(config, "");
  const other = api.save(config, "");
  Services.prefs.setStringPref = () => {
    throw Error("prefs");
  };
  gate.resolve([stored]);
  await Promise.all([
    assert.rejects(first, /prefs/),
    assert.rejects(other, /保存中/),
  ]);
  assert.equal(stored.password, "synthetic");
});

for (const action of ["add", "modify", "remove"])
  test(
    "credential " + action + " failure leaves preferences unchanged",
    async () => {
      const { api, config, Services } = fixture({
        Components: {
          interfaces: {},
          classes: {
            "@mozilla.org/login-manager/loginInfo;1": {
              createInstance: () => ({ init() {} }),
            },
          },
        },
      });
      Services.logins.searchLoginsAsync = async () =>
        action === "add" ? [] : [{ password: "mock" }];
      Services.logins[action + "LoginAsync"] = async () => {
        throw Error("storage");
      };
      await assert.rejects(
        api.save(
          { ...config, model: "changed" },
          action === "remove" ? "" : "new",
        ),
        /storage/,
      );
      assert.equal(config.model, "mock");
    },
  );
