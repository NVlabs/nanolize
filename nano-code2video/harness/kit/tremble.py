# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The trembling of a camera or a vehicle: air, a rough surface, a hand. Irregular by construction, never a machine.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import tremble
    got = tremble.bake(cam, frames=112, seed=7, preset='chase')                # a long lens on another aircraft
    got = tremble.bake(aircraft, frames=84, seed=3, preset='mount', peak_px=9) # the camera rides on `aircraft`
    print(got['say'])                                # what was keyed: sizes on screen, and how regular it measures

Why this file: shot authors who were asked for a slight tremble wrote sums of sines by hand. Measured over the
whole shot, 90 % of such a movement sat in one frequency at constant strength and repeated every four or five
frames; viewers called it stiff. Do not write sines. A movement that is mostly one frequency reads as a machine.

What a tremble is made of here (series): a slow wandering that carries most of the size, a small fast part whose
strength comes and goes in gusts with calm between them, now and then one bump that dies away, and, where a
person holds the camera, an operator who brings the picture back after it has wandered. Everything comes from
seeded noise: the same seed gives the same movement, no two seconds are alike, and nothing repeats. A series that
by chance measures regular on the length of the shot is drawn again (regularity).

What bake() keys: the object's DELTA rotation and DELTA location, as plain keyframes at quarter frames, so the
movement lives in the file (the farm renders with Python off), motion blur sees it, and the object's own move
(`rotation_euler`, `location`, its keys) is left exactly as it was. Calling bake() again replaces the tremble.

Presets (sizes are shares of the frame width as the picture's camera sees them, so a long lens and a wide one
tremble alike on screen; `strength` scales all of it, `peak_px` sets the largest shift of the far world instead):
  mount     the camera is bolted to a vehicle. Bake onto the VEHICLE (or the empty that carries vehicle and
            camera): the structure near the camera stays still in the frame and the far world wanders slowly,
            with a small shiver in gusts. For the bracket's own vibration add bake(cam, preset='shiver').
  chase     a long lens that follows from another vehicle. Bake onto the camera: the subject drifts in the frame,
            is caught again by the operator and trembles a little; the camera ship bobs slowly (parallax).
  ground    a camera on a vehicle that rolls over a rough surface: rougher, up and down more than sideways,
            bumps at the joints. `envelope` (a function of the frame, 0 to 1) lets it fade with speed or load.
  handheld  a person on foot: slow wandering with re-centring, a fine tremor, a little roll.
  shiver    only the small fast part: a bracket, an instrument panel, a mirror on a stalk.
Give the subject a life of its own too (a second bake with another seed on the vehicle that is filmed).

