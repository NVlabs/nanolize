#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The minimal example's config with stand-in sessions on one GPU: every stage, the farm on the GPU, the film.
# No model, no login, no token; about 0.1 GPU hours (7 minutes of one GPU when measured). It shows that examples/minimal/minimal.json is taken by this
# install (every key is read by a program) and that a scene of this shape runs to its film on a single GPU.
#
#   examples/minimal/dry.sh [OUT]
#
# OUT   where the log and the result folder go (default: ROOT/exp/smoke for a checkout at ROOT/exp/NAME)
# The log's last line is `SMOKE PASS: ...` or `SMOKE FAIL: ...` (the job is examples/smoke/job.sh on a GPU node).
set -eu
TREE=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
OUT=$(readlink -m "${1:-$(dirname "$TREE")/smoke}")
. "$TREE/examples/site.sh" "$TREE"
[ -z "$(git -C "$TREE" status --porcelain)" ] || { echo "the checkout has uncommitted changes: commit them or move them aside first (a pool is made from a commit)"; git -C "$TREE" status --porcelain | head; exit 1; }
mkdir -p "$OUT"
JOB=$(sbatch --parsable -A "$SITE_ACCOUNT" -p "$SITE_GPU_PARTITIONS" --gres=gpu:1 -J c2v-minimal-dry -o "$OUT/minimal-dry-%j.out" \
      "$TREE/examples/smoke/job.sh" "$TREE" "$OUT" examples/minimal/minimal.json 45 minimal-dry)
echo "submitted job $JOB to $SITE_GPU_PARTITIONS (1 GPU)"
echo "watch:   tail -f $OUT/minimal-dry-$JOB.out      (the last line is SMOKE PASS or SMOKE FAIL)"
echo "stop:    scancel $JOB"
