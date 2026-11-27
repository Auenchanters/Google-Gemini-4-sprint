"""Reference-guided image generation on WaveSpeed via Hugging Face Inference Providers.

huggingface_hub sends WaveSpeed image-to-image calls as a single `image` field, but the
FLUX.2 and Qwen-Image-Edit endpoints require an `images` list. `generate` patches the
payload so every reference image is sent.
Needs huggingface_hub >= 1.0 (run through `uv run --with "huggingface_hub>=1.0"`).
"""

import base64
import io
import json
import re
import threading
from pathlib import Path

from huggingface_hub import InferenceClient
from huggingface_hub.inference._providers import wavespeed
from PIL import Image

REF_MAX_SIDE = 1024
TIMEOUT_S = 400
STYLE_NOTE = (
    "Create a completely new illustration. Use the input image(s) ONLY as an art-style reference: "
    "copy the rendering technique, texture, line quality and tonal range, but NOT the subject, "
    "composition or colours. New image: "
)

# Per-thread extras for the current call (extra reference images, size, seed).
_call = threading.local()
_original = wavespeed.WavespeedAIImageToImageTask._prepare_payload_as_dict


def _with_images(self, inputs, parameters, provider_mapping_info):  # noqa: ANN001, ANN202 - library signature
    payload = _original(self, inputs, parameters, provider_mapping_info)
    payload["images"] = [payload.pop("image"), *getattr(_call, "extra_refs", [])]
    payload.update(getattr(_call, "fields", {}))
    return payload


wavespeed.WavespeedAIImageToImageTask._prepare_payload_as_dict = _with_images

# The router truncates WaveSpeed's submit reply mid-JSON (it echoes our long prompt), so
# parsing fails although the job started. Recover the job id and poll its standard result URL.
_TASK_ID = re.compile(rb'"id"\s*:\s*"([0-9a-f]{16,})"')
_original_response = wavespeed.WavespeedAITask.get_response


def _tolerant_response(self, response, request_params=None):  # noqa: ANN001, ANN202 - library signature
    if isinstance(response, bytes):
        try:
            json.loads(response)
        except json.JSONDecodeError:
            match = _TASK_ID.search(response)
            if not match:
                raise
            task_id = match.group(1).decode()
            response = {"data": {"urls": {"get": f"/api/v3/predictions/{task_id}/result"}}}
    return _original_response(self, response, request_params)


wavespeed.WavespeedAITask.get_response = _tolerant_response


def jpeg_bytes(path: Path) -> bytes:
    """Downscale a reference image and return it as JPEG bytes."""
    im = Image.open(path).convert("RGB")
    im.thumbnail((REF_MAX_SIDE, REF_MAX_SIDE))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def data_url(raw: bytes) -> str:
    """Encode JPEG bytes as a data URL."""
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode()


def generate(
    client: InferenceClient,
    model: str,
    prompt: str,
    refs: list[bytes],
    size: tuple[int, int] | None = None,
    seed: int | None = None,
) -> Image.Image:
    """Generate one image guided by `refs`, optionally at `size` (w, h) with a fixed seed."""
    _call.extra_refs = [data_url(r) for r in refs[1:]]
    fields: dict[str, object] = {}
    if size:
        fields["size"] = f"{size[0]}*{size[1]}"  # WaveSpeed's "W*H" format
    if seed is not None:
        fields["seed"] = seed
    _call.fields = fields
    return client.image_to_image(refs[0], prompt=STYLE_NOTE + prompt, model=model)


def make_client() -> InferenceClient:
    """Create a WaveSpeed client with a long timeout (its queue can be slow)."""
    return InferenceClient(provider="wavespeed", timeout=TIMEOUT_S)
