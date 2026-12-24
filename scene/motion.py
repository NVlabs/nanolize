"""motion.py: the motion pass `mo1` of "Rain stage" (one shot, S1, 960 frames; the camera rides the simulated mount)."""
import math
import os
import re
import sys
import time

import bpy
import numpy as np

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit")
HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (KIT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

UNIT = 0.02            # metres a slack thing is displaced by a shape key value of 1
KEY_EVERY = 8          # one key every 8 steps of the data: 60 keys a second for things that swing 4 to 9 times a second
MAX_VERTS = 40000      # a mesh larger than this is not a lead

# What is slack in the cabin and how it answers. Places are in the car's frame (x forward, y left, z up, metres).
#   find   the objects of one bundle: they share one field of displacement, so a tie stays on its loom
#   hang   (z held, z free): held at and above the first height, free to swing at and below the second
#   span   axis along which it is held at both ends (the ends of the bundle's own box)
#   hz, zeta   how often it swings a second by itself and how fast that dies (wire bundles and webbing are lossy)
#   rates  the same along the car's x, y, z, as multiples of hz: no two directions swing at one rate
#   gain   how much of the response it shows along the car's x, y, z (a strap bolted flat to a door cannot leave it)
#   reach  the most it can go, metres (its slack)
#   free   (axis, sign): the only way it can go along that axis (the door card or the dash face is on the other side)
SLACK = (
    # a bundle clipped under the dash's lower edge, its run across the car: the sagging run swings fore and aft about
    # its clips like a pendulum (slowest, widest), along itself only as far as its slack and its hanging connectors
    # allow, and up and down least and fastest
    dict(name="the loom under the dash", find=r"^DASH_(loom|connectors|tie_\d+)$", hang=(0.665, 0.515),
         hz=4.2, rates=(1.0, 1.15, 1.6), zeta=0.17, gain=(1.0, 0.5, 0.35), reach=0.016),
    dict(name="the trip meter's lead", find=r"^DASH_trip_lead$", span=2,
         hz=7.3, rates=(1.0, 1.0, 1.4), zeta=0.20, gain=(0.35, 1.0, 0.0), reach=0.006, free=(0, -1)),
    dict(name="the left door pull", find=r"^SHELL_door_pull_L$", span=0,
         hz=6.1, rates=(1.0, 1.0, 1.3), zeta=0.22, gain=(0.0, 0.7, 1.0), reach=0.007, free=(1, -1)),
    dict(name="the right door pull", find=r"^SHELL_door_pull_R$", span=0,
         hz=6.7, rates=(1.0, 1.0, 1.3), zeta=0.22, gain=(0.0, 0.7, 1.0), reach=0.007, free=(1, 1)),
)


# ------------------------------------------------------------------------------------------------ the data
def _out():
    try:
        import base
        return os.path.dirname(os.path.abspath(base.__file__))
    except Exception:
        return HERE


def _data():
    """(the data, the shot S1 in it); raises where there is none."""
    import channels
    out = _out()
    folder = next((f for f in (os.path.join(out, 'data'), os.path.join(HERE, 'data'), os.path.join(os.path.dirname(out), 'data'),
                               os.path.join(os.path.dirname(HERE), 'data')) if os.path.isfile(os.path.join(f, 'channels.npz'))), None)
    if folder is None:
        raise RuntimeError("no data folder")
    D = channels.load(folder)
    try:
        me = channels.shot(out, 'S1')
    except Exception:
        me = dict(before=0, fps=24.0, frames=960)
    return D, me


def _respond(a, rate, hz, zeta):
    """Where a mass on a spring and a damper stands against what carries it, when the carrier accelerates by `a`
    (m/s2, one number a step): x'' = -w2 x - 2 zeta w x' - a. The speed first, then the place with the new speed. It
    starts where the first tenth of a second holds it, so frame 1 is in the middle of the run."""
    w = 2.0 * math.pi * hz
    w2, c, dt = w * w, 2.0 * zeta * w, 1.0 / rate
    k = max(1, min(len(a), int(rate * 0.1)))
    x, v = -float(np.mean(a[:k])) / w2, 0.0
    out = np.empty(len(a))
    for i, ai in enumerate(a.tolist()):
        out[i] = x
        v += (-w2 * x - c * v - ai) * dt
        x += v * dt
    return out


# ------------------------------------------------------------------------------------------------ the scene
def _rig():
    """(RIG_car, the names nobody but the data may move: the rig, what carries it, the cameras)."""
    car = bpy.data.objects.get("RIG_car")
    bound = set()
    try:
        import json
        with open(os.path.join(_out(), 'contracts.json')) as f:
            con = json.load(f)
        blocks = [con.get('data') or {}] + [s.get('data') for s in con.get('shots', []) if isinstance(s.get('data'), dict)]
        for b in blocks:
            for ch in b.get('channels', []):
                if ch.get('to'):
                    bound.add(str(ch['to']).split(':')[0])
            for r in b.get('rides', []):
                if r.get('object'):
                    bound.add(str(r['object']))
    except Exception:
        pass
    for o in bpy.data.objects:
        if o.name.startswith("RIG_") or o.type == 'CAMERA':
            bound.add(o.name)
    carriers = set()
    for n in list(bound):
        o = bpy.data.objects.get(n)
        p = o.parent if o is not None else None
        while p is not None:
            carriers.add(p.name)
            p = p.parent
    return car, bound | carriers


def _animated(idb):
    ad = getattr(idb, 'animation_data', None)
    return bool(ad is not None and (ad.action is not None or len(ad.drivers) or len(getattr(ad, 'nla_tracks', ()))))


def _why_not(o, car, keep_off):

    if o is None or o.type != 'MESH' or o.hide_render:
        return 'absent'
    if o.name in keep_off:
        return 'rig'
    if len(o.data.vertices) == 0 or len(o.data.vertices) > MAX_VERTS:
        return 'size'
    if len(o.constraints) or _animated(o) or _animated(o.data) or (o.data.shape_keys is not None and _animated(o.data.shape_keys)):
        return 'moves'
    if any(m.type not in ('BEVEL', 'SUBSURF', 'SOLIDIFY', 'EDGE_SPLIT', 'WEIGHTED_NORMAL', 'TRIANGULATE') for m in o.modifiers):
        return 'moves'                                      # hooks, nodes, waves: its builder moves or makes it
    p, on_car = o.parent, False
    while p is not None:
        if p == car:
            on_car = True
        elif p.name in keep_off:
            return 'rig'                                    # it hangs on a thing of the data: it follows that
        elif _animated(p) or len(p.constraints):
            return 'moves'
        p = p.parent
    if not on_car:
        return 'absent'
    for c in o.children_recursive:                          # it carries nothing that is the data's or already moves
        if c.name in keep_off:
            return 'rig'
        if _animated(c):
            return 'moves'
    return ''


def _write(owner, path, index, frames32, values):
    """One curve of plain keys, straight lines between them (the kit's own writer: no Python call per key)."""
    import channels
    fc = channels._curve(owner, path, index)
    channels._write(fc, frames32, values)
    return fc


def _car_points(o, car):
    """(the mesh's points in its own space, the same in the car's frame, the 3x3 that takes the first to the second)."""
    M = car.matrix_world.inverted() @ o.matrix_world
    co = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
    o.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3).astype(np.float64)
    R = np.array(M.to_3x3())
    return co, co @ R.T + np.array(M.translation), R


