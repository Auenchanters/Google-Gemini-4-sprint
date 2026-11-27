"""Playwright capture harness for Ground Truth (before/after & live demo recording).

Drives an installed Chromium-family browser (Edge or Chrome, no browser download)
through a real Gemini-powered case from title to ending, saving 8 fixed-state PNGs
(including a 390x844 phone-size interrogation frame) and a 30-45 s 1920x1080 H.264 clip
recorded via Chromium CDP screencast (exact timestamps, zero VP8 encoder lag).

Usage:
    uv run --no-project --with playwright python -u pitch/before-after/capture.py \
        --label before --url http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import CDPSession, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / "pitch" / "before-after"


def _log(msg: str) -> None:
    print(f"[capture] {msg}", flush=True)


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in (r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\ProgramData\chocolatey\bin\ffmpeg.exe"):
        if Path(cand).is_file():
            return cand
    raise RuntimeError("ffmpeg not found on PATH")


class SegmentRecorder:
    """Records exact-timed 1920x1080 gameplay segments via CDP screencast without wait bloat."""

    def __init__(self, page: Page, work_dir: Path) -> None:
        self.page = page
        self.work_dir = work_dir
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.cdp: CDPSession = page.context.new_cdp_session(page)
        self.active = False
        self.cur_frames: list[tuple[float, Path]] = []
        self.cur_start = 0.0
        self.segments: list[dict[str, Any]] = []
        self.frame_idx = 0
        self.cdp.on("Page.screencastFrame", self._on_frame)

    def _on_frame(self, params: dict[str, Any]) -> None:
        sid = params.get("sessionId")
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": sid})
        except Exception:
            pass
        if not self.active:
            return
        data = params.get("data")
        if not data:
            return
        ts = time.monotonic()
        self.frame_idx += 1
        fpath = self.work_dir / f"f_{self.frame_idx:05d}.jpg"
        fpath.write_bytes(base64.b64decode(data))
        self.cur_frames.append((ts, fpath))

    def start_segment(self, name: str) -> None:
        self.cur_frames = []
        self.cur_start = time.monotonic()
        self.active = True
        # Capture an immediate opening frame so static screens always have frame 0 at t=0.
        self.frame_idx += 1
        f0 = self.work_dir / f"f_{self.frame_idx:05d}.jpg"
        self.page.screenshot(path=str(f0), type="jpeg", quality=92, full_page=False)
        self.cur_frames.append((self.cur_start, f0))
        try:
            self.cdp.send(
                "Page.startScreencast",
                {
                    "format": "jpeg",
                    "quality": 90,
                    "maxWidth": 1920,
                    "maxHeight": 1080,
                    "everyNthFrame": 1,
                },
            )
        except Exception:
            pass

    def stop_segment(self, name: str, max_dur_s: float | None = None) -> None:
        end_ts = time.monotonic()
        self.active = False
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        # Grab a closing frame so the final state is crisp.
        self.frame_idx += 1
        f_end = self.work_dir / f"f_{self.frame_idx:05d}.jpg"
        try:
            self.page.screenshot(path=str(f_end), type="jpeg", quality=92, full_page=False)
            self.cur_frames.append((end_ts, f_end))
        except Exception:
            pass
        dur = max(0.4, end_ts - self.cur_start)
        if max_dur_s is not None and dur > max_dur_s:
            # Keep the tail if segment overran max_dur_s, or scale evenly
            cutoff = self.cur_start + max_dur_s
            trimmed = [(t, p) for t, p in self.cur_frames if t <= cutoff]
            if trimmed:
                self.cur_frames = trimmed
                end_ts = cutoff
                dur = max_dur_s
        self.segments.append(
            {
                "name": name,
                "start": self.cur_start,
                "end": end_ts,
                "duration_s": round(dur, 2),
                "frames": list(self.cur_frames),
            }
        )
        self.cur_frames = []

    def encode_mp4(self, out_mp4: Path, target_min_s: float = 32.0, target_max_s: float = 43.0) -> dict[str, Any]:
        ffmpeg = _find_ffmpeg()
        ffprobe = str(Path(ffmpeg).with_name("ffprobe.exe")) if Path(ffmpeg).suffix else "ffprobe"

        raw_total = sum(max(0.4, seg["end"] - seg["start"]) for seg in self.segments)
        scale = 1.0
        if raw_total > target_max_s and raw_total > 0:
            scale = (target_max_s - 1.0) / raw_total
        elif raw_total < target_min_s and raw_total > 0:
            scale = (target_min_s + 2.0) / raw_total

        concat_lines: list[str] = []
        last_path: Path | None = None
        seg_summary: list[dict[str, Any]] = []
        for seg in self.segments:
            frames = seg["frames"]
            if not frames:
                continue
            seg_end = seg["end"]
            seg_dur_out = 0.0
            for idx, (ts, fpath) in enumerate(frames):
                next_ts = frames[idx + 1][0] if idx + 1 < len(frames) else seg_end
                dt = max(1 / 30.0, (next_ts - ts) * scale)
                seg_dur_out += dt
                posix_p = fpath.resolve().as_posix().replace("'", "'\\''")
                concat_lines.append(f"file '{posix_p}'")
                concat_lines.append(f"duration {dt:.4f}")
                last_path = fpath
            seg_summary.append({"name": seg["name"], "frames": len(frames), "duration_s": round(seg_dur_out, 2)})

        if last_path is not None:
            posix_p = last_path.resolve().as_posix().replace("'", "'\\''")
            concat_lines.append(f"file '{posix_p}'")

        list_file = self.work_dir / "concat.txt"
        list_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

        subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-vf", "fps=30,scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p",
                "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp4)],
            capture_output=True,
            text=True,
            check=True,
        )
        return {
            "raw_segments_s": round(raw_total, 2),
            "clip_duration_s": round(float(probe.stdout.strip()), 2),
            "segments": seg_summary,
        }


def _wait_not_busy(page: Page, timeout_ms: int = 120_000) -> None:
    page.wait_for_function(
        """() => {
            const app = document.querySelector('#app');
            return !app || app.getAttribute('aria-busy') !== 'true';
        }""",
        timeout=timeout_ms,
    )
    page.wait_for_timeout(450)


def _pick_porter_or_first_tab(page: Page) -> str:
    """Prefer the suspect using the 3-state reactive portrait (51/52/53) when present."""
    tabs = page.locator("#suspect-tabs button.tab")
    count = tabs.count()
    chosen_idx = 0
    for i in range(count):
        src = tabs.nth(i).locator("img").get_attribute("src") or ""
        if "51_suspect" in src or "52_suspect" in src or "53_suspect" in src:
            chosen_idx = i
            break
    btn = tabs.nth(chosen_idx)
    if btn.get_attribute("aria-pressed") != "true":
        btn.click()
        page.wait_for_timeout(350)
    return btn.inner_text().splitlines()[0].strip()


def _ask_question(page: Page, tactic: str, question: str) -> float:
    """Select a tactic and submit a question, returning Gemini response seconds."""
    t0 = time.monotonic()
    page.locator(f'label[for="tac-{tactic}"]').click()
    page.wait_for_timeout(200)
    if tactic == "silence":
        page.locator("#quick-questions button").first.click()
    else:
        inp = page.locator("#ask-input")
        inp.fill(question)
        page.wait_for_timeout(150)
        page.locator("#ask-submit").click()
    _wait_not_busy(page, timeout_ms=130_000)
    return round(time.monotonic() - t0, 2)


def _tokenize(text: str) -> set[str]:
    stop = {
        "the", "and", "that", "this", "with", "from", "were", "have", "been",
        "was", "not", "for", "you", "your", "are", "but", "about", "into", "their",
        "there", "they", "what", "when", "where", "said", "says", "only", "never",
    }
    words = {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 4}
    return words - stop


def _best_pin_pairs(page: Page) -> list[tuple[str, str]]:
    """Rank (statement_id, evidence_id) pairs likely to form a genuine contradiction."""
    cards: list[dict[str, Any]] = page.evaluate(
        """() => Array.from(document.querySelectorAll('#board-cards .card')).map(el => ({
            id: el.dataset.id,
            isEv: el.classList.contains('ev'),
            isLie: el.classList.contains('lie'),
            title: (el.querySelector('strong')?.textContent || '').trim(),
            text: (el.querySelector('.card-body, .type')?.textContent || '').trim(),
        }))"""
    )
    stmts = [c for c in cards if not c["isEv"] and not c["isLie"]]
    evs = [c for c in cards if c["isEv"]]
    scored: list[tuple[int, str, str, str]] = []
    denial_words = ("never", "denies", "denied", "remained", "locked", "stayed", "did not", "didn't", "nowhere", "without returning")
    alibi_words = ("remained", "stayed", "left", "exited", "locked", "never went", "floor", "room", "lobby", "23:", "00:", "minute")
    for st in stmts:
        name_parts = [p for p in re.findall(r"[a-z]+", st["title"].lower()) if len(p) >= 3]
        initials = (
            ".".join(p[0] for p in st["title"].split()[:2] if p) + "."
            if len(st["title"].split()) >= 2
            else ""
        )
        st_low = st["text"].lower()
        st_tok = _tokenize(st["title"] + " " + st["text"])
        has_denial = any(w in st_low for w in denial_words)
        has_alibi = sum(1 for w in alibi_words if w in st_low)
        for ev in evs:
            ev_low = (ev["title"] + " " + ev["text"]).lower()
            ev_tok = _tokenize(ev["title"] + " " + ev["text"])
            score = len(st_tok & ev_tok) * 2
            names_suspect = any(p in ev_low for p in name_parts) or (initials and initials.lower() in ev_low)
            if names_suspect:
                score += 14
            # Strongest contradiction pattern: evidence puts named suspect in a room/time refuting an alibi statement
            if names_suspect and has_alibi >= 2:
                score += 12
            if any(w in ev_low for w in ("blood", "lipstick", "spatter", "attack", "snagged", "smudge", "contradict", "refut")):
                score += 6
            if has_denial and (len(st_tok & ev_tok) >= 1 or "minute" in ev_low or "23:" in ev_low):
                score += 5
            if any(w in ev_low for w in ("corroborat", "confirms", "confirmed")):
                score -= 10
            scored.append((score, st["title"], st["id"], ev["id"]))
    scored.sort(key=lambda x: x[0], reverse=True)
    # Diversify top candidates: pick each suspect's strongest pair first so attempt 2 tests a different suspect/clue!
    diverse: list[tuple[str, str]] = []
    seen_suspects: set[str] = set()
    seen_evs: set[str] = set()
    rest: list[tuple[str, str]] = []
    for _, suspect_name, st_id, ev_id in scored:
        if suspect_name not in seen_suspects and ev_id not in seen_evs:
            diverse.append((st_id, ev_id))
            seen_suspects.add(suspect_name)
            seen_evs.add(ev_id)
        else:
            rest.append((st_id, ev_id))
    return diverse + rest


def run_capture(
    url: str,
    label: str,
    channel: str,
    keep_raw: bool = False,
    out_dir_override: Path | None = None,
) -> dict[str, Any]:
    out_dir = out_dir_override or (OUT_ROOT / label)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "_clip_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    meta: dict[str, Any] = {
        "label": label,
        "url": url,
        "channel": channel,
        "shots": {},
        "timings_s": {},
        "errors": [],
    }

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel=channel, headless=True)
        except Exception:
            fallback = "chrome" if channel == "msedge" else "msedge"
            meta["channel"] = fallback
            browser = p.chromium.launch(channel=fallback, headless=True)

        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = context.new_page()
        rec = SegmentRecorder(page, frames_dir)

        console_errors: list[str] = []
        page.on("pageerror", lambda err: console_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on(
            "response",
            lambda res: _log(f"HTTP {res.status} {res.request.method} {res.url.split('8080')[-1]}")
            if "/api/" in res.url
            else None,
        )

        # 1. Title screen (record 4.5s showing room_title video & button click)
        _log("1/8 Title screen")
        page.goto(url, wait_until="networkidle", timeout=30_000)
        page.wait_for_function(
            """() => {
                const s = document.querySelector('#status')?.textContent || '';
                return s.includes('Line is open') || s.includes('Ready') || s.includes('Cannot');
            }""",
            timeout=15_000,
        )
        rec.start_segment("01_title")
        page.wait_for_timeout(3200)
        p01 = out_dir / "01_title.png"
        page.screenshot(path=str(p01), full_page=False)
        meta["shots"]["01_title"] = str(p01)

        # Click Open new case (capture click + waiting indicator briefly, then pause screencast during wait)
        for create_try in range(1, 3):
            _log(f"Creating new live Gemini case (attempt {create_try})...")
            t_case0 = time.monotonic()
            page.locator("#start-btn").click()
            if create_try == 1:
                page.wait_for_timeout(1200)
                rec.stop_segment("01_title")
            page.wait_for_function(
                """() => {
                    const brief = document.querySelector('#brief');
                    const alertBox = document.querySelector('#global-alert');
                    return (brief && brief.classList.contains('active')) || (alertBox && !alertBox.hidden);
                }""",
                timeout=180_000,
            )
            if page.locator("#brief.active").count() > 0:
                break
            err_txt = page.locator("#global-alert-text").inner_text().strip()
            _log(f"  Case creation alert: {err_txt}")
            if create_try == 2:
                raise RuntimeError(f"Case creation failed after 2 attempts: {err_txt}")
            page.locator("#global-alert-close").click()
            page.wait_for_timeout(1500)
        _wait_not_busy(page, timeout_ms=180_000)
        meta["timings_s"]["create_case"] = round(time.monotonic() - t_case0, 2)
        meta["case_title"] = page.locator("#brief-heading").inner_text().strip()
        meta["case_city"] = page.locator("#brief-city").inner_text().strip()
        _log(f"2/8 Case briefing ({meta['case_title']}, {meta['timings_s']['create_case']}s)")

        # 2. Case briefing (record 5.0s including gentle scroll to clues & click into room)
        rec.start_segment("02_briefing")
        page.wait_for_timeout(2400)
        p02 = out_dir / "02_briefing.png"
        page.screenshot(path=str(p02), full_page=False)
        meta["shots"]["02_briefing"] = str(p02)
        page.evaluate("window.scrollTo({top: 280, behavior: 'smooth'})")
        page.wait_for_timeout(1600)
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(600)
        page.locator('#brief [data-go="room"]').first.click()
        page.wait_for_selector("#room.active", timeout=15_000)
        page.wait_for_timeout(700)
        rec.stop_segment("02_briefing")

        # 3. Interrogation, suspect calm (record 4.5s)
        lead_suspect = _pick_porter_or_first_tab(page)
        meta["lead_suspect"] = lead_suspect
        _log(f"3/8 Interrogation calm ({lead_suspect})")
        rec.start_segment("03_interrogation_calm")
        page.wait_for_timeout(3200)
        p03 = out_dir / "03_interrogation_calm.png"
        page.screenshot(path=str(p03), full_page=False)
        meta["shots"]["03_interrogation_calm"] = str(p03)
        # Show selecting Bad Cop tactic on camera
        page.locator('label[for="tac-bad_cop"]').click()
        page.wait_for_timeout(900)
        rec.stop_segment("03_interrogation_calm")

        # Press lead suspect with bad_cop until visibly stressed (mood != calm -> portrait 52)
        fallback_qs = [
            "Where exactly were you during the hour before the murder? Give me exact times.",
            "Stop stalling — explain the physical evidence found at the scene right now.",
            "Someone placed you away from your alibi. Were you lying to me about where you were?",
            "Your story doesn't hold up against the forensic sweep. Tell me what you actually touched.",
        ]
        for turn_idx in range(1, 5):
            quick_texts = [
                page.locator("#quick-questions button").nth(i).inner_text().strip()
                for i in range(page.locator("#quick-questions button").count())
            ]
            q_text = quick_texts[0] if quick_texts else fallback_qs[turn_idx - 1]
            _log(f"Turn {turn_idx} bad_cop on {lead_suspect}: {q_text[:60]}")
            meta["timings_s"][f"turn_{turn_idx}_bad_cop"] = _ask_question(page, "bad_cop", q_text)
            mood_now = page.locator("#stage").get_attribute("data-mood") or "calm"
            _log(f"  mood={mood_now}, pulse={page.locator('#pulse-label').inner_text().strip()}")
            if turn_idx >= 2 and mood_now != "calm":
                break

        # 4. Interrogation after bad cop, suspect stressed (record 5.5s)
        rec.start_segment("04_interrogation_stressed")
        page.wait_for_timeout(4500)
        p04 = out_dir / "04_interrogation_stressed.png"
        page.screenshot(path=str(p04), full_page=False)
        meta["shots"]["04_interrogation_stressed"] = str(p04)
        meta["stressed_mood"] = page.locator("#stage").get_attribute("data-mood")
        meta["stressed_pulse"] = page.locator("#pulse-label").inner_text().strip()
        rec.stop_segment("04_interrogation_stressed")
        _log(f"4/8 Interrogation stressed captured (mood={meta['stressed_mood']})")

        # Question the other two suspects briefly with bluff so all 3 alibis are on the board
        tabs = page.locator("#suspect-tabs button.tab")
        tab_count = tabs.count()
        asked_others = 0
        for idx in range(tab_count):
            if asked_others >= 2:
                break
            if tabs.nth(idx).get_attribute("aria-pressed") == "true":
                continue
            tabs.nth(idx).click()
            page.wait_for_timeout(400)
            other_qs = [
                page.locator("#quick-questions button").nth(i).inner_text().strip()
                for i in range(page.locator("#quick-questions button").count())
            ]
            q_other = other_qs[0] if other_qs else "Tell me exactly where you were when the victim died."
            asked_others += 1
            _log(f"Bluff turn on suspect #{idx + 1}: {q_other[:60]}")
            meta["timings_s"][f"other_{asked_others}_bluff"] = _ask_question(page, "bluff", q_other)

        # Switch back to lead suspect and snapshot #room HTML for 390x844 phone capture
        _pick_porter_or_first_tab(page)
        page.wait_for_timeout(450)
        phone_room_html = page.evaluate("() => document.body.innerHTML")

        # 5. Evidence board & 6. Checker verdict
        _log("5/8 & 6/8 Evidence board + Contradiction Checker")
        page.locator("#nav-board").click()
        page.wait_for_selector("#board.active", timeout=15_000)
        page.wait_for_timeout(800)

        pairs = _best_pin_pairs(page)
        meta["candidate_pairs"] = len(pairs)
        pinned_valid = False
        verdict_text = ""

        for pin_attempt, (card_a, card_b) in enumerate(pairs[:2], start=1):
            if page.locator("#board.active").count() == 0:
                break
            if pin_attempt == 1:
                rec.start_segment("05_board_select")
                page.wait_for_timeout(900)
            page.locator(f'#board-cards .card[data-id="{card_a}"]').click()
            page.wait_for_timeout(550)
            page.locator(f'#board-cards .card[data-id="{card_b}"]').click()
            page.wait_for_timeout(850)
            if pin_attempt == 1:
                rec.stop_segment("05_board_select")

            t_pin0 = time.monotonic()
            page.locator("#pin-btn").click()
            _wait_not_busy(page, timeout_ms=130_000)
            meta["timings_s"][f"pin_{pin_attempt}"] = round(time.monotonic() - t_pin0, 2)
            verdict_text = page.locator("#verdict").inner_text().strip()
            pinned_valid = "good" in (page.locator("#verdict").get_attribute("class") or "")
            _log(f"  Pin attempt {pin_attempt} ({card_a} + {card_b}) -> valid={pinned_valid}")
            if pinned_valid:
                break

        meta["verdict_valid"] = pinned_valid
        meta["verdict_text"] = verdict_text

        # Record 05_evidence_board + 06_checker_verdict (7.5s total)
        rec.start_segment("06_board_verdict")
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(2800)
        p05 = out_dir / "05_evidence_board.png"
        page.screenshot(path=str(p05), full_page=False)
        meta["shots"]["05_evidence_board"] = str(p05)

        # Scroll to proven contradictions / suspect statements so 06 shows LIE stamp + Checker verdict clearly
        proven_sec = page.locator("#proven-section")
        if proven_sec.count() > 0 and proven_sec.is_visible():
            proven_sec.scroll_into_view_if_needed()
        else:
            page.locator("#verdict").scroll_into_view_if_needed()
        page.wait_for_timeout(3200)
        p06 = out_dir / "06_checker_verdict.png"
        page.screenshot(path=str(p06), full_page=False)
        meta["shots"]["06_checker_verdict"] = str(p06)
        rec.stop_segment("06_board_verdict")

        # 7. Accuse -> confession or end screen (record modal + ending ~6.5s)
        _log("7/8 Accusation & End screen")
        if page.locator("#end.active").count() == 0:
            rec.start_segment("07_accuse_modal")
            page.locator("#accuse-btn").click()
            page.wait_for_selector("#accuse-dlg[open]", timeout=10_000)
            page.wait_for_timeout(1600)
            rec.stop_segment("07_accuse_modal")

            acc_btns = page.locator("#accuse-opts button")
            target_btn = page.locator("#accuse-opts button.is-breaking").first
            if target_btn.count() == 0:
                target_btn = acc_btns.first
            t_acc0 = time.monotonic()
            target_btn.click()
            page.wait_for_timeout(350)
            confirm_btn = page.locator("#accuse-confirm")
            if confirm_btn.count() > 0:
                confirm_btn.click()
            page.wait_for_selector("#end.active", timeout=130_000)
            _wait_not_busy(page, timeout_ms=130_000)
            meta["timings_s"]["accuse"] = round(time.monotonic() - t_acc0, 2)

        rec.start_segment("08_end_screen")
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(3800)
        p07 = out_dir / "07_end_screen.png"
        page.screenshot(path=str(p07), full_page=False)
        meta["shots"]["07_end_screen"] = str(p07)
        meta["ending_title"] = page.locator("#end-heading").inner_text().strip()
        rec.stop_segment("08_end_screen")
        meta["console_errors"] = console_errors

        page.close()
        context.close()

        # 8. Interrogation screen at 390x844 phone size in a clean context
        _log("8/8 Phone-size interrogation (390x844)")
        phone_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        phone_page = phone_ctx.new_page()
        phone_page.goto(url, wait_until="networkidle", timeout=30_000)
        phone_page.evaluate(
            """(html) => {
                document.body.innerHTML = html;
                document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
                const room = document.querySelector('#room');
                if (room) room.classList.add('active');
                const hud = document.querySelector('#hud');
                if (hud) hud.hidden = false;
                window.scrollTo(0, 0);
            }""",
            phone_room_html,
        )
        phone_page.wait_for_timeout(600)
        p08 = out_dir / "08_interrogation_phone.png"
        phone_page.screenshot(path=str(p08), full_page=False)
        meta["shots"]["08_interrogation_phone"] = str(p08)
        meta["phone_overflow_px"] = phone_page.evaluate(
            "() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)"
        )
        phone_ctx.close()
        browser.close()

    _log("Encoding 1920x1080 H.264 clip.mp4...")
    clip_mp4 = out_dir / "clip.mp4"
    clip_info = rec.encode_mp4(clip_mp4)
    meta["clip"] = str(clip_mp4)
    meta["clip_info"] = clip_info
    if not keep_raw:
        shutil.rmtree(frames_dir, ignore_errors=True)

    meta_path = out_dir / "run_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _log(f"Done: {clip_mp4} ({clip_info['clip_duration_s']}s)")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description="Capture Ground Truth screenshots and clip via Playwright.")
    ap.add_argument("--label", default="before", help="Output folder name under pitch/before-after/")
    ap.add_argument("--url", default="http://127.0.0.1:8080", help="Running Ground Truth URL")
    ap.add_argument("--channel", default="msedge", choices=["msedge", "chrome"])
    ap.add_argument("--keep-raw", action="store_true", help="Keep intermediate JPEG frames")
    ap.add_argument("--out-dir", type=Path, default=None, help="Explicit output directory override")
    args = ap.parse_args()

    meta = run_capture(
        url=args.url,
        label=args.label,
        channel=args.channel,
        keep_raw=args.keep_raw,
        out_dir_override=args.out_dir,
    )
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
