# Ground Truth

A noir interrogation game set in a rain-soaked, timeless fictional city. The suspects are Gemini agents, and they can lie, because they know what really happened.

## Live Demo

- **Play Live on Google Cloud Run:** https://ground-truth-fkxb2bf5qa-el.a.run.app (`asia-south1`, `gemini-4-neon` medium thinking on Vertex AI, `FirestoreCaseStore`)
- **Source Repository:** https://github.com/Auenchanters/Google-Gemini-4-sprint
- **Demo Video:** [Watch the 2:16 demo on YouTube](https://youtu.be/D5oGu568gPk) (narrated 1080p file: [`ground-truth-demo-final.mp4`](../pitch/demo/ground-truth-demo-final.mp4))

## Deployment (Google Cloud Run)

- **Target GCP Project:** `geminisprints26blr-3895` (`Gemini 4 Sprints BLR-3895`, region `asia-south1`)
- **Cloud Run Service:** `ground-truth` — live at https://ground-truth-fkxb2bf5qa-el.a.run.app (Vertex AI `gemini-4-neon` at `location=global`, `GT_STORE=firestore`, `GT_TRUST_PROXY_HEADERS=true`, `--no-cpu-throttling`)
- **One-Command Setup & Deploy:** run `./scripts/setup_gcp.ps1` once after authenticating with the sprint account, then `./scripts/deploy.ps1` (auto-verifies `/readyz` with `FirestoreCaseStore` and `/` index).

## Problem Statement Alignment

Gemini 4 Sprints, **Gaming** theme: generative NPC dialogue, procedural world-building, adaptive gameplay.

| # | Requirement | How Ground Truth meets it | Status |
|---|---|---|---|
| R1 | Generative NPC dialogue | Three strictly isolated suspect agents answer free-form questions in character, driven only by their witnessed slice of the hidden timeline, private secret, holding-cell whispers, tactic, and stress/trust/fear meters | Implemented (`agents.py`, `engine.py`, `web/app.js`) |
| R2 | Procedural world-building | The Case Architect generates a new universal noir crime night each game: fictional rain-soaked city, victim, 3 archetype-matched suspects with distinct voices and secrets, chronological minute-by-minute timeline, and forensic evidence | Implemented (`agents.py`, `models.py`, `views.py`) |
| R3 | Adaptive gameplay | The asynchronous background Director agent runs outside the case lock (`--no-cpu-throttling`), observing the active room, holding-cell suspects, and transcript to inject pinnable forensic clues, witness tips, alibi cracks, and holding-cell rumors without blocking player turns | Implemented (`agents.py`, `engine.py`) |
| R4 | Real Gemini API calls | Every case, suspect reply, contradiction check, Director action, and earned confession uses `generate_structured()` on `gemini-4-neon` (medium thinking) with strict Pydantic schemas, timeout, and exponential backoff retry | Implemented (`gemini.py`, `agents.py`) |
| R5 | Deployed on Cloud Run | Non-root Python 3.13 container, `google-cloud-firestore` optimistic-concurrency persistence (`GT_STORE=firestore`), `--no-cpu-throttling`, structured Cloud Logging, `/readyz`, SAIF input/output guardrails, live at https://ground-truth-fkxb2bf5qa-el.a.run.app | Deployed (`Dockerfile`, `scripts/setup_gcp.ps1`, `scripts/deploy.ps1`) |

## Features

- **Hidden timeline.** One source of truth per case. Suspects only receive events they participated in or witnessed.
- **Secrets.** Every suspect hides an unrelated secret, so innocent suspects lie too.
- **Interrogation tactics.** Good cop, bad cop, bluff, silence — each with deterministic meter dynamics and acting cues.
- **Evidence board.** Pin two cards as a contradiction. The Contradiction Checker verifies the claim against the hidden timeline and stamps proven lies in neon red.
- **Earned confessions.** Questioning alone caps stress at 60 until lies are proven; two verified contradictions unlock the breaking point and an earned confession.

## Architecture

```mermaid
flowchart LR
    Browser -->|questions, pins, accuse| API[FastAPI on Cloud Run]
    API --> Guard[SAIF Guardrails<br/>rate limit, injection, leak scrub]
    Guard --> Engine[Deterministic GameEngine<br/>OCC versioned locks]
    Engine --> Architect[Case Architect]
    Engine --> Suspects[Suspect agents x3<br/>strictly isolated]
    Engine --> Checker[Contradiction Checker]
    Engine --> Director[Adaptive Director<br/>async background]
    Engine --> Store[(Firestore OCC /<br/>Bounded Memory Store)]
```

## Google Cloud Integration

| Service | Purpose | Where |
|---|---|---|
| Gemini API (Google Gen AI SDK, `gemini-4-neon`) | Case generation, suspect dialogue, contradiction checks, Director, confession | `src/ground_truth/gemini.py`, `src/ground_truth/agents.py` |
| Cloud Run | Hosts the stateless FastAPI service and web client | `Dockerfile`, `scripts/deploy.ps1` |
| Cloud Firestore | Multi-instance session persistence with optimistic concurrency transactions | `src/ground_truth/store.py`, `scripts/setup_gcp.ps1` |
| Cloud Build | Builds the non-root container from source on deploy | `scripts/deploy.ps1` |
| Vertex AI | Serves Gemini (`gemini-4-neon`, medium thinking) with service-account auth, no API key | `src/ground_truth/gemini.py`, `scripts/deploy.ps1` |
| Cloud Logging | Single-line structured JSON golden-signal logs | `src/ground_truth/observability.py` |

## Tech Stack

Python 3.13, FastAPI, Pydantic, Google Gen AI SDK (`google-genai`), Google Cloud Firestore (`google-cloud-firestore`), plain HTML/CSS/JS client (zero build step, zero `innerHTML`), uv, Ruff, mypy (`--strict`), pytest (`>=95%` line+branch coverage).

## Getting Started

```powershell
uv sync
gcloud auth application-default login   # once
$env:GOOGLE_GENAI_USE_VERTEXAI = "true"; $env:GOOGLE_CLOUD_PROJECT = "geminisprints26blr-3895"; $env:GOOGLE_CLOUD_LOCATION = "global"
uv run uvicorn ground_truth.main:app --reload --port 8080
```

Open http://localhost:8080. Initialize the GCP project once with `./scripts/setup_gcp.ps1` and deploy with `./scripts/deploy.ps1` (Cloud Run, project `geminisprints26blr-3895`).

## Testing

```powershell
uv run ruff format --check; uv run ruff check; uv run mypy; uv run pytest
```

CI runs formatting, strict linting, strict typing, and branch-covered pytest on every push (`.github/workflows/ci.yml`). Gemini calls are tested against deterministic fake clients, so tests need no API key or network.

## Security

- No API key in production: Cloud Run calls Gemini on Vertex AI as its service account (`roles/aiplatform.user`).
- Every Gemini response is validated against a Pydantic schema before use and scrubbed by post-generation ground-truth leak guardrails.
- Fail-closed SAIF defenses: Unicode-normalized prompt injection detection, spoof-resistant proxy-aware rate limiting with bounded LRU buckets, 64KB request body limit, security headers with strict CSP, and non-root container execution.

See [SECURITY.md](SECURITY.md).

## Performance

- One model (`gemini-4-neon`, medium thinking) across every agent with timeout and exponential backoff retry.
- The Adaptive Director runs asynchronously in the background so interrogation turns stay responsive.

## Accessibility

- Semantic landmarks, dedicated polite screen-reader announcer, visible `:focus-visible` outlines, and `prefers-reduced-motion` support.
- Strict grayscale noir palette (text contrast above 4.5:1) with neon red/blue reserved exclusively for forensic clues and proven lies.

## Team

Utkarsh Singh Yadav
