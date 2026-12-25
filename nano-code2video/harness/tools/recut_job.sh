#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 64
#SBATCH --mem=64G
#SBATCH -t 120
#SBATCH -J c2v-recut
#SBATCH -o tools/log/%x-%j.out
# (The account and the partitions are this site's: submit with tools/job.sh, which reads them from the site file.
# By hand: `sbatch -A ACCOUNT -p PARTITIONS tools/recut_job.sh ...`, the line that `tools/job.sh --print ...` shows.)
# Cut a film again outside the pool (tools/recut.py). Submit from the root of the install:
#   tools/job.sh tools/recut_job.sh POOL FILM OUT [--edit FILE] [--music FILE] [--only 1080|4k] ...
TREE=${C2V_TREE:-${SLURM_SUBMIT_DIR:-$PWD}}
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
date '+%F %T start'
"$PY" -u "$TREE/tools/recut.py" "$@"
echo "recut exit code $?"
date '+%F %T end'
