# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sound that is made after the picture (config sound "follow"), through whole fake scenes: the stage runs beside
the farm with stand-in sessions, its two code tasks are carried out for real (the program twice, then the check).

    python sound_stage.py TREE        exit 0 = pass
A  one session: no sound session in stage 2, the frozen inputs, the program run twice and measured, the files in
   RUN/sound and film/stems, the film's record; a restart changes nothing
B  the one repair: a first program whose hits come late, a second session with the check's sentences, and the
   scheduler killed in between
D  two sessions at once, one of which hands in nothing
S  solo mode: the solo session's own ambience is not used, a separate session makes the sound afterwards
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402
from _sound import end, pairs, peak, prompt, rd, scene, sha, tasks, true  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='sound_stage-'))
snd = lambda t: sorted(n for n in t if n.startswith('snd'))

print('--- A: one sound session after the picture')
run = root / 'a'
res, out = scene(tree, run, dict(sound='follow'))
t = tasks(run)
true('the scene ends well, through the film', res['rc'] == 0 and '7-film' in res['stages'], (res, out[-2500:]))
true('no sound session in stage 2; one after the picture, and its two code tasks', snd(t) == ['sndchk_a1', 'sndf_a', 'sndgen_a1'], snd(t))
a, g, c = t['sndf_a'], t['sndgen_a1'], t['sndchk_a1']
true('the session: no GPU, the whole of sound_min, no extra pass of its own', a['kind'] in ('codex', 'claude') and a['ngpu'] == 0 and a['minutes'] == 20
     and not a.get('topup'), a)
gen_out = Path(c['ro'][0].rsplit(':', 1)[0])
true('the program is run twice by a code task; the check reads those files read-only', g['kind'] == 'cmd' and g['ngpu'] == 0
     and 'soundcheck.py twice out/sound.py' in g['cmd'] and c['kind'] == 'cmd' and c['ngpu'] == 0 and c['ro'] == ['%s:sound' % gen_out]
     and 'sndgen_a1' in str(gen_out) and '--receipt gen_receipt.json --seal out/check/receipt.json' in c['cmd'], (g, c))
p = prompt(run, 'sndf_a')
true('its task: the role, the lengths, the tool, the two ends, no targets', '# Your role: the sound of the finished picture' in p
     and 'The film is 24 frames, 1.000 seconds, 48000 pairs' in p and '~/kit/soundcheck.py out' in p and 'This scene sets no targets of its own.' in p
     and 'fade in over the first 0.4 s' in p and 'second pass' not in p and 'You have 20 minutes in all' in p, p[-2500:])
texts = [prompt(run, n) for n in t if (run / 's' / n / 'PROMPT.md').stat().st_size]
true('the plan of the scene names the late sound and no sound session in stage 2', sum('1 sound session beside the farm' in x for x in texts) > 10
     and not any('| 2 | 1 sound session | the ambience track |' in x for x in texts))
true('the lead is asked for the events of each shot', 'So give each shot of' in prompt(run, 'lead') and '"events"' in prompt(run, 'lead'))
ev = [s.get('events') or [] for s in rd(run / 'hand/contracts.json')['shots']]
true('the contract keeps them, with kind, side and strength', [len(x) for x in ev] == [2, 2] and ev[0][0]['frame'] == 3 and ev[0][0]['kind'] == 'hit'
     and ev[0][0]['side'] == -0.6 and ev[0][0]['strength'] == 0.3 and ev[1][0]['side'] == -0.2 and ev[1][1]['what'] == 'a lamp clicks on', ev)

inp = run / 'soundlane/in'
pic = rd(inp / 'picture.json')
true('frozen: the lengths to the sample', pic['frames'] == 24 and pic['pairs'] == 48000
     and [(s['id'], s['frames_before'], s['first_pair']) for s in pic['shots']] == [('S1', 0, 0), ('S2', 12, 24000)], pic['shots'])
evs = [json.loads(x) for x in (inp / 'events.jsonl').read_text().splitlines()]
true('frozen: the events on the scene\'s clock, frame f of a shot with B frames before it at (B + f - 1) / 24',
     [(e['t'], e['kind']) for e in evs] == [(round(2 / 24, 6), 'hit'), (round(8 / 24, 6), 'event'), (round(14 / 24, 6), 'hit'), (round(20 / 24, 6), 'event')]
     and pic['events'] == dict(source='contract', count=4, kinds=dict(event=2, hit=2)) and evs[0]['side'] == -0.6, evs)
