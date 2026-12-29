const prefix = "extensions.zhiyi.",
  origin = "chrome://zhiyi";
const defaults = {
  base: "",
  model: "",
  auto: false,
  params: "{}",
  prompt:
    "将学术论文的标题和摘要忠实翻译成简体中文。保留公式、符号、模型名和专业缩写。不要总结、解释或输出推理过程。",
};
const read = () =>
  JSON.parse(
    Services.prefs.getStringPref(prefix + "config", JSON.stringify(defaults)),
  );
async function login(base) {
  return (
    await Services.logins.searchLoginsAsync({
      origin,
      httpRealm: endpoint(base),
    })
  )[0];
}
let saving = false;
async function save(c, key) {
  if (saving) throw Error("设置保存中");
  saving = true;
  try {
    await persistConfig(c, key);
  } finally {
    saving = false;
  }
}
async function persistConfig(c, key) {
  validate(c);
  let old = await login(c.base);
  let rollback;
  if (key) {
    let info = Components.classes[
      "@mozilla.org/login-manager/loginInfo;1"
    ].createInstance(Components.interfaces.nsILoginInfo);
    info.init(origin, null, endpoint(c.base), "API Key", key, "", "");
    if (old) await Services.logins.modifyLoginAsync(old, info);
    else await Services.logins.addLoginAsync(info);
    rollback = () =>
      old
        ? Services.logins.modifyLoginAsync(info, old)
        : Services.logins.removeLoginAsync(info);
  } else if (old) {
    await Services.logins.removeLoginAsync(old);
    rollback = () => Services.logins.addLoginAsync(old);
  }
  try {
    Services.prefs.setStringPref(prefix + "config", JSON.stringify(c));
  } catch (error) {
    try {
      await rollback?.();
    } catch {
      cancelTasks();
      throw Error("请核对登录管理器中的密钥");
    }
    throw error;
  }
  cancelTasks();
}
function manual(force) {
  let w = Zotero.getMainWindow(),
    items = w.ZoteroPane.getSelectedItems().filter(eligible);
  if (!items.length) return w.alert("请选择个人库中的文献。");
  if (!read().base) return w.alert("请先在设置 → 知译中配置并保存接口。");
  const jobs = items.map((i) => snapshot(i.id, force));
  if (
    force &&
    !w.confirm("重新翻译 " + items.length + " 条文献并覆盖已有译文？")
  )
    return;
  for (const job of jobs) enqueue(job);
}
function inject(w) {
  compactExtra(w);
  if (w.MozXULElement?.insertFTLIfNeeded)
    w.MozXULElement.insertFTLIfNeeded("zhiyi.ftl");
  else w.document.l10n?.addResourceIds(["zhiyi.ftl"]);
}
function onMainWindowLoad({ window }) {
  inject(window);
}
async function startup({ id }) {
  await Zotero.initializationPromise;
  stopped = false;
  Zotero.ZhiYiLocal = {
    read,
    save,
    defaults,
    secret: async (b) => (b ? (await login(b))?.password || "" : ""),
    test: async (c, key) =>
      (
        await request(c, key, {
          title: "Machine learning",
          abstract: "We study neural networks.",
        })
      ).title,
    status: () =>
      "本次运行 · 已保存 " +
      count +
      "  |  等待 " +
      (queue.size + timers.size + (working ? 1 : 0)) +
      "  |  失败 " +
      failed +
      "  " +
      last,
  };
  await Zotero.PreferencePanes.register({
    pluginID: id,
    src: "settings.xhtml",
    label: "知译",
    scripts: ["settings.js"],
  });
  for (let w of Zotero.getMainWindows()) inject(w);
  Zotero.ItemTreeManager.registerColumn({
    pluginID: id,
    dataKey: "zhiyiTitle",
    label: "中文标题",
    dataProvider: (i) => (eligible(i) ? translation(i, "title") : ""),
  });
  for (let k in fields)
    Zotero.ItemPaneManager.registerInfoRow({
      pluginID: id,
      rowID: "zhiyi-" + k,
      label: { l10nID: "zhiyi-" + k },
      position: k === "title" ? "afterCreators" : "end",
      multiline: true,
      nowrap: false,
      editable: false,
      onGetData: ({ item }) => (eligible(item) ? translation(item, k) : ""),
      onItemChange: ({ item, setEnabled }) => setEnabled(!!eligible(item)),
    });
  observer = Zotero.Notifier.registerObserver({ notify }, ["item"], "zhiyi");
  Zotero.MenuManager.registerMenu({
    pluginID: id,
    menuID: "zhiyiActions",
    target: "main/library/item",
    menus: ["fill", "force"].map((k) => ({
      menuType: "menuitem",
      l10nID: "zhiyi-" + k,
      onCommand: () => manual(k === "force"),
    })),
  });
}
function shutdown() {
  for (let dispose of views.values()) dispose();
  stopped = true;
  cancelTasks();
  if (observer !== undefined) Zotero.Notifier.unregisterObserver(observer);
  delete Zotero.ZhiYiLocal;
}
function install() {}
function uninstall() {}
