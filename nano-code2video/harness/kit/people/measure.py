# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Advisory posture and motion checks on a saved people rig. In Blender, with kit/people on sys.path:

    import measure
    report = measure.check(arm)                  # all shot frames, restores the time
    print(report['reference'], report['findings'], report['unobserved'])

The uniformly scaled rig in world space, including the path, once per frame. Metres, Z up. A bend
is the unsigned angle between segments (zero when straight). It cannot distinguish hyperextension
from flexion. Wrist angles assume both thumbs point toward -Y in the rest pose. Positive means
toward the palm or little finger.
The feet are the heel and ball landmarks of figures.measure_slide on a single level floor. They give
no information on shoe deformation. A deliberate pivot can still need a look.

Reference arcs from VA, 38 CFR 4.71, Plates I and II (elbow, wrist, knee).
https://www.govinfo.gov/content/pkg/CFR-2024-title38-vol1/pdf/CFR-2024-title38-vol1-sec4-71.pdf
Elbow height and sudden changes in velocity
depend on the activity. Compare with the longest continuous raise and largest velocity change in matching
recorded actions, retargeted at normal speed, both sides pooled. These are small samples. Even a good
retime can go outside them. No number here accepts a performance or rejects a shot.
"""
import json
import os

import bpy
import numpy as np

import figures
import mocap


JOINTS = dict(elbow_deg=[0, 145], knee_deg=[0, 140], wrist_flex_deg=[-70, 80], wrist_dev_deg=[-20, 45])


def _sample(arms, start, end, scene_arms=None):
    """Take world poses during the slide check. A busy set can be expensive to evaluate
    on every frame. In a mixed cast only the planned figures need poses and sizes."""
    sc = bpy.context.scene
    keep = sc.frame_current, sc.frame_subframe
    poses = {a.name: np.empty((end - start + 1, len(mocap.NAMES), 4, 4)) for a in arms}
    pixels = {a.name: {} for a in arms}
    initial = {}

    def observe(frame, ob):
        if ob.name not in poses:
            return
        if scene_arms is not None and sc.camera:
            pixels[ob.name][frame] = figures.stature_pixels(sc, ob)
        world = ob.matrix_world
        if frame == start:
            initial[ob.name] = world.translation.z, world.to_scale().z
        poses[ob.name][frame - start] = [world @ ob.pose.bones[n].matrix for n in mocap.NAMES]

    slide = {}
    try:
        soles = figures._sole_tracks(scene_arms or arms, start, end, observe)
        for a in scene_arms or []:
            # Use the same world floor and stature for both measures of the planned people.
            ground, scale = initial.get(a.name, (None, None))
            slide[a.name] = figures._slide_numbers(a, soles[a.name], ground, scale=scale)
    finally:
        sc.frame_set(keep[0], subframe=keep[1])
    return {name: (pose, *initial[name]) for name, pose in poses.items()}, pixels, slide


def _motion(P, side, fps):
    """Consecutive time with elbow above shoulder. Change between incoming and outgoing velocities
    at this frame (m/s), the worst among the shoulders, elbows, wrists, hips, knees and ankles."""
    ids = [mocap.IDX[n + '.' + side] for n in ('upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot')]
    above = P[:, ids[1], 2] - P[:, ids[0], 2]
    t = np.arange(len(P))
    raised = t - np.maximum.accumulate(np.where(above > 0, -1, t))
    jump = np.full(len(P), np.nan)
    jump[1:-1] = fps * np.linalg.norm(np.diff(P[:, ids], n=2, axis=0), axis=2).max(axis=1)
    return dict(elbow_above_mm=above * 1000, raised_s=raised / fps, jump_m_s=jump)


def _reference(arm, action, fps, scale):
    """Use the library's action tags. Exclude authored arm overrides from the reference."""
    heads = np.array([arm.data.bones[n].head_local for n in mocap.NAMES])
    index = figures.index()
    tags = index[action]['tags']
    with open(os.path.join(figures.LIBRARY, 'recipes.json')) as f:
        recipes = json.load(f)['actions']
    clips, raised, jump = {}, [], []
    for name in figures.action_names(tags, index[action]['kind']):
        if recipes[name].get('pose'):
            continue
        d = figures.action_data(name)
        if arm.get('people_body') == 'hm08':
            from dressed import retarget
            d = retarget(d, name)
        W, root = mocap.quat2mat(d['quat']), d['root']
        if d['cyclic']:
            W, root = mocap.tile(W, root, 2)             # include the seam. Constant travel cancels in Δv.
        source_fps = float(d['fps'])
        dt = source_fps / fps
        times = np.arange(int((len(root) - 1) / dt) + 1) * dt
        if len(times) < 3:
            continue
        clips[name] = index[name]['clip']
        # A cyclic movement can fall on a different part of the frame on every repeat. Include
        # the recorded peaks as well as the ones the scene rate sees at the start.
        samples = [(source_fps, mocap.fk(W, root, heads))]
        if dt != 1:
            samples.append((fps, mocap.fk(*mocap.resample(W, root, times), heads=heads)))
        for rate, P in samples:
            for side in 'LR':
                m = _motion(P * scale, side, rate)
                raised.append(m['raised_s'].max())
                jump.append(np.nanmax(m['jump_m_s']))
    if not clips:
        raise ValueError('no matching clip without a pose override and with three samples')
    # Blender interpolates local keys while mocap.resample interpolates world rotations. Measuring
    # the stock 37 actions at 1.76 m and 24, 30 and 60 fps gave up to 0.048 m/s above this band.
    allowance = 0.05 * scale
    limits = dict(raised_s=[0, round(float(max(raised)), 3)], jump_m_s=[0, round(float(max(jump)) + allowance, 3)])
    return dict(tags=tags, clips=clips, interpolation_m_s=round(allowance, 3)), limits


