"""Original noir soundtrack, narration (Kokoro offline), rain bed, and hit SFX for Ground Truth demo.

Run with:
    resources/skills/lemo-opuscar/.venv/Scripts/python.exe pitch/demo/build_audio.py \
        --manifest pitch/demo/timeline_manifest.json --out pitch/demo/demo_audio_raw.wav
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIB = ROOT / "resources" / "skills" / "lemo-opuscar"
sys.path.insert(0, str(LIB))
from core.audio import sampler as S  # noqa: E402

SR = 48000
VOICE = "bm_george"


def _load_mono(path: pathlib.Path) -> np.ndarray:
    x, sr = sf.read(path, dtype="float32")
    if x.ndim == 2:
        x = x.mean(axis=1)
    if sr != SR:
        import soxr

        x = soxr.resample(x, sr, SR).astype(np.float32)
    return x


def _add_mono(buf: np.ndarray, x: np.ndarray, t: float, gain: float = 1.0) -> None:
    i = int(round(t * SR))
    if i >= len(buf) or i < 0:
        return
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i : i + n] += x[:n] * gain


def _rain_bed(n: int, rng: np.random.Generator) -> np.ndarray:
    """Synthesized granular rain + gutter wash (100% original, zero external sample licences)."""
    white = rng.standard_normal(n).astype(np.float32)
    hiss = sosfilt(butter(2, [700, 8500], "bandpass", fs=SR, output="sos"), white)
    gust = 0.82 + 0.18 * np.sin(2 * np.pi * 0.08 * np.arange(n) / SR)
    drops = np.zeros(n, np.float32)
    step = max(1, n // 75)
    for idx in rng.integers(0, max(1, n - 400), step):
        f = rng.uniform(1800, 6200)
        k = np.arange(300) / SR
        drops[idx : idx + 300] += (
            np.sin(2 * np.pi * f * k) * np.exp(-k * rng.uniform(260, 600)) * rng.uniform(0.05, 0.30)
        )
    gutter = sosfilt(butter(2, [110, 480], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    return (0.055 * hiss * gust + 0.045 * drops + 0.025 * gutter).astype(np.float32)


def _thunder(rng: np.random.Generator, dur: float = 4.2) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    brown = np.cumsum(rng.standard_normal(n)).astype(np.float32)
    body = sosfilt(butter(2, 165, "lowpass", fs=SR, output="sos"), brown)
    body /= np.abs(body).max() + 1e-9
    crack = (
        sosfilt(butter(2, [800, 4800], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
        * np.exp(-t * 9.5)
    )
    env = np.minimum(1.0, t / 0.05) * np.exp(-t * 0.95) * (1 + 0.35 * np.sin(2 * np.pi * 2.8 * t))
    return (0.85 * body * env + 0.24 * crack).astype(np.float32)


def _matter_hit(rng: np.random.Generator) -> np.ndarray:
    """Crisp noir sub-thump + metallic click for Checker matter-switch (EDG-05)."""
    dur = 0.55
    n = int(dur * SR)
    t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * (88.0 * np.exp(-t * 4.5) + 38.0) * t) * np.exp(-t * 8.5)
    click = (
        sosfilt(butter(2, [1400, 6500], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
        * np.exp(-t * 36.0)
    )
    return (0.75 * sub + 0.42 * click).astype(np.float32)


def _soft_tick(rng: np.random.Generator) -> np.ndarray:
    """Subtle typewriter/cut cue on wait-cuts and board pins."""
    n = int(0.14 * SR)
    t = np.arange(n) / SR
    burst = sosfilt(butter(2, [1100, 4200], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    return (0.35 * burst * np.exp(-t * 32.0)).astype(np.float32)


def _build_score(dur: float, cues: dict[str, float]) -> np.ndarray:
    """Original sparse D-minor noir cue on sampled contrabass, cellos, piano, muted trumpet & vibes."""
    ev: list[tuple[float, str, str, float, float, float]] = [
        (0.0, "contrabass", "D1", min(dur, 42.0), 0.30, 0.0),
        (0.0, "cellos", "D2", min(dur, 26.0), 0.24, -0.15),
    ]
    # Re-enter subtle string pedal across gameplay & architecture
    t_pad = 38.0
    while t_pad < dur - 14.0:
        span = min(28.0, dur - 8.0 - t_pad)
        ev.append((t_pad, "contrabass", "D1", span, 0.22, 0.0))
        ev.append((t_pad + 4.0, "cellos", "A1", max(6.0, span - 6.0), 0.16, 0.15))
        t_pad += 26.0

    # Sparse noir piano motif in D minor
    motif = ["D4", "F4", "A3", "C#4", "D4", "E4", "F4", "A3"]
    t, k = 1.6, 0
    while t < dur - 14.0:
        # Leave breathing silence around the Confession & end fade
        conf_t = cues.get("confession", 999.0)
        if abs(t - conf_t) > 2.2:
            ev.append((t, "piano", motif[k % len(motif)], 2.4, 0.28, 0.1))
        t += 3.2 if k % 2 == 0 else 2.6
        k += 1

    # Structural musical accents locked to our timeline clock!
    for key, note, vel in (
        ("title", "D2", 0.52),
        ("hook1", "D2", 0.44),
        ("hook2", "F2", 0.44),
        ("hook3", "A2", 0.46),
        ("live_start", "D2", 0.42),
        ("pin1_verdict", "D2", 0.50),
        ("pin2_verdict", "C#2", 0.50),
        ("arch", "D2", 0.42),
    ):
        if key in cues:
            ev.append((cues[key], "piano", note, 3.0, vel, 0.0))

    # Muted trumpet turn on "Everyone lies" hook
    if "hook3" in cues:
        ht = cues["hook3"]
        ev += [
            (ht + 0.3, "trumpet_mute", "A4", 1.5, 0.36, 0.2),
            (ht + 1.9, "trumpet_mute", "F4", 1.9, 0.32, 0.2),
        ]

    # Bowed vibraphone D-minor chord on the real Confession reveal and End Card
    for key in ("confession", "end_card"):
        if key in cues:
            ct = cues[key]
            for note in ("D4", "F4", "A4", "E5"):
                ev.append((ct + 0.2, "vibraphone_bowed", note, 6.2, 0.34, 0.0))

    mix = S.render(ev, dur=dur + 2.5)
    mix = S.room(mix, size=0.58, mix=0.26)
    return mix.mean(axis=1)[: int(round(dur * SR))].astype(np.float32)


def build_audio(manifest_path: pathlib.Path, out_wav: pathlib.Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dur = float(manifest["total_duration_s"])
    cues: dict[str, float] = manifest.get("cues", {})
    narr_lines: list[dict[str, object]] = manifest.get("narration", [])

    # 1. Synthesize offline Kokoro voiceover lines (with persistent text-hash cache)
    vdir = out_wav.parents[1] / "_voice_cache"
    vdir.mkdir(parents=True, exist_ok=True)
    to_gen = []
    wav_for_id: dict[str, pathlib.Path] = {}
    for item in narr_lines:
        txt = str(item["text"])
        spd = float(item.get("speed", 0.96))
        h = hashlib.sha1(f"{VOICE}|{spd:.2f}|{txt}".encode("utf-8")).hexdigest()[:12]
        cid = f"line_{h}"
        wav_p = vdir / f"{cid}.wav"
        wav_for_id[str(item["id"])] = wav_p
        if not wav_p.is_file():
            to_gen.append({"id": cid, "text": txt, "voice": VOICE, "speed": spd, "lang": "en-gb"})
    if to_gen:
        print(f"[audio] Synthesizing {len(to_gen)} Kokoro lines...", flush=True)
        lines_json = vdir / "lines.json"
        lines_json.write_text(json.dumps(to_gen, indent=2), encoding="utf-8")
        subprocess.run(
            [sys.executable, str(LIB / "core" / "tts" / "tts.py"), str(lines_json), str(vdir)],
            check=True,
        )
    else:
        print("[audio] Reusing all cached Kokoro voice lines", flush=True)

    n = int(round(dur * SR))
    rng = np.random.default_rng(409)

    # 2. Rain bed (exterior bright on cold open, gently muffled indoors, fades on calm end card)
    rain = _rain_bed(n, rng)
    indoor_start = int(round(cues.get("hook1", 12.0) * SR))
    muffled = sosfilt(butter(2, 950, "lowpass", fs=SR, output="sos"), rain[indoor_start:]) * 0.42
    rain[indoor_start:] = muffled

    # 3. Music score
    mus = _build_score(dur, cues) * 0.34

    # 4. SFX (distant thunder on cold open, crisp matter-switch hit, subtle wait-cut ticks)
    sfx = np.zeros(n, np.float32)
    _add_mono(sfx, _thunder(rng), 0.7, 0.38)
    if "xray" in cues:
        _add_mono(sfx, _matter_hit(rng), cues["xray"], 0.62)
        _add_mono(sfx, _soft_tick(rng), cues["xray"] + 1.68, 0.45)
    for wt in manifest.get("wait_cut_times", []):
        _add_mono(sfx, _soft_tick(rng), float(wt), 0.25)

    # 5. Voiceover + smooth ducking envelope for music & rain
    voice_bus = np.zeros(n, np.float32)
    duck = np.ones(n, np.float32)
    pad_samples = int(0.18 * SR)
    for item in narr_lines:
        t0 = float(item["start_s"])
        max_end = float(item.get("max_end_s", dur - 0.5))
        wav_path = wav_for_id[str(item["id"])]
        v = _load_mono(wav_path)
        # Trim trailing silence gently & clamp so two lines never collide!
        peak = float(np.abs(v).max()) + 1e-9
        v = (v / peak) * 0.82
        max_len = max(1, int(round((max_end - t0) * SR)))
        if len(v) > max_len:
            fade_tail = np.linspace(1.0, 0.0, min(int(0.08 * SR), max_len), dtype=np.float32)
            v = v[:max_len].copy()
            v[-len(fade_tail) :] *= fade_tail
        _add_mono(voice_bus, v, t0, 1.0)
        a = max(0, int(round(t0 * SR)) - pad_samples)
        b = min(n, int(round(t0 * SR)) + len(v) + pad_samples)
        duck[a:b] = np.minimum(duck[a:b], 0.48)

    # Smooth ducking curve with moving average (~120 ms)
    win = int(0.12 * SR)
    kernel = np.ones(win, np.float32) / win
    duck_smooth = np.convolve(duck, kernel, mode="same")

    mono = (rain * 0.62 + mus) * duck_smooth + sfx + voice_bus

    # Gentle stereo width (center voice, subtle stereo decorrelation on ambient rain/music)
    delay_samples = int(0.008 * SR)
    amb = (rain * 0.62 + mus) * duck_smooth
    left = amb + sfx + voice_bus
    right = np.roll(amb, delay_samples) * 0.96 + sfx + voice_bus

    # Clean fade-in (0.6 s) and calm end fade-out (2.2 s)
    fade_in = np.minimum(1.0, np.arange(n, dtype=np.float32) / (0.6 * SR))
    fade_out = np.minimum(1.0, (n - np.arange(n, dtype=np.float32)) / (2.2 * SR))
    env = fade_in * fade_out
    stereo = np.stack([left * env, right * env], axis=-1)

    peak = float(np.abs(stereo).max()) + 1e-9
    stereo = stereo / peak * 0.88
    sf.write(out_wav, stereo, SR, subtype="PCM_16")
    print(f"[audio] Wrote {out_wav} ({dur:.2f}s, 48kHz stereo)", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args()
    build_audio(args.manifest, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
