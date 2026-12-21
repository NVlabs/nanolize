#!/bin/bash
# The whole film from code: build the three shot files, lock them, render 360 frames, make the sound, cut the film.
#
#   BLENDER=/path/to/blender-4.5/blender FFMPEG=/path/to/ffmpeg GPUS="0 1 2 3" ./run_all.sh [build|lock|preview|render|sound|film|all]
#
# BLENDER  the blender executable of Blender 4.5 LTS (the film was made with 4.5.17); default: blender on PATH
# FFMPEG   ffmpeg with libx264 and aac; default: ffmpeg on PATH
# GPUS     CUDA device numbers to render on, one Blender process each at a time; default "0"
# PART     K/N renders only every N-th render session, starting at the K-th: for N machines that share this folder
#          (PART=1/2 on one, PART=2/2 on the other); default 1/1, everything
# MATCH    auto (default): a render session whose frames are not the film's own frames is started again, as long as
#          this machine shows that it can give them; 1: always, and sessions already rendered are checked too;
#          0: every session is rendered once and kept
# Rendering is the long part: about 12.5 hours on one H100 (54 s, 73 s and 233 s a frame for the three shots).
# Each step can be run on its own and again: render sessions whose frames are all there are skipped.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
BL=${BLENDER:-blender}
GPUS=${GPUS:-0}
PART=${PART:-1/1}
MATCH=${MATCH:-auto}
STEP=${1:-all}
cd "$HERE"
mkdir -p log frames

build() {      # scene/scene_s<n>.blend from the scene code (about 1 minute a shot; needs a CUDA GPU to be present)
  for s in S1 S2 S3; do
    "$BL" -b --factory-startup -t 8 -P scene/build.py -- --shot $s --save > log/build_$s.log 2>&1
    grep -E "^BUILD (saved|totals)|FAILED|error, stand-ins" log/build_$s.log || true
    grep -q "^BUILD saved" log/build_$s.log || { echo "build of $s failed: see log/build_$s.log" >&2; exit 1; }
  done
}

lock() {       # the delivered film's render settings, written into the saved files
  for s in S1 S2 S3; do
    f=scene/scene_$(echo $s | tr A-Z a-z).blend
    "$BL" -b --factory-startup --disable-autoexec $f -t 8 -P tools/lock.py -- $s > log/lock_$s.log 2>&1
    grep "^LOCK saved" log/lock_$s.log || { echo "lock of $s failed: see log/lock_$s.log" >&2; exit 1; }
  done
}

