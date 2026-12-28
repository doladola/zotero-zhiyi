let generation = 0,
  stopped = false,
  observer,
  working = false,
  last = "",
  count = 0,
  failed = 0;
const queue = new Map(),
  timers = new Map(),
  recent = new Set(),
  writes = new Set();

const waits = new Set();
function pause(ms) {
  return new Promise((resolve) => {
    const done = () => {
      clearTimeout(timer);
      waits.delete(done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    waits.add(done);
  });
}
function cancelTasks() {
  generation++;
  const cancelled = queue.size + timers.size + Number(working);
  for (const timer of timers.values()) clearTimeout(timer);
  for (const done of waits) done();
  for (const ctrl of active) ctrl.abort();
  queue.clear();
  timers.clear();
  recent.clear();
  if (cancelled) last = "配置变更，已取消任务 " + cancelled;
}
/** Capture authorization before waiting behind another item. Never queue a key. */
function snapshot(id, force) {
  const item = Zotero.Items.get(id);
  if (stopped || !eligible(item)) return;
  return {
    id,
    force,
    generation,
    input: pending(item, force),
    before: {
      title: translation(item, "title"),
      abstract: translation(item, "abstract"),
    },
  };
}
function unchanged(task, item, k) {
  return (
    task.input[k] &&
    translationLines(item.getField("extra"), k).length <= 1 &&
    task.input[k] === source(item, k) &&
    translation(item, k) === task.before[k]
  );
}
async function translate(id, force, task = snapshot(id, force)) {
  if (!task || task.generation !== generation) return;
  const c = read();
  validate(c);
  const key = (await login(c.base))?.password || "";
  let result;
  for (let n = 0; n < 3; n++) {
    if (stopped || task.generation !== generation) return;
    const item = Zotero.Items.get(id);
    if (!eligible(item)) return;
    for (const k in fields) if (!unchanged(task, item, k)) task.input[k] = "";
    if (!task.input.title && !task.input.abstract) return;
    try {
      result = await request(c, key, task.input);
      break;
    } catch (e) {
      if (task.generation !== generation) return;
      if (n === 2 || !e?.retryable) throw e;
      await pause(Math.max(1500 * (n + 1), e.retryAfter || 0));
    }
  }
  if (stopped || task.generation !== generation) return;
  const i = Zotero.Items.get(id);
  if (!eligible(i)) return;
  const original = i.getField("extra") || "";
  let extra = original,
    updated = false;
  for (const k in fields) {
    if (unchanged(task, i, k)) {
      extra = merge(extra, k, result[k]);
      updated = true;
    }
  }
  if (updated) {
    writes.add(id);
    try {
      i.setField("extra", extra);
      await i.saveTx();
      count++;
      last = "已保存译文";
    } catch (error) {
      if (i.getField("extra") === extra) i.setField("extra", original);
      throw error;
    } finally {
      writes.delete(id);
    }
  }
}
async function drain() {
  if (working) return;
  working = true;
  try {
    while (queue.size && !stopped) {
      let [id, task] = queue.entries().next().value;
      queue.delete(id);
      try {
        await translate(id, task.force, task);
      } catch (e) {
        failed++;
        last = /^接口返回 HTTP \d{3}$/.test(e.message)
          ? e.message
          : "翻译失败，请检查网络和接口设置";
        Zotero.debug("ZhiYi: " + last);
      }
    }
  } finally {
    working = false;
  }
}
function add(id, force = false) {
  enqueue(snapshot(id, force));
}
function enqueue(task) {
  if (!task || task.generation !== generation) return;
  const { id, force } = task;
  if (queue.get(id)?.force && !force) return;
  queue.set(id, task);
  void drain();
}
function notify(event, type, ids) {
  if (stopped || type !== "item" || !["add", "modify"].includes(event)) return;
  const epoch = generation,
    c = read();
  if (!c.auto || !c.base || !c.model) return;
  for (let id of ids) {
    if (writes.has(id)) continue;
    if (event === "add") recent.add(id);
    if (!recent.has(id)) continue;
    clearTimeout(timers.get(id));
    timers.set(
      id,
      setTimeout(() => {
        timers.delete(id);
        if (!stopped && epoch === generation && read().auto) add(id);
      }, 1800),
    );
  }
}
