#!/bin/sh
# QC contact sheets: one frame per second of every rendered shot -> out/qc/<shot>.png (see QC.md).
cd "$(dirname "$0")/out" || exit 1
mkdir -p qc
for f in *.mp4; do
  s="${f%.mp4}"
  ffmpeg -y -loglevel error -i "$f" -vf "select='not(mod(n\,24))',scale=640:-1,tile=4x2" -frames:v 1 "qc/$s.png" && echo "qc/$s.png"
done
