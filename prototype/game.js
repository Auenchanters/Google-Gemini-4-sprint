// Ground Truth: throwaway look-and-feel prototype. Scripted, no backend, no Gemini calls.
'use strict';

const ART = '../ground-truth/src/ground_truth/web/assets/';
const img = (f) => ART + f + '.webp';

// ---------- The hidden ground truth ----------
// who = took part, seen = witnessed. A suspect only "knows" these events.
const TIMELINE = [
  { t: '21:00', who: ['leon'], text: 'Elias Crane comes in out of the rain. Leon Marsh, the night porter, is at the front desk.' },
  { t: '21:30', who: ['ada'], text: 'Ada Stroud meets Elias in 9B to argue over the eviction papers.' },
  { t: '21:50', who: ['ada', 'leon'], facts: { master_keys_out: true }, text: 'Ada leaves. Leon nods at her from the desk, the master key ring on his belt.' },
  { t: '22:00', who: ['ada'], facts: { ada_in_building: false }, text: 'Ada is back in her office across the river, working late.' },
  { t: '22:35', who: ['vera'], facts: { vera_in_building: true }, text: 'Vera Lune slips in from the Blue Lantern club in her stage gown, on her way to a married man in 7A. The lobby camera catches her.' },
  { t: '22:40', who: ['leon'], seen: ['vera'], facts: { desk_empty: true }, text: 'Leon leaves the desk and takes the stairs to the ninth floor. Vera crosses an empty lobby.' },
  { t: '22:50', who: ['leon'], facts: { staff_in_9b: true }, text: 'Elias threatens to report the thefts from tenants\' flats. Leon stabs him. The victim\'s watch smashes. Leon leaves a print on a whisky glass.' },
  { t: '22:55', who: ['leon'], text: 'Fleeing down the stairs, Leon drops the master key ring on the ninth-floor landing.' },
  { t: '23:05', who: ['leon'], text: 'Leon is back at the desk, washing his hands in the porter\'s sink.' },
  { t: '00:10', who: ['leon'], text: 'Leon "finds" the body and calls it in.' },
];
const TRUTH = Object.assign({}, ...TIMELINE.map((e) => e.facts || {}));
const knows = (sid) => TIMELINE.filter((e) => e.who.includes(sid) || (e.seen || []).includes(sid));

const SUSPECTS = {
  leon: { name: 'Leon Marsh', role: 'Night porter', img: 'characters/51_suspect-state-calm', killer: true,
    manner: { good: '(He loosens up and rubs his moustache.)', bad: '(His jaw sets. He stares at the mirror glass.)', bluff: '(A flicker. He covers it with a grin.)' } },
  vera: { name: 'Vera Lune', role: 'Nightclub singer, flat 6C', img: 'characters/05_suspect-nightclub-singer',
    manner: { good: '(She softens, just a little.)', bad: '(She laughs at you. It is not a nice laugh.)', bluff: '(Her smile stalls for half a beat.)' } },
  ada: { name: 'Ada Stroud', role: 'Lawyer, served the evictions', img: 'characters/07_suspect-corporate-lawyer',
    manner: { good: '(Polite. Precise. Unmoved.)', bad: '(She does not blink.)', bluff: '' } },
};

