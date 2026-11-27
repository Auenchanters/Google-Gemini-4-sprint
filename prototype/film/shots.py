"""Every interior shot of the Ground Truth films, one Blender run per shot.

Run: blender -b -P shots.py -- <out_dir> <shot> [still_frame]
Shots: apt9b, insert_watch, insert_glass, room_leon, room_vera, room_ada, room_title, lobby, lobby_desk,
room_leon_broken, street_detective, lobby_leon.  (street_crane lives in set_street.py.)
Grade: every material is turned grey except clue materials (tagged "clue"): blood red, UV-print blue.
QC fixes (26 Nov): chairs faced backwards, props sank into floors and tables, flat-rectangle blood, boxy glass,
wrong clock hands, Vera buried inside the stairs, frozen bodies (now idle breathing / head motion).
"""

import math
import pathlib
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import chars  # noqa: E402
import gt  # noqa: E402

FRAMES = {"apt9b": 192, "insert_watch": 72, "insert_glass": 72, "room_leon": 144, "room_vera": 96, "room_ada": 96,
          "room_title": 96, "lobby": 144, "lobby_desk": 96, "room_leon_broken": 168, "street_detective": 144,
          "lobby_leon": 120}
CHAIR_TINT = 0.35  # the painted chairs are white: under a hard key they clip to pure white


def clue(name, color, emit=0.0, rough=0.3):
    m = gt.flat(name, rough=rough, emit=emit, color=color)
    m["clue"] = True
    return m


def grade():
    """Monochrome world: desaturate every material except clues (including MPFB skin node groups)."""
    for m in bpy.data.materials:
        if m.node_tree is not None and not m.get("clue"):
            gt.desaturate(m)


def seat(rig, seat_z):
    """Drop a posed (sitting) rig so its hips rest at seat_z."""
    bpy.context.view_layer.update()
    hips = min((rig.matrix_world @ b.head).z for b in rig.pose.bones if "pelvis" in b.name or b.name in ("root", "spine05"))
    rig.location.z += seat_z - hips + 0.06


def _math(nt, op, a, c=0.0):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, c)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def room(w, d, h, wall_tex, floor_tex, wall_scale=0.5, window=None):
    """A box room open toward -Y (the camera side). window = (x, z, ww, wh) cut in the back wall."""
    gt.plane("Floor", (0, 0, 0), (w, d), gt.pbr("M_Floor", floor_tex, scale=0.5))
    gt.plane("Ceiling", (0, 0, h), (w, d), gt.flat("M_Ceil", 0.02, 0.9), rot=(math.pi, 0, 0))
    wall = gt.pbr("M_Wall", wall_tex, scale=wall_scale)
    back = gt.box("Wall_back", (0, d / 2 + 0.1, h / 2), (w, 0.2, h), wall)
    gt.box("Wall_left", (-w / 2 - 0.1, 0, h / 2), (0.2, d, h), wall)
    gt.box("Wall_right", (w / 2 + 0.1, 0, h / 2), (0.2, d, h), wall)
    if window:
        x, z, ww, wh = window
        cut = gt.box("WindowCut", (x, d / 2 + 0.1, z), (ww, 0.6, wh))
        cut.hide_render = cut.hide_viewport = True
        mod = back.modifiers.new("win", "BOOLEAN")
        mod.object, mod.operation = cut, "DIFFERENCE"
        g = gt.plane("Glass", (x, d / 2 + 0.02, z), (ww, wh), gt.glass("M_Glass", rain=True), rot=(math.pi / 2, 0, 0))
        fm = gt.flat("M_Muntin", 0.02, 0.5)
        gt.box("Muntin_v", (x, d / 2 + 0.03, z), (0.05, 0.05, wh), fm)
        gt.box("Muntin_h", (x, d / 2 + 0.03, z), (ww, 0.05, 0.05), fm)
        # outside: a wall of far windows and real rain between
        gt.plane("Backdrop", (x, d / 2 + 25, z + 2), (60, 30), gt.window("M_Far", 0.25, seed=2), rot=(math.pi / 2, 0, 0))
        gt.rain((x, d / 2 + 4, 0), (12, 6), height=h + 6, count=20000, ground_z=-3, splashes=False, seed=4)
        # streetlight from outside through the window: a hard shaft onto the floor
        wk = gt.spot((x + 1.2, d / 2 + 4, z + 3.2), (x - 0.6, 0.2, 0), energy=9000, size=22, blend=0.15, radius=0.02, name="WindowKey")
        gt.unlit_by(wk)  # drops right at the lamp blew out into a white blob in the window
        return g
    return None


