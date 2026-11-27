"""HTTP entry point: health check, security headers and the static game client."""

from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles

from ground_truth.config import Settings, load_settings

WEB_DIR = Path(__file__).parent / "web"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app. API routes are mounted before the static catch-all."""
    app = FastAPI(title="Ground Truth", docs_url=None, redoc_url=None)
    app.state.settings = settings or load_settings()

    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.get("/healthz")
    async def healthz(response: Response) -> dict[str, str]:
        """Liveness probe for Cloud Run."""
        response.headers["Cache-Control"] = "no-store"
        return {"status": "ok"}

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app


app = create_app()