// Statements and clues. `fact`/`val` is what the card claims; the checker compares claims with TRUTH.
const CARDS = {
  L_where: { who: 'leon', fact: 'desk_empty', val: false, text: 'I never left the desk. Ten till midnight, not once. Ask the lamp.' },
  L_last: { who: 'leon', fact: 'staff_in_9b', val: false, text: 'Nine o\'clock, he came in out of the rain. I haven\'t set foot on nine in a week. Not my floor.' },
  L_keys: { who: 'leon', fact: 'master_keys_out', val: false, text: 'The master keys stay locked in the desk drawer. I don\'t carry them around.' },
  L_slip: { who: 'leon', fact: 'desk_empty', val: true, text: '…Alright. I stepped away. Five minutes. The boiler on nine knocks when it rains.' },
  V_where: { who: 'vera', fact: 'vera_in_building', val: false, text: 'I was on stage at the Blue Lantern until midnight. Two hundred people heard me sing.' },
  V_last: { who: 'vera', text: 'Elias? He owned the building. I rent on six. We nodded on the stairs, that\'s all.' },
  V_keys: { who: 'vera', text: 'I have my own keys, darling. Ask the porter about his. He jingles like a tambourine.' },
  V_truth: { who: 'vera', fact: 'desk_empty', val: true, text: 'Fine. I came back at half ten to see a man in 7A. He\'s married, so you didn\'t hear it from me. When I crossed the lobby the porter\'s desk was empty. Just the lamp.' },
  A_where: { who: 'ada', fact: 'ada_in_building', val: false, text: 'After ten I was in my office across the river, billing hours. The door log will say so.' },
  A_last: { who: 'ada', text: 'Half past nine, in 9B. We argued over the eviction papers. I left at ten to ten. He was very much alive and shouting.' },
  A_keys: { who: 'ada', fact: 'master_keys_out', val: true, text: 'The porter nodded at me on my way out. That ring of master keys was on his belt, as always.' },
  E_cctv: { ev: 'evidence/31_cctv-still', title: 'CCTV still', fact: 'vera_in_building', val: true, text: 'Lobby camera, 22:35. A woman in a sequinned gown comes in from the rain.' },
  E_keys: { ev: 'evidence/40_ring-of-keys', title: 'Ring of keys', fact: 'master_keys_out', val: true, text: 'The master key ring, found on the ninth-floor stair landing.' },
  E_print: { ev: 'evidence/30_fingerprint-on-glass', title: 'Print on glass', fact: 'staff_in_9b', val: true, text: 'Whisky glass in 9B. Under UV the print matches building staff records.' },
  E_watch: { ev: 'evidence/34_stopped-wristwatch', title: 'Stopped watch', text: 'The victim\'s watch, smashed. Stopped at 10:50.' },
  E_knife: { ev: 'evidence/29_bloody-knife', title: 'Kitchen knife', text: 'From the 9B knife block. Wiped, badly.' },
};

// Self-check: every true claim a suspect makes must come from an event that suspect knows; evidence never lies.
for (const [id, c] of Object.entries(CARDS)) {
  if (!c.fact) continue;
  console.assert(c.fact in TRUTH, `${id}: unknown fact ${c.fact}`);
  if (c.ev) console.assert(TRUTH[c.fact] === c.val, `${id}: evidence contradicts the truth`);
  if (c.who && TRUTH[c.fact] === c.val) {
    console.assert(knows(c.who).some((e) => e.facts && c.fact in e.facts), `${id}: ${c.who} could not know ${c.fact}`);
  }
}

const QUESTIONS = [
  { id: 'where', label: 'Where were you between ten and midnight?', kw: /where|ten|midnight|tonight|alibi|desk|stage|club|office|night|cctv|camera|7a|lobby/i },
  { id: 'last', label: 'When did you last see Elias Crane?', kw: /last|see|saw|elias|crane|victim|floor|nine|9b|knife|blood|watch|print|glass|dead|kill|murder/i },
  { id: 'keys', label: 'Tell me about the master keys.', kw: /key|lock|drawer|door|belt|landing|stair|boiler/i },
];
const TACTICS = [
  { id: 'good', label: 'Good cop', icon: 'ui/44_icon-good-cop', stress: 3 },
  { id: 'bad', label: 'Bad cop', icon: 'ui/45_icon-bad-cop', stress: 12 },
  { id: 'bluff', label: 'Bluff', icon: 'ui/46_icon-bluff', stress: 9 },
  { id: 'silence', label: 'Silence', icon: 'ui/47_icon-silence', stress: 6 },
];
const QUESTION_STRESS_CAP = 60; // questions alone never break anyone: only proven lies push past this
const BREAK = 100;

// ---------- State ----------
const state = {
  suspect: 'leon', tactic: 'good', cred: 3,
  stress: { leon: 10, vera: 15, ada: 5 },
  heard: [...Object.keys(CARDS).filter((k) => CARDS[k].ev)], // evidence starts on the board
  selected: [], proven: [], provenFacts: new Set(), pinned: new Set(),
  veraBroken: false, over: false,
};
let midCutTimer = null;
const typeTimers = new Set();

const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (reduceMotion) { const v = $('#title-rain'); v?.removeAttribute('autoplay'); v?.pause(); } // the poster stays as a still