def area(loc, target, energy, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object
    l.data.energy, l.data.size = energy, size
    gt.aim(l, target)
    return l


def lightning(frames_on, energy=40):
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(60), 0, math.radians(160)))
    l = bpy.context.object
    l.name = "Lightning"
    l.data.energy = 0
    l.data.keyframe_insert("energy", frame=1)
    for f in frames_on:
        for df, e in ((-1, 0), (0, energy), (2, energy * 0.3), (3, energy), (6, 0)):
            l.data.energy = e
            l.data.keyframe_insert("energy", frame=f + df)


def child(root, name):
    return next(o for o in root.children_recursive if o.name.startswith(name))


def set_hands(root, body, hour, minute):
    """Turn a model's clock hands (objects named *hour* / *minute*) to hour:minute. Each hand's current angle is
    read from its geometry (its tip), so it does not matter where the asset left it. Face normal = asset -Y."""
    bpy.context.view_layer.update()
    rinv = root.matrix_world.inverted()
    bmin, bmax = gt.bounds(body)
    ctr = rinv @ ((bmin + bmax) / 2)
    hands = [o for o in root.children_recursive if o.type == "MESH" and any(k in o.name.lower() for k in ("hour", "minute"))]
    pts = {o: [rinv @ (o.matrix_world @ v.co) for v in o.data.vertices] for o in hands}
    s = 1.0 if sum(sum(p.y for p in ps) / len(ps) for ps in pts.values()) / len(hands) < ctr.y else -1.0
    for o in hands:
        tip = max(pts[o], key=lambda p: (p.x - ctr.x) ** 2 + (p.z - ctr.z) ** 2)
        now = math.atan2(s * (tip.x - ctr.x), tip.z - ctr.z)  # clockwise from 12, seen from the front
        want = math.radians(minute * 6 if "minute" in o.name.lower() else (hour % 12 + minute / 60) * 30)
        rot = Matrix.Translation(ctr) @ Matrix.Rotation(s * (want - now), 4, "Y") @ Matrix.Translation(-ctr)
        o.matrix_world = root.matrix_world @ rot @ rinv @ o.matrix_world


def blood_pool(loc, size, rot_z=0.0, seed=0.0):
    """Wet blood with an irregular crisp rim and satellite drops: a procedural mask, sharp at any distance."""
    m = clue("M_Blood", (0.16, 0.0, 0.008), rough=0.04)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Coat Weight"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], xyz.inputs[0])
    dx, dy = _math(nt, "SUBTRACT", xyz.outputs["X"], 0.5), _math(nt, "SUBTRACT", xyz.outputs["Y"], 0.5)
    r = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx), _math(nt, "MULTIPLY", dy, dy)))
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 3.5, 6
    nz.inputs["Roughness"].default_value, nz.inputs["W"].default_value = 0.6, seed
    nt.links.new(tc.outputs["Generated"], nz.inputs["Vector"])
    rim = _math(nt, "ADD", _math(nt, "MULTIPLY", nz.outputs["Fac"], 0.34), 0.1)  # wobbly rim radius
    pool = _math(nt, "LESS_THAN", r, rim)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 40
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor.outputs["Color"], sep.inputs["Color"])
    near = _math(nt, "LESS_THAN", r, _math(nt, "ADD", rim, 0.1))
    dot = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", vor.outputs["Distance"], 0.12), _math(nt, "GREATER_THAN", sep.outputs["Red"], 0.55))
    mask = _math(nt, "MAXIMUM", pool, _math(nt, "MULTIPLY", dot, near))
    nt.links.new(mask, b.inputs["Alpha"])
    o = gt.plane("Blood", loc, size, m)
    o.rotation_euler.z = rot_z
    return o


