# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What grows and lies on the ground (kit/flora/under.py), on a CPU and without a render.

1. Every kind: three levels of detail, each within its triangle budget and lighter than the one before; the same
   call gives the same objects (one mesh per level, linked to no scene); the same seed gives the same shape in
   another Blender, another seed another shape; nothing made floats above its origin, and what stands is rooted
   below it. A flattened plant is lower than the standing one. The recipes name where they are from.
2. On a test height field with a slope, a hollow and a line where things pass: a floor and two communities are
   put down. Every instance stands on the ground within the stated tolerance; the instance each point shows is
   the one its index names (read back from the evaluated scene, not from the module); levels of detail follow
   the distance from the camera's path; plants on the pass exist only flattened or not at all; the triangles and
   instances per square metre stay within a budget; a second run gives the same points. Ivy stays on its post;
   standing water lies in the hollow and below its rim.
3. The saved file, opened with scripts off and without the kit: the same instances are there, nothing in it is
   a driver, a handler, a script node, a text or a linked library, every picture is packed, and the materials
   still carry the named wet value."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

script = str(tree / 'tests' / 'more' / '_under_scene.py')
k = kit()
NEED = ['turf', 'seedgrass', 'tussock', 'bracken', 'deadbracken', 'fern', 'heather', 'bilberry', 'bramble', 'bush', 'umbel', 'nettle', 'dock',
        'rush', 'moss', 'seedling_conifer', 'seedling_broadleaf', 'branch', 'log', 'stump', 'pebble', 'stone', 'boulder', 'litter_birch',
        'litter_oak', 'litter_beech', 'litter_maple', 'needles', 'cone_spruce', 'cone_pine', 'twig', 'root',
        'sward', 'brackenbed', 'stalks']
LIES = ('litter', 'needles', 'cone', 'twig', 'pebble', 'stone', 'boulder', 'branch', 'log', 'root', 'deadbracken', 'moss', 'stump')


def run(mode, tag, src=None):
    out = root / tag
    out.mkdir(exist_ok=True)
    blend(script, k, mode, out, src=src)
    return json.loads((out / (mode + '.json')).read_text())


# ---------------------------------------------------------------- 1. the kinds
a, b = run('make', 'a'), run('make', 'b')
assert set(NEED) <= set(a['_kinds']), sorted(set(NEED) - set(a['_kinds']))
assert a['_places'] == sorted(['bank', 'broadleaf', 'conifer', 'ditch', 'heath', 'meadow', 'moor', 'roadside', 'verge']) == a['_floors'], (a['_places'], a['_floors'])
assert all(n > 60 for n in a['_from'].values()), a['_from']
worst, over = 0.0, []
for kind in NEED:
    r = a[kind]
    assert r['tris'] == r['counted'], (kind, r['tris'], r['counted'])
    over += [(kind, r['tris'], r['budget'])] if any(t > m for t, m in zip(r['tris'], r['budget'])) else []
    assert r['tris'][0] > r['tris'][1] > r['tris'][2] > 0, (kind, r['tris'])
    assert r['same'] and r['meshes'] == 3 and r['linked'] == 0, (kind, r)
    assert r['hash'] == b[kind]['hash'] and r['hash'] != r['other'], (kind, 'not the same in a second Blender, or the seed does nothing')
    assert r['low'] <= 0.012, (kind, 'floats', r['low'])
    assert r['low'] >= -max(0.12, 0.45 * r['size_m'][2]) - 0.05, (kind, 'sunk', r['low'], r['size_m'])
    if not kind.startswith(LIES):
        assert r['low'] <= -0.02, (kind, 'a plant must be rooted below its origin', r['low'])
        assert 0.5 * r['range'][0] <= r['size_m'][2] <= 1.3 * r['range'][1], (kind, r['size_m'], r['range'])
    worst = max(worst, max(t / m for t, m in zip(r['tris'], r['budget'])))
assert not over, ('over their triangle budget', over)
assert a['_trodden'][1] < 0.45 * a['_trodden'][0], a['_trodden']
assert a['_wet'] and all(abs(v - 0.7) < 1e-6 for v in a['_wet']), a['_wet']
print('kinds: %d made, three levels each, fullest budget used to %.0f %%, same in a second Blender; flattened grass %.2f m of %.2f m'
      % (len(NEED), 100 * worst, a['_trodden'][1], a['_trodden'][0]))

