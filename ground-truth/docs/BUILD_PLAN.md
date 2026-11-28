# Build plan: Ground Truth

Gemini 4 Sprints (Google DeepMind + Google Cloud), **Gaming** theme.
Build day: **Friday 27 November 2026**, Google Bangalore, 9:00 to 17:30 IST, then from home.
Final submission: **28 November, 23:59 IST**: public Cloud Run URL, source repo, architecture overview.
Hard rules from the organisers: live working software (no mock-ups), real Gemini API calls, deployed on Cloud Run.

## The game in one paragraph

A noir interrogation game in a rain-soaked, timeless city (deliberately **not** tied to any country). A Case Architect agent writes a hidden minute-by-minute crime timeline. Three suspect agents each know only their own part of it, plus a private secret, so innocent people lie too. The player questions them with tactics (good cop, bad cop, bluff, silence) and pins contradicting statements on an evidence board. A Contradiction Checker verifies each pin against the hidden timeline. A Director agent watches progress and adapts the case. A suspect confesses only when verified contradictions push their stress past breaking point, so confessions can't be prompt-hacked.

## Status on 28 November

| Area | State |
|---|---|
| App & API | Done: FastAPI, `/readyz` + `/healthz`, security headers (strict CSP), SAIF prompt-injection & ground-truth leak scrubbing, strict lint/types, **36 tests (96.52% line coverage)**, non-root Dockerfile |
| Domain models | Done: `Case`, `Suspect`, `TimelineEvent`, `Meters`, `Tactic`, `DirectorAction`, `ContradictionVerdict`, `ConfessionSpeech` in `src/ground_truth/models.py` (double as Gemini response schemas) |
| Gemini helper | Done: `generate_structured()` in `src/ground_truth/gemini.py` (one model `gemini-4-neon`, medium thinking, Vertex AI `global`, structured JSON only, timeout + exponential backoff) |
| Art, Audio & Motion | Done: 53 WebP assets (`manifest.json`), 5 Blender 5.2 1080p cutscenes (`intro`, `twist`, `confession`, `wrong_suspect`, `room_loop` <= 6 MB each + posters + Skip/Esc), quiet precinct room tone + passing-subway Web Audio soundscape (`Sound` toggle off by default, `SOURCES.md`), GPU-only living motion (`prefers-reduced-motion`, 0 layout shift), reactive portrait crossfade & flinch, rain-on-glass condensation canvas, self-hosted OFL fonts |
| Game logic | Done: Case Architect, 3 strictly isolated Suspect agents, Contradiction Checker (Cap 60 → 2 proven lies unlock Breaking), lock-free async Adaptive Director, earned Confession & revealed timeline |
| Cloud Run | **Deployed and verified live** at https://ground-truth-fkxb2bf5qa-el.a.run.app (`geminisprints26blr-3895`, `asia-south1`, rev `ground-truth-00005-hrz`, `GT_STORE=firestore`, `FirestoreCaseStore`, `--no-cpu-throttling`) |
| Gemini | **Verified live end to end** on `geminisprints26blr-3895` (`Vertex AI`, `global`, `gemini-4-neon`, medium thinking) across Case Architect, Suspects ×3, Contradiction Checker, Adaptive Director, and earned Confession |
| Demo & Pitch | Done: Round 2 `2:16` 1080p demo (`pitch/demo/ground-truth-demo.mp4` + `< 25 MB` `ground-truth-demo-light.mp4`), `DIRECTION.md`, `VO_SCRIPT.md`, tested `add_voice.ps1`, `QA_REPORT.md`, `OVERNIGHT_REPORT.md`, and `< 1.5 MB` README GIFs (`docs/media/`) |

## Before the day (user)

- [ ] RSVP form, due 26 November, 12:00 (link in the confirmation email).
- [x] Google Cloud project `gemini-4-sprints-registration` (owner usy.joseph@gmail.com, billing on, APIs enabled). Active gcloud profile: `gemini4-sprint` (region `asia-south1`).
- [x] Vertex AI enabled; Cloud Run service account has `roles/aiplatform.user` and `roles/cloudbuild.builds.builder`.
- [ ] Make the billing account eligible for `gemini-4-neon` (Billing > upgrade from free trial or credits-only to a full paid account; ask the event mentors if event credits are involved), then re-test.
- [ ] Locally: `gcloud auth application-default login` once.
- [ ] Deploy the skeleton once with `./scripts/deploy.ps1`, so deploy problems surface before the clock starts.

