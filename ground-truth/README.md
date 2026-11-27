# Ground Truth

A noir interrogation game set in a rain-soaked, timeless city. The suspects are Gemini agents, and they can lie, because they know what really happened.

## Live Demo

Cloud Run URL: _added after the first deploy on 27 November 2026._

## Problem Statement Alignment

Gemini 4 Sprints, **Gaming** theme: generative NPC dialogue, procedural world-building, adaptive gameplay.

| # | Requirement | How Ground Truth meets it | Status |
|---|---|---|---|
| R1 | Generative NPC dialogue | Three suspect agents answer free-form questions in character, driven by their slice of the case and their stress, trust and fear meters | Planned |
| R2 | Procedural world-building | The Case Architect generates a new crime night each game: setting, victim, suspects, minute-by-minute timeline | Planned |
| R3 | Adaptive gameplay | The Director agent watches progress and adds a witness when you are stuck, or breaks an alibi when you are coasting | Planned |
| R4 | Real Gemini API calls | Every case, reply, check and Director move is a live Gemini call with a validated JSON schema | Scaffolded (`gemini.py`) |
| R5 | Deployed on Cloud Run | One container, built from this repo with Cloud Build | Scaffolded (`Dockerfile`, `scripts/deploy.ps1`) |

## Features

- **Hidden timeline.** One source of truth per case. Suspects only see their own part.
- **Secrets.** Every suspect hides something, so innocent people lie too.
- **Interrogation tactics.** Good cop, bad cop, bluff, silence.
- **Evidence board.** Pin two statements as a contradiction. The Checker verifies the claim against the timeline.
- **Earned confessions.** A suspect breaks only when verified contradictions push stress past a threshold.

## Architecture

```mermaid
flowchart LR
    Browser -->|questions, pins| API[FastAPI on Cloud Run]
    API --> Architect[Case Architect]
    API --> Suspects[Suspect agents x3]
    API --> Checker[Contradiction Checker]
    API --> Director[Director<br/>runs in background]
    Architect --> Store[(Case state)]
    Suspects --> Store
    Checker --> Store
    Director --> Store
```

## Google Cloud Integration

| Service | Purpose | Where |
|---|---|---|
| Gemini API (Google Gen AI SDK, `gemini-4-neon`) | Case generation, suspect dialogue, contradiction checks | `src/ground_truth/gemini.py` |
| Cloud Run | Hosts the API and the game client | `Dockerfile`, `scripts/deploy.ps1` |
| Cloud Build | Builds the container from source on deploy | `scripts/deploy.ps1` |
| Vertex AI | Serves Gemini (`gemini-4-neon`, medium thinking) to Cloud Run with service-account auth, no API key | `src/ground_truth/gemini.py`, `scripts/deploy.ps1` |

## Tech Stack

Python 3.13, FastAPI, Pydantic, Google Gen AI SDK, plain HTML/CSS/JS client, uv, Ruff, mypy (strict), pytest.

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

pytest enforces at least 80% line coverage (`pyproject.toml`). CI runs all four checks on every push (`.github/workflows/ci.yml`). Gemini calls are tested against a fake client, so tests need no key or network.

## Security

- No API key in production: Cloud Run calls Gemini on Vertex AI as its service account, with only the `Vertex AI User` role. Nothing secret is stored in the repo or the service.
- Every Gemini response is validated against a Pydantic schema before use.
- Security headers on every response, including a same-origin Content Security Policy.
- The container runs as a non-root user.

See [SECURITY.md](SECURITY.md).

## Performance

- Every agent uses one model, `gemini-4-neon`, at medium thinking: deep enough for consistent lies, faster than high thinking.
- The Director and Checker run in the background so the player does not wait on them.

## Accessibility

- Semantic landmarks, a status region announced to screen readers, and visible keyboard focus.
- Grayscale palette with text contrast above 4.5:1.

## Team

Utkarsh Singh Yadav
