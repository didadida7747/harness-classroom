---
title: Harness Classroom 深度架构审计与重构报告
aliases:
  - REFACTOR_REPORT
  - Harness Classroom 架构重构复盘
tags:
  - architecture/refactor
  - frontend/vanilla-js
  - security/sandbox
  - harness-classroom
created: 2026-12-25
updated: 2026-12-25
status: completed
kernel_version: 2026.12.25-1
---

# Harness Classroom 深度架构审计与重构报告

> [!abstract] 一句话总结
> 本次重构**不加任何新功能、不改教学定位与 `§` 编号**，针对早期弱模型拼凑遗留的 **2,095 行大泥球单文件、全局状态泄漏、沙箱越界与 `eval` 逃逸、假异步回放竞态、高频重绘抖动** 五大类问题，执行外科手术级架构清洗。重构后源码清晰拆分为 `course/src/` 高内聚模块 + `tools/embed.py` 确定性单源组装链路，**继续保持零打包工具、`file://` 双击离线可用、CPython 85/85 断言全绿、浏览器全 5 章实机回归 0 报错**。

---

## 一、重构前后架构全景

```mermaid
flowchart LR
  subgraph SRC["单一事实源 (Single Source of Truth)"]
    T["course/src/template.html"]
    CSS["styles/ tokens · layout · components"]
    CH["chapters/ ch0.html .. ch5.html"]
    JS["js/ config · dom · store · kernel · renderer · player · panels · export · main"]
    PY["course/assets/harness_web.py (v2026.12.25-1)"]
  end

  BUILD["tools/embed.py (stdlib 确定性组装 + compile 校验 + --check 防漂移)"]
  OUT["course/index.html (单文件静态产物 · IIFE 零全局泄漏)"]

  T --> BUILD
  CSS --> BUILD
  CH --> BUILD
  JS --> BUILD
  PY --> BUILD
  BUILD --> OUT

  OUT --> FILE["双击 file:// (无 CORS / 断网可降级)"]
  OUT --> HTTP["python -m http.server / GitHub Pages"]
```

### 拆解后的目录结构

```text
course/
├── src/
│   ├── template.html               # 三栏布局骨架、无障碍语义与挂载占位符
│   ├── styles/
│   │   ├── tokens.css              # 设计变量、补齐 .mono 工具类与通用排版类
│   │   ├── layout.css              # 3 栏 Grid 骨架、左侧目录与窄屏抽屉
│   │   └── components.css          # 示意图、实验区、播放器、事件流、透视与曲线
│   ├── chapters/
│   │   └── ch0.html .. ch5.html    # 开场 + 5 大教学章节（保留全部 § 编号与文案）
│   └── js/
│       ├── config.js               # CDN、延时表、步骤映射、角色标签与体检清单
│       ├── dom.js                  # 安全 DOM 工厂 el() + appendMarkedText()（零 .innerHTML）
│       ├── store.js                # 集中状态容器 + 预索引水位序列
│       ├── kernel.js               # Pyodide CDN 加载、单一源码提取器与断网降级
│       ├── renderer.js             # 安全事件流节点、统计栏、水位条、O(W) 曲线与图联动
│       ├── player.js               # 真实 Promise rAF 引擎、cAF 清理、实时变速、批处理拖动
│       ├── panels.js               # 缓存式消息透视、权限门沙盘、API 直调与提示词面板
│       ├── export.js               # MD / JSON trace 导出与安全 Blob 生命周期
│       └── main.js                 # 初始 hash 路由、统一重置、无障碍快捷键与启动入口
├── assets/
│   └── harness_web.py              # Python 引擎权威源码（状态封装 + 全命令沙箱 + AST 守卫）
└── index.html                      # 由 python tools/embed.py 生成的单文件交付物
```

---

## 二、逐项问题诊断 → 架构改造 → 实测证据

### 1. 工程结构与单源维护性

| 重构前 GLM 遗留痛点 | 重构后架构方案 | 验证证据 |
| :--- | :--- | :--- |
| `course/index.html` 膨胀至 **2,095 行 / 132.7 KB**，CSS、6 章 HTML、Python 内核与 535 行 JS 混写一处，手改风险极高 | 拆分为 `course/src/` 下 **19 个高内聚源码文件**（3 CSS + 6 章节 + 9 JS + 1 骨架），并将 `tools/embed.py` 升级为纯标准库确定性组装器；JS 自动包入严格模式 IIFE，零全局符号泄漏到 `window` | `python tools/embed.py` 成功组装 `course/index.html`；`python tools/embed.py --check` 退出码 `0`（逐字节一致）；9 个独立 JS 与内联脚本全部通过 `node --check` |
| `boot()` 与 `degrade()` 复制粘贴了两份带多余转义 `#\__END_HARNESS_WEB_PY__` 的正则剥离逻辑 | 在 `kernel.js` 抽取单一纯函数 `extractEmbeddedPython()`，以明确标记定位替代脆弱正则 | 源码预览区行数与 `harness_web.py` 一致，降级路径共用同一实现 |
| 6 处使用的 `.mono` 类未定义；`#wm-fill` 错误过渡 `color` 而非 `background-color`；`.lab-tools .btn-aux` 重复声明；`.ins-total` 为死样式；33 处散落内联 `style=` | 补齐 `.mono` 与语义化排版工具类；修复 `#wm-fill` 为 `transition: width .4s, background-color .4s`；删除死 CSS 与重复声明 | 视觉与布局回归无偏移，代码行数与重复样式显著收敛 |

