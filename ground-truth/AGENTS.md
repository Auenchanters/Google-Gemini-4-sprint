# Ground Truth: agent instructions

Read this first, then `docs/BUILD_PLAN.md` (the plan and current status). Library research is in `docs/RESOURCES.md`.

## What we are building

A noir interrogation game for the Gemini 4 Sprints (Gaming theme). Gemini agents play three suspects who each know only part of a hidden crime timeline; the player questions them, pins contradictions, and wins by earning a confession. Submission: a public Cloud Run URL plus this repo, by 28 November 2026, 23:59 IST.

Non-negotiable:
- Live, working software with **real Gemini API calls**. No hard-coded replies, no mock-ups.
- Deployed on **Google Cloud Run** (`scripts/deploy.ps1`).
- **Universal setting**: a rain-soaked, timeless city, not tied to any country. Do not add country-specific names, clothing, food or places.
- **Colour rule**: grayscale everywhere; only clues get colour, neon red or neon blue. This applies to UI too.

## Stack and layout

Python 3.13, FastAPI, Pydantic, Google Gen AI SDK (`google-genai`), plain HTML/CSS/JS client (no framework, no build step), uv.

| Path | Purpose |
|---|---|
| `src/ground_truth/main.py` | `create_app()`: `/healthz`, security headers, static client mounted last at `/`. Add API routes **before** the static mount. |
| `src/ground_truth/config.py` | Settings from env: `GT_MODEL` (one model for every agent, default `gemini-4-neon`), optional `GEMINI_API_KEY` |
| `src/ground_truth/models.py` | `Case`, `Suspect`, `TimelineEvent`, `Meters`, `Tactic`. Field descriptions are read by Gemini as instructions. |
| `src/ground_truth/gemini.py` | `make_client(key)` (keep the client alive, e.g. on `app.state`) and `generate_structured(client.aio.models, model=, prompt=, schema=)`: JSON-schema call with **medium thinking**, validated; raises `GeminiError` |
| `src/ground_truth/web/` | `index.html`, `styles.css`, `app.js`, and `assets/` (53 WebP images + `manifest.json`) |
| `tests/` | pytest; Gemini is faked with a `FakeModels` class (see `tests/test_gemini.py`) |
| `scripts/` | `deploy.ps1` (Cloud Run), `list_models.py` (models a Gemini API key can use; not needed for Vertex AI) |

## Commands (run from this folder)

```powershell
uv sync
uv run uvicorn ground_truth.main:app --reload --port 8080
uv run ruff format; uv run ruff check; uv run mypy; uv run pytest
./scripts/deploy.ps1
```

Gemini runs on **Vertex AI with no API key**. On Cloud Run the service account authenticates; locally, run `gcloud auth application-default login` once and set the three `GOOGLE_*` variables from `.env.example`. A `GEMINI_API_KEY`, if set, overrides this for local experiments; never write a key to a file in this repo.

## Coding rules

- Keep the checks green: Ruff (rules in `pyproject.toml`), mypy `--strict`, pytest with coverage at least 80% (enforced). Run all four before every commit.
- Every Gemini call goes through `generate_structured` with a Pydantic schema. Never parse free text.
- `Case` (the ground truth) never reaches the browser. Return a public view model from the API.
- Each suspect prompt receives only the timeline events that suspect took part in or witnessed.
- Tests must not call the network: fake the models API like `tests/test_gemini.py` does.
- Small modules, one purpose each, a docstring on every public function. Validate all request bodies with Pydantic.
- Conventional commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`). Git author: Utkarsh Singh Yadav <88721507+Auenchanters@users.noreply.github.com>. No AI attribution lines in commits.

## Assets

`src/ground_truth/web/assets/manifest.json` lists every image: `id`, `name`, `category` (`characters`, `places`, `evidence`, `ui`), `file` (path under `web/`), `width`, `height`, `accent` (`red`, `blue` or `null`). Key ids: 15 interrogation room, 51/52/53 one suspect calm/nervous/broken (swap with stress), 44 to 47 tactic icons (crop to a circle in CSS), 43 evidence board, 50 confession, 28 title screen. The source art and generator live in `../art/` (see `../art/README.md`); do not regenerate art during the sprint unless asked.

## Known traps

- **One model only: `gemini-4-neon`, medium thinking, for every agent.** Do not add other models. It is served only from Vertex AI location `global`. As of 27 Nov it returns 403 "Access requires an eligible paid billing account in a supported region": the billing account must be made eligible before any Gemini call in the game works. `gemini-2.5-*` are retired.
- Google Cloud project: `geminisprints26blr-3895` (`Gemini 4 Sprints BLR-3895`, region `asia-south1`). Run `./scripts/setup_gcp.ps1` once after signing into `gcloud` with the event account, then `./scripts/deploy.ps1` (which pins this project and smoke-tests `/healthz`).
- Cloud Run may run several instances: keep game state in Firestore, not in memory, before the final deploy.
- The external 3D/Godot libraries in `docs/RESOURCES.md` are not part of this build. Do not add them.
