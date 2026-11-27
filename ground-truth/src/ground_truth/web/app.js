// Ground Truth — Live multi-agent noir interrogation game client.
// Pure DOM API construction; strictly communicates with /api/cases/* endpoints.

const TACTICS = [
  {
    id: "good_cop",
    label: "Good cop",
    icon: "assets/ui/44_icon-good-cop.webp",
    hint: "Builds trust and lowers guard so minor truths slip out.",
  },
  {
    id: "bad_cop",
    label: "Bad cop",
    icon: "assets/ui/45_icon-bad-cop.webp",
    hint: "Spikes stress and fear; hits harder once a suspect is rattled.",
  },
  {
    id: "bluff",
    label: "Bluff",
    icon: "assets/ui/46_icon-bluff.webp",
    hint: "Implies damning proof; sharpest when the suspect already doubts you.",
  },
  {
    id: "silence",
    label: "Silence",
    icon: "assets/ui/47_icon-silence.webp",
    hint: "Say nothing across the table; turns up the heat once stress rises.",
  },
];

const PORTRAIT_STATES = [
  "assets/characters/51_suspect-state-calm.webp",
  "assets/characters/52_suspect-state-nervous.webp",
  "assets/characters/53_suspect-state-broken.webp",
];

// Stock evidence images that carry baked red blood/lipstick so blue/neutral clues never clash.
const RED_BAKED_ASSETS = new Set([
  "assets/evidence/29_bloody-knife.webp",
  "assets/evidence/38_evidence-bag.webp",
  "assets/evidence/39_lipstick-cigarette.webp",
]);

for (const src of PORTRAIT_STATES) {
  const preload = new Image();
  preload.src = src;
}

const POLL_DELAYS_MS = [2000, 4000, 7000, 11000];

const state = {
  view: null,
  suspectId: null,
  tactic: "good_cop",
  selectedCards: [],
  accuseSelectedId: null,
  filterCurrentSuspect: true,
  dispatchExpanded: false,
  busy: false,
  pollTimer: null,
  speakTimer: null,
  audioCtx: null,
  rainGain: null,
  audioOn: false,
  boardObserver: null,
  activePortraitSlot: "a",
  activePortraitSrc: PORTRAIT_STATES[0],
  prevCardCount: 0,
  prevCredibility: 3,
  prevTranscriptLen: 0,
  prevProvenCount: 0,
  lastRetryAction: null,
};

const motionQuery = window.matchMedia?.("(prefers-reduced-motion: reduce)");
let reduceMotion = motionQuery?.matches ?? false;
motionQuery?.addEventListener?.("change", (ev) => {
  reduceMotion = ev.matches;
  syncTitleVideo($("#title")?.classList.contains("active") ? "title" : "other");
});

const $ = (sel) => document.querySelector(sel);

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "className") node.className = v;
    else if (k === "textContent") node.textContent = v;
    else if (k === "htmlFor") node.htmlFor = v;
    else node[k] = v;
  }
  for (const kid of kids) {
    if (kid !== null && kid !== undefined) node.append(kid);
  }
  return node;
}

function findCardNode(board, cardId) {
  if (!board || !cardId) return null;
  for (const node of board.querySelectorAll(".card")) {
    if (node.dataset.id === cardId) return node;
  }
  return null;
}

function shouldDesaturateEvidence(card) {
  return Boolean(card.image && card.accent !== "red" && RED_BAKED_ASSETS.has(card.image));
}

function formatClockMinute(minute) {
  const baseMin = 23 * 60 + Number(minute || 0);
  const hh = Math.floor((baseMin / 60) % 24);
  const mm = Math.floor(baseMin % 60);
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
}

function announce(text) {
  const live = $("#sr-announce");
  if (!live || !text) return;
  live.textContent = "";
  requestAnimationFrame(() => {
    live.textContent = text;
  });
}

function showAlert(message, retryFn = null, title = "Precinct desk notice") {
  const box = $("#global-alert");
  const ttl = $("#global-alert-title");
  const txt = $("#global-alert-text");
  const retryBtn = $("#global-alert-retry");
  if (!box || !txt) return;
  if (ttl) ttl.textContent = title;
  txt.textContent = message;
  state.lastRetryAction = retryFn;
  if (retryBtn) retryBtn.hidden = !retryFn;
  box.hidden = false;
  announce(`${title}: ${message}`);
}

function clearAlert() {
  const box = $("#global-alert");
  if (box) box.hidden = true;
  state.lastRetryAction = null;
}

function setStageStatus({ waiting = false, speaking = false, label = "" } = {}) {
  const stage = $("#stage");
  const pill = $("#stage-live-pill");
  if (!stage) return;
  stage.dataset.waiting = String(waiting);
  stage.dataset.speaking = String(speaking);
  if (pill) {
    if (label) {
      pill.textContent = label;
      pill.hidden = false;
    } else {
      pill.hidden = true;
    }
  }
}

function syncBusyControls() {
  const locked = state.busy;
  const active = state.view?.status === "active";
  const startBtn = $("#start-btn");
  if (startBtn) {
    startBtn.disabled = locked;
    startBtn.textContent = locked && $("#title")?.classList.contains("active")
      ? "Drafting case dossier…"
      : "Open new case";
  }
  const restartBtn = $("#restart-btn");
  if (restartBtn) restartBtn.disabled = locked;
  const accuseBtn = $("#accuse-btn");
  if (accuseBtn) accuseBtn.disabled = locked || !active;
  const askInput = $("#ask-input");
  const silent = state.tactic === "silence";
  if (askInput) {
    askInput.disabled = locked || !active || silent;
    askInput.placeholder = silent
      ? "Hold silence across the metal table…"
      : "Ask anything about the crime night…";
  }
  const askSubmit = $("#ask-submit");
  if (askSubmit) {
    askSubmit.disabled = locked || !active;
    askSubmit.textContent = locked && $("#room")?.classList.contains("active")
      ? "Waiting…"
      : (silent ? "Hold silence" : "Ask");
  }
  document.querySelectorAll("[data-go]").forEach((b) => {
    b.disabled = locked;
  });
  document.querySelectorAll("#quick-questions button").forEach((b) => {
    b.disabled = locked || !active;
  });
  document.querySelectorAll("#suspect-tabs button").forEach((b) => {
    b.disabled = locked;
  });
  document.querySelectorAll("#tactics input").forEach((inp) => {
    inp.disabled = locked || !active;
  });
  document.querySelectorAll("#board-cards .card").forEach((c) => {
    c.disabled = locked || !active;
  });
  updatePinActionBar();
}

