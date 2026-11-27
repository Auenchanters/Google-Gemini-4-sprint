// Ground Truth — Live multi-agent noir interrogation game client.
// Pure DOM API construction; strictly communicates with /api/cases/* endpoints.

const TACTICS = [
  {
    id: "good_cop",
    label: "Good cop",
    icon: "assets/ui/44_icon-good-cop.webp",
    hint: "Good cop: builds trust and lowers guard so minor truths slip out.",
  },
  {
    id: "bad_cop",
    label: "Bad cop",
    icon: "assets/ui/45_icon-bad-cop.webp",
    hint: "Bad cop: spikes stress and fear; hits harder once a suspect is rattled.",
  },
  {
    id: "bluff",
    label: "Bluff",
    icon: "assets/ui/46_icon-bluff.webp",
    hint: "Bluff: implies damning proof; sharpest when the suspect already doubts you.",
  },
  {
    id: "silence",
    label: "Silence",
    icon: "assets/ui/47_icon-silence.webp",
    hint: "Silence: say nothing across the table; turns up the heat once stress rises.",
  },
];

const PORTRAIT_STATES = [
  "assets/characters/51_suspect-state-calm.webp",
  "assets/characters/52_suspect-state-nervous.webp",
  "assets/characters/53_suspect-state-broken.webp",
];

// Preload reactive portrait states so mood swaps are instantaneous.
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
  filterCurrentSuspect: true,
  busy: false,
  pollTimer: null,
  audioCtx: null,
  rainGain: null,
  audioOn: false,
  boardObserver: null,
};

const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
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

function announce(text) {
  const live = $("#sr-announce");
  if (!live || !text) return;
  live.textContent = "";
  requestAnimationFrame(() => {
    live.textContent = text;
  });
}

function showAlert(message) {
  const box = $("#global-alert");
  const txt = $("#global-alert-text");
  if (!box || !txt) return;
  txt.textContent = message;
  box.hidden = false;
  announce(message);
}

function clearAlert() {
  const box = $("#global-alert");
  if (box) box.hidden = true;
}

function syncBusyControls() {
  const locked = state.busy;
  const active = state.view?.status === "active";
  const startBtn = $("#start-btn");
  if (startBtn) startBtn.disabled = locked;
  const restartBtn = $("#restart-btn");
  if (restartBtn) restartBtn.disabled = locked;
  const accuseBtn = $("#accuse-btn");
  if (accuseBtn) accuseBtn.disabled = locked || !active;
  const askInput = $("#ask-input");
  if (askInput) askInput.disabled = locked || !active;
  const askSubmit = $("#ask-submit");
  if (askSubmit) askSubmit.disabled = locked || !active;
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
  const pinBtn = $("#pin-btn");
  if (pinBtn) pinBtn.disabled = locked || !active || state.selectedCards.length !== 2;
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
  for (let i = 0; i < length; i++) {
    out[i] = raw[i];
  }
  // Crossfade tail into head so the loop seam is completely click-free.
  for (let i = 0; i < fade; i++) {
    const t = i / fade;
    out[i] = raw[i] * t + raw[length + i] * (1 - t);
  }
  return buf;
}

function toggleRainAudio() {
  const btn = $("#audio-btn");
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
  if (btn) {
    btn.textContent = state.audioOn ? "Rain audio: on" : "Rain audio: off";
    btn.setAttribute("aria-pressed", String(state.audioOn));
  }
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
    const msg = payload?.detail || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return payload;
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
      statusEl.textContent = `Line is open · Model: ${model}. Ready to open a case.`;
    } else {
      statusEl.textContent = "Precinct line unhealthy.";
    }
  } catch {
    statusEl.textContent = "Cannot reach the backend.";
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

function go(screenId) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === screenId));
  syncTitleVideo(screenId);
  const showHud = screenId === "room" || screenId === "board" || screenId === "brief";
  const hud = $("#hud");
  if (hud) hud.hidden = !showHud;
  $("#nav-brief")?.setAttribute("aria-current", screenId === "brief" ? "page" : "false");
  $("#nav-room")?.setAttribute("aria-current", screenId === "room" ? "page" : "false");
  $("#nav-board")?.setAttribute("aria-current", screenId === "board" ? "page" : "false");
  if (screenId === "board") renderBoard();
  if (screenId === "room") renderRoom();
  if (screenId === "brief") renderBrief();
  const h = document.querySelector(`#${screenId} h1, #${screenId} h2`);
  if (h) {
    h.tabIndex = -1;
    h.focus({ preventScroll: true });
  }
  window.scrollTo(0, 0);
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

