# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared hand in Blender: skin mesh, armature, skin and nail material, sleeve, keyed poses and grips.

    import sys; sys.path.insert(0, "/home/c2v/kit")
    from closeup import build, hand
    rig = build.make("Hand", side="R", length=0.185, tone="medium", sleeve=dict(color=(0.05, 0.07, 0.12)))
    knob = hand.Cylinder(center, axis, radius, length)              # the thing, in world coordinates
    fit = rig.grip("pinch", knob, toward=(0, -1, 0.3), frame=1)     # prints a CLOSEUP line with the contact error
    rig.follow(fit, moves, first_frame=1)                            # the thing moves: fingers stay on it
    rig.press(knob_object)                                           # flatten the skin where it touches

Everything is stored in the file (mesh, bones, keys, modifiers): nothing needs Python at render time.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

try:
    from . import hand as H, skin as S
except ImportError:                                  # run as a plain script folder
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hand as H
    import skin as S

# Skin tones as the colour of lit skin (sRGB 0..1). The contract names one or gives its own three numbers.
TONES = {
    "pale": (0.93, 0.80, 0.72), "light": (0.89, 0.72, 0.61), "medium": (0.80, 0.60, 0.47),
    "olive": (0.72, 0.53, 0.38), "tan": (0.63, 0.43, 0.29), "brown": (0.47, 0.30, 0.20), "dark": (0.30, 0.19, 0.13),
}


def _lin(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def _tone(tone):
    if isinstance(tone, str):
        if tone not in TONES:
            raise KeyError("closeup: unknown skin tone %r (one of %s, or three numbers)" % (tone, ", ".join(TONES)))
        return TONES[tone]
    return tuple(float(x) for x in tone)[:3]


# ---------------------------------------------------------------------- material
def _nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    def N(kind, x=0, y=0, **props):
        n = nt.nodes.new(kind)
        n.location = (x, y)
        for k, v in props.items():
            if k.startswith("in_"):
                key = k[3:]
                n.inputs[int(key) if key.isdigit() else key].default_value = v
            else:
                setattr(n, k, v)
        return n
    def L(a, b):
        nt.links.new(a, b)
    return nt, N, L


def _image(name, arr, kind):
    """A numpy map as an image packed into the file. kind: "color" (sRGB), "data" (0..1), "height" (float)."""
    arr = np.asarray(arr, dtype=np.float32)
    if arr.ndim == 2:
        arr = np.repeat(arr[..., None], 3, axis=2)
    res = arr.shape[0]
    rgba = np.concatenate([arr, np.ones((res, res, 1), dtype=np.float32)], axis=2)
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=(kind == "height"))
    img.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = os.path.join(bpy.app.tempdir, name + (".exr" if kind == "height" else ".png"))
    img.file_format = "OPEN_EXR" if kind == "height" else "PNG"
    img.save()
    img.pack()                                  # the picture now lives in the .blend; the temporary file is not needed
    return img


