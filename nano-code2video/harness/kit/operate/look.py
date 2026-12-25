# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small stand to look at the figure at work before it goes into a scene: a seat, a rim on a column, a lever
with a ball on it, a desk, three lamps. It renders what a close shot from behind needs to be judged on:

    blender -b --factory-startup -P ~/kit/operate/look.py -- --out DIR [--shots behind,hands,seq,side]
            [--head helmet|cap|hood] [--hands gloves|mittens] [--stature 1.76] [--seed 0] [--detail 1]
            [--samples 128] [--width 3840] [--save FILE.blend]

            [--form open|full] [--peak 1] [--yoke 1] [--wings 1] [--worn 0.35] [--leather 0]

    behind.png            the figure from behind the right shoulder, both hands on the rim (a third of the frame)
    head.png, head_front.png   (shot "head") the helmet, the collar and the shoulders, close
    profile.png           (shot "profile") the whole figure from beside: its back on the seat
    blur.png              (shot "blur") the right hand on its way to the lever with the shutter open half a frame
    hand_R.png, hand_L.png   each hand cut out of that frame at 100 %
    seq_1.png .. seq_6.png, seq.png   the right hand leaves the rim for the lever and comes back (and all six on one sheet)
    side.png              the same pose from the side, close, to see the hands lie on the rim

