# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The names the library had before the models and atlases came give what they gave before.

`tests/data/library_trees.json` was written by `_library_trees.py` with the kit of the base tree (0aba9d2) on
2026-12-21: for 14 texture sets (six of them also with other arguments), two uses of `assets.imperfect` and four
environment pictures, a SHA-256 over every node, property, value, link and picture of the node tree the kit
made, and the answers of `info`, `path` and `light_of` for those names.

1. The same script with this tree's kit gives the same fingerprints and the same answers.
2. The lists (`names`, `find`) hold the old names in the old order; new items may stand between them.
3. The code of `kit/assets.py` from its first import to the section of the models is the base's, character for
   character (only the header above it and the sections after it are new).
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

# The base code with the sandbox home renamed (v0.1.0): one line differs from the digest 520d6f80... of the base kit,
# `ROOT = os.environ.get('C2V_ASSETS') or '/home/c2v/assets'`, where the base named the home of its first user.
BASE_CODE = 'ff51bbafd52f5ee8ecd81b00cde216832f40a9846e88be9ba1afd149f30adc53'
MARK = '\n\n\n# ---------------------------------------------------------------- scanned models'

before = json.loads((tree / 'tests' / 'data' / 'library_trees.json').read_text())
out = root / 'now.json'
cmd = ['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_library_trees.py'),
       '--', str(tree / 'kit'), str(out)]
p = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
assert p.returncode == 0 and out.exists(), p.stdout[-3000:]
now = json.loads(out.read_text())

# ---------------------------------------------------------------- 1. the same trees, the same answers
assert set(now['trees']) == set(before['trees']) and len(before['trees']) >= 40
differ = [k for k in sorted(before['trees']) if now['trees'][k] != before['trees'][k]]
assert not differ, ('these calls make another node tree than before', differ)
for k in sorted(before['lookups']):
    if k != 'find':
        assert now['lookups'][k] == before['lookups'][k], (k, now['lookups'][k], before['lookups'][k])
print('trees: %d calls give the node trees of the base kit; %d look-ups answer the same' % (len(before['trees']), len(before['lookups']) - 1))

# ---------------------------------------------------------------- 2. the old names, in the old order
for kind, old in before['old'].items():
    kept = [n for n in now['old'][kind] if n in set(old)]
    assert kept == old, (kind, [n for n in old if n not in now['old'][kind]][:5])
for q, old in before['lookups']['find'].items():
    kept = [n for n in now['lookups']['find'][q] if n in set(old)]
    assert kept == old, (q, old, now['lookups']['find'][q])
print('lists: %s old names are all there, in the old order' % ', '.join('%d %s' % (len(v), k) for k, v in sorted(before['old'].items())))

# ---------------------------------------------------------------- 3. the old code
text = (tree / 'kit' / 'assets.py').read_text()
assert text.count('"""\nimport json\n') == 1 and text.count(MARK) == 1
code = text.split('"""\nimport json\n', 1)[1].split(MARK, 1)[0].rstrip('\n') + '\n'
assert hashlib.sha256(code.encode()).hexdigest() == BASE_CODE, 'the code of kit/assets.py before the models section is not the base code'
print('code: the part of kit/assets.py before the models section is the base code')
print('library_same: ok')
