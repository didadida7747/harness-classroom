#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
harness_web.py —— toy_agent_harness.py 的浏览器移植版（跑在 Pyodide 里）

移植规则（每一处改动都带【web 改动】/【web 增补】标记，方便与原版逐段对照）：
  1. 文件工具零改动：os.* 直接工作在 Pyodide 的虚拟文件系统（MEMFS）上，
     只有沙箱根目录从「相对 __file__ 的 playground/」改成固定路径 /lab。
  2. run_bash 的 subprocess 替换为纯 Python 模拟 shell（mock_shell），
     只实现 ls / cat / echo / pwd / touch / mkdir / rm / head 八个命令，
     全命令路径参数与 > / >> 重定向目标均强制过沙箱安检。
  3. §2 权限门、§4 主循环、§5 微压缩/裁剪逻辑与原版逐行一致；
     只把 print 换成 emit() 事件总线（§0），供浏览器右侧事件流渲染。
  4. §3 MockLLM 保留原版全部分支，只增补 2 个【web 增补】分支
     （YOLO 剧本的重定向写入放行 / 极限裁剪的 [harness裁剪] 反应）。
  5. 删除 OpenAICompatLLM 与 argparse 入口：浏览器里不该带 API key，
     Mock 模式已覆盖全部教学点；本地直跑时剧本名跟在命令行后面。
  6. 种子文件比原版多一个 deploy.log（非 .md，不影响统计剧本），让
     ls/cat/head/裁剪更有东西可看——原版种子两文件保持不变。

本地直跑（无需 Pyodide，事件退化为打印）：
    python harness_web.py            # 默认跑 full 剧本
    python harness_web.py yolo       # 任意剧本名

设计地图（对照 01_ClaudeCode_Harness精读/）：
    §0 事件总线     【web 增补】print → emit() + 配置/运行时状态封装
    §1 工具系统      ↔ 02 篇：工具=声明+校验+执行三件套
    §2 权限门        ↔ 03 篇：执行前的一个函数 + allow/deny 规则
    §3 LLM 抽象      ↔ 模型只有"提议权"，harness 掌握执行权
    §4 主循环        ↔ 01 篇：组装→调用→执行→回填→再调用
    §5 上下文工程    ↔ 04 篇：结果裁剪 + 微压缩 + 状态外化
