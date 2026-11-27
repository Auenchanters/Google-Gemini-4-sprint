"""Soundtracks for the Ground Truth films: narrator (Kokoro, offline), an original noir score on sampled
instruments (Lemo-Opuscar sampler: Salamander piano, VSCO 2 CE strings, muted trumpet), rain and thunder.

Run with the Lemo-Opuscar venv: .venv/Scripts/python.exe audio.py  ->  out/audio_<film>.wav
Timing (film lengths, cut points, lightning frames) comes from FILMS in assemble.py.
"""

import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

HERE = pathlib.Path(__file__).resolve().parent
LIB = HERE.parents[1] / "resources/skills/lemo-opuscar"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(HERE))
from core.audio import sampler as S  # noqa: E402
from assemble import FILMS, film_len  # noqa: E402

SR = 48000
OUT = HERE / "out"
VOICE = "bm_george"

NARRATION = {
    "intro": [(0.8, "This city never dries out. Tonight, it took a landlord."),
              (8.6, "Elias Crane. Stabbed in his own flat, on the ninth floor of the Halcyon."),
              (16.2, "His watch stopped at ten to eleven. Someone left a print on his glass."),
              (22.4, "Three people were near him tonight. Leon, the night porter."),
              (28.4, "Vera, the singer from flat six."),
              (32.3, "Ada, the lawyer who served his evictions."),
              (36.2, "Each one knows a piece. Each one is lying.")],
    "mid": [(0.6, "Twenty-two forty-five. Vera was never at the club."),
            (5.4, "And the porter's desk was empty.")],
    "win": [(0.6, "He went up to talk, he says. He came back down without the keys."),
            (8.6, "Case closed. The rain doesn't care.")],
    "loss": [(0.6, "No confession. No case."),
             (6.2, "By morning, the porter is back at his desk.")],
}


def voice():
    lines = [{"id": f"{f}_{i}", "text": t, "voice": VOICE, "speed": 0.9, "lang": "en-gb"}
             for f, ls in NARRATION.items() for i, (_, t) in enumerate(ls)]
    vdir = OUT / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "lines.json").write_text(json.dumps(lines), encoding="utf-8")
    subprocess.run([sys.executable, str(LIB / "core/tts/tts.py"), str(vdir / "lines.json"), str(vdir)], check=True)
    return vdir


def load(path):
    x, sr = sf.read(path, dtype="float32")
    if x.ndim == 2:
        x = x.mean(axis=1)
    if sr != SR:
        import soxr
        x = soxr.resample(x, sr, SR).astype(np.float32)
    return x


def add(buf, x, t, g=1.0):
    i = int(t * SR)
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * g


def rain_bed(n, rng):
    """Steady rain: pink-ish hiss plus thousands of tiny drop ticks (granular), and gutter rumble."""
    white = rng.standard_normal(n).astype(np.float32)
    hiss = sosfilt(butter(2, [700, 9000], "bandpass", fs=SR, output="sos"), white)
    gust = 0.8 + 0.2 * np.sin(2 * np.pi * 0.09 * np.arange(n) / SR)
    drops = np.zeros(n, np.float32)
    for i in rng.integers(0, n - 400, n // 60):
        f = rng.uniform(1800, 6500)
        k = np.arange(300) / SR
        drops[i:i + 300] += np.sin(2 * np.pi * f * k) * np.exp(-k * rng.uniform(250, 600)) * rng.uniform(0.05, 0.35)
    gutter = sosfilt(butter(2, [120, 500], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    return (0.06 * hiss * gust + 0.05 * drops + 0.03 * gutter).astype(np.float32)


def thunder(rng, dur=4.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    brown = np.cumsum(rng.standard_normal(n)).astype(np.float32)
    body = sosfilt(butter(2, 180, "lowpass", fs=SR, output="sos"), brown)
    body /= np.abs(body).max() + 1e-9
    crack = sosfilt(butter(2, [800, 5000], "bandpass", fs=SR, output="sos"), rng.standard_normal(n)) * np.exp(-t * 9)
    env = np.minimum(1, t / 0.05) * np.exp(-t * 0.9) * (1 + 0.4 * np.sin(2 * np.pi * 3 * t))
    return (0.9 * body * env + 0.25 * crack).astype(np.float32)


def score(name, dur):
    """Sparse noir cue in D minor: a held low string bed, a slow piano figure, muted trumpet on the turn."""
    ev = [(0.0, "contrabass", "D1", dur, .35, 0), (0.0, "cellos", "D2", dur, .3, -.2)]
    motif = ["D4", "F4", "A3", "C#4", "D4", "E4", "F4", "A3"]
    t, k = 1.5, 0
    while t < dur - 2:
        ev.append((t, "piano", motif[k % len(motif)], 2.5, .38, .1))
        t, k = t + (2.0 if k % 2 == 0 else 1.5), k + 1
    for c in FILMS[name]["cuts"]:  # a low piano hit on each cut
        ev.append((c, "piano", "D2", 3.0, .5, 0))
    if name == "intro":
        ev += [(36.0, "trumpet_mute", "A4", 1.6, .45, .2), (37.7, "trumpet_mute", "F4", 2.2, .4, .2)]
    if name == "win":
        ev += [(8.5, "vibraphone_bowed", n, 6, .5, 0) for n in ("D4", "F4", "A4", "E5")]
    if name in ("loss", "mid"):
        ev.append((dur - 4.5, "trumpet_mute", "D4", 3.5, .35, .2))
    mix = S.render(ev, dur=dur + 2)
    mix = S.room(mix, size=.6, mix=.25)
    return mix.mean(axis=1)[: int(dur * SR)]


def build(name, vdir):
    dur = film_len(name)
    n = int(dur * SR)
    rng = np.random.default_rng(len(name))
    out = np.zeros(n, np.float32)
    indoor = FILMS[name].get("indoor", [])
    bed = rain_bed(n, rng)
    for a, b in indoor:  # muffled through walls when we are inside
        i, j = int(a * SR), int(b * SR)
        bed[i:j] = sosfilt(butter(2, 900, "lowpass", fs=SR, output="sos"), bed[i:j]) * 0.6
    out += bed
    for t in FILMS[name].get("thunder", []):
        add(out, thunder(rng), t, 0.5)
    mus = score(name, dur)
    out[: len(mus)] += mus * 0.32
    for i, (t, _) in enumerate(NARRATION[name]):
        v = load(vdir / f"{name}_{i}.wav")
        v = v / (np.abs(v).max() + 1e-9) * 0.8
        # duck the music under the voice (clamped to output buffer length)
        a = int(t * SR)
        b = min(n, a + len(v))
        if b > a:
            mus_pad = np.pad(mus * 0.32, (0, max(0, n - len(mus))))[:n]
            out[a:b] -= mus_pad[a:b] * 0.5
        add(out, v, t, 1.0)
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.8 * SR), (n - np.arange(n)) / (1.2 * SR)))
    out *= fade
    out /= max(1e-6, np.abs(out).max()) / 0.9
    sf.write(OUT / f"audio_{name}.wav", out, SR, subtype="PCM_16")
    print("audio", name, f"{dur:.1f}s")


if __name__ == "__main__":
    vd = voice()
    for f in FILMS:
        build(f, vd)
