# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Judges who see the sound (config sound_judges, with sound "follow"), through whole fake scenes: the seats get the
pictures the check drew, blind; they pick a candidate and write notes; its author gets the one repair with them;
they choose between its two versions; and a seat that does not answer never keeps the film waiting.

    python sound_judge.py TREE        exit 0 = pass
J1  two candidates whose hits come late, two seats: they pick b and write a note; b gets the repair, a gets none;
    two more seats take the repair; the scheduler is started again and nothing is asked twice
J2  the same, but the scheduler dies after the repair session and is started again, and the second round takes the
    first version: it is published although the check has more to say of it
J3  seats that never answer: the film has its sound when it stops waiting, the check chose, the record names the seats
"""
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _sound import end, pairs, peak, prompt, rd, scene, sha, tasks, true  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='sound_judge-'))
snd = lambda t: sorted(n for n in t if n.startswith('snd'))
NOTE = 'track hit: its bright starts lie right of their ticks; start each hit on its event'
# the fake farm closes within seconds: the film waits long enough here for a repair and a second round to be started after that
CFG = dict(sound='follow', sound_cands=2, sound_judges=2, sound_wait_min=60)
BOTH = 'judges chose the candidate, and then between its first version and its repair'

print('--- J1: the seats pick a candidate, its author repairs with their notes, the seats take the repair')
run = root / 'j1'
plug = dict(judge={'1': dict(pick='b1', repair=[NOTE]), '2': dict(pick='b2')})
res, out = scene(tree, run, CFG, fake='late', plug=plug)
t = tasks(run)
true('the scene ends well, through the film', res['rc'] == 0 and '7-film' in res['stages'], (res, out[-3000:]))
true('two authors, two seats over their first versions, one repair (of the one picked), two seats over its two versions', snd(t) == [
    'sndchk_a1', 'sndchk_b1', 'sndchk_b2', 'sndf_a', 'sndf_b', 'sndfix_b', 'sndgen_a1', 'sndgen_b1', 'sndgen_b2', 'sndj1_0', 'sndj1_1', 'sndj2_0', 'sndj2_1'], snd(t))
j = t['sndj1_0']
true('a seat: a judge session without a GPU that gets the pictures of both, under numbers',
     j['ngpu'] == 0 and j['minutes'] <= 10 and j['images'] == ['C1_mix.png', 'C1_tracks_01.png', 'C2_mix.png', 'C2_tracks_01.png'], j)
seats = {n: rd(run / 'soundlane/seats' / (n + '.json')) for n in ('sndj1_0', 'sndj1_1', 'sndj2_0', 'sndj2_1')}
true('each seat has the candidates in another order, and the order is kept beside the lane, not told',
     [seats[n]['order'] for n in sorted(seats)] == [['a1', 'b1'], ['b1', 'a1'], ['b1', 'b2'], ['b2', 'b1']], seats)
a1, b1, b2 = (rd(run / 'soundlane' / ('take_%s.json' % k)) for k in ('a1', 'b1', 'b2'))
true('the pictures a seat sees are the ones the check sealed', sha(run / 's/sndj1_1/inputs/C1_mix.png') == b1['sheets']['mix.png']
     and sha(run / 's/sndj1_1/inputs/C2_tracks_01.png') == a1['sheets']['tracks_01.png'] and sha(run / 's/sndj1_0/inputs/C1_mix.png') == a1['sheets']['mix.png']
     and sorted(b1['sheets']) == ['mix.png', 'sheets.json', 'tracks_01.png'], (b1.get('sheets'), sorted(p.name for p in (run / 's/sndj1_1/inputs').iterdir())))
p = prompt(run, 'sndj1_1')
true('its question: the events with their times and sides, what the meters found of each, the questions a picture can answer',
     'nobody can listen to it' in p and '- 0.083 s: hit, side -0.6, strength 0.3' in p and 'Candidate 1:\n- the mix: ' in p and 'Candidate 2:\n- the mix: ' in p
     and "track hit, events 'hit': 0 of 2 have their start" in p and '- the check says: track hit has no onset within 20 ms' in p
     and 'There are 2 candidates, each by another author' in p and 'Do hits have a body and a tail' in p and '(1 or 2)' in p, p[-3500:])
true('blind: no name of a session or of a take in it', not any(w in p for w in ('sndf_', 'sndfix', 'take_', ' a1', ' b1')), p[:600])
true('the second round is told that these are two versions of one sound', "There are 2 versions of one author's sound" in prompt(run, 'sndj2_0'))
true('with judges an author gets seven tenths of sound_min: the repair is theirs to ask for', t['sndf_a']['minutes'] == 14 and t['sndf_b']['minutes'] == 14
     and 'You have 14 minutes in all' in prompt(run, 'sndf_b'), (t['sndf_a']['minutes'], t['sndfix_b']['minutes']))
p = prompt(run, 'sndfix_b')
true('the repair is told the judges\' notes first, then the check\'s sentences', '- (judges who saw pictures of this sound' in p and '- ' + NOTE in p
     and '- (and the check found:)' in p and all('- ' + s in p for s in b1['findings']) and p.index(NOTE) < p.index(b1['findings'][0]), p[-2000:])
dec, film = rd(run / 'soundlane/decision.json'), rd(run / 'stage/7-film.json')
jd, sf = dec.get('judged') or {}, film.get('sound_follow') or {}
true('the decision: the repair of b, chosen by the judges in two rounds', dec['take']['cand'] == 'b' and dec['take']['n'] == 2 and jd.get('how') == BOTH
     and jd['round1']['votes'] == dict(a1=0, b1=2) and jd['round1']['pick'] == 'b1' and jd['round1']['notes']['b1'] == [NOTE]
     and jd['round2']['votes'] == dict(b1=0, b2=2) and jd['round2']['pick'] == 'b2' and 'and the judges\' rounds' in dec['why'], dec)
true('the film\'s record says who chose', film['sound']['ok'] and sf.get('state') == 'published' and sf['take']['session'] == 'sndfix_b'
     and sf.get('judged') == dict(how=BOTH, seats=2, round1=dict(votes=dict(a1=0, b1=2), pick='b1', seats=dict(sndj1_0='answered', sndj1_1='answered')),
                                  round2=dict(votes=dict(b1=0, b2=2), pick='b2', seats=dict(sndj2_0='answered', sndj2_1='answered'))), sf)
pub = run / 'sound'
true('the pictures of the published sound lie with it, the ones that were sealed', sf.get('sheets') == ['mix.png', 'sheets.json', 'tracks_01.png']
     and all(sha(pub / 'sheets' / n) == h for n, h in b2['sheets'].items()) and 'LATE = 0.0 ' in (pub / 'sound.py').read_text()
     and pairs(run / 'film/sound.wav') == 48000 and peak(run / 'film/sound.wav') > 1000, sf.get('sheets'))
before, n = (run / 'soundlane/decision.json').read_bytes(), len(t)
res, out = scene(tree, run, fake='late', plug=plug)
true('started again: nobody is asked again and the decision stands', res['rc'] == 0 and len(tasks(run)) == n
     and (run / 'soundlane/decision.json').read_bytes() == before and rd(run / 'stage/7-film.json') == film, res)

print('--- J2: the judges take the first version, against the meters')
run = root / 'j2'
plug = dict(judge={'1': dict(pick='b1', repair=[NOTE]), '2': dict(pick='b1')})
scene(tree, run, CFG, fake='late', plug=plug, kill='sndfix_b')
born = {n: v['born'] for n, v in tasks(run).items() if n.startswith('snd')}
true('the scheduler dies after the repair session: the first round is closed and kept, nothing is decided yet', (run / 'soundlane/panel1.json').is_file()
     and not (run / 'soundlane/decision.json').exists() and 'sndfix_b' in born and 'sndgen_b2' not in born, sorted(born))
one = (run / 'soundlane/panel1.json').read_bytes()
res, out = scene(tree, run, fake='late', plug=plug)
t = tasks(run)
true('started again: the same seats and sessions go on, the round stands, the rest is done once', res['rc'] == 0 and all(t[n]['born'] == b for n, b in born.items())
     and (run / 'soundlane/panel1.json').read_bytes() == one and snd(t) == [
         'sndchk_a1', 'sndchk_b1', 'sndchk_b2', 'sndf_a', 'sndf_b', 'sndfix_b', 'sndgen_a1', 'sndgen_b1', 'sndgen_b2', 'sndj1_0', 'sndj1_1', 'sndj2_0', 'sndj2_1'], (res, snd(t), out[-2500:]))
dec, film = rd(run / 'soundlane/decision.json'), rd(run / 'stage/7-film.json')
true('the first version of b is published, though the check has two sentences on it and none on the repair', res['rc'] == 0
     and (dec['take']['cand'], dec['take']['n']) == ('b', 1) and [(x['cand'], x['n'], len(x['findings'])) for x in dec['attempts']] == [('a', 1, 2), ('b', 1, 2), ('b', 2, 0)]
     and dec['judged']['how'] == BOTH and dec['judged']['round2']['votes'] == dict(b1=2, b2=0)
     and 'LATE = 0.05' in (run / 'sound/sound.py').read_text() and film['sound_follow']['take']['n'] == 1 and film['sound']['ok'], dec)

print('--- J3: seats that never answer')
run = root / 'j3'
res, out = scene(tree, run, dict(CFG, sound_wait_min=0.1), plug=dict(hold=['sndj']))
dec, film = rd(run / 'soundlane/decision.json'), rd(run / 'stage/7-film.json')
sf = film.get('sound_follow') or {}
states = sorted(((sf.get('judged') or {}).get('round1') or {}).get('seats', {}).items())
print('    the seats:', states)
true('the film has its sound, and the check chose alone', res['rc'] == 0 and film['sound']['ok'] and sf.get('state') == 'published'
     and (dec['take']['cand'], dec['take']['n']) == ('a', 1) and sf['judged']['how'] == 'no judgement that could be counted in time: the check decided alone'
     and peak(run / 'film/sound.wav') > 1000, (sf, out[-2000:]))
true('the record names both seats and what became of each; none is counted', [n for n, _ in states] == ['sndj1_0', 'sndj1_1']
     and all(s in ('not asked: it could not have answered before the film stops waiting', 'not asked: the film had stopped waiting',
                   'had not answered when the film stopped waiting: left out')
             for _, s in states) and sf['judged']['round1']['votes'] == dict(a1=0, b1=0) and 'round2' not in sf['judged'], states)
true('the film did not wait past its bound (the wait and the few seconds for a record on its way)', dec['cutoff'] is not None
     and dec['decided'] <= dec['cutoff'] + 3 + 15, (dec['decided'], dec['cutoff']))
true('no repair was started for notes that never came', 'sndfix_a' not in tasks(run) and 'sndfix_b' not in tasks(run), snd(tasks(run)))
end()