---

### 2. 安全边界与沙箱漏洞修复（核心面试亮点）

> [!danger] 本次审计挖出的两处高危逃逸漏洞
> 早期版本在教学文案里宣称「沙箱拦截」与「无 builtins 受限求值」，但代码层存在实质绕过路径，均已在本次重构中彻底封堵并固化进自动化断言。

| 重构前 GLM 遗留痛点 | 重构后架构方案 | 验证证据 |
| :--- | :--- | :--- |
| **`mock_shell` 全命令沙箱绕过**：仅重定向分支调用 `_sandbox_path()`，`ls` / `cat` / `head` / `touch` / `mkdir` / `rm` 全部走原始 `_resolve()`，执行 `cat ../outside.txt` 或 `rm -rf ..` 可直接越界 | 统一抽象 `_resolve_in_root(path, root)`（基于 `os.path.realpath` + `os.path.commonpath`，修复前缀碰撞与 Windows 跨盘符边界），拆解 115 行 `if/elif` 为 `_SHELL_COMMANDS` 命令分发表，**所有文件命令与重定向目标强制过沙箱安检** | `tests/test_scenarios.py` 新增 4 项越界断言（`cat`/`ls`/`touch`/`rm`）全部 `PASS` |
| **`eval_probe` Python 对象图逃逸**：仅传 `{"__builtins__": {}}` 给 `eval()`，可经 `().__class__.__base__.__subclasses__()` 直接逃逸执行任意代码，且无 `9**9**9` 或推导式 DoS 防护 | 新增 `_validate_probe_ast()` **静态 AST 白名单校验器**：编译求值前强制限制长度（≤500）与节点数（≤80），显式禁止 `ast.Attribute`（彻底封死 `__class__`/`__globals__`/`.format` 链）、`ast.Pow`、`ast.Lambda` 与所有推导式，并限制 `repr` 输出上限 | CPython 4 项 AST 断言全部 `PASS`；浏览器 ch3 直调窗实测输入 `().__class__.__base__.__subclasses__()` 返回 `✕ PermissionError: 受限求值禁止语法节点: Attribute` |
| **前端多处原始 `.innerHTML` 拼接**：`ev.tokens` / `ev.turn` / `role-${m.role}` 等字段直接拼入 HTML 字符串，且各面板卡片 DOM 模板重复 | 抽象 `el()` 与 `appendMarkedText()`，全前端 **0 处 `.innerHTML` 写入**（所有文本经 `createTextNode` 挂载，role 经 `VALID_ROLES` 白名单校验）；抽离 `prependProbeCard()` 消除重复 | `tests/test_scenarios.py` 静态扫描全部 `course/src/js/*.js` 零 `.innerHTML` 命中（`PASS`） |

---

### 3. 异步状态机、跨剧本隔离与健壮性

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> BusyPlaying: runWith() / 加锁 + 清理旧状态
  BusyPlaying --> Idle: rAF 自然播完 (completed=true) -> 解锁 + 可选自动开透视
  BusyPlaying --> Idle: 用户暂停 / 拖动 / 重置 (cAF + completed=false) -> 立即解锁不死锁
```

| 重构前 GLM 遗留痛点 | 重构后架构方案 | 验证证据 |
| :--- | :--- | :--- |
| **假异步 `animateFrom()` 竞态**：声明为 `async` 却在注册第一帧 `requestAnimationFrame` 后立刻返回，导致 `await animateFrom(0)` 形同虚设——回放刚开始就解除 `state.busy` 并提前弹出透视面板；且从未调用 `cancelAnimationFrame` | 重写 `animateFrom(start)` 返回真实 `Promise<{ completed }>`，在自然结束或 `stopPlayback()`（显式调用 `cancelAnimationFrame`）时可靠 resolve；`runWith()` 外层套 `try / finally` 保证 `store.busy` 与 `body.busy` 永不卡死 | 浏览器实测 ch1 `full` 与 ch4 `full[data-open-inspector="1"]`：回放期间 `body.busy` 保持锁定、透视保持 `hidden`，**播完最后一帧后才解锁并自动打开透视** |
| **跨剧本与重置状态泄漏**：`reset_lab()` 未清空 `LAST_MESSAGES`；前端 `#btn-reset` 未重置 `player.evs`/曲线/透视面板；`#btn-clear` 清空 DOM 后进度条仍停在 `28/28` | `harness_web.py` 引入不可变 `HarnessConfig` + `RuntimeState`（兼容原模块级全局变量），`reset_lab()` 同步清空 `READ_BEFORE_WRITE` 与 `LAST_MESSAGES`；前端集中入 `store.js`，`resetSandbox()` 与 `clearStreamView()` 严格同步事件流、统计栏、曲线、图高亮与透视状态 | CPython 断言确认 `reset_lab()` 后 `dump_messages()` 为空；浏览器实测点 `#btn-reset` 后 `#inspector` 关闭、`#p-time=0/0`、`#wm-line` 清空 |
| **脆弱边界与静默吞错**：`head -n` 缺参/非数字抛未捕获异常；悬空 `echo hi >` 被忽略；`probe_full` 遇到非法 JSON 崩溃；`emit()` 裸 `except: pass` 吞错；`#btn-inspector` 打开时连调两次 `renderInspector()` | 修复 `head -n` 参数校验、悬空重定向返回 `exit=2`、`probe_full` 兜底结构化错误 JSON、`emit()` 异常输出至 `sys.stderr`；修复 `#btn-inspector` 改为清晰开关且仅渲染一次 | 新增 `head -n` / 悬空重定向 / 畸形 JSON 回归断言全部 `PASS` |

