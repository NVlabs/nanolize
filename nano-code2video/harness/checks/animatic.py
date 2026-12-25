# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Plan review: test the plan cheaply before the expensive work.

Once the shot list exists (a scene: the lead's contract; a film: the showrunner's plan and the contracts of its
scenes), one CPU step draws the whole piece as an animatic of neutral blocks from the contract alone
(kit/animatic), measures it, and asks a reader who never saw the brief what a viewer would understand
(judge/COLDREAD.md). The outcome is PLANREVIEW.md: advice for the later roles and the editor, kept in RUN/plan.
It blocks nothing, waits for nothing and never fails a stage: every entry point catches its own errors.

Config: plan_review 'report' (default) or 'off'; plan_readers (default: ['claude'] with fable, else ['codex']);
plan_read_min (10); plan_reel (True); plan_thresholds (overrides of kit/animatic/measure.THRESHOLDS).

Entry points (the hooks in sched.py and film.py are one line each):
    begin(run, hand, cfg)                 scene: after the lead's hand-over
    collect(run, folders, stage, cfg)     scene: at the start of each later stage
    film_poll(run, show, runs, cfg)       film: while the scenes run (builds once, when every scene has a contract)
    film_collect(run, show, runs, cfg)    film: at the start of the edit; returns the files for the editor
"""
import hashlib
import importlib.util
import functools
import json
import shutil
import sys
import time
from pathlib import Path

import c2vtree

HERE = c2vtree.ROOT
KIT = HERE / 'kit' / 'animatic'
MODES = ('off', 'report')
SCHEMA = 'coldread_schema.json'
NAME = 'PLANREVIEW.md'


def mode(cfg):
    m = (cfg or {}).get('plan_review', 'report')
    return m if m in MODES else 'report'


def note():
    """The sentence block that tells a role what PLANREVIEW.md is (for prompts that do not carry SCENE.md)."""
    return (HERE / 'roles' / 'PLANNOTE.md').read_text().strip()


def kit():
    name = 'c2v_animatic_build'
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, KIT / 'build.py')
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


from fileio import read_json as read
from fileio import write_json_sorted as write


def readers(cfg):
    r = cfg.get('plan_readers')
    if isinstance(r, list) and r and all(x in ('codex', 'claude') for x in r):
        return list(dict.fromkeys(r))
    return ['claude'] if cfg.get('fable') else ['codex']


def question(built):
    """The reader's question: the same text for the same plan, so that a restart asks nothing new."""
    pics = [(f, 'STRIPS_%02d.png' % (i + 1)) for i, f in enumerate(built['files']['strips'])]
    pics += [(f, 'CUTS_%02d.png' % (i + 1)) for i, f in enumerate(built['files']['cuts'])]
    text = (HERE / 'judge' / 'COLDREAD.md').read_text()
    text = text.replace('@PICTURES@', ', '.join(n for _, n in pics)).replace('@TABLE@', Path(built['files']['table']).read_text())
    return text, pics


def key_of(piece):
    """A short name for exactly this plan: a plan that changes is a new question under a new name."""
    return hashlib.sha1(json.dumps(piece, sort_keys=True).encode()).hexdigest()[:8]


def current(plan, piece):
    """The state of the review of this very plan, or None. The state of an earlier plan is put aside, not used."""
    state = read(plan / 'state.json')
    if state and 'built' in state and state.get('key') != key_of(piece):
        (plan / 'state.json').replace(plan / ('state.%s.json' % state.get('key', 'old')))
        return None
    return state if state and 'built' in state else None


