# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The route beside the builders' modules (courseuse.live). The light, the layers and the shots run the builders'
region modules from the read-only folder `out/live`; a module there that opens `course.json` beside itself found
nothing, and its region was missing from every shot. The card now sends a module to the folder of `base.py`; the
scheduler also puts the hand-over's route into both live folders. Here: a towpath and a pier, one module that
looks beside itself and one that asks `base`, run from `out/live` as a session runs them. No session, no GPU.

    python3 course_live.py TREE
"""
import json
import subprocess
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import module, root, tree, write  # noqa: E402

failed = []
BESIDE = '''import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROUTE = json.load(open(os.path.join(HERE, "course.json")))
def build(): return ROUTE
'''
BY_BASE = '''import json, os
import base; OUT = os.path.dirname(os.path.abspath(base.__file__))
ROUTE = json.load(open(os.path.join(OUT, "course.json")))
def build(): return ROUTE
'''
RUNNER = '''import json, sys
sys.path[:0] = ["out", "out/live"]
import region_towpath, region_pier
print(json.dumps([region_towpath.build(), region_pier.build()]))
'''


def check(fn):
    try:
        print('course live: %s: %s' % (fn.__name__.replace('_', ' '), fn()))
    except Exception as e:
        failed.append(fn.__name__)
        print('FAIL %s: %s: %s (line %d)' % (fn.__name__, type(e).__name__, str(e)[:600], traceback.extract_tb(e.__traceback__)[-1].lineno))
    return fn


def lead_out(name, route):
    out = root / name
    out.mkdir(parents=True)
    (out / 'base.py').write_text('def build_base(): pass\n')
    write(out / 'contracts.json', dict(shots=[dict(id='S1')]))
    write(out / 'regions.json', [dict(id='towpath', brief='the towpath along the canal'), dict(id='pier', brief='the pier at its end')])
    write(out / 'course.json', dict(route=[dict(straight=route)]))
    return out


def session(name, s, live):
    """A later session's folder: the hand-over in out/, the builders' modules as out/live."""
    out = root / name / 'work' / 'out'
    out.mkdir(parents=True)
    (out / 'base.py').write_text('def build_base(): pass\n')
    if (s.HAND / 'course.json').exists():
        (out / 'course.json').write_bytes((s.HAND / 'course.json').read_bytes())
    (out / 'live').symlink_to(live, target_is_directory=True)
    p = subprocess.run([sys.executable, '-c', RUNNER], cwd=out.parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    return p.returncode, p.stdout


@check
def a_module_in_live_finds_the_route():
    s = module()
    s.CFG['must_cards'] = ['course.md']
    assert s.hand_over(lead_out('lead', 80), {}) is None
    handed = (s.HAND / 'course.json').read_bytes()
    seen = []
    for k, live in enumerate((s.LIVE, s.LIVE2)):
        live.mkdir(exist_ok=True)
        (live / 'region_towpath.py').write_text(BESIDE)
        (live / 'region_pier.py').write_text(BY_BASE)
        rc, said = session('before%d' % k, s, live)
        assert rc != 0 and 'course.json' in said, 'without the copy a module that looks beside itself should find no route: %s' % said[-300:]
        s.courseuse.live(s.HAND, live, s.CFG, s.KITX)
        assert (live / 'course.json').read_bytes() == handed
        rc, said = session('after%d' % k, s, live)
        assert rc == 0, said[-600:]
        both = json.loads(said.strip().splitlines()[-1])
        assert both[0] == both[1] == json.loads(handed), both
        seen.append(live.name)
    write(s.HAND / 'course.json', dict(route=[dict(straight=64)]))        # a second hand-over: the copies follow it
    for live in (s.LIVE, s.LIVE2):
        s.courseuse.live(s.HAND, live, s.CFG, s.KITX)
        assert (live / 'course.json').read_bytes() == (s.HAND / 'course.json').read_bytes()
    return 'in %s a module that opens the route beside itself and one that asks base both get the hand-over\'s route; before the copy the first one stopped' % ' and '.join(seen)


@check
def a_scene_without_a_course_gets_nothing():
    s = module()
    for p in (s.HAND, s.LIVE, s.LIVE2):                                   # (the run folder of the check above)
        (p / 'course.json').unlink(missing_ok=True)
    assert s.hand_over(lead_out('plain', 80), {}) is None and not (s.HAND / 'course.json').exists()
    write(s.HAND / 'course.json', dict(route=[dict(straight=80)]))        # even with a route lying in the hand-over
    for live in (s.LIVE, s.LIVE2):
        live.mkdir(exist_ok=True)
        s.courseuse.live(s.HAND, live, s.CFG, s.KITX)
        assert not (live / 'course.json').exists()
    (s.HAND / 'course.json').unlink()
    s.CFG['must_cards'] = ['course.md']                                   # and a scene with the card whose lead wrote no route
    for live in (s.LIVE, s.LIVE2):
        s.courseuse.live(s.HAND, live, s.CFG, s.KITX)
        assert not (live / 'course.json').exists()
    return 'no card, or no route in the hand-over: the live folders stay as they were'


@check
def the_scheduler_calls_it_for_both_folders():
    text = (tree / 'sched.py').read_text()
    for folder in ('LIVE', 'LIVE2'):
        made, call = '    %s.mkdir(exist_ok=True)\n' % folder, '    courseuse.live(HAND, %s, CFG, KITX)' % folder
        assert text.count(made) == 1 and text.split(made)[1].startswith(call), folder
    card = (tree / 'kit' / 'cards' / 'course.md').read_text()
    assert 'base.__file__' in card and 'with_name("course.json")' not in card
    return 'the line after each live folder is made copies the route; the card sends a module to the folder of base.py'


if failed:
    print('course live: FAILED: ' + ', '.join(failed))
    sys.exit(1)
print('ok course_live')
