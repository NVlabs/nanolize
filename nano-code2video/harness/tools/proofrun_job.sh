#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 16
#SBATCH --mem=32G
#SBATCH -t 90
#SBATCH -J c2v-proof
#SBATCH -o tools/log/%x-%j.out
# (The account and the partitions are this site's: submit with tools/job.sh, which reads them from the site file.
# By hand: `sbatch -A ACCOUNT -p PARTITIONS tools/proofrun_job.sh ...`, the line that `tools/job.sh --print ...` shows.)
# The proof run of a finished or locked run whose motion comes from data (proofrun.py, docs/PROOF.md): one CPU
# node, no GPU, no model session. Submit from the root of the install:
#   tools/job.sh tools/proofrun_job.sh RUN [--shot S1] [--no-program] [--no-picture] [--no-telemetry] [--burst N] [--out DIR]
#   tools/job.sh tools/proofrun_job.sh RUN --collect       copy the report of the task the scene started itself
# The run's own program runs inside the sandbox (box.sh). The report is RUN/proof/PROOF.md.
TREE=${C2V_TREE:-${SLURM_SUBMIT_DIR:-$PWD}}
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
date '+%F %T start'
"$PY" -u "$TREE/drivers/proofrun.py" "$@"
rc=$?
echo "proof run exit code $rc"
date '+%F %T end'
exit "$rc"