def tumbler(loc, facing):
    """A heavy whisky tumbler: lathed glass (thick base, thin wall), empty, real refraction, and a
    UV-lit fingerprint on the side that faces `facing` (radians), drawn in the glass shader itself: a separate
    alpha-masked plane is seen through the refraction without its mask."""
    import bmesh
    prof = [(0.0, 0.0), (0.039, 0.0), (0.041, 0.004), (0.043, 0.092), (0.040, 0.092), (0.0375, 0.016), (0.0, 0.016)]
    me = bpy.data.meshes.new("Tumbler")
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in prof]
    for a, c in zip(vs, vs[1:]):
        bm.edges.new((a, c))
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new("WhiskyGlass", me)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    sc = g.modifiers.new("lathe", "SCREW")
    sc.axis, sc.steps, sc.render_steps, sc.use_merge_vertices, sc.use_smooth_shade = "Z", 64, 64, True, True
    sub = g.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1

    def clear(name, grey, trans, ior):
        m = gt.flat(name, grey, 0.0)
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs["Transmission Weight"].default_value = trans
        bs.inputs["IOR"].default_value = ior
        if hasattr(m, "use_raytrace_refraction"):
            m.use_raytrace_refraction = True
        return m

    gm = clear("M_Tumbler", 1.0, 1.0, 1.5)
    gm["clue"] = True  # keeps the blue print; the glass itself is colourless anyway
    nt = gm.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], xyz.inputs[0])
    ang = _math(nt, "ARCTAN2", xyz.outputs["Y"], xyz.outputs["X"])
    wr = nt.nodes.new("ShaderNodeMath")
    wr.operation = "WRAP"
    nt.links.new(_math(nt, "SUBTRACT", ang, facing), wr.inputs[0])
    wr.inputs[1].default_value, wr.inputs[2].default_value = math.pi, -math.pi
    px = _math(nt, "MULTIPLY", wr.outputs[0], 0.042)  # arc length around the wall
    py = _math(nt, "SUBTRACT", xyz.outputs["Z"], 0.05)
    d = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "POWER", _math(nt, "DIVIDE", px, 0.008), 2),
                                _math(nt, "POWER", _math(nt, "DIVIDE", py, 0.0105), 2)))
    oval = nt.nodes.new("ShaderNodeMapRange")
    oval.inputs["From Min"].default_value, oval.inputs["From Max"].default_value = 1.0, 0.75
    nt.links.new(d, oval.inputs["Value"])
    cv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(_math(nt, "DIVIDE", px, 0.02), cv.inputs["X"])
    nt.links.new(_math(nt, "DIVIDE", py, 0.02), cv.inputs["Y"])
    w = nt.nodes.new("ShaderNodeTexWave")  # arched, wandering ridges (a loop print), not a target
    w.wave_type, w.rings_direction = "RINGS", "SPHERICAL"
    w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = 2.4, 0.0
    w.inputs["Detail"].default_value, w.inputs["Detail Scale"].default_value = 3, 0.8
    warp = nt.nodes.new("ShaderNodeTexNoise")  # bend the rings into the loops and deltas of a real print
    warp.inputs["Scale"].default_value, warp.inputs["Detail"].default_value = 1.6, 2
    nt.links.new(cv.outputs[0], warp.inputs["Vector"])
    wv = nt.nodes.new("ShaderNodeVectorMath")
    wv.operation = "MULTIPLY_ADD"
    wv.inputs[1].default_value = (0.45, 0.45, 0.0)
    nt.links.new(warp.outputs["Color"], wv.inputs[0])
    nt.links.new(cv.outputs[0], wv.inputs[2])
    nt.links.new(wv.outputs[0], w.inputs["Vector"])
    ridge = nt.nodes.new("ShaderNodeMapRange")
    ridge.inputs["From Min"].default_value, ridge.inputs["From Max"].default_value = 0.45, 0.62
    nt.links.new(w.outputs["Fac"], ridge.inputs["Value"])
    k = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", ridge.outputs["Result"], oval.outputs["Result"]), 2.6)
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Emission Color"].default_value = (0.03, 0.42, 1.0, 1)
    nt.links.new(k, bs.inputs["Emission Strength"])
    gt.add_mat(g, gm)
    # empty: he finished the drink (a liquid surface refracted into a bright wedge)
    return g


