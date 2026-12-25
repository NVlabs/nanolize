# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The seated figure as numbers: body measures, joints, arms that reach, gloved hands that hold, a torso and a
head that answer to accelerations. Only numpy is needed here, so all of it can be checked without Blender
(`python body.py` runs the self-test). `build.py` turns the same data into meshes, bones and keys.

Units are metres, radians inside, degrees in what a caller gives and reads. Time series have one row per step.

The figure's own frame ("the seat's frame"): the origin is the seat reference point (where the seat pan and the
seat back meet, on the centre line), +X to the figure's right, +Y where it faces, +Z up. Everything a caller
gives (targets, accelerations) is in that frame; in a scene it is the frame of the armature object.

A hand's own frame: the wrist joint at the origin, +X towards the fingers, +Z out of the back of the hand; the
thumb of a right hand is at +Y, of a left hand at -Y (a mirror image, so both frames are right-handed).
"""
import numpy as np

DEG = np.pi / 180.0
SIDES = ("R", "L")
FINGERS = ("index", "middle", "ring", "little")
DIGITS = ("thumb",) + FINGERS

# Body measures as shares of stature, with the spread of each share between people (one standard deviation, as
# a fraction of the share) and the group it varies with. Rounded from published surveys of adults (the means of
# the ANSUR surveys for the seated heights and the breadths, Drillis and Contini for the segment lengths).
MEASURES = {
    "sitting height": (0.520, 0.020, "trunk"),          # seat to the top of the head
    "eye height": (0.452, 0.020, "trunk"),
    "neck base height": (0.378, 0.020, "trunk"),        # seat to the seventh neck vertebra
    "shoulder height": (0.340, 0.020, "trunk"),         # seat to the top of the shoulder
    "shoulder breadth": (0.226, 0.040, "breadth"),      # between the tops of the shoulders
    "breadth over the arms": (0.280, 0.040, "breadth"),
    "chest breadth": (0.183, 0.040, "breadth"),
    "chest depth": (0.138, 0.050, "depth"),
    "waist breadth": (0.170, 0.045, "breadth"),
    "waist depth": (0.125, 0.060, "depth"),
    "hip breadth": (0.209, 0.040, "breadth"),
    "upper arm": (0.182, 0.025, "limbs"),               # shoulder joint to elbow joint
    "forearm": (0.150, 0.025, "limbs"),                 # elbow joint to wrist joint
    "hand length": (0.108, 0.035, "hand"),              # wrist joint to the tip of the middle finger
    "hand breadth": (0.0515, 0.035, "hand"),
    "upper arm thickness": (0.058, 0.060, "depth"),     # across the middle of the upper arm
    "forearm thickness": (0.050, 0.050, "depth"),       # below the elbow
    "wrist thickness": (0.033, 0.040, "depth"),
    "head length": (0.112, 0.020, "head"),              # front to back
    "head breadth": (0.087, 0.020, "head"),
    "head height": (0.130, 0.020, "head"),              # chin to the top
    "neck thickness": (0.068, 0.040, "depth"),
    "thigh": (0.245, 0.025, "limbs"),                   # hip joint to knee joint
    "shin": (0.246, 0.025, "limbs"),                    # knee joint to ankle joint
    "thigh thickness": (0.095, 0.060, "depth"),
}
# Joint limits in degrees (active range of a healthy adult, rounded).
LIMITS = {
    "elbow": (6.0, 148.0),                              # flexion; the arm is never locked straight
    "wrist flex": (-70.0, 80.0),                        # - = back of the hand towards the forearm
    "wrist side": (-20.0, 30.0),                        # + = towards the little finger
    "forearm turn": (-80.0, 85.0),                      # + = palm down (from the thumb-up middle position)
    "finger": ((-15.0, 15.0), (-20.0, 90.0), (0.0, 110.0), (0.0, 80.0)),      # spread, knuckle, middle, end joint
    "thumb": ((-10.0, 55.0), (-10.0, 80.0), (-5.0, 60.0), (-10.0, 85.0)),     # spread, opposition, knuckle, end joint
}
# How the shoulder gives on a long reach: from this share of the arm's length on it comes forward, up or down,
# by at most these distances (metres along right/forward/up, signed by where the target is).
SHOULDER = dict(start=0.78, full=1.02, forward=0.050, back=0.015, up=0.035, down=0.012, side=0.015)
# The answer of the body to an acceleration of the seat: each part is a damped spring (frequency in hertz,
# damping as a share of the critical one), moves by `gain` per m/s2 once settled, and is stopped softly at the
# limits (the harness and the seat back for the torso, the neck for the head). Degrees and millimetres.
RESPONSE = {
    # the torso turns about the hips: 1 g forward or sideways leans it 2 degrees (12 mm at the shoulders)
    "torso": dict(hz=3.0, damping=0.50, pitch=0.20, roll=0.20, heave=0.40,
                  pitch_limit=(-0.8, 4.5), roll_limit=(-3.5, 3.5), heave_limit=(-8.0, 6.0)),
    # without a harness it goes further, and more slowly
    "torso free": dict(hz=1.8, damping=0.40, pitch=0.75, roll=0.70, heave=0.70,
                       pitch_limit=(-2.0, 16.0), roll_limit=(-12.0, 12.0), heave_limit=(-14.0, 10.0)),
    # the head on the neck, measured against the chest: slower than the torso and less damped; `steady` is the
    # share of the chest's lean that the neck takes back to keep the eyes level
    "head": dict(hz=2.2, damping=0.35, pitch=0.90, roll=1.00, pitch_limit=(-15.0, 25.0), roll_limit=(-22.0, 22.0),
                 steady=0.6),
    # with the weight of a helmet on it
    "head helmet": dict(hz=1.8, damping=0.32, pitch=1.10, roll=1.25, pitch_limit=(-15.0, 25.0),
                        roll_limit=(-22.0, 22.0), steady=0.6),
}
# The hand at hand length 0.190 and breadth 0.090 (it is scaled to the body's): per finger the knuckle joint,
# the direction the finger points at rest (degrees towards the thumb), the lengths of its three segments and
# their bare half-thicknesses; the same for the thumb from its base joint at the wrist end of the palm.
HAND = {
    "index": ((0.090, 0.026, -0.001), 5.0, (0.042, 0.025, 0.021), (0.0092, 0.0082, 0.0072)),
    "middle": ((0.093, 0.004, 0.000), 0.0, (0.046, 0.028, 0.023), (0.0094, 0.0084, 0.0074)),
    "ring": ((0.088, -0.016, -0.001), -5.0, (0.043, 0.027, 0.022), (0.0088, 0.0078, 0.0069)),
    "little": ((0.079, -0.034, -0.004), -11.0, (0.033, 0.020, 0.019), (0.0080, 0.0071, 0.0063)),
    "thumb": dict(base=(0.020, 0.026, -0.010), points=(0.74, 0.60, -0.30), nail=(-0.30, 0.62, 0.72),
                  lengths=(0.046, 0.034, 0.028), radii=(0.0125, 0.0100, 0.0090)),
    "palm": 0.0125,                                     # half the thickness of the palm under the knuckles
}
GLOVE = {"gloves": 0.0022, "mittens": 0.0040}           # what the cover adds round the hand (leather and lining)
PRESS = 0.0008                                          # how far a pad of a glove sinks into what it holds
# How a grip closes: every digit goes from `open` towards `over` (a pose that would be inside the thing) and
# each of its joints stops where its segment meets the thing. Angles in degrees: fingers (spread, knuckle,
# middle, end joint), thumb (spread, opposition, knuckle, end joint).
GRIPS = {
    # the whole hand round a tube: a rim, a lever, a bar, a rope
    # (`oblique`: a tube lies slanting across the palm, from the base of the index finger to the heel of the hand,
    # so that the forearm meets it at about 65 degrees and not square)
    "wrap": dict(finger_open=(0, -8, 4, 2), finger_over=(0, 88, 108, 78), spread=(2, 0, -2, -5),
                 thumb_open=(50, 62, -2, 0), thumb_over=(2, 40, 55, 80), oblique=24.0),
    # the palm on a ball, the fingers spread round it: a knob
    "ball": dict(finger_open=(0, -5, 4, 2), finger_over=(0, 85, 100, 70), spread=(12, 3, -7, -15),
                 thumb_open=(55, 40, -2, 0), thumb_over=(10, 62, 50, 70)),
    # the fingers hooked round a flat handle, the thumb laid on it
    "flat": dict(finger_open=(0, -8, 4, 2), finger_over=(0, 88, 108, 78), spread=(1, 0, -1, -3),
                 thumb_open=(48, 55, -2, 0), thumb_over=(2, 38, 50, 70), oblique=12.0),
}
# The half-open hand the glove is modelled in: the fingers apart, so that each has its own surface all round.
REST_HAND = dict(finger=(0, 22, 28, 14), thumb=(22, 20, 8, 12), spread=(9, 0, -8, -15))
SLACK = 3.0                                             # degrees a wrist may pass its limit before a hold counts as lost
OPENED = 0.34                                           # how far a digit opens on the way, as a share of its closing


class Unreachable(ValueError):
    """What was asked lies outside what the figure can do; the message says by how much."""


# ---------------------------------------------------------------------- small mathematics, all of it in rows
def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def rot(axis, ang):
    """Rotation matrices about unit `axis` ((3,) or (N, 3)) by `ang` (a number or (N,)), radians."""
    axis, ang = np.asarray(axis, dtype=float), np.asarray(ang, dtype=float)
    shape = np.broadcast_shapes(axis.shape[:-1], ang.shape)
    a, t = np.broadcast_to(axis, shape + (3,)), np.broadcast_to(ang, shape)
    c, s = np.cos(t), np.sin(t)
    C = 1.0 - c
    x, y, z = a[..., 0], a[..., 1], a[..., 2]
    R = np.empty(shape + (3, 3))
    R[..., 0, 0], R[..., 0, 1], R[..., 0, 2] = c + x * x * C, x * y * C - z * s, x * z * C + y * s
    R[..., 1, 0], R[..., 1, 1], R[..., 1, 2] = y * x * C + z * s, c + y * y * C, y * z * C - x * s
    R[..., 2, 0], R[..., 2, 1], R[..., 2, 2] = z * x * C - y * s, z * y * C + x * s, c + z * z * C
    return R


X, Y, Z = np.eye(3)


def frame(R, p):
    """4 x 4 from a rotation (..., 3, 3) and a position (..., 3)."""
    R, p = np.asarray(R, dtype=float), np.asarray(p, dtype=float)
    shape = np.broadcast_shapes(R.shape[:-2], p.shape[:-1])
    M = np.zeros(shape + (4, 4))
    M[..., :3, :3], M[..., :3, 3], M[..., 3, 3] = R, p, 1.0
    return M


def about(p, R):
    """4 x 4: the rotation R about the point p."""
    p = np.asarray(p, dtype=float)
    return frame(R, p - np.einsum("...ij,...j->...i", R, p))


def inv(M):
    """The inverse of a rigid 4 x 4 (rows of them)."""
    Rt = np.swapaxes(M[..., :3, :3], -1, -2)
    return frame(Rt, -np.einsum("...ij,...j->...i", Rt, M[..., :3, 3]))


def at(M, P):
    """Points P ((3,), (K, 3) or (N, 3)) carried by M ((4, 4) or (N, 4, 4))."""
    M, P = np.asarray(M, dtype=float), np.asarray(P, dtype=float)
    if M.ndim == 2:
        return P @ M[:3, :3].T + M[:3, 3]
    return np.einsum("nij,...j->n...i", M[:, :3, :3], P) + (M[:, :3, 3] if P.ndim == 1 else M[:, None, :3, 3])


def axes(a, b, c):
    """A rotation from its three columns (rows of them)."""
    return np.stack([a, b, c], axis=-1)


def quat(R):
    """Unit quaternions (w, x, y, z) of rotation matrices (..., 3, 3)."""
    R = np.asarray(R, dtype=float)
    m = [[R[..., i, j] for j in range(3)] for i in range(3)]
    t = np.stack([m[0][0] + m[1][1] + m[2][2], m[0][0] - m[1][1] - m[2][2],
                  m[1][1] - m[0][0] - m[2][2], m[2][2] - m[0][0] - m[1][1]], axis=-1)
    k = np.argmax(t, axis=-1)
    s = 2.0 * np.sqrt(np.maximum(1.0 + np.take_along_axis(t, k[..., None], axis=-1)[..., 0], 1e-20))
    cand = [np.stack([s / 4, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s], axis=-1),
            np.stack([(m[2][1] - m[1][2]) / s, s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s], axis=-1),
            np.stack([(m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s], axis=-1),
            np.stack([(m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4], axis=-1)]
    q = np.choose(k[..., None], cand)
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def quat_matrix(q):
    q = np.asarray(q, dtype=float)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], axis=-1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], axis=-1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], axis=-1)], axis=-2)


def steady(q):
    """Quaternions of a series kept on one side, so that a curve through them does not flip."""
    q = np.array(q, dtype=float)
    if q.ndim == 2 and len(q) > 1:
        sign = np.where(np.einsum("ni,ni->n", q[1:], q[:-1]) < 0, -1.0, 1.0)
        q[1:] *= np.cumprod(sign)[:, None]
    return q


def slerp(q0, q1, s):
    """From q0 to q1 by the share s, the short way (rows)."""
    q0, q1 = np.asarray(q0, dtype=float), np.asarray(q1, dtype=float)
    s = np.asarray(s, dtype=float)[..., None]
    d = np.sum(q0 * q1, axis=-1, keepdims=True)
    q1 = np.where(d < 0, -q1, q1)
    d = np.clip(np.abs(d), 0.0, 1.0)
    th = np.arccos(d)
    small = th < 1e-5
    sn = np.where(small, 1.0, np.sin(th))
    a = np.where(small, 1.0 - s, np.sin((1.0 - s) * th) / sn)
    b = np.where(small, s, np.sin(s * th) / sn)
    return unit(a * q0 + b * q1)


def ease(s):
    """The path of least jerk from 0 to 1: at rest at both ends, fastest in the middle (1.875 times the mean)."""
    s = np.clip(s, 0.0, 1.0)
    return s * s * s * (10.0 - 15.0 * s + 6.0 * s * s)


def smooth(x, rate, hz):
    """A series without what is faster than `hz`, with no delay (one pole, run forwards and backwards)."""
    x = np.asarray(x, dtype=float)
    if len(x) < 3 or hz <= 0:
        return x.copy()
    a = 1.0 - np.exp(-2.0 * np.pi * hz / rate)
    y = x.copy()
    for _ in range(2):
        for i in range(1, len(y)):
            y[i] = y[i - 1] + a * (y[i] - y[i - 1])
        y = y[::-1].copy()
    return y


# ---------------------------------------------------------------------- things a hand holds
class Shape:
    """A solid in its own frame with a signed distance (negative inside)."""
    kind, r = "shape", 0.0

    def sdf(self, P):
        raise NotImplementedError


class Rim(Shape):
    """A ring of round section: a rim, a hoop, a rail bent to a circle. Its axis is its own +Z, which
    points at whoever works it; +X is that person's right (3 o'clock), +Y the top (12 o'clock)."""
    kind = "rim"

    def __init__(self, radius, tube):
        self.R, self.r = float(radius), float(tube)

    def sdf(self, P):
        P = np.atleast_2d(P)
        return np.hypot(np.hypot(P[:, 0], P[:, 1]) - self.R, P[:, 2]) - self.r

    def site(self, clock=3.0, **_):
        a = (3.0 - float(clock)) * 30.0 * DEG
        out = np.array([np.cos(a), np.sin(a), 0.0])
        return dict(p=self.R * out, t=np.array([-np.sin(a), np.cos(a), 0.0]), b=out)


class Bar(Shape):
    """A straight round bar along its own Z: a lever's shaft, a rail, a rope, an oar's loom."""
    kind = "bar"

    def __init__(self, radius, length):
        self.r, self.h = float(radius), 0.5 * float(length)

    def sdf(self, P):
        P = np.atleast_2d(P)
        z = np.clip(P[:, 2], -self.h, self.h)
        return np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2 + (P[:, 2] - z) ** 2) - self.r

    def site(self, along=0.0, **_):
        return dict(p=np.array([0.0, 0.0, float(along)]), t=Z.copy(), b=X.copy())


