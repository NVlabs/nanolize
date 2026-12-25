#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The minimal example: one complete film of one short shot with real model sessions, on ONE node of 4 GPUs.
#
#   examples/minimal/start.sh NAME [--go]
#
# NAME   the name of the pool. It is made at <install>runs/NAME beside the install (ROOT/exp/c2vruns/NAME for a
#        checkout at ROOT/exp/c2v), its frozen copy of the install at <install>.NAME.
# Without --go it does everything that costs nothing and stops: it freezes the committed install, checks what a
# start needs (logins, home space, the folder of the asset library, Blender, the two CLIs), makes the run `marble`
# from examples/minimal/minimal.json with at most 30 + 80 session homes, prints what the run is expected to use
# and the one command that is left. No node is ordered and no session starts.
# --go   also starts the supply with examples/minimal/supply.opts: one job of 4 GPUs at most, no other job. Model
#        sessions start within minutes and spend quota of both model accounts. Read examples/README.md first.
# Light enough for the login node. It never deletes anything; a pool that exists already is refused.
set -eu
I=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
[ $# -ge 1 ] || { sed -n '5,16p' "$0"; exit 2; }
NAME=$1; MODE=${2:-}
case "$MODE" in ''|--go) ;; *) echo "the second word is --go or nothing"; exit 2 ;; esac
POOL=$(dirname "$I")/$(basename "$I")runs/$NAME
L="$I/tools/launch.sh"
[ -e "$POOL" ] && { echo "$POOL exists already: choose another name"; exit 1; }

"$L" "$POOL" init
if ! "$L" "$POOL" check; then
  F=$(readlink -f "$POOL/install"); LIB=$(readlink -m "$F/../../assets")
  [ -d "$LIB" ] || echo "the folder of the asset library is missing. This example uses no library, but the folder must be there; an empty one is enough:  mkdir -p $LIB"
  echo "the check failed: no run was made and nothing was started. Put right what it names and start again with another NAME (or move $POOL and $F aside first)."
  exit 1
fi
E="$POOL/install/examples/minimal"
"$L" "$POOL" scene marble "$E/minimal.json" --hi 30 --med 80
echo
sed -n '/^## What it is expected to use/,/^## /p' "$E/README.md" | sed '1d;$d'
OPTS=$(cat "$E/supply.opts")
if [ -z "$MODE" ]; then
  echo "the run is made; nothing is ordered. To start (this spends model quota and GPU hours):"
  echo "  $L $POOL supply $OPTS"
  exit 0
fi
# shellcheck disable=SC2086
"$L" "$POOL" supply $OPTS
echo "watch:  $L $POOL status      tail -f $POOL/supply.out      tail -f $POOL/marble/sched.log"
echo "film:   $POOL/marble/film/film_1080.mp4 and film_4k.mp4 (delivery.json beside them only if the scene went out without something)"
echo "stop:   $L $POOL stop"
