# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A stopped scheduler can leave a set between renames or a prepared session just short of submission."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

redo = module('redo')
write(run / 'stage/3-look.json', dict(_start=1, _end=2))
(run / 'set_r1').mkdir()
name = 'region_loom.py'
source = run / 'set_r1' / name
source.write_text('# old spacing\n')


def prepare():
    return lib.new_session('r2_loom', 'round two', 'round2 LOOM', files=[(source, 'out/' + name)],
                           pool=None, agents=False, warm=False)


def again():
    (run / 'failed.flag').touch()
    sys.argv = ['redo.py', str(run), '--from', '4-shots']
    redo.main()


# The first try got a folder with immutable inputs. The job was never handed out.
d = prepare()
old = lib.new_session('previous', '', 'code', pool=None, agents=False, warm=False)
os.utime(old / '.made', (1, 1))
source.write_text('# corrected spacing\n')
again()
assert (old / '.made').is_file()
assert not d.exists(), 'an unsubmitted round-two session still pins the old set'
assert next(run.glob('redo-*/s/r2_loom/inputs/out/' + name)).read_text() == '# old spacing\n'
assert (prepare() / 'work/out' / name).read_text() == source.read_text()

# reset_set had put aside the partial set but died before the next rename.
(run / 'set').rename(root / 'partial')
source.write_text('# third spacing\n')
again()
assert (run / 'set' / name).read_text() == source.read_text()
assert not (run / 'failed.flag').exists()
print('redo_interrupted ok')
