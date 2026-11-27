# Ground Truth — Gemini 4 Sprints

A noir interrogation game built for the **Gemini 4 Sprints** (Gaming theme). Three Gemini-powered suspects each know only their own slice of a hidden minute-by-minute crime timeline, plus a private secret — so even innocent people lie. Players interrogate them with tactics, pin contradicting statements on an evidence board, and earn a confession.

## Repository Layout

| Folder | Contents |
|---|---|
| [`ground-truth/`](ground-truth/) | FastAPI + Google Gen AI SDK (`gemini-4-neon`, Vertex AI) backend, strict Pydantic schemas, tests (100% coverage), Dockerfile, and Cloud Run deploy scripts (`geminisprints26blr-3895`) |
| [`prototype/`](prototype/) | Playable HTML/CSS/JS noir interrogation prototype + Blender 5.2 / MPFB 3D cutscene film pipeline & rendered MP4 cutscenes |
| [`art/`](art/) | Noir art generation pipeline, style references, prompts, and 53 approved final PNGs (exported to WebP in `ground-truth/src/ground_truth/web/assets/`) |
| [`benchmarks/`](benchmarks/) | Automated evaluation and benchmarking suite (backend quality/runtime/security, 2D art compliance, prototype E2E state machine, 3D animated character metrics, live Gemini Vertex AI eval) |
| [`pitch/`](pitch/) | Sprint application text and presentation deck (PPTX & PDF) |
| [`resources/`](resources/) | Reference library clone script (`clone_resources.ps1`, external reference only) |

## Quick Start

### Run the Cloud Run app locally
```powershell
cd ground-truth
uv sync
uv run uvicorn ground_truth.main:app --reload --port 8080
```

### Run checks & tests
```powershell
cd ground-truth
uv run ruff format --check; uv run ruff check; uv run mypy; uv run pytest
```

### Set up and deploy to Google Cloud Run (`geminisprints26blr-3895`)
```powershell
cd ground-truth
gcloud auth login
gcloud auth application-default login
./scripts/setup_gcp.ps1
./scripts/deploy.ps1
```

### Run the full evaluation benchmark suite
```powershell
uv run --no-project --with numpy --with pillow python benchmarks/run_eval.py --label post_fix --out benchmarks/post_fix.json
```