function setBusy(busy, label = "") {
  state.busy = busy;
  const appEl = $("#app");
  if (appEl) appEl.setAttribute("aria-busy", String(busy));
  const bar = $("#thinking-bar");
  const txt = $("#thinking-text");
  if (bar && txt) {
    if (busy && label) {
      txt.textContent = label;
      bar.hidden = false;
    } else {
      bar.hidden = true;
    }
  }
  syncBusyControls();
}

// ---------- Seamless Procedural Web Audio Noir Rain Soundscape ----------
function buildCrossfadedRainBuffer(ctx) {
  const durationSec = 3;
  const length = ctx.sampleRate * durationSec;
  const fade = Math.floor(ctx.sampleRate * 0.25);
  const raw = new Float32Array(length + fade);
  let last = 0;
  for (let i = 0; i < raw.length; i++) {
    const w = Math.random() * 2 - 1;
    last = (last + 0.04 * w) / 1.04;
    raw[i] = last * 2.2;
  }
  const buf = ctx.createBuffer(1, length, ctx.sampleRate);
  const out = buf.getChannelData(0);
  for (let i = 0; i < length; i++) out[i] = raw[i];
  for (let i = 0; i < fade; i++) {
    const t = i / fade;
    out[i] = raw[i] * t + raw[length + i] * (1 - t);
  }
  return buf;
}

function syncAudioButtons() {
  const titleBtn = $("#audio-btn");
  const hudBtn = $("#hud-audio-btn");
  if (titleBtn) {
    titleBtn.setAttribute("aria-pressed", String(state.audioOn));
    const lbl = titleBtn.querySelector(".audio-lbl");
    if (lbl) lbl.textContent = state.audioOn ? "Rain audio: on" : "Rain audio: off";
  }
  if (hudBtn) {
    hudBtn.setAttribute("aria-pressed", String(state.audioOn));
    hudBtn.setAttribute("aria-label", state.audioOn ? "Mute rain audio" : "Play rain audio");
    hudBtn.title = state.audioOn ? "Rain audio: on" : "Rain audio: off";
  }
}

function toggleRainAudio() {
  if (!state.audioOn) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!state.audioCtx) {
      const ctx = new Ctx();
      const src = ctx.createBufferSource();
      src.buffer = buildCrossfadedRainBuffer(ctx);
      src.loop = true;
      const filter = ctx.createBiquadFilter();
      filter.type = "bandpass";
      filter.frequency.value = 1050;
      filter.Q.value = 0.7;
      const gain = ctx.createGain();
      gain.gain.setValueAtTime(0.0001, ctx.currentTime);
      gain.gain.linearRampToValueAtTime(0.075, ctx.currentTime + 0.25);
      src.connect(filter).connect(gain).connect(ctx.destination);
      src.start();
      state.audioCtx = ctx;
      state.rainGain = gain;
    } else {
      state.audioCtx.resume?.();
      if (state.rainGain) {
        const now = state.audioCtx.currentTime;
        state.rainGain.gain.cancelScheduledValues(now);
        state.rainGain.gain.setValueAtTime(Math.max(0.0001, state.rainGain.gain.value), now);
        state.rainGain.gain.linearRampToValueAtTime(0.075, now + 0.22);
      }
    }
    state.audioOn = true;
  } else {
    if (state.rainGain && state.audioCtx) {
      const now = state.audioCtx.currentTime;
      state.rainGain.gain.cancelScheduledValues(now);
      state.rainGain.gain.setValueAtTime(state.rainGain.gain.value, now);
      state.rainGain.gain.linearRampToValueAtTime(0.0001, now + 0.18);
      setTimeout(() => {
        if (!state.audioOn) state.audioCtx?.suspend?.();
      }, 210);
    }
    state.audioOn = false;
  }
  syncAudioButtons();
}

// ---------- API Client ----------
async function apiJson(path, options = {}) {
  const res = await fetch(path, {
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  let payload = null;
  try {
    payload = await res.json();
  } catch {
    payload = null;
  }
  if (!res.ok) {
    const raw = payload?.detail || `Request failed (${res.status})`;
    const err = new Error(raw);
    err.status = res.status;
    throw err;
  }
  return payload;
}

function friendlyError(err, actionHint) {
  const msg = err?.message || "Unexpected precinct line error.";
  if (err?.status === 429) return `${msg} Wait a few seconds, then try again.`;
  if (err?.status === 409) return `${msg} The dossier refreshed — retry your last move.`;
  if (err?.status === 502) return `${msg} ${actionHint}`;
  return `${msg} ${actionHint}`;
}

async function checkBackend() {
  const statusEl = $("#status");
  if (!statusEl) return;
  try {
    const [hz, rz] = await Promise.all([
      apiJson("/healthz"),
      apiJson("/readyz").catch(() => null),
    ]);
    if (hz?.status === "ok") {
      const model = rz?.model || "gemini-4-neon";
      statusEl.textContent = `Line is open · Live ${model} · Ready to open a case.`;
    } else {
      statusEl.textContent = "Precinct line is unhealthy — reload the page to reconnect.";
    }
  } catch {
    statusEl.textContent = "Cannot reach the precinct server — verify the service is running and reload.";
  }
}

// ---------- Navigation ----------
function syncTitleVideo(screenId) {
  const vid = $("#title-video");
  if (!vid) return;
  if (reduceMotion) {
    vid.removeAttribute("autoplay");
    vid.pause();
    return;
  }
  if (screenId === "title") vid.play?.().catch(() => {});
  else vid.pause();
}

function go(screenId, { focusCardId = null } = {}) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === screenId));
  syncTitleVideo(screenId);
  const showHud = screenId === "room" || screenId === "board" || screenId === "brief";
  const hud = $("#hud");
  if (hud) hud.hidden = !showHud;
  $("#nav-brief")?.setAttribute("aria-current", screenId === "brief" ? "page" : "false");
  $("#nav-room")?.setAttribute("aria-current", screenId === "room" ? "page" : "false");
  $("#nav-board")?.setAttribute("aria-current", screenId === "board" ? "page" : "false");
  if (screenId === "board") renderBoard(focusCardId);
  if (screenId === "room") renderRoom();
  if (screenId === "brief") renderBrief();
  const h = document.querySelector(`#${screenId} h1, #${screenId} h2`);
  if (h && !focusCardId) {
    h.tabIndex = -1;
    h.focus({ preventScroll: true });
  }
  if (!focusCardId) window.scrollTo(0, 0);
}

