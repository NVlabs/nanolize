#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Other views of a finished scene: the film again as a mesh view, with one setting changed, a part of it only,
and side by side with the film. Nothing is written into the run's own folders: a variant is a small run of its
own at RUN/variants/NAME, made by the same machinery as the scene (code tasks in the sandbox, the frame farm, the
look after the farm, the encode of master.py).

    python3 drivers/variant.py RUN NAME --view mesh [--style lines|solid|paper] [--accent A,B] [--blur off] [--dof keep]
                                            [--samples N] [--post auto|off|keep]
    python3 drivers/variant.py RUN NAME --set dial=arabic [--set NAME=VALUE ...]
              both: [--frames A:B] [--shots S1,S2] [--res W H] [--look none] [--beside film] [--layout pair|halves|wipe]
    python3 drivers/variant.py RUN NAME --beside film|OTHER [--layout pair|halves|wipe] [--beside-width 1920]
              to start it: [--submit] [--kind gpu4] [--minutes 120] [--pool POOL]
    python3 drivers/variant.py RUN NAME --plan ...      what would be built and rendered; nothing is written
    python3 drivers/variant.py RUN NAME --status        what is there and what is left
    python3 drivers/variant.py RUN/variants/NAME --term N  (a node: the scheduler of the variant; agent.py starts it)

RUN is a scene run whose farm has rendered (RUN/farm/plan.json). --frames counts the frames of the film, from 1,
both ends included; --shots keeps whole shots; without either the whole film is made. --res gives another size of
the same shape (even numbers): a view is drawn at that size; a setting is built, timed and checked at the film's
size, as the film's shots were, and its file is saved at the smaller size for the farm.

  --view mesh   every shot's farm file is opened and saved again as a mesh view (kit/meshview.py); geometry, camera
                and animation are the film's, and the task refuses to save a view whose camera is not.
  --set         every shot is built again from the files its lock was built from, by the lock's own command with
                --set added (kit/sets/), through the same finish if the film's file was a finished one. The result
                must pass the scene's lock checks, with the film's camera and every protected value of
                the shot at every frame that is delivered (kit/samecam.py), or the variant fails. A scene with data
                (out/data): a setting that does not say `"data": true` is built on the very data of the film, and
                the data program run with it, into an empty folder, must give those bytes again; one that says so
                runs the program first, in the task's own copy. The two kinds are not mixed in one variant. Where
                the scene's sound has tracks that belong to a value of a setting, the variant gets the mix for its
                values (kit/soundcheck.py of the sound package), else the film's sound. A queued long take keeps
                its whole check and skips the judges' preview movie, since nobody votes on a setting variant.
  --look none   the frames as the farm renders them. Without it a variant of a scene that got a look after its farm
                (config film_look) is finished by the same pass with the same look, the mesh view too. A mesh view of a
                scene with a shot filmed by a small camera (camera_kind) is not: it keeps the farm's picture.
  --beside      one film of two: the run's film as it was cut (or another variant, whose film is waited for) and
                this one. pair: both whole pictures next to each other; halves: the left half of one and the right
                half of the other; wipe: the border between them travels across the frame and back. The sound is
                there once. Another --beside-width is another file (beside_film_pair_w1280.mp4).

What it writes, all under RUN/variants/NAME: ask.json (what was asked), plan.json (what that means: shots, files,
digests, frames, commands, and under `inputs` what of the scene it stands on), the folders of a run (q, s, tasks,
stage, farm), film/ (the frames in order and the sound cut to them), sound/ (a mix of its own, when it has one),
film_*.mp4, beside_*.mp4, and variant.json, the record: what was made from what, the digests, the checks, the
seconds a frame took.

A variant is made by any node that is given its folder: one batch job (variant_job.sh; the line is printed, --submit
runs it), a second one beside it for more GPUs, or the nodes of a pool (--pool POOL adds the folder to POOL/runs.txt).
A job that is preempted is simply submitted again: stages that are done are not repeated, a frame that has its
receipt is not rendered again (a picture that was written and had no receipt yet is). --kind names a kind of node
of supply.py (gpu4: four GPUs, the default; gpu8, gpu4i; cpu for a --beside alone); the job gets that kind's
resources and at most its minutes, and a job that could not do what is left is refused.

A variant belongs to the film it was made from. When the scene is taken back and made again (redo.py), its
variants go into the redo's folder with the farm and the film. A variant whose scene changed under it in any other
way, or whose own files were exchanged, is not continued and not handed out as done: --status says `stale`,
`broken` or `waiting` with the reason, and a scheduler that finds it so stops and waits (blocked.json, gate.py).

A scene asks for variants of itself with the config key `variants` (sched.py calls after_film): a list of argument
lists as above without RUN, made after 7-film by the pool the scene ran in. Off without the key; whatever goes
wrong there, the scene has ended well before, and the log says which request was left out and why.

This file is also where the scene scheduler finds the harness side of the scene's settings (given,
settings_note, settings_contract): which build script a scene gets, what a lead is told, what the other sessions
are told, and the block in the contract. All three do nothing without the config key `settings`."""
import importlib.util
import json
import os
import re
import shlex
import shutil
import tempfile
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import runnames  # noqa: E402

NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,39}\Z')
VIEWS = ('mesh',)
LAYOUTS = ('pair', 'halves', 'wipe')
PROTECT_ALWAYS = ('camera', 'shutter', 'focus')     # as sched.py: what a shot protects when nobody says otherwise
DATA_FILES = ('channels.npz', 'events.jsonl')        # what every scene with data has; its program may write more files beside them
DATA_ASIDE = ('META.json', 'NOTES.md')              # not compared: how the data is laid out, and the notes the scheduler copied in
# How the scene's data program is started inside a task: as kit/channels.py starts it (one thread, the kit on the
# path, the folder above out/ as the place), because the same bytes need the same start.
DATA_PY = ('env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$HOME/kit" '
           + runnames.SANDBOX_PY)
WIPE_S = 8.0                                        # seconds for the border of a wipe to cross the frame and come back
# A node takes a task only if the task's time ends before the node's own (agent.claim), so these are kept short:
VIEW_MIN = 25                                       # a mesh view of one shot: load, read the camera twice, save, two frames
VIEW_PER = 40                                       # ... and a minute more for every so many frames the camera is compared over
START_MIN = 11.5                                    # what a node needs before it takes a task: it hosts a scheduler only with ten minutes left
BAD_MOST = 2                                        # GPUs that may refuse the same frame before the variant stops: each of them is lost to its node
LOOKS = ('film', 'none')
# What of the scene's config a variant reads: a change of one of them is another scene to make a variant of.
CONF_KEYS = ('mode', 'res', 'protect', 'kit', 'fades', 'film_look', 'farm_frames', 'handle', 'settings', 'data')
MORE_MIN = 15                                       # what a shot built again may take beyond the film's own task: the data program, the comparison


class Refuse(Exception):
    """The request cannot be met; the text says why."""


import fileio
from fileio import read_json_io_p as read


def write(p, obj):
    fileio.write_json(p, obj, mkdir=False, indent=1)


def digest(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def data_of(folder):
    """The data of a scene as its program wrote it: {file name: digest} of the files that lie directly in the folder
    (the two standard ones and whatever the program wrote beside them), without DATA_ASIDE."""
    folder = Path(folder)
    return {p.name: digest(p) for p in sorted(folder.iterdir()) if p.is_file() and p.name not in DATA_ASIDE} if folder.is_dir() else {}


def kit_settings():
    """kit/sets/settings.py of this install, by its path (the harness and the builds read one file)."""
    spec = importlib.util.spec_from_file_location('c2v_kit_settings', HERE / 'kit' / 'sets' / 'settings.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- settings: what the scene scheduler asks here
# Who is told of the settings: one rule for every role text that goes through sched.role(), whoever added it. A role
# that writes the contract (its name starts with LEAD or has SOLO in it: LEAD.md, SOLO.md, a long take's TAKESOLO.md;
# or it is the role the config names for a solo author) is told how to declare them. Every other role is told what
# there is, because it writes code or a program that must read them (a builder, a shot's author, the author of the
# data program, a role another package adds), except the ones named here: they write neither, or their text is put
# after another role's (HERO.md after R2.md). Late sound has its own instructions for reading
# in/picture.json and declaring tracks. Those sessions do not get the scene's build or settings module.
QUIET = ('SOUND.md', 'SOUND_FOLLOW.md', 'CRITIC.md', 'EDITOR.md', 'ARCHIVE.md', 'RESEARCH.md', 'REVDIRECTOR.md', 'SHOWRUNNER.md', 'PLANNOTE.md', 'NOLIMIT.md',
         'SELFCHECK.md', 'HERO.md', 'SETTINGS.md')


def writes_contract(name, cfg=None):
    stem = str(name).rsplit('.', 1)[0].upper()
    return stem.startswith('LEAD') or 'SOLO' in stem or name == ((cfg or {}).get('solo_role') or 'SOLO.md')
WHAT_MOST = 240                                     # letters of a setting's description in a role text; the whole is in the contract
VALUES_MOST = 12                                    # values of one setting listed in a role text


def given(kit, cfg, base=None):
    """The files a scene's sessions are given beside their task, as [(file, 'out/NAME')]: the build script. A scene
    whose config has `settings` gets the build script that knows --set and the module its code imports instead
    (kit/sets/); every other scene gets the kit's build.py and nothing else, byte for byte as before.
    `base`: the build script another part of the harness made for this scene in the place of the kit's (a scene led
    by data: the kit's with a tail of its own). Without settings it is the scene's build script, as that part says;
    with settings it is given as out/build_base.py, and the script that knows --set runs it instead of the kit's."""
    kit = Path(kit)
    plain = kit / 'build.py'
    base = Path(base) if base else plain
    if not (cfg or {}).get('settings'):
        return [(base, 'out/build.py')]
    sets = kit / 'sets' if (kit / 'sets' / 'build.py').is_file() else HERE / 'kit' / 'sets'      # a kit of one's own without them
    files = [(sets / 'build.py', 'out/build.py'), (sets / 'settings.py', 'out/settings.py')]
    return files + ([(base, 'out/build_base.py')] if base.resolve() != plain.resolve() else [])


def settings_list(block):
    ks, lines = kit_settings(), []
    for name, e in block.items():
        vs = e.get('values') or [e['default']]
        vals = ', '.join('`%s`' % ks.shown(v) + (' (the film)' if ks.same(v, e['default']) else '') for v in vs[:VALUES_MOST])
        if len(vs) > VALUES_MOST:
            vals += ' and %d more (see `contracts.json`)' % (len(vs) - VALUES_MOST)
        line = '  - `%s`: %s%s.' % (name, vals, '' if e.get('values') else ' or another value of that kind')
        if e['what']:
            what = e['what'] if len(e['what']) <= WHAT_MOST else e['what'][:WHAT_MOST].rsplit(' ', 1)[0] + ' ... (the whole is in `contracts.json`)'
            line += ' ' + what.rstrip('.') + '.'
        if e['data']:
            line += ' It changes the scene\'s data (`"data": true`).'
        lines.append(line)
    return '\n'.join(lines)


def settings_note(name, contract, cfg):
    """The text about settings that follows a role's text, or ''. Only in a scene whose config has `settings` (true,
    or the settings the film wants declared). The session that writes the contract gets the part about declaring
    them (writes_contract). Every other session gets the other part when the contract it was handed has a
    `settings` block, unless its role is one of QUIET. It does not
    raise; a text that could not be made is said on the scheduler's output, because the film then promises a switch
    that nobody was told to build."""
    asked = (cfg or {}).get('settings') if isinstance(cfg, dict) else cfg
    if not asked:
        return ''
    try:
        from lib import cut
        lead = writes_contract(name, cfg if isinstance(cfg, dict) else None)
        if not lead and name in QUIET:
            return ''
        ks = kit_settings()
        if lead:
            block = ks.norm(asked)[0] if isinstance(asked, dict) else {}
        else:
            block = ks.norm((read(contract) or {}).get('settings'))[0]
            if not block:
                return ''
        t = (HERE / 'roles' / 'SETTINGS.md').read_text()
        for tag, keep in (('DECLARE', lead), ('ASKED', lead and bool(block)), ('USE', not lead)):
            t = cut(t, tag, keep=keep)
        return t.replace('@SETTINGS_LIST@', settings_list(block))
    except Exception as e:
        print('variant.settings_note: NO TEXT ABOUT SETTINGS for the role %s (%r): its session is not told of them' % (name, e),
              file=sys.stderr, flush=True)
        return ''


def settings_contract(source, cc, note, asked):
    """Put the `settings` block of the contract a lead wrote into the contract the scene hands on (cc), as
    kit/sets/settings.py normalises it. Only in a scene whose config has `settings`: without the key the contract is
    what it always was, whatever the lead wrote. What the config asks for (`settings`: {...}) is in the block
    whatever the lead wrote, in the words of the config; a contract may have ks.MOST settings, the config's first,
    and a declaration that did not fit is named. Never raises."""
    if not asked:
        return
    try:
        ks = kit_settings()
        block, problems = ks.norm((read(source) or {}).get('settings'))
        want, issues = ks.norm(asked) if isinstance(asked, dict) else ({}, [])
        problems.extend('config: ' + x for x in issues)
        for name, e in want.items():
            if name not in block:
                problems.append('setting %s: the film asks for it and the contract did not declare it: added as asked' % name)
            elif not ks.same(block[name]['default'], e['default']) or block[name].get('values') != e.get('values'):
                problems.append('setting %s: declared otherwise than the film asks: taken as asked' % name)
            row = dict(e, what=e['what'] or block.get(name, {}).get('what', ''))
            # Whether a setting changes the scene's data is the lead's to know where the film does not say: a config
            # entry that names "data" (true or false) wins, one that does not keeps what the contract declared.
            if block.get(name, {}).get('data') and not (isinstance(asked[name], dict) and 'data' in asked[name]):
                row['data'] = True
                problems.append('setting %s: the film does not say whether it changes the data, the contract says it does ("data": true): kept' % name)
            block[name] = row
        # every later reader normalises the block again and keeps its first MOST entries: the film's must be among them
        block = dict([(k, block[k]) for k in want] + [(k, e) for k, e in block.items() if k not in want])
        for key in list(block)[ks.MOST:]:
            del block[key]
            problems.append('setting %s: left out, a contract has at most %d settings and the film\'s come first' % (key, ks.MOST))
        if block:
            cc['settings'] = block
        if problems:
            note['settings'] = '; '.join(problems)
    except Exception as e:
        note['settings'] = 'the settings of the contract could not be read: %r' % (e,)