# ---------------------------------------------------------------- 2. on a height field
p, p2 = run('place', 'p'), run('place', 'p2')
assert 0 < p['tolerance'] <= 0.03, p['tolerance']
assert p['hash'] == p2['hash'], 'two runs put the plants in different places'
assert p['faces'][1] > p['faces'][0], p['faces']
assert abs(p['wet'] - 0.6) < 1e-6 and p['principled'] == 1 and p['masks'] == ['bare', 'moss'], (p['wet'], p['principled'], p['masks'])
assert p['wet_word'] == ['soil', None, 'leaf'], p['wet_word']    # the word a wet treatment looks for: only on what was made wet
total = 0
for r in p['fields']:
    assert r['dev'] <= p['tolerance'], (r['layer'], 'stands %.3f m off the ground' % r['dev'])
    assert r['missing'] == 0 and r['wrong'] == 0 and r['instances'] == r['n'], r
    assert r['per_lod'] == r['stored'], r
    assert r['lod_near'] in (-1, 0), (r['layer'], 'no full detail next to the camera', r)
    total += r['n']
far = [r for r in p['fields'] if r['lod_far'] >= 0 and r['layer'] in ('needles', 'twigs', 'cones', 'moss', 'turf')]
assert far and all(r['lod_far'] >= 1 for r in far), far
grass = {r['layer']: r for r in p['fields']}
assert grass['hair grass']['on_pass'] < 0.05 * grass['hair grass']['n'] and grass['turf']['on_pass'] > 0, (grass['hair grass'], grass['turf'])
t = grass['turf']                                    # what grows where things pass is the flattened kind, and only there
assert t['flat_on'] >= 0.98 * t['on_pass'] and t['flat_off'] <= 0.02 * t['n'], t
c = p['cost']
assert c['instances_per_m2'] < 120 and c['tris_per_m2'] < 150000, c
assert p['meshes'] < p['source_objects'] + len(p['fields']) + 12, (p['meshes'], p['meshes_all'], p['source_objects'], len(p['fields']))
assert sum(sum(o) for o in p['own']) > 0, p['own']
assert 0.188 < p['ivy']['rmin'] and p['ivy']['rmax'] < 0.2 + 0.2 and 0.8 < p['ivy']['top'] < 2.4 and p['ivy']['tris'] > 500, p['ivy']
w = p['water']
# water stands in the dips, not on the humps: shallow, its rim under the ground, its bed well below the mean ground
assert w['area'] > 0.5 and 0.02 < w['over'] < 0.25 and w['under'] < 0.0 and w['bed'] < w['ground'] - 0.1, w
q = p['piece']
# one ground with a course: the paving keeps its faces and its material, the floor fills the land only and cuts only its own
# faces, no plant stands on the road, the water there is the course's, and beyond the small plants a mass stands in for them
assert q['slots'][0] == 'paving' and q['paving_faces'] == 480 and q['road_keeps'] and q['land_floor'] and q['polys'] > 1600, q
assert q['water'] and q['on_road'] == 0 and q['plants'] > 100 and q['far'] and sum(q['far'][0]) > 0, q
print("a course's piece: the paving keeps its %d faces and its material, the floor fills the land, %d plants and none on the road, no water of its own"
      % (q['paving_faces'], q['plants']))
print('placed: %d instances in %d layers, worst %.3f m off the ground (tolerance %.2f), %.0f instances and %.0f triangles per m2, every index names its instance'
      % (total, len(p['fields']), max(r['dev'] for r in p['fields']), p['tolerance'], c['instances_per_m2'], c['tris_per_m2']))

# ---------------------------------------------------------------- 3. the saved file, scripts off, no kit
o = run('open', 'p', src=str(root / 'p' / 'under.blend'))
assert o['fields'] and all(v[0] == v[1] > 0 for v in o['fields'].values()), o['fields']
assert o['drivers'] == 0 and o['texts'] == 0 and o['handlers'] == 0 and o['script_nodes'] == 0 and o['libraries'] == 0, o
assert o['unpacked'] == [] and o['images'] > 3, (o['unpacked'], o['images'])
assert not o['missing_wet'], o['missing_wet']
assert o['wet_nodes'] >= 3 and 'under_mask' in o['attributes'] and 'under_mix' in o['attributes'] and o['ivy'] > 300, o
print('saved file: %d fields with their instances, %d pictures packed, no driver, handler, script, text or library' % (len(o['fields']), o['images']))