def start(plan, piece, cfg, tag, log, ask=None):
    """Build the animatic of a piece into plan/animatic and ask the readers. Returns the state."""
    import lib
    key = key_of(piece)
    built = kit().build(piece, str(plan / 'animatic'), reel=bool(cfg.get('plan_reel', True)), ff=getattr(lib, 'FF', None),
                        thresholds=cfg.get('plan_thresholds'))
    text, pics = question(built)
    (plan / 'question.md').write_text(text)
    state = dict(built=dict(shots=built['shots'], cuts=built['cuts'], flags=built['flags'], seconds=built['seconds'],
                            build_s=built['build_s'], stills_s=built['stills_s'], reel=bool(built['files']['reel']),
                            reel_error=built['reel_error']),
                 readers=[], stages={}, key=key, at=time.time())
    for model in readers(cfg):
        name = 'plan_read_%s%s_%s' % (tag, model, key)
        try:
            (ask or functools.partial(lib.judge, advisory=True))(name, text, pics, SCHEMA, minutes=cfg.get('plan_read_min', 10), model=model)
            state['readers'].append(dict(name=name, model=model))
        except Exception as e:
            log('plan review: reader', name, 'not asked:', repr(e)[:200])
    write(plan / 'state.json', state)
    log('plan review: animatic of %d shots built in %.1f s (%d flags); %d reader(s) asked' %
        (built['shots'], built['build_s'], built['flags'], len(state['readers'])))
    return state


def begin(run, hand, cfg, log=print, ask=None):
    """Scene: called when the lead's contract is in the hand-over. Never raises, never waits."""
    if mode(cfg) == 'off':
        return dict(mode='off')
    try:
        run, hand = Path(run), Path(hand)
        plan = run / 'plan'
        contract = read(hand / 'contracts.json')
        if not contract or not contract.get('shots'):
            return dict(mode='report', error='no contract')
        # the piece is the plan and nothing else (not the name of the run's folder): the same plan is the same
        # question under the same reader names in every run, so that the tasks of two runs can be compared
        piece = kit().scene_piece(contract, read(hand / 'regions.json', []) or [])
        if cfg.get('shot_readings'):
            piece['check_readings'] = True
        state = current(plan, piece) or start(plan, piece, cfg, '', log, ask)
        return dict(mode='report', built=state['built'], readers=[r['name'] for r in state['readers']])
    except Exception as e:
        log('plan review: not started:', repr(e)[:300])
        return dict(mode='report', error=repr(e)[:300])


def answers_of(state, answer=None):
    """The readings that have arrived and have the right form, by reader name."""
    import lib
    schema = json.loads((HERE / 'judge' / SCHEMA).read_text())
    out = {}
    for r in state.get('readers') or []:
        a = (answer or lib.answer)(r['name'])
        if isinstance(a, dict) and lib.valid_answer(a, schema):
            out[r['name']] = a
    return out


def decide(plan, stage, answer, log):
    """Which version of the review a stage gets: decided once for each stage and repeated when the stage is run
    again, so that all sessions of one stage are handed the same file. Returns the file or None."""
    state = read(plan / 'state.json')
    if not state or 'built' not in state:
        return None
    done = (state.get('stages') or {}).get(stage)
    if done is None:
        ans = answers_of(state, answer)
        names = sorted(ans)
        version = 'v%d' % len(names) + ''.join('_' + r['model'] for r in state['readers'] if r['name'] in ans)
        f = plan / ('PLANREVIEW.%s.md' % version)
        if not f.exists():
            m = read(plan / 'animatic' / 'measures.json')
            f.write_text(render(m, [(n, next(r['model'] for r in state['readers'] if r['name'] == n), ans[n]) for n in names],
                                asked=len(state.get('readers') or [])))
            for n in names:
                write(plan / 'answers' / (n + '.json'), ans[n])
            # what a viewer could not tell, as a list of its own: whoever directs the piece chooses what to do with it
            write(plan / 'untold.json', [dict(x, reader=n) for n in names for x in ans[n]['untold']])
        done = dict(version=version, readings=len(names), at=time.time())
        state.setdefault('stages', {})[stage] = done
        write(plan / 'state.json', state)
        log('plan review: stage %s gets %s (%d of %d readings in)' % (stage, f.name, len(names), len(state.get('readers') or [])))
    return plan / ('PLANREVIEW.%s.md' % done['version'])