true('frozen: no data in this scene, and that is said', pic['data'] == dict(state='absent'), pic['data'])
true('frozen: the lock\'s own stills of both elected versions', sorted(s['file'] for s in pic['stills']) == [
    'stills/S1_mid_small.jpg', 'stills/S1_strip.png', 'stills/S2_mid_small.jpg', 'stills/S2_strip.png']
     and all((inp / s['file']).stat().st_size > 100 for s in pic['stills']), pic['stills'])
listed = rd(inp / 'inputs.json')
true('frozen: every file is listed with its SHA-256, and the session got these bytes',
     sorted(listed) == sorted(str(f.relative_to(inp)) for f in inp.rglob('*') if f.is_file() and f.name != 'inputs.json')
     and all(sha(inp / k) == v for k, v in listed.items()) and all(sha(run / 's/sndf_a/inputs/in' / k) == v for k, v in listed.items()))

take, dec = rd(run / 'soundlane/take_a1.json'), rd(run / 'soundlane/decision.json')
true('the take was measured: usable, and the check has nothing to say about it', take['usable'] and take['state'] == 'measured' and not take['failures']
     and not take['findings'], take)
true('one decision names it', dec['take']['cand'] == 'a' and dec['take']['n'] == 1 and dec['reason'] is None
     and dec['why'] == 'every sound session and its checks have ended' and dec['inputs'] == sha(inp / 'inputs.json'), dec)
pub = run / 'sound'
meta, rep = rd(pub / 'SOUND.json'), rd(pub / 'check.json')
true('RUN/sound: mix, tracks, list, report, program, the list of inputs and the pictures of the sound', sorted(str(f.relative_to(pub)) for f in pub.rglob('*') if f.is_file()) == [
    'SOUND.json', 'ambience.wav', 'check.json', 'inputs.json', 'sheets/mix.png', 'sheets/sheets.json', 'sheets/tracks_01.png', 'sound.py',
    'stems/01_bed.wav', 'stems/02_event.wav', 'stems/03_hit.wav']
     and pairs(pub / 'ambience.wav') == 48000 and all(pairs(f) == 48000 for f in (pub / 'stems').iterdir()), sorted(pub.rglob('*')))
true('SOUND.json: version 1, the program, what it read, kind and cause of every track', meta['version'] == 1 and meta['program'] == 'sound.py'
     and meta['inputs'] == listed and meta['limiter'] is None
     and [(x['name'], x['kind'], x['from']) for x in meta['tracks']] == [('bed', 'continuous', []), ('event', 'events', ['event']), ('hit', 'events', ['hit'])], meta)
kinds = {k: v for x in rep['events']['tracks'].values() for k, v in x['kinds'].items()}
true('the report: usable, the sum is the mix, every event has its onset', rep['ok'] and rep['sum']['ok'] and rep['sum']['differ'] == 0
     and sorted(kinds) == ['event', 'hit'] and all(k['matched'] == k['events'] == 2 for k in kinds.values())
     and rep['counts'] == dict(tracks=3, heard=3, without_a_named_cause=1, events=4), (rep.get('sum'), rep.get('counts'), rep['findings']))
true('the hits come from the side their events name, on their sample', kinds['hit']['side_agrees'] == [2, 2] and abs(kinds['hit']['lag_ms']['worst']) < 1, kinds['hit'])
film = rd(run / 'stage/7-film.json')
sf = film.get('sound_follow') or {}
true('the film\'s record: the sound is this one, with the hashes of what was published', film['sound']['ok'] and sf.get('state') == 'published'
     and sf['take'] == dict(cand='a', n=1, session='sndf_a', findings=[], numbers=take['numbers'])
     and sorted(sf['files']) == ['SOUND.json', 'ambience.wav', 'check.json', 'stems/01_bed.wav', 'stems/02_event.wav', 'stems/03_hit.wav']
     and all(sha(pub / k) == v for k, v in sf['files'].items()), (film['sound'], sf))
