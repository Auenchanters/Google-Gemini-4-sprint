"""Comprehensive evaluation and benchmarking harness for Ground Truth.

Evaluates five pillars with objective, reproducible metrics:
1. Backend static quality, strict typing, unit tests, and branch coverage
2. Backend HTTP latency, throughput, security headers, path-traversal safety, and model invariants
3. 2D game art manifest integrity and grayscale/neon-accent pixel compliance
4. Playable prototype asset integrity, JS logic E2E state machine, and cutscene media specs
5. 3D animated character quality (grayscale compliance, liveliness/motion, eye/face activity, exposure)

Usage:
    python benchmarks/run_eval.py --label baseline --out benchmarks/baseline.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GT_DIR = ROOT / "ground-truth"
PROTO_DIR = ROOT / "prototype"
FILM_OUT = PROTO_DIR / "film" / "out"
CUT_MEDIA = PROTO_DIR / "cutscenes" / "media"
WEB_ASSETS = GT_DIR / "src" / "ground_truth" / "web" / "assets"

# Character shots in prototype/film/out to benchmark (name -> (has_color_clue, face_roi_xywh_norm))
CHARACTER_SHOTS: dict[str, tuple[bool, tuple[float, float, float, float]]] = {
    "room_leon": (False, (0.38, 0.15, 0.24, 0.35)),
    "room_vera": (False, (0.35, 0.12, 0.28, 0.38)),
    "room_ada": (False, (0.38, 0.12, 0.24, 0.38)),
    "room_leon_broken": (False, (0.38, 0.15, 0.24, 0.38)),
    "room_title": (False, (0.38, 0.20, 0.24, 0.40)),
    "lobby": (False, (0.38, 0.28, 0.15, 0.35)),
    "lobby_leon": (False, (0.50, 0.28, 0.22, 0.35)),
    "street_detective": (False, (0.38, 0.18, 0.24, 0.55)),
    "apt9b": (True, (0.15, 0.45, 0.65, 0.45)),
}


@dataclass
class CheckResult:
    name: str
    passed: bool
    score: float
    details: dict[str, Any] = field(default_factory=dict)


def _run(cmd: list[str], cwd: Path, timeout: int = 120) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    dt = (time.perf_counter() - t0) * 1000.0
    return proc.returncode, proc.stdout, proc.stderr, dt


def eval_backend_quality() -> dict[str, Any]:
    """Run ruff format, ruff check, mypy --strict, and pytest --cov in ground-truth/."""
    checks: dict[str, Any] = {}
    for name, cmd in (
        ("ruff_format", ["uv", "run", "ruff", "format", "--check"]),
        ("ruff_check", ["uv", "run", "ruff", "check"]),
        ("mypy_strict", ["uv", "run", "mypy"]),
        ("pytest_cov", ["uv", "run", "pytest", "-q"]),
    ):
        rc, out, err, ms = _run(cmd, GT_DIR)
        entry: dict[str, Any] = {
            "passed": rc == 0,
            "duration_ms": round(ms, 1),
            "stdout_tail": "\n".join(out.strip().splitlines()[-10:]),
            "stderr_tail": "\n".join(err.strip().splitlines()[-5:]),
        }
        if name == "pytest_cov":
            m_cov = re.search(r"Total coverage:\s+([\d.]+)%", out)
            m_pass = re.search(r"(\d+)\s+passed", out)
            entry["coverage_pct"] = float(m_cov.group(1)) if m_cov else 0.0
            entry["tests_passed"] = int(m_pass.group(1)) if m_pass else 0
        checks[name] = entry

    passed_n = sum(1 for v in checks.values() if v["passed"])
    score = round(100.0 * passed_n / len(checks), 1)
    return {"score": score, "checks": checks}


def eval_backend_runtime_and_invariants() -> dict[str, Any]:
    """Benchmark FastAPI latency, security headers, path traversal safety, and Pydantic invariants."""
    script = r"""
import asyncio, json, statistics, time
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ground_truth.config import DEFAULT_MODEL, Settings, load_settings
from ground_truth.main import SECURITY_HEADERS, create_app
from ground_truth.models import Case, Meters, Suspect, TimelineEvent

t0 = time.perf_counter()
app = create_app(Settings(gemini_api_key=None, model=DEFAULT_MODEL))
cold_start_ms = (time.perf_counter() - t0) * 1000.0
client = TestClient(app)