// ---------- Contextual Suggested Questions ----------
function buildSuggestedQuestions(view, suspect) {
  if (!view || !suspect) return [];
  const evCards = view.cards.filter((c) => c.kind === "evidence");
  const seenText = view.transcript
    .filter((t) => t.suspect_id === suspect.suspect_id && t.speaker === "You")
    .map((t) => t.text.toLowerCase())
    .join(" ");

  const suggestions = [];
  if (!seenText.includes("hour before") && !seenText.includes("where")) {
    suggestions.push(`Where exactly were you during the hour before ${view.victim} died?`);
  }
  for (const ev of evCards) {
    if (suggestions.length >= 3) break;
    if (!seenText.includes(ev.title.toLowerCase())) {
      suggestions.push(`Explain the ${ev.title} found at the scene.`);
    }
  }
  const latest = view.dispatches?.[view.dispatches.length - 1];
  if (suggestions.length < 3 && latest?.holding_cell_whisper) {
    suggestions.push("We heard talk from the holding cell. Want to revise your story?");
  }
  if (suggestions.length < 3) {
    suggestions.push(`What are you hiding from the precinct tonight, ${suspect.name.split(" ")[0]}?`);
  }
  if (suggestions.length < 3) {
    suggestions.push(`Did you see anyone else near ${view.setting} before midnight?`);
  }
  return suggestions.slice(0, 3);
}

// ---------- Portrait Dual-Layer Crossfade & Clean Flinch ----------
function setStagePortrait(portraitSrc, altText) {
  const imgA = $("#stage-img-a");
  const imgB = $("#stage-img-b");
  if (!imgA || !imgB) return;

  const curSlot = state.activePortraitSlot;
  const curImg = curSlot === "a" ? imgA : imgB;
  const nextImg = curSlot === "a" ? imgB : imgA;

  if (state.activePortraitSrc === portraitSrc) {
    curImg.alt = altText;
    return;
  }

  state.activePortraitSrc = portraitSrc;
  const swapNow = () => {
    nextImg.alt = altText;
    nextImg.removeAttribute("aria-hidden");
    curImg.setAttribute("aria-hidden", "true");
    nextImg.classList.add("is-visible");
    curImg.classList.remove("is-visible");
    state.activePortraitSlot = curSlot === "a" ? "b" : "a";
  };

  nextImg.onload = null;
  if (nextImg.getAttribute("src") === portraitSrc && nextImg.complete) {
    swapNow();
  } else {
    nextImg.onload = () => {
      nextImg.onload = null;
      swapNow();
    };
    nextImg.src = portraitSrc;
    if (nextImg.complete) {
      nextImg.onload = null;
      swapNow();
    }
  }
}

function triggerFlinch() {
  const stage = $("#stage");
  if (!stage || reduceMotion) return;
  stage.classList.remove("is-flinching");
  requestAnimationFrame(() => {
    stage.classList.add("is-flinching");
    const activeImg = stage.querySelector(".stage-photo.is-visible");
    if (activeImg) {
      activeImg.addEventListener(
        "animationend",
        () => stage.classList.remove("is-flinching"),
        { once: true }
      );
    } else {
      setTimeout(() => stage.classList.remove("is-flinching"), 340);
    }
  });
}

// ---------- Renderers ----------
function renderHud() {
  const v = state.view;
  if (!v) return;
  const caseLbl = $("#hud-case");
  if (caseLbl) caseLbl.textContent = `${v.title} · ${v.city}`;

  const pips = $("#cred-pips");
  const lostPip = v.credibility < state.prevCredibility;
  if (pips) {
    pips.replaceChildren(
      ...[0, 1, 2].map((i) => {
        const cls = "pip" + (i < v.credibility ? " on" : (lostPip && i === v.credibility ? " is-lost" : ""));
        return el("span", { className: cls });
      })
    );
  }
  state.prevCredibility = v.credibility;
  const credSr = $("#cred-sr");
  if (credSr) credSr.textContent = `${v.credibility} of 3`;

  const countEl = $("#card-count");
  if (countEl) {
    const newCount = v.cards.length;
    countEl.textContent = String(newCount);
    if (newCount > state.prevCardCount && state.prevCardCount > 0 && !reduceMotion) {
      countEl.classList.remove("is-bumped");
      requestAnimationFrame(() => {
        countEl.classList.add("is-bumped");
        countEl.addEventListener("animationend", () => countEl.classList.remove("is-bumped"), { once: true });
      });
    }
    state.prevCardCount = newCount;
  }
  syncBusyControls();
}

function renderBrief() {
  const v = state.view;
  if (!v) return;
  $("#brief-city").textContent = `${v.city} · Homicide · Night shift`;
  $("#brief-heading").textContent = v.title;
  $("#brief-victim").textContent = `Victim: ${v.victim}`;
  $("#brief-setting").textContent = `Scene: ${v.setting}`;

  $("#brief-suspects").replaceChildren(
    ...v.suspects.map((s) =>
      el(
        "li",
        {},
        el("img", { src: s.portrait, alt: "" }),
        el(
          "div",
          { className: "sus-copy" },
          el("strong", { textContent: s.name }),
          el("span", { className: "sus-role", textContent: s.role })
        )
      )
    )
  );

  const clues = v.cards.filter((c) => c.kind === "evidence");
  $("#brief-clues").replaceChildren(
    ...clues.map((c) => {
      const cls = c.accent ? `accent-${c.accent}` : "";
      const imgCls = shouldDesaturateEvidence(c) ? "force-grey" : "";
      return el(
        "li",
        { className: cls },
        c.image ? el("img", { src: c.image, className: imgCls, alt: "" }) : null,
        el("strong", { textContent: c.title }),
        el("p", { className: "clue-desc", textContent: c.text })
      );
    })
  );
  renderHud();
}

function renderDispatch() {
  const v = state.view;
  const banner = $("#dispatch-banner");
  if (!banner || !v) return;
  if (!v.dispatches || v.dispatches.length === 0) {
    banner.hidden = true;
    return;
  }
  const latest = v.dispatches[v.dispatches.length - 1];
  const isPhone = window.innerWidth <= 900;
  const collapsed = isPhone ? !state.dispatchExpanded : false;
  banner.className = "dispatch-banner" + (collapsed ? " is-collapsed" : "");
  if (latest.action_type === "inject_evidence" && latest.accent) {
    banner.classList.add("is-clue", `accent-${latest.accent}`);
  }
  const tagEl = $("#dispatch-tag");
  if (tagEl) tagEl.textContent = latest.action_type === "inject_evidence" ? "New evidence" : "Dispatch";
  $("#dispatch-title").textContent = latest.headline;
  $("#dispatch-detail").textContent = latest.detail;
  const whisperEl = $("#dispatch-whisper");
  if (whisperEl) {
    whisperEl.textContent = latest.holding_cell_whisper
      ? `Holding cell: “${latest.holding_cell_whisper}”`
      : "";
    whisperEl.hidden = !latest.holding_cell_whisper;
  }
  const tog = $("#dispatch-toggle");
  if (tog) {
    tog.hidden = !isPhone;
    tog.setAttribute("aria-expanded", String(!collapsed));
    tog.textContent = collapsed ? "Details" : "Hide";
  }

  const histWrap = $("#dispatch-history-wrap");
  const histList = $("#dispatch-history");
  const histCount = $("#dispatch-count");
  if (histWrap && histList && histCount) {
    histCount.textContent = String(v.dispatches.length);
    histWrap.hidden = v.dispatches.length <= 1;
    histList.replaceChildren(
      ...v.dispatches.map((d) =>
        el(
          "li",
          {},
          el("b", { textContent: `Turn ${d.turn} · ${d.headline}: ` }),
          d.detail + (d.holding_cell_whisper ? ` (Holding cell: “${d.holding_cell_whisper}”)` : "")
        )
      )
    );
  }
  banner.hidden = false;
}