true('the pictures the check drew of this sound lie with it; no judge was asked, and the record has no word of one', sf.get('sheets') == ['mix.png', 'sheets.json', 'tracks_01.png']
     and all(sha(pub / 'sheets' / k) == v for k, v in take['sheets'].items()) and 'judged' not in sf and 'judged' not in dec
     and not any(n.startswith('sndj') for n in t) and '--json out/check.json --sheets out/sheets' in c['cmd'], (sf.get('sheets'), take.get('sheets')))
stems = run / 'film/stems'
true('beside the masters: film/stems with the same bytes', sorted(f.name for f in stems.iterdir()) == [
    '01_bed.wav', '02_event.wav', '03_hit.wav', 'SOUND.json', 'ambience.wav', 'check.json']
     and all(sha(stems / Path(k).name) == v for k, v in sf['files'].items()))
true('the film is cut with that mix', pairs(run / 'film/sound.wav') == 48000 and film['sound']['fit']['pairs_in'] == 48000 and film['sound']['fit']['off'] == 0
     and peak(run / 'film/sound.wav') > 1000 and (run / 'film/film_4k.mp4').stat().st_size > 2000, film['sound'])
again = sc.check(pub, frames=24, events=inp / 'events.jsonl')
mix = sc.read_wav(pub / 'ambience.wav')[0]
true('measured again here from the published folder alone: the same verdict and numbers', again['ok'] and not again['findings']
     and again['mix']['lufs'] == rep['mix']['lufs'] and again['mix']['true_peak_db'] == rep['mix']['true_peak_db'], (again['mix'], rep['mix']))
true('the mix can be made again from the stored tracks, from RUN/sound and from film/stems', np.array_equal(sc.mix_again(pub), mix)
     and np.array_equal(sc.mix_again(stems), mix) and abs(sc.mix_again(pub, -6.0)).max() < abs(mix.astype(int)).max())
true('nothing is left lying about', not list(run.glob('sound.new*')) and not list((run / 'soundlane').glob('before-*')) and not list((run / 'soundlane').glob('*.tmp*')))
before, n = (run / 'soundlane/decision.json').read_bytes(), len(t)
res, out = scene(tree, run)
true('started again: nothing is handed out again and the decision stands', res['rc'] == 0 and len(tasks(run)) == n
     and (run / 'soundlane/decision.json').read_bytes() == before and rd(run / 'stage/7-film.json') == film, res)

print('--- B: one repair, and a scheduler that dies in between')
run = root / 'b'
cfg = dict(sound='follow', topup=1, sound_targets=dict(lufs=-30, lufs_tol=25, tracks_min=2))
scene(tree, run, cfg, fake='late', kill='sndgen_a1')
born = tasks(run)['sndf_a']['born']
true('killed after the first run of the program: no decision yet, the inputs are frozen', not (run / 'soundlane/decision.json').exists()
     and (run / 'soundlane/in/inputs.json').is_file() and 'sndchk_a1' not in tasks(run), snd(tasks(run)))
frozen = sha(run / 'soundlane/in/inputs.json')
res, out = scene(tree, run, fake='late')
t = tasks(run)
true('started again, the scene ends well', res['rc'] == 0 and '7-film' in res['stages'], (res, out[-2500:]))
true('the same session and inputs go on: nothing is asked twice', t['sndf_a']['born'] == born and sha(run / 'soundlane/in/inputs.json') == frozen)
true('a second session and its two code tasks', snd(t) == ['sndchk_a1', 'sndchk_a2', 'sndf_a', 'sndfix_a', 'sndgen_a1', 'sndgen_a2'], snd(t))
a, f = t['sndf_a'], t['sndfix_a']
true('the author gets seven tenths of sound_min, the repair what is left, neither a pass of its own', a['minutes'] == 14 and 6 <= f['minutes'] <= 20
     and f['ngpu'] == 0 and not a.get('topup') and not f.get('topup') and 'You have 14 minutes in all' in prompt(run, 'sndf_a'), (a['minutes'], f['minutes']))
