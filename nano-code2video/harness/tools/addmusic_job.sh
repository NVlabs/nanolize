#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 60
#SBATCH -J c2v-addmusic
#SBATCH -o tools/log/%x-%j.out
# (The account and the partitions are this site's: submit with tools/job.sh, which reads them from the site file.
# By hand: `sbatch -A ACCOUNT -p PARTITIONS tools/addmusic_job.sh ...`, the line that `tools/job.sh --print ...` shows.)
# Put music on a finished cut outside the pool (tools/addmusic.py). Submit from the root of the install:
#   tools/job.sh tools/addmusic_job.sh MUSIC OUT TAG=FILMDIR [TAG=FILMDIR ...] [--offset S] [--analyse] ...
TREE=${C2V_TREE:-${SLURM_SUBMIT_DIR:-$PWD}}
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
date '+%F %T start'
"$PY" -u "$TREE/tools/addmusic.py" "$@"
echo "addmusic exit code $?"
date '+%F %T end'
