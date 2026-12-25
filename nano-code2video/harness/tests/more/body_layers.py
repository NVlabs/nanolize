# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closeup.perform and closeup.contact: each layer does what it says, can be switched off, leaves the authored
action alone, and pinned contacts hold after the layers (measured in the scene, also after saving)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _body_util import blender, values, work  # noqa: E402

import numpy as np  # noqa: E402
from closeup import perform as P  # noqa: E402

fps, n = 24.0, 96
t = np.arange(n)
step = np.where(t < 40, 0.0, 1.0)
ramp = np.clip((t - 40) / 12.0, 0, 1)
ramp = ramp * ramp * (3 - 2 * ramp)

# follow-through: later, past the end, settled; further out is later still
f0 = ramp + P.follow_through(ramp, 1.0, fps, link=0)
f2 = ramp + P.follow_through(ramp, 1.0, fps, link=2)
assert f0[46] < ramp[46] and f2[46] < f0[46], "the far end of a chain must lag more"
assert f0.max() > 1.005 and f2.max() > f0.max(), "it must swing past the end"
assert abs(f0[-1] - 1) < 2e-3 and abs(f2[-1] - 1) < 2e-2, "it must settle"
assert np.abs(P.follow_through(ramp, 0.0, fps)).max() == 0
# anticipation: a move the other way before the move, nothing once it is under way or over
a = P.anticipation(ramp[:, None], 1.0, fps)[:, 0]
assert a[34:41].min() < -0.01 and abs(a[52:]).max() < 1e-3 and abs(a[:20]).max() < 1e-6, (a.min(), abs(a[52:]).max())
# weight shift: the root goes with the hand, ahead of it, and stays small
eff = np.stack([0.4 * ramp, np.zeros(n), np.full(n, 1.0)], axis=1)
w = P.weight_shift(eff, 1.0, fps)
assert 0.005 < w[:, 0].max() - w[:, 0].min() < 0.05 and np.abs(w[:, 1]).max() < 1e-9 and w[:, 2].max() <= 1e-12
lead = int(np.argmax(np.gradient(w[:, 0]))) - int(np.argmax(np.gradient(ramp)))
assert lead < 0, "the weight must start before the hand (%d frames)" % lead
assert np.linalg.norm(P.weight_shift(eff * 50, 1.0, fps)[:, :2], axis=1).max() <= 0.03 + 1e-9, "the cap must hold"
# breathing: 10 to 20 breaths a minute, not periodic, held when asked
b = P.breathing(24 * 60, 1.0, fps, seed=1)
breaths = int(np.sum(np.diff(np.sign(b)) > 0))
assert 10 <= breaths <= 20 and abs(b.mean()) < 0.15 and np.abs(b).max() < 1.3, (breaths, b.mean())
gaps = np.diff(np.where(np.diff(np.sign(b)) > 0)[0])
assert gaps.std() > 1.0, "no two breaths the same"
held = P.breathing(24 * 60, 1.0, fps, seed=1, hold=[(300, 420)])
assert np.abs(np.diff(held[320:400])).max() < 0.25 * np.abs(np.diff(b[320:400])).max()
# corrections: small, zero on average, different with another seed, the same with the same seed
p1, r1 = P.corrections(n, 1.0, fps, seed=2)
p2, _ = P.corrections(n, 1.0, fps, seed=3)
p3, _ = P.corrections(n, 1.0, fps, seed=2)
assert np.abs(p1).max() < 0.008 and np.abs(p1.mean(axis=0)).max() < 1e-9 and np.degrees(np.abs(r1).max()) < 5
assert np.abs(p1 - p2).max() > 1e-4 and np.abs(p1 - p3).max() == 0
assert np.abs(P.corrections(n, 0.0, fps, seed=2)[0]).max() == 0
# cloth: left behind when the part starts, swings on after it stops, capped
c = P.cloth_lag(eff, 1.0, fps)
start = int(np.argmax(np.abs(c[:, 0]) > 1e-4))
assert c[start + 2, 0] < 0 < c[:, 0].max(), "cloth must first stay behind, then swing past"
assert np.linalg.norm(c, axis=1).max() <= 0.015 + 1e-9 and np.abs(c[-1]).max() < 1e-3
assert P.review_frames(1, 96) == dict(sequence=(1, 96), native_stills=[49])

