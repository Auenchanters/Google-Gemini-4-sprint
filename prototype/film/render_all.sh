#!/bin/sh
# Render every film shot to out/<shot>/ and encode out/<shot>.mp4 (skips shots already encoded; delete an mp4 to redo it).
# Two Blender processes at a time. Then: the title-screen rain loop -> ../cutscenes/media/title_rain.mp4 (+ .jpg poster).
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
cd "$(dirname "$0")"
enc() { ffmpeg -y -loglevel error -framerate 24 -i "out/$1/f_%04d.png" -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart "out/$1.mp4" && echo "ok $1"; }
one() {
  s=$1
  [ -f "out/$s.mp4" ] && return
  rm -rf "out/$s"
  if [ "$s" = street_crane ]; then "$B" -b -P set_street.py -- "$PWD/out" > "out/$s.log" 2>&1 || echo "FAIL $s"
  elif [ "$s" = title_loop ]; then GT_LOOP=1 "$B" -b -P set_street.py -- "$PWD/out" > "out/$s.log" 2>&1 || echo "FAIL $s"
  else "$B" -b -P shots.py -- "$PWD/out" "$s" > "out/$s.log" 2>&1 || echo "FAIL $s"; fi
  enc "$s"
}
# two queues in parallel (split so both carry similar frame counts)
( for s in street_crane insert_watch room_leon room_ada lobby room_leon_broken lobby_leon; do one $s; done ) &
( for s in apt9b insert_glass room_vera room_title lobby_desk street_detective title_loop; do one $s; done ) &
wait
# seamless title loop: crossfade the last second into the first
if [ -f out/title_loop.mp4 ] && [ ! -f ../cutscenes/media/title_rain.mp4 ]; then
  ffmpeg -y -loglevel error -i out/title_loop.mp4 -filter_complex \
    "[0]split[a][b];[a]trim=1:6,setpts=PTS-STARTPTS[main];[b]trim=0:1,setpts=PTS-STARTPTS[head];[main][head]xfade=transition=fade:duration=1:offset=4,format=yuv420p" \
    -an -c:v libx264 -crf 23 -movflags +faststart ../cutscenes/media/title_rain.mp4 && echo "ok title_rain"
  ffmpeg -y -loglevel error -i out/title_loop/f_0040.png -q:v 4 ../cutscenes/media/title_rain.jpg
fi
