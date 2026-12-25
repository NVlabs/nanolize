# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""filmlook.py: what air, a real lens and a real camera add to a rendered frame. Blender 4.5, Cycles.

Call these on a scene that is already built, from look.py (whole scene) or shot_<id>.py (one shot):

    import filmlook
    filmlook.standard(scene, 'medium')      # the default set: motion blur + lens layer (+ close-shot sampling)

    filmlook.motion_blur(scene)             # 180 degree shutter                                   in the default set
    filmlook.lens(scene)                    # grain, halation, colour fringes, vignette (compositor)  in the default set
    filmlook.quality(scene, 'close')        # sampling and light paths for 'wide', 'medium', 'close'  default for close
    filmlook.haze(scene, density=0.02)      # thin air that the lamps light up, as a bounded volume   per shot, by choice
    filmlook.grade(scene)                   # a gentler contrast curve and less saturation            per shot, by choice
    filmlook.dof(scene.camera, 'wide')      # keeps the f-stop in the range of a real lens            per shot, by choice

Every function is independent, can be called again with other values (it replaces what it made before), and
stores everything in the .blend: no handlers, no drivers, no image files, no Image nodes; the compositor stays on
the CPU.

What is in the default set was decided by a blind comparison on the three shots of the pilot scene (wide, medium,
close; 3840 x 2160, one H100; about 1,300 objects): reviewers who did not know which picture was which compared
each variant with the frame as delivered, sides swapped, 8 votes a pair. The docstrings give the measured cost per
4K frame and the votes as "variant : delivered : tie". Under 7 of 8 is not a result: shown the same picture twice,
9 of 12 reviewers still called the left one "more like a photograph".
"""
import math

import bpy
from mathutils import Vector

PREFIX = 'FILM_'
SIZES = ('wide', 'medium', 'close')


# ---------------------------------------------------------------- small tools
def _set(node, value, *names):
    """Set the first input socket of NODE that has one of NAMES; True if one was found."""
    for n in names:
        s = node.inputs.get(n)
        if s is not None:
            try:
                s.default_value = value
                return True
            except Exception:
                pass
    return False


def _prop(node, value, *names):
    for n in names:
        if hasattr(node, n):
            try:
                setattr(node, n, value)
                return True
            except Exception:
                pass
    return False


def _tree(scene):
    """The compositor tree, its Composite node, and the socket that feeds it now."""
    scene.render.compositor_device = 'CPU'
    scene.use_nodes = True
    nt = scene.node_tree
    out = next((n for n in nt.nodes if n.bl_idname == 'CompositorNodeComposite'), None)
    rl = next((n for n in nt.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
    if rl is None:
        rl = nt.nodes.new('CompositorNodeRLayers')
    if out is None:
        out = nt.nodes.new('CompositorNodeComposite')
    if not out.inputs[0].is_linked:
        nt.links.new(rl.outputs['Image'], out.inputs[0])
    return nt, out, out.inputs[0].links[0].from_socket


def _clear(nt, out, group):
    """Remove the nodes an earlier call of the same function made, and close the gap they leave."""
    mine = [n for n in nt.nodes if n.name.startswith(PREFIX + group)]
    if not mine:
        return
    entry = nt.nodes.get(PREFIX + group + '_in')
    src = entry.inputs[0].links[0].from_socket if entry and entry.inputs[0].is_linked else None
    last = nt.nodes.get(PREFIX + group + '_out')
    targets = [l.to_socket for l in last.outputs[0].links] if last else []
    for n in mine:
        nt.nodes.remove(n)
    if src is not None:
        for t in targets or [out.inputs[0]]:
            nt.links.new(src, t)


def _new(nt, kind, name, x, y=0.0):
    n = nt.nodes.new('CompositorNode' + kind)
    n.name = n.label = name
    n.location = (x, y)
    return n


def _reroute(nt, name, x, y=0.0):
    n = nt.nodes.new('NodeReroute')
    n.name = n.label = name
    n.location = (x, y)
    return n


def _math(nt, name, op, a, b=None, c=None, x=0.0, y=0.0):
    """A Math node; a, b, c are sockets or numbers."""
    n = _new(nt, 'Math', name, x, y)
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mix(nt, name, blend, a, b, fac=1.0, x=0.0, y=0.0):
    """A colour mix; a and b are sockets, numbers (grey) or RGBA tuples."""
    n = _new(nt, 'MixRGB', name, x, y)
    n.blend_type = blend
    n.inputs[0].default_value = fac
    for i, v in ((1, a), (2, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = (v, v, v, 1.0)
        elif isinstance(v, (tuple, list)):
            n.inputs[i].default_value = tuple(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _blur(nt, name, src, px, x=0.0, y=0.0):
    """Gaussian blur of about PX pixels."""
    n = _new(nt, 'Blur', name, x, y)
    _prop(n, 'GAUSS', 'filter_type')
    done = False
    s = n.inputs.get('Size')
    if s is not None:
        try:                                   # 4.5: a vector, in pixels
            s.default_value = (px, px)
            done = True
        except Exception:
            pass
    if not done:                               # older: whole pixels times a factor
        whole = max(1, int(math.ceil(px)))
        _prop(n, whole, 'size_x')
        _prop(n, whole, 'size_y')
        if s is not None:
            s.default_value = px / whole
    nt.links.new(src, n.inputs[0])
    return n.outputs[0]


# ---------------------------------------------------------------- lens and film
_HASH = dict(L=(12.9898, 78.233, 37.719, 43758.5453), R=(39.3461, 11.1353, 83.1551, 24634.6345),
             G=(73.1567, 52.2351, 9.1513, 31337.1717), B=(26.6511, 91.2337, 17.3171, 37814.9131))
_BLUR = ((1.0, 0.956), (1.25, 0.813), (1.5, 0.641), (2.0, 0.433), (3.0, 0.282))   # blur size -> what is left of the noise


def _blur_ratio(px):
    """Measured: how much of a per-pixel noise's standard deviation a Gaussian Blur node of this size leaves."""
    if px < 1.0:
        return 1.0
    for (a, ra), (b, rb) in zip(_BLUR, _BLUR[1:]):
        if px <= b:
            return ra + (rb - ra) * (px - a) / (b - a)
    return _BLUR[-1][1] * _BLUR[-1][0] / px


