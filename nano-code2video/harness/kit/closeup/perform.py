# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Performance layers: small, physical movements added on top of the keys an author wrote, on any rig.

An authored move is usually correct and dead: the body does not shift its weight before the hand goes, nothing
lags, nobody breathes, the hand never corrects itself, cloth is glued on. Each layer below adds one of these.
Every layer can be switched off and has an amplitude (1 = the default strength, 0 = off), both from the
contract. The authored action is not changed: the result is written to a copy (`<action>.perf`), the original
stays in the file and `remove` puts it back.

    from closeup import perform
    spec = dict(root=(arm, "pelvis"), chest=(arm, "chest"), effector=(arm, "hand.R"),
                chain=[(arm, "upper_arm.R"), (arm, "forearm.R"), (arm, "hand.R")],
                cloth=[(arm, "cuff.R"), apron])
    report = perform.apply(spec, frames=(1, 96), layers=dict(weight_shift=1, anticipation=1, follow_through=1,
                           breathing=1, corrections=0.5, cloth=1), seed=3,
                           pins=[dict(ctrl=(arm, "hand.L"), frames=(1, 96))])       # a planted hand stays planted

A control is an object or `(armature object, "bone name")`. Give only the controls the shot has: a layer whose
control is missing is skipped and the report says so. `pins` are contacts that the layers must not break (see
`contact.pin`); they are solved again after the layers, and the report carries their largest error.

Acceptance: a result passes only when BOTH have been looked at: the moving sequence (the layers are motion and
cannot be judged in a still) and one still at the film's own resolution (a layer can push a hand through a
thing or open a gap that only shows at full size). `review_frames` names the frames to render for the two.

The functions in the first half need only numpy and work on sampled tracks, so they can be tested and reused
without Blender.
"""
import json
import math

import numpy as np

LAYERS = ("weight_shift", "anticipation", "follow_through", "breathing", "corrections", "cloth")
DEFAULTS = {k: 1.0 for k in LAYERS}


# ---------------------------------------------------------------------- signals (numpy only)
def gauss(y, sigma):
    """Smooth a track (n or n x k) along time with a Gaussian of `sigma` frames; the ends are held."""
    y = np.asarray(y, dtype=float)
    if sigma <= 0 or len(y) < 2:
        return y.copy()
    r = max(1, int(math.ceil(3 * sigma)))
    w = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    w /= w.sum()
    pad = [(r, r)] + [(0, 0)] * (y.ndim - 1)
    yp = np.pad(y, pad, mode="edge")
    if y.ndim == 1:
        return np.convolve(yp, w, mode="valid")
    return np.stack([np.convolve(yp[:, i], w, mode="valid") for i in range(y.shape[1])], axis=1)


def shift(y, frames):
    """The track `frames` later in time (positive = look ahead), ends held, linear in between."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    t = np.clip(np.arange(n) + frames, 0, n - 1)
    i0 = np.floor(t).astype(int)
    i1 = np.minimum(i0 + 1, n - 1)
    u = (t - i0).reshape((-1,) + (1,) * (y.ndim - 1))
    return y[i0] * (1 - u) + y[i1] * u


def weight_shift(effector, amp=1.0, fps=24.0, share=0.10, lead=0.12, cap=0.03):
    """Offset of the body's root (n x 3, metres) for a working hand that travels along `effector` (n x 3).

    The weight goes with the reach and a little before it: a share of the hand's smoothed horizontal travel,
    taken `lead` seconds ahead, plus a small sinking while the body is off its centre. `cap` limits it.
    """
    e = np.asarray(effector, dtype=float)
    d = gauss(e - e.mean(axis=0), 0.25 * fps)
    d = shift(d, lead * fps)
    off = share * d
    off[:, 2] = 0.0
    r = np.linalg.norm(off, axis=1)
    k = np.where(r > 1e-12, np.tanh(r / cap) * cap / np.maximum(r, 1e-12), 1.0)
    off *= k[:, None]
    off[:, 2] = -0.18 * np.linalg.norm(off[:, :2], axis=1)
    return amp * off


