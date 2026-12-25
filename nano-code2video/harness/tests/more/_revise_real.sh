#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

#SBATCH -c 16
#SBATCH --mem=48G
#SBATCH -t 150
#SBATCH -J c2v-ck
# (The account, the partitions and the folder of this log are this site's: submit with tools/job.sh, which reads them
# from the site file; the log is JOB_LOGS/ck-JOBID.out unless `-o FILE` is given. The result folder follows the tree.)
# The revise path on real delivered scenes of a film, in the sandbox on a compute node: no model session, no GPU.
#   tools/job.sh tests/more/_revise_real.sh TREE SPEC [NAME]
# TREE: the install or a worktree of it. SPEC: a JSON file as tests/more/_revise_real.py reads it, with `film` the
# folder that holds the delivered scene runs (it is shown read-only inside the sandbox, and SPEC is rewritten to
# that place). Result: exp/v4ck/NAME-JOBID/log/cmd.out and work/real/ (survey.json, result.json, the runs).
# The delivered runs are never written: they are bound read-only, and their file list with sizes and times is
# compared before and after.
set -u
TREE=$(readlink -f "$1"); SPEC=$(readlink -f "$2"); NAME=${3:-real}
H=${C2V_ROOT:-$(dirname "$(dirname "$TREE")")}       # the harness root: the folder two above the tree (ROOT/exp/NAME), or C2V_ROOT
SITE=$(python3 "$TREE/siteconf.py" sh) || exit 78; eval "$SITE"; PY=$SITE_PY      # the nodes' Python, from the site file (docs/SITE.md)
D=$H/exp/v4ck/$NAME-${SLURM_JOB_ID:-$$}
[ -e "$D" ] && { echo "$D exists"; exit 1; }
mkdir -p "$D/work/tree" "$D/work/harness" "$D/work/real" "$D/home" "$D/cache" "$D/log"
date '+%F %T start'; echo "tree $TREE $(git -C "$TREE" rev-parse --short HEAD 2>/dev/null) $(git -C "$TREE" status --porcelain 2>/dev/null | wc -l) uncommitted"
tar -C "$TREE" --exclude=.git --exclude=__pycache__ -cf - . | tar -C "$D/work/tree" -xf -
tar -C "$TREE" --exclude=.git --exclude=__pycache__ --exclude=tests --exclude='lensing_*.npy' -cf - . | tar -C "$D/work/harness" -xf -
cp "$SITE_FILE" "$D/work/tree/site.json"; cp "$SITE_FILE" "$D/work/harness/site.json"      # the sandbox clears the environment: the site file goes in with the tree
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
FILM=$("$PY" - "$SPEC" "$D/work/spec.json" <<'PYEOF'
import json, sys
spec = json.load(open(sys.argv[1]))
print(spec['film'])
spec['film'] = '/home/c2v/work/film'
json.dump(spec, open(sys.argv[2], 'w'))
PYEOF
)
RUNS=$("$PY" -c "import json,sys; print(' '.join(s['run'] for s in json.load(open(sys.argv[1]))['scenes']))" "$SPEC")
print_of() { for r in $RUNS; do (cd "$FILM/$r" && find . -printf '%P %s %T@\n' | sort | sha256sum | cut -c1-64); done; }
BEFORE=$(print_of)
cat > "$D/work/CMD.sh" <<EOS
cd ~/work
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
py=\$HOME/blender/4.5/python/bin/python3.11
\$py tree/tests/more/_revise_real.py ~/work/tree ~/work/spec.json ~/work/real; echo "revise_real rc \$?"
EOS
CUDA_VISIBLE_DEVICES=-1 BOX_RO="$FILM:film" timeout -k 10 8400 "$TREE/tests/box3.sh" "$D/work" "$D/home" "$D/cache" bash /home/c2v/work/CMD.sh > "$D/log/cmd.out" 2>&1
rc=$?
AFTER=$(print_of)
if [ "$BEFORE" = "$AFTER" ]; then echo "delivered runs untouched: PASS ($RUNS)" >> "$D/log/cmd.out"; else echo "delivered runs untouched: FAIL" >> "$D/log/cmd.out"; fi
echo "{\"rc\": $rc, \"end\": $(date +%s)}" > "$D/log/exit.json"
tail -c 6000 "$D/log/cmd.out"; echo "result folder $D"; date '+%F %T end'
