# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The beat analysis called without naming an ffmpeg uses the binary the install itself uses (lib.FF). It used to
call `ffmpeg` from the PATH, which the compute nodes do not have: an analysis started by hand there failed, while
the film driver, which names the binary, worked. A binary that is named is still the one used, and an install
whose own binary is not there falls back to the PATH."""
from _film import *

work = root / 'beats'
work.mkdir()
clicks(work / 'c100.wav', 100.0, 30.0)
assert lib.FF == ff and os.path.exists(ff)
os.environ['PATH'] = str(work / 'no-such-folder')    # as on a compute node: no ffmpeg in the PATH
b = beatlib.analyse(work / 'c100.wav')
assert b['analysed'] and abs(b['tempo_bpm'] - 100.0) < 1.0, b['tempo_bpm']
assert abs(beatlib.duration(work / 'c100.wav') - 30.0) < 0.1
b = beatlib.main([str(work / 'c100.wav'), str(work / 'out')])                       # the command line, as typed by hand
assert abs(b['tempo_bpm'] - 100.0) < 1.0 and json.loads((work / 'out' / 'beats.json').read_text())['tempo_bpm'] == b['tempo_bpm']
b = beatlib.main(['--ffmpeg', ff, str(work / 'c100.wav'), str(work / 'out2'), '100'])
assert (work / 'out2' / 'BEATS.md').exists()
try:
    beatlib.main([str(work / 'c100.wav'), str(work / 'out3'), '--ffmpeg', str(work / 'not-an-ffmpeg')])
except (OSError, RuntimeError):
    pass
else:
    raise AssertionError('a binary that was named was not the one used')
g = beatlib.main(['--tempo', '96', '--seconds', '60', str(work / 'grid')])            # no file: no ffmpeg at all
assert g['tempo_bpm'] == 96 and (work / 'grid' / 'beats.json').exists()
lib.FF = str(work / 'gone')
assert beatlib.own_ffmpeg() == 'ffmpeg', 'an install without its binary falls back to the PATH'
print('start_beats ok')
