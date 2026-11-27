"""Thin wrapper around the Google Gen AI SDK for schema-validated JSON calls."""

from typing import Protocol

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

THINKING_LEVEL = types.ThinkingLevel.MEDIUM  # every call thinks at medium depth


class GeminiError(RuntimeError):
    """Gemini returned nothing usable, or the client is not configured."""


class _AsyncModels(Protocol):
    async def generate_content(
        self, *, model: str, contents: str, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse: ...


def make_client(api_key: str | None) -> genai.Client:
    """Create the Gen AI client; keep it alive and pass `client.aio.models` to calls.

    With an API key it uses the Gemini Developer API. Without one, the SDK reads
    GOOGLE_GENAI_USE_VERTEXAI, GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION and calls
    Gemini on Vertex AI as the Cloud Run service account (locally: application-default login).
    Returning the client, not its models API, matters: a dropped client closes its connection.
    """
    return genai.Client(api_key=api_key) if api_key else genai.Client()


async def generate_structured[T: BaseModel](
    models: _AsyncModels, *, model: str, prompt: str, schema: type[T], system: str | None = None
) -> T:
    """Ask Gemini for JSON matching `schema` and validate it before returning."""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema,
        system_instruction=system,
        thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
    )
    response = await models.generate_content(model=model, contents=prompt, config=config)
    if not response.text:
        raise GeminiError(f"{model} returned an empty response")
    try:
        return schema.model_validate_json(response.text)
    except ValidationError as exc:
        raise GeminiError(f"{model} returned JSON that does not match {schema.__name__}") from exc
