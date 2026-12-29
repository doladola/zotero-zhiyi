/* global cfg, Zotero, Services, IOUtils, PathUtils, Components, ChromeUtils, setTimeout */
/* exported startup, shutdown, install, uninstall */
const plugin = "zhiyi@local.zotero";
const { AddonManager } = ChromeUtils.importESModule(
  "resource://gre/modules/AddonManager.sys.mjs",
);
const { classes: Cc, interfaces: Ci } = Components;
const base = cfg.base;
const extra =
  "Keep: fixture\ntitleTranslation: 手工标题\nabstractTranslation: 手工摘要";
const secret = "synthetic-test-value";
function ensure(condition) {
  if (!condition) throw Error("check failed");
}
async function active(version) {
  for (let i = 0; i < 80; i++) {
    const addon = await AddonManager.getAddonByID(plugin);
    if (addon?.isActive && addon.version === version && Zotero.ZhiYiLocal)
      return addon;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw Error("inactive");
}
async function seed(auto) {
  const api = Zotero.ZhiYiLocal;
  await api.save(
    { ...api.defaults, auto: false, base, model: "fixture" },
    secret,
  );
  const item = new Zotero.Item("journalArticle");
  item.libraryID = Zotero.Libraries.userLibraryID;
  item.setField("title", "Synthetic article");
  item.setField("abstractNote", "Synthetic abstract");
  item.setField("extra", extra);
  await item.saveTx();
  Services.prefs.setIntPref("test.zhiyi.item", item.id);
  if (auto) await api.save({ ...api.read(), auto: true }, secret);
  Services.prefs.setBoolPref("test.zhiyi.auto", auto);
}
async function retained() {
  const api = Zotero.ZhiYiLocal;
  ensure(
    api.read().auto === Services.prefs.getBoolPref("test.zhiyi.auto") &&
      api.read().base === base &&
      api.read().model === "fixture",
  );
  ensure((await api.secret(base)) === secret);
  const item = await Zotero.Items.getAsync(
    Services.prefs.getIntPref("test.zhiyi.item"),
  );
  ensure(item.getField("extra") === extra);
  ensure(item.getField("title") === "Synthetic article");
  ensure(item.getField("abstractNote") === "Synthetic abstract");
}
async function candidate(addon) {
  return new Promise((resolve, reject) => {
    let update;
    addon.findUpdates(
      {
        onUpdateAvailable(_, install) {
          update = install;
        },
        onUpdateFinished(_, status) {
          if (status) reject(Error("lookup"));
          else resolve(update);
        },
      },
      AddonManager.UPDATE_WHEN_USER_REQUESTED,
    );
  });
}
async function translateFixture() {
  const api = Zotero.ZhiYiLocal;
  for (const action of ["save", "test"]) {
    let rejected = false;
    try {
      await api[action](
        { ...api.read(), params: '{"nested":[{"client_secret":"fixture"}]}' },
        "",
      );
    } catch {
      rejected = true;
    }
    ensure(rejected);
    await retained();
  }
  await api.save({ ...api.read(), auto: true }, secret);
  const item = new Zotero.Item("journalArticle");
  item.libraryID = Zotero.Libraries.userLibraryID;
  item.setField("title", "Sample article");
  item.setField("abstractNote", "Sample abstract");
  item.setField("extra", "Keep: untouched");
  await item.saveTx();
  for (let i = 0; i < 100; i++) {
    const value = item.getField("extra");
    if (value.includes("abstractTranslation: 测试摘要")) {
      ensure(value.includes("titleTranslation: 测试标题"));
      ensure(value.includes("Keep: untouched"));
      ensure(item.getField("title") === "Sample article");
      ensure(item.getField("abstractNote") === "Sample abstract");
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw Error("translation timeout");
}
async function exercise(mark) {
  const phase = await IOUtils.readUTF8(
    PathUtils.join(cfg.profile, "phase.txt"),
  );
  await mark("active");
  if (phase === "restart" || phase === "manual-restart") {
    await active(phase === "restart" ? "1.0.3" : cfg.version);
    await retained();
    if (phase === "manual-restart") {
      await mark("translation");
      await translateFixture();
    }
    return;
  }
  const addon = await active("1.0.2");
  if (phase === "manual" || phase === "incompatible") {
    Cc["@mozilla.org/security/x509certdb;1"]
      .getService(Ci.nsIX509CertDB)
      .addCertFromBase64(cfg.ca, "C,,");
    await mark("seed");
    if (phase === "incompatible")
      ensure(Zotero.ZhiYiLocal.read().auto === false);
    await seed(phase === "incompatible");
  }
  await retained();
  if (phase === "manual") {
    const file = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
    file.initWithPath(PathUtils.join(cfg.profile, "manual.xpi"));
    const install = await AddonManager.getInstallForFile(file);
    await install.install();
    await active(cfg.version);
  } else {
    await mark("find");
    const install = await candidate(addon);
    if (phase === "incompatible") ensure(!install);
    else if (phase === "hash") {
      ensure(install);
      try {
        await install.install();
      } catch {
        /* check the native failure below */
      }
      ensure(install.error === AddonManager.ERROR_INCORRECT_HASH);
      await active("1.0.2");
    } else {
      ensure(phase === "upgrade" && install);
      await mark("install");
      await install.install();
      await active("1.0.3");
    }
  }
  await retained();
}
function startup() {
  setTimeout(runProbe, 0);
}
async function runProbe() {
  if (PathUtils.profileDir !== cfg.profile) return;
  const result = PathUtils.join(cfg.profile, "result.txt");
  const mark = (s) => IOUtils.writeUTF8(result, s);
  try {
    await mark("init");
    await Zotero.initializationPromise;
    ensure(Zotero.DataDirectory.dir === cfg.data);
    ensure(!Zotero.Prefs.get("sync.autoSync"));
    await exercise(mark);
    await mark("pass");
  } catch (error) {
    await mark("line " + error.lineNumber + " " + error.name);
  } finally {
    Services.startup.quit(Ci.nsIAppStartup.eForceQuit);
  }
}
function shutdown() {}
function install() {}
function uninstall() {}
