# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two lengths of fabric. The subject crop moves to the blue one after a loose thread
on the red one is fixed. The second look must still see the red one."""
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(tree / 'kit/animatic'))
import draw  # noqa: E402
import lib  # noqa: E402
import owner_views  # noqa: E402
import pilots  # noqa: E402
import take  # noqa: E402

run = Path(tempfile.mkdtemp(prefix='owner_views-'))
lib.FF = str(Path.home() / 'bin/ffmpeg')
red, blue, thread = (187, 56, 38), (28, 68, 130), (240, 206, 163)


def lock(tag, loose):
    out = run / 's' / ('lock_' + tag) / 'work/out'
    ck = out / 'check'
    ck.mkdir(parents=True)
    cloth = draw.Canvas(128, 64, red)
    cloth.rect(64, 0, 128, 64, blue)
    for x in range(3, 128, 8):
        cloth.rect(x, 0, x + 2, 64, thread)
    if loose:
        cloth.line(20, 32, 36, 16, thread, t=2)
    cloth.save(ck / 'proof_f006.png')
    draw.Canvas(64, 32, blue).save(ck / 'proof_f001.png')
    draw.Canvas(64, 64, red if loose else blue).save(ck / 'crop_s.png')
    draw.Canvas(64, 32).save(ck / 'strip.png')
    box = [0, 0, 64, 64] if loose else [64, 0, 128, 64]
    proofs = {'proof_f006.png': dict(size=[128, 64]), 'proof_f001.png': dict(size=[64, 32]),
              'strip.png': dict(frames=[1, 5, 8, 12]), 'crop_s.png': dict(box=box)}
    counts = {'crop_s.png': {'RED' if loose else 'BLUE': 4096}}
    return dict(name=tag, dir=str(out), frames=12, check=dict(shot='S1', blend_sha256=tag, proofs=proofs, visible=dict(crops=counts)))


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError as exc:
        assert str(exc)
        return
    raise AssertionError('accepted mismatched or missing evidence')


before, after = lock('S1a', True), lock('S1aowner1', False)
note = dict(source='owner', shot='S1', frames=[6, 7])
place = owner_views.locate(run, note, before, 'crop_s.png')
assert place['frames'] == [6] and place['pixels'] == {'RED': 4096}
for lock_info, name in ((before, 'before'), (after, 'after')):
    proof = Path(lock_info['dir']) / 'check/proof_f006.png'
    cropped = owner_views.picture(json.loads(json.dumps(place)), lock_info, run / (name + '.png'))
    expected = take.reel.read_rgb(proof, (128, 64), lib.FF)[:, :64]
    assert (take.reel.read_rgb(cropped, (64, 64), lib.FF) == expected).all()
assert (run / 'before.png').read_bytes() != (run / 'after.png').read_bytes()
box = owner_views.locate(run, dict(note, box=[.5, 0, 1, .5]), before, 'crop_s.png')
assert box['box'] == [64, 0, 128, 32] and not box['pixels']
strip = owner_views.locate(run, dict(note, frames=[8, 10]), before, 'strip.png')
assert strip['frames'] == [1, 5, 8, 12]
assert owner_views.picture(strip, after, run / 'unused.png') == Path(after['dir']) / 'check/strip.png'
after['check']['proofs']['strip.png']['frames'][2] = 9
reject(owner_views.picture, strip, after, run / 'unused.png')
reject(owner_views.locate, run, note, before, 'strip.png')
reject(owner_views.locate, run, dict(note, box=[.5, 0, .2, 1]), before, 'crop_s.png')
reject(owner_views.locate, run, note, before, '../proof_f006.png')
reject(owner_views.picture, dict(place, source='../proof_f006.png'), after, run / 'unused.png')

for lock_info in (before, after):
    reel = Path(lock_info['dir']) / 'check/reel'
    reel.mkdir()
    (reel / 'pair.jpg').write_bytes((reel.parent / 'strip.png').read_bytes())
    lock_info['reel'] = dict(pair=dict(frames=[1, 5, 8, 12], size=[64, 32]))
pair = owner_views.locate(run, note, before, 'reel/pair.jpg')
assert pair['frames'] == [6, 1, 5, 8, 12]
assert owner_views.picture(pair, after, run / 'unused.png').name == 'pair.jpg'
after['reel']['pair']['frames'][1] = 4
reject(owner_views.picture, pair, after, run / 'unused.png')

state = pilots.state_file(run, 'S1', 'S1a')
pilots.write(state, dict(file='S1a', elements=[dict(k='t0', frame=1, pixels=[5, 2, 18, 22])]))
item = dict(id='close:S1:t0', shot='S1', source='close', version='S1a', looked_at=1, frames=[1, 2])
close = owner_views.locate(run, item, before, 'crop_s.png')
assert close['box'] == [5, 2, 23, 24] and close['frames'] == [1] and not close['pixels']
p = owner_views.picture(close, after, run / 'close.png')
assert (take.reel.read_rgb(p, (18, 22), lib.FF) == blue).all()
# The same still can be evidence for a moving fault. The close panel saw it with a strip.
reject(owner_views._pair, run / 'motion', close, before, after)
after['check']['proofs']['strip.png']['frames'][2] = 8
reject(owner_views._pair, run / 'motion', close, before, after)
draw.Canvas(64, 32, blue).save(Path(after['dir']) / 'check/strip.png')
views = owner_views._pair(run / 'motion', close, before, after)
assert [name for _, name in views] == ['ORIGINAL.png', 'TRIAL.png', 'ORIGINAL_STRIP.png', 'TRIAL_STRIP.png']
after['check']['proofs']['strip.png']['frames'][2] = 9
reject(owner_views.locate, run, dict(item, frames=[6, 7]), before, 'crop_s.png')
reject(owner_views.locate, run, dict(item, version='S1b'), before, 'crop_s.png')
pilots.write(state, dict(file='S1a', elements=[dict(k='t0', frame=1)]))
reject(owner_views.locate, run, item, before, 'crop_s.png')
(Path(after['dir']) / 'check/proof_f001.png').unlink()
reject(owner_views.picture, close, after, run / 'missing.png')
print('owner_views kept the original crop, close frame and strip samples, and refused missing or changed evidence:', run)

# Ask in a single batch. Two seats see the original location even on a replay.
full = owner_views.locate(run, note, before, 'proof_f006.png')
seats = [dict(name='ck_S1a', model='codex'), dict(name='ckf_S1a', model='claude')]
points = [dict(id='thread%d' % i, n=i, shot='S1', seats=seats, place=p, question='Is thread %d woven in?' % i)
          for i, p in enumerate((place, full, full, full, box, strip, close))]
batches = []


def prompt(name, **kw):
    return lib.fill((tree / 'judge' / name).read_text(), **kw)


def ask(jobs):
    batches.append(jobs)
    replies = {}
    for i, (name, text, pics, schema, model) in enumerate(jobs):
        n, seat = divmod(i, 2)
        assert name == 'ownercheck1_%d_%d' % (n, seat)
        assert model == seats[seat]['model'] and schema == 'owner_check_schema.json'
        assert 'frame 6' in text and points[n]['question'] in text
        if n == 0:
            assert [p.read_bytes() for p, _ in pics] == [(run / f).read_bytes() for f in ('before.png', 'after.png')]
        outcome = ['cured', 'cured', 'cured', None, 'still there', 'worse', 'unverified', 'still there'][i]
        replies[name] = dict(outcome=outcome, reason=name, render='no') if outcome else None
    return replies


def check(todo):
    return owner_views.checks(run / 'owner', 1, todo, {'S1': before}, {'S1': after}, prompt, ask)


out = check(points)
assert len(batches) == 1 and len(batches[0]) == 8
assert [out[p['id']]['outcome'] for p in points] == ['cured', 'unverified', 'worse'] + ['unverified'] * 4
assert out['thread0']['votes'][1]['seat'] == 'ckf_S1a' and out['thread1']['votes'][1]['answer'] is None
assert 'identical' in out['thread4']['reason'] and not out['thread4']['votes']
assert check(points) == out and batches[1] == batches[0]
(Path(after['dir']) / 'check/proof_f006.png').write_bytes(b'invalid')
assert check(points[:2])['thread1']['outcome'] == 'unverified' and len(batches) == 2
print('owner_views kept both seats, recorded the worst verdict and found no cure on identical, missing or unreadable views')