def skin_material(name, maps, detail=1.0):
    """Skin with nails from the maps of `skin.bake`: colour, relief (as bump, in metres) and the nail, fold and
    palm masks; the finest furrows are added here in 3D from the rest position (`cu_rest`)."""
    mat = bpy.data.materials.new(name)
    nt, N, L = _nodes(mat)
    out = N("ShaderNodeOutputMaterial", 900, 0)
    bsdf = N("ShaderNodeBsdfPrincipled", 600, 0)
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = N("ShaderNodeUVMap", -1300, 0, uv_map="UVMap")
    def tex(img, x, y, interp="Linear"):
        n = N("ShaderNodeTexImage", x, y, image=img, interpolation=interp, extension="EXTEND")
        L(uv.outputs["UV"], n.inputs["Vector"])
        return n
    tcol = tex(_image(name + "_color", maps["color"], "color"), -1000, 400)
    tmask = tex(_image(name + "_mask", maps["mask"], "data"), -1000, 100)
    thgt = tex(_image(name + "_height", maps["height"], "height"), -1000, -200, "Cubic")
    sep = N("ShaderNodeSeparateColor", -700, 100)
    L(tmask.outputs["Color"], sep.inputs["Color"])
    nail, fold = sep.outputs[0], sep.outputs[1]

    def math(op, a, b=None, x=0, y=0, clamp=False):
        n = N("ShaderNodeMath", x, y, operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def mixf(f, a, b, x=0, y=0):
        n = N("ShaderNodeMix", x, y, data_type="FLOAT")
        L(f, n.inputs["Factor"])
        for sock, v in ((n.inputs[2], a), (n.inputs[3], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L(v, sock)
        return n.outputs[0]

    # the finest furrows: two crossing sets of cells in 3D, none on the nails
    rest = N("ShaderNodeAttribute", -1300, -500, attribute_name="cu_rest")
    micro = None
    for i, (scale, lo, hi, w) in enumerate(((2600.0, 0.0, 0.22, 0.45), (1100.0, 0.0, 0.12, 0.55))):
        v = N("ShaderNodeTexVoronoi", -1000, -500 - 260 * i, feature="DISTANCE_TO_EDGE")
        v.inputs["Scale"].default_value = scale
        L(rest.outputs["Vector"], v.inputs["Vector"])
        r = N("ShaderNodeMapRange", -800, -500 - 260 * i, interpolation_type="SMOOTHSTEP")
        L(v.outputs["Distance"], r.inputs["Value"])
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi
        part = math("MULTIPLY", r.outputs["Result"], w, -620, -500 - 260 * i)
        micro = part if micro is None else math("ADD", micro, part, -450, -600)
    micro_h = math("MULTIPLY", math("MULTIPLY", micro, 0.00006 * detail, -300, -600), math("SUBTRACT", 1.0, nail, -450, -420), -150, -600)
    height = math("ADD", thgt.outputs["Color"], micro_h, 0, -300)
    bump = N("ShaderNodeBump", 250, -300)
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 1.0
    L(height, bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    L(tcol.outputs["Color"], bsdf.inputs["Base Color"])
    rough = math("ADD", math("ADD", 0.40, math("MULTIPLY", micro, 0.10, -300, 100), -150, 100), math("MULTIPLY", fold, 0.10, -300, 0), 0, 100)
    L(mixf(nail, rough, 0.17, 250, 100), bsdf.inputs["Roughness"])
    bsdf.subsurface_method = "RANDOM_WALK_SKIN"
    L(mixf(nail, 1.0, 0.55, 250, -80), bsdf.inputs["Subsurface Weight"])
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.18)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0026
    bsdf.inputs["IOR"].default_value = 1.4
    L(math("MULTIPLY", nail, 0.6, 250, -450), bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    return mat


def cloth_material(name, color=(0.06, 0.08, 0.14), rough=0.85, weave=1.0):
    """Woven cloth for the sleeve: a thread pattern in the bump, a soft sheen."""
    mat = bpy.data.materials.new(name)
    nt, N, L = _nodes(mat)
    out = N("ShaderNodeOutputMaterial", 600, 0)
    bsdf = N("ShaderNodeBsdfPrincipled", 300, 0)
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])
    c = _lin(color)
    uv = N("ShaderNodeTexCoord", -900, 0)
    wave1 = N("ShaderNodeTexWave", -600, 150, wave_type="BANDS", bands_direction="X")
    wave1.inputs["Scale"].default_value = 420.0
    wave2 = N("ShaderNodeTexWave", -600, -150, wave_type="BANDS", bands_direction="Y")
    wave2.inputs["Scale"].default_value = 420.0
    L(uv.outputs["UV"], wave1.inputs["Vector"])
    L(uv.outputs["UV"], wave2.inputs["Vector"])
    mx = N("ShaderNodeMath", -350, 0, operation="MAXIMUM")
    L(wave1.outputs["Fac"], mx.inputs[0])
    L(wave2.outputs["Fac"], mx.inputs[1])
    noise = N("ShaderNodeTexNoise", -600, -450)
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 5.0
    L(uv.outputs["UV"], noise.inputs["Vector"])
    add = N("ShaderNodeMath", -150, -200, operation="ADD")
    L(mx.outputs[0], add.inputs[0])
    L(noise.outputs["Fac"], add.inputs[1])
    bump = N("ShaderNodeBump", 50, -250)
    bump.inputs["Strength"].default_value = 0.6 * weave
    bump.inputs["Distance"].default_value = 0.0004
    L(add.outputs[0], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mixc = N("ShaderNodeMix", 50, 150, data_type="RGBA")
    L(noise.outputs["Fac"], mixc.inputs["Factor"])
    mixc.inputs[6].default_value = (c[0] * 0.85, c[1] * 0.85, c[2] * 0.85, 1)
    mixc.inputs[7].default_value = (min(1, c[0] * 1.15), min(1, c[1] * 1.15), min(1, c[2] * 1.15), 1)
    L(mixc.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.5
    return mat


# ---------------------------------------------------------------------- mesh and bones
def _attributes(h, me):
    """The rest position of every vertex in the asset's own left-hand metres: the material draws its finest
    detail from it, so that scale, side and pose do not change the look."""
    a = me.attributes.new("cu_rest", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", (h.V / h.scale).astype(np.float32).ravel())


def _mesh(h, name):
    V = h.rest_vertices()
    faces, uvs, k = [], [], 0
    luv = S.layout(h)
    for n in h.face_len:
        f = h.loop_vert[k:k + n].tolist()
        u = luv[k:k + n].tolist()
        if h.side == "R":
            f, u = f[::-1], u[::-1]
        faces.append(f)
        uvs.extend(u)
        k += n
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], faces)
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(uvs, dtype=np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    _attributes(h, me)
    return me


def _armature(h, name, collection):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    collection.objects.link(ob)
    vl = bpy.context.view_layer
    prev = vl.objects.active
    vl.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for b in h.bones:
        i = h.ix[b]
        eb = arm.edit_bones.new(b)
        eb.head = Vector(h._mir(h.head[i]))
        eb.tail = Vector(h._mir(h.tail[i]))
        nb = h.n.get(b, np.array([0.0, 0.0, 1.0]))
        eb.align_roll(Vector(h._mir(nb)))
        ebs[b] = eb
    for b in h.bones:
        p = h.parent[h.ix[b]]
        if p >= 0:
            ebs[b].parent = ebs[h.bones[p]]
            ebs[b].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = prev
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm.display_type = "STICK"
    ob.hide_render = True
    return ob


def _sleeve(h, rig_name, arm_ob, collection, spec):
    """A sleeve round the forearm stub, lofted from the stub's own cross-sections, with a turned cuff."""
    color = spec.get("color", (0.06, 0.08, 0.14))
    cuff = float(spec.get("cuff", 0.035)) * h.scale / 1.0        # metres from the wrist joint to the cuff's edge
    loose = float(spec.get("loose", 0.22))                        # how much wider than the arm
    back = float(spec.get("length", 0.20)) * h.scale              # how far the sleeve runs up the arm
    thick = float(spec.get("thickness", 0.0022)) * h.scale
    V = h.rest_vertices()
    fi = h.ix["forearm"]
    a, b = h._mir(h.head[fi]), h._mir(h.tail[fi])
    ax = H.unit(b - a)
    side = H.unit(np.cross(ax, [0, 0, 1.0]))
    up = np.cross(side, ax)
    rel = V - b
    t = rel @ ax
    stations = np.linspace(-cuff, -back, 9)
    nseg = 28
    rings = []
    rng = np.random.default_rng(int(spec.get("seed", 0)))
    for si, s in enumerate(stations):
        sl = (t > max(s, -np.linalg.norm(b - a) + 0.004) - 0.012 * h.scale) & (t < max(s, -np.linalg.norm(b - a) + 0.004) + 0.012 * h.scale) & (t < -0.01 * h.scale)
        P = rel[sl]
        c = np.array([np.mean(P @ side), np.mean(P @ up)]) if sl.any() else np.zeros(2)
        ring = []
        for k in range(nseg):
            ang = 2 * np.pi * k / nseg
            dirv = np.cos(ang) * side + np.sin(ang) * up
            if sl.any():
                proj = (P - np.outer(P @ ax, ax)) @ dirv - (c[0] * np.cos(ang) + c[1] * np.sin(ang))
                r = float(np.percentile(proj, 97))
            else:
                r = 0.03 * h.scale
            wr = 1.0 + loose * (0.55 + 0.45 * min(1.0, si / 3.0)) + 0.05 * rng.standard_normal() * min(1.0, si / 2.0)
            ring.append(b + ax * s + (c[0] * side + c[1] * up) + dirv * (r * wr + thick))
        rings.append(ring)
    verts, faces = [], []
    for ring in rings:
        verts.extend(ring)
    nr = len(rings)
    for i in range(nr - 1):
        for k in range(nseg):
            k2 = (k + 1) % nseg
            faces.append([i * nseg + k, i * nseg + k2, (i + 1) * nseg + k2, (i + 1) * nseg + k])
    # the cuff turns in: an inner ring a little inside the first one, closer to the skin
    base = len(verts)
    c0 = np.mean(rings[0], axis=0)
    for k in range(nseg):
        p = np.array(rings[0][k])
        verts.append(c0 + (p - c0) * 0.90 + ax * (-0.004 * h.scale))
    for k in range(nseg):
        k2 = (k + 1) % nseg
        faces.append([k2, k, base + k, base + k2])
    me = bpy.data.meshes.new(rig_name + "_sleeve")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv = me.uv_layers.new(name="UVMap")
    circ = 2 * np.pi * 0.04 * h.scale
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            ring_i, k = (vi // nseg, vi % nseg) if vi < base else (0, vi - base)
            uv.data[li].uv = (k / nseg * circ / 0.1, abs(stations[min(ring_i, nr - 1)]) / 0.1)
    ob = bpy.data.objects.new(rig_name + "_sleeve", me)
    collection.objects.link(ob)
    ob.parent = arm_ob
    ob.parent_type = "BONE"
    ob.parent_bone = "forearm"
    # a bone parent hangs the child at the bone's tail: undo that so the mesh stays where it was built
    bone = arm_ob.data.bones["forearm"]
    ob.matrix_parent_inverse = (bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = thick
    m.offset = 1.0
    s = ob.modifiers.new("subdiv", "SUBSURF")
    s.levels, s.render_levels = 1, 2
    ob.data.materials.append(cloth_material(rig_name + "_cloth", color, float(spec.get("rough", 0.85)),
                                            float(spec.get("weave", 1.0))))
    return ob


class Rig:
    """One hand in the scene. `arm` is the armature object (move it, or let `grip` place it), `skin` the mesh."""

    def __init__(self, h, arm, skin, sleeve):
        self.h, self.arm, self.skin, self.sleeve = h, arm, skin, sleeve
        self._last_q = {}

    # ---- placing and posing
    def place(self, root, frame=None):
        """Put the forearm stub: `root` is a 4 x 4 (the hand's own frame in the world)."""
        M = Matrix(np.asarray(root, dtype=float).tolist())
        self.arm.rotation_mode = "QUATERNION"
        loc, quat, _ = M.decompose()
        last = self._last_q.get("__root__")
        if last is not None and last.dot(quat) < 0:
            quat.negate()
        self._last_q["__root__"] = quat.copy()
        self.arm.location, self.arm.rotation_quaternion = loc, quat
        if frame is not None:
            self.arm.keyframe_insert("location", frame=frame)
            self.arm.keyframe_insert("rotation_quaternion", frame=frame)

    def pose(self, pose=None, frame=None):
        """Set (and key at `frame`) the joint angles. Returns the pose with every entry, inside the limits."""
        full, notes = self.h.clamp(pose)
        if notes:
            print("CLOSEUP pose clamped to the joint limits: " + "; ".join(notes))
        M = self.h.matrices(full)
        bones = self.arm.data.bones
        posed = {b: Matrix(M[i].tolist()) @ bones[b].matrix_local for b, i in self.h.ix.items()}
        for b, i in self.h.ix.items():
            pb = self.arm.pose.bones[b]
            p = self.h.parent[i]
            if p >= 0:
                pn = self.h.bones[p]
                rest_rel = bones[pn].matrix_local.inverted() @ bones[b].matrix_local
                basis = rest_rel.inverted() @ (posed[pn].inverted() @ posed[b])
            else:
                basis = bones[b].matrix_local.inverted() @ posed[b]
            quat = basis.to_quaternion()
            last = self._last_q.get(b)
            if last is not None and last.dot(quat) < 0:
                quat.negate()
            self._last_q[b] = quat.copy()
            pb.rotation_quaternion = quat
            if frame is not None:
                pb.keyframe_insert("rotation_quaternion", frame=frame)
        return full

    def apply(self, fit, frame=None):
        self.place(fit.root, frame)
        self.pose(fit.pose, frame)

    def grip(self, kind, shape=None, toward=None, at=None, palm=(0.0, 0.0, -1.0), twist=0.0, root=None,
             frame=None, press=None, move_root=True, avoid=()):
        """Fit a named grip to a thing and key it. Prints one CLOSEUP line with the numbers to check.
        press: how far the touching pads sink into the thing (default `hand.PRESS`, 1.5 mm); `press()` then
        lays that skin flat on it."""
        press = H.PRESS if press is None else press
        if root is None:
            root = H.stand(self.h, kind, shape, toward, at, palm, twist) if shape is not None else np.array(self.arm.matrix_world)
        f = H.fit(self.h, kind, shape, root=root, press=press, move_root=move_root, avoid=avoid)
        self.last_fits = [f]
        self.apply(f, frame)
        print("CLOSEUP grip %s %s: %s%s" % (kind, self.arm.name, f.line(),
                                           "" if f.limits_ok else " (a joint is outside its limits)"))
        return f

    def follow(self, first, moves, first_frame, move_root=True):
        """Key the frames after `first_frame` so that the contacts ride with the thing. `moves`: one 4 x 4 per
        later frame, the movement of the thing since the first frame. Prints the largest contact error."""
        fits, worst = H.follow(self.h, first, moves, move_root=move_root)
        self.last_fits = fits
        for k, f in enumerate(fits):
            self.apply(f, first_frame + k)
        print("CLOSEUP follow %s: %d frames, largest contact error %.2f mm" % (self.arm.name, len(fits), worst * 1e3))
        return fits, worst

    def press(self, target, name="press", fit=None, near=0.003):
        """Flatten the skin where it would sink into `target` (a mesh object): the pads spread on the thing
        instead of passing through it. It is a modifier, so it follows the animation and needs no Python. It
        works on the subdivided skin (it comes last): the patch is then flat and lies on the thing, where a
        flattened control mesh would round off again and lift away from it. Only the skin that the fits left
        on or within `near` metres of the thing is touched, in any of their frames (`fit`: a `Fit` or a list
        of them; default the last grip with the frames that followed it): skin elsewhere stays as it is,
        whatever the thing's edges do to the modifier. Call it after `follow`."""
        m = self.skin.modifiers.new(name, "SHRINKWRAP")
        m.target = target
        m.wrap_method = "NEAREST_SURFACEPOINT"
        m.wrap_mode = "OUTSIDE"
        m.offset = 0.0
        fits = getattr(self, "last_fits", []) if fit is None else (list(fit) if isinstance(fit, (list, tuple)) else [fit])
        fits = [f for f in fits if f.shape is not None]
        if fits:
            close = np.zeros(len(self.h.V), dtype=bool)
            for f in fits:
                close |= f.shape.sdf(self.h.skin(self.h.matrices(f.pose, f.root))) < near
            vg = self.skin.vertex_groups.get(name) or self.skin.vertex_groups.new(name=name)
            vg.add([int(v) for v in np.where(close)[0]], 1.0, "REPLACE")
            m.vertex_group = vg.name
        return m

    # ---- measuring in the scene itself
    def contacts(self, fit, frame=None):
        """Largest distance (metres) between the fit's contact points and the same skin vertices as the scene
        evaluates them (armature only), at `frame`."""
        scene = bpy.context.scene
        if frame is not None:
            scene.frame_set(frame)
        show = [(m, m.show_viewport) for m in self.skin.modifiers if m.type != "ARMATURE"]
        for m, _ in show:
            m.show_viewport = False
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = self.skin.evaluated_get(dg)
        me = ev.to_mesh()
        mw = np.array(ev.matrix_world)
        worst = 0.0
        for v, p in zip(fit.verts, fit.points):
            co = np.array(me.vertices[v].co)
            w = mw[:3, :3] @ co + mw[:3, 3]
            worst = max(worst, float(np.linalg.norm(w - p)))
        ev.to_mesh_clear()
        for m, s in show:
            m.show_viewport = s
        return worst


def make(name="Hand", side="L", length=None, tone="medium", sleeve=None, collection=None, subdiv=2, seed=0,
         detail=1.0, texture=1024, asset=None, smooth=True):
    """Build one hand: returns a `Rig`.

    side "L" or "R". length: wrist joint to the tip of the middle finger in metres (the asset is 0.177; adult
    hands are about 0.16 to 0.20). tone: a name of `TONES` or three sRGB numbers. sleeve: None for a bare
    forearm, or a dict (color, cuff = metres from the wrist to the cuff's edge, loose, length, rough, weave).
    seed: the course of the veins and the mottling (another person, another seed). detail: depth of the
    relief (1 is made for a hand that fills a third of a 4K frame). texture: size of the skin maps in texels
    (1024 gives 0.3 mm on the skin; 2048 for a hand that fills the frame; they are packed into the file).
    The stub ends 11 cm above the wrist: without a sleeve keep that end out of the frame.
    """
    h = H.Hand(asset, side=side, length=length)
    collection = collection or bpy.context.scene.collection
    arm = _armature(h, name, collection)
    me = _mesh(h, name + "_skin")
    skin = bpy.data.objects.new(name + "_skin", me)
    collection.objects.link(skin)
    skin.parent = arm
    for b in h.bones:
        skin.vertex_groups.new(name=b)
    for v in range(len(h.V)):
        for k in range(h.wi.shape[1]):
            w = float(h.ww[v, k])
            if w > 0:
                skin.vertex_groups[int(h.wi[v, k])].add([v], w, "ADD")
    m = skin.modifiers.new("armature", "ARMATURE")
    m.object = arm
    m.use_deform_preserve_volume = True
    if smooth:
        cs = skin.modifiers.new("relax", "CORRECTIVE_SMOOTH")
        cs.factor, cs.iterations, cs.rest_source = 0.5, 4, "ORCO"
        cs.use_only_smooth = False
    s = skin.modifiers.new("subdiv", "SUBSURF")
    s.levels, s.render_levels = min(1, subdiv), subdiv
    maps = S.bake(h, res=int(texture), seed=seed, tone=_tone(tone), detail=detail)
    me.materials.append(skin_material(name + "_skinmat", maps, detail))
    print("CLOSEUP skin %s: %d texels a side, relief %.2f mm, nails %d texels, veins %d, folds and creases %d"
          % (name, int(texture), maps["stats"]["relief_mm"], maps["stats"]["nail_texels"], maps["stats"]["vein_texels"],
             maps["stats"]["fold_texels"]))
    sl = _sleeve(h, name, arm, collection, sleeve) if sleeve else None
    arm["closeup"] = "%s hand, %.3f m, %s" % (h.side, h.length, h.source)
    return Rig(h, arm, skin, sl)


# ---------------------------------------------------------------------- shapes from scene objects
def _axis(obj, axis):
    i = "XYZ".index(axis.upper()[-1])
    v = np.array(obj.matrix_world)[:3, i]
    v = v / np.linalg.norm(v)
    return -v if axis.startswith("-") else v


def cylinder_of(obj, axis="Z", radius=None, length=None):
    """A `hand.Cylinder` for a round object: its local `axis`, its size from the bounding box."""
    d = np.array(obj.dimensions)
    i = "XYZ".index(axis.upper()[-1])
    r = radius if radius is not None else 0.25 * (d[(i + 1) % 3] + d[(i + 2) % 3])
    bb = np.array([np.array(obj.matrix_world @ Vector(c)) for c in obj.bound_box])
    return H.Cylinder(bb.mean(axis=0), _axis(obj, axis), r, length if length is not None else d[i])


def plane_of(obj, normal="Z", point=None):
    """A `hand.Plane` for a flat object: its local `normal` (use "-Z" and so on for the other side)."""
    n = _axis(obj, normal)
    bb = np.array([np.array(obj.matrix_world @ Vector(c)) for c in obj.bound_box])
    top = bb[np.argmax(bb @ n)]
    p = np.array(point, dtype=float) if point is not None else bb.mean(axis=0)
    return H.Plane(p + n * float((top - p) @ n), n)


def moves_of(obj, first_frame, last_frame):
    """The movement of an object since `first_frame`, one 4 x 4 per later frame (for `Rig.follow`)."""
    scene = bpy.context.scene
    keep = scene.frame_current
    scene.frame_set(first_frame)
    M0 = np.array(obj.matrix_world)
    out = []
    for f in range(first_frame + 1, last_frame + 1):
        scene.frame_set(f)
        out.append(np.array(obj.matrix_world) @ np.linalg.inv(M0))
    scene.frame_set(keep)
    return out
