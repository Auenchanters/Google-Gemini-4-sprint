"""Cut the rendered shots into the four films, add titles, mux the soundtrack, copy into the game.

Run: python assemble.py   (after render_all.sh and audio.py)  ->  ../cutscenes/media/film_<name>.mp4
"""

import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
MEDIA = HERE.parent / "cutscenes/media"
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"
FPS = 24

# shot, seconds (= frames / 24), "rev" plays it backwards; texts: (start, end, text, size, y)
FILMS = {
    "intro": {"shots": [("street_crane", 8), ("apt9b", 8), ("insert_watch", 3), ("insert_glass", 3), ("room_leon", 6),
                        ("room_vera", 4), ("room_ada", 4), ("room_title", 4)],
              "texts": [(36.6, 40.0, "GROUND TRUTH", 120, "(h-text_h)/2")],
              "thunder": [8 + 70 / 24, 8 + 150 / 24], "indoor": [(8, 40)]},
    "mid": {"shots": [("lobby", 6), ("lobby_desk", 4)],
            "texts": [(0.0, 6.0, "LOBBY CAM 2   22\\:45", 28, "40")], "indoor": [(0, 10)]},
    "win": {"shots": [("room_leon_broken", 7), ("street_crane", 8, "rev")],
            "texts": [(11.0, 15.0, "CASE CLOSED", 110, "(h-text_h)/2")], "indoor": [(0, 7)]},
    "loss": {"shots": [("street_detective", 6), ("lobby_leon", 5)],
             "texts": [(7.5, 11.0, "CASE GONE COLD", 100, "(h-text_h)/2")], "indoor": [(6, 11)]},
}
for f in FILMS.values():
    f["cuts"] = [sum(s[1] for s in f["shots"][:i]) for i in range(1, len(f["shots"]))]


def film_len(name):
    return float(sum(s[1] for s in FILMS[name]["shots"]))


def assemble(name):
    f = FILMS[name]
    args, parts = [], []
    for i, s in enumerate(f["shots"]):
        args += ["-i", str(OUT / f"{s[0]}.mp4")]
        rev = ",reverse" if len(s) > 2 and s[2] == "rev" else ""
        parts.append(f"[{i}:v]trim=duration={s[1]},setpts=PTS-STARTPTS{rev},fps={FPS},scale=1280:720,setsar=1[v{i}]")
    n = len(f["shots"])
    chain = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[cat]"
    last = "cat"
    for k, (a, b, text, size, y) in enumerate(f["texts"]):
        chain += (f";[{last}]drawtext=fontfile='{FONT}':text='{text}':fontsize={size}:fontcolor=white@0.92:"
                  f"x=(w-text_w)/2:y={y}:enable='between(t,{a},{b})':alpha='min(1,(t-{a})/0.6)'[t{k}]")
        last = f"t{k}"
    dur = film_len(name)
    chain += f";[{last}]fade=t=in:st=0:d=0.6,fade=t=out:st={dur - 0.8}:d=0.8,format=yuv420p[vout]"
    audio = OUT / f"audio_{name}.wav"
    args += ["-i", str(audio)]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", chain, "-map", "[vout]", "-map", f"{n}:a",
           "-c:v", "libx264", "-crf", "21", "-preset", "slow", "-c:a", "aac", "-b:a", "160k",
           "-af", "loudnorm=I=-16:TP=-1.5", "-t", str(dur), "-movflags", "+faststart",
           str(MEDIA / f"film_{name}.mp4")]
    subprocess.run(cmd, check=True)
    print("film", name, f"{dur:.0f}s")


if __name__ == "__main__":
    for name in sys.argv[1:] or FILMS:
        assemble(name)
