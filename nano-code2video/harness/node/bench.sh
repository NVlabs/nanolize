#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# A work bench on a compute node: runs the shell scripts dropped into BENCH/todo one after another (or several at
# once with a name that starts with "p_"), so that small tests do not need a job each.
#   sbatch ... node/bench.sh BENCH MINUTES
#   BENCH/todo/NAME.sh -> runs as: bash NAME.sh > BENCH/log/NAME.log 2>&1 ; then BENCH/done/NAME.rc holds the exit code
# Ends when BENCH/stop exists, after MINUTES, or after 25 idle minutes.
set -u
export PATH=/usr/local/bin:/usr/bin:/bin:/opt/slurm/bin
B=$1; MIN=${2:-110}
mkdir -p "$B/todo" "$B/run" "$B/done" "$B/log"
end=$(( $(date +%s) + MIN * 60 - 60 )); idle=$(date +%s)
echo "bench: job ${SLURM_JOB_ID:-?} on $(hostname), $(nvidia-smi -L 2>/dev/null | wc -l) GPUs, $(nproc) CPUs, $(date '+%F %T')" | tee "$B/info.txt"
while [ ! -f "$B/stop" ] && [ "$(date +%s)" -lt "$end" ]; do
  got=
  for f in "$B"/todo/*.sh; do
    [ -f "$f" ] || continue
    n=$(basename "$f" .sh); mv "$f" "$B/run/$n.sh" || continue
    got=1; idle=$(date +%s)
    if [[ $n == p_* ]]; then
      ( bash "$B/run/$n.sh" > "$B/log/$n.log" 2>&1; echo $? > "$B/done/$n.rc" ) &
    else
      bash "$B/run/$n.sh" > "$B/log/$n.log" 2>&1; echo $? > "$B/done/$n.rc"
    fi
  done
  [ -z "$got" ] && sleep 1
  [ $(( $(date +%s) - idle )) -gt 1500 ] && [ -z "$(jobs -r)" ] && break
done
wait
echo "bench: ends $(date '+%F %T')" >> "$B/info.txt"
