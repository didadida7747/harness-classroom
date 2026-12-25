/* ============================================================
   main.js —— 路由导航、统一重置、无障碍快捷键与启动入口
   ============================================================ */

const copyTimers = new WeakMap();
const INTERACTIVE_TAGS = new Set(["INPUT", "SELECT", "TEXTAREA", "BUTTON", "SUMMARY", "A"]);

function navTo(id, updateHash = true) {
  const target = document.getElementById(id);
  if (!target || !target.classList.contains("chapter")) return;
  $$(".chapter").forEach((sec) => sec.classList.toggle("active", sec.id === id));
  $$("nav a[data-nav]").forEach((link) => {
    const active = link.getAttribute("href") === `#${id}`;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  const content = $("#content");
  if (content) content.scrollTop = 0;
  if (updateHash && location.hash !== `#${id}`) {
    location.hash = id;
  }
}

function initNavigation() {
  $$("nav a[data-nav]").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      navTo(link.getAttribute("href").slice(1));
    });
  });
  window.addEventListener("hashchange", () => {
    const id = location.hash.slice(1);
    if (id) navTo(id, false);
  });
  const initialId = location.hash.slice(1);
  if (initialId && document.getElementById(initialId)) {
    navTo(initialId, false);
  }
}

function clearStreamView() {
  stopPlayback(false);
  clearStream();
  resetStats();
  store.player.shown = 0;
  syncDiagram(null);
  renderSpark();
  playerUI();
}

function resetSandbox() {
  if (!store.api.reset) return;
  stopPlayback(false);
  store.api.reset(false);
  setPlayerEvents([]);
  store.player.shown = 0;
  store.lastRunName = null;
  store.inspectorCache = null;
  openInspector(false);
  clearStream();
  resetStats();
  syncDiagram(null);
  renderSpark();
  playerUI();

  appendEventNode({
    kind: "scenario",
    name: "沙箱已重置",
    mode: "—",
    max_turns: "—",
    limit: "—",
    budget: "—",
  });
  const stream = getStreamEl();
  if (stream) {
    stream.prepend(
      el("div", {
        className: "stream-empty",
        text: "沙箱已重新播种：notes.md / todo.md / deploy.log（report.md 已移除）",
      })
    );
  }
}

function flashCopyButton(btn, label) {
  const prev = copyTimers.get(btn);
  if (prev) clearTimeout(prev);
  btn.textContent = label;
  const tid = setTimeout(() => {
    btn.textContent = "复制脚本";
    copyTimers.delete(btn);
  }, 1600);
  copyTimers.set(btn, tid);
}

