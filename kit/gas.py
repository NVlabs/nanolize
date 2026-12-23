import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

VERSION = 1                      # part of every cache key: raise it when the same call would give another result
PREVIEW_RES = 72                 # voxels on the longest side of the box with preview=True
TAG = 'GAS'
DONE = 'done.json'               # written last: a cache entry without it does not exist for anybody


# ------------------------------------------------------------------ plumbing
def _say(what, t0, **kw):
    print('%s %s: %s (%.1f s)' % (TAG, what, ', '.join('%s %s' % (k, v) for k, v in kw.items()), time.time() - t0), flush=True)


def _store_roots(own):
    # Optional immutable cache for precomputed volumes.
    p = os.environ.get('C2V_SIMSTORE')
    return [os.path.abspath(p)] if p and os.path.isdir(p) and os.path.abspath(p) != own else []


def _cache_root(cache=None):
    """<folder of the calling build>/simcache: next to build.py (overridden by C2V_SIMCACHE), where bakes go."""
    if cache:
        return os.path.abspath(cache)
    if os.environ.get('C2V_SIMCACHE'):
        return os.path.abspath(os.environ['C2V_SIMCACHE'])
    main = sys.modules.get('__main__')
    f = getattr(main, '__file__', None)
    if f and os.path.isfile(f):
        return os.path.join(os.path.dirname(os.path.abspath(f)), 'simcache')
    if bpy.data.filepath:
        return os.path.join(os.path.dirname(bpy.data.filepath), 'simcache')
    return os.path.join(os.getcwd(), 'simcache')


def _threads(threads=None):
    if threads:
        return int(threads)
    if os.environ.get('GAS_THREADS'):
        return int(os.environ['GAS_THREADS'])
    try:
        n = len(os.sched_getaffinity(0))
    except Exception:
        n = os.cpu_count() or 8
    return max(4, min(24, n))


def _r(v, n=5):
    if isinstance(v, (list, tuple)):
        return [_r(x, n) for x in v]
    if isinstance(v, float):
        return round(v, n)
    return v


def _is_animated(ob):
    while ob is not None:
        if ob.animation_data is not None and (ob.animation_data.action is not None or len(ob.animation_data.drivers)):
            return True
        if len(ob.constraints):
            return True
        ob = ob.parent
    return False


def _matrices(objs, frames):
    """World matrices of some objects at every frame of `frames`; the scene is only stepped if one of them moves."""
    sc = bpy.context.scene
    moving = [o for o in objs if _is_animated(o)]
    out = {o.name: None for o in objs}
    if not moving:
        bpy.context.view_layer.update()
        for o in objs:
            out[o.name] = [np.array(o.matrix_world)] * len(frames)
        return out
    keep = sc.frame_current
    for o in objs:
        out[o.name] = []
    for f in frames:
        sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
        for o in objs:
            out[o.name].append(np.array(o.matrix_world))
    sc.frame_set(keep)
    return out