# ---------------------------------------------------------------- the finished run
def protectable(e):
    """As sched.py: a group, or a data path of the scene, the camera or the world. The scene scheduler drops every
    other entry of a protection list, so the film was made without it."""
    return isinstance(e, str) and (e in ('camera', 'shutter', 'aperture', 'focus') or re.fullmatch(r'(scene|camera|world)\.[\w.\[\]"\']+', e) is not None)


def source(run):
    """What a variant needs to know of a finished scene run. Refuse when it is not one."""
    run = Path(run).resolve()
    plan, con = read(run / 'farm' / 'plan.json'), read(run / 'hand' / 'contracts.json')
    if not plan or not plan.get('groups') or not con:
        raise Refuse('%s is not a scene run whose farm has a plan (farm/plan.json, hand/contracts.json)' % run)
    conf = read(run / 'config.json', {}) or {}
    res = [int(x) for x in (con.get('resolution') or conf.get('res') or [3840, 2160])]
    stage = '5-revise.json' if (run / 'stage/5-revise.json').is_file() else '5-fix.json'
    fix = (read(run / 'stage' / stage, {}) or {}).get('shots') or {}
    shots, k = [], 0
    for gi, g in enumerate(plan['groups']):
        n = int(g['frames'])
        shot = next((s for s in con.get('shots') or [] if str(s.get('id')).upper() == str(g['sid']).upper()), {})
        base = conf.get('protect')
        protect = [e for e in (PROTECT_ALWAYS if base is None else base) if protectable(e)]
        for e in list(shot.get('protect') or []) + list((fix.get(g['sid']) or {}).get('protect') or []):
            if protectable(e) and e not in protect:
                protect.append(e)
        # `frames`: how many of the shot's frames the run rendered; `picks`: which, when not all (config farm_frames)
        shots.append(dict(sid=g['sid'], group=gi, frames=n, first=k + 1, last=k + n, blend=g.get('blend'), sha256=g.get('sha256'),
                          expect_s=float(g.get('expect_s') or 0), version=g.get('version'), adopted=bool(g.get('adopted')),
                          partial=bool(g.get('pick')), picks=[int(f) for f in g['pick']] if g.get('pick') else None,
                          length=int(g.get('length') or n), protect=protect,
                          targets=[str(t['part']) for t in shot.get('targets') or [] if isinstance(t, dict) and t.get('part')]))
        k += n
    return dict(run=run, plan=plan, contract=con, conf=conf, res=res, shots=shots, frames=k,
                release=(run / 'release.sha256').read_text().strip() if (run / 'release.sha256').exists() else None)


def same_install(run, conf):
    """Is this install the one the scene was made with: its programs, its templates, its kit? None when that
    cannot be told (the scene has no pin, or this process is older than the files of its install)."""
    try:
        import release
        script = (read(Path(run) / 'sched.json') or {}).get('script', 'sched.py')
        return release.identity(conf, script) == (Path(run) / 'release.sha256').read_text().strip()
    except (Exception, SystemExit):
        return None


def chain(run, blend):
    """The tasks that made a farm file, the lock first: [(task name, its journal)]. A finished file names the file
    it was made from as its read-only `src`. Refuse when the file was not made by a build that can be repeated."""
    out, b = [], Path(blend)
    while True:
        if len(b.parents) < 4 or b.parents[3].name != 's' or b.parents[3].parent != Path(run):
            raise Refuse('%s is not the result of a task of this run' % blend)
        name = b.parents[2].name
        j = read(Path(run) / 'tasks' / (name + '.json'))
        if not j or j.get('kind') != 'cmd' or not j.get('cmd'):
            raise Refuse('task %s has no journal to repeat' % name)
        out.insert(0, (name, j))
        src = [x for x in j.get('ro') or [] if x.endswith(':src')]
        if not src:
            break
        if len(out) >= 3:
            raise Refuse('%s was made in more steps than this program repeats' % blend)
        b = Path(src[0][:-4]) / b.name
    if 'out/build.py' not in out[0][1]['cmd']:
        raise Refuse('%s was not made by a build of the scene (task %s)' % (blend, out[0][0]))
    return out


def lock_command(cmd, sid, items):
    """The lock's own command with the settings added to its build. Nothing else of it is changed: the shot is built,
    timed and checked exactly as the film's was (also when the variant is asked for at a smaller size: the size is
    given to the saved file at the end, see remake)."""
    pat = re.compile(r'(-P out/build\.py -- --shot %s --save)(?=\s)' % re.escape(sid))
    if len(pat.findall(cmd)) != 1:
        raise Refuse('the lock of %s was not started the way this program knows (out/build.py -- --shot %s --save): %s' % (sid, sid, cmd[:200]))
    return pat.sub(lambda m: ' '.join([m.group(1)] + [shlex.quote(x) for x in items]), cmd)


# ---------------------------------------------------------------- what is asked, and what it means
def parse(argv):
    """The arguments after RUN NAME as a request (ask.json) and the options of this call. Refuse for a wrong one."""
    ask = dict(mode=None, view=None, spec={}, set=[], frames=None, shots=None, res=None, look=None, beside=[])
    opt = dict(plan=False, status=False, submit=False, kind=None, minutes=None, pool=None, layout='pair', width=1920)
    i, beside = 0, []

    def integer(raw):
        try:
            return int(raw)
        except ValueError:
            raise Refuse('expected a whole number, got %r' % raw) from None

    def value(n=1):
        nonlocal i
        if i + n >= len(argv):
            raise Refuse('%s needs %s' % (argv[i], 'a value' if n == 1 else '%d values' % n))
        v = argv[i + 1:i + 1 + n]
        i += n
        return v[0] if n == 1 else v
    while i < len(argv):
        k = argv[i]
        if k == '--view':
            ask['mode'], ask['view'] = 'view', value()
            if ask['view'] not in VIEWS:
                raise Refuse('no view %r (there is: %s)' % (ask['view'], ', '.join(VIEWS)))
        elif k == '--set':
            ask['mode'] = ask['mode'] or 'set'
            ask['set'].append(value())
        elif k in ('--style', '--blur', '--dof', '--post'):
            val = value()
            allowed = {'--style': ('lines', 'solid', 'paper'), '--post': ('auto', 'off', 'keep'),
                       '--blur': ('keep', 'off'), '--dof': ('keep', 'off')}
            if val not in allowed[k]:
                raise Refuse('%s takes %s; got %r' % (k, ' or '.join(allowed[k]), val))
            ask['spec'][k[2:]] = val
        elif k == '--samples':
            val = value()
            if not val.isdigit() or not 1 <= int(val) <= 4096:
                raise Refuse('--samples takes a number from 1 to 4096; got %r' % val)
            ask['spec']['samples'] = int(val)
        elif k == '--accent':
            v = value()
            ask['spec']['accent'] = [] if v == 'none' else [x.strip() for x in v.split(',') if x.strip()]
        elif k == '--frames':
            m = re.match(r'(\d+):(\d+)\Z', value())
            if not m or not 1 <= int(m.group(1)) <= int(m.group(2)):
                raise Refuse('--frames takes FIRST:LAST, counted in the film from 1')
            ask['frames'] = [int(m.group(1)), int(m.group(2))]
        elif k == '--shots':
            ask['shots'] = [x.strip().upper() for x in value().split(',') if x.strip()]
        elif k == '--res':
            w, h = value(2)
            ask['res'] = [integer(w), integer(h)]
            if any(x < 4 or x % 2 for x in ask['res']):
                raise Refuse('--res requires even sizes of at least four pixels')
        elif k == '--look':
            val = value()
            if val not in LOOKS:
                raise Refuse('--look takes %s' % ' or '.join(LOOKS))
            ask['look'] = None if val == 'film' else val    # film: what is done anyway
        elif k == '--beside':
            beside.append(value())
        elif k == '--layout':
            opt['layout'] = value()
            if opt['layout'] not in LAYOUTS:
                raise Refuse('no layout %r (there are: %s)' % (opt['layout'], ', '.join(LAYOUTS)))
        elif k == '--beside-width':
            opt['width'] = integer(value())
            if opt['width'] < 16 or opt['width'] % 2:
                raise Refuse('--beside-width takes an even number of pixels, 16 at least')
        elif k in ('--kind', '--pool'):
            opt[k[2:]] = value()
        elif k == '--minutes':
            opt['minutes'] = integer(value())
            if opt['minutes'] <= 0:
                raise Refuse('--minutes takes a number of minutes above 0')
        elif k in ('--plan', '--status', '--submit'):
            opt[k[2:]] = True
        else:
            raise Refuse('unknown argument ' + k)
        i += 1
    if ask['view'] and ask['set']:
        raise Refuse('a view and a setting are two variants: ask for them under two names')
    if ask['shots'] == []:
        raise Refuse('--shots needs a shot id')
    if ask['spec'] and not ask['view']:
        raise Refuse('view options require --view mesh')
    if not ask['mode'] and any(ask[k] for k in ('shots', 'frames', 'res', 'look')):
        raise Refuse('--frames, --shots, --res and --look say how a variant is made: they go with --view or --set')
    ask['beside'] = [dict(of=b, layout=opt['layout'], width=opt['width']) for b in dict.fromkeys(beside)]
    return ask, opt


def selection(src, ask):
    """Which frames of which shots: [{sid, group, frames: [shot frames], film: [film frames]}], in film order. The
    film's frames are the frames the run rendered, counted from 1 in the order of its shots."""
    known = [s['sid'] for s in src['shots']]
    for sid in ask.get('shots') or []:
        if sid not in known:
            raise Refuse('no shot %s in this run (it has: %s)' % (sid, ', '.join(known)))
    a, b = ask.get('frames') or [1, src['frames']]
    if a > src['frames']:
        raise Refuse('--frames %d:%d: the film has %d frames' % (a, b, src['frames']))
    out = []
    for s in src['shots']:
        if ask.get('shots') and s['sid'] not in ask['shots']:
            continue
        lo, hi = max(a, s['first']), min(b, s['last'])
        if lo > hi:
            continue
        own = s['picks'] or list(range(1, s['frames'] + 1))          # the shot's frames the run rendered, in order
        out.append(dict(sid=s['sid'], group=s['group'], frames=own[lo - s['first']:hi - s['first'] + 1], film=list(range(lo, hi + 1))))
    if not out:
        raise Refuse('no frame of the film is in what was asked')
    return out


def fingerprint(obj):
    import hashlib
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'), default=str).encode()).hexdigest()


def bound(run, sids):
    """What of the scene a variant of these shots stands on, as it is now: {name: digest or None}. A scene that is
    taken back and made again (redo.py) has other values here, and what was made from the old ones is not a variant
    of the new film. Only what a variant reads is in it, so that a note another program adds to a stage record
    later does not look like another film: the farm's files of these shots, the place of every shot in the film,
    the contract, what the shots protect, the chosen data, the look after the farm, the keys of the config."""
    run = Path(run)
    plan, conf = read(run / 'farm' / 'plan.json') or {}, read(run / 'config.json', {}) or {}
    groups = plan.get('groups') or []
    out = dict(farm=fingerprint([{k: g.get(k) for k in ('sid', 'blend', 'sha256', 'frames', 'pick', 'length', 'version')} for g in groups if g.get('sid') in sids]),
               order=fingerprint([[g.get('sid'), g.get('frames')] for g in groups]),
               config=fingerprint({k: conf.get(k) for k in sorted(set(CONF_KEYS) | {k for k in conf if k.startswith('film_look')})}))
    for name in ('hand/contracts.json', 'stage/5-fix.json', 'stage/5-revise.json'):
        out[name] = digest(run / name) if (run / name).is_file() else None
    stage = '1-solo' if conf.get('mode') == 'solo' else '2-build'
    out['data'] = fingerprint(((read(run / 'stage' / (stage + '.json')) or {}).get('data') or {}).get('pin'))
    look = read(run / 'farm' / 'look.json') or {}
    out['look'] = fingerprint([look.get('state'), look.get('pass_key')])
    if conf.get('sound') == 'follow':
        note = (read(run / 'stage/7-film.json') or {}).get('sound_follow') or {}
        out['follow'] = fingerprint([note.get('state'), note.get('files'), note.get('in_film')])
    if conf.get('master_peak') in ('report', 'fix'):
        import deliver
        out['master'] = fingerprint(deliver.master_policy(conf))
    if conf.get('lock_queue') is True:
        out['lock_queue'] = fingerprint(True)
    return out


def changed(plan):
    """What of the scene is no longer what this variant was planned on: names, [] when all is as it was."""
    was = plan.get('inputs') or {}
    now = bound(plan['run'], [r['sid'] for r in plan['shots']])
    return sorted(k for k in set(was) | set(now) if was.get(k) != now.get(k))


WHAT = dict(farm='the files the farm rendered these shots from', order='the shots of the film and their lengths', config='the scene\'s config',
            data='the scene\'s chosen data', look='the look the film got after its farm')


def changed_text(names):
    return 'the scene is not what this variant was planned on (%s)' % ', '.join(WHAT.get(n, n) for n in names)


def film_look(src, ask):
    """The look the film got after its farm (config film_look, lookfarm.py) as keys for the variant's own config,
    and a sentence for the plan when the variant gets none although the film has one. A variant stands beside the
    film, so it is finished by the same pass with the same look; --look none asks for the farm's own picture. A mesh
    view of a film whose pass was a small camera's keeps the farm's own picture by itself."""
    import lookfarm
    conf = src['conf']
    spec = lookfarm.spec(conf)
    if spec is None:
        return {}, None
    if ask.get('look') == 'none':
        return {}, 'made without the look the film got after its farm (--look none): beside the film it differs by that look as well'
    if ask.get('mode') == 'view' and (src['run'] / 'farm' / 'camera.inputs.json').is_file():
        # the film's pass after the farm was a camera's (lookfarm.py keeps what it was asked there): that camera sets
        # its exposure by the picture it is given, so on a mesh view it would meter the mesh and not the film
        return {}, ('a shot of the film is filmed by a small camera, whose pass after the farm sets the exposure by the picture it gets: '
                    'the mesh view keeps the farm\'s own picture, as with --look none')
    state = (read(src['run'] / 'farm' / 'look.json') or {}).get('state')
    if state != 'applied':
        return {}, 'the scene asks for a look after the farm (film_look) and its own film did not get it (%s): the variant gets none either' % (state or 'not done')
    try:
        text = lookfarm._look_text(spec, src['run'])[0]
    except (OSError, ValueError) as e:
        raise Refuse('the look of the film cannot be read (config film_look): %s' % e)
    keys = {k: val for k, val in conf.items() if k.startswith('film_look_')}      # how the pass runs, and what other packages add to the look
    keys['film_look'] = json.loads(text) if text else 'none'      # the look itself, not a path: it is the film's at this moment
    return keys, None


