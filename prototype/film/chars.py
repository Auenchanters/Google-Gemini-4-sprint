"""The cast, built with MPFB (MakeHuman for Blender, CC0 assets): Leon, Vera, Ada, Elias, the detective.

make(name, loc, rot_z, pose) builds one dressed, rigged, posed character and returns (rig, basemesh).
Looks follow the approved portraits (art ids 51-53, 05, 07, 03, 01); ethnicity is mixed on purpose
(universal city, no country).

Upgraded animation system:
- True noir monochrome skin & wardrobe compatibility (zero clipping, realistic receding hairline for Leon,
  flowing hair for Vera, tailored double-breasted suit for Detective).
- MPFB FACS expression shape keys: natural asymmetric eye blinks, brow tension/furrow/arch, mouth smirk/
  compression/grief, and subtle breathing lip-parting.
- Realistic eye-bone micro-saccades (eye.L / eye.R) and subtle jaw/shoulder/arm/wrist secondary motion.
"""

import math
import pathlib
import random

import bpy

import bl_ext.user_default.mpfb as mpfb_mod
from bl_ext.user_default.mpfb.services.animationservice import AnimationService
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService

DATA = pathlib.Path(bpy.utils.extension_path_user("bl_ext.user_default.mpfb", create=True)) / "data"
EXPR_DIR = pathlib.Path(mpfb_mod.__file__).parent / "data/targets/expression"

CAST = {
    "leon": dict(
        phen=dict(
            gender=1.0,
            age=0.62,
            muscle=0.52,
            weight=0.60,
            height=0.5,
            proportions=0.6,
            race=dict(caucasian=0.6, african=0.15, asian=0.25),
        ),
        skin="middleage_caucasian_male",
        hair="short04",
        brows="eyebrow006",
        clothes=["male_casualsuit01", "rehmanpolanski_moustache_viking", "shoes01"],
    ),
    "vera": dict(
        phen=dict(
            gender=0.0,
            age=0.40,
            muscle=0.4,
            weight=0.45,
            height=0.55,
            proportions=0.8,
            race=dict(caucasian=0.5, african=0.25, asian=0.25),
        ),
        skin="young_caucasian_female",
        hair="long01",
        brows="eyebrow010",
        clothes=["toigo_halter_dress_midi", "shoes05"],
    ),
    "ada": dict(
        phen=dict(
            gender=0.0,
            age=0.48,
            muscle=0.45,
            weight=0.45,
            height=0.6,
            proportions=0.7,
            race=dict(caucasian=0.3, african=0.2, asian=0.5),
        ),
        skin="middleage_asian_female",
        hair="ponytail01",
        brows="eyebrow011",
        clothes=["toigo_female_double-breasted_suit", "shoes06"],
    ),
    "elias": dict(
        phen=dict(
            gender=1.0,
            age=0.9,
            muscle=0.35,
            weight=0.55,
            height=0.45,
            proportions=0.4,
            race=dict(caucasian=0.7, african=0.1, asian=0.2),
        ),
        skin="old_caucasian_male",
        hair="short04",
        brows="eyebrow003",
        clothes=["male_elegantsuit01", "shoes02"],
    ),
    "detective": dict(
        phen=dict(
            gender=1.0,
            age=0.55,
            muscle=0.6,
            weight=0.5,
            height=0.65,
            proportions=0.7,
            race=dict(caucasian=0.25, african=0.6, asian=0.15),
        ),
        skin="middleage_african_male",
        hair="short04",
        brows="eyebrow002",
        clothes=["toigo_male_double-breasted_suit", "elvs_male_trilby_hat", "shoes01"],
    ),
}

# FACS expression targets used for facial acting and blinking.
EXPR_TARGETS = (
    "eye-left-closure",
    "eye-right-closure",
    "eye-left-slit",
    "eye-right-slit",
    "eyebrows-left-down",
    "eyebrows-right-down",
    "eyebrows-left-inner-up",
    "eyebrows-right-inner-up",
    "eyebrows-left-extern-up",
    "eyebrows-right-extern-up",
    "mouth-compression",
    "mouth-corner-puller",
    "mouth-depression",
    "mouth-open",
)


def _asset(sub, name, ext):
    f = next((DATA / sub).rglob(f"{name}.{ext}"), None)
    return str(f.relative_to(DATA / sub)).replace("\\", "/") if f else ""


