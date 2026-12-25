#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 24
#SBATCH --mem=48G
#SBATCH -t 70
#SBATCH -J c2v-smoke
# One scene from its lead to its film on ONE node, with stand-in sessions: no model, no login, no token.
#
#   sbatch -A ACCOUNT -p PARTITIONS [--gres=gpu:1] -o OUT/NAME-%j.out examples/smoke/job.sh TREE OUT [CONFIG] [MINUTES] [NAME]
#
# (examples/smoke/start.sh and examples/minimal/dry.sh submit exactly this line with the values of the site.)
# TREE     a clean git checkout of the harness on the file system the nodes share
# OUT      where the result folder is made: OUT/NAME-JOBID/
# CONFIG   the scene's config (default examples/smoke/smoke.json); @INSTALL@ in it stands for the pool's install
# MINUTES  how long the scene may take before the job gives up (default 45)
# NAME     the name of the run and of the result folder (default smoke)
#
# What is real: tools/launch.sh init (the frozen copy of the checkout and its digest), launch.sh scene (pool/mkrun.py:
# the check of the config keys, the release pin), the supply (its decisions; its orders go to its stand-in
# cluster, SUPPLY_DRY=1), a node started the way Slurm starts one (a copy of node/head.sh), the node agent, the
# scheduler it hosts, the queue, the sandbox around every session and every Blender task, the kit's build, preview
# and lock programs, the votes, the farm workers, ffmpeg, the two masters of the film and their read-back.
# What is not: every session is kit/fake.py (PILOT_FAKE=1), which writes a small fixed scene of boxes whatever
# the brief says; no home holds a login (--no-auth); no node is ordered from Slurm.
#
# On a node with a GPU (and CUDA_VISIBLE_DEVICES not -1) the tree is used as it is. On a node without one the job
# works on a throwaway clone of TREE with examples/smoke/cpu-render.patch committed on top (six lines of
# kit/cuda_setup.py: Cycles on the CPU where no CUDA device is found), and the node agent pretends SMOKE_GPUS
# GPUs (default 4): TREE itself is never changed.
#
# The last line is `SMOKE PASS: ...` or `SMOKE FAIL: ...`, and the exit code agrees with it.
set -u
[ $# -ge 2 ] || { sed -n '9,16p' "$0"; exit 2; }
TREE=$(readlink -f "$1"); OUT=$(readlink -m "$2"); CONFIG=${3:-$TREE/examples/smoke/smoke.json}; LIMIT=${4:-45}; NAME=${5:-smoke}
[ -f "$CONFIG" ] || CONFIG=$TREE/$CONFIG
[ -f "$CONFIG" ] || { echo "SMOKE FAIL: no config $CONFIG"; exit 1; }
# The site values (the Python of the nodes, the site file): from the submitter's environment (start.sh sources
# examples/site.sh and sbatch hands its environment on), else asked here.
if [ -z "${SITE_PY:-}" ]; then . "$TREE/examples/site.sh" "$TREE" || { echo "SMOKE FAIL: no site values (docs/SITE.md)"; exit 1; }; fi
PY=$SITE_PY
[ -n "${SITE_FILE:-}" ] && export C2V_SITE=$SITE_FILE   # the patched clone below has no site.json of its own: it reads the site file in force
[ -x "$PY" ] || { echo "SMOKE FAIL: the Python of the nodes is not at $PY"; exit 1; }
D=$OUT/$NAME-${SLURM_JOB_ID:-$$}; POOL=$D/pool; RUN=$POOL/$NAME
[ -e "$D" ] && { echo "SMOKE FAIL: $D exists"; exit 1; }
mkdir -p "$D/spool" "$D/bin"
ln -s "$PY" "$D/bin/python3"                             # the tools call python3: here it is the nodes' Python
export SUPPLY_DRY=1 PATH=$D/bin:/usr/local/bin:/usr/bin:/bin
for v in $(env | grep -o '^PILOT_[A-Z_]*'); do unset "$v"; done
T0=$(date +%s)
since() { echo $(( $(date +%s) - T0 )); }
fail() { echo "result folder $D"; echo "SMOKE FAIL: $*"; exit 1; }

GPUS=0
if [ "${CUDA_VISIBLE_DEVICES:-}" != "-1" ] && command -v nvidia-smi > /dev/null 2>&1; then GPUS=$(nvidia-smi -L 2> /dev/null | grep -c '^GPU' || true); fi
date '+%F %T start'
echo "tree $TREE $(git -C "$TREE" rev-parse --short HEAD) on $(hostname): $(nproc) CPUs, $GPUS GPUs; config $CONFIG"
[ -z "$(git -C "$TREE" status --porcelain)" ] || fail "the checkout has uncommitted changes (a pool is made from a commit): $(git -C "$TREE" status --porcelain | head -3 | tr '\n' ' ')"
SRC=$TREE; FAKE_GPUS=()
if [ "$GPUS" -eq 0 ]; then
  SRC=$D/tree
  git -c pack.threads=1 clone -q --no-hardlinks "$TREE" "$SRC" || fail "the checkout could not be cloned"
  git -C "$SRC" apply "$TREE/examples/smoke/cpu-render.patch" || fail "examples/smoke/cpu-render.patch does not apply to kit/cuda_setup.py"
  git -C "$SRC" -c user.name=smoke -c user.email=smoke@localhost commit -q -a -m "smoke example: Cycles on the CPU where there is no CUDA device" || fail "the patched clone could not be committed"
  FAKE_GPUS=(PILOT_TEST_GPUS="${SMOKE_GPUS:-4}")
  echo "no GPU here: the pool runs from a patched clone ($SRC, $(git -C "$SRC" rev-parse --short HEAD)); Cycles renders on the CPU; the node pretends ${SMOKE_GPUS:-4} GPUs"
fi

"$SRC/tools/launch.sh" "$POOL" init --at "$D/install" || fail "launch.sh init"
I=$(readlink -f "$POOL/install")
"$I/tools/launch.sh" "$POOL" scene "$NAME" "$CONFIG" --no-auth --hi 40 --med 300 --effort high || fail "launch.sh scene refused the config"
SUPPLY=$("$I/tools/launch.sh" "$POOL" supply --no-notify --poll 5 | sed -n 's/.*pid \([0-9]*\),.*/\1/p')
echo "supply (stand-in cluster) pid $SUPPLY"
cp "$I/node/head.sh" "$D/spool/slurm_script"             # Slurm runs a copy of the script from its spool folder
env PILOT_HOME="$I" PILOT_FAKE=1 PILOT_FAKE_SLEEP=0 PILOT_NODE_NAME=smoke-1 "${FAKE_GPUS[@]}" \
  bash "$D/spool/slurm_script" "$POOL" $(( LIMIT + 20 )) > "$POOL/log/node-smoke-1.log" 2>&1 &
NODE=$!

LAST=
until [ -e "$RUN/stop.flag" ] || [ -e "$RUN/failed.flag" ] || [ -e "$RUN/blocked.json" ] || ! kill -0 "$NODE" 2> /dev/null || [ "$(since)" -ge $(( LIMIT * 60 )) ]; do
  NOW=$(ls "$RUN/stage" 2> /dev/null | grep -E '^[0-9][0-9a-z]*-[a-z]+\.json$' | sed 's/\.json$//' | sort | tail -n 1)
  [ -e "$RUN/farm/open" ] && [ ! -e "$RUN/stage/6-farm.json" ] && NOW="farm open, $(ls "$RUN/farm/out" 2> /dev/null | grep -c '\.png$') frames"
  [ "$NOW" = "$LAST" ] || { echo "$(date '+%T') +$(since) s: after ${NOW:-the start}"; LAST=$NOW; }
  sleep 5
done
DONE=$(since)                                            # seconds from the start of the job to the end of the scene
echo "$(date '+%T') +$DONE s: the wait ended"
sleep 8                                                  # the scheduler's last lines and the records of the tasks that ran beside the film

"$PY" - "$POOL" "$RUN" "$DONE" <<'PYEOF'
import json
import re
import sys
from pathlib import Path

pool, run, secs = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
ok = True


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def text(p):
    try:
        return Path(p).read_text(errors='replace')
    except OSError:
        return ''


def say(good, what, detail=''):
    global ok
    ok = ok and bool(good)
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, (' -- ' + str(detail)[:400]) if detail else ''))


