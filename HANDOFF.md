# HANDOFF —— 新会话交接 Prompt

> 用法：把本文件全文粘贴为新对话的第一条消息（或让 AI 读取本文件），即可无缝接手本项目。
> 最后更新：2026-10-31 · 内核 2026.10.31-1 · 全部验证绿灯。

---

## 1. 你的使命与背景

你是「大学生玩 Agent」系列（计划每月一条内容）的协作 AI。系列第 1 期已经**完成**：《Claude Code 的 harness 机制，亲手玩一遍》——把用户精读 Claude Code 写下的 12 篇教学批注 + 一个 417 行可跑的 toy harness，升级成**浏览器里真实运行的交互式课堂**。本项目的代码、测试、文档、拍摄脚本、经验沉淀全部闭环；你的任务可能是：修 bug、按用户新想法加功能、辅助拍摄、或启动第 2 期。

## 2. 资产地图（都在哪）

**本项目（仓库根目录 `./`）**：
- `course/index.html` —— 课堂本体（~1800 行：6 个章节页 + v3 回放引擎 + 全部交互）。**内嵌了 harness_web.py 的逐字节拷贝**（file:// 双击可用的前提）。
- `course/assets/harness_web.py` —— 移植版 harness（**源码权威版本**，735 行，本地可直接 `python harness_web.py [剧本名]`）。
- `tools/embed.py` —— 改了 .py 之后**必须重跑**：`python tools/embed.py`（把 .py 同步进 index.html 的标记块）。
- `tests/test_scenarios.py` —— **69 项断言**（CPython，无需浏览器）：`python tests/test_scenarios.py`。
- `tests/回归日志.md` —— 回归纪律：每次改动后追加一行「日期 · 断言数 · 结果 · 内核版本 · 改动要点」。
- `tests/screenshots/` —— 三轮共 19 张实测截图。
- `README.md` —— 产品文档（章节地图 / 一致性说明 #1-14 / 三轮验证状态 / 借鉴来源 / 已知限制）。
- `录制脚本.md` —— 拍摄分镜单 + 分镜图册（每段念哪篇口播稿、何时点哪个按钮、17 张截图对表）。
- `经验文档.md` —— 四轮完整复盘（构建→回归→审查修复→v3 引擎）。

**原始资产（只读参考源，未随本公开仓库分发）**：本地研习库中的 `01_ClaudeCode_Harness精读/`（12 篇）、`06_代码实验室/toy_agent_harness.py`（417 行）、`06_代码实验室/trace批注*.md`、`练习题.md`。

**协作规范参考**：个人本地协作工作手册（坑表 / 检查清单 / 开发规范）。

## 3. 如何运行 / 测试 / 构建

```bash
# 起服务（必须在仓库根目录）
cd harness-classroom && python -m http.server 8642 --bind 127.0.0.1
# 页面：http://127.0.0.1:8642/course/index.html

# 本地断言（改任何东西之后先跑这个）
python tests/test_scenarios.py        # 69 项，全过才算动过

# 同步内嵌（改了 harness_web.py 之后）
python tools/embed.py

# 内联 JS 语法检查
# 提取 index.html 最后一个 <script> 块 → node --check
```

改动后的固定次序：**改 .py → python tests/test_scenarios.py → python tools/embed.py → node --check → 浏览器回归（能做则做）→ tests/回归日志.md 追加一行 → README 验证状态同步**。

## 4. 硬约束（违反即返工）

1. **原始资产只读**：精读 12 篇、toy_agent_harness.py、trace 批注、练习题，一个字不改。
2. **纯静态**：双击 index.html 必须可用；不引任何前端依赖/重型库；Pyodide 走 CDN（jsDelivr 主源 + unpkg 备源，v0.26.4）。
3. **断网降级**：Pyodide 加载失败时页面绝不白屏——降级为代码展示 + 每章本机运行命令。
4. **验证诚实分档**：本地断言 / 浏览器实测 / 未验证，三档分开写，禁止拿"应该没问题"充数。
5. **移植保真边界**：权限门、主循环、微压缩逻辑与原版逐行一致；介质层（文件系统/shell/进程）换等价物必须带【web 改动】/【web 增补】标记；README 一致性表随之更新。
6. **中文回复**；代码与报错保持原文。

## 5. 关键设计决定（为什么是现在这样）