class Ball(Shape):
    """A knob: a ball at the origin; its stem leaves towards -Z."""
    kind = "ball"

    def __init__(self, radius):
        self.r = float(radius)

    def sdf(self, P):
        return np.linalg.norm(np.atleast_2d(P), axis=1) - self.r

    def site(self, **_):
        return dict(p=np.zeros(3), t=None, b=Z.copy())


class Slab(Shape):
    """A flat handle: `length` along its own Z, `width` along X, `thick` along Y, with rounded edges."""
    kind = "slab"

    def __init__(self, width, thick, length, edge=None):
        self.half = 0.5 * np.array([width, thick, length], dtype=float)
        self.e = float(edge) if edge is not None else 0.45 * float(thick)
        self.r = 0.5 * float(thick)

    def sdf(self, P):
        q = np.abs(np.atleast_2d(P)) - (self.half - self.e)
        return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(axis=1), 0.0) - self.e

    def site(self, along=0.0, **_):
        return dict(p=np.array([0.0, 0.0, float(along)]), t=Z.copy(), b=Y.copy())


class Target:
    """A thing in the seat's frame: a shape and where its own frame is, as one 4 x 4 or one per step."""

    def __init__(self, name, shape, pose=None):
        self.name, self.shape = str(name), shape
        self.pose = np.eye(4) if pose is None else np.asarray(pose, dtype=float)
        if self.pose.ndim not in (2, 3) or self.pose.shape[-2:] != (4, 4) or not np.isfinite(self.pose).all():
            raise ValueError("operate: %s needs a finite 4 by 4 pose or a series of them" % self.name)
        R = self.pose[..., :3, :3]
        if (not np.allclose(np.swapaxes(R, -1, -2) @ R, np.eye(3), atol=1e-5)
                or np.any(np.linalg.det(R) <= 0) or not np.allclose(self.pose[..., 3, :], (0, 0, 0, 1))):
            raise ValueError("operate: %s needs a rigid pose without scale or reflection" % self.name)
        self.also = []                                   # other Targets fixed to this one (a lever's shaft under its ball): no part of a hand may be in them

    def M(self, i=None):
        """The pose at step i (or every step: (N, 4, 4), or the one 4 x 4 of a thing that does not move)."""
        if self.pose.ndim == 2 or i is None:
            return self.pose
        return self.pose[np.clip(i, 0, len(self.pose) - 1)]

    def first(self):
        return self.pose if self.pose.ndim == 2 else self.pose[0]


