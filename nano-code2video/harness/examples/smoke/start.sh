#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The smoke example in one command: one scene from its lead to its film with stand-in sessions, on one CPU node.
# No GPU, no model, no login, no token. Light enough for the login node: it only submits one job.
#
#   examples/smoke/start.sh [OUT]
#
# OUT   where the log and the result folder go (default: ROOT/exp/smoke for a checkout at ROOT/exp/NAME). It must be
#       on the file system the nodes share.
# Run it from a clean git checkout. It prints the job id and the log to watch; the log's last line is
# `SMOKE PASS: ...` or `SMOKE FAIL: ...`. Nothing is ordered from Slurm but this one job, and scancel JOBID ends it.
set -eu
TREE=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
OUT=$(readlink -m "${1:-$(dirname "$TREE")/smoke}")
. "$TREE/examples/site.sh" "$TREE"
[ -z "$(git -C "$TREE" status --porcelain)" ] || { echo "the checkout has uncommitted changes: commit them or move them aside first (a pool is made from a commit)"; git -C "$TREE" status --porcelain | head; exit 1; }
mkdir -p "$OUT"
# (the job is named c2v-smoke by job.sh itself; SBATCH_JOB_NAME in the environment gives it another name)
JOB=$(sbatch --parsable -A "$SITE_ACCOUNT" -p "$SITE_CPU_PARTITIONS" -o "$OUT/smoke-%j.out" "$TREE/examples/smoke/job.sh" "$TREE" "$OUT")
echo "submitted job $JOB to $SITE_CPU_PARTITIONS"
echo "watch:   tail -f $OUT/smoke-$JOB.out      (about 11 minutes once the job has a node; the last line is SMOKE PASS or SMOKE FAIL)"
echo "result:  $OUT/smoke-$JOB/pool/smoke/film/film_1080.mp4"
echo "stop:    scancel $JOB"
