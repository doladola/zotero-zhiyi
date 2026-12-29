const { test } = require("node:test"),
  assert = require("node:assert/strict");
const { runtime, fixture } = require("../helpers/runtime.cjs");
const { endpoint, parse, validate, merge } = runtime();
for (const host of ["localhost", "127.0.0.1", "[::1]"])
  test("loopback " + host, () =>
    assert.equal(
      endpoint("http://" + host + "/v1/"),
      "http://" + host + "/v1/chat/completions",
    ),
  );
for (const url of [
  "https://example.org/v1?",
  "https://example.org/v1#",
  "https://example.org/v1?#",
  "https://example.org/v1/client_secret/fixture",
  "https://example.org/v1/token=fixture",
  "http://example.org",
  "https://example.org?x=1",
  "https://example.org/#x",
  "file:///tmp",
  "https://user@example.org",
])
  test("reject " + url, () => assert.throws(() => endpoint(url)));
test("validation", () => {
  assert.equal(
    endpoint("https://example.org/chat/completions"),
    "https://example.org/chat/completions",
  );
  assert.throws(() => validate({}));
  const config = { base: "https://example.org", model: "test" };
  assert.deepEqual(Object.keys(validate(config)), []);
  for (const params of [
    "[",
    "null",
    "[]",
    "1",
    ...["api_key", "__proto__", "stream", "tools", "model", "messages"].map(
      (k) => JSON.stringify({ [k]: 1 }),
    ),
  ])
    assert.throws(() => validate({ ...config, params }));
});
const decode = (content, finish_reason) =>
  parse(
    { choices: [{ message: { content }, finish_reason }] },
    { title: "Test" },
  );
const valid = JSON.stringify({ title: "标题\n 文本", abstract: "" });
for (const reason of ["length", "content_filter"])
  test(reason, () => assert.throws(() => decode(valid, reason)));
for (const [n, value] of [
  null,
  "bad",
  "{}",
  "null",
  "<think>bad",
  valid + "</think>",
  ...[
    "",
    "English",
    "<analysis>标题",
    "<think>标题",
    "长".repeat(181),
    false,
  ].map((title) => JSON.stringify({ title, abstract: "" })),
].entries())
  test("malformed " + n, () => assert.throws(() => decode(value)));
test("ignore reasoning and normalize output", () =>
  assert.equal(
    decode("<thinking>abc</thinking>\n" + valid).title,
    "标题 文本",
  ));
test("preserve unrelated extra and literal replacement tokens", () => {
  const first = merge("", "title", "旧");
  assert.equal(first, "titleTranslation: 旧");
  const extra = "DOI: 123\r\n" + first + "\r\ncustom: a\n";
  assert.equal(
    merge(extra, "title", "$& 新"),
    extra.replace("旧", () => "$& 新"),
  );
  assert.equal(
    merge(extra, "abstract", "摘要"),
    extra + "abstractTranslation: 摘要",
  );
});
test("language and manual translations", () => {
  const { item, meta, api } = fixture();
  meta.extra = "TITLETRANSLATION: 手工";
  assert.equal(api.pending(item, false).title, "");
  assert.equal(api.pending(item, true).title, "Test");
  meta.title = "中文";
  assert.equal(api.pending(item, true).title, "");
  meta.title = "日本語の例";
  assert.equal(api.pending(item, true).title, meta.title);
});

for (const choice of [
  { message: { content: JSON.stringify({ title: "Test", abstract: "" }) } },
  { message: { content: valid, refusal: "declined" } },
  { message: { content: valid }, finish_reason: "unknown" },
  { message: { content: "<think><reasoning>abc</reasoning></think>" + valid } },
  { message: { content: valid.replace("标题", "<think>abc</think>标题") } },
])
  test("reject invalid choice " + JSON.stringify(choice), () =>
    assert.throws(() => parse({ choices: [choice] }, { title: "Test" })),
  );
for (const key of [
  "client_secret",
  "refresh_token",
  "X-Api-Key",
  "auth",
  "Proxy.Authorization",
  "ａｐｉ＿ｋｅｙ",
  "Authorization",
  "apiKey",
  "API_KEY",
  "access-token",
  "password",
])
  test("reject credential " + key, () => {
    assert.throws(() =>
      validate({
        base: "https://example.org",
        model: "mock",
        params: JSON.stringify({ nested: [{ [key]: "fixture" }] }),
      }),
    );
  });
for (const extra of [
  "titleTranslation:\nTITLETRANSLATION: 手工",
  "titleTranslation: 旧\r\ntitleTranslation: 手工",
]) {
  test("preserve duplicate translations " + extra, async () => {
    const { api, meta, item, calls } = fixture();
    meta.extra = extra;
    assert.ok(api.translation(item, "title"));
    await api.translate(1, false);
    await api.translate(1, true);
    assert.equal(calls.length, 0);
    assert.equal(meta.extra, extra);
    assert.equal(api.merge(extra, "title", "新"), extra);
  });
}

test("safe generation parameters remain usable", () => {
  const params = {
    max_tokens: 500,
    max_completion_tokens: 1000,
    reasoning_effort: "low",
    thinking: { type: "disabled" },
  };
  assert.equal(
    validate({
      base: "https://example.org",
      model: "test",
      params: JSON.stringify(params),
    }).max_tokens,
    500,
  );
});