def lens(scene, grain=0.05, grain_size=1.5, chroma=0.35, halation=0.25, softness=0.0, chromatic=0.006,
         distortion=-0.008, vignette=0.22):
    """What a lens and a film stock or sensor add, as compositor nodes placed just before the Composite output
    (after whatever grade the scene already has).

    grain       strength of the grain as a fraction of the pixel's own brightness (0.05 reads as a fast film or
                a high ISO at 100 % and is not noticed on the whole frame; 0.12 is heavy); 0 for none. It is
                different on every frame and identical when the same frame is rendered twice.
    grain_size  size of the Gaussian blur on the grain, in pixels of a 4K frame (it is scaled for other widths):
                below 1 the grain is single pixels, 1.5 is fine grain, 2 to 3 is coarse
    chroma      share of the grain that differs between red, green and blue
    halation    strength of the red-orange glow around lamps and bright reflections
    softness    size of a Gaussian blur in pixels (it has no effect below 1.25). Off by default: in the blind
                comparison 1.5 px lost "finer detail" to no softening on all three shots (8:0, 8:0, 5:0 of 8) and
                was not judged more like a photograph (2:6, 2:5, 1:3)
    chromatic   colour fringes towards the corners (lens dispersion)
    distortion  barrel (negative) or pincushion (positive) distortion; the frame is scaled to hide the border
    vignette    darkening of the corners, as a fraction (0.22 = corners 22 % darker), circular like a real one

    Votes against the same frame without it, on wide, medium and close: "more like a photograph" 8:0:0 on all
    three, "better film frame" 8:0:0 on all three, "finer detail" 0:8:0, 0:8:0, 0:7:1 (the grain covers the
    pixel-level detail of a clean render; that is the price).
    Cost, measured: under 1 s per 4K frame on the CPU compositor (88.9 against 88.5 s, 64.7 against 64.6 s and
    95.0 against 94.7 s for the whole frame on the three pilot shots), no GPU time."""
    nt, out, src = _tree(scene)
    _clear(nt, out, 'lens')
    nt, out, src = _tree(scene)
    x0 = out.location[0]
    sock = _reroute(nt, PREFIX + 'lens_in', x0, -260)
    nt.links.new(src, sock.inputs[0])
    cur = sock.outputs[0]
    x = x0 + 60
    if chromatic or distortion:
        n = _new(nt, 'Lensdist', PREFIX + 'lens_glass', x, -260)
        _set(n, distortion, 'Distortion', 'Distort')
        _set(n, chromatic, 'Dispersion')
        if not _set(n, True, 'Fit'):
            _prop(n, True, 'use_fit')
        if not _set(n, False, 'Jitter'):
            _prop(n, False, 'use_jitter')
        nt.links.new(cur, n.inputs[0])
        cur = n.outputs[0]
        x += 180
    if softness:
        cur = _blur(nt, PREFIX + 'lens_soft', cur, softness, x, -260)
        x += 180
    if halation:
        n = _new(nt, 'Glare', PREFIX + 'lens_halation', x, -260)
        n.glare_type = 'BLOOM'
        _prop(n, 'MEDIUM', 'quality')
        _set(n, 1.0, 'Threshold')
        _set(n, 0.3, 'Smoothness')
        _set(n, 0.62, 'Size')
        _set(n, halation, 'Strength')
        _set(n, (1.0, 0.30, 0.10, 1.0), 'Tint')
        _set(n, 1.0, 'Saturation')
        nt.links.new(cur, n.inputs[0])
        cur = n.outputs[0]
        x += 180
    if vignette:
        r = scene.render
        aspect = r.resolution_y / r.resolution_x
        k = 1.0 / math.sqrt(1.0 + aspect * aspect)      # the corner is at distance 1
        t = _new(nt, 'Texture', PREFIX + 'lens_circle', x, -520)
        tex = bpy.data.textures.get(PREFIX + 'circle') or bpy.data.textures.new(PREFIX + 'circle', 'BLEND')
        tex.progression = 'SPHERICAL'
        t.texture = tex
        _set(t, (k, k * aspect, 1.0), 'Scale')
        dist = _math(nt, PREFIX + 'lens_r', 'SUBTRACT', 1.0, t.outputs['Value'], x=x + 180, y=-520)
        sq = _math(nt, PREFIX + 'lens_r2', 'POWER', dist, 2.0, x=x + 360, y=-520)
        fall = _math(nt, PREFIX + 'lens_fall', 'MULTIPLY_ADD', sq, -float(vignette), 1.0, x=x + 540, y=-520)
        cur = _mix(nt, PREFIX + 'lens_vignette', 'MULTIPLY', cur, fall, x=x + 720, y=-260)
        x += 900
    if grain:
        px = grain_size * scene.render.resolution_x * scene.render.resolution_percentage / 100.0 / 3840.0
        rl = next(n for n in nt.nodes if n.bl_idname == 'CompositorNodeRLayers')
        ic = _new(nt, 'ImageCoordinates', PREFIX + 'lens_xy', x, -760)
        nt.links.new(rl.outputs['Image'], ic.inputs[0])
        sep = _new(nt, 'SeparateXYZ', PREFIX + 'lens_xy_split', x + 180, -760)
        nt.links.new(ic.outputs['Pixel'], sep.inputs[0])
        tm = _new(nt, 'Time', PREFIX + 'lens_frame', x, -960)        # a straight line: frame / 10000
        _set(tm, 0, 'Start Frame')
        _set(tm, 10000, 'End Frame')
        fr = _math(nt, PREFIX + 'lens_frame_no', 'MULTIPLY', tm.outputs[0], 10000.0, x=x + 180, y=-960)
        srcs = []
        for i, (ch, (kx, ky, kt, km)) in enumerate(_HASH.items()):
            # a hash of pixel position and frame number: even, uncorrelated, different on every frame, and the
            # same again when the same frame is rendered twice
            y = -760 - 150 * i
            a = _math(nt, PREFIX + 'lens_n%s_y' % ch, 'MULTIPLY', sep.outputs[1], ky, x=x + 360, y=y)
            a = _math(nt, PREFIX + 'lens_n%s_x' % ch, 'MULTIPLY_ADD', sep.outputs[0], kx, a, x=x + 520, y=y)
            a = _math(nt, PREFIX + 'lens_n%s_t' % ch, 'MULTIPLY_ADD', fr, kt, a, x=x + 680, y=y)
            a = _math(nt, PREFIX + 'lens_n%s_s' % ch, 'SINE', a, x=x + 840, y=y)
            a = _math(nt, PREFIX + 'lens_n%s_m' % ch, 'MULTIPLY', a, km, x=x + 1000, y=y)
            srcs.append(_math(nt, PREFIX + 'lens_n%s' % ch, 'FRACT', a, x=x + 1160, y=y))
        x += 1340
        comb = _new(nt, 'CombineColor', PREFIX + 'lens_noise_rgb', x, -930)
        for i in range(3):
            nt.links.new(srcs[i + 1], comb.inputs[i])
        both = _mix(nt, PREFIX + 'lens_noise_mix', 'MIX', srcs[0], comb.outputs[0], fac=chroma, x=x + 180, y=-760)
        if px >= 1.0:
            both = _blur(nt, PREFIX + 'lens_noise_size', both, px, x + 360, -760)
        # the even noise has a standard deviation of 0.2887; mixing and blurring lower it by known factors
        std = 0.2887 * math.sqrt(1 - 2 * chroma + 2 * chroma * chroma) * _blur_ratio(px)
        gain = grain / std
        amp = _mix(nt, PREFIX + 'lens_noise_gain', 'MULTIPLY', both, gain, x=x + 540, y=-760)
        fac = _mix(nt, PREFIX + 'lens_noise_one', 'ADD', amp, 1.0 - gain / 2.0, x=x + 720, y=-760)
        cur = _mix(nt, PREFIX + 'lens_grain', 'MULTIPLY', cur, fac, x=x + 900, y=-260)
        x += 1080
    end = _reroute(nt, PREFIX + 'lens_out', x, -260)
    nt.links.new(cur, end.inputs[0])
    out.location = (x + 80, out.location[1])
    nt.links.new(end.outputs[0], out.inputs[0])
    return dict(grain=grain, halation=halation, softness=softness, chromatic=chromatic, distortion=distortion, vignette=vignette)


