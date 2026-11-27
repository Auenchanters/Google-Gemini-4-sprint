"""Set: a rain-soaked street in front of the Halcyon building (night). Used by the intro, win and loss films.

build_street() returns a dict of useful points; shots add the camera, characters and timing.
"""

import os
import random

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gt


def build_street(frames):
    random.seed(17)
    gt.world(hdri="cobblestone_street_night", hdri_strength=0.06, fog=0.012)
    moon = gt.sun((62, 0, -58), energy=0.9, angle=0.8)  # raking moon key across the brick
    wet_road = gt.pbr("M_Road", "asphalt_02", scale=0.25, wet=1.0, tint=0.6)
    curb = gt.pbr("M_Pavement", "dirty_concrete", scale=0.3, wet=0.8, tint=0.7)
    brick = gt.pbr("M_Brick", "dark_brick_wall", scale=0.4, tint=0.8)
    concrete = gt.pbr("M_Concrete", "concrete_wall_008", scale=0.3, tint=0.6)
    win_dark = gt.flat("M_WinDark", 0.01, 0.05, metal=0.3)
    win_lit = [gt.window(f"M_WinLit{i}", e, seed=i * 3) for i, e in enumerate((0.15, 0.35, 0.7))]  # brighter read as white tiles
    win_9b = gt.window("M_Win9B", 2.5, seed=1)
    frame_mat = gt.flat("M_Frame", 0.03, 0.4)

    gt.plane("Road", (0, 2, 0), (80, 30), wet_road)
    gt.box("Pavement", (0, 8.5, 0.08), (80, 5, 0.16), curb)
    gt.box("Pavement_near", (0, -5, 0.08), (80, 3, 0.16), curb)

    # the Halcyon: nine storeys, brick, a grid of recessed windows; one lit window on nine is 9B
    W, FLOOR, Y = 22, 3.1, 11.5
    gt.box("Halcyon", (0, Y + 0.5, 15), (W, 1.0, 30), brick)
    gt.box("Halcyon_base", (0, Y - 0.05, 2.2), (W, 0.4, 4.4), concrete)
    for fl in range(1, 10):
        for col in range(-4, 5):
            x, z = col * 2.3, 4.6 + (fl - 1) * FLOOR
            is9b = fl == 9 and col == -1
            lit = is9b or random.random() < 0.22
            gt.box(f"WinFrame_{fl}_{col}", (x, Y - 0.02, z + 0.8), (1.25, 0.12, 1.75), frame_mat)
            gt.plane(f"Win_{fl}_{col}", (x, Y - 0.09, z + 0.8), (1.05, 1.55), win_9b if is9b else (random.choice(win_lit) if lit else win_dark),
                      rot=(1.5708, 0, 0))
    window_9b = (-2.3, Y - 0.1, 4.6 + 8 * FLOOR + 0.8)
    gt.point((window_9b[0], window_9b[1] + 0.6, window_9b[2]), energy=60, radius=0.3, name="9B_lamp")

    # entrance: doorway, awning, a single bulb over the door (the motivated key for the doorstep)
    gt.box("Door_recess", (2.3, Y - 0.25, 1.4), (2.2, 0.2, 2.8), gt.flat("M_DoorDark", 0.005, 0.3))
    gt.box("Awning", (2.3, Y - 1.0, 3.0), (3.4, 1.6, 0.12), concrete)
    gt.point((2.3, Y - 1.2, 2.8), energy=120, radius=0.05, name="DoorBulb")

    # neighbours on both sides, closing the frame
    for side in (-1, 1):
        for k in range(3):
            h = random.uniform(18, 34)
            x = side * (W / 2 + 6 + k * 12)
            gt.box(f"Nbr_{side}_{k}", (x, Y + 0.5 + random.uniform(-1, 1), h / 2), (11.5, 2, h), concrete)

    # Atmospheric street-level facade wash (LGT-14): wide soft bounce from across curb, zero scallops or door blob.
    for col in range(-4, 5, 2):
        x = col * 2.3 + 0.4
        en = random.uniform(220, 360)
        ul = gt.spot((x, Y - 4.2, 0.9), (x, Y + 0.2, 11.5), energy=en, size=135, blend=1.0, radius=0.85, name=f"Uplight_{col}")
        ul.data.use_shadow = False
        gt.unlit_by(ul)
    # Subtle wide ambient wet-curb bounce near the Halcyon doorstep (no bright spot on door panel)
    db = gt.point((2.3, Y - 3.6, 0.65), energy=36, radius=1.2, name="DoorBounce")
    db.data.use_shadow = False

    # street lamps (Poly Haven street_lamp_01) with hard spots: pools of light on the wet road
    for x in (-7.5, 7.5):
        lamp = gt.model("street_lamp_01", loc=(x, 7.0, 0.16), rot=(0, 0, 3.1416))
        for o in lamp.children_recursive:  # the uplights threw giant lamp-head shadows up the facade
            o.visible_shadow = False
        gt.spot((x, 6.0, 5.6), (x, 5.0, 0), energy=4200, size=78, blend=0.48, radius=0.09, name=f"Lamp_{x}")

    gt.rain((0, 3, 0), (30, 20), height=32, count=140000, frames=frames, ground_z=0.0)
    gt.unlit_by(moon)
    return {"window_9b": window_9b, "door": (2.3, Y - 1.4, 1.6), "y_facade": Y}


if __name__ == "__main__":
    out, still = gt.args()
    if os.environ.get("GT_LOOP"):  # title-screen background: locked-off camera into the backlit rain, 6 s to loop
        FR = 144
        gt.reset(FR)
        build_street(FR)
        gt.camera([(1, (-3.6, 0.6, 1.5), (-7.0, 7.6, 4.0))], lens=30, fstop=3.2)  # the lamp cone full of rain, the Halcyon behind
        gt.render(out, "title_loop", still)
        sys.exit(0)
    FR = 192
    gt.reset(FR)
    p = build_street(FR)
    w = p["window_9b"]
    # crane down: from the lit ninth-floor window to the doorstep (smooth dolly, zero shake CAM-05)
    gt.camera([(1, (-2.0, 1.0, w[2] - 1.5), w), (FR, (4.5, -3.5, 1.6), (2.3, 9.5, 2.0))], lens=32, fstop=4.0, shake=0.0)
    gt.render(out, "street_test" if still else "street_crane", still)
