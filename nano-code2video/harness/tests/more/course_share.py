# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The scheduler's side of the course (courseuse.py): off unless the scene's `must_cards` names course.md, and with it
the lead's route reaches every later session. The four faults of the review that these checks hold (B5, B1, B1's
fallback, M1) each failed on the tree the review read. No session, no GPU.

    python3 course_share.py TREE
"""
import shutil
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import module, root, tree, write, lib  # noqa: E402

failed = []


def check(fn):
    try:
        print('course share: %s: %s' % (fn.__name__.replace('_', ' ', 1), fn()))
    except Exception as e:
        failed.append(fn.__name__)
        print('FAIL %s: %s: %s (line %d)' % (fn.__name__, type(e).__name__, str(e)[:600], traceback.extract_tb(e.__traceback__)[-1].lineno))
    return fn


def lead_out(name, route=None, base='def build_base(): pass\n'):
    out = root / name
    out.mkdir(parents=True)
    (out / 'base.py').write_text(base)
    write(out / 'contracts.json', dict(shots=[dict(id='S1')]))
    write(out / 'regions.json', [dict(id='A', brief='ground')])
    if route:
        write(out / 'course.json', dict(route=[dict(straight=route)]))
    return out


@check
def B5_a_scene_without_a_course():
    s = module()
    with_kit = [s.scene(team) for team in (True, False)]
    bare = root / 'without'
    shutil.copytree(tree / 'kit', bare, ignore=shutil.ignore_patterns('*.npy'))
    (bare / 'cards' / 'course.md').unlink()
    (bare / 'course.py').unlink()
    s.KITX = bare
    without = [s.scene(team) for team in (True, False)]
    s.KITX = tree / 'kit'
    assert with_kit == without, 'the scene text of a scene that asks for no course differs by %d bytes from that of a kit without the course' % (
        len(with_kit[0]) - len(without[0]))
    assert 'course.md' not in with_kit[0] and 'course.md' not in with_kit[1]
    out = lead_out('plain', route=80)                        # and a course.json that such a scene's lead happens to write stays where it is
    assert s.hand_over(out, {}) is None and not (s.HAND / 'course.json').exists()
    s.CFG['must_cards'] = ['course.md']
    asked = s.scene()
    assert '`course.md`: one route through one ground' in asked and 'reads these before it starts' in asked
    return ('the text every session gets is, byte for byte (%d and %d bytes, team and solo), that of a kit without the course; with must_cards '
            '["course.md"] the card is listed and named as to be read' % (len(with_kit[0]), len(with_kit[1])))


@check
def B1_the_route_reaches_the_others():
    s = module()
    s.CFG['must_cards'] = ['course.md']
    out = lead_out('lead', route=80)
    spec = out / 'course.json'
    for team in (True, False):
        write(spec, dict(route=[dict(straight=80)]))
        assert s.hand_over(out, {}, need_regions=team) is None
        handed = s.HAND / 'course.json'
        assert handed.is_file() and handed.read_bytes() == spec.read_bytes()
        assert (handed, 'out/course.json') in s.courseuse.sound_files(s.shared_files(), s.HAND, s.CFG, s.KITX)
        spec.unlink()                                        # a second lead writes no route: the first one's does not stay behind
        assert s.hand_over(out, {}, need_regions=team) is None and not handed.exists()
    spec.write_text('[1, 2]')
    bad = s.hand_over(out, {})
    assert bad and 'course.json' in bad and not (s.HAND / 'course.json').exists(), bad
    return 'out/course.json of the lead and of a solo session is in the hand-over and among the sound session\'s files, byte for byte; a route that is no JSON object is refused'


@check
def B1_an_earlier_base_has_no_route():
    s = module()
    s.CFG['must_cards'] = ['course.md']
    out = lead_out('fallback', route=91, base='broken final version!')
    (out / '.good').mkdir()
    (out / '.good' / 'base.py').write_text('EXPECTED_LENGTH = 90\n')
    for team in (True, False):
        bad = s.hand_over(out, {}, need_regions=team)
        assert bad and 'course.json' in bad and not (s.HAND / 'course.json').exists(), bad
    return 'a base that is the last version that built is not paired with a route written after it: %s' % bad['course.json']


@check
def M1_one_route_for_picture_and_sound():
    s = module()
    out = lead_out('sources', route=91)
    given = root / 'course.json'
    write(given, dict(route=[dict(straight=90)]))
    s.CFG.update(must_cards=['course.md'], shared=[str(given)])
    bad = s.hand_over(out, {})
    assert bad and 'course.json' in bad, bad                 # the lead changed a route that was given from outside
    write(out / 'course.json', dict(route=[dict(straight=90)]))
    assert s.hand_over(out, {}) is None and (s.HAND / 'course.json').read_bytes() == given.read_bytes()
    assert (s.HAND / 'course.json', 'out/course.json') in s.courseuse.sound_files(s.shared_files(), s.HAND, s.CFG, s.KITX)
    write(given, dict(route=[dict(straight=81)]))            # the outside route changes after the hand-over, before the sound starts
    try:
        s.courseuse.sound_files(s.shared_files(), s.HAND, s.CFG, s.KITX)
    except lib.QuestionChanged as e:
        return 'a shared route that the lead altered is refused; one that changes after the hand-over stops the scene before the sound hears it ("%s")' % e
    raise AssertionError('the sound session would get a route that the picture was not built on')


if failed:
    print('course share: FAILED: ' + ', '.join(failed))
    sys.exit(1)
print('ok course_share')
