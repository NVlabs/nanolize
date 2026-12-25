# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Contact locking for any rig: pin a point of a body to a target over a frame range, report the largest error.

    from closeup import contact
    worst = contact.pin((arm, "hand.R"), target=knob, frames=(20, 68), point=(0, 0.09, 0),
                        chain=[(arm, "upper_arm.R"), (arm, "forearm.R")])
    # CLOSEUP pin hand.R -> knob: frames 20..68, largest error 0.21 mm

A control is an object, or `(armature object, "bone name")`. The point is given in the control's own space
(default: its origin; for a bone the origin is the bone's head and +Y runs to its tail). The target is an
object (the point then rides on it, at the place it had at the first frame of the range, or at `target_point`
in the object's space), a fixed world point, or None: then the point is held where the animation had it at the
first frame of the range (a planted hand or foot).

How the point is brought back, every frame: with `chain` (bones in order from the body towards the pinned
control, for example upper arm and forearm) those bones are turned a little; without it the control itself (or `mover`) is
shifted. Keys are written for every frame of the range on what was moved; nothing needs Python afterwards.
`measure` evaluates the finished animation again and returns the largest distance, so the number is taken
from the scene and not from the solver.
"""
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector


def _split(ctrl):
    if isinstance(ctrl, (tuple, list)):
        return ctrl[0], ctrl[1]
    return ctrl, None


def name_of(ctrl):
    ob, bone = _split(ctrl)
    return bone or ob.name


def world(ctrl):
    ob, bone = _split(ctrl)
    return ob.matrix_world @ ob.pose.bones[bone].matrix if bone else ob.matrix_world.copy()


def set_world(ctrl, M):
    ob, bone = _split(ctrl)
    if bone:
        ob.pose.bones[bone].matrix = ob.matrix_world.inverted() @ M
    else:
        ob.matrix_world = M
    bpy.context.view_layer.update()


def target_of(ctrl):
    ob, bone = _split(ctrl)
    return ob.pose.bones[bone] if bone else ob


def rot_path(t):
    return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(t.rotation_mode, "rotation_euler")


def key(ctrl, frame, last=None, scale=False):
    """Key location and rotation (and scale) of a control at a frame, keeping quaternions on one side."""
    t = target_of(ctrl)
    if t.rotation_mode == "QUATERNION" and last is not None:
        q = last.get(id(t))
        if q is not None and q.dot(t.rotation_quaternion) < 0:
            t.rotation_quaternion.negate()
        last[id(t)] = t.rotation_quaternion.copy()
    t.keyframe_insert("location", frame=frame)
    t.keyframe_insert(rot_path(t), frame=frame)
    if scale:
        t.keyframe_insert("scale", frame=frame)


def _point_world(ctrl, point):
    return world(ctrl) @ Vector(point)


def _goal(target, target_point, frame0_world):
    if target is None:
        return lambda: frame0_world
    if isinstance(target, bpy.types.Object):
        return lambda: target.matrix_world @ target_point
    v = Vector(target)
    return lambda: v


def _solve(ctrl, point, goal, chain, mover, tol, rounds):
    """Bring the point to the goal in the current frame. Returns what was changed."""
    touched = []
    for _ in range(rounds):
        p = _point_world(ctrl, point)
        err = goal - p
        if err.length < tol:
            break
        if chain:
            # all links turn a little at once (damped least squares): the smallest turns that close the gap
            J = np.zeros((3, 3 * len(chain)))
            for i, link in enumerate(chain):
                r = p - world(link).translation
                J[:, 3 * i:3 * i + 3] = -np.array([[0.0, -r.z, r.y], [r.z, 0.0, -r.x], [-r.y, r.x, 0.0]])
            A = J @ J.T
            w = J.T @ np.linalg.solve(A + (1e-3 * np.trace(A) / 3 + 1e-12) * np.eye(3), np.array(err))
            for i, link in enumerate(chain):             # from the body out: a link's head moves with its parents
                v = w[3 * i:3 * i + 3]
                a = float(np.linalg.norm(v))
                if a < 1e-12:
                    continue
                a2 = min(a, 0.35)
                Mw = world(link)
                head = Mw.translation.copy()
                R = Matrix.Translation(head) @ Quaternion(Vector(v / a), a2).to_matrix().to_4x4() @ Matrix.Translation(-head)
                set_world(link, R @ Mw)
                if link not in touched:
                    touched.append(link)
        else:
            m = mover or ctrl
            Mw = world(m)
            set_world(m, Matrix.Translation(err) @ Mw)
            if m not in touched:
                touched.append(m)
    return touched


def pin(ctrl, target=None, frames=(1, 1), point=(0.0, 0.0, 0.0), target_point=None, chain=None, mover=None,
        tol=1e-5, rounds=48, quiet=False):
    """Pin `point` of `ctrl` to `target` over frames[0]..frames[1] (inclusive). Returns the largest error (m)."""
    scene = bpy.context.scene
    keep = scene.frame_current
    f0, f1 = int(frames[0]), int(frames[1])
    point = Vector(point)
    scene.frame_set(f0)
    start = _point_world(ctrl, point)
    if isinstance(target, bpy.types.Object):
        target_point = Vector(target_point) if target_point is not None else target.matrix_world.inverted() @ start
    goal = _goal(target, target_point, start.copy())
    last = {}
    moved = list(chain) if chain else [mover or ctrl]
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        _solve(ctrl, point, goal(), chain, mover, tol, rounds)
        for c in moved:
            key(c, f, last)
    worst = measure(ctrl, target, (f0, f1), point, target_point, start)
    scene.frame_set(keep)
    if not quiet:
        tn = target.name if isinstance(target, bpy.types.Object) else ("a fixed point" if target is not None else "where it was")
        print("CLOSEUP pin %s -> %s: frames %d..%d, largest error %.2f mm" % (name_of(ctrl), tn, f0, f1, worst * 1e3))
    return worst


def measure(ctrl, target=None, frames=(1, 1), point=(0.0, 0.0, 0.0), target_point=None, start=None):
    """Largest distance (m) between the point and its target over the frames, as the scene evaluates it now."""
    scene = bpy.context.scene
    keep = scene.frame_current
    f0, f1 = int(frames[0]), int(frames[1])
    point = Vector(point)
    scene.frame_set(f0)
    if start is None:
        start = _point_world(ctrl, point)
    if isinstance(target, bpy.types.Object) and target_point is None:
        target_point = target.matrix_world.inverted() @ start
    goal = _goal(target, Vector(target_point) if target_point is not None else None, Vector(start))
    worst = 0.0
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        worst = max(worst, (_point_world(ctrl, point) - goal()).length)
    scene.frame_set(keep)
    return worst


def slip(ctrl, surface_point, normal, frames, point=(0.0, 0.0, 0.0)):
    """How far (m) a point that should stay on a surface leaves it over the frames: (largest gap above,
    largest depth below). `surface_point` and `normal` are in the world."""
    scene = bpy.context.scene
    keep = scene.frame_current
    n = Vector(normal).normalized()
    hi = lo = 0.0
    for f in range(int(frames[0]), int(frames[1]) + 1):
        scene.frame_set(f)
        d = (_point_world(ctrl, Vector(point)) - Vector(surface_point)).dot(n)
        hi, lo = max(hi, d), max(lo, -d)
    scene.frame_set(keep)
    return hi, lo