def resolve(run, name, ask):
    """What a request means for this run: the plan (plan.json). Everything that can be refused is refused here,
    before a folder is made or a job is submitted."""
    if not NAME.match(name):
        raise Refuse('a variant\'s name is letters, digits, - and _ (at most 40): %r' % name)
    src = source(run)
    if ask['mode'] not in ('view', 'set'):
        raise Refuse('say what to make: --view mesh or --set NAME=VALUE')
    res = ask.get('res') or src['res']
    if abs(res[0] * src['res'][1] - res[1] * src['res'][0]) > 0.01 * res[1] * src['res'][0]:
        raise Refuse('--res %d %d is another shape of picture than the film (%d x %d)' % (res[0], res[1], src['res'][0], src['res'][1]))
    plan = dict(name=name, run=str(src['run']), mode=ask['mode'], resolution=res, source_resolution=src['res'], source_release=src['release'],
                same_install=same_install(src['run'], src['conf']), film_frames=src['frames'], whole=False, shots=[], settings=None, warnings=[])
    if ask.get('frames') and ask['frames'][1] > src['frames']:
        plan['warnings'].append('--frames %d:%d ends after the film: it has %d frames, the variant ends with it' % (ask['frames'][0], ask['frames'][1], src['frames']))
    look, why = film_look(src, ask)
    plan['look'] = look or None
    if why:
        plan['warnings'].append(why)
    if plan['same_install'] is False:
        plan['warnings'].append('this install is not the one the scene was made with (its programs or its kit changed since): '
                                + ('the shots are built again by other programs than the film\'s, so more than the setting may differ'
                                   if ask['mode'] == 'set' else 'the film\'s files are read by other programs than made them'))
    given = {}
    if ask['mode'] == 'set':
        ks = kit_settings()
        block, _ = ks.norm(src['contract'].get('settings'))
        if not block:
            raise Refuse('this scene declares no settings (hand/contracts.json has no "settings")')
        try:
            given = ks.chosen(block, ask['set'])
        except ValueError as e:
            raise Refuse(str(e))
        changed = sorted(k for k, v in given.items() if block[k]['data'] and not ks.same(v, block[k]['default']))
        plan['settings'] = dict(given=given, items=ks.arguments(given)[1::2], data=bool(changed),
                                data_names=changed,
                                same_as_film=[k for k, v in given.items() if ks.same(v, block[k]['default'])])
    for part in selection(src, ask):
        s = src['shots'][part['group']]
        if s['adopted'] or not s['blend']:
            raise Refuse('shot %s was taken over from a delivered scene: this run has no file to make it from (leave it out with --shots)' % s['sid'])
        blend = Path(s['blend'])
        if not s['sha256']:
            raise Refuse('the farm file has no digest: ' + s['sid'])
        if not blend.is_file():
            raise Refuse('the farm file of %s is gone: %s' % (s['sid'], blend))
        row = dict(sid=s['sid'], group=s['group'], source_blend=str(blend), source_sha256=s['sha256'], version=s['version'],
                   frames=part['frames'], film=part['film'], shot_frames=s['length'], source_expect_s=s['expect_s'])
        if ask['mode'] == 'view':
            spec = dict(ask['spec'])
            spec.setdefault('accent', s['targets'])
            if ask.get('res'):
                spec['res'] = res
            if look:                                # lens and film come from the pass after the farm, as the film's did: not from the file's compositor as well
                if spec.setdefault('post', 'off') != 'off' and not any('--post' in w for w in plan['warnings']):
                    plan['warnings'].append('--post %s keeps the compositor of the shots, and the look after the farm adds the lens again: '
                                            'ask with --look none for the compositor\'s picture' % spec['post'])
            if len(part['frames']) < s['length']:   # a part of the shot: the proof is of that part, and the camera is compared over it
                middle = (len(part['frames']) - 1) // 2
                spec['check'] = part['frames'][middle:middle + 2]
                spec['frames'] = [part['frames'][0], part['frames'][-1]]
            span = part['frames'][-1] - part['frames'][0] + 1
            # excl: the task's minutes count from the moment a node starts it (lib.submit), not while it waits for one
            row['make'] = [dict(task='mk_' + s['sid'], kind='view', spec=spec, ro=['%s:src' % blend.parent], gpus=1,
                                minutes=VIEW_MIN + (span + VIEW_PER - 1) // VIEW_PER, excl=True,
                                cmd='cd ~/work && mkdir -p out && blender -b --disable-autoexec %s -t 8 --python-exit-code 1 -P meshview.py -- %s %s > out/log.txt 2>&1'
                                    % (shlex.quote('src/' + blend.name), shlex.quote('out/' + blend.name), shlex.quote(json.dumps(spec, sort_keys=True))))]
        else:
            row['make'] = remake(src, s, blend, plan['settings'], res, [part['frames'][0], part['frames'][-1]])
        if ask['mode'] == 'view' and src['conf'].get('medium'):
            row['make'][0]['ro'].append('%s:medium' % (src['run'] / 'medium'))
        plan['shots'].append(row)
    plan['frames'] = sum(len(r['frames']) for r in plan['shots'])
    plan['whole'] = plan['frames'] == src['frames']
    plan['strip'] = any(s['partial'] for s in src['shots'])
    plan['inputs'] = bound(src['run'], [r['sid'] for r in plan['shots']])
    if plan['strip']:
        plan['warnings'].append('the run rendered only chosen frames of its shots (farm_frames) and cut no film: the variant is made of the same '
                                'frames, one after the other, without sound')
    plan['films'] = film_names(res)
    return plan


def remake(src, s, blend, sets, res, span):
    """The tasks that build one shot again with other settings: the lock, then the finish if the film's file had one."""
    steps = chain(src['run'], blend)
    lock, j = steps[0]
    seed = src['run'] / 's' / lock / 'inputs' / 'out'
    if not seed.is_dir():
        raise Refuse('the files the lock of %s was built from are gone (%s)' % (s['sid'], seed))
    items = [x for it in sets['items'] for x in ('--set', it)]
    cmd = lock_command(j['cmd'], s['sid'], items)
    pre, data, ro = '', None, list(j.get('ro') or [])
    meta = read(seed / 'data' / 'META.json')
    if (seed / 'data').exists() or src['contract'].get('data'):
        if not isinstance(meta, dict):
            raise Refuse('missing or invalid data/META.json for ' + s['sid'])
        prog = str(meta.get('program') or '')
        data = dict(program=prog, changed_by_setting=bool(sets['data']), film=data_of(seed / 'data'))
        if prog != 'simulate.py' or not (seed / prog).is_file():
            raise Refuse('the data of %s names no program that is among the lock\'s files (META.json "program": %r)' % (s['sid'], prog))
        if not set(DATA_FILES) <= set(data['film']):
            raise Refuse('incomplete motion data for ' + s['sid'])
        if src['contract'].get('data'):             # a scene led by data: the lock was built on the version the scene chose, and still is
            stage = '1-solo' if src['conf'].get('mode') == 'solo' else '2-build'
            pin = ((read(src['run'] / 'stage' / (stage + '.json')) or {}).get('data') or {}).get('pin')
            need = {'data/' + n for n in DATA_FILES} | {'data/META.json', prog}
            if not isinstance(pin, dict) or not need <= set(pin):
                raise Refuse('motion data differs from the chosen version for %s (the scene has pinned no version)' % s['sid'])
            for name, value in pin.items():         # every file the pin names, the ones a program wrote beside the standard ones too
                if not (seed / name).is_file() or digest(seed / name) != value:
                    raise Refuse('motion data differs from the chosen version for %s (%s)' % (s['sid'], name))
            data['pin'] = pin                       # what the lock built again is held to (lock_ok), file by file
        again = '%s out/%s %s' % (DATA_PY, shlex.quote(prog), ' '.join(shlex.quote(x) for x in items))
        # The lock itself needs no pack. Its simulation may have read ref/.
        import simlane
        ref = simlane.program_ref(src['run'])
        if ref and ref + ':ref' not in ro:
            ro.append(ref + ':ref')
        if sets['data'] and set(sets['given']) - set(sets['data_names']) - set(sets['same_as_film']):
            raise Refuse('make data changes and other changes in separate variants')
        if sets['data']:                            # the setting changes the data: made again here, in this task's own copy
            pre = 'cd ~/work && %s > out/data_again.log 2>&1 && ' % again
        else:                                       # it must not: the film's bytes are built on, and the program is asked to prove it beside them
            pre = 'cd ~/work && rm -rf again && mkdir again && cp -r out again/out && rm -rf again/out/data && '
            if ref:
                pre += 'ln -s ../ref again/ref && '
            pre += '(cd again && %s > ../out/data_again.log 2>&1) && ' % again
    spec = dict(protect=s['protect'])
    if span != [1, s['length']]:                    # a part of the shot is delivered: the camera is compared over that part
        spec['frames'] = span
    if list(res) != list(src['res']):               # another size: the film's build, saved at that size once it is known to be the same shot
        spec['resize'] = list(res)
    spec = json.dumps(spec, sort_keys=True)
    compare = (' && blender -b --disable-autoexec out/%s -t 8 --python-exit-code 1 -P samecam.py -- %s %s out/samecam.json >> out/samecam.log 2>&1'
               % (shlex.quote(blend.name), shlex.quote('film/' + blend.name), shlex.quote(spec)))
    film = '%s:film' % blend.parent
    make = [dict(task='mk_' + s['sid'], kind='lock', cmd=pre + cmd, seed=str(seed), ro=ro, gpus=int(j.get('ngpu', 1)),
                 minutes=float(j.get('minutes', 10)) + MORE_MIN, excl=bool(j.get('excl')), data=data, of=lock)]
    if src['conf'].get('lock_queue') is True and j.get('proof') == s['sid']:
        # Only remove the scheduler's exact movie command. Leave an unfamiliar journal or kit alone.
        import flow, take
        tail = take.reel_command(s['sid'], src['conf'])
        if cmd.endswith(tail) and take.plan(s['length'], s['sid'], src['run'] / 'hand', src['conf']):
            proof = flow.task(Path(src['conf'].get('kit') or HERE / 'kit'), s['sid'], print)
            if proof:
                make[0].update(cmd=pre + cmd[:-len(tail)], stills_only=True, **proof)
    if len(steps) == 1:
        make[0]['cmd'] += compare
        make[0]['ro'].append(film)
    else:
        fin, fj = steps[-1]
        make.append(dict(task='fin_' + s['sid'], kind='finish', cmd=fj['cmd'] + compare,
                         ro=[x for x in fj.get('ro') or [] if not x.endswith(':src')] + [film], src='mk_' + s['sid'], gpus=int(fj.get('ngpu', 1)),
                         minutes=float(fj.get('minutes', 10)) + MORE_MIN, excl=bool(fj.get('excl')), of=fin))
    for m in make:
        m['protect'] = s['protect']
    return make


def film_names(res):
    """The masters of a variant: (file name, width to scale to or None, crf)."""
    w, h = res
    if w > 1920:
        return [['film_4k.mp4' if w == 3840 else 'film_%dp.mp4' % h, None, 16], ['film_1080.mp4', 1920, 20]]
    return [['film_1080.mp4' if w == 1920 else 'film_%dp.mp4' % h, None, 18]]


def beside_frames(run, plan, of):
    """The pictures of the other side, by film frame: {film frame: path}. `of` is `film` or another variant. Only
    pictures that are there: the film's are the frames as it was cut (film/seq: a frame with graphics printed on it
    is that picture, which the farm's own is not), a variant's are those of its finished film."""
    run = Path(run)
    mine = [k for r in plan['shots'] for k in r['film']]
    if of == 'film':
        src = source(run)
        seq = run / 'film' / 'seq'
        if any(s['partial'] for s in src['shots']):
            raise Refuse('the run rendered only chosen frames (farm_frames): it has no film to stand beside')
        out = {k: str(seq / ('%06d.png' % k)) for k in mine if (seq / ('%06d.png' % k)).exists()}
        if len(out) < len(mine):
            raise Refuse('the film of this run is not cut, or not for all these frames (%d of %d pictures in %s): ask for --beside film once it is'
                         % (len(out), len(mine), seq))
    else:
        if not NAME.match(of) or of == plan['name']:
            raise Refuse('--beside takes `film` or the name of another variant of this run')
        other = read(run / 'variants' / of / 'film' / 'frames.json')
        if other is None or not (run / 'variants' / of / 'stage' / '3-film.json').exists():
            if not read(run / 'variants' / of / 'plan.json'):
                raise Refuse('there is no variant %s of this run' % of)
            raise Refuse('variant %s has not made its film yet: add --beside %s once it has' % (of, of))
        out = {int(k): str(run / 'variants' / of / 'film' / 'seq' / ('%06d.png' % (i + 1))) for i, k in enumerate(other)}
    both = {k: out[k] for k in mine if k in out}
    if not both:
        raise Refuse('%s and %s have no frame of the film in common' % (plan['name'], of))
    return both


def beside_check(run, plan, of):
    """Can this side by side be made, as far as can be told when it is asked for? Refuse when not. The film must be
    cut. Another variant must be there, not have failed, and share frames with this one; it need not be finished:
    the side by side waits for its film (stage_beside)."""
    run = Path(run)
    if of == 'film':
        return beside_frames(run, plan, of)
    if not NAME.match(of) or of == plan['name']:
        raise Refuse('--beside takes `film` or the name of another variant of this run')
    other = read(run / 'variants' / of / 'plan.json')
    if not other:
        raise Refuse('there is no variant %s of this run' % of)
    if (run / 'variants' / of / 'failed.flag').exists() or changed(other):
        raise Refuse('variant %s failed or is of the film before: nothing can stand beside it' % of)
    mine = {k for r in plan['shots'] for k in r['film']}
    if not mine & {k for r in other['shots'] for k in r['film']}:
        raise Refuse('%s and %s have no frame of the film in common' % (plan['name'], of))