def _weight(spec, p, lo, hi):
    """How much of the bundle's swing a point at p (car frame) takes: 0 where it is held, 1 where it is free."""
    if 'hang' in spec:
        held, free = spec['hang']
        t = np.clip((held - p[..., 2]) / max(1e-6, held - free), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    ax = spec.get('span', 0)
    t = np.clip((p[..., ax] - lo[ax]) / max(1e-6, hi[ax] - lo[ax]), 0.0, 1.0)
    return np.sin(math.pi * t) ** 2


def slack():
    """The slack things of the cabin answer the run (see the head of the file)."""
    from mathutils import Matrix
    t_start = time.time()
    car, keep_off = _rig()
    if car is None:
        print("MOTION cabin slack: no RIG_car in the scene, nothing done")
        return 0
    bpy.context.view_layer.update()
    D, me = _data()
    acc = np.asarray(D['seat_acc'], dtype=np.float64)       # right, forward, up
    rate = float(D.rate)
    a_car = (acc[:, 1], -acc[:, 0], acc[:, 2])              # along the car's x (forward), y (left), z (up)
    idx = np.arange(0, len(acc), KEY_EVERY)
    if idx[-1] != len(acc) - 1:
        idx = np.append(idx, len(acc) - 1)
    frames32 = (1.0 + (D.t0 + idx / rate) * float(me.get('fps', 24.0)) - float(me.get('before', 0))).astype(np.float32)
    total = 0
    for k, spec in enumerate(SLACK):
        try:
            rx = re.compile(spec['find'])
            why = {o.name: _why_not(o, car, keep_off) for o in bpy.data.objects if rx.match(o.name)}
            objs = [bpy.data.objects[n] for n, w in sorted(why.items()) if not w]
            taken = sorted(n for n, w in why.items() if w in ('moves', 'rig'))
            if taken or not objs:                                   # a bundle moves as one or not at all: no tie leaves its loom
                print("MOTION cabin slack: %s: %s, left as it is" % (spec['name'], ("%s move(s) already" % ", ".join(taken[:3])) if taken else "not in this set"))
                continue
            pts = {o.name: _car_points(o, car) for o in objs}
            lo = np.min([p[1].min(axis=0) for p in pts.values()], axis=0)
            hi = np.max([p[1].max(axis=0) for p in pts.values()], axis=0)
            # the bundle's answer along the car's three axes, in metres, within its reach
            disp, reach = [], float(spec['reach'])
            for ax in range(3):
                g = float(spec['gain'][ax])
                if g <= 0.0:
                    disp.append(None)
                    continue
                x = g * _respond(a_car[ax], rate, spec['hz'] * spec.get('rates', (1.0, 1.0, 1.37))[ax], spec['zeta'])
                x = reach * np.tanh(x / reach)
                if spec.get('free') and spec['free'][0] == ax:      # a wall on one side: it lies against it and leaves it one way only
                    x = np.maximum(x * spec['free'][1], 0.0) * spec['free'][1]
                disp.append(x[idx])
            n_bend = n_ride = 0
            for o in objs:
                co, cp, R = pts[o.name]
                w = _weight(spec, cp, lo, hi)
                small = max(o.dimensions) < 0.09 and float(w.max() - w.min()) < 0.35
                if small:                                           # a tie, a plug: it rides where the bundle is at its middle
                    wm = float(_weight(spec, cp.mean(axis=0), lo, hi))
                    if wm < 0.02:
                        continue
                    par = (o.parent.matrix_world @ o.matrix_parent_inverse) if o.parent is not None else Matrix.Identity(4)
                    A = np.linalg.inv(np.array((car.matrix_world.inverted() @ par).to_3x3()))
                    d = np.zeros((len(idx), 3))
                    for ax in range(3):
                        if disp[ax] is not None:
                            d += wm * disp[ax][:, None] * A[:, ax][None, :]
                    for i in range(3):
                        if np.abs(d[:, i]).max() > 1e-7:
                            _write(o, 'delta_location', i, frames32, d[:, i])
                    n_ride += 1
                    continue
                if float(w.max()) < 0.02:
                    continue
                if o.data.users > 1:
                    o.data = o.data.copy()
                if o.data.shape_keys is None:
                    o.shape_key_add(name="Basis", from_mix=False)
                Rinv = np.linalg.inv(R)
                for ax in range(3):
                    if disp[ax] is None:
                        continue
                    kb = o.shape_key_add(name="MO1_%s" % "xyz"[ax], from_mix=False)
                    kb.slider_min, kb.slider_max = -10.0, 10.0
                    kb.data.foreach_set('co', (co + UNIT * w[:, None] * Rinv[:, ax][None, :]).astype(np.float32).ravel())
                    kb.value = 0.0
                    _write(kb, 'value', -1, frames32, np.clip(disp[ax] / UNIT, -10.0, 10.0))
                o.data.update()
                n_bend += 1
            total += n_bend + n_ride
            far = [0.0 if d is None else 1000.0 * float(np.abs(d).max()) for d in disp]
            print("MOTION cabin slack: %s: %d bend, %d ride with them; %.1f swings a second, from the data's seat_acc: up to "
                  "%.1f mm fore and aft, %.1f mm sideways, %.1f mm up and down" % (spec['name'], n_bend, n_ride, spec['hz'], far[0], far[1], far[2]))
        except Exception as e:
            print("MOTION cabin slack: %s failed and was left (%s: %s)" % (spec.get('name', k), type(e).__name__, e))
    print("MOTION cabin slack: %d objects answer the run, %d keys a curve, %.1f s" % (total, len(idx), time.time() - t_start))
    return total


# ------------------------------------------------------------------------------------------------ the pass
def apply():
    """Make the set that is in the scene move."""
    for kind in (slack,):
        try:
            kind()
        except Exception as e:
            print("MOTION %s failed and was left out (%s: %s)" % (kind.__name__, type(e).__name__, e))