# 1. Latency benchmark on /healthz (200 sequential requests)
lat_health = []
for _ in range(200):
    s = time.perf_counter()
    r = client.get("/healthz")
    lat_health.append((time.perf_counter() - s) * 1000.0)
    assert r.status_code == 200 and r.json() == {"status": "ok"}

# 2. Latency on index and static WebP asset
lat_index = []
for _ in range(50):
    s = time.perf_counter()
    r = client.get("/")
    lat_index.append((time.perf_counter() - s) * 1000.0)
    assert r.status_code == 200

# 3. Security headers & path traversal probes
r_root = client.get("/")
missing_sec = [k for k, v in SECURITY_HEADERS.items() if r_root.headers.get(k) != v]
traversal_codes = {}
for p in ("/../pyproject.toml", "/..%2fpyproject.toml", "/assets/../../config.py", "/.env"):
    traversal_codes[p] = client.get(p).status_code
traversal_safe = all(code in (400, 404) for code in traversal_codes.values())

# 4. Domain model & config invariant checks
invariants = {}
# Empty GT_MODEL should fall back to DEFAULT_MODEL
s_empty = load_settings({"GT_MODEL": ""})
invariants["empty_gt_model_fallback"] = (s_empty.model == DEFAULT_MODEL)

# Whitespace GEMINI_API_KEY should be treated as None
s_ws = load_settings({"GEMINI_API_KEY": "   "})
invariants["whitespace_api_key_none"] = (s_ws.gemini_api_key is None)

# Case culprit_id must belong to suspects
def _s(sid):
    return Suspect(suspect_id=sid, name=f"Name {sid}", role="porter", personality="calm", secret="debt", alibi="desk")

try:
    Case(
        title="T", city="C", setting="S", victim="V", culprit_id="NONEXISTENT",
        suspects=[_s("s1"), _s("s2"), _s("s3")],
        timeline=[TimelineEvent(minute=0, location="lobby", actors=["s1"], action="arrives")],
    )
    invariants["culprit_id_must_match_suspect"] = False
except ValidationError:
    invariants["culprit_id_must_match_suspect"] = True

# Duplicate suspect_ids should be rejected
try:
    Case(
        title="T", city="C", setting="S", victim="V", culprit_id="s1",
        suspects=[_s("s1"), _s("s1"), _s("s2")],
        timeline=[TimelineEvent(minute=0, location="lobby", actors=["s1"], action="arrives")],
    )
    invariants["unique_suspect_ids"] = False
except ValidationError:
    invariants["unique_suspect_ids"] = True

# Empty Case title/city/victim should be rejected
try:
    Case(
        title="", city="", setting="", victim="", culprit_id="s1",
        suspects=[_s("s1"), _s("s2"), _s("s3")],
        timeline=[TimelineEvent(minute=0, location="lobby", actors=["s1"], action="arrives")],
    )
    invariants["non_empty_case_fields"] = False
except ValidationError:
    invariants["non_empty_case_fields"] = True

# Meter bounds check
try:
    Meters(stress=105)
    invariants["meter_bounds_enforced"] = False
except ValidationError:
    invariants["meter_bounds_enforced"] = True

