#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# One node of a pool (version 2). Every node is the same: it pulls sessions, code tasks and frames of all runs of
# the pool, and hosts the scheduler of any run that has none.
#   sbatch -A ACCOUNT -p PARTITIONS --gres=gpu:N -c CPUS --mem=.. -t MIN -o POOL/log/node-%j.log \
#          --export=ALL,PILOT_HOME=INSTALL INSTALL/node/head.sh POOL MIN   (supply.py does this)
#   a node without GPUs (CPU partition) takes judges, reviewers, sound sessions and schedulers.
# Environment: PILOT_FAKE=1 (stand-in sessions), PILOT_FARM_ONLY=1 (frames only: for jobs that may be preempted),
#   PILOT_MAXPG (sessions per GPU, default 6), PILOT_MAXCPU, PILOT_MAXCLAUDE, PILOT_RESERVE, PILOT_NO_HOST=1.
#   PILOT_STARTS (the folder of start slots that every pool of one account shares; tools/launch.sh sets it).
set -u
export PATH=/usr/local/bin:/usr/bin:/bin
POOL=$1; MIN=$2
# Which install this node runs. Slurm hands a batch job a copy of this script in its spool folder, so the folder of
# $0 is not the install: the supply names it in PILOT_HOME (sbatch --export=ALL,PILOT_HOME=DIR when ordering by hand).
# Started directly (bash DIR/node/head.sh), the folder above the script's own is used. There is no fallback to another install: a
# node that cannot tell which code it should run leaves at once (78, as for a release that does not match).
P=${PILOT_HOME:-$(dirname "$(dirname "$(readlink -f "$0")")")}
[ -f "$P/node/agent.py" ] || { echo "node: no node/agent.py in '$P': PILOT_HOME must name the install this pool was started from"; exit 78; }
SITE=$(python3 "$P/siteconf.py" sh) || { echo "node: the site file of the install '$P' cannot be used (its message is above; docs/SITE.md)"; exit 78; }
eval "$SITE"; PY=$SITE_PY                                # the nodes' Python: Blender's own
mkdir -p "$POOL/log"
echo "node: job ${SLURM_JOB_ID:-?} on $(hostname), $(nvidia-smi -L 2>/dev/null | wc -l) GPUs, $(nproc) CPUs, start $(date '+%F %T'), install $P"
exec "$PY" -u "$P/node/agent.py" "$POOL" "$MIN"