def anticipation(y, amp=1.0, fps=24.0, share=0.12, ahead=0.18):
    """Offset for a track (n x k): before a move starts, a small move the other way.

    While the track is still nearly at rest it looks `ahead` seconds forward and backs off by a share of what
    is coming; once the move is under way the offset fades.
    """
    y = np.asarray(y, dtype=float)
    ys = gauss(y, 0.06 * fps)
    coming = shift(ys, ahead * fps) - ys
    speed = np.linalg.norm(np.gradient(ys, axis=0).reshape(len(y), -1), axis=1)
    ref = max(1e-12, np.percentile(speed, 90))
    quiet = 1.0 - np.clip(speed / (0.5 * ref), 0.0, 1.0) ** 2
    quiet = gauss(quiet, 0.04 * fps)
    return -amp * share * coming * quiet.reshape((-1,) + (1,) * (y.ndim - 1))


def spring(y, fps=24.0, hz=3.5, damping=0.55, sub=8):
    """A damped spring that follows the track: it lags, overshoots and settles. Starts at rest on the track."""
    y = np.asarray(y, dtype=float)
    x = y[0].copy()
    v = np.zeros_like(x)
    out = np.empty_like(y)
    out[0] = x
    w = 2 * math.pi * hz
    dt = 1.0 / (fps * sub)
    for i in range(1, len(y)):
        for s in range(sub):
            target = y[i - 1] + (y[i] - y[i - 1]) * (s + 1) / sub
            a = w * w * (target - x) - 2 * damping * w * v
            v = v + a * dt
            x = x + v * dt
        out[i] = x
    return out


def follow_through(y, amp=1.0, fps=24.0, link=0, hz=4.5, damping=0.55):
    """Offset for a track of the `link`-th part of a chain (0 = nearest to the body): the further out, the
    later it arrives and the more it swings past."""
    y = np.asarray(y, dtype=float)
    return amp * (spring(y, fps, hz / (1.0 + 0.25 * link), damping) - y)


def breathing(n, amp=1.0, fps=24.0, per_minute=14.0, seed=0, hold=None):
    """A breath track (n values around zero, about -1..1): in is quicker than out, no two breaths the same.

    hold: frame ranges [(a, b), ...] (indices into the track) in which the breath is held (under effort).
    """
    rng = np.random.default_rng(seed)
    ph0, p1, p2 = rng.uniform(0, 2 * math.pi, 3)
    t = np.arange(n) / fps
    rate = per_minute / 60.0 * (1.0 + 0.08 * np.sin(0.37 * t + p1) + 0.05 * np.sin(0.83 * t + p2))
    if hold:                                         # a held breath stops where it is and goes on from there
        gate = np.ones(n)
        for a, c in hold:
            gate[max(0, int(a)):min(n, int(c) + 1)] = 0.0
        rate = rate * np.clip(gauss(gate, 0.15 * fps), 0.0, 1.0)
    ph = ph0 + 2 * math.pi * np.cumsum(rate) / fps
    b = np.sin(ph + 0.45 * np.sin(ph))
    b *= 1.0 + 0.15 * np.sin(0.21 * t + p1 * 1.7)
    return amp * b


def corrections(n, amp=1.0, fps=24.0, seed=0, mm=1.2, deg=0.8, regrips=0.4):
    """Small unplanned adjustments of a working hand: (offsets n x 3 in metres, turns n x 3 as rotation
    vectors in radians). Smooth, never periodic, zero on average; now and then a short re-settling."""
    rng = np.random.default_rng(seed + 7919)
    t = np.arange(n) / fps
    def wander(k):
        out = np.zeros((n, k))
        for j in range(k):
            for f0, a in ((0.31, 1.0), (0.83, 0.6), (1.9, 0.35)):
                out[:, j] += a * np.sin(2 * math.pi * f0 * rng.uniform(0.8, 1.25) * t + rng.uniform(0, 2 * math.pi))
        return out / 1.95
    pos = wander(3) * mm * 1e-3
    turn = wander(3) * math.radians(deg)
    count = rng.poisson(regrips * n / fps)
    for _ in range(count):
        c, w = rng.uniform(0, n), 0.10 * fps
        bump = np.exp(-0.5 * ((np.arange(n) - c) / w) ** 2)
        pos += np.outer(bump, rng.normal(0, 1.4 * mm * 1e-3, 3))
        turn += np.outer(bump, rng.normal(0, math.radians(1.2 * deg), 3))
    pos -= pos.mean(axis=0)
    turn -= turn.mean(axis=0)
    return amp * pos, amp * turn


