# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How judges are asked: pictures inside the first message, the same picture twice, control twins."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import base64
import struct
import zlib
import ask
import records

ask.FF = ff
DATA = tree / 'tests' / 'data' / 'pool'
lib.pace = lambda: None
for i in range(60):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)


def png(path, w, h, pixel):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


def agent_head(pool):
    """The node agent's functions without its main loop (as tests/core/11-release.py loads it)."""
    old = sys.argv
    sys.argv = ['agent.py', str(pool), '10']
    ns = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
    exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ns)
    sys.argv = old
    return ns


A = png(root / 'A.png', 64, 64, lambda x, y: (x * 3, y * 3, 90))
B = png(root / 'B.png', 64, 64, lambda x, y: (y * 3, x * 3, 90))
pics = [(A, 'LEFT.png'), (B, 'RIGHT.png')]
valid = dict(better='R', reason='The left frame is flatter.')

# ---------------------------------------------------------------- 1. a Claude judge gets its pictures inside its first message
lib.C.CFG = dict(control_share=0)
d = lib.judge('ja', 'Which?', pics, 'better_schema.json', model='claude')
t = lib.C.SUB['ja']
assert t['kind'] == 'claude' and t['images'] == ['LEFT.png', 'RIGHT.png'] and t['tools'] == '' and t['max_px'] == 1920, t
prompt = (d / 'PROMPT.md').read_text()
assert prompt == 'The pictures are attached to this message, in this order: LEFT.png, RIGHT.png.\n\nWhich?', prompt
line, receipt = ask.first_message(prompt, d / 'work', t['images'])
msg = json.loads(line)
content = msg['message']['content']
assert msg['type'] == 'user' and [c['type'] for c in content] == ['text', 'text', 'image', 'text', 'image'], 'shape of the message'
assert content[0]['text'] == prompt and content[1]['text'] == 'LEFT.png:' and content[3]['text'] == 'RIGHT.png:'
assert base64.b64decode(content[2]['source']['data']) == A.read_bytes() and base64.b64decode(content[4]['source']['data']) == B.read_bytes()
assert content[2]['source']['media_type'] == 'image/png'
attached = lib.read_json(d / 'attachments.json')
assert [p['sha256'] for p in receipt['pictures']] == [attached['LEFT.png'], attached['RIGHT.png']] and not receipt['pictures'][0]['reduced']

ag = agent_head(root)
cmd, wiring = ag['command'](t, d, d / 'work')
assert wiring == 'session' and cmd[cmd.index('--input-format') + 1] == 'stream-json' and cmd[cmd.index('--tools') + 1] == '', cmd
assert 'Read' not in cmd and '-i' not in cmd and '--json-schema' in cmd
f = ag['session_input'](t, d, d / 'work', d / 'PROMPT.md', '')
assert f.read() == line.encode(), 'the node feeds the session the message with the pictures'
f.close()
assert lib.read_json(d / 'log' / 'sent.json') == receipt, 'the node keeps a receipt of what it put into the message'
codex = lib.judge('jc', 'Which?', pics, 'better_schema.json', model='codex')
tc = lib.C.SUB['jc']
assert not ag['inline'](tc) and '--input-format' not in ag['command'](tc, codex, codex / 'work')[0]
f = ag['session_input'](tc, codex, codex / 'work', codex / 'PROMPT.md', '')
assert f.read() == 'Which?'
f.close()
lib.C.CFG = dict(control_share=0, judge_inline=False)          # the earlier way stays available
old = lib.judge('jold', 'Which?', pics, 'better_schema.json', model='claude')
assert lib.C.SUB['jold']['tools'] == 'Read' and not lib.C.SUB['jold'].get('images') and 'Read tool' in (old / 'PROMPT.md').read_text()
lib.C.CFG = dict(control_share=0)


def deliver(name, ans=valid, receipt=True, tools=('StructuredOutput',), extra_tool=None, result=None, kind='claude'):
    """What a node leaves of a judge session: its answer, its events and, for a Claude judge, the receipt."""
    d = run / 's' / name
    if (d / 'gen').exists():                         # a scheduler that asks again finds the session as it ended
        return
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
    write(d / 'work/answer.json', ans)
    if kind == 'claude':
        events = [json.loads(x) for x in (DATA / 'claude_inline.jsonl').read_text().replace('@ANSWER@', json.dumps(ans)).splitlines()]
        events[0]['tools'] = list(tools)
        if extra_tool:
            events.insert(1, dict(type='assistant', message=dict(id='msg_00', content=[dict(type='tool_use', id='t0', name=extra_tool, input={})])))
        if result is not None:
            events[-1]['structured_output'] = result
        (d / 'log/events.jsonl').write_text('\n'.join(map(json.dumps, events)))
        if receipt:
            _, rc = ask.first_message((d / 'PROMPT.md').read_text(), d / 'inputs', lib.C.SUB[name]['images'])
            if receipt == 'wrong':
                rc['pictures'][0]['sha256'] = '0' * 64
            write(d / 'log/sent.json', rc)
    return record(d, kind=kind)


