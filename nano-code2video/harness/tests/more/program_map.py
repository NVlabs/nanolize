# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The installed programs have one up-to-date map. No scheduler is imported."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / 'docs'))
import mapref

assert (root / 'docs/MAP.md').read_bytes() == mapref.render().encode(), 'run python3 docs/mapref.py --update'

# A miniature theatre. A local import, a relative import, a shell command
# and an ambiguous name in the instructions give different edges.
stage, light, fold, draw, show, note = map(Path, (
    'stage.py', 'light.py', 'paper/build.py', 'set/build.py', 'show.sh', 'notes.md'))
texts = {stage: 'def cue():\n    import light as lamp\n', light: 'raise RuntimeError()',
         fold: 'from . import color\n', draw: '', show: 'python3 paper/build.py\n',
         note: 'Read build.py and light.py.\n', Path('paper/color.py'): ''}
imported, named = mapref.references(set(texts) - {note}, texts)
assert imported == {light: {stage}, Path('paper/color.py'): {fold}}, imported
assert named == {fold: {show}, light: {note}}, named
print('The map agrees with the tree and distinguishes imports from mentions.')

# Every program in the map contributes to the pin, even in a new directory.
sys.path.insert(0, str(root))
import c2vtree  # noqa: E402
import release

with patch.object(release, 'file_id', wraps=release.file_id) as read:
    release.programs()
    pinned = {call.args[0].relative_to(root) for call in read.call_args_list}
    missing = set().union(*mapref.inventory().values()) - pinned
    assert not missing, sorted(missing)

with tempfile.TemporaryDirectory() as tmp, patch.object(release, 'ROOT', Path(tmp)):
    for folder in ('roles', 'judge', 'kit', 'hero', 'tools/new', 'stage/paper'):
        (Path(tmp) / folder).mkdir(parents=True)
    before = release.programs()
    for filename in ('stage/paper/fold.py', 'tools/new/raise.sh'):
        p = Path(tmp) / filename
        p.write_bytes(b'# dark')
        first = release.programs()
        assert first != before, filename
        st = p.stat()
        p.write_bytes(b'# dawn')
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        assert release.programs() != first, filename
        p.unlink()
        assert release.programs() == before
print('Every mapped program is pinned and a change in a new folder changes the pin.')