def sheet_over(body_objs, center, along, length=1.55, width=1.15, drop=0.12):
    """Drape a sheet over the body with a short cloth simulation, then freeze it (applied): settled folds,
    identical in every frame of the shot."""
    body_objs = [*body_objs, bpy.data.objects["Floor"]]  # without the floor the sheet falls straight through
    for o in body_objs:
        o.modifiers.new("col", "COLLISION")
        o.collision.thickness_outer = 0.012
        o.collision.cloth_friction = 80  # a cotton sheet does not slide off a body
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=46, y_subdivisions=64, size=1, location=(center[0], center[1], center[2] + drop))
    s = bpy.context.object
    s.name = "Sheet"
    s.scale = (width, length, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)  # keep the origin over the body
    s.rotation_euler.z = along
    cl = s.modifiers.new("cloth", "CLOTH")
    cl.settings.quality = 8
    cl.settings.mass = 0.25
    cl.settings.tension_stiffness = cl.settings.compression_stiffness = 10
    cl.settings.bending_stiffness = 0.2
    cl.collision_settings.distance_min = 0.008
    cl.collision_settings.friction = 80
    cl.settings.air_damping = 3
    cl.point_cache.frame_start, cl.point_cache.frame_end = 1, 50
    sc = bpy.context.scene
    for f in range(1, 51):
        sc.frame_set(f)
    for o in sc.objects:
        o.select_set(False)
    s.select_set(True)
    bpy.context.view_layer.objects.active = s
    bpy.ops.object.modifier_apply(modifier="cloth")
    sc.frame_set(1)
    for o in body_objs:
        o.modifiers.remove(o.modifiers["col"])
    sol = s.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.004
    sub = s.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    bpy.ops.object.shade_smooth()
    gt.add_mat(s, gt.flat("M_Sheet", 0.55, 0.85))
    return s


def lamp_light(lamp_root, energy, head="geo_lamp-head"):
    """A point light just under the lamp's head, wherever the (grounded, scaled) model put it."""
    bpy.context.view_layer.update()
    for o in lamp_root.children_recursive:
        o.visible_shadow = False
    lo, hi = gt.bounds(child(lamp_root, head))
    h = (lo + hi) / 2
    gt.point((h.x, h.y, lo.z - 0.02), energy=energy, radius=0.04, name="DeskLampGlow")  # spill that fills the room
    return gt.spot((h.x, h.y, lo.z), (h.x, h.y, 0), energy=energy * 4, size=95, blend=0.6, radius=0.03, name="DeskLamp")


# ---------- sets ----------