// ---------- Navigation ----------
function go(id) {
  document.querySelectorAll('.screen').forEach((s) => s.classList.toggle('active', s.id === id));
  const titleVid = $('#title-rain');
  if (titleVid && !reduceMotion) {
    if (id === 'title') titleVid.play?.().catch(() => {});
    else titleVid.pause?.();
  }
  $('#hud').hidden = !(id === 'room' || id === 'board');
  $('#nav-room').setAttribute('aria-current', id === 'room' ? 'page' : 'false');
  $('#nav-board').setAttribute('aria-current', id === 'board' ? 'page' : 'false');
  if (id === 'board') renderBoard();
  if (id === 'room') renderRoom();
  const h = document.querySelector(`#${id} h1, #${id} h2`);
  if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
  window.scrollTo(0, 0);
}
document.addEventListener('click', (e) => { const b = e.target.closest('[data-go]'); if (b) go(b.dataset.go); });

// ---------- Briefing ----------
function renderBrief() {
  $('#brief-suspects').replaceChildren(...Object.values(SUSPECTS).map((s) =>
    el('li', {}, el('img', { src: img(s.img), alt: '' }), el('strong', { textContent: s.name }), el('span', { className: 'type', textContent: s.role }))));
  $('#brief-clues').replaceChildren(...Object.values(CARDS).filter((c) => c.ev).map((c) =>
    el('li', {}, el('img', { src: img(c.ev), alt: '' }), el('span', { className: 'type', textContent: c.title }))));
}

// ---------- Interrogation room ----------
function portrait(sid) {
  if (sid !== 'leon') return img(SUSPECTS[sid].img);
  const s = state.stress.leon;
  return img(s < 40 ? 'characters/51_suspect-state-calm' : s < 80 ? 'characters/52_suspect-state-nervous' : 'characters/53_suspect-state-broken');
}

function triggerFlinch() {
  const stage = $('.stage');
  if (!stage || reduceMotion) return;
  stage.classList.remove('flinch');
  void stage.offsetWidth;
  stage.classList.add('flinch');
}

function renderRoom() {
  $('#suspect-tabs').replaceChildren(...Object.entries(SUSPECTS).map(([sid, s]) => {
    const b = el('button', { className: 'tab', type: 'button' }, el('img', { src: portrait(sid), alt: '' }), el('span', { textContent: s.name }));
    b.setAttribute('aria-pressed', String(sid === state.suspect));
    b.onclick = () => { state.suspect = sid; renderRoom(); };
    return b;
  }));
  const s = SUSPECTS[state.suspect];
  const stageImg = $('#stage-img');
  const nextSrc = portrait(state.suspect);
  if (stageImg.src !== nextSrc) {
    stageImg.classList.add('is-switching');
    stageImg.src = nextSrc;
    setTimeout(() => stageImg.classList.remove('is-switching'), 160);
  }
  stageImg.alt = `${s.name}, ${s.role}`;
  $('#stage-name').textContent = s.name;
  $('#stage-role').textContent = s.role;
  const st = Math.min(state.stress[state.suspect], BREAK) / BREAK;
  const mood = st < 0.4 ? 'calm' : st < 0.8 ? 'nervous' : 'breaking';
  const stage = $('.stage');
  if (stage) {
    stage.dataset.mood = mood;
    stage.style.setProperty('--stress', st.toFixed(2));
  }
  const pulse = $('#pulse');
  pulse.style.setProperty('--s', st.toFixed(2));
  pulse.style.setProperty('--beat', `${(1.8 - 1.4 * st).toFixed(2)}s`);
  $('#pulse-label').textContent = st < 0.4 ? 'Pulse: steady' : st < 0.8 ? 'Pulse: quickening' : st < 1 ? 'Pulse: racing' : 'Pulse: breaking';
  renderQuestions();
  $('#card-count').textContent = state.heard.length;
  $('#cred-pips').replaceChildren(...[0, 1, 2].map((i) => el('span', { className: 'pip' + (i < state.cred ? ' on' : '') })));
  $('#cred-pips').parentElement.setAttribute('aria-label', `Credibility ${state.cred} of 3`);
}

