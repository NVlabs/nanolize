# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fake scene (_scene.py) with the optional lanes. For plumbing tests only.

    python _gfx_scene.py TREE RUN        environment: GFX (a JSON object), and what _scene.py reads (CASE, KILL)

_scene.py runs unchanged, started from here. Before it starts, this file puts itself in front of lib.submit and
lib.write_json, so that it can do three things _scene.py knows nothing about:
  - add keys to the run's config, to the stand-in lead's contract and write the cold read's list;
  - carry out the lanes' own tasks itself, the way a node would (the agent's own fresh_work and finish), with
    stand-in results in the form the real tools leave (kit/onpicture/onpic.py, kit/people/people.py,
    kit/archive/blendcheck.py, kit/graphic/seq.py);
  - write down what it did in RUN/standin.json, and any error of its own in RUN/standin_errors.txt.
Every other task is left to _scene.py. With GFX empty the scene runs exactly as it does under _scene.py alone.

GFX keys (all optional):
  cfg      keys added to RUN/config.json when it is first written
  shots    {shot id: {...}} added to the rows of the lead's contract (for example "info")
  people   the "people" block added to the lead's contract
  untold   the list written to RUN/plan/untold.json when the stage of the shots ends, in the place of the one the
           cold read of the plan (animatic.py) has written by then: [{shot, kind, what, reader}]
  play     {task name, or the beginning of one: how its stand-in behaves}. The longest match counts; default "ok".
           gfx_SID        ok | empty (no spec) | fail (exit 1) | never (claimed and never finished)
           gfxp_SID       ok | bad (receipts that name another plain frame) | fail (exit 1; its reason is in the print's
                          own log, in the folder of the attempt). The second try of a task is NAME + "r" (deliver.py):
                          {"gfxp_S2": "fail", "gfxp_S2r": "ok"} is a print that fails once and then works
           gk_            keep (the graphics win "understands", tie on "fits") | ugly (win "understands", lose "fits")
                          | unclear (tie on "understands")
           need_SID       label | no
           ppl_SID        ok | problems
           arc_SID        ok | stranger | crash (no report)
           design         ok | empty          design_frames   ok | fail
