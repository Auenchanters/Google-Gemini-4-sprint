"""Shared Blender helpers for the Ground Truth films: render setup, PBR materials, Poly Haven models,
rain (falling streaks + ground splashes + ripples), cameras and lights.

Imported by the shot scripts (run: blender -b -P shot_x.py -- <out_dir> [still_frame]).
Noir rules (arjun988/blender-skills noir-style): motivated hard keys, negative fill, fog shafts,
wet ground mirror, monochrome grade. Only clues keep colour (blood red, UV blue).
"""

import math
import os
import pathlib
import random
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
PH = ROOT / "resources/downloads/polyhaven"
FPS = 24


def args():
    """(out_dir, still_frame or None) from the command line after `--`."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return (a[0] if a else str(ROOT / "prototype/film/out")), (int(a[1]) if len(a) > 1 else None)


def reset(frames, res=(1280, 720)):
    """Empty scene with EEVEE, filmic noir grade, motion blur and volumetrics."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.use_motion_blur = False  # wrapped rain drops would smear into full-height lines; drops are pre-stretched
    sc.render.motion_blur_shutter = 0.5
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.8
    ee = sc.eevee
    for k, v in (("taa_render_samples", 20), ("use_raytracing", True), ("volumetric_end", 120.0),
                 ("volumetric_tile_size", "4"), ("volumetric_samples", 64), ("volumetric_shadow_samples", 24),
                 ("volumetric_sample_distribution", 0.85), ("use_volumetric_shadows", True),
                 ("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 6)):
        if hasattr(ee, k):
            setattr(ee, k, v)
    if hasattr(ee, "ray_tracing_options"):
        ee.ray_tracing_options.resolution_scale = "2"
    return sc


def world(color=0.004, strength=1.0, fog=0.0, hdri=None, hdri_strength=0.15):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    if hdri:
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(next((PH / hdri).glob("*.hdr"))))
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = hdri_strength
    else:
        bg.inputs["Color"].default_value = (color, color, color * 1.1, 1)
        bg.inputs["Strength"].default_value = strength
    if fog:
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = fog
        vol.inputs["Anisotropy"].default_value = 0.6
        nt.links.new(vol.outputs[0], nt.nodes["World Output"].inputs["Volume"])


def pbr(name, tex, scale=1.0, wet=0.0, tint=1.0, disp=0.0):
    """Principled material from a Poly Haven texture folder; `wet` lowers roughness and darkens (puddles)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    folder = PH / tex
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    def img(pattern, non_color=True):
        f = next(iter(sorted(folder.glob(pattern))), None)
        if not f:
            return None
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(f))
        if non_color:
            n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    diff = img("*diff*", False)
    if diff:
        bw = nt.nodes.new("ShaderNodeRGBToBW")  # monochrome world: albedo as grey
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = tint * (1 - 0.45 * wet)
        nt.links.new(diff.outputs["Color"], bw.inputs["Color"])
        nt.links.new(bw.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    rough = img("*rough*")
    if rough:
        if wet:
            # puddles: a large noise mask pulls roughness toward a mirror
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 0.35
            noise.inputs["Detail"].default_value = 3
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.45, 0.6
            nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "FLOAT"
            nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
            nt.links.new(rough.outputs["Color"], mix.inputs["A"])
            mix.inputs["B"].default_value = 0.02
            lo = nt.nodes.new("ShaderNodeMath")
            lo.operation = "MULTIPLY"
            lo.inputs[1].default_value = 1 - 0.6 * wet
            nt.links.new(mix.outputs["Result"], lo.inputs[0])
            nt.links.new(lo.outputs[0], b.inputs["Roughness"])
        else:
            nt.links.new(rough.outputs["Color"], b.inputs["Roughness"])
    nor = img("*nor_gl*")
    if nor:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.8
        nt.links.new(nor.outputs["Color"], nm.inputs["Color"])
        if wet:  # rain ripples ride on the surface normal
            rip = nt.nodes.new("ShaderNodeTexNoise")
            rip.inputs["Scale"].default_value = 60
            rip.inputs["Detail"].default_value = 2
            rip.noise_dimensions = "4D"  # W only exists in 4D mode
            fc = rip.inputs["W"].driver_add("default_value")
            fc.driver.expression = "frame / 6"
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.08 * wet
            nt.links.new(rip.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
            nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        else:
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def window(name, strength, seed=0.0):
    """A lit window seen from outside: a room glow brighter toward the ceiling, venetian blinds lowered to a
    random height (per window, from Object Info random), curtain folds at the sides, glossy glass on top."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Emission Color"].default_value = (1, 0.97, 0.9, 1)
    tc, oi, xyz = N("ShaderNodeTexCoord"), N("ShaderNodeObjectInfo"), N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], xyz.inputs[0])
    x, y, rnd = xyz.outputs["X"], xyz.outputs["Y"], oi.outputs["Random"]

    def m_(op, a, b_=0.0):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b_)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def wave(vec_axis, scale, dist, lo, hi):
        w = N("ShaderNodeTexWave")
        w.wave_type, w.bands_direction = "BANDS", vec_axis
        w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = scale, dist
        L(tc.outputs["Generated"], w.inputs["Vector"])
        r = N("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi
        L(w.outputs["Fac"], r.inputs["Value"])
        return r.outputs["Result"]

    glow = m_("ADD", m_("MULTIPLY", y, 0.55), 0.45)
    # blinds hang from the top down to a random height; slats let light through in thin lines
    edge = m_("ADD", m_("MULTIPLY", rnd, 0.65), 0.25 + 0.02 * (seed % 3))
    below = m_("LESS_THAN", y, edge)
    slats = m_("ADD", m_("MULTIPLY", wave("Y", 16 + seed, 0.0, 0.3, 0.7), 0.45), 0.12)
    blind = m_("ADD", below, m_("MULTIPLY", m_("SUBTRACT", 1.0, below), slats))
    # curtains gathered at both sides
    side = m_("GREATER_THAN", m_("ABSOLUTE", m_("SUBTRACT", x, 0.5)), 0.3)
    folds = m_("ADD", m_("MULTIPLY", wave("X", 7, 3.0, 0.2, 0.8), 0.35), 0.1)
    curtain = m_("ADD", m_("SUBTRACT", 1.0, side), m_("MULTIPLY", side, folds))
    var = m_("ADD", m_("MULTIPLY", rnd, 0.7), 0.6)
    e = m_("MULTIPLY", m_("MULTIPLY", m_("MULTIPLY", glow, blind), m_("MULTIPLY", curtain, var)), strength)
    L(e, b.inputs["Emission Strength"])
    return m


def flat(name, grey=0.05, rough=0.5, metal=0.0, emit=0.0, color=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = color or (grey, grey, grey)
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def glass(name, rain=True):
    """Window glass; `rain` adds running droplets via an animated bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.02
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.45
    if rain:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1, 0.25, 1)  # stretched downward: running drops
        drv = mp.inputs["Location"].driver_add("default_value", 1)
        drv.driver.expression = "frame * 0.01"
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 40
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.2  # stronger turns the far windows into glitter
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def add_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def box(name, loc, size, mat=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.cube_project(cube_size=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    if mat:
        add_mat(o, mat)
    return o


def plane(name, loc, size, mat=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.cube_project(cube_size=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    if mat:
        add_mat(o, mat)
    return o


def model(asset, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, grey=True, ground=True, tint=1.0):
    """Append every object of a Poly Haven .blend; returns an empty parent placed at loc/rot.
    ground: rest the lowest vertex on loc z (asset origins are often mid-object: watch, knife, lamp clamp).
    tint: multiply the albedo (white-painted props blow out under a hard key)."""
    path = next((PH / asset).glob("*.blend"))
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.objects = list(src.objects)
    root = bpy.data.objects.new(f"{asset}_root", None)
    bpy.context.scene.collection.objects.link(root)
    for o in dst.objects:
        if o is None:
            continue
        bpy.context.scene.collection.objects.link(o)
        if o.parent is None:
            o.parent = root
        if o.type == "CURVE" or o.name.startswith(("wdg_", "hlp_")) or "wire" in o.name.lower():
            # Hide loose lamp cords and Poly Haven rig widget meshes so grounding rests on actual geometry.
            o.hide_render = True
    root.location, root.rotation_euler, root.scale = loc, rot, (scale,) * 3
    if grey:
        for o in dst.objects:
            for slot in getattr(o, "material_slots", []):
                if slot.material and slot.material.use_nodes:
                    desaturate(slot.material, tint)
    if ground:
        root.location.z += loc[2] - bounds(root)[0][2]
    return root


def bounds(root):
    """World-space (min, max) corners of every mesh under root (evaluated: modifiers and pose included)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in [root, *root.children_recursive]:
        if o.type == "MESH" and not o.hide_render:
            e = o.evaluated_get(dg)
            pts += [e.matrix_world @ v.co for v in e.to_mesh().vertices]
            e.to_mesh_clear()
    if not pts:
        loc = root.matrix_world.translation.copy()
        return loc, loc
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def _desaturate_tree(nt, tint=1.0, seen=None):
    """Recursively desaturate every Principled BSDF and node group (fixes MPFB ENHANCED_SSS skin)."""
    if nt is None:
        return
    if seen is None:
        seen = set()
    ptr = nt.as_pointer()
    if ptr in seen:
        return
    seen.add(ptr)
    for n in list(nt.nodes):
        if n.type == "GROUP" and n.node_tree:
            for inp in n.inputs:
                if inp.type == "RGBA" and not inp.is_linked:
                    c = inp.default_value
                    g = (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) * tint
                    inp.default_value = (g, g, g, c[3])
            _desaturate_tree(n.node_tree, tint, seen)
        elif n.type == "BSDF_PRINCIPLED":
            for sock_name in ("Base Color", "Specular Tint", "Coat Tint", "Sheen Tint", "Emission Color"):
                sock = n.inputs.get(sock_name)
                if sock is None:
                    continue
                k_val = tint if sock_name == "Base Color" else 1.0
                if sock.is_linked:
                    src = sock.links[0].from_socket
                    bw = nt.nodes.new("ShaderNodeRGBToBW")
                    nt.links.new(src, bw.inputs["Color"])
                    if k_val != 1.0:
                        k = nt.nodes.new("ShaderNodeMath")
                        k.operation, k.inputs[1].default_value = "MULTIPLY", k_val
                        nt.links.new(bw.outputs[0], k.inputs[0])
                        nt.links.new(k.outputs[0], sock)
                    else:
                        nt.links.new(bw.outputs[0], sock)
                else:
                    c = sock.default_value
                    g = (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) * k_val
                    sock.default_value = (g, g, g, c[3])
            # Neutralize chromatic subsurface scattering radius (unequal R>G>B creates warm/pink skin tint).
            sss_rad = n.inputs.get("Subsurface Radius")
            if sss_rad is not None:
                for lk in list(sss_rad.links):
                    nt.links.remove(lk)
                sss_rad.default_value = (0.35, 0.35, 0.35)


def desaturate(mat, tint=1.0):
    """Turn a material strictly grayscale (including inside MPFB skin node groups and SSS radii)."""
    if mat.get("grey") or mat.node_tree is None:
        return
    mat["grey"] = True
    _desaturate_tree(mat.node_tree, tint, set())


def sun(rot_deg, energy=0.4, angle=1.0, name="Moon"):
    """A hard, low key from one side (moon / sky glow) so textures read; negative fill elsewhere."""
    bpy.ops.object.light_add(type="SUN", rotation=tuple(math.radians(a) for a in rot_deg))
    l = bpy.context.object
    l.name = name
    l.data.energy = energy
    l.data.angle = math.radians(angle)
    return l


def spot(loc, target, energy=2000, size=40, blend=0.25, radius=0.05, name="Key"):
    bpy.ops.object.light_add(type="SPOT", location=loc)
    l = bpy.context.object
    l.name = name
    l.data.energy = energy
    l.data.spot_size = math.radians(size)
    l.data.spot_blend = blend
    l.data.shadow_soft_size = radius
    aim(l, target)
    return l


def point(loc, energy=100, radius=0.1, name="Practical"):
    bpy.ops.object.light_add(type="POINT", location=loc)
    l = bpy.context.object
    l.name = name
    l.data.energy = energy
    l.data.shadow_soft_size = radius
    return l


def aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(keys, lens=35, fstop=None, focus=None, name="CAM", shake=0.0):
    """keys = [(frame, (x,y,z), (tx,ty,tz))]; eased; optional handheld shake (radians)."""
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    tgt = bpy.data.objects.new(name + "_target", None)
    bpy.context.scene.collection.objects.link(tgt)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    for f, p, t in keys:
        cam.location, tgt.location = p, t
        cam.keyframe_insert("location", frame=f)
        tgt.keyframe_insert("location", frame=f)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_object = focus or tgt
    if shake:  # baked keys: Python-expression drivers are blocked in background renders (auto-run off)
        from mathutils import noise
        end = max(k[0] for k in keys)
        for f in range(1, end + 1, 2):
            tgt.delta_location = [noise.noise(Vector((f / 40.0, i * 7.1, 0))) * shake * 2 for i in range(3)]
            tgt.keyframe_insert("delta_location", frame=f)
    bpy.context.scene.camera = cam
    return cam


def _gn_rain(name, inst, count, box_min, box_max, speed, slant, seed, scale_pulse=None, jitter=None):
    """Geometry-nodes drops: random points in a box, z falls at `speed` and wraps (deterministic per frame).
    scale_pulse=(rate, duty): instead of falling, each point flashes for `duty` of its cycle (splashes)."""
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes.new
    L = ng.links.new
    out = N("NodeGroupOutput")
    pts = N("GeometryNodePoints")
    pts.inputs["Count"].default_value = count
    rnd = N("FunctionNodeRandomValue")
    rnd.data_type = "FLOAT_VECTOR"
    rnd.inputs["Min"].default_value = box_min
    rnd.inputs["Max"].default_value = box_max
    rnd.inputs["Seed"].default_value = seed
    L(rnd.outputs["Value"], pts.inputs["Position"])
    t = N("GeometryNodeInputSceneTime")
    pos = N("GeometryNodeInputPosition")
    sep = N("ShaderNodeSeparateXYZ")
    L(pos.outputs[0], sep.inputs[0])
    comb = N("ShaderNodeCombineXYZ")
    setp = N("GeometryNodeSetPosition")
    L(pts.outputs[0], setp.inputs["Geometry"])
    H = box_max[2] - box_min[2]

    def m(op, a, b):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    inst_node = N("GeometryNodeInstanceOnPoints")
    if scale_pulse is None:
        z = m("ADD", m("FLOORED_MODULO", m("SUBTRACT", m("SUBTRACT", sep.outputs["Z"], box_min[2]),
                                          m("MULTIPLY", t.outputs["Seconds"], speed)), H), box_min[2])
        x = m("ADD", sep.outputs["X"], m("MULTIPLY", z, slant))  # wind slant: higher drops sit further upwind
        L(x, comb.inputs["X"])
        L(sep.outputs["Y"], comb.inputs["Y"])
        L(z, comb.inputs["Z"])
        L(comb.outputs[0], setp.inputs["Position"])
    else:
        rate, duty = scale_pulse
        rid = N("FunctionNodeRandomValue")
        rid.data_type = "FLOAT"
        rid.inputs["Seed"].default_value = seed + 5
        phase = m("FRACT", m("ADD", m("MULTIPLY", t.outputs["Seconds"], rate), rid.outputs["Value"]), 0)
        on = m("LESS_THAN", phase, duty)
        grow = m("MULTIPLY", on, m("ADD", 0.4, m("DIVIDE", phase, duty)))
        L(grow, inst_node.inputs["Scale"])
    if jitter:  # per-drop random (width, width, length)
        rs = N("FunctionNodeRandomValue")
        rs.data_type = "FLOAT_VECTOR"
        rs.inputs["Min"].default_value, rs.inputs["Max"].default_value = jitter
        rs.inputs["Seed"].default_value = seed + 11
        L(rs.outputs["Value"], inst_node.inputs["Scale"])
    L(setp.outputs[0], inst_node.inputs["Points"])
    oi = N("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = inst
    L(oi.outputs["Geometry"], inst_node.inputs["Instance"])
    real = N("GeometryNodeRealizeInstances")
    L(inst_node.outputs[0], real.inputs[0])
    L(real.outputs[0], out.inputs[0])
    mod = ob.modifiers.new(name, "NODES")
    mod.node_group = ng
    return ob


def rain(area_center, area_size, height=14, count=9000, frames=200, drop_len=0.19, ground_z=0.0, splashes=True, seed=1):
    """Rain as real cameras see it: short streaks (9 m/s over a 1/48 s shutter = ~0.19 m), thin, clear water
    with no glow of their own, so they only flash where a light sits behind or beside them. Lengths and
    widths vary per drop. Splashes are tiny glossy crowns, not dots."""
    cx, cy, cz = area_center
    sx, sy = area_size
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.00068, depth=drop_len, location=(0, 0, -200),
                                        rotation=(0, math.radians(-4), 0))
    drop = bpy.context.object
    drop.name = "RainDrop"
    drop.location = (0, 0, 0)
    drop.hide_render = True  # the source mesh; the instances render
    # additive water: light passing through (translucent) and glints (glossy) over a fully transparent base, so a
    # drop can only ever add light. Lit by a lamp it shines; in the dark it disappears. Never a dark stick.
    m = bpy.data.materials.new("M_Rain")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr, tl, gl = (nt.nodes.new(t) for t in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfTranslucent", "ShaderNodeBsdfGlossy"))
    tl.inputs["Color"].default_value = (0.30, 0.31, 0.33, 1)
    gl.inputs["Color"].default_value = (0.20, 0.20, 0.22, 1)
    gl.inputs["Roughness"].default_value = 0.05
    a1, a2 = nt.nodes.new("ShaderNodeAddShader"), nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(tl.outputs[0], a1.inputs[0])
    nt.links.new(gl.outputs[0], a1.inputs[1])
    nt.links.new(tr.outputs[0], a2.inputs[0])
    nt.links.new(a1.outputs[0], a2.inputs[1])
    nt.links.new(a2.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.surface_render_method = "BLENDED"  # dithered transparency drops the additive part: drops vanish
    drop.data.materials.append(m)
    lo = (cx - sx / 2, cy - sy / 2, ground_z)
    hi = (cx + sx / 2, cy + sy / 2, ground_z + height)
    ob = _gn_rain("Rain", drop, count, lo, hi, speed=9.0, slant=0.07, seed=seed, jitter=((0.7, 0.7, 0.6), (1.4, 1.4, 1.3)))
    if splashes:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=4, radius=0.012, location=(0, 0, -200))
        sp = bpy.context.object
        sp.name = "SplashDrop"
        sp.location = (0, 0, 0)
        sp.scale = (1.6, 1.6, 0.5)
        bpy.ops.object.transform_apply(scale=True)
        sp.hide_render = True
        sp.data.materials.append(m)
        _gn_rain("Splashes", sp, int(count * 0.12), (lo[0], lo[1], ground_z + 0.005), (hi[0], hi[1], ground_z + 0.006),
                 0, 0, seed + 3, scale_pulse=(4.0, 0.1))
    return ob


def unlit_by(light, names=("Rain", "Splashes")):
    """Light linking: `light` skips the rain. Moonlight on rain is invisible in real night footage; only lamps
    behind or beside the drops should show them."""
    objs = [bpy.data.objects[n] for n in names if n in bpy.data.objects]
    coll = bpy.data.collections.new(light.name + "_skip")
    for o in objs:
        coll.objects.link(o)
    light.light_linking.receiver_collection = coll
    for co in coll.collection_objects:
        co.light_linking.link_state = "EXCLUDE"


def light_link_only(light, objs, volume_factor=0.0):
    """Restrict `light` strictly to `objs` (LGT-08/LGT-13) so character keys never splash circles on walls."""
    meshes = [o for o in objs if o is not None and o.type == "MESH"]
    if not meshes:
        return
    coll = bpy.data.collections.new(light.name + "_only")
    for o in meshes:
        if o.name not in coll.objects:
            coll.objects.link(o)
    light.light_linking.receiver_collection = coll
    for co in coll.collection_objects:
        co.light_linking.link_state = "INCLUDE"
    if hasattr(light.data, "volume_factor"):
        light.data.volume_factor = volume_factor


def character_meshes(root):
    """Return every renderable MESH object belonging to a character rig/body hierarchy."""
    if root is None:
        return []
    out = [o for o in [root, *root.children_recursive] if o.type == "MESH" and not o.hide_render]
    return out


def render(out, name, still=None):
    sc = bpy.context.scene
    os.makedirs(out, exist_ok=True)
    if still:
        sc.frame_set(still)
        sc.render.filepath = os.path.join(out, f"{name}_still_{still:04d}.png")
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(out, name, "f_")
        bpy.ops.render.render(animation=True)
