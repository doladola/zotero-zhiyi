(function () {
  const $ = (id) => document.getElementById("zy-" + id);
  let tries = 0;
  async function setup() {
    if (!$("panel")) {
      if (++tries < 60) window.setTimeout(setup, 100);
      return;
    }
    if ($("panel").dataset.ready) return;
    $("panel").dataset.ready = "true";
    const api = Zotero.ZhiYiLocal,
      c = api.read(),
      say = (s) => ($("result").textContent = s);
    for (let k of ["base", "model", "params", "prompt"]) $(k).value = c[k];
    $("auto").checked = c.auto;
    let seq = 0,
      credentialReady = false,
      busy = false;
    function ready(value) {
      credentialReady = value;
      for (const action of ["save", "test"])
        $(action).disabled = busy || !credentialReady;
    }
    function bind(k, fn) {
      const exclusive = ["test", "save"].includes(k);
      $(k).addEventListener("click", async (e) => {
        e.preventDefault();
        if ($(k).disabled) return;
        if (exclusive) {
          busy = true;
          ready(credentialReady);
        } else $(k).disabled = true;
        try {
          await fn();
        } catch {
          say("操作失败，请核对配置、凭据存储与网络");
        } finally {
          if (exclusive) {
            busy = false;
            ready(credentialReady);
          } else $(k).disabled = false;
        }
      });
    }
    async function secret() {
      ready(false);
      const n = ++seq;
      $("key").value = "";
      try {
        let v = await api.secret($("base").value.trim());
        if (n === seq) {
          $("key").value = v;
          ready(true);
        }
      } catch {
        if (n === seq) say("请确认接口地址和凭据存储可用");
      }
    }
    $("base").addEventListener("input", () => {
      seq++;
      ready(false);
      $("key").value = "";
    });
    $("base").addEventListener("change", secret);
    $("key").addEventListener("input", () => {
      seq++;
      ready(true);
    });
    for (const name of ["model", "prompt", "params", "auto"]) {
      $(name).addEventListener("input", () => {
        if (busy) say("设置有修改，请重新测试并保存");
      });
    }
    const config = () => ({
      base: $("base").value.trim(),
      model: $("model").value.trim(),
      params: $("params").value.trim() || "{}",
      auto: $("auto").checked,
      prompt: $("prompt").value.trim() || api.defaults.prompt,
    });
    bind("reset", () => {
      $("prompt").value = api.defaults.prompt;
    });
    for (let k of ["low", "off", "none"])
      bind(k, () => {
        let obj = JSON.parse(config().params);
        delete obj.reasoning_effort;
        delete obj.enable_thinking;
        delete obj.thinking;
        if (k === "low") obj.reasoning_effort = "low";
        if (k === "off") obj.enable_thinking = false;
        $("params").value = JSON.stringify(obj, null, 2);
      });
    bind("save", async () => {
      const revision = seq,
        values = config();
      await api.save(values, $("key").value.trim());
      if (
        revision === seq &&
        JSON.stringify(values) === JSON.stringify(config())
      )
        say("设置已保存");
    });
    bind("test", async () => {
      const revision = seq,
        values = config();
      say("测试中…");
      const result = await api.test(values, $("key").value.trim());
      if (
        revision === seq &&
        JSON.stringify(values) === JSON.stringify(config())
      )
        say("测试通过 · " + result + "。请保存设置。");
    });
    let el = $("status");
    function refresh() {
      if (el.isConnected && Zotero.ZhiYiLocal) {
        el.textContent = api.status();
        window.setTimeout(refresh, 1200);
      }
    }
    refresh();
    await secret();
  }
  window.setTimeout(setup, 0);
})();
