# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which figure can show this action at this size? No Blender or rendering needed.

    python3 routing.py '{"action":"wave_a","px":510,"visible":["hands","cloth"]}'

px is the largest projected *standing* height at 2160 lines. visible lists the details that
have to read. An empty list asks only for a silhouette. Give 'operate' a view and a layout.
See cards/figure.md. An ok says the request fits the tool. The picture still needs a look.
"""
import json
import math
from pathlib import Path
import sys

MIN_PX, CROWD_PX = 40, 250       # people/CARD.md
DRESSED_PX = 600                 # largest scale tried in the native crop exercise
# At the pelvis depths of operate/look.py's rear and side views of the 1.76 m operator,
# 3840 * lens / 36 * 1.76 / depth gives 3725 and 10709 px. Round down to hundreds.
OPERATOR_PX = dict(back=3700, side=10700)
BODY = ('height', 'build', 'wear', 'pose', 'tint', 'tone')
LIMITS = {
    'crowd': '40–250 px at 2160 lines. Silhouettes, shaped clothes and mitts. No face, fingers or cloth detail.',
    'dressed': '40–600 px at 2160 lines. One adult base, jacket or shirt, fixed hand poses. '
               'Skin only on head, neck and hands. No readable face, grip, moving fingers or free cloth.',
    'operate': 'Seated, dressed and gloved. Side to 10700 px or rear to 3700 px, the views tried on the stand. '
               'One hand at a time on static holds for this test. No crossing hands, bare skin, face or fine work.',
    'closeup': 'Single bare hand. Still outside acceptance, including the thumb. No body or wrist join.',
}


def _number(x, lo, hi):
    return type(x) in (int, float) and lo <= x <= hi and math.isfinite(x)


def _dress(q):
    if not _number(q.get('height', 1.76), 1.45, 2.05) or not _number(q.get('build', 0), -1, 1):
        raise ValueError('give adult height in metres (1.45 to 2.05) and build from -1 to 1')
    if q.get('wear', 'shirt') not in ('jacket', 'shirt'):
        raise ValueError('choose a shirt or a jacket')
    for k in ('tint', 'tone'):
        if k in q:
            c = q[k]
            if not isinstance(c, list) or len(c) != 3 or not all(_number(x, 0, 1) for x in c):
                raise ValueError(k + ' needs three colour values from 0 to 1')
    p = q.get('pose', {})
    if not isinstance(p, dict) or any(k not in ('L', 'R') or v not in ('relaxed', 'point', 'open') for k, v in p.items()):
        raise ValueError('pose maps L or R to relaxed, point or open')


def _capture(q, stack, library, hand, kit, frames, fps):
    name = q['action']
    row = json.loads((library / 'actions.json').read_text())['actions'].get(name)
    if not row or row['kind'] not in ('walk', 'clip'):
        raise ValueError('no capture named %r in actions.json. Choose a recorded action by name' % name)
    need = [library / 'actions' / (name + '.npz')]
    need.extend(kit / 'people' / f for f in ('figures.py', 'mocap.py', 'people.py', 'measure.py'))
    if stack == 'dressed':
        _dress(q)
        need.extend([library / 'recipes.json', library / row['clip'], hand, kit / 'people/dressed.py',
                     kit / 'closeup/hand.py', kit / 'closeup/build.py', kit / 'operate/body.py'])
        for f in ('body.npz', 'skin.jpg', q.get('wear', 'shirt') + '.jpg', 'shoes.jpg', 'hair.png', 'eyes.png', 'brows.png'):
            need.append(kit / 'people/hm08' / f)
        if 'hands' in q['visible'] and set(row['tags']).intersection(('carry', 'lift', 'work', 'desk', 'squat')):
            raise ValueError('a captured reach or load has no matching finger contacts')
    for path in need:
        if not path.is_file():
            raise ValueError('missing ' + str(path))
    walk = row['kind'] == 'walk'
    at = q.get('at', 1)
    if type(at) is not int or at < 1 or (walk and at != 1):
        raise ValueError('at is the first frame of a one-shot to use (count from 1)')
    if type(frames) is not int or frames < 1 or not _number(fps, 0, float('inf')) or not fps or not row['fps'] > 0:
        raise ValueError('give a positive frame count and rate')
    n = math.floor((row['keys'] - 1) * fps / row['fps']) + 1
    if not walk and at - 1 + frames > n:
        raise ValueError('%s ends at frame %d. This shot needs through %d' % (name, n, at - 1 + frames))
    return dict(kind=row['kind'], frames=None if walk else n, tags=row['tags'])


def route(q, library='~/assets/mocap', hand='~/assets/closeup/hand_hm08_L.npz', frames=1, fps=24, kit=None):
    """Return a JSON report. A refusal includes the nearest tool, where known, and why it falls short."""
    stack = None
    details = {}
    kit = Path(kit or Path(__file__).resolve().parents[1])
    try:
        if not isinstance(q, dict) or not isinstance(q.get('action'), str) or not q['action'].strip():
            raise ValueError('give a figure with action, px and visible')
        px, show, action = q.get('px'), q.get('visible'), q['action']
        if not _number(px, MIN_PX, float('inf')):
            raise ValueError('give projected standing height in pixels at 2160 lines, at least %d' % MIN_PX)
        if not isinstance(show, list) or not all(isinstance(x, str) for x in show):
            raise ValueError('visible must list what has to read, or [] for an outline')
        if action == 'hand' or 'fingers' in show:
            stack = 'closeup'
            raise ValueError(LIMITS[stack])
        if 'face' in show:
            raise ValueError('no stack for a readable face')
        unknown = set(show) - {'hands', 'cloth', 'skin'}
        if unknown:
            raise ValueError('unsupported detail ' + ', '.join(sorted(unknown)))
        extra = set(q) - {'px', 'visible', 'action'}
        if action == 'operate':
            stack = 'operate'
            if 'skin' in show or q.get('view') not in ('back', 'side') or extra - {'view', 'layout'}:
                raise ValueError(LIMITS[stack] + ' Give view back or side and a layout.')
            if px > OPERATOR_PX[q['view']]:
                raise ValueError('above the scale tried from this angle on the operator stand')
            if not (kit / 'operate/feasible.py').is_file():
                raise ValueError('no operate planner in this kit')
            if __package__ == 'kit.people':
                from kit.operate.feasible import feasible
            else:
                sys.path.insert(0, str(kit))
                from operate.feasible import feasible
            return dict(stack=stack, limits=LIMITS[stack], **feasible(q.get('layout')))
        unknown = extra - set(BODY) - {'at'}
        if unknown:
            raise ValueError('unknown capture fields ' + ', '.join(sorted(unknown)))
        stack = 'dressed' if px > CROWD_PX or show or extra.intersection(BODY) else 'crowd'
        if px > DRESSED_PX:
            raise ValueError('above the largest standing body tried (%d px at 2160 lines)' % DRESSED_PX)
        details = _capture(q, stack, Path(library).expanduser(), Path(hand).expanduser(), kit, frames, fps)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, ImportError) as e:
        return dict(ok=False, stack=stack, why='outside the kit: ' + str(e), limits=LIMITS.get(stack, ''))
    return dict(ok=True, stack=stack, limits=LIMITS[stack], why='', **details)


def cast(role, **options):
    """A capture belongs to one placed person. The path, height and timing must agree with the plan."""
    report = route(role.get('figure'), **options)
    if not report['ok']:
        raise ValueError(report['why'])
    if report['stack'] == 'operate':
        raise ValueError('operate belongs to a seated package, outside people.add')
    count = role.get('count', 1)
    if type(count) is not int or count != 1 or any(k in role for k in ('height', 'tags', 'speed')):
        raise ValueError('give one person per role. Put the action and any height in figure, without tags or speed')
    if report['kind'] == 'walk':
        paths = role.get('paths')
        if role.get('spots') or not isinstance(paths, list) or len(paths) != 1 or not isinstance(paths[0], list) or len(paths[0]) < 2:
            raise ValueError('a cycle needs one path of at least two points in paths')
        pts, lengths = paths[0], (2,)
    else:
        pts, lengths = role.get('spots'), (2, 3, 4)
        if role.get('paths') or not isinstance(pts, list) or len(pts) != 1:
            raise ValueError('a one-shot needs one spot in spots')
    if any(not isinstance(p, list) or len(p) not in lengths or not all(
            type(x) in (int, float) and math.isfinite(x) for x in p) for p in pts):
        raise ValueError('use XY pairs for a path, XY with optional heading or facing point for a spot')
    if any(a == b for a, b in zip(pts, pts[1:])):
        raise ValueError('repeated point in path')
    return report


if __name__ == '__main__':
    result = route(json.loads(sys.argv[1]), frames=int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    print(json.dumps(result, indent=1, ensure_ascii=False))
    sys.exit(0 if result['ok'] else 1)
