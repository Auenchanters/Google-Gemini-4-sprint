"""Mix one soundtrack per cutscene from scenes.js: a synthesized bed plus earshot bank sounds.

Run with the earshot venv's Python (needs numpy, scipy, soundfile, the `earshot` CLI on disk):
    python mix.py
Writes media/<scene>.mp3. Timing comes from scenes.js, the same file the player reads.
Sound palette follows Lemo-Opuscar's Visual Investigation style: a low D bed, a pendulum tick
every 0.5 s, shutters for photos, keystrokes for typed cards, one deep thump for the body.
"""

import json
import pathlib
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

HERE = pathlib.Path(__file__).parent
EARSHOT = pathlib.Path.home() / "Desktop/Project/Aero/_resources/.venv-earshot/Scripts/earshot.exe"
CACHE = HERE / ".sfx"
SR = 48000
TYPE_CPS = 30  # typed cards: characters per second; must match TYPE_CPS in cutscene.js

KIND_SFX = {  # what each storyboard item sounds like when it cuts in
    "photo": ("shutter/film", 0.55),
    "circle": ("swish/soft", 0.25),
    "title": ("knock/desk", 0.6),
    "badge": ("mallet/marimba", 0.35),
    "link": ("swipe/paper", 0.2),
    "tag": ("pro_typing_key/soft", 0.3),
}


def load_scenes():
    text = (HERE / "scenes.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):].rstrip().rstrip(";"))


def bank(sound_id):
    """Render a bank sound once (cached) and return it as mono float32."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / (sound_id.replace("/", "__") + ".wav")
    if not path.exists():
        subprocess.run([str(EARSHOT), "sfx", "render", sound_id, "-o", str(path)], check=True, capture_output=True)
    data, sr = sf.read(path, dtype="float32")
    assert sr == SR, f"{sound_id}: {sr} Hz"
    return data.mean(axis=1) if data.ndim == 2 else data


def place(track, clip, t, gain):
    i = int(t * SR)
    if i >= len(track):
        return
    n = min(len(clip), len(track) - i)
    track[i:i + n] += clip[:n] * gain


def bed(seconds, seed):
    """Rain hiss + low D drone + distant rumble, faded in and out."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    hiss = sosfilt(butter(2, [900, 7000], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    gust = 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t + rng.uniform(0, 6))
    rumble = sosfilt(butter(2, 160, "lowpass", fs=SR, output="sos"), rng.standard_normal(n)) * 2.5
    drone = sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f, a in ((36.71, 0.5), (73.42, 0.35), (110.0, 0.12), (73.6, 0.2)))
    drone *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.07 * t)
    mix = 0.05 * hiss * gust + 0.03 * rumble + 0.05 * drone
    fade = np.minimum(1, np.minimum(t / 1.5, (seconds - t) / 1.0))
    return (mix * fade).astype(np.float32)


def mix_scene(name, scene):
    total = sum(s["dur"] for s in scene["shots"])
    track = bed(total + 0.5, seed=len(name))
    tick = bank("tap/table")
    for k in range(int(total / 0.5)):  # the pendulum: one tick per half second, accent every 4
        place(track, tick, k * 0.5, 0.12 if k % 4 else 0.2)
    drips = bank("drip/drop")
    rng = np.random.default_rng(7)
    for t in np.sort(rng.uniform(0, total, int(total * 0.6))):
        place(track, drips, t, rng.uniform(0.03, 0.08))
    key = bank("typing_key/light")
    t0 = 0.0
    for shot in scene["shots"]:
        for item in shot.get("items", []):
            at = t0 + item["at"]
            sid, gain = (item["sfx"], 0.8) if "sfx" in item else KIND_SFX.get(item["kind"], (None, 0))
            if sid:
                place(track, bank(sid), at, gain)
            if item["kind"] == "card":
                for c in range(0, len(item["text"]), 2):
                    place(track, key, at + c / TYPE_CPS, rng.uniform(0.18, 0.3))
        for at, sid in shot.get("sfx", []):
            place(track, bank(sid), t0 + at, 0.7)
        t0 += shot["dur"]
    track /= max(1e-6, np.abs(track).max()) / 0.89  # peak about -1 dBFS
    wav = CACHE / f"{name}.wav"
    sf.write(wav, track, SR, subtype="PCM_16")
    out = HERE / "media" / f"{name}.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-b:a", "96k", str(out)], check=True)
    return out, total


if __name__ == "__main__":
    scenes = load_scenes()
    for name in sys.argv[1:] or scenes:
        out, total = mix_scene(name, scenes[name])
        print(f"{out.name}: {total:.1f} s")
