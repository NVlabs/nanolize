# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Make the ready-to-pose body once, offline. See hm08/SOURCE.md. No add-on is run.

    python3.11 prepare.py add-on-mpfb-v2.0.18.zip makehuman_system_assets_cc0.zip OUT

Use the joint centres of this instance of the mesh (the coordinates printed in the rig file are for
another body). Fit the garment proxies on the same shape as the bones. The three shapes share weights
and topology, so a change of build after fitting costs just an interpolation.
"""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

import mocap
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closeup.extract import read_obj
from operate import MEASURES


MPFB = 'c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad'
SYSTEM = 'b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107'
LAYERS = {'shirt': 'clothes/male_casualsuit01', 'jacket': 'clothes/male_casualsuit05', 'shoes': 'clothes/shoes02',
          'hair': 'hair/short04', 'eyes': 'eyes/high-poly', 'brows': 'eyebrows/eyebrow001'}
TEXTURES = {'skin': 'skins/middleage_caucasian_male/middleage_lightskinned_male_diffuse.png',
            'eyes': 'eyes/materials/brown_eye.png', 'brows': 'eyebrows/eyebrow001/eyebrow001.png'}


def source(path, digest):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
        raise ValueError('unexpected source archive ' + path)
    return zipfile.ZipFile(path)


def weights(mpfb, count):
    data = json.loads(mpfb.read('data/rigs/standard/weights.cmu_mb.json'))
    if data['license'] != 'CC0':
        raise ValueError('weights no longer CC0')
    names = {v: k for k, v in mocap.SOURCE.items()}
    names.update(Neck='neck', LHipJoint='hips', RHipJoint='hips')
    for side, word in [('L', 'Left'), ('R', 'Right')]:
        for key in (side + 'Thumb', word + 'FingerBase', word + 'HandFinger1'):
            names[key] = 'hand.' + side
    w = np.zeros((count, len(mocap.NAMES)))
    for name, pairs in data['weights'].items():
        a = np.array(pairs)
        if len(a):
            w[a[:, 0].astype(int), mocap.IDX[names[name]]] += a[:, 1]
    return w / w.sum(1, keepdims=True)


def skeleton():
    """Keep the exact stride, sole points and bone directions of the capture rig. Extend the arms to
    the same proportions as operate. set_action uses world rotations, independent of bone lengths."""
    h, t = mocap.HEAD.copy(), mocap.TAIL.copy()
    for side in 'LR':
        a, b, c = [mocap.IDX[k + '.' + side] for k in ('upper_arm', 'forearm', 'hand')]
        d = mocap._unit(t[a] - h[a])
        # Fit the sleeve cap at the height of the crowd shoulder. Lower its centre of
        # rotation by one upper-arm radius to allow for the thickness of this mesh.
        h[a, 2] -= MEASURES['upper arm thickness'][0] * 1.76 / 2
        t[mocap.IDX['shoulder.' + side]] = h[a]
        t[a] = h[b] = h[a] + d * MEASURES['upper arm'][0] * 1.76
        t[b] = h[c] = h[b] + d * MEASURES['forearm'][0] * 1.76
        t[c] = h[c] + d * np.linalg.norm(mocap.TAIL[c] - mocap.HEAD[c])
        f, toe = mocap.IDX['foot.' + side], mocap.IDX['toe.' + side]
        t[f, 2] = h[toe, 2] = t[toe, 2] = mocap.SOLE[side][1][2]
    return h, t


def transforms(v, groups, rig):
    """Bind the source to the kit A pose. Bring each limb segment's two ends to the right joints.
    Keep trunk sections upright, and carry the head and shoes as rigid shapes."""
    def joint(n):
        j = rig[mocap.SOURCE[n] if n != 'neck' else 'Neck']['head']['cube_name']
        return v[sorted(groups[j])].mean(0)

    h, t = skeleton()
    src = np.array([joint(n) for n in mocap.NAMES])
    matrix = np.tile(np.eye(3), (len(h), 1, 1))
    for side in 'LR':
        for chain in [('upper_arm', 'forearm', 'hand'), ('thigh', 'shin', 'foot')]:
            a, b, c = [mocap.IDX[n + '.' + side] for n in chain]
            for i, j in [(a, b), (b, c)]:
                old, new = src[j] - src[i], t[i] - h[i]
                d = mocap._unit(old)
                stretch = np.linalg.norm(new) / np.linalg.norm(old)
                matrix[i] = mocap.minrot(old, new) @ (np.eye(3) + (stretch - 1) * np.outer(d, d))
        # One transform through the foot, including the separate toe weights.
        i, j = [mocap.IDX[n + '.' + side] for n in ('foot', 'toe')]
        src[j] = src[i] + h[j] - h[i]
    # Place the crown at stature. The source's head joint sits higher in the skull than ours.
    i = mocap.IDX['head']
    src[i, 2] = v[:, 2].max() - (t[i, 2] - h[i, 2])
    return matrix, h - np.einsum('bij,bj->bi', matrix, src)


def garment(path, system, shapes, w):
    """The proxy stores barycentric coordinates on the body helpers plus an offset, in decimetres."""
    text = system.read(path + '.mhclo').decode()
    rows = text.split('verts 0')[1].split('delete_verts')[0].splitlines()
    table = np.array([l.split() for l in rows if l.strip() and l.strip()[0].isdigit()], float)
    ids, coeff = table[:, :3].astype(int), table[:, 3:6]
    # The scale dimensions in the file are in the original OBJ axes.
    fitted = []
    for v in shapes:
        scale = []
        for i, axis in enumerate('xyz'):
            line = next(l for l in text.splitlines() if l.startswith(axis + '_scale '))
            _, a, b, length = line.split()
            scale.append(abs(v[int(a), i] - v[int(b), i]) / float(length))
        fitted.append((v[ids] * coeff[:, :, None]).sum(1) + table[:, 6:] * scale)
    wt = np.maximum(0, (w[ids] * coeff[:, :, None]).sum(1))
    return fitted, wt / wt.sum(1, keepdims=True)


def fit_sole(q):
    """Bring the heel down level with the ball at the two sole marks."""
    heel, ball = mocap.SOLE['L']
    rise = q[q[:, 1] >= heel[1], 2].min()
    q[:, 2] -= rise * np.clip((q[:, 1] - ball[1]) / (heel[1] - ball[1]), 0, 1)
    q[:, 2] = np.maximum(q[:, 2], 0)


def shoe_weights(q, order, w):
    """Keep the ankle's roll out of the sole. Let the sock follow the shin and the toe turn on the ball."""
    for side, sign in [('L', 1), ('R', -1)]:
        sh, f, t = [mocap.IDX[n + '.' + side] for n in ('shin', 'foot', 'toe')]
        keep = q[:, 0] * sign > 0
        y, z = q[keep, 1], q[keep, 2]
        sock = np.clip(z / mocap.HEAD[f, 2] - 1, 0, 1)
        toe = (1 - sock) * np.clip(1 + (mocap.HEAD[t, 1] - y) / mocap.HEAD[t, 2], 0, 1)
        order[keep] = [sh, f, t, 0]
        w[keep] = np.stack([sock, 1 - sock - toe, toe, np.zeros_like(toe)], 1)