def collect(run, hand, stage, cfg, log=print, answer=None):
    """Scene: called at the start of a later stage (after the stage has reset its set folder). Puts the review,
    as far as it has arrived, into the folder or folders the sessions of this stage are given (`hand`: one path
    or several; those that do not exist are skipped). True when a file is there. Never raises, never waits."""
    if mode(cfg) == 'off':
        return False
    try:
        f = decide(Path(run) / 'plan', stage, answer, log)
        if f and f.exists():
            for folder in ([hand] if isinstance(hand, (str, Path)) else list(hand)):
                if Path(folder).is_dir():
                    shutil.copyfile(f, Path(folder) / NAME)
            return True
    except Exception as e:
        log('plan review: nothing handed to stage', stage, repr(e)[:300])
    return False


def film_piece(show, runs):
    """The film in order: each scene of the showrunner's plan with the contract of its run, when it has one."""
    secs = []
    for i, sc in enumerate(show.get('scenes') or []):
        run = Path(runs[i]) if i < len(runs) else None
        contract = read(run / 'hand' / 'contracts.json') if run else None
        secs.append(dict(id=chr(65 + i) if i < 26 else 'S%d' % (i + 1), title=sc.get('title', ''), seconds=sc.get('seconds') or 0,
                         contract=contract if contract and contract.get('shots') else None,
                         regions=(read(run / 'hand' / 'regions.json', []) or []) if run else []))
    return dict(title=show.get('title') or '', fps=24, sections=secs)


def film_poll(run, show, runs, cfg, force=False, log=print, ask=None):
    """Film: builds the animatic of the whole film and asks the readers, once: when every scene has its contract,
    or (force) with the contracts that exist. Never raises, never waits."""
    if mode(cfg) == 'off':
        return None
    try:
        plan = Path(run) / 'plan'
        piece = film_piece(show, runs)
        if cfg.get('timeline_runs'):
            piece['check_readings'] = True
        state = current(plan, piece)
        if state:
            return state['built']
        have = sum(1 for s in piece['sections'] if s['contract'])
        if have and (force or have == len(piece['sections'])):
            return start(plan, piece, cfg, 'film_', log, ask)['built']
    except Exception as e:
        log('plan review: film animatic not started:', repr(e)[:300])
    return None


def film_collect(run, show, runs, cfg, log=print, answer=None, ask=None):
    """Film: called at the start of the edit. Returns the files to add to the editor's (empty when there is no
    review). The editor's prompt gets note() when the list is not empty."""
    if mode(cfg) == 'off':
        return []
    film_poll(run, show, runs, cfg, force=True, log=log, ask=ask)
    try:
        f = decide(Path(run) / 'plan', 'edit', answer, log)
        return [(f, NAME)] if f and f.exists() else []
    except Exception as e:
        log('plan review: nothing handed to the editor:', repr(e)[:300])
        return []


def cell(s):
    return ' '.join(str(s).split()).replace('|', '/')