function renderTactics() {
  $('#tactics').replaceChildren(...TACTICS.map((t) => {
    const input = el('input', { type: 'radio', name: 'tactic', value: t.id, id: 'tac-' + t.id, checked: t.id === state.tactic });
    input.onchange = () => { state.tactic = t.id; renderQuestions(); };
    return el('label', { className: 'tactic', htmlFor: 'tac-' + t.id }, input, el('img', { src: img(t.icon), alt: '' }), el('span', { textContent: t.label }));
  }));
}

function renderQuestions() {
  const silent = state.tactic === 'silence';
  $('#ask-form').hidden = silent;
  const qs = silent ? [{ id: 'wait', label: 'Say nothing. Let the clock tick.' }] : QUESTIONS;
  $('#questions').replaceChildren(...qs.map((q) => {
    const b = el('button', { className: 'btn q', type: 'button', textContent: q.label });
    b.onclick = () => ask(q.id, q.label);
    return b;
  }));
}

function answerFor(sid, qid) {
  const map = {
    leon: { where: 'L_where', last: 'L_last', keys: 'L_keys' },
    vera: { where: state.veraBroken ? 'V_truth' : 'V_where', last: 'V_last', keys: 'V_keys' },
    ada: { where: 'A_where', last: 'A_last', keys: 'A_keys' },
  };
  return map[sid][qid];
}

function silenceLine(sid) {
  if (sid === 'leon') return state.stress.leon >= 45 ? { card: 'L_slip', manner: '(The quiet gets to him. He talks to fill it.)' }
    : { line: '(He fills the quiet.) Long night. Rain does that to the pipes. You want coffee? I make good coffee.' };
  if (sid === 'vera') return { line: '(She lights a cigarette. Red lipstick on the filter.) You\'re wasting my evening, detective.' };
  return { line: '(She checks her watch.) I bill by the hour, detective. Someone is paying for this silence.' };
}

function ask(qid, label) {
  if (state.over) return;
  const sid = state.suspect, t = TACTICS.find((x) => x.id === state.tactic), s = SUSPECTS[sid];
  addLog('you', `${t.label}: ${label}`);
  let reply;
  let raisesStress = Boolean(qid);
  if (qid === 'wait') reply = silenceLine(sid);
  else if (!qid) reply = { line: `${s.manner[t.id] || ''} I don't follow, detective. Ask me something I can answer.`.trim() };
  else if (t.id === 'bluff' && sid === 'ada') {
    reply = { line: 'Nice try. You have nothing, and we both know it. I\'ll be noting that bluff for the review board.' };
    raisesStress = false;
    loseCred('Ada called your bluff.');
  } else reply = { card: answerFor(sid, qid), manner: s.manner[t.id] };

  if (raisesStress) {
    const gain = sid === 'ada' ? Math.ceil(t.stress / 3) : t.stress;
    if (state.stress[sid] < QUESTION_STRESS_CAP) state.stress[sid] = Math.min(QUESTION_STRESS_CAP, state.stress[sid] + gain);
    if (t.id === 'bad' || t.id === 'bluff') triggerFlinch();
  }

  if (reply.card) {
    const isNew = !state.heard.includes(reply.card);
    if (isNew) state.heard.push(reply.card);
    addLog(sid, `${reply.manner ? reply.manner + ' ' : ''}${CARDS[reply.card].text}`, isNew);
    if (reply.card === 'V_truth' && isNew) {
      clearTimeout(midCutTimer);
      midCutTimer = setTimeout(() => {
        midCutTimer = null;
        if (!state.over && !CUT.running()) CUT.play('mid');
      }, 2600); // her flashback, once the line is read
    }
  } else addLog(sid, reply.line);
  renderRoom();
}

$('#ask-form').addEventListener('submit', (e) => {
  e.preventDefault();
  if (state.over) return;
  const text = $('#ask-input').value.trim();
  if (!text) return;
  const q = [...QUESTIONS].reverse().find((x) => x.kw.test(text)); // most specific topic (keys) wins
  ask(q && q.id, text);
  $('#ask-input').value = '';
});

