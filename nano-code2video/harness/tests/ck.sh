#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 8
#SBATCH --mem=24G
#SBATCH -t 60
#SBATCH -J c2v-ck
# (The account, the partitions and the folder of this log are this site's: submit with tools/job.sh, which reads them
# from the site file; the log is JOB_LOGS/ck-JOBID.out unless `-o FILE` is given. The result folder follows the tree.)
# The tests of a harness tree, in a sandbox on a compute node: no model session, no login, no GPU.
#   tools/job.sh tests/ck.sh TREE [NAME] ["TEST TEST ..."]
# TREE: the install or a worktree of it (absolute path). NAME: a label for the result folder. The third argument
# picks tests by file name without ".py" (default: all of tests/core and tests/more).
# Result: exp/v4ck/NAME-JOBID/log/cmd.out, one line per test, and work/log.TEST for each. The last line printed is
# the verdict of the run (RESULT PASS|FAIL: how many ran, passed, failed, timed out), and the exit code (also the rc
# of log/exit.json) is 0 only for RESULT PASS.
set -u
TREE=$(readlink -f "$1"); NAME=${2:-ck}; SEL=${3:-}
H=${C2V_ROOT:-$(dirname "$(dirname "$TREE")")}       # the harness root: the folder two above the tree (ROOT/exp/NAME), or C2V_ROOT
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
D=$H/exp/v4ck/$NAME-${SLURM_JOB_ID:-$$}
[ -e "$D" ] && { echo "$D exists"; exit 1; }
mkdir -p "$D/work/tree" "$D/work/harness" "$D/home" "$D/cache" "$D/log"
date '+%F %T start'; echo "tree $TREE $(git -C "$TREE" rev-parse --short HEAD 2>/dev/null) $(git -C "$TREE" status --porcelain 2>/dev/null | wc -l) uncommitted"
tar -C "$TREE" --exclude=.git --exclude=__pycache__ -cf - . | tar -C "$D/work/tree" -xf -
tar -C "$TREE" --exclude=.git --exclude=__pycache__ --exclude=tests --exclude='lensing_*.npy' -cf - . | tar -C "$D/work/harness" -xf -
cp "$SITE_FILE" "$D/work/tree/site.json"; cp "$SITE_FILE" "$D/work/harness/site.json"      # the sandbox clears the environment: the site file goes in with the tree
FORB=${C2V_FORBIDDEN:-$(dirname "$SITE_FILE")/forbidden_patterns.txt}      # this site's private list of what the tree must not name, if it has one (tests/more/site_clean.py)
if [ -f "$FORB" ]; then cp "$FORB" "$D/work/tree/forbidden_patterns.txt"; fi
"$PY" - "$D/work/harness/kit/cuda_setup.py" <<'PYEOF'
import sys
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
old = '    if not names:\n        raise RuntimeError("no CUDA device found")\n'
new = ('    if not names:\n        # TEST SANDBOX ONLY (no GPU on this node): fall back to the CPU. Not part of production.\n'
       '        scene = scene or bpy.context.scene\n        scene.render.engine = "CYCLES"\n'
       '        scene.cycles.device = "CPU"\n        scene.cycles.use_auto_tile = False\n        return ["CPU (fallback, sandbox)"]\n')
assert old in s
p.write_text(s.replace(old, new))
PYEOF
# The loop is tests/ckloop.sh of the copied tree. Its last line is the verdict (RESULT PASS|FAIL: ran, passed, failed,
# timed out) and its exit code agrees with it. A run that was stopped before that line (the limit below, a node that
# went) is a failure that says so; a line that a test printed is no verdict, because the exit code must agree.
CUDA_VISIBLE_DEVICES=-1 timeout -k 10 3300 "$TREE/tests/box3.sh" "$D/work" "$D/home" "$D/cache" bash /home/c2v/work/tree/tests/ckloop.sh "$SEL" > "$D/log/cmd.out" 2>&1
rc=$?
last=$(tail -n 1 "$D/log/cmd.out")
case "$rc:$last" in
  "0:RESULT PASS: "*|[1-9]*":RESULT FAIL: "*) ;;
  *) [ "$rc" -eq 0 ] && rc=1
     last="RESULT FAIL: the run ended with rc $rc before its verdict (124: at its limit of 3300 s), after $(grep -cE '^[A-Za-z0-9_-]+ (PASS|FAIL) [0-9]+ s' "$D/log/cmd.out") tests; the tests behind them did not run";;
esac
echo "{\"rc\": $rc, \"end\": $(date +%s)}" > "$D/log/exit.json"
cat "$D/log/cmd.out"; echo "result folder $D"; date '+%F %T end'
echo "$last"
exit $rc