def render(m, readings, asked=0):
    """PLANREVIEW.md from the measures and the readings [(name, model, answer)] that are in."""
    out = ['# Plan review (advice, not a rule)', '',
           'Made from the shot list alone, before anything was built: an animatic of neutral blocks, numbers measured on '
           'it, and %s. Nothing here was enforced and nothing was blocked. Where it helps the film, use it; where you '
           'decide against it, go on as planned and say so in one line of your notes.' %
           ('%d reading(s) by someone who never saw the brief' % len(readings) if readings else
            ('no reading yet (the reader had not answered when this stage began)' if asked else 'no reading (none was asked)')), '']
    for name, model, a in readings:
        out += ['## What a first-time viewer understood (reader: %s)' % model, '', cell(a['retelling']), '',
                'About, in one sentence: ' + cell(a['about']), '']
        if a['untold']:
            out += ['What a viewer could not tell:', ''] + ['- %s (%s): %s' % (cell(x['shot']), x['kind'], cell(x['what']))
                                                           for x in a['untold']] + ['']
        if a['causes']:
            out += ['Who or what causes what:', ''] + ['- %s (%s): %s. Clear to a viewer: %s' % (cell(c['event']), cell(c['shot']),
                                                         cell(c['cause']), c['clear']) for c in a['causes']] + ['']
        for key, head in (('unprepared', 'Arrives unprepared'), ('unpaid', 'Set up and never paid off')):
            if a[key]:
                out += [head + ':', ''] + ['- %s: %s' % (cell(x['shot']), cell(x['what'])) for x in a[key]] + ['']
        if a['static']:
            out += ['Stands still too long:', ''] + ['- %s: %s' % (cell(x['shots']), cell(x['why'])) for x in a['static']] + ['']
        if a['changes']:
            out += ['Changes this reader would make first:', ''] + ['%d. %s (%s)' % (i + 1, cell(x['what']), cell(x['why']))
                                                                   for i, x in enumerate(a['changes'])] + ['']
    back = [f for f in m['flags'] if f.get('kind') == 'reading_back']      # a contract that registers readings (kit/animatic/measure.reading_flags): nothing otherwise
    if back:
        out += ['## Readings that run back', '', 'The contract registers what these shots show of something that only runs one way. In the '
                'order of the plan it runs back, which a viewer sees at once:', ''] + ['- ' + cell(f['text']) for f in back] + ['']
    out += ['## Shot by shot', '', '| shot | starts | lasts | size | the numbers | a viewer sees | change asked |', '|---|---|---|---|---|---|---|']
    flags = {}
    for f in m['flags']:
        for n in f['where'] if f['kind'] in ('static', 'out_of_frame', 'same_size_run') else []:
            flags.setdefault(n, []).append(dict(static='may read as a still', out_of_frame='a must-see box lies outside the frame',
                                                same_size_run='one of a run of same-size shots')[f['kind']])
    said = {}
    for _, model, a in readings:
        for s in a['shots']:
            said.setdefault(cell(s['shot']).split()[0] if cell(s['shot']) else '', []).append((model, s))
    for s in m['shots']:
        got = said.get(s['name'], [])
        out.append('| %s | %.1f s | %.1f s | %s | %s | %s | %s |' % (
            s['name'], s['start'], s['seconds'], s['size'] or ('planned only' if s.get('planned_only') else '?'),
            '; '.join(sorted(set(flags.get(s['name'], [])))) or '-',
            ' / '.join(cell(x['sees']) for _, x in got) or '-',
            ' / '.join(cell(x['change']) for _, x in got if cell(x['change']).lower().strip('.') != 'none') or '-'))
    out += ['', '## Cuts', '', '| cut | at | the numbers | the reader |', '|---|---|---|---|']
    verdict = {}
    for _, model, a in readings:
        for c in a['cuts']:
            verdict.setdefault((cell(c['from']), cell(c['to'])), []).append('%s: %s' % (c['verdict'], cell(c['why'])))
    for c in m['cuts']:
        num = []
        if c['angle'] is not None:
            num.append('scale ratio %.2f, view angle %.0f degrees, subjects %.2f framing widths apart (%s)' %
                       (c['scale'], c['angle'], c['shift'], c['basis']))
        if c['alike']:
            num.append('CLOSE FRAMINGS')
        if c['axis'] and c['axis']['crossed']:
            num.append('the camera changes side of ' + c['axis']['of'])
        v = verdict.get(tuple(c['names']), [])
        if num[1:] or any(not x.startswith('fine') for x in v):       # the table lists the cuts somebody has a remark on
            out.append('| %s > %s | %.1f s | %s | %s |' % (c['names'][0], c['names'][1], c['at'], '; '.join(num) or '-', ' / '.join(v) or '-'))
    T = m['thresholds']
    out += ['', '%d cuts in all; those without a remark are left out.' % len(m['cuts']), '', '## How the numbers were made', '',
            'From the camera zone, the subject and the lens of each shot in the contract, and the boxes of the packages. '
            'Two neighbouring framings are flagged as close when their subjects are under %.2g framing widths apart, their '
            'scale ratio is under %.2g and their view directions differ by under %.0f degrees; a shot is flagged as a '
            'possible still from %.0f s with at most %d listed move(s) and a camera zone narrower than %.0f degrees, unless '
            'it is marked as a hold. These are defaults (config plan_thresholds), reported so that they can be argued with.'
            % (T['alike_shift'], T['alike_scale'], T['alike_angle'], T['static_seconds'], T['static_moves'], T['static_sweep']), '']
    return '\n'.join(out)