def seat(name, first, second=None, model='claude'):
    q = (name, 'Which?', pics, 'better_schema.json', model)
    lib.judge(*q[:4], model=model)
    seen = []

    def wait(names):
        seen.extend(names)
        for n in names:
            deliver(n, kind=model, **(first if n == name else second or {}))
    lib.wait = wait
    return lib.judged([q])[name], seen


assert seat('s1', {}) == (valid, ['s1']), 'a delivered ballot counts'
assert seat('s2', dict(receipt=False), {}) == (valid, ['s2', 's2r']), 'no receipt: the seat is asked again'
assert seat('s3', dict(receipt='wrong'), dict(receipt='wrong')) == (None, ['s3', 's3r']), 'a receipt for other pictures never counts'
assert seat('s4', dict(extra_tool='Read'), {}) == (valid, ['s4', 's4r']), 'a session that used a tool is not this call'
assert seat('s5', dict(tools=('Read', 'StructuredOutput')), {}) == (valid, ['s5', 's5r']), 'a session that had a tool is not this call'
assert seat('s6', dict(result=dict(better='L', reason='another answer')), {}) == (valid, ['s6', 's6r']), 'the answer must be the one the session gave'

# a picture over the limits is reduced, and every picture of the call with it
big = png(root / 'big.png', 2400, 40, lambda x, y: (x % 251, (x * 7 + y) % 251, 40))
shutil.copyfile(A, root / 'small.png')
line, rc = ask.first_message('q', root, ['big.png', 'small.png'])
sent = [base64.b64decode(c['source']['data']) for c in json.loads(line)['message']['content'] if c['type'] == 'image']
assert all(p['reduced'] and p['media_type'] == 'image/jpeg' for p in rc['pictures']) and ask.size_of(sent[0]) == (1920, 32), (rc, ask.size_of(sent[0]))
assert ask.size_of(sent[1]) == (64, 64) and rc['pictures'][0]['sha256'] != rc['pictures'][0]['sent_sha256'] and rc['pictures'][0]['size'] == [2400, 40]

# ---------------------------------------------------------------- 2. the same picture twice is not sent
base = lambda x, y: (60 + x, 60 + y, 90)
S1 = png(root / 'S1.png', 64, 64, base)
S2 = png(root / 'S2.png', 64, 64, lambda x, y: tuple(c + (x < 6 and y < 6) for c in base(x, y)))            # one level, 36 pixels
S3 = png(root / 'S3.png', 64, 64, lambda x, y: tuple(c + 60 * (x < 2 and y < 2) for c in base(x, y)))       # 60 levels, 4 pixels
S4 = png(root / 'S4.png', 64, 64, lambda x, y: tuple(c + (x >= 32) for c in base(x, y)))                    # one level, half the picture
m = ask.difference(S1, S2)
assert m[1] == 1 and abs(m[0] - 36 / 4096) < 1e-6 and m[2] == 0 and ask.same(m), m
m3, m4 = ask.difference(S1, S3), ask.difference(S1, S4)
assert m3[1] == 60 and m3[0] < ask.SAME_MEAN and not ask.same(m3), 'a small bright difference is a difference (the peak)'
assert m4[1] == 1 and abs(m4[0] - 0.5) < 1e-6 and not ask.same(m4), 'a faint difference all over is a difference (the mean)'
assert ask.difference(S1, big) is None and ask.difference(S1, root / 'config.none') is None, 'what cannot be compared is not the same'
folders = lambda: sorted(p.name for p in (run / 's').iterdir())
before = folders()
pair = lambda b: [(S1, 'LEFT.png'), (b, 'RIGHT.png')]
assert lib.judge('i_same', 'Which?', pair(S2), 'lookv_schema.json', model='codex') is None
assert lib.judge('i_copy', 'Which?', pair(S1), 'pair_schema.json', model='claude') is None
assert folders() == before and 'i_same' not in lib.C.SUB and not (run / 'tasks/i_same.json').exists(), 'nobody is asked'
assert lib.judge('i_peak', 'Which?', pair(S3), 'lookv_schema.json', model='codex') is not None
assert lib.judge('i_mean', 'Which?', pair(S4), 'lookv_schema.json', model='codex') is not None
assert lib.judge('i_cont', 'Same film?', pair(S1), 'cont_schema.json', model='codex') is not None, 'a question without "tie" is always asked'
assert lib.judge('i_one', 'Photo?', [(S1, 'FRAME.png')], 'photo_schema.json', model='codex') is not None
lib.wait = lambda names: [deliver(n, dict(better='L', more_real='tie', reason='The left one has more grain.'), kind='codex') for n in names]
rows = [('i_same', 'Which?', pair(S2), 'lookv_schema.json', 'codex'), ('i_copy', 'Which?', pair(S1), 'pair_schema.json', 'claude'),
        ('i_peak', 'Which?', pair(S3), 'lookv_schema.json', 'codex')]
