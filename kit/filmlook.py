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
    """Apply grain, chromatic dispersion, halation, lens distortion and edge falloff.

    Softness is measured in pixels at full resolution. Set vignette to zero
    when the scene already darkens the corners."""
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
    """Apply the AgX look, saturation and exposure in stops."""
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
    """Scatter light in layers of air inside the scene bounds.

    Use box to set the extent, density to set extinction and scale_height
    to control how fast the atmosphere thins with height."""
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
    """Center the exposure on the frame. A half-frame exposure gives a 180 degree shutter."""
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
    f-stop and the sharp zone in metres at the current focus distance."""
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
    """Set light paths, adaptive sampling and denoising for the shot size.

    The time limit is in seconds per frame. None preserves the scene limit
    and zero disables it. The threshold overrides the per-size noise target."""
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


# ---------------------------------------------------------------- standard lens and shutter settings
def standard(scene, size, vignette=0.0, close_limit=240.0):
    """Set the shutter and lens effects, with extra sampling time for close shots."""
    out = dict(motion_blur=motion_blur(scene, 0.5), lens=lens(scene, vignette=vignette))
    if size == 'close':
        c = scene.cycles
        out['quality'] = quality(scene, 'close', time_limit=max(c.time_limit, close_limit) if c.time_limit else None)
    return out
