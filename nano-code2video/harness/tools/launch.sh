#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# One pool, from its own frozen copy of the install. Everything here is light enough for the login node: it writes
# small files and starts at most one process (the supply). No session, no node and no model is started by `init`,
# `check`, `scene`, `film`; nodes are ordered only by `supply`.
#
#   launch.sh POOL init [--live | --at DIR] freeze the committed install into a copy for this pool and name it in the pool
#   launch.sh POOL check                    what a start needs, looked at without starting anything
#   launch.sh POOL scene NAME CONFIG.json [mkrun options]    one scene (sched.py), registered at once
#   launch.sh POOL film NAME CONFIG.json [mkrun options]     a film (film.py): its scene runs are made first, on hold
#   launch.sh POOL supply [supply options]  start the node supply and the notes to the owner (one process, in the background)
#   launch.sh POOL status                   nodes, orders, runs, holds, the last alarms (reads files only)
#   launch.sh POOL pause KIND "why"         hold every codex or claude session of the pool until `go` (nothing is written off; no probe lifts it)
#   launch.sh POOL go KIND                  lift that hold (or one that was found automatically)
#   launch.sh POOL resume RUN               a run that stopped to wait for a person goes on (gate.py)
#   launch.sh POOL stop                     stop the pool: no new node, the nodes' tasks go back to the queue, jobs are cancelled
#
# Why a frozen copy. A run is pinned to the exact programs it was made with (release.py): a change in the install
# while a pool runs makes every node refuse the pool's runs. The pool therefore runs from a copy of the install as
# committed at `init` (git archive HEAD, so nothing uncommitted and nothing untracked gets in), kept beside the
# install as <install>.<pool name>, and the install itself stays free for further work. POOL/install points at the
# copy and POOL/install.json says which commit it is. `--live` skips the copy and runs from the install itself: then
# the install must not change until the pool's runs have ended.
# `--at DIR` puts the copy at DIR (tests; a copy that is not beside the install does not see the library).
# The copy sits beside the install, not inside the pool, because the sandbox finds the library of external material
# relative to the install (box.sh: INSTALL/../../assets).
# The site file (siteconf.py, docs/SITE.md: this cluster's account, partitions, paths, logins) is frozen with it: `init`
# copies the file in force (C2V_SITE, else INSTALL/site.json) into the pool's install as site.json and writes its
# digest into POOL/install.json. Every later command of the pool, its supply and the nodes it orders read that
# copy, and a supply or a node that finds another site file in force than the one recorded refuses the pool.
#
# In CONFIG.json the word @INSTALL@ stands for the pool's install (a scene brief that comes with the install is
# named as "@INSTALL@/trials/scenes/NAME.md", so that the run reads the copy it is pinned beside).
# Scene and film runs get the homes of round 3 unless options say otherwise: scene --hi 160 --med 1500 --effort ultra,
# film driver --hi 12 --med 80 --effort ultra. Options after CONFIG.json go to mkrun.py as they are (they win).
# The numbers are how many session homes a run may use; a home is made when a session takes it (homes.py), so the
# runs of a film are made in seconds whatever the numbers are (--prepared after CONFIG.json makes them all at once).
set -eu
SRC=$(dirname "$(dirname "$(readlink -f "$0")")")
[ $# -ge 2 ] || { sed -n '5,18p' "$0"; exit 2; }
POOL=$(readlink -m "$1"); CMD=$2; shift 2
I=$POOL/install
need_install() {
  [ -f "$I/node/agent.py" ] || { echo "no install in $POOL: run '$(basename "$0") $POOL init' first"; exit 1; }
  # the pool's own copy of the site file, whatever this shell names (a pool put together by hand has none: then the file in force)
  if [ -f "$(readlink -f "$I")/site.json" ]; then export C2V_SITE="$(readlink -f "$I")/site.json"; fi
}
case "$CMD" in
  init)
    [ -e "$I" ] && { echo "$POOL has an install already: $(readlink -f "$I")"; exit 1; }
    git -C "$SRC" rev-parse --git-dir > /dev/null 2>&1 || { echo "$SRC is not a git checkout (a pool's copy cannot be the source of another)"; exit 1; }
    [ -z "$(git -C "$SRC" status --porcelain)" ] || { echo "the install has uncommitted changes: commit them or move them aside first"; git -C "$SRC" status --porcelain | head; exit 1; }
    COMMIT=$(git -C "$SRC" rev-parse HEAD)
    SITE=$(python3 -B "$SRC/siteconf.py" path) && python3 -B "$SRC/siteconf.py" check > /dev/null || exit 1      # the site file in force, checked
    SITE=$(readlink -f "$SITE")
    mkdir -p "$POOL/log"
    if [ "${1:-}" = "--live" ]; then
      [ "$SITE" = "$SRC/site.json" ] || { echo "--live runs from the install itself: its site file must be $SRC/site.json (in force now: $SITE)"; exit 1; }
      ln -s "$SRC" "$I"; MODE=live
    else
      if [ "${1:-}" = "--at" ]; then F=$(readlink -m "$2"); else F=$(dirname "$SRC")/$(basename "$SRC").$(basename "$POOL"); fi
      [ -e "$F" ] && { echo "$F exists already"; exit 1; }
      mkdir "$F" && git -C "$SRC" archive "$COMMIT" | tar -x -C "$F"
      cp "$SITE" "$F/site.json"
      ln -s "$F" "$I"; MODE=frozen
    fi
    C2V_SITE="$(readlink -f "$I")/site.json" python3 - "$I" "$POOL" "$COMMIT" "$MODE" "$SRC" <<'PY'