lat_sorted = sorted(lat_health)
print(json.dumps({
    "cold_start_ms": round(cold_start_ms, 2),
    "healthz_latency_ms": {
        "p50": round(statistics.median(lat_sorted), 3),
        "p95": round(lat_sorted[int(0.95 * len(lat_sorted))], 3),
        "p99": round(lat_sorted[int(0.99 * len(lat_sorted))], 3),
        "throughput_rps": round(len(lat_sorted) / (sum(lat_sorted) / 1000.0), 1),
    },
    "index_p50_ms": round(statistics.median(lat_index), 3),
    "missing_security_headers": missing_sec,
    "traversal_codes": traversal_codes,
    "traversal_safe": traversal_safe,
    "invariants": invariants,
}))
"""
    rc, out, err, _ = _run(["uv", "run", "python", "-c", script], GT_DIR)
    if rc != 0:
        return {"score": 0.0, "error": err or out}
    data = json.loads(out.strip().splitlines()[-1])
    inv = data["invariants"]
    passed_inv = sum(1 for v in inv.values() if v)
    sec_ok = (not data["missing_security_headers"]) and data["traversal_safe"]
    score = round(100.0 * ((passed_inv / len(inv)) * 0.7 + (1.0 if sec_ok else 0.0) * 0.3), 1)
    data["score"] = score
    return data


def _chroma_stats(arr_rgb: np.ndarray) -> dict[str, float]:
    """Measure color saturation violations on an RGB uint8 HxWx3 image array."""
    f = arr_rgb.astype(np.float32)
    cmax = f.max(axis=2)
    cmin = f.min(axis=2)
    chroma = cmax - cmin
    # Pixels with noticeable color (chroma > 14 out of 255 and not pitch black)
    colored = (chroma > 14.0) & (cmax > 25.0)
    strong_colored = (chroma > 28.0) & (cmax > 30.0)
    pct_colored = float(colored.mean() * 100.0)
    pct_strong = float(strong_colored.mean() * 100.0)
    # Classify dominant colored hue (red vs blue vs other/skin/warm)
    r, g, b = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    is_red = colored & (r > g + 18) & (r > b + 18) & ((g - b) < 25)
    is_blue = colored & (b > r + 15) & (b >= g - 10)
    is_skin_or_other = colored & (~is_red) & (~is_blue)
    return {
        "mean_chroma": round(float(chroma.mean()), 2),
        "p99_chroma": round(float(np.percentile(chroma, 99)), 2),
        "pct_colored_px": round(pct_colored, 3),
        "pct_strong_color_px": round(pct_strong, 3),
        "pct_red_px": round(float(is_red.mean() * 100.0), 3),
        "pct_blue_px": round(float(is_blue.mean() * 100.0), 3),
        "pct_skin_other_px": round(float(is_skin_or_other.mean() * 100.0), 3),
    }


def eval_2d_assets() -> dict[str, Any]:
    """Verify all 53 WebP assets against manifest.json and the grayscale/neon color rule."""
    manifest_path = WEB_ASSETS / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    missing = []
    dim_mismatches = []
    color_violations = []
    total_bytes = 0

    for item in manifest:
        fp = GT_DIR / "src" / "ground_truth" / "web" / item["file"]
        if not fp.is_file():
            missing.append(item["file"])
            continue
        total_bytes += fp.stat().st_size
        im = Image.open(fp).convert("RGB")
        if im.width != item["width"] or im.height != item["height"]:
            dim_mismatches.append({"id": item["id"], "expected": [item["width"], item["height"]], "actual": [im.width, im.height]})
        arr = np.asarray(im)
        cs = _chroma_stats(arr)
        if item["accent"] is None and cs["pct_strong_color_px"] > 1.0:
            color_violations.append({"id": item["id"], "name": item["name"], **cs})

    passed_ratio = (len(manifest) - len(missing) - len(dim_mismatches) - len(color_violations)) / max(1, len(manifest))
    return {
        "score": round(max(0.0, passed_ratio * 100.0), 1),
        "asset_count": len(manifest),
        "total_mb": round(total_bytes / 1e6, 2),
        "missing": missing,
        "dim_mismatches": dim_mismatches,
        "color_violations": color_violations,
    }


def eval_prototype_logic_and_refs() -> dict[str, Any]:
    """Validate prototype asset references, cutscene media specs, and JS game state machine."""
    # 1. Check all asset/media references in prototype HTML/CSS/JS
    html = (PROTO_DIR / "index.html").read_text(encoding="utf-8")
    css = (PROTO_DIR / "styles.css").read_text(encoding="utf-8")
    js = (PROTO_DIR / "game.js").read_text(encoding="utf-8")
    scenes_txt = (PROTO_DIR / "cutscenes" / "scenes.js").read_text(encoding="utf-8")

    missing_refs: list[str] = []
    # Check relative paths in html/css
    for pat in (r'src="([^"?]+)', r'poster="([^"?]+)', r'url\(([^)"\']+)'):
        for m in re.finditer(pat, html + "\n" + css):
            ref = m.group(1).strip()
            if not ref or ref.startswith(("http", "data:")):
                continue
            target = (PROTO_DIR / ref).resolve()
            if not target.is_file():
                missing_refs.append(ref)

    # Check scenes.js assets
    scenes_json = json.loads(scenes_txt[scenes_txt.index("{") :].rstrip().rstrip(";"))
    for sname, scene in scenes_json.items():
        for shot in scene["shots"]:
            if "video" in shot and not (PROTO_DIR / shot["video"]).is_file():
                missing_refs.append(f"scenes:{sname}:{shot['video']}")
            if "bg" in shot and not (WEB_ASSETS / (shot["bg"] + ".webp")).is_file():
                missing_refs.append(f"scenes:{sname}:{shot['bg']}")
            for it in shot.get("items", []):
                if "img" in it and not (WEB_ASSETS / (it["img"] + ".webp")).is_file():
                    missing_refs.append(f"scenes:{sname}:{it['img']}")

    # 2. Check rendered film media specs via ffprobe
    films_meta: dict[str, Any] = {}
    for fname in ("film_intro.mp4", "film_mid.mp4", "film_win.mp4", "film_loss.mp4", "title_rain.mp4"):
        fp = CUT_MEDIA / fname
        if not fp.is_file():
            missing_refs.append(f"cutscenes/media/{fname}")
            continue
        rc, out, _, _ = _run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate", "-of", "json", str(fp)],
            ROOT,
        )
        if rc == 0:
            info = json.loads(out)
            streams = info.get("streams", [])
            v = next((s for s in streams if s.get("codec_type") == "video"), {})
            a = next((s for s in streams if s.get("codec_type") == "audio"), {})
            films_meta[fname] = {
                "duration_s": round(float(info.get("format", {}).get("duration", 0)), 2),
                "size_mb": round(int(info.get("format", {}).get("size", 0)) / 1e6, 2),
                "resolution": f"{v.get('width')}x{v.get('height')}",
                "has_audio": bool(a),
            }

    # 3. Automated Node.js E2E behavioral & bug-probe eval of prototype/game.js + cutscene.js
    node_probe = r"""
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const protoDir = process.argv[1];
const gameCode = fs.readFileSync(path.join(protoDir, 'game.js'), 'utf8');
const cutCode = fs.readFileSync(path.join(protoDir, 'cutscenes', 'cutscene.js'), 'utf8');

