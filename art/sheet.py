"""Build numbered contact sheets (10 per page) from a round folder, for review.

Usage: python -I sheet.py <round_dir>
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CELL, LABEL, COLS, PER_PAGE = 360, 46, 5, 10
BG, FG, DIM = (12, 12, 13), (236, 236, 232), (130, 130, 128)


def font(size: int) -> ImageFont.ImageFont:
    for name in ("courbd.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> None:
    rnd = Path(sys.argv[1])
    names = {i["id"]: i["name"] for i in json.loads((Path(__file__).parent / "prompts.json").read_text("utf-8"))}
    files = sorted(rnd.glob("[0-9][0-9].png"))
    big, small = font(30), font(15)
    for page in range(0, len(files), PER_PAGE):
        chunk = files[page : page + PER_PAGE]
        rows = (len(chunk) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * CELL, rows * (CELL + LABEL)), BG)
        draw = ImageDraw.Draw(sheet)
        for k, f in enumerate(chunk):
            x, y = (k % COLS) * CELL, (k // COLS) * (CELL + LABEL)
            img = Image.open(f)
            img.thumbnail((CELL - 12, CELL - 12))
            sheet.paste(img, (x + (CELL - img.width) // 2, y + (CELL - img.height) // 2))
            n = int(f.stem)
            draw.text((x + 10, y + CELL + 4), f"{n:02d}", font=big, fill=FG)
            draw.text((x + 62, y + CELL + 14), names.get(n, "")[:34], font=small, fill=DIM)
        out = rnd / f"sheet_{page // PER_PAGE + 1}.jpg"
        sheet.save(out, quality=88)
        print(out)


if __name__ == "__main__":
    main()
