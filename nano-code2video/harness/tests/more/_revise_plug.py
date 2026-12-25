# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Plug of _scene.py for the revise tests (see _revise.py). Settings in the environment, REVISE_PLUG = {json}:

  notes    {shot: text}     written to RUN/notes/<shot>.md when the run is made, before the scheduler starts
  votes    {candidate: [asked, fits]}   what every judge of that revision answers: 'after' (the revision), 'before'
           (the delivered version) or 'tie'; '*' for every other candidate. A candidate that is not named keeps the
           stand-in judge's own answer.
  fail     [lock task, ...]             the check of these locks reports a rule that fails
  camera   {lock task: [x, y, z]}       the check of these locks reports the camera at this place (the others at 0, 0, 0)
  nochange [session, ...]               these revise sessions hand in the delivered modules unchanged
  close    [version, ...]               every judge of the close look rejects the element in these locked versions (S1rva)
  worse    [version, ...]               the close look at these versions counts as rejected by every family where the
                                        delivered version was not (the stand-in has one family; two are needed for that)
  people   {check task: play}           what the people check ppl_<version> reports: 'problems' (a figure too tall), 'none'
                                        (no figure in the saved shot), 'crash' (no report); any other check reports two figures
  noblock  [session, ...]               these revise sessions hand in no people block
  nofinish [finish task, ...]           these finish tasks (lk_<shot>_<look>) leave no report: the finish could not be applied
  burst    {burst task: play}           what the burst mv_<version> of a note about movement leaves: 'tremble' (the picture
                                        jumps about a pixel from frame to frame), 'steady', 'crash' (no view). A burst that is
                                        not named: steady for a delivered version (mv_S1dl), a tremble for a revision
  by_numbers true                       the judges of a motion view answer from the measured numbers in their question (the
                                        side that jumps more, when a viewer would see it), whatever `votes` says
  between  [lock task, ...]             the three stills of these locks are the delivered version's own pictures: the revision
                                        differs from it only between the stills (the strip and the two small frames)