def grade(scene, saturation=0.88, look='AgX - Base Contrast', exposure=0.0):
    """A gentler finish for scenes that came out as a tidy, saturated two-colour picture: a contrast curve nearer to
    a camera's own, less saturation, and an exposure shift in stops. Not a default. Votes against the pilot's
    own high-contrast finish: "more like a photograph" 6:2:0, 8:0:0, 7:1:0, but "better film frame" 0:8:0 on all
    three shots. Use it when a scene must look plain and documentary. Cost, measured: none (88.6 against 88.5 s,
    63.7 against 64.6 s, 97.4 against 94.7 s per 4K frame)."""
    vs = scene.view_settings
    if look:
        try:
            vs.look = look
        except Exception:
            pass
    vs.exposure += exposure
    nt, out, src = _tree(scene)
    _clear(nt, out, 'grade')
    nt, out, src = _tree(scene)
    a = _reroute(nt, PREFIX + 'grade_in', out.location[0], -120)
    nt.links.new(src, a.inputs[0])
    n = _new(nt, 'HueSat', PREFIX + 'grade_sat', out.location[0] + 60, -120)
    _set(n, saturation, 'Saturation')
    nt.links.new(a.outputs[0], n.inputs['Image'])
    b = _reroute(nt, PREFIX + 'grade_out', out.location[0] + 260, -120)
    nt.links.new(n.outputs[0], b.inputs[0])
    out.location = (out.location[0] + 340, out.location[1])
    nt.links.new(b.outputs[0], out.inputs[0])
    return dict(saturation=saturation, look=vs.look, exposure=vs.exposure)


