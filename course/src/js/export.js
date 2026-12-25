/* ============================================================
   export.js —— Trace 导出（Markdown 讲稿素材 / 原始 JSON）
   ============================================================ */

function downloadFile(name, text, mime) {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = el("a", { href: url, download: name });
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function formatTraceMarkdown(events, runName) {
  const lines = [
    `# harness trace · ${runName || "run"}`,
    "",
    `> 导出于 ${new Date().toLocaleString()} · ${events.length} 个事件 · 内核 harness_web`,
    "",
  ];
  for (const ev of events) {
    switch (ev.kind) {
      case "scenario":
        lines.push(`**▶ 剧本 ${ev.name}**（mode=${ev.mode} · MAX_TURNS=${ev.max_turns} · 裁剪=${ev.limit} 字符 · 压缩预算=${ev.budget}）`, "");
        break;
      case "turn":
        lines.push("", `## 第 ${ev.turn} 轮`, "");
        break;
      case "thought":
        lines.push(`- **模型说**: ${ev.text}`);
        break;
      case "tool_call":
        lines.push(`- **工具调用**: \`${ev.name}(${ev.args})\``);
        break;
      case "permission":
        lines.push(`- **权限门 ${ev.verdict === "allow" ? "✅ 放行" : "🚫 拦截"}**: ${ev.reason}`);
        break;
      case "tool_result":
        lines.push(`- **结果**: ${ev.preview}${ev.truncated ? "（⚠被裁剪）" : ""}`);
        break;
      case "compact":
        lines.push(`- **微压缩**: 一条旧工具结果（${ev.tokens} tok）→ [已压缩] 占位符`);
        break;
      case "watermark":
        lines.push(`  （水位 ~${ev.tokens} tok / ${ev.budget}）`);
        break;
      case "done":
        lines.push("", `**✔ 收工（第 ${ev.turn} 轮，模型不再要工具）**: ${ev.text}`);
        break;
      case "boundary":
        lines.push("", `**⛔ 硬边界：达到 MAX_TURNS=${ev.max_turns}，强制停止**`);
        break;
      case "jserror":
        lines.push("", `> ⚠ ${ev.text}`);
        break;
      default:
        break;
    }
  }
  return lines.join("\n") + "\n";
}

function exportTrace(asJson) {
  if (!store.player.evs.length) return;
  const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
  if (asJson) {
    downloadFile(`harness-trace-${stamp}.json`, JSON.stringify(store.player.evs, null, 2), "application/json");
    return;
  }
  const md = formatTraceMarkdown(store.player.evs, store.lastRunName);
  downloadFile(`harness-trace-${stamp}.md`, md, "text/markdown");
}
