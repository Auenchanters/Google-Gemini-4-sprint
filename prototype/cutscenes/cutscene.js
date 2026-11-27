// Cutscene player: plays window.SCENES[name] (scenes.js) over the page on one clock, with its mixed
// soundtrack. Grammar from Lemo-Opuscar "Visual Investigation": hard cuts, white-flash cut-ins,
// red circles drawn clockwise, typed cards, one clock readout. Skip button or Esc ends it.
'use strict';

const CUT = (() => {
  const TYPE_CPS = 30; // must match mix.py
  const ART = '../ground-truth/src/ground_truth/web/assets/';
  const SVG = 'http://www.w3.org/2000/svg';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const lerp = (a, b, p) => a + (b - a) * Math.min(1, Math.max(0, p));
  const ease = (p) => 1 - Math.pow(1 - Math.min(1, Math.max(0, p)), 3);
  const mk = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; };
  const svg = (tag, attrs) => { const n = document.createElementNS(SVG, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); return n; };

  const root = mk('div', 'cs');
  root.setAttribute('role', 'dialog');
  root.setAttribute('aria-modal', 'true');
  root.setAttribute('aria-label', 'Cutscene');
  root.hidden = true;
  const stage = mk('div', 'cs-stage');
  const bg = mk('div', 'cs-bg');
  const layer = mk('div', 'cs-items');
  const draw = svg('svg', { class: 'cs-draw', viewBox: '0 0 1920 1080' });
  const clock = mk('div', 'cs-clock');
  const flash = mk('div', 'cs-flash');
  const sub = mk('p', 'cs-sub');
  sub.setAttribute('aria-live', 'polite');
  stage.append(bg, layer, draw, clock, sub, flash);
  const skip = mk('button', 'btn cs-skip', 'Skip ▸');
  skip.type = 'button';
  root.append(stage, skip);
  document.body.append(root);
  const fit = () => stage.style.setProperty('--k', Math.min(innerWidth / 1920, innerHeight / 1080));
  addEventListener('resize', fit);

  let run = null;

  function build(shot) {
    bg.replaceChildren();
    layer.replaceChildren();
    draw.replaceChildren();
    let media = null;
    if (shot.video) {
      media = mk('video');
      Object.assign(media, { src: shot.video, muted: true, playsInline: true, autoplay: true });
      media.play().catch(() => {});
    } else if (shot.bg) {
      media = mk('img');
      media.src = ART + shot.bg + '.webp';
      media.alt = '';
      if (shot.fit) media.style.objectFit = shot.fit;
    }
    if (media) bg.append(media);
    bg.style.setProperty('--dim', shot.dim ?? (shot.items?.length ? 0.35 : 0.15));
    clock.textContent = shot.clock || '';
    clock.hidden = !shot.clock;
    const items = (shot.items || []).map((it) => {
      const pos = (n) => { n.style.left = it.x + 'px'; n.style.top = it.y + 'px'; if (it.w) n.style.width = it.w + 'px'; return n; };
      let el, len = 0;
      if (it.kind === 'photo') {
        el = pos(mk('figure', 'cs-photo'));
        const img = mk('img');
        img.src = ART + it.img + '.webp';
        img.alt = '';
        img.style.height = it.h + 'px';
        el.append(mk('figcaption', 'cs-tagchip', it.tag), img);
      } else if (it.kind === 'card') el = pos(mk('div', 'cs-card'));
      else if (it.kind === 'title') el = pos(mk('div', 'cs-title' + (it.big ? ' big' : ''), it.text));
      else if (it.kind === 'tag') el = pos(mk('div', 'cs-tagchip', it.text));
      else if (it.kind === 'badge') {
        el = mk('div', 'cs-badge');
        el.style.left = it.x - 28 + 'px';
        el.style.top = it.y - 28 + 'px';
        const s = svg('svg', { viewBox: '0 0 56 56' });
        s.append(svg('path', { d: 'M15 29 L25 39 L42 18' }));
        el.append(s);
      } else if (it.kind === 'circle') {
        len = 2 * Math.PI * it.r;
        el = svg('g', {});
        el.append(svg('circle', { cx: it.x, cy: it.y, r: it.r, transform: `rotate(-90 ${it.x} ${it.y})`, 'stroke-dasharray': len }));
        const lbl = svg('text', { x: it.x + it.r * 0.75, y: it.y - it.r * 0.85 });
        lbl.textContent = it.label;
        el.append(lbl);
      } else if (it.kind === 'link') el = svg('line', { x1: it.x1, y1: it.y1, x2: it.x1, y2: it.y1 });
      (el instanceof SVGElement ? draw : layer).append(el);
      el.style.visibility = 'hidden';
      return { it, el, len };
    });
    return { media, items };
  }

  function update(shot, built, lt) {
    if (built.media && shot.push && !still) built.media.style.transform = `scale(${lerp(shot.push[0], shot.push[1], lt / shot.dur)})`;
    let fl = 0;
    for (const { it, el, len } of built.items) {
      const d = lt - it.at;
      el.style.visibility = d >= 0 ? 'visible' : 'hidden';
      if (d < 0) continue;
      if (/photo|card|title|tag|badge/.test(it.kind) && d < 0.12) fl = Math.max(fl, 0.45 * (1 - d / 0.12));
      if (it.kind === 'card') el.textContent = it.text.slice(0, Math.floor(d * TYPE_CPS));
      if (it.kind === 'circle') {
        el.firstChild.setAttribute('stroke-dashoffset', len * (1 - ease(d / 0.5)));
        el.lastChild.style.opacity = d > 0.3 ? 1 : 0;
      }
      if (it.kind === 'link') {
        el.setAttribute('x2', lerp(it.x1, it.x2, ease(d / 0.6)));
        el.setAttribute('y2', lerp(it.y1, it.y2, ease(d / 0.6)));
      }
    }
    flash.style.opacity = fl;
    const cue = (shot.sub || []).filter(([at]) => at <= lt).pop();
    const text = cue ? cue[1] : '';
    if (sub.textContent !== text) sub.textContent = text;
  }

  function releaseVideo(v) {
    if (!v) return;
    v.onended = null;
    v.onerror = null;
    v.pause();
    v.removeAttribute('src');
    v.load();
    v.remove();
  }

  function releaseAudio(a) {
    if (!a) return;
    try { a.pause(); } catch {}
    if (typeof HTMLAudioElement !== 'undefined' && a instanceof HTMLAudioElement) {
      a.onerror = null;
      a.removeAttribute('src');
      a.load();
    }
  }

  function finish() {
    if (!run) return;
    const { raf, audio, onDone, back, film } = run;
    cancelAnimationFrame(raf);
    releaseAudio(audio);
    if (film) { releaseVideo(film); stage.hidden = false; }
    bg.replaceChildren();
    run = null;
    root.hidden = true;
    document.body.classList.remove('cs-on');
    if (back && back.isConnected) back.focus();
    onDone && onDone();
  }

  skip.onclick = finish;
  document.addEventListener('keydown', (e) => {
    if (run && e.key === 'Escape') { e.preventDefault(); finish(); }
  });

  /** Play the rendered film cutscenes/media/film_<name>.mp4; if it is missing, fall back to the scenes.js version. */
  function play(name, onDone) {
    if (run) finish();
    const v = mk('video', 'cs-film');
    Object.assign(v, { src: `cutscenes/media/film_${name}.mp4?v=5`, playsInline: true, autoplay: true });
    root.hidden = false;
    document.body.classList.add('cs-on');
    stage.hidden = true;
    root.prepend(v);
    run = { audio: { pause: () => v.pause() }, onDone, back: document.activeElement, raf: 0, film: v };
    skip.focus();
    const fallback = () => {
      releaseVideo(v);
      stage.hidden = false;
      run = null;
      playScenes(name, onDone);
    };
    v.onended = () => finish();
    v.onerror = fallback;
    const p = v.play();
    if (p && p.catch) {
      p.catch(() => {
        // Browser autoplay policy may block unmuted playback after async delays (e.g. mid cutscene).
        if (!run || run.film !== v) return;
        v.muted = true;
        v.play().catch(fallback);
      });
    }
  }

  /** Play cutscene `name` from scenes.js, then call onDone (also on Skip / Esc). */
  function playScenes(name, onDone) {
    if (run) finish();
    const scene = window.SCENES && window.SCENES[name];
    if (!scene || !scene.shots?.length) {
      root.hidden = true;
      document.body.classList.remove('cs-on');
      onDone && onDone();
      return;
    }
    const shots = scene.shots;
    const starts = shots.reduce((a, s) => [...a, a[a.length - 1] + s.dur], [0]);
    const audio = new Audio(`cutscenes/media/${name}.mp3`);
    audio.onerror = () => {};
    audio.play().catch(() => {}); // no sound is fine: the picture keeps its own clock
    root.hidden = false;
    document.body.classList.add('cs-on');
    fit();
    run = { audio, onDone, back: document.activeElement, raf: 0 };
    skip.focus();
    const t0 = performance.now();
    let cur = -1, built = null;
    const frame = (now) => {
      if (!run) return;
      const t = Math.max(0, (now - t0) / 1000); // a frame stamp can predate t0; negative t matched no shot
      if (t >= starts[shots.length]) return finish();
      const i = starts.findIndex((s, k) => t >= s && t < starts[k + 1]);
      if (i !== cur) { cur = i; built = build(shots[i]); }
      update(shots[i], built, t - starts[i]);
      run.raf = requestAnimationFrame(frame);
    };
    run.raf = requestAnimationFrame(frame);
  }

  return { play, finish, running: () => !!run };
})();