import json, sys, time
from pathlib import Path
inst, pool, commit, mode, src = sys.argv[1:6]
sys.path.insert(0, str(Path(inst).resolve()))
import c2vtree, release, siteconf
site = siteconf.site()
Path(pool, 'install.json').write_text(json.dumps(dict(commit=commit, mode=mode, source=src, install=str(Path(inst).resolve()),
                                                       programs=release.programs(), site=site.digest, at=time.strftime('%F %T')), indent=1))
print('install of %s: %s copy of %s at commit %s, site file %s (digest %s)' % (Path(pool).name, mode, src, commit[:12], site.path, site.digest[:12]))
PY
    ;;
  check)
    need_install
    python3 - "$I" "$POOL" <<'PY'
import base64, json, os, subprocess, sys, time
from pathlib import Path
inst, pool = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
sys.path.insert(0, str(inst))
import c2vtree, release, hold, siteconf
site = siteconf.site()
ok = True
def say(good, text):
    global ok
    ok = ok and good
    print(('ok    ' if good else 'NOT OK'), text)
rec = json.loads((pool / 'install.json').read_text())
say(release.programs() == rec['programs'], 'install %s is the one frozen at init (%s, commit %s)' % (inst, rec['mode'], rec['commit'][:12]))
say(site.digest == rec.get('site'), 'site file %s is the one recorded at init (digest %s)' % (site.path, site.digest[:12]))
try:                                              # the Codex login: only its expiry time is read
    tok = json.loads(Path(site.codex_login).read_text())['tokens']['access_token'].split('.')[1]
    left = (json.loads(base64.urlsafe_b64decode(tok + '=' * (-len(tok) % 4)))['exp'] - time.time()) / 3600
    say(left >= 8, 'Codex login: access token valid for %.1f more hours (mkrun.py wants 8)' % left)
except Exception as e:
    say(False, 'Codex login cannot be read: %s' % type(e).__name__)
left = hold.claude_left()
say(left is not None and left >= 60, 'Claude login: %s' % ('cannot be read' if left is None else 'valid for %.0f more minutes (sessions that need longer wait behind a hold)' % left))
st = os.statvfs(site.home)
say(st.f_bavail * st.f_frsize / 1e9 >= 1.0, 'home: %.1f GB free (the nodes stop taking sessions under 1 GB)' % (st.f_bavail * st.f_frsize / 1e9))
lib_dir = (inst / '..' / '..' / 'assets').resolve()
say(lib_dir.is_dir(), 'library of external material as the sandbox will see it: %s' % lib_dir)
for name, path in (('Blender', site.blender + '/blender'),
                   ('Codex CLI', site.codex_package),
                   ('Claude Code', os.path.realpath(site.claude))):
    say(os.path.exists(path), '%s: %s' % (name, path))
if site.notes:
    say(os.path.exists(site.notes), 'owner notes tool: %s' % site.notes)
else:
    print('note  ', 'no owner notes tool (tools.notes of the site file is empty): holds and alarms are written to the pool only')
others = subprocess.run(['pgrep', '-u', str(os.getuid()), '-af', 'supply.py'], capture_output=True, text=True).stdout
mine = [l for l in others.splitlines() if ' auto' in l and str(pool) in l]
print('note  ', '%d supply process(es) of this pool on this machine' % len(mine))
print('note  ', '%d supply process(es) of other pools on this machine (each keeps to the shared request clock)'
      % len([l for l in others.splitlines() if ' auto' in l and str(pool) not in l]))
runs = [l for l in (pool / 'runs.txt').read_text().split('\n') if l.strip()] if (pool / 'runs.txt').exists() else []
for r in runs:
    try:
        release.verify(Path(r))
        say(True, 'run %s is pinned to this install' % Path(r).name)
    except SystemExit as e:
        say(False, str(e))
print('threads of this user on this machine: %s (keep the login node light)' % subprocess.run(
    'ps -L -u %d --no-headers | wc -l' % os.getuid(), shell=True, capture_output=True, text=True).stdout.strip())