def export(out, data, key, obj, shapes, w, transforms_, system, surface=None):
    _, uv, faces, fuv, _ = read_obj(obj, surface)
    faces = np.array(faces)
    used, remap = np.unique(faces.ravel(), return_inverse=True)
    w = w[used]
    if key in ('shirt', 'jacket'):
        # The cuff follows the forearm even where its nearest helper belongs to the hand.
        for side in 'LR':
            i, j = [mocap.IDX[n + '.' + side] for n in ('hand', 'forearm')]
            w[:, j] += w[:, i]
            w[:, i] = 0
    order = np.argsort(-w, axis=1)[:, :4]
    w4 = np.take_along_axis(w, order, 1)
    w4 /= w4.sum(1, keepdims=True)
    bound = []
    for v, (m, offset) in zip(shapes, transforms_):
        p = metres(v[used])
        q = np.einsum('vkij,vj->vki', m[order], p) + offset[order]
        q = (q * w4[:, :, None]).sum(1)
        if key == 'shoes':
            q[:, 2] -= q[:, 2].min()
            fit_sole(q)
            # Tuck the top of the sock into the trouser leg. The sock ends below the calf.
            h = mocap.HEAD[mocap.IDX['foot.L']]
            tuck = np.clip((q[:, 2] - h[2]) / (q[:, 2].max() - h[2]), 0, 1)[:, None]
            ankle = np.sign(q[:, :2]) * h[:2]
            q[:, :2] += tuck * (ankle - q[:, :2])
        bound.append(q)
    if key == 'shoes':
        shoe_weights(bound[0], order, w4)
    data[key + '_v'] = np.array(bound, np.float32)
    data[key + '_groups'] = order.astype(np.uint8)
    data[key + '_weights'] = w4.astype(np.float32)
    data[key + '_faces'] = remap.reshape(faces.shape).astype(np.int16)
    data[key + '_uv'] = uv[fuv].astype(np.float32)
    print(key, len(used), 'vertices, metres', bound[0].min(0).round(3), bound[0].max(0).round(3))
    # Keep alpha on hair and brows. Size for a native crop, not a portrait.
    path = LAYERS.get(key, '')
    tex = TEXTURES.get(key, path + '/' + Path(path).name + '_diffuse.png')
    size = dict(shirt=1024, jacket=1024, skin=1024, eyes=128, brows=128).get(key, 512)
    target = key + ('.png' if key in ('hair', 'brows', 'eyes') else '.jpg')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-threads', '1', '-i', 'pipe:', '-filter_threads', '1',
                    '-vf', 'scale=%d:%d' % (size, size), '-q:v', '2', '-threads', '1', str(out / target)],
                   input=system.read(tex), check=True)


