/* ============================================================
   kernel.js —— Pyodide 内核加载、内嵌源码提取与断网降级
   ============================================================ */

const PY_BEGIN_MARKER = "#__BEGIN_HARNESS_WEB_PY__";
const PY_END_MARKER = "#__END_HARNESS_WEB_PY__";

function extractEmbeddedPython() {
  const tag = $("#harness-src");
  if (!tag) return "";
  const raw = tag.textContent || "";
  const start = raw.indexOf(PY_BEGIN_MARKER);
  const end = raw.lastIndexOf(PY_END_MARKER);
  if (start === -1 || end === -1 || end <= start) return raw.trim();
  return raw.slice(start + PY_BEGIN_MARKER.length, end).trim();
}

function withTimeout(promise, ms) {
  let timerId = null;
  const timeoutPromise = new Promise((_, reject) => {
    timerId = setTimeout(() => reject(new Error(`timeout ${ms}ms`)), ms);
  });
  return Promise.race([promise, timeoutPromise]).finally(() => {
    if (timerId !== null) clearTimeout(timerId);
  });
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = () => reject(new Error(`script load fail: ${src}`));
    document.head.appendChild(script);
  });
}

function populateSourcePreview(src) {
  const pre = $("#src-pre");
  const linesEl = $("#src-lines");
  if (pre && src) pre.textContent = src;
  if (linesEl && src) {
    linesEl.textContent = `约 ${src.split("\n").length} 行`;
  }
}

async function boot() {
  let py = null;
  let lastErr = null;
  for (const cdn of CDNS) {
    try {
      if (typeof loadPyodide === "undefined") await loadScript(cdn.js);
      setStatus("loading", "下载 Python 运行时…");
      py = await withTimeout(loadPyodide({ indexURL: cdn.idx }), PYODIDE_TIMEOUT_MS);
      break;
    } catch (e) {
      lastErr = e;
      console.warn("[classroom] CDN 失败:", cdn.js, e);
    }
  }
  if (!py) {
    degrade("Pyodide 加载失败：" + ((lastErr && lastErr.message) || "网络不可达"));
    return;
  }
  try {
    setStatus("loading", "初始化 harness…");
    const src = extractEmbeddedPython();
    await py.runPythonAsync(src);
    py.globals.get("set_emitter")((payload) => {
      store.buffer.push(JSON.parse(payload));
    });
    store.api.run = py.globals.get("run_scenario");
    store.api.custom = py.globals.get("run_custom");
    store.api.evalf = py.globals.get("eval_probe");
    store.api.probe = py.globals.get("probe_full");
    store.api.prompt = py.globals.get("dump_prompt");
    store.api.messages = py.globals.get("dump_messages");
    store.api.reset = py.globals.get("reset_lab");
    const ver = py.globals.get("HARNESS_WEB_VERSION");
    populateSourcePreview(src);
    setStatus("ready", `内核就绪 · harness_web ${ver}`);
    $$(".btn-script,.btn-probe,[data-action],#btn-direct,.chips button").forEach((btn) => {
      btn.disabled = false;
    });
    playerUI();
    store.api.reset(false); // 预播种沙箱，透视/探针随时可用
  } catch (e) {
    console.error(e);
    degrade("Python 初始化失败：" + (e.message || e));
  }
}

function degrade(msg) {
  console.warn("[classroom] 降级：", msg);
  setStatus("fail", "内核离线 · 降级模式");
  $$(".degrade-note").forEach((note) => {
    note.style.display = "block";
  });
  const pre = $("#src-pre");
  if (pre && pre.textContent.startsWith("（")) {
    populateSourcePreview(extractEmbeddedPython());
  }
  appendEventNode({
    kind: "jserror",
    text: `内核离线，进入降级模式：${msg}（实验区已显示本机运行命令；正文与口播稿不受影响）`,
  });
}