render() {     # frames/<id>.png : the film's 55 render sessions, each in a Blender process of its own, shared out over the GPUs
  # A session is one fresh process that renders its frames in the order in which the film's process rendered them
  # (reference/sessions.txt). With MATCH each frame is compared with the film's record of it (reference/frames): a
  # process that does not give the film's frames is ended at the first such frame and the session is started again,
  # with 12 threads and with 1, up to six times. Which of its states a render process lands in cannot be chosen
  # (VERIFIED.md, 4). A session that was interrupted is rendered again from its first frame.
  local k=${PART%/*} n=${PART#*/} claim m=0 j
  claim=$(mktemp -d log/claim.XXXXXX)
  same() {     # ID : the frame that is there agrees with the film's record of it
    local a b
    a=$(sed -n 's/.*"std": \([0-9.e-]*\).*/\1/p' "frames/$1.json" 2>/dev/null)
    b=$(sed -n 's/.*"std": \([0-9.e-]*\).*/\1/p' "reference/frames/$1.json" 2>/dev/null)
    awk -v a="$a" -v b="$b" 'BEGIN { d = a - b; if (d < 0) d = -d; exit !(a != "" && b != "" && d < 3e-5) }'
  }
  anysame() { local j; for j in frames/[0-9]*.json; do if [ -e "$j" ] && same "$(basename "$j" .json)"; then return 0; fi; done; return 1; }
  have() {     # SHOT FRAMES : every frame of the session is there (MATCH=1: and is the film's frame)
    local f id
    for f in ${2//,/ }; do
      id=$(printf '%04d' $((${1#S} * 1000 + f)))
      [ -e "frames/$id.json" ] || return 1
      [ "$MATCH" != 1 ] || same "$id" || return 1
    done
  }
  session() {  # GPU THREADS SHOT FRAMES LOG [match] : one process; 4 = a frame was not the film's frame
    CUDA_VISIBLE_DEVICES=$1 "$BL" -b --factory-startup -t "$2" --python-exit-code 1 -P tools/render.py -- \
        --shot "$3" --frames "$4" --out frames --force ${6:+--match reference/frames} >> "$5" 2>&1
  }
  worker() {   # GPU : takes the next session that nobody has taken
    local i=0 shot frames log rc t tries
    while read -r shot frames; do
      case $shot in S[0-9]) ;; *) continue ;; esac
      i=$((i + 1))
      [ $(((i - 1) % n)) -eq $((k - 1)) ] || continue
      mkdir "$claim/$i" 2>/dev/null || continue
      if have "$shot" "$frames"; then continue; fi
      log=log/render_$(printf '%02d' $i).log
      : > "$log"
      rc=4
      if [ "$MATCH" != 0 ]; then
        tries=0
        for t in 12 1 12 12 1 12; do
          [ "$MATCH" = 1 ] || [ ! -e "$claim/nomatch" ] || break
          session "$1" $t "$shot" "$frames" "$log" match && rc=0 || rc=$?
          [ $rc = 4 ] || break
          tries=$((tries + 1))
          # auto: two processes without the film's first frame and no frame of any session agrees: this machine does not
          if [ "$MATCH" != 1 ] && [ $tries -ge 2 ] && [ ! -e "$claim/matched" ] && ! anysame; then touch "$claim/nomatch"; fi
        done
        [ $rc != 0 ] || touch "$claim/matched"
        [ $rc != 4 ] || echo "session $i ($shot $frames)" >> "$claim.unmatched"
      fi
      if [ $rc = 4 ]; then session "$1" 12 "$shot" "$frames" "$log" && rc=0 || rc=$?; fi
      [ $rc = 0 ] || echo "session $i ($shot $frames) failed: see $log" >> "$claim.failed"
    done < reference/sessions.txt
  }
  for g in $GPUS; do worker "$g" & done
  wait
  for j in frames/[0-9]*.json; do if [ -e "$j" ] && same "$(basename "$j" .json)"; then m=$((m + 1)); fi; done
  echo "rendered: $(ls frames | grep -c '^[0-9]*\.json$') of 360 frames; $m agree with the film's own frames to the renderer's noise floor"
  if [ -e "$claim/nomatch" ]; then
    echo "this machine's renders do not agree with the film's frames to the noise floor (VERIFIED.md, 4.3): rendered without matching"
  elif [ -s "$claim.unmatched" ]; then
    echo "sessions that did not come out as the film's frames in six processes (kept as rendered):"; cat "$claim.unmatched"
  fi
  rm -f "$claim/matched" "$claim/nomatch" "$claim.unmatched"
  rmdir "$claim"/* "$claim" 2>/dev/null || true
  if [ -s "$claim.failed" ]; then cat "$claim.failed" >&2; exit 1; fi
}

preview() {    # a quick look before the long render: the middle frame of each shot, into preview/ (about 8 minutes on one H100)
  [ -s scene/scene_s1.blend ] && [ -s scene/scene_s2.blend ] && [ -s scene/scene_s3.blend ] || build
  lock
  for s in S1 S2 S3; do
    CUDA_VISIBLE_DEVICES=${GPUS%% *} "$BL" -b --factory-startup -t 12 --python-exit-code 1 -P tools/render.py -- \
        --shot $s --frames 60 --out preview > log/preview_$s.log 2>&1 || { echo "preview of $s failed: see log/preview_$s.log" >&2; exit 1; }
    grep "RENDER.*frame" log/preview_$s.log || true
  done
  ls -la preview/1060.png preview/2060.png preview/3060.png
}

sound() {      # sound/ambience.wav (15 s, 48 kHz stereo, 16 bit) with the Python that ships inside Blender (it has numpy)
  PY=${PYTHON:-$(ls -d "$(dirname "$(readlink -f "$(command -v "$BL")")")"/*/python/bin/python3* 2>/dev/null | head -1)}
  "$PY" sound/sound.py > log/sound.log 2>&1 || { echo "sound failed: see log/sound.log" >&2; exit 1; }
  ls -la sound/ambience.wav
}

film() { FFMPEG=${FFMPEG:-ffmpeg} ./film.sh frames sound/ambience.wav film; }

case $STEP in
  build|lock|preview|render|sound|film) $STEP ;;
  all) build; lock; render; sound; film ;;
  *) echo "unknown step $STEP" >&2; exit 2 ;;
esac
