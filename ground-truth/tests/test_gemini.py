import asyncio

import pytest
from google.genai import types

from ground_truth.gemini import GeminiError, generate_structured, make_client
from ground_truth.models import Meters


class FakeModels:
    """Stands in for the SDK's async models API and records the last call."""

    def __init__(self, text: str | None) -> None:
        self.text = text
        self.config: types.GenerateContentConfig | None = None

    async def generate_content(
        self, *, model: str, contents: str, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        self.config = config
        part = types.Part(text=self.text) if self.text is not None else None
        content = types.Content(role="model", parts=[part] if part else [])
        return types.GenerateContentResponse(candidates=[types.Candidate(content=content)])


def run(models: FakeModels) -> Meters:
    return asyncio.run(generate_structured(models, model="m", prompt="p", schema=Meters))


def test_returns_validated_model_and_requests_json() -> None:
    models = FakeModels('{"stress": 70, "trust": 10, "fear": 55}')
    assert run(models) == Meters(stress=70, trust=10, fear=55)
    assert models.config is not None
    assert models.config.response_mime_type == "application/json"
    assert models.config.thinking_config is not None
    assert models.config.thinking_config.thinking_level == types.ThinkingLevel.MEDIUM


def test_empty_response_raises() -> None:
    with pytest.raises(GeminiError, match="empty"):
        run(FakeModels(None))


def test_schema_mismatch_raises() -> None:
    with pytest.raises(GeminiError, match="does not match Meters"):
        run(FakeModels('{"stress": 500}'))


def test_make_client_uses_api_key_when_given() -> None:
    client = make_client("fake-key-123")
    assert not client.vertexai


def test_make_client_uses_vertex_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert make_client(None).vertexai
