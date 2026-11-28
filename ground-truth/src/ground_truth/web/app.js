// Ground Truth — Live multi-agent noir interrogation game client (Studio v2).
// Pure DOM API construction; strictly communicates with /api/cases/* endpoints.
// Features: Web Audio subway-pass & room-tone soundscape (ZERO rain static), Emil Kowalski
// GPU-only motion, ambient rain-on-glass canvas, typewriter replies, and Studio <video> cutscenes.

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

const RED_BAKED_ASSETS = new Set([
  "assets/evidence/29_bloody-knife.webp",
  "assets/evidence/38_evidence-bag.webp",
  "assets/evidence/39_lipstick-cigarette.webp",
]);

const CUTSCENES = {
  intro: {
    src: "assets/video/intro.mp4",
    poster: "assets/video/intro_poster.jpg",
    tag: "Act I · The Crime Night",
    caption: "Midnight in a rain-soaked city. Three suspects. One hidden timeline.",
  },
  twist: {
    src: "assets/video/twist.mp4",
    poster: "assets/video/twist_poster.jpg",
    tag: "Precinct Dispatch",
    caption: "Beneath the room, a train shakes the lamp — fresh evidence just arrived.",
  },
  confession: {
    src: "assets/video/confession.mp4",
    poster: "assets/video/confession_poster.jpg",
    tag: "Case Closed",
    caption: "Cornered by proven lies, the alibi collapses under the steel lamp.",
  },
  wrong_suspect: {
    src: "assets/video/wrong_suspect.mp4",
    poster: "assets/video/wrong_suspect_poster.jpg",
    tag: "Case Gone Cold",
    caption: "The wrong accusation walks the culprit back into the rain.",
  },
};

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
  typeTimer: null,
  subwayTimer: null,
  subwayVisualTimer: null,
  audioCtx: null,
  masterGain: null,
  roomGain: null,
  audioOn: false,
  introPlayed: false,
  cutsceneActive: false,
  cutsceneCleanup: null,
  boardObserver: null,
  activePortraitSlot: "a",
  activePortraitSrc: PORTRAIT_STATES[0],
  prevCardCount: 0,
  prevCredibility: 3,
  prevTranscriptLen: 0,
  prevProvenCount: 0,
  prevDispatchCount: 0,
  prevStressBySuspect: {},
  lastRetryAction: null,
};

