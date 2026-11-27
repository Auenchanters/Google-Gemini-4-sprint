"""Copy art/final into the game as WebP, grouped by category, plus a manifest.json.

Usage (from the project root): python -I art/export_game_assets.py
Rerun after changing art/final; it overwrites the exported files.
"""

import json
import re
from pathlib import Path

from PIL import Image

ART = Path(__file__).parent
WEB = ART.parent / "ground-truth" / "src" / "ground_truth" / "web"
OUT = WEB / "assets"
WEBP_QUALITY = 82
MAX_SIDE = 1344

# Asset id ranges from build_prompts.py (51-53 are the suspect-state portraits).
CATEGORIES = [
    ("characters", set(range(1, 15)) | {51, 52, 53}),
    ("places", set(range(15, 29))),
    ("evidence", set(range(29, 43))),
    ("ui", set(range(43, 51))),
]


def category_of(asset_id: int) -> str:
    """Return the folder an asset id belongs in."""
    for name, ids in CATEGORIES:
        if asset_id in ids:
            return name
    raise ValueError(f"asset {asset_id} has no category")


def accent_of(prompt: str) -> str | None:
    """Return 'red' or 'blue' when the prompt allows one neon accent, else None."""
    match = re.search(r"glowing neon (red|blue)", prompt)
    return match.group(1) if match else None


def main() -> None:
    prompts = {p["id"]: p for p in json.loads((ART / "prompts.json").read_text(encoding="utf-8"))}
    manifest = []
    for src in sorted((ART / "final").glob("[0-9][0-9]_*.png")):
        asset_id = int(src.name[:2])
        item = prompts[asset_id]
        folder = OUT / category_of(asset_id)
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / (src.stem + ".webp")
        im = Image.open(src).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        im.save(dest, "WEBP", quality=WEBP_QUALITY, method=6)
        manifest.append(
            {
                "id": asset_id,
                "name": item["name"],
                "category": category_of(asset_id),
                "file": dest.relative_to(WEB).as_posix(),
                "width": im.width,
                "height": im.height,
                "accent": accent_of(item["prompt"]),
            }
        )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    total = sum(f.stat().st_size for f in OUT.rglob("*.webp")) / 1e6
    print(f"exported {len(manifest)} assets, {total:.1f} MB, manifest at {OUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
