const fields = { title: "titleTranslation", abstract: "abstractTranslation" };
function translationLines(extra, k) {
  return (
    String(extra || "").match(new RegExp("^" + fields[k] + ":.*$", "gim")) || []
  );
}
function translation(item, k) {
  for (const line of translationLines(item.getField("extra"), k)) {
    const value = line.slice(line.indexOf(":") + 1).trim();
    if (value) return value;
  }
  return "";
}
function merge(extra, k, v) {
  if (translationLines(extra, k).length > 1) return extra;
  let re = new RegExp("^" + fields[k] + ":.*$", "im"),
    line = fields[k] + ": " + v;
  return re.test(extra)
    ? extra.replace(re, () => line)
    : extra + (extra && !extra.endsWith("\n") ? "\n" : "") + line;
}
function eligible(i) {
  return (
    i &&
    i.libraryID === Zotero.Libraries.userLibraryID &&
    i.isRegularItem() &&
    !i.deleted &&
    !i.isFeedItem
  );
}
function source(i, k) {
  return String(
    i.getField(k === "title" ? "title" : "abstractNote") || "",
  ).trim();
}
function pending(i, force) {
  let data = {};
  for (let k in fields) {
    let s = source(i, k);
    data[k] =
      translationLines(i.getField("extra"), k).length > 1 ||
      (!force && translation(i, k)) ||
      (/\p{Script=Han}/u.test(s) && !/[ぁ-ヿ]/.test(s))
        ? ""
        : s;
  }
  return data;
}
