# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small studio that renders the shared hand alone, in a grip on a plain object, to look at it before it goes
into a scene (and to try a skin tone, a sleeve or a size from the contract).

    blender -b --factory-startup -P ~/kit/closeup/look.py -- --grip pinch --side R --tone medium --sleeve \
        --views back side --out /path/prefix --size 1280 720 --samples 64 [--frames 24] [--save x.blend]
        [--only 1 12 24] [--close 12 [--close-size 3840 2160]]

Writes PREFIX_<grip>_<view>.png (with --frames N > 1: PREFIX_<grip>_<view>_NNNN.png, the thing moves and the
hand follows; --only renders just those frames). --close F also writes PREFIX_<grip>_<view>_close.png: the part
of frame F that holds the hand, cut from the frame at the close size, which is the picture a close look is
given. Prints the CLOSEUP lines of the fit. Renders on the GPU when one is there, else on the CPU.
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from closeup import build, hand as H  # noqa: E402

Z = np.array([0.0, 0.0, 1.0])


def mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def cylinder(name, shape, material, verts=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=shape.r, depth=2 * shape.h)
    ob = bpy.context.object
    ob.name = name
    q = Vector((0, 0, 1)).rotation_difference(Vector(shape.a))
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = q
    ob.location = shape.c
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(material)
    return ob