"""
import functools
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import time
import traceback
from pathlib import Path
from unittest.mock import patch

src, run = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
G = json.loads(os.environ.get('GFX') or '{}')
sys.path.insert(0, str(src))
import c2vtree  # noqa: E402
import lib  # noqa: E402

real_submit, real_write = lib.submit, lib.write_json
LANE = re.compile(r'^(gfx|gfxp|need|ppl|arc)_S[0-9]+r?$|^gk_S[0-9]+_[0-9]+_[0-9]+r?$|^(design|design_framesr?)$')
SAYS = 'The lamp on the left mast is the relay'
agent = dict(__file__=str(c2vtree.find('agent.py', src)), __name__='gfx_agent')


def sha(data):
    return hashlib.sha256(data).hexdigest()


@functools.lru_cache(None)
def pic(w, h, colour, fmt='png'):
    return subprocess.check_output([lib.FF, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=%s:s=%dx%d' % (colour, w, h), '-frames:v', '1',
                                    '-threads', '1', '-c:v', fmt, '-f', 'image2pipe', '-'])


def dump(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1))


def load(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def how(name):
    play = G.get('play') or {}
    for k in sorted(play, key=len, reverse=True):
        if name.startswith(k):
            return play[k]
    return 'ok'


def mounts(t):
    return {x.rsplit(':', 1)[1]: Path(x.rsplit(':', 1)[0]) for x in t.get('ro') or []}


def graphic(name, t, w, play):
    """The design session of one shot: a spec, as roles/GRAPHIC_ONPIC.md asks for it."""
    sid = name.split('_')[1]
    blend = re.search(r'~/work/src/(scene_\S+?\.blend)', (Path(t['dir']) / 'PROMPT.md').read_text())
    assert blend and (mounts(t)['src'] / blend.group(1)).is_file(), 'the design session is not shown the saved shot'
    if play != 'empty':
        dump(w / 'out' / 'onpicture' / (sid + '.json'), dict(shot=sid, says=SAYS, fonts=[], texts=[dict(id='t1', text='Relay lamp')],
                                                           items=[dict(id='lamp', kind='label', text='t1', anchor='lamp')]))
    return 1 if play == 'fail' else 0


def printing(name, t, w, play):
    """The print task: every frame of the shot with a receipt that names its plain frame, the layout, the pairs."""
    sid = name.split('_')[1].removesuffix('r')
    out, ro = w / 'out', mounts(t)
    assert (out / 'onpicture' / (sid + '.json')).is_file(), 'the print task did not get the spec'
    blend, base = re.search(r'track src/(\S+)', t['cmd']).group(1), int(re.search(r'--base ([0-9]+)', t['cmd']).group(1))
    assert (ro['src'] / blend).is_file() and ro['plates'] == run / 'farm/out', ro
    if play == 'fail':                            # as the real task: all it says goes into its own log, beside its results
        (out / 'print.log').write_text('Read blend: "src/%s"\nthe tracker ended with exit 1 and wrote no track; its last words:\n'
                                       'the shot has no camera the spec can follow (stand-in)\n' % blend)
        return 1
    first = load(ro['plates'] / ('%04d.json' % (base + 1)))
    n = len(list(ro['plates'].glob('%d???.png' % (base // 1000))))
    W, H = first['size']
    for f in range(1, n + 1):
        plate = load(ro['plates'] / ('%04d.json' % (base + f)))
        shown = 3 <= f <= n - 2
        data = pic(W, H, 'orange') if shown else (ro['plates'] / ('%04d.png' % (base + f))).read_bytes()
        (out / 'frames').mkdir(exist_ok=True)
        (out / 'frames' / ('%04d.png' % (base + f))).write_bytes(data)
        dump(out / 'frames' / ('%04d.json' % (base + f)), dict(frame=base + f, shot=sid, f=f, size=[W, H], sha256=sha(data), kind='onpicture', printed=shown,
                                                               plate_sha256='0' * 64 if play == 'bad' else plate['sha256'],
                                                               blend_sha256=plate.get('blend_sha256')))
    dump(out / 'onpicture' / (sid + '.layout.json'), dict(shot=sid, size=[W, H], frames=n, says=SAYS, ok=True, problems=[], derived=[], fonts=[],
                                                          texts=[dict(id='t1', text='Relay lamp', mark=None)]))
    rows = []
    for f in (4, n - 3):
        (out / 'pairs').mkdir(exist_ok=True)
        (out / 'pairs' / ('plain_f%04d.jpg' % f)).write_bytes(pic(W, H, 'gray', 'mjpeg'))
        (out / 'pairs' / ('gfx_f%04d.jpg' % f)).write_bytes(pic(W, H, 'orange', 'mjpeg'))
        rows.append(dict(f=f, plain='plain_f%04d.jpg' % f, gfx='gfx_f%04d.jpg' % f))
    dump(out / 'pairs' / 'pairs.json', dict(shot=sid, says=SAYS, width=W, frames=rows, derived=[], fonts=[]))
    return 0


def keep_vote(name, t, w, play):
    """One judge of the blind comparison. It finds the side with the graphics by looking at the pictures."""
    left = (w / 'LEFT.jpg').read_bytes()
    right = (w / 'RIGHT.jpg').read_bytes()
    assert left != right and sha(left) in (sha(pic(128, 72, 'gray', 'mjpeg')), sha(pic(128, 72, 'orange', 'mjpeg'))), 'not the two pictures of the pair'
    gfx, plain = ('L', 'R') if left == pic(128, 72, 'orange', 'mjpeg') else ('R', 'L')
    a = dict(keep=dict(understands=gfx, fits='tie'), ugly=dict(understands=gfx, fits=plain), unclear=dict(understands='tie', fits=gfx))[play if play != 'ok' else 'keep']
    dump(w / 'answer.json', dict(a, reason='stand-in'))
    return 0


def need(name, t, w, play):
    assert (w / 'FRAME.jpg').stat().st_size > 100, 'the director\'s question came without the picture of the shot'
    label = play in ('ok', 'label')
    dump(w / 'answer.json', dict(need='label' if label else 'no', says=SAYS if label else 'nothing', reason='stand-in'))
    return 0


def people(name, t, w, play):
    sid = name.split('_')[1]
    assert load(w / 'out/contracts.json')['people']['roles'] and '--shot ' + sid in t['cmd'] and (mounts(t)['src'] / re.search(r'src/(\S+)', t['cmd']).group(1)).is_file()
    bad = ['walker_01: stands 300 px tall in the picture: the limit is 250 of 2160'] if play == 'problems' else []
    assert t['cmd'].rstrip().endswith('test -s out/people.json')      # the task ends well when the report was written, whatever it found
    dump(w / 'out/people.json', dict(figures=[dict(name='walker_01', px=40.0)], camera='CAM_' + sid, frames=[1, 12], shot=sid, problems=bad))
    return 0


def archive(name, t, w, play):
    ro = mounts(t)
    assert (ro['src'] / re.search(r'src/(\S+)', t['cmd']).group(1)).is_file() and (ro['ref/archive'] / 'MANIFEST.json').is_file(), ro
    assert t['cmd'].rstrip().endswith('test -s out/archive.json') and '--guard ~/work/ref' in t['cmd']
    if play == 'crash':                           # Blender did not start: no report
        return 1
    rows = [dict(kind='image', name='photo.png', file='/work/ref/archive/files/photo.png', ok=True, by='manifest', id='photo', packed=True)]
    if play == 'stranger':
        rows.append(dict(kind='image', name='found.png', file='/work/ref/img/found.png', ok=False, packed=True))
    dump(w / 'out/archive.json', dict(blend='src', files=rows, strangers=len(rows) - 1))
    return 0


def design(name, t, w, play):
    """The session of a 2D design sequence: a design folder (kit/graphic/seq.py reads design.json)."""
    if play != 'empty':
        dump(w / 'out/design/design.json', dict(fps=24, size=[128, 72], shots=[dict(id='S1', frames=10, title='the relay'), dict(id='S2', frames=8, title='the signal')]))
        (w / 'out/design/index.html').write_text('<!doctype html><title>stand-in</title>')
        # The sequence author also owes the sound. A successful paint test should have no other loss.
        import math
        import struct
        import wave
        frames = sum(s['frames'] for s in load(w / 'out/design/design.json')['shots'])
        cycle = b''.join(struct.pack('<h', round(2000 * math.sin(i * math.tau / 100))) * 2 for i in range(100))
        with wave.open(str(w / 'out/ambience.wav'), 'wb') as track:
            track.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
            track.writeframes(cycle * (frames * 20))       # 2000 stereo pairs per frame at 24 fps
    return 0


def design_frames(name, t, w, play):
    """The paint task of a design sequence: the contract, the plan and the frames with receipts (seq.py deliver)."""
    out = w / 'out'
    des = load(out / 'design/design.json')
    assert 'seq.py' in t['cmd'] and 'check-design out/design' in t['cmd'] and 'deliver out/design out/farm' in t['cmd'] and not t['ngpu'], t['cmd']
    if play == 'fail':
        return 1
    W, H = des['size']
    bundle = sha(json.dumps(des, sort_keys=True).encode())
    shots = [dict(id=s['id'], frames=s['frames'], title=s['title'], size='wide', intent=s['title'], must_see=[], kind='graphic') for s in des['shots']]
    dump(out / 'contracts.json', dict(resolution=[W, H], fps=24, hero=None, shots=shots, design=True))
    groups = [dict(sid=s['id'], frames=s['frames'], length=s['frames'], sha256=bundle) for s in des['shots']]
    dump(out / 'farm/plan.json', dict(groups=groups, derived=[], bundle_sha256=bundle))
    for i, g in enumerate(groups, 1):
        for f in range(1, g['frames'] + 1):
            data = pic(W, H, ('navy', 'teal')[i % 2] if f % 2 else 'gray')
            (out / 'farm/out').mkdir(parents=True, exist_ok=True)
            (out / 'farm/out' / ('%04d.png' % (1000 * i + f))).write_bytes(data)
            dump(out / 'farm/out' / ('%04d.json' % (1000 * i + f)), dict(frame=1000 * i + f, shot=g['sid'], f=f, size=[W, H], sha256=sha(data),
                                                                    blend_sha256=bundle, kind='design'))
    return 0


PLAYS = [('gfxp_', printing), ('gfx_', graphic), ('gk_', keep_vote), ('need_', need), ('ppl_', people), ('arc_', archive),
         ('design_frames', design_frames), ('design', design)]


def carry(t):
    name, d = t['name'], Path(t['dir'])
    path = run / 'q/todo' / (('g_' if t['ngpu'] else 'c_') + name + '.json')
    if not LANE.match(name) or not path.exists():
        return
    if not agent.get('fresh_work'):               # the functions of the node agent, without its main loop (as _scene.py takes them)
        with patch.object(sys, 'argv', [str(c2vtree.find('agent.py', src)), str(run), '90']):
            exec(compile(c2vtree.find('agent.py', src).read_text().split('signal.signal(signal.SIGTERM, stop_now)')[0], str(c2vtree.find('agent.py', src)), 'exec'), agent)
    play = how(name)
    book = load(run / 'standin.json', [])
    book.append(dict(name=name, kind=t['kind'], ngpu=t['ngpu'], minutes=t['minutes'], ro=t.get('ro') or [], play=play, web=bool(t.get('web'))))
    dump(run / 'standin.json', book)
    claim = path.name + '@n1'
    path.rename(run / 'q/run' / claim)
    if play == 'never':
        return
    begun = time.time()
    w = agent['fresh_work'](d)
    left = re.findall(r'@[A-Z][A-Z0-9_]*@|<!--/?[A-Z]+-->', (d / 'PROMPT.md').read_text()) if (d / 'PROMPT.md').exists() else []
    assert not left, (name, left)                 # no template mark reaches a session
    (w / 'out').mkdir(exist_ok=True)
    rc = next(fn for pre, fn in PLAYS if name.startswith(pre))(name, t, w, play)
    agent['finish']((str(run), name), dict(task=t, run=run, file=claim, work=w, first=begun, start=begun, gpus=[], tries=0), rc, {})


def submit(*a, **kw):
    t = real_submit(*a, **kw)
    try:
        carry(t)
    except BaseException:
        with open(run / 'standin_errors.txt', 'a') as f:
            f.write('%s\n%s\n' % (t.get('name'), traceback.format_exc()))
    return t


def write(p, obj):
    p = Path(p)
    try:
        if p == run / 'config.json' and G.get('cfg') and not p.exists():
            obj = dict(obj, **G['cfg'])
        lead = p.name == 'contracts.json' and p.parent.name == 'out' and (p.parent.parent / 'ROLE').is_file() and \
            (p.parent.parent / 'ROLE').read_text().split()[:1] == ['lead']
        if lead and isinstance(obj, dict) and (G.get('shots') or G.get('people')):
            obj = dict(obj, shots=[dict(s, **(G.get('shots') or {}).get(s.get('id'), {})) for s in obj['shots']])
            if G.get('people'):
                obj['people'] = G['people']
    except Exception:
        with open(run / 'standin_errors.txt', 'a') as f:
            f.write('write %s\n%s\n' % (p, traceback.format_exc()))
    real_write(p, obj)
    if p == run / 'stage/4-shots.json' and G.get('untold') is not None:
        dump(run / 'plan/untold.json', G['untold'])      # in the place of the list the plan's cold read has written by then (animatic.decide)


lib.submit, lib.write_json = submit, write         # always: with nothing asked both only pass their call on (gfx_off.py shows it)
runpy.run_path(str(Path(__file__).resolve().parent / '_scene.py'), run_name='__main__')