function runSim(scenario) {
  const listeners = { doc: {}, win: {} };
  const elements = new Map();
  let intervalCount = 0, clearedIntervals = 0, pendingTimeouts = [];
  let cutCalls = [];

  function makeEl(id, tag = 'div') {
    const e = {
      id, tagName: tag.toUpperCase(), className: '', textContent: '', value: '', hidden: false, disabled: false,
      src: '', alt: '', style: { setProperty() {}, removeProperty() {} }, dataset: {}, children: [], attrs: {},
      classList: {
        _s: new Set(),
        add(...c) { c.forEach(x => this._s.add(x)); },
        remove(...c) { c.forEach(x => this._s.delete(x)); },
        toggle(x, f) { if (f === undefined) { this._s.has(x) ? this._s.delete(x) : this._s.add(x); } else if (f) this._s.add(x); else this._s.delete(x); },
        contains(x) { return this._s.has(x); },
      },
      _ev: {},
      addEventListener(k, fn) { (this._ev[k] ||= []).push(fn); },
      click() { if (this.onclick) this.onclick(); (this._ev.click || []).forEach(f => f({ target: this, preventDefault() {} })); },
      dispatch(k, ev = {}) { (this._ev[k] || []).forEach(f => f(Object.assign({ target: this, preventDefault() {} }, ev))); },
      setAttribute(k, v) { this.attrs[k] = String(v); },
      getAttribute(k) { return this.attrs[k]; },
      removeAttribute(k) { delete this.attrs[k]; },
      append(...kids) { kids.forEach(k => { if (k && typeof k === 'object') { k.parentElement = this; this.children.push(k); } }); },
      prepend(...kids) { kids.forEach(k => { if (k && typeof k === 'object') { k.parentElement = this; this.children.unshift(k); } }); },
      replaceChildren(...kids) { this.children = []; this.append(...kids); },
      remove() {},
      focus() {},
      pause() {},
      play() { return Promise.resolve(); },
      showModal() { this._open = true; },
      close() { this._open = false; },
      getBoundingClientRect() { return { left: 10, top: 20, width: 180, height: 120 }; },
      querySelector(sel) {
        const m = sel.match(/\[data-id="([^"]+)"\]/);
        if (m) return this.children.find(c => c.dataset && c.dataset.id === m[1]) || null;
        return null;
      },
      querySelectorAll(sel) {
        if (sel === '.card') return this.children.filter(c => c.className.includes('card'));
        return [];
      },
      closest() { return null; },
      isConnected: true,
    };
    if (id) elements.set('#' + id, e);
    return e;
  }

  for (const id of ['title','brief','room','board','end','hud','title-rain','brief-suspects','brief-clues','nav-room','nav-board','card-count','accuse-btn','cred-pips','suspect-tabs','stage-img','stage-name','stage-role','pulse','pulse-label','log','tactics','questions','ask-form','ask-input','board-cards','strings','pin-btn','verdict','end-img','end-stamp','e-h','end-body','timeline','restart','start-btn','accuse-dlg','accuse-opts']) {
    makeEl(id);
  }
  elements.get('#cred-pips').parentElement = makeEl('cred-wrap');

  const ctx = {
    console: { assert(ok, msg) { if (!ok) throw new Error('ASSERT: ' + msg); }, log() {} },
    matchMedia: () => ({ matches: false }),
    setInterval(fn) { intervalCount++; return { id: intervalCount, fn }; },
    clearInterval() { clearedIntervals++; },
    setTimeout(fn, ms) { pendingTimeouts.push({ fn, ms }); return pendingTimeouts.length; },
    clearTimeout() {},
    requestAnimationFrame(fn) { return 1; },
    cancelAnimationFrame() {},
    addEventListener(k, fn) { (listeners.win[k] ||= []).push(fn); },
    scrollTo() {},
    location: { reload() {} },
    CUT: {
      play(name, cb) { cutCalls.push(name); if (cb) cb(); },
      finish() {},
      running: () => false,
    },
    document: {
      body: makeEl('body', 'body'),
      querySelector(sel) {
        if (elements.has(sel)) return elements.get(sel);
        const m = sel.match(/^#([a-z-]+)\s+h1/);
        if (m) return makeEl(m[1] + '-h', 'h2');
        const m2 = sel.match(/^#board-cards\s+\[data-id="([^"]+)"\]/);
        if (m2) return elements.get('#board-cards').children.find(c => c.dataset && c.dataset.id === m2[1]) || null;
        return null;
      },
      querySelectorAll(sel) {
        if (sel === '.screen') return ['title','brief','room','board','end'].map(id => elements.get('#' + id));
        return [];
      },
      createElement: (tag) => makeEl('', tag),
      createElementNS: (ns, tag) => makeEl('', tag),
      addEventListener(k, fn) { (listeners.doc[k] ||= []).push(fn); },
    },
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(gameCode + '\n;this.__exposed = { state, ask, check, accuse, go, CARDS, SUSPECTS, BREAK, renderBoard };', ctx);
  const g = ctx.__exposed;
  return { g, elements, cutCalls, pendingTimeouts, getIntervalStats: () => ({ intervalCount, clearedIntervals }) };
}

const results = {};

// Test 1: Full winning playthrough
{
  const s = runSim('win');
  s.g.go('room');
  // Ask Vera where -> V_where, pin with E_cctv -> veraBroken=true
  s.g.state.suspect = 'vera';
  s.g.ask('where', 'Where were you?');
  s.g.state.selected = ['V_where', 'E_cctv'];
  s.elements.get('#pin-btn').click();
  // Ask Vera again -> V_truth (schedules mid cutscene)
  s.g.ask('where', 'Where were you?');
  // Ask Leon where, last, keys -> pin 3 lies to push stress >= 100
  s.g.state.suspect = 'leon';
  s.g.ask('where', 'Where?');
  s.g.ask('last', 'Last?');
  s.g.ask('keys', 'Keys?');
  for (const pair of [['L_where', 'V_truth'], ['L_last', 'E_print'], ['L_keys', 'E_keys']]) {
    s.g.state.selected = pair;
    s.elements.get('#pin-btn').click();
  }
  s.g.accuse('leon');
  results.win_path_works = (s.g.state.over === true && s.cutCalls.includes('win') && s.elements.get('#e-h').textContent === 'Confession');
  results.win_final_stress = s.g.state.stress.leon;
}

// Test 2: Bug probe - unrecognized spam question should NOT raise suspect stress
{
  const s = runSim('spam');
  s.g.state.suspect = 'leon';
  s.g.state.tactic = 'bad';
  const before = s.g.state.stress.leon;
  s.g.ask(undefined, 'asdfghjkl gibberish');
  results.gibberish_does_not_farm_stress = (s.g.state.stress.leon === before);
}

// Test 3: Bug probe - delayed mid cutscene must NOT fire after game is already over
{
  const s = runSim('mid_after_over');
  s.g.state.suspect = 'vera';
  s.g.state.veraBroken = true;
  s.g.ask('where', 'Where were you?');
  s.g.accuse('ada'); // game over (loss)
  const beforeCuts = s.cutCalls.length;
  s.pendingTimeouts.forEach(t => t.fn());
  results.mid_cutscene_guarded_after_gameover = (s.cutCalls.length === beforeCuts);
}

// Test 4: Bug probe - post-gameover ask() should be ignored
{
  const s = runSim('post_over_ask');
  s.g.accuse('ada'); // triggers over=true
  const logBefore = s.elements.get('#log').children.length;
  s.g.ask('where', 'After game over');
  results.ask_blocked_after_gameover = (s.elements.get('#log').children.length === logBefore);
}

// Test 5: Bug probe - static check in cutscene.js for Escape listener on document + muted fallback on play()
results.cutscene_escape_on_document = /document\.addEventListener\(\s*['"]keydown['"]/.test(cutCode);
results.cutscene_autoplay_muted_fallback = /v\.muted\s*=\s*true/.test(cutCode);
results.cutscene_video_buffer_cleanup = /src\s*=\s*['"]['"]/.test(cutCode) || /removeAttribute\(\s*['"]src['"]\s*\)/.test(cutCode);

// Test 6: Bug probe - title video pauses when leaving title screen
results.title_video_pauses_offscreen = /title-rain[\s\S]{0,120}\.pause\(\)/.test(gameCode) && /id\s*===\s*['"]title['"]/.test(gameCode);

console.log(JSON.stringify(results));
"""
    rc, out, err, _ = _run(["node", "-e", node_probe, str(PROTO_DIR)], ROOT)
    sim = json.loads(out.strip().splitlines()[-1]) if rc == 0 else {"error": err or out}

    checks = [v for k, v in sim.items() if isinstance(v, bool)]
    ref_ok = len(missing_refs) == 0
    score = round(100.0 * ((sum(checks) / max(1, len(checks))) * 0.7 + (1.0 if ref_ok else 0.0) * 0.3), 1)
    return {
        "score": score,
        "missing_refs": missing_refs,
        "films_media": films_meta,
        "behavioral_eval": sim,
    }


def eval_character_shot(shot_name: str, has_color_clue: bool, roi: tuple[float, float, float, float]) -> dict[str, Any]:
    """Quantitatively benchmark a rendered 3D character shot from its MP4 frames."""
    mp4 = FILM_OUT / f"{shot_name}.mp4"
    if not mp4.is_file():
        return {"error": f"missing {mp4}"}

    # Sample up to 24 evenly spaced frames across the clip using ffmpeg rawvideo pipe
    rc_info, out_info, _, _ = _run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,nb_frames", "-of", "json", str(mp4)],
        ROOT,
    )
    st = json.loads(out_info)["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    # Decode at 4 fps (4 frames/sec across full clip) at 640x360 for fast exact analysis
    sw, sh = 640, 360
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"fps=6,scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
        check=True,
    )
    raw = np.frombuffer(proc.stdout, dtype=np.uint8)
    n_frames = len(raw) // (sw * sh * 3)
    frames = raw[: n_frames * sw * sh * 3].reshape((n_frames, sh, sw, 3))

    # 1. Grayscale compliance (check skin/other chroma violations; allow red blood only if has_color_clue)
    chroma_list = []
    skin_color_pcts = []
    any_color_pcts = []
    for f in frames[:: max(1, n_frames // 8)]:
        cs = _chroma_stats(f)
        chroma_list.append(cs["mean_chroma"])
        skin_color_pcts.append(cs["pct_skin_other_px"])
        any_color_pcts.append(cs["pct_colored_px"])

    avg_skin_color = float(np.mean(skin_color_pcts))
    avg_any_color = float(np.mean(any_color_pcts))
    violation_pct = avg_skin_color if has_color_clue else avg_any_color
    # 0% colored pixels -> 100 score; 1% -> ~60; 3%+ -> 0
    grayscale_score = max(0.0, min(100.0, 100.0 - violation_pct * 35.0))

    # 2. Motion & Character Liveliness in ROI (face/upper-body) vs background
    rx, ry, rw, rh = roi
    x0, y0, x1, y1 = int(rx * sw), int(ry * sh), int((rx + rw) * sw), int((ry + rh) * sh)
    gray = frames.mean(axis=3)  # (N, H, W)
    diffs = np.abs(np.diff(gray, axis=0))  # (N-1, H, W)
    roi_diffs = diffs[:, y0:y1, x0:x1]
    mean_roi_motion = float(roi_diffs.mean())
    p95_roi_motion = float(np.percentile(roi_diffs, 95))
    # Upper-face / eye band (top 45% of face ROI) activity
    ey1 = y0 + max(4, int((y1 - y0) * 0.45))
    eye_diffs = diffs[:, y0:ey1, x0:x1]
    eye_peak = float(np.percentile(eye_diffs, 99))
    eye_temporal_std = float(gray[:, y0:ey1, x0:x1].std(axis=0).mean())

    # Target ideal noir motion: alive (not frozen < 0.8, not chaotic > 18)
    liveliness_score = min(100.0, (mean_roi_motion / 2.2) * 60.0 + (p95_roi_motion / 10.0) * 40.0)
    eye_activity_score = min(100.0, (eye_peak / 14.0) * 60.0 + (eye_temporal_std / 5.0) * 40.0)

    # 3. Noir exposure, clipping & face readability
    mid = gray[n_frames // 2]
    pct_clipped_white = float((mid > 248.0).mean() * 100.0)
    roi_mid = mid[y0:y1, x0:x1]
    face_luma = float(roi_mid.mean())
    face_contrast = float(roi_mid.std())
    # Good noir face has contrast 25-75, clipped whites < 1.5%
    clip_penalty = max(0.0, (pct_clipped_white - 0.5) * 18.0)
    contrast_score = min(100.0, (face_contrast / 42.0) * 100.0)
    exposure_score = max(0.0, min(100.0, contrast_score - clip_penalty))

    composite = round(
        0.35 * grayscale_score + 0.30 * liveliness_score + 0.15 * eye_activity_score + 0.20 * exposure_score,
        1,
    )
    return {
        "composite_score": composite,
        "frames_sampled": n_frames,
        "grayscale_score": round(grayscale_score, 1),
        "color_violation_pct": round(violation_pct, 3),
        "avg_mean_chroma": round(float(np.mean(chroma_list)), 2),
        "liveliness_score": round(liveliness_score, 1),
        "mean_roi_motion": round(mean_roi_motion, 3),
        "p95_roi_motion": round(p95_roi_motion, 3),
        "eye_activity_score": round(eye_activity_score, 1),
        "eye_peak_delta": round(eye_peak, 2),
        "eye_temporal_std": round(eye_temporal_std, 2),
        "exposure_score": round(exposure_score, 1),
        "pct_clipped_white": round(pct_clipped_white, 3),
        "face_luma_mean": round(face_luma, 1),
        "face_contrast_std": round(face_contrast, 1),
    }


def eval_3d_characters() -> dict[str, Any]:
    """Evaluate every 3D animated character shot."""
    shots: dict[str, Any] = {}
    for name, (has_clue, roi) in CHARACTER_SHOTS.items():
        shots[name] = eval_character_shot(name, has_clue, roi)
    valid = [v["composite_score"] for v in shots.values() if "composite_score" in v]
    avg = round(float(np.mean(valid)), 1) if valid else 0.0
    avg_gray = round(float(np.mean([v["grayscale_score"] for v in shots.values() if "grayscale_score" in v])), 1)
    avg_live = round(float(np.mean([v["liveliness_score"] for v in shots.values() if "liveliness_score" in v])), 1)
    return {
        "score": avg,
        "avg_grayscale_score": avg_gray,
        "avg_liveliness_score": avg_live,
        "shots": shots,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="run")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    report: dict[str, Any] = {
        "label": args.label,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "pillars": {},
    }
    report["pillars"]["backend_quality"] = eval_backend_quality()
    report["pillars"]["backend_runtime_invariants"] = eval_backend_runtime_and_invariants()
    report["pillars"]["art_2d_assets"] = eval_2d_assets()
    report["pillars"]["prototype_logic_and_refs"] = eval_prototype_logic_and_refs()
    report["pillars"]["characters_3d"] = eval_3d_characters()

    scores = [p["score"] for p in report["pillars"].values()]
    report["overall_score"] = round(float(statistics.mean(scores)), 1)

    text = json.dumps(report, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps({
        "label": report["label"],
        "overall_score": report["overall_score"],
        "pillar_scores": {k: v["score"] for k, v in report["pillars"].items()},
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