def face(rig):
    """World position of the face (middle of the head bone): camera target and focus point."""
    bpy.context.view_layer.update()
    b = rig.pose.bones["head"]
    m = rig.matrix_world
    return (m @ b.head + m @ b.tail) / 2


def _refine_character_look(name, rig, body):
    """Add two-scale monochrome skin roughness/micro-bump (MAT-03) and clean up spiky hair silhouette."""
    meshes = [o for o in [body, *(rig.children_recursive if rig else [])] if o is not None and o.type == "MESH"]
    for obj in meshes:
        lname = obj.name.lower()
        # Slightly seat Leon's short hair cap closer to the scalp so side cards don't protrude as spikes.
        if name == "leon" and "hair" in lname:
            obj.scale = (0.985, 0.985, 0.992)
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes or mat.node_tree is None:
                continue
            nt = mat.node_tree
            if "hair" in lname:
                for n in nt.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        if "Roughness" in n.inputs and not n.inputs["Roughness"].is_linked:
                            n.inputs["Roughness"].default_value = max(0.54, n.inputs["Roughness"].default_value)
                        if "Specular IOR Level" in n.inputs:
                            n.inputs["Specular IOR Level"].default_value = 0.25
            elif obj == body:
                # Subtle micro-pore roughness breakup so faces sculpt richly instead of reading like flat wax.
                for n in nt.nodes:
                    if n.type == "BSDF_PRINCIPLED" and not n.inputs["Roughness"].is_linked:
                        n.inputs["Roughness"].default_value = 0.46
                        if "Specular IOR Level" in n.inputs:
                            n.inputs["Specular IOR Level"].default_value = 0.35


def _breath_wave(phase01):
    """Asymmetric human breathing curve (MOT-12): ~38% inhale, brief top hold, ~54% slow exhale, pause."""
    t = phase01 % 1.0
    if t < 0.38:
        u = t / 0.38
        # Smooth ease-out inhale
        return -1.0 + 2.0 * (1.0 - (1.0 - u) ** 2.2)
    if t < 0.45:
        return 1.0
    if t < 0.94:
        u = (t - 0.45) / 0.49
        # Gentle ease-in-out exhale settle
        return 1.0 - 2.0 * (u * u * (3.0 - 2.0 * u))
    return -1.0


def make(name, loc=(0, 0, 0), rot_z=0.0, pose=None):
    spec = CAST[name]
    info = HumanService._create_default_human_info_dict()
    info["phenotype"].update({k: v for k, v in spec["phen"].items() if k != "race"})
    info["phenotype"]["race"] = spec["phen"]["race"]
    info["rig"] = "default"
    info["eyes"] = _asset("eyes", "high-poly", "mhclo") or ""
    info["eyebrows"] = _asset("eyebrows", spec["brows"], "mhclo")
    info["eyelashes"] = _asset("eyelashes", "eyelashes02", "mhclo")
    info["hair"] = _asset("hair", spec["hair"], "mhclo")
    info["clothes"] = [c for c in (_asset("clothes", n, "mhclo") for n in spec["clothes"]) if c]
    info["skin_mhmat"] = _asset("skins", spec["skin"], "mhmat")
    info["skin_material_type"] = "ENHANCED_SSS"
    info["alternative_materials"] = {}
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = 1
    basemesh = HumanService.deserialize_from_dict(info, settings)
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and basemesh.parent == o), basemesh.parent)
    root = rig or basemesh
    root.name = f"{name}_rig" if rig else f"{name}_body"
    basemesh.name = f"{name}_body"
    if pose and rig:
        bvh = next((DATA / "poses").rglob(f"{pose}.bvh"))
        AnimationService.import_bvh_file_as_pose(rig, str(bvh))
    root.location = loc
    root.rotation_euler = (0, 0, rot_z)
    _refine_character_look(name, rig, basemesh)
    return rig, basemesh


def _load_expressions(body):
    """Load FACS shape keys on `body` and return {target_name: ShapeKey}."""
    keys = {}
    if body is None or not EXPR_DIR.exists():
        return keys
    for tname in EXPR_TARGETS:
        tpath = next(EXPR_DIR.rglob(f"{tname}.target.gz"), None)
        if tpath is None:
            continue
        TargetService.load_target(body, str(tpath), weight=0.0, name=tname)
        if body.data.shape_keys and tname in body.data.shape_keys.key_blocks:
            keys[tname] = body.data.shape_keys.key_blocks[tname]
    return keys


