"""The two cleaners of S2, from captured motion (people kit).

The delivered pair were keyed by hand. Here they are taken out of this shot
and the same two men are placed again on the same two spots of the crown,
each with a recorded action: the worker is down in a low crouch at the
second roof station through all of the played part (frames 57 to 126), back
bent, both soles flat, reaching down with the cloth to one side and then the
other; the other stands by, then goes down on one knee across the downbeat
of bar four (frame 71) and stays down.
"""
import os
from math import cos, pi, sin

import bpy
import numpy as np

import figures  # noqa: E402
import people  # noqa: E402

# One plain literal: the record of the people of this shot. Spots are scene
# coordinates [x, y, face_x, face_y]; "ground" is the crown skin under them.
# "start" is the frame on which a role's recorded action begins.
PEOPLE = {
    "library": os.path.join(os.environ['C2V_ASSETS'], 'mocap'),
    "seed": 30,
    "ground": 6.584,
    "collection": "PEOPLE",
    "outfits": [
        {"shirt": [0.62, 0.548, 0.428], "trousers": [0.033, 0.034, 0.051], "long": 0},
        {"shirt": [0.345, 0.455, 0.235], "trousers": [0.191, 0.162, 0.105], "long": 0}
    ],
    "roles": [
        {"id": "worker", "count": 1, "tags": ["crouch"], "shots": ["S2"],
         "spots": [[-12.353, -32.534, -15.93, -41.87]],
         "speed": [0.8, 0.8], "height": [1.75, 1.75], "start": 41},
        {"id": "other", "count": 1, "tags": ["kneel"], "shots": ["S2"],
         "spots": [[-13.970, -36.755, -20.26, -44.53]],
         "speed": [0.85, 0.85], "height": [1.79, 1.79], "start": 52}
    ]
}


def _take_out(scene):
    """The hand-keyed pair and the close-up hand leave this shot. The folded
    wipe on the trunk in the foreground is a copy of theirs and stays."""
    n = 0
    for o in scene.objects:
        if not o.name.startswith(('CREW_', 'TOUCH_')):
            continue
        top = o
        while top.parent:
            top = top.parent
        if top.name.startswith('S2_'):
            continue
        o.hide_render = True
        o.hide_viewport = True
        n += 1
    return n


def _rag(name, seed):
    """A wad of the same muslin, gripped in the working hand."""
    rng = np.random.default_rng(seed)
    n, m = 14, 9
    verts, faces = [], []
    for i in range(m + 1):
        th = pi * i / m
        for j in range(n):
            ph = 2 * pi * j / n
            r = .050 * (1. + .26 * sin(3. * ph + 1.3 * i) + .16 * rng.normal())
            verts.append((1.1 * r * sin(th) * cos(ph), 1.45 * r * sin(th) * sin(ph) - .03,
                          .75 * r * cos(th)))
    for i in range(m):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for p in mesh.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.get('CREW_Rag')
    if mat:
        mesh.materials.append(mat)
    return bpy.data.objects.new(name, mesh)


def place(scene):
    frame = scene.frame_current
    hidden = _take_out(scene)
    figures.remove(people.people_of(scene))
    made = []
    for role in PEOPLE['roles']:
        # The kit starts a one-shot action up to a second before the frame
        # it is given, by its seeded draw: give it that much back.
        draw = np.random.RandomState(int(PEOPLE['seed']))
        draw.uniform(*role['height'])
        start = int(role['start']) + int(draw.randint(0, 24))
        rep = people.add(dict(PEOPLE, roles=[role]), shot='S2',
                         frame_start=start, frame_end=scene.frame_end)
        made += rep['figures']
    arms = people.people_of(scene)
    col = bpy.data.collections[PEOPLE['collection']]
    for arm in arms:
        hand = 'hand.L' if arm.get('people_action') == 'kneel_b' else 'hand.R'
        rag = _rag(arm.name + '_Cloth', 7 + len(arm.name))
        col.objects.link(rag)
        figures.hold(rag, arm, hand, position=(0., 0., -.01))
        body = next(o for o in figures.parts(arm) if o.type == 'MESH' and o is not rag)
        figures.light_like([rag], body)
    scene.frame_set(frame)
    print('S2 PEOPLE hidden %d set parts; placed %s' % (
        hidden, [(a.name, a.get('people_action'), a.get('people_start'),
                  a.get('people_cloth')) for a in arms]))
    return arms
