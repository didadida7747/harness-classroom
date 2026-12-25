/* ============================================================
   renderer.js —— 事件流安全渲染、统计栏、水位条、曲线与图联动
   ============================================================ */

function getStreamEl() {
  return $("#stream");
}

function clearStream() {
  const stream = getStreamEl();
  if (stream) stream.replaceChildren();
}

function buildEventNode(ev) {
  const kind = ev.kind;
  if (kind === "turn") {
    return el("div", { className: "ev-turn", text: `── 第 ${ev.turn} 轮 ──` });
  }
  if (kind === "thought") {
    const node = el("div", { className: "ev ev-thought" }, el("span", { className: "tag", text: "模型说" }));
    return appendMarkedText(node, ev.text);
  }
  if (kind === "tool_call") {
    return el(
      "div",
      { className: "ev ev-tool_call" },
      el("span", { className: "tag", text: "工具调用" }),
      el("b", { text: ev.name }),
      `( ${ev.args} )`
    );
  }
  if (kind === "permission") {
    const allow = ev.verdict === "allow";
    const node = el(
      "div",
      { className: `ev ${allow ? "ev-allow" : "ev-deny"}` },
      el("span", { className: "tag", text: allow ? "✅ 放行" : "🚫 拦截" })
    );
    return appendMarkedText(node, ev.reason);
  }
  if (kind === "tool_result") {
    const node = el("div", { className: "ev ev-tool_result" }, el("span", { className: "tag", text: "结果" }));
    appendMarkedText(node, ev.preview);
    if (ev.truncated) {
      node.appendChild(document.createTextNode(" "));
      node.appendChild(el("span", { className: "mark-trunc", text: "⚠被裁剪" }));
    }
    return node;
  }
  if (kind === "compact") {
    return el(
      "div",
      { className: "ev ev-compact" },
      el("span", { className: "tag", text: "微压缩" }),
      `一条旧工具结果（${ev.tokens} tok）→ `,
      el("span", { className: "mark-compact", text: "[已压缩]" }),
      " 占位符（可再生信息先丢）"
    );
  }
  if (kind === "watermark") {
    return el(
      "div",
      { className: "ev ev-watermark" },
      el("span", { className: "tag", text: "水位" }),
      `~${ev.tokens} tok / 预算 ${ev.budget}`
    );
  }
  if (kind === "done") {
    const node = el(
      "div",
      { className: "ev ev-done" },
      el("span", { className: "tag", text: "✔ 收工" }),
      `模型不再要工具（第 ${ev.turn} 轮）：`,
      el("br")
    );
    return appendMarkedText(node, ev.text);
  }
  if (kind === "boundary") {
    return el(
      "div",
      { className: "ev ev-boundary" },
      el("span", { className: "tag", text: "⛔ 硬边界" }),
      `达到 MAX_TURNS=${ev.max_turns}，强制停止——②号护栏存在的意义`
    );
  }
  if (kind === "scenario") {
    return el(
      "div",
      { className: "ev ev-scenario" },
      el("span", { className: "tag", text: "▶ 剧本" }),
      el("b", { text: ev.name }),
      `　mode=${ev.mode} · MAX_TURNS=${ev.max_turns} · 裁剪=${ev.limit}字符 · 压缩预算=${ev.budget}`
    );
  }
  if (kind === "jserror") {
    const node = el("div", { className: "ev ev-jserror" }, el("span", { className: "tag", text: "⚠" }));
    return appendMarkedText(node, ev.text);
  }
  return el("div", { className: "ev", text: JSON.stringify(ev) });
}

function appendEventNode(ev) {
  const stream = getStreamEl();
  if (!stream) return;
  const empty = stream.querySelector(".stream-empty");
  if (empty) empty.remove();
  stream.appendChild(buildEventNode(ev));
  if (ev.kind === "watermark") {
    setWatermark(ev.tokens, ev.budget);
  }
  stream.scrollTop = stream.scrollHeight;
}

function setWatermark(tokens, budget) {
  const pct = budget > 0 ? Math.min(100, Math.round((tokens / budget) * 100)) : 0;
  const fill = $("#wm-fill");
  const text = $("#wm-text");
  if (fill) {
    fill.style.width = `${pct}%`;
    fill.style.backgroundColor = pct < 50 ? "#5bb56d" : (pct < 90 ? "#d9a45a" : "#ff7a70");
  }
  if (text) {
    text.textContent = `水位 ~${tokens} tok / ${budget}（${pct}%）`;
  }
}

function flushStatsDOM() {
  const map = [
    ["st-turn", store.stats.turn],
    ["st-call", store.stats.call],
    ["st-deny", store.stats.deny],
    ["st-compact", store.stats.compact],
    ["st-trunc", store.stats.trunc],
  ];
  for (const [id, val] of map) {
    const node = $("#" + id);
    if (node) node.textContent = String(val);
  }
}

function resetStats() {
  resetStatsModel();
  flushStatsDOM();
  const fill = $("#wm-fill");
  const text = $("#wm-text");
  if (fill) {
    fill.style.width = "0%";
    fill.style.backgroundColor = "#5bb56d";
  }
  if (text) text.textContent = "水位 ~0 tok";
}

function applyStats(ev) {
  if (ev.kind === "turn") store.stats.turn = ev.turn;
  else if (ev.kind === "tool_call") store.stats.call += 1;
  else if (ev.kind === "permission" && ev.verdict === "deny") store.stats.deny += 1;
  else if (ev.kind === "compact") store.stats.compact += 1;
  else if (ev.kind === "tool_result" && ev.truncated) store.stats.trunc += 1;
}

function renderSpark() {
  const line = $("#wm-line");
  const cap = $("#spark-cap");
  if (!line || !cap) return;
  const allWm = store.player.watermarks;
  const shownCount = store.player.shown;
  const visible = [];
  for (let i = 0; i < allWm.length; i++) {
    if (allWm[i].idx < shownCount) visible.push(allWm[i]);
    else break;
  }
  if (!visible.length) {
    line.setAttribute("points", "");
    cap.textContent = "水位曲线（虚线 = 预算线，随回放/拖动同步）";
    return;
  }
  const totalPoints = allWm.length;
  const pts = visible.map((wm, k) => {
    const x = totalPoints <= 1 ? 0 : (k / (totalPoints - 1)) * 100;
    const ratio = wm.budget > 0 ? Math.min(1.15, wm.tokens / wm.budget) : 0;
    const y = 30 - ratio * 24; // 虚线（预算线）固定在 y=6
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  line.setAttribute("points", pts);
  cap.textContent = `水位曲线 · 预算 ${visible[visible.length - 1].budget} tok（虚线 = 预算线）`;
}

function syncDiagram(ev) {
  $$(".step-active").forEach((node) => node.classList.remove("step-active"));
  if (!ev) return;
  const step = STEP_MAP[ev.kind];
  if (!step) return;
  const node = $(`#ch1 [data-step="${step}"]`);
  if (node) node.classList.add("step-active");
}