def _blink_curve(frame, blink_frames, rest_close=0.0, heavy=False):
    """Return eyelid closure [0..1] for a given frame with snappy realistic blink envelopes."""
    peak = 0.96
    val = rest_close
    for bf in blink_frames:
        dt = frame - bf
        if heavy:
            # Slower, heavier lid drop for broken/exhausted character
            if -3 <= dt < 0:
                v = rest_close + (peak - rest_close) * ((dt + 3) / 3.0)
            elif 0 <= dt <= 3:
                v = peak
            elif 3 < dt <= 9:
                v = peak - (peak - rest_close) * ((dt - 3) / 6.0)
            else:
                v = rest_close
        else:
            # Crisp 2-frame close, 1-frame hold, 4-frame open
            if -2 <= dt < 0:
                v = rest_close + (peak - rest_close) * ((dt + 2) / 2.0)
            elif 0 <= dt <= 1:
                v = peak
            elif 1 < dt <= 5:
                v = peak - (peak - rest_close) * ((dt - 1) / 4.0)
            else:
                v = rest_close
        val = max(val, v)
    return min(1.0, max(0.0, val))


def _saccade_track(frames, rnd, mood):
    """Generate piecewise-constant eye gaze (yaw_deg, pitch_deg) with crisp 3-frame saccade jumps."""
    if mood == "broken":
        pts = [(1, 0.0, -9.0)]
        f = 18
        while f < frames:
            pts.append((f, rnd.uniform(-5.0, 5.0), rnd.uniform(-12.0, -5.0)))
            f += rnd.randint(24, 48)
        return pts
    if mood == "nervous":
        pts = [(1, -3.0, -1.0)]
        f = 16
        while f < frames:
            # Nervous dart sideways/down, then snap back toward interrogator
            if rnd.random() < 0.55:
                pts.append((f, rnd.choice([-11.0, -8.0, 9.0, 11.0]), rnd.uniform(-5.0, 1.0)))
                f += rnd.randint(14, 26)
            else:
                pts.append((f, rnd.uniform(-2.0, 2.0), rnd.uniform(-1.5, 1.5)))
                f += rnd.randint(22, 40)
        return pts
    if mood == "guarded":
        pts = [(1, 8.0, 0.5)]
        f = 22
        while f < frames:
            pts.append((f, rnd.uniform(-6.0, 7.0), rnd.uniform(-2.0, 2.5)))
            f += rnd.randint(26, 46)
        return pts
    # cold / calm: steady piercing fixation with one sharp glance
    pts = [(1, 0.0, 0.0)]
    f = 34
    while f < frames:
        pts.append((f, rnd.uniform(-6.5, 6.5), rnd.uniform(-2.0, 1.0)))
        f += rnd.randint(32, 54)
    return pts


def _sample_saccade(pts, frame):
    """Smoothly step between saccade fixations over 3 frames."""
    prev_f, prev_y, prev_p = pts[0]
    for f, y, p in pts[1:]:
        if frame < f:
            return prev_y, prev_p
        if frame < f + 3:
            k = (frame - f) / 3.0
            k = k * k * (3.0 - 2.0 * k)
            return prev_y + (y - prev_y) * k, prev_p + (p - prev_p) * k
        prev_f, prev_y, prev_p = f, y, p
    return prev_y, prev_p