sys.exit(0 if ok else 1)
PY
    ;;
  scene)
    need_install; NAME=$1; CFG=$2; shift 2
    python3 "$I/pool/mkrun.py" "$POOL" "$NAME" --hi 160 --med 1500 --effort ultra --script sched.py --config "$(sed "s|@INSTALL@|$(readlink -f "$I")|g" "$CFG")" "$@"
    ;;
  film)
    need_install; NAME=$1; CFG=$2; shift 2
    driver=(python3 "$I/pool/mkrun.py" "$POOL" "$NAME" --hi 12 --med 80 --effort ultra --script film.py --config "$(sed "s|@INSTALL@|$(readlink -f "$I")|g" "$CFG")" "$@")
    # Check before making even one held scene. A refused film can be tried again with the same names.
    held=("$@")
    if [ -f "$I/pool/profiles.py" ]; then       # an older frozen install has neither option
      "${driver[@]}" --check-config >/dev/null
      # Only the driver expands the profile. It gives each scene its settings when it releases it.
      held+=(--profile base)
    fi
    for s in $(python3 -c "import json,sys; print(' '.join(json.load(open(sys.argv[1]))['scene_runs']))" "$CFG"); do
      python3 "$I/pool/mkrun.py" "$POOL" "$s" --hi 160 --med 1500 --effort ultra --hold "${held[@]}"
    done
    "${driver[@]}"
    ;;
  supply)
    need_install
    if pgrep -u "$(id -u)" -af 'supply.py' | grep -F -- "$POOL auto" > /dev/null; then echo "a supply of this pool is running already"; exit 1; fi
    [ -e "$POOL/stop.flag" ] && { echo "the pool is stopped (POOL/stop.flag): move the flag aside first"; exit 1; }
    # Session starts are paced on the account's side, not the pool's: every pool started here takes its start
    # slots from one folder (hold.starts_dir), beside the request clock that the supplies of all pools share, so
    # that two pools together start no faster than one. Not in a dry run and not with the variables of a test: a
    # test must never take slots from a production. A PILOT_STARTS that is set already is kept.
    if [ -z "${PILOT_STARTS:-}" ] && [ -z "${SUPPLY_DRY:-}" ] && ! env | grep -q '^PILOT_\(FAKE\|TEST_[A-Z0-9_]*\)='; then
      if PILOT_STARTS=$(python3 -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree, supply; print(supply.STAMP.parent / ".starts")' "$I") && [ -n "$PILOT_STARTS" ]; then
        export PILOT_STARTS
        echo "session starts are paced together with every pool that shares $PILOT_STARTS"
      else
        unset PILOT_STARTS
        echo "the folder of the shared start slots could not be told: this pool paces its session starts alone"
      fi
    fi
    # the supply orders with --export=ALL: what this shell has set for the nodes goes to every node
    FWD=$(env | grep -o '^PILOT_[A-Z0-9_]*=.*' | tr '\n' ' ')
    if [ -n "$FWD" ]; then
      echo "these variables of this shell go to every node the supply orders: $FWD"
      if [ -z "${SUPPLY_DRY:-}" ] && env | grep -q '^PILOT_\(FAKE\|TEST_GPUS\)='; then
        echo "PILOT_FAKE and PILOT_TEST_GPUS are for tests (stand-in sessions): unset them before a real start"; exit 1
      fi
    fi
    nohup python3 "$I/pool/supply.py" "$POOL" auto "$@" >> "$POOL/supply.out" 2>&1 &
    echo "supply started, pid $!, log $POOL/supply.out"
    ;;
  status)
    need_install
    python3 "$I/pool/supply.py" "$POOL" status
    python3 "$I/node/hold.py" "$POOL" status
    if [ -f "$POOL/alarm.log" ]; then echo "last alarms:"; tail -n 5 "$POOL/alarm.log" | cut -c1-300; else echo "no alarm"; fi
    # a proof (config proof) ends after its film: its report reaches the run only when somebody collects it
    for st in "$POOL"/*/proof/state.json; do
      if [ -f "$st" ] && grep -q '"state": "late"' "$st"; then
        r=$(dirname "$(dirname "$st")")
        echo "the proof of $(basename "$r") waits to be collected: python3 $I/drivers/proofrun.py $r --collect"
      fi
    done
    ;;
  pause)  need_install; python3 "$I/node/hold.py" "$POOL" open "$1" "${2:-held by hand}" ;;
  go)     need_install; python3 "$I/node/hold.py" "$POOL" close "$1" ;;
  resume) need_install; python3 "$I/gate.py" "$(readlink -m "$1")" --resume ;;
  stop)
    need_install
    echo "stopped by hand $(date '+%F %T')" > "$POOL/stop.flag"
    python3 "$I/pool/supply.py" "$POOL" cancel
    echo "pool stopped: no node is ordered, the pool's jobs are cancelled, what ran went back to the queue."
    echo "to go on later: move $POOL/stop.flag aside and start the supply again; the runs continue where they were."
    ;;
  *) sed -n '5,18p' "$0"; exit 2 ;;
esac
