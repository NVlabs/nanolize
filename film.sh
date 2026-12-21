#!/bin/bash
# Cuts the film from the rendered frames and the sound, the way the production did.
#   ./film.sh [FRAMES_DIR] [SOUND.wav] [OUT_DIR]        defaults: frames  sound/ambience.wav  film
# 3 shots x 120 frames at 24 frames a second = 360 frames = 15.0 s. Picture: fade in 0.4 s, fade out 0.6 s,
# H.264 (4K at CRF 16, 1080p at CRF 20, scaled with Lanczos); sound: AAC 192 kbit/s.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FF=${FFMPEG:-ffmpeg}
FR=$(realpath "${1:-$HERE/frames}")
SND=$(realpath "${2:-$HERE/sound/ambience.wav}")
OUT=${3:-$HERE/film}
mkdir -p "$OUT/seq"
k=0
for g in 1 2 3; do
  for f in $(seq 1 120); do
    k=$((k + 1))
    src=$FR/$(printf %04d $((g * 1000 + f))).png
    [ -s "$src" ] || { echo "missing frame $src" >&2; exit 1; }
    ln -sfn "$src" "$OUT/seq/$(printf %06d $k).png"
  done
done
fade='fade=t=in:st=0:d=0.4,fade=t=out:st=14.400:d=0.6'
enc() {   # NAME FILTER CRF
  "$FF" -y -loglevel error -framerate 24 -i "$OUT/seq/%06d.png" -i "$SND" -vf "$2" \
        -c:v libx264 -preset medium -crf "$3" -pix_fmt yuv420p -af apad -c:a aac -b:a 192k -shortest \
        -movflags +faststart "$OUT/$1"
  echo "wrote $OUT/$1"
}
enc film_4k.mp4   "$fade,format=yuv420p" 16
enc film_1080.mp4 "scale=1920:-2:flags=lanczos,$fade,format=yuv420p" 20
