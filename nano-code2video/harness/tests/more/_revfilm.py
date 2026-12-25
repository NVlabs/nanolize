# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the revision tests (revfilm_*.py): a small delivered film in the form an older install left it (no
digests in its receipts, no `sources`, no slate), the run of its revision with stand-in sessions, and stand-in
scene schedulers that leave what the scene level leaves. Not a test itself."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *  # noqa: E402,F401,F403

OLD = root / 'old'                                   # the pool of the delivered film
FILM = OLD / 'film'
BRIEF = ('The people at the gate stand like posts: let them walk. The engine flame in the second scene is flat. '
         'Tell the audience where and when the film begins, and show the route once as a map.')
SIZE = [256, 144]                                    # the size of the pictures the stand-ins make (a list, so that a caller can change it)
_pics = []


def pics(n):
    """n pictures that differ from each other and from every picture handed out before."""
    if not _pics:
        _pics.extend(pictures(1400, '%dx%d' % tuple(SIZE)))
    assert len(_pics) >= n, 'the tests need more pictures'
    out = _pics[:n]
    del _pics[:n]
    return out


def part(c, a, b):
    return dict(clip=c, **{'from': a, 'to': b})


def delivered_film(shots=((96, 48), (96, 96), (48, 96)), cut=None, tempo=120, seconds=None, timeline=None, kinds=None, new_form=False, conformed=None):
    """A delivered film in the pool root/old: the film run root/old/film and the scene runs root/old/dA, dB ...
    shots[i]: the frame counts of scene i's shots. cut: its cut (default: every shot whole, in order). At tempo
    120 one bar is 48 frames. new_form: receipts and records as this install writes them. Returns the cut."""
    names = ['d' + chr(65 + i) for i in range(len(shots))]
    total = sum(sum(s) for s in shots)
    cut = cut or [part('%s.S%d' % (chr(65 + i), j + 1), 1, n) for i, s in enumerate(shots) for j, n in enumerate(s)]
    k = sum(p['to'] - p['from'] + 1 for p in cut)
    seconds = seconds or k / 24.0
    write(FILM / 'config.json', dict(film_text='A short film about a journey, made for a test.', scene_runs=names, tempo=tempo, music_seconds=seconds,
                                     editor=True, free=True, scene_cfg=dict(kit='/somewhere/else/kit', dp=3)))
    for i, name in enumerate(names):
        d = OLD / name
        sid = lambda j: 'S%d' % (j + 1)
        # the settings the scene was made with, by an older install: its kit, what the film driver wrote, and what the scene itself read
        write(d / 'config.json', dict(scene=str(FILM / 'scenes' / ('%d.md' % (i + 1))), kit='/somewhere/else/kit', ref=str(FILM / 'ref'), research=False,
                                      nolimit=True, time_scale=2.0, frames_total=sum(shots[i]), budget=dict(wide=80, medium=90), shot_min=24, fix_min=11,
                                      people=True, design_info=[dict(form='onpicture', says='words of the delivered film')], a_key_nobody_reads=1))
        write(d / 'hand/contracts.json', dict(title='Scene ' + name, fps=24, resolution=[256, 144],
                                              shots=[dict(id=sid(j), title='shot %d' % (j + 1), frames=n, size='wide', intent='what %s of %s is for' % (sid(j), name))
                                                     for j, n in enumerate(shots[i])]))
        write(d / 'farm/plan.json', dict(groups=[dict(dict(sid=sid(j), blend=str(d / 'locks' / (sid(j) + '.blend')), expect_s=3, frames=n, length=n, pick=None,
                                                           version='fix_%s_a' % sid(j)), **(dict(sha256='0' * 64) if new_form else {}))
                                                 for j, n in enumerate(shots[i])], created=1.0, chunks=[], lost=[]))
        write(d / 'stage/5-fix.json', dict(shots={sid(j): dict(version='fix_%s_a' % sid(j)) for j in range(len(shots[i]))}))
        write(d / 'stage/6-farm.json', dict(frames=sum(shots[i])))
        write(d / 'stage/7-film.json', dict(frames=sum(shots[i])))
        for sub in ('farm/out', 'set', 'sound'):
            (d / sub).mkdir(parents=True, exist_ok=True)
        (d / 'set' / 'base.py').write_text('def build_base():\n    pass\n')
        for j, n in enumerate(shots[i]):
            (d / 's' / ('fix_%s_a' % sid(j)) / 'work' / 'out').mkdir(parents=True, exist_ok=True)
            (d / 's' / ('fix_%s_a' % sid(j)) / 'work' / 'out' / ('shot_%s.py' % sid(j).lower())).write_text('def apply():\n    pass\n')
            for f, data in enumerate(pics(n), 1):
                fid = (j + 1) * 1000 + f
                (d / 'farm/out' / ('%04d.png' % fid)).write_bytes(data)
                rec = dict(frame=fid, shot=sid(j), f=f, render_s=2.5, mean=.3, std=.1)       # as the older install wrote it
                if new_form:
                    rec.update(size=[256, 144], sha256=hashlib.sha256(data).hexdigest(), blend_sha256='0' * 64)
                write(d / 'farm/out' / ('%04d.json' % fid), rec)
        (d / 'farm/closed').touch()
        (d / 'stop.flag').touch()
        master.save_wav(d / 'sound' / 'ambience.wav', noise(sum(shots[i]) / 24.0, -20.0, seed=i + 1))
    for sub in ('shared', 'scenes', 'ref', 'film', 'music', 'stage'):
        (FILM / sub).mkdir(parents=True, exist_ok=True)
    (FILM / 'shared' / 'BIBLE.md').write_text('A journey in three places, at dusk; warm light, long shadows.\n')
    (FILM / 'shared' / 'shared.py').write_text('DUSK = (1.0, 0.7, 0.5)\n')
    (FILM / 'ref' / 'FACTS.md').write_text('- The journey began at the gate on 2 March.\n- The route is 400 km long.\n')
    for i, name in enumerate(names, 1):
        (FILM / 'scenes' / ('%d.md' % i)).write_text('"Scene %s"\n\nThe place of scene %d, as the showrunner wrote it.\n' % (name, i))
    grid = beatlib.grid(float(tempo), float(seconds))
    beatlib.write(grid, FILM / 'music')
    (FILM / 'shared' / 'BEATS.md').write_text((FILM / 'music' / 'BEATS.md').read_text())
    if timeline:
        write(FILM / 'shared' / 'timeline.json', timeline)
    write(FILM / 'stage/0-music.json', dict(ok=True, seconds=grid['seconds'], tempo=grid['tempo_bpm'], bars=len(grid['bars']), sections=[], analysed=False, note=None))
    show = dict(tries=[], title='The journey', titles=['Scene ' + n for n in names],
                scenes=[dict(file='scene_%d.md' % (i + 1), title='Scene ' + n, seconds=sum(shots[i]) / 24.0, kind=(kinds or {}).get(i, 'set')) for i, n in enumerate(names)],
                music_to=None, note={}, shared_ok=True, bible_lines=1)
    write(FILM / 'stage/1-show.json', show)
    write(FILM / 'stage/3-edit.json', dict(ok=True, clips=sum(len(s) for s in shots), edl=cut, note='the delivered cut'))
    played = conformed or cut
    parts = [dict(clip=p['clip'], scene=names[ord(p['clip'][0]) - 65], frames=p['to'] - p['from'] + 1, **{'from': p['from'], 'to': p['to']}) for p in played]
    kp = sum(p['frames'] for p in parts)
    (FILM / 'film' / 'film_1080.mp4').write_bytes(b'the delivered master ' * 500)
    write(FILM / 'stage/3-cut.json', dict(frames=kp, seconds=kp / 24.0, parts=parts, files={'film_1080.mp4': dict(rc=0, seconds=kp / 24.0, mb=.01)}, cut_by='editor'))
    write(FILM / 'film/edl.json', dict(dict(clips=parts, frames=kp, seconds=kp / 24.0, by='editor'), **(dict(conformed=True) if conformed else {})))
    (FILM / 'stop.flag').touch()
    return cut


