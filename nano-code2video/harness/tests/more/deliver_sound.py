# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sound of a scene at its last step.

A scene that was to have sound and is encoded silent says so with ONE row (`sound`) in its record and one sentence
in its last line, whoever knows why: the late sound (soundlane.py of the `sound` package) writes the row with its
own reason before the encode, the film stage writes it when it is not there, and a scene that has its track takes
it back. A scene that was never to have sound says nothing.

A measured film stage (master_peak) is bound to what was asked before it begins and to the scene's track when it
ends. The track may be published by the stage itself (sound "follow"): that must not look like a changed input, on
the first start or on the start after a kill. No session, no Blender; the encodes are real and small."""
import contextlib
import io
from unittest.mock import patch

from _film import *

import deliver

quiet = lambda *a: None      # noqa: E731
tone = np.column_stack([np.sin(np.arange(24000) * .1) * 10000] * 2)
other = np.column_stack([np.sin(np.arange(24000) * .07) * 9000] * 2)


def scene_dir(name, cfg, task='snd'):
    d = root / name
    write(d / 'config.json', dict(dict(res=[256, 144], fable=False), **cfg))
    if task:
        write(d / ('tasks/%s.json' % task), dict(kind='codex', name=task))
    write(d / 'hand/contracts.json', dict(resolution=[256, 144], shots=[dict(id='S1', frames=12)]))
    write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=12)]))
    (d / 'farm/out').mkdir()
    (d / 'stage').mkdir()
    for i, p in enumerate(pictures(12), 1):
        (d / ('farm/out/%04d.png' % (1000 + i))).write_bytes(p)
    return d


def last_line(d):
    out = []
    assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a)), where=d / 'film') == 0
    return out


def track(d, a):
    (d / 'sound').mkdir(exist_ok=True)
    master.save_wav(d / 'sound/ambience.wav', a)


# ---------------------------------------------------------------- 1. a team scene whose sound task left no track
d = scene_dir('silent', {})
with patch.object(lib.C, 'RUN', d):
    s = module('sched', d)
    s.log = quiet
    res = s.stage_film({})
    assert res['sound']['ok'] is False and all(v['rc'] == 0 for v in res['files'].values()), res
    r = deliver.read(d / 'film')
    assert r['lacks'] == {'sound': dict(what=deliver.SILENT, why='no ambience.wav')} and r['tasks'] == {}, r      # (a file that is not there is not read twice)
    line = last_line(d)
    assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) the scene goes out silent: its sound was not made [no ambience.wav]. See '), line
    print(line[0], flush=True)
    # the late sound knows why and wrote the row first, as soundlane.tell does: its reason stays, and it is still one row
    deliver.lack('sound', 'the scene goes out silent: its sound was not made', 'no candidate passed its check within the wait')
    s.stage_film({})
    r = deliver.read(d / 'film')
    assert list(r['lacks']) == ['sound'] and r['lacks']['sound']['why'] == 'no candidate passed its check within the wait', r['lacks']
    assert len(last_line(d)) == 1 and last_line(d)[0].count('goes out silent') == 1
    # a track that cannot be used (too short for the picture): the same one row, with what the check found
    deliver.have('sound')
    track(d, tone[:2400])
    res = s.stage_film({})
    r = deliver.read(d / 'film')
    assert res['sound']['ok'] is False and list(r['lacks']) == ['sound'] and r['lacks']['sound']['what'] == deliver.UNUSABLE and 'seconds' in r['lacks']['sound']['why'], r['lacks']
    # a later start has the track: the row goes, and the scene says nothing
    track(d, tone)
    res = s.stage_film({})
    assert res['sound']['ok'] is True and deliver.read(d / 'film')['lacks'] == {} and last_line(d) == [], (res['sound'], deliver.read(d / 'film')['lacks'])

# ---------------------------------------------------------------- 2. a scene that was never to have sound: as before, nothing
d = scene_dir('never', {}, task=None)
with patch.object(lib.C, 'RUN', d):
    s = module('sched', d)
    s.log = quiet
    res = s.stage_film({})
    assert res['sound'] == dict(ok=False, error='no ambience.wav') and not (d / 'film/delivery.json').exists() and last_line(d) == []

# ---------------------------------------------------------------- 3. sound "follow": asked for by the config alone
d = scene_dir('follow', dict(sound='follow'), task=None)
with patch.object(lib.C, 'RUN', d):
    s = module('sched', d)
    s.log = quiet
    s.stage_film({})
    assert list(deliver.read(d / 'film')['lacks']) == ['sound'] and len(last_line(d)) == 1

# ---------------------------------------------------------------- 4. a measured stage whose track is published by the stage itself
film = lambda: dict(files={}, sound=dict(ok=True))      # noqa: E731
d = scene_dir('late', dict(sound='follow', master_peak='fix'), task=None)
with patch.object(lib.C, 'RUN', d), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
    s = module('sched', d)

    def killed():                                    # the late sound is published, then the scheduler is killed
        track(d, tone)
        assert deliver.scene_sound(s.CFG, d / 'sound/ambience.wav', 0.5, s.sound_ok)['ok']
        raise KeyboardInterrupt()

    try:
        s.stage('7-film', killed)
        raise AssertionError('the stage was not interrupted')
    except KeyboardInterrupt:
        pass
    assert not (d / 'stage/7-film.json').exists() and 'master_request' in deliver.read(d / 'film')
    res = s.stage('7-film', film)                    # the next start: the track is there now, the request is the same
    assert res['master_inputs'] and 'master_request' not in deliver.read(d / 'film'), res
    assert s.stage('7-film', film)['master_inputs'] == res['master_inputs']      # and the start after that reads the same answer
    track(d, other)                                  # another track under a finished stage is not what was encoded
    try:
        s.stage('7-film', film)
        raise AssertionError('another track passed as the one that was encoded')
    except lib.QuestionChanged:
        pass
    track(d, tone)
    s.CFG['master_ceiling_dbtp'] = -3.0              # nor is an answer made under another ceiling this request's
    try:
        s.stage('7-film', film)
        raise AssertionError('an answer under another ceiling passed')
    except lib.QuestionChanged:
        pass
    s.CFG['master_ceiling_dbtp'] = -1.0
    assert s.stage('7-film', film)['master_inputs'] == res['master_inputs']

d = scene_dir('late2', dict(sound='follow', master_peak='report'), task=None)
track(d, other)
with patch.object(lib.C, 'RUN', d), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
    s = module('sched', d)

    def published():                                 # one start: an older take is there, the stage publishes another and ends
        track(d, tone)
        return dict(files={}, sound=deliver.scene_sound(s.CFG, d / 'sound/ambience.wav', 0.5, s.sound_ok))

    res = s.stage('7-film', published)
    assert res['master_inputs'] and s.stage('7-film', film)['master_inputs'] == res['master_inputs']

d = scene_dir('swapped', dict(master_peak='report'))
track(d, tone)
with patch.object(lib.C, 'RUN', d), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
    s = module('sched', d)

    def swapped():                                   # the stage takes the track for the encode, and it is another when the stage ends
        info = deliver.scene_sound(s.CFG, d / 'sound/ambience.wav', 0.5, s.sound_ok)
        track(d, other)
        return dict(files={}, sound=info)

    try:
        s.stage('7-film', swapped)
        raise AssertionError('a track changed under the encode and the stage passed')
    except lib.QuestionChanged:
        pass
print('deliver_sound ok: a silent scene has one row and one sentence, whoever knows why; a scene never meant to sound has none; '
      'a track published by the measured stage itself is the stage\'s own, across a kill')