const motionQuery = window.matchMedia?.("(prefers-reduced-motion: reduce)");
let reduceMotion = motionQuery?.matches ?? false;
motionQuery?.addEventListener?.("change", (ev) => {
  reduceMotion = ev.matches;
  const activeId = document.querySelector(".screen.active")?.id || "title";
  syncBackgroundVideos(activeId);
  syncAmbientRainCanvas();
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
  document.querySelectorAll("[data-go]").forEach((b) => { b.disabled = locked; });
  document.querySelectorAll("#quick-questions button").forEach((b) => { b.disabled = locked || !active; });
  document.querySelectorAll("#suspect-tabs button").forEach((b) => { b.disabled = locked; });
  document.querySelectorAll("#tactics input").forEach((inp) => { inp.disabled = locked || !active; });
  document.querySelectorAll("#board-cards .card").forEach((c) => { c.disabled = locked || !active; });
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

// ---------- Subway Motif & Quiet Precinct Room Tone (Web Audio, ZERO rain static) ----------
function ensureAudioGraph() {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (state.audioCtx) return state.audioCtx;

  const ctx = new Ctx();
  const master = ctx.createGain();
  master.gain.setValueAtTime(0.0001, ctx.currentTime);
  master.connect(ctx.destination);

  // 1. Quiet dark concrete room tone: ultra-soft low-passed air (35-135 Hz) + faint 60 Hz ballast hum
  const roomGain = ctx.createGain();
  roomGain.gain.value = 0.042;
  roomGain.connect(master);

  const dur = 4;
  const len = ctx.sampleRate * dur;
  const fadeN = Math.floor(ctx.sampleRate * 0.35);
  const raw = new Float32Array(len + fadeN);
  let lp1 = 0;
  let lp2 = 0;
  for (let i = 0; i < raw.length; i++) {
    const w = Math.random() * 2 - 1;
    // Double low-pass integrator -> smooth deep air, zero static hiss
    lp1 = lp1 * 0.965 + w * 0.035;
    lp2 = lp2 * 0.965 + lp1 * 0.035;
    raw[i] = lp2 * 9.0;
  }
  const airBuf = ctx.createBuffer(1, len, ctx.sampleRate);
  const ch = airBuf.getChannelData(0);
  for (let i = 0; i < len; i++) ch[i] = raw[i];
  for (let i = 0; i < fadeN; i++) {
    const k = i / fadeN;
    ch[i] = raw[i] * k + raw[len + i] * (1 - k);
  }
  const airSrc = ctx.createBufferSource();
  airSrc.buffer = airBuf;
  airSrc.loop = true;
  const airLP = ctx.createBiquadFilter();
  airLP.type = "lowpass";
  airLP.frequency.value = 135;
  airLP.Q.value = 0.7;
  const airHP = ctx.createBiquadFilter();
  airHP.type = "highpass";
  airHP.frequency.value = 34;
  airSrc.connect(airHP).connect(airLP).connect(roomGain);
  airSrc.start();

  // Subtle 60 Hz + 120 Hz overhead fixture transformer hum
  const hum1 = ctx.createOscillator();
  hum1.type = "sine";
  hum1.frequency.value = 58.5;
  const hum2 = ctx.createOscillator();
  hum2.type = "sine";
  hum2.frequency.value = 117.0;
  const humGain = ctx.createGain();
  humGain.gain.value = 0.065;
  hum1.connect(humGain);
  hum2.connect(humGain);
  humGain.connect(roomGain);
  hum1.start();
  hum2.start();

  state.audioCtx = ctx;
  state.masterGain = master;
  state.roomGain = roomGain;
  return ctx;
}

function triggerLampSubwaySway() {
  const room = $("#room");
  if (!room || reduceMotion) return;
  room.classList.remove("is-subway-passing");
  requestAnimationFrame(() => {
    room.classList.add("is-subway-passing");
    clearTimeout(state.subwayVisualTimer);
    state.subwayVisualTimer = setTimeout(() => {
      room.classList.remove("is-subway-passing");
    }, 4500);
  });
}

function playSubwayPass() {
  // Always sway the lamp visually when a train passes beneath the precinct
  triggerLampSubwaySway();
  if (!state.audioOn || !state.audioCtx || !state.masterGain) return;

  const ctx = state.audioCtx;
  const now = ctx.currentTime + 0.04;
  const dur = 6.2;
  const peakT = now + dur * 0.52;

  const bus = ctx.createGain();
  bus.gain.setValueAtTime(0.0001, now);
  bus.gain.exponentialRampToValueAtTime(0.26, peakT);
  bus.gain.exponentialRampToValueAtTime(0.0001, now + dur);

  // Subtle stereo pan L -> R (or R -> L)
  let dest = state.masterGain;
  if (typeof ctx.createStereoPanner === "function") {
    const pan = ctx.createStereoPanner();
    const dir = Math.random() < 0.5 ? 1 : -1;
    pan.pan.setValueAtTime(-0.65 * dir, now);
    pan.pan.linearRampToValueAtTime(0.65 * dir, now + dur);
    bus.connect(pan).connect(state.masterGain);
    dest = pan;
  } else {
    bus.connect(dest);
  }

  // 1. Deep tunnel sub-rumble (smooth brown noise through resonant low-pass + sub sine Doppler)
  const nLen = Math.floor(ctx.sampleRate * dur);
  const nBuf = ctx.createBuffer(1, nLen, ctx.sampleRate);
  const nd = nBuf.getChannelData(0);
  let acc = 0;
  for (let i = 0; i < nLen; i++) {
    acc = (acc + 0.032 * (Math.random() * 2 - 1)) / 1.032;
    nd[i] = acc * 2.4;
  }
  const rumbleSrc = ctx.createBufferSource();
  rumbleSrc.buffer = nBuf;
  const rumbleFilter = ctx.createBiquadFilter();
  rumbleFilter.type = "bandpass";
  rumbleFilter.Q.value = 1.1;
  rumbleFilter.frequency.setValueAtTime(68, now);
  rumbleFilter.frequency.exponentialRampToValueAtTime(195, peakT - 0.15);
  rumbleFilter.frequency.exponentialRampToValueAtTime(52, now + dur);
  rumbleSrc.connect(rumbleFilter).connect(bus);
  rumbleSrc.start(now);
  rumbleSrc.stop(now + dur + 0.05);

  // 2. Doppler traction motor hum (glides down in pitch as the train passes)
  const motor = ctx.createOscillator();
  motor.type = "triangle";
  motor.frequency.setValueAtTime(74, now);
  motor.frequency.linearRampToValueAtTime(84, peakT - 0.25);
  motor.frequency.exponentialRampToValueAtTime(49, now + dur);
  const motorLP = ctx.createBiquadFilter();
  motorLP.type = "lowpass";
  motorLP.frequency.value = 160;
  const motorGain = ctx.createGain();
  motorGain.gain.value = 0.22;
  motor.connect(motorLP).connect(motorGain).connect(bus);
  motor.start(now);
  motor.stop(now + dur + 0.05);

  // 3. Rhythmic steel rail-joint double clacks ("da-dum ... da-dum")
  let ct = 0.65;
  while (ct < dur - 0.7) {
    const u = ct / dur;
    const step = 0.31 - 0.10 * Math.exp(-(((u - 0.52) / 0.24) ** 2));
    const locAmt = 0.06 + 0.22 * Math.sin(Math.PI * u);
    for (const [off, f0] of [[0, 235], [0.075, 192]]) {
      const t0 = now + ct + off;
      const osc = ctx.createOscillator();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(f0, t0);
      osc.frequency.exponentialRampToValueAtTime(72, t0 + 0.042);
      const g = ctx.createGain();
      g.gain.setValueAtTime(locAmt, t0);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.048);
      osc.connect(g).connect(bus);
      osc.start(t0);
      osc.stop(t0 + 0.055);
    }
    ct += step;
  }

  // 4. Short distant metallic flange brake squeal on deceleration
  if (Math.random() < 0.75) {
    const sq0 = now + dur * 0.63;
    const sqDur = 1.15;
    const sq = ctx.createOscillator();
    sq.type = "sine";
    sq.frequency.setValueAtTime(2420, sq0);
    sq.frequency.exponentialRampToValueAtTime(1980, sq0 + sqDur);
    const sqG = ctx.createGain();
    sqG.gain.setValueAtTime(0.0001, sq0);
    sqG.gain.linearRampToValueAtTime(0.022, sq0 + sqDur * 0.4);
    sqG.gain.exponentialRampToValueAtTime(0.0001, sq0 + sqDur);
    sq.connect(sqG).connect(bus);
    sq.start(sq0);
    sq.stop(sq0 + sqDur + 0.04);
  }
}

function scheduleNextSubway(firstShort = false) {
  clearTimeout(state.subwayTimer);
  // Randomized 40 to 120 seconds between passing trains (first trigger sooner so player experiences it)
  const delayMs = firstShort
    ? 9000 + Math.random() * 7000
    : (40 + Math.random() * 80) * 1000;
  state.subwayTimer = setTimeout(() => {
    if (!state.cutsceneActive) playSubwayPass();
    scheduleNextSubway(false);
  }, delayMs);
}

// Crisp small UI tactile sounds (only audible when player turns Sound on)
function playUiSound(kind) {
  if (!state.audioOn || !state.audioCtx || !state.masterGain) return;
  const ctx = state.audioCtx;
  const now = ctx.currentTime;

  if (kind === "tick") {
    const osc = ctx.createOscillator();
    osc.type = "square";
    osc.frequency.setValueAtTime(2400 + Math.random() * 550, now);
    const f = ctx.createBiquadFilter();
    f.type = "bandpass";
    f.frequency.value = 2600;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.032, now);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.016);
    osc.connect(f).connect(g).connect(state.masterGain);
    osc.start(now);
    osc.stop(now + 0.02);
  } else if (kind === "pin") {
    const osc = ctx.createOscillator();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(520, now);
    osc.frequency.exponentialRampToValueAtTime(180, now + 0.045);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.11, now);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.055);
    osc.connect(g).connect(state.masterGain);
    osc.start(now);
    osc.stop(now + 0.06);
  } else if (kind === "stamp") {
    const osc = ctx.createOscillator();
    osc.type = "sine";
    osc.frequency.setValueAtTime(148, now);
    osc.frequency.exponentialRampToValueAtTime(42, now + 0.14);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.32, now);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.18);
    osc.connect(g).connect(state.masterGain);
    osc.start(now);
    osc.stop(now + 0.20);
  } else if (kind === "dispatch") {
    for (const [off, freq] of [[0, 440], [0.09, 587.3]]) {
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + off);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, now + off);
      g.gain.linearRampToValueAtTime(0.075, now + off + 0.015);
      g.gain.exponentialRampToValueAtTime(0.0001, now + off + 0.42);
      osc.connect(g).connect(state.masterGain);
      osc.start(now + off);
      osc.stop(now + off + 0.45);
    }
  }
}