def print_on(name, j, says):
    """Shot j (from 1) of the delivered scene `name` (a film made with new_form) carries graphics that a lane printed
    and a blind vote kept: other pictures under the same numbers, each with a receipt that names its plain
    frame, as the design lane leaves them. Returns the folder."""
    d = OLD / name
    sid = 'S%d' % j
    n = next(g['frames'] for g in lib.read_json(d / 'farm/plan.json')['groups'] if g['sid'] == sid)
    out = d / 'lanes' / 'printed' / sid
    out.mkdir(parents=True)
    for f, data in enumerate(pics(n + 7)[7:], 1):
        fid = j * 1000 + f
        (out / ('%04d.png' % fid)).write_bytes(data)
        write(out / ('%04d.json' % fid), dict(sha256=hashlib.sha256(data).hexdigest(), plate_sha256=lib.read_json(d / 'farm/out' / ('%04d.json' % fid))['sha256']))
    kept = lib.read_json(d / 'lanes' / 'kept.json') or {}
    write(d / 'lanes' / 'kept.json', dict(kept, **{sid: dict(dir=str(out), says=says, source='director')}))
    return out


def snapshot(folder):
    """Every file under a folder with its digest: to show afterwards that nothing in it was touched."""
    return {str(p.relative_to(folder)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in sorted(Path(folder).rglob('*')) if p.is_file()}


def revision(names=('rA', 'rB', 'rC', 'rX'), cfg=None, plan=None, inserts=None):
    """The run of a revision of the delivered film (root/run, its scene runs root/<name>), with a stand-in for the
    revision director: `plan` is what it writes as revision.json (a list: one plan for each session that is
    asked), `inserts` the texts of its sequences. Returns (the film module, what the director sessions were given)."""
    names = list(names)
    write(run / 'config.json', dict(dict(scene_runs=names, scene_max_min=1, fable=False, adopt=str(FILM), revise_text=BRIEF, plan_review='off'), **(cfg or {})))
    for n in names:
        if not (root / n / 'config.json').exists():
            write(root / n / 'config.json', {})
            pin(root / n)
    f = module('film')
    f.log = lambda *a: print(*a)
    asked = []
    plans = plan if isinstance(plan, list) else [plan]

    def session(name, text, role, files=(), **kw):
        d = run / 's' / name
        out = d / 'work' / 'out'
        out.mkdir(parents=True)
        asked.append(dict(name=name, text=text, role=role, files=[rel for _, rel in files], kw=kw))
        got = plans[min(len(asked), len(plans)) - 1]
        if got is not None:
            write(out / 'revision.json', got)
        for name2, body in (inserts or {}).items():
            (out / name2).write_text(body)
        (out / 'REVISION.md').write_text('The plan, for a person.\n')
        return d
    f.new_session = session
    f.submit = lambda *a, **k: None
    f.wait = lambda names: {n: dict(rc=0) for n in names}
    f.code_task = lambda name, *a, **k: run / 's' / name
    f.evidence.admit = lambda d, *a: True
    return f, asked


SEQ_TEXT = '"The route"\n\n' + 'A map of the route drawn in the film\'s warm palette: the line grows from the gate to the coast, the two dates appear. ' * 3 + '\n'


def finish_scene(f, name, revised=(), frames=None, graphic=None):
    """What a scene's own scheduler leaves when it has ended, without one. For a run that continues a delivered
    scene (its config names it under `adopt`): every shot of the delivered scene, the shots in `revised` with new
    pictures and the others with the delivered ones, each frame with a receipt of this install's form, and
    revise.json. For a sequence (graphic: the frame counts of its shots): pictures of its own. frames: other
    lengths for revised shots {sid: n}."""
    d = root / name
    cfg = lib.read_json(d / 'config.json')
    for sub in ('farm/out', 'hand', 'sound', 'stage'):
        (d / sub).mkdir(parents=True, exist_ok=True)
    rows, record = [], {}
    if graphic:
        shots = [dict(id='S%d' % (j + 1), frames=n, size='wide', title='sequence', intent='the map') for j, n in enumerate(graphic)]
        res = list(SIZE)
        write(d / 'hand/contracts.json', dict(shots=shots, resolution=res, fps=24))
        for j, s in enumerate(shots):
            rows.append((j, s['id'], s['frames'], pics(s['frames']), None))
    else:
        src = Path(cfg['adopt'])
        con = lib.read_json(src / 'hand/contracts.json')
        shots, res = con['shots'], list(con['resolution'])
        for j, s in enumerate(shots):
            n = (frames or {}).get(s['id'], s['frames'])
            if s['id'] in revised:
                s['frames'] = n
                rows.append((j, s['id'], n, pics(n), None))
                votes = dict(asked=dict(delivered=0, revision=3, tie=0), fits=dict(delivered=1, revision=1, tie=1))
                record[s['id']] = dict(state='revised', why='the revision does what the note asks and does not fit the film less', version='rev_%s_a' % s['id'],
                                       note=str(d / 'notes' / (s['id'] + '.md')), rendered=n,
                                       candidates=[dict(name='rev_%s_a' % s['id'], votes=votes, result='kept', passes=True)])
            else:
                rows.append((j, s['id'], n, [(src / 'farm/out' / ('%04d.png' % ((j + 1) * 1000 + k))).read_bytes() for k in range(1, n + 1)],
                             str(src / 'farm/out')))
                record[s['id']] = dict(state='kept as delivered', why='no note', version='v1', frames=n)
        write(d / 'hand/contracts.json', con)
        write(d / 'revise.json', dict(source=str(src), stage='6-farm', shots=record, revised=sorted(k for k, v in record.items() if v['state'] == 'revised')))
        if (src / 'sound' / 'ambience.wav').is_file():
            lens = [(int(a['frames']), int(b['frames'])) for a, b in zip(lib.read_json(src / 'hand/contracts.json')['shots'], shots)]
            if any(a != b for a, b in lens):         # a shot of another length: the track is laid again, as the scene level lays it
                import revise
                revise.relay_sound(src / 'sound' / 'ambience.wav', d / 'sound' / 'ambience.wav', lens)
            else:
                shutil.copyfile(src / 'sound' / 'ambience.wav', d / 'sound' / 'ambience.wav')
    groups = []
    was = {g['sid']: g.get('sha256') for g in (lib.read_json(Path(cfg['adopt']) / 'farm/plan.json') or {}).get('groups') or []} if cfg.get('adopt') else {}
    for j, sid, n, data, origin in rows:
        mine = []
        for k in range(1, n + 1):
            fid = (j + 1) * 1000 + k
            (d / 'farm/out' / ('%04d.png' % fid)).write_bytes(data[k - 1])
            rec = dict(frame=fid, shot=sid, f=k, size=res, sha256=hashlib.sha256(data[k - 1]).hexdigest())
            if origin:
                rec['adopted_from'] = '%s/%04d.png' % (origin, fid)
                if was.get(sid):                     # the digest of the delivered scene file, when the delivered plan names one (an older install: none)
                    rec['blend_sha256'] = was[sid]
            write(d / 'farm/out' / ('%04d.json' % fid), rec)
            mine.append([fid, rec['sha256']])
        # a shot whose delivered frames stand: the plan vouches for them with one fingerprint, as the scene level writes it
        groups.append(dict(dict(sid=sid, frames=n), **(dict(length=n, pick=None, sha256=was.get(sid), adopted=dict(frames_sha256=lib.fingerprint(mine), source=cfg['adopt']))
                                                    if origin else {})))
    total = sum(r[2] for r in rows)
    write(d / 'farm/plan.json', dict(groups=groups))
    write(d / 'stage/6-farm.json', dict(frames=total))
    write(d / 'stage/7-film.json', dict(frames=total))
    if not (d / 'sound' / 'ambience.wav').is_file():
        master.save_wav(d / 'sound' / 'ambience.wav', noise(total / 24.0, -20.0, seed=7))
    (d / 'farm/closed').touch()
    (d / 'stop.flag').touch()


def registered():
    return [Path(x).name for x in (root / 'runs.txt').read_text().split()] if (root / 'runs.txt').exists() else []


def run_scenes(f, show, revised=None, graphic=None, hold=(), frames=None):
    """stage_scenes with stand-in schedulers: every registered scene ends at the driver's next look, except those
    in `hold` (they stop to wait, as a scene does behind its gate). revised: {run name: shot ids}; graphic: {run
    name: frame counts}; frames: {run name: {shot id: the new length of a revised shot}}. Returns (the stage's result or the ScenesBlocked it raised, the scenes that were registered)."""
    done = set()

    def step(_):
        for n in registered():
            if n in done:
                continue
            done.add(n)
            if n in hold:
                write(root / n / 'blocked.json', dict(state='WAITING', stage='5-revise', reason='a shot needs a second author'))
            else:
                finish_scene(f, n, revised=(revised or {}).get(n, ()), frames=(frames or {}).get(n), graphic=(graphic or {}).get(n))
    real = f.time.sleep
    f.time.sleep = step
    try:
        return f.stage_scenes(show), registered()
    except f.ScenesBlocked as exc:
        return exc, registered()
    finally:
        f.time.sleep = real


def pictures_of(f, show, sc, edl):
    """The digest of every picture a cut plays, in order."""
    by = {c['id']: c for c in f.clips_of(show, sc)}
    return [hashlib.sha256(Path(f.frame_of(by[p['clip']], k)).read_bytes()).hexdigest() for p in edl for k in range(p['from'], p['to'] + 1)]


def delivered_pictures(cut):
    out = []
    for p in cut:
        d = OLD / ('d' + p['clip'][0]) / 'farm/out'
        j = int(p['clip'].split('.S')[1])
        out += [hashlib.sha256((d / ('%04d.png' % (j * 1000 + k))).read_bytes()).hexdigest() for k in range(p['from'], p['to'] + 1)]
    return out