---

### 4. 渲染性能、交互体验与无障碍细节

| 重构前 GLM 遗留痛点 | 重构后架构方案 | 验证证据 |
| :--- | :--- | :--- |
| **`scrubTo(n)` 引发 $O(N)$ 布局抖动**：拖动进度条每触发一次 `input`，循环 `n` 次 `appendChild` + 强制读写 `scrollTop = scrollHeight` + `n` 次统计 DOM 写入 | 改为在内存中汇总 `store.stats`，用单个 `DocumentFragment` 批量构建节点，最后一次性 `replaceChildren(frag)` + 单次 `flushStatsDOM()` + 单次滚动，将 $O(N)$ 重排降至 **$O(1)$ 单次重排** | 浏览器实测 `#pb-start` / `#pb-prev` / `#pb-next` / `#pb-end` 拖动与步进丝滑无卡顿 |
| **水位曲线每帧双次全量扫描**：`renderSpark()` 每次展示事件都对 `player.evs` 执行两次 `.filter()`；播中切换 `#pb-speed` 因 `appear[]` 写死不即时生效 | 加载剧本时预计算精简 `store.player.watermarks` 索引数组（长度仅 4–7），`renderSpark()` 降至 $O(W)$；rAF 帧循环改用 `virtualElapsed += dt * store.speed` 推进虚拟时钟，**播中切倍速下一帧即时生效** | 浏览器实测水位曲线与 `0.5× / 1× / 2×` 播放正常联动 |
| **透视面板未缓存**：每次打开都重新跨 Pyodide 序列化 `dump_messages()`（`state.inspectorData` 写了却从不读） | 用 `store.inspectorCache` 按运行批次缓存解析结果，新剧本或重置时自动失效 | 反复开关透视面板零重复 Python 跨边界调用 |
| **路由、快捷键与无障碍缺陷**：忽略初始 `location.hash`；`Space` 劫持 `<summary>` / `<a>` 及 `Ctrl/Meta/Alt` 组合键；`←/→` 无视 `busy` 锁；`.btn-copy` 连点定时器叠加；缺少 ARIA 属性 | `initNavigation()` 启动时解析 `location.hash`；快捷键收紧目标标签白名单、修饰键与 `!store.busy` 守卫；`.btn-copy` 改用 `WeakMap` 清理旧定时器并提示失败；补齐 `aria-current`、`aria-live`、`role="status"`、`aria-label`、`aria-expanded` | 浏览器直接访问 `#ch3` 立即命中第 3 章并标 `aria-current="page"` |

---

## 三、全量验收证据汇总

> [!tip] 验证分档（诚实标注每项实测环境）
> - **本地确定性自动化（已实测 ✅）**：
>   - `python tests/test_scenarios.py`：**85 / 85 全部通过**（完整保留原 69 项断言 + 新增 16 项安全/状态/单源防回归断言）。
>   - `python tools/embed.py --check`：**逐字节一致**（`harness_web.py` 35,534 字符 + 3 CSS + 6 章节 + 9 JS 组装无漂移）。
>   - `node --check`：9 个独立 JS 模块与 `course/index.html` 最终内联 `<script>` **100% 语法通过**。
> - **本地 HTTP 实机浏览器全量回归（已实测 ✅）**：
>   - 访问 `http://127.0.0.1:8642/course/index.html#ch3`，Pyodide 成功启动至 `内核就绪 · harness_web 2026.12.25-1`。
>   - 覆盖全部 5 个章节、初始 Hash 跳转、步进播放器（`⏮`/`◀`/`▶`/`▶|`/`⏭`）、水位曲线、自由配比台、权限门沙盘、API 直调窗（含 AST 防逃逸拦截）、自动透视面板与一键重置。
>   - **Console 报错：0；未捕获 PageError：0**；验收后已关闭临时 HTTP 服务。
> - **`file://` 双击离线路径（架构前提静态全验 ✅）**：
>   - 已校验 `course/index.html` 零本地 `fetch()`、零本地外链 `<link>`/`<script src>`、完整内嵌 `harness_web.py` 与 `degrade()` 断网降级逻辑（Windows 本地可直接双击打开）。
