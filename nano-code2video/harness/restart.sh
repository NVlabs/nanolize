#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Make the scheduler of a run start again from the code and config.json on disk (sessions keep running).
# It works through the lease: a newer term file makes the running scheduler stop within 5 s; when its heartbeat is
# 45 s old a node starts a new one, which replays the journal and continues the stage it was in.
#   restart.sh RUN [RUN ...]
for RUN in "$@"; do
  python3 "$(dirname "$(readlink -f "$0")")/pool/release.py" "$RUN" || exit 1
done
for RUN in "$@"; do
  L="$RUN/lease"
  last=$(ls "$L" | grep -E '^term-[0-9]+$' | sort | tail -n 1 | sed 's/term-0*//')
  next=$(printf 'term-%06d' $(( ${last:-0} + 1 )))
  ( set -o noclobber; echo "restart by hand $(date '+%F %T')" > "$L/$next" ) && echo "$(basename "$RUN"): $next written" &&
    python3 "$(dirname "$(readlink -f "$0")")/records.py" "$RUN" note "restart of the scheduler ($next)" > /dev/null
done
