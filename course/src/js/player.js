/* ============================================================
   player.js —— rAF 时钟回放引擎（真实异步 Promise + 实时变速 + 批处理拖动）
   ============================================================ */

function stopPlayback(completed = false) {
  if (store.player.rafId !== null) {
    cancelAnimationFrame(store.player.rafId);
    store.player.rafId = null;
  }
  store.player.session += 1;
  store.player.animating = false;
  const resolve = store.player.resolvePlayback;
  store.player.resolvePlayback = null;
  if (resolve) resolve({ completed });
}

function playerUI() {
  const total = store.player.evs.length;
  const has = total > 0;
  const playBtn = $("#pb-play");
  if (playBtn) {
    playBtn.disabled = !has;
    playBtn.textContent = store.player.animating ? "⏸" : "▶";
    playBtn.setAttribute("aria-label", store.player.animating ? "暂停" : "播放");
  }
  const scrubDisabled = !has || store.busy;
  ["pb-start", "pb-prev", "pb-next", "pb-end"].forEach((id) => {
    const btn = $("#" + id);
    if (btn) btn.disabled = scrubDisabled;
  });
  const scrub = $("#scrub");
  if (scrub) {
    scrub.disabled = scrubDisabled;
    scrub.max = String(total);
    scrub.value = String(store.player.shown);
  }
  const speedSel = $("#pb-speed");
  if (speedSel) speedSel.disabled = !has;
  const expMd = $("#btn-export-md");
  const expJson = $("#btn-export-json");
  if (expMd) expMd.disabled = !has;
  if (expJson) expJson.disabled = !has;
  const timeEl = $("#p-time");
  if (timeEl) timeEl.textContent = `${store.player.shown}/${total}`;
}

function showEvent(index) {
  const ev = store.player.evs[index];
  if (!ev) return;
  appendEventNode(ev);
  applyStats(ev);
  flushStatsDOM();
  store.player.shown = index + 1;
  const scrub = $("#scrub");
  if (scrub) scrub.value = String(store.player.shown);
  const timeEl = $("#p-time");
  if (timeEl) timeEl.textContent = `${store.player.shown}/${store.player.evs.length}`;
  syncDiagram(ev);
  renderSpark();
}

function animateFrom(start) {
  /* 回放引擎 v3（架构重构版）：rAF 时钟驱动 + 真实 Promise 生命周期 + 实时变速。
     不用任何定时器——页面被遮挡/节流时 rAF 停转、动画暂停；
     切回前台时按流逝时间 dt * store.speed 自动追赶，且播中改倍速即时生效。 */
  stopPlayback(false);
  const evs = store.player.evs;
  if (start >= evs.length) {
    playerUI();
    return Promise.resolve({ completed: true });
  }

  // 预计算原始基准时间线（不锁定倍速，帧循环内按实时 store.speed 推进虚拟时钟）
  const timeline = new Array(evs.length);
  let acc = 0;
  for (let i = 0; i < evs.length; i++) {
    timeline[i] = acc;
    acc += EVENT_DELAYS[evs[i].kind] || 200;
  }
  const base = timeline[start];
  const sid = store.player.session;

  return new Promise((resolve) => {
    store.player.animating = true;
    store.player.resolvePlayback = resolve;
    playerUI();

    let cursor = start;
    let lastNow = performance.now();
    let virtualElapsed = 0;

    const step = (now) => {
      if (sid !== store.player.session) return;
      const dt = Math.max(0, now - lastNow);
      lastNow = now;
      virtualElapsed += dt * store.speed;

      while (cursor < evs.length && timeline[cursor] - base <= virtualElapsed) {
        showEvent(cursor++);
      }
      if (cursor < evs.length) {
        store.player.rafId = requestAnimationFrame(step);
      } else {
        store.player.rafId = null;
        store.player.animating = false;
        store.player.resolvePlayback = null;
        playerUI();
        resolve({ completed: true });
      }
    };

    store.player.rafId = requestAnimationFrame(step);
  });
}

function scrubTo(targetCount) {
  const evs = store.player.evs;
  const n = Math.max(0, Math.min(targetCount, evs.length));
  stopPlayback(false);
  resetStatsModel();

  const stream = getStreamEl();
  const frag = document.createDocumentFragment();
  let lastWm = null;
  for (let i = 0; i < n; i++) {
    const ev = evs[i];
    frag.appendChild(buildEventNode(ev));
    applyStats(ev);
    if (ev.kind === "watermark") lastWm = ev;
  }

  if (stream) {
    stream.replaceChildren(frag);
    stream.scrollTop = stream.scrollHeight;
  }
  flushStatsDOM();
  if (lastWm) {
    setWatermark(lastWm.tokens, lastWm.budget);
  } else {
    const fill = $("#wm-fill");
    const text = $("#wm-text");
    if (fill) {
      fill.style.width = "0%";
      fill.style.backgroundColor = "#5bb56d";
    }
    if (text) text.textContent = "水位 ~0 tok";
  }

  store.player.shown = n;
  syncDiagram(n > 0 ? evs[n - 1] : null);
  renderSpark();
  playerUI();
}

async function runWith(invoke, opts) {
  if (store.busy || !store.api.run) return;
  store.busy = true;
  document.body.classList.add("busy");
  let completed = false;
  try {
    stopPlayback(false);
    openInspector(false);
    setPlayerEvents([]);
    store.player.shown = 0;
    store.inspectorCache = null;
    store.lastRunName = (opts && opts.name) || null;
    store.buffer.length = 0;
    resetStats();
    clearStream();
    syncDiagram(null);
    renderSpark();
    playerUI();

    try {
      invoke();
    } catch (e) {
      appendEventNode({ kind: "jserror", text: "Python 执行出错：" + (e.message || e) });
    }

    setPlayerEvents(store.buffer.slice());
    playerUI();
    const result = await animateFrom(0);
    completed = Boolean(result && result.completed);
  } finally {
    store.busy = false;
    document.body.classList.remove("busy");
    playerUI();
  }

  if (completed && opts && opts.openInspector) {
    openInspector(true);
  }
}
