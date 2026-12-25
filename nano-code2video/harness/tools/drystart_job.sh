#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 24
#SBATCH --mem=48G
#SBATCH -t 100
#SBATCH -J c2v-dry
# (The account, the partitions and the folder of this log are this site's: submit with tools/job.sh, which reads them
# from the site file; the log is JOB_LOGS/dry-JOBID.out unless `-o FILE` is given. The result folder follows the tree.
# By hand: `sbatch -A ACCOUNT -p PARTITIONS -o FILE tools/drystart_job.sh ...`, the line that `tools/job.sh --print ...` shows.)
# A dry start of a pool on one CPU node: the real start path, with stand-in sessions. No model, no login, no GPU, and
# nothing is sent to Slurm from inside (the supply talks to its stand-in cluster).
#   tools/job.sh tools/drystart_job.sh TREE [MINUTES=60] [CONFIG=TREE/trials/dry.json]
# TREE is the install or a worktree of it; it must be a clean git checkout. Result: exp/v4ck/dry-JOBID/ (the pool,
# the frozen copy of the install, report.json) and the log named above; the last line says PASS or FAIL.
# CONFIG is the scene's config; a file of the tree may be named from the tree (trials/dry_take.json). trials/dry.json
# stops at the gate of stage 4 (too few authors) and is resumed; trials/dry_take.json is one long take with
# `farm_hold`: it stops once before its farm and is resumed; trials/dry_closure.json is the scene of dry.json with
# `closure: "act"` and a stand-in lead that names elements and targets, so that there is something to close.
# trials/dry_all.json is the joined scene: one long take led by data with `farm_hold`, the late sound, the proof, closure
# and the quality check acting, a small camera, the operator kit, a setting with one variant, every kit card and
# `master_peak` (what comes after the farm's opening is reached only by the stand-in scene of tests/more/all_joined.py).
#
# What is the real path here: tools/launch.sh init (frozen copy, install.json), launch.sh scene (mkrun.py, the
# release pin, the check of the config keys), supply.py auto (its decisions and its orders, to the stand-in), a node
# started the way Slurm starts one (a copy of head.sh in another folder, the install named in PILOT_HOME), agent.py
# with its main loop, the scheduler it hosts, the queue, box.sh (the real sandbox) around every session and every
# Blender task, the kit's own build, preview, lock and finish programs, the gate that stops the scene to wait
# (blocked.json, alarm line), launch.sh resume, the event file.
# What is not: sessions are kit/fake.py (PILOT_FAKE=1) on pretend GPUs (PILOT_TEST_GPUS); Blender renders on the CPU
# through a copy of the kit with the test fallback of tests/ck.sh, at a small size; no home holds a login (--no-auth);
# the supply's orders go to its stand-in cluster, so the two nodes (the second after the resume, when the supply
# has ordered again) are started by this script in the way Slurm would start them; and the dry start ends when the
# farm opens, because a farm worker loads the install's own kit and renders on CUDA only. The farm, the scene's
# film and everything of a film of several scenes are not reached.
# With a CONFIG that says "sound": "follow" (trials/dry_sound.json) the dry start goes on until the sound that is made
# beside the open farm is decided: its session, the two runs of its program and the check, each in the real sandbox.
# With "sound_judges" beside it (trials/dry_sound_judges.json) also the judges' two rounds over the sheets the check
# drew, and the one repair between them.
set -u
TREE=$(readlink -f "$1"); LIMIT=${2:-60}; CONFIG=${3:-$TREE/trials/dry.json}
H=${C2V_ROOT:-$(dirname "$(dirname "$TREE")")}       # the harness root: the folder two above the tree (ROOT/exp/NAME), or C2V_ROOT
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
D=$H/exp/v4ck/dry-${SLURM_JOB_ID:-$$}; POOL=$D/pool; RUN=$POOL/dry
[ -e "$D" ] && { echo "$D exists"; exit 1; }
[ -f "$CONFIG" ] || CONFIG=$TREE/$CONFIG                 # (a file of the tree, named from the tree)
[ -f "$CONFIG" ] || CONFIG=$TREE/trials/$(basename "$CONFIG")      # (or a file of trials/ by its name alone)
mkdir -p "$D/spool" "$D/bin"
ln -s "$PY" "$D/bin/python3"                             # the tools call python3: here it is the nodes' Python
export SUPPLY_DRY=1 PATH=$D/bin:/usr/local/bin:/usr/bin:/bin
for v in $(env | grep -o '^PILOT_[A-Z_]*'); do unset "$v"; done
date '+%F %T start'; echo "tree $TREE $(git -C "$TREE" rev-parse --short HEAD) on $(hostname), $(nproc) CPUs"
T0=$(date +%s)
left() { echo $(( LIMIT * 60 - ($(date +%s) - T0) )); }
wait_for() {   # wait_for FILE: until it exists, the run fails, or the time is up
  until [ -e "$1" ] || [ -e "$RUN/failed.flag" ] || [ "$(left)" -le 0 ]; do sleep 5; done
  [ -e "$1" ]
}