function syncAudioButtons() {
  const titleBtn = $("#audio-btn");
  const hudBtn = $("#hud-audio-btn");
  const cutBtn = $("#cutscene-sound-btn");
  if (titleBtn) {
    titleBtn.setAttribute("aria-pressed", String(state.audioOn));
    const lbl = titleBtn.querySelector(".audio-lbl");
    if (lbl) lbl.textContent = state.audioOn ? "Sound: on" : "Sound: off";
  }
  if (hudBtn) {
    hudBtn.setAttribute("aria-pressed", String(state.audioOn));
    hudBtn.setAttribute("aria-label", state.audioOn ? "Mute sound" : "Enable sound");
    hudBtn.title = state.audioOn ? "Sound: on" : "Sound: off";
  }
  if (cutBtn) {
    cutBtn.setAttribute("aria-pressed", String(state.audioOn));
    cutBtn.textContent = state.audioOn ? "Sound: on" : "Sound: off";
  }
  const cutVid = $("#cutscene-video");
  if (cutVid && state.cutsceneActive) {
    cutVid.muted = !state.audioOn;
  }
}

function toggleSound() {
  if (!state.audioOn) {
    const ctx = ensureAudioGraph();
    if (!ctx) return;
    ctx.resume?.();
    if (state.masterGain) {
      const now = ctx.currentTime;
      state.masterGain.gain.cancelScheduledValues(now);
      state.masterGain.gain.setValueAtTime(Math.max(0.0001, state.masterGain.gain.value), now);
      state.masterGain.gain.linearRampToValueAtTime(1.0, now + 0.25);
    }
    state.audioOn = true;
    scheduleNextSubway(true);
  } else {
    if (state.masterGain && state.audioCtx) {
      const now = state.audioCtx.currentTime;
      state.masterGain.gain.cancelScheduledValues(now);
      state.masterGain.gain.setValueAtTime(state.masterGain.gain.value, now);
      state.masterGain.gain.linearRampToValueAtTime(0.0001, now + 0.18);
      setTimeout(() => {
        if (!state.audioOn) state.audioCtx?.suspend?.();
      }, 210);
    }
    state.audioOn = false;
  }
  syncAudioButtons();
}

