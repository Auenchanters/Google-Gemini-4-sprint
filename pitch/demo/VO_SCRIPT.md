# Ground Truth — Voiceover Script & ElevenLabs Recording Brief

**Total Film Length:** `2:16` (`134.0 s` picture + `2.0 s` audio tail hold · `30 fps`, `120 BPM`)  
**Target Pace:** Calm, slow noir cadence (`1.85–2.32 words/s`, with a deliberate hold on the title lock)  
**Deliverable Workflow:** Save the 15 exported clips as `pitch/demo/vo/vo_01.mp3` through `pitch/demo/vo/vo_15.mp3` (`.wav` also supported), then run `powershell -File pitch/demo/add_voice.ps1` once to produce `pitch/demo/ground-truth-demo-final.mp4` normalized to `-14 LUFS / -1 dBTP`.

---

## Voice Brief (ElevenLabs)

- **Voice character:** Low, weathered noir detective baritone — calm, unhurried, unsentimental, close-miked in a dark concrete room. Never theatrical, never salesy, never shouting.
- **Suggested ElevenLabs voice types:** Deep gravelly male baritone (e.g., *Bill*, *Brian*, *Adam* pitched slightly slower, or a custom weathered detective voice clone) at **0.92–0.96× speed**.
- **Recommended settings:**
  - **Model:** Eleven Multilingual v2 or Eleven v3
  - **Stability:** `42–50%` (natural breath and weight without robotic flatness or erratic spikes)
  - **Similarity Boost:** `70–80%`
  - **Style Exaggeration:** `0–12%` (keep Style low — restraint sells noir)
  - **Speaker Boost:** On
- **Export format:** `44.1 kHz` or `48 kHz` mono/stereo MP3 (`192 kbps+`) or WAV. Trim leading silence to `< 80 ms` so each clip lands squarely on its cue frame.
- **Core facts landed in narration:**
  1. Every suspect is a live Gemini agent (`vo_03`).
  2. Each suspect knows only their own slice of a hidden timeline (`vo_02`, `vo_05`).
  3. Confessions must be earned with proven lies — never prompt-hacked (`vo_08`, `vo_12`).

---

## Cue Sheet (`vo_01` – `vo_15`)

| ID | Start Time | End Time | Window | Words | Rate | Exact Script Line | Delivery Note |
|---|---|---|---|---:|---:|---|---|
| `vo_01` | `0:00.50` | `0:05.67` | `5.17 s` | 12 | 2.32 w/s | Midnight. Rain on concrete. Beneath the street, a train shakes the glass. | Low, gravelly whisper over rising subway rumble; leave 0.4 s after "glass" for the brake squeal. |
| `vo_02` | `0:06.50` | `0:11.50` | `5.00 s` | 11 | 2.20 w/s | A stopped watch. An ultraviolet print. One hidden crime timeline, fractured. | Measured, clipped cadence; let each clue land visually before the next phrase. |
| `vo_03` | `0:12.50` | `0:17.50` | `5.00 s` | 11 | 2.20 w/s | Three suspects in the room. Each is a live Gemini agent. | Slightly firmer on "live Gemini agent"; quiet authority under the swinging lamp. |
| `vo_04` | `0:19.50` | `0:23.00` | `3.50 s` | 4 | 1.14 w/s | This is Ground Truth. | Dry, final, close-miked; dead still over the title lock. |
| `vo_05` | `0:25.00` | `0:31.50` | `6.50 s` | 15 | 2.31 w/s | Built live on Cloud Run. Each knows only their own slice of the hidden timeline. | Clear noir baritone; calm pace as the real case dossier slabs lift off the desk. |
| `vo_06` | `0:33.00` | `0:39.50` | `6.50 s` | 14 | 2.15 w/s | No dialogue trees. Press them with Good Cop, Bad Cop, Bluff, or Silence. | Rhythmic emphasis on the four tactics; let the live reply stream cleanly after. |
| `vo_07` | `0:41.00` | `0:47.50` | `6.50 s` | 13 | 2.00 w/s | Every claim lifts onto the board. Even the innocents hide secrets and lie. | Dry irony on "Even the innocents hide secrets and lie". |
| `vo_08` | `0:49.00` | `0:55.50` | `6.50 s` | 13 | 2.00 w/s | You cannot prompt-hack a confession. Pin a spoken claim against forensic proof. | Firm, deliberate; lands right before the neon-red thread pulls taut. |
| `vo_09` | `1:00.50` | `1:06.50` | `6.00 s` | 13 | 2.17 w/s | The Contradiction Checker scans the hidden timeline and locks onto the lie. | Tight, crisp delivery synchronized with the x-ray sweep; finish before the LIE stamp lands. |
| `vo_10` | `1:09.00` | `1:15.50` | `6.50 s` | 13 | 2.00 w/s | In the background, an Adaptive Director watches — dropping new dispatches and whispers. | Understated urgency riding out of the second subway pass. |
| `vo_11` | `1:17.50` | `1:24.00` | `6.50 s` | 13 | 2.00 w/s | A second proven lie breaks the stress cap. Cornered, their alibi collapses. | Rising tension without shouting; crisp pause on "breaks the stress cap". |
| `vo_12` | `1:29.50` | `1:37.50` | `8.00 s` | 16 | 2.00 w/s | Confessions are earned with proven lies. When they break, the full hidden timeline comes to light. | Quiet authority; slow, resolved exhale over the confession and revealed timeline. |
| `vo_13` | `1:45.00` | `1:52.50` | `7.50 s` | 14 | 1.87 w/s | Plain HTML and JavaScript call FastAPI on Cloud Run, coordinating four isolated agent roles. | Crisp technical clarity without losing the noir timbre. |
| `vo_14` | `1:53.50` | `2:01.50` | `8.00 s` | 18 | 2.25 w/s | Case Architect, three suspects, Checker, and Director — powered by Gemini 4 Neon on Vertex AI and Firestore. | Clean articulation of product names; smooth deceleration into the end card. |
| `vo_15` | `2:04.50` | `2:11.00` | `6.50 s` | 12 | 1.85 w/s | Ground Truth. Play live now on Cloud Run. Built for Gemini 4 Sprints. | Unrushed, confident closing sign-off; leaves 5 seconds of calm room tone and final chord. |
