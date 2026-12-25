#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Light checks that a fresh clone of a release snapshot is whole.
#
#   bash tools/release/verify_snapshot.sh DIR [--no-tree-checks]
#
# DIR is a snapshot made by snapshot.py. It is cloned into a temporary folder (TMPDIR, else /tmp), the checks run
# on the clone, and the clone is removed. DIR itself is only read.
#
#   1. the clone is one commit on `main` and is clean
#   2. RELEASE_MANIFEST.json: every file it lists is there with its size, mode and SHA-256; the clone has no file
#      the manifest does not list; VERSION is the version of the manifest; the git tree of the listed files is the
#      tree the manifest records
#   3. every Python file compiles (one process; nothing is written into the clone). The Python is `python3` of
#      this machine unless PYTHON names another: the nodes may run another version.
#   4. the light checks the tree brings with it, where they exist: `configref.py` (settings reference),
#      `docs/mapref.py` (program map) and `tests/more/tree_names.py` (one flat name space). They read programs and
#      run none. --no-tree-checks leaves them out. A tree that has none of them is not this project's tree and the
#      check is skipped; a tree that has the file at another place fails: the paths here must follow a move.
#
# Not checked here: the tests that need the sandbox and Blender (tests/ck.sh), a dry start, a real run. The last
# line is the verdict, `VERIFY PASS` or `VERIFY FAIL: N checks failed`, and the exit code is 0 only for PASS.
set -u
DIR=${1:?usage: verify_snapshot.sh DIR [--no-tree-checks]}
TREE_CHECKS=1; [ "${2:-}" = "--no-tree-checks" ] && TREE_CHECKS=0
PY=${PYTHON:-python3}
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
[ -e "$DIR/.git" ] || { echo "not a snapshot repository: $DIR"; echo "VERIFY FAIL: nothing was checked"; exit 2; }
T=$(mktemp -d "${TMPDIR:-/tmp}/c2v-verify.XXXXXX") || exit 2
trap 'rm -rf "$T"' EXIT
C=$T/clone
failed=0
ok()  { echo "ok    $*"; }
bad() { echo "FAIL  $*"; failed=$((failed+1)); }

git clone -q --no-hardlinks "$DIR" "$C" 2> "$T/clone.err" || { cat "$T/clone.err"; echo "VERIFY FAIL: the snapshot cannot be cloned"; exit 1; }
echo "clone of $DIR: commit $(git -C "$C" rev-parse HEAD), tree $(git -C "$C" rev-parse 'HEAD^{tree}'), $("$PY" --version 2>&1)"

# 1. one clean commit on main
n=$(git -C "$C" rev-list --count --all)
[ "$n" = 1 ] && ok "history: one commit" || bad "history: $n commits"
b=$(git -C "$C" rev-parse --abbrev-ref HEAD)
[ "$b" = main ] && ok "branch: main" || bad "branch: $b, not main"
s=$(git -C "$C" status --porcelain --ignored | wc -l)
[ "$s" = 0 ] && ok "clean: the clone has nothing but its commit" || bad "clean: $s paths differ from the commit"

# 2. the manifest
if [ -f "$C/RELEASE_MANIFEST.json" ]; then
  "$PY" - "$C" > "$T/manifest.out" 2>&1 <<'PYEOF'
import hashlib, json, os, stat, sys
root = sys.argv[1]
doc = json.load(open(os.path.join(root, 'RELEASE_MANIFEST.json')))
listed = {f['path']: f for f in doc['files']}
wrong = []
for path, f in listed.items():
    full = os.path.join(root, path)
    if not os.path.lexists(full):
        wrong.append('missing: ' + path)
        continue
    st = os.lstat(full)
    if stat.S_ISLNK(st.st_mode):
        data, mode = os.readlink(full).encode(), 'link'
    else:
        data, mode = open(full, 'rb').read(), '755' if st.st_mode & 0o100 else '644'
    if len(data) != f['size'] or hashlib.sha256(data).hexdigest() != f['sha256']:
        wrong.append('other content: ' + path)
    elif mode != f['mode']:
        wrong.append('other mode (%s, listed %s): %s' % (mode, f['mode'], path))
here = set()
for folder, dirs, names in os.walk(root):
    dirs[:] = [d for d in dirs if not (folder == root and d == '.git')]
    here |= {os.path.relpath(os.path.join(folder, n), root).replace(os.sep, '/') for n in names}
