# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a revision does not name keeps its frames, or the revision stops and says what it would change. The
delivered film (a journey in three scenes) was cut with extra frames of two shots (`handle`): one part begins
four frames before its shot, one ends two frames after it. First the rule by itself (revfilm.revised_cut): with
the extra frames there the delivered cut comes back part for part; without them the report lists the parts that
would play fewer frames (`lost`) and still counts the delivered length from the delivered cut, where it used to
count the shortened cut against itself; a shot that a note made shorter is not on that list. Then through the
film driver: a scene that is used as delivered brings the extra frames its shots had; a part of a continued scene
whose extra frames are not in the run stops the film with the part, the frames it played and the frames it would
play, where the cut used to be laid six frames short with `ok`; with the frames there the cut is the delivered
one and every picture outside the revised shot is the delivered picture; and a cut that is not the delivered one
and breaks a hard pin of the timeline stops the film too."""
from _revfilm import *
import revfilm

grid = beatlib.grid(120.0, 20.0)
shots = [('A.S1', 96), ('A.S2', 48), ('B.S1', 96), ('B.S2', 96), ('C.S1', 48), ('C.S2', 96)]
CUT = [part('A.S1', 1, 96), part('A.S2', 1, 50), part('B.S1', -3, 96), part('B.S2', 7, 96), part('C.S1', 1, 48), part('C.S2', 1, 96)]      # 480 frames
have = {'A.S2': 2, 'B.S1': 4}                        # the extra frames these shots were rendered with, each side
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]
clips = [dict(dict(id=c, frames=n, scene='r' + c[0]), **(dict(handle=have[c]) if c in have else {})) for c, n in shots]
bare = [{k: v for k, v in c.items() if k != 'handle'} for c in clips]

# ---- the rule by itself
edl, rep = revfilm.revised_cut(CUT, clips, grid=grid)
assert flat(edl) == flat(CUT) and rep['frames'] == rep['delivered_frames'] == 480 and not rep['notes'], rep
# the extra frames are not there: the delivered length is the film's, and both parts are named with what they played and what they would play
edl, rep = revfilm.revised_cut(CUT, bare, grid=grid)
assert rep['frames'] == 474 and rep['delivered_frames'] == 480, 'the cut is %d frames and the delivered film is said to have had %d: it had 480' % (rep['frames'], rep['delivered_frames'])
assert rep['lost'] == [dict(part=2, clip='A.S2', played=[1, 50], plays=[1, 48]), dict(part=3, clip='B.S1', played=[-3, 96], plays=[1, 96])], rep['lost']
assert revfilm.lost_text(revfilm.revised_cut(CUT, clips, grid=grid)[1]) is None
why = revfilm.lost_text(rep)
assert '6 frames off 2 parts' in why and 'part 2 (A.S2) played frames 1-50 and would play 1-48' in why and 'part 3 (B.S1) played frames -3-96 and would play 1-96' in why, why
# a shot that a note made shorter plays fewer frames because somebody asked: not on the list. A shot that is not rendered is.
short = [dict(c, frames=48) if c['id'] == 'B.S2' else c for c in clips]
edl, rep = revfilm.revised_cut(CUT, short, grid=grid, was={'B.S2': 96})
assert ('B.S2', 7, 48) in flat(edl) and not rep['lost'] and rep['delivered_frames'] == 480 and rep['lengths'][0]['clip'] == 'B.S2', rep
edl, rep = revfilm.revised_cut(CUT, [c for c in clips if c['id'] != 'C.S1'], grid=grid)
assert rep['lost'] == [dict(part=5, clip='C.S1', played=[1, 48], plays=None)] and 'would not play at all' in revfilm.lost_text(rep), rep['lost']


# ---- through the film
def spare(d, j, n, h, origin=None):
    """h extra frames on each side of shot j (from 1; n frames) of the scene run d: the pictures, a receipt for each
    and `handle` in the farm's plan. origin: the folder they are taken over from (else they are new pictures)."""
    plan = lib.read_json(d / 'farm/plan.json')
    plan['groups'][j - 1]['handle'] = h
    write(d / 'farm/plan.json', plan)
    for f in list(range(1 - h, 1)) + list(range(n + 1, n + h + 1)):
        fid = j * 1000 + f
        data = (origin / ('%04d.png' % fid)).read_bytes() if origin else pics(1)[0]
        (d / 'farm/out' / ('%04d.png' % fid)).write_bytes(data)
        rec = dict(frame=fid, shot='S%d' % j, f=f, render_s=2.5)
        if origin:
            rec.update(size=list(SIZE), sha256=hashlib.sha256(data).hexdigest(), adopted_from=str(origin / ('%04d.png' % fid)))
        write(d / 'farm/out' / ('%04d.json' % fid), rec)


