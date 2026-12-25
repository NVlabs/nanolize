# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A tally light on a test monitor flashes for a single frame. The uniform sheet misses it."""
from _film import *
import change_recut
import revfilm

f, show, sc = film_run([[8, 16, 8]], cfg=dict(plan_review='off'))
clips = f.clips_of(show, sc)
parts = f.default_edl(clips)
old = root / 'delivered'
shutil.copytree(root / 'A', old)
f.CFG['adopt'] = str(old)
groups = [dict(sid=c['sid'], frames=c['frames'], base=c['base']) for c in clips]
scene = dict(name='before', title='The test monitor', run=str(old), letter='A', resolution=[256, 144], shots=[], groups=groups)
f.REV._old = dict(run=str(old), scenes=[scene], parts=parts, frames=32)
f.REV._plan = dict(scenes=[dict(letter='A', notes=dict(S2=dict(note='Flash the light.', kind='light')))], inserts=[])
f.REV.dir.mkdir()
(f.REV.dir / 'BRIEF.md').write_text('The tally light blinks on.')
frame = root / 'A/farm/out/2003.png'                 # film frame 11, uniform midpoints are even
subprocess.run([ff, '-v', 'error', '-y', '-i', old / 'farm/out/2003.png', '-vf',
                'drawbox=90:12:76:42:black:t=fill,drawbox=98:20:60:26:orange:t=fill', frame], check=True)
receipt = frame.with_suffix('.json')
write(receipt, dict(lib.read_json(receipt), sha256=revfilm.sha(frame)))
seats = {}


def judge(name, prompt, pics, schema, **kw):
    seats[name] = (prompt, [revfilm.sha(src) for src, tag in pics])


def answer(name):
    if name.startswith('later'):
        return dict(made_later='B', colour_agrees='yes', grain_agrees='yes', blur_agrees='yes')
    if name == 'recut_2' or len(set(seats[name][1])) == 1:
        return dict(identical=True, better_film='tie', clearer='tie', holds_together='tie')
    return dict(better_film='L', clearer='R', holds_together='tie')


f.judge = judge
f.judged = lambda rows, **kw: {r[0]: answer(r[0]) for r in rows}


def delivery():
    seats.clear()
    result = f.REV.deliver(show, sc, dict(parts=parts, frames=32))
    assert result['ok'] and not result['problems'], result
    rec = lib.read_json(run / 'film/revision.json')
    del rec['made']
    return rec, (run / 'film/REVISION.md').read_bytes(), dict(seats)


off = delivery()
f.CFG['change'] = False
assert delivery() == off
# (seam: two sheets that are the same picture are no vote of "no difference" on the integration line either; its record says not observed)
assert not off[0]['shots'][0]['revised'] and b'The new cut against the delivered film: not observed.' in off[1] and b'see no difference' not in off[1]
assert off[0]['checks']['against_delivered']['coverage']['seats']['status'] == 'not observed' and 'cases' not in off[0]['checks']['against_delivered']['coverage']
assert len(set(seats['recut_0'][1])) == 1 and 'same sixteen moments' in seats['recut_0'][0]

f.CFG['change'] = True
rec, text, asked = delivery()
assert rec['shots'][0]['still_frame'] == 3 and rec['shots'][0]['revised']
later = rec['checks']['made_later']
assert later['rows'][0]['frames'] == [4, 3, 4] and later['revised']['named_the_revised'] == 3
film = rec['checks']['against_delivered']
assert (film['state'], film['asked'], film['answered'], film['synthetic']) == ('judged', 2, 2, 1)
assert film['votes']['better_film'] == dict(delivered=1, revised=1, tie=0) and film['votes']['holds_together']['tie'] == 2
assert len(set(asked['recut_0'][1])) == 2 and asked['recut_0'][1] == asked['recut_1'][1][::-1]
assert b'2 ties' in text and b'see no difference' not in text and 'same sixteen moments' not in asked['recut_0'][0]
case, = film['coverage']['cases']             # (seam: one record; the line's counts and, with `change`, the cases)
assert film['coverage']['changed'] == dict(looked=1, of=1, status='complete') and film['coverage']['seats']['looked'] == 2 and film['coverage']['same_picture'] == 1
assert case['state'] == 'visible' and len(case['shown']) == 1
sample = film['samples'][case['shown'][0] - 1]
assert sample['delivered'] == sample['revised'] == dict(clip='A.S2', frame=3, at=11)

# A file change without a picture change, a frame outside the cut, and a panel that never saw the sheets.
out = root / 'check'
out.mkdir()
was = {c['id']: c for c in revfilm.old_clips(f.REV.old())}
f.CFG['same_pairs'] = False
same = root / 'A/farm/out/1002.png'
subprocess.run([ff, '-v', 'error', '-y', '-i', old / 'farm/out/1002.png', '-compression_level', '0', same], check=True)
write(same.with_suffix('.json'), dict(lib.read_json(same.with_suffix('.json')), sha256=revfilm.sha(same)))
clips = f.clips_of(show, sc)
different = {}
f.REV.changed(clips, different)
assert different == {'A.S1': {2}, 'A.S2': {3}}, different
mixed = f.REV.check_film([], clips, was, dict(parts=parts), out, different)
assert [c['state'] for c in mixed['coverage']['cases']] == ['not observed', 'visible']
trim = [parts[0], dict(parts[1], **{'from': 4}), parts[2]]
f.REV._old['played'] = trim
seats.clear()
lost = f.REV.check_film([], clips, was, dict(parts=trim), out, different)
assert not seats and lost['answered'] == 0 and lost['state'] == 'not observed'
assert [c['why'] for c in lost['coverage']['cases']] == ['no distinct tile verified', 'outside the common cut']
f.REV._old['played'] = parts
f.judged = lambda rows, **kw: {r[0]: answer('recut_2') for r in rows}
unseen = f.REV.check_film([], clips, was, dict(parts=parts), out, {'A.S2': {3}})
assert unseen['state'] == 'not observed' and unseen['synthetic'] == 3 and not unseen['votes']['clearer']['tie']
assert unseen['coverage']['cases'][0]['state'] == 'not observed' and unseen['coverage']['seats']['status'] == 'not observed'

# Align a trim and an insertion without sampling a different moment from a revised shot.
cut = [dict(parts[0], to=6), dict(parts[0], clip='B.S1')] + parts[1:]
report = change_recut.sample(parts, cut, {'A.S2': {3}}, 16)
assert {c['kind'] for c in report['coverage'] if c['tiles']} == {'added', 'removed', 'picture'}
assert any(x['delivered']['at'] == 11 and x['revised']['at'] == 17 for x in report['samples'])
many = [dict(parts[0], clip='B.S%d' % k) for k in range(21)]
report = change_recut.sample(many, many, {p['clip']: {3} for p in many}, 16)
assert len(report['samples']) == 16 and sum(c['why'] == 'sheet full' for c in report['coverage']) == 5
print('One-frame flash shown. Equal tiles, automatic ties, missing changes and overflow kept separate.')