## First thing on the day

- [x] Create a **public** GitHub repo `Google-Gemini-4-sprint` (`https://github.com/Auenchanters/Google-Gemini-4-sprint`) under the Auenchanters account; push `main` after review. Judges need to open it, and CI runs on push.

## Model

**One model for every agent: `gemini-4-neon` with medium thinking** (`GT_MODEL`, `THINKING_LEVEL` in `gemini.py`). Called through Vertex AI, location `global`, no API key.

Checked 27 Nov through Vertex AI in this project: `gemini-4-neon` and `gemini-4-carbon` return 403 "Access requires an eligible paid billing account in a supported region"; `gemini-4-argon`, `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.5-flash(-lite)` work. Our code path (`make_client` + `generate_structured`, medium thinking) was verified end to end with `gemini-4-argon`. Neon is only available at `global` (every regional location returns 404).

## Day plan

| Time (IST) | Goal | Done when | Assets to use |
|---|---|---|---|
| 11:00 to 12:15 | Case Architect: `POST /api/cases` returns a **public view** of a generated `Case` | A new case appears in the browser | Title screen 28, detective 01 |
| 12:15 to 13:00 | One suspect replies in character, meters update; **deploy v0** | Live URL answers a question | Room 15, suspect portraits 51 to 53 |
| 14:00 to 15:00 | All three suspects; tactics picker | Switching suspect and tactic changes replies | Suspects 03, 05, 07; tactic icons 44 to 47 |
| 15:00 to 16:00 | Evidence board and Contradiction Checker | A valid pin raises stress; an invalid one costs credibility | Board 43, evidence 29 to 42, stress motif 48 |
| 16:00 to 17:00 | Director in the background; confession threshold | A full case can be won | Confession 50, chalk outline 09 |
| 17:00 to 17:30 | Deploy, smoke test the live URL | Judges can play end to end | |

## Evening, until the deadline

1. Case state in **Firestore**: Cloud Run can run several instances, so in-memory state breaks.
2. Stretch, in order: suspects confer in the holding cell between rounds; generated evidence photos; Live API voices.
3. README: live link, update the alignment table, record a 2-minute demo.
4. Deploy with `-MinInstances 1` for the judging window.

## Assets

- Files: `src/ground_truth/web/assets/{characters,places,evidence,ui}/NN_name.webp`, served at `/assets/...`.
- Index: `src/ground_truth/web/assets/manifest.json`, one entry per asset: `id`, `name`, `category`, `file`, `width`, `height`, `accent` (`"red"`, `"blue"` or `null`).
- **Colour rule:** everything is grayscale. Only clues carry colour, as a neon red (blood, lipstick, the string) or neon blue (fingerprints, UV light, evidence marker). Keep UI colour to the same rule.
- Suspect states: 51 calm, 52 nervous, 53 broken (the same man). Swap the portrait as stress rises.
- Tactic icons 44 (good cop), 45 (bad cop), 46 (bluff), 47 (silence) sit on a city background. Crop them to a circle in CSS (`border-radius: 50%` plus `object-fit: cover`).
- Source PNGs, prompts and the generator live outside this repo in `../art/` (see `../art/README.md`). To change an asset: edit `../art/build_prompts.py`, regenerate with `../art/gen.py ws`, copy the pick into `../art/final/`, then run `python -I ../art/export_game_assets.py`.

## Design notes

- `Case` is the ground truth and never leaves the server. Send the browser a public view only.
- Each suspect prompt gets only the timeline events that suspect took part in or witnessed.
- The Checker answers with a schema (`valid`, `explanation`), never free text.
- Plain Gen AI SDK calls first. The Agent Development Kit (named in the application) is optional: decide in the first hour.
- External game libraries (Jolt, Terrain3D, Effekseer, and others) were reviewed and are **not** used: see `docs/RESOURCES.md`.
