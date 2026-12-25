# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The late sound and the film's clock (config sound "follow"): a film that went out silent because its sound was
not there in time is cut again with its sound, without a frame being rendered (redo.py --from 7-film); the sound is
moved on while the scheduler waits for the look pass after the farm; events outside the picture are asked of nobody;
the author is told the truth about its clock.

    python sound_again.py TREE        exit 0 = pass
H  a session that hangs past the film's wait: silence, and the scene stops and says how to get the sound. redo.py --from
   7-film: the same session hands in, the film has its sound, the frames are the same files; --new-sound: a new
   session
A  a scene with the sound of stage 2: the film alone is cut again; --new-sound is refused there
La look pass of 40 s after the farm, a wait of 30 s, an author that hands in as the pass begins: its sound is in
   the film
Q  a sound the check passes that is very quiet: it is the film's sound all the same, and each master is decoded and
   held against it
I  an event written into the frozen inputs behind the scheduler's back: the scene stops
E  events at -0.25 s and after the last frame: no finding, counted apart
M  hits on time but from the wrong side and at a level that ignores their strength: two findings; none for the
   right twin
T  with nolimit the author is not told that time is no constraint, and is told what its clock is
Each part runs by itself: one that cannot go on is one failed row, and the others are still run.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402
from _sound import end, peak, prompt, rd, scene, sha, tasks, true  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='sound_again-'))


def redo(run, *a):
    r = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run)] + list(a), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def plugged(run, case, config, **more):
    """The fake scene with the plug of this test (_sound_again_plug.py) and one of its cases."""
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_sound_again_plug.py'), AGAIN_CASE=case, CONFIG=json.dumps(dict(dict(farm_frames=None, sound='follow'), **config)), **more)
    for k in ('KILL', 'GFX', 'SIZE', 'PILOT_FAKE_SOUND') + (() if 'SOUND_PLUG' in more else ('SOUND_PLUG',)):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    return json.loads([x for x in p.stdout.splitlines() if x.startswith('RESULT ')][-1][7:]), p