BODY = r'''
from closeup import perform, contact
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, 48
arm = bpy.data.armatures.new("rig"); ob = bpy.data.objects.new("rig", arm); scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="EDIT")
def bone(name, head, tail, parent=None, connect=False):
    b = arm.edit_bones.new(name); b.head = head; b.tail = tail
    if parent: b.parent = arm.edit_bones[parent]; b.use_connect = connect
bone("pelvis", (0, 0, 1.0), (0, 0, 1.15))
bone("chest", (0, 0, 1.15), (0, 0, 1.45), "pelvis", True)
bone("upper", (0.2, 0, 1.4), (0.2, -0.3, 1.4), "chest")
bone("fore", (0.2, -0.3, 1.4), (0.2, -0.56, 1.4), "upper", True)
bone("hand", (0.2, -0.56, 1.4), (0.2, -0.65, 1.4), "fore", True)
bone("cuff", (0.2, -0.50, 1.43), (0.2, -0.50, 1.47), "fore")
bone("other", (-0.2, 0, 1.4), (-0.2, -0.28, 1.22), "chest")
bone("other2", (-0.2, -0.28, 1.22), (-0.2, -0.52, 1.36), "other", True)
bone("stick", (0, 0, 1.0), (0.4, 0, 1.0), "pelvis")
bpy.ops.object.mode_set(mode="OBJECT")
for pb in ob.pose.bones: pb.rotation_mode = "QUATERNION"
apron = bpy.data.objects.new("apron", None); scene.collection.objects.link(apron)
apron.parent = ob; apron.parent_type = "BONE"; apron.parent_bone = "pelvis"
# the author's animation: the arm swings out and stops, the pelvis does not move at all
from mathutils import Quaternion
for f, ang in ((1, 0.0), (16, 0.0), (26, 0.9), (48, 0.9)):
    ob.pose.bones["upper"].rotation_quaternion = Quaternion((0, 0, 1), ang)
    ob.pose.bones["upper"].keyframe_insert("rotation_quaternion", frame=f)
    ob.pose.bones["fore"].rotation_quaternion = Quaternion((1, 0, 0), -0.4 * ang)
    ob.pose.bones["fore"].keyframe_insert("rotation_quaternion", frame=f)
base = ob.animation_data.action
base_name = base.name
def fcurves(act):
    if getattr(act, "layers", None) and len(act.layers):
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out
    return list(act.fcurves)
def keys(act):
    return sorted((fc.data_path, fc.array_index, tuple(round(k.co[1], 7) for k in fc.keyframe_points)) for fc in fcurves(act))
before = keys(base)
def sample(names=("pelvis", "chest", "upper", "fore", "hand", "cuff", "other")):
    out = []
    for f in range(1, 49):
        scene.frame_set(f)
        out.append([np.array(ob.matrix_world @ ob.pose.bones[b].matrix) for b in names] + [np.array(apron.matrix_world)])
    return np.array(out)
authored = sample()
spec = dict(root=(ob, "pelvis"), chest=(ob, "chest"), effector=(ob, "hand"),
            chain=[(ob, "upper"), (ob, "fore"), (ob, "hand")], cloth=[(ob, "cuff"), apron])
# the other hand is planted: it must stay where the author put it although the body under it now moves
# (an arm of two bones can keep its hand in place while the shoulder moves; one bone alone could not)
tip = (0, ob.data.bones["other2"].length, 0)
rep = perform.apply(spec, (1, 48), layers=dict(corrections=1.0), seed=4,
                    pins=[dict(ctrl=(ob, "other2"), point=tip, frames=(1, 48), chain=[(ob, "other"), (ob, "other2")])])
assert ob.animation_data.action.name == base_name + ".perf" and ob["closeup_perf_base"] == base_name
assert keys(bpy.data.actions[base_name]) == before, "the authored action was changed"
assert bpy.data.actions[base_name].use_fake_user
layered = sample()
d = np.abs(layered - authored)
print("T moved", " ".join("%.5f" % d[:, i, :3, 3].max() for i in range(8)))
print("T turned", " ".join("%.5f" % d[:, i, :3, :3].max() for i in range(8)))
print("T settled", d[-1, :6, :3, :].max(), d[-1, 7, :3, :].max())
print("T layers", len(rep["layers"]), len(rep["skipped"]))
print("T pin", rep["pins"][0]["largest_error_mm"], contact.measure((ob, "other2"), None, (1, 48), tip) * 1e3)
# a target that cannot be reached is reported as it is, not hidden: one bone cannot keep its far end still
far = contact.pin((ob, "stick"), None, (1, 48), point=(0, 0.4, 0), chain=[(ob, "stick")], quiet=True)
print("T unreachable", far * 1e3)
print("T review", rep["review"]["sequence"][0], rep["review"]["sequence"][1], rep["review"]["native_stills"][0])
# all layers off: the copy plays exactly what the author wrote
perform.remove([ob])
assert ob.animation_data.action.name == base_name and "closeup_perf_base" not in ob
rep0 = perform.apply(spec, (1, 48), layers={k: 0 for k in perform.LAYERS})
print("T off", np.abs(sample() - authored).max(), len(rep0["layers"]), len(rep0["skipped"]))
perform.remove([ob])
print("T back", np.abs(sample() - authored).max())
# one layer alone moves only what it is for
rep1 = perform.apply(dict(root=(ob, "pelvis"), chest=(ob, "chest")), (1, 48), layers=dict(breathing=1.0))
one = np.abs(sample() - authored)
print("T breath", " ".join("%.6f" % one[:, i].max() for i in (0, 1)), ",".join(sorted(rep1["layers"])))
perform.remove([ob])
try:
    perform.apply(spec, (1, 48), layers=dict(swagger=1))
    raise SystemExit("an unknown layer must be refused")
except KeyError:
    pass
# a contact on a moving thing, on a rig of its own: a fingertip rides on a turning wheel
perform.apply(spec, (1, 48), seed=4)
arm2 = bpy.data.armatures.new("rig2"); ob2 = bpy.data.objects.new("rig2", arm2); scene.collection.objects.link(ob2)
ob2.location = (2, 0, 0)
bpy.context.view_layer.objects.active = ob2
bpy.ops.object.mode_set(mode="EDIT")
a = arm2.edit_bones.new("a"); a.head = (0, 0, 0); a.tail = (0, -0.3, 0.1)
b = arm2.edit_bones.new("b"); b.head = (0, -0.3, 0.1); b.tail = (0, -0.55, 0); b.parent = a; b.use_connect = True
bpy.ops.object.mode_set(mode="OBJECT")
for pb in ob2.pose.bones: pb.rotation_mode = "QUATERNION"
tip2 = (0, ob2.data.bones["b"].length, 0)
wheel = bpy.data.objects.new("wheel", None); scene.collection.objects.link(wheel)
wheel.location = (2, -0.45, 0); wheel.rotation_mode = "XYZ"
wheel.keyframe_insert("rotation_euler", frame=1)
wheel.rotation_euler = (0.5, 0, 0); wheel.keyframe_insert("rotation_euler", frame=48)
scene.frame_set(1)
worst = contact.pin((ob2, "b"), wheel, (1, 48), point=tip2, chain=[(ob2, "a"), (ob2, "b")])
print("T wheel", worst * 1e3, contact.measure((ob2, "b"), wheel, (1, 48), tip2) * 1e3)
hi, lo = contact.slip((ob2, "b"), (2, -0.45, 0), (0, 0, 1), (1, 48), tip2)
print("T slip", hi * 1e3, lo * 1e3)
final = sample()
np.save(sys.argv[-1] + ".npy", final)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
'''
out = blender(BODY, work / "layers.blend")
moved = values(out, "T moved")
# pelvis (weight), chest (breath), upper/fore/hand (chain), cuff and apron (cloth) all moved, by centimetres at most
# in the middle of a quick swing (a part that arrives a frame late is far from where it was), and once the swing
# is over the body is back within what breath and small corrections make
assert all(1e-4 < m < 0.15 for m in moved[:6] + moved[7:]), moved
turned = values(out, "T turned")
assert max(turned[2:5]) > 0.02 and max(turned[:6] + turned[7:]) < 0.45, turned
settled = values(out, "T settled")
assert max(settled) < 0.03, settled
assert values(out, "T layers") == [6, 0]
pin = values(out, "T pin")
assert pin[0] < 0.2 and pin[1] < 0.2, pin
assert values(out, "T unreachable")[0] > 1.0, "a contact that cannot hold must be reported with its error"
assert values(out, "T review") == [1, 48, 25]
off = values(out, "T off")
assert off[0] < 1e-5 and off[1:] == [0, 6], off
assert values(out, "T back")[0] < 1e-6
breath = values(out.replace(" breathing", " 0"), "T breath")
assert breath[0] < 1e-9 or breath[0] < 1e-3, breath        # the pelvis is not what breathes
assert 1e-4 < breath[1] < 0.02, breath
assert "T breath" in out and out.split("T breath")[1].splitlines()[0].strip().endswith("breathing")
wheel = values(out, "T wheel")
assert wheel[0] < 0.2 and wheel[1] < 0.2, wheel
assert "CLOSEUP pin b -> wheel: frames 1..48, largest error" in out
assert "CLOSEUP look at both before accepting" in out

# the saved file plays the same without Python
CHECK = r'''
ob = bpy.data.objects["rig"]; apron = bpy.data.objects["apron"]; scene = bpy.context.scene
want = np.load(sys.argv[-1] + ".npy")
worst = 0.0
for f in (1, 13, 24, 37, 48):
    scene.frame_set(f)
    got = [np.array(ob.matrix_world @ ob.pose.bones[b].matrix) for b in ("pelvis", "chest", "upper", "fore", "hand", "cuff", "other")] + [np.array(apron.matrix_world)]
    worst = max(worst, float(np.abs(np.array(got) - want[f - 1]).max()))
print("T reopened", worst, int(bpy.app.autoexec_fail), len([a for a in bpy.data.actions if a.name.endswith(".perf")]))
'''
out2 = blender(CHECK, work / "layers.blend", src=work / "layers.blend")
re = values(out2, "T reopened")
assert re[0] < 1e-5 and re[1] == 0 and re[2] >= 1, re
print("body_layers: six layers on a plain rig, pins %.3f and %.3f mm, authored action untouched" % (pin[1], wheel[1]))
