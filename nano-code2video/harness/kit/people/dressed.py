# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The closer body for people.add. One wardrobe, two cuts. See cards/figure.md for limits.

    import dressed, figures                       # kit/people on sys.path
    arm = dressed.figure('PG_guide', 'wave_a', height=1.68, build=-0.3, wear='jacket', pose={'R': 'open'})
    figures.place(arm, (1, 2), heading_deg=30)

The same 22 bones, actions, stride, names, frame convention and light links as figures.figure.
Skin, clothes, shoes, eyes, brows and hair are separate, skinned to that armature. The hand is
closeup's mesh posed once, attached under a cuff. No fingers are tracked by the recordings.
"""
from pathlib import Path
import json
import sys

import bpy
import numpy as np

import figures
import mocap
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closeup import hand, build as hands
from operate import MEASURES

BASE = Path(__file__).with_name('hm08')
# Ingram et al., The statistics of natural hand movements (2008), table 1. Mean joint flexions
# in daily activity, degrees. Leave the base of the thumb and the spread as on the source hand.
MEAN = dict(index=(32, 0, 34, 15), middle=(34, 0, 38, 16), ring=(21, 0, 40, 12),
            little=(19, 0, 38, 20), thumb=(0, 0, 0, 4, 5))
POSES = dict(relaxed=MEAN, point=dict(MEAN, index=(0, 0, 0, 0)), open={f: (0, 0, 0, 0) for f in hand.FINGERS})


def _material(name, key, tint):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = dict(eyes=.25, skin=.52, shoes=.58).get(key, .8)
    alpha = key in ('hair', 'brows', 'eyes')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(BASE / (key + ('.png' if alpha else '.jpg'))), check_existing=True)
    if not tex.image.packed_file:
        tex.image.pack()
    colour = tex.outputs['Color']
    if alpha:
        nt.links.new(tex.outputs['Alpha'], bs.inputs['Alpha'])
    if key in ('shirt', 'jacket', 'skin'):
        # Multiply the photographic variation into the chosen tone, keeping the same UVs under motion.
        mix = nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = (*tint, 1)
        nt.links.new(colour, mix.inputs[1])
        colour = mix.outputs[0]
        if key != 'skin':
            bs.inputs['Sheen Weight'].default_value = .15
            bump = nt.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value = .002
            nt.links.new(tex.outputs['Color'], bump.inputs['Height'])
            nt.links.new(bump.outputs['Normal'], bs.inputs['Normal'])
    nt.links.new(colour, bs.inputs['Base Color'])
    return mat


def _creases(ob, v, joints):
    """Keep the creases in cloth space as the figure moves. Measure each sleeve and trouser
    leg on the fitted mesh. Bunch the material at the hem and on the inside of the bend.
    The quarter-radius relief scale and the 3:1 stretch are shading choices, judged at
    600 px. This shades permanent creases. It cannot make cloth slide on the body."""
    xyz, weight, radii = np.zeros_like(v), np.zeros(len(v), np.float32), []
    for side in 'LR':
        for upper, lower, sign in [('thigh', 'shin', 1), ('upper_arm', 'forearm', -1)]:
            a, b = upper + '.' + side, lower + '.' + side
            limb = (joints == mocap.IDX[a]) | (joints == mocap.IDX[b])
            bone = ob.parent.data.bones[b]
            axis = np.array((bone.tail_local - bone.head_local).normalized())
            d = v[limb] - np.array(bone.head_local)
            x = d @ axis
            radial = d - x[:, None] * axis
            r = np.median(np.linalg.norm(radial[abs(x) < bone.length / 4], axis=1))
            radii.append(r)
            inside = sign * radial[:, 1] / r
            across = radial @ np.cross(axis, (0, sign, 0)) / r
            xyz[limb] = np.stack([across, inside, 3 * x / r], 1)
            fold = np.exp(-(x / (1.8 * r)) ** 2) * np.clip(.78 + .57 * inside, .25, 1.)
            weight[limb] = np.maximum(fold, np.exp(-((x - bone.length) / (1.2 * r)) ** 2))
    nt = ob.active_material.node_tree

    def attribute(name, kind, field, values, output):
        attr = ob.data.attributes.new(name, kind, 'POINT')
        attr.data.foreach_set(field, values.ravel())
        node = nt.nodes.new('ShaderNodeAttribute')
        node.attribute_name = name
        return node.outputs[output]

    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.
    noise.inputs['Detail'].default_value = 2.
    noise.inputs['Distortion'].default_value = .28
    nt.links.new(attribute('creases', 'FLOAT_VECTOR', 'vector', xyz, 'Vector'), noise.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = np.mean(radii) / 4
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(attribute('gather', 'FLOAT', 'value', weight, 'Fac'), bump.inputs['Strength'])
    normal = nt.nodes.get('Principled BSDF').inputs['Normal']
    nt.links.new(normal.links[0].from_socket, bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], normal)


def _part(arm, mesh, material, collection):
    ob = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(ob)
    ob.parent = arm
    mesh.materials.append(material)
    mod = ob.modifiers.new('rig', 'ARMATURE')
    mod.object = arm
    mod.use_deform_preserve_volume = True
    return ob


def _layer(arm, data, key, build, tint, collection):
    mid, thin, broad = data[key + '_v']
    v = mid + abs(build) * ((thin if build < 0 else broad) - mid)
    mesh = bpy.data.meshes.new(arm.name + '_' + key)
    mesh.from_pydata(v.tolist(), [], data[key + '_faces'].tolist())
    mesh.update()
    mesh.uv_layers.new().data.foreach_set('uv', data[key + '_uv'].ravel())
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    ob = _part(arm, mesh, _material(mesh.name, key, tint), collection)
    groups = [ob.vertex_groups.new(name=n) for n in mocap.NAMES]
    for i, (g, w) in enumerate(zip(data[key + '_groups'], data[key + '_weights'])):
        for index, amount in zip(g, w):
            if amount:
                groups[index].add([i], float(amount), 'REPLACE')
    if key == 'skin':
        # The covered body stays in the file for fitting. Only the head and neck show above these collars.
        exposed = ob.vertex_groups.new(name='above collar')
        chest = mocap.HEAD[mocap.IDX['chest'], 2]
        neck = mocap.HEAD[mocap.IDX['neck'], 2]
        radius = MEASURES['neck thickness'][0] * 1.76 / 2
        keep = (v[:, 2] > chest) & ((abs(v[:, 0]) < radius) | (v[:, 2] > neck + radius))
        exposed.add(np.where(keep)[0].tolist(), 1, 'REPLACE')
        ob.modifiers.new('under clothing', 'MASK').vertex_group = exposed.name
    if key in ('shirt', 'jacket'):
        _creases(ob, v, data[key + '_groups'][:, 0])
    if key in ('shirt', 'jacket', 'shoes'):
        smooth = ob.modifiers.new('soft edges', 'SUBSURF')
        smooth.levels = smooth.render_levels = 1
    return ob


def _hand(arm, side, pose, colour, collection):
    h = hand.Hand(side=side, length=MEASURES['hand length'][0] * 1.76)
    v = h.skin(h.matrices(POSES[pose]))
    # The asset includes a piece of bent forearm. Taper its hidden end into the sleeve.
    v[:, 1:] *= np.clip(1 - v[:, :1] / v[:, :1].min(), 0., 1.)
    bone = arm.data.bones['hand.' + side]
    x = mocap._unit(np.array(bone.tail_local - bone.head_local))
    y = np.array([0., 1. if side == 'L' else -1., 0.])
    p = np.array(bone.head_local) + v @ np.array([x, y, np.cross(x, y)])
    mesh = hands._mesh(h, arm.name + '_hand.' + side)
    mesh.vertices.foreach_set('co', p.astype(np.float32).ravel())
    mesh.update()
    mat = figures._cloth_material(mesh.name, colour, rough=.55, sheen=0)
    ob = _part(arm, mesh, mat, collection)
    ob.vertex_groups.new(name=bone.name).add(list(range(len(v))), 1., 'REPLACE')


def figure(name, action, height=1.76, build=0., wear='shirt', tint=(1, 1, 1), tone='medium', pose=None,
           collection=None, frame_start=1, speed=1., phase=0.):
    """Height in metres. Build interpolates from -1 (thin) through 0 to 1 (broad).
    Tint multiplies the garment in linear RGB. Pose maps L or R to relaxed, open or point."""
    if not -1 <= build <= 1 or not 1.45 <= height <= 2.05:
        raise ValueError('dressed figure needs adult stature 1.45 to 2.05 m and build -1 to 1')
    if wear not in ('shirt', 'jacket') or any(k not in ('L', 'R') or v not in POSES for k, v in (pose or {}).items()):
        raise ValueError('choose shirt or jacket and a pose of relaxed, open or point for L or R')
    col = collection or bpy.context.scene.collection
    colour = np.array(hands._lin(hands._tone(tone)))
    skin = colour / np.array(hands._lin(hands.TONES['light']))
    with np.load(BASE / 'body.npz') as data:
        joints = dict(zip(data['bones'], zip(data['head'], data['tail'])))
        arm = figures._armature(name, col, joints)
        try:
            for key in ('skin', wear, 'shoes', 'eyes', 'brows', 'hair'):
                _layer(arm, data, key, build, skin if key == 'skin' else tint, col)
            arm.scale = (height / 1.76,) * 3
            arm['crowd_scale'] = height / 1.76
            arm['people_height'] = float(height)
            arm['people_shape'] = json.dumps(dict(build=build))
            arm['people_cloth'] = json.dumps([wear, list(tint)])
            arm['people_body'] = 'hm08'
            for side in 'LR':
                _hand(arm, side, (pose or {}).get(side, 'relaxed'), colour, col)
            figures.set_action(arm, action, frame_start, speed, phase)
        except Exception:
            figures.remove([arm])
            raise
    return arm


def retarget(clip, name):
    """CMU starts the shoulder at the spine, so its vector already includes the rise from
    chest to clavicle. Our shoulder starts up at the clavicle. Transfer just its rotation.
    The hand has zero child offsets in these BVHs (no reliable wrist reference). Leave it
    straight on the forearm. Do not change any cached clip or the original crowd rig."""
    library = Path(figures.LIBRARY)
    recipe = json.loads((library / 'recipes.json').read_text())
    joints = dict(mocap.SOURCE, **(recipe.get('joints') or {}))
    src = mocap.load_bvh(str(library / figures.index()[name]['clip']), unit=recipe.get('unit'))
    q = clip['quat'].copy()
    for side in 'LR':
        n = 'shoulder.' + side
        i = mocap.IDX[n]
        mirror = clip['meta']['flipped']
        joint = joints['shoulder.' + ('R' if side == 'L' else 'L')] if mirror else joints[n]
        d = mocap._child_dir(src, joint)
        if mirror:
            d[0] *= -1
        ref = mocap.minrot(d, mocap.TAIL[i] - mocap.HEAD[i])
        q[:, i] = mocap.mat2quat(mocap.quat2mat(q[:, i]) @ ref)
        q[:, mocap.IDX['hand.' + side]] = q[:, mocap.IDX['forearm.' + side]]
    return dict(clip, quat=shod(q, clip['root']))


def shod(q, root):
    """Keep the heading and pitch of each foot, take out roll. Both sole marks are straight
    under the same axis, so the same change of ankle preserves both, also through the swing."""
    W = mocap.quat2mat(q)
    P = mocap.fk(W, root)
    for side in 'LR':
        f, t = mocap.IDX['foot.' + side], mocap.IDX['toe.' + side]
        _, ball = mocap.sole_points(W, P, side)
        v = W[:, f, :, 1]
        yaw = mocap.axis_rot('Z', np.arctan2(-v[:, 0], v[:, 1]))
        pitch = np.arctan2(v[:, 2], np.linalg.norm(v[:, :2], axis=1))
        foot = yaw @ mocap.axis_rot('X', pitch)
        ankle = P[:, f] + mocap.HEAD[f, 2] * (foot[:, :, 2] - W[:, f, :, 2])
        mocap.aim_leg(W, P, side, ankle)
        W[:, f] = foot
        # Point the toe only as far down as its tip clears the floor.
        length = mocap.HEAD[t, 1] - mocap.TAIL[t, 1]
        limit = np.arcsin(np.clip(ball[:, 2] / length, 0, 1))
        W[:, t] = yaw @ mocap.axis_rot('X', np.minimum(pitch, limit))
    return mocap.mat2quat(W)