def part_h():
    run = root / 'h'
    res, out = scene(tree, run, dict(sound='follow', sound_wait_min=0.05), plug=dict(hold=['sndf_']))
    sf = rd(run / 'stage/7-film.json')['sound_follow']
    blocked = rd(run / 'blocked.json') or {}
    true('a session that hangs past a wait the operator set: the film is cut silent, and the scene does not end as finished: it stops and says what to do',
         res['rc'] == 2 and sf['state'] == 'silence' and peak(run / 'film/sound.wav') == 0 and 'the film waited 0.05 minutes after the farm closed' in sf['why']
         and 'may take 104 minutes' in sf['why'] and blocked.get('kind') == 'Refused' and blocked.get('stage') == '7-film'
         and 'without the sound this scene was asked to have' in blocked.get('reason', '') and 'no sound session ended in time' in blocked.get('reason', '')
         and any('--from 7-film' in w for w in blocked.get('resume', [])) and any('sound_silent_ok' in w for w in blocked.get('resume', []))
         and not (run / 'stop.flag').exists() and (run / 'film/film_4k.mp4').stat().st_size > 2000
         and any('WAITING at stage 7-film' in x and 'without the sound' in x for x in out.splitlines()), (res, sf, blocked))
    frame = run / 'farm/out/1001.png'
    st0, farm0 = (frame.stat().st_ino, frame.stat().st_mtime_ns), sha(run / 'stage/6-farm.json')
    rc, said = redo(run, '--from', '7-film', '--dry')
    true('redo.py --from 7-film --dry: says what it would move, moves nothing', rc == 0 and ' film 1' in said and ' farm 1' not in said
         and (run / 'soundlane/decision.json').exists() and (run / 'film').exists(), said[:300])
    rc, said = redo(run, '--from', '7-film')
    true('redo.py --from 7-film: the film and the sound\'s decision go; the frames, the farm\'s record and the session stay', rc == 0
         and frame.exists() and not (run / 'film').exists() and not (run / 'stage/7-film.json').exists() and not (run / 'soundlane/decision.json').exists()
         and not (run / 'soundlane/closed').exists() and (run / 'soundlane/again').is_file() and (run / 'soundlane/in/inputs.json').is_file()
         and 'sndf_a' in tasks(run) and (run / 'stage/6-farm.json').exists() and not (run / 'stop.flag').exists() and not (run / 'blocked.json').exists()
         and len(list(run.glob('redo-*/soundlane/decision.json'))) == 1, said[:300])
    res, out = scene(tree, run)                             # nothing hangs any more: the session answers now
    sf2 = (rd(run / 'stage/7-film.json') or {}).get('sound_follow') or {}
    true('started again: the same session hands in, the film has its sound, no frame was rendered again', res['rc'] == 0 and sf2.get('state') == 'published'
         and peak(run / 'film/sound.wav') > 1000 and (frame.stat().st_ino, frame.stat().st_mtime_ns) == st0 and sha(run / 'stage/6-farm.json') == farm0,
         (res, sf2, out[-1500:]))
    true('the film waited from that start, as long as the sessions and tasks may take (20 + 2 x 37 + 10 minutes)',
         sf2.get('wait_min') == 104 and sf2['first_close'] > sf['first_close'] + 1 and abs(sf2['cutoff'] - sf2['first_close'] - 104 * 60) < 1e-6, sf2)
    n, before = len(tasks(run)), sha(run / 'sound/ambience.wav')
    nsnd = sum(1 for k in tasks(run) if k.startswith('snd'))
    res, out = scene(tree, run)
    true('started once more: nothing changes', res['rc'] == 0 and rd(run / 'stage/7-film.json')['sound_follow'] == sf2 and len(tasks(run)) == n)
    rc, said = redo(run, '--from', '7-film', '--new-sound')
    true('redo.py --from 7-film --new-sound: the sound\'s sessions, tasks, state and files go too, the frames stay', rc == 0
         and not any(k.startswith('snd') for k in tasks(run)) and not (run / 's/sndf_a').exists() and not (run / 'sound').exists()
         and (run / 'soundlane/again').is_file() and not (run / 'soundlane/in').exists() and frame.exists()
         and len(list(run.glob('redo-*/s/sndf_a'))) == 1 and len(tasks(run)) == n - nsnd, said[:300])
    res, out = scene(tree, run)
    sf3 = (rd(run / 'stage/7-film.json') or {}).get('sound_follow') or {}
    true('started again: a new session makes the sound, the frames are the same files', res['rc'] == 0 and sf3.get('state') == 'published'
         and len(tasks(run)) == n and (frame.stat().st_ino, frame.stat().st_mtime_ns) == st0 and sha(run / 'stage/6-farm.json') == farm0
         and sha(run / 'sound/ambience.wav') == before, (res, sf3, out[-1500:]))
    rc, said = redo(run, '--from', '6-farm', '--dry')
    true('redo.py --from 6-farm still takes the farm, the film and the sound', rc == 0 and ' farm 1' in said and 'soundlane 1' in said, said[:300])


def part_a():
    run = root / 'amb'
    res, out = scene(tree, run, dict())
    n, frame = len(tasks(run)), run / 'farm/out/1001.png'
    st0 = (frame.stat().st_ino, frame.stat().st_mtime_ns)
    rc, said = redo(run, '--from', '7-film', '--new-sound')
    true('--new-sound is refused, with a sentence, where the sound is not made after the picture', rc != 0 and 'config sound "follow"' in said and (run / 'film').exists(), said[:300])
    rc, said = redo(run, '--from', '7-film')
    res, out = scene(tree, run)
    true('a scene with the sound of stage 2: --from 7-film cuts the film again from the same frames and tasks', rc == 0 and res['rc'] == 0
         and len(tasks(run)) == n and (frame.stat().st_ino, frame.stat().st_mtime_ns) == st0 and not (run / 'soundlane').exists()
         and (run / 'film/film_4k.mp4').stat().st_size > 2000 and 'sound_follow' not in rd(run / 'stage/7-film.json'), (said[:300], res))


def part_l():
    run = root / 'look'
    res, p = plugged(run, 'look', dict(sound_wait_min=0.5), SOUND_PLUG=json.dumps(dict(hold=['sndf_'])), LOOK_PASS_S='40')
    sf = (rd(run / 'stage/7-film.json') or {}).get('sound_follow') or {}
    ps, take = rd(run / 'look_pass.json'), rd(run / 'soundlane/take_a1.json') or {}
    true('the author handed in as the pass began, well before the film stopped waiting; the pass ended after that', res['rc'] == 0
         and ps['handed_in'] < sf['cutoff'] - 20 and ps['ended'] > sf['cutoff'], (res, ps, sf.get('cutoff'), p.stdout[-2000:]))
    true('its sound was run and measured while the pass was waited for, and is in the film', sf.get('state') == 'published' and take.get('ended', 1e99) < ps['ended']
         and peak(run / 'film/sound.wav') > 1000, (sf.get('state'), sf.get('reason'), take.get('ended'), ps))


