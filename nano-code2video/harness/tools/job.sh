#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Submit one of the install's job scripts with this site's Slurm account and CPU partitions. A batch script cannot
# read the site file in its own #SBATCH lines, so those two are given here, on the command line of sbatch:
#
#   tools/job.sh [sbatch options] SCRIPT [ARGS...]        e.g.   tools/job.sh tests/ck.sh $PWD ck
#   tools/job.sh --print [sbatch options] SCRIPT [ARGS...]       show the sbatch line, submit nothing
#
# Options given here come after the site's and win (-p, -t, -c, --mem, -o ...). A script that names no output file
# of its own (tests/ck.sh, tools/drystart_job.sh, ...) writes to JOB_LOGS/NAME-JOBID.out: JOB_LOGS is `slurm.job_logs`
# of the site file (made if it is not there), NAME the script's job name without "c2v-". The job reads the same site
# file as this program (C2V_SITE goes with it). Light enough for the login node: one sbatch.
set -eu
HERE=$(dirname "$(readlink -f "$0")")
SITE=$(python3 "$HERE/../siteconf.py" sh) || exit 78
eval "$SITE"
SHOW=; [ "${1:-}" = --print ] && { SHOW=1; shift; }
JOB=
for a in "$@"; do
  case "$a" in -*) continue;; esac
  if [ -f "$a" ] && head -n 1 "$a" | grep -q '^#!'; then JOB=$a; break; fi
done
[ -n "$JOB" ] || { sed -n '5,14p' "$0"; exit 2; }
cmd=(sbatch -A "$SITE_ACCOUNT" -p "$SITE_CPU_PARTITIONS")
if ! grep -q '^#SBATCH -o ' "$JOB"; then
  NAME=$(sed -n 's/^#SBATCH -J \(c2v-\)\{0,1\}//p' "$JOB" | head -n 1)
  [ -n "$SHOW" ] || mkdir -p "$SITE_JOB_LOGS"
  cmd+=(-o "$SITE_JOB_LOGS/${NAME:-job}-%j.out")
fi
export C2V_SITE=$SITE_FILE
if [ -n "$SHOW" ]; then printf '%q ' "${cmd[@]}" "$@"; echo; exit 0; fi
exec "${cmd[@]}" "$@"
