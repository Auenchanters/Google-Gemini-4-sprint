"""Lay cleaned assets over a gray checkerboard to check edges and transparency."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

CELL = 300
files = sorted(Path(sys.argv[1]).glob("[0-9]*.png"))
sheet = Image.new("RGBA", (CELL * len(files), CELL + 30), (90, 90, 90, 255))
d = ImageDraw.Draw(sheet)
for x in range(0, sheet.width, 20):
    for y in range(0, CELL, 20):
        if (x // 20 + y // 20) % 2:
            d.rectangle((x, y, x + 19, y + 19), fill=(120, 120, 120, 255))
for i, f in enumerate(files):
    im = Image.open(f).convert("RGBA")
    im.thumbnail((CELL - 20, CELL - 20))
    sheet.alpha_composite(im, (i * CELL + (CELL - im.width) // 2, (CELL - im.height) // 2))
    d.text((i * CELL + 10, CELL + 8), f.stem, fill=(240, 240, 240, 255))
sheet.convert("RGB").save(Path(sys.argv[1]) / "_preview.jpg", quality=88)
