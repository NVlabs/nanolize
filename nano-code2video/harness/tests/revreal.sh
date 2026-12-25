#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 8
#SBATCH --mem=24G
#SBATCH -t 60
#SBATCH -J c2v-revreal
# (The account, the partitions and the folder of this log are this site's: submit with tools/job.sh, which reads them
# from the site file; the log is JOB_LOGS/revreal-JOBID.out unless `-o FILE` is given. The result folder follows the tree.)
# A real delivered film, revised on a small copy with stand-in sessions (tests/more/_revfilm_real.py): no model
# session, no GPU, and nothing is written into the film's own folders.
#   tools/job.sh tests/revreal.sh TREE FILM [NAME] [WIDTH] [CONFIG.json] [PLAN.json]
# TREE: the install or a worktree of it. FILM: the run folder of the delivered film (its scene runs beside it).
# CONFIG.json: the config of a revision as written for a start; the run is made with it, `adopt` pointed at the copy.
# PLAN.json: the plan of the revision (revision.json as a director writes it) in the place of the stand-in's own.
# FILM may be a revision itself: its scene runs are copied with what they took over, and the runs its kept scenes came from.
# Result: exp/v4ck/NAME-JOBID/ with log, report.json, REVISION.md and the small copy under old/.
set -u
TREE=$(readlink -f "$1"); FILM=$(readlink -f "$2"); NAME=${3:-revreal}
H=${C2V_ROOT:-$(dirname "$(dirname "$TREE")")}       # the harness root: the folder two above the tree (ROOT/exp/NAME), or C2V_ROOT
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
FF=$SITE_FFMPEG
D=$H/exp/v4ck/$NAME-${SLURM_JOB_ID:-$$}
[ -e "$D" ] && { echo "$D exists"; exit 1; }
mkdir -p "$D/tree" "$D/home/bin" "$D/tmp"
ln -s "$FF" "$D/home/bin/ffmpeg"
tar -C "$TREE" --exclude=.git --exclude=__pycache__ -cf - . | tar -C "$D/tree" -xf -
cp "$SITE_FILE" "$D/tree/site.json"
date '+%F %T start'; echo "tree $TREE $(git -C "$TREE" rev-parse --short HEAD 2>/dev/null); film $FILM"
HOME=$D/home TMPDIR=$D/tmp PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 REVREAL_FILM=$FILM REVREAL_OUT=$D REVREAL_WIDTH=${4:-384} REVREAL_CONFIG=${5:+$(readlink -f "$5")} REVREAL_PLAN=${6:+$(readlink -f "$6")} \
  timeout -k 10 3300 "$PY" -u "$D/tree/tests/more/_revfilm_real.py" "$D/tree" > "$D/log" 2>&1
echo "{\"rc\": $?, \"end\": $(date +%s)}" > "$D/exit.json"
tail -40 "$D/log"; echo "result folder $D"; date '+%F %T end'
