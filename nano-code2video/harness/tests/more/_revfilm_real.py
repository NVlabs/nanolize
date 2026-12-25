# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A real delivered film, revised on a small copy with stand-in sessions. Not a test of the suite: it needs the
film's folder, so it runs in its own CPU job (tests/revreal.sh), outside the sandbox of the tests.

    REVREAL_FILM=<run folder of the delivered film> REVREAL_OUT=<a new folder> [REVREAL_CONFIG=<rev.json>] python3 _revfilm_real.py TREE

1. The copy (REVREAL_OUT/old): the film's records as they are, every scene's contract, plan, receipts, stage
   records, set and sound as they are, and every frame made small (REVREAL_WIDTH, default 384). The contracts
   of the copy name the small size; nothing else is changed. The delivered film is only read.
2. The revision on the copy, with a stand-in director (two notes, one of them for a shot that plays in more
   than one part of the cut when the film has such a shot; a sequence of four bars at the first cut after the
   tenth part that lies on a bar line) and stand-in schedulers, from `0-adopt` to the change list.
With REVREAL_CONFIG the revision runs under the config of a real start as it is written: its keys are checked
as mkrun.py checks them, its scene runs are used by name (one for each delivered scene, the next for the
sequence), and only `adopt` is pointed at the small copy. The stand-in plan then also has a note with three
candidates and a risk (with more fallbacks than any film works, so that the bound of `revise_rounds` is seen),
one that unlocks the camera, and a scheme for the film's words; every note the film level writes is read back by
the scene level, part by part (revise.parse). What a stand-in cannot do stays as the rig sets it (`fable` off and no cold readers,
unless the config names them).
Prints what it found, and writes REVREAL_OUT/report.json."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REAL = Path(os.environ['REVREAL_FILM']).resolve()
OUT = Path(os.environ['REVREAL_OUT']).resolve()
WIDTH = int(os.environ.get('REVREAL_WIDTH', 384))
CONFIG = os.environ.get('REVREAL_CONFIG') or None
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _revfilm as T  # noqa: E402
from _revfilm import *  # noqa: E402,F401,F403
import revfilm  # noqa: E402

report, t0 = dict(film=str(REAL)), time.time()
given = {}
if CONFIG:                                           # the config of a start, checked as mkrun.py checks one
    import configref
    given = json.loads(Path(CONFIG).read_text())
    known = configref.known()
    unknown = sorted(set(given) - known) + sorted('%s.%s' % (sub, k) for sub in given if sub.endswith('_cfg') and isinstance(given[sub], dict)
                                                  for k in given[sub] if k not in known)
    report['config'] = dict(file=str(Path(CONFIG).resolve()), keys=sorted(given), unknown=unknown, adopt_is_the_film=Path(str(given.get('adopt'))).resolve() == REAL,
                            brief=Path(str(given.get('revise_text'))).is_file())
    assert not unknown, 'config keys that no program of this install reads: %s' % unknown
try:
    import adopt as scene_level                      # the scene level, when this tree has it
except ImportError:
    scene_level = None
seeded, plain_finish = {}, T.finish_scene


def finish(f, name, **kw):
    """Before the stand-in scheduler: what the scene level's own first stage makes of the run the film prepared
    (its config with `adopt`, its notes). On the CPU, no session; its outcome goes into the report."""
    cfg = lib.read_json(root / name / 'config.json') or {}
    if scene_level and cfg.get('adopt'):
        t1 = time.time()
        try:
            rec = scene_level.seed(root / name, log=lambda *a: None)
            seeded[name] = dict(ok=True, shots=len(rec.get('shots') or {}), seconds=round(time.time() - t1), differs=scene_level.check(root / name, log=lambda *a: None),
                                settings=sorted(k for k in cfg if k not in ('adopt', 'scene', 'shared', 'scene_line', 'fades')))
        except Exception as e:
            seeded[name] = dict(ok=False, why=repr(e)[:500])
    return plain_finish(f, name, **kw)


T.finish_scene = finish


def say(*a):
    print('[%5.0f s]' % (time.time() - t0), *a, flush=True)


