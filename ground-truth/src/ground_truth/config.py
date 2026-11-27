"""Runtime settings, read once from environment variables."""

import os
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, Field, SecretStr

# One model for every agent (case, suspects, checker, director), always with medium thinking.
DEFAULT_MODEL = "gemini-4-neon"
DEFAULT_STORE_BACKEND: Literal["auto", "memory", "firestore"] = "auto"
DEFAULT_FIRESTORE_COLLECTION = "gt_cases"
DEFAULT_RATE_LIMIT_PER_MIN = 60
DEFAULT_GEMINI_TIMEOUT_S = 45.0
DEFAULT_MAX_REQUEST_BYTES = 65_536

StoreBackend = Literal["auto", "memory", "firestore"]


class Settings(BaseModel):
    """Configuration for the Ground Truth service.

    `gemini_api_key` is only for local use with the Gemini Developer API. Without it the
    client uses Vertex AI (see `gemini.make_client`), which is how Cloud Run runs.
    """

    gemini_api_key: SecretStr | None
    model: str = Field(default=DEFAULT_MODEL, min_length=1)
    store_backend: StoreBackend = DEFAULT_STORE_BACKEND
    firestore_collection: str = Field(default=DEFAULT_FIRESTORE_COLLECTION, min_length=1)
    rate_limit_per_min: int = Field(default=DEFAULT_RATE_LIMIT_PER_MIN, ge=1)
    gemini_timeout_s: float = Field(default=DEFAULT_GEMINI_TIMEOUT_S, gt=0.0)
    trust_proxy_headers: bool = False
    max_request_bytes: int = Field(default=DEFAULT_MAX_REQUEST_BYTES, ge=1024)


def _parse_store_backend(raw: str | None) -> StoreBackend:
    """Validate and normalize the GT_STORE environment variable."""
    value = (raw or "").strip().lower()
    if value == "memory":
        return "memory"
    if value == "firestore":
        return "firestore"
    return DEFAULT_STORE_BACKEND


def _parse_positive_int(raw: str | None, default: int) -> int:
    """Parse a positive integer from env, falling back to `default` when blank or invalid."""
    text = (raw or "").strip()
    if not text:
        return default
    try:
        parsed = int(text)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _parse_positive_float(raw: str | None, default: float) -> float:
    """Parse a positive float from env, falling back to `default` when blank or invalid."""
    text = (raw or "").strip()
    if not text:
        return default
    try:
        parsed = float(text)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    """Parse a boolean environment flag safely."""
    text = (raw or "").strip().lower()
    if not text:
        return default
    return text in {"1", "true", "yes", "on"}


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    """Build settings from the given environment mapping."""
    key = (env.get("GEMINI_API_KEY") or "").strip()
    model = (env.get("GT_MODEL") or "").strip() or DEFAULT_MODEL
    collection = (env.get("GT_FIRESTORE_COLLECTION") or "").strip() or DEFAULT_FIRESTORE_COLLECTION
    max_bytes = max(
        1024,
        _parse_positive_int(env.get("GT_MAX_REQUEST_BYTES"), DEFAULT_MAX_REQUEST_BYTES),
    )
    return Settings(
        gemini_api_key=SecretStr(key) if key else None,
        model=model,
        store_backend=_parse_store_backend(env.get("GT_STORE")),
        firestore_collection=collection,
        rate_limit_per_min=_parse_positive_int(
            env.get("GT_RATE_LIMIT_PER_MIN"), DEFAULT_RATE_LIMIT_PER_MIN
        ),
        gemini_timeout_s=_parse_positive_float(
            env.get("GT_GEMINI_TIMEOUT_S"), DEFAULT_GEMINI_TIMEOUT_S
        ),
        trust_proxy_headers=_parse_bool(env.get("GT_TRUST_PROXY_HEADERS"), default=False),
        max_request_bytes=max_bytes,
    )