cfg = rj(run / 'config.json', {})
state = ('failed: ' + text(run / 'failed.flag')[:300] if (run / 'failed.flag').exists()
         else 'waits for a person: ' + str((rj(run / 'blocked.json', {}) or {}).get('reason'))[:300] if (run / 'blocked.json').exists()
         else 'finished' if (run / 'stop.flag').exists() else 'not finished in time')
say(state == 'finished', 'the scene ran to its end', state)
log = text(run / 'sched.log')
m = re.findall(r'scene finished in ([0-9.]+) min', log)
say(bool(m), 'the scheduler says "scene finished"', (m[-1] + ' min by its own clock') if m else log.strip().splitlines()[-1:] )
stages = sorted(p.stem for p in (run / 'stage').glob('*.json') if re.match(r'^\d[0-9a-z]*-[a-z]+$', p.stem))
need = ['1-lead', '2-build', '3-look', '4-shots', '5-fix', '6-farm', '7-film']
if cfg.get('mode') == 'solo':
    need = ['1-solo', '6-farm', '7-film']
say(all(s in stages for s in need), 'every stage left its record: ' + ', '.join(need), 'on disk: ' + ', '.join(stages))
plan = rj(run / 'farm' / 'plan.json', {}) or {}
want = sum(int(g.get('frames', 0)) for g in plan.get('groups', []))
have = len(list((run / 'farm' / 'out').glob('*.png')))
say(want > 0 and have >= want, 'the farm rendered every frame of every shot', '%d of %d frames, %d shots' % (have, want, len(plan.get('groups', []))))
dev = sorted(set(re.findall(r"devices \[([^\]\n]*)\]", ' '.join(text(p) for p in (run / 'farm' / 'logs').glob('*.log')))))
print('note the farm workers rendered on: ' + ('; '.join(dev) or 'no worker opened a shot'))
film = rj(run / 'stage' / '7-film.json', {}) or {}
files = film.get('files') or {}
for name in ('film_4k.mp4', 'film_1080.mp4'):
    p = run / 'film' / name
    rec = files.get(name) or {}
    chk = rec.get('check') or {}
    say(p.is_file() and p.stat().st_size > 0 and rec.get('rc') == 0,
        'film/%s is encoded and was read back' % name,
        '%d bytes, frames %s, size %s, sound %s' % (p.stat().st_size if p.is_file() else 0, chk.get('frames'), chk.get('size'), (film.get('sound') or {}).get('ok')))