function addLog(who, text, noted) {
  const name = who === 'you' ? 'You' : who === 'sys' ? 'Desk sergeant' : SUSPECTS[who].name;
  const typed = el('span', { className: 'said' });
  const li = el('li', { className: 'line ' + (who === 'you' ? 'you' : who === 'sys' ? 'sys' : 'them') },
    el('b', { textContent: name }), typed);
  if (noted) li.append(el('em', { className: 'noted', textContent: 'Pinned to the board' }));
  const logEl = $('#log');
  logEl.append(li);
  if (reduceMotion || who === 'you') { typed.textContent = text; }
  else {
    // Finish any prior active typewriter cleanly before starting a new one.
    typeTimers.forEach((entry) => { clearInterval(entry.id); entry.el.textContent = entry.text; });
    typeTimers.clear();
    let i = 0;
    const entry = { id: 0, el: typed, text };
    entry.id = setInterval(() => {
      typed.textContent = text.slice(0, i += 3);
      if (i >= text.length) { clearInterval(entry.id); typeTimers.delete(entry); }
      const nearBottom = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 60;
      if (nearBottom) logEl.scrollTop = 1e6;
    }, 16);
    typeTimers.add(entry);
  }
  logEl.scrollTop = 1e6;
}

// ---------- Evidence board ----------
function cardEl(id) {
  const c = CARDS[id];
  const b = el('button', { className: 'card' + (c.ev ? ' ev' : ''), type: 'button' });
  b.dataset.id = id;
  if (c.ev) {
    const pic = el('img', { src: img(c.ev), alt: '' });
    pic.onload = drawStrings;
    b.append(pic, el('strong', { textContent: c.title }));
  } else {
    const pic = el('img', { className: 'face', src: portrait(c.who), alt: '' });
    pic.onload = drawStrings;
    b.append(pic, el('strong', { textContent: SUSPECTS[c.who].name }));
  }
  b.append(el('span', { className: 'type', textContent: c.ev ? c.text : `“${c.text}”` }));
  if (state.proven.some((p) => p.liar === id)) { b.classList.add('lie'); b.append(el('span', { className: 'lie-stamp', textContent: 'Lie' })); }
  b.setAttribute('aria-pressed', String(state.selected.includes(id)));
  b.onclick = () => {
    const sel = state.selected;
    if (sel.includes(id)) sel.splice(sel.indexOf(id), 1); else { sel.push(id); if (sel.length > 2) sel.shift(); }
    renderBoard(id);
  };
  return b;
}

function findCardNode(board, id) {
  for (const node of board.querySelectorAll('.card')) {
    if (node.dataset.id === id) return node;
  }
  return null;
}

function renderBoard(focusId) {
  const board = $('#board-cards');
  board.querySelectorAll('.card').forEach((n) => n.remove());
  board.append(...state.heard.map(cardEl));
  $('#pin-btn').disabled = state.selected.length !== 2;
  if (focusId) findCardNode(board, focusId)?.focus();
  drawStrings();
  requestAnimationFrame(drawStrings);
}

function drawStrings() {
  const board = $('#board-cards');
  const svg = $('#strings'), box = board.getBoundingClientRect();
  const centre = (id) => { const r = findCardNode(board, id)?.getBoundingClientRect(); return r && [r.left - box.left + r.width / 2, r.top - box.top]; };
  svg.setAttribute('viewBox', `0 0 ${box.width} ${box.height}`);
  svg.replaceChildren(...state.proven.flatMap(({ a, b }) => {
    const p = centre(a), q = centre(b);
    if (!p || !q) return [];
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    line.setAttribute("d", `M${p[0]},${p[1]} L${q[0]},${q[1]}`);
    return [line];
  }));
}
addEventListener('resize', () => $('#board').classList.contains('active') && drawStrings());

// The scripted checker: two cards contradict when they make opposite claims about the same fact.
function check(aId, bId) {
  const a = CARDS[aId], b = CARDS[bId];
  if (!a.fact || a.fact !== b.fact || a.val === b.val) return { valid: false };
  const liar = a.val !== TRUTH[a.fact] ? aId : bId;
  return { valid: true, liar, suspect: CARDS[liar].who, fact: a.fact };
}