# ---------------------------------------------------------------- 1. the small copy
def small_run(src, d, jobs, after):
    """One scene run made small: its records as they are, every frame small. A run that continued a scene itself
    (the delivered film is a revision) also has the record of what it took over, the modules of the shots it
    kept, and the frames a lane printed words on; a run that only holds a copy of a delivered scene's frames
    names the run they came from, which is made small beside it. Returns (size, frames)."""
    for sub in ('hand', 'set', 'stage', 'sound', 'farm/out'):
        (d / sub).mkdir(parents=True, exist_ok=True)
    for sub in ('hand', 'set', 'stage', 'sound', 'lanes', 'adopt'):
        for p in sorted((src / sub).iterdir()) if (src / sub).is_dir() else []:
            if p.is_file() and p.stat().st_size < 64 << 20:
                (d / sub).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, d / sub / p.name)
    for p in ('config.json', 'farm/plan.json', 'stop.flag', 'revise.json'):
        if (src / p).is_file():
            shutil.copyfile(src / p, d / p)
    for p in sorted((src / 'adopt' / 'shots').glob('*/*.py')) if (src / 'adopt' / 'shots').is_dir() else []:
        (d / 'adopt' / 'shots' / p.parent.name).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, d / 'adopt' / 'shots' / p.parent.name / p.name)
    if (src / 'farm' / 'closed').exists():
        (d / 'farm' / 'closed').touch()
    con = json.loads((src / 'hand' / 'contracts.json').read_text())
    w, h = con.get('resolution') or [3840, 2160]
    size = [WIDTH, 2 * ((WIDTH * h + w) // (2 * w))]
    for sub in ('hand', 'set'):
        if (d / sub / 'contracts.json').is_file():
            c = json.loads((d / sub / 'contracts.json').read_text())
            c['resolution'] = size
            (d / sub / 'contracts.json').write_text(json.dumps(c, indent=1))
    final = None
    for st in ('5-revise', '5b-look', '5-fix'):      # the modules of each shot's delivered version, for the scene level
        final = final or json.loads((src / 'stage' / (st + '.json')).read_text()) if (src / 'stage' / (st + '.json')).is_file() else final
    for sid, row in ((final or {}).get('shots') or {}).items():
        folder = src / 's' / str(row.get('version')) / 'work' / 'out'
        for p in sorted(folder.glob('shot_%s*.py' % sid.lower())) if folder.is_dir() else []:
            (d / 's' / row['version'] / 'work' / 'out').mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, d / 's' / row['version'] / 'work' / 'out' / p.name)
    plan = json.loads((src / 'farm' / 'plan.json').read_text())
    kept = json.loads((src / 'lanes' / 'kept.json').read_text()) if (src / 'lanes' / 'kept.json').is_file() else {}
    frames, printed = 0, {}
    for gi, g in enumerate(plan['groups']):
        base = (gi + 1) * 1000
        frames += int(g['frames'])
        folders = [(src / 'farm/out', d / 'farm/out')]
        if g['sid'] in kept:                         # the frames a lane printed words on, in a folder of the copy's own
            printed[g['sid']] = d / 'lanes' / ('print_' + g['sid'])
            printed[g['sid']].mkdir(parents=True, exist_ok=True)
            folders.append((Path(kept[g['sid']]['dir']), printed[g['sid']]))
        for a, b in folders:
            jobs.append([ff, '-v', 'error', '-y', '-start_number', str(base + 1), '-i', str(a / '%04d.png'), '-frames:v', str(g['frames']),
                         '-vf', 'scale=%d:%d:flags=area' % tuple(size), '-start_number', str(base + 1), str(b / '%04d.png')])
            for f in range(1, int(g['frames']) + 1):
                r = a / ('%04d.json' % (base + f))
                if r.is_file():
                    shutil.copyfile(r, b / r.name)
    if kept:
        (d / 'lanes' / 'kept.json').write_text(json.dumps({sid: dict(e, dir=str(printed[sid])) if sid in printed else e for sid, e in kept.items()}, indent=1))
    rec = json.loads((d / 'adopt' / 'as_delivered.json').read_text()) if (d / 'adopt' / 'as_delivered.json').is_file() else None
    if rec and rec.get('from'):                      # the run these frames were copied from: small too, beside the film's runs
        origin = Path(rec['from'])
        if not (OUT / 'old' / origin.name).exists():
            small_run(origin, OUT / 'old' / origin.name, jobs, after)
        rec['from'] = str(OUT / 'old' / origin.name)

    def receipts():
        """After the pictures are made small: the receipts of the copy say what the copy holds."""
        plain = {}
        for r in sorted((d / 'farm/out').glob('*.json')):
            x, pic = json.loads(r.read_text()), r.with_suffix('.png')
            if isinstance(x, dict) and pic.is_file():
                x['size'] = size
                if x.get('sha256'):
                    x['sha256'] = hashlib.sha256(pic.read_bytes()).hexdigest()
                if 'bytes' in x:
                    x['bytes'] = pic.stat().st_size
                plain[r.stem] = x.get('sha256')
                r.write_text(json.dumps(x))
        for folder in printed.values():
            for r in sorted(folder.glob('*.json')):
                x, pic = json.loads(r.read_text()), r.with_suffix('.png')
                x.update(size=size, sha256=hashlib.sha256(pic.read_bytes()).hexdigest(), plate_sha256=plain.get(r.stem))
                r.write_text(json.dumps(x))
        if rec:
            rec['frames_sha256'] = revfilm.frames_print([(k, v) for k, v in plain.items()])
            (d / 'adopt' / 'as_delivered.json').write_text(json.dumps(rec, indent=1))
    after.append(receipts)
    return size, frames


def small_copy():
    cfg = json.loads((REAL / 'config.json').read_text())
    dst = OUT / 'old' / REAL.name
    for sub in ('stage', 'music', 'shared', 'scenes', 'film', 'edit', 'ref', 'lanes'):
        (dst / sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REAL / 'config.json', dst / 'config.json')
    for sub, pattern in (('stage', '*.json'), ('music', '*'), ('shared', '*'), ('scenes', '*.md'), ('ref', '*.md'), ('edit', 'edit.json'), ('edit', '*.md'),
                         ('film', 'edl.json'), ('film', 'LICENCES.json'), ('lanes', '*.json')):
        for p in sorted((REAL / sub).glob(pattern)):
            if p.is_file():
                shutil.copyfile(p, dst / sub / p.name)
    size, jobs, after, frames = None, [], [], 0
    for name in cfg['scene_runs']:
        src, d = REAL.parent / name, OUT / 'old' / name
        if not (src / 'hand' / 'contracts.json').is_file():
            say('scene run', name, 'has no contract: not copied')
            continue
        size, n = small_run(src, d, jobs, after)
        frames += n
    say('copying %d frames of the film in %d pieces at %s, eight at a time' % (frames, len(jobs), size))
    with ThreadPoolExecutor(8) as ex:
        bad = [j for j, p in zip(jobs, ex.map(lambda j: subprocess.run(j, capture_output=True, text=True), jobs)) if p.returncode]
    assert not bad, 'ffmpeg failed on %d shots, first: %s' % (len(bad), bad[0])
    for fix in after:
        fix()
    return dst, size, frames


copy, size, n_frames = small_copy()
T.SIZE[:] = size
T.FILM = copy
report['copy'] = dict(folder=str(copy), size=size, frames=n_frames, seconds=round(time.time() - t0))
before = snapshot(OUT / 'old')
say('the copy is made:', report['copy'])

# ---------------------------------------------------------------- 2. the revision
old = revfilm.delivered(copy)
grid = lib.read_json(copy / 'music' / 'beats.json')
cuts = revfilm.starts(old['parts'])
on_bar = [k for k in range(len(cuts)) if grid and revfilm.bar_at(grid, cuts[k])[1] <= 1.0]
twice = sorted({p['clip'] for p in old['parts'] if sum(1 for q in old['parts'] if q['clip'] == p['clip']) > 1})
report['delivered'] = dict(scenes=len(old['scenes']), shots=sum(len(s['groups']) for s in old['scenes']), parts=len(old['parts']), frames=old['frames'],
                           conformed=old['conformed'], cut_by=old['cut_by'], cuts_on_a_bar_line=len(on_bar), shots_in_two_parts=twice,
                           kinds=[s['kind'] for s in old['scenes']], cannot_be_continued={s['letter']: s['fixed'] for s in old['scenes'] if s.get('fixed')},
                           shots_not_in_the_cut=sorted({'%s.%s' % (s['letter'], g['sid']) for s in old['scenes'] for g in s['groups']} - {p['clip'] for p in old['parts']}))
say('the delivered film:', report['delivered'])
free = [s for s in old['scenes'] if not s.get('fixed')]
first = next(p['clip'] for p in old['parts'] if p['clip'][0] == free[1]['letter'])
second = next((c for c in twice if not next(s for s in old['scenes'] if s['letter'] == c[0]).get('fixed')), None) or next(p['clip'] for p in old['parts'] if p['clip'][0] == free[-1]['letter'])
after = next((k for k in on_bar if k >= 10), on_bar[-1] if on_bar else 0)
note = 'What the delivered shot shows is not what the client asked for: change it as the brief says, and keep the framing, the light and the length.'
plan = dict(scenes=[dict(scene=first[0], notes={first.split('.')[1]: dict(note=note, kind='flame', stage='fix')}),
                    dict(scene=second[0], notes={second.split('.')[1]: dict(note=note, kind='people', stage='shot', candidates=2)}, people='ground crew at work, far from the camera'),
                    dict(scene=free[0]['letter'], info=[dict(form='onpicture', shot=free[0]['groups'][0]['sid'], says='the place and the year', **{'from': 'director'})])],
            inserts=[dict(file='insert_1.md', title='The route', after=after, bars=4, says='the route and its length')], keep='Everything the brief does not name.')
if first[0] == second[0]:
    plan['scenes'][0]['notes'].update(plan['scenes'].pop(1)['notes'])
changed, remade = {first, second}, {}
GIVEN = os.environ.get('REVREAL_PLAN') or None      # a plan from outside (revision.json as a director writes it), in the place of the stand-in's own
if GIVEN:
    plan = json.loads(Path(GIVEN).read_text())
    changed = {'%s.%s' % (str(s['scene']).upper()[:1], sid) for s in plan.get('scenes') or [] for sid in s.get('notes') or {}}
    remade = {str(s['scene']).upper()[:1]: s['again'] for s in plan.get('scenes') or [] if s.get('again')}      # sequences of the delivered film, made again
    report['plan_given'] = dict(file=str(Path(GIVEN).resolve()), notes=sorted(changed), inserts=len(plan.get('inserts') or []), again=sorted(remade))
    names = list(given.get('scene_runs') or ['rev_%d' % (i + 1) for i in range(len(old['scenes']) + len(plan.get('inserts') or []))])
    seq_run = names[len(old['scenes'])] if len(names) > len(old['scenes']) else None
    f, asked = revision(names=names, cfg=dict(given or dict(design='full', people=True, wave=3, cut_judges=2), adopt=str(copy)), plan=plan,
                        inserts={x['file']: SEQ_TEXT for x in (plan.get('inserts') or []) + list(remade.values())})
    if CONFIG:
        report['config']['as_the_driver_holds_it'] = {k: f.CFG.get(k) for k in sorted(set(given) | {'tempo', 'music_seconds', 'film_text', 'editor', 'free', 'graphic', 'research', 'fable', 'plan_review'})
                                                      if k not in ('scene_runs',)}
        say('the config:', report['config'])
elif CONFIG:                                           # the hints of a real plan: candidates, a risk, a request for people, an unlocked camera
    rows = {s['scene']: s for s in plan['scenes']}
    rows[first[0]]['notes'][first.split('.')[1]].update(candidates=2, risk=['optics'])
    rows[second[0]]['notes'][second.split('.')[1]].update(people='ground crew at work, far from the camera')
    for scene, hints in ((free[0], dict(kind='hand', candidates=3, risk=['hand', 'contact'])), (free[min(2, len(free) - 1)], dict(kind='shake', candidates=1, unlock=['camera']))):
        clip = next((p['clip'] for p in old['parts'] if p['clip'][0] == scene['letter'] and p['clip'] not in changed), None)
        if clip:
            rows.setdefault(clip[0], dict(scene=clip[0])).setdefault('notes', {})[clip.split('.')[1]] = dict(note=note, **hints)
            changed.add(clip)
            if hints['kind'] == 'hand':              # what is tried next if the first way is not kept: one more than any film works, so that the bound is seen
                rows[clip[0]]['notes'][clip.split('.')[1]]['fallbacks'] = [
                    dict(note='Frame the action so that the part that fails is not in the middle of the picture; the picture still says the same.',
                         unlock=['camera'], candidates=2, stage='shot', risk=['hand'])] + ['Say the same with a picture that does not need that part at all.'] * 3
    plan['scenes'] = list(rows.values())
    if given.get('archive') and given.get('archive_pack'):      # a scene asks for an item of the pack the config names
        item = (json.loads((Path(given['archive_pack']) / 'MANIFEST.json').read_text()).get('items') or [{}])[0].get('id')
        if item:
            rows[first[0]]['archive'] = [item, 'no-such-item-of-the-pack']
            plan['inserts'][0]['archive'] = [item]   # ... and so does the sequence
    plan['words_style'] = ('Inter Medium, white with a soft dark edge. Captions at 3 % of the frame height, lower left, inside the inner 90 %; labels at 2.4 %, '
                           'beside what they name. Words fade in and out over 6 frames, on a beat where the beats are known.')
    assert len(given.get('scene_runs') or []) > len(old['scenes']), 'the config names %d scene runs: one for each of the %d delivered scenes and one for a sequence are needed' % (
        len(given.get('scene_runs') or []), len(old['scenes']))
    names = list(given['scene_runs'])
    seq_run = names[len(old['scenes'])]
    f, asked = revision(names=names, cfg=dict(given, adopt=str(copy)), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
    report['config']['as_the_driver_holds_it'] = {k: f.CFG.get(k) for k in sorted(set(given) | {'tempo', 'music_seconds', 'film_text', 'editor', 'free', 'graphic', 'research', 'fable', 'plan_review'})
                                                  if k not in ('scene_runs',)}
    say('the config:', report['config'])
else:
    names = ['rev_%d' % (i + 1) for i in range(len(old['scenes']))] + ['rev_s1']
    seq_run = 'rev_s1'
    f, asked = revision(names=names, cfg=dict(design='full', people=True, wave=3, cut_judges=2), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
f.KIT = root / 'no_kit'
seats = []
f.judge = lambda name, prompt, pics, schema, **kw: seats.append(name)
f.judged = lambda rows, **kw: {r[0]: None for r in rows}
t = time.time()
rec = f.REV.adopt()
report['adopt'] = dict(rec, seconds=round(time.time() - t))
say('0-adopt:', report['adopt'])
# The lanes' start, where film.main has it (after 0-adopt, before the music and the director). A film with the
# archive lane on takes the pack its config names: it is checked by the lane's own tool and copied into the
# film's reference folder, and no session with access to the web is started. A session the lanes would start
# themselves is written down here and never started.
web = []
lib.new_session = lambda name, *a, **k: web.append(name) or (run / 's' / name)
lib.submit = lambda *a, **k: None
lib.wait = lambda names: {n: dict(rc=0) for n in names}
t = time.time()
started = f.lanerun.film_start(f.RUN, f.REF, f.TEXT, f.CFG, f.log)
pack = Path(f.REF) / 'archive'
report['lanes'] = dict(on=f.lanerun.lanes.state(f.CFG), archive=started, sessions_the_lanes_asked_for=web, seconds=round(time.time() - t),
                       pack_in_the_film=dict(folder=str(pack), files=sum(1 for x in pack.rglob('*') if x.is_file()),
                                             mb=round(sum(x.stat().st_size for x in pack.rglob('*') if x.is_file()) / 1e6)) if pack.is_dir() else None)
say('lanes:', report['lanes'])
if CONFIG and given.get('archive') and given.get('archive_pack'):
    assert started and started.get('ok') and not web, 'the pack the config names was not taken as it is: %s, sessions asked: %s' % (started, web)
music = f.REV.music() if (f.CFG.get('music') or f.CFG.get('tempo')) else None
write(run / 'stage/0-music.json', music or {})
show = f.REV.show()
write(run / 'stage/1-show.json', show)
told = asked[-1]['text']                             # what the director that left the valid plan was given
report['director'] = dict(sessions=[a['name'] for a in asked], fallbacks='"fallbacks"' in told, scheme_of_words_asked='`"words_style"`' in told,
                          scheme_of_words_given='given with the film' in told, archive_pack_listed='The archive pack of this film' in told,
                          people='"people"' in told, sequences='An inserted sequence' in told, words_in=f.CFG.get('words_language'), characters=len(told))
say('the director was told:', report['director'])
report['show'] = dict(tries=show['tries'], revision=show['revision'], scenes=[(s['title'], s['seconds'], s['kind'], sorted(k for k in s if k in ('info', 'people', 'archive'))) for s in show['scenes']],
                      prompt_chars=len(asked[0]['text']), files=asked[0]['files'][:12], music=music and {k: music[k] for k in ('seconds', 'tempo', 'bars', 'analysed')})
say('1-show:', report['show'])
revised = {}
for s in plan['scenes']:
    k = [x['letter'] for x in old['scenes']].index(s['scene'])
    revised[names[k]] = list(s.get('notes') or {})
bar = revfilm.bar_frames(grid) if grid else 24
t = time.time()
drawn = {seq_run: [int(round(2 * bar)), int(round(2 * bar)) + 2]} if seq_run and plan.get('inserts') else {}
for s in old['scenes']:                              # a sequence made again: one shot as long as the delivered sequence played, and a few frames over
    if s['letter'] in remade:
        drawn[names[ord(s['letter']) - 65]] = [sum(p['to'] - p['from'] + 1 for p in old['parts'] if p['clip'][0] == s['letter']) + 5]
longer = {}                                          # a note that gives its shot another length: the stand-in scene keeps a version of that length
for s in (f.REV.plan() or {}).get('scenes') or []:
    for sid, n in s['notes'].items():
        if n.get('frames'):
            longer.setdefault(names[[x['letter'] for x in old['scenes']].index(s['letter'])], {})[sid] = n['frames']
sc, reg = run_scenes(f, show, revised=revised, graphic=drawn, frames=longer)
assert not isinstance(sc, Exception), sc
notes_read = {}
try:
    import revise                                    # the scene level reads the notes the film level wrote
    for n in reg:
        cfg_n = lib.read_json(root / n / 'config.json') or {}
        for p in sorted((root / n / 'notes').glob('*.md')) if (root / n / 'notes').is_dir() else []:
            got = revise.parse(p.read_text(), int(cfg_n.get('fix_cands', 1)), int(cfg_n.get('fix_cands_max', 3)))
            assert len(got.get('fallbacks') or []) == p.read_text().count('\n%s\n' % revfilm.FALLBACK), (n, p.name, 'the scene level does not read the parts the film level wrote')
            for j, part in enumerate([got] + list(got.get('fallbacks') or [])):      # the note itself, then what is tried next: each part read with its own hints
                notes_read['%s/%s%s' % (n, p.stem, ' fallback %d' % j if j else '')] = {k: part.get(k) for k in ('candidates', 'stage', 'risk', 'part', 'unlock', 'people', 'mentions', 'read')}
except ImportError:
    notes_read = 'this tree has no scene level'
report['scenes'] = dict(registered=reg, kept=sorted(n for n, r in sc['scenes'].items() if r.get('as_delivered')), seconds=round(time.time() - t),
                        scene_level_seed=seeded if scene_level else 'this tree has no scene level', notes_read=notes_read,
                        configs={n: {k: ({sid: len(row['beats']) for sid, row in v.items()} if k == 'words_beats' else v)       # the beats: how many fall in each shot
                                     for k, v in (lib.read_json(root / n / 'config.json') or {}).items() if k not in ('scene', 'shared', 'scene_line', 'design_info', 'people_brief')}
                                 for n in reg} if CONFIG else None,
                        plan=dict(words_style=(f.REV.plan() or {}).get('words_style'), rounds=revfilm.rounds(f.CFG),
                                  fallbacks={'%s.%s' % (s['letter'], sid): len(x.get('fallbacks') or []) for s in (f.REV.plan() or {}).get('scenes') or []
                                             for sid, x in s['notes'].items() if x.get('fallbacks')}) if CONFIG else None)
say('2-scenes:', report['scenes'])
t = time.time()
ed = f.REV.edit(show, sc)
write(run / 'stage/3-edit.json', ed)
report['edit'] = dict(ed['revision'], parts=len(ed['edl']), seconds=round(time.time() - t), timeline=(ed.get('timeline') or {}).get('ok'))
say('3-edit:', report['edit'])
new, was = pictures_of(f, show, sc, ed['edl']), None
t = time.time()
res, by = f.make_cut(show, sc, ed, only='4k')
f.check_sources(show, sc)
f.check_cut(show, res['parts'])
report['cut'] = dict(frames=res['frames'], on_beat=res.get('on_beat'), files={k: dict(rc=v['rc'], check=v.get('check')) for k, v in res['files'].items()},
                     encode_failed=res['encode_failed'], sound=res['sound'].get('ok'), seconds=round(time.time() - t))
say('3-cut:', report['cut'])
t = time.time()
out = f.REV.deliver(show, sc, res)
rev = lib.read_json(run / 'film' / 'revision.json') or {}
report['delivery'] = dict(out, shots=[(s['clip'], s['kind'], s['revised'], s['in_cut'], sorted(s['files'])) for s in rev.get('shots') or []], judges_asked=len(seats),
                          seconds=round(time.time() - t))
say('4-revision:', report['delivery'])
# the revised shots play new pictures in every part that names them; every other part plays the copy's pictures
k, wrong = 0, []
# (a delivered shot that played frames a lane printed words on, in a scene this plan continues: the scene's lane prints
# them again in a real run; the stand-in scene runs no lane and leaves the plain frames, so that shot is not compared)
again_by_lane = {'%s.%s' % (s['letter'], g['sid']) for s in old['scenes'] for g in s['groups']
                 if g.get('graphics') and any(c.startswith(s['letter'] + '.') for c in changed)} - changed
for p in ed['edl']:
    n = p['to'] - p['from'] + 1
    if p['clip'][0] in remade:                       # a new sequence in the place of the delivered one: none of its pictures is a delivered one
        if set(new[k:k + n]) & {hashlib.sha256(Path(revfilm.old_frame(c, x)).read_bytes()).hexdigest() for c in revfilm.old_clips(old) if c['id'][0] == p['clip'][0]
                                for x in range(1, c['frames'] + 1)}:
            wrong.append(p['clip'])
    elif p['clip'] in {c['id'] for c in revfilm.old_clips(old)}:
        c = next(c for c in revfilm.old_clips(old) if c['id'] == p['clip'])
        same = [hashlib.sha256(Path(revfilm.old_frame(c, x)).read_bytes()).hexdigest() for x in range(p['from'], min(p['to'], c['frames']) + 1)] == new[k:k + n]      # (a shot that is longer now has no delivered frame for its last ones)
        if same == (p['clip'] in changed) and p['clip'] not in again_by_lane:
            wrong.append(p['clip'])
    k += n
report['frame_for_frame'] = dict(parts=len(ed['edl']), wrong=wrong, left_to_the_lane=sorted(again_by_lane))
if longer:                                           # the shots that got another length: what the cut plays of them, the film's length, and each scene's track against its shots
    report['lengths'] = dict(asked=longer, cut=ed['revision'].get('lengths'), film_frames=[old['frames'], ed['revision']['frames'], res['frames']],
                             record=[(s['clip'], s.get('length')) for s in rev.get('shots') or [] if s.get('length')], sound={})
    for n in longer:
        with wave.open(str(root / n / 'sound' / 'ambience.wav')) as w:
            report['lengths']['sound'][n] = dict(samples=w.getnframes(), frames_of_the_contract=sum(int(x['frames']) for x in lib.read_json(root / n / 'hand' / 'contracts.json')['shots']),
                                                 samples_a_frame=w.getframerate() / 24.0)
    say('lengths:', report['lengths'])
report['copy_untouched'] = snapshot(OUT / 'old') == before
report['seconds'] = round(time.time() - t0)
shutil.copytree(run / 'film' / 'revision', OUT / 'revision', dirs_exist_ok=True)
for name in ('REVISION.md', 'revision.json'):
    shutil.copyfile(run / 'film' / name, OUT / name)
shutil.copytree(run / 'revise', OUT / 'revise', dirs_exist_ok=True)
(OUT / 'report.json').write_text(json.dumps(report, indent=1, default=str))
say('frame for frame:', report['frame_for_frame'], 'the copy untouched:', report['copy_untouched'])
assert not wrong and report['copy_untouched'] and out['ok'], report
print('revfilm_real ok')
