function sensitiveName(name) {
  const key = name
    .normalize("NFKC")
    .replace(/[\s._-]/g, "")
    .toLowerCase();
  return /^(?:(?:proxy)?authorization|auth|x?apikey|(?:access|refresh|auth|bearer|id|api|session|security)?token|(?:client|api)?secret|secretkey|privatekey|password|passwd|bearer|credentials?)$/.test(
    key,
  );
}
function endpoint(s) {
  let u = new URL(s.trim());
  if (
    u.username ||
    u.password ||
    /[?#]/.test(u.href) ||
    decodeURIComponent(u.pathname)
      .split("/")
      .some(
        (part) =>
          sensitiveName(part.split(/[=:]/, 1)[0]) ||
          /^(?:sk-|ghp_|github_pat_)[\w-]{12,}/i.test(part),
      ) ||
    !(
      u.protocol === "https:" ||
      (u.protocol === "http:" &&
        ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname))
    )
  )
    throw Error("请使用 HTTPS 或本机地址，不要包含密钥或查询参数");
  let path = u.href.replace(/\/+$/, "");
  return path.endsWith("/chat/completions") ? path : path + "/chat/completions";
}
function hasCredential(value) {
  return (
    !!value &&
    typeof value === "object" &&
    Object.entries(value).some(
      ([key, v]) => sensitiveName(key) || hasCredential(v),
    )
  );
}
function validate(c) {
  if (!c.base || !c.model.trim()) throw Error("请填写 Base URL 和模型");
  endpoint(c.base);
  let p;
  try {
    p = JSON.parse(c.params || "{}");
  } catch {
    throw Error("额外参数须为 JSON 对象");
  }
  if (
    !p ||
    Array.isArray(p) ||
    hasCredential(p) ||
    typeof p !== "object" ||
    ["messages", "model", "stream", "tools", "api_key", "__proto__"].some((k) =>
      Object.hasOwn(p, k),
    )
  )
    throw Error("额外参数格式错误或包含保留字段");
  return p;
}
function parse(resp, input) {
  let choice = resp.choices?.[0],
    s = choice?.message?.content;
  if (
    typeof s !== "string" ||
    choice.message.refusal ||
    (choice.finish_reason !== undefined && choice.finish_reason !== "stop")
  )
    throw Error("响应为空或被截断");
  s = s
    .replace(
      /^\s*<(think|thinking|reasoning)\b[^>]*>(?:(?!<\/?(?:think|thinking|reasoning)\b)[\s\S])*<\/\1\s*>/i,
      "",
    )
    .trim();
  if (/<\/?(?:think|thinking|reasoning)\b/i.test(s))
    throw Error("推理标签不完整");
  s = s.replace(/^```(?:json)?\s*([\s\S]*?)\s*```$/i, "$1");
  let out;
  try {
    out = JSON.parse(s);
  } catch {
    throw Error("模型未返回有效 JSON");
  }
  if (
    !out ||
    Object.keys(out).length !== 2 ||
    !Object.hasOwn(out, "title") ||
    !Object.hasOwn(out, "abstract")
  )
    throw Error("译文结构错误");
  for (let k of ["title", "abstract"]) {
    if (typeof out[k] !== "string") throw Error("译文类型错误");
    let v = out[k].replace(/\s+/g, " ").trim();
    if (
      input[k] &&
      (/<(?:analysis|reflection|thought)\b/i.test(v) ||
        !v ||
        /<\/?(?:think|thinking|reasoning)\b/i.test(v) ||
        v.length > Math.max(180, input[k].length * 4) ||
        !/\p{Script=Han}/u.test(v))
    )
      throw Error("译文缺失或格式异常");
    out[k] = input[k] ? v : "";
  }
  return out;
}