function renderSuspectTabs(v) {
  const container = $("#suspect-tabs");
  if (!container) return;
  const existing = Array.from(container.querySelectorAll("button.tab"));
  const sameOrder =
    existing.length === v.suspects.length &&
    existing.every((btn, idx) => btn.dataset.sid === v.suspects[idx].suspect_id);

  if (sameOrder) {
    v.suspects.forEach((s, idx) => {
      const b = existing[idx];
      b.className = "tab" + (s.breaking ? " is-breaking" : "");
      b.setAttribute("aria-pressed", String(s.suspect_id === state.suspectId));
      b.disabled = state.busy;
      const pic = b.querySelector("img");
      if (pic && pic.getAttribute("src") !== s.portrait) pic.src = s.portrait;
      const pulseEl = b.querySelector(".tab-pulse");
      if (pulseEl) pulseEl.textContent = s.breaking ? "Breaking" : s.demeanor;
      const liesEl = b.querySelector(".tab-lies");
      if (liesEl) liesEl.textContent = `${s.proven_lies}/2 lies`;
    });
    return;
  }

  container.replaceChildren(
    ...v.suspects.map((s) => {
      const b = el(
        "button",
        { className: "tab" + (s.breaking ? " is-breaking" : ""), type: "button", disabled: state.busy },
        el(
          "div",
          { className: "tab-head" },
          el("img", { src: s.portrait, alt: "" }),
          el("span", { className: "tab-name", textContent: s.name })
        ),
        el(
          "div",
          { className: "tab-meta" },
          el("span", { className: "tab-pulse", textContent: s.breaking ? "Breaking" : s.demeanor }),
          el("span", { className: "tab-lies", textContent: `${s.proven_lies}/2 lies` })
        )
      );
      b.dataset.sid = s.suspect_id;
      b.setAttribute("aria-pressed", String(s.suspect_id === state.suspectId));
      b.onclick = () => {
        if (state.busy) return;
        state.suspectId = s.suspect_id;
        renderRoom();
      };
      return b;
    })
  );
}

function renderRoom({ animateNewest = false } = {}) {
  const v = state.view;
  if (!v) return;
  if (!state.suspectId || !v.suspects.some((s) => s.suspect_id === state.suspectId)) {
    state.suspectId = v.suspects[0]?.suspect_id || null;
  }

  renderSuspectTabs(v);

  const cur = v.suspects.find((s) => s.suspect_id === state.suspectId) || v.suspects[0];
  if (cur) {
    const portraitSrc = cur.portrait || PORTRAIT_STATES[0];
    setStagePortrait(portraitSrc, `${cur.name}, ${cur.role}`);
    $("#stage-name").textContent = cur.name;
    $("#stage-role").textContent = cur.role;

    const demeanorEl = $("#stage-demeanor");
    if (demeanorEl) demeanorEl.textContent = `Demeanor: ${cur.demeanor}`;
    const liesEl = $("#stage-lies");
    if (liesEl) {
      liesEl.textContent = `${cur.proven_lies}/2 lies proven`;
      liesEl.className = "metric-chip" + (cur.proven_lies > 0 ? " has-lies" : "");
    }

    const stage = $("#stage");
    stage.setAttribute("data-mood", cur.mood);
    const ratio = Math.max(0.08, Math.min(1, Number(cur.stress_ratio || 0)));
    stage.style.setProperty("--stress", String(ratio));
    stage.style.setProperty("--beat", `${(2.0 - 1.35 * ratio).toFixed(2)}s`);

    const meter = $("#stress-meter");
    if (meter) meter.setAttribute("aria-valuenow", String(Math.round(ratio * 100)));
    const notch = $("#meter-cap-notch");
    if (notch) notch.classList.toggle("is-unlocked", cur.proven_lies >= 2);
    const capLbl = $("#cap-label");
    if (capLbl) {
      capLbl.textContent = cur.breaking
        ? "Ready to accuse"
        : (cur.proven_lies >= 2 ? "Cap unlocked" : (cur.proven_lies === 1 ? "1/2 lies · Cap 95" : "Cap 60 · Pin 2 lies"));
    }
    $("#pulse-label").textContent = cur.breaking ? "Pulse: breaking" : cur.pulse;
  }

  const nameBySid = Object.fromEntries(v.suspects.map((s) => [s.suspect_id, s.name]));
  const visibleLog = state.filterCurrentSuspect && cur
    ? v.transcript.filter((t) => !t.suspect_id || t.suspect_id === cur.suspect_id)
    : v.transcript;

  const filterBtn = $("#log-filter-btn");
  if (filterBtn) {
    filterBtn.textContent = state.filterCurrentSuspect ? "Current suspect" : "All transcripts";
    filterBtn.setAttribute("aria-pressed", String(state.filterCurrentSuspect));
  }
  const scopeLbl = $("#log-scope-label");
  if (scopeLbl && cur) {
    scopeLbl.textContent = state.filterCurrentSuspect ? `Transcript · ${cur.name}` : "Transcript · All suspects";
  }

  const logEl = $("#log");
  const lastIdx = visibleLog.length - 1;
  logEl.replaceChildren(
    ...visibleLog.map((t, idx) => {
      const cls = t.speaker === "You" ? "you" : "them";
      const isFresh = animateNewest && idx >= lastIdx - 1;
      let header = t.speaker;
      if (cls === "you") {
        const targetName = t.suspect_id ? nameBySid[t.suspect_id] || t.suspect_id : "";
        const tac = t.tactic ? ` · ${t.tactic.replace("_", " ")}` : "";
        header = targetName ? `You → ${targetName}${tac}` : `You${tac}`;
      }
      const li = el(
        "li",
        { className: `line ${cls}${isFresh ? " is-fresh" : ""}` },
        el("span", { className: "line-who", textContent: header }),
        cls === "them" && t.mannerism ? el("span", { className: "mannerism", textContent: t.mannerism }) : null,
        el("span", { className: "said", textContent: t.text })
      );
      if (t.card_id) {
        const jumpBtn = el("button", {
          className: "noted-btn",
          type: "button",
          textContent: "Pinned to Evidence Board →",
        });
        jumpBtn.onclick = () => {
          if (!state.busy) go("board", { focusCardId: t.card_id });
        };
        li.append(jumpBtn);
      }
      return li;
    })
  );
  state.prevTranscriptLen = v.transcript.length;
  logEl.scrollTop = logEl.scrollHeight;

  renderQuickQuestions();
  renderDispatch();
  renderHud();
}

