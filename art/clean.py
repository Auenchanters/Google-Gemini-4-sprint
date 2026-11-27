"""Post-process picked assets: trim light borders, cut round icons out onto transparency.

Usage: python -I clean.py <out_dir> trim:<src.png> ... circle:<src.png> ...
Output keeps the source file name, as PNG.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

LIGHT = 170  # a pixel brighter than this counts as border
BORDER_SHARE = 0.55  # a row/column with this share of light pixels is border
LIGHT_LINE_FLOOR = 110  # a line whose mean is above this and well above the median is border
LIGHT_LINE_MARGIN = 55
MAX_TRIM = 0.08  # never trim more than 8% from one side
LOOKAHEAD = 4
SUPERSAMPLE = 4  # anti-aliasing factor for the circle mask


def trim_light_edges(im: Image.Image) -> Image.Image:
    """Crop away light rows/columns at each edge (white frames, margins)."""
    gray = np.asarray(im.convert("L")).astype(float)
    h, w = gray.shape
    # grayish frames are not "white" but are still far brighter than a dark image's body
    bright_line = max(LIGHT_LINE_FLOOR, float(np.median(gray)) + LIGHT_LINE_MARGIN)

    def is_border(line: np.ndarray) -> bool:
        return (line > LIGHT).mean() > BORDER_SHARE or line.mean() > bright_line

    def depth(lines: np.ndarray, limit: int) -> int:
        # look a few lines ahead so a thin dark rule inside a frame does not stop the scan
        safe_limit = min(limit, max(0, len(lines) - LOOKAHEAD))
        n = 0
        while n < safe_limit and any(is_border(lines[n + k]) for k in range(LOOKAHEAD)):
            n += 1
        return n

    top = depth(gray, int(h * MAX_TRIM))
    bottom = depth(gray[::-1], int(h * MAX_TRIM))
    left = depth(gray.T, int(w * MAX_TRIM))
    right = depth(gray.T[::-1], int(w * MAX_TRIM))
    # one extra pixel past the detected edge removes the anti-aliased seam
    pad = 2
    return im.crop((left + pad, top + pad, w - right - pad, h - bottom - pad))


def circle_cutout(im: Image.Image) -> Image.Image:
    """Center-crop to a square and keep only the inscribed circle, rest transparent."""
    im = trim_light_edges(im)
    side = min(im.size)
    x0, y0 = (im.width - side) // 2, (im.height - side) // 2
    square = im.crop((x0, y0, x0 + side, y0 + side)).convert("RGBA")
    big = side * SUPERSAMPLE
    mask = Image.new("L", (big, big), 0)
    inset = int(big * 0.012)  # stay inside the drawn ring's outer edge
    ImageDraw.Draw(mask).ellipse((inset, inset, big - inset, big - inset), fill=255)
    square.putalpha(mask.resize((side, side), Image.LANCZOS))
    return square


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[2:]:
        mode, src = arg.split(":", 1)
        im = Image.open(src)
        result = circle_cutout(im) if mode == "circle" else trim_light_edges(im)
        dest = out / (Path(src).stem + ".png")
        result.save(dest)
        print(f"{mode:6} {src} -> {dest} {im.size} -> {result.size}")


if __name__ == "__main__":
    main()