def field(target, step=0):
    """The signed distance (a function of points in the thing's own frame at `step`) to the thing together
    with whatever is fixed to it (`target.also`): what a hand that holds it must stay out of."""
    if not getattr(target, "also", None):
        return target.shape.sdf
    M0 = target.M(step)
    parts = [(inv(o.M(step)) @ M0, o.shape.sdf) for o in target.also]

    def sdf(P):
        P = np.atleast_2d(P)
        d = target.shape.sdf(P)
        for S, f in parts:
            d = np.minimum(d, f(at(S, P)))
        return d
    return sdf


def mount(center, axis, up=(0.0, 0.0, 1.0)):
    """The 4 x 4 of a thing whose own +Z is `axis` and whose own +Y is `up` as far as the axis allows."""
    z = unit(axis)
    y = np.asarray(up, dtype=float)
    y = unit(y - z * (y @ z)) if np.linalg.norm(y - z * (y @ z)) > 1e-6 else unit(np.cross(z, X))
    return frame(axes(np.cross(y, z), y, z), np.asarray(center, dtype=float))


def turned(M, angle, axis=Z):
    """A mount turned about its own axis by an angle (radians) or a series of them: (4, 4) or (N, 4, 4)."""
    return M @ frame(rot(axis, np.asarray(angle, dtype=float)), np.zeros(3))


def rim(name, center, axis, radius, tube, angle=None, up=(0.0, 0.0, 1.0)):
    """A ring that turns about its axis. axis: from its centre towards the figure. angle: radians, one number
    or one per step, counted anticlockwise as the figure sees it."""
    M = mount(center, axis, up)
    t = Target(name, Rim(radius, tube), M if angle is None else turned(M, angle))
    a = None if angle is None else np.asarray(angle, dtype=float)
    t.turn = lambda i: 0.0 if a is None else float(a if a.ndim == 0 else a[int(np.clip(i, 0, len(a) - 1))])
    return t


def lever(name, pivot, direction, length, knob=0.022, angle=None, hinge=(1.0, 0.0, 0.0), shaft=0.007):
    """A lever with a ball on its end. It points along `direction` from `pivot` and swings about `hinge` by
    `angle` (radians, a number or a series). The target is the ball; `.shaft` is the bar under it. Each
    knows the other (`also`): a hand on the ball stays out of the shaft, a hand on the shaft out of the ball."""
    d = unit(direction)
    M = mount(np.asarray(pivot, dtype=float), d, up=np.cross(d, unit(hinge)))
    if angle is not None:
        M = M @ frame(rot(unit(np.linalg.inv(M[:3, :3]) @ unit(hinge)), np.asarray(angle, dtype=float)), np.zeros(3))
    top = M @ frame(np.eye(3), np.array([0.0, 0.0, float(length)]))
    t = Target(name, Ball(knob), top)
    t.shaft = Target(name + " shaft", Bar(shaft, length), M @ frame(np.eye(3), np.array([0.0, 0.0, 0.5 * length])))
    t.also, t.shaft.also = [t.shaft], [t]
    return t


# ---------------------------------------------------------------------- the hand
class Hand:
    """One gloved hand as joints and round segments. All of it in the hand's own frame (see the top)."""

    def __init__(self, side="R", length=0.190, breadth=0.090, cover="gloves", thick=None):
        self.side = "L" if str(side).upper().startswith("L") else "R"
        self.sg = 1.0 if self.side == "R" else -1.0
        self.length, self.breadth, self.cover = float(length), float(breadth), cover
        self.thick = GLOVE[cover] if thick is None else float(thick)
        kx, ky = self.length / 0.190, self.breadth / 0.090
        kz = 0.5 * (kx + ky)
        self.k = np.array([kx, ky, kz])
        self.joint, self.dir, self.len, self.rad = {}, {}, {}, {}
        for f in FINGERS:
            m, fan, lens, rads = HAND[f]
            self.joint[f] = np.array(m) * self.k
            self.dir[f] = rot(Z, fan * DEG) @ X
            self.len[f] = np.array(lens) * kx
            self.rad[f] = np.array(rads) * kz + self.thick
        t = HAND["thumb"]
        self.joint["thumb"] = np.array(t["base"]) * self.k
        d = unit(t["points"])
        n = np.array(t["nail"], dtype=float)
        self.dir["thumb"], self.nail = d, unit(n - d * (n @ d))
        self.len["thumb"] = np.array(t["lengths"]) * kx
        self.rad["thumb"] = np.array(t["radii"]) * kz + self.thick
        self.palm = HAND["palm"] * kz + self.thick
        self.mirror = np.diag([1.0, self.sg, 1.0, 1.0])
        self.rest = self.angles(REST_HAND)

    # ---- joint angles: {digit: 4 angles in radians}
    def angles(self, spec, over=False):
        """A pose from a table like GRIPS (degrees): the fingers' common angles plus each one's spread."""
        key = "over" if over else "open"
        fing = spec.get("finger_" + key, spec.get("finger"))
        q = {"thumb": np.array(spec.get("thumb_" + key, spec.get("thumb")), dtype=float) * DEG}
        for f, sp in zip(FINGERS, spec["spread"]):       # in a mitten the fingers lie side by side
            q[f] = np.array([0.0 if self.cover == "mittens" else sp, fing[1], fing[2], fing[3]], dtype=float) * DEG
        return q

    def clamp(self, q):
        out = {}
        for dg in DIGITS:
            lim = np.array(LIMITS["thumb" if dg == "thumb" else "finger"]) * DEG
            out[dg] = np.clip(q[dg], lim[:, 0], lim[:, 1])
        return out

    def chain(self, dg, a):
        """The three segments of a digit for angles a ((4,) or (N, 4)), in the frame of a RIGHT hand: the 4 x 4
        that carries each from the straight hand to the posed one."""
        a = np.asarray(a, dtype=float)
        j, d, L = self.joint[dg], self.dir[dg], self.len[dg]
        if dg == "thumb":
            ax = np.cross(self.nail, d)
            G1 = about(j, rot(X, -a[..., 1]) @ rot(Z, a[..., 0]))
        else:
            ax = np.cross(Z, d)
            G1 = about(j, rot(Z, a[..., 0]) @ rot(ax, a[..., 1]))
        G2 = G1 @ about(j + d * L[0], rot(ax, a[..., 2]))
        G3 = G2 @ about(j + d * (L[0] + L[1]), rot(ax, a[..., 3]))
        return G1, G2, G3

    def ends(self, dg):
        """The ends of a digit's three segments in the straight hand; the last one stops a radius short of the
        tip, so that the round end of the segment is the fingertip."""
        j, d, L, r = self.joint[dg], self.dir[dg], self.len[dg], self.rad[dg]
        c = np.concatenate([[0.0], np.cumsum(L)])
        c[3] -= r[2]
        return [(j + d * c[k], j + d * c[k + 1]) for k in range(3)]

    def segments(self, q, H=None):
        """Every round segment of the hand in pose q: [(part, k, a, b, radius)], k = 0, 1, 2 from the base of a
        digit; the palm is ("palm", -1, ...). In the hand's frame, or in the frame H carries it to."""
        H = self.mirror if H is None else H @ self.mirror
        out = []
        for dg in DIGITS:
            G = self.chain(dg, q[dg])
            for k, (a, b) in enumerate(self.ends(dg)):
                M = H @ G[k]
                out.append((dg, k, at(M, a), at(M, b), self.rad[dg][k]))
        for a, b, r in self.palm_parts():
            out.append(("palm", -1, at(H, a), at(H, b), r))
        return out

    def palm_parts(self):
        """The palm as round bars from the wrist end to each knuckle, and one across its heel (right hand)."""
        out = []
        for f in FINGERS:
            m = self.joint[f]
            out.append((np.array([0.014 * self.k[0], 0.55 * m[1], -0.003 * self.k[2]]), m, self.palm))
        out.append((np.array([0.024, -0.030, -0.005]) * self.k, np.array([0.024, 0.014, -0.005]) * self.k, self.palm * 1.12))
        return out