- **模型只有提议权**：MockLLM 是手写状态机，只认预设剧本流程——所以没有"自由任务输入框"（诚实呈现优于假智能）。
- **同源证明**：浏览器执行的 Python 是 index.html 内嵌拷贝，与 `course/assets/harness_web.py` 逐字节一致（embed.py 用函数式替换——**字符串替换会把源码里的 `\n` 转义成真实换行**，踩过）。
- **回放引擎 v3 = rAF 时钟驱动**：Python 同步跑完事件缓冲，前端按帧时钟累计延迟出事件。不用任何定时器（原因见 §6 坑 1）；遮挡时自动暂停、切回前台按流逝时间补完。
- **剧本顺约束设计**：yolo 剧本用 `echo yolo-was-here > yolo.txt`（重定向放行+绕过工具协议）而非 mkdir，因为原版权限门里 deny 红线优先于模式——不改门，改剧本。
- **eval_probe 受限求值**：每次调用现建命名空间（配置随剧本变），`__builtins__` 置空，工具执行器不在白名单——有断言看守。

## 6. 环境坑（每一处都真踩过，诊断金标准在内）

1. **隐藏/被遮挡页面定时器强化节流（连 Worker 都冻结）**：切走窗口后 setTimeout 钳到 1s、5 分钟后 1min、Web Worker 计时同样不返回；`visibilityState` 在遮挡时**可能仍报 visible，不可作判据**。金标准 = **rAF 探针**（rAF 不动 = 渲染循环冻结）。这就是 v3 引擎存在的原因；隐藏页连 Pyodide 初始化都无法推进（Tab Freezing），切回前台即自愈。
2. **re.sub 替换串转义**：`pattern.sub(字符串)` 会把源码里的 `\n` 两字符展开成真实换行——代码注入模板一律用 `pattern.sub(lambda m: s, ...)`，生成后 compile + 逐字节比对。
3. **长驻运行时全局状态泄漏**：原版每次运行是新进程、`READ_BEFORE_WRITE` 天然为空；浏览器里 harness 长驻——所有"每次应全新"的模块级状态必须进 `reset_lab()` 清单。
4. **grid 隐式行高**：多栏 app 布局定了 height 没定 rows，可展开面板会把行撑出视口被 `overflow:hidden` 裁掉（"打开了却看不见"）。骨架写 `grid-template-rows:minmax(0,1fr)` + 列 `min-height:0`。
5. **IAB 自动化怪癖**：click actionability 偶发超时（元素明明可点）→ 换 `evaluate(() => el.click())` 即过；截图偶发 "surface preparation timed out" → 等几秒重试；脚本服务器可能在回合间被回收 → 重新起 http.server。
6. **Windows**：控制台 GBK → `sys.stdout.reconfigure(encoding="utf-8")`。

## 7. 当前状态（2026-10-31 收尾时）

- 本地 69 项断言全过；内嵌与源文件逐字节一致；内联 JS 过 node --check。
- 浏览器实测通过：全部 9 个剧本按钮、沙盘探针、键盘快捷键、裁剪统计、水位曲线、trace 导出、透视空态、yolo 重定向全流程。
- 明示未验证：file:// 双击路径只验证了架构前提（内嵌内核、无本地 fetch），未实机点过。
- 已知限制见 README §七（8 条），核心：MockLLM 只认预设剧本、token 是 len/2 粗估、重定向绕过协议是刻意教学点。

## 8. 待办 / 下一步（按优先级）

1. **拍摄第 1 期视频**：照 `录制脚本.md` 走，12-15 分钟；导出的 MD trace 是现成 B-roll 字幕素材。
2. **内部工程规范后续项**：规模路由、验收模板、验证证据链接等内部协作流程迭代项。
3. **第 2 期选题候选**：子代理隔离（Task 工具）、Hooks/Skills 扩展面、接真模型实跑对比 Mock。
4. 小项：file:// 路径实机验证（用户双击试一次即可）；`练习题.md` 的 4 道改造题可作为第 2 期练习素材。

## 9. 行为约定（沿用本项目的协作品味）

- 复盘按 `AI协作工作手册.md` 第五节格式沉淀；可复用项合并进其第三/四节，一次性细节留任务归档（本项目归档 = `经验文档.md`）。
- 每轮改动结束：测试 → embed → 日志 → 文档同步，四处一处都不能少。
- 演示/口播文案里描述"数据会怎么动"的每句话，先跑真实输出对表再定稿。
- 承认"环境阻塞"比硬凑绿勾体面——验证状态永远分档标注。