// ---------- Subtle Rain-on-Glass Condensation Canvas (GPU-friendly, zero white static lines) ----------
let rainAnimId = null;
function syncAmbientRainCanvas() {
  const canvas = $("#ambient-rain-canvas");
  if (!canvas) return;
  if (rainAnimId) {
    cancelAnimationFrame(rainAnimId);
    rainAnimId = null;
  }
  if (reduceMotion) {
    const ctx = canvas.getContext("2d");
    ctx?.clearRect(0, 0, canvas.width, canvas.height);
    return;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const resize = () => {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  };
  resize();

  const drops = Array.from({ length: 34 }, () => ({
    x: Math.random() * canvas.width,
    y: Math.random() * canvas.height,
    r: 1.0 + Math.random() * 1.9,
    vy: 0.25 + Math.random() * 0.75,
    pause: Math.random() * 140,
    trail: 18 + Math.random() * 44,
    alpha: 0.08 + Math.random() * 0.14,
  }));

  const tickRain = () => {
    if (reduceMotion) return;
    if (canvas.width !== window.innerWidth || canvas.height !== window.innerHeight) resize();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const d of drops) {
      if (d.pause > 0) {
        d.pause -= 1;
      } else {
        d.y += d.vy;
        d.x += Math.sin(d.y * 0.025) * 0.16;
        if (Math.random() < 0.008) d.pause = 20 + Math.random() * 70;
      }
      if (d.y - d.trail > canvas.height) {
        d.y = -10;
        d.x = Math.random() * canvas.width;
      }
      const grad = ctx.createLinearGradient(d.x, d.y - d.trail, d.x, d.y);
      grad.addColorStop(0, "rgba(234, 234, 229, 0)");
      grad.addColorStop(1, `rgba(234, 234, 229, ${d.alpha})`);
      ctx.strokeStyle = grad;
      ctx.lineWidth = d.r * 0.7;
      ctx.beginPath();
      ctx.moveTo(d.x, d.y - d.trail);
      ctx.lineTo(d.x, d.y);
      ctx.stroke();

      ctx.fillStyle = `rgba(247, 247, 245, ${d.alpha * 1.45})`;
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.fill();
    }
    rainAnimId = requestAnimationFrame(tickRain);
  };
  rainAnimId = requestAnimationFrame(tickRain);
}