def cloth_lag(position, amp=1.0, fps=24.0, gain=0.004, hz=2.2, damping=0.35, cap=0.015):
    """Offset (n x 3, metres) of something soft that rides on a moving part whose world track is `position`:
    it is left behind when the part speeds up, swings past when it stops, and settles."""
    p = np.asarray(position, dtype=float)
    acc = np.gradient(np.gradient(gauss(p, 0.05 * fps), axis=0), axis=0) * fps * fps
    drive = -gain * acc
    off = spring(drive, fps, hz, damping)
    r = np.linalg.norm(off, axis=1)
    k = np.where(r > 1e-12, np.tanh(r / cap) * cap / np.maximum(r, 1e-12), 1.0)
    return amp * off * k[:, None]


def review_frames(first, last, stills=1):
    """What has to be looked at before a performance is accepted: every frame of the range as a moving
    sequence (a reduced size is enough), and `stills` frames at the film's own resolution, taken where the
    motion is fastest in the middle of the range and at its ends."""
    n = last - first + 1
    picks = [first + n // 2] if stills <= 1 else [first + int(round(k * (n - 1) / (stills - 1))) for k in range(stills)]
    return dict(sequence=(first, last), native_stills=sorted(set(picks)))


# ---------------------------------------------------------------------- applying to a scene (Blender)
def _rotvec(q):
    """Rotation vector (axis times angle) of a quaternion (w, x, y, z)."""
    w = max(-1.0, min(1.0, q[0]))
    ang = 2 * math.acos(abs(w))
    s = math.sqrt(max(0.0, 1 - w * w))
    if s < 1e-9:
        return np.zeros(3)
    v = np.array(q[1:]) / s * ang
    return v if q[0] >= 0 else -v


def apply(spec, frames, layers=None, seed=0, pins=(), fps=None, hold_breath=None, quiet=False):
    """Add the layers to the animation of the controls in `spec` over frames[0]..frames[1]. Returns a report.

    spec keys (all optional): root, chest, effector (controls); chain, cloth, carry (lists of controls;
    `carry` are parts that ride on the breath, such as shoulders); chest_scale (True: the breath also widens
    the chest control, for a control that carries nothing that must keep its size). layers: {name: amplitude}, missing = 1,
    0 = off. pins: dicts for `contact.pin` (ctrl, target, frames, point, target_point, chain, mover).
    """
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    from . import contact as C

    scene = bpy.context.scene
    fps = fps or scene.render.fps / scene.render.fps_base
    amp = dict(DEFAULTS)
    for k, v in (layers or {}).items():
        if k not in DEFAULTS:
            raise KeyError("closeup: unknown layer %r (the layers are %s)" % (k, ", ".join(LAYERS)))
        amp[k] = float(v)
    f0, f1 = int(frames[0]), int(frames[1])
    n = f1 - f0 + 1
    keep = scene.frame_current
    report = {"frames": (f0, f1), "layers": {}, "skipped": {}, "pins": []}

    def norm(c):
        return (c[0], c[1]) if isinstance(c, (tuple, list)) else (c, None)
    ctrls = []
    def add(c):
        c = norm(c)
        if c not in ctrls:
            ctrls.append(c)
        return c
    root = add(spec["root"]) if spec.get("root") is not None else None
    chest = add(spec["chest"]) if spec.get("chest") is not None else None
    eff = add(spec["effector"]) if spec.get("effector") is not None else None
    chain = [add(c) for c in spec.get("chain", ())]
    cloth = [add(c) for c in spec.get("cloth", ())]
    carry = [add(c) for c in spec.get("carry", ())]

    def depth(c):
        ob, bone = c
        d = 0
        o = ob
        while o.parent is not None:
            d += 100
            o = o.parent
        if bone:
            b = ob.data.bones[bone]
            while b.parent is not None:
                d += 1
                b = b.parent
            d += 1
        return d
    order = sorted(ctrls, key=depth)

    def free(c):                 # may this control be shifted, or only turned?
        ob, bone = c
        if not bone:
            return True
        b = ob.data.bones[bone]
        return b.parent is None or not b.use_connect and c in cloth

    # what the pins will key besides the controls of the layers; a layered copy from an earlier call is put away
    # first, so that the layers always start from what the author wrote
    pinned = []
    for p in pins:
        for c in [p.get("ctrl"), p.get("mover")] + list(p.get("chain") or ()):
            if c is not None and norm(c) not in ctrls and norm(c) not in pinned:
                pinned.append(norm(c))
    remove([ob for ob in dict.fromkeys(c[0] for c in ctrls + pinned) if ob.get("closeup_perf_base") is not None])
    scene.frame_set(f0)
    rest = {}
    for ob, bone in ctrls + pinned:                     # as the author left them, for `remove`
        t = C.target_of((ob, bone))
        rot = (tuple(t.rotation_quaternion) if t.rotation_mode == "QUATERNION" else
               tuple(t.rotation_axis_angle) if t.rotation_mode == "AXIS_ANGLE" else tuple(t.rotation_euler))
        rest.setdefault(ob, {})[bone or ""] = [list(t.location), list(rot), list(t.scale)]

    # ---- the authored animation, sampled
    Mw = {c: [] for c in ctrls}
    local = {c: [] for c in ctrls}
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        for c in ctrls:
            t = C.target_of(c)
            Mw[c].append(np.array(C.world(c)))
            rot = (tuple(t.rotation_quaternion) if t.rotation_mode == "QUATERNION" else
                   tuple(t.rotation_axis_angle) if t.rotation_mode == "AXIS_ANGLE" else tuple(t.rotation_euler))
            local[c].append((tuple(t.location), rot, tuple(t.scale)))
    pos = {c: np.array([m[:3, 3] for m in Mw[c]]) for c in ctrls}
    def turns(c):
        qs, lastq = [], None
        for m in Mw[c]:
            q = Matrix(m.tolist()).to_quaternion()
            if lastq is not None and lastq.dot(q) < 0:
                q.negate()
            lastq = q.copy()
            qs.append(q)
        q0 = qs[0].inverted()
        return np.array([_rotvec(tuple(q @ q0)) for q in qs])
    rv = {c: turns(c) for c in ctrls}

    # ---- the offsets of every layer, in the world
    dp = {c: np.zeros((n, 3)) for c in ctrls}
    dr = {c: np.zeros((n, 3)) for c in ctrls}
    ds = {c: np.zeros(n) for c in ctrls}

    def note(layer, cs, **more):
        report["layers"][layer] = dict(amplitude=amp[layer], controls=[C.name_of(c) for c in cs], **more)

    def skip(layer, why):
        report["skipped"][layer] = why

    if amp["weight_shift"] > 0:
        if root is not None and eff is not None:
            off = weight_shift(pos[eff], amp["weight_shift"], fps)
            dp[root] += off
            note("weight_shift", [root], largest_mm=float(np.linalg.norm(off, axis=1).max() * 1e3))
        else:
            skip("weight_shift", "needs root and effector")
    else:
        skip("weight_shift", "off")
    if amp["anticipation"] > 0:
        cs = list(dict.fromkeys(chain + ([eff] if eff is not None else [])))
        if cs:
            big = 0.0
            for c in cs:
                if free(c):
                    o = anticipation(pos[c], amp["anticipation"], fps)
                    dp[c] += o
                    big = max(big, float(np.linalg.norm(o, axis=1).max() * 1e3))
                dr[c] += anticipation(rv[c], amp["anticipation"], fps)
            note("anticipation", cs, largest_mm=big)
        else:
            skip("anticipation", "needs chain or effector")
    else:
        skip("anticipation", "off")
    if amp["follow_through"] > 0:
        if chain:
            big = 0.0
            for i, c in enumerate(chain):
                o = follow_through(rv[c], amp["follow_through"], fps, link=i)
                dr[c] += o
                big = max(big, float(np.degrees(np.linalg.norm(o, axis=1).max())))
            note("follow_through", chain, largest_deg=big)
        else:
            skip("follow_through", "needs chain")
    else:
        skip("follow_through", "off")
    if amp["breathing"] > 0:
        cs = ([chest] if chest is not None else []) + carry
        if not cs and root is not None:
            cs = [root]
        if cs:
            b = breathing(n, amp["breathing"], fps, seed=seed,
                          hold=[(a - f0, c - f0) for a, c in (hold_breath or ())])
            for c in cs:
                if c == chest:
                    # the chest tips a little about its own X (the side axis of a spine bone in the usual rigs)
                    # and rises along the spine. It is not scaled unless asked: a scaled bone scales and shears
                    # everything that hangs on it (arms, head), and a contact on those could then not hold.
                    side = np.array([m[:3, 0] for m in Mw[c]])
                    dr[c] += side * (math.radians(0.6) * b)[:, None]
                    up = np.array([m[:3, 1] if c[1] else m[:3, 2] for m in Mw[c]])       # along the spine
                    dp[c] += up * (0.0015 * b)[:, None]
                    if spec.get("chest_scale"):
                        ds[c] += 0.012 * b
                else:
                    dp[c] += np.outer((0.0012 if c in carry else 0.0004) * b, [0.0, 0.0, 1.0])
            note("breathing", cs, breaths=float(np.sum(np.diff(np.sign(b)) > 0)))
        else:
            skip("breathing", "needs chest, carry or root")
    else:
        skip("breathing", "off")
    if amp["corrections"] > 0:
        if eff is not None:
            p, t = corrections(n, amp["corrections"], fps, seed)
            if free(eff):
                dp[eff] += p
            dr[eff] += t
            note("corrections", [eff], largest_mm=float(np.linalg.norm(p, axis=1).max() * 1e3),
                 largest_deg=float(np.degrees(np.linalg.norm(t, axis=1).max())))
        else:
            skip("corrections", "needs effector")
    else:
        skip("corrections", "off")
    if amp["cloth"] > 0:
        if cloth:
            big = 0.0
            for c in cloth:
                o = cloth_lag(pos[c], amp["cloth"], fps)
                big = max(big, float(np.linalg.norm(o, axis=1).max() * 1e3))
                if free(c):
                    dp[c] += o
                else:                                   # a connected bone can only swing: its tip is left behind
                    ob, bone = c
                    L = max(1e-4, ob.data.bones[bone].length * ob.matrix_world.to_scale()[0])
                    axis = np.array([m[:3, 1] for m in Mw[c]])
                    dr[c] += np.cross(axis, o) / L
            note("cloth", cloth, largest_mm=big)
        else:
            skip("cloth", "needs cloth")
    else:
        skip("cloth", "off")

    # ---- write into a copy of each action; the authored one stays in the file
    owners = []
    for ob in dict.fromkeys(c[0] for c in ctrls + pinned):
        ob["closeup_perf_rest"] = json.dumps(rest.get(ob, {}))
        ad = ob.animation_data or ob.animation_data_create()
        base = ad.action
        if base is not None and base.name.endswith(".perf") and ob.get("closeup_perf_base") in bpy.data.actions:
            base = bpy.data.actions[ob["closeup_perf_base"]]        # applied before: start again from the original
        slot = getattr(ad, "action_slot", None)
        slot_name = slot.identifier if slot is not None else None
        if base is not None:
            base.use_fake_user = True
            stale = bpy.data.actions.get(base.name + ".perf")
            if stale is not None and stale.users == 0:      # the kit's own copy of an earlier call, in use nowhere
                bpy.data.actions.remove(stale)
            new = base.copy()
            new.name = base.name + ".perf"
            ob["closeup_perf_base"] = base.name
        else:
            new = bpy.data.actions.new(ob.name + ".perf")
            ob["closeup_perf_base"] = ""
        ad.action = new
        if hasattr(ad, "action_slot") and ad.action_slot is None and len(getattr(new, "slots", ())):
            match = [s for s in new.slots if s.identifier == slot_name]
            ad.action_slot = match[0] if match else new.slots[0]
        owners.append(ob)
    lastq = {}
    for i in range(n):
        f = f0 + i
        scene.frame_set(f)
        for c in ctrls:                                 # the authored values first (also where nothing is keyed)
            t = C.target_of(c)
            loc, rot, scl = local[c][i]
            t.location = loc
            if t.rotation_mode == "QUATERNION":
                t.rotation_quaternion = rot
            elif t.rotation_mode == "AXIS_ANGLE":
                t.rotation_axis_angle = rot
            else:
                t.rotation_euler = rot
            t.scale = scl
        bpy.context.view_layer.update()
        for c in order:
            a = float(np.linalg.norm(dr[c][i]))
            if a < 1e-12 and float(np.linalg.norm(dp[c][i])) < 1e-12 and abs(ds[c][i]) < 1e-12:
                continue
            M = C.world(c)
            o = M.translation.copy()
            R = Quaternion(Vector(dr[c][i] / a), a).to_matrix().to_4x4() if a > 1e-12 else Matrix.Identity(4)
            M2 = Matrix.Translation(Vector(dp[c][i])) @ Matrix.Translation(o) @ R @ Matrix.Translation(-o) @ M
            C.set_world(c, M2)
            if abs(ds[c][i]) > 1e-12:                   # breathing widens the chest across the spine
                t = C.target_of(c)
                s = local[c][i][2]
                k = 1.0 + ds[c][i]
                t.scale = (s[0] * k, s[1], s[2] * k) if c[1] else (s[0] * k, s[1] * k, s[2])
                bpy.context.view_layer.update()
        for c in ctrls:
            C.key(c, f, lastq, scale=bool(np.abs(ds[c]).max() > 0))
    # ---- contacts that must hold
    for p in pins:
        p = dict(p)
        ctrl = p.pop("ctrl")
        p.setdefault("frames", (f0, f1))
        worst = C.pin(ctrl, quiet=True, **p)
        report["pins"].append(dict(control=C.name_of(ctrl), frames=tuple(p["frames"]), largest_error_mm=worst * 1e3))
    scene.frame_set(keep)
    report["review"] = review_frames(f0, f1)
    for ob in owners:
        ob["closeup_perf_layers"] = ", ".join("%s=%.2f" % (k, amp[k]) for k in LAYERS)
    if not quiet:
        on = ", ".join("%s %.2f" % (k, amp[k]) for k in LAYERS if k in report["layers"])
        off = ", ".join("%s (%s)" % (k, v) for k, v in report["skipped"].items())
        print("CLOSEUP layers on: %s%s" % (on or "none", "; not applied: " + off if off else ""))
        for p in report["pins"]:
            print("CLOSEUP pin %s: frames %d..%d, largest error %.2f mm" % (p["control"], p["frames"][0], p["frames"][1], p["largest_error_mm"]))
        print("CLOSEUP look at both before accepting: the sequence %d..%d in motion, and frame(s) %s at the film's resolution"
              % (f0, f1, report["review"]["native_stills"]))
    return report


def remove(objects):
    """Put the authored action back on these objects (the layered copy stays in the file, unused)."""
    import bpy
    done = []
    for ob in objects:
        name = ob.get("closeup_perf_base")
        if name is None or ob.animation_data is None:
            continue
        ob.animation_data.action = bpy.data.actions.get(name) if name else None
        ad = ob.animation_data
        if ad.action is not None and hasattr(ad, "action_slot") and ad.action_slot is None and len(getattr(ad.action, "slots", ())):
            ad.action_slot = ad.action.slots[0]
        del ob["closeup_perf_base"]
        was = ob.get("closeup_perf_rest")
        if was:                                         # what only the layered copy had keyed goes back too
            for bone, (loc, rot, scl) in json.loads(was).items():
                t = (ob.pose.bones.get(bone) if ob.pose else None) if bone else ob
                if t is None:
                    continue
                t.location = loc
                if t.rotation_mode == "QUATERNION":
                    t.rotation_quaternion = rot
                elif t.rotation_mode == "AXIS_ANGLE":
                    t.rotation_axis_angle = rot
                else:
                    t.rotation_euler = rot
                t.scale = scl
            del ob["closeup_perf_rest"]
        done.append(ob.name)
    return done
