"""Download the CC0 Poly Haven assets the Ground Truth films use (textures 2k, models 1k as .blend, one HDRI).

Run: python fetch_polyhaven.py   ->  ../../resources/downloads/polyhaven/<id>/...
Every asset on polyhaven.com is CC0; the list below is also written to CREDITS by the film build.
"""

import json
import pathlib
import urllib.request

OUT = pathlib.Path(__file__).resolve().parents[2] / "resources/downloads/polyhaven"
TEXTURES = ["asphalt_02", "dark_brick_wall", "concrete_wall_008", "concrete_floor_worn_001", "decrepit_wallpaper",
            "wood_floor_worn", "dirty_concrete"]
MODELS = ["street_lamp_01", "metal_office_desk", "hanging_industrial_lamp", "painted_wooden_chair_01", "desk_lamp_arm_01",
          "vintage_pocket_watch", "fish_knife", "wine_bottles_01", "Rockingchair_01", "wooden_table_02", "drawer_cabinet",
          "wall_clock", "sofa_02", "vintage_cabinet_01"]
HDRIS = ["cobblestone_street_night"]
MAPS = ("Diffuse", "nor_gl", "Rough", "Displacement")


def get(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "ground-truth-film/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
            f.write(r.read())


def files(asset):
    req = urllib.request.Request(f"https://api.polyhaven.com/files/{asset}", headers={"User-Agent": "ground-truth-film/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


for a in TEXTURES:
    try:
        f = files(a)
        for m in MAPS:
            if m in f:
                url = f[m]["2k"]["jpg" if "jpg" in f[m]["2k"] else "png"]["url"]
                get(url, OUT / a / url.rsplit("/", 1)[1])
        print("texture", a)
    except Exception as e:  # a missing id is skipped, the build falls back to a plain material
        print("skip", a, e)
for a in MODELS:
    try:
        b = files(a)["blend"]["1k"]["blend"]
        get(b["url"], OUT / a / b["url"].rsplit("/", 1)[1])
        for rel, inc in b.get("include", {}).items():
            get(inc["url"], OUT / a / rel)
        print("model", a)
    except Exception as e:
        print("skip", a, e)
for a in HDRIS:
    url = files(a)["hdri"]["2k"]["hdr"]["url"]
    get(url, OUT / a / url.rsplit("/", 1)[1])
    print("hdri", a)