def pictures_id(paths):
    """One value for a list of pictures as they are now (where each leads, its size and when it was written): the
    other side of a side by side is somebody else's work, and may be made again."""
    rows = []
    for p in paths:
        try:
            st = os.stat(p)
            rows.append([os.path.realpath(p), st.st_size, st.st_mtime_ns])
        except OSError:
            rows.append([str(p), None, None])
    return fingerprint(rows)


# ---------------------------------------------------------------- the folder of a variant, and the job that makes it
def folder(run, name):
    if not NAME.fullmatch(name):
        raise Refuse('a variant\'s name is letters, digits, - and _ (at most 40): %r' % name)
    return Path(run).resolve() / 'variants' / name


class asking:
    """One writer of ask.json at a time. A lock file made with O_EXCL, as everywhere in the harness (a lock of the
    file system itself is not something every file system here gives); one older than a minute was left by a
    process that died."""

    def __init__(self, v):
        self.path = Path(v) / '.ask.lock'

    def __enter__(self):
        end = time.time() + 30
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 60:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    continue
                if time.time() > end:
                    raise Refuse('another request is changing this variant right now: ask again')
                time.sleep(0.2)

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def side_tag(b):
    """A side by side by its other side, its layout and, when it is not the usual one, its width: two widths are
    two films, with two names."""
    wide = int(b.get('width') or 1920)
    return '%s_%s' % (b['of'], b['layout']) + ('' if wide == 1920 else '_w%d' % wide)


def side_stage(b):
    wide = int(b.get('width') or 1920)
    return '4-beside-%s-%s' % (b['of'], b['layout']) + ('' if wide == 1920 else '-w%d' % wide)


def side_file(b):
    return 'beside_%s.mp4' % side_tag(b)


def sides_missing(v, ask):
    return [b for b in (ask or {}).get('beside') or [] if not (Path(v) / 'stage' / (side_stage(b) + '.json')).exists()]


def build_faults(film, now):
    """What the film's build did and a build with other settings did not: the base, a region, a pass over the set,
    the shot's set-up and module. build.py reports such a failure and goes on (an author sees it and repairs it); a
    variant has no author, so a part of the scene that is missing would go to the farm unseen. A list of sentences."""
    def why(e):
        return (str((e or {}).get('error') or '').strip().splitlines() or ['no reason given'])[-1][:200]
    out = []
    if (film.get('base') or {}).get('ok') and not (now.get('base') or {}).get('ok'):
        out.append('base.py failed (%s)' % why(now.get('base')))
    was = {e.get('id'): e for e in film.get('packages') or [] if isinstance(e, dict)}
    for e in now.get('packages') or []:
        if (was.get(e.get('id')) or {}).get('status') == 'loaded' and e.get('status') != 'loaded':
            out.append('region %s: %s (%s)' % (e.get('id'), e.get('status'), why(e)))
    for key in ('finish', 'surface', 'motion', 'look', 'cams', 'shot'):
        if (film.get(key) or {}).get('ok') and not (now.get(key) or {}).get('ok'):
            out.append('%s failed (%s)' % ('the module of the shot' if key == 'shot' else key + '.py', why(now.get(key))))
    for a, b in zip(film.get('shots') or [], now.get('shots') or []):
        if a.get('ok') and not b.get('ok'):
            out.append('the set-up of shot %s failed (%s)' % (b.get('id'), why(b)))
    return out


def create(run, name, ask, by='operator'):
    """Make RUN/variants/NAME for a new request, or add to one that is there. Returns (folder, plan, what was done).
    A new folder is made beside its place, whole and pinned, and then given its name: a call that dies leaves
    nothing a node could take for a run. A side by side is added to the request first and the end mark of the
    variant is taken away after that (host() reads the request once more after it has set the mark), so a request
    that arrives while the variant ends is neither lost nor left behind a mark that says done."""
    import release
    v = folder(run, name)
    old = read(v / 'ask.json')
    if old is None:
        if v.exists():
            raise Refuse('%s is there and is not a variant (no ask.json): move it away or take another name' % v)
        plan = resolve(run, name, ask)
        for b in ask.get('beside') or []:
            beside_check(run, plan, b['of'])
        src_conf = read(Path(run) / 'config.json', {}) or {}
        conf = dict(variant=name, src=str(Path(run).resolve()))
        if src_conf.get('kit'):                     # the kit the scene's tasks ran on: a setting is built on it again
            conf['kit'] = src_conf['kit']
        conf.update(plan.get('look') or {})         # film_look: the workers of this farm write what the look pass reads
        v.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix='.%s-' % name, dir=v.parent))
        try:
            os.chmod(tmp, 0o755)
            for d in ('q/todo', 'q/run', 'q/done', 'q/agents', 's', 'tasks', 'stage', 'lease', 'log', 'film',
                      'farm/todo', 'farm/claimed', 'farm/done', 'farm/dups', 'farm/workers', 'farm/slots', 'farm/out', 'farm/records',
                      'farm/bad', 'farm/logs', 'farm/stale'):
                (tmp / d).mkdir(parents=True, exist_ok=True)
            # as for every run that starts no session: an open farm, so that no node keeps GPUs back for sessions to come
            (tmp / 'farm' / 'open').write_text(str(time.time()))
            write(tmp / 'plan.json', plan)
            write(tmp / 'ask.json', dict(ask, name=name, run=str(Path(run).resolve()), asked=time.time(), by=by))
            release.pin(tmp, conf, 'variant.py')
            write(tmp / 'config.json', conf)
            write(tmp / 'sched.json', dict(script='variant.py'))
            try:
                os.rename(tmp, v)                   # whole, or not there
            except OSError:
                raise Refuse('%s was made by another request at the same moment: ask again' % v) from None
        finally:
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)
        return v, plan, 'made'
    plan = read(v / 'plan.json')
    if ask['mode'] and not all(old.get(k) == ask.get(k) for k in ('mode', 'view', 'spec', 'set', 'frames', 'shots', 'res', 'look')):
        raise Refuse('variant %s of this run was asked for otherwise (%s): take another name' % (name, v / 'ask.json'))
    names = changed(plan)
    if names:                                       # made from a film that is not this run's film any more
        raise Refuse('%s. What was made of the earlier one is in %s: move that folder away, or take another name, and ask again'
                     % (changed_text(names), v))
    with asking(v):
        old = read(v / 'ask.json')
        existing = old.get('beside', [])
        new = [b for b in ask.get('beside') or [] if b not in existing]
        for b in new:
            beside_check(run, plan, b['of'])
        if new:
            write(v / 'ask.json', dict(old, beside=existing + new))
    held = (v / 'failed.flag').exists() or (v / 'blocked.json').exists()
    if not held and sides_missing(v, read(v / 'ask.json')):
        (v / 'stop.flag').unlink(missing_ok=True)   # also for a request that was written and whose mark was not taken away
    return v, plan, 'added %d side by side' % len(new) if new else 'as it was'


def job(v, kind=None, minutes=None, gpu=True, longest=0.0):
    """The batch job that makes a variant, as an argument list for subprocess (and for a person to read). gpu: is
    there still something that needs one; longest: the minutes of the longest task that is left. Refuse for a job
    that could not do the work: a node without a GPU for frames, a time in which no node takes the first task."""
    import supply
    kind = kind or ('gpu4' if gpu else 'cpu')
    if kind not in supply.KINDS:
        raise Refuse('no kind of node %r (supply.py has: %s)' % (kind, ', '.join(sorted(supply.KINDS))))
    res, most, gpus, env = supply.KINDS[kind]
    minutes = min(int(minutes or most), int(most))
    if gpu and not gpus:
        raise Refuse('a node of kind %s has no GPU, and this variant still has files to make or frames to render' % kind)
    if not env.get('PILOT_FARM_ONLY') and minutes < START_MIN + longest:
        raise Refuse('%d minutes are too few: a node needs %g of them before it takes a task, and %s'
                     % (minutes, START_MIN, 'the longest task that is left may take %d' % longest if longest else 'then has nothing left to work in'))
    export = 'ALL,PILOT_HOME=%s' % HERE + ''.join(',%s=%s' % kv for kv in sorted(env.items()))
    return (['sbatch', '--parsable', '-A', supply.ACCOUNT] + res.split() + ['-t', str(minutes), '-J', 'c2v-variant',
            '-o', str(Path(v) / 'log' / 'node-%j.log'), '--export=' + export, str(c2vtree.find('variant_job.sh')), str(v), str(minutes)])


def delivered(v, plan, ask, whole=False):
    """What is wrong with the films a variant has made, or None: every stage that is recorded must still have the
    files its record names, with their digests, made from what is still there (the sound it was cut from, the
    pictures of the other side). whole: every film of the request must be there."""
    v = Path(v)
    stage, run = v / 'stage', Path(plan['run'])
    try:
        film = read(stage / '3-film.json')
        if whole and film is None:
            return 'no film was made'
        if film is not None:
            if read(v / 'film' / 'frames.json') != [k for k, _ in film_order(plan)]:
                return 'the order of the frames is not the plan\'s (film/frames.json)'
            want = {n: film['files'][n]['sha256'] for n, _, _ in plan['films']}
            want['film/sound.wav'] = film['sound']['sha256']
            for name, value in want.items():
                if not (v / name).is_file() or digest(v / name) != value:
                    return '%s is gone or is not the file that was made' % name
            for path, value in (film['sound'].get('from') or {}).items():
                if not (run / path).is_file() or digest(run / path) != value:
                    return 'the sound of the scene is not the sound this film was cut from (%s)' % path
        for b in ask.get('beside') or []:
            side = read(stage / (side_stage(b) + '.json'))
            if side is None:
                if whole:
                    return side_file(b) + ' was not made'
                continue
            if not (v / side_file(b)).is_file() or digest(v / side_file(b)) != side['sha256']:
                return '%s is gone or is not the file that was made' % side_file(b)
            other = beside_frames(run, plan, b['of'])
            if pictures_id([other[k] for k in side['film_frames']]) != side['other_id']:
                return 'the pictures of %s are not the ones %s was made with' % ('the film' if b['of'] == 'film' else b['of'], side_file(b))
    except Refuse as e:
        return str(e)
    except (OSError, TypeError, KeyError, ValueError) as e:
        return 'a record of what was made cannot be read: %r' % (e,)
    return None


def left(v):
    """What a variant has and what it still lacks: for --status, and what a job submitted again will do."""
    v = Path(v)
    plan, ask = read(v / 'plan.json'), read(v / 'ask.json', {})
    stages = sorted(p.stem for p in (v / 'stage').glob('*.json'))
    made = (v / 'stage' / '1-make.json').exists()
    tasks, longest = {}, 0.0
    for row in plan['shots']:
        for m in row['make']:
            # the try that counts is the last one that was handed out: a task a node lost is asked again as NAMEr1, NAMEr2
            tries = [m['task']] + ['%sr%d' % (m['task'], i) for i in (1, 2)]
            last = next((a for a in reversed(tries) if (v / 'tasks' / (a + '.json')).exists()), None)
            done = read(v / 'q' / 'done' / (last + '.json')) if last else None
            tasks[m['task']] = ('done' if made or (done and done.get('rc') == 0) else 'lost' if done and done.get('lost') else
                                'failed' if done else 'queued' if last else 'not started')
            if tasks[m['task']] != 'done':
                longest = max(longest, float(m['minutes']))
    have, lack = 0, []
    for i, row in enumerate(plan['shots']):
        for f in row['frames']:
            if (v / 'farm' / 'out' / ('%04d.json' % ((i + 1) * 1000 + f))).exists():
                have += 1
            else:
                lack.append((row['sid'], f))
    besides = [side_file(b) for b in ask.get('beside', [])]
    waits = read(v / 'blocked.json')
    stale = changed(plan)
    stopped = (v / 'stop.flag').exists()
    problem = delivered(v, plan, ask) if not stale else None
    lacking = sides_missing(v, ask) or not (v / 'stage' / '3-film.json').exists()
    if (v / 'failed.flag').exists():
        state = 'failed: ' + (v / 'failed.flag').read_text()[:300]
    elif stale:
        state = 'stale: ' + changed_text(stale)
    elif waits:
        state = 'waiting: %s' % waits.get('reason')
    elif problem:
        state = 'broken: ' + problem
    else:
        state = 'done' if stopped and not lacking else 'to be made'
    return dict(stages=stages, tasks=tasks, longest_task_min=longest, frames=plan['frames'], rendered=have, to_render=len(lack), first_missing=lack[:5],
                films=[n for n, _, _ in plan['films'] if (v / n).exists()], beside=[n for n in besides if (v / n).exists()],
                beside_to_make=[side_file(b) for b in sides_missing(v, ask)], state=state,
                resume=(waits or {}).get('resume') if state.startswith('waiting') else None)


def describe(plan, ask):
    lines = ['variant %s of %s: %s' % (plan['name'], plan['run'], 'the mesh view' if plan['mode'] == 'view' else
                                       'built again with ' + ', '.join('%s=%s' % kv for kv in sorted(plan['settings']['given'].items()))),
             '  %d of the film\'s %d frames at %d x %d%s' % (plan['frames'], plan['film_frames'], plan['resolution'][0], plan['resolution'][1],
                                                           ', finished with the film\'s look after the farm' if plan.get('look') else '')]
    for row in plan['shots']:
        lines.append('  %s frames %d-%d (film %d-%d) from %s' % (row['sid'], row['frames'][0], row['frames'][-1], row['film'][0], row['film'][-1], row['source_blend']))
        for m in row['make']:
            lines.append('     %s (%s, %d GPU, at most %d min): %s' % (m['task'], m['kind'], m['gpus'], m['minutes'], m['cmd'][:400]))
    lines.append('  films: ' + ', '.join([n for n, _, _ in plan['films']] + [side_file(b) for b in ask.get('beside', [])]))
    lines += ['  NOTE: ' + w for w in plan.get('warnings') or []]
    return '\n'.join(lines)