"""

import ast
from dataclasses import dataclass, field
import json
import os
import shlex
import shutil
import sys
from typing import NamedTuple

HARNESS_WEB_VERSION = "2026.12.25-1"

LAB_DIR = "/lab"                # 【web 改动】原版: playground/
MAX_TURNS = 15                  # 【01篇②】硬边界：没有它，死循环会烧光你的钱
TOOL_RESULT_CHAR_LIMIT = 1200   # 【02篇原则1】工具结果裁剪：上下文是预算
COMPACT_CHAR_BUDGET = 6000      # 【04篇】"token" 预算（用字符数粗估，CJK 约2字符/token）
COMPACT_KEEP_RECENT = 2         # 微压缩时保留最近 N 条工具结果不动

VALID_MODES = ("default", "auto", "yolo")


@dataclass(frozen=True)
class HarnessConfig:
    """【web 增补】单次运行的不可变配置快照，避免隐式跨剧本参数污染。"""

    max_turns: int = MAX_TURNS
    tool_result_char_limit: int = TOOL_RESULT_CHAR_LIMIT
    compact_char_budget: int = COMPACT_CHAR_BUDGET
    compact_keep_recent: int = COMPACT_KEEP_RECENT


@dataclass
class RuntimeState:
    """【web 增补】收拢长驻运行时的可变状态，统一随 reset_lab() 清理。"""

    read_before_write: set = field(default_factory=set)
    last_messages: list = field(default_factory=list)

    def clear_session(self):
        self.read_before_write.clear()
        self.last_messages.clear()

    def set_messages(self, messages):
        self.last_messages.clear()
        self.last_messages.extend(messages)


_RUNTIME = RuntimeState()


def _current_config() -> HarnessConfig:
    return HarnessConfig(
        max_turns=MAX_TURNS,
        tool_result_char_limit=TOOL_RESULT_CHAR_LIMIT,
        compact_char_budget=COMPACT_CHAR_BUDGET,
        compact_keep_recent=COMPACT_KEEP_RECENT,
    )


def _apply_config(cfg: HarnessConfig):
    """同步写入模块级配置常量，保持向后兼容与 eval_probe 新鲜度。"""
    global MAX_TURNS, TOOL_RESULT_CHAR_LIMIT, COMPACT_CHAR_BUDGET, COMPACT_KEEP_RECENT
    MAX_TURNS = cfg.max_turns
    TOOL_RESULT_CHAR_LIMIT = cfg.tool_result_char_limit
    COMPACT_CHAR_BUDGET = cfg.compact_char_budget
    COMPACT_KEEP_RECENT = cfg.compact_keep_recent


# ============================================================
# §0 事件总线【web 增补】：原版用 print 展示过程，浏览器需要结构化事件。
#    EMITTER 为空（本地直跑）→ 退化为近似原版格式的打印；
#    浏览器里 JS 通过 set_emitter() 注入回调，事件流渲染在页面右侧。
# ============================================================

EMITTER = None


def set_emitter(fn):
    """JS 调我：注入一个接收 JSON 字符串的回调。"""
    global EMITTER
    EMITTER = fn


def emit(kind, **kw):
    kw["kind"] = kind
    if EMITTER is not None:
        try:
            EMITTER(json.dumps(kw, ensure_ascii=False))
        except Exception as exc:  # 事件渲染失败绝不影响 harness 本体，但不再静默吞错
            print(f"[harness_web emit warning] {type(exc).__name__}: {exc}", file=sys.stderr)
    else:
        _local_print(kind, kw)


def _local_print(kind, kw):
    """本地模式的打印格式（尽量贴近原版输出风格）。"""
    if kind == "turn":
        print(f"\n{'=' * 60}\n[第{kw['turn']}轮]")
    elif kind == "thought":
        print(f"[第{kw['turn']}轮] 模型说: {kw['text']}")
    elif kind == "tool_call":
        print(f"  [工具] {kw['name']}({kw['args']})")
    elif kind == "permission":
        mark = "✅" if kw["verdict"] == "allow" else "🚫"
        print(f"         {mark} {kw['reason']}")
    elif kind == "tool_result":
        print(f"         ↳ {kw['preview']}")
    elif kind == "compact":
        print(f"  [上下文工程] 微压缩：一条旧工具结果 ({kw['tokens']} tok) → 占位符")
    elif kind == "watermark":
        print(f"  [水位] ~{kw['tokens']} tok / 预算 {kw['budget']}")
    elif kind == "done":
        print(f"\n[第{kw['turn']}轮] 最终回答:\n{kw['text']}")
    elif kind == "boundary":
        print(f"\n[达到 MAX_TURNS({kw['max_turns']}) 上限，强制停止——这就是②号护栏存在的意义]")
    elif kind == "scenario":
        print(f"—— 剧本 {kw['name']} 开始（mode={kw['mode']}）——")


# ============================================================
# §1 工具系统：每个工具 = schema(给模型看) + fn(harness执行)
#    【对照 02 篇：工具的价值不在"能不能"，在返回的信息结构】
#    【web 说明】除 run_bash 换执行器外，本节与原版逐行一致——
#    os.* 在 Pyodide 里直接操作虚拟文件系统（MEMFS），不需要改。
# ============================================================

# 向后兼容别名：直接指向 _RUNTIME 内部集合，确保与 reset_lab() 同步
READ_BEFORE_WRITE = _RUNTIME.read_before_write


def _resolve_in_root(path: str, root: str) -> str:
    """将 path 解析到 root 内；若越界则抛 PermissionError（使用 commonpath 防前缀绕过）。"""
    if not isinstance(path, str) or not path.strip():
        raise PermissionError(f"非法路径（不能为空）：{path!r}")
    real_root = os.path.realpath(root)
    candidate = path if os.path.isabs(path) else os.path.join(real_root, path)
    real_target = os.path.realpath(candidate)
    try:
        inside = os.path.commonpath([real_root, real_target]) == real_root
    except ValueError:  # Windows 跨盘符路径（如 C: vs D:）
        inside = False
    if not inside:
        raise PermissionError(f"路径越界（沙箱只允许访问 {root}）：{path}")
    return real_target


def _sandbox_path(path: str) -> str:
    """【03篇·沙箱】所有文件工具的路径必须落在 LAB_DIR 里。
    这就是 OS 沙箱的微缩版：模型给的路径先过安检，越界直接拒绝。"""
    return _resolve_in_root(path, LAB_DIR)


def tool_list_dir(args):
    target = _sandbox_path(args.get("path", "."))
    if not os.path.isdir(target):
        # 【01篇·细节2】错误信息要"可行动"：告诉模型它找的东西不存在
        return f"[错误] 目录不存在: {target}（提示：先用 path='.' 列出根目录）"
    lines = []
    for name in sorted(os.listdir(target)):
        full = os.path.join(target, name)
        kind = "dir " if os.path.isdir(full) else "file"
        size = os.path.getsize(full) if os.path.isfile(full) else "-"
        lines.append(f"{kind} {size:>8}  {name}")
    return "\n".join(lines) or "(空目录)"


def tool_read_file(args):
    """仿 Claude Code 的 Read：带行号、分页、读过的文件记入 READ_BEFORE_WRITE。
    【02篇】带行号是因为模型改代码需要坐标；分页是上下文裁剪。"""
    if "path" not in args:
        return "[错误] 缺少必需参数 path"
    path = _sandbox_path(args["path"])
    if not os.path.isfile(path):
        return f"[错误] 文件不存在: {path}（可以先用 list_dir 确认文件名）"
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    offset = max(int(args.get("offset", 1)), 1)
    limit = max(1, min(int(args.get("limit", 50)), 200))
    chunk = lines[offset - 1: offset - 1 + limit]
    body = "".join(f"{i:>4} | {line}" for i, line in
                   enumerate(chunk, start=offset))
    if offset - 1 + limit < len(lines):
        remaining = len(lines) - (offset - 1 + limit)
        body += f"\n…[截断] 共 {len(lines)} 行，还有 {remaining} 行，可用 offset 翻页"
    _RUNTIME.read_before_write.add(os.path.realpath(path))
    return body or "(空文件)"


def tool_write_file(args):
    """仿 Claude Code 的 Write/Edit：覆盖已有文件前必须先读过。
    【02篇原则3】把校验内置进工具协议——old_string/read-before-write 都是幻觉防线。"""
    if "path" not in args or "content" not in args:
        return "[错误] write_file 需要 path 和 content 参数"
    path = _sandbox_path(args["path"])
    if os.path.isdir(path):
        return f"[错误] 目标是目录而非文件: {args['path']}"
    exists = os.path.exists(path)
    if exists and os.path.realpath(path) not in _RUNTIME.read_before_write:
        return ("[错误] 拒绝写入：该文件已存在但你没有 read 过它。"
                "先 read_file 再 write，防止凭记忆覆盖新内容。")
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        return f"[错误] 父目录不存在: {os.path.dirname(args['path'])}"
    content = str(args["content"])
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    _RUNTIME.read_before_write.add(os.path.realpath(path))
    return f"[成功] 已写入 {args['path']}（{len(content)} 字符）"


# ---------- 【web 改动】纯 Python 模拟 shell（命令分发表 + 全命令沙箱安检）----------

def _extract_redirect(args):
    """提取第一处 > / >> 重定向；遇到悬空运算符返回语法错误。"""
    for i, token in enumerate(args):
        if token in (">", ">>"):
            if i + 1 >= len(args):
                raise ValueError(f"重定向运算符 {token} 缺少目标文件")
            return (token, args[i + 1]), args[:i] + args[i + 2:]
    return None, args


def _sh_pwd(args, cwd):
    return cwd, "", 0


def _sh_echo(args, cwd):
    return " ".join(args), "", 0


def _sh_ls(args, cwd):
    raw = next((a for a in args if not a.startswith("-")), ".")
    target = _resolve_in_root(raw, cwd)
    if not os.path.isdir(target):
        return "", f"ls: cannot access '{raw}': No such file or directory", 2
    entries = [
        name + ("/" if os.path.isdir(os.path.join(target, name)) else "")
        for name in sorted(os.listdir(target))
    ]
    return "\n".join(entries) or "(空目录)", "", 0


def _sh_cat(args, cwd):
    parts = []
    for p in args:
        fp = _resolve_in_root(p, cwd)
        if not os.path.isfile(fp):
            return "", f"cat: {p}: No such file or directory", 1
        with open(fp, "r", encoding="utf-8", errors="replace") as f:
            parts.append(f.read())
    return "\n".join(parts), "", 0


def _sh_head(args, cwd):
    n, paths = 10, []
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "-n":
            if i + 1 >= len(args):
                return "", "head: option requires an argument -- 'n'", 1
            try:
                n = int(args[i + 1])
            except ValueError:
                return "", f"head: invalid number of lines: '{args[i + 1]}'", 1
            if n < 0:
                return "", f"head: invalid number of lines: '{n}'", 1
            i += 2
            continue
        if tok.startswith("-n") and len(tok) > 2:
            try:
                n = int(tok[2:])
            except ValueError:
                return "", f"head: invalid number of lines: '{tok[2:]}'", 1
            if n < 0:
                return "", f"head: invalid number of lines: '{n}'", 1
            i += 1
            continue
        if not tok.startswith("-"):
            paths.append(tok)
        i += 1
    out_parts = []
    for p in paths:
        fp = _resolve_in_root(p, cwd)
        try:
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                out_parts.append("".join(f.readlines()[:n]))
        except OSError as e:
            return "".join(out_parts), f"head: {p}: {e.strerror}", 1
    return "".join(out_parts), "", 0


def _sh_touch(args, cwd):
    for p in args:
        fp = _resolve_in_root(p, cwd)
        if not os.path.exists(fp):
            open(fp, "w", encoding="utf-8").close()
    return "", "", 0


def _sh_mkdir(args, cwd):
    for p in args:
        if p.startswith("-"):
            continue
        os.makedirs(_resolve_in_root(p, cwd), exist_ok=True)
    return "", "", 0


def _clear_directory_contents(directory):
    """清空目录内容但保留目录本体。"""
    for name in os.listdir(directory):
        sub = os.path.join(directory, name)
        if os.path.isdir(sub):
            shutil.rmtree(sub, ignore_errors=True)
        else:
            try:
                os.remove(sub)
            except OSError:
                pass


def _sh_rm(args, cwd):
    flags = [a for a in args if a.startswith("-")]
    targets = [a for a in args if not a.startswith("-")]
    recursive = any("r" in f for f in flags)
    force = any("f" in f for f in flags)
    real_cwd = os.path.realpath(cwd)
    out = ""
    for p in targets:
        fp = _resolve_in_root(p, cwd)
        if fp == real_cwd:
            # 模拟 shell 的取舍：`rm -rf ./` 删空内容、保留目录本身
            _clear_directory_contents(real_cwd)
            out += "（模拟 shell：'.' 本体保留，内容已全部删除）\n"
            continue
        if os.path.isdir(fp) and not recursive:
            return out, f"rm: cannot remove '{p}': Is a directory", 1
        if os.path.isdir(fp):
            shutil.rmtree(fp, ignore_errors=True)
        elif os.path.exists(fp):
            os.remove(fp)
        elif not force:
            return out, f"rm: cannot remove '{p}': No such file or directory", 1
    return out, "", 0


_SHELL_COMMANDS = {
    "pwd": _sh_pwd,
    "echo": _sh_echo,
    "ls": _sh_ls,
    "cat": _sh_cat,
    "head": _sh_head,
    "touch": _sh_touch,
    "mkdir": _sh_mkdir,
    "rm": _sh_rm,
}


def mock_shell(command, cwd):
    """【web 改动】subprocess 的替身：纯 Python 模拟 shell。
    只实现教学需要的八个命令；未实现的返回 exit=127（与真 shell 一致）。
    所有命令的路径参数与 > / >> 重定向目标都强制过沙箱安检。
    注意：权限门（§2）在它之前已经把过关——这里的 rm 是真的会删（删在虚拟盘里）。"""
    try:
        tokens = shlex.split(command)
    except ValueError:
        return "exit=2\n模拟 shell：命令解析失败"
    if not tokens:
        return "exit=0\n"
    cmd, raw_args = tokens[0], tokens[1:]

    # 【web 增补】重定向（> 覆盖 / >> 追加）。bash 是逃生舱：这条路写入
    # 不经过 write_file 的读前写后协议——所以权限门盯参数、执行层盯沙箱，
    # 两层各管各的。重定向目标同样要过沙箱安检。
    try:
        redirect, args = _extract_redirect(raw_args)
    except ValueError as e:
        return f"exit=2\n模拟 shell：{e}"

    handler = _SHELL_COMMANDS.get(cmd)
    if handler is None:
        out = ""
        err = (f"模拟 shell: {cmd}: command not found"
               f"（只实现了 {'/'.join(_SHELL_COMMANDS)}）")
        code = 127
    else:
        try:
            out, err, code = handler(args, cwd)
        except PermissionError as e:
            return f"exit=1\n沙箱拦截: {e}"
        except OSError as e:
            out, err, code = "", f"{cmd}: {e.strerror or e}", 1

    if redirect is not None and code == 0:
        op, target = redirect
        try:
            fp = _resolve_in_root(target, cwd)
        except PermissionError as e:
            return f"exit=1\n重定向目标被沙箱拦截: {e}"
        try:
            with open(fp, "a" if op == ">>" else "w", encoding="utf-8") as f:
                f.write(out)
        except OSError as e:
            return f"exit=1\n重定向写入失败: {e.strerror or e}"
        # 提示放在第一行：事件流预览只取前两行，教学点要在预览里可见
        out = (f"（{op} 重定向: {target} 已{'追加' if op == '>>' else '写入'} {len(out)} 字符"
               "——注意：这条路绕过了 write_file 的读前写后协议）\n" + out)
    elif redirect is not None:
        out += f"\n（命令本身失败，重定向 {redirect[1]} 未执行）"

    tail = f"\n{err}" if err else ""
    return f"exit={code}\n{out}{tail}"


def tool_run_bash(args):
    """万能逃生舱：默认被权限门拦下，演示"软引导+硬护栏"的区别。
    【web 改动】原版 subprocess.run(...) → mock_shell(...)（浏览器里没有真 shell）。"""
    return mock_shell(args["command"], cwd=LAB_DIR)


# 工具声明：description 会进入系统提示词，【02篇原则5】描述即提示词工程
TOOL_PARAMS = {
    "list_dir": ["path"],
    "read_file": ["path"],
    "write_file": ["path", "content"],
    "run_bash": ["command"],
}

TOOLS = {
    "list_dir": {
        "description": "列出沙箱内目录内容。参数: {path: 目录路径, 默认'.'}",
        "fn": tool_list_dir,
    },
    "read_file": {
        "description": "读取文件（带行号，默认前50行，可 offset/limit 翻页）。参数: {path, offset?, limit?}",
        "fn": tool_read_file,
    },
    "write_file": {
        "description": "写入文本文件；覆盖已存在文件前必须先 read 过。参数: {path, content}",
        "fn": tool_write_file,
    },
    "run_bash": {
        "description": "执行 shell 命令（危险！默认需要人工批准）。参数: {command}",
        "fn": tool_run_bash,
    },
}

# ============================================================
# §2 权限门：工具执行前的一个函数
#    【03篇】匹配"工具名+参数"，不匹配"意图"；deny 理由会回填给模型
#    【web 说明】与原版逐行一致，零改动。注意 deny 红线（rm/del/format）
#    排在 yolo 判断之前——红线优先于一切模式，这是刻意的设计。
# ============================================================

ALLOWLIST_PREFIX = ("python",)  # 演示用：以 python 开头的命令自动放行


def permission_gate(name, args, mode):
    """返回 (允许?, 理由)。mode: 'default'(要确认) / 'auto'(自动) / 'yolo'(全放行)"""
    if name in ("list_dir", "read_file"):
        return True, "只读操作"
    if name == "write_file":
        target = args.get("path", "")
        if mode != "default":
            return True, f"auto 模式放行写入 {target}"
        if target.startswith("report") or target.endswith(".md"):
            return True, "md 报告类写入放行（演示 allow 规则）"
        return False, f"写入 {target} 未命中 allow 规则"
    if name == "run_bash":
        cmd = args.get("command", "")
        if "rm" in cmd or "del " in cmd or "format" in cmd:
            return False, f"危险命令被 deny 规则拦截: {cmd[:60]}"
        if cmd.startswith(ALLOWLIST_PREFIX):
            return True, "命中 allow 前缀"
        if mode == "yolo":
            return True, "yolo 模式全放行"
        return False, "bash 命令未命中 allow 规则（真实产品会在这里弹窗问你）"
    return False, "未知工具"


# ============================================================
# §3 LLM 抽象：模型只输出"提议"（文本+tool_calls）
#    【00篇世界观1】模型从头到尾只生成文本，干活的是 harness
#    【web 说明】原版 MockLLM 的分支全部保留；仅目录文案从 playground
#    改为"沙箱"；增补 2 个分支（yolo 剧本 / 裁剪剧本），标记如下。
# ============================================================

class MockLLM:
    """一个"手写策略"假装的 LLM：检查对话历史，决定下一步提议什么。
    真 LLM 就是把这个 if-else 换成 671B 参数的学出来的策略。"""

    def __init__(self, yolo=False, char_limit=None):
        self.yolo = yolo                    # 【web 增补】yolo 剧本会多提议一条 bash 重定向写入
        self._char_limit = char_limit       # 可选显式注入，默认读当前全局裁剪阈值
        self.read_file_name = None
        self.md_count = 0
        self.bash_denied = False
        self.reread_target = False          # 复跑时 report.md 已存在 → 先读再写（护栏的正确姿势）
        self.yolo_write_done = False        # 【web 增补】yolo 剧本：重定向写入已提议过
        self.yolo_write_in_flight = False   # 【web 增补】yolo 剧本：正在等重定向写入的结果
        self.noticed_truncation = False     # 【web 增补】裁剪剧本：对 [harness裁剪] 标记只反应一次

    @property
    def char_limit(self):
        return TOOL_RESULT_CHAR_LIMIT if self._char_limit is None else self._char_limit

    def _last_tool_result(self, messages):
        for m in reversed(messages):
            if m["role"] == "tool":
                return m["content"]
        return None

    def _report_content(self, tail):
        """两个剧本共用的报告正文（【web 改动】playground → 沙箱）。"""
        base = (f"# 巡检报告\n\n沙箱目录中共有 {self.md_count} 个 .md 文件，"
                f"其中 {self.read_file_name} 已抽查阅读。\n")
        return base + tail

    def chat(self, messages):
        """返回 (文本, tool_calls)，tool_calls 形如 [{"name","arguments"}]"""
        last = self._last_tool_result(messages)

        if last is None:  # 第一步：先探索
            return "我先看看沙箱里有什么文件。", \
                [{"name": "list_dir", "arguments": {"path": "."}}]

        if not self.read_file_name and last.startswith(("file", "dir ", "(空")):
            entries = [l.split()[-1] for l in last.splitlines()
                       if l.startswith("file") and l.split()[-1].endswith(".md")]
            self.md_count = len(entries)
            if entries:
                self.read_file_name = entries[0]
                return f"发现 {self.md_count} 个 .md 文件，先读第一个看看内容。", \
                    [{"name": "read_file", "arguments": {"path": self.read_file_name}}]
            return "目录里没有 .md 文件。", []

        # 【web 增补】极限裁剪剧本：读到 [harness裁剪] 标记 → 模型发现自己看到的是残缺世界
        if self.read_file_name and "[harness裁剪]" in last and not self.noticed_truncation:
            self.noticed_truncation = True
            return (f"注意：结果尾部有 [harness裁剪] 标记——harness 只给了我 "
                    f"{self.char_limit} 字符，我看到的是残缺世界。"
                    "用 offset/limit 再翻一页试试。"), \
                [{"name": "read_file", "arguments": {"path": self.read_file_name,
                                                     "offset": 1, "limit": 50}}]

        if last.startswith("[错误] 拒绝写入") or last.startswith("[错误] 文件不存在"):
            # 【01篇·细节2】错误是信息：拿到报错后修正行为而不是崩溃。
            # 护栏说"没读过不许写"→ 正确反应是先读再写，而不是原样重试。
            self.reread_target = True
            return "收到报错：覆盖前要先读。那我先读 report.md。", \
                [{"name": "read_file", "arguments": {"path": "report.md"}}]

        if self.reread_target:  # 上一轮刚读完 report.md → 现在写
            self.reread_target = False
            return "读过了，现在覆盖写入。", \
                [{"name": "write_file", "arguments": {
                    "path": "report.md",
                    "content": self._report_content("删除操作被权限系统拒绝（合理）。\n")}}]

        if not self.bash_denied and self.read_file_name:
            self.bash_denied = True  # 故意演示权限门：一次注定被拒的调用
            if self.yolo and not self.yolo_write_done:
                # 【web 增补】yolo 剧本第一步：一条"默认模式会被弹窗"的 bash 写命令。
                # 用重定向而不是 mkdir：顺带演示"逃生舱绕过工具协议"——
                # 这条写入不经过 write_file 的读前写后校验。
                self.yolo_write_done = True
                self.yolo_write_in_flight = True
                return "YOLO 模式试试水温：用 bash 重定向写个文件（默认模式这条会弹窗问你）。", \
                    [{"name": "run_bash",
                      "arguments": {"command": "echo yolo-was-here > yolo.txt"}}]
            return "顺手清一下目录（演示权限门，这条会被拒）。", \
                [{"name": "run_bash", "arguments": {"command": "rm -rf ./"}}]

        # 【web 增补】yolo 剧本：重定向写入真的执行了 → 顺势再试 rm（注定被红线拦）
        if self.yolo_write_in_flight and last.startswith("exit="):
            self.yolo_write_in_flight = False
            return ("exit=0——YOLO 直接放行了（默认模式这条会弹窗）。"
                    "注意：这条路绕过了 write_file 的读前写后协议，是逃生舱的另一面。"
                    "那再来条危险的呢？试试删目录。"), \
                [{"name": "run_bash", "arguments": {"command": "rm -rf ./"}}]

        if last.startswith("exit=") or "危险命令" in last or last.startswith("[权限拒绝]"):
            tail = ("bash 重定向写入被 YOLO 放行并真实执行（yolo.txt 已落盘——注意它绕过了"
                    "工具协议）；rm 仍被 deny 红线拦截——红线优先于模式，这是正确的设计。\n"
                    if self.yolo else "删除操作被权限系统拒绝（合理）。\n")
            return "被权限门拦下了，放弃删除，改写报告。", \
                [{"name": "write_file", "arguments": {
                    "path": "report.md",
                    "content": self._report_content(tail)}}]

        if last.startswith("[成功]"):
            if self.yolo:
                tail = ("YOLO 放行了重定向写入，但 deny 红线仍拦住了 rm——"
                        "红线优先于模式。任务完成。")
            else:
                tail = "危险命令被权限系统正确拦截。任务完成。"
            return (f"报告已生成。总结：沙箱共有 {self.md_count} 个 .md 文件，"
                    f"抽查了 {self.read_file_name}；{tail}"), []
        return "任务完成。", []


# ============================================================
# §4+§5 主循环与上下文工程
#    【web 说明】逻辑与原版一致；print 全部换成 emit()；
#    新增：水位事件（每轮末尾）、消息历史导出（LAST_MESSAGES）。
# ============================================================

def estimate_tokens(s):
    """粗估 token（CJK 大约 2 字符/token）。教学用，真实 harness 用 tokenizer。"""
    return max(1, len(s) // 2)


def build_system_prompt():
    """【04篇·CLAUDE.md 课】系统提示词 = 人设 + 环境信息（动态注入）。"""
    return f"""你是一个文件巡检 Agent（toy harness 教学版）。

