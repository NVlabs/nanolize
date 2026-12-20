#!/bin/sh
# Render the film: `./render.sh [width]`. The picture is `width` by half of it (64 by 32 unless a
# width is named; a multiple of four), two scenes of 24 frames at 24 frames a second and a score of
# the same two seconds. The film is out/film-<width>.mp4; build/ and out/ hold what the render makes.
set -eu
cd "$(dirname "$0")"
W=${1:-64}; H=$((W / 2))
FFMPEG=${FFMPEG:-ffmpeg}
mkdir -p build out
cc -O2 -o build/scene_a src/scene_a.c -lm
cc -O2 -o build/scene_b src/scene_b.c -lm
# One thread and the exact conversion of the colours: the same film from the same frames on every machine.
ENC="-sws_flags accurate_rnd+bitexact -c:v libx264 -preset medium -threads 1 -crf 15 -pix_fmt yuv420p -x264-params keyint=24:bframes=2"
# A scene's frames go to the encoder through a pipe, and the shell answers for the last program of a
# pipe alone: a scene program that fails leaves a note, and the render fails with it.
scene() {
  if [ -e "out/$1.failed" ]; then rm -f "out/$1.failed"; fi
  { "./build/scene_$1" "$W" "$H" "$2" 24 || echo "$?" > "out/$1.failed"; } |
    "$FFMPEG" -nostdin -v error -y -f rawvideo -pix_fmt rgb24 -s "${W}x${H}" -framerate 24 -i pipe:0 $ENC "out/$1.mp4"
  if [ -e "out/$1.failed" ]; then
    echo "render.sh: scene_$1 failed with status $(cat "out/$1.failed")" >&2
    exit 1
  fi
}
scene a 0
scene b 24
python3 tools/score.py out/score.wav
printf "file 'a.mp4'\nfile 'b.mp4'\n" > out/list.txt
"$FFMPEG" -nostdin -v error -y -f concat -safe 0 -i out/list.txt -i out/score.wav -c:v copy -c:a aac -b:a 128k -shortest "out/film-$W.mp4"