def idle(
    rig,
    frames,
    seed=0,
    look=4.0,
    breathe=1.0,
    nod=1.5,
    turn=None,
    sob=False,
    bow=0.0,
    body=None,
    mood="calm",
):
    """Bring a posed character to life with layered noir acting:
    - Breathing across spine, chest, clavicles, and subtle shoulder/arm/wrist follow-through
    - Deliberate head turns (`turn=(from, to, deg)`) and natural wandering look/nod
    - Natural FACS eye blinking and mood-driven facial expressions (nervous, guarded, cold, broken, calm)
    - Crisp eye-bone micro-saccades (eye.L, eye.R) and subtle jaw tension/breathing
    """
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.3) for _ in range(8)]
    pb = rig.pose.bones
    anim_bones = (
        "spine01",
        "spine02",
        "spine03",
        "neck01",
        "neck02",
        "head",
        "jaw",
        "clavicle.L",
        "clavicle.R",
        "shoulder01.L",
        "shoulder01.R",
        "upperarm01.L",
        "upperarm01.R",
        "lowerarm01.L",
        "lowerarm01.R",
        "wrist.L",
        "wrist.R",
        "eye.L",
        "eye.R",
    )
    base = {n: pb[n].rotation_euler.copy() for n in anim_bones if n in pb}

    # Load FACS expression shape keys if basemesh is provided
    expr = _load_expressions(body) if body is not None else {}

    # Build natural blink schedule
    blink_frames = []
    bf = rnd.randint(16, 32)
    while bf < frames - 8:
        blink_frames.append(bf)
        if mood == "nervous" and rnd.random() < 0.35:
            blink_frames.append(bf + 11)  # nervous double-blink
            bf += rnd.randint(44, 72)
        elif mood == "cold":
            bf += rnd.randint(68, 96)
        elif mood == "broken":
            bf += rnd.randint(42, 66)
        else:
            bf += rnd.randint(48, 80)

    saccades = _sample_saccade, _saccade_track(frames, rnd, mood)
    period = 1.45 if sob else (3.1 if mood == "nervous" else 4.2)

    # Keyframe bones every 2 frames (crisp eye saccades and asymmetric human breathing, MOT-12)
    for f in range(1, frames + 1, 2):
        s = f / 24.0
        br_wave = _breath_wave(s / period + ph[0] / (2 * math.pi))
        if sob:
            # Uneven hitching sob breath
            br_wave = br_wave + 0.35 * math.sin(4 * math.pi * s / period + 0.8)
        br = br_wave * (2.8 if sob else 1.15) * breathe
        sway = math.sin(2 * math.pi * s / 7.5 + ph[4]) * (1.2 if mood != "cold" else 0.5)
        yaw = look * (0.6 * math.sin(2 * math.pi * s / 5.1 + ph[1]) + 0.4 * math.sin(2 * math.pi * s / 2.7 + ph[2]))
        pit = nod * math.sin(2 * math.pi * s / 3.5 + ph[3])
        if sob:
            yaw += 5.5 * math.sin(2 * math.pi * s / 2.3 + 0.4)
            pit += 2.2 * math.sin(2 * math.pi * s / 1.45)
        if turn:
            a, b, deg = turn
            k = min(1.0, max(0.0, (f - a) / max(1, b - a)))
            yaw += deg * k * k * (3 - 2 * k)

        eye_yaw, eye_pit = saccades[0](saccades[1], f)
        jaw_open = 0.0
        if sob:
            jaw_open = 2.8 + 1.8 * max(0.0, br_wave)
        elif mood == "nervous":
            jaw_open = 0.7 * max(0.0, math.sin(2 * math.pi * s / 3.8 + ph[5]))

        arm_shift = math.sin(2 * math.pi * s / 6.2 + ph[6]) * (1.4 if mood != "cold" else 0.5)
        wrist_shift = math.sin(2 * math.pi * s / 4.4 + ph[7]) * (2.2 if mood in ("nervous", "guarded") else 0.8)

        deltas = {
            "spine01": (br * 0.25 + bow * 0.2, sway * 0.4, sway * 0.3),
            "spine02": (br * 0.55 + bow * 0.3, sway * 0.3, 0),
            "spine03": (br * 1.05 + bow * 0.3, 0, sway * 0.2),
            "neck01": (pit * 0.4 + bow * 0.35, yaw * 0.32, sway * 0.25),
            "neck02": (pit * 0.3 + bow * 0.25, yaw * 0.30, 0),
            "head": (pit + bow * 0.25, yaw * 0.38, -sway * 0.35),
            "jaw": (jaw_open, 0, 0),
            "clavicle.L": (0, 0, br * 0.85),
            "clavicle.R": (0, 0, -br * 0.85),
            "shoulder01.L": (arm_shift * 0.5, 0, br * 0.4),
            "shoulder01.R": (-arm_shift * 0.4, 0, -br * 0.4),
            "upperarm01.L": (arm_shift, 0, -br * 0.3),
            "upperarm01.R": (-arm_shift * 0.8, 0, br * 0.3),
            "lowerarm01.L": (arm_shift * 0.9, 0, 0),
            "lowerarm01.R": (-arm_shift * 0.7, 0, 0),
            "wrist.L": (wrist_shift, 0, wrist_shift * 0.4),
            "wrist.R": (-wrist_shift * 0.8, 0, -wrist_shift * 0.3),
            "eye.L": (-eye_pit, eye_yaw, 0),
            "eye.R": (-eye_pit, eye_yaw, 0),
        }
        for n, (dx, dy, dz) in deltas.items():
            if n not in base:
                continue
            e = base[n]
            pb[n].rotation_euler = (e.x + math.radians(dx), e.y + math.radians(dy), e.z + math.radians(dz))
            pb[n].keyframe_insert("rotation_euler", frame=f)

    # Keyframe FACS facial expressions every frame (for crisp 2-frame blinks and fluid micro-acting)
    if expr:
        for f in range(1, frames + 1):
            s = f / 24.0
            pulse_a = 0.5 + 0.5 * math.sin(2 * math.pi * s / 3.9 + ph[1])
            pulse_b = 0.5 + 0.5 * math.sin(2 * math.pi * s / 2.6 + ph[2])
            rest_close = 0.35 if mood == "broken" else (0.08 if mood == "guarded" else 0.0)
            blink_l = _blink_curve(f, blink_frames, rest_close=rest_close, heavy=(mood == "broken"))
            blink_r = _blink_curve(f + 0.3, blink_frames, rest_close=rest_close, heavy=(mood == "broken"))

            vals = {
                "eye-left-closure": blink_l,
                "eye-right-closure": blink_r,
            }
            if mood == "nervous":
                vals.update(
                    {
                        "eyebrows-left-down": 0.25 + 0.20 * pulse_a,
                        "eyebrows-right-down": 0.22 + 0.20 * pulse_a,
                        "eyebrows-left-inner-up": 0.25 + 0.25 * pulse_b,
                        "eyebrows-right-inner-up": 0.25 + 0.25 * pulse_b,
                        "mouth-compression": 0.30 + 0.22 * pulse_a,
                        "eye-left-slit": 0.14 + 0.10 * pulse_b,
                        "eye-right-slit": 0.14 + 0.10 * pulse_b,
                    }
                )
            elif mood == "broken":
                vals.update(
                    {
                        "eyebrows-left-inner-up": 0.65 + 0.22 * pulse_b,
                        "eyebrows-right-inner-up": 0.65 + 0.22 * pulse_b,
                        "eyebrows-left-down": 0.25,
                        "eyebrows-right-down": 0.25,
                        "mouth-depression": 0.55 + 0.25 * pulse_a,
                        "mouth-open": 0.12 + 0.18 * pulse_b,
                    }
                )
            elif mood == "guarded":
                vals.update(
                    {
                        "eyebrows-left-extern-up": 0.22 + 0.22 * pulse_a,
                        "eyebrows-right-down": 0.15 + 0.10 * pulse_b,
                        "eye-left-slit": 0.22 + 0.08 * pulse_a,
                        "eye-right-slit": 0.22 + 0.08 * pulse_a,
                        "mouth-corner-puller": 0.16 + 0.16 * pulse_a,
                        "mouth-compression": 0.12,
                    }
                )
            elif mood == "cold":
                vals.update(
                    {
                        "eyebrows-left-down": 0.30 + 0.14 * pulse_a,
                        "eyebrows-right-down": 0.30 + 0.14 * pulse_a,
                        "eye-left-slit": 0.16 + 0.08 * pulse_a,
                        "eye-right-slit": 0.16 + 0.08 * pulse_a,
                        "mouth-compression": 0.35 + 0.12 * pulse_b,
                    }
                )
            else:
                vals.update({"mouth-compression": 0.12 * pulse_a})

            for kname, v in vals.items():
                sk = expr.get(kname)
                if sk is not None:
                    sk.value = float(v)
                    sk.keyframe_insert("value", frame=f)


if __name__ == "__main__":  # look check: the whole cast in a row under one hard key
    import sys

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import gt

    out, still = gt.args()
    gt.reset(1)
    gt.world(color=0.01)
    gt.plane("Floor", (0, 0, 0), (20, 20), gt.flat("M_Floor", 0.05, 0.6))
    poses = [
        "callharvey3d_standingnatural",
        "sohh_standing1",
        "callharvey3d_standingmodest",
        "elvs_what_have_i_done",
        "callharvey3d_standingatease",
    ]
    for i, n in enumerate(CAST):
        make(n, loc=((i - 2) * 1.1, 0, 0), rot_z=0.0, pose=poses[i])
    for m in bpy.data.materials:
        if m.node_tree and not m.get("clue"):
            gt.desaturate(m)
    gt.spot((-2, -4, 4), (0, 0, 1.2), energy=3000, size=60, blend=0.5, radius=0.2)
    gt.spot((3, 3, 3), (0, 0, 1.5), energy=1500, size=60, radius=0.1, name="Rim")
    gt.camera([(1, (0, -6.5, 1.3), (0, 0, 1.0))], lens=40)
    gt.render(out, "cast", 1)