cut = delivered_film(cut=CUT, timeline=None)
spare(OLD / 'dA', 2, 48, 2)
spare(OLD / 'dB', 1, 96, 4)
(OLD / 'dB' / 'farm/out' / '1101.png').write_bytes(pics(1)[0])      # a fifth picture after the shot, and none before it: it does not count
# the first frame of scene C is pinned to bar 8 (film frame 337), where the delivered film has it
tl = dict(moments=[dict(name='arrival', scene='C', frame=1, pin='hard', at=dict(bar=8, beat=1), what='the third place is seen')])
write(FILM / 'shared' / 'timeline.json', timelib.load(tl, [144, 192, 144], grid)[0])
before = snapshot(OLD)
plan = dict(scenes=[dict(scene='A', notes={'S1': 'The two figures at the gate stand like posts: let them walk towards the camera.'})])
f, asked = revision(cfg=dict(graphic=True), plan=plan)
f.REV.adopt()
f.REV.music()
show = f.REV.show()
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rA': ['S1']})
assert not isinstance(sc, Exception) and reg == ['rA'], (sc, reg)

# the scene that is used as delivered has the extra frames of its shot, with receipts, and its plan names them
kept = lib.read_json(root / 'rB' / 'adopt' / 'as_delivered.json')
group = lib.read_json(root / 'rB' / 'farm/plan.json')['groups'][0]
pictures = len(list((root / 'rB' / 'farm/out').glob('*.png')))
assert pictures == 192 + 8 and kept['frames'] == 192 and group.get('handle') == 4, (pictures, kept, group)
for fid in (997, 998, 999, 1000, 1097, 1098, 1099, 1100):
    got = lib.read_json(root / 'rB' / 'farm/out' / ('%04d.json' % fid))
    assert got['adopted_from'] == str(OLD / 'dB' / 'farm/out' / ('%04d.png' % fid)) and got['f'] == fid - 1000, got
    assert (root / 'rB' / 'farm/out' / ('%04d.png' % fid)).read_bytes() == (OLD / 'dB' / 'farm/out' / ('%04d.png' % fid)).read_bytes()
assert not (root / 'rB' / 'farm/out' / '1101.png').exists() and 'handle' not in lib.read_json(root / 'rC' / 'farm/plan.json')['groups'][0]
by = {c['id']: c for c in f.clips_of(show, sc)}
assert by['B.S1'].get('handle') == 4 and 'handle' not in by['A.S2'] and 'handle' not in by['C.S1'], by['B.S1']

# the run of the continued scene does not have the extra frames of its untouched shot (a run that was seeded before the scene level
# took them over, or a delivered scene that has lost them): the film stops and names the part
try:
    ed = f.REV.edit(show, sc)
    raise AssertionError('a cut that is %d frames short of the delivered film was laid: %s' % (480 - ed['revision']['frames'], ed['revision']['notes']))
except f.ScenesBlocked as exc:
    why = str(exc)
assert '2 frames off 1 part of' in why and 'part 2 (A.S2) played frames 1-50 and would play 1-48' in why and 'B.S1' not in why and '`handle`' in why, why
assert not (run / 'edit' / 'edit.json').exists(), 'the short cut was written'

# the frames are there: the cut is the delivered one, the pin holds, and every picture outside the revised shot is the delivered picture
spare(root / 'rA', 2, 48, 2, origin=OLD / 'dA' / 'farm/out')
ed = f.REV.edit(show, sc)
json.dumps(ed)
assert ed['ok'] and flat(ed['edl']) == flat(cut) and ed['revision']['frames'] == ed['revision']['delivered_frames'] == 480 and not ed['revision']['lost'], ed['revision']
assert ed['timeline']['ok'] and ed['timeline']['moments'][0]['plays'] == 337, ed['timeline']
new, old = pictures_of(f, show, sc, ed['edl']), delivered_pictures(cut)
assert len(new) == 480 and new[96:] == old[96:] and not set(new[:96]) & set(old), 'a shot the revision did not name does not play its delivered frames'

# the revised shot comes back half as long: the cut is not the delivered one and the pinned moment would play 48 frames early: no such cut is laid
finish_scene(f, 'rA', revised=['S1'], frames={'S1': 48})
spare(root / 'rA', 2, 48, 2, origin=OLD / 'dA' / 'farm/out')
try:
    ed = f.REV.edit(show, sc)
    raise AssertionError('a cut that breaks a hard pin was laid: %s' % ed['timeline']['problems'])
except f.ScenesBlocked as exc:
    why = str(exc)
assert 'breaks the timeline' in why and '"arrival" (a hard pin)' in why and 'A.S1 is 48 frames long now (delivered: 96)' in why, why
assert snapshot(OLD) == before, 'the delivered film was touched'
print('revfilm_untouched ok')
