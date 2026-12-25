# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Control twins and the votes that count. judged() waits for the twins of its own seats, not for every twin asked
so far: the twin of an advisory seat (a pilot's shadow judge, which nobody passes through judged) or of another
contest must not hold a binding vote back, and its line in the report must not be written without a look at it."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import struct
import zlib
import ask

ask.FF = ff
lib.pace = lambda: None
for i in range(60):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)


def png(path, pixel, w=64, h=64):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


pics = [(png(root / 'A.png', lambda x, y: (x * 3, y * 3, 90)), 'LEFT.png'), (png(root / 'B.png', lambda x, y: (y * 3, x * 3, 90)), 'RIGHT.png')]
valid, twin = dict(better='R', reason='The left frame is flatter.'), dict(better='L', reason='The left one is sharper.')
seat = lambda name: (name, 'Which?', pics, 'better_schema.json', 'codex')
waited, silent = [], set()


def end(name, ans):
    d = run / 's' / name
    if (d / 'gen').exists():
        return
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
    if ans is None:
        return record(d, rc=1, kind='codex')
    write(d / 'work/answer.json', ans)
    record(d, kind='codex')


def wait(names):
    waited.append(sorted(names))
    for n in names:
        end(n, None if n in silent else twin if n.endswith('k') else valid)


lib.wait = wait
lines = lambda: [json.loads(x) for x in (run / 'reports/controls.jsonl').read_text().splitlines()]

# ---- 1. an advisory seat with a twin is out; a binding seat is judged: it waits for its own twin only
lib.C.CFG = dict(control_share=1.0)
lib.C.CTL.clear()
lib.judge('s1_card', 'Which? (with the card)', pics, 'better_schema.json', model='codex')
lib.judge('b1', 'Which?', pics, 'better_schema.json', model='codex')
assert sorted(lib.C.CTL) == ['b1k', 's1_cardk']
got = lib.judged([seat('b1')])
assert got == dict(b1=valid) and waited == [['b1', 'b1k']], 'a binding vote waited for the twin of another seat: %s' % waited
assert sorted(lib.C.CTL) == ['s1_cardk'], 'the twin that is still out is kept for later'
assert [(x['control'], x['seat'], x['answer']['better'], x['seat_answer']['better']) for x in lines()] == [('b1k', 'b1', 'L', 'R')], lines()

# ---- 2. that twin has ended by the next vote: it is written down then, and still not waited for
end('s1_cardk', twin)
lib.C.CFG = dict(control_share=0)
lib.judge('b2', 'Which?', pics, 'better_schema.json', model='codex')
assert lib.judged([seat('b2')]) == dict(b2=valid) and waited[-1] == ['b2'] and not lib.C.CTL
assert [(x['control'], x['seat'], x['answer']['better'], x['seat_answer']) for x in lines()[1:]] == [('s1_cardk', 's1_card', 'L', None)], lines()

# ---- 3. a seat without an answer is asked again: the twin of the second asking is waited for with it and written
# down next to the answer that counted
lib.C.CFG = dict(control_share=1.0)
silent.update(['b3', 'b3k'])
lib.judge('b3', 'Which?', pics, 'better_schema.json', model='codex')
assert lib.judged([seat('b3')]) == dict(b3=valid) and waited[-2:] == [['b3', 'b3k'], ['b3r', 'b3rk']] and not lib.C.CTL, (waited, lib.C.CTL)
assert [(x['control'], x['seat'], x['answer'], x['seat_answer']) for x in lines()[2:]] == [
    ('b3k', 'b3', None, {'better': 'R'}), ('b3rk', 'b3r', {'better': 'L'}, {'better': 'R'})], lines()[2:]
print('review_twins ok')
