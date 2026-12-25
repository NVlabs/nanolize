#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# One node for a variant of a finished scene (variant.py): the small run RUN/variants/NAME is this node's whole pool.
# It hosts the variant's scheduler, runs its code tasks in the sandbox and renders its frames on every GPU it has.
#   sbatch -A ACCOUNT <resources of a kind of supply.py> -t MIN -J c2v-variant -o VDIR/log/node-%j.log \
#          --export=ALL,PILOT_HOME=INSTALL INSTALL/node/variant_job.sh VDIR MIN  (variant.py prints this line; --submit runs it)
# Submitted again after a preemption it goes on where the last one stopped; a second job beside the first adds its GPUs.
set -u
export PATH=/usr/local/bin:/usr/bin:/bin
V=$1; MIN=$2
# Which install this node runs: as head.sh, the job's copy of this script is not in the install, so PILOT_HOME names it.
P=${PILOT_HOME:-$(dirname "$(dirname "$(readlink -f "$0")")")}
[ -f "$P/node/agent.py" ] || { echo "variant: no node/agent.py in '$P': PILOT_HOME must name the install"; exit 78; }
[ -f "$V/ask.json" ] && [ -d "$V/q" ] || { echo "variant: '$V' is not the folder of a variant (variant.py makes it)"; exit 2; }
SITE=$(python3 "$P/siteconf.py" sh) || { echo "variant: the site file of the install '$P' cannot be used (its message is above; docs/SITE.md)"; exit 78; }
eval "$SITE"; PY=$SITE_PY                                # the nodes' Python: Blender's own
mkdir -p "$V/log"
# A variant asks for code tasks and frames only. With PILOT_FAKE the node could start nothing but a stand-in even if
# a session were asked for, and it watches no login: this job never spends anybody's quota.
export PILOT_FAKE=1
echo "variant: job ${SLURM_JOB_ID:-?} on $(hostname), $(nvidia-smi -L 2>/dev/null | wc -l) GPUs, $(nproc) CPUs, start $(date '+%F %T'), install $P, folder $V"
exec "$PY" -u "$P/node/agent.py" "$V" "$MIN"
