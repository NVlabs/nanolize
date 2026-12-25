# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cut of a revision. First the rule by itself (revfilm.revised_cut) on a film of six parts at 120 beats a
minute (one bar is 48 frames): the delivered cut comes back unchanged; a sequence goes in on a bar line and whole
bars come off the parts next to it, so that the film keeps its length; with `revise_grow` the film grows instead;
a cut that is not on a bar line is not used; the director's trims come first; a check that pins a shot to its
place (as a timeline does) decides on which side the bars come off, and a sequence that cannot be placed is left
out with the reason. Then through the film driver: a revised shot plays where its delivered version played,
frame for frame, every other picture of the film is the delivered one, the sequence is in, and a hard pin of the
film's timeline holds; the stage's record carries what the editor's carries."""
from _revfilm import *
import revfilm

grid = beatlib.grid(120.0, 30.0)
shots = [('A.S1', 96), ('A.S2', 48), ('B.S1', 96), ('B.S2', 96), ('C.S1', 48), ('C.S2', 96)]
parts = [part(c, 1, n) for c, n in shots]
clips = [dict(id=c, frames=n, scene='r' + c[0]) for c, n in shots] + [dict(id='D.S1', frames=96, scene='rX')]
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]
begins = lambda edl: dict(zip([p['clip'] for p in edl], revfilm.starts(edl)))
seq = dict(name='insert_1.md', clips=['D.S1'], after=2, bars=2)

# nothing put in: the delivered cut, part for part
edl, rep = revfilm.revised_cut(parts, clips, grid=grid)
assert flat(edl) == flat(parts) and rep['frames'] == rep['delivered_frames'] == 480 and not rep['trims'] and not rep['notes'], rep

# a sequence of two bars after part 2: in on a bar line, two bars off the two longest parts beside it, same length
edl, rep = revfilm.revised_cut(parts, clips, [seq], grid=grid)
assert flat(edl) == [('A.S1', 1, 48), ('A.S2', 1, 48), ('D.S1', 1, 96), ('B.S1', 1, 48), ('B.S2', 1, 96), ('C.S1', 1, 48), ('C.S2', 1, 96)], flat(edl)
assert rep['frames'] == 480 and all(s % 48 == 0 for s in revfilm.starts(edl)), revfilm.starts(edl)
assert sorted((t['part'], t['frames'], t['end'], t['by'], t['clip']) for t in rep['trims']) == [(1, 48, 'tail', 'program', 'A.S1'), (3, 48, 'tail', 'program', 'B.S1')]
assert rep['inserts'] == [dict(name='insert_1.md', after=2, frames=96, clips=['D.S1'])] and not rep['left_out']

# the film may grow by two bars: nothing comes off; by one bar: one bar comes off the part next to the sequence
edl, rep = revfilm.revised_cut(parts, clips, [seq], grid=grid, grow=2)
assert flat(edl) == flat(parts[:2]) + [('D.S1', 1, 96)] + flat(parts[2:]) and rep['frames'] == 576 and not rep['trims'], rep
edl, rep = revfilm.revised_cut(parts, clips, [seq], grid=grid, grow=1)
assert rep['frames'] == 528 and [(t['part'], t['frames']) for t in rep['trims']] == [(3, 48)] and begins(edl)['D.S1'] == 144, rep

# the director's trims are made first (whole bars, head or tail), the program takes the rest
edl, rep = revfilm.revised_cut(parts, clips, [seq], [dict(part=6, n=1, end='head')], grid=grid)
assert ('C.S2', 49, 96) in flat(edl) and rep['frames'] == 480 and rep['trims'][0] == dict(part=6, frames=48, end='head', by='director', clip='C.S2'), rep
assert len(rep['trims']) == 2 and rep['trims'][1]['by'] == 'program' and rep['trims'][1]['frames'] == 48

# a cut that is not on a bar line takes no sequence: it goes to the nearest cut that is
off = [part('A.S1', 1, 96), part('A.S2', 1, 40)] + parts[2:]
edl, rep = revfilm.revised_cut(off, clips, [seq], grid=grid, grow=2)
assert begins(edl)['D.S1'] == 96 and flat(edl)[1] == ('D.S1', 1, 96) and 'after part 1, not 2' in rep['notes'][0], rep

# fewer frames than planned: the whole bars that are there; less than one bar: left out
edl, rep = revfilm.revised_cut(parts, [dict(c, frames=70) if c['id'] == 'D.S1' else c for c in clips], [seq], grid=grid, grow=2)
assert ('D.S1', 1, 48) in flat(edl) and rep['frames'] == 528, flat(edl)
edl, rep = revfilm.revised_cut(parts, [dict(c, frames=30) if c['id'] == 'D.S1' else c for c in clips], [seq], grid=grid, grow=2)
assert flat(edl) == flat(parts) and rep['left_out'][0]['name'] == 'insert_1.md' and 'less than one bar' in rep['left_out'][0]['why'], rep
edl, rep = revfilm.revised_cut(parts, clips[:-1], [seq], grid=grid)                # the sequence was never rendered
assert flat(edl) == flat(parts) and rep['left_out'], rep


def pinned(clip, at):
    """A check as the film's timeline makes it: this shot begins at this film frame, or the cut is refused."""
    def valid(edl):
        got = begins(edl).get(clip)
        return (edl, None) if got == at else (None, '%s begins at %s, pinned to %d' % (clip, got, at))
    return valid