No Blender import at the top: series(), channels() and regularity() run anywhere (standard library only).
"""
import cmath
import math
import random

SUB = 4                                              # samples per frame: motion blur sees the movement between frames
PRESETS = dict(
    # slow, fast, bump: (pitch, yaw) as % of the frame width (rms, rms, largest); roll: (slow, fast, bump) in degrees;
    # loc_slow, loc_fast: metres rms along the camera's (right, up, view); recentre: seconds in which an operator brings the picture back
    mount=dict(slow=(.100, .070), fast=(.020, .016), bump=(.05, .03), roll=(.06, .012, .02), loc_slow=(0, 0, 0), loc_fast=(0, 0, 0),
               slow_hz=.45, fast_hz=(2.0, 6.0), gust_every=1.6, calm=.25, bump_every=3.5, recentre=0),
    chase=dict(slow=(.120, .090), fast=(.025, .020), bump=(.04, .03), roll=(.10, .015, .03), loc_slow=(.08, .12, .05), loc_fast=(0, 0, 0),
               slow_hz=.50, fast_hz=(2.0, 6.0), gust_every=1.6, calm=.25, bump_every=3.5, recentre=.6),
    ground=dict(slow=(.075, .045), fast=(.034, .016), bump=(.07, .03), roll=(.035, .018, .03), loc_slow=(.002, .004, 0), loc_fast=(.001, .003, 0),
                slow_hz=.80, fast_hz=(2.0, 5.5), gust_every=1.1, calm=.30, bump_every=1.6, recentre=0),
    handheld=dict(slow=(.160, .130), fast=(.025, .020), bump=(0, 0), roll=(.20, .02, 0), loc_slow=(.012, .015, .010), loc_fast=(.0006, .0008, 0),
                  slow_hz=.35, fast_hz=(2.0, 6.0), gust_every=2.0, calm=.35, bump_every=0, recentre=.9),
    shiver=dict(slow=(0, 0), fast=(.014, .012), bump=(.03, .02), roll=(0, .008, .01), loc_slow=(0, 0, 0), loc_fast=(.0004, .0005, 0),
                slow_hz=.5, fast_hz=(2.5, 7.0), gust_every=1.3, calm=.25, bump_every=2.5, recentre=0),
)
LINE, REPEAT, SWELL = 1 / 3, .4, .35                  # a fast part is irregular enough when: no frequency of 2 Hz or more carries more
                                                     # than a third of its power, it does not return to itself within 12 frames by more
                                                     # than 0.4, and its strength varies over the shot (std / mean of its rms in windows
                                                     # of a quarter second) by at least 0.35. Measured: a sine 0.86 to 0.99 / 0.96 / 0.1;
                                                     # sums of sines that shot authors wrote by hand 0.2 to 0.8 / 0.45 to 0.83 / 0.14


# ------------------------------------------------------------------ the measure
def _fast(xs, fps):
    """A path minus its own slow travel: a running mean of about one second. At the ends the path is continued by
    its own mirror through the end point, so that a steady travel leaves nothing behind (a mean that only got
    shorter there would count the slow travel of a short shot as fast movement)."""
    n, h = len(xs), max(1, min(int(round(fps / 2)), len(xs) - 1))
    ext = [2 * xs[0] - xs[k] for k in range(h, 0, -1)] + list(xs) + [2 * xs[-1] - xs[-1 - k] for k in range(1, h + 1)]
    acc = [0.0]
    for x in ext:
        acc.append(acc[-1] + x)
    return [xs[i] - (acc[i + 2 * h + 1] - acc[i]) / (2 * h + 1) for i in range(n)]


def regularity(xs, fps=24):
    """How regular a movement is, from its positions at whole frames: dict(rms: of the fast part (the path minus
    its own slow travel); line: the share of the fast part's power in its strongest frequency of 2 Hz or more; hz:
    that frequency; repeat, lag: the largest correlation of the fast part with itself up to 12 frames later, once
    it has first turned away (a return); swell: how much its strength varies; slow_share: the share of the whole
    movement's power under 2 Hz). A pure sine: line 0.9, repeat 0.96, swell 0.1. See LINE, REPEAT, SWELL."""
    n = len(xs)
    f = _fast(list(xs), fps)
    m = sum(f) / n
    f = [v - m for v in f]
    tot = sum(v * v for v in f)
    out = dict(rms=math.sqrt(tot / n), line=0.0, hz=0.0, repeat=0.0, lag=0, swell=0.0, slow_share=1.0)
    if n < 16 or tot <= 1e-30:
        return out

    def power(vals):
        k = len(vals)
        try:
            import numpy
            return [float(p) for p in (abs(numpy.fft.rfft(vals)) ** 2)[1:]]
        except ImportError:
            return [abs(sum(v * cmath.exp(-2j * math.pi * b * i / k) for i, v in enumerate(vals))) ** 2 for b in range(1, k // 2 + 1)]
    p = power(f)
    quick = [b for b in range(len(p)) if (b + 1) * fps / n >= 2.0]      # what returns twice a second or faster can read as a vibration;
    if quick:                                                           # under that it is the slow travel the smooth let through
        best = max(quick, key=p.__getitem__)
        out['line'], out['hz'] = p[best] / (sum(p) or 1.0), (best + 1) * fps / n
    turned = False                                   # a repeat is a return: counted once the correlation has first fallen below zero
    for lag in range(1, min(13, n // 2)):
        a, b = f[:-lag], f[lag:]
        den = math.sqrt(sum(v * v for v in a) * sum(v * v for v in b))
        r = sum(u * v for u, v in zip(a, b)) / den if den else 0.0
        turned = turned or r < 0
        if turned and r > out['repeat']:
            out['repeat'], out['lag'] = r, lag
    w = max(4, int(round(fps / 4)))
    e = [math.sqrt(sum(v * v for v in f[i:i + w]) / w) for i in range(0, n - w + 1, max(1, w // 2))]
    me = sum(e) / len(e)
    out['swell'] = math.sqrt(sum((v - me) ** 2 for v in e) / len(e)) / me if me else 0.0
    mean = sum(xs) / n
    q = power([v - mean for v in xs])
    out['slow_share'] = sum(v for b, v in enumerate(q, 1) if b * fps / n < 2.0) / (sum(q) or 1.0)
    return out


def irregular(m, frames):
    """Is this measure (regularity) that of an irregular movement? On under about 40 frames a line cannot be told."""
    return m['rms'] <= 1e-12 or frames < 40 or (m['line'] <= LINE and m['repeat'] <= REPEAT and m['swell'] >= SWELL)


# ------------------------------------------------------------------ the series
def _lowpass(xs, hz, rate, poles=1):
    a = 1.0 - math.exp(-2.0 * math.pi * hz / rate)
    for _ in range(poles):
        y, out = 0.0, []
        for x in xs:
            y += a * (x - y)
            out.append(y)
        xs = out
    return xs


def _unit(xs):
    m = sum(xs) / len(xs)
    r = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs)) or 1.0
    return [(x - m) / r for x in xs]


def _draw(n, rate, rnd, slow, fast, bumps, slow_hz, fast_hz, gust_every, calm, bump_every, recentre):
    warm = int(3.0 * rate / max(.05, slow_hz))
    t = [i / rate for i in range(n)]
    out = [0.0] * n
    if slow:                                         # a slow wandering: noise through two poles, its spectrum falls with frequency
        s = _lowpass([rnd.gauss(0, 1) for _ in range(n + warm)], slow_hz, rate, 2)
        if recentre:                                 # an operator follows where the picture has gone and brings it back, a fifth of a
            m, lag = _lowpass(s, 1.0 / (2 * math.pi * recentre), rate, 1), int(.2 * rate)     # second late: it comes back a little too far
            s = [v - (m[i - lag] if i >= lag else 0.0) for i, v in enumerate(s)]
        out = [slow * v for v in _unit(s[warm:])]
    if fast:                                         # a fast part in a band, stronger in gusts, calm between them
        lo, hi = fast_hz
        b = _lowpass([rnd.gauss(0, 1) for _ in range(n + warm)], hi, rate, 2)
        b = [u - v for u, v in zip(b, _lowpass(b, lo, rate, 1))][warm:]
        gusts, c = [], rnd.uniform(.1, .9) * gust_every
        while c < t[-1] + gust_every:
            gusts.append((c, rnd.uniform(.3, .65) * gust_every / 1.6, rnd.uniform(.55, 1.0)))
            c += rnd.uniform(.6, 1.4) * gust_every
        env = [calm + (1 - calm) * max([h * .5 * (1 + math.cos(math.pi * (x - c) / w)) for c, w, h in gusts if abs(x - c) < w] or [0.0]) for x in t]
        b = [u * e for u, e in zip(b, env)]
        r = math.sqrt(sum(v * v for v in b) / n) or 1.0
        out = [o + fast * v / r for o, v in zip(out, b)]
    if bumps and bump_every:                         # now and then one bump that dies away within a swing
        c = rnd.uniform(0, 1.5) * bump_every
        while c < t[-1]:
            amp, hz, tau = bumps * rnd.choice((-1, 1)) * rnd.uniform(.6, 1.0), rnd.uniform(1.5, 2.8), rnd.uniform(.12, .2)
            for i in range(n):
                if 0 <= t[i] - c < 6 * tau:
                    out[i] += amp * math.exp(-(t[i] - c) / tau) * math.sin(2 * math.pi * hz * (t[i] - c))
            c += rnd.expovariate(1.0 / bump_every) + .4
    m = sum(out) / n
    return [v - m for v in out]


def series(frames, fps=24, seed=0, slow=1.0, fast=.2, gusts=1.6, bumps=.5, recentre=0.0, slow_hz=.45, fast_hz=(2.0, 6.0), calm=.25,
           bump_every=3.5, substeps=SUB, avoid=()):
    """One channel of irregular movement around zero: `frames * substeps + 1` samples, the first at the first frame,
    then every 1/substeps of a frame. slow: rms of the slow wandering (it carries most of the size; most of its
    power lies under 2 Hz). fast: rms of the fast part (noise between fast_hz, in gusts about every `gusts` seconds,
    `calm` times as strong between them). bumps: the largest size of a single bump (about every bump_every seconds;
    0: none). recentre: an operator brings the picture back within about this many seconds (0: nobody does).
    Deterministic for a seed. A draw that measures regular on this length (regularity, irregular) or that follows
    one of the series in `avoid` (correlation over 0.5, whole or fast part) is drawn again, up to 24 times; the
    least regular draw is kept."""
    n, rate, best = int(frames) * substeps + 1, fps * substeps, None
    others = [(o[::substeps], _fast(list(o[::substeps]), fps)) for o in avoid]

    def corr(a, b):
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
        return abs(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / den) if den else 0.0
    for k in range(24):
        rnd = random.Random(1000003 * int(seed) + 7919 * k + 17)
        xs = _draw(n, rate, rnd, slow, fast, bumps, slow_hz, fast_hz, gusts, calm, bump_every, recentre)
        at = xs[::substeps]
        m = regularity(at, fps)
        f = _fast(list(at), fps)
        along = max([max(corr(at, o), corr(f, of)) for o, of in others] or [0.0])
        if irregular(m, frames) and along <= .5:
            return xs
        score = max(0, m['line'] - LINE) + max(0, m['repeat'] - REPEAT) + max(0, SWELL - m['swell']) + max(0, along - .5)
        if best is None or score < best[0]:
            best = (score, xs)
    return best[1]


CHANNELS = ('pitch', 'yaw', 'roll', 'right', 'up', 'view')


def channels(frames, seed=0, preset='mount', fps=24, substeps=SUB):
    """The six channels of a preset at strength 1, each `frames * substeps + 1` samples: pitch and yaw in % of the
    frame width, roll in degrees, right / up / view in metres. Pitch and yaw do not follow each other (nor do right
    and up), so the picture does not travel along one line. A channel the preset leaves at rest is all zeros."""
    p = PRESETS[preset]
    kw = dict(fps=fps, gusts=p['gust_every'], slow_hz=p['slow_hz'], fast_hz=p['fast_hz'], calm=p['calm'], bump_every=p['bump_every'],
              substeps=substeps)
    n, out = int(frames) * substeps + 1, {}

    def one(i, slow, fast, bump, rec, avoid=()):
        if not (slow or fast or bump):
            return [0.0] * n
        return series(frames, seed=97 * int(seed) + i, slow=slow, fast=fast, bumps=bump, recentre=rec, avoid=avoid, **kw)
    out['pitch'] = one(1, p['slow'][0], p['fast'][0], p['bump'][0], p['recentre'])
    out['yaw'] = one(2, p['slow'][1], p['fast'][1], p['bump'][1], p['recentre'], [out['pitch']] if any(out['pitch']) else ())
    out['roll'] = one(3, *p['roll'], 0)
    for i, name in enumerate(CHANNELS[3:]):
        out[name] = one(4 + i, p['loc_slow'][i], p['loc_fast'][i], 0, 0, [out['right']] if name == 'up' and any(out['right']) else ())
    return out


# ------------------------------------------------------------------ on screen
def frame_angle(camera=None):
    """The angle (radians) that one frame width is in the picture of `camera` (a camera object, a lens in mm for a
    36 mm sensor, or None: a 50 mm lens)."""
    if camera is None:
        return 36.0 / 50.0
    if isinstance(camera, (int, float)):
        return 36.0 / float(camera)
    d = camera.data
    if getattr(d, 'type', 'PERSP') == 'PERSP' or d.get('camlike'):      # a bent lens of camlike.py keeps its focal length at the centre in `lens`
        return d.sensor_width / d.lens
    return 36.0 / 50.0


def pixels(angle, camera=None, width=3840):
    """How many pixels the far world shifts in a picture `width` wide when the camera turns by `angle` radians."""
    return angle / frame_angle(camera) * width


def angle_for(px, camera=None, width=3840):
    """The turn of the camera (radians) that shifts the far world by `px` pixels in a picture `width` wide."""
    return px / float(width) * frame_angle(camera)


# ------------------------------------------------------------------ in the file
AIMED = ('TRACK_TO', 'DAMPED_TRACK', 'LOCKED_TRACK', 'COPY_ROTATION', 'COPY_TRANSFORMS')
PATHS = ('delta_rotation_euler', 'delta_rotation_quaternion', 'delta_location')


def _bag(owner):
    """The F-curves of an object or its data: those of its own slot of the action. (An object and its data may share
    one action with a slot each; `action.fcurves` is then the first slot's only.)"""
    ad = owner.animation_data if owner is not None else None
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return ad.action.fcurves
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return bag.fcurves
    return None


def _curves(owner, paths):
    bag = _bag(owner)
    return [fc for fc in bag if fc.data_path in paths] if bag is not None else []


def clear(obj):
    """Take a tremble that bake() keyed off an object again: its delta rotation and location are as before."""
    for owner, paths, keys in ((obj, PATHS, ('tremble_rot', 'tremble_quat', 'tremble_loc')), (getattr(obj, 'data', None), ('shift_x', 'shift_y'), ('tremble_shift',))):
        if owner is None or not any(k in owner for k in keys):
            continue
        for fc in _curves(owner, paths):
            _bag(owner).remove(fc)
        if 'tremble_rot' in owner:
            obj.delta_rotation_euler = list(owner['tremble_rot'])
            obj.delta_rotation_quaternion = list(owner['tremble_quat'])
            obj.delta_location = list(owner['tremble_loc'])
        if 'tremble_shift' in owner:
            owner.shift_x, owner.shift_y = list(owner['tremble_shift'])
        for k in keys:
            if k in owner:
                del owner[k]


def bake(obj, frames, seed=0, preset='mount', strength=1.0, rotation=True, location=True, first_frame=1, substeps=SUB,
         peak_px=None, camera=None, width=None, envelope=None, samples=False):
    """Key a tremble onto `obj` for `frames` frames from `first_frame` (one frame more at each end, for the shutter).
    preset, strength: see the head of this file. peak_px: instead of strength, the largest shift of the far world
    from rest, in pixels of a picture `width` wide (default: the scene's render width). camera: the camera the
    picture is taken with (default: obj if it is a camera, else the scene's camera); its lens says how large an
    angle is on screen, and pitch / yaw / roll are about its axes. envelope: a function of the frame number that
    returns 0 to 1 and scales the movement in time. Returns a dict: `say` (one paragraph to print), sizes in
    degrees, metres and pixels, `how` (delta transforms, or the lens shift of a camera whose rotation a constraint
    sets), `regular` (the measure of the pitch channel, regularity) and, with samples=True, every keyed value.
    The object's own animation is not touched; a second call replaces the first."""
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector
    scene = bpy.context.scene
    if obj.rotation_mode == 'AXIS_ANGLE':
        raise ValueError('tremble.bake: %s uses axis-angle rotation; set rotation_mode to an Euler order or QUATERNION first' % obj.name)
    cam = camera or (obj if obj.type == 'CAMERA' else scene.camera)
    width = width or scene.render.resolution_x
    clear(obj)
    if _curves(obj, PATHS):
        raise ValueError('tremble.bake: %s has an animated delta transform of its own; bake onto an empty that carries it' % obj.name)
    aimed = [c.type for c in obj.constraints if c.type in AIMED and not c.mute and c.influence > 0]
    by_shift = bool(aimed) and rotation
    if by_shift and obj.type != 'CAMERA':
        raise ValueError('tremble.bake: the rotation of %s is set by a constraint (%s), a delta rotation would do nothing; '
                         'bake onto its child or onto the camera' % (obj.name, ', '.join(aimed)))
    if by_shift and _curves(obj.data, ('shift_x', 'shift_y')):
        raise ValueError('tremble.bake: the lens shift of %s is animated already' % obj.name)
    n = int(frames) + 2
    ch = channels(n, seed, preset, scene.render.fps, substeps)
    fa = frame_angle(cam)
    unit = dict(pitch=fa / 100.0, yaw=fa / 100.0, roll=math.radians(1.0), right=1.0, up=1.0, view=1.0)
    if peak_px is not None:
        peak = max(math.hypot(a, b) for a, b in zip(ch['pitch'], ch['yaw'])) * fa / 100.0
        strength = angle_for(peak_px, cam, width) / peak if peak else 0.0
    times = [first_frame - 1 + i / float(substeps) for i in range(n * substeps + 1)]
    env = [max(0.0, min(1.0, float(envelope(t)))) if envelope else 1.0 for t in times]
    val = {k: [strength * unit[k] * v * e for v, e in zip(ch[k], env)] for k in CHANNELS}

    # the axes of the picture in the frame the deltas are given in (the parent's), per sample where the object turns by its own keys
    quat = obj.rotation_mode == 'QUATERNION'
    own = _curves(obj, ('rotation_quaternion' if quat else 'rotation_euler',))

    def own_rot(t):
        base = list(obj.rotation_quaternion if quat else obj.rotation_euler)
        for fc in own:
            base[fc.array_index] = fc.evaluate(t)
        return (Quaternion(base).normalized().to_matrix() if quat else Euler(base, obj.rotation_mode).to_matrix())
    outer = (cam is not None and cam != obj) or bool(aimed)     # the picture's axes are not the object's own keyed ones: taken as they are now
    if outer:
        par = obj.parent.matrix_world.to_3x3().normalized() if obj.parent else Matrix.Identity(3)
        fixed = par.inverted() @ (cam if cam is not None and cam != obj else obj).matrix_world.to_3x3().normalized()
        axes = lambda t: fixed                                             # noqa: E731
    else:
        axes = own_rot if own else (lambda t, m=own_rot(first_frame): m)   # noqa: E731
    d0r = (obj.delta_rotation_quaternion.to_matrix() if quat else obj.delta_rotation_euler.to_matrix())
    d0l = Vector(obj.delta_location)
    obj['tremble_rot'], obj['tremble_quat'], obj['tremble_loc'] = list(obj.delta_rotation_euler), list(obj.delta_rotation_quaternion), list(d0l)
    if by_shift:
        obj.data['tremble_shift'] = [obj.data.shift_x, obj.data.shift_y]
        sx, sy, k = obj.data.shift_x, obj.data.shift_y, obj.data.lens / obj.data.sensor_width if obj.data.type == 'PERSP' else 50.0 / 36.0
        ky = k
        if obj.data.type == 'PANO' and obj.data.get('camlike'):
            k = 1.0 / frame_angle(obj)
            ky = k * scene.render.resolution_x / scene.render.resolution_y
    for i, t in enumerate(times):
        a = axes(t)
        if rotation and not by_shift:
            small = Euler((val['pitch'][i], val['yaw'][i], val['roll'][i]), 'XYZ').to_matrix()
            turn = a @ small @ a.inverted()
            d = turn @ d0r if outer else d0r @ turn      # about the picture's axes: after the object's own rotation, or before it
            if quat:
                obj.delta_rotation_quaternion = d.to_quaternion()
                obj.keyframe_insert('delta_rotation_quaternion', frame=t)
            else:
                obj.delta_rotation_euler = d.to_euler(obj.rotation_mode)
                obj.keyframe_insert('delta_rotation_euler', frame=t)
        if location:
            obj.delta_location = d0l + a @ Vector((val['right'][i], val['up'][i], val['view'][i]))
            obj.keyframe_insert('delta_location', frame=t)
    for i, t in enumerate(times if by_shift else ()):    # the same shift of the picture, by the lens: a constraint aims this camera
        obj.data.shift_x, obj.data.shift_y = sx + val['yaw'][i] * k, sy + val['pitch'][i] * ky
        obj.data.keyframe_insert('shift_x', frame=t)
        obj.data.keyframe_insert('shift_y', frame=t)
    for owner, paths in ((obj, PATHS), (obj.data if by_shift else None, ('shift_x', 'shift_y'))):
        for fc in _curves(owner, paths) if owner is not None else []:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    deg = lambda k, f: round(math.degrees(f(abs(v) for v in val[k])), 5)       # noqa: E731
    rms = lambda xs: math.sqrt(sum(v * v for v in xs) / len(xs))             # noqa: E731
    far = [math.hypot(a, b) for a, b in zip(val['pitch'], val['yaw'])]
    reg = regularity(val['pitch'][::substeps], scene.render.fps)
    got = dict(preset=preset, seed=seed, frames=int(frames), first_frame=first_frame, strength=round(strength, 5), keys=len(times),
               how='lens shift (the rotation of this camera is set by a constraint: %s); no roll' % ', '.join(aimed) if by_shift else 'delta rotation and location',
               peak_deg=dict(pitch=deg('pitch', max), yaw=deg('yaw', max), roll=0.0 if by_shift else deg('roll', max)),
               rms_deg=dict(pitch=round(math.degrees(rms(val['pitch'])), 5), yaw=round(math.degrees(rms(val['yaw'])), 5),
                            roll=0.0 if by_shift else round(math.degrees(rms(val['roll'])), 5)),
               peak_px=round(pixels(max(far), cam, width), 2), rms_px=round(pixels(rms(far), cam, width), 2),
               step_px=round(pixels(max(math.hypot(val['pitch'][i] - val['pitch'][i - substeps], val['yaw'][i] - val['yaw'][i - substeps])
                                        for i in range(substeps, len(times), substeps)), cam, width), 2),
               rms_m=dict(right=round(rms(val['right']), 5), up=round(rms(val['up']), 5), view=round(rms(val['view']), 5)) if location else None,
               regular={k: round(v, 3) for k, v in reg.items()}, irregular=irregular(reg, int(frames)))
    got['say'] = ('tremble %s on %s, seed %s, strength %.3g, by %s: the far world shifts by %.1f px rms, %.1f px at most, and at most %.1f px '
                  'from one frame to the next (picture %d px wide); roll at most %.3f degrees. Fast part: %.0f %% of it in its strongest '
                  'frequency, repeats by %.2f, strength varies by %.2f: %s.' % (
                      preset, obj.name, seed, strength, got['how'], got['rms_px'], got['peak_px'], got['step_px'], width, got['peak_deg']['roll'],
                      100 * reg['line'], reg['repeat'], reg['swell'], 'irregular' if got['irregular'] else 'REGULAR, try another seed'))
    if samples:
        got['samples'] = dict(val, frame=times)
    return got
