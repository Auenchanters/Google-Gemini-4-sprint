# Ground Truth — Art Direction & Gate 3 Decision (`D04 + D12`)

**Status:** Self-gated and locked on 28 November 2026 (autonomous overnight direction).  
**Probe Contact Sheet:** ![3-Route Direction Probes](direction_probes.png)

> `Building in D04+D12; D01 defaults overridden: dark motivated set with contour rims (LGT-14), subtle constant optical vignette 0.16 (D04 lens), beat-grid multi-shot narrative cut with Checker matter switch (EDT-01, EDG-01).`

---

## 1. The Film's Physical Law (BRF-07 · Vol. 01, p. 37)

> **Every lie is a physical fault under one swaying steel lamp: the live game's evidence lifts off the interrogation desk as smoked-glass forensic plates, and when two contradict, the Contradiction Checker cuts through the room in x-ray and technical line matter to lock onto the truth.**

At the end of the film (`VL-10` · Vol. 01, p. 73), once the second proven lie breaks the suspect and earns the confession, every lifted smoked-glass slab settles flush back into the flat live Ground Truth interface, resolving cleanly onto the calm, centred closing card (`EDT-10`, `QA-08`).

---

## 2. Three Far-Apart Candidate Routes (DIR-01 to DIR-04 · Vol. 01, pp. 40–43)

Rendered with the Studio engine (`studies/directions/build.py --direction D04,D11,D24 --preview`, 960×540 on RTX 3050):

| Route | Atlas ID & Name | Axes `R E S D T P F` | Probe Render Time | APL | Verdict |
|---|---|---|---|---|---|
| **A** | **`D04 + D12` Dark Film Drama + Forensic X-Ray Layer** | `1 2 3 2 3 2 1` (+ `D12` layer `2 2 1 3 5 1 1`) | 26.7 s (Cycles 192 spp) | 54 | **CHOSEN (Rank 1)** |
| **B** | **`D11` Glitch / Machine Vision Archive** | `3 5 5 4 5 2 2` | 6.1 s (Cycles 96 spp) | 111 | **Rank 2 — 1 element transplanted** |
| **C** | **`D24` Illustrated / Print Halftone Noir** | `5 3 4 3 1 3 3` | 12.5 s (Cycles 64 spp) | 208 | **Killed first (Anti-reference)** |

### Distance Check (`DIR-02` · Vol. 01, p. 41)
- **A vs B:** differs by ≥ 2 steps on **5 axes** (`R +2, E +3, S +2, D +2, T +2`).
- **A vs C:** differs by ≥ 2 steps on **3 axes** (`R +4, T -2, F +2`).
- **B vs C:** differs by ≥ 2 steps on **3 axes** (`R +2, E -2, T -4`).
- **Total span:** 6 of 7 axes spanned (minimum required: 4).

---

## 3. Why `D04 + D12` Wins (tied to Studio Rule IDs)

1. **Product reads first (`AD-01` · Vol. 01, p. 6; `UI-05` · Vol. 02, p. 108):**  
   Live Gemini 4 Neon dialogue and evidence cards need calm camera holds (`CAM-09`) and clean contrast so every line reads at phone size muted (`REV-04`). Full-film `D11` (`E=5`, constant scanlines/tears) degrades text readability; `D04` (`E=2`) frames the live interface cleanly on bevelled smoked glass inside a rain-slick steel interrogation room.
2. **Dark is built with contour, never crushed underexposure (`LGT-14` · Vol. 02, p. 21; `LGT-12` · Vol. 02, p. 19):**  
   One swaying industrial overhead lamp is the motivated key light, paired with grazing rim strips along glass plate bevels (`UI-02` · Vol. 02, p. 105) and rain-slick concrete floor reflections.
3. **Earned edgy register via strict switching rule (`STY-10`/`STY-11` · Vol. 03, pp. 82–83; `EDG-01`/`EDG-08` · Vol. 07, pp. 101, 109):**  
   Ground Truth earns machine-forensic matter ONLY when the Contradiction Checker verifies a lie against the hidden timeline. Per `DIR-05` (Vol. 01, p. 44), we transplant **one** element from Route B (`D11`): a registered scan seam with 3D geometry-projected discrepancy callouts (`EDG-11` · Vol. 07, p. 112), engaged strictly during Checker proofs and snapped cleanly back to `D04` photo matter when the `LIE` stamp slams down.
4. **Strict colour discipline (`VL-04` · Vol. 01, p. 49; `COL-02` · Vol. 02, p. 76):**  
   Pure monochrome grayscale across architecture, cast, and UI; neon red (`#ff2a3d`) and neon blue (`#35c2ff`) appear exclusively on physical clues, proven lies, and Breaking alerts (≤ 2% area share outside clue events).
5. **Signature Sound Motif (`SND-04`/`SND-05` · Vol. 02, pp. 173, 179):**  
   Replaces procedural static rain with an underground/elevated **subway pass-by** (building low rumble, Doppler pitch glide, rhythmic rail-joint clacks, brief steel brake squeal, fading back into quiet precinct room tone). Every pass physically rocks the hanging overhead lamp and unsettles the suspect. No real city is ever named on screen.

---

## 4. One Story Across Cutscenes & Demo

| Act | Shared World Beats | In-Game Cutscene | Demo Film Beat |
|---|---|---|---|
| **I. The Crime Night** | Wet nameless city facade -> subway rumble shakes puddle reflection -> crime scene apartment (stopped watch, blue UV glass, red smear) -> steel interrogation room & 3 suspect silhouettes | `intro.mp4` (15 s) | Cold Open (`0:00–0:24`) |
| **II. The Investigation** | Live Cloud Run game on smoked-glass desk monitor -> real Gemini 4 Neon suspect interrogations -> Evidence Board red-string pin -> **Checker X-Ray & Line Matter Switch** | — (live game!) | Live UI-as-Object + Checker Proof (`0:24–1:08`) |
| **III. The Twist** | Subway surge rocks hanging lamp -> Adaptive Director drops new neon-blue dispatch clue | `twist.mp4` (5 s) | Director Twist (`1:08–1:16`) |
| **IV. The Breaking Point** | Second proven lie breaks stress cap (`60 -> 95 -> 100`) -> Confession earned, hidden timeline revealed -> or lone detective walks away in rain on wrong accusation | `confession.mp4` (11 s) & `wrong_suspect.mp4` (9 s) | Breaking + Confession (`1:16–1:50`) |
| **V. Architecture & Resolve** | 3D physical glass/steel system diagram on the same interrogation desk -> slabs settle flush -> centred end card | — | How It Works + End Card (`1:50–2:16`) |
