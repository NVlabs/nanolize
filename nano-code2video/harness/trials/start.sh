#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The short-scene trial, from nothing to a running pool, in one command (docs/TRIAL.md).
#
#   trials/start.sh NAME [a|b|ab] [--go | --dry]
#
# NAME   the name of the pool. The pool is made at <install>runs/NAME beside the install (exp/v4runs/NAME for
#        exp/v4), its frozen copy of the install at <install>.NAME.
# a|b|ab which trial scene: short_a.json, short_b.json (default) or both, as runs tide_a and tide_b of the pool.
#
# Without --go it does everything that costs nothing: freezes the install, checks what a start needs, makes the
# runs (each home gets a copy of the Codex login with the refresh token blanked), prints the estimate, and stops
# with the one command that is left. No node is ordered and no session starts.
# --go   also starts the supply, which orders GPU nodes; model sessions start within minutes and spend Codex
#        and Fable quota. Only with the owner's go-ahead for this trial.
# --dry  a rehearsal of the same commands that can spend nothing: the supply talks to its stand-in cluster
#        (SUPPLY_DRY=1), the homes are empty, and a failed check does not stop it. End it with
#        SUPPLY_DRY=1 tools/launch.sh POOL stop
# Light enough for the login node. It never deletes anything; a pool that exists already is refused.
set -eu
I=$(dirname "$(dirname "$(readlink -f "$0")")")
[ $# -ge 1 ] || { sed -n '5,22p' "$0"; exit 2; }
NAME=$1; WHICH=${2:-b}; MODE=${3:-}
case "$WHICH" in a|b|ab) ;; *) echo "which scene: a, b or ab"; exit 2 ;; esac
case "$MODE" in ''|--go|--dry) ;; *) echo "the third word is --go or --dry"; exit 2 ;; esac
POOL=$(dirname "$I")/$(basename "$I")runs/$NAME
L="$I/tools/launch.sh"
[ -e "$POOL" ] && { echo "$POOL exists already: choose another name"; exit 1; }
EXTRA=()
if [ "$MODE" = --dry ]; then export SUPPLY_DRY=1; EXTRA=(--no-auth --hi 2 --med 2); fi

"$L" "$POOL" init
if ! "$L" "$POOL" check; then
  [ "$MODE" = --dry ] || { echo "the check failed: no run was made and nothing was started. Put right what it names, move $POOL aside, and start again."; exit 1; }
  echo "(rehearsal: going on although the check failed)"
fi
T="$POOL/install/trials"
CONFIGS=()
for w in $(echo "$WHICH" | sed 's/./& /g'); do
  "$L" "$POOL" scene "tide_$w" "$T/short_$w.json" "${EXTRA[@]}"
  CONFIGS+=("$T/short_$w.json")
done
echo; echo "what these runs are expected to use (trials/estimate.py has the arithmetic):"
python3 "$POOL/install/trials/estimate.py" "${CONFIGS[@]}" | grep -E '^(/|all |  (Codex:|Fable:|time:|GPU in all:))' | cut -c1-200
OPTS=$(cat "$T/supply.opts")
echo
if [ -z "$MODE" ]; then
  echo "the runs are made; nothing is ordered. To start (this spends quota and GPU hours):"
  echo "  $L $POOL supply $OPTS"
  exit 0
fi
# shellcheck disable=SC2086
"$L" "$POOL" supply $OPTS
echo "watch:  $L $POOL status      tail -f $POOL/supply.out      tail -f $POOL/tide_*/sched.log"
echo "stop:   ${SUPPLY_DRY:+SUPPLY_DRY=1 }$L $POOL stop"