function renderTactics() {
  const wrap = $("#tactics");
  if (!wrap) return;
  wrap.replaceChildren(
    ...TACTICS.map((t) => {
      const input = el("input", {
        type: "radio",
        name: "tactic",
        value: t.id,
        id: `tac-${t.id}`,
        checked: t.id === state.tactic,
      });
      input.onchange = () => {
        state.tactic = t.id;
        updateTacticHint();
        renderQuickQuestions();
      };
      return el(
        "label",
        { className: "tactic", htmlFor: `tac-${t.id}`, title: t.hint },
        input,
        el("img", { src: t.icon, alt: "" }),
        el("span", { textContent: t.label })
      );
    })
  );
  updateTacticHint();
}

function updateTacticHint() {
  const hintEl = $("#tactic-hint");
  const cur = TACTICS.find((t) => t.id === state.tactic);
  if (hintEl && cur) hintEl.textContent = `${cur.label}: ${cur.hint}`;
}

function renderQuickQuestions() {
  const silent = state.tactic === "silence";
  const cur = state.view?.suspects.find((s) => s.suspect_id === state.suspectId) || state.view?.suspects[0];
  const items = silent ? ["Say nothing. Let the clock tick."] : buildSuggestedQuestions(state.view, cur);
  $("#quick-questions").replaceChildren(
    ...items.map((q) => {
      const btn = el("button", {
        className: "btn q",
        type: "button",
        textContent: q,
        disabled: state.busy || state.view?.status !== "active",
      });
      btn.onclick = () => submitInterrogation(silent ? "" : q);
      return btn;
    })
  );
  syncBusyControls();
}

// ---------- Evidence Board ----------
function updatePinActionBar() {
  const pinBtn = $("#pin-btn");
  const clearBtn = $("#clear-pin-btn");
  const slotsEl = $("#pin-slots");
  const v = state.view;
  const active = v?.status === "active";

  if (!v || !pinBtn || !slotsEl) return;

  const byId = Object.fromEntries(v.cards.map((c) => [c.card_id, c]));
  const chosen = state.selectedCards.map((id) => byId[id]).filter(Boolean);
  const hasStatement = chosen.some((c) => c.kind === "statement");
  const invalidPairKind = chosen.length === 2 && !hasStatement;

  if (clearBtn) clearBtn.hidden = chosen.length === 0 || state.busy;

  if (chosen.length === 0) {
    slotsEl.textContent = "Select one suspect statement and one contradicting card.";
  } else if (chosen.length === 1) {
    slotsEl.textContent = `Selected: ${chosen[0].title} — pick a second card to test.`;
  } else if (invalidPairKind) {
    slotsEl.replaceChildren(
      el("span", { textContent: `${chosen[0].title}  ×  ${chosen[1].title}` }),
      el("span", { className: "slot-warn", textContent: "Include at least one suspect statement to test a lie." })
    );
  } else {
    slotsEl.textContent = `Ready to test: ${chosen[0].title}  ×  ${chosen[1].title}`;
  }

  pinBtn.disabled = state.busy || !active || chosen.length !== 2 || invalidPairKind;
}