def slab(name, shape, size, material, thick=0.02):
    """A box whose top face is the plane."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name = name
    ob.scale = (size, size, thick)
    q = Vector((0, 0, 1)).rotation_difference(Vector(shape.nrm))
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = q
    ob.location = Vector(shape.c) - Vector(shape.nrm) * thick * 0.5
    ob.data.materials.append(material)
    return ob


def studio(scene, target, size, samples):
    scene.render.engine = "CYCLES"
    try:
        import cuda_setup
        cuda_setup.enable_cuda(scene)
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Filmic" if "Filmic" in [
        v.identifier for v in type(scene.view_settings).bl_rna.properties["view_transform"].enum_items] else "AgX"
    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.10, 0.105, 0.11, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = world
    t = Vector(target)
    for name, off, energy, sz, col in (("key", (0.35, -0.45, 0.55), 7.0, 0.35, (1.0, 0.96, 0.9)),
                                       ("fill", (-0.55, -0.25, 0.25), 1.6, 0.6, (0.85, 0.92, 1.0)),
                                       ("rim", (-0.15, 0.55, 0.35), 4.0, 0.25, (1.0, 1.0, 1.0))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size, ld.color = energy, sz, col
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = t + Vector(off)
        lo.rotation_euler = (t - lo.location).to_track_quat("-Z", "Y").to_euler()


def camera(scene, name, target, direction, dist, lens=85.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.dof.use_dof = False
    co = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(co)
    co.location = Vector(target) + Vector(direction).normalized() * dist
    co.rotation_euler = (Vector(target) - co.location).to_track_quat("-Z", "Y").to_euler()
    return co


def hand_box(scene, cam, rig, margin=0.22, least=0.45):
    """The part of the frame that holds the hand (wrist to fingertips), as a box with the shape of the frame:
    (x0, y0, x1, y1) in fractions of the frame from the bottom left."""
    from bpy_extras.object_utils import world_to_camera_view
    if cam.data.type == 'PANO' and cam.data.get('camlike_lens'):       # a bent lens of kit/camlike.py: its own projection
        from camlike import to_view as world_to_camera_view
    pts = []
    for pb in rig.arm.pose.bones:
        if pb.name == "forearm":
            continue
        for p in (pb.head, pb.tail):
            v = world_to_camera_view(scene, cam, rig.arm.matrix_world @ p)
            pts.append((v.x, v.y))
    pts = np.array(pts)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    side = min(1.0, max(least, float((hi - lo).max()) * (1 + 2 * margin)))
    c = 0.5 * (lo + hi)
    x0 = min(1 - side, max(0.0, c[0] - side / 2))
    y0 = min(1 - side, max(0.0, c[1] - side / 2))
    return x0, y0, x0 + side, y0 + side


# grip -> the thing, how the arm comes, what moves
def case(grip, side):
    sx = 1.0 if side == "R" else -1.0            # the arm comes from the hand's own side
    if grip == "pinch":
        shape = H.Cylinder((0, 0, 0.25), (0, -1, 0), 0.012, 0.03)
        return dict(shape=shape, toward=(0.25 * sx, -1, -0.25), at=None, palm=(0, 0, -1), kind="knob",
                    move=("turn", shape.c, shape.a, 40.0))
    if grip == "tripod":
        a = H.unit((0.22 * sx, -0.38, 0.9))
        tip = np.array([0, 0, 0.0])
        shape = H.Cylinder(tip + a * 0.07, a, 0.004, 0.14)
        return dict(shape=shape, toward=(0.45 * sx, -1, 0.35), at=tip + a * 0.032, palm=(0, 0, -1), kind="pen",
                    move=("slide", (0.03 * sx, 0.012, 0.0)))
    if grip == "power":
        shape = H.Cylinder((0, 0, 0.25), (1, 0, 0), 0.016, 0.36)
        return dict(shape=shape, toward=(0.1 * sx, -1, -0.15), at=None, palm=(0, 0.3, -1), kind="bar",
                    move=("slide", (0.0, 0.0, 0.04)))
    if grip == "point":
        shape = H.Plane((0, 0, 0.25), (0, -1, 0))
        return dict(shape=shape, toward=(0.2 * sx, -1, -0.2), at=None, palm=(0, 0, -1), kind="wall", move=None)
    shape = H.Plane((0, 0, 0.0), (0, 0, 1))
    return dict(shape=shape, toward=(0.25 * sx, -1, 0.0), at=None, palm=(0, 0, -1), kind="table",
                move=("slide", (0.06 * sx, 0.03, 0.0)) if grip == "flat" else None)


VIEWS = {  # direction from the target to the camera (for a right hand; mirrored in X for a left hand), distance
    "back": ((0.30, -0.55, 0.78), 0.62),
    "side": ((1.0, -0.25, 0.22), 0.62),
    "front": ((-0.25, 0.9, 0.45), 0.62),
    "low": ((-0.75, -0.55, 0.16), 0.62),
    "palm": ((0.15, -0.35, -0.92), 0.62),
    # the two a film's close-up of a working hand mostly uses: three-quarter from above on the thumb's side, and
    # over the forearm (what the person whose hand it is sees)
    "three": ((-0.62, -0.38, 0.68), 0.62),
    "over": ((-0.30, -0.78, 0.55), 0.62),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grip", default="pinch")
    ap.add_argument("--side", default="R")
    ap.add_argument("--tone", default="medium")
    ap.add_argument("--length", type=float, default=None)
    ap.add_argument("--sleeve", action="store_true")
    ap.add_argument("--views", nargs="+", default=["back", "side"])
    ap.add_argument("--out", default="closeup_look")
    ap.add_argument("--size", nargs=2, type=int, default=[1280, 720])
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--subdiv", type=int, default=2)
    ap.add_argument("--no-press", action="store_true")
    ap.add_argument("--save", default="")
    ap.add_argument("--dist", type=float, default=0.0)
    ap.add_argument("--template", action="store_true", help="show the grip's starting pose, not fitted")
    ap.add_argument("--only", nargs="*", type=int, default=None, help="render only these frames")
    ap.add_argument("--close", type=int, default=0, help="also write the part of this frame that holds the hand")
    ap.add_argument("--close-size", nargs=2, type=int, default=[3840, 2160], help="size of the frame it is cut from")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    scene = bpy.context.scene
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob)
    rig = build.make("Hand", side=a.side, length=a.length, tone=a.tone, subdiv=a.subdiv,
                     sleeve=dict(color=(0.07, 0.09, 0.15)) if a.sleeve else None)
    if a.grip == "open":
        rig.place(np.eye(4), 1)
        rig.pose(None, 1)
        target, fit, thing = np.array([0.09, 0, 0]), None, None
    else:
        c = case(a.grip, a.side)
        shape = c["shape"]
        grey = mat("thing", (0.55, 0.56, 0.58), 0.35, 0.0)
        if shape.kind == "cylinder":
            thing = cylinder(c["kind"], shape, mat("metal", (0.75, 0.74, 0.72), 0.3, 1.0) if c["kind"] != "pen" else mat("pen", (0.08, 0.1, 0.35), 0.3))
            if c["kind"] == "knob":
                slab("panel", H.Plane(shape.c - shape.a * shape.h, shape.a), 1.2, grey)
                slab("floor", H.Plane((0, 0, -0.2), (0, 0, 1)), 3.0, mat("floor", (0.32, 0.32, 0.33), 0.7))
            elif c["kind"] == "pen":
                slab("paper", H.Plane((0, 0, 0), (0, 0, 1)), 1.5, mat("paper", (0.82, 0.8, 0.75), 0.8))
            else:
                slab("floor", H.Plane((0, 0, -0.2), (0, 0, 1)), 3.0, mat("floor", (0.32, 0.32, 0.33), 0.7))
        else:
            thing = slab(c["kind"], shape, 1.6, mat("top", (0.5, 0.42, 0.33), 0.55) if c["kind"] == "table" else grey)
            if c["kind"] == "wall":
                slab("floor", H.Plane((0, 0, -0.2), (0, 0, 1)), 3.0, mat("floor", (0.32, 0.32, 0.33), 0.7))
        avoid = []
        if c["kind"] == "knob":
            avoid = [H.Plane(shape.c - shape.a * shape.h, shape.a)]
        elif c["kind"] == "pen":
            avoid = [H.Plane((0, 0, 0), (0, 0, 1))]
        if a.template:
            root = H.stand(rig.h, a.grip, shape, c["toward"], c["at"], c["palm"])
            fit = H.Fit(rig.h, rig.h.full(H.GRIPS[a.grip]["pose"]), root, [], shape, H.PRESS)
            rig.apply(fit, 1)
        else:
            fit = rig.grip(a.grip, shape, toward=c["toward"], at=c["at"], palm=c["palm"], frame=1, avoid=avoid)
        target = fit.points.mean(axis=0) if len(fit.points) else np.array(shape.c if c["at"] is None else c["at"])
        if a.frames > 1 and c["move"]:
            mv = c["move"]
            moves = []
            for k in range(1, a.frames):
                u = k / (a.frames - 1)
                u = u * u * (3 - 2 * u)
                if mv[0] == "turn":
                    M = H.about(np.asarray(mv[1], dtype=float), H.rot(H.unit(mv[2]), mv[3] * u))
                else:
                    M = H.rigid(np.asarray(mv[1], dtype=float) * u)
                moves.append(M)
            if shape.kind == "cylinder":
                M0 = thing.matrix_world.copy()
                thing.keyframe_insert("location", frame=1)
                thing.keyframe_insert("rotation_quaternion", frame=1)
                for k, M in enumerate(moves):
                    thing.matrix_world = Matrix(M.tolist()) @ M0
                    thing.keyframe_insert("location", frame=2 + k)
                    thing.keyframe_insert("rotation_quaternion", frame=2 + k)
            rig.follow(fit, moves, 1)
            scene.frame_end = a.frames
        if not a.no_press and not a.template:
            rig.press(thing)                               # after the follow: the skin near the thing in any frame
    studio(scene, target, a.size, a.samples)
    for v in a.views:
        d, dist = VIEWS[v]
        d = (d[0] * (1.0 if a.side == "R" else -1.0), d[1], d[2])
        cam = camera(scene, "cam_" + v, target, d, a.dist or dist)
        scene.camera = cam
        for f in range(1, a.frames + 1):
            if a.only and f not in a.only:
                continue
            scene.frame_set(f)
            scene.render.filepath = "%s_%s_%s%s.png" % (a.out, a.grip, v, "_%04d" % f if a.frames > 1 else "")
            bpy.ops.render.render(write_still=True)
            print("LOOK wrote", scene.render.filepath)
        if a.close:
            scene.frame_set(min(a.close, a.frames))
            bpy.context.view_layer.update()
            r = scene.render
            box = hand_box(scene, cam, rig)
            r.resolution_x, r.resolution_y = a.close_size
            r.use_border, r.use_crop_to_border = True, True
            r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = box
            r.filepath = "%s_%s_%s_close.png" % (a.out, a.grip, v)
            bpy.ops.render.render(write_still=True)
            print("LOOK wrote", r.filepath, "frame %d, box %.3f %.3f %.3f %.3f of %d x %d" % (
                min(a.close, a.frames), *box, *a.close_size))
            r.use_border, r.use_crop_to_border = False, False
            r.resolution_x, r.resolution_y = a.size
    if fit is not None and not a.template:
        print("CLOSEUP scene check: contacts as the scene evaluates them differ by %.3f mm from the fit" % (rig.contacts(fit, 1) * 1e3))
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=a.save)


main()