got = lib.judged(rows)
same = got['i_same']
assert same['identical'] is True and same['better'] == 'tie' and same['more_real'] == 'tie' and 'identical pictures' in same['reason'], same
assert same['measure'] == dict(mean=round(36 / 4096, 4), peak=1, share=0.0) and same['model'] == 'codex'
assert {k: got['i_copy'][k] for k in ('more_things', 'finer_detail', 'better_frame', 'identical')} == dict(more_things='tie', finer_detail='tie', better_frame='tie', identical=True)
assert got['i_copy']['measure']['peak'] == 0 and got['i_peak']['better'] == 'L' and 'identical' not in got['i_peak']
assert lib.votes_for([(got[n].get('better'), False) for n in ('i_same', 'i_peak')]) == [1, 0, 1], 'identical is a tie: a vote for neither side'
assert not any(n.startswith(('i_samer', 'i_copyr')) for n in folders()), 'an identical seat is never asked again'
assert sorted(lib.read_json(run / 'reports/identical.json')) == ['i_copy', 'i_same']
lib.judged(rows)
assert sum(1 for e in records.read(run) if e['ev'] == 'identical') == 2, 'written down once'
lib.C.CFG = dict(control_share=0, same_pairs=False)
assert lib.judge('i_off', 'Which?', pair(S2), 'lookv_schema.json', model='codex') is not None, 'switched off: every pair is asked'
lib.C.CFG = dict(control_share=0, same_peak=60, same_mean=1.0)
assert lib.judge('i_wide', 'Which?', pair(S3), 'lookv_schema.json', model='codex') is None, 'the limits are the run\'s to set'

# ---------------------------------------------------------------- 3. control twins: report only
picks = [ask.is_control('seat%d' % i, 0.05) for i in range(4000)]
assert picks == [ask.is_control('seat%d' % i, 0.05) for i in range(4000)] and 120 < sum(1 for p in picks if p[0]) < 280, 'a steady 5 %'
assert {p[1] for p in picks} == {0, 1} and not any(ask.is_control('seat%d' % i, 0)[0] for i in range(200))
lib.C.CFG = dict(control_share=1.0)
lib.C.CTL.clear()
qc, qd = ('kc', 'Which?', pics, 'better_schema.json', 'codex'), ('kd', 'Which?', pics, 'better_schema.json', 'claude')
lib.judge(*qc[:4], model='codex')
lib.judge(*qd[:4], model='claude')
assert sorted(lib.C.CTL) == ['kck', 'kdk'] and lib.C.SUB['kdk']['kind'] == 'claude' and lib.C.SUB['kdk']['tools'] == ''
for k in ('kck', 'kdk'):
    left, right = (run / 's' / k / 'inputs/LEFT.png').read_bytes(), (run / 's' / k / 'inputs/RIGHT.png').read_bytes()
    assert left == right and left in (A.read_bytes(), B.read_bytes()), 'a control shows one picture on both sides'
    assert (run / 's' / k / 'PROMPT.md').read_text() == (run / 's' / k[:-1] / 'PROMPT.md').read_text(), 'and asks the same question'
seen = []


def wait(names):
    seen.extend(names)
    for n in names:
        deliver(n, dict(better='L', reason='The left one is sharper.') if n.endswith('k') else valid, kind=lib.C.SUB[n]['kind'])


lib.wait = wait
got = lib.judged([qc, qd])
assert got == dict(kc=valid, kd=valid) and sorted(seen) == ['kc', 'kck', 'kd', 'kdk'], 'the twins are waited for and returned to nobody'
assert not lib.C.CTL
lines = [json.loads(x) for x in (run / 'reports/controls.jsonl').read_text().splitlines()]
assert sorted((x['control'], x['seat'], x['model'], x['answer']['better'], x['seat_answer']['better']) for x in lines) == [
    ('kck', 'kc', 'codex', 'L', 'R'), ('kdk', 'kd', 'claude', 'L', 'R')], lines
rep = ask.controls([run])
assert rep['codex'] == dict(asked=1, no_answer=0, questions=1, tie=0, L=1, R=0, side_share=1.0, left_of_sides=1.0) and rep['claude']['L'] == 1, rep
lib.C.CFG = dict(control_share=0)
lib.judge('ke', 'Which?', pics, 'better_schema.json', model='codex')
assert not lib.C.CTL and not (run / 's/kek').exists()
lib.C.CFG = dict(control_share=1.0)
before, n = len(os.listdir(run / 'homes/med')), 0     # the prepared homes are for the seats that count
while len(os.listdir(run / 'homes/med')) > 12:
    lib.judge('kf%d' % n, 'Which?', pics, 'better_schema.json', model='codex')
    n += 1
twins = [i for i in range(n) if (run / 's' / ('kf%dk' % i)).exists()]
assert twins and twins == list(range(len(twins))) and n > len(twins) + 3, (before, twins, n)
assert before - n - len(twins) == len(os.listdir(run / 'homes/med'))
assert before - 21 <= 2 * len(twins) <= before - 19, 'twins are asked while twenty homes are left, and not after'
print('pool_judge ok')
