const views = new Map();
function compactExtra(w) {
  if (views.has(w)) return;
  const doc = w.document,
    html = "http://www.w3.org/1999/xhtml";
  const style = doc.createElementNS(html, "style");
  style.textContent =
    ".zy-folded-extra{display:none!important}.zy-extra-preview{white-space:pre-wrap;overflow-wrap:anywhere;flex:1;min-width:0}.zy-extra-preview button{font:inherit;color:inherit;opacity:.7;cursor:pointer;background:none;border:0;padding:0 4px}.zy-extra-preview button:hover{opacity:1;text-decoration:underline}";
  doc.documentElement.appendChild(style);
  let timer;
  function scan() {
    timer = null;
    for (let ed of doc.querySelectorAll(
      '[aria-labelledby="itembox-field-extra-label"]',
    )) {
      const cell = ed.parentElement;
      if (!cell?.classList.contains("meta-data")) continue;
      const raw = ed.value;
      if (typeof raw !== "string") continue;
      const lines = raw.split(/\r?\n/),
        kept = lines.filter(
          (l) => !/^(titleTranslation|abstractTranslation):/i.test(l),
        );
      let box = cell.querySelector(".zy-extra-preview");
      const item = ed.closest("info-box, item-box")?.item;
      if (
        !eligible(item) ||
        item.getField("extra") !== raw ||
        Object.keys(fields).some((k) => translationLines(raw, k).length > 1) ||
        kept.length === lines.length
      ) {
        ed.classList.remove("zy-folded-extra");
        box?.remove();
        continue;
      }
      if (box && box._editor === ed && box._raw === raw) continue;
      if (ed.matches(":focus-within")) continue;
      box?.remove();
      box = doc.createElementNS(html, "div");
      box.className = "zy-extra-preview";
      box._editor = ed;
      box._raw = raw;
      const text = doc.createElementNS(html, "span"),
        btn = doc.createElementNS(html, "button");
      text.textContent = kept.join("\n").trim();
      btn.type = "button";
      btn.title = "查看或编辑完整的其他字段";
      function toggle(open) {
        ed.classList.toggle("zy-folded-extra", !open);
        text.hidden = open;
        btn.textContent = open
          ? "收起"
          : text.textContent
            ? "…"
            : "查看完整字段";
        btn.setAttribute("aria-expanded", String(open));
      }
      btn.addEventListener("click", () =>
        toggle(ed.classList.contains("zy-folded-extra")),
      );
      box.append(text, btn);
      cell.appendChild(box);
      toggle(false);
    }
  }
  const observer = new w.MutationObserver((records) => {
    if (
      timer ||
      !records.some(
        (r) =>
          r.target.closest?.("info-box,item-box,.meta-row") ||
          [...r.addedNodes].some(
            (n) =>
              n.nodeType === 1 &&
              (n.matches("info-box,item-box,.meta-row") ||
                n.querySelector(".meta-label-extra")),
          ),
      )
    )
      return;
    timer = setTimeout(scan, 30);
  });
  observer.observe(doc.documentElement, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["value"],
  });
  views.set(w, () => {
    observer.disconnect();
    clearTimeout(timer);
    style.remove();
    doc.querySelectorAll(".zy-extra-preview").forEach((b) => b.remove());
    doc
      .querySelectorAll(".zy-folded-extra")
      .forEach((e) => e.classList.remove("zy-folded-extra"));
    views.delete(w);
  });
  scan();
}
function onMainWindowUnload({ window }) {
  views.get(window)?.();
}