function bindEvents() {
  // 剧本按钮
  $$(".btn-script").forEach((btn) => {
    if (!btn.dataset.scenario) return;
    btn.addEventListener("click", () => {
      runWith(() => store.api.run(btn.dataset.scenario), {
        openInspector: Boolean(btn.dataset.openInspector),
        name: btn.dataset.scenario,
      });
    });
  });

  // 自由配比台
  const customBtn = $("#btn-custom");
  if (customBtn) {
    customBtn.addEventListener("click", () => {
      runWith(
        () => store.api.custom(
          $("#knob-mode").value,
          Number($("#knob-turns").value),
          Number($("#knob-limit").value),
          Number($("#knob-budget").value)
        ),
        { name: "custom" }
      );
    });
  }
  [
    ["#knob-turns", "#knob-turns-v"],
    ["#knob-limit", "#knob-limit-v"],
    ["#knob-budget", "#knob-budget-v"],
  ].forEach(([inputSel, outSel]) => {
    const input = $(inputSel);
    const out = $(outSel);
    if (input && out) {
      input.addEventListener("input", (e) => {
        out.textContent = e.target.value;
      });
    }
  });

  // 步进播放器控件
  $("#pb-play").addEventListener("click", () => {
    if (!store.player.evs.length) return;
    if (store.player.animating) {
      stopPlayback(false);
      playerUI();
    } else {
      if (store.player.shown >= store.player.evs.length) scrubTo(0);
      animateFrom(store.player.shown);
    }
  });
  $("#pb-start").addEventListener("click", () => scrubTo(0));
  $("#pb-prev").addEventListener("click", () => scrubTo(store.player.shown - 1));
  $("#pb-next").addEventListener("click", () => scrubTo(store.player.shown + 1));
  $("#pb-end").addEventListener("click", () => scrubTo(store.player.evs.length));
  $("#scrub").addEventListener("input", (e) => scrubTo(Number(e.target.value)));
  $("#pb-speed").addEventListener("change", (e) => {
    const nextSpeed = Number(e.target.value);
    if (nextSpeed > 0) store.speed = nextSpeed;
  });

  // 权限门沙盘 & API 直调
  $("#btn-direct").addEventListener("click", runDirect);
  $("#direct-expr").addEventListener("keydown", (e) => {
    if (e.key === "Enter") runDirect();
  });
  $$(".chips button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = $("#direct-expr");
      if (input) input.value = btn.dataset.expr || "";
      runDirect();
    });
  });
  $$(".btn-probe").forEach((btn) => {
    btn.addEventListener("click", () => runProbe(btn.dataset.probe || ""));
  });

  // 提示词 / 工具描述体检表
  $$("[data-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.action === "prompt") showPrompt();
      else if (btn.dataset.action === "toolsheet") showToolSheet();
    });
  });

  // 右侧工具栏
  $("#btn-inspector").addEventListener("click", () => {
    const panel = $("#inspector");
    if (!panel) return;
    if (!panel.hidden) {
      openInspector(false);
      return;
    }
    if (!store.player.evs.length) {
      panel.hidden = false;
      panel.replaceChildren(
        el("div", {
          className: "ins-empty",
          text: "还没有运行记录——先点一个剧本按钮，跑完再来透视。",
        })
      );
      return;
    }
    openInspector(true);
  });
  $("#btn-clear").addEventListener("click", clearStreamView);
  $("#btn-reset").addEventListener("click", resetSandbox);
  $("#btn-export-md").addEventListener("click", () => exportTrace(false));
  $("#btn-export-json").addEventListener("click", () => exportTrace(true));

  // 窄屏抽屉切换
  const drawerToggle = $("#drawer-toggle");
  if (drawerToggle) {
    drawerToggle.addEventListener("click", () => {
      const lab = $("#lab");
      if (!lab) return;
      const isOpen = lab.classList.toggle("open");
      drawerToggle.setAttribute("aria-expanded", String(isOpen));
    });
  }

  // 口播脚本一键复制（防连点定时器叠加 + 失败反馈）
  $$(".btn-copy").forEach((btn) => {
    btn.addEventListener("click", () => {
      const vo = btn.parentElement && btn.parentElement.querySelector(".vo");
      if (!vo) return;
      const text = vo.textContent || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard
          .writeText(text)
          .then(() => flashCopyButton(btn, "已复制 ✓"))
          .catch(() => flashCopyButton(btn, "复制失败"));
      } else {
        const ta = el("textarea", { text });
        document.body.appendChild(ta);
        ta.select();
        let ok = false;
        try {
          ok = document.execCommand("copy");
        } catch (e) {
          ok = false;
        }
        ta.remove();
        flashCopyButton(btn, ok ? "已复制 ✓" : "复制失败");
      }
    });
  });

  // 键盘快捷键（空格播放/暂停，←→ 逐帧；严格避开输入控件、链接、折叠头与组合键）
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const target = e.target;
    if (
      target &&
      (INTERACTIVE_TAGS.has(target.tagName) || target.isContentEditable)
    ) {
      return;
    }
    if (!store.player.evs.length) return;
    if (e.code === "Space") {
      e.preventDefault();
      $("#pb-play").click();
    } else if (e.key === "ArrowLeft" && !store.busy) {
      e.preventDefault();
      scrubTo(store.player.shown - 1);
    } else if (e.key === "ArrowRight" && !store.busy) {
      e.preventDefault();
      scrubTo(store.player.shown + 1);
    }
  });
}

document.body.classList.remove("busy");
initNavigation();
bindEvents();
boot();