def set_apt9b():
    gt.world(color=0.002, fog=0.02)
    room(6, 5, 3, "decrepit_wallpaper", "wood_floor_worn", wall_scale=0.8, window=(0.6, 1.6, 1.6, 1.8))
    gt.model("Rockingchair_01", loc=(-1.6, 0.9, 0), rot=(math.radians(82), 0, math.radians(30)))
    table = gt.model("wooden_table_02", loc=(1.7, 1.2, 0), rot=(0, 0, math.radians(8)))
    table_top = gt.bounds(table)[1].z
    gt.model("vintage_cabinet_01", loc=(-2.6, 2.0, 0), rot=(0, 0, math.radians(90)))
    lamp = gt.model("desk_lamp_arm_01", loc=(1.45, 1.35, table_top), scale=0.7)
    lamp_light(lamp, 40)
    # Elias on his back under a sheet, shoes showing; the pool spreads from under it
    yaw = math.radians(100)
    rig, _ = chars.make("elias", loc=(0.2, -0.2, 0), pose="callharvey3d_standingatattention")
    rig.rotation_euler = (math.radians(-90), 0, yaw)
    lo, hi = gt.bounds(rig)
    rig.location.z -= lo.z - 0.002
    lo, hi = gt.bounds(rig)
    c = (lo + hi) / 2
    head = (-math.sin(yaw), math.cos(yaw))  # body axis after the turn
    sheet_over([o for o in rig.children_recursive if o.type == "MESH"], (c.x + head[0] * 0.32, c.y + head[1] * 0.32, hi.z), yaw,
               length=1.75)  # covers the face; the shoes stay out
    blood_pool((c.x + 0.35, c.y - 0.25, 0.002), (1.1, 0.9), rot_z=0.5, seed=3.0)
    w = gt.model("vintage_pocket_watch", loc=(-0.6, -0.9, 0.0), rot=(math.radians(-90), 0, math.radians(20)))
    set_hands(w, child(w, "vintage_pocket_watch"), 10, 50)
    gt.model("fish_knife", loc=(0.95, -0.95, 0.0), rot=(math.radians(90), 0, math.radians(-30)))
    gx, gy, gz = 1.75, 1.0, table_top
    tumbler((gx, gy, gz), math.atan2(-0.35, -0.45))  # the print faces the insert_glass camera
    area((c.x + 0.6, c.y - 1.6, 1.8), (c.x, c.y, 0.1), 15, 1.5)  # soft top-side light so the sheet's folds read
    lightning([70, 150])
    return {"watch": (-0.6, -0.9, 0.01), "glass": (gx, gy, gz + 0.05), "body": (c.x, c.y, 0.2)}


def set_room(detective=False):
    """detective=True: the title shot (his chair, no fill: he is a silhouette against the lamp). Suspect shots have
    no foreground chair: it sat between the camera and every face."""
    gt.world(color=0.0015, fog=0.015)
    room(5, 5, 3.2, "concrete_wall_008", "concrete_floor_worn_001", wall_scale=0.6)
    gt.model("metal_office_desk", loc=(0, 0.3, 0), tint=0.4)  # pale paint clipped to pure white under the key
    gt.model("painted_wooden_chair_01", loc=(0, 1.15, 0), rot=(0, 0, 0), tint=CHAIR_TINT)  # chair faces -Y like the people
    if detective:
        gt.model("painted_wooden_chair_01", loc=(0, -0.7, 0), rot=(0, 0, math.pi), tint=CHAIR_TINT)
    lamp = gt.model("hanging_industrial_lamp", loc=(0, 0.3, 3.2), ground=False)
    key = gt.spot((0, 0.3, 2.35), (0, 0.3, 0), energy=350, size=70, blend=0.35, radius=0.03, name="TableKey")
    key.parent = lamp
    key.location = (0, 0, -1.15)  # below the shade: inside it the shade blocks the light
    key.rotation_euler = (0, 0, 0)
    for o in lamp.children_recursive:
        o.visible_shadow = False
    if not detective:
        area((0, -2.4, 2.6), (0, 1.0, 1.0), 28, 3.0)  # faint fill from the door side
        # hard key on the suspect's face from the lamp side: flat fill alone left faces grey and soft
        gt.spot((0.5, 0.2, 2.1), (0.0, 1.15, 1.25), energy=130, size=28, blend=0.5, radius=0.04, name="FaceKey")
        # crisp noir rim from behind the suspect so hair and dark suits separate cleanly from concrete
        gt.spot((-0.9, 2.1, 2.2), (0.0, 1.15, 1.35), energy=150, size=36, blend=0.5, radius=0.05, name="SuspectRim")
    else:
        # rim from behind the table: the silhouette keeps an edge on hat brim and shoulders
        gt.spot((0.3, 0.9, 2.3), (0, -0.7, 1.3), energy=360, size=34, blend=0.45, radius=0.03, name="Rim")
        area((0, -2.4, 2.6), (0, 1.0, 1.0), 14, 3.0)
    for f, a in ((1, 6), (48, -6), (96, 6), (144, -6), (192, 6)):  # a slow swing
        lamp.rotation_euler = (math.radians(a), 0, 0)
        lamp.keyframe_insert("rotation_euler", frame=f)
    gt.point((0, 0.3, 2.3), energy=8, radius=0.05, name="Bulb")
    return lamp