# a shot before the sequence is pinned: the bars come off after the sequence; one after it: before it
edl, rep = revfilm.revised_cut(parts, clips, [seq], grid=grid, valid=pinned('A.S2', 96))
assert begins(edl)['A.S2'] == 96 and rep['frames'] == 480 and sorted(t['part'] for t in rep['trims']) == [3, 4], rep
edl, rep = revfilm.revised_cut(parts, clips, [seq], grid=grid, valid=pinned('B.S2', 240))
assert begins(edl)['B.S2'] == 240 and rep['frames'] == 480 and sorted(t['part'] for t in rep['trims']) == [1, 3], rep
# a pin no trim can keep: the sequence is left out, the reason is kept, and the cut is the delivered one
edl, rep = revfilm.revised_cut(parts, clips, [dict(seq, after=0)], grid=grid, valid=pinned('A.S1', 0))
assert flat(edl) == flat(parts) and 'pinned to 0' in rep['left_out'][0]['why'] and not rep['inserts'] and not rep['trims'], rep
# the director's trims break the pin: they are not made, the program's are
edl, rep = revfilm.revised_cut(parts, clips, [seq], [dict(part=1, n=1, end='tail')], grid=grid, valid=pinned('A.S2', 96))
assert begins(edl)['A.S2'] == 96 and all(t['by'] == 'program' for t in rep['trims']) and 'the director asked for were not made' in ' '.join(rep['notes']), rep

# a film without a beat grid: lengths in frames
edl, rep = revfilm.revised_cut(parts, clips, [dict(name='x', clips=['D.S1'], after=3, frames=60)])
assert ('D.S1', 1, 60) in flat(edl) and rep['frames'] == 480 and sum(t['frames'] for t in rep['trims']) == 60, rep
edl, rep = revfilm.revised_cut(parts, clips, [dict(name='x', clips=['D.S1'], after=3, frames=60)], grow=100)
assert rep['frames'] == 540 and not rep['trims']
# a shot that got shorter, a shot that is gone: said, and the rest of the cut stands
edl, rep = revfilm.revised_cut(parts, [dict(c, frames=90) if c['id'] == 'B.S2' else c for c in clips if c['id'] != 'C.S1'], grid=grid)
assert ('B.S2', 1, 90) in flat(edl) and 'C.S1' not in begins(edl) and len(rep['notes']) == 2, rep

# ---- through the film: scene A's first shot is revised, a sequence of two bars goes in after part 2, and the
# timeline pins the first frame of B.S2 to bar 6 (film frame 241), where the delivered film has it
tl = dict(moments=[dict(name='arrival', scene='B', frame=97, pin='hard', at=dict(bar=6, beat=1), what='the second shot of scene B begins')])
cut = delivered_film(timeline=None)
write(FILM / 'shared' / 'timeline.json', timelib.load(tl, [144, 192, 144], beatlib.grid(120.0, 20.0))[0])
before = snapshot(OLD)
plan = dict(scenes=[dict(scene='A', notes={'S1': 'The two figures at the gate stand like posts: let them walk towards the camera.'})],
            inserts=[dict(file='insert_1.md', title='The route', after='A.S2', bars=2, says='the route of 400 km')])
f, asked = revision(cfg=dict(graphic=True), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
assert f.CFG['timeline'] is True, 'the timeline of the delivered film was not taken over'
f.REV.adopt()
f.REV.music()
show = f.REV.show()
assert 'TIMELINE.md' in asked[0]['files'] and 'They hold in the revision' in asked[0]['text'] and f.film_timeline()['moments'][0]['name'] == 'arrival'
assert show['scenes'][3]['kind'] == 'graphic' and 'info' not in show['scenes'][3]            # the film's own key, no lane: the built route
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rA': ['S1']}, graphic={'rX': [60, 60]})
assert not isinstance(sc, Exception) and reg == ['rA', 'rX'], (sc, reg)
ed = f.REV.edit(show, sc)
json.dumps(ed)
assert ed['ok'] and ed['slate'] == f.slate(show, f.clips_of(show, sc)) and ed['revision']['frames'] == 480, ed
edl = ed['edl']
assert flat(edl) == [('A.S1', 1, 48), ('A.S2', 1, 48), ('D.S1', 1, 60), ('D.S2', 1, 36), ('B.S1', 1, 48), ('B.S2', 1, 96), ('C.S1', 1, 48), ('C.S2', 1, 96)], flat(edl)
assert begins(edl)['B.S2'] == 240 and ed['timeline']['ok'] and ed['timeline']['moments'][0]['plays'] == 241, ed['timeline']
assert f.read_json(run / 'edit' / 'edit.json')['clips'] == edl

# frame for frame: the revised shot is new in every frame it plays, and every other picture is the delivered one
new, old = pictures_of(f, show, sc, edl), delivered_pictures(cut)
at = begins(edl)
assert new[0:48] != old[0:48] and not set(new[0:48]) & set(old), 'the revised shot plays delivered pictures'
assert new[48:96] == old[96:144], 'A.S2 is not the delivered shot'
assert new[192:240] == old[144:192] and new[240:336] == old[240:336] and new[336:480] == old[336:480], 'an untouched shot does not play its delivered frames'
assert not set(new[96:192]) & set(old), 'the sequence plays delivered pictures'
# the same without the sequence and without a trim: the revised shot stands exactly where its delivered version stood
f.REV._plan = dict(f.REV.plan(), inserts=[])
ed2 = f.REV.edit(show, sc)
new2 = pictures_of(f, show, sc, ed2['edl'])
assert flat(ed2['edl']) == flat(cut) and len(new2) == 480 and new2[96:] == old[96:] and not set(new2[:96]) & set(old[:96]), flat(ed2['edl'])
assert snapshot(OLD) == before, 'the delivered film was touched'
print('revfilm_cut ok')
