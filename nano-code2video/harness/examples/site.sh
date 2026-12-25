# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Sourced by the launchers of the examples: the few values of the site that a launcher needs.
#
#   . examples/site.sh TREE
#
# Sets SITE_ACCOUNT (the Slurm account), SITE_CPU_PARTITIONS (where a job without a GPU may start), SITE_PY (the
# Python of a compute node: Blender's own), SITE_FILE (the site file in force) and the other values of
# `python3 siteconf.py sh`, and adds SITE_GPU_PARTITIONS: the partitions of the site's 4-GPU session kind (`gpu4`),
# where the one-GPU dry start of examples/minimal is sent.
# Everything comes from the site settings of TREE (docs/SITE.md: the file named in C2V_SITE, else TREE/site.json), so
# no example spells out an account, a partition or a path. Nothing is written into TREE (python3 -B).
_site_tree=${1:?usage: . examples/site.sh TREE}
_site_values=$(python3 -B "$_site_tree/siteconf.py" sh) || { echo "examples/site.sh: no usable site file for $_site_tree (docs/SITE.md)"; return 1 2> /dev/null || exit 1; }
eval "$_site_values"
SITE_GPU_PARTITIONS=$(python3 -B - "$_site_tree" <<'PY'
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import siteconf
words = siteconf.site().kinds['gpu4'][0].split()
print(next(w[2:] if w.startswith('-p') and len(w) > 2 else words[i + 1] for i, w in enumerate(words) if w.startswith('-p')))
PY
) || { echo "examples/site.sh: the site's kind gpu4 names no partition"; return 1 2> /dev/null || exit 1; }
export C2V_SITE=$SITE_FILE SITE_FILE SITE_ACCOUNT SITE_CPU_PARTITIONS SITE_GPU_PARTITIONS SITE_PY
unset _site_tree _site_values
