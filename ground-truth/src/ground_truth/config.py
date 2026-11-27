"""Runtime settings, read once from environment variables."""

import os
from collections.abc import Mapping

from pydantic import BaseModel, SecretStr

# One model for every agent (case, suspects, checker, director), always with medium thinking.
DEFAULT_MODEL = "gemini-4-neon"


class Settings(BaseModel):
    """Configuration for the app.

    `gemini_api_key` is only for local use with the Gemini Developer API. Without it the
    client uses Vertex AI (see `gemini.make_client`), which is how Cloud Run runs.
    """

    gemini_api_key: SecretStr | None
    model: str


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    """Build settings from the given environment mapping."""
    key = (env.get("GEMINI_API_KEY") or "").strip()
    model = (env.get("GT_MODEL") or "").strip() or DEFAULT_MODEL
    return Settings(
        gemini_api_key=SecretStr(key) if key else None,
        model=model,
    )
