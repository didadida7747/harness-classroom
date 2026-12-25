/* ============================================================
   store.js —— 集中式前端状态容器（杜绝全局散落与跨剧本泄漏）
   ============================================================ */

const store = {
  api: {},
  busy: false,
  buffer: [],
  speed: 1,
  lastRunName: null,
  inspectorCache: null,
  stats: {
    turn: 0,
    call: 0,
    deny: 0,
    compact: 0,
    trunc: 0,
  },
  player: {
    evs: [],
    watermarks: [],
    shown: 0,
    session: 0,
    animating: false,
    rafId: null,
    resolvePlayback: null,
  },
};

function resetStatsModel() {
  store.stats.turn = 0;
  store.stats.call = 0;
  store.stats.deny = 0;
  store.stats.compact = 0;
  store.stats.trunc = 0;
}

function setPlayerEvents(events) {
  store.player.evs = events;
  store.player.watermarks = [];
  for (let i = 0; i < events.length; i++) {
    const ev = events[i];
    if (ev.kind === "watermark") {
      store.player.watermarks.push({
        idx: i,
        tokens: ev.tokens,
        budget: ev.budget,
      });
    }
  }
}