// ---------- Studio In-Game Cutscene Player (<video> + Skip + Esc + Poster + Reduced Motion) ----------
function playCutscene(name, onDone) {
  const spec = CUTSCENES[name];
  const overlay = $("#cutscene-overlay");
  const vid = $("#cutscene-video");
  const still = $("#cutscene-still");
  const tagEl = $("#cutscene-tag");
  const capEl = $("#cutscene-caption");
  const skipBtn = $("#cutscene-skip");

  if (!spec || !overlay || !vid || !skipBtn) {
    onDone?.();
    return;
  }

  // Clean up any prior cutscene
  state.cutsceneCleanup?.();

  let finished = false;
  const finish = () => {
    if (finished) return;
    finished = true;
    state.cutsceneActive = false;
    state.cutsceneCleanup = null;
    document.removeEventListener("keydown", onKey);
    skipBtn.removeEventListener("click", finish);
    vid.pause();
    vid.onended = null;
    vid.onerror = null;
    overlay.classList.add("is-exiting");
    setTimeout(() => {
      overlay.hidden = true;
      overlay.classList.remove("is-exiting");
      vid.removeAttribute("src");
      vid.load();
      onDone?.();
    }, reduceMotion ? 40 : 240);
  };

  const onKey = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      finish();
    }
  };

  state.cutsceneActive = true;
  state.cutsceneCleanup = () => {
    document.removeEventListener("keydown", onKey);
    skipBtn.removeEventListener("click", finish);
    vid.pause();
  };

  if (tagEl) tagEl.textContent = spec.tag;
  if (capEl) capEl.textContent = spec.caption;
  syncAudioButtons();
  overlay.classList.remove("is-exiting");
  overlay.hidden = false;

  document.addEventListener("keydown", onKey);
  skipBtn.addEventListener("click", finish);
  skipBtn.focus({ preventScroll: true });

  // Under prefers-reduced-motion: show static poster still in place of film!
  if (reduceMotion) {
    vid.hidden = true;
    if (still) {
      still.src = spec.poster;
      still.alt = spec.caption;
      still.hidden = false;
    }
    const autoTimer = setTimeout(finish, 3200);
    const prevCleanup = state.cutsceneCleanup;
    state.cutsceneCleanup = () => {
      clearTimeout(autoTimer);
      prevCleanup?.();
    };
    return;
  }

  if (still) still.hidden = true;
  vid.hidden = false;
  vid.poster = spec.poster;
  vid.src = spec.src;
  vid.currentTime = 0;
  vid.muted = !state.audioOn;
  vid.onended = finish;
  vid.onerror = finish;

  const playPromise = vid.play?.();
  if (playPromise && typeof playPromise.catch === "function") {
    playPromise.catch(() => {
      // Muted autoplay fallback if browser blocks unmuted start
      vid.muted = true;
      vid.play?.().catch(() => finish());
    });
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
    const rz = await apiJson("/readyz");
    if (rz?.status === "ready") {
      const model = rz.model || "gemini-4-neon";
      statusEl.textContent = `Line is open · Live ${model} · Ready to open a case.`;
    } else {
      statusEl.textContent = "Precinct line is unhealthy — reload the page to reconnect.";
    }
  } catch {
    statusEl.textContent = "Cannot reach the precinct server — verify the service is running and reload.";
  }
}

// ---------- Navigation & Background Loops ----------
function syncBackgroundVideos(screenId) {
  const titleVid = $("#title-video");
  const roomVid = $("#room-bg-video");
  for (const [vid, active] of [[titleVid, screenId === "title"], [roomVid, screenId === "room"]]) {
    if (!vid) continue;
    if (reduceMotion) {
      vid.removeAttribute("autoplay");
      vid.pause();
      continue;
    }
    if (active) vid.play?.().catch(() => {});
    else vid.pause();
  }
}