def set_lobby(lamp_on=True, dawn=False):
    gt.world(color=0.02 if dawn else 0.002, fog=0.02)
    room(8, 7, 3.6, "decrepit_wallpaper", "dirty_concrete", wall_scale=0.7)
    table = gt.model("wooden_table_02", loc=(1.8, 1.2, 0), rot=(0, 0, math.radians(90)))
    table_top = gt.bounds(table)[1].z
    gt.model("painted_wooden_chair_01", loc=(2.75, 1.2, 0), rot=(0, 0, math.radians(-90)), tint=CHAIR_TINT)
    lamp = gt.model("desk_lamp_arm_01", loc=(1.7, 0.9, table_top), rot=(0, 0, math.radians(200)), scale=0.7)
    clock = gt.model("wall_clock", loc=(1.8, 3.5, 2.4), ground=False)  # back flat on the back wall, face into the room
    set_hands(clock, child(clock, "wall_clock"), 10, 45)
    if lamp_on:
        lamp_light(lamp, 60)
    # the stairs up, stage left (they climb toward -Y)
    st = gt.pbr("M_Stairs", "concrete_floor_worn_001", scale=0.5)
    for i in range(10):
        gt.box(f"Step_{i}", (-2.6, 1.8 - i * 0.28, 0.09 + i * 0.18), (1.6, 0.3, 0.18 + i * 0.36), st)
    gt.spot((-0.6, -1.5, 3.4), (-2.5, 2.3, 1.0), energy=1200, size=45, blend=0.8, radius=0.1, name="StairKey")
    if dawn:
        area((0, -3.3, 2.2), (2.0, 1.2, 1.0), 110, 4.0)  # softer grey dawn ambient
        # hard raking dawn sun shaft across the porter desk for noir chiaroscuro contrast
        gt.spot((-1.2, -2.8, 3.1), (2.4, 1.2, 1.0), energy=1400, size=38, blend=0.35, radius=0.06, name="DawnShaft")


# ---------- shots ----------

