"""HTTP entry point: lifespan, multi-agent game API, security headers, and static client."""

import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ground_truth.config import Settings, load_settings
from ground_truth.engine import GameEngine, GameNotFoundError, GameStateError
from ground_truth.gemini import AsyncModels, GeminiError, make_client
from ground_truth.guardrails import SlidingWindowRateLimiter
from ground_truth.models import Tactic
from ground_truth.observability import log_event
from ground_truth.store import CaseStore, ConcurrencyConflictError, build_store
from ground_truth.views import PublicCaseView

WEB_DIR = Path(__file__).parent / "web"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; media-src 'self'; frame-ancestors 'none'"
    ),
}


class CreateCaseRequest(BaseModel):
    """Optional parameters for creating a new procedural case."""

    theme_hint: str | None = Field(default=None, max_length=120)


class InterrogateRequest(BaseModel):
    """Validated player interrogation payload."""

    suspect_id: str = Field(min_length=1, max_length=32)
    tactic: Tactic
    question: str = Field(default="", max_length=400)


class PinRequest(BaseModel):
    """Validated evidence-board contradiction pin payload."""

    card_a: str = Field(min_length=1, max_length=64)
    card_b: str = Field(min_length=1, max_length=64)


class AccuseRequest(BaseModel):
    """Validated final accusation payload."""

    suspect_id: str = Field(min_length=1, max_length=32)


def _client_key(request: Request, *, trust_proxy_headers: bool = False) -> str:
    """Derive a spoof-resistant rate-limit key.

    By default, ignores client-supplied `X-Forwarded-For` and uses `request.client.host`.
    Behind Google Front End (Cloud Run, `GT_TRUST_PROXY_HEADERS=true`), reads the rightmost
    non-empty `X-Forwarded-For` hop appended by the trusted proxy rather than the client-spoofable
    leftmost hop.
    """
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            parts = [part.strip() for part in forwarded.split(",") if part.strip()]
            if parts:
                return parts[-1]
    return request.client.host if request.client else "unknown"


def _json_error(status_code: int, detail: str) -> Response:
    """Build a JSON error response carrying full security headers."""
    resp = Response(
        content=f'{{"detail":"{detail}"}}',
        status_code=status_code,
        media_type="application/json",
    )
    resp.headers.update(SECURITY_HEADERS)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def create_app(
    settings: Settings | None = None,
    *,
    models_override: AsyncModels | None = None,
    store_override: CaseStore | None = None,
) -> FastAPI:
    """Build the FastAPI app. API routes are mounted before the static catch-all."""
    cfg = settings or load_settings()
    store = store_override or build_store(cfg)
    limiter = SlidingWindowRateLimiter(max_requests=cfg.rate_limit_per_min, window_seconds=60.0)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        genai_client = None
        models: AsyncModels | None = models_override
        if models is None:
            api_key = cfg.gemini_api_key.get_secret_value() if cfg.gemini_api_key else None
            genai_client = make_client(api_key)
            models = genai_client.aio.models
        application.state.genai_client = genai_client
        application.state.engine = GameEngine(
            models=models,
            model=cfg.model,
            store=store,
            timeout_s=cfg.gemini_timeout_s,
        )
        log_event("INFO", "service_started", model=cfg.model, store=type(store).__name__)
        try:
            yield
        finally:
            await application.state.engine.drain_background()
            if genai_client is not None:
                genai_client.close()
            log_event("INFO", "service_stopped")

    app = FastAPI(title="Ground Truth", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.settings = cfg
    app.state.store = store
    app.state.limiter = limiter

    @app.middleware("http")
    async def security_and_observability(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        start = time.perf_counter()
        if request.url.path.startswith("/api/"):
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > cfg.max_request_bytes:
                        return _json_error(
                            status.HTTP_413_CONTENT_TOO_LARGE,
                            "Request payload exceeds maximum allowed size.",
                        )
                except ValueError:
                    return _json_error(
                        status.HTTP_400_BAD_REQUEST,
                        "Invalid Content-Length header.",
                    )
            if request.method in {"POST", "PUT", "PATCH"}:
                body = await request.body()
                if len(body) > cfg.max_request_bytes:
                    return _json_error(
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        "Request payload exceeds maximum allowed size.",
                    )
            # Only POSTs spend Gemini time; the client's GET refreshes must not eat the budget.
            client_id = _client_key(request, trust_proxy_headers=cfg.trust_proxy_headers)
            if request.method == "POST" and not limiter.allow(client_id):
                return _json_error(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    "Rate limit exceeded. Slow down, detective.",
                )

        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            log_event(
                "INFO",
                "http_request",
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
            )
        return response

    def _engine() -> GameEngine:
        engine: GameEngine = app.state.engine
        return engine

    @app.get("/healthz")
    async def healthz(response: Response) -> dict[str, str]:
        """Liveness probe for Cloud Run."""
        response.headers["Cache-Control"] = "no-store"
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz(response: Response) -> dict[str, str]:
        """Readiness probe reporting active model and persistence backend."""
        response.headers["Cache-Control"] = "no-store"
        return {
            "status": "ready",
            "model": cfg.model,
            "store": type(store).__name__,
        }

    @app.post("/api/cases", status_code=status.HTTP_201_CREATED)
    async def create_case(_body: CreateCaseRequest | None = None) -> PublicCaseView:
        """Generate a new noir murder mystery via the Case Architect agent."""
        try:
            return await _engine().create_case()
        except GeminiError as exc:
            log_event("ERROR", "create_case_gemini_error", error=str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Case Architect is unavailable right now.",
            ) from exc

    @app.get("/api/cases/{case_id}")
    async def get_case(case_id: str) -> PublicCaseView:
        """Return the current browser-safe state of a case."""
        try:
            return await _engine().get_case(case_id)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Case not found") from exc

    @app.post("/api/cases/{case_id}/interrogate")
    async def interrogate_case(case_id: str, body: InterrogateRequest) -> PublicCaseView:
        """Question one suspect using one of the four interrogation tactics."""
        try:
            return await _engine().interrogate(case_id, body.suspect_id, body.tactic, body.question)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Case not found") from exc
        except GameStateError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ConcurrencyConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent case update detected. Please retry.",
            ) from exc
        except GeminiError as exc:
            log_event("ERROR", "interrogate_gemini_error", case_id=case_id, error=str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The suspect did not respond in time.",
            ) from exc

    @app.post("/api/cases/{case_id}/pin")
    async def pin_cards(case_id: str, body: PinRequest) -> PublicCaseView:
        """Pin two cards on the evidence board for Contradiction Checker verification."""
        try:
            return await _engine().pin_contradiction(case_id, body.card_a, body.card_b)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GameStateError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ConcurrencyConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent case update detected. Please retry.",
            ) from exc
        except GeminiError as exc:
            log_event("ERROR", "pin_gemini_error", case_id=case_id, error=str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The Contradiction Checker could not verify that pin.",
            ) from exc

    @app.post("/api/cases/{case_id}/accuse")
    async def accuse_suspect(case_id: str, body: AccuseRequest) -> PublicCaseView:
        """Make the final accusation against a suspect."""
        try:
            return await _engine().accuse(case_id, body.suspect_id)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Case not found") from exc
        except GameStateError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ConcurrencyConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent case update detected. Please retry.",
            ) from exc
        except GeminiError as exc:
            log_event("ERROR", "accuse_gemini_error", case_id=case_id, error=str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not record the confession right now.",
            ) from exc

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app


app = create_app()