function go(screenId, { focusCardId = null } = {}) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === screenId));
  syncBackgroundVideos(screenId);
  const showHud = screenId === "room" || screenId === "board" || screenId === "brief";
  const hud = $("#hud");
  if (hud) hud.hidden = !showHud;
  $("#nav-brief")?.setAttribute("aria-current", screenId === "brief" ? "page" : "false");
  $("#nav-room")?.setAttribute("aria-current", screenId === "room" ? "page" : "false");
  $("#nav-board")?.setAttribute("aria-current", screenId === "board" ? "page" : "false");
  if (screenId === "board") renderBoard(focusCardId, { dealCards: true });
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

// ---------- Portrait Dual-Layer Crossfade & Flinch ----------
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
      activeImg.addEventListener("animationend", () => stage.classList.remove("is-flinching"), { once: true });
    } else {
      setTimeout(() => stage.classList.remove("is-flinching"), 340);
    }
  });
}

// ---------- Typewriter Reveal for Fresh Suspect Replies ----------
function typeOutReply(node, fullText, logEl) {
  clearInterval(state.typeTimer);
  if (!node || !fullText || reduceMotion) {
    if (node) node.textContent = fullText;
    return;
  }
  const words = fullText.split(" ");
  let idx = 0;
  node.textContent = "";
  node.classList.add("is-typing");
  state.typeTimer = setInterval(() => {
    idx = Math.min(words.length, idx + 2);
    node.textContent = words.slice(0, idx).join(" ");
    if (idx % 4 === 0) playUiSound("tick");
    if (logEl) logEl.scrollTop = logEl.scrollHeight;
    if (idx >= words.length) {
      clearInterval(state.typeTimer);
      state.typeTimer = null;
      node.classList.remove("is-typing");
    }
  }, 46);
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
  banner.className = "dispatch-banner" + (state.dispatchExpanded ? " is-expanded" : "");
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
    tog.setAttribute("aria-expanded", String(state.dispatchExpanded));
    tog.textContent = state.dispatchExpanded ? "Hide" : "Details";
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
        clearInterval(state.typeTimer);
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
    const prevRatio = state.prevStressBySuspect[cur.suspect_id];
    const ratio = Math.max(0.08, Math.min(1, Number(cur.stress_ratio || 0)));
    if (animateNewest && prevRatio !== undefined && ratio > prevRatio + 0.04) {
      triggerFlinch();
    }
    state.prevStressBySuspect[cur.suspect_id] = ratio;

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
  let newestReplyNode = null;
  let newestReplyText = "";

  logEl.replaceChildren(
    ...visibleLog.map((t, idx) => {
      const cls = t.speaker === "You" ? "you" : "them";
      const isFresh = animateNewest && idx >= lastIdx - 1;
      const shouldType = animateNewest && cls === "them" && idx === lastIdx;
      let header = t.speaker;
      if (cls === "you") {
        const targetName = t.suspect_id ? nameBySid[t.suspect_id] || t.suspect_id : "";
        const tac = t.tactic ? ` · ${t.tactic.replace("_", " ")}` : "";
        header = targetName ? `You → ${targetName}${tac}` : `You${tac}`;
      }
      const saidEl = el("span", { className: "said", textContent: shouldType ? "" : t.text });
      if (shouldType) {
        newestReplyNode = saidEl;
        newestReplyText = t.text;
      }
      const li = el(
        "li",
        { className: `line ${cls}${isFresh ? " is-fresh" : ""}` },
        el("span", { className: "line-who", textContent: header }),
        cls === "them" && t.mannerism ? el("span", { className: "mannerism", textContent: t.mannerism }) : null,
        saidEl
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
  if (newestReplyNode && newestReplyText) {
    typeOutReply(newestReplyNode, newestReplyText, logEl);
  }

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
        playUiSound("pin");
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

function renderBoard(focusId = null, { animateNewPin = false, dealCards = false } = {}) {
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

  let dealIdx = 0;
  const buildCardNode = (card) => {
    const classes = ["card", card.kind === "evidence" ? "ev" : "st"];
    if (card.accent) classes.push(`accent-${card.accent}`);
    if (card.proven_lie) classes.push("lie");
    if (dealCards && !reduceMotion) classes.push("is-dealt");
    const btn = el("button", { className: classes.join(" "), type: "button" });
    btn.dataset.id = card.card_id;
    if (dealCards && !reduceMotion) {
      btn.style.setProperty("--deal-delay", `${Math.min(dealIdx * 42, 420)}ms`);
      dealIdx += 1;
    }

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
      playUiSound("pin");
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

function renderEnding({ withCutscene = true } = {}) {
  const v = state.view;
  if (!v) return;
  const won = v.status === "won";

  const showEndScreen = () => {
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
      ...(v.revealed_timeline || []).map((evt, idx) => {
        const actorLabels = (evt.actors || []).map((a) => nameBySid[a] || a).join(", ");
        const involvesCulprit = Boolean(v.revealed_culprit_id && (evt.actors || []).includes(v.revealed_culprit_id));
        const li = el(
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
        li.style.setProperty("--tl-delay", `${240 + idx * 75}ms`);
        return li;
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
  };

  if (withCutscene) {
    playCutscene(won ? "confession" : "wrong_suspect", showEndScreen);
  } else {
    showEndScreen();
  }
}

// ---------- Game Actions ----------
function handleNewDispatch(fresh) {
  const newCount = fresh.dispatches?.length || 0;
  const arrived = newCount > state.prevDispatchCount;
  state.prevDispatchCount = newCount;
  if (!arrived) return;
  const newest = fresh.dispatches[newCount - 1];
  playUiSound("dispatch");
  triggerLampSubwaySway();
  if (newest) announce(`New dispatch: ${newest.headline}. ${newest.detail}`);
  // Play the short Studio Director twist sting on the first dispatch!
  if (newCount === 1 && !state.cutsceneActive) {
    playCutscene("twist", () => {
      if ($("#room")?.classList.contains("active")) renderRoom();
      if ($("#board")?.classList.contains("active")) renderBoard();
    });
  }
}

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
        handleNewDispatch(fresh);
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
  clearInterval(state.typeTimer);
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
    state.prevDispatchCount = state.view.dispatches?.length || 0;
    state.prevStressBySuspect = Object.fromEntries(
      state.view.suspects.map((s) => [s.suspect_id, Number(s.stress_ratio || 0)])
    );
    const verdictEl = $("#verdict");
    if (verdictEl) {
      verdictEl.textContent = "";
      verdictEl.hidden = true;
    }

    const enterBrief = () => {
      go("brief");
      announce(`New case opened: ${state.view.title} in ${state.view.city}.`);
    };

    if (!state.introPlayed) {
      state.introPlayed = true;
      setBusy(false);
      playCutscene("intro", enterBrief);
      return;
    }
    enterBrief();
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
  clearInterval(state.typeTimer);
  const cur = state.view.suspects.find((s) => s.suspect_id === state.suspectId);
  const who = cur ? cur.name : "Suspect";

  setBusy(true, `${who} is weighing their answer…`);
  setStageStatus({ waiting: true, speaking: false, label: "Listening…" });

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
    state.speakTimer = setTimeout(() => setStageStatus({ waiting: false, speaking: false, label: "" }), 2800);
    const lastLine = updated.transcript[updated.transcript.length - 1];
    if (lastLine) announce(`${lastLine.speaker} says: ${lastLine.text}`);
    handleNewDispatch(updated);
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

    if (newlyProven) playUiSound("stamp");
    else playUiSound("pin");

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
      renderEnding({ withCutscene: true });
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
    setBusy(false);
    renderEnding({ withCutscene: true });
    announce(`Case ended: ${state.view.ending_title}`);
  } catch (err) {
    const msg = friendlyError(err, "Click Retry to present your accusation again.");
    showAlert(msg, () => submitAccusation(suspectId), "Accusation failed");
    setBusy(false);
  }
}

// ---------- Accusation Dialog ----------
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
        playUiSound("pin");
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
$("#audio-btn")?.addEventListener("click", toggleSound);
$("#hud-audio-btn")?.addEventListener("click", toggleSound);
$("#cutscene-sound-btn")?.addEventListener("click", toggleSound);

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

document.addEventListener("keydown", (e) => {
  if (state.cutsceneActive) return;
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
syncBackgroundVideos("title");
syncAmbientRainCanvas();
scheduleNextSubway(true);
renderTactics();
checkBackend();