"$TREE/tools/launch.sh" "$POOL" init --at "$D/install-copy" || { echo "FAIL init"; exit 1; }
I=$(readlink -f "$POOL/install")
cp -r "$I/kit" "$D/kit-cpu"
"$PY" - "$D/kit-cpu/cuda_setup.py" <<'PYEOF'
import sys
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
old = '    if not names:\n        raise RuntimeError("no CUDA device found")\n'
new = ('    if not names:\n        # DRY START ONLY (no GPU on this node): fall back to the CPU. Not part of production.\n'
       '        scene = scene or bpy.context.scene\n        scene.render.engine = "CYCLES"\n'
       '        scene.cycles.device = "CPU"\n        scene.cycles.use_auto_tile = False\n        return ["CPU (fallback, dry start)"]\n')
assert old in s
p.write_text(s.replace(old, new))
PYEOF
sed -e "s|@KIT@|$D/kit-cpu|" -e "s|@TREE@|$TREE|" "$CONFIG" > "$D/dry.json"      # (@TREE@: a file of the tree, e.g. the small reference pack of trials/dry_real.json)
"$I/tools/launch.sh" "$POOL" scene dry "$D/dry.json" --no-auth --hi 40 --med 300 --effort high || { echo "FAIL scene"; exit 1; }

SUPPLY=$("$I/tools/launch.sh" "$POOL" supply --no-notify --poll 5 | sed -n 's/.*pid \([0-9]*\),.*/\1/p')
echo "supply (stand-in cluster) pid $SUPPLY"
cp "$I/node/head.sh" "$D/spool/slurm_script"                  # Slurm runs a copy of the script from its spool folder
start_node() {   # start_node N: what Slurm does with an order of the supply, here by hand (the supply's cluster is a stand-in)
  PILOT_HOME=$I PILOT_FAKE=1 PILOT_FAKE_SLEEP=0 PILOT_TEST_GPUS=4 PILOT_NODE_NAME=dry-$1 \
    bash "$D/spool/slurm_script" "$POOL" $(( LIMIT + 20 )) > "$POOL/log/node-dry-$1.log" 2>&1 &
  NODE=$!
}
orders() { grep -c ' submitted ' "$POOL/supply.dry.log" 2>/dev/null || true; }
start_node 1

RC=0
if wait_for "$RUN/blocked.json"; then
  echo "$(date '+%T') the scene stopped to wait after $(( $(date +%s) - T0 )) s"
  sleep 40                                               # a step of the supply and a round of the node's hosting
  "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" waiting || RC=1
  "$I/tools/launch.sh" "$POOL" status 2>&1 | cut -c1-200
  "$PY" - "$RUN/config.json" <<'PYEOF'
import json, sys
c = json.load(open(sys.argv[1])); c.pop('min_shot_authors', None); json.dump(c, open(sys.argv[1], 'w'), indent=1)
PYEOF
  for i in $(seq 1 12); do kill -0 "$NODE" 2>/dev/null || break; sleep 5; done
  kill -0 "$NODE" 2>/dev/null && { echo "the first node did not leave by itself: ending it"; kill -TERM "$NODE"; RC=1; }
  wait "$NODE" 2>/dev/null; echo "the first node has left (its only run waits): exit $?"
  N0=$(orders)
  "$I/tools/launch.sh" "$POOL" resume "$RUN"
  for i in $(seq 1 24); do [ "$(orders)" -gt "$N0" ] && break; sleep 5; done    # the supply sees that the run goes on and orders nodes
  echo "orders of the supply after the resume: $(( $(orders) - N0 ))"
  start_node 2
  if wait_for "$RUN/farm/open"; then
    echo "$(date '+%T') the farm opened after $(( $(date +%s) - T0 )) s"
    "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" farm || RC=1
    mode=$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("sound", "ambience"))' "$D/dry.json") || exit 1
    if [ "$mode" = follow ]; then
      if wait_for "$RUN/soundlane/decision.json"; then
        echo "$(date '+%T') the late sound was decided after $(( $(date +%s) - T0 )) s"
        "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" sound || RC=1
      else
        echo "the late sound was not decided in time"; tail -n 5 "$RUN/sched.out" | cut -c1-220; RC=1
      fi
    fi
  else
    echo "the farm did not open in time"; "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" farm; RC=1
  fi
else
  echo "the scene did not reach its gate in time"; "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" waiting; RC=1
fi
SUPPLY_DRY=1 "$I/tools/launch.sh" "$POOL" stop 2>&1 | tail -2
kill -TERM "$NODE" 2>/dev/null; wait "$NODE" 2>/dev/null
for i in $(seq 1 30); do [ -n "$SUPPLY" ] && kill -0 "$SUPPLY" 2>/dev/null || break; sleep 5; done   # it ends by itself, about 100 s after the flag
[ -n "$SUPPLY" ] && kill -0 "$SUPPLY" 2>/dev/null && { echo "the supply did not end by itself after the stop: ending it"; kill -TERM "$SUPPLY"; RC=1; }
echo "---- supply (last lines)"; tail -n 8 "$POOL/supply.out" | cut -c1-220
echo "---- node logs (last lines)"; tail -n 8 "$POOL"/log/node-dry-*.log | cut -c1-220
echo "---- alarms"; cut -c1-260 "$POOL/alarm.log" 2>/dev/null | tail -n 12
echo "result folder $D"
date '+%F %T end'
[ $RC = 0 ] && echo "DRY START PASS" || echo "DRY START FAIL"
exit $RC