def _clear(segs, sdf, press=0.0, samples=65):
    """The least distance between the skin of each segment and a thing: {(part, k): metres}; negative means
    the segment is inside by that much. A segment is a round bar; its skin is `radius - press` from its axis."""
    out = {}
    u = np.linspace(0.0, 1.0, samples)[:, None]
    for part, k, a, b, r in segs:
        d = float(sdf(a + (b - a) * u).min()) - (r - press)
        out[(part, k)] = min(d, out.get((part, k), 1e9))
    return out


class Grip:
    """A hold that was solved: where the hand is on the thing (`H`, the hand's frame in the thing's own frame),
    the closed angles of every digit, how far they open on the way, and the numbers to check: `gap` (the
    largest distance of a finger's pad from the thing), `thumb_gap` (the same for the thumb's) and `inside`
    (how far any part of the hand is in the thing beyond the press), all in metres."""

    def __init__(self, hand, target, kind, H, q, s, spec, press):
        self.hand, self.target, self.kind, self.H, self.q, self.s, self.spec, self.press = hand, target, kind, H, q, s, spec, press
        self.measure()

    def measure(self):
        segs = self.hand.segments(self.q, self.H)
        c = _clear(segs, self.target.shape.sdf)
        for o in getattr(self.target, "also", ()):       # what is fixed to the thing counts as the thing: a pad or a thumb that lies
            cs = _clear(self.hand.segments(self.q, inv(o.first()) @ self.target.first() @ self.H), o.shape.sdf)     # on it holds, and nothing of the hand may be in it
            c = {k: min(v, cs[k]) for k, v in c.items()}
        self.clear = c
        # a pad should touch: the last segment of every finger. The thumb is told apart (`thumb_gap`): round a
        # tube it may rest against a finger a fraction of a millimetre from the thing, which is a hold too.
        pads = [c[(dg, 2)] for dg in FINGERS]
        self.thumb_gap = max(0.0, c[("thumb", 2)] + self.press)
        self.thumb_on = self.thumb_gap < 0.0005
        self.gap = max(0.0, max(pads) + self.press)
        self.inside = max(0.0, -min(c.values()) - self.press)
        return self

    def opened(self, share=OPENED):
        """The digits opened by a share of their closing: the shape the hand has on the way to this hold."""
        a, b = self.hand.angles(self.spec), self.hand.angles(self.spec, over=True)
        q = {}
        for dg in DIGITS:
            s = np.clip(self.s[dg] - share, 0.0, 1.0)
            q[dg] = a[dg] + (b[dg] - a[dg]) * np.repeat(s, [2, 1, 1])
        return q

    def line(self):
        return ("%s hand, %s on %s: largest gap of a pad %.2f mm, inside the thing beyond the %.1f mm press %.2f mm%s"
                % ("right" if self.hand.side == "R" else "left", self.kind, self.target.name, self.gap * 1e3,
                   self.press * 1e3, self.inside * 1e3, ", the thumb on it too" if self.thumb_gap < 5e-5 else
                   ", the thumb %.1f mm off it" % (self.thumb_gap * 1e3) if self.thumb_gap < 0.004 else ", the thumb lies free"))


# ---------------------------------------------------------------------- the body
class Arm:
    """One solved arm over N steps: shoulder S, elbow E, wrist W, the hand's rotation Rh, the angles in degrees
    (elbow, wrist flex, wrist side, forearm turn, swivel), `reach` (distance over arm length), `ok` and, where
    not, `why`; `D`: per bone the 4 x 4 that carries its rest position to its place at each step."""


