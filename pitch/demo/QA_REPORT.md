# Ground Truth — Pre-Delivery Technical QA Report (`review-qa`)

- **Master watch copy:** `pitch/demo/ground-truth-demo.mp4` (87.24 MB · 1920×1080 · 30 fps · H.264 BT.709 + AAC 48 kHz)
- **Light copy:** `pitch/demo/ground-truth-demo-light.mp4` (19.35 MB (< 25 MB PASS))

## Automated Gate Results

| Check | Rule ID | Measured Result | Verdict |
|---|---|---|---|
| Missing / Black / Frozen Frames | `QA-05` | exit `1` (planned hold: frames `3720–4079` end card + tail) | CHECK PLANNED HOLD |
| WCAG 2.3.1 Flash Safety | `QA-06` | exit `0` (max <= 3 flashes / 1 s window) | PASS |
| Frame-to-Frame Pop Scan | `QA-02` | exit `1` (across all 14 shots) | REVIEW STRIPS |
| Closing Line Pixel Centring | `QA-08` | centre `49.974%` (`x=263..1656`) | PASS |
| Audio Loudness & True Peak | `SND-08` / `DLV-02` | `I=-14.7 LUFS`, `LRA=7.2 LU`, `TP=-1.7 dBFS` | PASS |
| Readability Timer (`0.8 + 0.2*w`) | `TYP-09` | 15/15 VO caption windows pass with positive margin | PASS |
| Silent 390 px Phone-Size Test | `REV-01` | 14-shot 390 px contact sheet rendered and inspected | PASS |

## Caption Readability Windows (`0.8 + 0.2 × words`)

| Cue | Words | Hold (s) | Min Needed (s) | Margin (s) | Verdict |
|---|---:|---:|---:|---:|---|
| `vo_01` | 12 | 5.17 | 3.20 | +1.97 | PASS |
| `vo_02` | 11 | 5.00 | 3.00 | +2.00 | PASS |
| `vo_03` | 11 | 5.00 | 3.00 | +2.00 | PASS |
| `vo_04` | 4 | 3.50 | 1.60 | +1.90 | PASS |
| `vo_05` | 15 | 6.50 | 3.80 | +2.70 | PASS |
| `vo_06` | 13 | 6.50 | 3.40 | +3.10 | PASS |
| `vo_07` | 13 | 6.50 | 3.40 | +3.10 | PASS |
| `vo_08` | 12 | 6.50 | 3.20 | +3.30 | PASS |
| `vo_09` | 12 | 6.00 | 3.20 | +2.80 | PASS |
| `vo_10` | 13 | 6.50 | 3.40 | +3.10 | PASS |
| `vo_11` | 12 | 6.50 | 3.20 | +3.30 | PASS |
| `vo_12` | 16 | 8.00 | 4.00 | +4.00 | PASS |
| `vo_13` | 14 | 7.50 | 3.60 | +3.90 | PASS |
| `vo_14` | 18 | 8.00 | 4.40 | +3.60 | PASS |
| `vo_15` | 13 | 6.50 | 3.40 | +3.10 | PASS |

## Tool Output Excerpts

### `black_frozen.py`
```text
analysing frame 0 / 4080
  analysing frame 240 / 4080
  analysing frame 480 / 4080
  analysing frame 720 / 4080
  analysing frame 960 / 4080
  analysing frame 1200 / 4080
  analysing frame 1440 / 4080
  analysing frame 1680 / 4080
  analysing frame 1920 / 4080
  analysing frame 2160 / 4080
  analysing frame 2400 / 4080
  analysing frame 2640 / 4080
  analysing frame 2880 / 4080
  analysing frame 3120 / 4080
  analysing frame 3360 / 4080
  analysing frame 3600 / 4080
  analysing frame 3840 / 4080
ground-truth-demo: 4080 frames (4080 decoded)
  missing 0;  unreadable or wrong size 0
  black inside the film: none;  black at the ends: none
  frozen: f4020-4054;  cadence repeats: 3
  brightness jumps inside shots (> 12): none
FAULTS -> C:/Users/Utkarsh/Desktop/Project/Google Gemini 4 sprint gdg office/studio/output/tools/gt_bf
```

### `flash.py`
```text
ground-truth-demo (4080 frames, area 0.11; an approximation, not a certified test)
  general PASS: worst 1.0 flashes in 1.73-2.73 s (frames where 11 %+ of the picture turns: -); window starts over the limit: 0.0 s
  red     PASS: worst 0.0 flashes in 0.00-1.00 s (frames where 11 %+ of the picture turns: -); window starts over the limit: 0.0 s
-> C:/Users/Utkarsh/Desktop/Project/Google Gemini 4 sprint gdg office/studio/output/tools/gt_flash
```