def _mesh_arrays(ob):
    """An object's mesh after its modifiers, in its own coordinates: verts (n, 3), triangles (m, 3)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', t)
    bpy.data.meshes.remove(me)
    return v.reshape(-1, 3), t.reshape(-1, 3)


# ------------------------------------------------------------------ sources
def _source(shape, at, direction, speed, **kw):
    d = dict(shape=shape, at=at, direction=tuple(float(c) for c in direction), speed=float(speed))
    d.update(kw)
    return d


def nozzle(at, diameter, speed, direction=(0, 0, -1), fuel=1.0, smoke=0.25, heat=1.0, start=None, ramp=.4, stop=None,
           spread=0.0, flicker=.15, inherit=1.0, core=1.5):
    """A fast jet of burning gas out of a round nozzle: a rocket engine, an afterburner, a torch, a flare stack.

    at          the centre of the nozzle exit: a point (x, y, z), or an object (its origin; the jet then moves and
                turns with it, and `direction` is in the object's own axes)
    diameter    of the exit, metres. It should be at least 3 voxels wide: the GAS line says how many it was
    speed       of the gas as it leaves, m/s. Use the speed of the VISIBLE turbulent plume, 40 to 150 for a rocket
                at the pad or a jet engine's afterburner, 8 to 30 for a torch or flare; a real exhaust is ten times
                as fast, and its supersonic core is a straight column that a simulation cannot hold: see column()
    direction   where the gas goes (unit length is not needed)
    fuel        richness. 1: a full luminous flame about 15 to 25 diameters long. .4: lean, short. 2: rich and sooty
    smoke       soot that leaves with the gas (0 to 1). A clean engine 0 to .1, kerosene .2 to .4, a dirty burn 1
    heat        how hot the gas is next to the air (1: it wants to rise once the jet has slowed; 0: it does not)
    start, stop frames at which the jet lights and dies (None: the whole range); ramp: seconds to full strength
    spread      0: the gas leaves straight. .2: it leaves with a fifth of its speed sideways at random (a ragged burn)
    flicker     how much the richness wavers from frame to frame (0 to .5)
    inherit     share of the nozzle's own motion that the gas keeps (1 for anything that flies)
    """
    return _source('disc', at, direction, speed, size=(float(diameter), float(diameter)), fuel=fuel, smoke=smoke, heat=heat,
                   start=start, ramp=ramp, stop=stop, spread=spread, flicker=flicker, inherit=inherit, core=float(core),
                   kind='BOTH' if smoke > 0 else 'FIRE')


def opening(at, size, speed, direction=(1, 0, 0), smoke=1.0, heat=1.0, fuel=0.0, start=None, ramp=.5, stop=None, spread=.15,
            flicker=.25, inherit=1.0, core=1.0):
    """Gas driven out of a rectangular opening: the exhaust cloud out of a flame trench, steam out of a vent, the
    smoke of a blast out of a doorway, a burst pipe, a volcano's vent. It leaves as a jet, slows, rolls up and rises.

    at          centre of the opening (a point, or an object as for nozzle)
    size        (width, height) of the opening in metres; the width lies level when the direction is level
    speed       m/s at the opening (a trench under a rocket 30 to 80, a steam vent 5 to 20, a blast 50 to 200 for
                a few frames: give `stop`)
    smoke       how dense the gas is (1: you cannot see through a metre of it at the opening)
    heat        1: hot, it rises as soon as it has slowed (steam, exhaust). 0: it stays low and spreads (cold fog, dust)
    fuel        above 0 it burns as it comes out (a fireball: .5 to 1.5)
    """
    return _source('rect', at, direction, speed, size=(float(size[0]), float(size[1])), fuel=fuel, smoke=smoke, heat=heat,
                   start=start, ramp=ramp, stop=stop, spread=spread, flicker=flicker, inherit=inherit, core=float(core),
                   kind='BOTH' if fuel > 0 else 'SMOKE')


def source(at, radius, speed=0.0, direction=(0, 0, 1), smoke=1.0, heat=1.0, fuel=0.0, start=None, ramp=1.0, stop=None,
           spread=.3, flicker=.3, inherit=.3, mesh=None):
    """Slow smoke, steam or dust from a place: a chimney, a cooling tower, a fire on the ground, a smouldering heap,
    dust kicked up. With `fuel` it is a fire that burns where it stands (a pool fire, a burning wreck).

    at          centre of the source (a point, or an object as for nozzle)
    radius      of the source, metres (a ball; with `mesh=obj` the gas comes from that object's whole surface instead)
    speed       m/s with which it leaves along `direction` (a chimney 2 to 8, a kettle 1, a fire 0)
    heat        1 to 2: it rises in a column and bends with the wind. .2: it creeps and hangs. Dust: 0
    """
    d = _source('ball', at, direction, speed, size=(float(radius) * 2, float(radius) * 2), fuel=fuel, smoke=smoke, heat=heat,
                start=start, ramp=ramp, stop=stop, spread=spread, flicker=flicker, inherit=inherit,
                kind=('BOTH' if smoke > 0 else 'FIRE') if fuel > 0 else 'SMOKE')
    if mesh is not None:
        d['shape'], d['at'] = 'mesh', mesh
    return d


def _envelope(src, f, fps):
    """0..1: how strongly a source runs at frame f (start, ramp, stop)."""
    a = 1.0
    if src.get('start') is not None:
        r = max(1e-6, src.get('ramp', 0.0) * fps)
        a = min(a, max(0.0, (f - src['start']) / r)) if src.get('ramp', 0) > 0 else (1.0 if f >= src['start'] else 0.0)
    if src.get('stop') is not None:
        a = min(a, max(0.0, min(1.0, (src['stop'] - f) / max(1.0, .15 * fps))))
    return a


def _flick(seed, f, amount):
    if amount <= 0:
        return 1.0
    x = math.sin(f * 1.931 + seed * 12.7) * .5 + math.sin(f * .737 + seed * 5.1) * .35 + math.sin(f * 3.417 + seed * 1.3) * .15
    return max(.1, 1.0 + amount * x)


# ------------------------------------------------------------------ simulate
def simulate(name, box, sources, obstacles=(), frames=None, warm=0, res=160, preview=None, look='kerosene', wind=(0, 0, 0),
             follow=None, floor=True, buoyancy=1.0, swirl=.4, fade=0.0, burn=1.0, soot=1.0, detail=0, slow=1.0,
             hold=False, threads=None, cache=None, collection=None, seed=0, quiet=False):
    """Simulate gas in a box and put the result in the scene, one Volume object per frame (children of an empty
    called `name`, which is returned). The second time the same call is made, the frames come from the cache.

    name        of the empty and the prefix of everything it makes
    box         ((x0, y0, z0), (x1, y1, z1)): the part of the world in which gas can be. Gas that reaches a side is
                gone (the GAS line says how much was lost). Keep it as small as the shot allows: cost goes with its volume
    sources     a list of nozzle(...), opening(...), source(...)
    obstacles   scene mesh objects the gas cannot pass (deck, deflector, trench walls, tower, ground shapes). They are
                read as they are when this is called, with their modifiers; an animated one moves in the simulation.
                A wall must be at least two voxels thick to hold the gas
    frames      (first, last) frame of the shot that the gas is seen in (None: the scene's range)
    warm        frames simulated before `first` and not kept: a fire that already burns when the shot begins
    res         voxels along the longest side of the box. 96: a background fire. 160: a full-frame cloud or jet in
                1080p. 224 to 288: a hero close-up in 4K. Time and memory go up eightfold when it doubles
    preview     True (or env GAS_PREVIEW=1): bake at 72 voxels in about a minute to see whether the gas goes where it
                should; the look is soft and the motion slower in detail. False: `res`. Bake the final at least once
                in your session, so that the lock finds it in the cache instead of baking it in its own minutes
    look        a name for material() ('kerosene', 'steam', ...), a material, or a dict of material() arguments
    wind        (x, y, z) m/s of the air, steady. The gas drifts and bends with it
    follow      an object the box travels with (a rocket, a plane, a car): `box` and the points of the sources are
                then in THAT object's own coordinates, and the frames are parented to it. Right when the camera
                follows the body and the gas should stay sharp behind it for a long way. Leave it None (a box that
                stands in the world) when the gas stays behind and hangs where it was made: a launch cloud, a trail
                that the camera watches from the ground, a chimney
    floor       True: the bottom of the box is solid ground. False: gas falls out of it (a plume in the sky)
    buoyancy    how strongly hot gas rises. 1: a fire in still air. .1 to .3: a jet that must not grow rising tongues
                in its first second. 2 to 3: a mushrooming fireball
    swirl       small eddies put back in (0 to 1.5). 0: smooth, laminar. .4: gas. 1: boiling, ragged
    fade        seconds in which smoke thins to about a third by itself (0: it only thins by mixing). Steam .5 to 3
                (it evaporates), smoke and exhaust 0 or 10 and more
    burn        speed of burning. 1: default. .5: fuel burns late, long lazy flames. 2: short hard flames
    soot        smoke made by burning fuel (0: a clean flame. 1: default. 3: an oil fire)
    detail      1 or 2: adds finer swirls on a grid twice (three times) as fine after the simulation (Mantaflow's
                noise pass): sharper edges for about three (ten) times the bake time and file size
    slow        2: the shot is in slow motion at half speed (a high-speed camera); the gas moves half as fast
    hold        True: the last frame stays after `last` (False: the gas is gone after it)
    threads     of the bake's own Blender (None: the machine's free cores, at most 24; env GAS_THREADS)
    Returns the empty; `empty['gas']` is a dict with the key, the folder, seconds, MB and what was measured."""
    t0 = time.time()
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    f0, f1 = (sc.frame_start, sc.frame_end) if frames is None else (int(frames[0]), int(frames[1]))
    if preview is None:
        preview = os.environ.get('GAS_PREVIEW', '') not in ('', '0')
    if preview:
        res = PREVIEW_RES if preview is True else int(preview)
        detail = 0
    b0 = np.array(box[0], float)
    b1 = np.array(box[1], float)
    if not (b1 > b0).all():
        raise ValueError('gas.simulate: box must be ((x0, y0, z0), (x1, y1, z1)) with every second number larger')
    wind = np.array(wind, float)
    sim_frames = list(range(f0 - int(warm), f1 + 1))
    n = len(sim_frames)
    span = (n - 1) / fps / slow
    # A steady wind is simulated in the air's own frame: there the air stands still and everything else moves the
    # other way. The box must then also hold where the gas was blown from.
    shift = [wind * ((f - sim_frames[0]) / fps / slow) for f in sim_frames]
    d0 = np.minimum(b0, b0 - wind * span)
    d1 = np.maximum(b1, b1 - wind * span)
    dx = float((d1 - d0).max() / res)
    # ---- what the sources and obstacles are, frame by frame, in the frame of the simulation
    objs = [s['at'] for s in sources if isinstance(s['at'], bpy.types.Object)] + list(obstacles) + ([follow] if follow is not None else [])
    mats = _matrices(objs, sim_frames) if objs else {}
    inv = [np.linalg.inv(m) for m in mats[follow.name]] if follow is not None else None

    def local(m, i):                      # a world matrix at frame index i -> the simulation's frame
        if inv is not None:
            m = inv[i] @ m
        m = m.copy()
        m[:3, 3] -= shift[i]
        return m

    spec = dict(version=VERSION, fps=_r(fps), frames=[sim_frames[0], f1], keep_from=f0, res=int(res), dx=_r(dx), box=_r([d0.tolist(), d1.tolist()]),
                view=_r([b0.tolist(), b1.tolist()]), wind=_r(wind.tolist()), floor=bool(floor), buoyancy=_r(float(buoyancy)),
                swirl=_r(float(swirl)), fade=_r(float(fade)), burn=_r(float(burn)), soot=_r(float(soot)), detail=int(detail),
                slow=_r(float(slow)), seed=int(seed), follow=follow is not None, sources=[], obstacles=[])
    arrays = {}
    for k, s in enumerate(sources):
        e = {q: s[q] for q in ('shape', 'size', 'fuel', 'smoke', 'heat', 'spread', 'kind', 'core') if q in s}
        dirv = np.array(s['direction'], float)
        dirv = dirv / max(1e-9, np.linalg.norm(dirv))
        at = s['at']
        if isinstance(at, bpy.types.Object):
            ms = mats[at.name]
        else:
            m = np.eye(4)
            m[:3, 3] = np.array(at, float)
            ms = [(mats[follow.name][i] @ m) if follow is not None else m for i in range(n)]     # a point is in the box's coordinates
        if s['shape'] == 'mesh':
            v, t = _mesh_arrays(at)
            arrays['sv%d' % k], arrays['st%d' % k] = v, t
        loc = [local(m, i) for i, m in enumerate(ms)]
        pos = np.array([m[:3, 3] for m in loc])
        vel_body = np.gradient(pos + np.array(shift), axis=0) * fps * slow if n > 1 else np.zeros((1, 3))   # true motion, without the wind's shift
        keys = []
        for i, f in enumerate(sim_frames):
            env = _envelope(s, f, fps)
            fl = _flick(seed + k, f, s.get('flicker', 0.0))
            dw = loc[i][:3, :3] @ dirv
            dw = dw / max(1e-9, np.linalg.norm(dw))
            v = dw * s['speed'] * (.35 + .65 * env) + vel_body[i] * s.get('inherit', 1.0) - wind
            keys.append(_r([env, env * fl, v[0] / slow, v[1] / slow, v[2] / slow, dw[0], dw[1], dw[2]], 4))
        e['mats'] = _r([m.ravel().tolist() for m in loc], 4) if any(not np.allclose(loc[0], m, atol=1e-5) for m in loc) else _r([loc[0].ravel().tolist()], 4)
        e['keys'] = keys
        spec['sources'].append(e)
    for k, ob in enumerate(obstacles):
        v, t = _mesh_arrays(ob)
        arrays['ov%d' % k], arrays['ot%d' % k] = v, t
        loc = [local(m, i) for i, m in enumerate(mats[ob.name])]
        moving = any(not np.allclose(loc[0], m, atol=1e-5) for m in loc)
        spec['obstacles'].append(dict(mats=_r([m.ravel().tolist() for m in (loc if moving else loc[:1])], 4),
                                      geo=hashlib.sha1(v.round(4).tobytes() + t.tobytes()).hexdigest()[:16]))
    for k in range(len(sources)):
        if 'sv%d' % k in arrays:
            spec['sources'][k]['geo'] = hashlib.sha1(arrays['sv%d' % k].round(4).tobytes() + arrays['st%d' % k].tobytes()).hexdigest()[:16]
    key = hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:20]
    root = _cache_root(cache)
    folder, where = os.path.join(root, key), 'own'
    for st in _store_roots(root):
        if os.path.isfile(os.path.join(st, key, DONE)):
            folder, where = os.path.join(st, key), 'store'
            break
    else:
        if not os.path.isfile(os.path.join(folder, DONE)):
            _bake_in_child(spec, arrays, root, key, _threads(threads), name)
            where = 'baked'
    cached = where != 'baked'
    meta = json.load(open(os.path.join(folder, DONE)))
    # ---- into the scene
    mat = look if isinstance(look, bpy.types.Material) else material(**look) if isinstance(look, dict) else material(look, name=name + '_' + str(look))
    col = collection if collection is not None else sc.collection
    root_ob = bpy.data.objects.new(name, None)
    root_ob.empty_display_size = float((b1 - b0).max()) * .05
    col.objects.link(root_ob)
    if follow is not None:
        root_ob.parent = follow
    half = np.array([.5, .5, .5]) * meta['dx']
    made = 0
    for fr in meta['frames']:
        f = fr['frame']
        p = os.path.join(folder, fr['file'])
        if not fr['voxels']:
            continue
        v = bpy.data.volumes.new('%s_%04d' % (name, f))
        v.filepath = p
        v['gas_key'] = key
        v['gas_file'] = fr['file']
        v.materials.append(mat)
        ob = bpy.data.objects.new('%s_%04d' % (name, f), v)
        col.objects.link(ob)
        ob.parent = root_ob
        ob.location = (np.array(meta['box'][0]) + half + np.array(fr['shift'])).tolist()
        last = f == f1
        for prop in ('hide_render', 'hide_viewport'):
            for fk, val in ((f - 1, True), (f, False), (f + 1, True)):
                if last and hold and fk == f + 1:
                    continue
                setattr(ob, prop, val)
                ob.keyframe_insert(prop, frame=fk)
        _constant(ob)
        made += 1
    sc.frame_set(sc.frame_current)
    # light smoke (steam, exhaust) is white only with light bounced inside it; soot needs none. Never lowered here.
    bright = float(mat.get('gas_bright', .4))
    want = 8 if bright > .5 else 4 if bright > .15 else 2
    raised = sc.cycles.volume_bounces < want
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, want)
    info = dict(key=key, folder=folder, cached=cached, where=where, res=meta['res'], dx=meta['dx'], frames=[f0, f1], mb=meta['mb'], bake_s=meta['bake_s'],
                convert_s=meta['convert_s'], threads=meta['threads'], lost=meta['lost'], reach=meta['reach'], narrow=meta['narrow'],
                fastest=meta.get('fastest', 0.0), bounces=want)
    root_ob['gas'] = info
    if not quiet:
        kw = {'frames': '%d..%d (%d with gas)' % (f0, f1, made), 'grid': '%d x %d x %d voxels of %.3g m' % (*meta['grid'], meta['dx']),
              'in the file': '%.0f MB (%.2f MB a frame)' % (meta['mb'], meta['mb'] / max(1, made)),
              'gas reaches': '%.1f m sideways, %.1f m up' % (meta['reach'][0], meta['reach'][1]),
              'fastest gas': '%.0f m/s' % meta.get('fastest', 0.0), 'lost through the box': '%d%%' % round(100 * meta['lost'])}
        if not meta.get('fastest', 0.0):
            kw.pop('fastest gas')                  # not measured (with detail= the speed grid is not the picture's grid)
        if meta['narrow'] < 3:
            kw['WARNING'] = 'the narrowest source is %.1f voxels wide: raise res or shrink the box' % meta['narrow']
        if meta['lost'] > .25:
            kw['NOTE'] = 'much gas left the box: if a cut edge shows in the picture, enlarge the box on that side'
        if raised:
            kw['volume bounces'] = 'raised to %d for this smoke (filmlook.haze sets them to 0: call it before, or with bounces=%d)' % (want, want)
        kw['bake'] = '%.0f s with %d threads%s' % (meta['bake_s'] + meta['convert_s'], meta['threads'], '' if where == 'baked' else ' (when it was baked)')
        print('%s %s %s %s %.0f s %.0f MB%s | %s' % (TAG, name, key, where, time.time() - t0, meta['mb'], ' PREVIEW' if preview else '',
                                                  ', '.join('%s %s' % kv for kv in kw.items())), flush=True)
    return root_ob


def _constant(ob):
    ad = ob.animation_data
    if ad is None or ad.action is None:
        return
    act = ad.action
    fcs = []
    try:
        fcs = list(act.fcurves)
    except Exception:
        pass
    if not fcs:                                          # layered actions
        for layer in getattr(act, 'layers', []):
            for strip in layer.strips:
                for bag in getattr(strip, 'channelbags', []):
                    fcs.extend(bag.fcurves)
    for fc in fcs:
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT'


def _bake_in_child(spec, arrays, root, key, threads, name):
    os.makedirs(root, exist_ok=True)
    folder = os.path.join(root, key)
    lock = folder + '.lock'
    t = time.time()
    while True:                                          # another build may be baking the same thing: wait for it
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            if os.path.isfile(os.path.join(folder, DONE)):
                return
            try:
                stale = time.time() - os.path.getmtime(lock) > 3600 * 3
            except OSError:
                stale = False
            if stale:
                try:
                    os.replace(lock, lock + '.stale')
                except OSError:
                    pass
            if time.time() - t > 3600 * 3:
                raise RuntimeError('gas.simulate %s: waited three hours for another bake of %s' % (name, key))
            time.sleep(3)
    tmp = folder + '.tmp%d' % os.getpid()
    try:
        if os.path.isfile(os.path.join(folder, DONE)):
            return
        os.makedirs(tmp, exist_ok=True)
        # Match the original solver thread count for known bakes.
        table = os.path.join(os.path.dirname(__file__), '..', 'reference', 'gas-threads.json')
        with open(table) as stream:
            threads = json.load(stream).get(key, threads)
        spec = dict(spec, threads=threads)
        with open(os.path.join(tmp, 'spec.json'), 'w') as fh:
            json.dump(spec, fh)
        np.savez(os.path.join(tmp, 'geo.npz'), **arrays)
        cmd = [bpy.app.binary_path, '-b', '--factory-startup', '-t', str(threads), '--python-exit-code', '1', '-P', os.path.abspath(__file__),
               '--', '--gas-bake', tmp]
        print('%s simulate %s: baking %d frames at %d voxels with %d threads (log: %s) ...' % (TAG, name, spec['frames'][1] - spec['frames'][0] + 1, spec['res'], threads, os.path.join(folder, 'bake.log')), flush=True)
        with open(os.path.join(tmp, 'bake.log'), 'w') as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
        if rc != 0 or not os.path.isfile(os.path.join(tmp, DONE)):
            tail = ''.join(open(os.path.join(tmp, 'bake.log'), errors='replace').readlines()[-25:])
            bad = folder + '.failed'
            if os.path.isdir(bad):
                shutil.rmtree(bad, ignore_errors=True)
            os.replace(tmp, bad)
            raise RuntimeError('gas.simulate %s: the bake failed (rc %s). Its log (%s/bake.log) ends:\n%s' % (name, rc, bad, tail))
        shutil.rmtree(os.path.join(tmp, 'raw'), ignore_errors=True)
        try:
            os.replace(tmp, folder)                      # atomic: a reader sees the whole folder or none
        except OSError:
            if not os.path.isfile(os.path.join(folder, DONE)):
                raise
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        try:
            os.unlink(lock)
        except OSError:
            pass


# ------------------------------------------------------------------ the bake (runs in a Blender of its own)
def _obj(name, verts, tris):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, t)) for t in tris])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _prism(name, pts, depth):
    """A closed prism: the polygon `pts` (x, y) pulled from z = 0 to z = depth."""
    n = len(pts)
    v = [(x, y, 0.0) for x, y in pts] + [(x, y, depth) for x, y in pts] + [(0, 0, 0.0), (0, 0, depth)]
    t = []
    for i in range(n):
        j = (i + 1) % n
        t += [(i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j)]
    return _obj(name, v, t)


def _ball(name, r):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _key_matrices(ob, mats, first):
    """Give an object its world matrix at every frame (linear keys on location, rotation and scale)."""
    ob.rotation_mode = 'QUATERNION'
    prev = None
    for i, m in enumerate(mats):
        loc, rot, scl = Matrix(np.array(m).reshape(4, 4).tolist()).decompose()
        if prev is not None and prev.dot(rot) < 0:
            rot.negate()
        prev = rot.copy()
        ob.location, ob.rotation_quaternion, ob.scale = loc, rot, scl
        if len(mats) > 1:
            for p in ('location', 'rotation_quaternion', 'scale'):
                ob.keyframe_insert(p, frame=first + i)
    if len(mats) > 1:
        ad = ob.animation_data
        for fc in _fcurves(ad.action):
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _fcurves(act):
    try:
        fcs = list(act.fcurves)
        if fcs:
            return fcs
    except Exception:
        pass
    out = []
    for layer in getattr(act, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out.extend(bag.fcurves)
    return out


# One unit of flow velocity in Blender's fluid settings is one metre a second (measured: tests/more/kits_gas.py holds it).
def _bake(folder):
    import openvdb
    t0 = time.time()
    spec = json.load(open(os.path.join(folder, 'spec.json')))
    geo = np.load(os.path.join(folder, 'geo.npz'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = int(round(spec['fps']))
    sc.render.fps_base = sc.render.fps / spec['fps']
    fa, fb = spec['frames']
    n = fb - fa + 1
    sc.frame_start, sc.frame_end = 1, n
    d0, d1 = np.array(spec['box'][0]), np.array(spec['box'][1])
    dx = spec['dx']
    size = d1 - d0
    # ---- domain
    c = (d0 + d1) / 2
    h = size / 2
    v = [(sx * h[0], sy * h[1], sz * h[2]) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    t = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    dom = _obj('DOM', v, t)
    dom.location = c.tolist()
    m = dom.modifiers.new('Fluid', 'FLUID')
    m.fluid_type = 'DOMAIN'
    d = m.domain_settings
    d.domain_type = 'GAS'
    d.resolution_max = int(spec['res'])
    d.cache_type = 'ALL'
    d.cache_data_format = 'OPENVDB'
    d.openvdb_cache_compress_type = 'BLOSC'
    d.openvdb_data_depth = '16'
    raw = os.path.join(folder, 'raw')
    os.makedirs(raw, exist_ok=True)
    d.cache_directory = raw
    d.cache_frame_start, d.cache_frame_end = 1, n
    d.time_scale = 1.0 / spec['slow']
    d.use_adaptive_timesteps = True
    d.cfl_condition = 4.0
    d.timesteps_min, d.timesteps_max = 1, 24
    b = spec['buoyancy']
    d.alpha = .3 * b                                     # smoke is carried by its heat far more than by being "light"
    d.beta = 1.0 * b
    d.vorticity = min(1.0, spec['swirl'] * .12)
    d.use_dissolve_smoke = spec['fade'] > 0
    if spec['fade'] > 0:
        d.dissolve_speed = max(1, int(round(spec['fade'] * spec['fps'] * spec['slow'])))
        d.use_dissolve_smoke_log = True                  # thin smoke fades as slowly as thick smoke (a share of it each frame)
    d.burning_rate = min(4.0, max(.01, .75 * spec['burn']))
    d.flame_smoke = min(8.0, spec['soot'])
    d.flame_vorticity = min(1.0, spec['swirl'] * .25)
    d.flame_ignition = 1.5
    d.flame_max_temp = 3.0
    for side in ('front', 'back', 'left', 'right', 'top'):
        setattr(d, 'use_collision_border_' + side, False)
    d.use_collision_border_bottom = bool(spec['floor'])
    if spec['detail'] > 0:
        d.use_noise = True
        d.noise_scale = 1 + int(spec['detail'])
        d.noise_strength = 1.0 + .5 * spec['swirl']
        d.noise_pos_scale = 2.0
        d.noise_time_anim = .1
    # ---- sources
    narrow = 99.0
    for k, s in enumerate(spec['sources']):
        w, hgt = s['size']
        depth = max(3.0 * dx, s.get('core', 1.5) * min(w, hgt))
        if s['shape'] == 'disc':
            ob = _prism('SRC%d' % k, [(math.cos(a) * w / 2, math.sin(a) * w / 2) for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)], depth)
        elif s['shape'] == 'rect':
            ob = _prism('SRC%d' % k, [(-w / 2, -hgt / 2), (w / 2, -hgt / 2), (w / 2, hgt / 2), (-w / 2, hgt / 2)], depth)
        elif s['shape'] == 'ball':
            ob = _ball('SRC%d' % k, w / 2)
        else:
            ob = _obj('SRC%d' % k, geo['sv%d' % k], geo['st%d' % k])
        if s['shape'] != 'mesh':
            narrow = min(narrow, min(w, hgt) / dx)
        mats = [np.array(mm).reshape(4, 4) for mm in s['mats']]
        if s['shape'] in ('disc', 'rect'):
            # the prism's own z axis is turned into the direction of flow (taken from the first frame's direction)
            outm = []
            for i, mm in enumerate(mats):
                dw = np.array(s['keys'][min(i, len(s['keys']) - 1)][5:8])
                z = dw / max(1e-9, np.linalg.norm(dw))
                up = np.array([0, 0, 1.0]) if abs(z[2]) < .95 else np.array([0, 1.0, 0])
                x = np.cross(up, z)
                x /= np.linalg.norm(x)
                y = np.cross(z, x)
                r = np.eye(4)
                r[:3, 0], r[:3, 1], r[:3, 2], r[:3, 3] = x, y, z, mm[:3, 3]
                outm.append(r)
            mats = outm
        _key_matrices(ob, mats, 1)
        fm = ob.modifiers.new('Fluid', 'FLUID')
        fm.fluid_type = 'FLOW'
        f = fm.flow_settings
        f.flow_type = s['kind']
        f.flow_behavior = 'INFLOW'
        f.flow_source = 'MESH'
        f.surface_distance = .5
        f.volume_density = 1.0
        f.use_absolute = True
        f.subframes = 2 if len(mats) > 1 else 0
        f.use_initial_velocity = True
        f.velocity_factor = 0.0
        f.velocity_normal = 0.0
        f.velocity_random = 0.0
        f.smoke_color = (1, 1, 1)
        for i, kk in enumerate(s['keys']):
            env, envf, vx, vy, vz = kk[:5]
            sp = math.sqrt(vx * vx + vy * vy + vz * vz)
            f.density = max(0.0, s['smoke'] * env)
            f.fuel_amount = max(0.0, s['fuel'] * envf)
            f.temperature = s['heat'] * (1.0 if s['fuel'] > 0 else 1.0)
            f.velocity_coord = (vx, vy, vz)
            f.velocity_random = s['spread'] * sp
            f.use_inflow = env > 0
            for p in ('density', 'fuel_amount', 'temperature', 'velocity_coord', 'velocity_random', 'use_inflow'):
                f.keyframe_insert(p, frame=1 + i)
    # ---- obstacles
    for k, o in enumerate(spec['obstacles']):
        ob = _obj('OBS%d' % k, geo['ov%d' % k], geo['ot%d' % k])
        _key_matrices(ob, [np.array(mm).reshape(4, 4) for mm in o['mats']], 1)
        em = ob.modifiers.new('Fluid', 'FLUID')
        em.fluid_type = 'EFFECTOR'
        e = em.effector_settings
        e.effector_type = 'COLLISION'
        e.surface_distance = .01
        e.use_plane_init = False
        e.subframes = 2 if len(o['mats']) > 1 else 0
    bpy.context.view_layer.objects.active = dom
    bpy.context.view_layer.update()
    with bpy.context.temp_override(object=dom, active_object=dom, selected_objects=[dom]):
        r = bpy.ops.fluid.bake_all()
    bake_s = time.time() - t0
    print('GASBAKE baked', r, '%.1f s' % bake_s, flush=True)
    # ---- keep what a picture needs: density, flame and temperature, cut to the box, as half floats
    t1 = time.time()
    use_noise = spec['detail'] > 0
    sub = 'noise' if use_noise else 'data'
    pre = 'fluid_noise_' if use_noise else 'fluid_data_'
    k = 1 + int(spec['detail']) if use_noise else 1
    vox = dx / k
    v0, v1 = np.array(spec['view'][0]), np.array(spec['view'][1])
    wind = np.array(spec['wind'])
    frames = []
    total = lost_sum = fastest = 0.0
    reach = [0.0, 0.0]
    mb = 0.0
    grid = [int(round(sv / vox)) for sv in size]
    src0 = np.array([np.array(s['mats'][0]).reshape(4, 4)[:3, 3] for s in spec['sources']]).mean(axis=0) if spec['sources'] else c
    for i in range(n):
        f = fa + i
        if f < spec['keep_from']:
            continue
        p = os.path.join(raw, sub, '%s%04d.vdb' % (pre, i + 1))
        out = dict(frame=f, file='f_%04d.vdb' % f, voxels=0, shift=(wind * (i / spec['fps'] / spec['slow'])).tolist())
        frames.append(out)
        if not os.path.isfile(p):
            continue
        names = [g.name for g in openvdb.readAllGridMetadata(p)]
        got = {}
        for want, cands in (('density', ('density_noise', 'density')), ('flame', ('flame_noise', 'flame')), ('temperature', ('temperature_noise', 'temperature', 'heat'))):
            for cn in cands:
                if cn in names:
                    got[want] = openvdb.read(p, cn)
                    break
        if 'density' not in got and 'flame' not in got:
            continue
        lo = np.array([10 ** 9] * 3)
        hi = np.array([-10 ** 9] * 3)
        for g in got.values():
            if g.activeVoxelCount():
                bb = g.evalActiveVoxelBoundingBox()
                lo = np.minimum(lo, bb[0])
                hi = np.maximum(hi, bb[1])
        if (hi < lo).any():
            continue
        lo = np.maximum(lo, 0)
        hi = np.minimum(hi, np.array(grid) - 1)
        if (hi < lo).any():
            continue
        shape = [int(hi[a] - lo[a] + 1) for a in range(3)]
        arr = {}
        for nm, g in got.items():
            a = np.zeros(shape, np.float32)
            g.copyToArray(a, ijk=tuple(int(x) for x in lo))
            arr[nm] = a
        dn = arr.get('density')
        fl = arr.get('flame')
        pv = os.path.join(raw, 'data', 'fluid_data_%04d.vdb' % (i + 1))
        if dn is not None and not use_noise and os.path.isfile(pv):
            try:
                vg = openvdb.read(pv, 'velocity')
                va = np.zeros(shape + [3], np.float32)
                vg.copyToArray(va, ijk=tuple(int(x) for x in lo))
                sp = np.sqrt((va * va).sum(axis=3))[(dn > .05) | ((fl > .05) if fl is not None else False)]
                if sp.size:
                    fastest = max(fastest, float(np.percentile(sp, 99)) * dx * 2.5)      # cells per solver time -> m/s
            except Exception as ex:
                print('GASBAKE velocity not read:', ex)
        # the part of the simulated box that the shot's box covers at this frame (the wind's shift)
        sh = np.array(out['shift'])
        cl = np.ceil((v0 - sh - d0) / vox - lo - 1e-6).astype(int)
        ch = np.floor((v1 - sh - d0) / vox - lo + 1e-6).astype(int)
        if dn is not None:
            tot = float(dn.sum())
            for a in arr.values():
                for ax in range(3):
                    sl = [slice(None)] * 3
                    if cl[ax] > 0:
                        sl[ax] = slice(0, int(cl[ax]))
                        a[tuple(sl)] = 0
                    if ch[ax] < a.shape[ax]:
                        sl[ax] = slice(max(0, int(ch[ax])), None)
                        a[tuple(sl)] = 0
            # gas within two voxels of an open side is about to leave the box
            edge = 0.0
            for ax in range(3):
                for side in (0, 1):
                    if ax == 2 and side == 0 and spec['floor']:
                        continue
                    lim = (2 - lo[ax]) if side == 0 else (grid[ax] - 3 - lo[ax])
                    sl = [slice(None)] * 3
                    sl[ax] = slice(0, max(0, int(lim) + 1)) if side == 0 else slice(max(0, int(lim)), None)
                    edge += float(dn[tuple(sl)].sum())
            total += tot
            lost_sum += min(tot, edge)
            dn[dn < .004] = 0
            nz = np.argwhere(dn > .02)
            if len(nz):
                wlo = d0 + (nz.min(axis=0) + lo) * vox + sh
                whi = d0 + (nz.max(axis=0) + lo + 1) * vox + sh
                s0 = src0 + sh
                reach[0] = max(reach[0], float(max(abs(wlo[0] - s0[0]), abs(whi[0] - s0[0]), abs(wlo[1] - s0[1]), abs(whi[1] - s0[1]))))
                reach[1] = max(reach[1], float(whi[2] - s0[2]))
        if fl is not None:
            fl[fl < .01] = 0
        if 'temperature' in arr:
            tp = arr['temperature']
            tp[tp < .02] = 0
            if dn is not None:
                tp[(dn <= 0) & ((fl <= 0) if fl is not None else True)] = 0
        grids = []
        nvox = 0
        for nm, a in arr.items():
            if not a.any():
                continue
            g = openvdb.FloatGrid()
            g.copyFromArray(a, ijk=tuple(int(x) for x in lo), tolerance=0.0)
            g.transform = openvdb.createLinearTransform(voxelSize=vox)
            g.gridClass = openvdb.GridClass.FOG_VOLUME
            g.name = nm
            g.saveFloatAsHalf = True
            try:
                g.prune()
            except Exception:
                pass
            nvox += g.activeVoxelCount()
            grids.append(g)
        if not grids:
            continue
        q = os.path.join(folder, out['file'])
        openvdb.write(q + '.tmp', grids=grids)
        os.replace(q + '.tmp', q)
        out['voxels'] = int(nvox)
        out['mb'] = os.path.getsize(q) / 1e6
        mb += out['mb']
    # The parent renames <key>.tmp<pid> to <key> after a successful bake.
    # Derived passes need the same source ID for cold bakes and the input store.
    key = os.path.basename(folder).split('.tmp', 1)[0]
    meta = dict(key=key, version=VERSION, res=spec['res'], dx=vox, grid=grid, box=spec['box'], frames=frames, mb=mb, bake_s=bake_s,
                convert_s=time.time() - t1, threads=spec.get('threads', 0), lost=(lost_sum / total) if total > 0 else 0.0, reach=reach,
                narrow=narrow, detail=spec['detail'], fastest=fastest)
    meta['files'] = [dict(name=fr['file'], size=os.path.getsize(os.path.join(folder, fr['file']))) for fr in frames if fr['voxels']]
    meta['params'] = spec
    meta['kit'] = 'gas %d' % VERSION
    shutil.rmtree(raw, ignore_errors=True)               # the solver's own cache is not kept
    with open(os.path.join(folder, DONE + '.tmp'), 'w') as fh:
        json.dump(meta, fh)
    os.replace(os.path.join(folder, DONE + '.tmp'), os.path.join(folder, DONE))
    print('GASBAKE done %.1f s bake, %.1f s convert, %.1f MB' % (bake_s, meta['convert_s'], mb), flush=True)


# ------------------------------------------------------------------ looks
LOOKS = {
    # color, density, anisotropy: the smoke (what is left when nothing burns). emission: how bright a thick flame is,
    # in units of the scene's white (a sunlit white wall is about 1). t_lo, t_hi: Kelvin at the edge of the flame and
    # in its heart. flame_gamma: above 1 the bright heart is smaller. flame_density: soot inside the flame, per metre
    # (how soon the flame is opaque and as bright as `emission`). glow: hot smoke that still shines.
    'kerosene': dict(color=(.05, .045, .04), density=6.0, anisotropy=.3, emission=60.0, t_lo=800.0, t_hi=3400.0, flame_gamma=1.5, flame_density=.4, glow=.3),
    'exhaust':  dict(color=(.93, .91, .87), density=10.0, anisotropy=.5, emission=60.0, t_lo=800.0, t_hi=3400.0, flame_gamma=1.5, flame_density=.4, glow=.3),
    'hydrogen': dict(color=(.92, .94, .96), density=.8, anisotropy=.6, emission=6.0, t_lo=2400.0, t_hi=3000.0, flame_gamma=1.0, flame_density=.06, glow=0.0,
                     edge=(.50, .66, 1.0), heart=(.86, .93, 1.0)),
    'solid':    dict(color=(.80, .78, .75), density=10.0, anisotropy=.5, emission=90.0, t_lo=2000.0, t_hi=3600.0, flame_gamma=1.1, flame_density=2.0, glow=.5,
                     edge=(1.0, .55, .16), heart=(1.0, .9, .72)),
    'fireball': dict(color=(.035, .03, .028), density=10.0, anisotropy=.2, emission=22.0, t_lo=1000.0, t_hi=2500.0, flame_gamma=1.6, flame_density=2.5, glow=.8,
                     edge=(1.0, .26, .03), heart=(1.0, .66, .26)),
    'steam':    dict(color=(.94, .95, .96), density=4.0, anisotropy=.6, emission=0.0, glow=0.0),
    'grey':     dict(color=(.40, .40, .42), density=5.0, anisotropy=.3, emission=0.0, glow=0.0),
    'brown':    dict(color=(.28, .21, .15), density=6.0, anisotropy=.25, emission=0.0, glow=0.0),
    'black':    dict(color=(.025, .025, .025), density=9.0, anisotropy=.15, emission=0.0, glow=0.0),
    'dust':     dict(color=(.55, .47, .37), density=2.0, anisotropy=.2, emission=0.0, glow=0.0),
}


def material(look='kerosene', name=None, **kw):
    """The material that turns the simulated grids (density, flame, temperature) into a picture. `look` is one of
    LOOKS; every number of it can be overridden:

    color          of the smoke (what light it throws back). Soot .03 to .06, exhaust and steam .8 to .95, dust .5
    density        how thick the smoke is, per metre at the source. Halve it if the cloud is a solid lump with no
                   depth, double it if the background shows through where it should not
    anisotropy     0 dust, .3 smoke, .5 to .6 steam and mist: with the light behind it the edges glow
    emission       how bright a THICK flame is, in units of the scene's white (a sunlit white wall is about 1).
                   A rocket's or furnace's flame is 30 to 250: far beyond white, its heart blows out as on film
                   while its thin rim stays orange, and the glare of filmlook / lensfilm blooms it. A camp fire
                   at dusk 3 to 8, in daylight under 1
    t_lo, t_hi     Kelvin at the edge of the flame and in its heart (800 to 3400: kerosene). They set how much
                   brighter the heart is than the edge (fourth power), not the colour. Keep t_lo low enough that
                   the rim stays near scene white: a rim several times white loses its colour (pale peach)
    edge, heart    colour at the edge and in the heart, (r, g, b). Default orange (1, .20, .02) to pale yellow
                   (1, .85, .45); a pale blue pair for hydrogen and alcohol
    flame_gamma    above 1 the bright heart is smaller and more of the flame is orange
    flame_density  soot inside the flame, per metre: how soon the flame is opaque and as bright as `emission`.
                   .1 to .5 for a flame metres thick (above 1 it becomes one opaque pale lump with no heart);
                   10 to 30 for a torch or a camp fire; .05: a clear flame you see through (hydrogen, alcohol)
    glow           hot smoke near the flame that still shines dull red (0 to 1)
    Returns the material. The flame's brightness goes with the fourth power of its temperature, as it does, so its
    heart is hundreds of times brighter than its edge: expose for the scene and let the heart burn out."""
    p = dict(LOOKS[look] if look in LOOKS else LOOKS['grey'])
    if look not in LOOKS:
        print('%s material: no look %r, used grey. Looks: %s' % (TAG, look, ', '.join(LOOKS)))
    p.update(kw)
    mat = bpy.data.materials.new(name or 'gas_' + look)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new

    def math_(op, a, b=None, clamp=False):
        n = N('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def attr(nm):
        a = N('ShaderNodeAttribute')
        a.attribute_name = nm
        return a.outputs['Fac']

    out = N('ShaderNodeOutputMaterial')
    pv = N('ShaderNodeVolumePrincipled')
    dn = attr('density')
    pv.inputs['Color'].default_value = (*p['color'], 1)
    pv.inputs['Anisotropy'].default_value = p['anisotropy']
    pv.inputs['Blackbody Intensity'].default_value = 0.0
    L(math_('MULTIPLY', dn, p['density']), pv.inputs['Density'])
    shader = pv.outputs[0]
    if p.get('emission', 0) > 0:
        fl = math_('MINIMUM', attr('flame'), 1.0)
        tp = attr('temperature')
        heart = math_('POWER', fl, p.get('flame_gamma', 1.0))
        kelvin = math_('ADD', math_('MULTIPLY', heart, p['t_hi'] - p['t_lo']), p['t_lo'])
        # The colour runs from `edge` to `heart`. A black body's own colours at these temperatures are purer oranges
        # than film or a display shows: under AgX a bright pure orange turns salmon pink, so the kit's colours carry
        # more green, and the heart burns out to white through yellow as it does on film.
        bb = N('ShaderNodeMix')
        bb.data_type = 'RGBA'
        bb.inputs['A'].default_value = (*p.get('edge', (1.0, .20, .02)), 1)
        bb.inputs['B'].default_value = (*p.get('heart', (1.0, .85, .45)), 1)
        L(heart, bb.inputs['Factor'])
        sigma = math_('MULTIPLY', math_('MINIMUM', math_('MULTIPLY', fl, 2.0), 1.0), max(1e-4, p.get('flame_density', 1.0)))   # soot of the flame, 1/m
        # what a thick flame radiates goes with the fourth power of its temperature; a thin one is as much dimmer as it is thin
        rel = math_('DIVIDE', kelvin, p['t_hi'])
        e = math_('MULTIPLY', math_('MULTIPLY', math_('POWER', rel, 4.0), p['emission']), sigma)
        col = bb.outputs['Result']
        if p.get('glow', 0) > 0:
            hot = math_('MULTIPLY', math_('POWER', math_('MINIMUM', math_('MULTIPLY', tp, .4), 1.0), 3.0), math_('MINIMUM', dn, 1.0))
            g = math_('MULTIPLY', hot, p['glow'] * p['emission'] * .012)
            mix = N('ShaderNodeMix')
            mix.data_type = 'RGBA'
            mix.inputs['A'].default_value = (1.0, .30, .05, 1)
            L(bb.outputs['Result'], mix.inputs['B'])
            L(math_('MINIMUM', math_('MULTIPLY', fl, 8.0), 1.0), mix.inputs['Factor'])
            col = mix.outputs['Result']
            e = math_('ADD', e, g)
        L(col, pv.inputs['Emission Color'])
        L(e, pv.inputs['Emission Strength'])
        ab = N('ShaderNodeVolumeAbsorption')
        ab.inputs['Color'].default_value = (0, 0, 0, 1)
        L(sigma, ab.inputs['Density'])
        add = N('ShaderNodeAddShader')
        L(pv.outputs[0], add.inputs[0])
        L(ab.outputs[0], add.inputs[1])
        shader = add.outputs[0]
    L(shader, out.inputs['Volume'])
    mat['gas_look'] = look
    mat['gas_bright'] = float(max(p['color']))        # light smoke needs light bounced inside it (see simulate)
    return mat


# ------------------------------------------------------------------ shapes without simulation
def _frustum(name, r0, r1, length, collection=None, segs=28):
    """A closed frustum along its own -Z: radius r0 at z = 0, r1 at z = -length."""
    v = [(math.cos(a) * r0, math.sin(a) * r0, 0.0) for a in np.linspace(0, 2 * math.pi, segs, endpoint=False)]
    v += [(math.cos(a) * r1, math.sin(a) * r1, -length) for a in np.linspace(0, 2 * math.pi, segs, endpoint=False)]
    f = [(i, segs + i, segs + (i + 1) % segs, (i + 1) % segs) for i in range(segs)]      # normals outward: a volume is INSIDE a mesh
    f += [tuple(range(segs)), tuple(reversed(range(segs, 2 * segs)))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(name, me)
    (collection if collection is not None else bpy.context.scene.collection).objects.link(ob)
    return ob


def _place(ob, at, direction):
    d = Vector(direction).normalized()
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(d)
    if isinstance(at, bpy.types.Object):
        ob.parent = at
        ob.location = (0, 0, 0)
    else:
        ob.location = at


def _time_value(nt, per_second):
    """A value node that counts seconds times `per_second` (two keys, extended in a straight line: no driver)."""
    n = nt.nodes.new('ShaderNodeValue')
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    for f in (0, 1000):
        n.outputs[0].default_value = f / fps * per_second
        n.outputs[0].keyframe_insert('default_value', frame=f)
    for fc in _fcurves(nt.animation_data.action):
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    return n.outputs[0]


def _shape_nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new

    def m(op, a, b=None, clamp=False):
        n = N('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    sep = N('ShaderNodeSeparateXYZ')
    L(N('ShaderNodeTexCoord').outputs['Object'], sep.inputs[0])
    return nt, N, L, m, sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']


def column(name, at, direction=(0, 0, -1), length=40.0, diameter=3.7, brightness=40.0, taper=1.6, diamonds=4, edge=(1.0, .45, .10),
           heart=(1.0, .86, .62), flicker=.12, collection=None):
    """The straight bright core of a supersonic jet, as a shaped volume without simulation: a rocket's or a fighter's
    exhaust in its first lengths is far faster than sound, does not mix and does not billow: a clean luminous column
    that widens slowly, with brighter knots (shock diamonds) near the nozzle. Use it INSIDE a simulated jet (the
    simulation gives the ragged, rolling sheath and the far plume) or alone where the whole plume is such a column.

    at          centre of the nozzle exit: a point, or an object (the column is parented to it and moves with it)
    direction   of the flow (in the object's own axes if `at` is an object)
    length      metres until it has faded (8 to 15 nozzle diameters at the pad, 30 and more in thin air)
    diameter    at the nozzle; taper: how many times wider it is at its end
    brightness  through its middle, in units of the scene's white (30 to 80 blows out as on film)
    diamonds    how many brighter knots show near the nozzle (0: none, as for a big kerosene engine at sea level)
    Cost: a few kB, nothing to bake; render cost goes with the frame area it covers. Returns the object."""
    t0 = time.time()
    r0 = diameter / 2
    ob = _frustum(name, r0 * 1.25, r0 * taper * 1.25, length, collection)
    _place(ob, at, direction)
    mat = bpy.data.materials.new(name + '_vol')
    nt, N, L, m, x, y, z = _shape_nodes(mat)
    z01 = m('DIVIDE', m('MULTIPLY', z, -1.0), length, clamp=True)
    rz = m('MULTIPLY', m('ADD', 1.0, m('MULTIPLY', z01, taper - 1.0)), r0)
    q = m('DIVIDE', m('SQRT', m('ADD', m('MULTIPLY', x, x), m('MULTIPLY', y, y))), rz)
    prof = m('POWER', m('SUBTRACT', 1.0, m('MULTIPLY', q, q), clamp=True), 1.5)
    along = m('POWER', m('SUBTRACT', 1.0, z01, clamp=True), 1.3)
    e = m('MULTIPLY', m('MULTIPLY', prof, along), brightness / diameter)
    if diamonds > 0:
        knots = m('MULTIPLY', m('COSINE', m('MULTIPLY', z, 2 * math.pi / (1.3 * diameter))), m('POWER', m('SUBTRACT', 1.0, m('MULTIPLY', z01, length / (1.3 * diameter * diamonds)), clamp=True), 1.0))
        e = m('MULTIPLY', e, m('ADD', 1.0, m('MULTIPLY', knots, .55)))
    if flicker > 0:
        nz = N('ShaderNodeTexNoise')
        nz.noise_dimensions = '1D'
        L(_time_value(nt, 9.0), nz.inputs['W'])
        e = m('MULTIPLY', e, m('ADD', 1.0 - flicker, m('MULTIPLY', nz.outputs['Fac'], 2 * flicker)))
    mix = N('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*edge, 1)
    mix.inputs['B'].default_value = (*heart, 1)
    L(m('MULTIPLY', prof, along), mix.inputs['Factor'])
    em = N('ShaderNodeEmission')
    L(mix.outputs['Result'], em.inputs['Color'])
    L(e, em.inputs['Strength'])
    L(em.outputs[0], N('ShaderNodeOutputMaterial').inputs['Volume'])
    ob.data.materials.append(mat)
    _say('column %s' % name, t0, length='%.0f m' % length, diameter='%.1f m' % diameter, brightness=brightness, note='no simulation, nothing to bake')
    return ob


def fan(name, at, direction=(0, 0, -1), length=250.0, half_angle_deg=38.0, diameter=3.7, brightness=1.2, color=(.78, .86, 1.0),
        streaks=0.0, flow=200.0, heart=None, seed=0, collection=None):
    """An exhaust that opens into a fan, as a shaped volume without simulation. Two real cases:

    Near-vacuum (above about 60 km, in space): no air holds the jet together or makes it turbulent, so it opens at
    once into a wide, faint, perfectly smooth fan with no smoke and no flicker, brightest at the nozzle and thinner
    with the square of the distance. Defaults: streaks=0, pale blue, brightness about 1.
    High in the air (20 to 60 km, a first stage's last minute): the plume balloons to many times the body's width
    and is luminous and STREAKY along the flow, yellow-white in the middle and orange outside, with no rolling
    smoke. streaks=.6, color=(1, .45, .12), heart=(1, .85, .6), brightness 8 to 20, half_angle_deg 18 to 30.
    A simulation gives rolling, puffy smoke in both cases, which is wrong there.

    at              centre of the nozzle exit: a point, or an object (parented to it)
    direction       of the flow (in the object's own axes if `at` is an object)
    length          metres until it has faded to nothing (hundreds of metres to kilometres)
    half_angle_deg  how wide the fan opens
    brightness      next to the nozzle, in units of the scene's white
    color, heart    colour outside and (if given) in the middle
    streaks         0: smooth. .3 to .8: long bright and dark streaks along the flow that run outward
    flow            m/s with which the streaks run outward
    Cost: a few kB, nothing to bake. Returns the object."""
    t0 = time.time()
    tan = math.tan(math.radians(half_angle_deg))
    r1 = tan * length + diameter
    ob = _frustum(name, diameter * .6, r1, length, collection)
    _place(ob, at, direction)
    mat = bpy.data.materials.new(name + '_vol')
    nt, N, L, m, x, y, z = _shape_nodes(mat)
    zz = m('MAXIMUM', m('MULTIPLY', z, -1.0), 1e-3)
    r = m('SQRT', m('ADD', m('MULTIPLY', x, x), m('MULTIPLY', y, y)))
    width = m('ADD', m('MULTIPLY', zz, tan), diameter / 2)
    q = m('DIVIDE', r, width)
    prof = m('POWER', m('SUBTRACT', 1.0, m('MULTIPLY', q, q), clamp=True), 1.2 if streaks > 0 else 2.0)
    thin = m('POWER', m('DIVIDE', (diameter / 2) ** 2, m('MULTIPLY', width, width)), .5 if streaks > 0 else 1.0)   # air holds a plume together: it thins more slowly
    end = m('POWER', m('SUBTRACT', 1.0, m('DIVIDE', zz, length), clamp=True), 1.5)
    e = m('MULTIPLY', m('MULTIPLY', m('MULTIPLY', prof, thin), end), brightness / diameter * (2.0 if streaks > 0 else 6.0))
    fac = prof
    if streaks > 0:
        # coordinates that follow the flow: where a line from the nozzle goes (x/z, y/z) and how far along it, less time
        tv = _time_value(nt, flow)
        comb = N('ShaderNodeCombineXYZ')
        L(m('DIVIDE', x, m('MULTIPLY', width, .12)), comb.inputs[0])
        L(m('DIVIDE', y, m('MULTIPLY', width, .12)), comb.inputs[1])
        L(m('MULTIPLY', m('SUBTRACT', zz, tv), 1.0 / (14.0 * diameter)), comb.inputs[2])
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 1.0
        nz.inputs['Detail'].default_value = 5.0
        nz.inputs['Roughness'].default_value = .6
        mp = N('ShaderNodeMapping')
        mp.inputs['Location'].default_value = (seed * 7.3, seed * 3.1, 0)
        L(comb.outputs[0], mp.inputs[0])
        L(mp.outputs[0], nz.inputs['Vector'])
        st = m('POWER', m('MULTIPLY', m('SUBTRACT', nz.outputs['Fac'], .5 - .35 * (1 - streaks), clamp=True), 2.2, clamp=True), 1.6)
        e = m('MULTIPLY', e, m('ADD', 1.0 - streaks, m('MULTIPLY', st, 2.2 * streaks)))
        fac = m('MULTIPLY', prof, m('ADD', .35, m('MULTIPLY', st, .65)))
    em = N('ShaderNodeEmission')
    if heart is not None:
        mix = N('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.inputs['A'].default_value = (*color, 1)
        mix.inputs['B'].default_value = (*heart, 1)
        L(m('MULTIPLY', fac, m('ADD', .25, m('MULTIPLY', end, .75))), mix.inputs['Factor'])
        L(mix.outputs['Result'], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*color, 1)
    L(e, em.inputs['Strength'])
    L(em.outputs[0], N('ShaderNodeOutputMaterial').inputs['Volume'])
    ob.data.materials.append(mat)
    _say('fan %s' % name, t0, length='%.0f m' % length, opens='%.0f deg each side' % half_angle_deg, streaks=streaks, note='no simulation, nothing to bake')
    return ob


# ------------------------------------------------------------------ restore (after opening a saved file elsewhere)
_SCRATCH = []                    # this process's scratch folders (one per opened file at most)


def restore(quiet=False):
    """Make the gas frames of the opened file readable, or raise. Blender keeps packed volume files inside the
    .blend but reads a volume only from its path, so on a machine where that path does not exist the gas would
    render as nothing. For every volume whose file is missing this looks beside the .blend (simcache/<key>/<file>
    there or one folder up) and else writes the packed bytes to a scratch folder of this process (its pid is in
    the name; removed when the next file is restored and when the process ends). It is plain Python of the caller
    and works with the file's own scripts switched off; `afteropen.after_open()` calls it, and
    `cuda_setup.enable_cuda()` calls that, so every tool that renders gets it. A file without such volumes costs
    nothing. Raises RuntimeError if a volume can be given no data: a frame without its gas must not render."""
    t0 = time.time()
    vols = list(bpy.data.volumes)
    if _SCRATCH and not any(v.filepath and os.path.dirname(v.filepath) in _SCRATCH for v in vols):
        _cleanup()                                       # another file was opened: the last one's copies are not needed
    todo = [v for v in vols if v.filepath and not os.path.isfile(bpy.path.abspath(v.filepath))]
    if not todo:
        return 0
    here = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else None
    side, unpack, missing = [], [], []
    for v in todo:
        key, fn = v.get('gas_key'), v.get('gas_file')
        p = None
        if key and fn:
            here = here or os.getcwd()
            for cand in (os.path.join(here, 'simcache', key, fn), os.path.join(here, '..', 'simcache', key, fn),
                         os.path.join(here, 'cache', key, fn)):
                if os.path.isfile(cand) and (v.packed_file is None or os.path.getsize(cand) == v.packed_file.size):
                    p = os.path.abspath(cand)
                    break
        if p:
            v.filepath = p
            side.append(v)
        elif v.packed_file is not None:
            unpack.append(v)
        else:
            missing.append(v.name)
    if missing:
        raise RuntimeError('GAS restore: %d volumes have no file and no packed data (first: %s, path %s). The file was saved '
                           'without packing (build.py --save packs): these frames would render without their gas'
                           % (len(missing), missing[0], bpy.data.volumes[missing[0]].filepath))
    scratch = None
    if unpack:
        base = os.environ.get('C2V_GAS_TMP') or tempfile.gettempdir()
        need = sum(v.packed_file.size for v in unpack)
        _sweep(base)
        free = shutil.disk_usage(base).free
        if free < need + 256e6:
            raise RuntimeError('GAS restore: %s has %.0f MB free, the gas frames of %s need %.0f MB. Set C2V_GAS_TMP to a folder '
                               'with room' % (base, free / 1e6, os.path.basename(bpy.data.filepath), need / 1e6))
        scratch = tempfile.mkdtemp(prefix='c2v-gas-%d-' % os.getpid(), dir=base)
        if not _SCRATCH:
            import atexit
            atexit.register(_cleanup)
        _SCRATCH.append(scratch)
        for v in unpack:
            p = os.path.join(scratch, '%s_%s' % (v.get('gas_key') or 'x', v.get('gas_file') or (v.name + '.vdb')))
            with open(p + '.tmp', 'wb') as fh:
                fh.write(v.packed_file.data)
            os.replace(p + '.tmp', p)                    # nobody else reads this folder, and never a half-written file
            if os.path.getsize(p) != v.packed_file.size:
                raise RuntimeError('GAS restore: %s was written short (%d of %d bytes)' % (p, os.path.getsize(p), v.packed_file.size))
            v.filepath = p
    bad = []
    for v in side + unpack:                               # a volume that is there but holds nothing must not pass
        ok = False
        try:
            ok = bool(v.grids.load()) and len(v.grids) > 0
        except Exception:
            ok = False
        if not ok:
            bad.append(v.name)
    if bad:
        raise RuntimeError('GAS restore: %d volumes have a file but no grid loads from it (first: %s, %s)'
                           % (len(bad), bad[0], bpy.data.volumes[bad[0]].filepath))
    where = ' and '.join(x for x in (('%d beside the file' % len(side)) if side else '', ('%d from the packed bytes to %s (%.0f MB)'
                                     % (len(unpack), scratch, sum(v.packed_file.size for v in unpack) / 1e6)) if unpack else '') if x)
    print('%s restore: %d volumes, %s in %.1f s' % (TAG, len(todo), where, time.time() - t0), flush=True)
    return len(todo)


def check(raise_error=True):
    """Every volume of the open file has data: its file is there and a grid loads. Returns the names that have
    none (and raises, unless raise_error=False). For a shot check: a gas that silently renders as nothing."""
    bad = []
    for v in bpy.data.volumes:
        if not v.filepath:
            continue
        ok = os.path.isfile(bpy.path.abspath(v.filepath))
        if ok:
            try:
                ok = bool(v.grids.load()) and len(v.grids) > 0
            except Exception:
                ok = False
        if not ok:
            bad.append(v.name)
    try:
        have = bpy.context.scene.cycles.volume_bounces
        for ob in bpy.data.objects:
            g = ob.get('gas')
            if g is not None and int(g.get('bounces', 0)) > have:
                print('%s check: WARNING %s wants %d volume bounces and the scene has %d: light smoke renders grey and flat '
                      '(something set them after simulate, filmlook.haze does)' % (TAG, ob.name, int(g.get('bounces', 0)), have), flush=True)
    except Exception:
        pass
    if bad and raise_error:
        raise RuntimeError('GAS check: %d volumes have no data (first: %s). Call gas.restore() after opening the file' % (len(bad), bad[0]))
    return bad


def _cleanup():
    for d in _SCRATCH:
        shutil.rmtree(d, ignore_errors=True)
    del _SCRATCH[:]


def _sweep(base):
    """Remove scratch folders that a process of this user left behind and that is no longer alive (a killed worker)."""
    try:
        for n in os.listdir(base):
            if not n.startswith('c2v-gas-'):
                continue
            p = os.path.join(base, n)
            try:
                pid = int(n.split('-')[2])
                if os.stat(p).st_uid != os.getuid():
                    continue
                os.kill(pid, 0)                          # raises if no such process
            except ProcessLookupError:
                shutil.rmtree(p, ignore_errors=True)
            except (ValueError, IndexError, PermissionError, OSError):
                continue
    except OSError:
        pass


def drop_scratch():
    """Remove this process's scratch copies now."""
    _cleanup()


if __name__ == '__main__' and '--gas-bake' in sys.argv:
    _bake(sys.argv[sys.argv.index('--gas-bake') + 1])