class Body:
    """The measures of one seated person and what follows from them: joints, arm lengths, two hands.

    stature in metres; build -1 (slight) .. +1 (heavy) scales breadths and depths; seed draws a person's own
    proportions inside the spread of the table (None: the mean); recline: degrees the back leans from upright;
    cover: "gloves" or "mittens"; floor: how far the floor is below the seat (metres), for the legs."""

    def __init__(self, stature=1.76, build=0.0, seed=None, recline=8.0, cover="gloves", floor=0.30):
        self.stature, self.build, self.recline, self.cover, self.floor = float(stature), float(build), float(recline), cover, float(floor)
        self.seed = seed
        if not 1.45 <= self.stature <= 2.05:
            raise ValueError("operate: a stature of %.2f m is outside 1.45 to 2.05" % self.stature)
        rng = np.random.default_rng(seed) if seed is not None else None
        draw = {g: (float(np.clip(rng.standard_normal(), -2, 2)) if rng is not None else 0.0)
                for g in ("trunk", "breadth", "depth", "limbs", "hand", "head")}
        wide = 1.0 + 0.08 * float(np.clip(build, -1.5, 1.5))
        self.m = {}
        for name, (share, sd, group) in MEASURES.items():
            v = share * self.stature * (1.0 + sd * draw[group])
            self.m[name] = v * (wide if group in ("breadth", "depth") else 1.0)
        m, s = self.m, self.stature / 1.756
        lean = rot(X, self.recline * DEG)                # the back leans about the hips: the top goes to -Y
        hip = np.array([0.0, 0.118, 0.095]) * s

        def up(p):
            return hip + lean @ (np.asarray(p, dtype=float) - hip)
        self.up, self.lean_matrix = up, lean             # from the upright figure to the leaning one
        half = 0.5 * m["shoulder breadth"] - 0.012 * s
        J = {"pelvis": hip, "lumbar": up(np.array([0.0, 0.092, 0.185]) * s), "chest": up(np.array([0.0, 0.078, 0.335]) * s),
             "neck": up([0.0, 0.086 * s, m["neck base height"]]), "skull": up([0.0, 0.098 * s, m["neck base height"] + 0.075 * s]),
             "crown": up([0.0, 0.110 * s, m["sitting height"]])}
        for side, sg in (("R", 1.0), ("L", -1.0)):
            J["collar." + side] = up([sg * 0.022 * s, 0.128 * s, m["shoulder height"] - 0.020 * s])
            J["shoulder." + side] = up([sg * half, 0.072 * s, m["shoulder height"] - 0.042 * s])
            J["hip." + side] = hip + np.array([sg * 0.42 * m["hip breadth"], 0.012 * s, 0.0])
            knee = J["hip." + side] + m["thigh"] * np.array([sg * 0.10, np.cos(7 * DEG), np.sin(7 * DEG)]) / np.hypot(1.0, 0.10)
            J["knee." + side] = knee
            drop = min(m["shin"] * 0.98, knee[2] + self.floor - 0.085 * s)       # the ankle stands a little over the floor
            J["ankle." + side] = knee + np.array([sg * 0.01, np.sqrt(m["shin"] ** 2 - drop ** 2), -drop])
        self.J = J
        self.L1, self.L2 = m["upper arm"], m["forearm"]
        self.hands = {sd: Hand(sd, m["hand length"], m["hand breadth"], cover) for sd in SIDES}
        for h in self.hands.values():
            h.body = self
        self._bind = None

    def hand(self, side):
        return self.hands["L" if str(side).upper().startswith("L") else "R"]

    # ---- the trunk and the head
    def trunk(self, lean=None):
        """The trunk's bones for a lean: dict(pitch, roll, heave, head_pitch, head_roll, head_yaw), each a
        number or a series (radians, metres; + pitch forward, + roll to the right, + heave up, + yaw to the
        left). Returns {bone: 4 x 4 or (N, 4, 4)} that carries rest positions to their places."""
        lean = lean or {}
        g = lambda k: np.asarray(lean.get(k, 0.0), dtype=float)     # noqa: E731
        J = self.J
        pitch, roll = g("pitch"), g("roll")
        # the lower back takes most of a lean, the chest the rest; forward is a turn about -X
        Rs = rot(Y, 0.6 * roll) @ rot(X, -0.6 * pitch)
        Rc = rot(Y, 0.4 * roll) @ rot(X, -0.4 * pitch)
        heave = np.zeros(np.broadcast_shapes(pitch.shape, g("heave").shape) + (3,))
        heave[..., 2] = g("heave")
        spine = frame(np.eye(3), heave) @ about(J["lumbar"], Rs)
        chest = spine @ about(J["chest"], Rc)
        hp, hr, hy = g("head_pitch"), g("head_roll"), g("head_yaw")
        neck = chest @ about(J["neck"], rot(Z, 0.4 * hy) @ rot(Y, 0.4 * hr) @ rot(X, -0.4 * hp))
        head = neck @ about(J["skull"], rot(Z, 0.6 * hy) @ rot(Y, 0.6 * hr) @ rot(X, -0.6 * hp))
        return {"pelvis": np.eye(4), "spine": spine, "chest": chest, "neck": neck, "head": head}

    def respond(self, accel, rate, harness=True, helmet=True, strength=1.0):
        """How the trunk and the head answer to the acceleration of the seat. accel: (N, 3) in m/s2 in the
        seat's frame (right, forward, up), one row per step at `rate` steps a second. Returns the lean of
        `trunk` as series. Each part is the damped spring of RESPONSE; slowing down throws the body forward, a
        push to the left leans it to the right, a push up presses it down."""
        a = np.atleast_2d(np.asarray(accel, dtype=float)) * float(strength)
        if a.shape[1] != 3 or not np.isfinite(a).all():
            raise ValueError("operate: the acceleration must be (N, 3) finite numbers; it has shape %s and %d rows with a NaN or an "
                             "infinity (every later step would be lost with them: fill the gaps before you give it)"
                             % (a.shape, int((~np.isfinite(a)).any(axis=1).sum())))
        T, Hd = RESPONSE["torso" if harness else "torso free"], RESPONSE["head helmet" if helmet else "head"]
        tp = _spring(-a[:, 1] * T["pitch"], rate, T["hz"], T["damping"], T["pitch_limit"])
        tr = _spring(-a[:, 0] * T["roll"], rate, T["hz"], T["damping"], T["roll_limit"])
        th = _spring(-a[:, 2] * T["heave"], rate, T["hz"], T["damping"], T["heave_limit"])
        hp = _spring(-a[:, 1] * Hd["pitch"], rate, Hd["hz"], Hd["damping"], Hd["pitch_limit"]) - Hd["steady"] * tp
        hr = _spring(-a[:, 0] * Hd["roll"], rate, Hd["hz"], Hd["damping"], Hd["roll_limit"]) - Hd["steady"] * tr
        return dict(pitch=tp * DEG, roll=tr * DEG, heave=th * 1e-3, head_pitch=hp * DEG, head_roll=hr * DEG)

    # ---- the arm
    def reach_length(self, forward=True):
        """How far from the resting shoulder joint a wrist can be: the arm nearly straight, plus what the
        shoulder gives."""
        lo, hi = LIMITS["elbow"]
        d = np.sqrt(self.L1 ** 2 + self.L2 ** 2 + 2 * self.L1 * self.L2 * np.cos(lo * DEG))
        return d + (0.8 * SHOULDER["forward"] if forward else 0.0)

    def arm(self, side, W, Rh, chest=None, swivel=None, rate=None):
        """Solve one arm for wrist positions W (N, 3) and hand rotations Rh (N, 3, 3; the columns are the
        hand's X, Y, Z). chest: the chest bone's 4 x 4 (from `trunk`), which carries the shoulder. swivel:
        degrees the elbow is swung out from hanging straight down, to fix it; else it is chosen for comfort
        (near its natural place for where the hand is, the wrist near the middle of its range, the elbow clear
        of the trunk) and, over a series, smoothed. Nothing is refused here: see `ok` and `why` of the result."""
        side = "L" if str(side).upper().startswith("L") else "R"
        sg = 1.0 if side == "R" else -1.0
        W = np.atleast_2d(np.asarray(W, dtype=float))
        Rh = np.asarray(Rh, dtype=float).reshape(-1, 3, 3)
        if not np.isfinite(W).all() or not np.isfinite(Rh).all():
            raise ValueError("operate: the wrist and hand rotation must be finite")
        n = len(W)
        chest = np.eye(4) if chest is None else np.asarray(chest, dtype=float)
        S0, SC = at(chest, self.J["shoulder." + side]), at(chest, self.J["collar." + side])
        S0, SC = np.broadcast_to(S0, (n, 3)), np.broadcast_to(SC, (n, 3))
        arm_len = self.L1 + self.L2
        # the shoulder comes forward and up on a long reach
        v = W - S0
        far = np.linalg.norm(v, axis=1)
        g = np.clip((far / arm_len - SHOULDER["start"]) / (SHOULDER["full"] - SHOULDER["start"]), 0.0, 1.0)
        g = g * g * (3.0 - 2.0 * g)
        u = unit(v)
        give = np.stack([u[:, 0] * SHOULDER["side"], u[:, 1] * np.where(u[:, 1] > 0, SHOULDER["forward"], SHOULDER["back"]),
                         u[:, 2] * np.where(u[:, 2] > 0, SHOULDER["up"], SHOULDER["down"])], axis=1)
        Lc = np.linalg.norm(S0 - SC, axis=1, keepdims=True)
        S = SC + Lc * unit(S0 + g[:, None] * give - SC)
        # the triangle of the arm; a wrist too far or too near is brought to the nearest place the arm can reach
        lo, hi = LIMITS["elbow"]
        dmax = np.sqrt(self.L1 ** 2 + self.L2 ** 2 + 2 * self.L1 * self.L2 * np.cos(lo * DEG))
        dmin = np.sqrt(self.L1 ** 2 + self.L2 ** 2 + 2 * self.L1 * self.L2 * np.cos(hi * DEG))
        d0 = np.linalg.norm(W - S, axis=1)
        # At the shoulder there is no direction. Use a unit vector for the
        # nearest attainable pose so the miss still includes the folded length.
        nrm = np.where(d0[:, None] > 1e-12, unit(W - S), Y)
        d = np.clip(d0, dmin, dmax)
        Wr = S + nrm * d[:, None]
        a = (self.L1 ** 2 - self.L2 ** 2 + d * d) / (2.0 * d)
        rho = np.sqrt(np.maximum(self.L1 ** 2 - a * a, 1e-12))
        C = S + nrm * a[:, None]
        down = np.broadcast_to(-Z, (n, 3)) - nrm * (-nrm[:, 2:3])
        alt = np.broadcast_to(-Y, (n, 3)) - nrm * (-nrm[:, 1:2])
        regular = np.linalg.norm(down, axis=1, keepdims=True) > 0.15
        e1 = unit(np.where(regular, down, alt))
        e2 = sg * np.cross(e1, nrm)                      # outwards: +X for the right arm
        if rate and n > 1 and np.any(regular[1:] != regular[:-1]):
            # Measure changes of the reference pole in the elbow plane. Transport
            # the old pole by the shortest rotation taking one arm axis to the next.
            # Smooth the accumulated angle so changing poles does not snap the arm
            # even when the swivel itself barely moves.
            prev, cur = nrm[:-1], nrm[1:]
            dot = lambda x, y: np.sum(x * y, axis=1, keepdims=True)
            carried = e1[:-1] - (prev + cur) * dot(e1[:-1], cur) / np.maximum(1 + dot(prev, cur), 1e-12)
            delta = np.arctan2(-dot(carried, e2[1:]), dot(carried, e1[1:]))
            angle = np.cumsum(np.r_[0., delta.ravel()])
            correction = (smooth(angle, rate, 2.) - angle if n > 2 else -angle)[:, None]
            e1 = np.cos(correction) * e1 + np.sin(correction) * e2
            e2 = sg * np.cross(e1, nrm)

        def pose(phi):
            """Elbow, frames and wrist angles for swivel angles phi (N,) or (N, K)."""
            ph = phi[..., None]
            ex = (lambda v: v[:, None, :]) if phi.ndim == 2 else (lambda v: v)
            E = ex(C) + ex(rho[:, None]) * (np.cos(ph) * ex(e1) + np.sin(ph) * ex(e2))
            up_ = unit(E - ex(S))
            f = unit(ex(Wr) - E)
            th = unit(-up_ + f * np.sum(up_ * f, axis=-1, keepdims=True))      # the thumb's side in the middle position
            yf = sg * th
            F0 = axes(f, yf, np.cross(f, yf))
            rel = np.swapaxes(F0, -1, -2) @ (Rh[:, None] if phi.ndim == 2 else Rh)
            q = quat(rel)
            tau = 2.0 * np.arctan2(q[..., 1], q[..., 0])
            tau = (tau + np.pi) % (2 * np.pi) - np.pi
            hx = np.einsum("...ij,...j->...i", rot(X, -tau), rel[..., :, 0])   # the hand's X once the turn is taken out
            flex = np.arctan2(-hx[..., 2], hx[..., 0])
            dev = -sg * np.arcsin(np.clip(hx[..., 1], -1.0, 1.0))             # + towards the little finger
            return E, up_, f, F0, tau, flex, dev

        def cost(phi, E, flex, dev, turn, nat):
            c = ((phi - nat) / (35 * DEG)) ** 2 + (flex / (55 * DEG)) ** 2 + ((dev - 5 * DEG) / (22 * DEG)) ** 2 + (turn / (75 * DEG)) ** 2
            for val, (a_, b_) in ((flex, LIMITS["wrist flex"]), (dev, LIMITS["wrist side"]), (turn, LIMITS["forearm turn"])):
                # the cost rises steeply from 6 degrees before a limit, so that the elbow moves before the wrist is at its end
                c += 40.0 * (np.maximum(val - (b_ - 6.0) * DEG, 0.0) ** 2 + np.maximum((a_ + 6.0) * DEG - val, 0.0) ** 2) / (10 * DEG) ** 2
            # the elbow stays out of the trunk: an ellipse round the spine at the elbow's height
            pel, nk = self.J["pelvis"], self.J["neck"]
            k = np.clip((E[..., 2] - pel[2]) / (nk[2] - pel[2]), 0.0, 1.0)
            cy = pel[1] + (nk[1] - pel[1]) * k
            bx, by = 0.5 * self.m["chest breadth"] + 0.045, 0.5 * self.m["chest depth"] + 0.045
            inside = 1.0 - np.sqrt((E[..., 0] / bx) ** 2 + ((E[..., 1] - cy) / by) ** 2)
            return c + 300.0 * np.maximum(inside + 0.05, 0.0) ** 2 * (E[..., 2] < nk[2])

        # where an elbow hangs by itself: a little out, more when the hand is high or across the body
        nat = (22.0 + 30.0 * np.clip((W[:, 2] - S[:, 2] + 0.10) / 0.30, 0.0, 1.0)
               + 25.0 * np.clip((0.10 - sg * W[:, 0]) / 0.20, 0.0, 1.0)) * DEG
        if swivel is None:
            cand = np.arange(-40.0, 141.0, 4.0) * DEG
            E, _, _, _, tau, flex, dev = pose(np.broadcast_to(cand, (n, len(cand))))
            c = cost(cand[None, :], E, flex, dev, -sg * tau, nat[:, None])
            if n > 2 and rate:
                # over a series the elbow takes the easiest way through time, not the easiest place at each step:
                # moving it costs with the square of its speed, so it neither jumps nor is held where it hurts
                K = len(cand)
                apart = np.abs(cand[:, None] - cand[None, :]) / DEG
                move = 5e-6 * float(rate) * apart ** 2
                move[apart > max(4.0, 600.0 / float(rate)) + 1e-6] = 1e9      # at most 600 degrees a second: no leap past a bad place
                acc, back, cols = c[0].copy(), np.zeros((n, K), dtype=np.int16), np.arange(K)
                for i in range(1, n):
                    tot = acc[:, None] + move
                    back[i] = np.argmin(tot, axis=0)
                    acc = tot[back[i], cols] + c[i]
                k = np.empty(n, dtype=int)
                k[-1] = int(np.argmin(acc))
                for i in range(n - 1, 0, -1):
                    k[i - 1] = back[i, k[i]]
                phi = smooth(cand[k], rate, 2.0)
            else:
                k = np.clip(np.argmin(c, axis=1), 1, len(cand) - 2)
                i = np.arange(n)
                c0, c1, c2 = c[i, k - 1], c[i, k], c[i, k + 1]
                den = c0 - 2 * c1 + c2
                phi = cand[k] + np.clip(np.where(den > 1e-12, 0.5 * (c0 - c2) / np.maximum(den, 1e-12), 0.0), -0.5, 0.5) * 4.0 * DEG
        else:
            phi = np.broadcast_to(np.asarray(swivel, dtype=float) * DEG, (n,)).copy()
        E, up_, f, F0, tau, flex, dev = pose(phi)
        if n > 1:
            tau = np.unwrap(tau)
        turn = -sg * tau
        r = Arm()
        r.side, r.S, r.E, r.W, r.Rh, r.F0, r.tau = side, S, E, Wr, Rh, F0, tau
        r.elbow = np.arccos(np.clip((self.L1 ** 2 + self.L2 ** 2 - d * d) / (2 * self.L1 * self.L2), -1, 1))
        r.elbow = (np.pi - r.elbow) / DEG
        r.flex, r.dev, r.turn, r.swivel, r.reach = flex / DEG, dev / DEG, turn / DEG, phi / DEG, d0 / arm_len
        r.miss = np.linalg.norm(Wr - W, axis=1)
        r.far, r.dmin, r.dmax = d0, dmin, dmax
        over = lambda v, lim, slack=0.0: np.maximum(np.maximum(v - lim[1] - slack, lim[0] - slack - v), 0.0)   # noqa: E731
        r.excess = np.maximum.reduce([over(r.flex, LIMITS["wrist flex"]), over(r.dev, LIMITS["wrist side"]),
                                      over(r.turn, LIMITS["forearm turn"])])
        r.ok = (r.miss < 1e-9) & (r.excess <= SLACK)
        # the bones: what carries the rest position of each to its place
        hinge = unit(np.cross(up_, f))
        r.frames = {"upper_arm": frame(axes(hinge, up_, np.cross(hinge, up_)), S), "forearm": frame(F0, E),
                    "wrist": frame(F0 @ rot(X, tau), Wr), "hand": frame(Rh, Wr)}
        r.collar = (SC, S)
        return r

    def why(self, arm, i=None, t=None):
        """A sentence that says what stops the arm at step i (the first step that is not ok when None)."""
        bad = np.where(~arm.ok)[0]
        if not len(bad):
            return ""
        i = int(bad[0]) if i is None else int(i)
        who = "the %s hand" % ("right" if arm.side == "R" else "left")
        when = "" if t is None else " at %.2f s" % float(t)
        if arm.miss[i] > 1e-9:
            if arm.far[i] > arm.dmax:
                return ("operate: %s cannot reach its target%s: the wrist would be %.3f m from the shoulder and the arm reaches "
                        "%.3f m with the shoulder brought forward. Move the thing nearer or the seat towards it."
                        % (who, when, arm.far[i], arm.dmax))
            return ("operate: %s cannot hold its target%s: the wrist would be %.3f m from the shoulder, nearer than the folded "
                    "arm allows (%.3f m). Move the thing away or the seat back." % (who, when, arm.far[i], arm.dmin))
        name, val, lim = max((("the wrist would bend", arm.flex[i], LIMITS["wrist flex"]),
                              ("the wrist would tilt sideways", arm.dev[i], LIMITS["wrist side"]),
                              ("the forearm would turn", arm.turn[i], LIMITS["forearm turn"])),
                             key=lambda x: max(x[1] - x[2][1], x[2][0] - x[1]))
        return ("operate: %s cannot stay on its target%s: %s %.0f degrees and its range is %.0f to %.0f. Lay the hand "
                "otherwise on it (`roll=`, `oblique=`, `clock=` or `along=` of the hold), or let the thing move less."
                % (who, when, name, val, lim[0], lim[1]))

    def reach(self, side, wrist, rotation=None, palm=None, chest=None, swivel=None):
        """One arm to one place. wrist: where the wrist joint goes (3,). rotation: the hand's 3 x 3; without it
        the hand continues the forearm, its palm facing `palm` (a direction; default down). Returns the solved
        `Arm`; raises `Unreachable` with a sentence when the place is outside the arm's range."""
        W = np.asarray(wrist, dtype=float).reshape(1, 3)
        free = rotation is None and palm is None
        if rotation is None:
            a0 = self.arm(side, W, np.eye(3)[None], chest, swivel)
            f = unit(a0.W[0] - a0.E[0])
            p = np.asarray(palm if palm is not None else -Z, dtype=float)
            z = unit(-(p - f * (p @ f))) if np.linalg.norm(p - f * (p @ f)) > 1e-6 else a0.F0[0][:, 2]
            rotation = axes(f, np.cross(z, f), z)
        a = self.arm(side, W, np.asarray(rotation, dtype=float)[None], chest, swivel)
        if free and a.miss[0] < 1e-9 and not a.ok[0]:
            # No orientation requested. Let the hand rest in the forearm's
            # neutral frame at the solved elbow instead of over-turning it.
            a = self.arm(side, W, a.F0, chest, a.swivel)
        if not a.ok[0]:
            raise Unreachable(self.why(a, 0))
        return a

    # ---- holding
    def grip(self, side, target, kind="wrap", clock=None, along=0.0, roll=None, thumb=None, from_=None, oblique=None,
             press=PRESS, step=0, chest=None):
        """Close a hand on a thing. kind: "wrap" (a tube: rim, lever, bar, rope), "ball" (a knob), "flat" (a
        flat handle). Where on the thing: `clock` for a rim (hours as the figure sees it: 3 is its right, 12
        the top; default 3 for the right hand, 9 for the left), `along` for a bar or a handle (metres from its
        middle). How the hand lies round it is chosen so that the arm is at ease; fix it with `roll` (degrees
        about the tube, 0 = the back of the hand away from the rim's centre or along the bar's own X) and
        `thumb` (a direction in the seat's frame that the thumb's side should face); `from_`: for a ball, the
        direction (seat's frame) from the ball to the back of the hand (default: opposite its stem). `oblique`:
        degrees a tube lies slanting across the palm (default: 24 on a rim; on a bar, a lever or a rope 24, 12
        or 0, whichever leaves the wrist most room). `step`: the step of a moving thing at which the hand
        takes it; a bar or a lever that moves is held so that the arm is at ease over the whole of its way
        from that step on. What is fixed to the thing (`target.also`, a lever's shaft) is kept out of the
        hand as the thing itself is. Returns a `Grip`; prints nothing."""
        hand = self.hand(side)
        shape, M0 = target.shape, target.M(step)
        if kind not in GRIPS:
            raise ValueError("operate: no grip %r (one of %s)" % (kind, ", ".join(GRIPS)))
        spec = GRIPS[kind]
        slant = oblique is None
        oblique = float(spec.get("oblique", 0.0) if oblique is None else oblique)
        if clock is None:
            clock = 3.0 if hand.side == "R" else 9.0
        # a clock position is meant as the figure sees it at that step, whatever the rim has turned by then
        turn = float(target.turn(step)) if hasattr(target, "turn") else 0.0
        site = shape.site(clock=float(clock) + turn / (30.0 * DEG), along=along)
        R0 = M0[:3, :3]
        mcp = np.mean([hand.joint[f] for f in FINGERS], axis=0)

        def place(sign, psi, obl=oblique):
            """The hand's frame in the thing's frame for a way round (sign), a roll about it (psi) and a slant."""
            if site["t"] is None:                        # a ball: the palm sits on it from one direction
                z = unit(R0.T @ np.asarray(from_, dtype=float)) if from_ is not None else site["b"]
                e1 = unit(np.cross(z, X)) if abs(z @ X) < 0.9 else unit(np.cross(z, Y))
                x = np.cos(psi) * e1 + np.sin(psi) * np.cross(z, e1)
                R = axes(x, np.cross(z, x), z)
                c = np.array([mcp[0] - 0.030 * hand.k[0], hand.sg * (mcp[1] + 0.002), -(hand.palm + shape.r - press)])
            else:
                t, b1 = site["t"], site["b"]
                z = np.cos(psi) * b1 + np.sin(psi) * np.cross(t, b1)
                y = sign * t
                R = axes(np.cross(y, z), y, z) @ rot(Z, hand.sg * obl * DEG)
                c = np.array([mcp[0] - (0.6 * shape.r + 0.004), hand.sg * mcp[1], -(hand.palm + shape.r - press)])
            return frame(R, site["p"] - R @ c)

        Ms = M0[None]
        if target.pose.ndim == 3 and shape.kind != "rim":   # a bar that moves: the ease of its whole way from this step on, not of one step
            i0 = int(np.clip(step, 0, len(target.pose) - 1))
            Ms = target.pose[np.unique(np.linspace(i0, len(target.pose) - 1, 12).astype(int))]

        def ease_of(H):
            Hw = Ms @ H
            a = self.arm(hand.side, Hw[:, :3, 3], Hw[:, :3, :3], chest)
            c = float(((a.flex / 55) ** 2 + ((a.dev - 5) / 22) ** 2 + (a.turn / 75) ** 2 + 400.0 * a.miss + 0.5 * a.excess).max())
            if thumb is not None:
                c += 3.0 * (1.0 - float((M0 @ H)[:3, 1] @ unit(thumb)) * hand.sg)
            return c

        signs = (1.0,) if site["t"] is None else (1.0, -1.0)
        slants = (oblique,)
        if slant and oblique and site["t"] is not None and shape.kind != "rim":
            slants = (oblique, 0.5 * oblique, 0.0)       # a tube that is no rim may lie straighter across the palm
        if roll is not None:
            cands = [(s, float(roll) * DEG, o) for o in slants for s in signs]
        else:
            cands = [(s, p * DEG, o) for o in slants for s in signs for p in range(0, 360, 15)]
        costs = [ease_of(place(*c)) for c in cands]
        k, own = int(np.argmin(costs)), int(np.argmin(costs[:len(cands) // len(slants)]))
        best = cands[own if costs[own] <= costs[k] + 0.15 else k]      # the grip's own slant stays unless another is clearly easier
        if roll is None:
            best = min([(best[0], best[1] + p * DEG, best[2]) for p in range(-12, 13, 3)], key=lambda c: ease_of(place(*c)))
        H = place(*best)
        oblique = best[2]

        # the palm is laid on the thing: the hand is shifted along its own Z until the palm presses on it
        def palm_gap(dz):
            Hs = H @ frame(np.eye(3), np.array([0.0, 0.0, dz]))
            segs = [s for s in hand.segments(hand.rest, Hs) if s[0] == "palm"]
            return min(_clear(segs, shape.sdf, press).values())
        lo, hi = -0.03, 0.03
        if palm_gap(lo) < 0.0 < palm_gap(hi):
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if palm_gap(mid) < 0.0 else (lo, mid)
            H = H @ frame(np.eye(3), np.array([0.0, 0.0, hi]))
        q, s, spec = self._close(hand, field(target, step), H, spec, press, own=shape.sdf)     # the digits meet what is fixed to the thing too
        g = Grip(hand, target, kind, H, q, s, spec, press)
        g.clock, g.way, g.site_p, g.oblique = float(clock), best, site["p"], oblique
        return g

    def _close(self, hand, sdf, H, spec, press, own=None):
        """Close every digit from the grip's open pose towards its `over` pose; each joint stops where its
        segment meets the thing (or, for the thumb, a finger). sdf: everything a digit must stay out of (the
        thing and what is fixed to it); own: the thing itself, on which the thumb's pad should come to lie
        (default: sdf). Returns the angles and, per digit, how far each of its three joints went (0 open ..
        1 over)."""
        own = sdf if own is None else own
        a, b = hand.clamp(hand.angles(spec)), hand.clamp(hand.angles(spec, over=True))
        q, s = {}, {}
        groups = [(f,) for f in FINGERS]
        done = []                                        # segments of the digits already closed: the thumb may rest on them

        def others(P):
            d = sdf(P)
            for (a_, b_, r_) in done:
                ab = b_ - a_
                u = np.clip((P - a_) @ ab / max(ab @ ab, 1e-12), 0.0, 1.0)
                d = np.minimum(d, np.linalg.norm(P - (a_ + u[:, None] * ab), axis=1) - r_ + press)
            return d

        for group in groups + [("thumb",)]:
            field = others if group == ("thumb",) else sdf

            def clear(sv, frozen):
                out = [1e9, 1e9, 1e9]
                for dg in group:
                    ang = a[dg] + (b[dg] - a[dg]) * np.repeat(sv, [2, 1, 1])
                    segs = [x for x in hand.segments({**hand.rest, dg: ang}, H) if x[0] == dg]
                    for (_, k), v in _clear(segs, field, press).items():
                        out[k] = min(out[k], v)
                return [out[k] if k >= frozen else 1e9 for k in range(3)]

            sv, frozen = np.zeros(3), 0
            while frozen < 3:
                x0, hit = sv[frozen], None
                for x in np.r_[np.arange(x0 + 0.02, 1.0, 0.02), 1.0]:
                    t = sv.copy()
                    t[frozen:] = x
                    c = clear(t, frozen)
                    if min(c) < 0.0:
                        hit = (max(x0, x - 0.02), x)
                        break
                if hit is None:
                    sv[frozen:] = 1.0
                    break
                lo, hi = hit
                for _ in range(30):
                    mid = 0.5 * (lo + hi)
                    t = sv.copy()
                    t[frozen:] = mid
                    lo, hi = (lo, mid) if min(clear(t, frozen)) < 0.0 else (mid, hi)
                sv[frozen:] = lo
                t = sv.copy()
                t[frozen:] = hi
                frozen = int(np.argmin(clear(t, frozen))) + 1
            for dg in group:
                q[dg] = a[dg] + (b[dg] - a[dg]) * np.repeat(sv, [2, 1, 1])
                s[dg] = sv.copy()
                done += [(x[2], x[3], x[4]) for x in hand.segments({**hand.rest, dg: q[dg]}, H) if x[0] == dg]
        # The thumb: where the straight way from open to over ended in the air, look through its whole range for
        # the pose that lays its pad on the thing, clear of the fingers and the palm, and is nearest to a thumb
        # that opposes the fingers; the end joints then close what the search left.
        if min(_clear([x for x in hand.segments(q, H) if x[0] == "thumb" and x[1] == 2], own, press).values()) > 0.0005:
            done = done[:-3]                             # the fingers only
            palm = [(at(H @ hand.mirror, a_), at(H @ hand.mirror, b_), 0.8 * r_) for a_, b_, r_ in hand.palm_parts()]

            def body_of(P, parts):
                d = np.full(len(P), 1e9)
                for (a_, b_, r_) in parts:
                    ab = b_ - a_
                    u = np.clip((P - a_) @ ab / max(ab @ ab, 1e-12), 0.0, 1.0)
                    d = np.minimum(d, np.linalg.norm(P - (a_ + u[:, None] * ab), axis=1) - r_ + press)
                return d

            lim = np.array(LIMITS["thumb"]) * DEG
            grid = np.stack(np.meshgrid(*[np.linspace(lo, hi, k) for (lo, hi), k in zip(lim, (10, 10, 6, 6))],
                                        indexing="ij"), -1).reshape(-1, 4)
            Hm, G = H @ hand.mirror, hand.chain("thumb", grid)
            u = np.linspace(0.0, 1.0, 7)
            free, on = np.full(len(grid), 1e9), {}
            for k, (p0, p1) in enumerate(hand.ends("thumb")):
                M = Hm @ G[k]
                A0, A1 = M[:, :3, :3] @ p0 + M[:, :3, 3], M[:, :3, :3] @ p1 + M[:, :3, 3]
                P = (A0[:, None, :] + (A1 - A0)[:, None, :] * u[None, :, None]).reshape(-1, 3)
                r = hand.rad["thumb"][k] - press
                on[k] = own(P).reshape(len(grid), -1).min(axis=1) - r
                c = np.minimum(on[k], body_of(P, done).reshape(len(grid), -1).min(axis=1) - r)
                if own is not sdf:                       # what is fixed to the thing is in the thumb's way like the fingers
                    c = np.minimum(c, sdf(P).reshape(len(grid), -1).min(axis=1) - r)
                if k:
                    c = np.minimum(c, body_of(P, palm).reshape(len(grid), -1).min(axis=1) - r)
                free = np.minimum(free, c)
            want = np.array([15.0, 50.0, 25.0, 35.0]) * DEG
            cost = (np.maximum(on[2], 0.0) + 0.2 * np.clip(on[1], 0.0, 0.02)
                    + 0.002 * (((grid - want) / (lim[:, 1] - lim[:, 0])) ** 2).sum(axis=1))
            cost[free < -1e-4] = 1e9
            # The grid is a cheap screen. Recheck close candidates, including
            # the intervals between its seven samples, before closing the thumb.
            u = np.linspace(0.0, 1.0, 65)

            def clear(ang):
                segs = [x for x in hand.segments({**hand.rest, "thumb": ang}, H) if x[0] == "thumb"]
                c = _clear(segs, sdf, press)
                for (dg_, k_, a_, b_, r_) in segs:
                    P = a_ + (b_ - a_) * u[:, None]
                    c[(dg_, k_)] = min(c[(dg_, k_)], float(body_of(P, done + (palm if k_ else [])).min()) - (r_ - press))
                return c

            for index in np.argsort(cost):
                if cost[index] >= 1e8:
                    break
                best = grid[index].copy()
                if min(clear(best).values()) < -1e-6:
                    continue
                for j in (3, 2):                             # close the end joint, then the knuckle, onto the thing
                    lo, hi = best[j], lim[j, 1]
                    t = best.copy()
                    t[j] = hi
                    if min(clear(t).values()) >= 0.0:
                        continue
                    for _ in range(30):
                        t[j] = 0.5 * (lo + hi)
                        lo, hi = (t[j], hi) if min(clear(t).values()) >= 0.0 else (lo, t[j])
                    best[j] = lo
                    break
                pad = _clear([x for x in hand.segments({**hand.rest, "thumb": best}, H) if x[0] == "thumb" and x[1] == 2],
                             own, press)
                if min(pad.values()) < 0.003:
                    q["thumb"], s["thumb"] = best, np.full(3, 0.8)
                    spec = dict(spec, thumb_over=tuple((a["thumb"] + (best - a["thumb"]) / 0.8) / DEG))
                break
        return q, s, spec

    # ---- the pose the meshes are built in
    def bind(self, wrists=None):
        """The pose the figure is modelled in: both hands in front of the chest as if on a rim, the hands
        half open. wrists: {"R": (3,), "L": (3,)} to model it nearer to where the hands will work; give them
        once, before the figure is built and before a plan is solved."""
        if self._bind is None or wrists is not None:
            s = self.stature / 1.756
            poses = {}
            for side, sg in (("R", 1.0), ("L", -1.0)):
                w = np.asarray((wrists or {}).get(side, (sg * 0.20 * s, self.J["shoulder." + side][1] + 0.40 * s,
                                                         self.J["shoulder." + side][2] - 0.10 * s)), dtype=float)
                a0 = self.arm(side, w[None], np.eye(3)[None])
                f = unit(a0.W[0] - a0.E[0])
                z = unit(np.array([sg * 0.75, 0.0, 0.66]) - f * (np.array([sg * 0.75, 0.0, 0.66]) @ f))    # the back of the hand out and up
                poses[side] = self.arm(side, w[None], axes(f, np.cross(z, f), z)[None])
            self._bind = dict(arms=poses, hands={sd: self.hands[sd].rest for sd in SIDES})
        return self._bind

    def bones(self):
        """The skeleton in the pose the figure is modelled in: [(name, parent, head, tail, the direction its
        own Z faces)], in the seat's frame. The trunk, then per side the arm and the digits."""
        J, b = self.J, self.bind()
        out = [("pelvis", None, J["pelvis"], J["lumbar"], Y), ("spine", "pelvis", J["lumbar"], J["chest"], Y),
               ("chest", "spine", J["chest"], J["neck"], Y), ("neck", "chest", J["neck"], J["skull"], Y),
               ("head", "neck", J["skull"], J["crown"], Y)]
        for side in SIDES:
            a, hand = b["arms"][side], self.hands[side]
            n = lambda s: "%s.%s" % (s, side)            # noqa: E731
            S, E, W = a.S[0], a.E[0], a.W[0]
            Rh = a.Rh[0]
            out += [(n("clavicle"), "chest", J["collar." + side], S, Z),
                    (n("upper_arm"), n("clavicle"), S, E, a.frames["upper_arm"][0][:3, 2]),
                    (n("forearm"), n("upper_arm"), E, W, a.frames["forearm"][0][:3, 2]),
                    (n("wrist"), n("forearm"), E + 0.55 * (W - E), W, a.frames["wrist"][0][:3, 2]),
                    (n("hand"), n("wrist"), W, W + Rh[:, 0] * 0.45 * hand.length, Rh[:, 2])]
            Hr = a.frames["hand"][0] @ hand.mirror
            for dg in DIGITS:
                G = hand.chain(dg, b["hands"][side][dg])
                back = hand.nail if dg == "thumb" else Z
                j, d, L = hand.joint[dg], hand.dir[dg], hand.len[dg]
                c = np.concatenate([[0.0], np.cumsum(L)])
                for k in range(3):
                    M = Hr @ G[k]
                    out.append((n("%s.%d" % (dg, k + 1)), n("%s.%d" % (dg, k)) if k else n("hand"),
                                at(M, j + d * c[k]), at(M, j + d * c[k + 1]), M[:3, :3] @ back))
        return out


def _spring(u, rate, hz, damping, limit):
    """A damped spring that follows `u` (what it would settle at), stepped exactly at `rate`, then stopped
    softly at `limit` (lowest, highest): what goes beyond a limit runs into it without a corner."""
    u = np.asarray(u, dtype=float)
    sub = max(1, int(np.ceil(240.0 / rate)))             # a slow series is stepped finer between its samples
    dt = 1.0 / (rate * sub)
    w = 2.0 * np.pi * hz
    wd = w * np.sqrt(max(1e-9, 1.0 - damping * damping))
    e, c, s = np.exp(-damping * w * dt), np.cos(wd * dt), np.sin(wd * dt)
    A = e * np.array([[c + damping * w / wd * s, s / wd], [-w * w / wd * s, c - damping * w / wd * s]])
    B = (np.eye(2) - A)[:, 0]
    z = np.array([u[0], 0.0])                            # it starts settled on the first sample
    out = np.empty(len(u))
    for i in range(len(u)):
        out[i] = z[0]
        nxt = u[min(i + 1, len(u) - 1)]
        for k in range(sub):
            z = A @ z + B * (u[i] + (nxt - u[i]) * (k / sub))
    lo, hi = limit
    return np.where(out >= 0, hi * np.tanh(out / hi), lo * np.tanh(out / lo))