# ---------------------------------------------------------------- air
def scene_box(scene, margin=2.0, top=14.0, reach=60.0):
    """The box around everything that renders, cut to REACH metres around the camera and TOP metres high."""
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in scene.objects:
        if o.type != 'MESH' or o.hide_render or o.name.startswith(PREFIX):
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], w[i]), max(hi[i], w[i])
    cam = scene.camera.matrix_world.translation if scene.camera else Vector((0, 0, 0))
    for i in range(2):
        lo[i] = max(lo[i] - margin, cam[i] - reach)
        hi[i] = min(hi[i] + margin, cam[i] + reach)
    lo[2] = min(lo[2], cam[2]) - 0.5
    hi[2] = min(max(hi[2], cam[2] + 1.0) + margin, top)
    return [lo, hi]


def haze(scene, density=0.02, box=None, color=(0.82, 0.90, 1.0), anisotropy=0.45, layers=2, scale_height=6.0,
         bounces=0):
    """Thin air as a bounded volume: lamps get a glow and a cone, distance gets depth, and the light itself does
    it, not a depth pass. The volume is a stack of LAYERS uniform slabs (denser near the ground, falling off with
    SCALE_HEIGHT metres), so Cycles can treat each slab analytically instead of marching through it.

    density     scattering per metre at ground level. 0.01 thin evening air, 0.02 after rain, 0.04 mist. At 0.02 a
                wall 15 m away keeps 74 % of its contrast.
    box         [[xmin, ymin, zmin], [xmax, ymax, zmax]] in metres; default: around the whole set (scene_box)
    anisotropy  0 scatters evenly, towards 1 mostly forward: glow around lamps seen against the light
    bounces     volume bounces; 0 = single scattering, which is what thin air needs

    If the scene already fakes distance with a mist pass in the compositor, halve that when you add this.
    Not a default: decide per shot. Votes for density 0.02 on top of the lens layer, against the lens layer alone:
    medium shot, whole frame, "more like a photograph" and "better film frame" both 4:0; the same shot at 100 %
    0:2 to 2:0 and 0:4 (the air is speckled at 560 samples); wide shot 2:6:0 and 2:6:0 (a blue veil over the shop
    fronts, also at density 0.01); close shot no difference (at 0.7 m there is no air to see).
    Cost, measured on the three pilot shots at 4K with the same noise threshold (0.045) and no time limit:
    174 against 88 s (wide), 162 against 65 s (medium), 421 against 227 s (close) per frame, so 1.9 to 2.5 times.
    The volume adds noise around every lamp, and each sample costs about 3.5 times as much (296 samples against
    more than 1,000 in the same 91 s). Under a time limit the frame is simply noisier before denoising; give a
    frame with haze about 1.7 times the time limit it had without."""
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIX + 'haze')]:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in [m for m in bpy.data.materials if m.name.startswith(PREFIX + 'haze')]:
        bpy.data.materials.remove(m)
    if not density:
        return None
    lo, hi = box or scene_box(scene)
    col = scene.collection
    z0, z1 = lo[2], hi[2]
    made = []
    mid0 = None
    for i in range(layers):
        a = z0 + (z1 - z0) * (i / layers) ** 1.6
        b = z0 + (z1 - z0) * ((i + 1) / layers) ** 1.6
        mid = (a + b) / 2
        mid0 = mid if mid0 is None else mid0
        d = density * math.exp(-(mid - mid0) / scale_height)      # the lowest slab has the given density
        m = bpy.data.materials.new('%shaze_%d' % (PREFIX, i))
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        sc = nt.nodes.new('ShaderNodeVolumeScatter')
        sc.inputs['Color'].default_value = (*color, 1.0)
        sc.inputs['Density'].default_value = d
        sc.inputs['Anisotropy'].default_value = anisotropy
        mo = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(sc.outputs[0], mo.inputs['Volume'])
        for key, val in (('homogeneous_volume', True), ('volume_sampling', 'MULTIPLE_IMPORTANCE')):
            if hasattr(m.cycles, key):
                setattr(m.cycles, key, val)
        v = [(x, y, z) for z in (a, b) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me = bpy.data.meshes.new('%shaze_%d' % (PREFIX, i))
        me.from_pydata(v, [], f)
        me.update()
        me.materials.append(m)
        ob = bpy.data.objects.new('%shaze_%d' % (PREFIX, i), me)
        ob.hide_select = True
        ob.display_type = 'BOUNDS'
        col.objects.link(ob)
        made.append(dict(name=ob.name, z=[round(a, 2), round(b, 2)], density=round(d, 5)))
    c = scene.cycles
    c.volume_bounces = bounces
    c.volume_max_steps = min(c.volume_max_steps, 256)
    return dict(box=[list(lo), list(hi)], slabs=made)


# ---------------------------------------------------------------- camera
def motion_blur(scene, shutter=0.5):
    """Motion blur with the shutter open for SHUTTER of the frame interval (0.5 = the 180 degree shutter of film),
    centred on the frame. Everything that moves by keyframes, Geometry Nodes or the camera is blurred.
    In the default set because film has it and it is nearly free. A single frame does not gain from it (votes on
    stills: no difference on the wide and close shot; on the medium shot, where the camera travels 8.7 mm a frame,
    the still is softer, 3 to 8 pixels by calculation, and lost 1:7:0); what it does shows only in motion.
    Cost, measured on the three pilot shots at 4K with no time limit: 90.3 against 88.4 s, 65.0 against 64.7 s,
    229.8 against 227.3 s per frame, so 1 to 2 %. (In these shots the camera moves 0.3 to 25 mm a frame and few
    objects move fast; a shot full of fast deforming objects costs more, because every such object is stored
    at several moments.)"""
    r = scene.render
    r.use_motion_blur = bool(shutter)
    if shutter:
        r.motion_blur_shutter = shutter
        # the render settings hold it since Blender 4.2; written to Cycles' own it is lost without an error
        (r if hasattr(r, 'motion_blur_position') else scene.cycles).motion_blur_position = 'CENTER'
    return dict(shutter=shutter)


FSTOP = dict(wide=(4.0, 11.0), medium=(2.8, 8.0), close=(4.0, 11.0))


def dof(camera, size, fstop=None, coc_mm=0.024):
    """Keep the aperture where a real lens for this shot size would be: wide f/4 to f/11 (an establishing shot is
    sharp nearly throughout; strong blur on a wide view is what makes a set look like a miniature), medium f/2.8
    to f/8, close f/4 to f/11 (closer than a metre the sharp zone is a few centimetres even at f/8). Returns the
    f-stop and the sharp zone in metres at the current focus distance. No cost.

    Not a default: the reviewers preferred the wide apertures the pilot's shots were built with. Votes for f/4
    against f/1.65 on the wide shot and f/2.8 against f/1.8 on the medium shot: "finer detail" 6:1:1 and 8:0:0,
    but "more like a photograph" 2:6:0 and 0:8:0 and "better film frame" 0:4:4 and 0:8:0. Use it when a review
    says a wide view looks like a miniature."""
    d = camera.data
    lo, hi = FSTOP[size]
    n = min(max(fstop if fstop else d.dof.aperture_fstop, lo), hi)
    d.dof.use_dof = True
    d.dof.aperture_fstop = n
    f = d.lens / 1000.0
    s = d.dof.focus_distance
    if d.dof.focus_object is not None:
        s = (d.dof.focus_object.matrix_world.translation - camera.matrix_world.translation).length
    h = f * f / (n * coc_mm / 1000.0)
    near = h * s / (h + s)
    far = h * s / (h - s) if s < h else float('inf')
    return dict(fstop=n, focus_m=round(s, 3), sharp_from_m=round(near, 3), sharp_to_m=far if far == float('inf') else round(far, 3))


# ---------------------------------------------------------------- sampling
QUALITY = dict(   # noise threshold, sample cap, and the least light paths: total, glossy, transmission, transparent
    wide=dict(threshold=0.04, samples=1024, paths=(5, 3, 4, 12)),
    medium=dict(threshold=0.04, samples=1024, paths=(5, 3, 4, 12)),
    close=dict(threshold=0.03, samples=2048, paths=(8, 4, 8, 16)),
)


def quality(scene, size, time_limit=None, threshold=None):
    """Sampling, light paths and denoising for a shot size. A close shot looks through liquid, glass and steam,
    so it gets more glossy and transmission bounces and a lower noise threshold; a wide shot is dominated by many
    small lamps, where the light tree and a moderate threshold do the work. Light paths are only ever raised, and
    diffuse bounces and clamping are left alone, so the balance of the light that look.py set does not shift.

    time_limit  seconds of sampling per frame at most (None leaves the scene's value, 0 switches the limit off)
    threshold   overrides the table's noise threshold

    Votes against the frame as delivered: wide and medium no difference (those shots already reach their
    threshold inside the pilot's 91 s limit); close shot, which the limit had cut off at 299 of 2,048 samples:
    "more like a photograph" 6:1:1, "finer detail" 6:2:0, "better film frame" 2:0:6.
    Cost, measured per 4K frame with no time limit: wide 88 s at threshold 0.04, 114 s at 0.03, 160 s at 0.02;
    medium 70, 102 and 164 s; close (with the higher light paths) 371 s at 0.03 and 554 s at 0.02, against 227 s
    with the scene's own paths at 0.045. With haze switched on multiply by 1.9 to 2.5."""
    q = QUALITY[size]
    c = scene.cycles
    c.use_adaptive_sampling = True
    c.adaptive_threshold = threshold if threshold is not None else q['threshold']
    c.adaptive_min_samples = 32
    c.samples = q['samples']
    total, glossy, transmission, transparent = q['paths']
    c.max_bounces = max(c.max_bounces, total)
    c.glossy_bounces = max(c.glossy_bounces, glossy)
    c.transmission_bounces = max(c.transmission_bounces, transmission)
    c.transparent_max_bounces = max(c.transparent_max_bounces, transparent)
    c.use_light_tree = True
    c.caustics_reflective = c.caustics_refractive = False
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    if hasattr(c, 'denoising_use_gpu'):
        c.denoising_use_gpu = True
    if time_limit is not None:
        c.time_limit = time_limit
    return dict(size=size, threshold=c.adaptive_threshold, samples=c.samples, time_limit=c.time_limit,
                paths=[c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces])


# ---------------------------------------------------------------- the set the blind comparison supports
def standard(scene, size, vignette=0.0, close_limit=240.0):
    """Switch on what blind judges preferred on all three pilot shots and what costs next to nothing:

      motion_blur(scene, 0.5)            1 to 2 % more time; needed for anything that moves
      lens(scene, vignette=vignette)     under 1 s a frame; against the same frame without it: "more like a
                                         photograph" 8:0 and "better film frame" 8:0 of 8 judges, on every shot
      quality(scene, 'close')            close shots only, with at least CLOSE_LIMIT seconds per frame: the pilot's
                                         close shot reached 299 of 2,048 samples in its 91 s

    vignette    0 when look.py already darkens the corners (the pilot's does); else about 0.22
    Not included, because the votes do not support them as defaults: haze (helps the whole frame of a medium shot,
    hurts a wide one, costs 1.9 to 2.5 times), grade and the f-stop limits of dof (both judged a worse frame)."""
    out = dict(motion_blur=motion_blur(scene, 0.5), lens=lens(scene, vignette=vignette))
    if size == 'close':
        c = scene.cycles
        out['quality'] = quality(scene, 'close', time_limit=max(c.time_limit, close_limit) if c.time_limit else None)
    return out