def operator(argv):
    run, name = Path(argv[0]).resolve(), argv[1]
    ask, opt = parse(argv[2:])
    v = folder(run, name)
    if opt['status']:
        if not (v / 'plan.json').exists():
            raise Refuse('there is no variant %s of this run' % name)
        print(json.dumps(left(v), indent=1))
        return 0
    if not ask['mode'] and not ask['beside']:
        raise Refuse('say what to make: --view mesh, --set NAME=VALUE or --beside film')
    if not ask['mode'] and not (v / 'ask.json').exists():
        raise Refuse('there is no variant %s of this run yet: --beside goes with --view or --set, or after them' % name)
    if opt['plan']:                                 # everything create() would refuse is refused here too; nothing is written
        there = read(v / 'plan.json') if (v / 'ask.json').exists() else None
        plan = there if there and not ask['mode'] else resolve(run, name, ask)
        if there and changed(there):
            raise Refuse(changed_text(changed(there)) + ': the variant of this name was made from the earlier one')
        asked = dict(read(v / 'ask.json', {}) or {}) if there else {}
        asked['beside'] = list(asked.get('beside') or []) + [b for b in ask['beside'] if b not in (asked.get('beside') or [])]
        for b in asked['beside']:
            beside_check(run, plan, b['of'])
        print(describe(plan, asked))
        return 0
    v, plan, what = create(run, name, ask)
    print(describe(plan, read(v / 'ask.json')))
    print('%s: %s' % (v, what))
    state = left(v)
    if state['state'] != 'to be made':
        print('nothing to start: ' + state['state'])
        for way in state.get('resume') or []:
            print('  to go on: ' + way)
        return 0 if state['state'] == 'done' else 1    # a variant that failed, waits or is void is not handed to anybody
    work = state['to_render'] > 0 or any(t != 'done' for t in state['tasks'].values())
    if opt['pool']:
        register(Path(opt['pool']), v)
        print('added to %s/runs.txt: the nodes of that pool make it' % opt['pool'])
        return 0
    cmd = job(v, opt['kind'], opt['minutes'], gpu=work, longest=state['longest_task_min'])
    if 'PILOT_FARM_ONLY=1' in ' '.join(cmd):
        print('NOTE: a node of this kind renders frames only: it adds GPUs to a variant another job is making, and makes none alone')
    if opt['submit']:
        p = subprocess.run(cmd, capture_output=True, text=True)
        print('submitted job %s' % p.stdout.strip() if p.returncode == 0 else 'sbatch failed: ' + (p.stderr or p.stdout).strip())
        return p.returncode
    print('to make it, submit (again after a preemption; a second time for more GPUs):\n  ' + ' '.join(shlex.quote(x) for x in cmd))
    return 0


def register(pool, v):
    """Add a variant's folder to the runs of a pool, once."""
    p = Path(pool) / 'runs.txt'
    listed = p.read_text().split('\n') if p.exists() else []
    if str(v) not in [x.strip() for x in listed]:
        with open(p, 'a') as f:
            f.write(str(v) + '\n')


def usable(run):
    """The shots of a run a variant can be made of: those this run has a file for. A shot taken over from a
    delivered scene (adopt.py) has frames here and no file."""
    src = source(run)
    return [s['sid'] for s in src['shots'] if not s['adopted'] and s['blend']], [s['sid'] for s in src['shots']]


def after_film(run, asked, log=print):
    """Config `variants` of a scene: make the folders of the variants it asks for and hand them to the pool the
    scene ran in. [[NAME, arguments...], ...] (a text is split like a command line). Each entry on its own: one that
    cannot be made is said in the log, with the reason, and the others go on. A request that names no shots is made
    of the shots this run has files for, and the ones left out are named. A setting the config asks the scene to
    have and its contract does not declare is said too (a continued scene keeps the contract it was delivered
    with). Returns the folders handed over."""
    out = []
    if not asked:
        return out
    run = Path(run).resolve()
    pool = run.parent if (run.parent / 'runs.txt').is_file() else None
    try:
        can, every = usable(run)
        want = (read(run / 'config.json', {}) or {}).get('settings')
        have = (read(run / 'hand' / 'contracts.json') or {}).get('settings') or {}
        for name in (want if isinstance(want, dict) else {}):
            if name not in have:
                log('variants: the config asks for the setting %s and the contract of this run does not declare it: '
                    'no variant can be made with it' % name)
    except Exception as e:
        log('variants: this run cannot have any (%s)' % e)
        return out
    import deliver                                  # the scene's last line says a variant that was asked for and is not made
    for entry in asked:
        row = 'variant %s' % ((entry.split() or ['?'])[0] if isinstance(entry, str) else (list(entry) or ['?'])[0])
        try:
            args = shlex.split(entry) if isinstance(entry, str) else [str(x) for x in entry]
            ask, _ = parse(args[1:])
            if ask['mode'] and not ask['shots'] and len(can) < len(every):
                if not can:
                    raise Refuse('this run has a file for none of its shots')
                ask['shots'] = can
                log('variant %s: made of %s only; this run has no file for %s (taken over from a delivered scene)'
                    % (args[0], ', '.join(can), ', '.join(x for x in every if x not in can)))
            v, plan, what = create(run, args[0], ask, by='config')
            state = left(v)['state']
            if state not in ('to be made', 'done'):
                raise Refuse('it is there and is %s' % state)
            if v not in out:
                out.append(v)
            log('variant %s: %s (%d frames)' % (args[0], what, plan['frames']))
            deliver.have(row, run / 'film')
        except Exception as e:
            log('variant %r LEFT OUT: %s' % (entry, e))
            deliver.lack(row, 'a variant that was asked for could not be made', e, where=run / 'film')
    for v in out:
        if pool:
            register(pool, v)
        else:
            log('variant %s is ready; no pool to hand it to: start it with  %s' % (v.name, ' '.join(shlex.quote(x) for x in job(v))))
    return out


def taken_back(run, dst):
    """redo.py takes a run back to an earlier stage: the variants that were made from the farm and the film that go
    away go with them, as one folder. What a variant was made from is gone, so it is not a variant of the film that
    comes; under the same name it is made again from that. Returns the move for redo.py's list."""
    run = Path(run)
    return [(run / 'variants', Path(dst) / 'variants')] if (run / 'variants').exists() else []


# ---------------------------------------------------------------- the scheduler of a variant (on a node)
def tasks_done(lib, specs, verify):
    """Run code tasks to their end and admit their results: {base name: (folder of the task, what verify returned)}.
    A task that a node lost (the node was preempted) is asked again under a new name, twice at most; one that failed
    is the variant's failure."""
    import evidence
    out, todo = {}, dict(specs)
    for turn in range(3):
        names = {}
        for base, (files, cmd, kw) in todo.items():
            name = base if turn == 0 else '%sr%d' % (base, turn)
            lib.code_task(name, files, cmd, **kw)
            names[name] = base
        recs = lib.wait(list(names))
        todo = {}
        for name, base in names.items():
            rec = recs[name]
            if rec.get('lost') and turn < 2:
                todo[base] = specs[base]
                continue
            d, said = lib.C.S / name, []

            def inspect(out_dir, base=base, said=said):
                try:
                    return verify(base, out_dir)
                except Exception as e:              # the reason goes into the variant's failure, not only into the log
                    said.append(str(e))
                    raise
            res = evidence.admit(d, inspect)
            if not res:
                raise RuntimeError('task %s gave no usable result (rc %s): %s' % (name, rec.get('rc'), said[0] if said else why_failed(d)))
            out[base] = (d, res)
        if not todo:
            break
    return out


def why_failed(d):
    """What a task that failed left behind, in a line: the comparison with the film first, else the end of its log.
    A failed task publishes nothing, so its files are in the copy it worked in."""
    tries = sorted(Path(d).glob('attempt-*/out'), key=lambda p: p.stat().st_mtime)
    out = tries[-1] if tries else Path(d) / 'work' / 'out'
    cam = read(out / 'samecam.json')
    if cam and not cam.get('same'):
        return 'the camera or a protected value is not the film\'s: ' + '; '.join(cam.get('problems', [])[:3])
    for name in ('samecam.log', 'log.txt', 'build.log', 'data_again.log'):
        p = out / name
        if p.exists() and p.stat().st_size:
            return '%s ends: %s' % (name, ' '.join(p.read_text(errors='replace')[-600:].split()))
    return 'it left no log'


TECHNICAL = ('time_ok not_black frames_ok fps_ok resolution_ok camera_ok dof_ok camera_zone_ok subject_in_frame_ok lens_ok '
             'something_moves_ok no_python_drivers_ok must_see_ok motion_ok').split()      # the verdicts every lock gives (evidence.lock)


def lock_ok(evidence, out, sid, need_module, was=None, *, original=None, frames=None, size=None, pin=None,
            stills_only=False, resized=False):
    """Is this the result of a lock the scene itself would admit (evidence.lock)? The build of every part must have
    worked: a shot whose module, a package or a pass failed is saved all the same by the build, on the set without
    it, and its camera is still the film's. `was`: the rules of the film's own lock of this shot; every rule on the
    scene's data that it passed must be passed again. Returns (check.json, build_report.json)."""
    ck, build = evidence.read(out / 'check' / 'check.json'), evidence.read(out / 'preview' / 'build_report.json')
    setup, = build['shots']
    evidence.require(build['base']['ok'] is True and setup['id'] == ck['shot'] == sid and setup.get('ok') is True, 'the shot was not set up')
    if need_module:
        evidence.require((build.get('shot') or {}).get('ok') is True, 'the shot\'s own module is missing or failed: %s'
                         % ' '.join(str((build.get('shot') or {}).get('error') or 'not applied').split())[-300:])
    for key in ('finish', 'surface', 'motion', 'look', 'cams'):
        evidence.require(build.get(key) is None or build[key].get('ok') is True, '%s.py failed in the build' % key)
    for package in build.get('packages') or []:
        evidence.require(not package.get('error'), 'package %s failed in the build' % package.get('id'))
    evidence.require(not build.get('regions_error') and not build.get('contracts_error'), 'the build could not read the scene\'s lists')
    expected = build['shot'] if need_module else setup
    evidence.require(expected['camera'] == ck['as_delivered']['camera'], 'the lock checked another camera than the build set up')
    rules = ck.get('rules') or {}
    evidence.require(not ck.get('errors'), 'the lock reports errors: %s' % ck.get('errors'))
    evidence.require(rules.get('not_black') is True, 'the lock\'s frames are black')
    evidence.require(all(type(rules.get(k)) is bool for k in TECHNICAL), 'the lock gave no verdict on ' + ', '.join(k for k in TECHNICAL if type(rules.get(k)) is not bool))
    for key in ('data_match_ok', 'data_sampling_ok', 'data_noise_ok'):      # a scene with data: what stops its own lock stops this one
        evidence.require(rules.get(key) is not False, 'the lock failed ' + key)
    for key in sorted(k for k, ok in (was or {}).items() if k.startswith('data_') and ok is True):
        # a rule that is gone or was not judged is no pass: the film's shot was held to its data, and so is this one
        evidence.require(rules.get(key) is True, 'with these settings the shot is not held to the scene\'s data as the film\'s is: '
                         'its lock did not pass %s, which the film\'s lock passed' % key)
    evidence.require(build.get('saved') == 'scene_%s.blend' % sid.lower(), 'the build saved no file of the shot')
    evidence.require(0 < float((ck.get('timing') or {}).get('est_frame_s') or 0) < float('inf'), 'the lock timed no frame')
    if original is not None:
        import simlane, lookfarm
        hand = Path(original) / 'hand'
        cfg = evidence.read(Path(original) / 'config.json')
        con = evidence.read(hand / 'contracts.json')
        actual = evidence.read(out / 'contracts.json')
        expected_shot, = [s for s in con['shots'] if s['id'] == sid]
        shot, = [s for s in actual['shots'] if s['id'] == sid]
        evidence.require(shot.get('camera_kind') == expected_shot.get('camera_kind'), 'changed camera contract')
        if con.get('data'):
            evidence.require(simlane.motion(actual) == simlane.motion(con), 'changed data contract')
            got = (ck.get('data') or {}).get('pin')
            evidence.require(all(rules.get(k) is True for k in simlane.RULES) and got == simlane.pinmap(out)
                             and (pin is None or simlane.within(pin, got)), 'lock did not check the chosen data')
        evidence.require(not stills_only or cfg.get('lock_queue') is True, 'the scene did not queue its lock')
        build, ck = evidence.lock(out, sid, frames, *size, need_module, hand=hand, movie=not stills_only, resized=resized)
        cam = ck.get('camera_kind') or {}
        evidence.require(not cam or cam.get('layer') or (lookfarm.on(cfg) and cfg.get('film_look_camera') != 'off'),
                         'no exposure layer or post-farm camera')
    return ck, build