function drawStrings({ animateNewest = false } = {}) {
  const svg = $("#strings");
  const board = $("#board-cards");
  if (!svg || !board || !state.view) return;
  const box = board.getBoundingClientRect();
  if (box.width <= 0 || box.height <= 0) return;
  svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  const pinCenter = (id) => {
    const node = findCardNode(board, id);
    if (!node) return null;
    const r = node.getBoundingClientRect();
    return [r.left - box.left + r.width / 2, r.top - box.top - 1];
  };
  const pins = state.view.proven_pins || [];
  const paths = [];
  pins.forEach((pin, idx) => {
    const p = pinCenter(pin.card_a);
    const q = pinCenter(pin.card_b);
    if (!p || !q) return;
    // Slight catenary arch so string clears card bodies gracefully.
    const mx = (p[0] + q[0]) / 2;
    const my = (p[1] + q[1]) / 2 - Math.min(34, Math.hypot(q[0] - p[0], q[1] - p[1]) * 0.08);
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M${p[0]},${p[1]} Q${mx},${my} ${q[0]},${q[1]}`);
    if (animateNewest && idx === pins.length - 1 && !reduceMotion) {
      const approxLen = Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) * 1.15);
      path.style.setProperty("--len", String(approxLen));
      path.style.strokeDasharray = String(approxLen);
      path.style.strokeDashoffset = String(approxLen);
      path.classList.add("is-new");
    }
    paths.push(path);
  });
  svg.replaceChildren(...paths);
}

function updateCardSelectionInPlace(board) {
  for (const node of board.querySelectorAll(".card")) {
    node.setAttribute("aria-pressed", String(state.selectedCards.includes(node.dataset.id)));
  }
  updatePinActionBar();
}

function renderProvenList(v) {
  const sec = $("#proven-section");
  const list = $("#proven-list");
  if (!sec || !list) return;
  const pins = v.proven_pins || [];
  if (pins.length === 0) {
    sec.hidden = true;
    return;
  }
  const bySid = Object.fromEntries(v.suspects.map((s) => [s.suspect_id, s.name]));
  list.replaceChildren(
    ...pins.map((p) =>
      el(
        "li",
        {},
        el("strong", { textContent: `${bySid[p.liar_suspect_id] || p.liar_suspect_id}: ` }),
        p.explanation
      )
    )
  );
  sec.hidden = false;
}

function renderBoard(focusId = null, { animateNewPin = false } = {}) {
  const v = state.view;
  const board = $("#board-cards");
  const evWrap = $("#board-ev");
  const stWrap = $("#board-st");
  if (!v || !board || !evWrap || !stWrap) return;

  const evCards = v.cards.filter((c) => c.kind === "evidence");
  const stCards = v.cards.filter((c) => c.kind === "statement");
  const evCnt = $("#ev-count");
  const stCnt = $("#st-count");
  if (evCnt) evCnt.textContent = String(evCards.length);
  if (stCnt) stCnt.textContent = String(stCards.length);
  const stEmpty = $("#st-empty");
  if (stEmpty) stEmpty.hidden = stCards.length > 0;

  const buildCardNode = (card) => {
    const classes = ["card", card.kind === "evidence" ? "ev" : "st"];
    if (card.accent) classes.push(`accent-${card.accent}`);
    if (card.proven_lie) classes.push("lie");
    const btn = el("button", { className: classes.join(" "), type: "button" });
    btn.dataset.id = card.card_id;

    if (card.kind === "evidence") {
      if (card.image) {
        const pic = el("img", {
          className: shouldDesaturateEvidence(card) ? "force-grey" : "",
          src: card.image,
          alt: "",
        });
        pic.onload = () => drawStrings();
        btn.append(pic);
      }
      btn.append(
        el("strong", { textContent: card.title }),
        el("span", { className: "card-body", textContent: card.text })
      );
    } else {
      const head = el("div", { className: "card-head-row" });
      if (card.image) {
        const pic = el("img", { className: "face", src: card.image, alt: "" });
        pic.onload = () => drawStrings();
        head.append(pic);
      }
      head.append(el("strong", { textContent: card.title }));
      btn.append(head, el("span", { className: "card-body", textContent: `“${card.text}”` }));
    }

    if (card.proven_lie) {
      const stampCls = "lie-stamp" + (animateNewPin ? " is-fresh" : "");
      btn.append(el("span", { className: stampCls, textContent: "Lie" }));
    }
    btn.setAttribute("aria-pressed", String(state.selectedCards.includes(card.card_id)));
    btn.onclick = () => {
      if (state.busy || state.view?.status !== "active") return;
      const sel = state.selectedCards;
      if (sel.includes(card.card_id)) sel.splice(sel.indexOf(card.card_id), 1);
      else {
        sel.push(card.card_id);
        if (sel.length > 2) sel.shift();
      }
      updateCardSelectionInPlace(board);
    };
    return btn;
  };

  evWrap.replaceChildren(...evCards.map(buildCardNode));
  stWrap.replaceChildren(...stCards.map(buildCardNode));

  renderProvenList(v);
  syncBusyControls();
  if (focusId) {
    const target = findCardNode(board, focusId);
    if (target) {
      target.classList.add("is-highlighted");
      target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
      target.focus({ preventScroll: true });
      setTimeout(() => target.classList.remove("is-highlighted"), 1800);
    }
  }
  drawStrings({ animateNewest: animateNewPin });
  requestAnimationFrame(() => drawStrings({ animateNewest: animateNewPin }));
  renderHud();
}

function renderEnding() {
  const v = state.view;
  if (!v) return;
  const won = v.status === "won";
  const stampEl = $("#end-stamp");
  if (stampEl) {
    stampEl.textContent = won ? "Case closed · Confession recorded" : "Case gone cold";
    stampEl.className = "end-stamp mono" + (won ? " is-won" : "");
  }
  const endText = document.querySelector(".end-text");
  if (endText) endText.classList.toggle("is-confession", won);

  $("#end-heading").textContent = v.ending_title || (won ? "Confession" : "Unsolved");

  const reactionEl = $("#end-reaction");
  if (reactionEl) {
    if (won && v.final_reaction) {
      reactionEl.textContent = v.final_reaction;
      reactionEl.hidden = false;
    } else {
      reactionEl.hidden = true;
    }
  }
  $("#end-body").textContent = won ? (v.confession || v.ending_body) : v.ending_body;

  const endImg = $("#end-img");
  endImg.src = won
    ? "assets/ui/50_confession-splash.webp"
    : "assets/characters/12_detective-walking-to-skyline.webp";
  endImg.alt = won
    ? "Suspect slumped over the interrogation table under a harsh bulb"
    : "Detective walking away into the rain";

  const card = $("#end-scorecard");
  if (card) {
    const metrics = [
      ["Verdict", won ? "Solved" : "Cold"],
      ["Turns", String(v.turn_count)],
      ["Proven lies", String((v.proven_pins || []).length)],
      ["Credibility", `${v.credibility}/3`],
    ];
    card.replaceChildren(
      ...metrics.map(([k, val]) => el("div", {}, el("dt", { textContent: k }), el("dd", { textContent: val })))
    );
  }

  const nameBySid = Object.fromEntries(v.suspects.map((s) => [s.suspect_id, s.name]));
  $("#timeline").replaceChildren(
    ...(v.revealed_timeline || []).map((evt) => {
      const actorLabels = (evt.actors || []).map((a) => nameBySid[a] || a).join(", ");
      const involvesCulprit = Boolean(v.revealed_culprit_id && (evt.actors || []).includes(v.revealed_culprit_id));
      return el(
        "li",
        { className: involvesCulprit ? "is-culprit-beat" : "" },
        el("span", { className: "tl-time", textContent: formatClockMinute(evt.minute) }),
        el(
          "div",
          {},
          el("strong", { textContent: `${evt.location}${actorLabels ? ` (${actorLabels})` : ""}` }),
          ` — ${evt.action}`
        )
      );
    })
  );

  const secrets = v.revealed_secrets || {};
  $("#secrets-list").replaceChildren(
    ...v.suspects.map((s) => {
      const isKiller = s.suspect_id === v.revealed_culprit_id;
      return el(
        "li",
        { className: isKiller ? "is-killer" : "" },
        el("img", { src: s.portrait, alt: "" }),
        el(
          "div",
          {},
          el("strong", { textContent: isKiller ? `${s.name} · Culprit` : s.name }),
          el("div", { className: "sec-text", textContent: secrets[s.suspect_id] || "No secret recorded." })
        )
      );
    })
  );
  go("end");
}

// ---------- Game Actions ----------
function scheduleDispatchPoll(step = 0) {
  clearTimeout(state.pollTimer);
  if (!state.view || state.view.status !== "active" || step >= POLL_DELAYS_MS.length) return;
  const cid = state.view.case_id;
  const knownDispatches = state.view.dispatches.length;
  const knownCards = state.view.cards.length;
  state.pollTimer = setTimeout(async () => {
    if (state.busy || !state.view || state.view.case_id !== cid || state.view.status !== "active") return;
    try {
      const fresh = await apiJson(`/api/cases/${encodeURIComponent(cid)}`);
      if (state.busy || !state.view || state.view.case_id !== cid || state.view.status !== "active") return;
      if (fresh.dispatches.length !== knownDispatches || fresh.cards.length !== knownCards) {
        state.view = fresh;
        renderDispatch();
        renderHud();
        if ($("#room")?.classList.contains("active")) renderRoom();
        if ($("#board")?.classList.contains("active")) renderBoard();
        const newest = fresh.dispatches[fresh.dispatches.length - 1];
        if (newest) announce(`New dispatch: ${newest.headline}. ${newest.detail}`);
        return;
      }
    } catch {
      // Background poll failure is non-fatal.
    }
    scheduleDispatchPoll(step + 1);
  }, POLL_DELAYS_MS[step]);
}

async function openNewCase() {
  if (state.busy) return;
  clearAlert();
  setBusy(true, "Case Architect is drafting a new crime night…");
  const statusEl = $("#status");
  if (statusEl) statusEl.textContent = "Case Architect is drafting a new crime night…";
  try {
    state.view = await apiJson("/api/cases", { method: "POST", body: JSON.stringify({}) });
    state.suspectId = state.view.suspects[0]?.suspect_id || null;
    state.selectedCards = [];
    state.dispatchExpanded = false;
    state.prevCardCount = state.view.cards.length;
    state.prevCredibility = state.view.credibility;
    state.prevTranscriptLen = 0;
    state.prevProvenCount = 0;
    const verdictEl = $("#verdict");
    if (verdictEl) {
      verdictEl.textContent = "";
      verdictEl.hidden = true;
    }
    go("brief");
    announce(`New case opened: ${state.view.title} in ${state.view.city}.`);
  } catch (err) {
    const msg = friendlyError(err, "Click Retry to request a fresh case dossier.");
    if (statusEl) statusEl.textContent = msg;
    showAlert(msg, () => openNewCase(), "Case generation interrupted");
  } finally {
    setBusy(false);
  }
}

async function submitInterrogation(questionText, inputToClear = null) {
  if (state.busy || !state.view || state.view.status !== "active" || !state.suspectId) return;
  clearAlert();
  clearTimeout(state.speakTimer);
  const cur = state.view.suspects.find((s) => s.suspect_id === state.suspectId);
  const who = cur ? cur.name : "Suspect";

  setBusy(true, `${who} is weighing their answer…`);
  setStageStatus({ waiting: true, speaking: false, label: "Listening…" });

  // Append an immediate inline waiting cue inside the transcript so feedback sits where the reply lands.
  const logEl = $("#log");
  let pendingRow = null;
  if (logEl) {
    pendingRow = el(
      "li",
      { className: "line pending is-fresh" },
      el("span", { className: "line-who", textContent: who }),
      el("span", { className: "said" }, el("span", { className: "thinking-dot" }), "Weighing their answer…")
    );
    logEl.append(pendingRow);
    logEl.scrollTop = logEl.scrollHeight;
  }

  try {
    const updated = await apiJson(`/api/cases/${encodeURIComponent(state.view.case_id)}/interrogate`, {
      method: "POST",
      body: JSON.stringify({
        suspect_id: state.suspectId,
        tactic: state.tactic,
        question: questionText,
      }),
    });
    if (inputToClear) inputToClear.value = "";
    state.view = updated;
    if (state.tactic === "bad_cop" || state.tactic === "bluff") triggerFlinch();
    renderRoom({ animateNewest: true });
    setStageStatus({ waiting: false, speaking: true, label: "Speaking" });
    state.speakTimer = setTimeout(() => setStageStatus({ waiting: false, speaking: false, label: "" }), 2400);
    const lastLine = updated.transcript[updated.transcript.length - 1];
    if (lastLine) announce(`${lastLine.speaker} says: ${lastLine.text}`);
    scheduleDispatchPoll(0);
  } catch (err) {
    pendingRow?.remove();
    setStageStatus({ waiting: false, speaking: false, label: "" });
    const msg = friendlyError(err, "Click Retry to ask again, or try a different tactic.");
    showAlert(msg, () => submitInterrogation(questionText, inputToClear), "Interrogation interrupted");
    if (logEl) {
      logEl.append(
        el(
          "li",
          { className: "line sys is-fresh" },
          el("span", { className: "line-who", textContent: "Desk sergeant" }),
          el("span", { className: "said", textContent: msg })
        )
      );
      logEl.scrollTop = logEl.scrollHeight;
    }
  } finally {
    setBusy(false);
  }
}

async function submitPin() {
  if (state.busy || !state.view || state.view.status !== "active" || state.selectedCards.length !== 2) return;
  clearAlert();
  const [cardA, cardB] = state.selectedCards;
  const verdictEl = $("#verdict");
  verdictEl.hidden = false;
  verdictEl.className = "verdict";
  verdictEl.textContent = "Contradiction Checker reviewing the hidden timeline…";
  setBusy(true, "Contradiction Checker verifying pinned cards…");
  try {
    const prevCred = state.view.credibility;
    const updated = await apiJson(`/api/cases/${encodeURIComponent(state.view.case_id)}/pin`, {
      method: "POST",
      body: JSON.stringify({ card_a: cardA, card_b: cardB }),
    });
    state.selectedCards = [];
    state.view = updated;
    const v = updated.verdict;
    const newlyProven = (updated.proven_pins?.length || 0) > state.prevProvenCount;
    state.prevProvenCount = updated.proven_pins?.length || 0;

    if (v) {
      const cls = v.duplicate ? "dup" : (v.valid ? "good" : "bad");
      const tagText = v.duplicate
        ? "Already tested"
        : (v.valid ? "Proven lie" : `Not a contradiction · −1 credibility (${updated.credibility}/3 left)`);
      verdictEl.className = `verdict ${cls}`;
      verdictEl.replaceChildren(
        el("span", { className: "verdict-tag", textContent: tagText }),
        el("span", { textContent: `Checker: ${v.explanation}` })
      );
      verdictEl.hidden = false;
      announce(`${tagText}. ${v.explanation}`);
    } else if (updated.credibility < prevCred) {
      announce(`Credibility dropped to ${updated.credibility} of 3.`);
    }

    if (updated.status !== "active") {
      renderEnding();
      return;
    }
    renderBoard(null, { animateNewPin: newlyProven });
  } catch (err) {
    const msg = friendlyError(err, "Reselect your two cards and press Pin contradiction to retry.");
    verdictEl.className = "verdict bad";
    verdictEl.textContent = msg;
    verdictEl.hidden = false;
    showAlert(msg, () => {
      state.selectedCards = [cardA, cardB];
      updateCardSelectionInPlace($("#board-cards"));
      submitPin();
    }, "Checker unavailable");
  } finally {
    setBusy(false);
    if (state.view?.status === "active" && $("#board")?.classList.contains("active")) {
      renderBoard();
    }
  }
}

async function submitAccusation(suspectId) {
  if (state.busy || !state.view || state.view.status !== "active") return;
  clearAlert();
  clearTimeout(state.pollTimer);
  setBusy(true, "Presenting accusation and recording statement…");
  try {
    state.view = await apiJson(`/api/cases/${encodeURIComponent(state.view.case_id)}/accuse`, {
      method: "POST",
      body: JSON.stringify({ suspect_id: suspectId }),
    });
    renderEnding();
    announce(`Case ended: ${state.view.ending_title}`);
  } catch (err) {
    const msg = friendlyError(err, "Click Retry to present your accusation again.");
    showAlert(msg, () => submitAccusation(suspectId), "Accusation failed");
  } finally {
    setBusy(false);
  }
}

// ---------- Accusation Dialog (2-step safe confirm) ----------
function openAccuseDialog() {
  if (state.busy || !state.view || state.view.status !== "active") return;
  const dlg = $("#accuse-dlg");
  const confirmBtn = $("#accuse-confirm");
  const warnEl = $("#accuse-warn");
  state.accuseSelectedId = null;
  if (confirmBtn) confirmBtn.disabled = true;
  if (warnEl) warnEl.hidden = true;

  const optsWrap = $("#accuse-opts");
  const syncSelection = () => {
    const chosen = state.view.suspects.find((s) => s.suspect_id === state.accuseSelectedId);
    optsWrap.querySelectorAll("button.tab").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.sid === state.accuseSelectedId));
    });
    if (confirmBtn) {
      confirmBtn.disabled = !chosen;
      confirmBtn.textContent = chosen ? `Accuse ${chosen.name.split(" ")[0]}` : "Confirm accusation";
    }
    if (warnEl) {
      if (!chosen) {
        warnEl.hidden = true;
      } else if (chosen.breaking) {
        warnEl.className = "accuse-warn mono is-ready";
        warnEl.textContent = `${chosen.name} is at Breaking point (${chosen.proven_lies}/2 lies proven). Ready for final accusation.`;
        warnEl.hidden = false;
      } else {
        warnEl.className = "accuse-warn mono";
        warnEl.textContent = `Warning: ${chosen.name} is NOT at Breaking point (${chosen.proven_lies}/2 lies proven). Accusing now ends the case.`;
        warnEl.hidden = false;
      }
    }
  };

  optsWrap.replaceChildren(
    ...state.view.suspects.map((s) => {
      const b = el(
        "button",
        { className: "tab" + (s.breaking ? " is-breaking" : ""), type: "button" },
        el("div", { className: "tab-head" }, el("img", { src: s.portrait, alt: "" }), el("span", { className: "tab-name", textContent: s.name })),
        el("div", { className: "tab-meta" }, el("span", { textContent: s.breaking ? "Breaking" : s.demeanor }), el("span", { textContent: `${s.proven_lies}/2 lies` }))
      );
      b.dataset.sid = s.suspect_id;
      b.setAttribute("aria-pressed", "false");
      b.onclick = () => {
        state.accuseSelectedId = s.suspect_id;
        syncSelection();
      };
      return b;
    })
  );
  dlg.showModal();
}

// ---------- Wiring ----------
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-go]");
  if (btn && state.view && !state.busy) go(btn.dataset.go);
});

$("#global-alert-close")?.addEventListener("click", clearAlert);
$("#global-alert-retry")?.addEventListener("click", () => {
  const fn = state.lastRetryAction;
  clearAlert();
  if (fn) fn();
});
$("#start-btn")?.addEventListener("click", openNewCase);
$("#restart-btn")?.addEventListener("click", () => {
  if (state.busy) return;
  clearTimeout(state.pollTimer);
  go("title");
  openNewCase();
});
$("#review-board-btn")?.addEventListener("click", () => {
  if (!state.busy && state.view) go("board");
});
$("#pin-btn")?.addEventListener("click", submitPin);
$("#clear-pin-btn")?.addEventListener("click", () => {
  state.selectedCards = [];
  updateCardSelectionInPlace($("#board-cards"));
});
$("#audio-btn")?.addEventListener("click", toggleRainAudio);
$("#hud-audio-btn")?.addEventListener("click", toggleRainAudio);

$("#dispatch-toggle")?.addEventListener("click", () => {
  state.dispatchExpanded = !state.dispatchExpanded;
  renderDispatch();
});

$("#log-filter-btn")?.addEventListener("click", () => {
  state.filterCurrentSuspect = !state.filterCurrentSuspect;
  renderRoom();
});

$("#ask-form")?.addEventListener("submit", (e) => {
  e.preventDefault();
  if (state.busy) return;
  if (state.tactic === "silence") {
    submitInterrogation("");
    return;
  }
  const input = $("#ask-input");
  const text = input.value.trim();
  if (!text) {
    input.focus();
    announce("Enter a question or pick one of the suggested lines.");
    return;
  }
  submitInterrogation(text, input);
});

$("#accuse-btn")?.addEventListener("click", openAccuseDialog);
$("#accuse-confirm")?.addEventListener("click", () => {
  const sid = state.accuseSelectedId;
  if (!sid) return;
  $("#accuse-dlg")?.close();
  submitAccusation(sid);
});
$("#accuse-dlg")?.addEventListener("click", (e) => {
  if (e.target === $("#accuse-dlg")) $("#accuse-dlg").close();
});

// Keyboard arrow navigation for suspect tabs & Escape to clear board selections.
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && $("#board")?.classList.contains("active") && state.selectedCards.length > 0) {
    state.selectedCards = [];
    updateCardSelectionInPlace($("#board-cards"));
  }
  const activeTab = document.activeElement?.closest?.("#suspect-tabs button.tab");
  if (activeTab && (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "ArrowRight" || e.key === "ArrowLeft")) {
    const tabs = Array.from(document.querySelectorAll("#suspect-tabs button.tab"));
    const idx = tabs.indexOf(activeTab);
    if (idx !== -1 && tabs.length > 1) {
      e.preventDefault();
      const dir = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(idx + dir + tabs.length) % tabs.length];
      next.focus();
      next.click();
    }
  }
});

window.addEventListener("resize", () => {
  if ($("#board")?.classList.contains("active")) drawStrings();
  if ($("#room")?.classList.contains("active")) renderDispatch();
});

const boardEl = $("#board-cards");
if (boardEl && typeof ResizeObserver !== "undefined") {
  state.boardObserver = new ResizeObserver(() => {
    if ($("#board")?.classList.contains("active")) drawStrings();
  });
  state.boardObserver.observe(boardEl);
}
document.fonts?.ready?.then(() => {
  if ($("#board")?.classList.contains("active")) drawStrings();
});

syncAudioButtons();
syncTitleVideo("title");
renderTactics();
checkBackend();