deliv = rj(run / 'film' / 'delivery.json')            # written only when the scene has something to say about its delivery
print('note what the delivery lacks: ' + (', '.join(sorted((deliv or {}).get('lacks') or {})) or 'nothing')
      + ('' if deliv is not None else ' (no film/delivery.json: nothing was to be said)'))
done = [rj(p, {}) or {} for p in (run / 'q' / 'done').glob('*.json')]
kinds = {}
for t in done:
    k = 'code task' if t.get('kind') == 'cmd' else 'session'
    kinds.setdefault(k, [0, 0])
    kinds[k][0] += 1
    kinds[k][1] += 0 if t.get('rc', 0) in (0, None) else 1
say(kinds.get('session', [0])[0] >= 10 and kinds.get('code task', [0])[0] >= 5, 'stand-in sessions and code tasks went through the queue and the sandbox',
    ', '.join('%d %ss' % (v[0], k) for k, v in sorted(kinds.items())))
alarms = text(pool / 'alarm.log')
say('release mismatch' not in alarms + text(run / 'sched.out'), 'no program reported a release mismatch')
ledger = rj(pool / 'supply.dry.json')
say(ledger is not None and not (pool / 'supply.json').exists(), 'the supply kept its dry ledger only: nothing went to Slurm')
logins = [str(p) for p in run.glob('homes/*/*/auth.json') if p.stat().st_size > 2] + [str(p) for p in run.glob('homes/*/*/.credentials.json')]
say(not logins, 'no folder of the run holds a login', ', '.join(logins[:3]))
times = []
for s in stages:
    r = rj(run / 'stage' / (s + '.json'), {}) or {}
    if isinstance(r.get('_start'), (int, float)) and isinstance(r.get('_end'), (int, float)):
        times.append('%s %.1f' % (s, (r['_end'] - r['_start']) / 60))
print('note minutes per stage: ' + ('; '.join(times) or 'see sched.log'))
print('note the films: %s' % (run / 'film'))
(pool.parent / 'report.json').write_text(json.dumps(dict(ok=ok, state=state, seconds=secs, stages=stages, frames=[have, want], films=files), indent=1, default=str))
sys.exit(0 if ok else 1)
PYEOF
RC=$?

SUPPLY_DRY=1 "$I/tools/launch.sh" "$POOL" stop 2>&1 | tail -n 2
for i in $(seq 1 12); do kill -0 "$NODE" 2> /dev/null || break; sleep 5; done
kill -TERM "$NODE" 2> /dev/null; wait "$NODE" 2> /dev/null
for i in $(seq 1 30); do [ -n "$SUPPLY" ] && kill -0 "$SUPPLY" 2> /dev/null || break; sleep 5; done
[ -n "$SUPPLY" ] && kill -0 "$SUPPLY" 2> /dev/null && kill -TERM "$SUPPLY"
if [ $RC != 0 ]; then
  echo "---- scheduler (last lines)"; tail -n 12 "$RUN/sched.log" 2> /dev/null | cut -c1-300
  echo "---- node (last lines)"; tail -n 8 "$POOL/log/node-smoke-1.log" | cut -c1-300
  echo "---- farm workers (last lines)"; tail -q -n 4 "$RUN"/farm/logs/*.log 2> /dev/null | cut -c1-300 | tail -n 12
  echo "---- alarms"; tail -n 8 "$POOL/alarm.log" 2> /dev/null | cut -c1-300
fi
[ "$SRC" = "$TREE" ] || rm -rf "$SRC"                    # the throwaway clone has done its work (the pool keeps its own copy, install/)
echo "result folder $D: $(find "$D" 2> /dev/null | wc -l) files, $(du -sh "$D" 2> /dev/null | cut -f1)"
date '+%F %T end'
[ $RC = 0 ] && echo "SMOKE PASS: a scene of stand-in sessions went from its lead to film_4k.mp4 and film_1080.mp4 in $DONE s ($([ "$GPUS" -eq 0 ] && echo "Cycles on the CPU" || echo "$GPUS GPU"))" \
  || echo "SMOKE FAIL: see the lines marked FAIL above; the records are in $RUN"
exit $RC