def part_q():
    run = root / 'quiet'
    res, p = plugged(run, 'quiet', dict(sound_targets=dict(lufs=-16, lufs_tol=1)))
    film = rd(run / 'stage/7-film.json')
    sf = film.get('sound_follow') or {}
    inf = sf.get('in_film') or {}
    true('a sound the check passes is the film\'s sound, however quiet (the test of the stage-2 ambience, an RMS above -60 dB, is not asked of it): '
         'published, cut in sample for sample, and the check says how far it is from the target', res['rc'] == 0
         and film['sound'].get('ok') is True and film['sound']['rms_dbfs'] < -60 and 0 < peak(run / 'film/sound.wav') < 1000 and sf.get('state') == 'published'
         and inf.get('track', {}).get('same') is True and any('LUFS' in f for f in sf['take']['findings']), (film['sound'], sf.get('state'), sf.get('reason'), inf))
    true('each master was decoded and its sound held against the checked mix', sorted(inf) == ['film_1080.mp4', 'film_4k.mp4', 'track']
         and all(inf[n]['ok'] and inf[n]['pairs'] == 48000 for n in ('film_1080.mp4', 'film_4k.mp4')), inf)


def part_i():
    run = root / 'inputs'
    res, p = plugged(run, 'inputs', {})
    sf, take = (rd(run / 'stage/7-film.json') or {}).get('sound_follow') or {}, rd(run / 'soundlane/take_a1.json') or {}
    blocked = rd(run / 'blocked.json') or {}
    true('an event more in in/events.jsonl than was frozen: nothing of it is used, the scene stops and says that the frozen inputs changed', res['rc'] == 2
         and blocked.get('kind') == 'QuestionChanged' and 'frozen sound inputs changed' in blocked.get('reason', '') and not take.get('usable')
         and not (run / 'sound').exists() and not (run / 'stage/7-film.json').exists(), (res, blocked, take.get('state'), sf))


