/* ============================================================
   panels.js —— 消息历史透视、权限门沙盘、API 直调与提示词面板
   ============================================================ */

function prependProbeCard(card) {
  const box = $("#probe-out");
  if (!box) return;
  box.prepend(card);
  while (box.children.length > MAX_PROBE_CARDS) {
    box.lastChild.remove();
  }
}

function openInspector(open) {
  const panel = $("#inspector");
  if (!panel) return;
  panel.hidden = !open;
  if (open) {
    renderInspector();
    panel.scrollTop = 0;
  }
}

function renderInspector() {
  const panel = $("#inspector");
  if (!panel || !store.api.messages) return;

  let data = store.inspectorCache;
  if (!data) {
    try {
      data = JSON.parse(store.api.messages());
      store.inspectorCache = data;
    } catch (e) {
      console.warn("[classroom] dump_messages 失败:", e);
      return;
    }
  }

  const messages = Array.isArray(data.messages) ? data.messages : [];
  if (!messages.length) {
    panel.replaceChildren(
      el("div", {
        className: "ins-empty",
        text: "还没有运行记录——先点一个剧本按钮，跑完再来透视。",
      })
    );
    return;
  }

  const total = messages.reduce((sum, m) => sum + (Number(m.tokens) || 0), 0);
  const frag = document.createDocumentFragment();

  frag.appendChild(
    el(
      "h4",
      null,
      `最近一次运行的消息历史（${messages.length} 条 · 共 ~${total} tok）`,
      el("br"),
      el("span", {
        className: "fw-normal",
        text: "注意 role=tool 的消息——工具结果就是伪装成这个角色回填的",
      })
    )
  );

  // 上下文构成条（借鉴 trace UI 的 span 级 token 计量）
  const byRole = {};
  for (const m of messages) {
    const role = VALID_ROLES.has(m.role) ? m.role : "tool";
    byRole[role] = (byRole[role] || 0) + (Number(m.tokens) || 0);
  }
  const entries = Object.entries(byRole).filter(([, tokens]) => tokens > 0);
  const legendNode = el("div", { className: "comp-legend" }, "上下文构成（可视化「上下文是预算」）: ");
  const barNode = el("div", { className: "comp-bar" });
  for (const [role, tokens] of entries) {
    const label = ROLE_LABELS[role] || role;
    const pct = total > 0 ? (tokens / total) * 100 : 0;
    legendNode.appendChild(
      el("span", null, el("i", { className: `cb-${role}` }), `${label} ~${tokens} tok`)
    );
    barNode.appendChild(
      el("div", {
        className: `cb-${role}`,
        style: { width: `${pct.toFixed(1)}%` },
        title: `${label} ~${tokens} tok`,
        text: pct > 8 ? `${Math.round(pct)}%` : "",
      })
    );
  }
  frag.appendChild(legendNode);
  frag.appendChild(barNode);

  for (const m of messages) {
    const role = VALID_ROLES.has(m.role) ? m.role : "tool";
    const roleLabel = m.name ? `${role}·${m.name}` : role;
    const snippet = String(m.content || "").slice(0, 46).replace(/\n/g, " ") + "…";
    const bodyNode = el("div", { className: "ins-body" });
    appendMarkedText(bodyNode, m.content);
    frag.appendChild(
      el(
        "details",
        { className: "ins-msg" },
        el(
          "summary",
          null,
          el("span", { className: `role role-${role}`, text: roleLabel }),
          el("span", { className: "ins-meta", text: `~${m.tokens} tok` }),
          el("span", { className: "ins-meta", text: snippet })
        ),
        bodyNode
      )
    );
  }

  panel.replaceChildren(frag);
}

function currentGateMode() {
  const checked = $('input[name="gatemode"]:checked');
  return checked ? checked.value : "auto";
}

function runProbe(spec) {
  if (!store.api.probe) return;
  const match = spec.match(/^(\w+)(\{.*\})$/);
  if (!match) return;
  let out;
  try {
    out = JSON.parse(store.api.probe(match[1], match[2], currentGateMode()));
  } catch (e) {
    console.warn("[classroom] probe_full 失败:", e);
    return;
  }

  const gateLine = el(
    "div",
    null,
    "权限门：",
    el("span", {
      className: out.gate_ok ? "g-ok" : "g-deny",
      text: out.gate_ok ? "✅ 放行" : "🚫 拦截",
    }),
    " "
  );
  appendMarkedText(gateLine, out.gate_reason);

  const sandboxLine = el("div", { className: "sandbox" }, "执行层：");
  appendMarkedText(sandboxLine, out.sandbox);

  const card = el(
    "div",
    { className: "probe-card" },
    el("div", {
      className: "call",
      text: `${out.name}( ${JSON.stringify(out.args)} )　mode=${out.mode}`,
    }),
    gateLine,
    sandboxLine
  );
  prependProbeCard(card);
}

function runDirect() {
  const input = $("#direct-expr");
  const expr = input ? input.value.trim() : "";
  if (!expr || !store.api.evalf) return;
  let out;
  try {
    out = JSON.parse(store.api.evalf(expr));
  } catch (e) {
    out = { ok: false, error: String((e && e.message) || e) };
  }

  const card = el(
    "div",
    { className: "probe-card" },
    el("div", { className: "call", text: `>>> ${expr}` }),
    el(
      "div",
      null,
      el("span", { className: out.ok ? "g-ok" : "g-deny", text: out.ok ? "=" : "✕" }),
      " ",
      out.ok ? out.repr : out.error
    )
  );
  prependProbeCard(card);
}

function showPrompt() {
  if (!store.api.prompt) return;
  const out = $("#prompt-out");
  if (!out) return;
  const data = JSON.parse(store.api.prompt());
  const body = el("div", { className: "pre-wrap mt-sm" });
  appendMarkedText(body, data.system_prompt);
  const card = el(
    "details",
    { className: "probe-card", open: true },
    el("summary", {
      className: "summary-toggle",
      text: "系统提示词（build_system_prompt 的真实返回值）",
    }),
    body
  );
  out.replaceChildren(card);
  out.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function showToolSheet() {
  if (!store.api.prompt) return;
  const out = $("#prompt-out");
  if (!out) return;
  const data = JSON.parse(store.api.prompt());
  const frag = document.createDocumentFragment();

  for (const tool of data.tools) {
    const desc = el("div", { className: "mt-xs" });
    appendMarkedText(desc, tool.description);
    frag.appendChild(
      el(
        "details",
        { className: "probe-card", open: true },
        el(
          "summary",
          { className: "summary-toggle" },
          `${tool.name}　`,
          el("span", {
            className: "fw-normal note-muted",
            text: `参数: ${tool.params.join(", ")}`,
          })
        ),
        desc
      )
    );
  }

  const checklistCard = el(
    "div",
    { className: "probe-card" },
    el("b", { text: "07b 篇 · 工具描述七条公式（逐条对照上面的描述打分）" })
  );
  for (const item of TOOL_CHECKLIST) {
    checklistCard.appendChild(el("br"));
    checklistCard.appendChild(document.createTextNode(item));
  }
  checklistCard.appendChild(el("br"));
  checklistCard.appendChild(
    el("span", {
      className: "note-muted",
      text: "这套描述很短——正因为它短，才更容易看出「哪句话是给模型的引导，哪句话是给 harness 的校验」。",
    })
  );
  frag.appendChild(checklistCard);

  out.replaceChildren(frag);
  out.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
