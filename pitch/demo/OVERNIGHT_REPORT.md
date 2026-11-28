# Ground Truth — Overnight Autonomous V2 Build Report

**Date:** 28 November 2026  
**Live Deployment:** https://ground-truth-fkxb2bf5qa-el.a.run.app (`geminisprints26blr-3895`, `asia-south1`, revision `ground-truth-00005-hrz`, `GT_STORE=firestore`, `gemini-4-neon` medium thinking)  
**Git Status:** All work committed locally on `main` (no `git push` performed; zero files > 100 MB; private studio tooling strictly untracked).

---

## 1. Live Game Overhaul (`ground-truth/`, Deployed & Verified Live)

1. **Subway Soundscape Replacing Rain Static (`25149d0`):**
   - Removed the procedural white-noise rain buffer completely.
   - Built a quiet dark-concrete precinct room tone (double low-passed air + faint 58.5/117 Hz fluorescent ballast hum) plus a randomized 40–120 s passing subway motif (stereo-panned sub-rumble, Doppler traction motor pitch glide, rhythmic rail-joint double clacks, metallic brake squeal, synced overhead lamp sway) and small UI foley cues (tactic clicks, pin thud, red-string pull, `LIE` stamp slam, dispatch chime, typewriter ticks).
   - Renamed the mute toggle to **`Sound`** (starts **OFF** by default) and documented every sound in `ground-truth/src/ground_truth/web/assets/audio/SOURCES.md`.
2. **Living GPU-Composited UI Motion (`25149d0`):**
   - Added subtle slow room push-in, fluorescent lamp flicker, subway-synced lamp sway, breathing & crossfading suspect portraits with stress-spike flinch, word-by-word typewriter replies, easing stress meters, dealt evidence cards, drawing SVG red contradiction string, slamming `LIE` stamp, crisp screen fades, slow Confession reveal, and a subtle rain-on-glass condensation canvas.
   - Zero layout shift (transform/opacity GPU-only) and full `prefers-reduced-motion` support.
3. **Five 1080p Blender 5.2 Cutscenes + Darker Noir Re-Grade (`781263d`, `7e46a86`):**
   - Rendered and wired `intro.mp4` (`4.67 MB`), `twist.mp4` (`1.16 MB`), `confession.mp4` (`2.30 MB`), `wrong_suspect.mp4` (`2.88 MB`), and muted looping `room_loop.mp4` (`0.96 MB`), each `<= 6 MB` with H.264 BT.709 `+faststart`, `-14 LUFS`, 1080p JPEG poster frames, Skip button, `Esc` shortcut, and static-still reduced-motion fallback.
   - Re-developed/re-graded all room-interior cutscenes to eliminate milky volumetric lift and match `hero_frame.png`'s deep noir blacks (`p10 = 18.6–28.7`, `mean = 37.6–49.6`), then redeployed revision `ground-truth-00005-hrz`.
4. **Verification:**
   - All 4 checks green: `ruff format --check`, `ruff check`, `mypy` (16 files), `pytest` (**36 passed, 96.52% line coverage**), plus `node --check app.js`.
   - Live Cloud Run `/readyz` confirmed `{"status":"ready","model":"gemini-4-neon","store":"FirestoreCaseStore"}`.
   - Automated Playwright playthrough reached a genuine earned **Confession** (`LAST CALL AT THE VELVET MERIDIAN`, `Evelyn Cross`) on live `gemini-4-neon`, verifying Sound toggle, Intro cutscene, Director Twist cutscene, and Confession cutscene in production.

---

## 2. Demo Film Rebuilt from Scratch (`pitch/demo/`)