// ---------- Renderers ----------
function renderHud() {
  const v = state.view;
  if (!v) return;
  const caseLbl = $("#hud-case");
  if (caseLbl) caseLbl.textContent = `${v.title} · ${v.city}`;
  const pips = $("#cred-pips");
  if (pips) {
    pips.replaceChildren(
      ...[0, 1, 2].map((i) => el("span", { className: "pip" + (i < v.credibility ? " on" : "") }))
    );
  }
  $("#cred-wrap")?.setAttribute("aria-label", `Credibility ${v.credibility} of 3`);
  const count = $("#card-count");
  if (count) count.textContent = String(v.cards.length);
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
        el("strong", { textContent: s.name }),
        el("span", { className: "type", textContent: s.role })
      )
    )
  );

  const clues = v.cards.filter((c) => c.kind === "evidence");
  $("#brief-clues").replaceChildren(
    ...clues.map((c) => {
      const cls = c.accent ? `accent-${c.accent}` : "";
      return el(
        "li",
        { className: cls },
        c.image ? el("img", { src: c.image, alt: "" }) : null,
        el("strong", { textContent: c.title }),
        el("div", { className: "type", textContent: c.text })
      );
    })
  );
  renderHud();
}

function triggerFlinch() {
  const stage = $("#stage");
  if (!stage || reduceMotion) return;
  stage.classList.remove("flinch");
  void stage.offsetWidth;
  stage.classList.add("flinch");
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
  banner.className = "dispatch-banner";
  if (latest.action_type === "inject_evidence" && latest.accent) {
    banner.classList.add("is-clue", `accent-${latest.accent}`);
  }
  $("#dispatch-title").textContent = `Dispatch: ${latest.headline}`;
  $("#dispatch-detail").textContent = latest.detail;
  $("#dispatch-whisper").textContent = latest.holding_cell_whisper
    ? `Holding cell: “${latest.holding_cell_whisper}”`
    : "";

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
    // Update in place so keyboard focus stays intact.
    v.suspects.forEach((s, idx) => {
      const b = existing[idx];
      b.className = "tab" + (s.breaking ? " is-breaking" : "");
      b.setAttribute("aria-pressed", String(s.suspect_id === state.suspectId));
      b.disabled = state.busy;
      const pic = b.querySelector("img");
      if (pic && pic.getAttribute("src") !== s.portrait) pic.src = s.portrait;
      const pulseEl = b.querySelector(".tab-pulse");
      if (pulseEl) pulseEl.textContent = s.breaking ? "Breaking!" : `${s.demeanor} · ${s.pulse.replace("Pulse: ", "")}`;
      const liesEl = b.querySelector(".tab-lies");
      if (liesEl) liesEl.textContent = `${s.proven_lies}/2 lies proven`;
    });
    return;
  }

  container.replaceChildren(
    ...v.suspects.map((s) => {
      const b = el(
        "button",
        { className: "tab" + (s.breaking ? " is-breaking" : ""), type: "button", disabled: state.busy },
        el("img", { src: s.portrait, alt: "" }),
        el("span", { textContent: s.name }),
        el("small", {
          className: "tab-pulse",
          textContent: s.breaking ? "Breaking!" : `${s.demeanor} · ${s.pulse.replace("Pulse: ", "")}`,
        }),
        el("small", { className: "tab-lies", textContent: `${s.proven_lies}/2 lies proven` })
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

function renderRoom() {
  const v = state.view;
  if (!v) return;
  if (!state.suspectId || !v.suspects.some((s) => s.suspect_id === state.suspectId)) {
    state.suspectId = v.suspects[0]?.suspect_id || null;
  }

  renderSuspectTabs(v);

  const cur = v.suspects.find((s) => s.suspect_id === state.suspectId) || v.suspects[0];
  if (cur) {
    const stageImg = $("#stage-img");
    const portraitSrc = cur.portrait || PORTRAIT_STATES[0];
    if (stageImg.getAttribute("src") !== portraitSrc) {
      stageImg.classList.add("is-switching");
      stageImg.src = portraitSrc;
      setTimeout(() => stageImg.classList.remove("is-switching"), 160);
    }
    stageImg.alt = `${cur.name}, ${cur.role}`;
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
    stage.style.setProperty("--stress", String(cur.stress_ratio));

    const pulse = $("#pulse");
    pulse.style.setProperty("--s", String(cur.stress_ratio));
    pulse.style.setProperty("--beat", `${(1.8 - 1.4 * cur.stress_ratio).toFixed(2)}s`);
    $("#pulse-label").textContent = cur.breaking ? "Pulse: breaking — ready to accuse" : cur.pulse;
  }

  const nameBySid = Object.fromEntries(v.suspects.map((s) => [s.suspect_id, s.name]));
  const visibleLog = state.filterCurrentSuspect && cur
    ? v.transcript.filter((t) => !t.suspect_id || t.suspect_id === cur.suspect_id)
    : v.transcript;

  const filterBtn = $("#log-filter-btn");
  if (filterBtn) {
    filterBtn.textContent = state.filterCurrentSuspect ? "Showing: current suspect" : "Showing: all transcripts";
    filterBtn.setAttribute("aria-pressed", String(state.filterCurrentSuspect));
  }
  const scopeLbl = $("#log-scope-label");
  if (scopeLbl && cur) {
    scopeLbl.textContent = state.filterCurrentSuspect ? `Transcript · ${cur.name}` : "Transcript · All suspects";
  }

  const logEl = $("#log");
  logEl.replaceChildren(
    ...visibleLog.map((t) => {
      const cls = t.speaker === "You" ? "you" : "them";
      const text = t.mannerism ? `${t.mannerism} ${t.text}` : t.text;
      let header = t.speaker;
      if (cls === "you") {
        const targetName = t.suspect_id ? nameBySid[t.suspect_id] || t.suspect_id : "";
        const tac = t.tactic ? ` (${t.tactic.replace("_", " ")})` : "";
        header = targetName ? `You → ${targetName}${tac}` : `You${tac}`;
      }
      const li = el(
        "li",
        { className: `line ${cls}` },
        el("b", { textContent: header }),
        el("span", { className: "said", textContent: text })
      );
      if (t.card_id) {
        li.append(el("em", { className: "noted", textContent: "Pinned to evidence board" }));
      }
      return li;
    })
  );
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
  if (hintEl && cur) hintEl.textContent = cur.hint;
}

function renderQuickQuestions() {
  const silent = state.tactic === "silence";
  const form = $("#ask-form");
  if (form) form.hidden = silent;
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

function drawStrings() {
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
    return [r.left - box.left + r.width / 2, r.top - box.top + 2];
  };
  const paths = [];
  for (const pin of state.view.proven_pins || []) {
    const p = pinCenter(pin.card_a);
    const q = pinCenter(pin.card_b);
    if (!p || !q) continue;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M${p[0]},${p[1]} L${q[0]},${q[1]}`);
    paths.push(path);
  }
  svg.replaceChildren(...paths);
}

function updateCardSelectionInPlace(board) {
  for (const node of board.querySelectorAll(".card")) {
    node.setAttribute("aria-pressed", String(state.selectedCards.includes(node.dataset.id)));
  }
  syncBusyControls();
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

function renderBoard(focusId) {
  const v = state.view;
  const board = $("#board-cards");
  if (!v || !board) return;

  const existing = Array.from(board.querySelectorAll(".card"));
  const sameCards =
    existing.length === v.cards.length &&
    existing.every((n, i) => n.dataset.id === v.cards[i].card_id && n.classList.contains("lie") === Boolean(v.cards[i].proven_lie));

  if (sameCards) {
    updateCardSelectionInPlace(board);
    renderProvenList(v);
    drawStrings();
    renderHud();
    return;
  }

  existing.forEach((n) => n.remove());
  for (const card of v.cards) {
    const classes = ["card", card.kind === "evidence" ? "ev" : ""];
    if (card.accent) classes.push(`accent-${card.accent}`);
    if (card.proven_lie) classes.push("lie");
    const btn = el("button", { className: classes.filter(Boolean).join(" "), type: "button" });
    btn.dataset.id = card.card_id;
    if (card.image) {
      const pic = el("img", {
        className: card.kind === "statement" ? "face" : "",
        src: card.image,
        alt: "",
      });
      pic.onload = drawStrings;
      btn.append(pic);
    }
    btn.append(
      el("strong", { textContent: card.title }),
      el("span", { className: "type", textContent: card.kind === "evidence" ? card.text : `“${card.text}”` })
    );
    if (card.proven_lie) {
      btn.append(el("span", { className: "lie-stamp", textContent: "Lie" }));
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
    board.append(btn);
  }

  renderProvenList(v);
  syncBusyControls();
  if (focusId) findCardNode(board, focusId)?.focus();
  drawStrings();
  requestAnimationFrame(drawStrings);
  renderHud();
}

function renderEnding() {
  const v = state.view;
  if (!v) return;
  const won = v.status === "won";
  $("#end-stamp").textContent = won ? "Case closed" : "Case gone cold";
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
      return el(
        "li",
        {},
        el("b", { textContent: `+${evt.minute}m · ${evt.location}${actorLabels ? ` (${actorLabels})` : ""}` }),
        ` — ${evt.action}`
      );
    })
  );

  const secrets = v.revealed_secrets || {};
  $("#secrets-list").replaceChildren(
    ...v.suspects.map((s) =>
      el(
        "li",
        {},
        el("img", { src: s.portrait, alt: "" }),
        el(
          "div",
          {},
          el("b", {
            textContent: s.suspect_id === v.revealed_culprit_id ? `${s.name} (Killer)` : s.name,
          }),
          el("div", { textContent: secrets[s.suspect_id] || "No secret recorded." })
        )
      )
    )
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
    $("#verdict").textContent = "";
    go("brief");
    announce(`New case opened: ${state.view.title} in ${state.view.city}.`);
  } catch (err) {
    const msg = err.message || "Could not create a new case.";
    if (statusEl) statusEl.textContent = msg;
    showAlert(msg);
  } finally {
    setBusy(false);
  }
}

async function submitInterrogation(questionText, inputToClear = null) {
  if (state.busy || !state.view || state.view.status !== "active" || !state.suspectId) return;
  clearAlert();
  const cur = state.view.suspects.find((s) => s.suspect_id === state.suspectId);
  const who = cur ? cur.name : "Suspect";
  setBusy(true, `${who} is considering their answer…`);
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
    renderRoom();
    const lastLine = updated.transcript[updated.transcript.length - 1];
    if (lastLine) announce(`${lastLine.speaker} says: ${lastLine.text}`);
    scheduleDispatchPoll(0);
  } catch (err) {
    const msg = err.message || "Interrogation request failed.";
    showAlert(msg);
    const logEl = $("#log");
    if (logEl) {
      logEl.append(
        el("li", { className: "line sys" }, el("b", { textContent: "Desk sergeant" }), el("span", { className: "said", textContent: msg }))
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
  verdictEl.className = "verdict type";
  verdictEl.textContent = "Contradiction Checker reviewing the hidden timeline…";
  setBusy(true, "Contradiction Checker verifying pinned cards…");
  try {
    const updated = await apiJson(`/api/cases/${encodeURIComponent(state.view.case_id)}/pin`, {
      method: "POST",
      body: JSON.stringify({ card_a: cardA, card_b: cardB }),
    });
    state.selectedCards = [];
    state.view = updated;
    const v = updated.verdict;
    if (v) {
      const cls = v.duplicate ? "dup" : (v.valid ? "good" : "bad");
      verdictEl.className = `verdict type ${cls}`;
      verdictEl.textContent = `Checker: ${v.explanation}`;
      announce(verdictEl.textContent);
    }
    if (updated.status !== "active") {
      renderEnding();
      return;
    }
    renderBoard();
  } catch (err) {
    const msg = err.message || "Could not verify pinned cards.";
    verdictEl.className = "verdict type bad";
    verdictEl.textContent = msg;
    showAlert(msg);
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
    showAlert(err.message || "Could not record the accusation right now.");
  } finally {
    setBusy(false);
  }
}

// ---------- Wiring ----------
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-go]");
  if (btn && state.view && !state.busy) go(btn.dataset.go);
});

$("#global-alert-close")?.addEventListener("click", clearAlert);
$("#start-btn")?.addEventListener("click", openNewCase);
$("#restart-btn")?.addEventListener("click", () => {
  if (state.busy) return;
  clearTimeout(state.pollTimer);
  go("title");
  openNewCase();
});
$("#pin-btn")?.addEventListener("click", submitPin);
$("#audio-btn")?.addEventListener("click", toggleRainAudio);

$("#log-filter-btn")?.addEventListener("click", () => {
  state.filterCurrentSuspect = !state.filterCurrentSuspect;
  renderRoom();
});

$("#ask-form")?.addEventListener("submit", (e) => {
  e.preventDefault();
  if (state.busy) return;
  const input = $("#ask-input");
  const text = input.value.trim();
  if (!text) return;
  submitInterrogation(text, input);
});

$("#accuse-btn")?.addEventListener("click", () => {
  if (state.busy || !state.view || state.view.status !== "active") return;
  const dlg = $("#accuse-dlg");
  $("#accuse-opts").replaceChildren(
    ...state.view.suspects.map((s) => {
      const b = el(
        "button",
        { className: "tab" + (s.breaking ? " is-breaking" : ""), type: "button" },
        el("img", { src: s.portrait, alt: "" }),
        el("span", { textContent: s.name }),
        el("small", { textContent: `${s.proven_lies}/2 lies · ${s.breaking ? "Breaking" : s.pulse}` })
      );
      b.onclick = () => {
        dlg.close();
        submitAccusation(s.suspect_id);
      };
      return b;
    })
  );
  dlg.showModal();
});

window.addEventListener("resize", () => {
  if ($("#board")?.classList.contains("active")) drawStrings();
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

syncTitleVideo("title");
renderTactics();
checkBackend();