def part_e():
    N = 96 * 2000
    w = root / 'e'
    (w / 'in').mkdir(parents=True)
    (w / 'in/picture.json').write_text(json.dumps(dict(frames=96, pairs=N)))
    ev = [dict(t=-0.25, kind='hit', side=-1), dict(t=0.5, kind='hit', side=1), dict(t=2.0, kind='hit', side=-1), dict(t=4.0, kind='hit'), dict(t=4.1, kind='hit', side=1)]
    (w / 'in/events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in ev))
    x = np.zeros((N, 2))
    for i, (t, s) in enumerate(((0.5, 1), (2.0, -1))):
        g = np.random.default_rng(i).standard_normal(4800) * np.exp(-np.arange(4800) / 2400.0) * 0.5
        x[int(48000 * t):int(48000 * t) + 4800] += g[:, None] * np.array([1 - s, 1 + s]) / 2
    sc.deliver(w / 'out', [dict(name='hit', what='a hit', kind='events', samples=np.clip(x, -1, 1), gain=0.3, **{'from': ['hit']})], picture=w / 'in/picture.json',
               inputs=w / 'none.json')
    rep = sc.check(w / 'out', frames=96, events=w / 'in/events.jsonl')
    k = rep['events']['tracks']['hit']['kinds']['hit']
    (w / 'in/more.jsonl').write_text((w / 'in/events.jsonl').read_text() + json.dumps(dict(t=3.0, kind='hit')) + '\n' + json.dumps(dict(t=1.0, kind='door')) + '\n')
    more = sc.check(w / 'out', frames=96, events=w / 'in/more.jsonl')
    true('an event no track answers and an event of a kind no track is made from are named and counted: two events without their sound',
         more['faults'] == dict(events_unheard=2, hits_wrong_side=0, loops=0) and rep['faults'] == dict(events_unheard=0, hits_wrong_side=0, loops=0), more['faults'])
    true('the film is 4 s: the events at -0.25 s, 4.0 s and 4.1 s are counted apart and asked of no track', k['events'] == 2 and k['matched'] == 2 and not rep['findings']
         and rep['counts']['events'] == 2 and rep['events'].get('outside') == [-0.25, 4.0, 4.1] and rep['events'].get('outside_count') == 3,
         (rep['findings'], rep['counts'], rep['events'].get('outside')))


def part_m():
    N = 96 * 2000
    w = root / 'm'
    (w / 'in').mkdir(parents=True)
    (w / 'in/picture.json').write_text(json.dumps(dict(frames=96, pairs=N)))
    ev = [dict(t=0.3 + 0.35 * i, kind='clank', side=round(-0.9 + 1.8 * (i % 2), 1), strength=round(0.1 + 0.09 * i, 2), id='c%d' % i) for i in range(10)]
    (w / 'in/events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in ev))

    def sound(right):
        """Ten clanks on their events. right: each from its side and as loud as it is strong; else all from the
        left, the strong ones the quiet ones."""
        x = np.zeros((N, 2))
        for i, e in enumerate(ev):
            s, level = (e['side'], 0.1 + 0.8 * e['strength']) if right else (-1.0, 0.9 - 0.8 * e['strength'])
            g = np.random.default_rng(i).standard_normal(4800) * np.exp(-np.arange(4800) / 1200.0) * 0.3 * level
            a = int(round(48000 * e['t']))
            x[a:a + 4800] += g[:, None] * np.array([1 - s, 1 + s]) / 2
        return np.clip(x, -1, 1)
    reps = {}
    for name, right in (('good', True), ('bad', False)):
        sc.deliver(w / name, [dict(name='clank', what='a clank', kind='events', samples=sound(right), gain=0.5, **{'from': ['clank']})],
                   picture=w / 'in/picture.json', inputs=w / 'none.json')
        reps[name] = sc.check(w / name, frames=96, events=w / 'in/events.jsonl')
    kb, kg = (reps[n]['events']['tracks']['clank']['kinds']['clank'] for n in ('bad', 'good'))
    words = ('are not heard from that side', 'does not go with the strength of their events')
    true('every hit on its sample, but all from the left and the strong ones quiet: the check says both', kb['matched'] == 10 and kb['side_agrees'] == [5, 10]
         and any("5 of the 10 hits of kind 'clank' whose event names a side " + words[0] in f for f in reps['bad']['findings'])
         and any(words[1] in f for f in reps['bad']['findings']), (kb['side_agrees'], kb['level_goes_with_strength'], reps['bad']['findings']))
    true('the two have a name and a number for it, which a choice can go by: five hits from the wrong side, and none',
         [reps[n]['faults'][k] for n in ('bad', 'good') for k in ('events_unheard', 'hits_wrong_side')] == [0, 5, 0, 0] and sorted(reps['bad']['faults']) == ['events_unheard', 'hits_wrong_side', 'loops'],
         (reps['bad']['faults'], reps['good']['faults']))
    true('its right twin has neither sentence', kg['matched'] == 10 and kg['side_agrees'] == [10, 10] and kg['level_goes_with_strength'] > 0.6
         and not any(x in f for x in words for f in reps['good']['findings']), (kg['side_agrees'], kg['level_goes_with_strength'], reps['good']['findings']))


def part_t():
    run = root / 't'
    res, out = scene(tree, run, dict(sound='follow', nolimit=True, time_scale=3, sound_min=35, review_passes=2))
    p = prompt(run, 'sndf_a')
    flat = ' '.join(p.split())                              # (the role text is wrapped; the sentences are what counts)
    true('with nolimit: its minutes, that the clock is the film\'s, how long the program may run; not that time is no constraint', res['rc'] == 0
         and 'You have 73.5 minutes in all' in flat and 'The clock is the film\'s' in flat and 'a program that comes after your deadline is not used at all' in flat
         and 'a run that takes longer than ten minutes is no result' in flat and 'Nobody asks you again after you hand in' in flat
         and 'Time is not a constraint' not in p and 'you will be asked' not in p and 'second pass' not in p, p[-1200:])
    true('the other sessions of the scene still read it', 'Time is not a constraint on this film' in prompt(run, 'lead'), '')


for title, fn in (('H: silent because of the clock, and cut again with its sound', part_h),
                  ('A: the film alone, in a scene with the sound of stage 2', part_a),
                  ('L: the look pass after the farm', part_l),
                  ('Q: a sound the film cannot use', part_q),
                  ('I: the frozen inputs changed behind the scheduler\'s back', part_i),
                  ('E: events outside the picture', part_e),
                  ('M: a hit from the wrong side, a level that ignores the strength', part_m),
                  ('T: what the author is told about its clock', part_t)):
    print('--- ' + title)
    try:
        fn()
    except Exception as e:                                  # a part that cannot go on: one failed row, the others still run
        true('part %s ran to its end' % title.split(':')[0], False, repr(e)[:400])
end()
