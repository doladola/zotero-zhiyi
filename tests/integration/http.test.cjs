const assert = require("node:assert/strict"),
  http = require("node:http");
const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (s) => (body += s));
  req.on("end", () => {
    assert.equal(req.url, "/v1/chat/completions");
    let b = JSON.parse(body);
    assert.equal(b.reasoning_effort, "low");
    assert.equal(b.stream, false);
    let data = JSON.parse(b.messages[1].content);
    res.end(
      JSON.stringify({
        choices: [
          {
            message: {
              reasoning_content: "private",
              content:
                "<think>ignore</think>" +
                JSON.stringify({
                  title: data.title ? "中文标题" : "",
                  abstract: data.abstract ? "中文摘要" : "",
                }),
            },
          },
        ],
      }),
    );
  });
});
let meta = { title: "Testing", abstractNote: "", extra: "arXiv:123" },
  saved = 0;
let item = {
  libraryID: 1,
  isRegularItem: () => true,
  getField: (k) => meta[k],
  setField: (k, v) => (meta[k] = v),
  saveTx: async () => saved++,
};
let config = {
  model: "test",
  auto: true,
  params: '{"reasoning_effort":"low"}',
};
const Zotero = {
  Items: { get: () => item },
  Libraries: { userLibraryID: 1 },
  getMainWindow: () => ({ AbortController }),
  debug: console.log,
};
const Services = {
  prefs: { getStringPref: () => JSON.stringify(config) },
  logins: { searchLoginsAsync: async () => [] },
};
require("node:test").test("loopback HTTP contract", async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  config.base = "http://127.0.0.1:" + server.address().port + "/v1";
  try {
    const { parse, translate, translation, endpoint, validate } =
      require("../helpers/runtime.cjs").runtime({ Zotero, Services });
    let decode = (s) =>
      parse({ choices: [{ message: { content: s } }] }, { title: "test" });
    for (let v of [
      "<think>bad",
      "not json",
      '{"title":"<think>错误","abstract":""}',
      '{"title":"英文"}',
      '{"title":"abc","abstract":""}',
    ])
      assert.throws(() => decode(v));
    assert.equal(
      decode('```json\n{"title":"你好","abstract":""}\n```').title,
      "你好",
    );
    assert.throws(() => endpoint("http://remote.test"));
    assert.throws(() => validate({ ...config, params: '{"messages":[]}' }));
    await translate(1, false);
    assert.equal(saved, 1);
    assert.equal(translation(item, "title"), "中文标题");
    meta.abstractNote = "Example";
    await translate(1, false);
    assert.equal(saved, 2);
    assert.equal(
      meta.extra,
      "arXiv:123\ntitleTranslation: 中文标题\nabstractTranslation: 中文摘要",
    );
    await translate(1, false);
    assert.equal(saved, 2);
    await translate(1, true);
    assert.equal(saved, 3);
    assert.equal(meta.title, "Testing");
    assert.equal(meta.abstractNote, "Example");
    console.log("PASS");
  } finally {
    server.close();
  }
});

require("node:test").test(
  "loopback redirects cannot forward credentials or metadata",
  async () => {
    let forwarded = 0;
    const redirect = http.createServer((req, res) => {
      if (req.url === "/target") forwarded++;
      res.writeHead(req.url === "/target" ? 200 : 307, { Location: "/target" });
      res.end();
    });
    await new Promise((resolve) => redirect.listen(0, "127.0.0.1", resolve));
    try {
      const { runtime } = require("../helpers/runtime.cjs");
      const api = runtime({ Zotero });
      await assert.rejects(
        api.request(
          { ...config, base: "http://127.0.0.1:" + redirect.address().port },
          "fixture",
          { title: "Demo" },
        ),
      );
      assert.equal(forwarded, 0);
    } finally {
      redirect.close();
    }
  },
);
