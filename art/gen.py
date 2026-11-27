"""Generate concept images from prompts.json.

Usage: python -I gen.py <backend> <round_dir> [--model M] [ids...]
  backend gemini: Gemini image model, with art/refs images sent as style references (needs GEMINI_API_KEY)
  backend hf:     Hugging Face Inference Providers, text only (default provider replicate; fal refuses this account)
  backend ws:     WaveSpeed via Hugging Face, art/refs sent as style references (FLUX.2-dev). Needs
                  huggingface_hub>=1.0: uv run --no-project --with "huggingface_hub>=1.0" --with pillow python gen.py ws ...
Existing images are skipped, so a failed batch can simply be rerun.
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
REFS = {
    "S": ["stipple_knight.png", "stipple_castle.png"],
    "P": ["painterly_lemon.png"],
}
REF_NOTE = (
    "Use the attached image(s) only as a style reference: copy their rendering technique, texture "
    "and line quality, not their subject or colours. Then draw this: "
)
REPLICATE_ASPECT = {"3:4": "2:3", "4:3": "3:2"}
HF_SIZES = {"3:4": (768, 1024), "4:3": (1024, 768), "16:9": (1344, 768), "1:1": (1024, 1024)}
WS_SIZES = {"3:4": (912, 1216), "4:3": (1216, 912), "16:9": (1344, 768), "1:1": (1024, 1024)}
DEFAULT_MODELS = {
    "gemini": "gemini-3-pro-image",
    "hf": "stabilityai/stable-diffusion-3.5-large",
    "ws": "black-forest-labs/FLUX.2-dev",
}
NEGATIVE = (
    "white background, bright, high key, colorful, saturated colors, sepia, text, letters, "
    "logo, brand, watermark, signature, blurry, photo"
)


def gemini_renderer(model: str):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    refs = {k: [Image.open(HERE / "refs" / f) for f in v] for k, v in REFS.items()}

    def render(item: dict) -> Image.Image:
        config = types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=item["aspect"]),
        )
        contents = [*refs[item["style"]], REF_NOTE + item["prompt"]]
        resp = client.models.generate_content(model=model, contents=contents, config=config)
        for part in resp.candidates[0].content.parts:
            if part.inline_data:
                return Image.open(BytesIO(part.inline_data.data))
        raise RuntimeError("no image in response")

    return render


def hf_renderer(model: str, provider: str):
    from huggingface_hub import InferenceClient

    client = InferenceClient(provider=provider, timeout=180)  # replicate queues can exceed 60 s

    def render(item: dict) -> Image.Image:
        w, h = HF_SIZES[item["aspect"]]
        return client.text_to_image(
            item["prompt"],
            model=model,
            width=w,
            height=h,
            negative_prompt=", ".join(filter(None, [NEGATIVE, item.get("neg")])),
            seed=item.get("seed"),
            # replicate ignores width/height and only knows 2:3 / 3:2, not 3:4 / 4:3
            extra_body={"aspect_ratio": REPLICATE_ASPECT.get(item["aspect"], item["aspect"])},
        )

    return render


def ws_renderer(model: str):
    import sys

    sys.path.insert(0, str(HERE))  # -I drops the script folder from the path
    import wavespeed as ws

    refs = {k: [ws.jpeg_bytes(HERE / "refs" / f) for f in v] for k, v in REFS.items()}

    def render(item: dict) -> Image.Image:
        size = WS_SIZES[item["aspect"]]
        refs_for_style = refs[item["style"]]
        return ws.generate(ws.make_client(), model, item["prompt"], refs_for_style, size, item.get("seed"))

    return render


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("backend", choices=DEFAULT_MODELS)
    ap.add_argument("round_dir")
    ap.add_argument("--model")
    ap.add_argument("--provider", default="replicate", help="hf backend only")
    ap.add_argument("ids", nargs="*", type=int)
    args = ap.parse_intermixed_args()  # allows ids after --model

    items = json.loads((HERE / "prompts.json").read_text(encoding="utf-8"))
    if args.ids:
        items = [i for i in items if i["id"] in set(args.ids)]
    out = Path(args.round_dir)
    out.mkdir(parents=True, exist_ok=True)
    model = args.model or DEFAULT_MODELS[args.backend]
    if args.backend == "gemini":
        render = gemini_renderer(model)
    elif args.backend == "ws":
        render = ws_renderer(model)
    else:
        render = hf_renderer(model, args.provider)

    def job(item: dict) -> str:
        path = out / f"{item['id']:02d}.png"
        if path.exists():
            return f"skip {path.name}"
        try:
            render(item).convert("RGB").save(path)
        except Exception as exc:  # report and keep going; rerun picks up failures
            return f"FAIL {item['id']:02d} {item['name']}: {type(exc).__name__}: {str(exc)[:160]}"
        return f"ok   {path.name} {item['name']}"

    with ThreadPoolExecutor(max_workers=4) as pool:
        for line in pool.map(job, items):
            print(line, flush=True)


if __name__ == "__main__":
    main()