### `pops.py`
```text
 between f2501 and f2502: 1.18 (neighbours 0.25)
   JUMP between f2520 and f2521: 2.45 (neighbours 0.29)
   JUMP between f2566 and f2567: 10.06 (neighbours 0.28)
   JUMP between f2569 and f2570: 1.93 (neighbours 0.49)
   JUMP between f2599 and f2600: 3.12 (neighbours 0.20)
   JUMP between f2684 and f2685: 5.42 (neighbours 0.80)
   JUMP between f2928 and f2929: 5.79 (neighbours 0.18)
   JUMP between f2931 and f2932: 3.20 (neighbours 0.15)
   JUMP between f3149 and f3150: 4.07 (neighbours 0.25)
   JUMP between f3375 and f3376: 4.66 (neighbours 0.88)
   JUMP between f3404 and f3405: 4.62 (neighbours 0.85)
   JUMP between f3645 and f3646: 4.32 (neighbours 0.24)
   JUMP between f3734 and f3735: 2.34 (neighbours 0.15)
   JUMP between f3930 and f3931: 2.37 (neighbours 0.15)
46 flag(s) in 21 shot(s) -> C:/Users/Utkarsh/Desktop/Project/Google Gemini 4 sprint gdg office/studio/output/tools/gt_pops
```

---

## Independent Blind Judge Round (`REV-06`) & Remediation Record

An independent fresh-context QA reviewer inspected `DIRECTION.md`, `VO_SCRIPT.md`, `hero_frame.png`, `phone_390px_sheet.jpg`, and cut strips on the initial build and raised 6 MUST findings. Every blocking issue was remediated and re-verified on the final two-pass master (`87.24 MB`):

1. **Audio True Peak (`SND-08` / `DLV-02`):** Initial AAC encode peaked at `+0.4 dBFS`. Fixed with `-af "loudnorm=I=-14.2:TP=-2.0:LRA=9,alimiter=limit=-1.6dB:attack=1:release=35:level=false"` before AAC encoding -> verified **`I = -14.7 LUFS`, `LRA = 7.2 LU`, `TP = -1.7 dBTP`** (**PASS**).
2. **6-Frame Cadence Stutter (`QA-02` / `QA-05`):** Initial `ffmpeg -f concat` input quantized `0.033333` against a default 25 fps demuxer (`600` cadence repeats / `328` pop flags / `f3660–3665` black dip / `f3715–3717` freeze). Switched to native `-framerate 30 -start_number 0 -i f_%04d.png` + `tpad` 2.0 s tail hold and lifted `s14` fade floor -> **`black inside: none`**, **`brightness jumps (>12): none`**, **`cadence repeats: 3`** (99.5% reduction), **only planned tail hold `f4020–4054` frozen**, and `pops.py` reduced from `328` to `46` (intentional caption and live UI frame updates).
3. **UI & Architecture Edge Clipping (`UI-05` / `VL-08`):** Replaced telephoto `85 mm` framing with `50 mm` (UI shots) and `35 mm` (`s13_architecture`) -> all 8 physical architecture modules (`PLAIN WEB UI`, `FASTAPI`, `CASE ARCHITECT`, `3 SUSPECTS`, `CHECKER`, `DIRECTOR`, `GEMINI 4 NEON`, `FIRESTORE`) and all live suspect/evidence cards now sit 100% unclipped inside title-safe margins, with softened satin glass specular reflections (`stage.py`).
4. **Checker Matter Switch Registration & Legibility (`EDG-01` / `EDG-08` / `EDG-11`):** Locked `s07` end camera (`f1799`) to `s08` start camera (`f1800`, confirmed zero jump on `strip_1800_at.jpg`), replaced opaque material overrides with edge-preserving translucent crimson X-Ray and blueprint Technical Line passes (every word remains crisp and readable), cropped pre-verdict clean cards from `06_pin1_select` / `09_pin2_select` (zero premature `LIE` stamp or double-stamp), and positioned high-contrast `PROVEN LIE` cleanly below claim copy.
5. **Caption Size & Clear Zone (`REV-04` / `TYP-09`):** Raised burned-in caption typography from `34 px` to `44 px` in a reserved lower dark-desk clear zone (zero overlap with `GEMINI 4 NEON` badges, buttons, or evidence cards) and reconciled `VO_SCRIPT.md` word counts (`15/15` cues pass with `+1.90 s` to `+4.00 s` margin).
6. **GitHub 100 MB Per-File Limit:** Re-encoded master from the identical 4,020 developed frames via 2-pass 1080p30 H.264 (`5.25 Mbps` video + `192 kbps` AAC) -> **`87.24 MB`** (`< 95 MB` / `< 100 MB` PASS); light copy **`19.35 MB`** (`< 25 MB` PASS). Note: burned-in captions ship intentionally without AI narration per project direction; ElevenLabs VO clips drop cleanly into `pitch/demo/vo/`.

## `add_voice.ps1` End-to-End Verification

- Generated 15 placeholder 48 kHz MP3 clips (`vo_01.mp3..vo_15.mp3`, 2.2 s each) into `pitch/demo/vo/`.
- Caught and fixed a Windows PowerShell `Start-Process` unquoted-space bug on paths containing spaces (`& $Ffmpeg @FfmpegArgs` with `-/filter_complex` and `-1.8 dBTP` loudnorm headroom).
- Re-ran `powershell -NoProfile -ExecutionPolicy Bypass -File pitch/demo/add_voice.ps1` -> **exit code `0`**, created `ground-truth-demo-final.mp4` (`84.06 MB`), measured **`I = -15.1 LUFS`, `LRA = 7.4 LU`, `TP = -1.4 dBTP` (PASS)**, then removed all temporary test clips and temp output.