Every picture it writes is printed as `OPERATE look rendered PATH`. `stand()` is also what the tests build.
"""
import argparse
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import operate                                              # noqa: E402
from operate import body as B, build, forms as Fm, surface as Sf   # noqa: E402

DEG = B.DEG
RIM_C, RIM_AX, RIM_R, RIM_TUBE = np.array([0.0, 0.50, 0.42]), B.unit([0.0, -1.0, 0.35]), 0.175, 0.016
LEVER = dict(pivot=(0.32, 0.36, 0.02), direction=(0.0, 0.15, 1.0), length=0.30, knob=0.024)


def _thing(name, V, F, mat, coll, parent=None):
    me = build._mesh(name, V, F)
    build._attr(me, "rest", np.asarray(V))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def furniture(body, coll, wings=True):
    """The seat, the rim on its column, the lever, the desk, the room. Returns {name: object}; the rim's ring
    turns with the empty `rim`. The seat's back stands where the figure's back is (the plane y = 0.012 of
    `body.up`, pressed in a little) and reaches the shoulders; with `wings` it goes on behind the head and
    has a wing beside each shoulder and each side of the head (their inner faces 0.33 m apart)."""
    up = body.up
    sh, top = body.m["shoulder height"], body.m["sitting height"] + 0.03
    dark = Sf.plain("stand.seat", (0.03, 0.03, 0.033), 0.62, bump=0.00012, scale=900.0)
    grip_ = Sf.plain("stand.rim", (0.022, 0.022, 0.024), 0.55, bump=0.00010, scale=1500.0)
    metal = Sf.plain("stand.metal", (0.45, 0.45, 0.47), 0.32, metallic=1.0, bump=0.00002)
    paint = Sf.plain("stand.paint", (0.07, 0.075, 0.08), 0.45, bump=0.00003)
    wall = Sf.plain("stand.wall", (0.09, 0.095, 0.10), 0.8, bump=0.0002, scale=40.0)
    out = {}
    seat = [Fm.tube(np.array([[0.0, -0.07, -0.058], [0.0, 0.45, -0.050]]), 0.25, 0.042, up=B.Z, seg=40, power=4.0, caps=("flat", "flat")),
            Fm.tube(np.array([up([0.0, -0.036, -0.06]), up([0.0, -0.036, sh + 0.03])]), 0.235, 0.045, up=B.Y, seg=40, power=4.0, caps=("flat", "round"))]
    if wings:
        seat.append(Fm.tube(np.array([up([0.0, -0.090, sh - 0.05]), up([0.0, -0.090, top])]), 0.175, 0.040, up=B.Y, seg=40, power=4.0, caps=("flat", "round")))
    for sg in (1.0, -1.0):
        seat.append(Fm.tube(np.array([up([sg * 0.235, -0.01, 0.06]), up([sg * 0.235, -0.01, 0.40])]), 0.035, 0.075, up=B.Y, seg=20))
        seat.append(Fm.tube(np.array([[sg * 0.25, 0.0, -0.01], [sg * 0.25, 0.40, -0.01]]), 0.035, 0.05, up=B.Z, seg=20))
        if wings:
            seat.append(Fm.tube(np.array([up([sg * 0.288, -0.02, sh - 0.17]), up([sg * 0.288, -0.02, sh + 0.02])]), 0.032, 0.075, up=B.Y, seg=20))
            seat.append(Fm.tube(np.array([up([sg * 0.195, 0.020, sh + 0.11]), up([sg * 0.195, 0.020, top - 0.02])]), 0.030, 0.100, up=B.Y, seg=20))
    me = build._skin("stand.seat", seat, 0.006, 4)
    build._attr(me, "rest", build._co(me))
    me.materials.append(dark)
    out["seat"] = bpy.data.objects.new("stand.seat", me)
    coll.objects.link(out["seat"])
    # the rim: a ring that turns, three spokes and a hub with it, a column that does not
    M = B.mount(RIM_C, RIM_AX)
    base = bpy.data.objects.new("rim.mount", None)          # where the rim is; `rim` turns in it about its own Z
    coll.objects.link(base)
    base.matrix_world = Matrix(M.tolist())
    piv = bpy.data.objects.new("rim", None)
    coll.objects.link(piv)
    piv.parent = base
    piv.rotation_mode = "XYZ"
    th = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    ring = np.stack([RIM_R * np.cos(th), RIM_R * np.sin(th), 0 * th], axis=1)
    out["rim"] = piv
    out["ring"] = _thing("rim.ring", *Fm.loop(ring, RIM_TUBE, seg=28), grip_, coll, piv)
    hub = [Fm.lump(np.array([0, 0, -0.03]), (0.05, 0.05, 0.03), seg=24)]
    for a in (0.0, np.pi, 1.5 * np.pi):
        d = np.array([np.cos(a), np.sin(a), 0.0])
        hub.append(Fm.tube(np.array([d * 0.03 + B.Z * -0.03, d * (RIM_R - 0.004) + B.Z * -0.004]), 0.016, 0.006, up=B.Z, seg=14))
    out["hub"] = _thing("rim.hub", *Fm.join(hub), paint, coll, piv)
    col = np.array([RIM_C - RIM_AX * 0.03, RIM_C - RIM_AX * 0.42])
    out["column"] = _thing("stand.column", *Fm.tube(col, 0.028, seg=24, caps=("flat", "flat")), paint, coll)
    lev = operate.lever("lever", **LEVER)
    top, base = lev.first()[:3, 3], np.array(LEVER["pivot"])
    out["knob"] = _thing("lever.knob", *Fm.lump(top, (LEVER["knob"],) * 3, seg=40), grip_, coll)
    out["shaft"] = _thing("lever.shaft", *Fm.join([Fm.tube(np.array([base, top]), 0.007, seg=16), Fm.lump(base, (0.05, 0.05, 0.035), seg=20)]), metal, coll)
    desk = [Fm.tube(np.array([[-0.75, 0.86, 0.18], [0.75, 0.86, 0.18]]), 0.17, 0.24, up=B.Z, seg=32, power=5.0, caps=("flat", "flat")),
            Fm.tube(np.array([[0.32, 0.20, -0.12], [0.32, 0.60, -0.12]]), 0.10, 0.12, up=B.Z, seg=24, power=5.0, caps=("flat", "flat"))]
    out["desk"] = _thing("stand.desk", *Fm.join(desk), paint, coll)
    dials = [Fm.lump(np.array([x, 0.685, 0.33 + 0.04 * (i % 2)]), (0.020, 0.006, 0.020), seg=20) for i, x in enumerate(np.linspace(-0.55, 0.55, 8))]
    out["dials"] = _thing("stand.dials", *Fm.join(dials), metal, coll)
    fl = -body.floor
    room = np.array([[-3, -3, fl], [3, -3, fl], [3, 3, fl], [-3, 3, fl], [-3, -3, fl + 3.2], [3, -3, fl + 3.2], [3, 3, fl + 3.2], [-3, 3, fl + 3.2]], dtype=float)
    rm = bpy.data.meshes.new("stand.room")
    rm.from_pydata(room.tolist(), [], [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    build._attr(rm, "rest", room)
    rm.materials.append(wall)
    out["room"] = bpy.data.objects.new("stand.room", rm)
    coll.objects.link(out["room"])
    for nm, loc, power, size in (("key", (-1.3, -0.5, 2.1), 110.0, 1.3), ("fill", (1.7, 0.2, 1.3), 22.0, 2.0), ("back", (0.9, -1.7, 2.0), 85.0, 0.9),
                                 ("front", (0.0, 1.9, 1.5), 30.0, 1.6)):
        ld = bpy.data.lights.new("stand." + nm, "AREA")
        ld.energy, ld.size = power, size
        lo = bpy.data.objects.new("stand." + nm, ld)
        coll.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.0, 0.3, 0.45)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return out, lev


def stand(fig=None, seconds=4.0, rate=240.0, fps=24, turn=25.0, press=True, wings=True, strict=True, **kw):
    """The figure at work on the stand: both hands on a rim that turns `turn` degrees each way, the right
    hand to the lever at 1.2 s and back at 2.5 s, the seat pushed about. Returns dict(fig, things, plan,
    motion, rim, lever): everything keyed, nothing rendered. strict=False: solved as a scene's module does
    (a rim turned further than the hands follow slips through them)."""
    scene = bpy.context.scene
    scene.render.fps = int(fps)
    for ob in list(scene.objects):
        if ob.name in ("Cube", "Light", "Camera"):
            bpy.data.objects.remove(ob)
    fig = fig or operate.figure("OP", **kw)
    coll = bpy.data.collections.new("stand")
    scene.collection.children.link(coll)
    build._tick("stand: figure")
    things, lev = furniture(fig.body, coll, wings)
    build._tick("stand: furniture")
    n = int(round(seconds * rate)) + 1
    t = np.arange(n) / rate
    ang = turn * DEG * np.sin(2 * np.pi * t / 4.0)
    rim = operate.rim("rim", RIM_C, RIM_AX, RIM_R, RIM_TUBE, angle=ang)
    plan = operate.Plan(fig.body, rate, steps=n)
    plan.hold("R", rim, "wrap", clock=3)
    plan.hold("L", rim, "wrap", clock=9)
    plan.events([dict(t=1.2, kind="hand", side="R", to="lever", grip="ball", until=2.5)], {"lever": lev})
    acc = np.stack([5.0 * np.sin(2 * np.pi * t / 4.0), -2.5 * np.cos(2 * np.pi * t / 2.7) + 1.0, 1.5 * np.sin(2 * np.pi * t / 0.9)], axis=1)
    plan.accel(acc)
    motion = plan.solve(strict=strict)
    for ln in motion.lines:
        if ln.startswith("OPERATE BEYOND"):
            print(ln, flush=True)
    build._tick("stand: solve")
    fig.bake(motion, fps=fps)
    build._tick("stand: bake")
    build.write_keys(things["rim"], "rotation_euler", np.stack([0 * ang, 0 * ang, ang], axis=1), fig.frame_of(np.arange(n)).astype(np.float32))
    if press:
        fig.press("R", things["ring"])
        fig.press("L", things["ring"])
        fig.press("R", things["knob"])
        fig.press("R", things["shaft"])
    scene.frame_start, scene.frame_end = 1, int(seconds * fps) + 1
    return dict(fig=fig, things=things, plan=plan, motion=motion, rim=rim, lever=lev)


# ---------------------------------------------------------------------- pictures
def camera(name, at, to, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens, cd.sensor_width, cd.clip_start = float(lens), 36.0, 0.05
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    return ob


def setup(samples=128, width=3840):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = int(samples), True
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = int(width), int(width * 9 // 16), 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_motion_blur = False
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    world = scene.world or bpy.data.worlds.new("stand")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.022, 0.025, 1.0)
    try:
        import cuda_setup
        print("OPERATE look renders on", cuda_setup.enable_cuda(scene), flush=True)
    except Exception as e:                                   # no GPU: the CPU renders the same picture, slowly
        print("OPERATE look renders on the CPU (%s)" % e, flush=True)


def to_view(scene, cam, point):
    """Where a world point lands in the picture: (x, y, z) as bpy_extras' world_to_camera_view gives them. A
    bent lens (a small camera's: `camlike_lens` on the camera's data) has a projection of its own, in the
    kit module `camlike` where a tree has it."""
    from bpy_extras.object_utils import world_to_camera_view
    if cam.data.type == 'PANO' and cam.data.get('camlike_lens'):
        try:
            import camlike
            return camlike.to_view(scene, cam, point)
        except ImportError:
            pass
    return world_to_camera_view(scene, cam, point)


def window(objs, cam, size, pad=1.25):
    """The part of the frame that holds these objects as they are at this frame: (x0, y0, x1, y1) in shares
    of the frame, `size` pixels wide and high (a number or (w, h)) or, with None, their box times `pad`."""
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        co = build._co(me)[::37]
        ev.to_mesh_clear()
        mw = ob.matrix_world
        pts += [to_view(scene, cam, mw @ Vector(p)) for p in co]
    P = np.array([(p.x, p.y) for p in pts])
    lo, hi = P.min(axis=0), P.max(axis=0)
    c = 0.5 * (lo + hi)
    W, H = scene.render.resolution_x, scene.render.resolution_y
    if size is None:
        half = 0.5 * pad * (hi - lo)
    else:
        w, h = (size, size) if np.isscalar(size) else size
        half = np.array([0.5 * w / W, 0.5 * h / H])
    c = np.clip(c, half, 1.0 - half)
    return (c[0] - half[0], c[1] - half[1], c[0] + half[0], c[1] + half[1])


def render(path, cam, frame, box=None):
    scene = bpy.context.scene
    scene.camera = cam
    f = float(frame)
    scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
    r = scene.render
    r.use_border = r.use_crop_to_border = box is not None
    if box is not None:
        r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = [float(v) for v in box]
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    print("OPERATE look rendered", path, flush=True)
    return path


def sheet(paths, out, cols=3):
    """Several pictures of one size on one sheet."""
    ims = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        ims.append(a.reshape(h, w, 4))
        bpy.data.images.remove(im)
    h, w = ims[0].shape[:2]
    rows = (len(ims) + cols - 1) // cols
    big = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
    big[..., 3] = 1.0
    for i, a in enumerate(ims):
        r, c = rows - 1 - i // cols, i % cols
        big[r * h:(r + 1) * h, c * w:(c + 1) * w] = a
    im = bpy.data.images.new("sheet", cols * w, rows * h)
    im.pixels.foreach_set(big.ravel())
    im.filepath_raw, im.file_format = out, "PNG"
    im.save()
    print("OPERATE look rendered", out, flush=True)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots", default="behind,hands,seq,side")
    ap.add_argument("--head", default="helmet")
    ap.add_argument("--form", default="open")
    ap.add_argument("--peak", type=int, default=1)
    ap.add_argument("--visor", default="clear")
    ap.add_argument("--labels", type=int, default=0)        # show the blank labels
    ap.add_argument("--yoke", type=int, default=1)
    ap.add_argument("--wings", type=int, default=1)
    ap.add_argument("--worn", type=float, default=0.35)
    ap.add_argument("--leather", type=int, default=0)
    ap.add_argument("--hands", default="gloves")
    ap.add_argument("--stature", type=float, default=1.76)
    ap.add_argument("--build", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--detail", default="1.0")              # a number, or per part: suit=0.5,gloves=1,head=0.5
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--width", type=int, default=3840)
    ap.add_argument("--frame", type=float, default=13.0)
    ap.add_argument("--turn", type=float, default=25.0)     # degrees the rim turns each way; beyond what the hands follow: with --loose 1
    ap.add_argument("--loose", type=int, default=0)         # solve with strict=False
    ap.add_argument("--save", default="")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    shots = a.shots.split(",")
    head = None if a.head in ("none", "") else a.head
    detail = dict((k, float(v)) for k, v in (x.split("=") for x in a.detail.split(","))) if "=" in a.detail else float(a.detail)
    st = stand(head=head, hands=a.hands, stature=a.stature, build=a.build, seed=a.seed, detail=detail, wings=bool(a.wings),
               form=a.form, peak=bool(a.peak), yoke=bool(a.yoke), worn=a.worn, leather=bool(a.leather), visor=a.visor,
               turn=a.turn, strict=not a.loose)
    fig, plan = st["fig"], st["plan"]
    for nm in (list(fig.patches) if a.labels else []):
        fig.label(nm)
    fig.cost()
    fig.readback()
    fig.check(st["motion"], 16, meshes={st["rim"]: st["things"]["ring"], st["lever"]: [st["things"]["knob"], st["things"]["shaft"]]})
    setup(a.samples, a.width)
    P = lambda name: os.path.join(a.out, name)                # noqa: E731
    gl = [fig.parts["glove.R"], fig.parts["glove.L"]]
    behind = camera("behind", (1.30, -0.40, 1.04), (0.05, 0.30, 0.57), 32.0)
    if "behind" in shots:
        render(P("behind.png"), behind, a.frame)
    if "hands" in shots:
        bpy.context.scene.frame_set(int(a.frame))
        for ob, nm in zip(gl, ("hand_R.png", "hand_L.png")):
            render(P(nm), behind, a.frame, window([ob], behind, 640))
    hs, rate, fps = plan.holds["R"], plan.rate, bpy.context.scene.render.fps
    i0, j0 = hs[1]["i"], hs[2]["i"]
    T1 = operate.travel_seconds(np.linalg.norm(st["lever"].first()[:3, 3] - RIM_C - np.array([RIM_R, 0, 0])))
    if "head" in shots:                                       # the head and the shoulders from behind and beside
        hc = np.array(fig.root.matrix_world @ fig.root.pose.bones["head"].head)
        cam = camera("head", (hc[0] + 0.78, hc[1] - 0.62, hc[2] + 0.30), (hc[0], hc[1] + 0.03, hc[2] + 0.02), 50.0)
        st["things"]["seat"].hide_render = True              # the seat's wings stand between this camera and the head
        render(P("head.png"), cam, a.frame)
        st["things"]["seat"].hide_render = False
        cam = camera("head_front", (hc[0] + 0.62, hc[1] + 0.70, hc[2] + 0.18), (hc[0], hc[1] + 0.04, hc[2] + 0.02), 60.0)
        render(P("head_front.png"), cam, a.frame)
    if "profile" in shots:                                    # from beside: the back on the seat, the arms, the hands
        render(P("profile.png"), camera("profile", (1.75, 0.16, 0.56), (0.0, 0.16, 0.47), 45.0), a.frame)
    if "blur" in shots:                                       # the right hand on its way to the lever, the shutter open half a frame
        scene = bpy.context.scene
        f = float(fig.frame_of(i0 + 0.5 * T1 * rate))
        fig.blur(3)
        scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, 0.5
        scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
        render(P("blur.png"), behind, f, window([gl[0], st["things"]["knob"]], behind, (1280, 960)))
        scene.render.use_motion_blur = False
        fig.blur(1)
    if "seq" in shots:
        steps = [i0 - 0.08 * rate, i0 + 0.45 * T1 * rate, i0 + (T1 + 0.2) * rate, j0 - 0.05 * rate, j0 + 0.5 * T1 * rate, j0 + (T1 + 0.25) * rate]
        frames = [float(fig.frame_of(i)) for i in steps]
        boxes = []
        for f in frames:
            bpy.context.scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
            boxes.append(window([gl[0], st["things"]["knob"]], behind, None, 1.0))
        bx = np.array(boxes)
        W, H = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
        c = 0.5 * (bx[:, :2].min(axis=0) + bx[:, 2:].max(axis=0))
        half = np.array([640.0 / W, 480.0 / H])
        c = np.clip(c, half, 1 - half)
        box = (c[0] - half[0], c[1] - half[1], c[0] + half[0], c[1] + half[1])
        names = [render(P("seq_%d.png" % (k + 1)), behind, f, box) for k, f in enumerate(frames)]
        sheet(names, P("seq.png"))
    if "lever" in shots:                                      # the hand on the knob from beside and below, where the thumb and the shaft show
        f = float(fig.frame_of(i0 + (T1 + 0.4) * rate))
        bpy.context.scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
        K = st["lever"].first()[:3, 3]
        away = [ob for k, ob in st["things"].items() if k not in ("knob", "shaft", "room", "rim")]
        ring = [st["things"][k] for k in ("ring", "hub", "column")]
        for nm, at_ in (("lever_left", (K[0] - 0.36, K[1] - 0.06, K[2] - 0.02)), ("lever_below", (K[0] + 0.06, K[1] + 0.30, K[2] - 0.20)),
                        ("lever_right", (K[0] + 0.36, K[1] + 0.04, K[2] + 0.02))):
            for ob in away:                               # the rim stands between the first camera and the lever
                ob.hide_render = nm == "lever_left" or ob not in ring
            cam = camera(nm, at_, tuple(K), 24.0)
            render(P(nm + ".png"), cam, f, window([st["things"]["knob"]], cam, (1920, 1440)))
        for ob in away:
            ob.hide_render = False
    if "side" in shots:
        side = camera("side", (1.20, 0.30, 0.62), (0.10, 0.47, 0.44), 70.0)
        render(P("side.png"), side, a.frame)
        bpy.context.scene.frame_set(int(a.frame))
        W, H = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
        box = (0.5 - 640.0 / W, 0.5 - 640.0 / H, 0.5 + 640.0 / W, 0.5 + 640.0 / H)
        away = [st["things"][k] for k in ("desk", "dials")]   # the camera stands where the desk is
        for ob in away:
            ob.hide_render = True
        for sd in "RL":                                       # from beyond the rim, looking back: the fingers round the tube
            k = np.array(fig.root.matrix_world @ fig.root.pose.bones["middle.1." + sd].head)
            cam = camera("contact_" + sd, (1.25 * k[0], k[1] + 0.34, k[2] + 0.07), tuple(k), 30.0)
            render(P("contact_%s.png" % sd), cam, a.frame, box)
        for ob in away:
            ob.hide_render = False
        top = camera("above", (0.0, 0.10, 1.02), (0.0, 0.47, 0.43), 60.0)
        render(P("above.png"), top, a.frame)
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=a.save)
        print("OPERATE look saved", a.save, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