A revision of a later round is named S1rv2a (its judges rj2a_S1_..., its lock lock_S1rv2a): `votes`, `fail`, `camera`
and the others name it so.
"""
import json
import os
import re
import sys
from pathlib import Path

SET = json.loads(os.environ.get('REVISE_PLUG') or '{}')
RUN = Path(sys.argv[1])
VIEWS = ('f1', 'f2', 'f3', 'strip')
if SET.get('notes') and not (RUN / 'notes').exists():
    (RUN / 'notes').mkdir(parents=True)
    for sid, text in SET['notes'].items():
        (RUN / 'notes' / (sid + '.md')).write_text(text)


def patch():
    """`worse`: Revise.close_levels answers for the versions named as two rejecting families would make it answer."""
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import revise
    if SET.get('worse') and not getattr(revise.Revise, '_plugged', False):
        real = revise.Revise.close_levels

        def levels(self, before, after):
            if Path(after['dir']).parents[1].name[5:] in SET['worse']:
                return dict(delivered={'t0': 'none'}, revision={'t0': 'address'}, worse=['t0'])
            return real(self, before, after)
        revise.Revise.close_levels, revise.Revise._plugged = levels, True


def burst(check, play, whole=None):
    """Nine consecutive frames of a textured picture that travels 1.5 pixels a frame, measured and drawn by the kit's
    own program (kit/motionview.py): as they are (steady) or with the whole picture jumping about a pixel (tremble)."""
    import runpy
    import numpy as np
    import lib
    mv = runpy.run_path(str(Path(sys.argv[0]).resolve().parent / 'kit' / 'motionview.py'))      # sys.argv[0] is the tree's sched.py (_scene.py)
    full = json.loads((RUN / 'config.json').read_text())['res'][0]
    h, w = 144, 256
    rng = np.random.default_rng(7)
    field = rng.random((h // 4 + 8, w // 4 + 16)).astype(np.float32)
    field = np.kron(field, np.ones((4, 4), np.float32))                  # blocks of four pixels: something to hold on to
    fy, fx = np.fft.fftfreq(field.shape[0])[:, None], np.fft.fftfreq(field.shape[1])[None, :]
    spec = np.fft.fft2(field)
    jump = [0, 1.1, -0.9, 1.0, -1.2, 0.8, -1.0, 1.2, -0.7] if play == 'tremble' else [0] * 9
    frames = []
    for k in range(9):
        dx, dy = 1.5 * k + jump[k], 0.4 * jump[k]
        moved = np.fft.ifft2(spec * np.exp(-2j * np.pi * (fx * dx + fy * dy))).real
        frames.append(moved[4:4 + h, 8:8 + w].astype(np.float32))
    m = mv['measure'](frames, scale=full / w, fps=24.0)
    m.update(shot_frames=[2, 10], gain=mv['GAIN'], span_px=mv['SPAN_PX'], grid_px=mv['GRID_PX'], percent=50, blur=True)
    if whole:                                        # what kit/track.py leaves of the whole shot: the near regions vibrate at one frequency ('sine')
        t = np.arange(60) / 24.0                     # or move by noise that never repeats; the far ones stand still
        e = 0.5 * np.sin(2 * np.pi * 4.7 * t) if whole == 'sine' else np.cumsum(np.random.default_rng(5).standard_normal(60)) * 0.2
        cells = [dict(cell='abc'[i // 4] + str(i % 4 + 1), thing='x', distance=4.0 + i if i >= 8 else 900.0 + i,
                      path=[[20.0 + 30 * (i % 4) + (v if i >= 8 else 0.0), 12.0 + 24 * (i // 4) + (0.3 * v if i >= 8 else 0.0)] for v in e]) for i in range(12)]
        m['whole'] = mv['whole'](dict(frames=60, first=1, size=[full, full * 9 // 16], fps=24.0, cells=cells), burst=[2, 10])
    check.mkdir(parents=True, exist_ok=True)
    mv['write'](check / 'motion.png', mv['picture'](frames, m), lib.FF)
    (check / 'motion.json').write_text(json.dumps(m))


def task_done(name, task, work, role):
    work = Path(work)
    patch()
    m = re.fullmatch(r'rj(\d?)([a-c])_(S\d+)_(f1|f2|f3|strip|q\d+|motion)_(\d)[kr]*', name)
    if m and role[0] == 'judge':
        cand = '%srv%s%s' % (m[3], m[1], m[2])
        want = (SET.get('votes') or {}).get(cand, (SET.get('votes') or {}).get('*'))
        if m[4] == 'motion' and SET.get('by_numbers'):
            # a judge who reads the motion view: the side whose picture jumps more, if a viewer would see it and the other clearly less
            text = (Path(task['dir']) / 'PROMPT.md').read_text()
            px = {k: float(v) for k, v in re.findall(r'Measured in (LEFT|RIGHT): .*?the region in the middle of them \(\w+\) jumps ([0-9.]+) px rms', text, re.S)}
            seen = float(re.search(r'A jump of about ([0-9.]+) px', text)[1])
            more = max(px, key=px.get)
            clear = len(px) == 2 and px[more] >= seen and px[more] > 1.5 * min(px.values())
            (work / 'answer.json').write_text(json.dumps(dict(asked=more[0] if clear else 'tie', fits='tie',
                                                              reason='LEFT jumps %.2f px rms, RIGHT %.2f px' % (px.get('LEFT', 0), px.get('RIGHT', 0)))))
        elif want:
            vi = 0 if m[4] == 'motion' else VIEWS.index(m[4]) if m[4] in VIEWS else len(VIEWS)      # the motion view is a comparison of its own; a further still follows the four
            flip = (vi + int(m[5])) % 2 == 1         # sched.compare: the revision is on the left when flipped
            side = dict(after='L' if flip else 'R', before='R' if flip else 'L', tie='tie')
            a = json.loads((work / 'answer.json').read_text())
            a.update(asked=side[want[0]], fits=side[want[1]])
            (work / 'answer.json').write_text(json.dumps(a))
    if name.startswith('mv_'):                       # the burst of one version, as kit/burst.py leaves it: the view and the numbers
        play = (SET.get('burst') or {}).get(name, 'steady' if name.endswith('dl') else 'tremble')
        if play != 'crash':
            burst(work / 'out/check', play, (SET.get('whole') or {}).get(name))
    if name.startswith('lock_') and name in (SET.get('between') or []):
        sid = re.search('S[1-9]', name)[0]
        for p in (RUN / 's' / ('lock_%sdl' % sid) / 'work/out/check').iterdir():
            if p.name.startswith('proof_f') or p.name == 'mid_small.jpg':
                (work / 'out/check' / p.name).write_bytes(p.read_bytes())
    m = re.fullmatch(r'close_(S\d+(?:dl|rv\d?[a-c]))_.+', name)
    if m and role[0] == 'judge' and m[1] in (SET.get('close') or []):
        (work / 'answer.json').write_text(json.dumps(dict(checks=[], accept='fail', reason='the fingers pass through the lever')))
    if name.startswith('lock_') and (work / 'out/check/check.json').exists():
        p = work / 'out/check/check.json'
        c = json.loads(p.read_text())
        if name in (SET.get('fail') or []):
            c['rules']['motion_ok'] = False              # a rule the delivered version passes; the lock itself stays valid
            c['rules_failed'] = ['motion_ok']
        if name in (SET.get('rules') or {}):               # rules the delivered version passes and this lock does not; the lock stays valid
            for r in SET['rules'][name]:
                c['rules'][r] = False
            c['rules_failed'] = sorted(k for k, v in c['rules'].items() if v is not True)
        if name in (SET.get('check') or {}):               # other values of this lock's check, as given (a part no longer seen, another count of pieces)
            c.update(SET['check'][name])
        if SET.get('camera') is not None:
            at = (SET['camera'] or {}).get(name, [0, 0, 0])
            c['camera_path'] = [dict(frame=f, location=at, lens=50.0) for f in (1, 6, 12)]
        p.write_text(json.dumps(c))
    if name in (SET.get('nofinish') or []):
        for p in (work / 'out').glob('*.blend.json'):
            p.unlink()
    if name.startswith('ppl_'):                      # the report that kit/people/people.py check leaves
        play = (SET.get('people') or {}).get(name, 'ok')
        if play != 'crash':
            figs = [] if play == 'none' else [dict(name='PEOPLE_porter_%02d' % i, role='porter', action='walk_a') for i in range(2)]
            bad = ['PEOPLE_porter_00 is 300 px tall in the picture; this kit is for figures up to 250 px at this frame size'] if play == 'problems' else []
            (work / 'out/people.json').write_text(json.dumps(dict(figures=figs, camera='CAM', frames=[1, 12], **({'problems': bad} if figs else {}))))
    if role[0] == 'revise' and name in (SET.get('noblock') or []):
        for p in (work / 'out').glob('shot_*_people.py'):
            p.unlink()
    if role[0] == 'revise' and name in (SET.get('nochange') or []):
        sid = role[1]
        for p in (work / 'out').glob('shot_%s*.py' % sid.lower()):
            src = RUN / 'adopt' / 'shots' / sid / p.name
            if src.exists():
                p.write_bytes(src.read_bytes())
            else:
                p.unlink()
