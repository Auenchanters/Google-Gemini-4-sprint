"""Deterministic 1920x1080 30 fps motion-graphics renderer for Ground Truth demo video.

Renders:
  - pitch/demo/cards/title_card.mp4   (4.0 s noir title card over dimmed street frame)
  - pitch/demo/cards/arch_card.mp4    (19.0 s animated architecture schematic)
  - pitch/demo/cards/end_card.mp4     (13.0 s calm centered end card)
  - pitch/demo/cards/checker_xray.mp4 (1.8 s edgy matter-switch on live Checker verdict)
  - pitch/demo/hero_frame.png         (1920x1080 hero still of the visual language)

Uses only self-hosted OFL fonts from ground-truth/src/ground_truth/web/assets/fonts/
and headless Edge/Chrome driven frame-by-frame via window.renderAt(t).
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = ROOT / "pitch" / "demo"
FONTS_DIR = ROOT / "ground-truth" / "src" / "ground_truth" / "web" / "assets" / "fonts"


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in (r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\ProgramData\chocolatey\bin\ffmpeg.exe"):
        if Path(cand).is_file():
            return cand
    raise RuntimeError("ffmpeg not found")


def _font_data_css() -> str:
    """Inline self-hosted OFL WOFF2 fonts as data URIs so offline HTML renders identically."""
    specs = [
        ("Archivo Condensed", "archivo-condensed-bold.woff2", 700),
        ("Inter", "inter-regular.woff2", 400),
        ("Inter", "inter-medium.woff2", 500),
        ("Inter", "inter-semibold.woff2", 600),
        ("Geist Mono", "geistmono-regular.woff2", 400),
        ("Geist Mono", "geistmono-medium.woff2", 500),
    ]
    blocks = []
    for family, fname, weight in specs:
        p = FONTS_DIR / fname
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        blocks.append(
            f"@font-face {{ font-family: '{family}'; font-weight: {weight}; font-style: normal; "
            f"src: url(data:font/woff2;base64,{b64}) format('woff2'); }}"
        )
    return "\n".join(blocks)


def _img_data_uri(path: Path) -> str:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _encode_sequence(frames_dir: Path, out_mp4: Path, fps: int = 30) -> None:
    ffmpeg = _find_ffmpeg()
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-framerate", str(fps),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-vf", "scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p",
            "-c:v", "libx264", "-crf", "16", "-preset", "medium",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )


def _render_html_clip(
    ctx: Any,
    html: str,
    *,
    duration_s: float,
    out_mp4: Path,
    work_dir: Path,
    hero_t: float | None = None,
    hero_path: Path | None = None,
    fps: int = 30,
) -> float:
    t0 = time.monotonic()
    frames_dir = work_dir / out_mp4.stem
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    page = ctx.new_page()
    try:
        page.set_content(html, wait_until="load")
        page.evaluate("() => document.fonts.ready")

        total_frames = int(round(duration_s * fps))
        hero_frame_idx = int(round(hero_t * fps)) if (hero_t is not None and hero_path is not None) else -1

        for idx in range(total_frames):
            t = idx / fps
            page.evaluate("(t) => window.renderAt(t)", t)
            fpath = frames_dir / f"f_{idx + 1:05d}.jpg"
            page.screenshot(path=str(fpath), type="jpeg", quality=93, full_page=False)
            if idx == hero_frame_idx and hero_path is not None:
                page.screenshot(path=str(hero_path), type="png", full_page=False)
    finally:
        page.close()

    _encode_sequence(frames_dir, out_mp4, fps=fps)
    shutil.rmtree(frames_dir, ignore_errors=True)
    elapsed = round(time.monotonic() - t0, 2)
    print(f"[cards] Rendered {out_mp4.name} ({duration_s:.1f}s, {total_frames}f) in {elapsed}s", flush=True)
    return elapsed


def _build_title_html(font_css: str, bg_uri: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden; background: #09090b;
  color: #f7f7f5; font-family: 'Inter', sans-serif; position: relative;
}}
.bg {{
  position: absolute; inset: 0; background: url('{bg_uri}') center/cover no-repeat;
  filter: grayscale(1) brightness(0.32) contrast(1.18);
  transform-origin: center center;
}}
.vignette {{
  position: absolute; inset: 0;
  background: radial-gradient(ellipse 75% 68% at 50% 48%, rgba(9,9,11,0.18) 0%, rgba(9,9,11,0.92) 100%);
}}
.center {{
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; padding: 80px;
}}
.kicker {{
  font-family: 'Geist Mono', monospace; font-size: 20px; letter-spacing: 0.24em;
  text-transform: uppercase; color: #a1a1aa; margin-bottom: 24px;
}}
h1 {{
  font-family: 'Archivo Condensed', sans-serif; font-weight: 700; font-size: 164px;
  line-height: 0.94; text-transform: uppercase; color: #f7f7f5;
  text-shadow: 0 20px 60px rgba(0,0,0,0.85);
}}
.rule {{
  width: 440px; height: 3px; background: #ff2233; margin: 28px 0 26px;
  transform-origin: center center;
}}
.sub {{
  font-family: 'Inter', sans-serif; font-weight: 500; font-size: 28px;
  color: #eaeae5; letter-spacing: 0.02em;
}}
.tag {{
  margin-top: 22px; font-family: 'Geist Mono', monospace; font-size: 18px;
  letter-spacing: 0.14em; text-transform: uppercase; color: #a1a1aa;
  border: 1px solid rgba(255,255,255,0.22); padding: 8px 18px; border-radius: 2px;
  background: rgba(9,9,11,0.72);
}}
</style></head><body>
<div class="bg" id="bg"></div>
<div class="vignette"></div>
<div class="center">
  <div class="kicker" id="kicker">GEMINI 4 SPRINTS · GAMING</div>
  <h1 id="title">GROUND TRUTH</h1>
  <div class="rule" id="rule"></div>
  <div class="sub" id="sub">A noir interrogation game where every suspect lies.</div>
  <div class="tag" id="tag">LIVE MULTI-AGENT · GEMINI-4-NEON · CLOUD RUN</div>
</div>
<script>
const easeOut = x => 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
window.renderAt = (t) => {{
  const bg = document.getElementById('bg');
  const k = document.getElementById('kicker');
  const h = document.getElementById('title');
  const r = document.getElementById('rule');
  const s = document.getElementById('sub');
  const g = document.getElementById('tag');

  bg.style.transform = `scale(${{(1.02 + 0.03 * (t / 4.0)).toFixed(4)}})`;
  const pH = easeOut(t / 0.85);
  h.style.opacity = pH;
  h.style.transform = `translateY(${{(20 * (1 - pH)).toFixed(2)}}px)`;
  h.style.letterSpacing = `${{(0.15 - 0.09 * pH).toFixed(4)}}em`;

  const pK = easeOut((t - 0.15) / 0.55);
  k.style.opacity = pK;

  const pR = easeOut((t - 0.45) / 0.65);
  r.style.transform = `scaleX(${{pR.toFixed(4)}})`;
  r.style.opacity = pR;

  const pS = easeOut((t - 0.85) / 0.65);
  s.style.opacity = pS;
  s.style.transform = `translateY(${{(12 * (1 - pS)).toFixed(2)}}px)`;

  const pG = easeOut((t - 1.25) / 0.6);
  g.style.opacity = pG;
}};
</script></body></html>"""


