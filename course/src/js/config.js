/* ============================================================
   config.js —— 前端静态常量与教学映射表
   ============================================================ */

const PYODIDE_VERSION = "0.26.4";

const CDNS = Object.freeze([
  {
    js: `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/pyodide.js`,
    idx: `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`,
  },
  {
    js: `https://unpkg.com/pyodide@${PYODIDE_VERSION}/pyodide.js`,
    idx: `https://unpkg.com/pyodide@${PYODIDE_VERSION}/`,
  },
]);

const PYODIDE_TIMEOUT_MS = 120000;

const EVENT_DELAYS = Object.freeze({
  scenario: 650,
  turn: 140,
  thought: 950,
  tool_call: 520,
  permission: 480,
  tool_result: 620,
  compact: 760,
  watermark: 80,
  done: 600,
  boundary: 600,
  jserror: 60,
});

const STEP_MAP = Object.freeze({
  thought: "model",
  tool_call: "exec",
  permission: "gate",
  tool_result: "fill",
  compact: "fuse",
  watermark: "fuse",
  boundary: "fuse",
  done: "stop",
  scenario: "assemble",
  turn: "decide",
});

const ROLE_LABELS = Object.freeze({
  system: "系统提示词",
  user: "用户任务",
  assistant: "模型的话",
  tool: "工具结果",
});

const VALID_ROLES = new Set(["system", "user", "assistant", "tool"]);

const TOOL_CHECKLIST = Object.freeze([
  "① 一条职责一句话 + 立刻写「不做什么」",
  "② NEVER 清单来自事故（说不出事故就删）",
  "③ 失败信息自带出路（报错文案里写「怎么办」）",
  "④ 正反例夹逼：When to Use + When NOT to Use",
  "⑤ 规则写在被需要的地方（跨工具约定各写一份）",
  "⑥ 好/坏示例标签内嵌",
  "⑦ 持久性副作用单独立 NEVER",
]);

const MARK_TOKEN_RE = /(\[已压缩\]|\[权限拒绝\]|\[harness裁剪\]|\[错误\])/g;

const MARK_CLASSES = Object.freeze({
  "[已压缩]": "mark-compact",
  "[权限拒绝]": "mark-deny",
  "[harness裁剪]": "mark-trunc",
  "[错误]": "mark-err",
});

const MAX_PROBE_CARDS = 10;