wrong += ['not listed: ' + p for p in sorted(here - set(listed) - {'RELEASE_MANIFEST.json'})]
if doc.get('file_count') != len(listed) or doc.get('total_bytes') != sum(f['size'] for f in listed.values()):
    wrong.append('the counts of the manifest do not agree with its list')
version = open(os.path.join(root, 'VERSION')).read().strip() if 'VERSION' in here else None
if version != doc.get('version'):
    wrong.append('VERSION says %s, the manifest %s' % (version, doc.get('version')))
print('%d files listed, %d bytes, version %s, date %s' % (len(listed), doc.get('total_bytes', 0), doc.get('version'), doc.get('date')))
print('TREE ' + str(doc.get('tree')))
for w in wrong[:40]:
    print('WRONG ' + w)
sys.exit(1 if wrong else 0)
PYEOF
  rc=$?
  grep '^WRONG ' "$T/manifest.out" | sed 's/^WRONG /      /'
  [ $rc = 0 ] && ok "manifest: $(head -1 "$T/manifest.out")" || bad "manifest: $(grep -c '^WRONG ' "$T/manifest.out") differences ($(head -1 "$T/manifest.out"))"
  want=$(sed -n 's/^TREE //p' "$T/manifest.out")
  got=$(export GIT_INDEX_FILE="$T/index"; git -C "$C" read-tree HEAD && git -C "$C" rm -q --cached RELEASE_MANIFEST.json && git -C "$C" write-tree)
  [ -n "$got" ] && [ "$got" = "$want" ] && ok "tree: the listed files are the tree of the manifest ($got)" || bad "tree: the listed files give $got, the manifest records $want"
else
  bad "manifest: RELEASE_MANIFEST.json is missing"
fi

# 3. every Python file compiles
"$PY" - "$C" > "$T/compile.out" 2>&1 <<'PYEOF'
import os, sys
root, n, wrong = sys.argv[1], 0, []
for folder, dirs, names in os.walk(root):
    dirs[:] = [d for d in dirs if d != '.git']
    for name in sorted(names):
        if name.endswith('.py'):
            path = os.path.join(folder, name)
            n += 1
            try:
                compile(open(path, 'rb').read(), path, 'exec', dont_inherit=True)
            except (SyntaxError, ValueError) as e:
                wrong.append('%s: %s' % (os.path.relpath(path, root), e))
print('%d Python files' % n)
for w in wrong[:40]:
    print('WRONG ' + w)
sys.exit(1 if wrong or not n else 0)
PYEOF
rc=$?
grep '^WRONG ' "$T/compile.out" | sed 's/^WRONG /      /'
[ $rc = 0 ] && ok "compile: $(head -1 "$T/compile.out") compile" || bad "compile: $(grep -c '^WRONG ' "$T/compile.out") of $(head -1 "$T/compile.out") do not compile"

# 4. the light checks of the tree
if [ $TREE_CHECKS = 1 ]; then
  check() {            # check NAME FILE [ARG ...]: run FILE of the clone, from the clone's root
    local name=$1 file=$2; shift 2
    if [ ! -f "$C/$file" ]; then
      local moved; moved=$(git -C "$C" ls-files -- "${file##*/}" "*/${file##*/}" | head -n 3 | tr '\n' ' ')
      if [ -n "$moved" ]; then bad "$name: the tree has no $file, but it has ${moved% }: this check must follow the move"
      else echo "skip  $name: the tree has no $file"; fi
      return
    fi
    if (cd "$C" && timeout 300 "$PY" "$file" "$@") > "$T/check.out" 2>&1; then ok "$name: $(tail -n 1 "$T/check.out" | cut -c1-150)"
    else bad "$name: $(tail -n 3 "$T/check.out" | cut -c1-400)"; fi
  }
  check "settings reference" configref.py
  check "program map" docs/mapref.py
  check "name space" tests/more/tree_names.py "$C"
else
  echo "skip  the light checks of the tree (--no-tree-checks)"
fi
left=$(git -C "$C" status --porcelain --ignored | wc -l)
[ "$left" = 0 ] || bad "the checks wrote $left paths into the clone"

if [ $failed = 0 ]; then echo "VERIFY PASS"; exit 0; fi
echo "VERIFY FAIL: $failed checks failed"
exit 1
