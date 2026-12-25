# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""mocap.py: motion-capture clips (BVH) -> retargeted, foot-locked, loopable actions for figures.py. numpy only, no bpy.

    ~/blender/4.5/python/bin/python3.11 mocap.py describe CLIP.bvh      # what a clip does, second by second

What it does, in order (every step is a function you can call alone):
  load_bvh          parse a BVH file; world rotation of every joint and the root track, converted to Blender axes
                    (Z up, the figure faces -Y, its left is +X) and metres.
  retarget          world-space transfer onto the figure skeleton (SKELETON below, an A-pose): the world rotation
                    of each of our bones is  W_b(t) = G_src(t) * G_ref^-1 , where G_ref turns the source rest
                    pose into our rest pose (bone directions matched one by one). The root track is scaled by
                    the leg-length ratio. Proportions of the capture subject do not enter. The joint names of
                    the source are a table (SOURCE: the names of the CMU database's BVH conversion); a library
                    with other names passes its own table.
  find_cycle        for walks: the start and the period (at the clip's rate) that close best, resampled to N
                    keys and closed exactly (the mismatch is spread over the cycle).
  footlock          contacts from heel / ball height and speed; the planted point (heel first, then the ball) is
                    pinned in the world, the leg is solved again with two-bone IK, the pelvis follows if the leg
                    is too short. Returns the slide before and after in millimetres.
  override          blend authored bone directions over the clip (an arm on a handle, a head turned down).
  stair_action      a stair-climbing cycle from a baked walk cycle, for a given rise and run (one tread per step).
An action is a dict / .npz:  names (B), quat (F,B,4 world-delta wxyz), root (F,3), fps, cyclic (0/1),
velocity (3: metres per second of the removed mean travel, cyclic only), contact (F,2 left/right), meta.
Ported from an earlier exploration (B4); the mathematics is unchanged.
"""
import os
import sys
import json
import numpy as np

UNIT = 0.0254 / 0.45          # length unit of the CMU database's files in metres (a library may give its own)
FPS = 24.0

# ------------------------------------------------------------------------------------------ the figure skeleton
# name: (parent, head, tail) in metres, rest pose, facing -Y, left = +X. A man of 1.76 m. figures.py builds the
# armature and the body from this table, so that bake and scene always agree.
_A = np.array([0.530, 0.0, -0.848])          # arm direction in the A-pose (58 degrees below horizontal)


def _arm(side):
    s = 1.0 if side == 'L' else -1.0
    d = _A * np.array([s, 1, 1])
    sh = np.array([s * 0.172, 0.0, 1.432])
    el = sh + d * 0.285
    wr = el + d * 0.255
    return {
        'shoulder.' + side: ('chest', (s * 0.025, 0.0, 1.445), tuple(sh)),
        'upper_arm.' + side: ('shoulder.' + side, tuple(sh), tuple(el)),
        'forearm.' + side: ('upper_arm.' + side, tuple(el), tuple(wr)),
        'hand.' + side: ('forearm.' + side, tuple(wr), tuple(wr + d * 0.10)),
    }


def _leg(side):
    s = 1.0 if side == 'L' else -1.0
    x = s * 0.092
    return {
        'thigh.' + side: ('hips', (x, 0.0, 0.925), (x, 0.0, 0.495)),
        'shin.' + side: ('thigh.' + side, (x, 0.0, 0.495), (x, 0.0, 0.085)),
        'foot.' + side: ('shin.' + side, (x, 0.0, 0.085), (x, -0.135, 0.022)),
        'toe.' + side: ('foot.' + side, (x, -0.135, 0.022), (x, -0.205, 0.022)),
    }


SKELETON = {
    'hips': (None, (0.0, 0.0, 0.975), (0.0, 0.0, 1.07)),
    'spine': ('hips', (0.0, 0.0, 1.07), (0.0, 0.0, 1.20)),
    'spine2': ('spine', (0.0, 0.0, 1.20), (0.0, 0.0, 1.33)),
    'chest': ('spine2', (0.0, 0.0, 1.33), (0.0, 0.0, 1.47)),
    'neck': ('chest', (0.0, 0.0, 1.47), (0.0, -0.012, 1.565)),
    'head': ('neck', (0.0, -0.012, 1.565), (0.0, -0.012, 1.76)),
}
for _s in 'LR':
    SKELETON.update(_arm(_s))
    SKELETON.update(_leg(_s))
NAMES = list(SKELETON)
PARENT = [NAMES.index(SKELETON[n][0]) if SKELETON[n][0] else -1 for n in NAMES]
HEAD = np.array([SKELETON[n][1] for n in NAMES], float)
TAIL = np.array([SKELETON[n][2] for n in NAMES], float)
IDX = {n: i for i, n in enumerate(NAMES)}
SOLE = {  # two points of each sole in the rest pose: heel and ball (z = 0 is the ground)
    'L': (np.array([0.092, 0.050, 0.0]), np.array([0.092, -0.135, 0.0])),
    'R': (np.array([-0.092, 0.050, 0.0]), np.array([-0.092, -0.135, 0.0])),
}
# our bone <- CMU joint whose world rotation it takes (cgspeed BVH names)
SOURCE = {
    'hips': 'Hips', 'spine': 'LowerBack', 'spine2': 'Spine', 'chest': 'Spine1', 'neck': 'Neck1', 'head': 'Head',
    'shoulder.L': 'LeftShoulder', 'upper_arm.L': 'LeftArm', 'forearm.L': 'LeftForeArm', 'hand.L': 'LeftHand',
    'shoulder.R': 'RightShoulder', 'upper_arm.R': 'RightArm', 'forearm.R': 'RightForeArm', 'hand.R': 'RightHand',
    'thigh.L': 'LeftUpLeg', 'shin.L': 'LeftLeg', 'foot.L': 'LeftFoot', 'toe.L': 'LeftToeBase',
    'thigh.R': 'RightUpLeg', 'shin.R': 'RightLeg', 'foot.R': 'RightFoot', 'toe.R': 'RightToeBase',
}


# ------------------------------------------------------------------------------------------------ small maths
def _unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def axis_rot(axis, a):
    """Rotation matrices (...,3,3) about 'X', 'Y' or 'Z' by angles a (radians)."""
    a = np.asarray(a, float)
    c, s = np.cos(a), np.sin(a)
    R = np.zeros(a.shape + (3, 3))
    i = 'XYZ'.index(axis)
    j, k = (i + 1) % 3, (i + 2) % 3
    R[..., i, i] = 1
    R[..., j, j] = c
    R[..., k, k] = c
    R[..., j, k] = -s
    R[..., k, j] = s
    return R


def minrot(a, b):
    """Smallest rotation matrices that turn unit vectors a into b (broadcast over leading axes)."""
    a, b = _unit(a), _unit(b)
    a, b = np.broadcast_arrays(a, b)
    v = np.cross(a, b)
    c = np.sum(a * b, axis=-1)
    K = np.zeros(a.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2] = -v[..., 2], v[..., 1]
    K[..., 1, 0], K[..., 1, 2] = v[..., 2], -v[..., 0]
    K[..., 2, 0], K[..., 2, 1] = -v[..., 1], v[..., 0]
    f = 1.0 / np.maximum(1.0 + c, 1e-9)
    return np.eye(3) + K + (K @ K) * f[..., None, None]


def mat2quat(M):
    """(...,3,3) -> (...,4) wxyz, w >= 0."""
    M = np.asarray(M, float)
    q = np.empty(M.shape[:-2] + (4,))
    t = M[..., 0, 0] + M[..., 1, 1] + M[..., 2, 2]
    q[..., 0] = np.sqrt(np.maximum(1 + t, 0)) / 2
    q[..., 1] = np.sqrt(np.maximum(1 + M[..., 0, 0] - M[..., 1, 1] - M[..., 2, 2], 0)) / 2
    q[..., 2] = np.sqrt(np.maximum(1 - M[..., 0, 0] + M[..., 1, 1] - M[..., 2, 2], 0)) / 2
    q[..., 3] = np.sqrt(np.maximum(1 - M[..., 0, 0] - M[..., 1, 1] + M[..., 2, 2], 0)) / 2
    q[..., 1] = np.copysign(q[..., 1], M[..., 2, 1] - M[..., 1, 2])
    q[..., 2] = np.copysign(q[..., 2], M[..., 0, 2] - M[..., 2, 0])
    q[..., 3] = np.copysign(q[..., 3], M[..., 1, 0] - M[..., 0, 1])
    return _unit(q)


def quat2mat(q):
    q = _unit(q)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    M = np.empty(q.shape[:-1] + (3, 3))
    M[..., 0, 0] = 1 - 2 * (y * y + z * z)
    M[..., 0, 1] = 2 * (x * y - z * w)
    M[..., 0, 2] = 2 * (x * z + y * w)
    M[..., 1, 0] = 2 * (x * y + z * w)
    M[..., 1, 1] = 1 - 2 * (x * x + z * z)
    M[..., 1, 2] = 2 * (y * z - x * w)
    M[..., 2, 0] = 2 * (x * z - y * w)
    M[..., 2, 1] = 2 * (y * z + x * w)
    M[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return M


def slerp(q0, q1, t):
    """Quaternion slerp, broadcast; t scalar or array (...,)."""
    q0, q1 = _unit(q0), _unit(q1)
    d = np.sum(q0 * q1, axis=-1, keepdims=True)
    q1 = np.where(d < 0, -q1, q1)
    d = np.clip(np.abs(d), 0, 1)
    th = np.arccos(d)
    t = np.asarray(t, float)[..., None] if np.ndim(t) else np.full(d.shape, float(t))
    s = np.sin(th)
    small = s < 1e-6
    a = np.where(small, 1 - t, np.sin((1 - t) * th) / np.where(small, 1, s))
    b = np.where(small, t, np.sin(t * th) / np.where(small, 1, s))
    return _unit(a * q0 + b * q1)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ------------------------------------------------------------------------------------------------------- BVH
def load_bvh(path, unit=None):
    """Returns dict: names, parent, offset (J,3 Blender axes, m), G (F,J,3,3 world rotations, Blender axes),
    root (F,3 m), fps."""
    tok = open(path, errors='replace').read().split()
    names, parent, offset, chans = [], [], [], []
    stack, i, cur = [], 0, -1
    end_site = False
    while tok[i] != 'MOTION':
        t = tok[i]
        if t in ('ROOT', 'JOINT'):
            names.append(tok[i + 1])
            parent.append(stack[-1] if stack else -1)
            offset.append((0, 0, 0))
            chans.append([])
            cur = len(names) - 1
            i += 2
        elif t == 'End':
            end_site = True
            i += 2
        elif t == '{':
            stack.append(cur if not end_site else -2)
            i += 1
        elif t == '}':
            if stack.pop() == -2:
                end_site = False
            cur = stack[-1] if stack else -1
            i += 1
        elif t == 'OFFSET':
            if not end_site:
                offset[cur] = tuple(float(v) for v in tok[i + 1:i + 4])
            i += 4
        elif t == 'CHANNELS':
            n = int(tok[i + 1])
            chans[cur] = tok[i + 2:i + 2 + n]
            i += 2 + n
        else:
            i += 1
    nf = int(tok[i + 2])
    dt = float(tok[i + 5])
    data = np.array(tok[i + 6:], float).reshape(nf, -1)
    J = len(names)
    C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)      # BVH (Y up, faces +Z) -> Blender (Z up, faces -Y)
    G = np.zeros((nf, J, 3, 3))
    root = np.zeros((nf, 3))
    col = 0
    for j in range(J):
        R = np.broadcast_to(np.eye(3), (nf, 3, 3)).copy()
        for ch in chans[j]:
            v = data[:, col]
            col += 1
            if ch.endswith('position'):
                root[:, 'XYZ'.index(ch[0])] = v
            else:
                R = R @ axis_rot(ch[0], np.radians(v))
        G[:, j] = R if parent[j] < 0 else G[:, parent[j]] @ R
    G = C @ G @ C.T
    unit = UNIT if unit is None else float(unit)
    return dict(names=names, parent=parent, offset=np.array(offset) @ C.T * unit, G=G,
                root=root @ C.T * unit, fps=1.0 / dt, path=path)


def _child_dir(src, joint):
    """Rest direction of the segment that joint rotates (mean offset of its children)."""
    j = src['names'].index(joint)
    kids = [k for k, p in enumerate(src['parent']) if p == j]
    v = np.zeros(3)
    for k in kids:
        v = v + src['offset'][k]
    return v


def retarget(src, joints=None):
    """World-delta rotations of our bones, (F,B,3,3), and the root track (F,3) for our skeleton.
    joints: {our bone: joint name of the source}; default SOURCE."""
    SOURCE = dict(globals()['SOURCE'], **(joints or {}))
    F = src['G'].shape[0]
    W = np.zeros((F, len(NAMES), 3, 3))
    for b, n in enumerate(NAMES):
        j = src['names'].index(SOURCE[n])
        ours = TAIL[b] - HEAD[b]
        theirs = _child_dir(src, SOURCE[n])
        if n == 'hips' or np.linalg.norm(theirs) < 1e-6:
            Gref = np.eye(3)
        elif n.startswith('toe'):
            Gref = np.eye(3)
        else:
            Gref = minrot(theirs, ours)        # source rest direction -> our rest direction
        W[:, b] = src['G'][:, j] @ Gref.T
    # the toes of the CMU rest pose point down the leg; take the foot's reference for them
    for s in 'LR':
        jf = src['names'].index(SOURCE['foot.' + s])
        Gref = minrot(_child_dir(src, SOURCE['foot.' + s]), TAIL[IDX['foot.' + s]] - HEAD[IDX['foot.' + s]])
        jt = src['names'].index(SOURCE['toe.' + s])
        W[:, IDX['toe.' + s]] = src['G'][:, jt] @ Gref.T
    # root: scale by leg length
    def leg(side):
        s_ = side[0]
        return np.linalg.norm(_child_dir(src, SOURCE['thigh.' + s_])) + np.linalg.norm(_child_dir(src, SOURCE['shin.' + s_]))
    ours = np.linalg.norm(TAIL[IDX['thigh.L']] - HEAD[IDX['thigh.L']]) + np.linalg.norm(TAIL[IDX['shin.L']] - HEAD[IDX['shin.L']])
    k = ours / (0.5 * (leg('Left') + leg('Right')))
    root = src['root'] * k
    return W, root, k


def fk(W, root, heads=HEAD):
    """Bone heads (F,B,3) from world-delta rotations and the root track (hips head).
    For another build of this rig supply its rest heads in NAMES order."""
    F = W.shape[0]
    P = np.zeros((F, len(NAMES), 3))
    for b in range(len(NAMES)):
        p = PARENT[b]
        if p < 0:
            P[:, b] = root
        else:
            P[:, b] = P[:, p] + np.einsum('fij,j->fi', W[:, p], heads[b] - heads[p])
    return P


def sole_points(W, P, side):
    f = IDX['foot.' + side]
    heel = P[:, f] + np.einsum('fij,j->fi', W[:, f], SOLE[side][0] - HEAD[f])
    ball = P[:, f] + np.einsum('fij,j->fi', W[:, f], SOLE[side][1] - HEAD[f])
    return heel, ball


def level_feet(W, root, fps):
    """The capture subject's foot bone and ours differ in pitch: when his sole is flat ours is not. Measure the
    pitch of our sole in the frames where the foot stands (low and slow) and take it out, per foot.
    Returns W and the two angles in degrees."""
    W = W.copy()
    out = []
    P = fk(W, root)
    for s in 'LR':
        heel, ball = sole_points(W, P, s)
        low = np.minimum(heel[:, 2], ball[:, 2])
        g = np.percentile(low, 5)
        spd = np.linalg.norm(np.gradient((heel + ball)[:, :2] / 2, axis=0), axis=1) * fps
        ok = (heel[:, 2] < g + 0.06) & (ball[:, 2] < g + 0.06) & (spd < 0.25)
        if ok.sum() < 5:
            out.append(0.0)
            continue
        dz = ball[ok, 2] - heel[ok, 2]
        dxy = np.linalg.norm((ball - heel)[ok, :2], axis=1)
        th = float(np.median(np.arctan2(dz, dxy)))
        R = axis_rot('X', th)
        for b in ('foot.' + s, 'toe.' + s):
            W[:, IDX[b]] = W[:, IDX[b]] @ R
        out.append(float(np.degrees(th)))
    return W, out


def turn(W, root, angle, origin=None):
    """Rotate a whole motion about the vertical axis."""
    R = axis_rot('Z', angle)
    o = np.zeros(3) if origin is None else np.asarray(origin, float)
    return R @ W, (root - o) @ R.T


def resample(W, root, times):
    """Sample at fractional frame indices (slerp of the world deltas, lerp of the root)."""
    times = np.asarray(times, float)
    i0 = np.clip(np.floor(times).astype(int), 0, W.shape[0] - 2)
    f = np.clip(times - i0, 0, 1)
    q = slerp(mat2quat(W[i0]), mat2quat(W[i0 + 1]), np.broadcast_to(f[:, None], (len(times), W.shape[1])))
    return quat2mat(q), root[i0] * (1 - f[:, None]) + root[i0 + 1] * f[:, None]


def mirror(W, root):
    """Left-right mirror of a motion (swap .L/.R, reflect X)."""
    S = np.diag([-1.0, 1.0, 1.0])
    W2 = np.empty_like(W)
    for b, n in enumerate(NAMES):
        o = n[:-1] + ('R' if n.endswith('L') else 'L') if n[-2:] in ('.L', '.R') else n
        W2[:, b] = S @ W[:, IDX[o]] @ S
    return W2, root * np.array([-1.0, 1.0, 1.0])


# ---------------------------------------------------------------------------------------------------- cycles
def find_cycle(W, root, fps, tmin=0.85, tmax=1.5, lo=0.1, hi=0.9, start=None):
    """Best closing start frame and period (in source frames) of a walk. Returns (t0, period, cost)."""
    F = W.shape[0]
    q = mat2quat(W)
    q = q * np.sign(q[..., :1] + 1e-12)
    pmin, pmax = int(tmin * fps), int(tmax * fps)
    best = (None, None, 1e9)
    starts = range(int(F * lo), int(F * hi)) if start is None else [start]
    vel = np.gradient(root, axis=0)
    for t0 in starts:
        t1 = np.arange(t0 + pmin, min(t0 + pmax, F - 1))
        if len(t1) == 0:
            continue
        d = 1 - np.abs(np.sum(q[t0][None] * q[t1], axis=-1))          # (n,B)
        # heading drift is allowed: compare relative to the hips' heading? straight walks: keep it simple
        c = d.sum(axis=1) + 4.0 * np.abs(root[t1, 2] - root[t0, 2]) + 0.5 * np.linalg.norm(vel[t1] - vel[t0], axis=1) * fps / 10
        k = int(np.argmin(c))
        if c[k] < best[2]:
            best = (t0, int(t1[k] - t0), float(c[k]))
    return best


def make_cycle(W, root, fps, t0, period, n=None):
    """One closed cycle with n+1 keys (key n == key 0 moved by the stride). Returns W, root, seconds."""
    T = period / fps
    n = n or int(round(T * FPS))
    times = t0 + np.arange(n + 1) * period / n
    Wc, rc = resample(W, root, times)
    q = mat2quat(Wc)
    # spread the mismatch between the last and the first key over the cycle
    w = np.linspace(0, 1, n + 1)
    for b in range(q.shape[1]):
        target = q[0, b]
        fixed = np.empty_like(q[:, b])
        for i in range(n + 1):
            # delta that takes key n to key 0, applied in proportion to w
            dq = _qmul(target, _qinv(q[n, b]))
            part = slerp(np.array([1.0, 0, 0, 0]), dq, w[i])
            fixed[i] = _qmul(part, q[i, b])
        q[:, b] = fixed
    stride = rc[n] - rc[0]
    drift = stride.copy()
    # heading: the stride direction becomes -Y, the sideways and vertical drift is removed
    ang = np.arctan2(stride[0], -stride[1])            # angle of the stride from -Y, about Z
    Wc = quat2mat(q)
    Wc, rc = turn(Wc, rc - rc[0] * np.array([1, 1, 0]), -ang)
    stride = rc[n] - rc[0]
    rc = rc - np.outer(w, stride * np.array([1.0, 0.0, 1.0]))
    return Wc, rc, T, drift


def _qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def _qinv(a):
    return np.array([a[0], -a[1], -a[2], -a[3]])


def tile(W, root, k=3):
    """Repeat a closed cycle (n+1 keys) k times -> k*n+1 keys, the root advancing by the stride."""
    n = W.shape[0] - 1
    stride = root[n] - root[0]
    Ws = [W[:n]] * k + [W[n:]]
    rs = [root[:n] + stride * i for i in range(k)] + [root[n:] + stride * (k - 1)]
    return np.concatenate(Ws), np.concatenate(rs)


# ------------------------------------------------------------------------------------------------- foot lock
def footlock(W, root, fps=FPS, zthr=0.04, vthr=0.75, blend=3, ground=None, passes=3):
    """Pin planted feet. Returns W, root, contact (F,2), report dict (slide in mm before / after)."""
    W, root = W.copy(), root.copy()
    F = W.shape[0]
    P = fk(W, root)
    # ground level: the low percentile of the lowest sole point
    lows = np.concatenate([np.minimum(*[p[:, 2] for p in sole_points(W, P, s)]) for s in 'LR'])
    g = np.percentile(lows, 8) if ground is None else ground
    root[:, 2] -= g
    report = {}
    contact = np.zeros((F, 2), bool)
    # a planted foot does not turn: hold its heading through each stance (the CMU ankle has two axes only, so
    # the captured foot yaws with the shin while it stands)
    P = fk(W, root)
    for s in 'LR':
        heel, ball = sole_points(W, P, s)
        pts = np.stack([heel, ball], 1)
        spd = np.linalg.norm(np.gradient(pts[:, :, :2], axis=0), axis=2) * fps
        down = ((pts[:, :, 2] < zthr) & (spd < vthr)).any(axis=1)
        phi = np.unwrap(np.arctan2((ball - heel)[:, 0], -(ball - heel)[:, 1]))
        dphi = np.zeros(F)
        t = 0
        runs = []
        while t < F:
            if down[t]:
                e = t
                while e + 1 < F and down[e + 1]:
                    e += 1
                runs.append((t, e))
                t = e + 1
            else:
                t += 1
        for a, e in runs:
            dphi[a:e + 1] = np.median(phi[a:e + 1]) - phi[a:e + 1]
        idx = np.where(down)[0]
        if len(idx):
            dphi[~down] = np.interp(np.where(~down)[0], idx, dphi[idx])
        R = axis_rot('Z', dphi)           # heading angle: from -Y, counter-clockwise seen from above
        for b in ('foot.' + s, 'toe.' + s):
            W[:, IDX[b]] = R @ W[:, IDX[b]]
    for it in range(passes):
        P = fk(W, root)
        offs = {}
        for si, s in enumerate('LR'):
            heel, ball = sole_points(W, P, s)
            pts = np.stack([heel, ball], 1)                              # (F,2,3)
            spd = np.linalg.norm(np.gradient(pts[:, :, :2], axis=0), axis=2) * fps
            low = (pts[:, :, 2] < zthr) & (spd < vthr)
            # close one-frame gaps
            for k in range(2):
                for t in range(1, F - 1):
                    if not low[t, k] and low[t - 1, k] and low[t + 1, k]:
                        low[t, k] = True
            piv = np.where(low[:, 1], 1, np.where(low[:, 0], 0, -1))   # the ball wins when both are down
            off = np.zeros((F, 3))
            have = piv >= 0
            lock = None
            slide0 = []
            for t in range(F):
                if piv[t] < 0:
                    lock = None
                    continue
                p = pts[t, piv[t]]
                if lock is None:
                    lock = np.array([p[0], p[1], 0.0])
                    start = p.copy()
                elif piv[t] != piv[t - 1]:
                    lock = pts[t, piv[t]] + off[t - 1]                  # the new pivot where the foot now is
                    lock[2] = 0.0
                    start = p.copy()
                slide0.append(np.linalg.norm((p - start)[:2]))
                off[t] = lock - p
                other = pts[t, 1 - piv[t], 2] + off[t, 2]
                if other < 0:
                    off[t, 2] -= other
            # swing frames: blend the offset between the neighbouring stances
            idx = np.where(have)[0]
            if len(idx):
                for t in np.where(~have)[0]:
                    a = idx[idx < t]
                    b = idx[idx > t]
                    oa = off[a[-1]] if len(a) else np.zeros(3)
                    ob = off[b[0]] if len(b) else np.zeros(3)
                    ta = a[-1] if len(a) else t - 10 ** 6
                    tb = b[0] if len(b) else t + 10 ** 6
                    wa = 1 - smoothstep((t - ta) / (blend + 1.0))
                    wb = 1 - smoothstep((tb - t) / (blend + 1.0))
                    off[t] = oa * wa * (1 - wb) + ob * wb
                    # keep the swinging foot above the ground
                    # a foot that still travels fast is not yet on the ground: clearance grows with its speed
                    lowz = min(pts[t, 0, 2], pts[t, 1, 2]) + off[t, 2]
                    clear = 0.004 + 0.035 * smoothstep((spd[t].max() - 0.5) / 1.5)
                    if lowz < clear:
                        off[t, 2] += clear - lowz
            offs[s] = off
            contact[:, si] = have
            if it == 0:
                report['slide_before_mm_' + s] = float(1000 * np.max(slide0)) if slide0 else 0.0
        # pelvis: follow when a leg would be over-stretched
        goal = {s: P[:, IDX['foot.' + s]] + offs[s] for s in 'LR'}
        need = np.zeros((F, 3))
        for s in 'LR':
            th, sh, ft = IDX['thigh.' + s], IDX['shin.' + s], IDX['foot.' + s]
            L = np.linalg.norm(TAIL[th] - HEAD[th]) + np.linalg.norm(TAIL[sh] - HEAD[sh])
            v = P[:, ft] + offs[s] - P[:, th]
            d = np.linalg.norm(v, axis=1)
            over = np.maximum(d - 0.995 * L, 0)
            need += _unit(v) * over[:, None]
        if np.abs(need).max() > 1e-5:
            k = np.array([1, 2, 3, 2, 1], float)
            k /= k.sum()
            for c in range(3):
                need[:, c] = np.convolve(np.pad(need[:, c], 2, mode='edge'), k, mode='valid')
            root += need
            P = fk(W, root)
        # two-bone IK
        for s in 'LR':
            aim_leg(W, P, s, goal[s])
    # measure what is left
    P = fk(W, root)
    for si, s in enumerate('LR'):
        heel, ball = sole_points(W, P, s)
        report['slide_after_mm_' + s] = float(1000 * _max_slide(np.stack([heel, ball], 1), contact[:, si]))
    report['ground_shift_m'] = float(g)
    return W, root, contact, report


def aim_leg(W, P, s, tgt):
    """Turn the thigh and shin to bring the ankle as close to tgt as the leg will reach."""
    th, sh, ft = IDX['thigh.' + s], IDX['shin.' + s], IDX['foot.' + s]
    l1 = np.linalg.norm(TAIL[th] - HEAD[th])
    l2 = np.linalg.norm(TAIL[sh] - HEAD[sh])
    hip, knee, ank = P[:, th], P[:, sh], P[:, ft]
    v = tgt - hip
    d = np.linalg.norm(v, axis=1)
    d = np.clip(d, abs(l1 - l2) + 1e-3, (l1 + l2) * 0.9995)
    u = _unit(v)
    tgt = hip + u * d[:, None]
    kd = knee - hip
    n = _unit(kd - u * np.sum(kd * u, axis=1, keepdims=True))
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    y = np.sqrt(np.maximum(l1 * l1 - x * x, 0))
    knee2 = hip + u * x[:, None] + n * y[:, None]
    R1 = minrot(knee - hip, knee2 - hip)
    R2 = minrot(ank - knee, tgt - knee2)
    W[:, th] = R1 @ W[:, th]
    W[:, sh] = R2 @ W[:, sh]


def _max_slide(pts, have, zthr=0.006):
    """Largest horizontal travel of a sole point while it stays on the ground (m)."""
    worst = 0.0
    for k in range(2):
        start = None
        for t in range(len(have)):
            down = have[t] and pts[t, k, 2] < zthr
            if down:
                if start is None:
                    start = pts[t, k, :2].copy()
                worst = max(worst, float(np.linalg.norm(pts[t, k, :2] - start)))
            else:
                start = None
    return worst


# --------------------------------------------------------------------------------------- authored overrides
def override(W, dirs, amount=0.85, relative_to='chest', twist=None):
    """Blend authored bone directions over a clip. dirs = {bone: direction in the figure's own frame (facing -Y,
    left +X, up +Z)}; the direction is carried by the bone `relative_to` (so it follows the body). amount in 0..1,
    scalar or (F,). Returns a new W. The part of the clip that is kept (1 - amount) is what keeps it alive."""
    W = W.copy()
    F = W.shape[0]
    amt = np.broadcast_to(np.asarray(amount, float), (F,))
    ref = W[:, IDX[relative_to]]
    for name, d in dirs.items():
        b = IDX[name]
        A = minrot(TAIL[b] - HEAD[b], np.asarray(d, float))
        if twist and name in twist:
            ax = _unit(np.asarray(d, float))
            A = _axis_angle(ax, twist[name]) @ A
        target = ref @ A
        W[:, b] = quat2mat(slerp(mat2quat(W[:, b]), mat2quat(target), amt))
    return W


def _axis_angle(ax, a):
    x, y, z = ax
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)


# ---------------------------------------------------------------------------------------------- make actions
def walk_action(path, tmin=0.85, tmax=1.5, flip=False, start=None, lo=0.1, hi=0.9, edit=None, joints=None, unit=None):
    """A cyclic, in-place action from a walking (or carrying, pushing) clip."""
    src = load_bvh(path, unit)
    W, root, k = retarget(src, joints)
    if flip:
        W, root = mirror(W, root)
    W, pitch = level_feet(W, root, src['fps'])
    t0, period, cost = find_cycle(W, root, src['fps'], tmin, tmax, lo, hi, start)
    Wc, rc, T, drift = make_cycle(W, root, src['fps'], t0, period)
    n = Wc.shape[0] - 1
    if edit:
        Wc = edit(Wc)
    Wt, rt = tile(Wc, rc, 3)
    Wt, rt, contact, rep = footlock(Wt, rt, fps=n / T)
    Wm, rm, cm = Wt[n:2 * n + 1], rt[n:2 * n + 1], contact[n:2 * n + 1]
    stride = rm[n] - rm[0]
    vel = stride / T
    rm = rm - rm[0] * np.array([1, 1, 0]) - np.outer(np.linspace(0, 1, n + 1), stride)
    meta = dict(source=os.path.basename(path), t0=int(t0), period_frames=int(period), seconds=float(T),
                close_cost=cost, speed=float(np.linalg.norm(vel)), scale=float(k), flipped=bool(flip), foot_pitch_deg=pitch,
                drift_removed_m=[float(v) for v in (drift * k)], **rep)
    return dict(names=np.array(NAMES), quat=mat2quat(Wm), root=rm, fps=n / T, cyclic=1, velocity=vel,
                contact=cm, meta=json.dumps(meta))


def clip_action(path, t_start=0.0, seconds=6.0, flip=False, edit=None, lock=True, face=None, joints=None, unit=None):
    """A one-shot action (wave, kneel, look around): seconds of the clip from t_start, at 24 fps, root motion
    kept, starting at the origin and facing -Y."""
    src = load_bvh(path, unit)
    W, root, k = retarget(src, joints)
    if flip:
        W, root = mirror(W, root)
    W, pitch = level_feet(W, root, src['fps'])
    fps = src['fps']
    n = int(round(seconds * FPS))
    times = np.clip(t_start * fps + np.arange(n + 1) * fps / FPS, 0, W.shape[0] - 1.001)
    Wc, rc = resample(W, root, times)
    fwd = Wc[0, IDX['hips']] @ np.array([0, -1.0, 0]) if face is None else np.asarray(face, float)
    ang = np.arctan2(fwd[0], -fwd[1])
    Wc, rc = turn(Wc, rc - rc[0] * np.array([1, 1, 0]), -ang)
    if edit:
        Wc = edit(Wc)
    rep = {}
    contact = np.zeros((n + 1, 2), bool)
    if lock:
        Wc, rc, contact, rep = footlock(Wc, rc, fps=FPS)
    meta = dict(source=os.path.basename(path), t_start=float(t_start), seconds=float(seconds), scale=float(k),
                flipped=bool(flip), foot_pitch_deg=pitch, **rep)
    return dict(names=np.array(NAMES), quat=mat2quat(Wc), root=rc, fps=FPS, cyclic=0, velocity=np.zeros(3),
                contact=contact, meta=json.dumps(meta))


def _cyc_smooth(a, k=(1, 2, 3, 2, 1)):
    k = np.asarray(k, float) / np.sum(k)
    h = len(k) // 2
    return sum(np.roll(a, i - h, axis=0) * k[i] for i in range(len(k)))


def stair_action(walk, rise, run, lean=0.10, heel_deg=30.0, lift=0.06, crouch=0.985):
    """A stair-climbing cycle made from a baked walk cycle (the dict that load() returns): the timing, the arms and
    the trunk of the walk are kept; one tread per step. The ball of each foot is pinned to its own tread for the
    whole stance (the heel lifts late, as on real stairs), swings to the tread two higher, and the pelvis comes down
    as far as the legs need. rise, run: metres per tread, in the figure's own scale (divide by height / 1.76).
    Stored like a walk: in place and cyclic; the figure travels at `velocity` (horizontal) and rises at `climb`
    m/s. `origin0`: where the figure's origin is at key 0, measured from the point where the left ball stands on
    its tread in that cycle (the right foot takes the next tread up). the caller does the placing."""
    W = quat2mat(np.asarray(walk['quat'], float))[:-1].copy()
    root = np.asarray(walk['root'], float)[:-1].copy()
    n = W.shape[0]
    fps = float(walk['fps'])
    T = n / fps
    t = np.arange(n) / fps
    vh, vz = 2.0 * run / T, 2.0 * rise / T
    vwalk = float(np.linalg.norm(walk['velocity']))
    if lean:
        W = override(W, {'spine': _unit((0, -lean * 0.5, 1))}, 0.8, relative_to='hips')
        W = override(W, {'spine2': _unit((0, -lean, 1)), 'chest': _unit((0, -lean, 1))}, 0.8, relative_to='hips')
    P = fk(W, root)
    info = {}
    for s in 'LR':
        heel, ball = sole_points(W, P, s)
        vy = (np.roll(ball[:, 1], -1) - np.roll(ball[:, 1], 1)) * fps / 2.0      # in place: a planted foot goes back (+Y)
        st = vy > 0.35 * vwalk
        best = (0, 0)
        for a in range(n):                                                      # the longest cyclic run
            m = 0
            while m < n and st[(a + m) % n]:
                m += 1
            if m > best[1] and not st[(a - 1) % n]:
                best = (a, m)
        a, m = best
        mid = a + (m - 1) / 2.0
        im = int(round(mid)) % n
        d = ball[im] - heel[im]
        info[s] = dict(a=a, m=m, mid=mid, x=float(ball[im, 0]), y=float(ball[im, 1]), psi=float(np.arctan2(d[0], -d[1])))
    L, R = info['L'], info['R']
    while R['mid'] < L['mid']:
        R['mid'] += n
        R['a'] += n
    while R['mid'] - L['mid'] > n:
        R['mid'] -= n
        R['a'] -= n
    L['tread'], R['tread'] = 0, 1
    tm = L['mid'] / fps
    origin = np.stack([np.zeros(n), -L['y'] - vh * (t - tm), vz * (t - tm)], 1)   # the moving frame, in "stair" space
    goal = {}
    contact = np.zeros((n, 2), bool)
    for si, s in enumerate('LR'):
        f = info[s]
        ft, toe = IDX['foot.' + s], IDX['toe.' + s]
        Rz = axis_rot('Z', np.array(f['psi']))
        q_flat = mat2quat(Rz)
        q_off = mat2quat(Rz @ axis_rot('X', np.array(np.radians(heel_deg))))
        ank = np.zeros((n, 3))
        for i in range(n):
            c = int(np.floor((i - f['a']) / float(n)))
            j = (i - f['a']) - c * n                                            # 0..n-1 inside this foot's own cycle
            q = f['tread'] + 2 * c
            if j < f['m']:                                                      # stance: the ball stays on its tread
                fr = j / max(f['m'] - 1.0, 1.0)
                th = smoothstep((fr - 0.55) / 0.45)
                ballw = np.array([f['x'], -run * q, rise * q])
                qf = slerp(q_flat, q_off, float(th))
                contact[i, si] = True
            else:                                                               # swing: up first, then forward
                u = (j - f['m'] + 1.0) / (n - f['m'] + 1.0)
                ey = smoothstep((u - 0.12) / 0.88)
                ez = smoothstep(u / 0.55)
                ballw = np.array([f['x'], -run * q - 2 * run * ey, rise * q + 2 * rise * ez + lift * np.sin(np.pi * u)])
                qf = slerp(q_off, q_flat, float(smoothstep(u / 0.6)))
            Wf = quat2mat(qf)
            W[i, ft] = Wf
            W[i, toe] = Rz
            ank[i] = ballw - origin[i] + Wf @ (HEAD[ft] - SOLE[s][1])
        goal[s] = ank
    # the pelvis comes down (smoothly, cyclic) where a leg would be over-stretched
    for it in range(6):
        P = fk(W, root)
        need = np.zeros((n, 3))
        for s in 'LR':
            th, sh = IDX['thigh.' + s], IDX['shin.' + s]
            Lg = np.linalg.norm(TAIL[th] - HEAD[th]) + np.linalg.norm(TAIL[sh] - HEAD[sh])
            v = goal[s] - P[:, th]
            d = np.linalg.norm(v, axis=1)
            need += _unit(v) * np.maximum(d - crouch * Lg, 0)[:, None]
        if np.abs(need).max() < 1e-4:
            break
        need[:, 0] = 0
        root += _cyc_smooth(need)
    P = fk(W, root)
    fwd = np.array([0.0, -1.0, 0.0])
    for s in 'LR':
        th, sh, ft = IDX['thigh.' + s], IDX['shin.' + s], IDX['foot.' + s]
        l1 = np.linalg.norm(TAIL[th] - HEAD[th])
        l2 = np.linalg.norm(TAIL[sh] - HEAD[sh])
        hip, knee, ank = P[:, th], P[:, sh], P[:, ft]
        v = goal[s] - hip
        d = np.clip(np.linalg.norm(v, axis=1), abs(l1 - l2) + 1e-3, (l1 + l2) * 0.9995)
        u = _unit(v)
        tgt = hip + u * d[:, None]
        kd = (knee - hip) + 0.25 * fwd                                          # the knee bends forward
        nrm = _unit(kd - u * np.sum(kd * u, axis=1, keepdims=True))
        x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        y = np.sqrt(np.maximum(l1 * l1 - x * x, 0))
        knee2 = hip + u * x[:, None] + nrm * y[:, None]
        W[:, th] = minrot(knee - hip, knee2 - hip) @ W[:, th]
        W[:, sh] = minrot(ank - knee, tgt - knee2) @ W[:, sh]
    P = fk(W, root)
    err = max(float(np.linalg.norm(P[:, IDX['foot.' + s]] - goal[s], axis=1).max()) for s in 'LR')
    wrap = lambda a: np.concatenate([a, a[:1]], 0)
    meta = dict(kind='stairs', rise=float(rise), run=float(run), seconds=float(T), speed=float(vh), climb=float(vz),
                stance_frames=[int(L['m']), int(R['m'])], ankle_error_mm=1000 * err,
                pelvis_drop_mm=1000 * float((np.asarray(walk['root'], float)[:-1, 2] - root[:, 2]).max()),
                walk=(walk['meta'] if isinstance(walk['meta'], dict) else json.loads(str(walk['meta']))).get('source', ''))
    return dict(names=np.array(NAMES), quat=mat2quat(wrap(W)), root=wrap(root), fps=fps, cyclic=1,
                velocity=np.array([0.0, -vh, 0.0]), climb=vz, origin0=origin[0], contact=wrap(contact), meta=json.dumps(meta))


def save(action, path):
    np.savez_compressed(path, **action)


def load(path):
    d = np.load(path, allow_pickle=False)
    return {k: d[k] for k in d.files}


def describe(path):
    """Print what a BVH clip does: duration, travel, pelvis height, which arm swings (for choosing clips)."""
    src = load_bvh(path)
    W, root, k = retarget(src)
    P = fk(W, root)
    F = len(root)
    fps = src['fps']
    print("%s: %.1f s, travel %.2f m (net %.2f), pelvis z %.2f..%.2f m" % (
        os.path.basename(path), F / fps, np.sum(np.linalg.norm(np.diff(root[:, :2], axis=0), axis=1)),
        np.linalg.norm(root[-1, :2] - root[0, :2]), root[:, 2].min(), root[:, 2].max()))
    step = max(1, int(fps * 0.5))
    line = []
    for t in range(0, F, step):
        sp = np.linalg.norm(root[min(t + step, F - 1), :2] - root[t, :2]) / (step / fps)
        hl = P[t, IDX['hand.L'], 2]
        hr = P[t, IDX['hand.R'], 2]
        line.append("%.1fs v%.1f z%.2f hL%.2f hR%.2f" % (t / fps, sp, root[t, 2], hl, hr))
    print("   " + " | ".join(line))


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'describe':
        for p in sys.argv[2:]:
            describe(p)