def metres(v):
    return v[:, [0, 2, 1]] * [0.1, -0.1, 0.1]


def prepare(mpfb, system, out, tmp):
    out.mkdir(exist_ok=True)
    base = mpfb.extract('data/3dobjs/base.obj', tmp)
    v, _, _, _, groups = read_obj(base)
    rig = json.loads(mpfb.read('data/rigs/standard/rig.cmu_mb.json'))
    w = weights(mpfb, len(v))

    def delta(name):
        buf = mpfb.read('data/targets/macrodetails/' + name + '.target.gz')
        rows = np.loadtxt(gzip.decompress(buf).splitlines())
        d = np.zeros_like(v)
        d[rows[:, 0].astype(int)] = rows[:, 1:]
        return d

    mid = v + delta('caucasian-male-young')
    shapes = [mid] + [mid + delta('universal-male-young-averagemuscle-' + k + 'weight') for k in ('min', 'max')]
    xforms = [transforms(metres(p), groups, rig) for p in shapes]
    h, t = skeleton()
    data = dict(head=h, tail=t, bones=np.array(mocap.NAMES))
    export(out, data, 'skin', base, shapes, w, xforms, system, 'body')
    for key, path in LAYERS.items():
        prefix = path + '/' + Path(path).name
        obj = system.extract(prefix + '.obj', tmp)
        fitted, weights_ = garment(prefix, system, shapes, w)
        export(out, data, key, obj, fitted, weights_, xforms, system)
    np.savez_compressed(out / 'body.npz', **data)


if __name__ == '__main__':
    with source(sys.argv[1], MPFB) as m, source(sys.argv[2], SYSTEM) as s, tempfile.TemporaryDirectory() as tmp:
        prepare(m, s, Path(sys.argv[3]), tmp)
