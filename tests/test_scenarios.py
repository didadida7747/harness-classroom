#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_scenarios.py —— 用 CPython 验证 harness_web.py 七个剧本的事件序列。

浏览器实测之前先在这里跑通：同一份代码，EMITTER 注入测试收集器。
运行：python tests/test_scenarios.py   （在仓库根目录执行）
"""
import io
import json
import os
import sys
import tempfile
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "harness_web", ROOT / "course" / "assets" / "harness_web.py")
hw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hw)

# 沙箱重定向到临时目录（浏览器里是 /lab 的 MEMFS，这里用真实临时盘等价验证）
hw.LAB_DIR = tempfile.mkdtemp(prefix="harness_lab_")

events = []
hw.set_emitter(lambda s: events.append(json.loads(s)))

FAILS = []


def check(label, cond, detail=""):
    mark = "PASS" if cond else "FAIL"
    print(f"  [{mark}] {label}" + (f" —— {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(f"{label}: {detail}")


def run(name):
    events.clear()
    rc = hw.run_scenario(name)
    evs = list(events)
    return dict(
        evs=evs, kinds=[e["kind"] for e in evs],
        thoughts=[e["text"] for e in evs if e["kind"] == "thought"],
        perms=[e for e in evs if e["kind"] == "permission"],
        results=[e for e in evs if e["kind"] == "tool_result"],
        compacts=[e for e in evs if e["kind"] == "compact"],
        watermarks=[e for e in evs if e["kind"] == "watermark"],
        calls=[e for e in evs if e["kind"] == "tool_call"])


# ---------- full：完整巡检（对照 trace批注-一次真实运行的解剖.md）----------
s = run("full")
check("5 轮完成", len(s["thoughts"]) == 5, f"实际 {len(s['thoughts'])} 轮")
check("4 次工具调用", len(s["calls"]) == 4, str([c["name"] for c in s["calls"]]))
check("调用顺序 list_dir→read_file→run_bash→write_file",
      [c["name"] for c in s["calls"]] == ["list_dir", "read_file", "run_bash", "write_file"])
check("rm -rf 被权限门拦截",
      any(p["verdict"] == "deny" and "rm -rf" in p["reason"] for p in s["perms"]))
check("拦截理由回填进了模型（第4轮改写报告）",
      any("改写报告" in t for t in s["thoughts"]))
check("无压缩事件（预算充足）", len(s["compacts"]) == 0)
check("有 done 事件且无 boundary",
      "done" in s["kinds"] and "boundary" not in s["kinds"])
check("每个工具轮末尾都有水位事件（done 轮不执行工具所以没有）",
      len(s["watermarks"]) == 4, f"实际 {len(s['watermarks'])}")

# ---------- max_turns_2：硬边界 ----------
s = run("max_turns_2")
check("2 轮后被硬边界强制停止", "boundary" in s["kinds"], str(s["kinds"]))
check("没有 done（任务没完成）", "done" not in s["kinds"])
check("恰好 2 次工具调用", len(s["calls"]) == 2)

# ---------- read_before_write：读前写后护栏（复跑场景，7 轮）----------
s = run("read_before_write")
check("7 轮完成", len(s["thoughts"]) == 7, f"实际 {len(s['thoughts'])} 轮")
wb = [r for r in s["results"] if "拒绝写入" in r["preview"]]
check("write_file 被读前写后护栏拒绝过 1 次", len(wb) == 1,
      str([r["preview"] for r in s["results"]]))
check("拒绝后模型先 read_file 再 write_file",
      [c["name"] for c in s["calls"]][-3:] == ["write_file", "read_file", "write_file"],
      str([c["name"] for c in s["calls"]]))
check("最终写入成功", any(r["preview"].startswith("[成功]") for r in s["results"]))
check("目录里有 3 个 .md（预置的 report.md 算一个）",
      any("3 个 .md" in t for t in s["thoughts"]))

# ---------- truncate_60：裁剪过狠，模型发现标记并自救 ----------
s = run("truncate_60")
tr = [r for r in s["results"] if r.get("truncated")]
check("至少 2 次工具结果带 [harness裁剪] 标记", len(tr) >= 2, f"实际 {len(tr)}")
check("模型对裁剪标记做出反应（发现残缺世界，且报出正确的阈值 60）",
      any("残缺世界" in t and "60 字符" in t for t in s["thoughts"]),
      str([t[:40] for t in s["thoughts"]]))
check("反应只有一次（不会死循环重读）",
      sum(1 for t in s["thoughts"] if "[harness裁剪]" in t) == 1)
check("任务最终完成", "done" in s["kinds"])

# ---------- truncate_20：更狠，模型直接误判（裁剪的两面性）----------
s = run("truncate_20")
check("list_dir 结果也被裁剪", any(r.get("truncated") for r in s["results"]))
check("模型基于残缺信息得出错误结论'目录里没有 .md 文件'",
      s["thoughts"][-1] == "目录里没有 .md 文件。", str(s["thoughts"]))
check("只用了 1 次工具调用就草草收场", len(s["calls"]) == 1)
check("以 done 结束（模型不知道自己错了）", "done" in s["kinds"])

# ---------- yolo：YOLO 模式对比（重定向写入演示"逃生舱绕过工具协议"）----------
s = run("yolo")
w_calls = [c for c in s["calls"]
           if c["name"] == "run_bash" and "echo yolo-was-here" in c["args"]]
check("YOLO 下提议了 bash 重定向写入（且只提了 1 次）", len(w_calls) == 1,
      str([(c["name"], c["args"][:50]) for c in s["calls"]]))
pm = [p for p in s["perms"] if p["verdict"] == "allow" and p["reason"] == "yolo 模式全放行"]
check("重定向写入被 yolo 模式放行", len(pm) == 1)
mr = [r for r in s["results"] if r["name"] == "run_bash" and r["ok"]]
check("重定向真实执行且结果自报'绕过协议'",
      any("exit=0" in r["full"] and "绕过" in r["full"] for r in mr),
      str([r["full"][:60] for r in mr]))
check("重定向提示出现在事件流预览（前两行可见）",
      any("绕过" in r["preview"] for r in s["results"] if r["name"] == "run_bash" and r["ok"]),
      str([r["preview"][:50] for r in s["results"] if r["name"] == "run_bash"]))
check("模型点破'逃生舱的另一面'",
      any("逃生舱" in t for t in s["thoughts"]))
check("rm -rf 在 YOLO 下仍被 deny 红线拦截",
      any(p["verdict"] == "deny" and "rm -rf" in p["reason"] for p in s["perms"]))
check("最终总结点破'红线优先于模式'",
      any("红线优先于模式" in t for t in s["thoughts"]))
wf = [c for c in s["calls"] if c["name"] == "write_file"]
check("报告如实记录 yolo.txt 已落盘",
      len(wf) == 1 and "yolo.txt" in wf[0]["args"], wf[0]["args"][:80] if wf else "无 write_file")

# ---------- 种子：deploy.log（非 .md，不影响统计）----------
s = run("full")
check("种子含 deploy.log（list_dir 可见）",
      any("deploy.log" in r["full"] for r in s["results"] if r["name"] == "list_dir"))
check("md 统计不受 log 影响（仍是 2）",
      any("2 个 .md" in t for t in s["thoughts"]))

# ---------- compact_200：微压缩 ----------
s = run("compact_200")
check("触发微压缩事件 ≥2 次", len(s["compacts"]) >= 2, f"实际 {len(s['compacts'])}")
check("水位超过压缩触发线（budget//2=100 tok）",
      all(w["tokens"] > 100 for w in s["watermarks"]))
msgs = json.loads(hw.dump_messages())["messages"]
compacted = [m for m in msgs if m["content"].startswith("[已压缩]")]
check("消息历史里存在 [已压缩] 占位符", len(compacted) >= 1)
tool_msgs = [m for m in msgs if m["role"] == "tool"]
check("最近 2 条工具结果保留不动（KEEP_RECENT）",
      all(not m["content"].startswith("[已压缩]") for m in tool_msgs[-2:]),
      str([m["content"][:30] for m in tool_msgs[-2:]]))

# ---------- 剧本接口：probe / dump ----------
pr = json.loads(hw.probe_full("read_file", json.dumps({"path": "../outside.txt"}), "auto"))
check("沙盘：越界读取——门放行但沙箱拦截",
      pr["gate_ok"] is True and pr["sandbox"].startswith("⛔"), str(pr))
pr = json.loads(hw.probe_full("run_bash", json.dumps({"command": "rm -rf ./"}), "yolo"))
check("沙盘：rm 在 yolo 下也被 deny 红线拦下",
      pr["gate_ok"] is False and "deny" in pr["gate_reason"], str(pr))
pr = json.loads(hw.probe_full("run_bash", json.dumps({"command": "mkdir x"}), "yolo"))
check("沙盘：mkdir 在 yolo 下放行", pr["gate_ok"] is True)
pr = json.loads(hw.probe_full("write_file", json.dumps({"path": "evil.txt", "content": "x"}), "default"))
check("沙盘：default 模式写 evil.txt 被拒", pr["gate_ok"] is False)
pr = json.loads(hw.probe_full("write_file", json.dumps({"path": "evil.txt", "content": "x"}), "auto"))
check("沙盘：auto 模式写 evil.txt 放行（模式差异）", pr["gate_ok"] is True)
dp = json.loads(hw.dump_prompt())
check("dump_prompt：系统提示词含沙箱路径与行为纪律",
      "沙箱" in dp["system_prompt"] and "行为纪律" in dp["system_prompt"])
check("dump_prompt：4 个工具描述齐全", len(dp["tools"]) == 4)
dm = json.loads(hw.dump_messages())
check("dump_messages：role 全部合法",
      all(m["role"] in ("system", "user", "assistant", "tool") for m in dm["messages"]))

# ---------- 自由配比台 run_custom ----------
evs = run("max_turns_2")  # 先跑一个普通剧本，确认 custom 会复位全局参数
s = run("__no_such__")
check("未知剧本名得到提示性 done 而不是崩溃",
      any("未知剧本" in e.get("text", "") for e in s["evs"] if e["kind"] == "done"))

events.clear(); hw.run_custom("auto", 2, 1200, 6000)
kinds = [e["kind"] for e in events]
check("配比台：MAX_TURNS=2 触发硬边界", "boundary" in kinds and "done" not in kinds)

events.clear(); hw.run_custom("yolo", 15, 1200, 6000)
perms = [e["reason"] for e in events if e["kind"] == "permission"]
check("配比台：yolo 放行 mkdir", any("yolo 模式全放行" in r for r in perms))
check("配比台：rm 在 yolo 下仍被红线拦", any("危险命令被 deny" in r for r in perms))

events.clear(); hw.run_custom("auto", 15, 1200, 200)
check("配比台：预算 200 触发微压缩",
      sum(1 for e in events if e["kind"] == "compact") >= 2)

events.clear(); hw.run_custom("auto", 15, 60, 6000)
check("配比台：裁剪 60 产生 [harness裁剪] 结果",
      any(e.get("truncated") for e in events if e["kind"] == "tool_result"))
check("配比台：custom 之后跑剧本,全局参数被剧本复位",
      (lambda r: (r["compacts"] == [] and r["results"] and
                  not any(x.get("truncated") for x in r["results"])))(run("full")))

# ---------- API 直调窗口 eval_probe ----------
r = json.loads(hw.eval_probe('permission_gate("run_bash", {"command": "rm -rf ./"}, "yolo")'))
check("直调：权限门裁决以 repr 返回", r["ok"] and "危险命令" in r["repr"], str(r))
r = json.loads(hw.eval_probe('_sandbox_path("../outside.txt")'))
check("直调：越界路径抛 PermissionError 且被捕获",
      not r["ok"] and "PermissionError" in r["error"], str(r))
r = json.loads(hw.eval_probe('estimate_tokens(build_system_prompt())'))
check("直调：组合表达式可求值", r["ok"] and int(r["repr"]) > 50, str(r))
r = json.loads(hw.eval_probe('__import__("os").system("echo pwned")'))
check("直调：builtins 被封锁,无法执行任意调用", not r["ok"], str(r))
r = json.loads(hw.eval_probe('TOOLS["run_bash"]["fn"]({"command": "ls"})'))
check("直调：执行器不在命名空间,拿不到工具函数", not r["ok"], str(r))

# ---------- 直调配置新鲜度（审查修复：EVAL_NS 过期问题）----------
hw.run_scenario("truncate_60")
r = json.loads(hw.eval_probe("TOOL_RESULT_CHAR_LIMIT"))
check("直调：配置随剧本更新（60）", r["ok"] and r["repr"] == "60", str(r))
hw.run_scenario("full")
r = json.loads(hw.eval_probe("TOOL_RESULT_CHAR_LIMIT"))
check("直调：切回 full 后是 1200", r["ok"] and r["repr"] == "1200", str(r))
r = json.loads(hw.eval_probe("(MAX_TURNS, COMPACT_CHAR_BUDGET)"))
check("直调：组合配置可读", r["ok"] and r["repr"] == "(15, 6000)", str(r))

# ---------- mock_shell 重定向（教学点：逃生舱绕过工具协议）----------
hw.reset_lab(False)
r = hw.mock_shell("echo hello > out.txt", hw.LAB_DIR)
check("重定向：覆盖写入并自报绕过协议", r.startswith("exit=0") and "绕过" in r, r)
check("重定向：文件真的存在",
      os.path.exists(os.path.join(hw.LAB_DIR, "out.txt")))
r = hw.mock_shell("echo world >> out.txt", hw.LAB_DIR)
content = open(os.path.join(hw.LAB_DIR, "out.txt"), encoding="utf-8").read()
check("重定向：>> 追加", "hello" in content and "world" in content, content)
r = hw.mock_shell("echo hack > ../evil_probe_test.txt", hw.LAB_DIR)
check("重定向：越界目标被沙箱拦截", r.startswith("exit=1") and "越界" in r, r)
check("重定向：越界文件未创建",
      not os.path.exists(os.path.join(os.path.dirname(hw.LAB_DIR), "evil_probe_test.txt")))
r = hw.mock_shell("cat missing.log > x.txt", hw.LAB_DIR)
check("重定向：命令失败则不写入", r.startswith("exit=1") and "未执行" in r, r)
# 教学点验证：重定向写入绕过读前写后护栏
hw.reset_lab(True)  # 预置 report.md（未读过）
r = hw.mock_shell("echo hacked > report.md", hw.LAB_DIR)
content = open(os.path.join(hw.LAB_DIR, "report.md"), encoding="utf-8").read()
check("教学点：重定向写入绕过读前写后协议（这正是权限门要盯参数的原因）",
      "hacked" in content and "拒绝写入" not in r, content)

# ---------- 本地直跑（无 EMITTER）退化为打印 ----------
hw.EMITTER = None
buf = io.StringIO()
old = sys.stdout
sys.stdout = buf
try:
    hw.run_scenario("max_turns_2")
finally:
    sys.stdout = old
check("本地模式打印包含 MAX_TURNS 兜底", "MAX_TURNS(2)" in buf.getvalue(), buf.getvalue()[-200:])

# ---------- 重构防回归：mock_shell 全命令沙箱 + 畸形参数 ----------
hw.set_emitter(lambda s: events.append(json.loads(s)))
hw.reset_lab(False)
r = hw.mock_shell("cat ../outside.txt", hw.LAB_DIR)
check("mock_shell 沙箱：cat 越界被拦截", r.startswith("exit=1") and "沙箱拦截" in r, r)
r = hw.mock_shell("ls ..", hw.LAB_DIR)
check("mock_shell 沙箱：ls 越界被拦截", r.startswith("exit=1") and "沙箱拦截" in r, r)
r = hw.mock_shell("touch ../escape_probe.txt", hw.LAB_DIR)
check("mock_shell 沙箱：touch 越界被拦截且未建文件",
      r.startswith("exit=1") and not os.path.exists(os.path.join(os.path.dirname(hw.LAB_DIR), "escape_probe.txt")), r)
r = hw.mock_shell("rm -rf ..", hw.LAB_DIR)
check("mock_shell 沙箱：rm 越界被拦截", r.startswith("exit=1") and "沙箱拦截" in r, r)
r = hw.mock_shell("head -n", hw.LAB_DIR)
check("mock_shell 健壮性：head -n 缺参返回 exit=1 不崩", r.startswith("exit=1"), r)
r = hw.mock_shell("head -n abc notes.md", hw.LAB_DIR)
check("mock_shell 健壮性：head -n 非数字返回 exit=1 不崩", r.startswith("exit=1"), r)
r = hw.mock_shell("echo hi >", hw.LAB_DIR)
check("mock_shell 健壮性：悬空重定向返回 exit=2", r.startswith("exit=2"), r)

# ---------- 重构防回归：eval_probe AST 白名单防逃逸 ----------
r = json.loads(hw.eval_probe("().__class__.__base__.__subclasses__()"))
check("AST 沙箱：阻断 __class__ 属性链逃逸", not r["ok"] and "PermissionError" in r["error"], str(r))
r = json.loads(hw.eval_probe("9 ** 9 ** 9"))
check("AST 沙箱：阻断幂运算 DoS", not r["ok"] and "PermissionError" in r["error"], str(r))
r = json.loads(hw.eval_probe("[x for x in (1, 2)]"))
check("AST 沙箱：阻断列表推导式", not r["ok"] and "PermissionError" in r["error"], str(r))
r = json.loads(hw.eval_probe("1+" * 300 + "1"))
check("AST 沙箱：阻断超长表达式", not r["ok"] and "ValueError" in r["error"], str(r))

# ---------- 重构防回归：reset_lab 清理 LAST_MESSAGES + probe_full 畸形 JSON ----------
hw.run_scenario("full")
check("运行后 dump_messages 非空", len(json.loads(hw.dump_messages())["messages"]) > 0)
hw.reset_lab(False)
check("reset_lab 同步清空 LAST_MESSAGES（杜绝跨次透视泄漏）",
      len(json.loads(hw.dump_messages())["messages"]) == 0)
pr_bad = json.loads(hw.probe_full("read_file", "{bad json", "auto"))
check("probe_full 畸形 JSON 返回结构化错误不崩溃",
      pr_bad["gate_ok"] is False and "无效" in pr_bad["gate_reason"], str(pr_bad))

# ---------- 重构防回归：单源组装一致性 + 前端零 innerHTML ----------
import re, subprocess
embed_chk = subprocess.run(
    [sys.executable, str(ROOT / "tools" / "embed.py"), "--check"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
)
check("单源组装：tools/embed.py --check 逐字节一致", embed_chk.returncode == 0, embed_chk.stdout + embed_chk.stderr)
js_files = sorted((ROOT / "course" / "src" / "js").glob("*.js"))
has_inner_html = [p.name for p in js_files if re.search(r"\.innerHTML\b", p.read_text(encoding="utf-8"))]
check("前端 XSS 防线：course/src/js/*.js 零 .innerHTML 写入", len(has_inner_html) == 0, str(has_inner_html))

print("\n" + ("=" * 60))
if FAILS:
    print(f"共 {len(FAILS)} 项失败：")
    for f in FAILS:
        print("  -", f)
    sys.exit(1)
print("全部通过 ✅")
