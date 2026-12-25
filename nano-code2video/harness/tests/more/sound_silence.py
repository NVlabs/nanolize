# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""When the sound made after the picture is not there in time or cannot be used, the film is cut with silence and
says why (config sound "follow"); and the film never waits longer than sound_wait_min after the farm first closed.

    python sound_silence.py TREE        exit 0 = pass
C  a program whose two runs differ: no result, no check, silence with the reason
F  a track changed between the two runs and the check: the check refuses the files
E  a track changed after the decision, before the film: the hashes are computed again, nothing changed is cut in;
   the first close of the farm is kept when the farm stage is entered again
G  a session that hangs and an old sound that lay in RUN/sound: the film waits sound_wait_min and no longer, the old
   sound is not cut in; started again without the hang, the decision stands; redo.py takes the state away, and the
   scene made again from the farm on has its sound
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402
from _sound import end, flip, pairs, peak, rd, tasks, true  # noqa: E402
from _sound import scene as scene_  # noqa: E402


def scene(tree, run, config=None, **kw):
    """The scenes of this test are let pass without their sound (sound_silent_ok): what is asked here is the silent
    film and its record. That such a scene stops without that leave is case S at the end."""
    return scene_(tree, run, None if config is None else dict(dict(sound_silent_ok=True), **config), **kw)


root = Path(tempfile.mkdtemp(prefix='sound_silence-'))
SILENT = dict(ok=False, error='no ambience.wav')


def silent(run, film):
    """The film has a sound stream of the right length with nothing in it, and no sound is published."""
    return film['sound'] == SILENT and pairs(run / 'film/sound.wav') == 48000 and peak(run / 'film/sound.wav') == 0 \
        and (run / 'film/film_4k.mp4').stat().st_size > 2000 and not (run / 'sound').exists() and not (run / 'film/stems').exists()


print('--- C: a program that does not write the same bytes twice')
run = root / 'c'
res, out = scene(tree, run, dict(sound='follow'), fake='random')
film, take = rd(run / 'stage/7-film.json'), rd(run / 'soundlane/take_a1.json')
sf = film.get('sound_follow') or {}
true('the scene ends well all the same', res['rc'] == 0 and '7-film' in res['stages'], (res, out[-2500:]))
true('two runs that differ are no result, and nothing of it is measured', not take['usable'] and 'do not write the same bytes' in take['state']
     and 'ambience.wav' in take['state'] and 'sndchk_a1' not in tasks(run), take)
true('the film is cut with silence and its record says why', silent(run, film) and sf.get('state') == 'silence'
     and 'a1: two runs of sound.py do not write the same bytes' in sf['reason'] and sf['attempts'][0]['usable'] is False, (film['sound'], sf))

print('--- F: a track changed between the two runs and the check')
run = root / 'f'
res, out = scene(tree, run, dict(sound='follow'), plug=dict(edit='stem'))
film, take = rd(run / 'stage/7-film.json'), rd(run / 'soundlane/take_a1.json')
true('the check refuses files that are not the ones the two runs wrote', res['rc'] == 0 and not take['usable']
     and any('not the ones the two runs of the program wrote: stems/01_bed.wav' in s for s in take['failures'])
     and any('is not the sum of the tracks' in s for s in take['failures']), take['failures'])
true('silence, with the reason', silent(run, film) and film['sound_follow']['state'] == 'silence' and 'a1:' in film['sound_follow']['reason'], film.get('sound_follow'))

print('--- E: a track changed after the decision; the farm stage entered twice')
run = root / 'e'
scene(tree, run, dict(sound='follow'), kill='before_6-farm')
dec = rd(run / 'soundlane/decision.json')
first = float((run / 'soundlane/closed').read_text())
true('killed before the farm\'s record: the sound was decided beside the farm, the first close is written down', dec['take']['usable']
     and abs(first - float((run / 'farm/closed').read_text())) < 1e-6 and not (run / 'sound').exists(), dec)
flip(Path(dec['take']['gen']) / 'stems/01_bed.wav')
before = (run / 'soundlane/decision.json').read_bytes()
time.sleep(1.5)
res, out = scene(tree, run)
film = rd(run / 'stage/7-film.json')
sf = film.get('sound_follow') or {}
true('started again: the farm closes a second time, the first close stays the one that counts', res['rc'] == 0
     and float((run / 'farm/closed').read_text()) > first + 1 and float((run / 'soundlane/closed').read_text()) == first
     and sf.get('first_close') == first and sf['wait_min'] == 104.0 and abs(sf['cutoff'] - first - 60 * 104) < 1e-6,   # no sound_wait_min: as long as
     (first, (run / 'farm/closed').read_text(), sf))                                                                 # the seats and tasks may take
