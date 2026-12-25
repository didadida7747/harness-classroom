# Harness 交互式课堂

<p align="center">
  <img src="docs/images/social-preview.png" alt="Harness 交互式课堂 Social Preview" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Runtime-Pyodide%200.26.4-3776AB.svg" alt="Pyodide 0.26.4">
  <img src="https://img.shields.io/badge/Dependencies-Zero%20Frontend%20Deps-16a34a.svg" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/Assertions-85%2F85%20Passed-22c55e.svg" alt="85/85 Passed">
  <img src="https://img.shields.io/badge/API%20Key-Not%20Required-f59e0b.svg" alt="No API Key">
</p>

> 「大学生玩 Agent」系列 · 第 1 批成品
> 把《ClaudeCode_Harness 精读》12 篇 + 417 行 `toy_agent_harness.py` 升级成**可操作的课堂**：
> 读者不是看文章，而是在浏览器里亲手触发每个机制——右侧事件流里跑的是真实的 Python harness（Pyodide），不是动画。

### ⚡ 30 秒看懂

- **痛点**：市面上讲 Agent 的文章大多停留在架构图或调 API，很难亲眼看见「主循环怎么停」「权限门和沙箱谁先拦」「上下文微压缩怎么把水位压下去」。
- **解法**：把真实可跑的 Python Agent Harness 直接塞进纯静态网页（`Pyodide 0.26.4 + MEMFS` 虚拟文件系统），**免安装、免 API Key、零前端构建依赖**，5 个章节带你亲手把每个护栏撞一遍。
- **可玩内容**：**步进播放器 + 机制图联动高亮**、**4 旋钮自由配比台**、**权限门沙盘 & 受限 REPL 直调**、**实时上下文水位曲线 + 微压缩透视**、**一键导出 Markdown / JSON trace**；断网时自动降级展示源码与本地命令，绝不白屏。

### 🚀 在线试玩入口