def stage_make(lib, v, plan, kit):
    """Every shot's file for the farm: a mesh view of the film's file, or the shot built again."""
    import evidence
    kitsrc = HERE / 'kit'
    helpers = [(kitsrc / 'samecam.py', 'samecam.py')]
    rows = {r['sid']: r for r in plan['shots']}
    res = dict(files={})
    smaller = plan['mode'] == 'set' and list(plan['resolution']) != list(plan['source_resolution'])

    def compared(row):
        """How many frames the camera must have been compared over: every one that is delivered."""
        return row['frames'][-1] - row['frames'][0] + 1

    def check_view(base, out):
        row = rows[base[3:]]
        m = row['make'][0]
        name = Path(row['source_blend']).name
        rep = evidence.read(out / (name + '.json'))
        evidence.require(not rep['errors'] and rep['camera']['same'] and not rep['originals_left'], 'the view was not made')
        evidence.require(rep['source_sha256'] == row['source_sha256'], 'made from another file than the film')
        evidence.require(all(rep['spec'].get(k) == val for k, val in m['spec'].items()), 'another view than was asked')
        evidence.require(rep['resolution'] == plan['resolution'], 'another size than was asked')
        evidence.require(rep['camera']['frames'] >= compared(row), 'the camera was compared at %s frames, not at every one' % rep['camera']['frames'])
        # A frame the farm's workers would refuse costs each worker that tries it its GPU: said here, before the queue opens.
        for picture in rep.get('check') or []:
            evidence.require(picture['mean'] >= .004 and picture['std'] >= .002,
                             'check frame %d of the view is black or all one tone (mean %s, deviation %s)' % (picture['frame'], picture['mean'], picture['std']))
        evidence.saved(out / name, rep)
        return dict(blend=name, sha256=rep['blend_sha256'], frame_s=rep.get('frame_s'), camera=rep['camera'], check=rep.get('check'),
                    drawn=dict(materials=rep['materials'], accent=rep['accent'], near=rep['near'], far=rep['far'], line_px=rep['line_px'],
                               compositor=rep['compositor'], motion_blur=rep['motion_blur'], dof=rep['dof'], samples=rep['samples']))

    def check_lock(base, out):
        row = rows[base[3:]]
        m = row['make'][0]
        name = Path(row['source_blend']).name
        module = (out / ('shot_%s.py' % row['sid'].lower())).exists() and '--no-shot' not in m['cmd']
        # The film's lock was seen by its author and by judges; this one is seen by nobody before the farm. First what
        # the film's build did and this one did not, with the reason the build gave; then everything the scene's own
        # lock gate asks (lock_ok); every other rule the film's lock passed and this one fails goes into the record.
        film_out = Path(plan['run']) / 's' / str(m.get('of')) / 'work' / 'out'
        broke = build_faults(read(film_out / 'preview' / 'build_report.json', {}) or {}, read(out / 'preview' / 'build_report.json', {}) or {})
        evidence.require(not broke, 'with these settings a part of the scene is not built that the film has: ' + '; '.join(broke[:3]))
        was = (read(film_out / 'check' / 'check.json', {}) or {}).get('rules') or {}
        data = m.get('data') or {}
        # samecam can resave a resized blend after the lock. With the proof queue we also have
        # the digest from before that save, so check all the stills even on a smaller delivery.
        stills_only = m.get('stills_only') is True
        validate = dict(original=plan['run'], frames=row['shot_frames'], size=plan['source_resolution'],
                        pin=None if data.get('changed_by_setting') else data.get('pin'), stills_only=stills_only,
                        resized=smaller and len(row['make']) == 1) if stills_only or not smaller else {}
        ck, build = lock_ok(evidence, out, row['sid'], module, was, **validate)
        got = (build.get('settings') or {}).get('values') or {}
        ks = kit_settings()
        evidence.require(all(k in got and ks.same(got[k], val) for k, val in plan['settings']['given'].items()), 'built with other settings than asked')
        info = dict(blend=name, sha256=ck['blend_sha256'], frame_s=at_size((ck.get('timing') or {}).get('est_frame_s')),
                    settings=build['settings'], rules_failed=sorted(k for k, ok in (ck.get('rules') or {}).items() if ok is False),
                    rules_lost=sorted(k for k, ok in (ck.get('rules') or {}).items() if ok is False and was.get(k) is True))
        if stills_only:
            info['stills_only'] = True
        if m.get('data'):
            film, now = m['data']['film'], data_of(out / 'data')
            evidence.require(set(DATA_FILES) <= set(now), 'the shot was built without the scene\'s data')
            info['data'] = dict(film=film, built_on=now, program=m['data']['program'])
            if m['data']['changed_by_setting']:
                info['data']['same_as_film'] = now == film
            else:                                   # every file of the film's data, by name: none other, none missing, none added by the program
                again = data_of(out.parent / 'again' / 'out' / 'data')
                if data.get('pin'):
                    redo = out.parent / 'again/out'
                    for rel in ('simulate.py', 'data/META.json'):
                        evidence.require((redo / rel).is_file() and digest(redo / rel) == data['pin'].get(rel),
                                         'the neutral setting changed ' + rel)
                info['data']['program_again'] = again
                evidence.require(set(DATA_FILES) <= set(again), 'the data program wrote no data when it was run with these settings '
                                 '(out/data_again.log): nothing shows that they leave the data alone')
                evidence.require(all(now.get(n) == value for n, value in film.items()), 'the build changed the data of the film')
                evidence.require(again == film, 'the data program gives other data with these settings, and none of them says "data": true (%s)'
                                 % ', '.join(sorted(n for n in set(again) | set(film) if again.get(n) != film.get(n)))[:200])
        if len(row['make']) == 1:
            info['camera'] = same_camera(out, row)
            info['sha256'] = info['camera'].pop('sha256', None) or info['sha256']
        evidence.saved(out / name, dict(blend_sha256=info['sha256']))
        return info

    def check_finish(base, out):
        row = rows[base[4:]]
        name = Path(row['source_blend']).name
        rep = evidence.read(out / (name + '.json'))
        evidence.require(not rep.get('errors'), 'the finish reports errors')
        if (row['make'][0].get('data') or {}).get('pin'):
            import simlane
            evidence.require(simlane.finish_ok(rep, first[row['make'][0]['task']][0] / 'work/out'),
                             'the finish lost the lock data')
        cam = same_camera(out, row)
        info = dict(blend=name, sha256=cam.pop('sha256', None) or rep['blend_sha256'], frame_s=at_size(rep.get('mid_frame_s')), camera=cam)
        evidence.saved(out / name, dict(blend_sha256=info['sha256']))
        return info

    def same_camera(out, row):
        cam = evidence.read(out / 'samecam.json')
        evidence.require(cam['same'] is True and cam['frames'] > 0, 'the camera or a protected value is not the film\'s: ' + '; '.join(cam.get('problems', [])[:3]))
        evidence.require(cam.get('against_sha256') == row['source_sha256'], 'compared with another file than the film was rendered from')
        evidence.require(cam['frames'] >= compared(row), 'the camera was compared at %s frames, not at every one' % cam['frames'])
        res = dict(same=True, frames=cam['frames'], groups=cam['groups'], paths=cam['paths'], tolerance=cam['tolerance'], how=cam.get('how'),
                   exposure=cam.get('exposure'))
        if smaller:                                 # the file was saved again at the size asked for: that file goes to the farm
            evidence.require(cam.get('resized') == plan['resolution'], 'the file was not saved at the size asked for')
            res.update(resized=cam['resized'], sha256=cam['blend_sha256'])
        return res

    def at_size(seconds):
        """What a frame took at the film's size, as a guess for the size asked for (by the pixels)."""
        if not seconds or not smaller:
            return seconds
        a, b = plan['resolution'], plan['source_resolution']
        return round(max(1.0, float(seconds) * a[0] * a[1] / (b[0] * b[1])), 1)

    def spec_of(m, extra_ro=()):
        files = helpers + ([(kitsrc / 'meshview.py', 'meshview.py')] if m['kind'] == 'view' else [])
        if m.get('seed'):                           # the files the film's lock was built from
            seed = Path(m['seed'])
            # A setting that changes the data gets no data: the program writes it anew in the task's own copy. (A task
            # may not change a file it was given, and the film's data is never written over.)
            fresh = bool(m.get('data') and m['data']['changed_by_setting'])
            files += [(p, 'out/%s' % p.relative_to(seed)) for p in sorted(seed.rglob('*'))
                      if p.is_file() and not (fresh and p.relative_to(seed).parts[0] == 'data')]
        opts = dict(ngpu=m['gpus'], minutes=m['minutes'], excl=bool(m.get('excl')), ro=list(m['ro']) + list(extra_ro), kit=kit)
        if m.get('proof'):
            opts['proof'] = m['proof']
        return files, m['cmd'], opts

    first = tasks_done(lib, {r['make'][0]['task']: spec_of(r['make'][0]) for r in plan['shots']},
                       check_view if plan['mode'] == 'view' else check_lock)
    if plan['mode'] == 'set':
        # A variant that renders the film again is worse than none: when no build of any shot read any of the settings
        # that were given another value (and none of them reaches the shots through the data), nothing goes to the farm.
        sets = plan['settings']
        asked = [k for k in sets['given'] if k not in sets['same_as_film']]
        dead = [k for k in asked if all(k in ((info.get('settings') or {}).get('unread') or []) for _, info in first.values())]
        if asked and len(dead) == len(asked) and not sets['data_names']:
            raise RuntimeError('nothing in the build of any shot read %s: the contract declares %s and no module asks for %s, so this '
                               'variant would be the film again' % (', '.join(dead), 'them' if len(dead) > 1 else 'it', 'them' if len(dead) > 1 else 'it'))
    for r in plan['shots']:
        d, info = first[r['make'][0]['task']]
        res['files'][r['sid']] = dict(info, blend=str(d / 'work' / 'out' / info['blend']), task=d.name, steps=[dict(info, task=d.name)])
    second = {r['make'][1]['task']: spec_of(r['make'][1], ['%s:src' % (first[r['make'][0]['task']][0] / 'work' / 'out')])
              for r in plan['shots'] if len(r['make']) > 1}
    if second:
        for base, (d, info) in tasks_done(lib, second, check_finish).items():
            e = res['files'][base[4:]]
            e.update(dict(info, blend=str(d / 'work' / 'out' / info['blend']), task=d.name), steps=e['steps'] + [dict(info, task=d.name)])
    lib.log('files made:', {sid: (e['task'], e['frame_s']) for sid, e in res['files'].items()})
    return res


def made_still(evidence, made):
    """The files a finished make stage names are still the files it made (a start of the scheduler after it)."""
    for sid, info in made['files'].items():
        evidence.saved(Path(info['blend']), dict(blend_sha256=info['sha256']))


def farm_groups(plan, made):
    groups = []
    for r in plan['shots']:
        e = made['files'][r['sid']]
        whole = r['frames'] == list(range(1, r['shot_frames'] + 1))
        expect = float(e.get('frame_s') or r['source_expect_s'] or 30.0)
        groups.append(dict(sid=r['sid'], blend=e['blend'], sha256=e['sha256'], expect_s=round(max(expect, 1.0), 1), frames=len(r['frames']),
                           length=r['shot_frames'], pick=None if whole else r['frames'], version=plan['name']))
    return groups


def farm_queue(v, plan, made, log=print):
    """The farm's plan and its queue of chunks, made once. The chunks are written into a folder no worker looks
    into (farm/pending) and become the queue in one step, when all of them are there: the mark farm/ready, then the
    folder takes the place of the empty farm/todo. A scheduler that stops anywhere on the way is followed by one
    that either starts the folder afresh (no mark: no worker has seen a chunk) or finishes the one step (mark there,
    folder not yet moved); once the queue is the queue it is never written again, so no frame is ever in two
    chunks. Returns the groups of the plan."""
    from fq import chunk_name
    farm = Path(v) / 'farm'
    groups = farm_groups(plan, made)
    pending = farm / 'pending'
    if (farm / 'ready').exists():
        if (read(farm / 'plan.json') or {}).get('groups') != groups:
            raise RuntimeError('the farm of this variant was made for other files')
        if pending.exists():                        # stopped between the mark and the move
            os.replace(pending, farm / 'todo')
        log('farm: picking up the queue that is already there')
        return groups
    pending.mkdir(exist_ok=True)
    for old in pending.iterdir():                   # a queue that was being written when the scheduler stopped
        old.unlink()
    record = dict(groups=groups, created=time.time())
    if plan.get('look'):
        record['look_after'] = True
    write(farm / 'plan.json', record)
    ci = 0
    for gi, (g, r) in enumerate(zip(groups, plan['shots'])):
        # a chunk is about four minutes of one GPU: two frames of a heavy shot, a second of film of a mesh view
        per = int(max(2, min(24, round(240 / g['expect_s']))))
        ids = [(gi + 1) * 1000 + f for f in r['frames']]
        for k in range(0, len(ids), per):
            part = ids[k:k + per]
            (pending / chunk_name(gi, ci, g['expect_s'] * len(part))).write_text(json.dumps(dict(frames=part, group=[gi, g['sid']])))
            ci += 1
    (farm / 'open').write_text(str(time.time()))
    (farm / 'ready').write_text(str(time.time()))
    os.replace(pending, farm / 'todo')
    return groups


class Hold(RuntimeError):
    """The variant cannot go on now and has not failed: it waits (gate.py), and `resume` says how to go on."""

    def __init__(self, reason, resume=()):
        super().__init__(reason)
        self.resume = list(resume)


def refused_frames(farm):
    """{frame: {GPU: reason}} of the frames workers refused (farm/bad: one file per GPU of a node's job, written by
    the worker that then gives its GPU up)."""
    out = {}
    for p in sorted((Path(farm) / 'bad').glob('*.json')):
        r = read(p) or {}
        if r.get('frame') is not None:
            out.setdefault(int(r['frame']), {})[p.stem] = str(r.get('reason'))
    return out


def farm_cost(farm, plan):
    """What the frames took. The count and the seconds of rendering are those of the receipts, which are what the
    farm's evidence is made of: every frame of the variant has one. The time with loading and the time of all GPUs
    come from the workers' own records, which a worker writes after the receipt and which also list the work that
    was not used (a frame another GPU was faster with, a frame that was refused); a worker that was stopped between
    the two leaves a receipt without a line, and that is counted and said."""
    farm = Path(farm)
    per, lines, used = {}, {}, 0.0
    for p in (farm / 'records').glob('*.jsonl'):
        for line in open(p):
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if x.get('kind', 'frame') != 'frame' or 'render_s' not in x:
                continue
            used += float(x.get('total_s') or (x['render_s'] + (x.get('load_s') or 0)))
            if x.get('published'):
                lines.setdefault(x['shot'], {})[int(x['frame'])] = float(x.get('total_s', x['render_s']))
    unrecorded = 0
    for i, r in enumerate(plan['shots']):
        secs = []
        for f in r['frames']:
            fid = (i + 1) * 1000 + f
            rec = read(farm / 'out' / ('%04d.json' % fid)) or {}
            secs.append(float(rec.get('render_s') or 0))
            if fid not in lines.get(r['sid'], {}):
                unrecorded += 1
                used += secs[-1]                    # at least what its receipt says
        timed = lines.get(r['sid'], {})
        per[r['sid']] = dict(frames=len(secs), render_s=round(sum(secs) / len(secs), 2),
                             with_loading_s=round(sum(timed.values()) / len(timed), 2) if timed else None, frames_with_loading_time=len(timed))
    return dict(seconds_per_frame=per, gpu_hours=round(used / 3600, 3), frames_without_record=unrecorded,
                gpu_hours_is='every frame a worker began and recorded, also the ones that were not used, with loading'
                             + ('; %d frames have a receipt and no line of their worker (it was stopped in between): their rendering is counted, '
                                'their loading is not known' % unrecorded if unrecorded else ''))