$('#pin-btn').addEventListener('click', () => {
  if (state.over || state.selected.length !== 2) return;
  const [a, b] = state.selected;
  const key = [a, b].sort().join('|');
  state.selected = [];
  const v = $('#verdict');
  v.className = 'verdict type';
  if (state.pinned.has(key)) { v.textContent = 'You already pinned those two.'; return renderBoard(); }
  state.pinned.add(key);
  const r = check(a, b);
  if (!r.valid) {
    v.textContent = 'Checker: invalid. Those two can both be true. The captain is watching you guess.';
    v.classList.add('bad');
    renderBoard();
    return loseCred('Bad pin on the board.');
  }
  if (state.provenFacts.has(r.fact)) { v.textContent = 'Checker: valid, but you already proved that lie.'; return renderBoard(); }
  state.provenFacts.add(r.fact);
  state.proven.push({ a, b, liar: r.liar });
  state.stress[r.suspect] += 35;
  const s = SUSPECTS[r.suspect];
  v.classList.add('good');
  if (r.suspect === 'vera') {
    state.veraBroken = true;
    v.textContent = 'Checker: valid. Vera Lune was not at the club. She is hiding something. Ask her again where she was.';
  } else if (r.suspect === 'leon') {
    v.textContent = state.stress.leon >= BREAK
      ? 'Checker: valid. Leon Marsh is coming apart. Make your accusation.'
      : `Checker: valid. ${s.name} lied. His pulse is climbing. One more proven lie should do it.`;
  } else {
    v.textContent = `Checker: valid. ${s.name} contradicted the evidence. Pressure is rising.`;
  }
  renderBoard();
});

// ---------- Credibility, accusation, endings ----------
function loseCred(why) {
  if (state.over) return;
  state.cred -= 1;
  addLog('sys', `${why} Credibility down to ${state.cred} of 3.`);
  renderRoom();
  if (state.cred <= 0) end(false, 'Pulled off the case', 'The captain takes your badge for the night. Too many wild guesses. The building goes quiet, and whoever did it sleeps fine.');
}

$('#accuse-btn').addEventListener('click', () => {
  if (state.over) return;
  $('#accuse-opts').replaceChildren(...Object.entries(SUSPECTS).map(([sid, s]) => {
    const b = el('button', { className: 'tab', type: 'button' }, el('img', { src: portrait(sid), alt: '' }), el('span', { textContent: s.name }));
    b.onclick = () => { $('#accuse-dlg').close(); accuse(sid); };
    return b;
  }));
  $('#accuse-dlg').showModal();
});

function accuse(sid) {
  if (state.over) return;
  const s = SUSPECTS[sid];
  if (!s.killer) return end(false, 'Wrong door', `${s.name} walks out with a lawyer and a smile. The real killer watches from behind the front desk.`);
  if (state.stress.leon < BREAK) return end(false, 'Not enough', 'Leon Marsh shrugs. "Prove it." You can\'t, not yet. By morning he is back at his desk, and the master keys are back in the drawer.');
  end(true, 'Confession', '"He was going to tell the tenants who\'d been going through their drawers. I only went up to talk. The knife was right there on the counter. On the way down the keys slipped off my belt. I heard them hit the landing and I didn\'t stop."');
}

function end(win, title, body) {
  if (state.over) return;
  state.over = true;
  clearTimeout(midCutTimer);
  midCutTimer = null;
  typeTimers.forEach((entry) => { clearInterval(entry.id); entry.el.textContent = entry.text; });
  typeTimers.clear();
  CUT.play(win ? 'win' : 'loss', () => showEnd(win, title, body));
}

function showEnd(win, title, body) {
  $('#end-stamp').textContent = win ? 'Case closed' : 'Case gone cold';
  $('#e-h').textContent = title;
  $('#end-body').textContent = body;
  $('#end-img').src = img(win ? 'ui/50_confession-splash' : 'characters/12_detective-walking-to-skyline');
  $('#end-img').alt = win ? 'A broken man at the interrogation table' : 'The detective walks away into the rain';
  $('#end').classList.toggle('won', win);
  $('#timeline').replaceChildren(...TIMELINE.map((e) => el('li', {}, el('b', { textContent: e.t }), ` ${e.text} `,
    el('small', { textContent: `Known to: ${[...e.who, ...(e.seen || [])].map((k) => SUSPECTS[k].name).join(', ')}` }))));
  go('end');
}
$('#restart').addEventListener('click', () => location.reload());
$('#start-btn').addEventListener('click', () => CUT.play('intro', () => go('room')));

renderBrief();
renderTactics();