true('the changed track is found before anything is copied: silence, with the reason', silent(run, film) and sf['state'] == 'silence'
     and 'not the ones that were measured: stems/01_bed.wav' in sf['reason'] and (run / 'soundlane/decision.json').read_bytes() == before, sf)

print('--- G: a session that hangs, an old sound in the way, a restart, a redo')
run = root / 'g'
hang = dict(hold=['sndf_'])
scene(tree, run, dict(sound='follow', sound_wait_min=0.05), plug=hang, kill='before_3-look')
sc.save(run / 'sound/ambience.wav', np.random.default_rng(3).standard_normal((48000, 2)) * .2)      # as if something had left a sound there
scene(tree, run, plug=hang, kill='before_7-film')
dec = rd(run / 'soundlane/decision.json')
true('the session was handed out and never answered', 'sndf_a' in tasks(run) and not (run / 'q/done/sndf_a.json').exists() and (run / 'held/c_sndf_a.json').exists())
true('the film waits sound_wait_min after the farm closed, then decides: no sound', dec['take'] is None and dec['reason'] == 'no sound session ended in time'
     and 'the film waited 0.05 minutes after the farm closed' in dec['why'] and abs(dec['cutoff'] - dec['first_close'] - 3.0) < 1e-6
     and dec['cutoff'] <= dec['decided'] <= dec['cutoff'] + 60, dec)
old = list((run / 'soundlane').glob('before-*/ambience.wav'))
true('the sound that lay there before is set aside, not cut in', not (run / 'sound').exists() and len(old) == 1 and peak(run / 'film/sound.wav') == 0, old)
before, closed = (run / 'soundlane/decision.json').read_bytes(), (run / 'soundlane/closed').read_text()
res, out = scene(tree, run)                             # nothing hangs any more: the session could answer now
film = rd(run / 'stage/7-film.json')
true('started again without the hang: the decision stands, nothing is waited for or run again', res['rc'] == 0 and silent(run, film)
     and (run / 'soundlane/decision.json').read_bytes() == before and (run / 'soundlane/closed').read_text() == closed
     and film['sound_follow']['state'] == 'silence' and film['sound_follow']['reason'] == 'no sound session ended in time'
     and 'sndgen_a1' not in tasks(run), (res, film.get('sound_follow')))
r = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', '6-farm'], capture_output=True, text=True)
true('redo.py --from 6-farm takes the sound\'s state and its session away with the farm', r.returncode == 0 and not (run / 'soundlane').exists()
     and not (run / 'farm').exists() and 'sndf_a' not in tasks(run) and len(list(run.glob('redo-*/soundlane/decision.json'))) == 1
     and len(list(run.glob('redo-*/s/sndf_a'))) == 1, r.stdout + r.stderr)
res, out = scene(tree, run)
film = rd(run / 'stage/7-film.json')
true('made again from the farm on, the session answers and the film has its sound', res['rc'] == 0 and film['sound']['ok']
     and film['sound_follow']['state'] == 'published' and pairs(run / 'sound/ambience.wav') == 48000 and peak(run / 'film/sound.wav') > 1000
     and rd(run / 'soundlane/decision.json')['take']['cand'] == 'a', (res, film.get('sound_follow'), out[-2000:]))
r = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', '4-shots', '--dry'], capture_output=True, text=True)
true('redo.py --from 4-shots would move the published sound and the state too', r.returncode == 0 and ' sound 1' in r.stdout and 'soundlane 1' in r.stdout
     and (run / 'sound/ambience.wav').is_file(), r.stdout + r.stderr)

print('--- S: a film cut without the sound it was asked to have is no finished scene')
run = root / 's'
res, out = scene_(tree, run, dict(sound='follow'), fake='random')
film, blocked = rd(run / 'stage/7-film.json'), rd(run / 'blocked.json') or {}
true('the film is cut, silent, and its record says why', silent(run, film) and film['sound_follow']['state'] == 'silence'
     and 'do not write the same bytes' in film['sound_follow']['reason'], film.get('sound_follow'))
true('the scene stops and waits for a person: no stop.flag, RUN/blocked.json with the reason and the ways on, and the last line says it', res['rc'] == 2
     and not (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and blocked.get('kind') == 'Refused' and blocked.get('stage') == '7-film'
     and 'without the sound this scene was asked to have' in blocked['reason'] and 'do not write the same bytes' in blocked['reason']
     and any('--from 7-film' in w for w in blocked['resume']) and any('sound_silent_ok' in w for w in blocked['resume'])
     and [x for x in out.splitlines() if 'WAITING at stage' in x][-1].count('without the sound') == 1 and 'scene finished' not in out, (res, blocked, out[-1500:]))
n = len(tasks(run))
res, out = scene_(tree, run)
true('started again as it is: it stops again, and nothing is asked again', res['rc'] == 2 and len(tasks(run)) == n and (rd(run / 'blocked.json') or {}).get('kind') == 'Refused', res)
end()
