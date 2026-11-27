"""Rain city for the Ground Truth cutscenes, built in code (no assets).

Run: blender -b -P city.py -- <out_dir>
Renders two shots as PNG frames: `intro` (crane down and dolly in to the Halcyon
building's lit ninth-floor window) and `outro` (pull back and up over the city).
Noir rules from arjun988/blender-skills noir-style: motivated hard keys, negative
fill, fog shafts, wet ground mirror, monochrome.
"""

import math
import random
import sys

import bpy

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "//frames"
FPS, W, H = 24, 1280, 720
random.seed(417)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 1.0
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
ee = scene.eevee
for attr, val in (("taa_render_samples", 24), ("use_raytracing", True), ("volumetric_end", 260.0),
                  ("volumetric_tile_size", "4"), ("use_volumetric_shadows", True)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)


def mat(name, base=0.02, rough=0.6, windows=False, emit=0.0):
    """A grey principled material; `windows` adds a brick-grid of randomly lit windows."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (base, base, base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if windows:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Mortar Size"].default_value = 0.35
        brick.inputs["Brick Width"].default_value = 1.4
        brick.inputs["Row Height"].default_value = 1.1
        brick.inputs["Color1"].default_value = (0, 0, 0, 1)
        brick.inputs["Color2"].default_value = (1, 1, 1, 1)
        brick.inputs["Mortar"].default_value = (0, 0, 0, 1)
        brick.offset = 0.0
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.82  # about one window in six is lit
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 3.0
        # walls: brick texture is 2D, so feed it (x + y, z) to get a window grid on every face
        sxyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        add = nt.nodes.new("ShaderNodeMath")
        cxyz = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tc.outputs["Object"], sxyz.inputs[0])
        nt.links.new(sxyz.outputs["X"], add.inputs[0])
        nt.links.new(sxyz.outputs["Y"], add.inputs[1])
        nt.links.new(add.outputs[0], cxyz.inputs["X"])
        nt.links.new(sxyz.outputs["Z"], cxyz.inputs["Y"])
        nt.links.new(cxyz.outputs[0], brick.inputs["Vector"])
        nt.links.new(brick.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], gt.inputs[0])
        nt.links.new(gt.outputs[0], mul.inputs[0])
        bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        nt.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    elif emit:
        bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def box(name, x, y, w, d, h, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (w, d, h)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    return o


# --- city: a grid of towers, avenue left clear along Y for the camera ---
tower_mat = mat("M_Tower", 0.06, 0.45, windows=True)
for gx in range(-7, 8):
    for gy in range(-2, 12):
        if gx in (-1, 0, 1) and gy < 9:
            continue  # the avenue
        if random.random() < 0.15:
            continue
        x, y = gx * 9 + random.uniform(-1, 1), gy * 9 + random.uniform(-1, 1)
        h = random.uniform(12, 34) + (18 if abs(gx) > 3 else 0) * random.random()
        box(f"Tower_{gx}_{gy}", x, y, random.uniform(5, 7.5), random.uniform(5, 7.5), h, tower_mat)

# the Halcyon: hero tower at the end of the avenue, one hot window on nine
HALCYON = (0, 92)
box("Halcyon", HALCYON[0], HALCYON[1], 12, 9, 46, mat("M_Halcyon", 0.05, 0.45, windows=True))
bpy.ops.mesh.primitive_plane_add(size=1, location=(HALCYON[0] - 1.5, HALCYON[1] - 4.52, 27.5), rotation=(math.pi / 2, 0, 0))
win = bpy.context.object
win.name = "Window_9B"
win.scale = (1.6, 1.3, 1)
win.data.materials.append(mat("M_Window9B", 1.0, 1.0, emit=40.0))

# wet street mirror
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 60, 0))
bpy.context.object.data.materials.append(mat("M_WetAsphalt", 0.03, 0.12))

# street lamps down the avenue: hard practicals
for i in range(9):
    for side in (-1, 1):
        bpy.ops.object.light_add(type="SPOT", location=(side * 5.5, i * 10 + 4, 6.5))
        lamp = bpy.context.object
        lamp.data.energy = 4000
        lamp.data.spot_size = math.radians(55)
        lamp.data.color = (1, 1, 1)
        lamp.data.shadow_soft_size = 0.05

# moon backlight for rim separation, almost no fill
bpy.ops.object.light_add(type="SUN", location=(0, 200, 80), rotation=(math.radians(-60), 0, math.radians(150)))
bpy.context.object.data.energy = 4.0
bpy.context.object.data.angle = math.radians(0.5)  # hard moon key: long raking shadows

# world: near-black sky with fog shafts
world = bpy.data.worlds.new("Night")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes["Background"].inputs["Color"].default_value = (0.09, 0.09, 0.1, 1)
wnt.nodes["Background"].inputs["Strength"].default_value = 1.0
vol = wnt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.0035
vol.inputs["Anisotropy"].default_value = 0.4
wnt.links.new(vol.outputs[0], wnt.nodes["World Output"].inputs["Volume"])


def shot(name, keys, lens=28):
    """A camera aimed at a target empty, both keyed: keys = [(frame, cam_xyz, target_xyz)]."""
    cam_data = bpy.data.cameras.new(f"CAM_{name}")
    cam_data.lens = lens
    cam = bpy.data.objects.new(f"CAM_{name}", cam_data)
    scene.collection.objects.link(cam)
    tgt = bpy.data.objects.new(f"EMPTY_CamTarget_{name}", None)
    scene.collection.objects.link(tgt)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    for f, cp, tp in keys:
        cam.location, tgt.location = cp, tp
        cam.keyframe_insert("location", frame=f)
        tgt.keyframe_insert("location", frame=f)
    for ob in (cam, tgt):
        for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_IN_OUT"
    return cam


wx, wy, wz = HALCYON[0] - 1.5, HALCYON[1] - 4.6, 27.5
SHOTS = {
    # crane down from above the roofs, dolly in along the avenue, settle on the ninth-floor window
    "intro": (shot("Intro", [(1, (0, -25, 48), (0, 92, 26)), (168, (wx + 2, 66, 28.5), (wx, wy, wz))]), 168),
    # from the window, pull back and up over the city: the end of the night
    "outro": (shot("Outro", [(1, (0, 74, 28), (wx, wy, wz)), (144, (-6, -40, 95), (0, 70, 0))], lens=24), 144),
}

only = sys.argv[sys.argv.index("--") + 2] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 2 else None
for name, (cam, frames) in SHOTS.items():
    if only and name != only:
        continue
    scene.camera = cam
    scene.frame_start, scene.frame_end = 1, frames
    still = __import__("os").environ.get("GT_STILL")  # look check: render one frame per shot
    if still:
        scene.frame_set(int(still) if int(still) <= frames else frames)
        scene.render.filepath = f"{OUT}/{name}_still.png"
        bpy.ops.render.render(write_still=True)
        continue
    scene.render.filepath = f"{OUT}/{name}/f_"
    bpy.ops.render.render(animation=True)