> **▶ 在线体验（GitHub Pages）**：[https://didadida7747.github.io/harness-classroom/](https://didadida7747.github.io/harness-classroom/)（由 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 自动构建部署；深度重构与安全审计实录见 [`docs/REFACTOR_REPORT.md`](docs/REFACTOR_REPORT.md)）
>
> **💻 本地一键运行**：直接双击 [`course/index.html`](course/index.html)，或运行 `python -m http.server 8642` 后访问 `http://127.0.0.1:8642/course/index.html`。

### 📸 核心截图预览

| 01 主循环 · 步进播放器与实时事件流 | 03 权限门 · YOLO 逃生舱与双层沙箱 |
| :---: | :---: |
| ![第 1 章主循环与实时事件流](docs/images/demo-ch1-loop.png) | ![第 3 章权限门与沙盘裁决](docs/images/demo-ch3-gate.png) |

<p align="center">
  <img src="docs/images/demo-ch4-compact.png" alt="第 4 章上下文微压缩与水位曲线" width="88%" /><br/>
  <sub><b>04 上下文工程 · 预算 6000→200 微压缩</b>：水位曲线爬升越过预算虚线，紫色微压缩折叠旧工具结果并严格保留最近 2 条</sub>
</p>

---

## 一、这是什么

- **5 个章节页**（`course/index.html`）：主循环 / 工具系统 / 权限门 / 上下文工程 / 系统提示词。
  每章 = 3 分钟精读摘要（机制还原 → 为什么这样设计 → 你能偷走什么）+ 机制示意图 + 「动手玩」实验区 + 1 道思考题（可点开参考答案）+ 一段 ≤300 字的口播脚本草稿（已校字数，可一键复制，供录视频用）。
- **浏览器里真跑 harness**：`toy_agent_harness.py` 移植为 `harness_web.py`，通过 Pyodide（CDN 引入）在页内执行。文件工具直接跑在 Pyodide 虚拟文件系统（MEMFS）上，`run_bash` 换成纯 Python 模拟 shell，权限门 / 微压缩 / 主循环逻辑与原版逐行一致，保留 § 编号和批注风格，可与原版逐段对照。
- **每章 2-3 个剧本按钮**：如「触发读前写后护栏」「YOLO 对比：mkdir 放行 / rm 仍拦」「调小预算看微压缩」，点击即自动执行对应任务。
- **步进播放器**（借鉴 [LLM Visualization](https://bbycroft.net/llm)）：任何剧本跑完后可暂停 / 逐帧 / 拖动进度条回放，第 1 章示意图随事件流点亮当前阶段；支持空格播放/暂停、←→ 逐帧、0.5×/1×/2× 播放速度（录视频时慢讲快进都行）。
- **水位曲线**：右侧面板的 sparkline 实时画出上下文水位随轮次的变化，虚线是预算线——微压缩让曲线回落一目了然。
- **trace 导出**：一键把本次运行导出为 Markdown（讲稿素材，含每轮模型说/工具调用/裁决）或原始 JSON。
- **自由配比台**（借鉴 [TensorFlow Playground](https://playground.tensorflow.org) 的旋钮文化）：mode / MAX_TURNS / 裁剪阈值 / 压缩预算四个旋钮任意组合，行为分叉自己撞出来。
- **API 直调窗口**（受限 REPL）：直接敲 `permission_gate(...)`、`_sandbox_path(...)` 等表达式看裁决，只暴露只读函数、封 builtins；配置值（裁剪阈值等）随剧本实时更新。
- **模拟 shell 支持重定向**：`echo x > file` / `>>` 追加——演示「bash 逃生舱绕过 write_file 的读前写后协议」，重定向目标同样过沙箱安检。
- **上下文构成条**（借鉴 trace UI 的 span 计量）：消息透视顶部按角色堆叠显示 token 构成比例。
- **右侧实时事件流**：thought / tool_call / 权限拦截 / 微压缩 / 上下文水位，纯 DOM 渲染，无重型图表库。附带「消息历史透视」（每条消息的 token 占用与 [已压缩] 痕迹）和权限门沙盘（不跑主循环，直接给门喂探针）。
- **纯静态 + 降级保证**：双击 `index.html` 或 `python -m http.server` 均可；Pyodide 加载失败（断网 / CDN 被墙）自动降级为「代码展示 + 每章本机运行命令」，正文、思考题、口播稿不受影响，绝不白屏（降级路径已实测，见 §五）。

## 二、怎么打开

```bash
# 方式 A：直接双击 course/index.html（file:// 协议可用，Python 内核已内嵌在 HTML 里）
# 方式 B（推荐，体验一致）：
cd harness-classroom
python -m http.server 8642
# 打开 http://127.0.0.1:8642/course/index.html
```

- 首次打开需联网加载 Pyodide（约 10 MB，jsDelivr CDN，失败自动切 unpkg 备源）。
- 不需要任何 API key：Mock 模式内置「手写策略 LLM」，剧本全部离线可复现。

## 三、章节地图（12 篇精读 → 5 章课堂）

| 章节 | 精读原文 | toy harness 位置 | 剧本按钮 |
|---|---|---|---|
| 01 主循环 | 00 总览 · 01 主循环 | §4 主循环 + §5 结果裁剪 | 完整巡检（5 轮）；MAX_TURNS=2 硬边界 |
| 02 工具系统 | 02 工具系统 · 07b 工具定义批注 | §1 工具系统 | 读前写后护栏（7 轮变体）；裁剪→60 字符（模型自救）；裁剪→20 字符（模型误判） |
| 03 权限门 | 03 权限系统 | §2 权限门 + `_sandbox_path` | 危险命令拦截；YOLO 对比（mkdir 放行 / rm 仍拦）；权限门沙盘（6 探针 × 3 模式） |
| 04 上下文工程 | 04 上下文工程 · 10 逆向库对照 | §5 微压缩 | 预算 6000→200 看微压缩；正常预算对照（自动开透视） |
| 05 系统提示词 | 07 系统提示词全文批注 · 07b | §3 MockLLM + `build_system_prompt` | 实时系统提示词导出；工具描述体检表（对照 07b 七条公式）；跑一遍看纪律生效 |

精读里未入课的 05 子代理 / 06 扩展机制 / 08 工程模式 / 09 博客导读偏横向视野，建议玩完 5 章后按原库顺序阅读。

## 四、harness_web.py 与原版的一致性说明

原文件 `toy_agent_harness.py` **一字未改**；移植版在 `course/assets/harness_web.py`（本地可直接 `python harness_web.py [剧本名]` 运行，事件退化为打印）。逐条对照：

### 完全一致的部分（逐行保留）

| 部分 | 说明 |
|---|---|
| §2 权限门 `permission_gate()` | 逐行一致。deny 红线（rm/del/format）排在 yolo 判断之前——「红线优先于模式」的顺序刻意保留 |
| §5 `_truncate` / `_maybe_compact` / `estimate_tokens` | 逐行一致（裁剪 1200 字符、预算触发线 budget//2、KEEP_RECENT=2） |
| §4 主循环 `Harness.run()` | ①组装→②调用→⑤终止判定→⑥⑦执行→⑧回填的结构与全部批注一致 |
| §1 文件工具 `list_dir / read_file / write_file` | 逻辑逐行一致——`os.*` 在 Pyodide 的 MEMFS 上原生工作，不需要改 |
| §3 MockLLM 原有分支 | 全部保留（探索→读取→撞护栏→补课→写报告的状态机） |
| `TOOLS` / `TOOL_PARAMS` / `build_system_prompt` | 结构一致；工具描述原文未动 |

### 有意改动的部分（全部带【web 改动】/【web 增补】标记）

| # | 改动 | 原因 |
|---|---|---|
| 1 | `LAB_DIR`：相对 `__file__` 的 `playground/` → 固定虚拟路径 `/lab` | 浏览器里没有真实文件系统，MEMFS 是 Pyodide 的虚拟盘；`_sandbox_path` 的 realpath 安检逻辑因此零改动 |
| 2 | `run_bash` 执行器：`subprocess.run` → `mock_shell()`（约 50 行纯 Python） | 浏览器里没有真 shell。只实现 ls / cat / echo / pwd / touch / mkdir / rm / head 八个命令，未实现的返回 exit=127（与真 shell 行为一致）。`rm -rf ./` 会真的删空虚拟沙箱（保留目录本身），权限门在它之前把关 |
| 3 | `print` → `emit()` 事件总线（§0，新增） | 页面右侧事件流需要结构化事件（thought/tool_call/permission/compact/watermark）。EMITTER 为空时退化为近似原版格式的打印，所以本地直跑体验不变 |
| 4 | `reset_lab()` 增加 `READ_BEFORE_WRITE.clear()` | 原版每次运行都是新进程、护栏状态天然为空；浏览器里 harness 长驻，不清会让护栏状态跨剧本泄漏 |
| 5 | MockLLM 增补 2 个分支（其余分支不动） | ① yolo 剧本先提议 `mkdir`（默认模式会弹窗的普通命令，yolo 放行）再提议 `rm -rf`（仍被红线拦）——比「yolo 放行 rm」更真实，因为原版权限门里 deny 优先于 yolo，我们不改门，改剧本；② 裁剪剧本发现 `[harness裁剪]` 标记后翻页重读一次（一次性，防死循环） |
| 6 | 新增剧本接口：`SCENARIOS` / `run_scenario()` / `probe_full()` / `dump_prompt()` / `dump_messages()` / `reset_lab(with_report)` | 原版的 argparse 入口无法表达「预设配置跑剧本」；沙盘探针和透视面板需要只读导出口 |
| 7 | 删除 `OpenAICompatLLM` 与 argparse | 浏览器里不该内置 API key（安全）；Mock 模式已覆盖全部教学点。本地直跑改为 `python harness_web.py [剧本名]` |
| 8 | 文案：`playground 目录` → `沙箱目录` | 目录路径变了，报告内容如实反映 |
| 9 | 每轮末尾新增 `watermark` 水位事件 | 让「上下文是预算」可被看见（右侧水位条） |
| 10 | 新增 `run_custom(mode, max_turns, limit, budget)` 与 `eval_probe(expr)` | 自由配比台 / API 直调窗口需要；原版没有对应物。`eval_probe` 在受限命名空间求值（只暴露 permission_gate / _sandbox_path / build_system_prompt / estimate_tokens 等只读对象，`__builtins__` 置空，工具执行器不在命名空间内），并有测试断言"拿不到执行器、跑不了任意调用" |
| 11 | mock_shell 支持 `>` / `>>` 重定向（目标过 `_sandbox_path` 安检） | 教学「bash 逃生舱绕过工具协议」：重定向写入不经过 write_file 的读前写后校验——这正是权限门必须盯参数、执行层必须盯沙箱的原因。越界目标返回 exit=1 |
| 12 | 种子文件新增 `deploy.log`（非 .md） | 让 ls / cat / head 与裁剪剧本有更丰富的素材；`.md` 统计不受影响（md_count 仍为 2）。原版种子两文件不变 |
| 13 | yolo 剧本第一步从 `mkdir yolo_dir` 改为 `echo yolo-was-here > yolo.txt` | mkdir 只演示"放行+副作用"；重定向写入多演示一层"逃生舱绕过工具协议"，教学信息量更大。权限门逻辑未动（两者在 yolo 下都是"yolo 模式全放行"） |
| 14 | `eval_probe` 命名空间每次调用现建（含 MAX_TURNS / TOOL_RESULT_CHAR_LIMIT / COMPACT_CHAR_BUDGET） | 审查修复：初版缓存命名空间，切剧本后直调窗口读到上一个剧本的旧配置值 |

### 验证方式

- **本地（CPython）**：`python tests/test_scenarios.py` —— 7 个剧本 + 自由配比台 + API 直调（含 AST 逃逸拦截）+ 全命令沙箱越界校验 + 单源构建防漂移 + 3 个导出口共 **85 项断言**，全部通过。覆盖：full 的 5 轮/4 调用/1 拦截、max_turns_2 硬边界、读前写后 7 轮变体、truncate_60/20 的行为分叉、yolo 的重定向放行 + rm 红线、compact_200 的压缩事件与 KEEP_RECENT、沙盘探针裁决、dump 接口、custom 旋钮组合、eval_probe 的 AST 白名单受限求值（封锁 `__class__`/builtins/DoS）、零 `.innerHTML` 静态防线与本地打印降级。
- **浏览器（Pyodide 0.26.4）**：每个剧本按钮 + 新交互（步进播放器 / 配比台 / 直调窗 / 构成条 / 对照卡）实测，证据见 §五。
- **内嵌一致性**：index.html 内嵌的 Python 拷贝与 `course/assets/harness_web.py` 逐字节一致（构建脚本 `python tools/embed.py` 可随时重新同步）；内联 JS 过 `node --check`。
- **回归纪律**：改动后重跑测试并在 [`tests/回归日志.md`](tests/回归日志.md) 追加一行（日期 · 断言数 · 结果 · 内核版本 · 改动要点）——本 README 的验证状态以该日志为准。

## 五、浏览器实测记录（2026-10-30，Chrome · Pyodide 0.26.4 · http.server）

| 章节 | 操作 | 预期事件 | 实测 | 截图（tests/screenshots/） |
|---|---|---|---|---|
| 开场 | 加载页面 | 内核就绪徽标 harness_web 2026.10.30-1 | ✅ | —（ch1 图中可见） |
| 01 主循环 | 完整巡检 | 5 轮 · 4 调用 · 1 拦截 · ✔ 收工 | ✅ 统计条 5/4/1 | `ch1-full.png` |
| 01 主循环 | MAX_TURNS=2 | 第 2 轮后红色「⛔ 硬边界」 | ✅ | `ch1-max-turns-2.png` |
| 02 工具系统 | 读前写后护栏 | 第 4 轮 `[错误] 拒绝写入` → 第 5 轮补读 → 第 6 轮覆盖 → 7 轮收工 | ✅ | `ch2-read-before-write.png` |
| 02 工具系统 | 裁剪→60 | 2 次 ⚠被裁剪 + 模型报出「60 字符」并翻页自救 | ✅ | `ch2-truncate-20.png`（同章） |
| 02 工具系统 | 裁剪→20 | list_dir 也被裁 → 模型误判「目录里没有 .md 文件」并收工（不知道自己错了） | ✅ 2 轮 1 调用 | `ch2-truncate-20.png` |
| 03 权限门 | YOLO 对比 | mkdir ✅「yolo 模式全放行」exit=0；rm 🚫「危险命令被 deny 规则拦截」；报告与总结点破「红线优先于模式」 | ✅ 6 轮 | `ch3-yolo.png` |
| 03 权限门 | 权限门沙盘 | 6 探针 × 3 模式裁决正确；越界读取=门放行 + 沙箱拦截（两层防线） | ✅ 5 张裁决卡 | `ch3-gate-probes.png` |
| 04 上下文工程 | 预算→200 | 2 次紫色「微压缩」事件；水位 100% 红色（265 tok / 200）；透视中 2 处 [已压缩] 且最近 2 条保留 | ✅ | `ch4-compact-200.png` / `ch4-inspector.png` |
| 05 系统提示词 | 实时系统提示词 | 导出人设/环境（/lab · 平台 emscripten）/行为纪律三段 | ✅ | `ch5-prompt.png` |
| 05 系统提示词 | 工具体检表 | 4 个工具描述 + 07b 七条公式 | ✅ | `ch5-tool-sheet.png` |
| 降级 | 双 CDN 指向不可达地址（`tests/` 生成临时副本模拟） | 红色「内核离线 · 降级模式」徽标 + 事件流错误说明 + 按钮置灰 + 每章显示本机运行命令 + 源码可展开；正文/思考题/口播稿完好 | ✅ | `degrade-mode.png` |

### 第二轮增补实测（2026-10-31，借鉴开源项目闪光点后回归）

| 功能 | 操作 | 预期 | 实测 | 截图 |
|---|---|---|---|---|
| 步进播放器 | 跑完 full 后 ⏮ 回开头 / ▶\| 逐步 / ⏭ 跳尾 / ▶ 恢复播放 | 计数 28/28→0→3→28；清空/重放与统计一致 | ✅ | `v2-player-diagram-sync.png` |
| 示意图联动 | 播放中观察第 1 章示意图 | thought→②请求、permission→⑦-1、tool_result→⑧回填、done→⑤终止（橙色描边） | ✅ done 后 stop 节点点亮；后退 2 步高亮移到 decision 节点 | 同上 |
| 自由配比台 | mode=yolo + 裁剪=20 组合 | scenario 行显示 custom 与旋钮值；list_dir 被裁 → 模型第 2 轮误判收工 | ✅ | `v2-custom-knobs.png` |
| API 直调 | chip「越界路径试试」/「secret.md @default」/ 手输 curl 表达式 | PermissionError 被捕获展示；md 放行；curl 未命中 allow 被拒 | ✅ 4 张裁决卡 | `v2-api-direct.png` |
| 上下文构成条 | ch4 跑完开透视 | 按角色堆叠：系统 ~102 tok(34.8%) / 用户 7.5% / 模型 22.2% / 工具 35.5% | ✅ | `v2-composition-bar.png` |
| 同源对照卡 | ch5 查看对照表 | 5 条「逐字相同/相同」核对项（素材 x1xhlol 仓库 + 07 篇） | ✅ 6 行 5 徽标 | `v2-same-source-card.png` |

> 第一、二轮截图对应内核 2026.10.30-1；第三轮起内核为 2026.10.31-1。

### 第三轮：审查修复 + 功能丰富（2026-10-31，内核 2026.10.31-1）

**审查修复**（详见一致性表 #14 及正文）：`eval_probe` 命名空间过期、透视面板空态、`body.busy` 无样式、`api.reseed` 死代码、源码行数文案漂移（改为内核加载时动态写入）、探针卡上限不一致（8→10）。

**实测中发现并修复的真 bug（回放引擎 v3）**：浏览器回归时发现「切走窗口再回来，回放动画冻住」——被遮挡的页面会被 Chrome 施加定时器强化节流（setTimeout 钳到 1s，5 分钟后钳到 1 分钟，连 Web Worker 的计时器也冻结）。v2 的 sleep 链引擎在此环境下永久卡死。v3 改为 **rAF 时钟驱动**（无任何定时器）：前台动画照常，页面被遮挡时动画暂停，切回前台按流逝时间一次性补完到期事件，永不卡死。

**验证状态（诚实分档）**：
- 本地 **69 项断言**全部通过（新增：重定向写入/追加/越界拦截/命令失败不写入/绕过协议演示、重定向提示进事件流预览、直调配置新鲜度、yolo 重定向剧本、deploy.log 种子）；
- 内嵌 Python 与源文件逐字节一致；内联 JS 过 `node --check`；
- 浏览器实测（前台）：透视空态提示 ✅；yolo 重定向剧本 ✅（第 3 轮 `echo yolo-was-here > yolo.txt` 放行、结果自报绕过协议、模型点破「逃生舱的另一面」、第 4 轮 rm 仍被红线拦、报告含 yolo.txt）；键盘快捷键 ✅（←×2 事件正确回退、空格播放/暂停与图标一致）；裁剪统计 ✅（truncate_60 → 计数 3，deploy.log 让 list_dir 也超过 60 字符，行为自洽）；水位曲线 ✅（compact_200 → 2 次压缩事件，4 个采样点爬升并越过预算线）；trace 导出 ✅（download 事件触发；IAB 不向自动化暴露保存路径，文件落在浏览器下载目录）；截图 `v3-yolo-redirect.png` / `v3-player-diagram.png`；
- 回归中途的插曲（已转化为修复）：窗口被遮挡时渲染进程被 Chrome 冻结（`visibilityState: hidden` + `requestAnimationFrame` 停转，实测确认），v2 的 sleep 链回放在此环境下永久卡死——这正是 v3 rAF 时钟引擎要消除的问题。v3 上线后，前台加载 ~40 秒就绪（隐藏页曾被冻住无法完成初始化，切回前台即恢复）。

## 六、目录结构

```
harness-classroom/
├── README.md                      ← 本文件
├── LICENSE                        ← MIT 开源协议
├── .github/workflows/pages.yml    ← GitHub Pages 自动部署工作流
├── course/
│   ├── index.html                 ← 单文件交付产物（由 tools/embed.py 确定性组装，file:// 可用）
│   ├── src/                       ← 模块化源码（template.html + 3 CSS + 6 章节 + 9 JS）
│   └── assets/
│       └── harness_web.py         ← 移植版 harness（源码权威版本；本地可直接运行）
├── docs/
│   ├── images/                    ← 高清展示截图、Social Preview 横幅与社区封面
│   └── REFACTOR_REPORT.md         ← 深度架构审计、安全沙箱加固与性能重构报告
├── tools/
│   └── embed.py                   ← 确定性单源组装与漂移校验：python tools/embed.py --check
└── tests/
    ├── test_scenarios.py          ← 85 项断言（CPython，无需浏览器）
    └── 回归日志.md                 ← 历次改动与断言回归记录
```

## 七、已知限制

1. **Pyodide 需联网加载一次**（约 10 MB）。断网/被墙时自动降级（已实测），但「动手玩」在本页不可用——降级提示里给了等价的本地命令。
2. **mock shell 只有 8 个命令**，未实现命令返回 exit=127。这是刻意的教学边界：权限门/工具协议才是主角。
3. **MockLLM 是手写策略**，只认预设剧本的流程；它不读任务文本。所以没有「自由输入任务」框——诚实呈现比假智能好。想接真模型请用原版 `toy_agent_harness.py --api`。
4. **token 是粗估**（`len(s)//2`），水位条用于看趋势，不做精确计量。
5. **重定向写入是有意保留的"漏洞"**：`echo x > report.md` 会绕过 write_file 的读前写后协议——这正是第 3 章的教学点（权限门盯参数、执行层盯沙箱，逃生舱是两层防线的缝隙，真实 Claude Code 里对应"绕过工具的参数变体"问题）。
6. **回放引擎 v3（rAF 时钟驱动，无定时器）**：Python 同步跑完、前端按帧时钟回放出「直播感」；步进播放器可暂停/逐帧/拖动重放任意一段（空格/←→ 有快捷键）。窗口被遮挡或最小化时动画自动暂停，切回前台按流逝时间补完——v2 的 sleep 链引擎在强节流下会永久卡死，v3 从机制上消除了这个问题。
7. **file:// 直开的取舍**：Python 内核内嵌在 HTML 里所以双击可用；但浏览器对 file:// 下的剪贴板 API 可能限制，复制按钮已做 execCommand 兜底。若要截图/录屏教学，建议 `python -m http.server`。
8. **精读原文与原版 harness 未做任何修改**；本课所有内容是复制后改造。
9. Pyodide 版本锁定 0.26.4（jsDelivr 主源 + unpkg 备源）。升级 Pyodide 时仅需改 `index.html` 里的 `PYODIDE_VERSION` 常量并回归测试。

## 八、借鉴来源（只借交互模式，不引依赖）

| 闪光点 | 来源项目 | 融入方式 |
|---|---|---|
| 步进式讲解：整条链路可见 + 逐帧前进 | [LLM Visualization](https://bbycroft.net/llm)（bbycroft） | 步进播放器（⏮ ◀ ▶ ▶\| ⏭ + 进度条）+ 第 1 章示意图随事件流点亮当前阶段 |
| span 级 token 计量 / waterfall | [trace-wave](https://github.com/weivwang/trace-wave)、Langfuse、MLflow Tracing 一类 agent trace UI | 消息透视顶部的「上下文构成条」按角色堆叠 token 占用 |
| 旋钮文化：超参滑杆 + 即时反馈 | [TensorFlow Playground](https://playground.tensorflow.org)（及 [Deeper Playground](https://deeperplayground.org)） | 自由配比台：mode / MAX_TURNS / 裁剪阈值 / 压缩预算四旋钮（Python 侧 `run_custom`） |
| 受限 REPL 直调 | Pyodide console / JupyterLite 的 playground 文化 | ch3 API 直调窗口：`eval_probe` 受限求值（封 builtins、只读函数白名单） |
| 提示词对照/画廊 | [x1xhlol/system-prompts-and-models-of-ai-tools](https://github.com/x1xhlol/system-prompts-and-models-of-ai-tools)（~144k star） | ch5「同源对照卡」：CC 2.0 泄露原文 vs OpenCode 逐字相同的 5 处措辞（核对结论来自精读 07 篇） |

取舍原则：全部用零库 DOM + Pyodide 标准库实现，不引入任何前端依赖，保持纯静态、可双击、可断网降级。

## 九、系列计划

本仓库是「大学生玩 Agent」系列的第 1 批成品（计划每月一条内容）。每章末尾的口播稿可直接开录：先点剧本按钮让事件流动起来，再照稿念，画面对位提示写在稿子下方。

**要开拍这份内容**：直接照 [`录制脚本.md`](录制脚本.md) 走——按拍摄顺序整理好的分镜单（每段念哪篇口播稿、何时点哪个剧本按钮、指哪里、备用镜头与成片时长预估，12-15 分钟）。录完的进阶指路：`tests/test_scenarios.py`（85 项断言）与原库 `练习题.md`（4 道改造题）。