def shot(name):
    fr = FRAMES[name]
    gt.reset(fr)
    if name == "apt9b":
        p = set_apt9b()
        gt.camera([(1, (-2.4, -2.3, 0.55), (0.0, 0.6, 0.3)), (fr, (-0.9, -1.7, 0.45), p["body"])], lens=28, shake=0.01)
    elif name == "insert_watch":
        p = set_apt9b()
        wx, wy, wz = p["watch"]
        gt.spot((wx - 0.4, wy - 0.5, 0.9), (wx, wy, wz), energy=60, size=25, blend=0.5, radius=0.02, name="WatchKey")
        gt.camera([(1, (wx - 0.1, wy - 0.17, 0.24), (wx, wy, wz)), (fr, (wx - 0.07, wy - 0.12, 0.17), (wx, wy, wz))],
                  lens=85, fstop=2.8, shake=0.002)
    elif name == "insert_glass":
        p = set_apt9b()
        gx, gy, gz = p["glass"]
        f = math.atan2(-0.35, -0.45)
        pr = bpy.data.objects.new("PrintFocus", None)  # focus on the print on the glass wall, not the glass centre
        bpy.context.scene.collection.objects.link(pr)
        pr.location = (gx + 0.044 * math.cos(f), gy + 0.044 * math.sin(f), gz)
        area((gx + 0.5, gy + 0.45, gz + 0.35), (gx, gy, gz), 7, 0.5)  # restrained rim-light so glass silhouette reads without washing out UV blue
        card = gt.plane("BackCard", (gx + 0.55, gy + 0.43, gz + 0.08), (0.5, 0.35), gt.flat("M_Card", 0.04, 0.92, emit=0.03),
                        rot=(math.pi / 2, 0, f + math.pi / 2))  # dark charcoal backdrop lets the neon blue UV print pop cleanly
        gt.camera([(1, (gx - 0.45, gy - 0.35, gz + 0.12), (gx, gy, gz)), (fr, (gx - 0.33, gy - 0.25, gz + 0.08), (gx, gy, gz))],
                  lens=85, fstop=4.0, focus=pr, shake=0.002)
    elif name.startswith("room_"):
        set_room(detective=name == "room_title")

        def close_up(rig, frm, to, lens=65):
            """Head-and-shoulders, focused on the face (wide shots left faces small and soft)."""
            fc = chars.face(rig)
            foc = bpy.data.objects.new("FaceFocus", None)
            bpy.context.scene.collection.objects.link(foc)
            foc.location = fc
            tgt = (fc.x, fc.y, fc.z - 0.14)
            gt.camera([(1, frm, tgt), (fr, to, tgt)], lens=lens, fstop=2.8, focus=foc, shake=0.004)

        if name in ("room_leon", "room_leon_broken"):
            broken = name.endswith("broken")
            rig, body = chars.make("leon", loc=(0, 1.15, 0), rot_z=0.0, pose="callharvey3d_sittingnatural")
            seat(rig, 0.47)
            if "FaceKey" in bpy.data.objects:
                fk = bpy.data.objects["FaceKey"]
                fk.location = (0.85, 0.35, 2.05)  # raking Rembrandt key: sculpted cheek shadow, zero blown forehead
                fk.data.energy = 82 if not broken else 105
                gt.aim(fk, (0.0, 1.15, 1.28))
            if broken:
                # anguished, head bowed 20 deg so his furrowed face and heavy eyes still read in the chiaroscuro
                chars.idle(rig, fr, seed=1, look=2.2, sob=True, bow=20.0, body=body, mood="broken")
                close_up(rig, (0.28, -1.25, 1.42), (0.16, -0.88, 1.36))
            else:
                chars.idle(rig, fr, seed=1, look=4.0, turn=(36, 92, -9.0), body=body, mood="nervous")
                close_up(rig, (0.3, -1.3, 1.32), (0.18, -1.02, 1.30))
        elif name == "room_vera":
            # angled closer to camera so both eyes and her poised turn toward the detective read clearly
            rig, body = chars.make("vera", loc=(0, 1.15, 0), rot_z=math.radians(18), pose="anrico_sitting02")
            seat(rig, 0.47)
            # relax the raised left arm and curl the hand/thumb cleanly below the desk edge
            if "upperarm01.L" in rig.pose.bones:
                rig.pose.bones["upperarm01.L"].rotation_euler.x += math.radians(30)
            if "lowerarm01.L" in rig.pose.bones:
                rig.pose.bones["lowerarm01.L"].rotation_euler.x += math.radians(42)
            if "wrist.L" in rig.pose.bones:
                rig.pose.bones["wrist.L"].rotation_euler.x += math.radians(28)
            for tb in ("thumb01.L", "thumb02.L", "thumb03.L"):
                if tb in rig.pose.bones:
                    rig.pose.bones[tb].rotation_euler.x += math.radians(35)
            if "FaceKey" in bpy.data.objects:
                bpy.data.objects["FaceKey"].data.energy = 88
            chars.idle(rig, fr, seed=2, look=5.0, nod=2.2, turn=(18, 64, 15.0), body=body, mood="guarded")
            close_up(rig, (-0.32, -1.22, 1.34), (-0.18, -1.0, 1.32))
        elif name == "room_ada":
            # hands behind her back: aim FaceKey + SuspectRim directly at her standing position (x=0.9, z=1.55)
            rig, body = chars.make("ada", loc=(0.9, 1.2, 0), rot_z=math.radians(22), pose="callharvey3d_standingatease")
            if "FaceKey" in bpy.data.objects:
                fk = bpy.data.objects["FaceKey"]
                fk.location = (1.60, 0.35, 2.15)  # dramatic side key: sculpted cheekbones, no hot forehead
                fk.data.energy = 96
                gt.aim(fk, (0.9, 1.2, 1.56))
            if "SuspectRim" in bpy.data.objects:
                sr = bpy.data.objects["SuspectRim"]
                sr.location = (0.15, 2.2, 2.35)
                sr.data.energy = 240
                gt.aim(sr, (0.9, 1.2, 1.58))
            chars.idle(rig, fr, seed=3, look=3.5, breathe=0.9, turn=(16, 58, -14.0), body=body, mood="cold")
            close_up(rig, (0.35, -0.95, 1.60), (0.52, -0.76, 1.62))
        else:  # room_title: the empty room, lamp swinging, detective's back in the foreground
            rig, body = chars.make("detective", loc=(0, -0.7, 0), rot_z=math.pi, pose="callharvey3d_sittingnatural")
            seat(rig, 0.47)
            chars.idle(rig, fr, seed=4, look=2.5, nod=1.2, turn=(22, 72, 7.0), body=body, mood="calm")
            gt.camera([(1, (0, -3.2, 1.5), (0, 0.8, 1.0)), (fr, (0, -2.7, 1.45), (0, 0.8, 1.0))], lens=32, shake=0.004)
    elif name == "lobby":
        set_lobby()
        rig, body = chars.make("vera", loc=(-2.6, 2.45, 0), rot_z=math.radians(-12), pose="sohh_standing1")
        # Vera glances back sharply toward the empty porter desk before slipping upstairs
        chars.idle(rig, fr, seed=5, look=8.0, nod=3.0, turn=(28, 86, -32.0), body=body, mood="guarded")
        # CCTV: high corner, slow drift
        gt.camera([(1, (3.6, -3.2, 3.3), (-0.9, 1.3, 0.8)), (fr, (3.6, -3.2, 3.3), (-0.6, 1.5, 0.8))], lens=22)
    elif name == "lobby_desk":
        set_lobby()
        gt.camera([(1, (0.6, -0.9, 1.5), (1.8, 1.1, 1.0)), (fr, (0.85, -0.5, 1.4), (1.8, 1.1, 1.0))], lens=35, fstop=2.8, shake=0.004)
    elif name == "lobby_leon":
        set_lobby(lamp_on=False, dawn=True)
        rig, body = chars.make("leon", loc=(2.75, 1.2, 0), rot_z=math.radians(-90), pose="callharvey3d_sittingnatural")
        seat(rig, 0.47)
        chars.idle(rig, fr, seed=6, look=4.5, turn=(28, 84, 16.0), body=body, mood="calm")
        gt.camera([(1, (-0.5, -2.4, 1.5), (2.2, 1.2, 1.0)), (fr, (0.0, -2.0, 1.45), (2.2, 1.2, 1.0))], lens=35, shake=0.004)
    elif name == "street_detective":
        import set_street
        set_street.build_street(fr)
        rig, body = chars.make("detective", loc=(-7.0, 6.45, 0.16), rot_z=math.radians(160), pose="callharvey3d_standingatease")
        chars.idle(rig, fr, seed=7, look=4.0, nod=2.2, turn=(24, 96, -16.0), body=body, mood="calm")
        gt.camera([(1, (-6.0, 3.3, 1.7), (-7.0, 6.45, 1.6)), (fr, (-4.0, -0.4, 4.0), (-7.0, 6.45, 1.4))], lens=32, fstop=4.0, shake=0.006)
    grade()
    # Warm depsgraph and EEVEE light state across frames 2->1 so frame 1 never drops scene lighting.
    sc = bpy.context.scene
    sc.frame_set(min(2, fr))
    bpy.context.view_layer.update()
    sc.frame_set(1)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    out, name = a[0], a[1]
    still = int(a[2]) if len(a) > 2 else None
    shot(name)
    gt.render(out, name, still)
