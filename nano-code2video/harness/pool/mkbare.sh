#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The kit of an experiment arm that gets no craft cards and no craft libraries: the same tools, nothing else.
set -euo pipefail
P=$(dirname "$(dirname "$(readlink -f "$0")")")
mkdir -p "$P/kit_bare"
for f in "$P"/kit/*; do
  n=$(basename "$f")
  case "$n" in cards|craft.py|filmlook.py|__pycache__|AGENTS.md) continue;; esac
  cp -f "$f" "$P/kit_bare/$n"
done
python3 - "$P" <<'PY'
import sys, re
from pathlib import Path
p = Path(sys.argv[1])
t = (p / 'kit' / 'AGENTS.md').read_text()
i, j = t.index('- `~/kit/` is read-only and holds what is given to you:'), t.index('- `ffmpeg` is on PATH')
(p / 'kit_bare' / 'AGENTS.md').write_text(t[:i] + t[j:])
PY
ls "$P/kit_bare"
