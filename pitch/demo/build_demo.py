"""Master assembler for Ground Truth submission demo video.

Builds:
  1. pitch/demo/proof_in_motion.mp4         (14 s hook + live handoff proof)
  2. pitch/demo/ground-truth-demo.mp4       (master 1920x1080 30 fps H.264/AAC, -14 LUFS / -1 dBTP)
  3. pitch/demo/ground-truth-demo-light.mp4 (web copy < 100 MB, faststart)

All video cuts, captions, voice cues, and music hits share one clock (timeline_manifest.json).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = ROOT / "pitch" / "demo"
FILM_OUT = ROOT / "prototype" / "film" / "out"
FONTS_SRC = ROOT / "studio" / "assets" / "fonts"
LEMO_PY = ROOT / "resources" / "skills" / "lemo-opuscar" / ".venv" / "Scripts" / "python.exe"


def _find_ffmpeg() -> tuple[str, str]:
    ff = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
    fp = str(Path(ff).with_name("ffprobe.exe"))
    return ff, fp


def _probe_dur(ffprobe: str, path: Path) -> float:
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return float(out)


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def _load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for p in (FONTS_SRC / name, Path(r"C:\Windows\Fonts\segoeui.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")):
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()  # type: ignore[return-value]


def _draw_caption_on(im: Image.Image, text: str, *, position: str = "bottom") -> None:
    """Draw a high-contrast burned-in caption bar onto an RGBA 1920x1080 overlay (TYP-10, REV-04)."""
    draw = ImageDraw.Draw(im)
    font = _load_font("Inter-SemiBold.ttf", 34)
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=font) <= 1360:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:2]

    line_h = 44
    max_w = max(draw.textlength(ln, font=font) for ln in lines)
    pad_x, pad_y = 32, 14
    box_w = int(max_w) + pad_x * 2
    box_h = len(lines) * line_h + pad_y * 2
    x0 = (1920 - box_w) // 2
    # 'high_bottom' sits cleanly in the dark gap between board cards (y<=921) and neon-red verdict (y>=1010)!
    y0 = (998 - box_h) if position == "high_bottom" else (1046 - box_h)

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=4,
        fill=(9, 9, 11, 232),
        outline=(255, 255, 255, 62),
        width=1,
    )
    for i, ln in enumerate(lines):
        lw = draw.textlength(ln, font=font)
        draw.text(((1920 - int(lw)) // 2, y0 + pad_y + i * line_h + 2), ln, font=font, fill=(247, 247, 245, 255))


def _make_chrome_overlay_png(
    out_png: Path,
    *,
    live_url: str,
    wait_cut_s: float = 0.0,
    lower_third: str | None = None,
    section_tag: str | None = None,
    caption: str | None = None,
    caption_pos: str = "bottom",
) -> None:
    """Composite top live Cloud Run chrome bar + optional wait-cut + lower-third + caption."""
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    f_mono = _load_font("GeistMono[wght].ttf", 17)
    f_mono_sm = _load_font("GeistMono[wght].ttf", 15)
    f_bold = _load_font("Inter-SemiBold.ttf", 21)

    draw.rectangle([0, 0, 1920, 42], fill=(9, 9, 11, 248))
    draw.line([(0, 41), (1920, 41)], fill=(255, 255, 255, 44), width=1)

    draw.ellipse([22, 15, 34, 27], fill=(255, 34, 51, 255))
    draw.text((44, 11), f"LIVE  ·  {live_url}", font=f_mono, fill=(247, 247, 245, 255))

    if wait_cut_s >= 2.0:
        wc_text = f"WAIT CUT  ·  {wait_cut_s:.0f}s LIVE GEMINI CALL TRIMMED"
        tw = draw.textlength(wc_text, font=f_mono_sm)
        x0 = int((1920 - tw) / 2) - 14
        draw.rounded_rectangle(
            [x0, 7, x0 + int(tw) + 28, 35],
            radius=3,
            fill=(24, 24, 28, 255),
            outline=(255, 34, 51, 225),
            width=1,
        )
        draw.text((x0 + 14, 12), wc_text, font=f_mono_sm, fill=(247, 247, 245, 255))
    elif section_tag:
        tw = draw.textlength(section_tag, font=f_mono_sm)
        draw.text((int((1920 - tw) / 2), 12), section_tag, font=f_mono_sm, fill=(161, 161, 170, 255))

    rt = "MODEL: gemini-4-neon (medium thinking)  ·  VERTEX AI"
    rw = draw.textlength(rt, font=f_mono_sm)
    draw.text((1920 - int(rw) - 24, 12), rt, font=f_mono_sm, fill=(212, 212, 216, 255))

    if lower_third:
        tw = draw.textlength(lower_third, font=f_bold)
        bx0, by0 = 36, 892
        bx1, by1 = bx0 + int(tw) + 46, by0 + 46
        draw.rounded_rectangle(
            [bx0, by0, bx1, by1],
            radius=3,
            fill=(9, 9, 11, 230),
            outline=(255, 255, 255, 72),
            width=1,
        )
        draw.rectangle([bx0, by0, bx0 + 5, by1], fill=(255, 34, 51, 255))
        draw.text((bx0 + 20, by0 + 10), lower_third, font=f_bold, fill=(247, 247, 245, 255))

    if caption:
        _draw_caption_on(im, caption, position=caption_pos)

    im.save(out_png)


def _make_hook_super_png(out_png: Path, headline: str, sub: str, caption: str) -> None:
    """Render bold noir hook title + burned-in caption over 3D showcase shots."""
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    f_head = _load_font("Archivo[wdth,wght].ttf", 90)
    f_sub = _load_font("GeistMono[wght].ttf", 21)

    hw = draw.textlength(headline, font=f_head)
    sw = draw.textlength(sub, font=f_sub)
    box_w = int(max(hw, sw)) + 64
    x0, y0 = 72, 742
    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + 162],
        radius=3,
        fill=(9, 9, 11, 206),
        outline=(255, 255, 255, 48),
        width=1,
    )
    draw.rectangle([x0, y0, x0 + 6, y0 + 162], fill=(255, 34, 51, 255))
    draw.text((x0 + 30, y0 + 20), headline, font=f_head, fill=(247, 247, 245, 255))
    draw.text((x0 + 32, y0 + 118), sub, font=f_sub, fill=(212, 212, 216, 255))
    _draw_caption_on(im, caption, position="bottom")
    im.save(out_png)


def _make_caption_only_png(out_png: Path, text: str, *, position: str = "bottom") -> None:
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    _draw_caption_on(im, text, position=position)
    im.save(out_png)


def _normalize_3d_shot(
    ffmpeg: str,
    src: Path,
    dst: Path,
    dur_s: float,
    overlay_png: Path | None = None,
) -> None:
    if overlay_png is None:
        _run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-i", str(src), "-t", f"{dur_s:.3f}",
                "-vf", "fps=30,scale=1920:1080:flags=lanczos,setsar=1,vignette=PI/6,format=yuv420p",
                "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an",
                str(dst),
            ]
        )
    else:
        _run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-i", str(src), "-i", str(overlay_png), "-t", f"{dur_s:.3f}",
                "-filter_complex",
                "[0:v]fps=30,scale=1920:1080:flags=lanczos,setsar=1,vignette=PI/6[base];"
                "[base][1:v]overlay=0:0:eof_action=repeat,format=yuv420p[v]",
                "-map", "[v]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an",
                str(dst),
            ]
        )


def _frame_gameplay_clip(
    ffmpeg: str,
    src: Path,
    dst: Path,
    chrome_png: Path,
    *,
    trim_dur_s: float | None = None,
    hold_tail_s: float = 0.0,
) -> None:
    """Fit 1920x1080 gameplay cleanly below 42px live top chrome bar with optional readable tail hold."""
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-i", str(chrome_png)]
    if trim_dur_s is not None:
        cmd += ["-t", f"{trim_dur_s:.3f}"]
    tpad = f",tpad=stop_mode=clone:stop_duration={hold_tail_s:.2f}" if hold_tail_s > 0.05 else ""
    cmd += [
        "-filter_complex",
        f"[0:v]fps=30{tpad},scale=1846:1038:flags=lanczos,pad=1920:1080:37:42:color=#09090b[gp];"
        "[gp][1:v]overlay=0:0,setsar=1,format=yuv420p[v]",
        "-map", "[v]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an",
        str(dst),
    ]
    _run(cmd)


def _burn_multi_captions(
    ffmpeg: str,
    src_video: Path,
    dst_video: Path,
    timed_caps: list[tuple[float, float, str]],
    work_dir: Path,
    prefix: str,
) -> None:
    """Fast per-clip timed caption burn (only 1-3 overlays on a single short card clip!)."""
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(src_video)]
    fc: list[str] = []
    prev = "[0:v]"
    for idx, (t0, t1, txt) in enumerate(timed_caps, start=1):
        png = work_dir / f"{prefix}_cap_{idx}.png"
        _make_caption_only_png(png, txt)
        cmd += ["-i", str(png)]
        lbl = f"[v{idx}]"
        fc.append(f"{prev}[{idx}:v]overlay=0:0:enable='between(t,{t0:.2f},{t1:.2f})'{lbl}")
        prev = lbl
    cmd += [
        "-filter_complex", ";".join(fc) + f";{prev}format=yuv420p[vout]",
        "-map", "[vout]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an",
        str(dst_video),
    ]
    _run(cmd)


def _loudnorm_two_pass(ffmpeg: str, raw_wav: Path, mastered_wav: Path) -> dict[str, Any]:
    """Two-pass EBU R128 loudness normalization to -14.0 LUFS / -1.0 dBTP (SND-08)."""
    p1 = subprocess.run(
        [ffmpeg, "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    stats = json.loads(p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1])
    af = (
        f"loudnorm=I=-14:TP=-1.0:LRA=11:"
        f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=json"
    )
    p2 = subprocess.run(
        [ffmpeg, "-y", "-i", str(raw_wav), "-af", af, "-ar", "48000", "-ac", "2", str(mastered_wav)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(p2.stderr[p2.stderr.rfind("{") : p2.stderr.rfind("}") + 1])


def build_demo(live_url: str) -> dict[str, Any]:
    t_start = time.monotonic()
    ffmpeg, ffprobe = _find_ffmpeg()
    gp_dir = DEMO_DIR / "gameplay"
    gmeta = json.loads((gp_dir / "gameplay_meta.json").read_text(encoding="utf-8"))
    cards_dir = DEMO_DIR / "cards"
    work = DEMO_DIR / "_build_work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)

    beat_map: dict[str, dict[str, Any]] = {b["beat_id"]: b for b in gmeta["beats"]}

    clips: list[tuple[str, Path, float]] = []
    cues: dict[str, float] = {}
    wait_cut_times: list[float] = []
    captions: list[dict[str, Any]] = []
    narration: list[dict[str, Any]] = []
    cur_t = 0.0

    def add_clip(cid: str, path: Path, cue_key: str | None = None, wait_cut: bool = False) -> tuple[float, float]:
        nonlocal cur_t
        d = _probe_dur(ffprobe, path)
        t0 = cur_t
        if cue_key:
            cues[cue_key] = round(t0, 2)
        if wait_cut:
            wait_cut_times.append(round(t0, 2))
        clips.append((cid, path, d))
        cur_t += d
        return t0, cur_t

    def add_narr(vid: str, start_s: float, max_end_s: float, spoken: str, speed: float = 0.96) -> None:
        narration.append({"id": vid, "start_s": round(start_s, 2), "max_end_s": round(max_end_s, 2), "text": spoken, "speed": speed})

    def log_cap(start_s: float, end_s: float, text: str) -> None:
        captions.append({"start_s": round(start_s, 2), "end_s": round(end_s, 2), "text": text})

    # === 1. COLD OPEN (8.0 s) ===
    c_open = work / "cap_open.png"
    open_cap = "A rain-soaked city. A new murder every game. Zero scripted dialogue."
    _make_caption_only_png(c_open, open_cap)
    s_street = work / "01_street_crane.mp4"
    _normalize_3d_shot(ffmpeg, FILM_OUT / "street_crane.mp4", s_street, dur_s=8.0, overlay_png=c_open)
    t0, t1 = add_clip("cold_open", s_street, cue_key="cold_open")
    add_narr("v01_open", t0 + 0.7, t1 - 0.3, "A rain-soaked city. A fresh crime every night. Zero scripted dialogue.")
    log_cap(t0, t1, open_cap)

    # === 2. TITLE CARD (4.0 s) ===
    s_title = work / "02_title_card.mp4"
    title_cap = "GROUND TRUTH — multi-agent noir interrogation on Gemini 4 Neon."
    _burn_multi_captions(ffmpeg, cards_dir / "title_card.mp4", s_title, [(0.3, 3.8, title_cap)], work, "title")
    t0, t1 = add_clip("title_card", s_title, cue_key="title")
    add_narr("v02_title", t0 + 0.4, t1 - 0.2, "This is Ground Truth.")
    log_cap(t0 + 0.3, t1 - 0.2, title_cap)

    # === 3. HOOK IN THREE LINES (15.8 s) ===
    h1_cap = "Three isolated Gemini suspects — each knows only what they saw."
    ov_h1 = work / "ov_hook1.png"
    _make_hook_super_png(ov_h1, "THREE SUSPECTS.", "EACH KNOWS ONLY WHAT THEY WITNESSED.", h1_cap)
    for name, src_name in (("h1_leon", "room_leon.mp4"), ("h1_vera", "room_vera.mp4"), ("h1_ada", "room_ada.mp4")):
        dst = work / f"{name}.mp4"
        _normalize_3d_shot(ffmpeg, FILM_OUT / src_name, dst, dur_s=2.0, overlay_png=ov_h1)
        add_clip(name, dst, cue_key="hook1" if name == "h1_leon" else None)
    add_narr("v03_hook1", cues["hook1"] + 0.25, cur_t - 0.2, "Three Gemini suspects. Each sees only their own slice of the night.")
    log_cap(cues["hook1"], cur_t, h1_cap)

    h2_cap = "One hidden minute-by-minute timeline — never sent to the browser."
    ov_h2 = work / "ov_hook2.png"
    _make_hook_super_png(ov_h2, "ONE HIDDEN TIMELINE.", "GROUND TRUTH NEVER LEAVES THE SERVER.", h2_cap)
    h2_glass = work / "h2_glass.mp4"
    h2_lobby = work / "h2_lobby.mp4"
    _normalize_3d_shot(ffmpeg, FILM_OUT / "insert_glass.mp4", h2_glass, dur_s=2.8, overlay_png=ov_h2)
    _normalize_3d_shot(ffmpeg, FILM_OUT / "lobby.mp4", h2_lobby, dur_s=2.8, overlay_png=ov_h2)
    add_clip("h2_glass", h2_glass, cue_key="hook2")
    add_clip("h2_lobby", h2_lobby)
    add_narr("v04_hook2", cues["hook2"] + 0.25, cur_t - 0.2, "One hidden timeline, verified minute by minute on the server.")
    log_cap(cues["hook2"], cur_t, h2_cap)

    h3_cap = "Everyone hides a secret. Everyone lies. Break the killer with proof."
    ov_h3 = work / "ov_hook3.png"
    _make_hook_super_png(ov_h3, "EVERYONE LIES.", "EVEN THE INNOCENT HAVE SOMETHING TO HIDE.", h3_cap)
    h3_brk = work / "h3_broken.mp4"
    _normalize_3d_shot(ffmpeg, FILM_OUT / "room_leon_broken.mp4", h3_brk, dur_s=4.2, overlay_png=ov_h3)
    t0, t1 = add_clip("h3_broken", h3_brk, cue_key="hook3")
    add_narr("v05_hook3", t0 + 0.25, t1 - 0.2, "Everyone hides a secret. Everyone lies.")
    log_cap(t0, t1, h3_cap)

    # === 4. LIVE GAMEPLAY ON CLOUD RUN (~78 s, 100% genuine Cloud Run playthrough) ===
    case_city = gmeta.get("case_city", "Vespera").split("·")[0].strip().title()
    case_title = gmeta.get("case_title", "The Mezzanine Chord")

    def add_gp(
        beat_id: str,
        *,
        cue_key: str | None = None,
        lower3: str | None = None,
        tag: str | None = None,
        cap: str,
        cap_pos: str = "bottom",
        trim_s: float | None = None,
        hold_tail_s: float = 0.0,
    ) -> tuple[float, float]:
        b = beat_map[beat_id]
        src = gp_dir / b["file"]
        wc = float(b.get("wait_before_s", 0.0))
        chrome = work / f"chrome_{beat_id}.png"
        _make_chrome_overlay_png(
            chrome,
            live_url=live_url,
            wait_cut_s=wc,
            lower_third=lower3,
            section_tag=tag,
            caption=cap,
            caption_pos=cap_pos,
        )
        dst = work / f"gp_{beat_id}.mp4"
        _frame_gameplay_clip(ffmpeg, src, dst, chrome, trim_dur_s=trim_s, hold_tail_s=hold_tail_s)
        t_a, t_b = add_clip(beat_id, dst, cue_key=cue_key, wait_cut=(wc >= 2.0))
        log_cap(t_a, t_b, cap)
        return t_a, t_b

    # 4.1 Title + Briefing (paired narration for natural cinematic flow!)
    t_live0, _ = add_gp(
        "01_title",
        cue_key="live_start",
        lower3="Live: every line is a real gemini-4-neon call",
        tag="LIVE ON CLOUD RUN",
        cap="Live on Cloud Run — every line is a real gemini-4-neon call.",
    )
    _, t_brief1 = add_gp(
        "02_briefing",
        cue_key="briefing",
        lower3="Live: every line is a real gemini-4-neon call",
        tag="CASE ARCHITECT · PROCEDURAL BRIEFING",
        cap=f"Case Architect generated '{case_title}' in {case_city} (wait cut).",
    )
    add_narr(
        "v06_live_case",
        t_live0 + 0.3,
        t_brief1 - 0.2,
        f"We are playing live on Cloud Run. The Case Architect just built a fresh murder in {case_city} with gemini-4-neon.",
    )

    # 4.2 Turn 1 (Good Cop — real typed question + reply)
    t_t1a, _ = add_gp(
        "03_turn1_good_cop_ask",
        tag="REAL PLAYER INPUT · GOOD COP",
        cap="Typing a live detective question under Good Cop to draw out an alibi.",
    )
    _, t_t1b = add_gp(
        "03_turn1_good_cop_reply",
        tag="ISOLATED SUSPECT AGENT",
        cap="Miriam Thorne replies in character — her alibi pins to the board (wait cut).",
    )
    add_narr(
        "v07_turn1",
        t_t1a + 0.3,
        t_t1b - 0.2,
        "We type a real question under Good Cop. Miriam answers from her isolated memory, and her alibi pins straight to the board.",
    )

    # 4.3 Turn 2 (Bad Cop — stress rises toward Cap 60)
    t_t2a, _ = add_gp(
        "04_turn2_bad_cop_ask",
        tag="TACTIC SWITCH · BAD COP",
        cap="Switching to Bad Cop and confronting Miriam with forensic evidence.",
    )
    _, t_t2b = add_gp(
        "04_turn2_bad_cop_reply",
        tag="STRESS CAP 60 · ANTI-PROMPT-HACK",
        cap="Bad Cop raises pressure — stress caps at 60 until lies are proven (wait cut).",
    )
    add_narr(
        "v08_turn2",
        t_t2a + 0.3,
        t_t2b - 0.2,
        "Bad Cop ramps up the pressure, but stress stays capped at sixty until we prove lies on the board. Confessions cannot be prompt-hacked.",
    )

    # 4.4 Turn 3 (Bluff Suspect 2 -> launches background Director)
    t_t3a, _ = add_gp(
        "05_turn3_bluff_ask",
        tag="SUSPECT 2 · BLUFF",
        cap="Bluffing a second suspect — Turn 3 spawns the async Adaptive Director.",
    )
    _, t_t3b = add_gp(
        "05_turn3_bluff_reply",
        tag="NON-BLOCKING BACKGROUND DIRECTOR",
        cap="The Director runs outside the case lock so turns never stall (wait cut).",
    )
    add_narr(
        "v09_turn3",
        t_t3a + 0.3,
        t_t3b - 0.2,
        "On turn three we bluff a second suspect, launching the Adaptive Director asynchronously outside the case lock.",
    )

    # 4.5 Pin Contradiction #1 + Checker Verdict + Edgy Matter-Switch!
    t_p1a, _ = add_gp(
        "06_pin1_select",
        tag="EVIDENCE BOARD · PINNING A LIE",
        cap="Pairing Miriam's denial against the blood-smeared elevator call button.",
        cap_pos="high_bottom",
    )
    _, t_p1b = add_gp(
        "06_pin1_verdict",
        cue_key="pin1_verdict",
        tag="CONTRADICTION CHECKER · VERDICT",
        cap="Checker verdict in neon red: PROVEN LIE + red string (wait cut).",
        cap_pos="high_bottom",
    )
    # 1.8 s geometry-aligned edgy matter-switch on Checker verdict (EDG-01..EDG-05)
    xray_mp4 = cards_dir / "checker_xray.mp4"
    t_xb = t_p1b
    if xray_mp4.is_file():
        xray_cap = "Checker verdict in neon red: PROVEN LIE + red string (wait cut)."
        chrome_x = work / "chrome_xray.png"
        _make_chrome_overlay_png(
            chrome_x,
            live_url=live_url,
            section_tag="FORENSIC CHECKER · TIMELINE VERIFICATION",
            caption=xray_cap,
            caption_pos="high_bottom",
        )
        dst_x = work / "gp_checker_xray.mp4"
        _frame_gameplay_clip(ffmpeg, xray_mp4, dst_x, chrome_x)
        t_xa, t_xb = add_clip("checker_xray", dst_x, cue_key="xray")
        # Extend the preceding verdict caption seamlessly across the 1.8s x-ray beat
        if captions:
            captions[-1]["end_s"] = round(t_xb, 2)

    add_narr(
        "v10_checker",
        t_p1a + 0.25,
        t_xb - 0.15,
        "On the Evidence Board, we pin her denial against the blood-smeared elevator button. The Contradiction Checker stamps a proven lie in neon red.",
    )

    # 4.6 Turn 4 + Live Adaptive Director Twist!
    t_t4a, _ = add_gp(
        "08_turn4_press_ask",
        tag="SECOND CLUE · PRESSING SUSPECT",
        cap="Confronting Miriam with the UV-lit monogrammed silk fiber.",
        trim_s=5.0,
    )
    _, _ = add_gp(
        "08_turn4_press_reply",
        tag="PULSE RACING · 1/2 LIES PROVEN",
        cap="Her pulse is racing as she tries to explain away the silk fiber (wait cut).",
    )
    t_dir0, t_dir1 = add_gp(
        "07_director_twist",
        cue_key="director",
        tag="ADAPTIVE DIRECTOR · LIVE DISPATCH",
        cap="Live Adaptive Director dispatch and holding-cell whisper arrived on Cloud Run.",
        hold_tail_s=1.4,
    )
    add_narr(
        "v11_director",
        t_t4a + 0.3,
        t_dir1 - 0.2,
        "Back in the room, her pulse races — and the Adaptive Director drops a live Precinct Dispatch with a whispered clash from the holding cell.",
    )

    # 4.7 Pin Contradiction #2 -> Breaking -> Final Accusation -> Real Confession!
    t_p2a, _ = add_gp(
        "09_pin2_select",
        tag="SECOND CONTRADICTION PIN",
        cap="Pinning her reading-room alibi against the mezzanine elevator forensics.",
        cap_pos="high_bottom",
    )
    _, t_p2b = add_gp(
        "09_pin2_verdict",
        cue_key="pin2_verdict",
        tag="2/2 PROVEN LIES · BREAKING UNLOCKED",
        cap="2/2 PROVEN LIES — Miriam Thorne hits Breaking point (wait cut).",
        cap_pos="high_bottom",
    )
    add_narr(
        "v12_pin2",
        t_p2a + 0.25,
        t_p2b - 0.15,
        "One more contradiction pinned on the board, and two proven lies unlock her breaking point.",
    )

    t_acc0, _ = add_gp(
        "10_breaking_accuse",
        cue_key="accuse",
        tag="BREAKING POINT · FINAL ACCUSATION",
        cap="Cornered at 100 stress in neon red — presenting the final accusation.",
    )
    t_conf0, t_conf1 = add_gp(
        "11_confession",
        cue_key="confession",
        tag="CONFESSION · GROUND TRUTH REVEALED",
        cap="CONFESSION EARNED — hidden timeline & secrets revealed (wait cut).",
        hold_tail_s=1.8,
    )
    add_narr(
        "v13_confession",
        t_acc0 + 0.3,
        t_conf1 - 0.3,
        "Cornered at breaking point, we accuse Miriam. Gemini Four Neon delivers an earned confession and reveals the full hidden timeline.",
    )

    # === 5. ANIMATED ARCHITECTURE CARD (18.5 s) ===
    s_arch = work / "arch_card_caps.mp4"
    a_c1 = "Zero-build browser UI talks to FastAPI on Cloud Run with SAIF guardrails & OCC locks."
    a_c2 = "Four specialist agents share one model: gemini-4-neon at medium thinking."
    a_c3 = "Atomic Cloud Firestore persistence · 34 tests · 96.4% branch coverage."
    _burn_multi_captions(
        ffmpeg,
        cards_dir / "arch_card.mp4",
        s_arch,
        [(0.3, 6.2, a_c1), (6.4, 12.6, a_c2), (12.8, 18.2, a_c3)],
        work,
        "arch",
    )
    t0, t1 = add_clip("arch_card", s_arch, cue_key="arch")
    add_narr(
        "v14_arch",
        t0 + 0.4,
        t1 - 0.3,
        "Under the hood, a zero-build browser client talks to FastAPI on Google Cloud Run with SAIF guardrails and versioned locks. Four specialist agents share one model — gemini-4-neon at medium thinking with strict Pydantic schemas — backed by atomic Cloud Firestore persistence.",
    )
    log_cap(t0 + 0.3, t0 + 6.2, a_c1)
    log_cap(t0 + 6.4, t0 + 12.6, a_c2)
    log_cap(t0 + 12.8, t0 + 18.2, a_c3)

    # === 6. CALM END CARD (12.5 s) ===
    s_end = work / "end_card_caps.mp4"
    end_cap = f"Play live now on Cloud Run: {live_url}"
    _burn_multi_captions(ffmpeg, cards_dir / "end_card.mp4", s_end, [(0.6, 8.5, end_cap)], work, "end")
    t0, t1 = add_clip("end_card", s_end, cue_key="end_card")
    add_narr("v15_end", t0 + 0.8, t0 + 6.8, "Ground Truth is live on Cloud Run today. Open a case and break the alibi.")
    log_cap(t0 + 0.6, t0 + 8.5, end_cap)

    manifest = {
        "live_url": live_url,
        "total_duration_s": round(cur_t, 2),
        "cues": cues,
        "wait_cut_times": wait_cut_times,
        "clips": [{"id": cid, "file": str(p), "duration_s": round(d, 2)} for cid, p, d in clips],
        "narration": narration,
        "captions": captions,
    }
    manifest_path = DEMO_DIR / "timeline_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[demo] Timeline clock built: {cur_t:.2f}s across {len(clips)} clips ({len(narration)} voice lines)", flush=True)

    # 7. Fast lossless concat of pre-captioned clips!
    concat_file = work / "video_concat.txt"
    concat_lines = [f"file '{p.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for _, p, _ in clips]
    concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    silent_caps = work / "silent_caps.mp4"
    _run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(silent_caps)])
    print(f"[demo] Concatenated video ready in {time.monotonic() - t_start:.1f}s", flush=True)

    # 8. Build original noir audio + Kokoro narration via Lemo-Opuscar venv
    raw_wav = work / "demo_audio_raw.wav"
    master_wav = work / "demo_audio_master.wav"
    print("[demo] Rendering original noir score, rain bed, SFX & Kokoro voiceover...", flush=True)
    _run([str(LEMO_PY), str(DEMO_DIR / "build_audio.py"), "--manifest", str(manifest_path), "--out", str(raw_wav)])

    print("[demo] Mastering audio (2-pass EBU R128 -> -14 LUFS / -1 dBTP)...", flush=True)
    loudness_stats = _loudnorm_two_pass(ffmpeg, raw_wav, master_wav)

    # 9. Mux Master MP4
    master_mp4 = DEMO_DIR / "ground-truth-demo.mp4"
    _run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-i", str(silent_caps), "-i", str(master_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(master_mp4),
        ]
    )

    # 10. Render 14 s Proof in Motion (hook -> live Cloud Run hand-off)
    proof_mp4 = DEMO_DIR / "proof_in_motion.mp4"
    handoff_start = max(0.0, cues.get("hook3", 23.0) - 5.0)
    _run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-ss", f"{handoff_start:.2f}", "-i", str(master_mp4), "-t", "14.0",
            "-c:v", "libx264", "-crf", "20", "-preset", "fast",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(proof_mp4),
        ]
    )

    # 11. Encode Light Copy (< 100 MB, faststart)
    light_mp4 = DEMO_DIR / "ground-truth-demo-light.mp4"
    _run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-i", str(master_mp4),
            "-c:v", "libx264", "-crf", "23", "-maxrate", "4500k", "-bufsize", "9000k", "-preset", "medium",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(light_mp4),
        ]
    )

    result = {
        "master_mp4": str(master_mp4),
        "master_mb": round(master_mp4.stat().st_size / (1024 * 1024), 2),
        "light_mp4": str(light_mp4),
        "light_mb": round(light_mp4.stat().st_size / (1024 * 1024), 2),
        "proof_mp4": str(proof_mp4),
        "duration_s": round(_probe_dur(ffprobe, master_mp4), 2),
        "loudness": loudness_stats,
        "build_time_s": round(time.monotonic() - t_start, 2),
    }
    (DEMO_DIR / "build_summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(result, indent=2), flush=True)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://ground-truth-fkxb2bf5qa-el.a.run.app")
    args = ap.parse_args()
    build_demo(args.url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
