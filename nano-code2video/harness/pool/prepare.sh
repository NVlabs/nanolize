#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Prepare one pilot run:  prepare.sh RUN [N_HI=50] [N_MED=110]
#   RUN/homes/hi/NNN   CODEX_HOMEs for production sessions (effort high), one per session
#   RUN/homes/med/NNN  CODEX_HOMEs for review sessions (effort medium)
# NO_AUTH=1 makes empty homes (plumbing tests with stand-in sessions).
set -euo pipefail
RUN=$1; NH=${2:-50}; NM=${3:-110}
P=$(dirname "$(dirname "$(readlink -f "$0")")"); AB=$P/../skillab
mkdir -p "$RUN/homes/hi" "$RUN/homes/med" "$RUN/q/todo" "$RUN/q/run" "$RUN/q/done" "$RUN/q/agents"
mk() {  # mk DIR EFFORT
  if [ -n "${NO_AUTH:-}" ]; then mkdir -p "$1"; else python3 "$AB/mkhome.py" "$1" --effort "$2" > /dev/null; fi
}
for i in $(seq -w 1 "$NH"); do mk "$RUN/homes/hi/$i" high; done
for i in $(seq -w 1 "$NM"); do mk "$RUN/homes/med/$i" medium; done
echo "prepared $RUN: $(ls "$RUN/homes/hi" | wc -l) + $(ls "$RUN/homes/med" | wc -l) homes"
