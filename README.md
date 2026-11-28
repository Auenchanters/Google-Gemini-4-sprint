<div align="center">

# 🕵️ Ground Truth

**A noir interrogation game where every suspect is a Gemini agent, and every one of them lies.**

[![Gemini 4 Sprints · Gaming](https://img.shields.io/badge/Gemini_4_Sprints-Gaming-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![gemini-4-neon](https://img.shields.io/badge/model-gemini--4--neon_·_Vertex_AI-4285F4?logo=googlecloud&logoColor=white)](ground-truth/src/ground_truth/gemini.py)
[![Live on Cloud Run](https://img.shields.io/badge/Cloud_Run-live-34A853?logo=googlecloud&logoColor=white)](https://ground-truth-fkxb2bf5qa-el.a.run.app)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](ground-truth/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)](ground-truth/src/ground_truth/main.py)
[![tests](https://img.shields.io/badge/tests-36_passing_·_96.5%25_coverage-3FB950)](ground-truth/tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](ground-truth/LICENSE)

**[▶ Play it live](https://ground-truth-fkxb2bf5qa-el.a.run.app)** · **[🎬 Watch the 2:16 demo](https://youtu.be/D5oGu568gPk)** · **[📝 Kaggle writeup](https://www.kaggle.com/competitions/gemini-4-sprints-bangalore-edition/writeups/ground-truth-a-noir-interrogation-game-where-ever)** · **[How it works](#how-it-works)**

Each game, Gemini writes a new murder: a hidden minute-by-minute timeline, three suspects and the evidence left behind. Each suspect is a separate agent that knows only the moments they took part in or saw, plus a private secret, so innocent people lie too. You question them, pin contradicting statements on an evidence board, and earn a confession.

> **Confessions can't be prompt-hacked.** A suspect only breaks after two of their lies are proven against the hidden timeline by a separate Checker agent. Until then, no question can push them past the stress cap.

![Ground Truth interrogation room hero frame](docs/media/hero_studio_still.png)

</div>

---

## Table of contents

- [See it play](#see-it-play)
- [How a case plays](#how-a-case-plays)
- [Why it fits the Gaming theme](#why-it-fits-the-gaming-theme)
- [How it works](#how-it-works)
- [Screenshots](#screenshots)
- [Cinematics and art](#cinematics-and-art)
- [Quickstart](#quickstart)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Credits and license](#credits-and-license)

---

## See it play

Recorded on the live Cloud Run app. Every line is a real `gemini-4-neon` call; model waits are cut.

| Live interrogation & motion | Pin a lie on the board | Checker contradiction proof |
|:---:|:---:|:---:|
| ![Live interrogation with breathing portrait and typewriter reply](docs/media/live_game_motion.gif) | ![Red string draws and LIE stamp slams on the board](docs/media/live_board_pin.gif) | ![Registered X-Ray and Technical Line Checker proof](docs/media/checker_xray_proof.gif) |
| Breathing portrait crossfade, swaying lamp, typewriter suspect reply, and easing pulse meter — all GPU-composited (`prefers-reduced-motion` compliant). | Pair a spoken statement with contradicting evidence. Red string draws across the board and the `LIE` stamp locks in. | The Contradiction Checker verifies the pinned claim against the hidden timeline: **PROVEN LIE**. |

| Studio cold open | 3D system architecture | Earned confession |
|:---:|:---:|:---:|
| ![Noir rain street and interrogation room cold open](docs/media/studio_noir_intro.gif) | ![3D glass architecture stack on the interrogation desk](docs/media/architecture_desk.gif) | ![The confession and the revealed timeline](docs/media/confession.gif) |
| Five 1080p Blender 5.2 in-game cutscenes (`intro`, `twist`, `confession`, `wrong_suspect`, `room_loop`) with Skip/Esc and reduced-motion poster fallback. | Plain HTML/JS client → FastAPI on Cloud Run → four isolated `gemini-4-neon` agent roles on Vertex AI + Firestore. | After two proven lies the suspect breaks. The real hidden timeline and every secret come to light. |

Full narrated demo (`2:16`, 1080p): **[watch on YouTube](https://youtu.be/D5oGu568gPk)**, or the files [`pitch/demo/ground-truth-demo-final.mp4`](pitch/demo/ground-truth-demo-final.mp4) and the `< 25 MB` light copy [`pitch/demo/ground-truth-demo-light.mp4`](pitch/demo/ground-truth-demo-light.mp4) (voiceover script & mixer in [`pitch/demo/VO_SCRIPT.md`](pitch/demo/VO_SCRIPT.md) and [`pitch/demo/add_voice.ps1`](pitch/demo/add_voice.ps1)).

## How a case plays

1. **A new crime.** The Case Architect writes the night: 6 to 9 timeline events, three suspects with distinct voices and secrets, and 4 to 5 pieces of physical evidence. The full case never reaches the browser.
2. **Interrogate.** Pick a suspect and a tactic: good cop, bad cop, bluff or silence. Each suspect has stress, trust and fear meters that move with every answer.
3. **Catch the lies.** Pin a statement against a piece of evidence or another statement. The Contradiction Checker compares the pin with the hidden timeline and either proves the lie or throws it out.
4. **Pressure builds, within limits.** Questions alone can raise a suspect's stress to 60. One proven lie raises the ceiling to 95; two let it reach the breaking point of 100.
5. **The case fights back.** Every third question, the Director agent reviews your progress in the background and adds a precinct dispatch, a new lead or a whisper from the holding cell.
6. **Accuse.** Accuse a suspect who has broken, with two proven lies, and they confess. Accuse the wrong one and the killer walks.

## Why it fits the Gaming theme

| Theme goal | What Ground Truth does | Where |
|---|---|---|
| Generative NPC dialogue | Three suspect agents answer free-form questions in character, shaped by their slice of the timeline, their secret and their meters | [`agents.py`](ground-truth/src/ground_truth/agents.py) |
| Procedural world-building | A new case every game: setting, victim, suspects, timeline and evidence, in a fictional rain-soaked city | [`agents.generate_case`](ground-truth/src/ground_truth/agents.py) |
| Adaptive gameplay | The Director watches progress and changes the case mid-game | [`engine.py`](ground-truth/src/ground_truth/engine.py) |
| Real Gemini calls | Every case, reply, ruling and Director move is a live `gemini-4-neon` call that returns schema-validated JSON | [`gemini.py`](ground-truth/src/ground_truth/gemini.py) |
| Deployed on Cloud Run | One container, built by Cloud Build, with game state in Firestore | [`scripts/deploy.ps1`](ground-truth/scripts/deploy.ps1) |

## How it works

![Architecture: one model, four agents, deterministic locks](docs/media/architecture.webp)

**One model, four agents.** Every agent runs on `gemini-4-neon` at medium thinking, through Vertex AI with no API key: Cloud Run authenticates as its service account.

| Agent | Sees | Does |
|---|---|---|
| **Case Architect** | Nothing; it creates the case | Writes the hidden timeline, suspects, secrets and evidence |
| **Suspect × 3** | Only the events that suspect took part in or witnessed, plus their secret | Answers in character and decides what to hide |
| **Contradiction Checker** | The full timeline | Rules whether a pinned pair really contradicts it |
| **Director** | Your progress so far | Runs in the background and adds twists without making you wait |

**What keeps it honest:**

- **The answers live on the server.** The browser only gets a public view; the culprit and timeline are revealed only at the end.
- **Suspects are isolated.** Each suspect prompt contains only that suspect's events, so a suspect cannot leak what they never saw.
- **Structured output only.** Every Gemini response is validated against a Pydantic schema before the game uses it. No free-text parsing.
- **Confessions follow rules in code.** The stress caps and the two-proven-lies rule are in code, not in a prompt.
- **Player input is checked.** Prompt-injection attempts are detected, requests are size-limited and rate-limited, and real-world place names are filtered out to keep the city universal.
- **It holds up on Cloud Run.** Game state is in Firestore with optimistic concurrency, CPU stays allocated so the background Director finishes, and a Gemini call has one fixed time budget that fits inside Cloud Run's request limit.

Measured on the live app (28 Nov 2026): a new case in **47 s**, a suspect's reply in **14 s**.

## Screenshots

| | |
|:---:|:---:|
| ![Case briefing](docs/media/briefing.webp) **Case briefing:** the victim, the three suspects and the evidence recovered at the scene. | ![Interrogation](docs/media/interrogation.webp) **Interrogation:** tactics, live meters, and a portrait that changes as stress rises. |
| ![Evidence board](docs/media/evidence-board.webp) **Evidence board:** a proven contradiction, tied with red string. | ![Wrong suspect ending](docs/media/ending.webp) **Wrong suspect:** the killer walks, and the real timeline is shown. |

<table>
<tr>
<td width="30%" align="center"><img src="docs/media/phone.webp" alt="Interrogation on a phone" width="260"><br><b>Works on a phone</b>, with no horizontal scrolling at 390 px.</td>
<td width="70%">

**Design rules**

- **Grayscale everywhere.** Colour appears only on clues: neon red for blood and proven lies, neon blue for prints and UV traces. The UI follows the same rule.
- **A universal setting.** A rain-soaked, timeless city, not tied to any country.
- **Accessible.** Keyboard play with visible focus, screen-reader announcements for replies, text contrast above 4.5:1, and reduced motion respected.

</td>
</tr>
</table>

**Before and after the art-direction pass:**

| Before | After |
|:---:|:---:|
| ![Interrogation before](docs/media/before-interrogation.webp) | ![Interrogation after](docs/media/after-interrogation.webp) |

All eight screens, side by side: [`pitch/before-after/`](pitch/before-after/).

## Cinematics and art

The story moments play as five 1080p H.264 films rendered in Blender 5.2 from code (`intro`, `twist`, `confession`, `wrong_suspect`, and a seamless muted `room_loop` backdrop) with Skip, `Esc`, poster frames, and a static-still `prefers-reduced-motion` fallback.

- **Soundscape:** Quiet precinct room tone with a randomized passing-subway motif beneath the room (rumble, Doppler pitch glide, rail-joint clacks, brake squeal, synced lamp sway) and crisp UI foley via Web Audio — toggled via `Sound` (off by default, documented in [`web/assets/audio/SOURCES.md`](ground-truth/src/ground_truth/web/assets/audio/SOURCES.md)).
- **2D art:** 53 noir illustrations made with a FLUX.2-dev pipeline from style references, then hand-picked: [`art/`](art/).
- **Demo & direction docs:** Direction brief, voiceover cue sheet, and technical QA report live in [`pitch/demo/`](pitch/demo/).

## Quickstart

### Play

Open **https://ground-truth-fkxb2bf5qa-el.a.run.app** and press *Open new case*. Making a case takes about a minute.

### Run locally

```powershell
cd ground-truth
uv sync
gcloud auth application-default login     # once; Gemini runs on Vertex AI, no API key
$env:GOOGLE_GENAI_USE_VERTEXAI = "true"
$env:GOOGLE_CLOUD_PROJECT = "<your-project>"
$env:GOOGLE_CLOUD_LOCATION = "global"     # gemini-4-neon is served from "global"
uv run uvicorn ground_truth.main:app --reload --port 8080
```

Open http://localhost:8080. Game state stays in memory locally; on Cloud Run it is in Firestore.

### Deploy to Cloud Run

```powershell
cd ground-truth
./scripts/setup_gcp.ps1   # once: APIs, Firestore, roles
./scripts/deploy.ps1      # Cloud Build -> Cloud Run, then checks /readyz
```

## Testing

```powershell
cd ground-truth
uv run ruff format --check; uv run ruff check; uv run mypy; uv run pytest
```

There are 36 tests at 96.5% line coverage, and a test run fails below 80%. Gemini is replaced by a fake in tests, so they need no key and no network. They cover:

- the game engine, the HTTP API and the security headers;
- suspect isolation and the confession rules;
- the guardrails and both storage backends;
- the retry and time-budget logic.

CI runs all four checks on every push ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Project structure

```
ground-truth/                 the game (what is deployed)
  src/ground_truth/
    main.py                   FastAPI app: API routes, security headers, static client
    engine.py                 game rules: tactics, meters, pins, Director scheduling, accusation
    agents.py                 the four agents' prompts and calls
    gemini.py                 one structured-output call with a time budget and retries
    guardrails.py             prompt-injection checks, universal-city filter, rate limiter
    store.py                  Firestore (optimistic concurrency) and in-memory game state
    views.py                  the browser-safe view of a case
    models.py                 Pydantic schemas; Gemini reads their field descriptions
    web/                      plain HTML/CSS/JS client, 53 WebP images, self-hosted fonts
  tests/                      pytest suite (Gemini faked)
  scripts/                    setup_gcp.ps1, deploy.ps1
prototype/film/               Blender film pipeline for the cutscenes
art/                          2D art pipeline and the approved source images
pitch/                        application, deck, demo video, before/after captures
docs/media/                   images and GIFs used in this README
```

`prototype/` also holds the scripted click-through mock-up from before the sprint; it makes no Gemini calls and is not the submitted game. `benchmarks/` holds extra evaluation scripts.

## Credits and license

- **Code:** [MIT](ground-truth/LICENSE) © Utkarsh Singh Yadav.
- **Film assets and music:** see [`prototype/film/CREDITS.md`](prototype/film/CREDITS.md). Everything is CC0 except the Salamander Grand Piano (CC BY 3.0, Alexander Holm) and the detective's trilby (CC BY 4.0, Elvaerwyn).
- **Fonts:** Archivo, Inter and Geist Mono, under the SIL Open Font License ([`web/assets/fonts/`](ground-truth/src/ground_truth/web/assets/fonts/)).

Built for the **Gemini 4 Sprints** (Google DeepMind × Google Cloud), Bengaluru, November 2026.