def _slip(sole, ground, scale):
    """From first plant to each later frame of the same plant, as in figures.measure_slide."""
    down = sole[:, 2] - ground < figures.PLANTED_MM / 1000 * scale
    t = np.arange(len(sole))
    first = 1 + np.maximum.accumulate(np.where(down, -1, t))
    out = np.full(len(t), np.nan)
    has = first < t
    out[has] = 1000 * np.linalg.norm(sole[has, :2] - sole[first[has], :2], axis=1)
    return out


def _side(P, W, side, fps, ground, scale):
    def dot(a, b):
        return np.clip(np.sum(a * b, axis=1), -1, 1)

    def at(bone):
        return P[:, mocap.IDX[bone + '.' + side]]

    def segment(a, b):
        return mocap._unit(at(b) - at(a))

    fore = segment('forearm', 'hand')
    h = mocap.IDX['hand.' + side]
    forward = mocap._unit(W[:, h] @ (mocap.TAIL[h] - mocap.HEAD[h]))
    little = mocap._unit(W[:, h, :, 1])                  # across the palm
    back = np.cross(forward, little) * (1 if side == 'L' else -1)
    heel, ball = mocap.sole_points(W, P, side)
    return dict(_motion(P, side, fps),
                elbow_deg=np.degrees(np.arccos(dot(segment('upper_arm', 'forearm'), fore))),
                knee_deg=np.degrees(np.arccos(dot(segment('thigh', 'shin'), segment('shin', 'foot')))),
                wrist_dev_deg=-np.degrees(np.arcsin(dot(fore, little))),
                wrist_flex_deg=np.degrees(np.arctan2(dot(fore, back), dot(fore, forward))),
                slip_mm=np.fmax(_slip(heel, ground, scale), _slip(ball, ground, scale)))


def _report(arm, track, start, end, ground):
    import people
    poses, floor, scale = track
    if not np.isfinite(poses).all() or scale <= 0:
        raise ValueError('invalid transform of %s' % arm.name)
    rest = figures._rest(arm)
    P = poses[:, :, :3, 3]
    # From local bone axes to world deltas. Keep the scale once for mocap.sole_points.
    W = poses[:, :, :3, :3] @ np.array([rest[n].T for n in mocap.NAMES])
    fps = figures.scene_fps()
    ground = floor if ground is None else float(ground)
    if not np.isfinite(ground):
        raise ValueError('ground must be finite')
    limits = dict(JOINTS, slip_mm=[0, people.SLIDE_MM])
    action = arm.get('people_action')
    ref, missing = None, {}
    if action:
        try:
            ref, band = _reference(arm, action, fps, scale)
            limits.update(band)
        except (ImportError, KeyError, OSError, ValueError) as exc:
            missing['reference'] = 'cannot compare raised_s or jump_m_s for %s: %s' % (action, exc)
    else:
        missing['reference'] = 'no action to compare raised_s or jump_m_s'
    rows = [dict(frame=f, flags=[]) for f in range(start, end + 1)]
    findings = []
    for side in 'LR':
        m = {k: np.round(v, 3) for k, v in _side(P, W, side, fps, ground, scale).items()}
        for i, row in enumerate(rows):
            row[side] = {k: float(v[i]) if np.isfinite(v[i]) else None for k, v in m.items()}
        for key, values in m.items():
            name = side + '.' + key
            if not np.isfinite(values).any():
                missing[name] = 'no consecutive plant' if key == 'slip_mm' else 'no interior frame'
            if key not in limits:
                continue
            lo, hi = limits[key]
            over = np.maximum(lo - values, values - hi)
            bad = np.flatnonzero(over > 0)
            if len(bad):
                worst = int(np.nanargmax(over))
                findings.append(dict(measure=name, frame=start + worst, value=float(values[worst]), count=len(bad)))
                for i in bad:
                    rows[i]['flags'].append(name)
    return dict(arm=arm.name, action=action, frames=[start, end], fps=fps, ground_m=ground, reference=ref,
                limits=limits, rows=rows, findings=findings, unobserved=missing)


def shot(arms, planned, start, end):
    """Saved shot. Measure slide for everyone, and pose and size for the planned people."""
    tracks, pixels, slide = _sample(planned, start, end, arms)
    reports = {a.name: _report(a, tracks[a.name], start, end, None) for a in planned}
    return slide, pixels, reports


def check(arm, start=None, end=None, ground=None):
    """A report on one armature, or {name: report} for a list, over inclusive scene frames.
    Ground defaults to each rig's first origin Z. JSON null for unobserved samples (a jump
    needs both neighbours, a slide needs a continued plant)."""
    sc = bpy.context.scene
    start = sc.frame_start if start is None else int(start)
    end = sc.frame_end if end is None else int(end)
    if end < start:
        raise ValueError('empty frame range')
    many = isinstance(arm, (list, tuple))
    arms = arm if many else [arm]
    if not arms:
        return {}
    tracks, _, _ = _sample(arms, start, end)
    reports = {a.name: _report(a, tracks[a.name], start, end, ground) for a in arms}
    return reports if many else reports[arm.name]