- **Direction & Self-Gated Pipeline:** Completed all 9 gates (Brief → References → 3-route Direction probes choosing monochrome noir + registered Checker matter switch → Visual language with 0 token literals → Hero Frame `pitch/demo/hero_frame.png` → Gate 6 Proof in Motion → Full 4,020-frame 1080p30 production → Independent blind judge review + full remediation → Final delivery). Documented in `pitch/demo/DIRECTION.md` and `pitch/demo/RENDER_LOG.md`.
- **Real Live Gameplay & 3D Craft:** Staged real live Cloud Run `gemini-4-neon` recordings on physical bevelled smoked-glass slabs over a brushed-steel interrogation desk, with lifted forensic cards, expanding touch halos, pixel-locked `s07→s08` Checker scan-seam into edge-preserving translucent crimson X-Ray and vector blueprint Technical Line passes, an 8-module physical 3D glass architecture overview (`PLAIN WEB UI` → `FASTAPI` → `CASE ARCHITECT` / `3 SUSPECTS` / `CHECKER` / `DIRECTOR` → `GEMINI 4 NEON` / `FIRESTORE`), and a calm pixel-centred closing card.
- **No AI Narration (ElevenLabs-Ready):** Delivered music + SFX + burned-in `44 px` phone-readable captions (`pitch/demo/ground-truth-demo.mp4` and `< 25 MB` light copy) with pre-ducked VO gaps, `pitch/demo/VO_SCRIPT.md`, and `pitch/demo/add_voice.ps1` (fixed a PowerShell space-quoting bug and verified end-to-end with 15 placeholder MP3s: `exit 0`, `I = -15.1 LUFS`, `TP = -1.4 dBTP`).
- **Final Delivered Files & Verified QA (`pitch/demo/QA_REPORT.md`):**
  - `pitch/demo/ground-truth-demo.mp4`: **`87.24 MB`** (2-pass 1080p30 H.264 @ 5.25 Mbps + 192 kbps AAC, BT.709, `< 95 MB` / `< 100 MB` GitHub safe)
  - `pitch/demo/ground-truth-demo-light.mp4`: **`19.35 MB`** (full 1080p30 `< 25 MB`)
  - Audio loudness: **`I = -14.7 LUFS`, `LRA = 7.2 LU`, `TP = -1.7 dBTP`** (PASS)
  - Closing line pixel centring: **`49.974%`** (`x=263..1656`, PASS)
  - WCAG 2.3.1 flash safety: **PASS** (`worst 1.0` general, `0.0` red)
  - Integrity: **`4,080/4,080` decoded**, `0` missing, `black inside: none`, `brightness jumps: none`, `cadence repeats: 3` (down from 600), only planned 2.0 s tail hold frozen
  - Caption readability: **`15/15` PASS** (`+1.90 s` to `+4.00 s` margin), visually inspected on 390 px silent contact sheet

---

## 3. README Media, Docs & Disk Hygiene

- Regenerated 5 crisp `< 1.5 MB` GIFs in `docs/media/`: `studio_noir_intro.gif` (`1.39 MB`), `checker_xray_proof.gif` (`1.35 MB`), `architecture_desk.gif` (`1.05 MB`), `live_game_motion.gif` (`0.29 MB`), `live_board_pin.gif` (`0.13 MB`), plus `hero_studio_still.png` (`2.11 MB`).
- Updated root `README.md` and `ground-truth/docs/BUILD_PLAN.md` to reflect the new hero still, GIFs, 36 tests / 96.5% coverage, subway soundscape, 5 cutscenes, and 2:16 demo.
- Cleaned multi-GB temporary EXR/PNG frame banks under `studio/output/ground_truth/` after final QA verification.

---

## 4. What Remains for You (5 Minutes Before Final Push)

1. *(Optional — for narrated demo)* Generate the 15 clips from `pitch/demo/VO_SCRIPT.md` in ElevenLabs, save them as `pitch/demo/vo/vo_01.mp3`..`vo_15.mp3`, and run:
   ```powershell
   powershell -File pitch/demo/add_voice.ps1
   ```
   This produces `pitch/demo/ground-truth-demo-final.mp4` (`~87 MB`, mastered to `-14 LUFS / <= -1 dBTP`).
2. Review `git log -n 5` and `pitch/demo/ground-truth-demo.mp4`, then `git push` when ready.
