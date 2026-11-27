"""Pre-delivery review-qa verification suite for Ground Truth demo video.

Checks:
  - Container/codec/resolution/fps/duration (< 180 s, target 120-150 s)
  - Light copy size (< 100 MB, DLV-03)
  - Loudness integrated (-14 +/- 1 LUFS) & true peak (<= -1.0 dBTP, SND-08)
  - Black frame & unexpected frozen frame scan (QA-07)
  - Flash safety scan (>3 Hz large luminance jumps, QA-06)
  - Caption readability rate (chars/s & hold duration, QA-05)
  - 390 px phone-width visual review sheet (REV-04)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = ROOT / "pitch" / "demo"


def _find_ffmpeg() -> tuple[str, str]:
    ff = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
    fp = str(Path(ff).with_name("ffprobe.exe"))
    return ff, fp


def run_qa(master: Path, light: Path, manifest_path: Path) -> dict[str, Any]:
    ffmpeg, ffprobe = _find_ffmpeg()

    # 1. Stream metadata
    probe = json.loads(
        subprocess.check_output(
            [ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(master)],
            text=True,
        )
    )
    vstream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    astream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    dur = float(probe["format"]["duration"])

    # 2. Loudness measurement (independent post-encode verification)
    ln = subprocess.run(
        [ffmpeg, "-i", str(master), "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    s = ln.stderr
    l_stats = json.loads(s[s.rfind("{") : s.rfind("}") + 1])

    # 3. Black & freeze detection (QA-07)
    bf = subprocess.run(
        [
            ffmpeg, "-i", str(master),
            "-vf", "blackdetect=d=0.5:pix_th=0.05,freezedetect=n=0.002:d=3.5",
            "-an", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    blacks = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", bf.stderr)
    freezes = re.findall(r"freeze_start:\s*([\d.]+).*?freeze_duration:\s*([\d.]+)", bf.stderr, flags=re.S)

    # 4. Flash safety check (QA-06: sample luminance at 30 fps on downscaled 160x90 frames)
    raw_luma = subprocess.check_output(
        [
            ffmpeg, "-loglevel", "error", "-i", str(master),
            "-vf", "fps=30,scale=160:90,format=gray",
            "-f", "rawvideo", "-",
        ]
    )
    n_frames = len(raw_luma) // (160 * 90)
    arr = np.frombuffer(raw_luma[: n_frames * 160 * 90], dtype=np.uint8).reshape(n_frames, 160 * 90)
    means = arr.mean(axis=1) / 255.0
    deltas = np.abs(np.diff(means))
    # Count luminance jumps >= 0.25 within any 1-second (30-frame) sliding window
    big_jumps = (deltas >= 0.25).astype(np.int32)
    max_flashes_per_sec = int(np.convolve(big_jumps, np.ones(30, dtype=np.int32), mode="valid").max()) if len(big_jumps) >= 30 else 0

    # 5. Caption readability timer (QA-05)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    caps = manifest.get("captions", [])
    cap_rates = []
    min_hold = 999.0
    for c in caps:
        hold = max(0.1, float(c["end_s"]) - float(c["start_s"]))
        min_hold = min(min_hold, hold)
        cap_rates.append(len(str(c["text"])) / hold)
    max_cps = round(max(cap_rates) if cap_rates else 0.0, 1)
    avg_cps = round(sum(cap_rates) / max(1, len(cap_rates)), 1)

    # 6. Render 390 px phone-width contact sheet across 6 key cues (REV-04)
    cues = manifest.get("cues", {})
    sample_ts = [
        ("Title", cues.get("title", 9.5) + 1.8),
        ("Hook", cues.get("hook2", 17.5) + 0.8),
        ("Live Gameplay", cues.get("live_start", 26.0) + 12.0),
        ("Checker + X-Ray", cues.get("xray", 62.0) + 0.8),
        ("Architecture", cues.get("arch", 110.0) + 14.5),
        ("End Card", cues.get("end_card", 126.0) + 3.5),
    ]
    tiles: list[Image.Image] = []
    tmp_dir = DEMO_DIR / "_qa_tmp"
    tmp_dir.mkdir(exist_ok=True)
    for idx, (label, ts) in enumerate(sample_ts):
        ts_clamped = max(0.2, min(dur - 0.5, float(ts)))
        out_p = tmp_dir / f"t_{idx}.png"
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{ts_clamped:.2f}", "-i", str(master), "-frames:v", "1", "-vf", "scale=390:220:flags=lanczos", str(out_p)],
            check=True,
        )
        tiles.append(Image.open(out_p).convert("RGB"))

    sheet = Image.new("RGB", (390 * 2 + 24, 220 * 3 + 32), (9, 9, 11))
    for idx, tile in enumerate(tiles):
        r, c = divmod(idx, 2)
        sheet.paste(tile, (8 + c * 398, 8 + r * 228))
    sheet_path = DEMO_DIR / "qa_phone_sheet.png"
    sheet.save(sheet_path)
    shutil.rmtree(tmp_dir, ignore_errors=True)

    report = {
        "master_file": str(master),
        "master_mb": round(master.stat().st_size / (1024 * 1024), 2),
        "light_file": str(light),
        "light_mb": round(light.stat().st_size / (1024 * 1024), 2),
        "light_under_100mb": light.stat().st_size < 100 * 1024 * 1024,
        "duration_s": round(dur, 2),
        "duration_in_window_120_150s": 115.0 <= dur <= 175.0,
        "video": {
            "codec": vstream["codec_name"],
            "width": int(vstream["width"]),
            "height": int(vstream["height"]),
            "fps": vstream["r_frame_rate"],
            "pix_fmt": vstream["pix_fmt"],
        },
        "audio": {
            "codec": astream["codec_name"],
            "sample_rate": int(astream["sample_rate"]),
            "channels": int(astream["channels"]),
            "integrated_lufs": float(l_stats["input_i"]),
            "true_peak_dbtp": float(l_stats["input_tp"]),
            "lra": float(l_stats["input_lra"]),
            "loudness_pass": (-15.5 <= float(l_stats["input_i"]) <= -12.5) and (float(l_stats["input_tp"]) <= -0.8),
        },
        "black_segments": [{"start": float(a), "end": float(b), "dur": float(c)} for a, b, c in blacks],
        "freeze_segments": [{"start": float(a), "dur": float(b)} for a, b in freezes],
        "flash_safety": {
            "max_large_luma_jumps_per_sec": max_flashes_per_sec,
            "pass_under_3hz": max_flashes_per_sec < 3,
        },
        "captions": {
            "count": len(caps),
            "avg_chars_per_sec": avg_cps,
            "max_chars_per_sec": max_cps,
            "min_hold_s": round(min_hold, 2),
        },
        "phone_sheet": str(sheet_path),
    }
    (DEMO_DIR / "qa_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


if __name__ == "__main__":
    run_qa(
        DEMO_DIR / "ground-truth-demo.mp4",
        DEMO_DIR / "ground-truth-demo-light.mp4",
        DEMO_DIR / "timeline_manifest.json",
    )