def stage_farm(lib, v, plan, made, conf):
    """The frames, by whatever GPUs come."""
    import evidence
    import lookfarm
    farm = v / 'farm'
    from fq import Queue
    # Check this variant's frame selection before any worker can see its queue.
    lookfarm.guard(v, farm, Path(plan['run']) / 'hand' / 'contracts.json', plan['resolution'], conf, Hold,
                   log=lib.log, groups=farm_groups(plan, made))
    groups = farm_queue(v, plan, made, lib.log)
    total, last, last_n, stall = plan['frames'], 0.0, -1, time.time()
    alone = farm / 'no_worker_since'                # kept in the folder: every start of the scheduler would begin the four hours again
    while True:                                     # as the scene's farm waits (sched.stage_farm), without its prices
        lib.guard()
        n = sum(1 for x in os.listdir(farm / 'out') if x.endswith('.json') and not x.startswith('.'))
        now = time.time()
        alive = sum(1 for p in (farm / 'workers').glob('*.hb') if lib.fresh(p, now))
        if n != last_n or not alive:                # without a worker the farm is not stuck, it waits its turn
            stall, last_n = now, n
        if alive or n >= total:
            alone.unlink(missing_ok=True)
        elif not alone.exists():
            alone.write_text(str(now))
        bad = refused_frames(farm)
        if now - last > 60 or n >= total:
            last = now
            lib.log('farm: %d/%d frames, %d workers, %d GPUs gave up on a frame' % (n, total, alive, sum(len(x) for x in bad.values())))
            if not alive and n < total:             # the chunks of workers that died with their node: nobody else gives them back
                try:
                    back = Queue(farm, 'sched').requeue_dead()
                    if back:
                        lib.log('farm: chunks of dead workers back in the queue:', back)
                except OSError as e:
                    lib.log('farm: could not look for chunks of dead workers:', repr(e))
        if n >= total:
            break
        # A frame that one GPU refuses may be that GPU's fault; one that BAD_MOST GPUs refuse is the frame's, and every
        # further worker would lose its GPU to it for the rest of its node's job: the farm closes and the variant stops.
        for fid, by in sorted(bad.items()):
            if len(by) >= BAD_MOST and not (farm / 'out' / ('%04d.json' % fid)).exists():
                (farm / 'closed').write_text(str(now))
                sid = plan['shots'][fid // 1000 - 1]['sid']
                raise RuntimeError('frame %d of %s was refused by %d GPUs (%s): the picture is not one a farm accepts, and no further GPU '
                                   'is given to it. Render that frame of %s to see it' % (fid % 1000, sid, len(by), '; '.join(sorted(set(by.values()))),
                                                                                         made['files'][sid]['blend']))
        if now - stall > 1800:
            raise RuntimeError('the farm made no progress for 30 minutes with workers on it (%d/%d frames); refused: %s' % (n, total, bad))
        try:
            since = float(alone.read_text()) if alone.exists() else now
        except (OSError, ValueError):
            since = now
        if now - since > 4 * 3600:
            raise RuntimeError('no GPU took frames of this farm for four hours (%d/%d frames)' % (n, total))
        time.sleep(5)
    proof = evidence.farm(farm / 'out', groups, plan['resolution'])
    (farm / 'closed').write_text(str(time.time()))
    return dict(frames=total, groups=groups, evidence=proof, **farm_cost(farm, plan))


def farm_still(lib, evidence, v, plan, made, farm):
    """A farm stage that is recorded is still what it recorded (a start of the scheduler after it): the same files,
    and every picture the one its receipt names. A picture that was exchanged since is not rendered again and not
    encoded: the variant waits. After the look pass (film_look) farm/out holds the finished pictures with receipts
    of their own, which are checked as such; the farm's own fingerprint is compared while they are the farm's."""
    import lookfarm
    groups = farm_groups(plan, made)
    if groups != farm.get('groups'):
        raise lib.QuestionChanged('the files of this variant are not the ones its frames were rendered from')
    # As in the scene, a checked exchange can be between the PNG and its receipt.
    lookfarm.resume_swap(v / 'farm', read(v / 'config.json') or {}, groups)
    lookfarm.recover_swap(v / 'farm')
    try:
        now = evidence.farm(v / 'farm' / 'out', groups, plan['resolution'])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise lib.QuestionChanged('a frame of this variant is not the frame the farm rendered: %s' % e) from e
    look = (read(v / 'farm' / 'look.json') or {}).get('state')
    if look not in ('applied', 'swapping') and now != farm.get('evidence'):
        raise lib.QuestionChanged('the frames of this variant were changed after its farm closed')


def film_order(plan):
    """[(film frame, picture name in farm/out)] of a variant, in film order."""
    return [(k, '%04d.png' % ((i + 1) * 1000 + f)) for i, r in enumerate(plan['shots']) for f, k in zip(r['frames'], r['film'])]


def sound_kit(kit):
    """kit/soundcheck.py (the sound package: the mix of a scene's stored tracks for other values of its settings), from
    the kit the scene ran on, else from this install's. None where neither has it."""
    for d in (Path(kit), HERE / 'kit'):
        p = d / 'soundcheck.py'
        if p.is_file():
            spec = importlib.util.spec_from_file_location('c2v_soundcheck', p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    return None


def own_sound(run, v, plan, kit):
    """The sound of a variant that was built with other settings. A scene whose sound was made from tracks
    (RUN/sound/SOUND.json, config `sound`) may have tracks that belong to a value of a setting (`when`): a chime
    belongs to the striking mode of a clock. Then the mix for this variant's values is made from the stored tracks
    (soundcheck.remix: the film's own sum and limiter over the tracks that belong) into V/sound, and that is the
    track under the variant. Returns (the track to cut from or None for the film's, what was done or None when
    there is nothing to say). A mix that cannot be made leaves the film's sound under the variant, and the record
    and its notes say so with the reason: the frames are made, and the sound can be laid again."""
    sets = plan.get('settings') or {}
    other = {k: val for k, val in (sets.get('given') or {}).items() if k not in (sets.get('same_as_film') or [])}
    meta = read(run / 'sound' / 'SOUND.json')
    if not other or not isinstance(meta, dict) or not isinstance(meta.get('tracks'), list):
        return None, None
    if not (isinstance(meta.get('settings'), dict) or any(isinstance(t, dict) and t.get('when') for t in meta['tracks'])):
        return None, dict(made=False, why='no track of the scene\'s sound belongs to a setting: the sound is the film\'s')
    sk = sound_kit(kit)
    if sk is None or not hasattr(sk, 'remix'):
        return None, dict(made=False, why='this install has no kit/soundcheck.py that mixes a sound again: the sound is the film\'s')
    dst = v / 'sound'
    if dst.exists():
        shutil.rmtree(dst)
    try:
        said = sk.remix(run / 'sound', dst, other)
    except (ValueError, OSError, KeyError) as e:
        shutil.rmtree(dst, ignore_errors=True)
        return None, dict(made=False, failed=True, why='the sound of the scene could not be mixed for %s (%s): THE SOUND IS THE FILM\'S, '
                                                       'with the tracks that belong to the film\'s values' % (json.dumps(other, sort_keys=True), str(e)[:300]))
    used = {'sound/SOUND.json': digest(run / 'sound' / 'SOUND.json')}
    for t in meta['tracks']:
        f = run / 'sound' / str(t.get('file'))
        if f.is_file():
            used['sound/' + str(t['file'])] = digest(f)
    rec = dict(made=True, settings=said.get('settings') if isinstance(said, dict) else other, source=used, sha256=digest(dst / 'ambience.wav'),
               tracks=[str(t.get('file')) for t in meta['tracks'] if not hasattr(sk, 'belongs') or sk.belongs(t, said.get('settings') or other)])
    if sets.get('data'):                            # the tracks follow the film's data: nothing here makes them again
        rec['data'] = 'the tracks were made for the data of the film; this variant has other data (%s)' % ', '.join(sets.get('data_names') or [])
    try:
        chk = sk.check(dst, frames=plan['film_frames'])
        rec['check'] = dict(ok=bool(chk.get('ok')), failures=[str(x)[:200] for x in (chk.get('failures') or [])[:5]])
    except Exception as e:                          # the check is the sound package's word on the mix; without it the mix stands
        rec['check'] = dict(ok=None, error=repr(e)[:200])
    return dst / 'ambience.wav', rec


def cut_sound(run, v, frames, film_frames, FF, silent=False, track=None):
    """The sound under the frames of the variant: `track` (the variant's own mix) or else the run's track, cut to
    the film to the sample, and of it the 2000 pairs of every film frame that is shown. Silence where the run has
    none, and for a strip of chosen frames (no moment of the track belongs to them). Returns what was done; `from`
    names the files of the scene it was cut from, with their digests."""
    import numpy as np
    import master
    out = v / 'film' / 'sound.wav'
    src = None if silent else track or next((p for p in (run / 'film' / 'sound.wav', run / 'sound' / 'ambience.wav') if p.is_file()), None)
    if src is None:
        master.save_wav(out, np.zeros((len(frames) * master.PER_FRAME, 2), np.float32))
        return dict(ok=False, error='a strip of chosen frames has no sound' if silent else 'the run has no sound', peak=None)
    try:
        whole = master.read_wav(src)
    except Exception:
        whole = master.decode_music(src, FF)
    whole = master.exact(whole, film_frames)
    P = master.PER_FRAME
    runs, a = [], 0                                 # stretches of frames that follow each other in the film: one piece of sound each
    for i in range(1, len(frames) + 1):
        if i == len(frames) or frames[i] != frames[i - 1] + 1:
            runs.append((frames[a], frames[i - 1]))
            a = i
    part = np.concatenate([whole[(lo - 1) * P:hi * P] for lo, hi in runs])
    master.save_wav(out, part)
    rec = dict(ok=True, source=str(src), pieces=len(runs), peak=float(np.abs(part).max()) if len(part) else 0.0)
    if track is None:
        rec['from'] = {str(Path(src).relative_to(run)): digest(src)}
    return rec


def stage_film(lib, v, plan, src_conf, kit):
    """The variant as a film: its frames in film order, the sound under them, encoded and read back."""
    import evidence
    import master
    run, film = Path(plan['run']), v / 'film'
    seq = film / 'seq'
    seq.mkdir(parents=True, exist_ok=True)
    order = film_order(plan)
    for i, (k, name) in enumerate(order, 1):
        link, pic = seq / ('%06d.png' % i), v / 'farm' / 'out' / name
        if link.is_symlink() or link.exists():
            link.unlink()
        if not pic.is_file() or not pic.stat().st_size:
            raise RuntimeError('frame %s is missing after the farm closed' % name)
        os.symlink(pic, link)
    n = len(order)
    write(film / 'frames.json', [k for k, _ in order])
    strip = bool(plan.get('strip'))
    follow = not strip and src_conf.get('sound') == 'follow'
    if follow:
        note = (read(run / 'stage/7-film.json') or {}).get('sound_follow') or {}
        if note.get('state') == 'silence' and src_conf.get('sound_silent_ok'):
            follow = False
        elif note.get('state') != 'published' or not note.get('in_film'):
            raise lib.QuestionChanged('the film has no checked follow mix')
    if follow:
        files = note.get('files') or {}
        import numpy as np
        for rel in sorted(set(files) | {'ambience.wav', 'SOUND.json'}):
            p = run / 'sound' / rel
            if not p.is_file() or p.is_symlink() or digest(p) != files.get(rel):
                raise lib.QuestionChanged('the published sound changed: ' + rel)
        source = run / 'film/sound.wav'
        if not source.is_file() or source.is_symlink() or not np.array_equal(master.read_wav(source), master.read_wav(run / 'sound/ambience.wav')):
            raise lib.QuestionChanged('film/sound.wav is not the published mix')
    track, mixed = (None, None) if strip else own_sound(run, v, plan, kit)
    if follow and mixed and (mixed.get('failed') or (mixed.get('made') and not mixed['check'].get('ok'))):
        raise lib.QuestionChanged('the requested remix could not be made and checked')

    sound = cut_sound(run, v, [k for k, _ in order], plan['film_frames'], lib.FF, silent=strip, track=track)
    sound['sha256'] = digest(film / 'sound.wav')
    if follow and (not sound['ok'] or not sound['peak']):
        raise lib.QuestionChanged('the variant lost the published sound')
    if mixed:
        sound['mixed'] = mixed
        if mixed.get('made'):
            sound['from'] = mixed['source']
        lib.log('sound:', mixed)
    fade = master.fades(n / 24) if plan['whole'] and not plan.get('strip') and src_conf.get('fades', True) else None      # a part of the film is not faded at its ends
    w, h = plan['resolution']
    res = dict(frames=n, seconds=n / 24, sound=sound, files={})
    for name, wide, crf in plan['films']:
        t = time.time()
        def one():
            rec = master.encode(lib.FF, seq / '%06d.png', film / 'sound.wav', v / name, n, crf, fade=fade, width=wide, audio_rate='192k')
            if rec['rc'] == 0:
                chk = master.check(lib.FF, v / name, n, sound=True, size=[w, h] if wide is None else list(evidence.thumbnail(w, h, wide)),
                                   source_peak=sound['peak'] if sound['ok'] else None)
                rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
                if not chk['ok']:
                    rec.update(rc=1, error='the file is not the master that was meant: ' + '; '.join(chk['problems']))
                else:
                    rec['sha256'] = digest(v / name)
            return rec
        import deliver
        rec = deliver.master(v / name, one, film / 'sound.wav', n, '192k', src_conf, log=lib.log, where=film)
        rec['made_in_s'] = round(time.time() - t, 1)
        res['files'][name] = rec
        lib.log('encode', name, rec)
    bad = [n for n, r in res['files'].items() if r['rc'] != 0]
    if bad:
        raise RuntimeError('encoding failed for %s: %s' % (bad, (res['files'][bad[0]].get('error') or '')[-300:]))
    return res


def beside_filter(layout, w, h, period_frames):
    """The ffmpeg filter graph that lays picture 0 (the film) and picture 1 (the variant) into one, in RGB; the
    conversion for the encode follows it. Returns (graph up to the label [v], width, height of the result)."""
    import master
    a = '[0:v]scale=%d:%d:flags=lanczos,format=rgb24[a]' % (w, h)
    b = '[1:v]scale=%d:%d:flags=lanczos,format=rgb24[b]' % (w, h)
    end = master.picture_filter()
    if layout == 'pair':
        return '%s;%s;[a][b]hstack=inputs=2,%s[v]' % (a, b, end), 2 * w, h
    if layout == 'halves':
        half = w // 2
        return ('%s;%s;[a]crop=%d:%d:0:0[l];[b]crop=%d:%d:%d:0[r];[l][r]hstack=inputs=2,drawbox=x=%d:y=0:w=2:h=%d:color=white@0.8:t=fill,%s[v]'
                % (a, b, half, h, w - half, h, half, half - 1, h, end)), w, h
    # wipe: the variant shows right of a border that travels from the left edge to the right and back
    x = '%d*(0.5-0.44*cos(2*PI*n/%d))' % (w, period_frames)
    b = '[1:v]scale=%d:%d:flags=lanczos,format=rgba[b]' % (w, h)
    return ('%s;%s;color=c=black:s=%dx%d:r=24[k];color=c=white:s=%dx%d:r=24[wh];'
            '[k][wh]overlay=x=\'%s\':y=0:eval=frame:format=rgb,format=gray[m];[b][m]alphamerge[bm];'
            '[a][bm]overlay=format=rgb[ab];color=c=white:s=2x%d:r=24[bar];[ab][bar]overlay=x=\'%s-1\':y=0:eval=frame:format=rgb,%s[v]'
            % (a, b, w, h, w, h, x, h, x, end)), w, h


def stage_beside(lib, v, plan, b):
    """One film of the run's film (or another variant) and this variant."""
    import master
    import numpy as np
    run = Path(plan['run'])
    if b['of'] != 'film':                           # another variant, which may still be on its way: its film is waited for
        there, said = run / 'variants' / b['of'], 0.0
        while not (there / 'stage' / '3-film.json').exists():
            lib.guard()
            if (there / 'failed.flag').exists() or (there / 'blocked.json').exists() or not (there / 'plan.json').exists():
                raise Hold('variant %s, which %s is to stand beside, has failed, waits or is gone' % (b['of'], plan['name']),
                           resume=['when variant %s has its film: python3 %s %s --resume' % (b['of'], HERE / 'gate.py', v)])
            if time.time() - said > 600:
                said = time.time()
                lib.log('side by side: waiting for the film of variant', b['of'])
            time.sleep(15)
    try:
        other = beside_frames(run, plan, b['of'])
    except Refuse as e:                             # the film's cut pictures went away since the request (the scene is being made again)
        raise Hold(str(e))
    mine = dict(film_order(plan))
    frames = [k for k in mine if other.get(k)]
    tag = side_tag(b)
    work = v / 'beside' / tag
    for side in 'ab':
        (work / side).mkdir(parents=True, exist_ok=True)
        for old in (work / side).iterdir():
            old.unlink()
    for i, k in enumerate(frames, 1):
        os.symlink(other[k], work / 'a' / ('%06d.png' % i))
        os.symlink(v / 'farm' / 'out' / mine[k], work / 'b' / ('%06d.png' % i))
    P, all_mine = master.PER_FRAME, list(mine)
    whole = master.read_wav(v / 'film' / 'sound.wav')                 # this variant's own track: the film's sound under its frames
    master.save_wav(work / 'sound.wav', np.concatenate([whole[all_mine.index(k) * P:(all_mine.index(k) + 1) * P] for k in frames]))
    w = min(int(b.get('width') or 1920), plan['resolution'][0]) // 2 * 2
    h = int(round(w * plan['resolution'][1] / plan['resolution'][0] / 2)) * 2
    graph, cw, ch = beside_filter(b['layout'], w, h, int(WIPE_S * 24))
    dest, n = v / ('beside_%s.mp4' % tag), len(frames)
    cmd = [lib.FF, '-y', '-nostdin', '-loglevel', 'error', '-framerate', '24', '-i', str(work / 'a' / '%06d.png'), '-framerate', '24',
           '-i', str(work / 'b' / '%06d.png'), '-i', str(work / 'sound.wav'), '-filter_complex', graph, '-map', '[v]', '-map', '2:a',
           '-frames:v', str(n), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p'] + master.TAGS + [
           '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(dest)]
    t = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800 + 4 * n)
    rec = dict(file=dest.name, of=b['of'], layout=b['layout'], frames=n, size=[cw, ch], rc=p.returncode, seconds=round(time.time() - t, 1),
               left='the film' if b['of'] == 'film' else b['of'], right=plan['name'],
               film_frames=frames, other_id=pictures_id([other[k] for k in frames]))      # the pictures of the other side as they were
    if p.returncode:
        raise RuntimeError('side by side failed: ' + p.stderr[-400:])
    chk = master.check(lib.FF, dest, n, sound=True, size=[cw, ch])
    rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
    if not chk['ok']:
        raise RuntimeError('the side by side is not the file that was meant: ' + '; '.join(chk['problems']))
    rec['sha256'] = digest(dest)
    lib.log('side by side', rec)
    return rec


def record(v, plan, ask, **stages):
    """variant.json: what was made from what."""
    made, farm, film, look = stages.get('made') or {}, stages.get('farm') or {}, stages.get('film') or {}, stages.get('look')
    rec = dict(name=plan['name'], run=plan['run'], asked={k: ask.get(k) for k in ('mode', 'view', 'spec', 'set', 'frames', 'shots', 'res', 'look', 'beside', 'by', 'asked')},
               made='mesh view' if plan['mode'] == 'view' else dict(settings=plan['settings']['given']), resolution=plan['resolution'],
               frames=plan['frames'], of_film_frames=plan['film_frames'], whole_film=plan['whole'],
               release=dict(scene=plan['source_release'], variant=(v / 'release.sha256').read_text().strip(), same_install=plan.get('same_install')),
               warnings=plan.get('warnings') or [],
               shots=[dict(sid=r['sid'], frames=[r['frames'][0], r['frames'][-1]], film=[r['film'][0], r['film'][-1]],
                           source=dict(blend=r['source_blend'], sha256=r['source_sha256'], version=r['version']),
                           **{k: val for k, val in (made.get('files') or {}).get(r['sid'], {}).items()}) for r in plan['shots']],
               farm={k: farm.get(k) for k in ('frames', 'seconds_per_frame', 'gpu_hours', 'gpu_hours_is', 'frames_without_record', 'evidence')} if farm else None,
               look={k: look.get(k) for k in ('state', 'look', 'look_id', 'neutral', 'frames', 'pass_s', 'cpu_s_per_frame', 'error') if k in look} if look else None,
               film=film or None, beside=stages.get('beside') or [], written=time.time())
    notes = []
    for s in rec['shots']:
        unread = ((s.get('settings') or (s.get('steps') or [{}])[0].get('settings') or {}).get('unread')) or []
        for k in unread:                            # asked for, and no code of the build asked for it
            if plan['settings'] and k in plan['settings']['given']:
                notes.append('%s: nothing in the build read %s: %s' % (s['sid'], k, 'it reaches the shot only through the scene\'s data'
                                                                       if k in plan['settings'].get('data_names', []) else 'the shot is the film\'s'))
        lost = s.get('rules_lost') or (s.get('steps') or [{}])[0].get('rules_lost') or []
        if lost:                                    # nobody judges a variant: what the film's lock passed and this one did not is said here
            notes.append('%s: rules of the lock that the film passed and this shot does not: %s' % (s['sid'], ', '.join(lost)))
    if plan['settings'] and plan['settings']['same_as_film']:
        notes.append('asked with the value the film has: ' + ', '.join(plan['settings']['same_as_film']))
    mixed = (film.get('sound') or {}).get('mixed') if film else None
    if mixed and not mixed.get('made'):
        notes.append('sound: ' + mixed['why'])
    elif mixed and (mixed.get('check') or {}).get('ok') is False:
        notes.append('sound: mixed again for %s; the sound check says of it: %s' % (mixed.get('settings'), '; '.join(mixed['check'].get('failures') or [])))
    if mixed and mixed.get('data'):
        notes.append('sound: ' + mixed['data'])
    if plan.get('look') and look and look.get('state') != 'applied':
        notes.append('the look the film got after its farm could not be given to these frames (%s): they are the farm\'s own pictures'
                     % str(look.get('error') or look.get('state'))[:200])
    rec['notes'] = notes
    write(v / 'variant.json', rec)
    return rec


def sources_still(lib, plan):
    """What this variant is made from is what it was planned on, down to the files: the farm's file of every shot
    has the digest of the plan, and the tasks of the scene whose work is repeated (the lock, the finish) still have
    the question they were asked: their command and every file they were given. A variant's own task proves only
    what it was handed on the day it was made."""
    run = Path(plan['run'])
    for row in plan['shots']:
        if not Path(row['source_blend']).is_file() or digest(row['source_blend']) != row['source_sha256']:
            raise lib.QuestionChanged('the file the farm rendered %s from is not the one of the plan: %s' % (row['sid'], row['source_blend']))
        for step in row['make']:
            name = step.get('of')
            if not name:
                continue
            task = read(run / 'tasks' / (name + '.json'))
            try:
                same = bool(task) and lib.task_question(run / 's' / name, 'cmd', task) == task.get('question')
            except (lib.QuestionChanged, OSError, ValueError, KeyError, TypeError) as e:
                raise lib.QuestionChanged('the scene\'s task %s, which this variant repeats, is not as it was handed out: %s' % (name, e)) from e
            if not same:
                raise lib.QuestionChanged('the scene\'s task %s, which this variant repeats, is not as it was handed out' % name)


def ways_on(v, e):
    """How a variant that waits goes on, the likeliest way first (the `resume` of its marker)."""
    here = '%s %s' % (HERE / 'gate.py', v)
    ways = list(getattr(e, 'resume', []) or [])
    ways.append('if the scene was changed or made again on purpose, this variant is of the film before: move %s away (nothing in it is '
                'needed by the scene) and ask for the variant again' % v)
    ways.append('if a file was moved or exchanged by mistake, put it back; then python3 %s --resume, and give the variant a node again '
                '(the job line of python3 %s %s %s, or the pool it is listed in)' % (here, c2vtree.find('variant.py'), Path(v).parents[1], Path(v).name))
    return ways


def host(v, term):
    """The scheduler of one variant. Started again (a preemption, a second job), it does not take a recorded stage
    on trust: what the stage made must still be there and be what was made, from a scene that is still the scene.
    Where that does not hold the variant waits (gate.py: RUN/variants/NAME/blocked.json), it has not failed."""
    import lib
    import evidence
    import gate
    import lookfarm
    v = Path(v).resolve()
    plan, conf = read(v / 'plan.json'), read(v / 'config.json', {})
    lib.init(v, term)
    kit, run = Path(conf.get('kit') or lib.KIT), Path(plan['run'])
    lib.log('variant', plan['name'], 'of', run.name, ':', plan['mode'], plan['frames'], 'frames')
    now = dict(stage='0-source')

    def staged(name, fn):
        now['stage'] = name
        return lib.stage(name, fn)

    def task(name, files, cmd, **kw):               # the look pass hands out its own task: on the kit of this variant
        kw.setdefault('kit', kit)
        return lib.code_task(name, files, cmd, **kw)
    try:
        names = changed(plan)
        if names:
            raise lib.QuestionChanged(changed_text(names))
        sources_still(lib, plan)
        problem = delivered(v, plan, read(v / 'ask.json'))
        if problem:
            raise lib.QuestionChanged(problem)
        cached = [(v / 'stage' / n).is_file() for n in ('1-make.json', '2-farm.json')]
        made = staged('1-make', lambda: stage_make(lib, v, plan, kit))
        if cached[0]:
            try:
                made_still(evidence, made)
            except (OSError, ValueError, KeyError, TypeError) as e:
                raise lib.QuestionChanged('a file this variant made for the farm is not the file it made: %s' % e) from e
        record(v, plan, read(v / 'ask.json'), made=made)
        farm = staged('2-farm', lambda: stage_farm(lib, v, plan, made, conf))
        if cached[1]:
            farm_still(lib, evidence, v, plan, made, farm)
        now['stage'] = '2-look'                     # config film_look, the film's: lens and film on these frames as on the film's
        look = lookfarm.apply(v, v / 'farm', conf, plan['resolution'], task=task, wait=lib.wait, log=lib.log, refuse=Hold)
        if plan.get('look') and (look or {}).get('state') not in ('applied', 'restored'):
            # the film has the look: frames without it are no view of that film, and the pass can be tried again
            raise Hold('the look the film got after its farm could not be given to these frames: %s'
                       % str((look or {}).get('error') or (look or {}).get('state') or 'no record')[:300],
                       resume=['to try the pass again: %s Then python3 %s %s --resume, and give the variant a node again'
                               % (lookfarm.BY_HAND % v, HERE / 'gate.py', v),
                               'for the farm\'s own pictures, ask for the variant under another name with --look none'])
        film = staged('3-film', lambda: stage_film(lib, v, plan, read(run / 'config.json', {}) or {}, kit))
        record(v, plan, read(v / 'ask.json'), made=made, farm=farm, look=look, film=film)
        while True:
            asked = read(v / 'ask.json')
            besides = [staged(side_stage(b), lambda b=b: stage_beside(lib, v, plan, b)) for b in asked['beside']]
            record(v, plan, asked, made=made, farm=farm, look=look, film=film, beside=besides)
            lib.log('variant finished in %.1f min' % ((time.time() - lib.C.T0) / 60))
            rc = lib.finish(0)                      # the end mark is set ...
            if not sides_missing(v, read(v / 'ask.json')):
                return rc
            (v / 'stop.flag').unlink(missing_ok=True)       # ... and a side by side was asked for meanwhile (create()): not the end yet
    except (lib.QuestionChanged, Hold) as e:        # not what it was planned on, or no room: stop and wait, nothing is lost
        import traceback
        traceback.print_exc()
        lib.guard()
        (v / 'stop.flag').unlink(missing_ok=True)
        lib.log('WAITING at stage', now['stage'], ':', e)
        return gate.block(v, now['stage'], e, ways_on(v, e), kind=type(e).__name__)
    except Exception as e:
        import traceback
        traceback.print_exc()
        lib.log('FAILED:', repr(e))
        (v / 'stop.flag').unlink(missing_ok=True)
        (v / 'failed.flag').write_text(repr(e))
        return lib.finish(1)


def main(argv):
    if '--term' in argv:
        return host(argv[0], int(argv[argv.index('--term') + 1]))
    if len(argv) < 2 or argv[0].startswith('-'):
        print(__doc__)
        return 2
    try:
        return operator(argv)
    except Refuse as e:
        print('variant.py: ' + str(e), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
