import asyncio

import pytest
from google.genai import errors, types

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


def test_retries_transient_error_and_timeout_raises_gemini_error() -> None:
    class FlakyModels:
        def __init__(self, fail_times: int, *, slow: bool = False) -> None:
            self.fail_times = fail_times
            self.slow = slow
            self.calls = 0

        async def generate_content(
            self, *, model: str, contents: str, config: types.GenerateContentConfig
        ) -> types.GenerateContentResponse:
            self.calls += 1
            if self.slow:
                await asyncio.sleep(0.05)
            if self.calls <= self.fail_times:
                raise RuntimeError("transient 503")
            part = types.Part(text='{"stress": 45, "trust": 30, "fear": 20}')
            return types.GenerateContentResponse(
                candidates=[types.Candidate(content=types.Content(role="model", parts=[part]))]
            )

    flaky = FlakyModels(fail_times=1)
    res = asyncio.run(
        generate_structured(flaky, model="m", prompt="p", schema=Meters, base_delay=0.001)
    )
    assert res.stress == 45
    assert flaky.calls == 2

    with pytest.raises(GeminiError, match="failed after"):
        asyncio.run(
            generate_structured(
                FlakyModels(fail_times=5),
                model="m",
                prompt="p",
                schema=Meters,
                max_retries=1,
                base_delay=0.001,
            )
        )

    with pytest.raises(GeminiError, match="timed out"):
        asyncio.run(
            generate_structured(
                FlakyModels(fail_times=0, slow=True),
                model="m",
                prompt="p",
                schema=Meters,
                timeout_s=0.005,
                max_retries=0,
            )
        )


class ErrorModels:
    """Always fails with a Gemini API error of the given HTTP code."""

    def __init__(self, code: int) -> None:
        self.code = code
        self.calls = 0

    async def generate_content(
        self, *, model: str, contents: str, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        self.calls += 1
        raise errors.APIError(self.code, {"error": {"message": "nope", "status": "X"}})


def test_permanent_error_fails_at_once_and_429_is_retried() -> None:
    billing = ErrorModels(403)
    with pytest.raises(GeminiError, match="rejected"):
        asyncio.run(
            generate_structured(billing, model="m", prompt="p", schema=Meters, base_delay=0.001)
        )
    assert billing.calls == 1

    busy = ErrorModels(429)
    with pytest.raises(GeminiError, match="failed after 3"):
        asyncio.run(
            generate_structured(busy, model="m", prompt="p", schema=Meters, base_delay=0.001)
        )
    assert busy.calls == 3