def _build_arch_html(font_css: str, live_url: str) -> str:
    clean_url = live_url.replace("https://", "").replace("http://", "")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden; background: #09090b;
  color: #f7f7f5; font-family: 'Inter', sans-serif; position: relative;
}}
.grid-bg {{
  position: absolute; inset: 0;
  background-image:
    linear-gradient(to right, rgba(255,255,255,0.035) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(255,255,255,0.035) 1px, transparent 1px);
  background-size: 48px 48px;
}}
.vignette {{
  position: absolute; inset: 0;
  background: radial-gradient(ellipse 90% 85% at 50% 48%, transparent 35%, rgba(0,0,0,0.72) 100%);
}}
.wrap {{
  position: relative; z-index: 2; width: 100%; height: 100%;
  padding: 46px 68px 116px; display: flex; flex-direction: column; justify-content: space-between;
}}
.header {{
  display: flex; justify-content: space-between; align-items: flex-end; gap: 24px;
  border-bottom: 1px solid rgba(255,255,255,0.16); padding-bottom: 18px;
}}
.eyebrow {{
  font-family: 'Geist Mono', monospace; font-size: 16px; letter-spacing: 0.18em;
  text-transform: uppercase; color: #a1a1aa; margin-bottom: 6px;
}}
h2 {{
  font-family: 'Archivo Condensed', sans-serif; font-weight: 700; font-size: 52px;
  line-height: 1.0; text-transform: uppercase; letter-spacing: 0.03em; color: #f7f7f5;
  white-space: nowrap;
}}
.pill-top {{
  font-family: 'Geist Mono', monospace; font-size: 15px; letter-spacing: 0.1em;
  text-transform: uppercase; color: #eaeae5; border: 1px solid rgba(255,255,255,0.28);
  padding: 10px 18px; border-radius: 3px; background: #131317; white-space: nowrap; flex-shrink: 0;
}}
.stage {{
  position: relative; height: 616px; margin: 26px 0 22px;
}}
svg.wires {{
  position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; z-index: 1;
}}
.wire {{ fill: none; stroke: rgba(255,255,255,0.22); stroke-width: 2.5; }}
.wire-active {{ fill: none; stroke: #f7f7f5; stroke-width: 3; stroke-linecap: round; }}
.wire-red {{ fill: none; stroke: #ff2233; stroke-width: 3.2; stroke-linecap: round; }}
.wire-blue {{ fill: none; stroke: #00d4ff; stroke-width: 3.2; stroke-linecap: round; }}

.node {{
  position: absolute; z-index: 2; background: #131317;
  border: 1.5px solid rgba(255,255,255,0.24); border-radius: 4px;
  padding: 18px 20px; box-shadow: 0 18px 42px rgba(0,0,0,0.55);
  overflow: hidden;
}}
.node.agent {{ padding: 14px 18px; }}
.node.paper {{
  background: #eaeae5; color: #09090b; border-color: #f7f7f5;
}}
.node.red {{ border-color: #ff2233; box-shadow: 0 0 28px rgba(255,34,51,0.16); }}
.node.blue {{ border-color: #00d4ff; box-shadow: 0 0 28px rgba(0,212,255,0.14); }}
.node .k {{
  font-family: 'Geist Mono', monospace; font-size: 13px; letter-spacing: 0.14em;
  text-transform: uppercase; color: #a1a1aa; margin-bottom: 5px;
}}
.node.paper .k {{ color: #3f3f46; }}
.node.red .k {{ color: #ff4d5a; }}
.node.blue .k {{ color: #38e2ff; }}
.node h3 {{
  font-family: 'Archivo Condensed', sans-serif; font-weight: 700; font-size: 30px;
  line-height: 1.02; text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 6px;
}}
.node.agent h3 {{ font-size: 27px; margin-bottom: 5px; }}
.node p {{ font-size: 16.5px; line-height: 1.38; color: #d4d4d8; }}
.node.agent p {{ font-size: 15.5px; line-height: 1.35; }}
.node.paper p {{ color: #18181b; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: 12px; }}
.chip {{
  font-family: 'Geist Mono', monospace; font-size: 12.5px; letter-spacing: 0.06em;
  padding: 4px 9px; border-radius: 2px; border: 1px solid rgba(255,255,255,0.22);
  color: #eaeae5; background: rgba(9,9,11,0.75);
}}
.node.paper .chip {{
  border-color: rgba(9,9,11,0.25); color: #09090b; background: rgba(9,9,11,0.08);
}}

/* Exact coordinates inside 1784 x 616 stage — generous spacing, zero overlap! */
#n-browser  {{ left: 0px;    top: 184px; width: 320px; height: 248px; }}
#n-fastapi  {{ left: 396px;  top: 146px; width: 376px; height: 324px; }}
#n-arch     {{ left: 868px;  top: 0px;   width: 420px; height: 138px; }}
#n-suspects {{ left: 868px;  top: 158px; width: 420px; height: 138px; }}
#n-checker  {{ left: 868px;  top: 316px; width: 420px; height: 138px; }}
#n-director {{ left: 868px;  top: 474px; width: 420px; height: 138px; }}
#n-vertex   {{ left: 1378px; top: 52px;  width: 406px; height: 248px; }}
#n-store    {{ left: 1378px; top: 344px; width: 406px; height: 224px; }}

.proof-bar {{
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px;
}}
.proof {{
  background: #131317; border: 1px solid rgba(255,255,255,0.18); border-radius: 3px;
  padding: 13px 20px; display: flex; justify-content: space-between; align-items: center; gap: 12px;
}}
.proof .lbl {{ font-family: 'Geist Mono', monospace; font-size: 13.5px; letter-spacing: 0.1em; text-transform: uppercase; color: #a1a1aa; white-space: nowrap; }}
.proof .val {{ font-family: 'Archivo Condensed', sans-serif; font-size: 24px; letter-spacing: 0.04em; color: #f7f7f5; text-transform: uppercase; white-space: nowrap; }}
.proof.is-red {{ border-color: rgba(255,34,51,0.65); }}
.proof.is-red .val {{ color: #ff4d5a; }}
</style></head><body>
<div class="grid-bg"></div>
<div class="vignette"></div>
<div class="wrap">
  <div class="header" id="hdr">
    <div>
      <div class="eyebrow">HOW GROUND TRUTH WORKS · LIVE MULTI-AGENT ARCHITECTURE</div>
      <h2>ONE MODEL · FOUR AGENTS · DETERMINISTIC LOCKS</h2>
    </div>
    <div class="pill-top">LIVE · {clean_url}</div>
  </div>

  <div class="stage">
    <svg class="wires" viewBox="0 0 1784 616">
      <!-- Browser -> FastAPI -->
      <path class="wire" d="M 320 308 L 396 308" />
      <path id="w-bf" class="wire-active" d="M 320 308 L 396 308" stroke-dasharray="76" stroke-dashoffset="76" />

      <!-- FastAPI -> 4 Agents (centers at y=69, 227, 385, 543) -->
      <path class="wire" d="M 772 220 C 820 220, 820 69, 868 69" />
      <path class="wire" d="M 772 278 C 820 278, 820 227, 868 227" />
      <path class="wire" d="M 772 340 C 820 340, 820 385, 868 385" />
      <path class="wire" d="M 772 400 C 820 400, 820 543, 868 543" />

      <path id="w-a1" class="wire-active" d="M 772 220 C 820 220, 820 69, 868 69" stroke-dasharray="220" stroke-dashoffset="220" />
      <path id="w-a2" class="wire-active" d="M 772 278 C 820 278, 820 227, 868 227" stroke-dasharray="140" stroke-dashoffset="140" />
      <path id="w-a3" class="wire-red"    d="M 772 340 C 820 340, 820 385, 868 385" stroke-dasharray="140" stroke-dashoffset="140" />
      <path id="w-a4" class="wire-blue"   d="M 772 400 C 820 400, 820 543, 868 543" stroke-dasharray="220" stroke-dashoffset="220" />

      <!-- 4 Agents -> Vertex AI (right column x=1378, y=52..300) -->
      <path class="wire" d="M 1288 69  C 1333 69,  1333 118, 1378 118" />
      <path class="wire" d="M 1288 227 C 1333 227, 1333 164, 1378 164" />
      <path class="wire" d="M 1288 385 C 1333 385, 1333 212, 1378 212" />
      <path class="wire" d="M 1288 543 C 1333 543, 1333 260, 1378 260" />

      <path id="w-v1" class="wire-active" d="M 1288 69  C 1333 69,  1333 118, 1378 118" stroke-dasharray="140" stroke-dashoffset="140" />
      <path id="w-v2" class="wire-active" d="M 1288 227 C 1333 227, 1333 164, 1378 164" stroke-dasharray="140" stroke-dashoffset="140" />
      <path id="w-v3" class="wire-red"    d="M 1288 385 C 1333 385, 1333 212, 1378 212" stroke-dasharray="220" stroke-dashoffset="220" />
      <path id="w-v4" class="wire-blue"   d="M 1288 543 C 1333 543, 1333 260, 1378 260" stroke-dasharray="340" stroke-dashoffset="340" />

      <!-- Agents -> Firestore (x=1378, y=456) -->
      <path class="wire" d="M 1288 456 L 1378 456" />
      <path id="w-fs" class="wire-active" d="M 1288 456 L 1378 456" stroke-dasharray="100" stroke-dashoffset="100" />
    </svg>

    <div class="node paper" id="n-browser">
      <div class="k">01 · CLIENT</div>
      <h3>BROWSER UI</h3>
      <p>Plain HTML, CSS &amp; JS with zero build step, strict CSP, and self-hosted OFL fonts.</p>
      <div class="chips"><span class="chip">ZERO MOCKS</span><span class="chip">PHONE READY</span></div>
    </div>

    <div class="node" id="n-fastapi">
      <div class="k">02 · GOOGLE CLOUD RUN</div>
      <h3>FASTAPI ENGINE</h3>
      <p>Deterministic GameEngine enforces stress cap 60 until 2 proven lies, SAIF prompt-injection &amp; leak scrubbing, and OCC versioned locks.</p>
      <div class="chips">
        <span class="chip">asia-south1</span>
        <span class="chip">--no-cpu-throttling</span>
        <span class="chip">SAIF GUARDRAILS</span>
      </div>
    </div>

    <div class="node agent" id="n-arch">
      <div class="k">AGENT 1 · PROCEDURAL WORLD</div>
      <h3>CASE ARCHITECT</h3>
      <p>Generates a universal noir city, hidden minute-by-minute timeline, secrets &amp; evidence.</p>
    </div>

    <div class="node agent" id="n-suspects">
      <div class="k">AGENTS 2–4 · ISOLATED MEMORY</div>
      <h3>SUSPECTS ×3</h3>
      <p>Each receives only events they witnessed plus their own secret. Innocent suspects lie too.</p>
    </div>

    <div class="node agent red" id="n-checker">
      <div class="k">AGENT 5 · FORENSIC VERDICT</div>
      <h3>CONTRADICTION CHECKER</h3>
      <p>Verifies pinned pairs against the hidden timeline. Two proven lies unlock Breaking.</p>
    </div>

    <div class="node agent blue" id="n-director">
      <div class="k">AGENT 6 · NON-BLOCKING ASYNC</div>
      <h3>ADAPTIVE DIRECTOR</h3>
      <p>Runs outside the case lock, injecting fresh evidence and holding-cell whispers.</p>
    </div>

    <div class="node paper" id="n-vertex">
      <div class="k">03 · VERTEX AI (GLOBAL)</div>
      <h3>GEMINI-4-NEON</h3>
      <p>Every agent shares one model at medium thinking with strict Pydantic JSON schemas — no hardcoded replies.</p>
      <div class="chips"><span class="chip">MEDIUM THINKING</span><span class="chip">STRUCTURED JSON</span></div>
    </div>

    <div class="node" id="n-store">
      <div class="k">04 · PERSISTENCE</div>
      <h3>CLOUD FIRESTORE</h3>
      <p>Stateless multi-instance session storage with atomic optimistic-concurrency transactions.</p>
      <div class="chips"><span class="chip">GT_STORE=firestore</span><span class="chip">OCC SAFE</span></div>
    </div>
  </div>

  <div class="proof-bar" id="proof">
    <div class="proof is-red">
      <span class="lbl">Confession Rule</span>
      <span class="val">Cap 60 → 2 Proven Lies</span>
    </div>
    <div class="proof">
      <span class="lbl">Hidden Truth</span>
      <span class="val">Never Sent to Browser</span>
    </div>
    <div class="proof">
      <span class="lbl">Quality Gate</span>
      <span class="val">34 Tests · 96.4% Coverage</span>
    </div>
  </div>
</div>
<script>
const easeOut = x => 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
function showNode(id, t, t0, dur=0.55) {{
  const el = document.getElementById(id);
  const p = easeOut((t - t0) / dur);
  el.style.opacity = p;
  el.style.transform = `translateY(${{(18 * (1 - p)).toFixed(2)}}px)`;
}}
function drawWire(id, len, t, t0, dur=0.55) {{
  const el = document.getElementById(id);
  const p = easeOut((t - t0) / dur);
  el.style.strokeDashoffset = (len * (1 - p)).toFixed(2);
  el.style.opacity = p > 0.01 ? 1 : 0;
}}
window.renderAt = (t) => {{
  const hdr = document.getElementById('hdr');
  hdr.style.opacity = easeOut(t / 0.5);

  showNode('n-browser', t, 0.3);
  drawWire('w-bf', 76, t, 1.0, 0.5);
  showNode('n-fastapi', t, 1.3);

  drawWire('w-a1', 220, t, 2.7, 0.55); showNode('n-arch', t, 3.0);
  drawWire('w-a2', 140, t, 4.1, 0.55); showNode('n-suspects', t, 4.4);
  drawWire('w-a3', 160, t, 5.6, 0.55); showNode('n-checker', t, 5.9);
  drawWire('w-a4', 240, t, 7.2, 0.55); showNode('n-director', t, 7.5);

  drawWire('w-v1', 160, t, 9.2, 0.55);
  drawWire('w-v2', 130, t, 9.4, 0.55);
  drawWire('w-v3', 220, t, 9.6, 0.55);
  drawWire('w-v4', 360, t, 9.8, 0.65);
  showNode('n-vertex', t, 9.8);

  drawWire('w-fs', 100, t, 11.4, 0.55);
  showNode('n-store', t, 11.6);

  const pf = document.getElementById('proof');
  const pp = easeOut((t - 13.4) / 0.65);
  pf.style.opacity = pp;
  pf.style.transform = `translateY(${{(14 * (1 - pp)).toFixed(2)}}px)`;
}};
</script></body></html>"""


def _build_end_html(font_css: str, bg_uri: str, live_url: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden; background: #09090b;
  color: #f7f7f5; font-family: 'Inter', sans-serif; position: relative;
}}
.bg {{
  position: absolute; inset: 0; background: url('{bg_uri}') center/cover no-repeat;
  filter: grayscale(1) brightness(0.28) contrast(1.15);
}}
.vignette {{
  position: absolute; inset: 0;
  background: radial-gradient(ellipse 70% 65% at 50% 48%, rgba(9,9,11,0.34) 0%, rgba(9,9,11,0.95) 100%);
}}
.center {{
  position: relative; z-index: 2; width: 100%; height: 100%;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; padding: 80px 120px;
}}
.eyebrow {{
  font-family: 'Geist Mono', monospace; font-size: 18px; letter-spacing: 0.22em;
  text-transform: uppercase; color: #a1a1aa; margin-bottom: 18px;
}}
h1 {{
  font-family: 'Archivo Condensed', sans-serif; font-weight: 700; font-size: 132px;
  line-height: 0.96; text-transform: uppercase; letter-spacing: 0.06em; color: #f7f7f5;
}}
.rule {{ width: 320px; height: 2px; background: #ff2233; margin: 26px 0 34px; }}
.links {{ display: flex; flex-direction: column; gap: 18px; align-items: center; }}
.url-card {{
  font-family: 'Geist Mono', monospace; font-size: 26px; font-weight: 500;
  color: #f7f7f5; background: rgba(19,19,23,0.92);
  border: 1.5px solid rgba(255,255,255,0.36); border-radius: 3px;
  padding: 16px 32px; letter-spacing: 0.02em;
}}
.url-card span {{ color: #a1a1aa; font-size: 16px; letter-spacing: 0.14em; text-transform: uppercase; margin-right: 16px; }}
.repo {{
  font-family: 'Geist Mono', monospace; font-size: 21px; color: #d4d4d8; letter-spacing: 0.03em;
}}
.author {{
  margin-top: 42px; font-family: 'Inter', sans-serif; font-weight: 500; font-size: 24px;
  color: #eaeae5; letter-spacing: 0.04em;
}}
.foot {{
  position: absolute; bottom: 44px; left: 0; right: 0; text-align: center;
  font-family: 'Geist Mono', monospace; font-size: 15px; letter-spacing: 0.12em;
  text-transform: uppercase; color: #71717a;
}}
</style></head><body>
<div class="bg" id="bg"></div>
<div class="vignette"></div>
<div class="center">
  <div class="eyebrow" id="e">PLAY LIVE RIGHT NOW</div>
  <h1 id="h">GROUND TRUTH</h1>
  <div class="rule" id="r"></div>
  <div class="links" id="l">
    <div class="url-card"><span>CLOUD RUN</span>{live_url}</div>
    <div class="repo">github.com/Auenchanters/Google-Gemini-4-sprint</div>
  </div>
  <div class="author" id="a">Utkarsh Singh Yadav  ·  Gemini 4 Sprints</div>
</div>
<div class="foot" id="f">VERTEX AI GEMINI-4-NEON (MEDIUM THINKING) · GOOGLE CLOUD RUN · CLOUD FIRESTORE</div>
<script>
const easeOut = x => 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
window.renderAt = (t) => {{
  document.getElementById('bg').style.transform = `scale(${{(1.04 - 0.02 * (t / 13.0)).toFixed(4)}})`;
  const p1 = easeOut(t / 0.8);
  const p2 = easeOut((t - 0.45) / 0.7);
  const p3 = easeOut((t - 0.9) / 0.7);
  const p4 = easeOut((t - 1.35) / 0.7);
  // Calm gentle fade-out over the final 1.2 s of the 13 s card
  const fade = t > 11.6 ? Math.max(0, 1 - (t - 11.6) / 1.4) : 1;
  document.body.style.opacity = fade.toFixed(4);
  document.getElementById('e').style.opacity = p1;
  document.getElementById('h').style.opacity = p1;
  document.getElementById('r').style.transform = `scaleX(${{p2.toFixed(4)}})`;
  document.getElementById('l').style.opacity = p3;
  document.getElementById('l').style.transform = `translateY(${{(12 * (1 - p3)).toFixed(2)}}px)`;
  document.getElementById('a').style.opacity = p4;
  document.getElementById('f').style.opacity = p4;
}};
</script></body></html>"""


def _make_xray_plate(src_png: Path, out_png: Path) -> None:
    """Create a crisp monochrome blueprint/x-ray schematic plate from the real Checker screenshot."""
    im = Image.open(src_png).convert("L").resize((1920, 1080), Image.Resampling.LANCZOS)
    edges = im.filter(ImageFilter.FIND_EDGES)
    e_arr = np.asarray(edges, dtype=np.float32)
    b_arr = np.asarray(im, dtype=np.float32)
    # Dark obsidian slate + crisp silver-white structural wirelines + faint halftone base
    val = np.clip(b_arr * 0.16 + e_arr * 1.45, 0, 255).astype(np.uint8)
    # Subtle scanlines every 4 px
    val[::4, :] = np.clip(val[::4, :].astype(np.int32) + 12, 0, 255).astype(np.uint8)
    rgb = np.stack([val, val, np.clip(val.astype(np.int32) + 6, 0, 255).astype(np.uint8)], axis=-1)
    Image.fromarray(rgb, mode="RGB").save(out_png)


def _build_xray_html(font_css: str, studio_uri: str, xray_uri: str, boxes: dict[str, Any]) -> str:
    boxes_json = json.dumps(boxes)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden; background: #09090b;
  position: relative; font-family: 'Geist Mono', monospace;
}}
img.layer {{ position: absolute; inset: 0; width: 1920px; height: 1080px; object-fit: cover; }}
#xray-wrap {{ position: absolute; inset: 0; overflow: hidden; }}
svg.hud {{ position: absolute; inset: 0; width: 1920px; height: 1080px; z-index: 5; pointer-events: none; }}
.scanline {{
  position: absolute; left: 0; right: 0; height: 3px; z-index: 6;
  background: linear-gradient(90deg, transparent, #00d4ff 20%, #ffffff 50%, #00d4ff 80%, transparent);
  box-shadow: 0 0 18px rgba(0,212,255,0.65);
}}
.badge {{
  position: absolute; top: 82px; right: 56px; z-index: 8;
  background: rgba(9,9,11,0.92); border: 1.5px solid #ff2233; color: #f7f7f5;
  padding: 10px 18px; font-size: 16px; letter-spacing: 0.14em; text-transform: uppercase;
}}
</style></head><body>
<img class="layer" src="{studio_uri}" alt="" />
<div id="xray-wrap"><img class="layer" src="{xray_uri}" alt="" /></div>
<div class="scanline" id="scan"></div>
<div class="badge" id="badge">CONTRADICTION CHECKER · TIMELINE VERIFICATION</div>
<svg class="hud" id="hud" viewBox="0 0 1920 1080"></svg>
<script>
const BOXES = {boxes_json};
const svg = document.getElementById('hud');
function addEl(tag, attrs, text=null) {{
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  if (text !== null) el.textContent = text;
  svg.appendChild(el);
  return el;
}}
function drawBracket(b, color, label) {{
  if (!b) return;
  const pad = 6, arm = 20;
  const x1 = b.x - pad, y1 = b.y - pad, x2 = b.x + b.w + pad, y2 = b.y + b.h + pad;
  addEl('rect', {{ x: x1, y: y1, width: x2 - x1, height: y2 - y1, fill: 'none', stroke: color, 'stroke-width': 1.5, 'stroke-dasharray': '6 6', opacity: 0.72 }});
  const corners = [
    `M ${{x1}} ${{y1+arm}} L ${{x1}} ${{y1}} L ${{x1+arm}} ${{y1}}`,
    `M ${{x2-arm}} ${{y1}} L ${{x2}} ${{y1}} L ${{x2}} ${{y1+arm}}`,
    `M ${{x1}} ${{y2-arm}} L ${{x1}} ${{y2}} L ${{x1+arm}} ${{y2}}`,
    `M ${{x2-arm}} ${{y2}} L ${{x2}} ${{y2}} L ${{x2}} ${{y2-arm}}`,
  ];
  for (const d of corners) addEl('path', {{ d, fill: 'none', stroke: color, 'stroke-width': 3.5 }});
  addEl('rect', {{ x: x1, y: Math.max(8, y1 - 30), width: label.length * 10.2 + 18, height: 24, fill: '#09090b', stroke: color, 'stroke-width': 1.5 }});
  addEl('text', {{ x: x1 + 9, y: Math.max(25, y1 - 13), fill: '#f7f7f5', 'font-size': 14, 'letter-spacing': '0.1em' }}, label);
}}
drawBracket(BOXES.card_a, '#ff2233', 'STATEMENT CLAIM');
drawBracket(BOXES.card_b, '#00d4ff', 'FORENSIC EVIDENCE');
drawBracket(BOXES.verdict, '#ff2233', 'CHECKER VERDICT · PROVEN LIE');
if (BOXES.card_a && BOXES.card_b) {{
  const ax = BOXES.card_a.x + BOXES.card_a.w / 2, ay = BOXES.card_a.y + BOXES.card_a.h / 2;
  const bx = BOXES.card_b.x + BOXES.card_b.w / 2, by = BOXES.card_b.y + BOXES.card_b.h / 2;
  addEl('line', {{ x1: ax, y1: ay, x2: bx, y2: by, stroke: '#ff2233', 'stroke-width': 3, 'stroke-dasharray': '10 6' }});
  addEl('circle', {{ cx: ax, cy: ay, r: 7, fill: '#ff2233' }});
  addEl('circle', {{ cx: bx, cy: by, r: 7, fill: '#00d4ff' }});
}}
window.renderAt = (t) => {{
  const wrap = document.getElementById('xray-wrap');
  const scan = document.getElementById('scan');
  const badge = document.getElementById('badge');
  let wipe = 1;
  if (t < 0.16) wipe = t / 0.16;
  else if (t > 1.62) wipe = Math.max(0, (1.80 - t) / 0.18);
  const clipPct = Math.round((1 - wipe) * 100);
  wrap.style.clipPath = `inset(0 0 ${{clipPct}}% 0)`;
  svg.style.opacity = Math.min(1, wipe * 1.15).toFixed(3);
  badge.style.opacity = Math.min(1, wipe * 1.15).toFixed(3);
  const scanY = Math.round((t / 1.80) * 1080);
  scan.style.top = `${{scanY}}px`;
  scan.style.opacity = (wipe > 0.1 ? 0.9 : 0);
}};
</script></body></html>"""


def render_all_cards(live_url: str, channel: str = "msedge", only: str | None = None) -> dict[str, Any]:
    cards_dir = DEMO_DIR / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    work_dir = cards_dir / "_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    font_css = _font_data_css()

    # Source stills from our improved 3D film frames
    street_still = ROOT / "pitch" / "before-after" / "after" / "film" / "01_street_crane.png"
    room_still = ROOT / "pitch" / "before-after" / "after" / "film" / "08_room_title.png"
    street_uri = _img_data_uri(street_still)
    room_uri = _img_data_uri(room_still)

    timings: dict[str, float] = {}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel=channel, headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080})

        if only in (None, "title"):
            timings["title_card"] = _render_html_clip(
                ctx,
                _build_title_html(font_css, street_uri),
                duration_s=4.0,
                out_mp4=cards_dir / "title_card.mp4",
                work_dir=work_dir,
                hero_t=2.4,
                hero_path=DEMO_DIR / "hero_frame.png",
            )
        if only in (None, "arch"):
            timings["arch_card"] = _render_html_clip(
                ctx,
                _build_arch_html(font_css, live_url),
                duration_s=18.5,
                out_mp4=cards_dir / "arch_card.mp4",
                work_dir=work_dir,
                hero_t=15.5,
                hero_path=DEMO_DIR / "arch_hero.png",
            )
        if only in (None, "end"):
            timings["end_card"] = _render_html_clip(
                ctx,
                _build_end_html(font_css, room_uri, live_url),
                duration_s=12.5,
                out_mp4=cards_dir / "end_card.mp4",
                work_dir=work_dir,
            )

        # Render exact DOM-aligned Checker matter-switch if live verdict_hero.png exists!
        verdict_hero = DEMO_DIR / "gameplay" / "verdict_hero.png"
        meta_file = DEMO_DIR / "gameplay" / "gameplay_meta.json"
        if only in (None, "xray") and verdict_hero.is_file() and meta_file.is_file():
            gmeta = json.loads(meta_file.read_text(encoding="utf-8"))
            boxes = {}
            for b in gmeta.get("beats", []):
                if b.get("dom_boxes"):
                    boxes = b["dom_boxes"]
                    break
            xray_plate = work_dir / "verdict_xray_plate.png"
            _make_xray_plate(verdict_hero, xray_plate)
            timings["checker_xray"] = _render_html_clip(
                ctx,
                _build_xray_html(font_css, _img_data_uri(verdict_hero), _img_data_uri(xray_plate), boxes),
                duration_s=1.8,
                out_mp4=cards_dir / "checker_xray.mp4",
                work_dir=work_dir,
                hero_t=0.9,
                hero_path=DEMO_DIR / "xray_hero.png",
            )

        ctx.close()
        browser.close()

    shutil.rmtree(work_dir, ignore_errors=True)
    return timings


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://ground-truth-fkxb2bf5qa-el.a.run.app")
    ap.add_argument("--channel", default="msedge")
    ap.add_argument("--only", default=None, choices=["title", "arch", "end", "xray"])
    args = ap.parse_args()
    timings = render_all_cards(args.url, channel=args.channel, only=args.only)
    print(json.dumps(timings, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
