# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The size limit of a judge's pictures (judge_max_px) is part of the question. Before, a seat that had been asked
with one limit was taken as answered when the limit changed: the cached ballot of a judge who saw the pictures at
another size was counted as if it had seen the new ones."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import struct
import zlib
import ask

ask.FF = ff
lib.pace = lambda: None
for i in range(8):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)


def png(path, pixel, w=64, h=64):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


pics = [(png(root / 'A.png', lambda x, y: (x * 3, y * 3, 90)), 'LEFT.png'), (png(root / 'B.png', lambda x, y: (y * 3, x * 3, 90)), 'RIGHT.png')]
asks = lambda name, model: lib.judge(name, 'Which?', pics, 'better_schema.json', model=model)

lib.C.CFG = dict(control_share=0)
asks('q1', 'claude')
asks('q2', 'codex')
assert lib.read_json(run / 'tasks/q1.json')['max_px'] == 1920
asks('q1', 'claude')                                # a scheduler that starts again asks the same question: nothing new
lib.C.CFG = dict(control_share=0, judge_max_px=1280)
try:
    asks('q1', 'claude')
except lib.QuestionChanged:
    pass
else:
    raise AssertionError('a seat asked with another picture size limit was taken as the same question (the journal says %s px)'
                         % lib.read_json(run / 'tasks/q1.json')['max_px'])
asks('q2', 'codex')                                 # a Codex judge opens the files itself: the limit is not its question
asks('q3', 'claude')
assert lib.read_json(run / 'tasks/q3.json')['max_px'] == 1280
print('review_question_px ok')