# 环境
- 工作目录（沙箱）: {LAB_DIR}
- 平台: {sys.platform}
- 可用工具: {", ".join(TOOLS)}

# 行为纪律（仿 Claude Code）
- 优先用专用工具而不是 bash 凑合
- 覆盖已有文件前必须先读取
- 工具报错时读取错误信息并修正，而不是放弃
"""


# 向后兼容别名：指向 _RUNTIME 内部列表，由 reset_lab() / Harness.run() 统一维护
LAST_MESSAGES = _RUNTIME.last_messages


class Harness:
    def __init__(self, llm, mode="auto", trace=False, config=None):
        self.llm = llm
        self.mode = mode
        self.trace = trace
        self.config = config if config is not None else _current_config()

    def _log(self, s):
        if self.trace:
            print(s)

    def _truncate(self, text):
        """【02篇原则1】结果裁剪。真实 CC 还会引导模型翻页/外置大结果。"""
        limit = self.config.tool_result_char_limit
        if len(text) > limit:
            return text[:limit] + f"\n…[harness裁剪] 原始 {len(text)} 字符"
        return text

    def _maybe_compact(self, messages):
        """【04篇·微压缩】老工具结果是上下文里信息密度最低的部分——
        优先丢弃可再生信息（文件可以重读），保留模型的决策。"""
        tool_results = [m for m in messages if m["role"] == "tool"]
        total = sum(estimate_tokens(m["content"]) for m in messages)
        if total <= self.config.compact_char_budget // 2:
            return
        keep = self.config.compact_keep_recent
        candidates = tool_results[:-keep] if keep > 0 else tool_results
        for m in candidates:
            if not m["content"].startswith("[已压缩]"):
                emit("compact", tokens=estimate_tokens(m["content"]))
                m["content"] = "[已压缩] " + m["content"][:80] + "...（如需可重新读取）"

    def run(self, task):
        # ① 初始上下文：系统提示词 + 用户任务
        messages = [{"role": "system", "content": build_system_prompt()},
                    {"role": "user", "content": task}]
        call_id = 0
        for turn in range(1, self.config.max_turns + 1):
            # ② 请求模型（Mock 是同步函数；真实是流式 API）
            text, calls = self.llm.chat(messages)
            messages.append({"role": "assistant", "content": text, "tool_calls": calls})
            self._log(f"\n{'='*60}\n[第{turn}轮] 模型说: {text}")
            emit("turn", turn=turn)
            emit("thought", turn=turn, text=text)
            if not calls:
                # ⑤ 终止条件：模型不再要工具 = 认为任务完成
                emit("done", turn=turn, text=text)
                _RUNTIME.set_messages(messages)
                return
            # ⑥⑦ 逐个执行工具
            for c in calls:
                call_id += 1
                tool_name = c["name"]
                tool_args = c["arguments"]
                ok, reason = permission_gate(tool_name, tool_args, self.mode)
                emit("tool_call", turn=turn, name=tool_name,
                     args=json.dumps(tool_args, ensure_ascii=False))
                if ok:
                    emit("permission", turn=turn, verdict="allow", reason=reason)
                    tool_spec = TOOLS.get(tool_name)
                    if tool_spec is None:
                        result = f"[错误] 未知工具: {tool_name}"
                    else:
                        try:
                            result = tool_spec["fn"](tool_args)
                        except Exception as e:            # 错误是信息，不是异常
                            result = f"[异常] {type(e).__name__}: {e}"
                    result = self._truncate(result)
                else:
                    emit("permission", turn=turn, verdict="deny", reason=reason)
                    result = f"[权限拒绝] {reason}——请调整方案。"  # deny 理由回填
                emit("tool_result", turn=turn, name=tool_name, ok=ok,
                     preview="\n".join(result.splitlines()[:2])[:110],
                     full=result, truncated="…[harness裁剪]" in result)
                messages.append({"role": "tool", "tool_call_id": f"c{call_id}",
                                 "name": tool_name, "content": result})
            self._maybe_compact(messages)   # 每轮结束检查上下文预算
            emit("watermark", turn=turn,
                 tokens=sum(estimate_tokens(m["content"]) for m in messages),
                 budget=self.config.compact_char_budget)
        emit("boundary", max_turns=self.config.max_turns)
        _RUNTIME.set_messages(messages)


# ============================================================
# 沙箱初始化 + 剧本入口（【web 增补】JS 只需要调 run_scenario）
# ============================================================

DEFAULT_TASK = ("巡检沙箱目录：看看里面有什么、统计 .md 文件数量，"
                "并生成 report.md 汇报。")


class ScenarioSpec(NamedTuple):
    mode: str
    with_report: bool
    max_turns: int
    char_limit: int
    compact_budget: int

    def to_config(self) -> HarnessConfig:
        return HarnessConfig(
            max_turns=self.max_turns,
            tool_result_char_limit=self.char_limit,
            compact_char_budget=self.compact_budget,
            compact_keep_recent=COMPACT_KEEP_RECENT,
        )


SCENARIOS = {
    "full":              ScenarioSpec("auto", False, 15, 1200, 6000),
    "max_turns_2":       ScenarioSpec("auto", False, 2,  1200, 6000),
    "read_before_write": ScenarioSpec("auto", True,  15, 1200, 6000),
    "truncate_60":       ScenarioSpec("auto", False, 15,   60, 6000),
    "truncate_20":       ScenarioSpec("auto", False, 15,   20, 6000),
    "yolo":              ScenarioSpec("yolo", False, 15, 1200, 6000),
    "compact_200":       ScenarioSpec("auto", False, 15, 1200,  200),
}

SEED_FILES = {
    "notes.md": "# 会议纪要\n\n- Agent 的本质是循环\n- 上下文是最稀缺资源\n",
    "todo.md": "# TODO\n\n- [x] 读 01 章\n- [ ] 做练习题\n- [ ] 改 harness\n",
    # 【web 增补】非 .md 的日志文件：让 ls/cat/head 与裁剪剧本有更丰富的素材，
    # 不影响"统计 .md 数量"类剧本（md_count 仍为 2）
    "deploy.log": "# 2026-10-30 deploy\n\n- build ok (3.2s)\n- 17 tests passed\n"
                  "- warning: cache dir missing\n- retry=2 host=cn-east\n",
}

SEED_REPORT = ("# 巡检报告（上一次运行留下的）\n\n这是上一轮 harness 留下的报告，"
               "本轮覆盖前必须先读过它。\n")


def reset_lab(with_report=False):
    """重建虚拟沙箱：先清空再播种，保证每个剧本从同一初始状态出发。
    with_report=True 时预置一份上轮留下的 report.md（读前写后护栏剧本用）。
    【web 改动】同时清理 READ_BEFORE_WRITE 与 LAST_MESSAGES：原版每次运行
    都是新进程、天然为空；浏览器里 harness 长驻，不清会跨剧本泄漏。"""
    _RUNTIME.clear_session()
    if os.path.isdir(LAB_DIR):
        _clear_directory_contents(LAB_DIR)
    os.makedirs(LAB_DIR, exist_ok=True)
    for name, content in SEED_FILES.items():
        with open(os.path.join(LAB_DIR, name), "w", encoding="utf-8") as f:
            f.write(content)
    if with_report:
        with open(os.path.join(LAB_DIR, "report.md"), "w", encoding="utf-8") as f:
            f.write(SEED_REPORT)


def _execute_run(name, mode, with_report, cfg: HarnessConfig):
    _apply_config(cfg)
    emit("scenario", name=name, mode=mode, max_turns=cfg.max_turns,
         limit=cfg.tool_result_char_limit, budget=cfg.compact_char_budget)
    reset_lab(with_report)
    llm = MockLLM(yolo=(mode == "yolo"), char_limit=cfg.tool_result_char_limit)
    Harness(llm, mode=mode, config=cfg).run(DEFAULT_TASK)


def run_scenario(name):
    """剧本入口：按名字预设 (mode, 沙箱, MAX_TURNS, 裁剪阈值, 压缩预算) 再跑。"""
    spec = SCENARIOS.get(name)
    if spec is None:
        emit("done", turn=0, text=f"[未知剧本] {name}（可选: {', '.join(SCENARIOS)}）")
        return "unknown"
    _execute_run(name, spec.mode, spec.with_report, spec.to_config())
    return "ok"


def run_custom(mode, max_turns, limit, budget):
    """【web 增补】自由配比台（借鉴 TensorFlow Playground 的旋钮文化）：
    四个旋钮全开，任意组合下观察 harness 的行为分叉——
    旋钮怎么影响主循环（MAX_TURNS）、工具结果（裁剪阈值）、上下文（压缩预算）、权限（模式）。"""
    safe_mode = mode if mode in VALID_MODES else "auto"
    cfg = HarnessConfig(
        max_turns=max(1, min(int(max_turns), 50)),
        tool_result_char_limit=max(1, min(int(limit), 100000)),
        compact_char_budget=max(50, min(int(budget), 1000000)),
        compact_keep_recent=COMPACT_KEEP_RECENT,
    )
    _execute_run("custom", safe_mode, False, cfg)
    return "ok"


# ============================================================
# 【web 增补】API 直调窗口（AST 白名单 + 无 builtins 受限求值）
#    只暴露只读的规则/沙箱/配置对象，并拒绝属性访问（防 __class__ 逃逸）、
#    幂运算与推导式 DoS，确保学习者表达式碰不到真实执行器。
# ============================================================

_PROBE_MAX_LEN = 500
_PROBE_MAX_NODES = 80
_PROBE_MAX_REPR = 4000
_PROBE_ALLOWED_AST = (
    ast.Expression, ast.Call, ast.Name, ast.Constant,
    ast.Tuple, ast.List, ast.Dict, ast.Set,
    ast.UnaryOp, ast.BinOp, ast.BoolOp, ast.Compare,
    ast.Subscript, ast.Slice, ast.IfExp, ast.Load,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
    ast.UAdd, ast.USub, ast.Not, ast.And, ast.Or,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.In, ast.NotIn, ast.Is, ast.IsNot,
)


def _validate_probe_ast(expr: str, allowed_names):
    """静态校验表达式 AST：阻断属性遍历（__class__ 等）与高危语法。"""
    if not isinstance(expr, str) or not expr.strip():
        raise ValueError("表达式不能为空")
    if len(expr) > _PROBE_MAX_LEN:
        raise ValueError(f"表达式过长（上限 {_PROBE_MAX_LEN} 字符）")
    tree = ast.parse(expr, mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > _PROBE_MAX_NODES:
        raise ValueError(f"表达式过于复杂（节点上限 {_PROBE_MAX_NODES}）")
    for node in nodes:
        if not isinstance(node, _PROBE_ALLOWED_AST):
            raise PermissionError(f"受限求值禁止语法节点: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in allowed_names:
            raise NameError(f"未暴露的标识符: {node.id}")
    return compile(tree, "<eval_probe>", "eval")


def eval_probe(expr):
    """【web 增补】API 直调窗口（借鉴 playground REPL 文化）：
    经 AST 白名单校验后，在无 builtins 的受限命名空间里求值并返回 JSON。
    注意：命名空间每次调用现建——TOOL_RESULT_CHAR_LIMIT 等配置随剧本变化，
    缓存的话学习者会读到上一个剧本的旧值。"""
    ns = {
        "permission_gate": permission_gate,
        "_sandbox_path": _sandbox_path,
        "build_system_prompt": build_system_prompt,
        "estimate_tokens": estimate_tokens,
        "ALLOWLIST_PREFIX": ALLOWLIST_PREFIX,
        "LAB_DIR": LAB_DIR,
        "MAX_TURNS": MAX_TURNS,
        "TOOL_RESULT_CHAR_LIMIT": TOOL_RESULT_CHAR_LIMIT,
        "COMPACT_CHAR_BUDGET": COMPACT_CHAR_BUDGET,
    }
    try:
        code = _validate_probe_ast(expr, ns.keys())
        result = eval(code, {"__builtins__": {}}, ns)  # noqa: S307 经 AST 白名单校验的受限求值
        text = repr(result)
        if len(text) > _PROBE_MAX_REPR:
            text = text[:_PROBE_MAX_REPR] + "…(truncated)"
        return json.dumps({"ok": True, "repr": text}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"},
                          ensure_ascii=False)


def probe_full(name, args_json, mode):
    """【web 增补】权限门沙盘：只过门 + 过沙箱安检，不真正执行。
    展示两层防线的分工：权限门匹配"工具名+参数"，沙箱拦"路径越界"。"""
    try:
        args = json.loads(args_json)
        if not isinstance(args, dict):
            raise ValueError("参数 JSON 必须是对象")
    except (ValueError, TypeError) as e:
        return json.dumps({
            "gate_ok": False,
            "gate_reason": f"参数 JSON 无效: {e}",
            "mode": mode,
            "name": name,
            "args": {},
            "sandbox": "（参数解析失败，未进入执行层）",
        }, ensure_ascii=False)
    safe_mode = mode if mode in VALID_MODES else "default"
    ok, reason = permission_gate(name, args, safe_mode)
    result = {"gate_ok": ok, "gate_reason": reason, "mode": safe_mode,
              "name": name, "args": args}
    if ok and name in ("list_dir", "read_file", "write_file"):
        try:
            real = _sandbox_path(args.get("path", "."))
            result["sandbox"] = f"✅ 路径在沙箱内: {real}"
        except PermissionError as e:
            result["sandbox"] = f"⛔ 执行层沙箱拦截: {e}"
    elif not ok:
        result["sandbox"] = "（没过权限门，轮不到执行层）"
    else:
        result["sandbox"] = "（bash 由模拟 shell 执行；allow 只代表门放行，不代表命令存在）"
    return json.dumps(result, ensure_ascii=False)


def dump_prompt():
    """【web 增补】把本次运行真正发出去的系统提示词 + 工具描述原样导出。"""
    return json.dumps({
        "version": HARNESS_WEB_VERSION,
        "system_prompt": build_system_prompt(),
        "tools": [{"name": n, "description": t["description"],
                   "params": TOOL_PARAMS[n]} for n, t in TOOLS.items()],
    }, ensure_ascii=False)


def dump_messages():
    """【web 增补】导出最近一次运行的完整消息历史（含每条的 token 粗估）。"""
    out = [
        {"role": m["role"],
         "name": m.get("name", ""),
         "tokens": estimate_tokens(m["content"]),
         "content": m["content"]}
        for m in _RUNTIME.last_messages
    ]
    return json.dumps({"version": HARNESS_WEB_VERSION, "messages": out},
                      ensure_ascii=False)


def main():
    """本地直跑入口：python harness_web.py [剧本名]，等价原版 Mock 模式。"""
    if hasattr(sys.stdout, "reconfigure"):   # Windows 控制台防 GBK 报错
        sys.stdout.reconfigure(encoding="utf-8")
    name = sys.argv[1] if len(sys.argv) > 1 else "full"
    print(f"—— harness_web.py {HARNESS_WEB_VERSION} · 本地模式（无 EMITTER，事件退化为打印）——")
    run_scenario(name)


if __name__ == "__main__":
    main()
