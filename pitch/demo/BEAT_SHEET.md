# Ground Truth — Submission Demo Video Beat Sheet

**Target:** `2:05–2:25` (`125–145 s`, strictly under 3:00), `1920×1080`, `30 fps`, H.264 (`yuv420p`) + AAC 48 kHz stereo, mastered to **−14 LUFS / −1.0 dBTP** (`SND-08`, `DLV-01`, `DLV-02`).
**Deliverables:** `pitch/demo/ground-truth-demo.mp4` (master) and `pitch/demo/ground-truth-demo-light.mp4` (< 100 MB web copy, `DLV-03`).
**Visual Law (`VL`, `COL-02`, `TYP`):** Strict monochrome noir palette (`#09090b` slate, `#eaeae5` dossier paper, `#f7f7f5` stark white) with neon red (`#ff2233` / `#a80b1c`) and neon blue (`#00d4ff`) reserved exclusively for forensic clues, proven lies, Checker verdicts, and Breaking states. Self-hosted OFL typography (`Archivo Condensed`, `Inter`, `Geist Mono`). Burned-in high-contrast captions throughout (`TYP-10`, `TYP-11`) for muted viewing (`REV-04`).

## Beats & Clock

| Time | Dur | Beat | Visual Source | Audio / Caption Intent | Rules |
|---|---|---|---|---|---|
| `0:00–0:08` | 8 s | **Cold Open** | Improved 3D `street_crane.mp4` (wet asphalt, Halcyon facade, single overhead lamp) | Rain bed + distant thunder + sparse D-minor contrabass/cello; Kokoro narrator line 1 | `LGT-14`, `CAM-05`, `SND-04` |
| `0:08–0:12` | 4 s | **Title Reveal** | Noir title plate over dimmed rain-street frame: `GROUND TRUTH` + crimson hairline | Low piano D2 hit on reveal; hold clean breathing room | `TYP-01`, `COL-02`, `EDT-02` |
| `0:12–0:16.5` | 4.5 s | **Hook 1: Three suspects** | Triplet cut of improved 3D `room_leon`, `room_vera`, `room_ada` (1.5 s each on beat) + bold title caption `"THREE SUSPECTS."` | Piano motif + narrator: *"Three suspects. Each knows only what they saw."* | `LGT-08`, `LGT-15`, `EDT-03` |
| `0:16.5–0:21` | 4.5 s | **Hook 2: One hidden timeline** | Improved `insert_glass` (dark-field neon-blue fingerprint macro, 2.2 s) → `lobby` CCTV (30 mm, 2.3 s) + `"ONE HIDDEN TIMELINE."` | Sharp glass/cut transient + narrator: *"One hidden timeline."* | `LGT-11`, `MAT-08`, `CMP-03` |
| `0:21–0:25` | 4 s | **Hook 3: Everyone lies** | Improved `room_leon_broken` (2.5 s) → crisp cut to live Cloud Run browser (1.5 s) + `"EVERYONE LIES."` | Muted trumpet turn + narrator: *"Everyone has a secret. Everyone lies."* | `MOT-12`, `EDT-05` |
| `0:25–0:34` | 9 s | **Live Cloud Run: New Case** | Real browser on live Cloud Run URL (top-right URL pill + lower third `"Live: every line is a real gemini-4-neon call"`). Click `Open new case` → `[WAIT CUT]` → Case Briefing generated live | Music ducks cleanly under narration; caption marks real `gemini-4-neon` case generation | `UI-04`, `TYP-10` |
| `0:34–0:46` | 12 s | **Live Interrogation & Tactics** | Enter Interrogation Room → real typed detective question (`Good Cop`) → `[WAIT CUT]` → suspect answers in character, statement pinned → switch to `Bad Cop` + follow-up → `[WAIT CUT]` → meters climb toward 60-cap notch, portrait reacts | Subtle UI/keyboard cadence + narrator explains isolated memory & tactic stress cap | `UI-05`, `MOT-04` |
| `0:46–0:54` | 8 s | **Second Suspect & Lie** | Switch suspect tab + `Bluff` → `[WAIT CUT]` → triggers background Adaptive Director on Cloud Run (`--no-cpu-throttling`) | Narrator notes Turn 3 launches the non-blocking background Director | `EDT-04` |
| `0:54–1:06` | 12 s | **Evidence Board & Checker Verdict + Matter Switch** | Evidence Board → pair suspect statement + contradicting forensic card → `Pin Contradiction` → `[WAIT CUT]` → neon-red Checker verdict, catenary red string draws, `LIE` stamp lands clear of suspect name → **1.8 s edgy schematic/x-ray matter switch** with 0-px DOM-aligned tracking reticles on Card A, Card B, and `PROVEN LIE` | Crisp percussive hit on matter switch (`EDG-05`); narrator explains Checker vs hidden timeline | `EDG-01`, `EDG-05`, `COL-02` |
| `1:06–1:16` | 10 s | **Director Twist Live** | Back in Interrogation Room → live `PRECINCT DISPATCH` banner + holding-cell whisper / injected clue arrives asynchronously → press primary suspect with 2nd forensic clue → `[WAIT CUT]` | Low tension pulse; narrator highlights live Adaptive Director intervention | `UI-06` |
| `1:16–1:26` | 10 s | **2nd Proven Lie → Breaking** | Evidence Board → pin 2nd contradiction → `[WAIT CUT]` → 2nd neon-red `PROVEN LIE` → suspect hits `BREAKING` (100 stress, red rim, broken state) | Rising low strings; narrator notes two proven lies unlock Breaking point | `COL-02`, `UI-05` |
| `1:26–1:42` | 16 s | **Accusation & Real Confession** | Click `Accuse` → select Breaking culprit → confirm → `[WAIT CUT]` → **CONFESSION** screen: real `gemini-4-neon` confession + revealed minute-by-minute ground-truth timeline & secrets | Bowed vibraphone D-minor chord on confession reveal; hold readable | `TYP-08`, `EDT-06` |
| `1:42–2:02` | 20 s | **Architecture Card** | Animated noir schematic (`ui-as-object`, self-hosted OFL fonts): `Browser` → `FastAPI on Cloud Run (SAIF Guardrails · OCC Locks)` → `Case Architect / Suspects ×3 / Checker / Async Director` → `gemini-4-neon (Vertex AI · Medium Thinking · Structured JSON)` + `Cloud Firestore` | Clear spoken walkthrough of single-model structured architecture & anti-prompt-hack lock | `UI-01`, `TYP-04`, `COL-02` |
| `2:02–2:15` | 13 s | **Calm End Card** | Calm last shot: dimmed `room_title.mp4` ambient bulb swing, centered `GROUND TRUTH`, live Cloud Run URL, `github.com/Auenchanters/Google-Gemini-4-sprint`, `Utkarsh Singh Yadav · Gemini 4 Sprints` | Music & rain fade cleanly to silence (`CAM-12`, `QA-08`, `TYP-07`) | `CAM-12`, `QA-08`, `TYP-07` |

## Pre-Delivery QA Gates (`review-qa`)
1. Duration between `2:00` and `2:30` (strictly `< 3:00`).
2. Loudness measured with `ffmpeg ebur128`: integrated `−14.0 ± 1.0 LUFS`, true peak `<= −1.0 dBTP` (`SND-08`).
3. Zero missing/black/unexpected frozen frames (`QA-07` via `blackdetect` / `freezedetect`).
4. Flash safety check (`QA-06`: no >3 Hz full-frame luminance spikes).
5. Caption readability timer (`QA-05`: <= 18 chars/s, >= 2.0 s minimum hold) and phone-size downscale visual inspection (`REV-04`, 390 px width).
6. Light copy `pitch/demo/ground-truth-demo-light.mp4` verified `< 100 MB` (`DLV-03`) with `faststart` moov atom.
