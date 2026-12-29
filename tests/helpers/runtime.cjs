const vm = require("node:vm"),
  fs = require("node:fs"),
  path = require("node:path");
const modules = require("../../scripts/modules.json");
function runtime(overrides = {}) {
  const context = vm.createContext({
    URL,
    TextDecoder,
    fetch,
    setTimeout,
    clearTimeout,
    ...overrides,
  });
  for (const name of process.env.ZHIYI_BUNDLE
    ? [path.resolve(process.env.ZHIYI_BUNDLE)]
    : modules) {
    const filename = path.resolve("src", name);
    vm.runInContext(fs.readFileSync(filename, "utf8"), context, { filename });
  }
  return context;
}
function fixture(overrides = {}) {
  const config = {
    base: "https://example.org/v1",
    model: "mock",
    params: "{}",
    auto: true,
  };
  const meta = { title: "Test", abstractNote: "", extra: "arXiv:123" };
  const calls = [],
    logs = [],
    saves = [];
  const items = new Map();
  function createItem(id, data) {
    const entry = {
      id,
      libraryID: 1,
      isRegularItem: () => true,
      getField: (k) => data[k],
      setField: (k, v) => (data[k] = v),
      saveTx: async () => saves.push(data.extra),
    };
    items.set(id, entry);
    return entry;
  }
  const item = createItem(1, meta);
  const Zotero = {
    Items: { get: (id) => items.get(id) },
    Libraries: { userLibraryID: 1 },
    getMainWindow: () => ({ AbortController }),
    debug: (v) => logs.push(v),
    Notifier: { unregisterObserver() {} },
  };
  const Services = {
    prefs: {
      getStringPref: () => JSON.stringify(config),
      setStringPref: (_, s) => Object.assign(config, JSON.parse(s)),
    },
    logins: { searchLoginsAsync: async () => [] },
  };
  const response = {
    ok: true,
    get body() {
      return Response.json({
        choices: [
          {
            message: {
              content: JSON.stringify({ title: "标题", abstract: "摘要" }),
            },
          },
        ],
      }).body;
    },
  };
  const api = runtime({
    Zotero,
    Services,
    fetch: async (url, options) => {
      calls.push({ url, options });
      return response;
    },
    ...overrides,
  });
  return {
    items,
    createItem,
    item,
    meta,
    config,
    calls,
    saves,
    logs,
    api,
    response,
    Zotero,
    Services,
  };
}
module.exports = { runtime, fixture };