first, second, dec = rd(run / 'soundlane/take_a1.json'), rd(run / 'soundlane/take_a2.json'), rd(run / 'soundlane/decision.json')
true('the first program can be used, but its hits come late and the check says so', first['usable'] and len(first['findings']) == 2
     and all('has no onset within 20 ms of 2 of the 2 events' in s for s in first['findings']), first)
p = prompt(run, 'sndfix_a')
fin = run / 's/sndfix_a/inputs'
true('the repair is told the check\'s sentences and gets the first program and its report', 'This is the second pass, and the last' in p
     and all('- ' + s in p for s in first['findings']) and 'LATE = 0.05' in (fin / 'out/sound.py').read_text()
     and rd(fin / 'first/check.json')['findings'] == first['findings'] and (fin / 'in/picture.json').is_file(), p[-1500:])
true('the targets of the scene are told and reported against', 'integrated loudness -30 LUFS within 25' in prompt(run, 'sndf_a')
     and '2 tracks or more that can be heard' in p and rd(run / 'sound/check.json')['targets']['tracks_min'] == dict(want=2, got=3, ok=True)
     and rd(run / 'soundlane/in/picture.json')['targets'] == cfg['sound_targets'], rd(run / 'sound/check.json').get('targets'))
true('its program is run and measured the same way, and is clean', second['usable'] and not second['findings'] and not second['failures'], second)
true('the repair is taken: it has fewer findings', dec['take']['n'] == 2 and dec['take']['session'] == 'sndfix_a'
     and [(x['cand'], x['n'], len(x['findings'])) for x in dec['attempts']] == [('a', 1, 2), ('a', 2, 0)], dec['attempts'])
film = rd(run / 'stage/7-film.json')
prog = (run / 'sound/sound.py').read_text()
true('the film carries the repaired sound', film['sound']['ok'] and film['sound_follow']['take']['n'] == 2 and 'LATE = 0.0 ' in prog and 'LATE = 0.05' not in prog,
     film.get('sound_follow'))

print('--- D: two sessions at once, one hands in nothing')
run = root / 'd'
res, out = scene(tree, run, dict(sound='follow', sound_cands=2), plug=dict(drop=['sndf_b']))
t, dec = tasks(run), rd(run / 'soundlane/decision.json')
true('two sessions, each with the whole time; only the one with a program is run', res['rc'] == 0 and snd(t) == ['sndchk_a1', 'sndf_a', 'sndf_b', 'sndgen_a1']
     and t['sndf_b']['minutes'] == 20, snd(t))
true('the one that handed in a program is taken; the other is on record with its reason', dec['take']['cand'] == 'a'
     and [(x['cand'], x['usable']) for x in dec['attempts']] == [('a', True), ('b', False)]
     and 'handed in no out/sound.py' in dec['attempts'][1]['state'] and rd(run / 'stage/7-film.json')['sound_follow']['state'] == 'published', dec['attempts'])
true('each session has its own program', 'default_rng(97)' in (run / 'sound/sound.py').read_text())

print('--- S: solo mode')
brief = root / 'brief.md'
brief.write_text('A marble rolls through a glass pipe.\n')
run = root / 's'
res, out = scene(tree, run, dict(mode='solo', sound='follow', look_pass=False, scene=str(brief)))
t = tasks(run)
true('the solo scene ends well, with one sound session after it', res['rc'] == 0 and res['stages'] == ['1-solo', '6-farm', '7-film']
     and snd(t) == ['sndchk_a1', 'sndf_a', 'sndgen_a1'], (res, snd(t), out[-2500:]))
p = prompt(run, 'solo')
true('the solo session is asked for events, not for a sound', 'No sound: the sound of this scene is made after you' in p
     and 'synthesises the ambience' not in p, p[-1500:])
film = rd(run / 'stage/7-film.json')
true('what the solo session left as ambience is not used; the late sound is', pairs(run / 's/solo/work/out/ambience.wav') != 48000
     and pairs(run / 'sound/ambience.wav') == 48000 and (run / 'sound/SOUND.json').is_file() and film['sound']['ok']
     and film['sound_follow']['state'] == 'published', (film['sound'], film.get('sound_follow')))
true('its events reach the sound', rd(run / 'soundlane/in/picture.json')['events']['count'] == 4, rd(run / 'soundlane/in/picture.json')['events'])
end()
