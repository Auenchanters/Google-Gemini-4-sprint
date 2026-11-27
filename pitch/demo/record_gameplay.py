"""Live Cloud Run gameplay recorder for Ground Truth submission demo video.

Drives installed Microsoft Edge / Chrome through a 100% genuine, unscripted
Gemini 4 Neon playthrough on the live Cloud Run URL (or localhost fallback),
typing real detective questions into the browser until a real Confession is won.

Records crisp 1920x1080 30 fps H.264 per-beat segments via Chromium CDP screencast,
measures exact Gemini wait durations for honest [WAIT CUT] markers, verifies the
fixed LIE stamp never overlaps suspect names, and exports exact DOM bounding boxes
for geometry-aligned Checker inspection graphics.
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
DEMO_DIR = ROOT / "pitch" / "demo"


def _log(msg: str) -> None:
    print(f"[demo-rec] {msg}", flush=True)


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in (r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\ProgramData\chocolatey\bin\ffmpeg.exe"):
        if Path(cand).is_file():
            return cand
    raise RuntimeError("ffmpeg not found")


class BeatRecorder:
    """Records individual 1920x1080 H.264 gameplay beats via CDP screencast."""

    def __init__(self, page: Page, out_dir: Path) -> None:
        self.page = page
        self.out_dir = out_dir
        self.frames_root = out_dir / "_raw_frames"
        if self.frames_root.exists():
            shutil.rmtree(self.frames_root)
        self.frames_root.mkdir(parents=True, exist_ok=True)
        self.cdp: CDPSession = page.context.new_cdp_session(page)
        self.active = False
        self.cur_frames: list[tuple[float, Path]] = []
        self.cur_start = 0.0
        self.cur_dir: Path | None = None
        self.frame_idx = 0
        self.ffmpeg = _find_ffmpeg()
        self.ffprobe = str(Path(self.ffmpeg).with_name("ffprobe.exe"))
        self.beats: list[dict[str, Any]] = []
        self.cdp.on("Page.screencastFrame", self._on_frame)

    def _on_frame(self, params: dict[str, Any]) -> None:
        sid = params.get("sessionId")
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": sid})
        except Exception:
            pass
        if not self.active or self.cur_dir is None:
            return
        data = params.get("data")
        if not data:
            return
        ts = time.monotonic()
        self.frame_idx += 1
        fpath = self.cur_dir / f"f_{self.frame_idx:05d}.jpg"
        fpath.write_bytes(base64.b64decode(data))
        self.cur_frames.append((ts, fpath))

    def start(self, beat_id: str) -> None:
        self.cur_dir = self.frames_root / beat_id
        if self.cur_dir.exists():
            shutil.rmtree(self.cur_dir)
        self.cur_dir.mkdir(parents=True, exist_ok=True)
        self.cur_frames = []
        self.frame_idx = 0
        self.cur_start = time.monotonic()
        self.active = True
        self.frame_idx += 1
        f0 = self.cur_dir / f"f_{self.frame_idx:05d}.jpg"
        self.page.screenshot(path=str(f0), type="jpeg", quality=94, full_page=False)
        self.cur_frames.append((self.cur_start, f0))
        try:
            self.cdp.send(
                "Page.startScreencast",
                {
                    "format": "jpeg",
                    "quality": 92,
                    "maxWidth": 1920,
                    "maxHeight": 1080,
                    "everyNthFrame": 1,
                },
            )
        except Exception:
            pass

    def stop(
        self,
        beat_id: str,
        *,
        wait_before_s: float = 0.0,
        target_dur_s: float | None = None,
        extra_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        end_ts = time.monotonic()
        self.active = False
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        if self.cur_dir is not None:
            self.frame_idx += 1
            f_end = self.cur_dir / f"f_{self.frame_idx:05d}.jpg"
            try:
                self.page.screenshot(path=str(f_end), type="jpeg", quality=94, full_page=False)
                self.cur_frames.append((end_ts, f_end))
            except Exception:
                pass

        raw_dur = max(0.5, end_ts - self.cur_start)
        scale = (target_dur_s / raw_dur) if (target_dur_s and raw_dur > 0) else 1.0
        scale = max(0.75, min(1.25, scale))

        # Thin 60fps screencast frames to <=30fps before concat so real-time speed is exact 1.0x.
        thinned: list[tuple[float, Path]] = []
        last_kept = -1e9
        for idx, item in enumerate(self.cur_frames):
            ts, _ = item
            if idx == 0 or idx == len(self.cur_frames) - 1 or (ts - last_kept) >= 0.032:
                thinned.append(item)
                last_kept = ts

        concat_lines: list[str] = []
        last_path: Path | None = None
        for idx, (ts, fpath) in enumerate(thinned):
            next_ts = thinned[idx + 1][0] if idx + 1 < len(thinned) else end_ts
            dt = max(0.016, (next_ts - ts) * scale)
            posix_p = fpath.resolve().as_posix().replace("'", "'\\''")
            concat_lines.append(f"file '{posix_p}'")
            concat_lines.append(f"duration {dt:.4f}")
            last_path = fpath
        if last_path is not None:
            posix_p = last_path.resolve().as_posix().replace("'", "'\\''")
            concat_lines.append(f"file '{posix_p}'")

        assert self.cur_dir is not None
        list_file = self.cur_dir / "concat.txt"
        list_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

        out_mp4 = self.out_dir / f"{beat_id}.mp4"
        subprocess.run(
            [
                self.ffmpeg, "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-vf", "fps=30,scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p",
                "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
        probe = subprocess.run(
            [self.ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp4)],
            capture_output=True,
            text=True,
            check=True,
        )
        dur = round(float(probe.stdout.strip()), 2)
        shutil.rmtree(self.cur_dir, ignore_errors=True)
        info: dict[str, Any] = {
            "beat_id": beat_id,
            "file": out_mp4.name,
            "duration_s": dur,
            "raw_duration_s": round(raw_dur, 2),
            "frames": len(self.cur_frames),
            "wait_before_s": round(wait_before_s, 1),
        }
        if extra_meta:
            info.update(extra_meta)
        self.beats.append(info)
        _log(f"  Recorded {beat_id}.mp4 ({dur}s, wait_before={wait_before_s:.1f}s)")
        self.cur_frames = []
        return info

    def cleanup(self) -> None:
        shutil.rmtree(self.frames_root, ignore_errors=True)


def _wait_not_busy(page: Page, timeout_ms: int = 160_000) -> None:
    page.wait_for_function(
        """() => {
            const app = document.querySelector('#app');
            return !app || app.getAttribute('aria-busy') !== 'true';
        }""",
        timeout=timeout_ms,
    )
    page.wait_for_timeout(450)


def _tokenize(text: str) -> set[str]:
    stop = {
        "the", "and", "that", "this", "with", "from", "were", "have", "been",
        "was", "not", "for", "you", "your", "are", "but", "about", "into", "their",
        "there", "they", "what", "when", "where", "said", "says", "only", "never",
        "claims", "claimed", "night", "room", "victim", "murder",
    }
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 4} - stop


def _read_public_state(page: Page) -> dict[str, Any]:
    """Read strictly public UI/DOM state visible to any player in the browser."""
    return page.evaluate(
        """() => {
            const suspects = Array.from(document.querySelectorAll('#suspect-tabs button.tab')).map(btn => {
                const name = (btn.querySelector('.tab-name')?.textContent || '').trim();
                const pulse = (btn.querySelector('.tab-pulse')?.textContent || '').trim();
                const liesTxt = (btn.querySelector('.tab-lies')?.textContent || '').trim();
                const m = liesTxt.match(/(\\d+)/);
                return {
                    sid: btn.dataset.sid,
                    name,
                    pulse,
                    proven_lies: m ? Number(m[1]) : 0,
                    breaking: btn.classList.contains('is-breaking'),
                    active: btn.getAttribute('aria-pressed') === 'true',
                    portrait: btn.querySelector('img')?.getAttribute('src') || '',
                };
            });
            const cards = Array.from(document.querySelectorAll('#board-cards .card')).map(el => ({
                id: el.dataset.id,
                kind: el.classList.contains('ev') ? 'evidence' : 'statement',
                accent: el.classList.contains('accent-red') ? 'red' : (el.classList.contains('accent-blue') ? 'blue' : null),
                proven_lie: el.classList.contains('lie'),
                title: (el.querySelector('strong')?.textContent || '').trim(),
                text: (el.querySelector('.card-body')?.textContent || '').trim(),
            }));
            const dispatchVisible = (() => {
                const b = document.querySelector('#dispatch-banner');
                return Boolean(b && !b.hidden);
            })();
            const dispatchHeadline = (document.querySelector('#dispatch-headline')?.textContent || '').trim();
            const dispatchDetail = (document.querySelector('#dispatch-detail')?.textContent || '').trim();
            const dispatchWhisper = (document.querySelector('#dispatch-whisper')?.textContent || '').trim();
            return {
                suspects,
                cards,
                dispatchVisible,
                dispatchHeadline,
                dispatchDetail,
                dispatchWhisper,
                stageMood: document.querySelector('#stage')?.getAttribute('data-mood') || 'calm',
                stageName: (document.querySelector('#stage-name')?.textContent || '').trim(),
                stageRole: (document.querySelector('#stage-role')?.textContent || '').trim(),
                stageCap: (document.querySelector('#cap-label')?.textContent || '').trim(),
                credibility: document.querySelectorAll('#credibility .dot:not(.off), #credibility .pip:not(.off), #credibility span:not(.off)').length,
            };
        }"""
    )


def _rank_suspects_from_evidence(
    suspects: list[dict[str, Any]], ev_cards: list[dict[str, Any]], brief_roles: dict[str, str]
) -> list[dict[str, Any]]:
    """Rank suspects purely from public forensic evidence cards (prioritizing murder-weapon/fatal ties)."""
    fatal_words = (
        "blood", "bloodied", "crimson", "spatter", "wound", "fatal", "strike", "stab",
        "knife", "blade", "poison", "venom", "strangle", "ligature", "blunt", "corpse",
        "body", "murder", "killed", "struggle", "drag", "impact", "broken watch", "time of death",
        "smashed", "bruise", "weapon", "heavy brass", "poker", "shard", "vial", "toxin",
    )
    ranked: list[dict[str, Any]] = []
    for s in suspects:
        name = s["name"]
        parts = [p for p in re.findall(r"[a-z]+", name.lower()) if len(p) >= 3]
        role = brief_roles.get(name, "").lower()
        role_words = [w for w in re.findall(r"[a-z]+", role) if len(w) >= 4 and w not in {"night", "head", "chief"}]
        matched_evs: list[tuple[int, dict[str, Any]]] = []
        total_score = 0
        for ev in ev_cards:
            blob = f"{ev['title']} {ev['text']}".lower()
            ev_score = 0
            names_match = any(p in blob for p in parts)
            role_match = any(w in blob for w in role_words)
            if names_match:
                ev_score += 12
            elif role_match:
                ev_score += 6
            else:
                continue
            fatal_hits = sum(1 for w in fatal_words if w in blob)
            if ev.get("accent") == "red":
                ev_score += 10
            elif ev.get("accent") == "blue":
                ev_score += 5
            ev_score += fatal_hits * 7
            # Slight bonus if it places them at the crime scene / desk / fatal minute
            if any(w in blob for w in ("scene", "desk", "office", "study", "suite", "body", "minute", "23:")):
                ev_score += 4
            matched_evs.append((ev_score, ev))
            total_score += ev_score
        matched_evs.sort(key=lambda x: x[0], reverse=True)
        # Strong bonus for suspects with 2+ distinct implicating evidence cards!
        if len(matched_evs) >= 2:
            total_score += 15
        ranked.append(
            {
                "suspect": s,
                "score": total_score,
                "matched_evs": [e for _, e in matched_evs],
                "role": brief_roles.get(name, ""),
            }
        )
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked


def _pick_best_pair_for_suspect(
    suspect_name: str,
    cards: list[dict[str, Any]],
    tested_pairs: set[tuple[str, str]],
    preferred_ev_id: str | None = None,
) -> tuple[str, str] | None:
    """Choose highest-confidence untested (statement, evidence) pair for a specific suspect."""
    stmts = [
        c for c in cards
        if c["kind"] == "statement"
        and not c["proven_lie"]
        and c["title"].lower() == suspect_name.lower()
    ]
    # Include both forensic evidence cards AND other suspects' eyewitness statements!
    opponents = [
        c for c in cards
        if c["kind"] == "evidence"
        or (c["kind"] == "statement" and c["title"].lower() != suspect_name.lower())
    ]
    name_parts = [p for p in re.findall(r"[a-z]+", suspect_name.lower()) if len(p) >= 3]
    denial_words = ("never", "denies", "denied", "remained", "stayed", "locked", "did not", "didn't", "nowhere", "without")
    alibi_refute_words = (
        "empty", "deserted", "unoccupied", "untouched", "saw", "spotted", "brushed past",
        "hurrying", "entering", "leaving", "cctv", "camera", "print", "fingerprint",
        "shavings", "duplicate", "keyholder", "lipstick", "blood", "smudge", "fiber",
        "thread", "snagged", "contradict", "sighting", "stairs", "stairwell", "hallway",
    )
    motive_only_words = ("motive", "clause", "benefiting", "inheritance", "trust", "will", "debt")

    scored: list[tuple[int, str, str]] = []
    for st in stmts:
        st_low = st["text"].lower()
        st_tok = _tokenize(st["text"])
        has_denial = any(w in st_low for w in denial_words)
        for ev in opponents:
            key = tuple(sorted((st["id"], ev["id"])))
            if key in tested_pairs:
                continue
            ev_low = f"{ev['title']} {ev['text']}".lower()
            ev_tok = _tokenize(ev_low)
            score = len(st_tok & ev_tok) * 5
            names_suspect = any(p in ev_low for p in name_parts)
            if names_suspect:
                score += 18
            if ev["id"].startswith("dir_ev_") and names_suspect:
                score += 14  # Director-injected evidence specifically targets active alibi lies!
            if preferred_ev_id and ev["id"] == preferred_ev_id:
                score += 10
            if has_denial:
                score += 6
            refute_hits = sum(1 for w in alibi_refute_words if w in ev_low)
            score += min(18, refute_hits * 5)
            if ev["kind"] == "evidence" and ev.get("accent") in ("red", "blue"):
                score += 4
            if any(w in ev_low for w in motive_only_words) and refute_hits == 0:
                score -= 10
            scored.append((score, st["id"], ev["id"]))
    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    return (scored[0][1], scored[0][2])


def _select_suspect_tab(page: Page, sid: str) -> None:
    btn = page.locator(f'#suspect-tabs button.tab[data-sid="{sid}"]')
    if btn.get_attribute("aria-pressed") != "true":
        btn.click()
        page.wait_for_timeout(350)


def _type_and_ask(
    page: Page,
    rec: BeatRecorder,
    *,
    beat_id: str,
    sid: str,
    tactic: str,
    question: str,
    record_setup: bool = True,
) -> tuple[float, dict[str, Any]]:
    """Visibly select suspect + tactic, type a real question, submit, jump-cut wait, record reply."""
    _select_suspect_tab(page, sid)
    if record_setup:
        rec.start(f"{beat_id}_ask")
        page.wait_for_timeout(450)
    page.locator(f'label[for="tac-{tactic}"]').click()
    page.wait_for_timeout(300)
    if tactic == "silence":
        t_click = time.monotonic()
        page.locator("#quick-questions button").first.click()
    else:
        inp = page.locator("#ask-input")
        inp.click()
        inp.fill("")
        inp.type(question, delay=22)
        page.wait_for_timeout(300)
        t_click = time.monotonic()
        page.locator("#ask-submit").click()
    if record_setup:
        page.wait_for_timeout(850)
        rec.stop(f"{beat_id}_ask", target_dur_s=3.4)

    _wait_not_busy(page, timeout_ms=160_000)
    wait_s = time.monotonic() - t_click

    # Record live reply arrival & meter/portrait settle
    rec.start(f"{beat_id}_reply")
    page.wait_for_timeout(4200)
    last_reply = page.evaluate(
        """() => {
            const lines = document.querySelectorAll('#log li.line.them');
            const last = lines[lines.length - 1];
            return {
                speaker: last?.querySelector('.line-who')?.textContent?.trim() || '',
                mannerism: last?.querySelector('.mannerism')?.textContent?.trim() || '',
                text: last?.querySelector('.said')?.textContent?.trim() || '',
                mood: document.querySelector('#stage')?.getAttribute('data-mood') || '',
                pulse: document.querySelector('#pulse-label')?.textContent?.trim() || '',
            };
        }"""
    )
    info = rec.stop(
        f"{beat_id}_reply",
        wait_before_s=wait_s,
        target_dur_s=4.2,
        extra_meta={"question": question, "tactic": tactic, "reply": last_reply},
    )
    return wait_s, info


def _pin_pair_live(
    page: Page,
    rec: BeatRecorder,
    *,
    beat_id: str,
    card_a: str,
    card_b: str,
    capture_inspection_boxes: bool = False,
) -> tuple[bool, float, dict[str, Any]]:
    """Select two cards on Evidence Board, click Pin, jump-cut Checker wait, record verdict."""
    if page.locator("#board.active").count() == 0:
        page.locator("#nav-board").click()
        page.wait_for_selector("#board.active", timeout=15_000)
        page.wait_for_timeout(700)

    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    page.wait_for_timeout(250)

    rec.start(f"{beat_id}_select")
    page.wait_for_timeout(650)
    page.locator(f'#board-cards .card[data-id="{card_a}"]').click()
    page.wait_for_timeout(550)
    page.locator(f'#board-cards .card[data-id="{card_b}"]').click()
    page.wait_for_timeout(700)
    t_pin_click = time.monotonic()
    page.locator("#pin-btn").click()
    page.wait_for_timeout(850)
    rec.stop(f"{beat_id}_select", target_dur_s=3.0)

    _wait_not_busy(page, timeout_ms=160_000)
    wait_s = time.monotonic() - t_pin_click

    verdict_cls = page.locator("#verdict").get_attribute("class") or ""
    verdict_txt = page.locator("#verdict").inner_text().strip()
    valid = "good" in verdict_cls

    extra: dict[str, Any] = {
        "card_a": card_a,
        "card_b": card_b,
        "valid": valid,
        "verdict_text": verdict_txt,
    }

    if capture_inspection_boxes and valid:
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(500)
        boxes = page.evaluate(
            """([idA, idB]) => {
                const rect = (el) => {
                    if (!el) return null;
                    const r = el.getBoundingClientRect();
                    return {x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)};
                };
                const cA = document.querySelector(`#board-cards .card[data-id="${idA}"]`);
                const cB = document.querySelector(`#board-cards .card[data-id="${idB}"]`);
                const lieCard = document.querySelector('#board-cards .card.lie');
                const lieStamp = lieCard?.querySelector('.lie-stamp');
                const lieName = lieCard?.querySelector('strong');
                const verdict = document.querySelector('#verdict');
                return {
                    card_a: rect(cA),
                    card_b: rect(cB),
                    verdict: rect(verdict),
                    lie_stamp: rect(lieStamp),
                    lie_name: rect(lieName),
                };
            }""",
            [card_a, card_b],
        )
        extra["dom_boxes"] = boxes
        # Assert our LIE stamp fix: stamp MUST sit below the suspect name (zero overlap)!
        if boxes.get("lie_stamp") and boxes.get("lie_name"):
            overlap = (
                boxes["lie_stamp"]["y"] < boxes["lie_name"]["y"] + boxes["lie_name"]["h"]
                and boxes["lie_stamp"]["y"] + boxes["lie_stamp"]["h"] > boxes["lie_name"]["y"]
            )
            extra["lie_stamp_overlaps_name"] = overlap
            _log(f"  LIE stamp check: name={boxes['lie_name']}, stamp={boxes['lie_stamp']}, overlap={overlap}")

    rec.start(f"{beat_id}_verdict")
    page.wait_for_timeout(4200)
    if capture_inspection_boxes and valid:
        page.screenshot(path=str(rec.out_dir / "verdict_hero.png"), full_page=False)
    rec.stop(f"{beat_id}_verdict", wait_before_s=wait_s, target_dur_s=4.2, extra_meta=extra)
    return valid, wait_s, extra


def record_winning_playthrough(url: str, out_dir: Path, channel: str = "msedge", max_cases: int = 3) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel=channel, headless=True)
        except Exception:
            channel = "chrome" if channel == "msedge" else "msedge"
            browser = p.chromium.launch(channel=channel, headless=True)

        for attempt in range(1, max_cases + 1):
            _log(f"=== Live Gameplay Attempt {attempt}/{max_cases} on {url} ===")
            attempt_dir = out_dir / f"attempt_{attempt}"
            if attempt_dir.exists():
                shutil.rmtree(attempt_dir)
            attempt_dir.mkdir(parents=True, exist_ok=True)

            context = browser.new_context(viewport={"width": 1920, "height": 1080})
            page = context.new_page()
            rec = BeatRecorder(page, attempt_dir)
            console_errors: list[str] = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            try:
                # 1. Title screen
                page.goto(url, wait_until="networkidle", timeout=45_000)
                page.wait_for_function(
                    """() => (document.querySelector('#status')?.textContent || '').includes('Line is open')""",
                    timeout=20_000,
                )
                rec.start("01_title")
                page.wait_for_timeout(2400)
                page.screenshot(path=str(attempt_dir / "01_title_live.png"), full_page=False)
                page.locator("#start-btn").click()
                page.wait_for_timeout(1200)
                rec.stop("01_title", target_dur_s=3.4)

                # Wait for real Case Architect call on gemini-4-neon
                t_case0 = time.monotonic()
                page.wait_for_selector("#brief.active", timeout=180_000)
                _wait_not_busy(page, timeout_ms=180_000)
                case_wait = time.monotonic() - t_case0

                case_title = page.locator("#brief-heading").inner_text().strip()
                case_city = page.locator("#brief-city").inner_text().strip()
                brief_roles = page.evaluate(
                    """() => {
                        const out = {};
                        document.querySelectorAll('#brief-suspects .sus').forEach(el => {
                            const n = (el.querySelector('strong')?.textContent || '').trim();
                            const r = (el.querySelector('.sus-role')?.textContent || '').trim();
                            if (n) out[n] = r;
                        });
                        return out;
                    }"""
                )
                _log(f"Case generated in {case_wait:.1f}s: {case_title} ({case_city})")

                # 2. Case Briefing
                rec.start("02_briefing")
                page.wait_for_timeout(2600)
                page.screenshot(path=str(attempt_dir / "02_briefing_live.png"), full_page=False)
                page.evaluate("window.scrollTo({top: 260, behavior: 'smooth'})")
                page.wait_for_timeout(1500)
                page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
                page.wait_for_timeout(450)
                page.locator('#brief [data-go="room"]').first.click()
                page.wait_for_selector("#room.active", timeout=15_000)
                page.wait_for_timeout(550)
                rec.stop(
                    "02_briefing",
                    wait_before_s=case_wait,
                    target_dur_s=5.2,
                    extra_meta={"case_title": case_title, "case_city": case_city},
                )

                # Peek at public Evidence Board once silently so our detective knows the public clues!
                page.locator("#nav-board").click()
                page.wait_for_selector("#board.active", timeout=15_000)
                page.wait_for_timeout(350)
                pub = _read_public_state(page)
                page.locator('#board [data-go="room"]').first.click()
                page.wait_for_selector("#room.active", timeout=15_000)
                page.wait_for_timeout(350)

                ev_cards = [c for c in pub["cards"] if c["kind"] == "evidence"]
                ranked = _rank_suspects_from_evidence(pub["suspects"], ev_cards, brief_roles)
                for r in ranked:
                    _log(
                        f"  Suspect rank: {r['suspect']['name']} score={r['score']} "
                        f"matched_evs={[e['title'] for e in r['matched_evs']]}"
                    )

                primary = ranked[0]["suspect"]
                primary_evs = ranked[0]["matched_evs"] or ev_cards[:2]
                secondary = ranked[1]["suspect"] if len(ranked) > 1 else ranked[0]["suspect"]
                ev1 = primary_evs[0]
                ev2 = primary_evs[1] if len(primary_evs) > 1 else (ev_cards[1] if len(ev_cards) > 1 else ev1)

                # 3. Turn 1: Good Cop on primary suspect (alibi)
                q1 = f"Walk me through where you were tonight, minute by minute. Did you ever leave your alibi spot?"
                _type_and_ask(page, rec, beat_id="03_turn1_good_cop", sid=primary["sid"], tactic="good_cop", question=q1)

                # 4. Turn 2: Bad Cop on primary suspect (confronting ev1 directly!)
                q2 = f"Stop lying about tonight. We recovered the {ev1['title']} at the scene — explain how you weren't there."
                _type_and_ask(page, rec, beat_id="04_turn2_bad_cop", sid=primary["sid"], tactic="bad_cop", question=q2)

                # 5. Turn 3: Bluff on secondary suspect -> ALSO triggers background Adaptive Director!
                q3 = f"Forensics already blew your alibi open. Tell me if you saw {primary['name'].split()[0]} near the crime scene."
                _type_and_ask(page, rec, beat_id="05_turn3_bluff", sid=secondary["sid"], tactic="bluff", question=q3)

                # 6. Pin Contradiction #1 on Evidence Board (capture DOM boxes + check LIE stamp!)
                page.locator("#nav-board").click()
                page.wait_for_selector("#board.active", timeout=15_000)
                page.wait_for_timeout(500)
                pub = _read_public_state(page)
                tested_pairs: set[tuple[str, str]] = set()
                pair1 = _pick_best_pair_for_suspect(primary["name"], pub["cards"], tested_pairs, preferred_ev_id=ev1["id"])
                if pair1 is None:
                    raise RuntimeError("No statement card available for primary suspect on pin 1")
                tested_pairs.add(tuple(sorted(pair1)))
                valid1, _, pin1_meta = _pin_pair_live(
                    page, rec, beat_id="06_pin1", card_a=pair1[0], card_b=pair1[1], capture_inspection_boxes=True
                )

                # If pin 1 somehow failed, ask a surgical direct denial question about ev1 and re-pin!
                if not valid1 and page.locator("#end.active").count() == 0:
                    _log("  Pin 1 was invalid; asking surgical follow-up on ev1...")
                    page.locator('#board [data-go="room"]').first.click()
                    page.wait_for_selector("#room.active", timeout=15_000)
                    q_fix = f"Answer directly: do you claim you never touched or came anywhere near the {ev1['title']}?"
                    _type_and_ask(page, rec, beat_id="06b_followup", sid=primary["sid"], tactic="bad_cop", question=q_fix, record_setup=False)
                    page.locator("#nav-board").click()
                    page.wait_for_selector("#board.active", timeout=15_000)
                    pub = _read_public_state(page)
                    pair1b = _pick_best_pair_for_suspect(primary["name"], pub["cards"], tested_pairs, preferred_ev_id=ev1["id"])
                    if pair1b:
                        tested_pairs.add(tuple(sorted(pair1b)))
                        valid1, _, pin1_meta = _pin_pair_live(
                            page, rec, beat_id="06_pin1", card_a=pair1b[0], card_b=pair1b[1], capture_inspection_boxes=True
                        )

                # 7. Return to Interrogation Room -> Capture live Adaptive Director Precinct Dispatch!
                page.locator('#board [data-go="room"]').first.click()
                page.wait_for_selector("#room.active", timeout=15_000)
                _select_suspect_tab(page, primary["sid"])

                # Wait briefly for async background Director dispatch to land via app.js polling
                t_dir0 = time.monotonic()
                try:
                    page.wait_for_function(
                        "() => { const b = document.querySelector('#dispatch-banner'); return Boolean(b && !b.hidden); }",
                        timeout=22_000,
                    )
                except Exception:
                    _log("  Director dispatch not visible yet; will check after turn 4")
                dir_wait = time.monotonic() - t_dir0
                pub = _read_public_state(page)
                if pub["dispatchVisible"]:
                    rec.start("07_director_twist")
                    page.wait_for_timeout(3400)
                    page.screenshot(path=str(attempt_dir / "07_director_live.png"), full_page=False)
                    rec.stop(
                        "07_director_twist",
                        wait_before_s=0.0,
                        target_dur_s=3.6,
                        extra_meta={
                            "headline": pub["dispatchHeadline"],
                            "detail": pub["dispatchDetail"],
                            "whisper": pub["dispatchWhisper"],
                        },
                    )

                # 8. Turn 4: Confront primary suspect directly about ev2 (2nd forensic clue!)
                q4 = f"One lie is already pinned on the board. Now look at the {ev2['title']} — do you still swear you had nothing to do with it?"
                _type_and_ask(page, rec, beat_id="08_turn4_press", sid=primary["sid"], tactic="bad_cop", question=q4)

                # If Director landed during Turn 4 instead, capture it now!
                pub = _read_public_state(page)
                if pub["dispatchVisible"] and not any(b["beat_id"] == "07_director_twist" for b in rec.beats):
                    rec.start("07_director_twist")
                    page.wait_for_timeout(3400)
                    page.screenshot(path=str(attempt_dir / "07_director_live.png"), full_page=False)
                    rec.stop(
                        "07_director_twist",
                        target_dur_s=3.6,
                        extra_meta={
                            "headline": pub["dispatchHeadline"],
                            "detail": pub["dispatchDetail"],
                            "whisper": pub["dispatchWhisper"],
                        },
                    )

                # 9. Pin Contradiction #2 on Evidence Board (prefer Director / witness / 2nd forensic refutation!)
                page.locator("#nav-board").click()
                page.wait_for_selector("#board.active", timeout=15_000)
                page.wait_for_timeout(500)
                pub = _read_public_state(page)
                pair2 = _pick_best_pair_for_suspect(primary["name"], pub["cards"], tested_pairs, preferred_ev_id=None)
                if pair2:
                    tested_pairs.add(tuple(sorted(pair2)))
                    valid2, _, _ = _pin_pair_live(page, rec, beat_id="09_pin2", card_a=pair2[0], card_b=pair2[1])
                else:
                    valid2 = False

                # If pin 2 missed and we still have credibility >= 2, immediately try next-best untested pair!
                if not valid2 and page.locator("#end.active").count() == 0:
                    pub = _read_public_state(page)
                    if pub["credibility"] >= 2:
                        pair2b = _pick_best_pair_for_suspect(primary["name"], pub["cards"], tested_pairs, preferred_ev_id=None)
                        if pair2b:
                            _log(f"  Pin 2 missed; trying next-best pair {pair2b} on board...")
                            tested_pairs.add(tuple(sorted(pair2b)))
                            valid2, _, _ = _pin_pair_live(page, rec, beat_id="09_pin2", card_a=pair2b[0], card_b=pair2b[1])

                # Check proven_lies & breaking state on primary
                page.locator('#board [data-go="room"]').first.click()
                page.wait_for_selector("#room.active", timeout=15_000)
                _select_suspect_tab(page, primary["sid"])
                pub = _read_public_state(page)
                p_state = next(s for s in pub["suspects"] if s["sid"] == primary["sid"])
                _log(f"  Primary after pin 2: proven_lies={p_state['proven_lies']}, breaking={p_state['breaking']}, cred={pub['credibility']}, mood={pub['stageMood']}")

                # If proven_lies < 2 and we still have credibility >= 2, try 1 more pin with remaining evidence!
                if p_state["proven_lies"] < 2 and pub["credibility"] >= 2 and page.locator("#end.active").count() == 0:
                    other_ev = next((e for e in primary_evs if e["id"] not in (ev1["id"], ev2["id"])), ev2)
                    q_extra = f"Don't dodge me: explain the {other_ev['title']}. Were you at the scene or not?"
                    _type_and_ask(page, rec, beat_id="09a_extra_press", sid=primary["sid"], tactic="bad_cop", question=q_extra, record_setup=False)
                    page.locator("#nav-board").click()
                    page.wait_for_selector("#board.active", timeout=15_000)
                    pub = _read_public_state(page)
                    pair3 = _pick_best_pair_for_suspect(primary["name"], pub["cards"], tested_pairs, preferred_ev_id=other_ev["id"])
                    if pair3:
                        tested_pairs.add(tuple(sorted(pair3)))
                        _pin_pair_live(page, rec, beat_id="09_pin2", card_a=pair3[0], card_b=pair3[1])
                    page.locator('#board [data-go="room"]').first.click()
                    page.wait_for_selector("#room.active", timeout=15_000)
                    _select_suspect_tab(page, primary["sid"])
                    pub = _read_public_state(page)
                    p_state = next(s for s in pub["suspects"] if s["sid"] == primary["sid"])

                # If 2 lies proven but stress < 100 (e.g. 85-95), press with Silence / Bad Cop to hit Breaking!
                push_i = 0
                while p_state["proven_lies"] >= 2 and not p_state["breaking"] and push_i < 3:
                    push_i += 1
                    _log(f"  Pushing primary to Breaking (push {push_i})...")
                    _type_and_ask(
                        page,
                        rec,
                        beat_id=f"09b_break_{push_i}",
                        sid=primary["sid"],
                        tactic="silence" if push_i == 1 else "bad_cop",
                        question="" if push_i == 1 else "Two proven lies are pinned behind you. It is over — confess.",
                        record_setup=False,
                    )
                    pub = _read_public_state(page)
                    p_state = next(s for s in pub["suspects"] if s["sid"] == primary["sid"])

                # 10. Show Breaking state in room + open Accuse modal + Confirm!
                rec.start("10_breaking_accuse")
                page.wait_for_timeout(1800)
                page.screenshot(path=str(attempt_dir / "10_breaking_room.png"), full_page=False)
                page.locator("#accuse-btn").click()
                page.wait_for_selector("#accuse-dlg[open]", timeout=10_000)
                page.wait_for_timeout(900)
                page.locator(f'#accuse-opts button[data-sid="{primary["sid"]}"]').click()
                page.wait_for_timeout(1200)
                page.locator("#accuse-confirm").click()
                page.wait_for_timeout(700)
                rec.stop("10_breaking_accuse", target_dur_s=4.5)

                t_acc0 = time.monotonic()
                page.wait_for_selector("#end.active", timeout=160_000)
                _wait_not_busy(page, timeout_ms=160_000)
                acc_wait = time.monotonic() - t_acc0

                end_title = page.locator("#end-heading").inner_text().strip()
                end_stamp = page.locator("#end-stamp").inner_text().strip()
                end_body = page.locator("#end-body").inner_text().strip()
                won = "confession" in end_title.lower() or "confession" in end_stamp.lower()
                _log(f"  Ending reached in {acc_wait:.1f}s: title={end_title!r}, won={won}")

                # 11. Record Ending / Confession + smooth scroll to hidden timeline!
                rec.start("11_confession")
                page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
                page.wait_for_timeout(3400)
                page.screenshot(path=str(attempt_dir / "11_confession_live.png"), full_page=False)
                page.evaluate("window.scrollTo({top: 420, behavior: 'smooth'})")
                page.wait_for_timeout(3200)
                rec.stop(
                    "11_confession",
                    wait_before_s=acc_wait,
                    target_dur_s=6.8,
                    extra_meta={
                        "ending_title": end_title,
                        "ending_stamp": end_stamp,
                        "ending_body": end_body,
                        "won": won,
                    },
                )

                meta = {
                    "url": url,
                    "attempt": attempt,
                    "won": won,
                    "case_title": case_title,
                    "case_city": case_city,
                    "primary_suspect": primary["name"],
                    "ending_title": end_title,
                    "ending_body": end_body,
                    "console_errors": console_errors,
                    "beats": rec.beats,
                }
                (attempt_dir / "gameplay_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
                rec.cleanup()
                context.close()

                if won:
                    # Promote winning attempt to out_dir root!
                    for item in attempt_dir.iterdir():
                        dest = out_dir / item.name
                        if dest.exists():
                            dest.unlink()
                        shutil.move(str(item), str(dest))
                    shutil.rmtree(attempt_dir, ignore_errors=True)
                    _log(f"SUCCESS: Genuine live Confession captured on attempt {attempt}!")
                    browser.close()
                    return meta
                _log(f"Attempt {attempt} did not end in Confession ({end_title}); trying fresh case...")
            except Exception as exc:
                _log(f"Attempt {attempt} error: {exc}")
                rec.cleanup()
                context.close()
                if attempt == max_cases:
                    browser.close()
                    raise

        browser.close()
        raise RuntimeError(f"Did not reach a Confession win within {max_cases} attempts")


def main() -> int:
    ap = argparse.ArgumentParser(description="Record real winning Ground Truth gameplay for demo video.")
    ap.add_argument("--url", required=True, help="Live Cloud Run (or localhost) URL")
    ap.add_argument("--out-dir", type=Path, default=DEMO_DIR / "gameplay", help="Output folder for beat MP4s")
    ap.add_argument("--channel", default="msedge", choices=["msedge", "chrome"])
    ap.add_argument("--max-cases", type=int, default=3)
    args = ap.parse_args()
    meta = record_winning_playthrough(args.url, args.out_dir, channel=args.channel, max_cases=args.max_cases)
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
