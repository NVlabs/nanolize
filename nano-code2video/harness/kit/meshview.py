# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A mesh view of a saved shot: the same file, the same camera, the same motion, every surface drawn as its mesh.

    blender -b --disable-autoexec SHOT.blend --python-exit-code 1 -P meshview.py -- OUT.blend [SPEC]

    SPEC (JSON, every key optional):
      style     "lines" (default: thin light lines on dark ground, surfaces faintly shaded so that a form with few
                polygons still reads), "solid" (lit grey-blue surfaces with the mesh over them), "paper" (dark lines
                on a light ground, for print and for bright rooms)
      accent    names: every object whose name starts with one of them, and every object of a collection whose name
                does, is drawn in the accent colour (variant.py passes the `targets` of the shot's contract)
      blur      "keep" (default: the motion blur of the shot as it is) or "off"
      dof       "off" (default) or "keep": depth of field. It is switched off because a mesh is there to be read: out
                of focus a line is a haze and a near thing a blob. "keep" shows the film's focus (ask for more samples)
      res       [W, H]: another size of the same picture (same aspect); the lines are as wide in the frame at every size
      samples   samples per pixel (default 64: what a line that moves during the exposure needs to be smooth; a
                picture without light needs no more, and 24 are enough with the blur off)
      near, far the distances in metres between which lines fade into the ground (default: from where things are in
                the frame at the first, the middle and the last frame)
      post      "auto" (default: the compositor is switched off, except for a lens distortion: that part of the
                lens stays so that the view lies on the film pixel for pixel), "keep", "off"
      clear, hide, solid   name prefixes of materials to draw as glass (lines only), not at all, or as a surface,
                whatever their nodes say
      check     frames to render now, as a proof and to price the view (default: the middle frame, then the next one);
                [] renders none. A check frame that is black or all one tone is an error: the farm would refuse it
      frames    [FIRST, LAST]: the stretch of the shot that will be rendered; the camera is compared over it
                (default: the whole shot)
      line, dense, floor   tuning: line width in pixels of a 1920 wide frame (1.0), how early a dense mesh is thinned
                (0.07), what is left of a line at `far` (0.15)

Nothing of the geometry, the camera or the animation is touched: every material keeps its slot and its
displacement and gets one new node group in front of its output (emission only: no light is traced, so a frame
costs seconds), the world becomes the ground colour. What the camera does is read before and after, frame by
frame (samecam.py), and the file is not saved if anything differs.

How the things that are not plain surfaces are drawn:
  glass, water     lines only; what is behind shows through (no refraction is traced)
  hair, fur        a third of the strands, darker towards the root: a texture, not a white mass
  volumes          not drawn (a material with only a volume becomes transparent); the things inside show
  scattered copies drawn like any mesh; where a mesh is so dense in the frame that its lines would merge, the lines
                   are thinned in the shader (by the distance to the edge as a share of the triangle), so a far
                   forest turns into an even tone and not into white
  far things       fade towards the ground colour

Cycles draws the mesh it renders: triangles (a quad shows its diagonal), after every modifier.

OUT.blend.json is the report: digests of both files, what was drawn how, the camera check, and for each check
frame the seconds it took and its mean and deviation. The exit code is 1 when the view could not be made."""
import hashlib
import json
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ('/home/c2v/kit', HERE):              # samecam.py lies next to this file; cuda_setup.py in the kit
    if _p not in sys.path:
        sys.path.insert(0, _p)
import samecam  # noqa: E402

PREFIX = 'MV_'
PROP = 'mv_accent'
GEOMETRY = ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME')
# colours are scene-linear; the view is saved with the Standard view transform, so they are shown as written.
# `width` multiplies the line width: a dark line on a light ground reads thinner than a light one on a dark ground
# (half a pixel of it is still a light grey), so the paper style draws wider.
STYLES = {
    'lines': dict(ground=(0.012, 0.016, 0.024), top=(0.020, 0.027, 0.040), line=(0.80, 0.87, 0.95), accent=(1.0, 0.42, 0.06),
                  face_lit=(0.040, 0.052, 0.074), face_dark=(0.012, 0.016, 0.024), strength=1.0, hair=0.42, veil=0.03, width=1.0),
    'solid': dict(ground=(0.030, 0.038, 0.052), top=(0.050, 0.064, 0.086), line=(0.86, 0.91, 0.97), accent=(1.0, 0.42, 0.06),
                  face_lit=(0.115, 0.140, 0.180), face_dark=(0.034, 0.043, 0.060), strength=0.9, hair=0.42, veil=0.05, width=1.0),
    'paper': dict(ground=(0.860, 0.850, 0.820), top=(0.930, 0.925, 0.900), line=(0.030, 0.036, 0.050), accent=(0.80, 0.10, 0.03),
                  face_lit=(0.860, 0.850, 0.820), face_dark=(0.640, 0.630, 0.610), strength=1.0, hair=0.6, veil=0.04, width=1.7),
}
DEFAULTS = dict(style='lines', accent=[], blur='keep', dof='off', res=None, samples=64, near=None, far=None, post='auto',
                clear=[], hide=[], solid=[], check=None, frames=None, line=1.0, dense=0.07, floor=0.15)
CHOICES = dict(blur=('keep', 'off'), dof=('off', 'keep'), post=('auto', 'keep', 'off'))
MIN_MEAN, MIN_STD = 0.004, 0.002                    # as pworker.py: below them a worker refuses the frame
FALL = 1.6                                          # how the fade bends: most of it happens in the far half
CLEAR = 0.55                                        # the lines of glass and water, beside those of a surface


# ---------------------------------------------------------------- what each material is
def upstream(socket, seen=None):
    """The nodes that feed a socket, those inside node groups included."""
    seen = [] if seen is None else seen
    for link in socket.links:
        n = link.from_node
        if n in seen:
            continue
        seen.append(n)
        if n.type == 'GROUP' and n.node_tree:
            for inner in n.node_tree.nodes:
                if inner not in seen:
                    seen.append(inner)
        for s in n.inputs:
            upstream(s, seen)
    return seen


def outputs(mat):
    """The output nodes of a material that Cycles may use."""
    return [n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.target in ('ALL', 'CYCLES')]


def kind_of(mat, spec):
    """'solid' (a surface: its faces hide what is behind), 'clear' (glass, water: lines only), 'hide' (only a
    volume, or nothing but transparency: not drawn)."""
    for kind in ('clear', 'hide', 'solid'):
        if any(mat.name.startswith(p) for p in spec[kind]):
            return kind
    if not mat.use_nodes or mat.node_tree is None:
        return 'solid'
    outs = outputs(mat)
    out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
    if out is None:
        return 'solid'
    surface = out.inputs['Surface']
    if not surface.is_linked:
        return 'hide' if out.inputs['Volume'].is_linked else 'solid'
    first = surface.links[0].from_node
    if first.type == 'BSDF_TRANSPARENT':
        return 'hide'
    for n in upstream(surface):
        if n.type in ('BSDF_GLASS', 'BSDF_REFRACTION'):
            return 'clear'
        if n.type == 'BSDF_PRINCIPLED':
            t = n.inputs.get('Transmission Weight') or n.inputs.get('Transmission')
            a = n.inputs.get('Alpha')
            if t is not None and (t.is_linked or t.default_value >= 0.5):
                return 'clear'
            if a is not None and not a.is_linked and a.default_value < 0.5:
                return 'clear'
    return 'solid'


# ---------------------------------------------------------------- the node groups that draw
def new(nt, kind, name, **props):
    n = nt.nodes.new(kind)
    n.name = n.label = name
    for k, v in props.items():
        setattr(n, k, v)
    return n


def math(nt, op, a, b=None, clamp=False):
    """A Math node; a and b are sockets or numbers."""
    n = new(nt, 'ShaderNodeMath', op.lower(), operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def ramp(nt, value, lo, hi, out_lo, out_hi):
    """`value` from lo..hi mapped to out_lo..out_hi and held there outside."""
    n = new(nt, 'ShaderNodeMapRange', 'range', clamp=True)
    nt.links.new(value, n.inputs['Value'])
    for name, v in (('From Min', lo), ('From Max', hi), ('To Min', out_lo), ('To Max', out_hi)):
        n.inputs[name].default_value = v
    return n.outputs['Result']


def colour(nt, fac, a, b):
    """A colour between a and b; fac, a and b are sockets or values."""
    n = new(nt, 'ShaderNodeMixRGB', 'mix', blend_type='MIX')
    for sock, v in ((n.inputs['Fac'], fac), (n.inputs['Color1'], a), (n.inputs['Color2'], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v + (1.0,)
        else:
            nt.links.new(v, sock)
    return n.outputs['Color']


def group(name, kind, st, spec, width, near, far):
    """The node group of one kind of material. It has one output, a shader."""
    g = bpy.data.node_groups.new(PREFIX + name, 'ShaderNodeTree')
    g.interface.new_socket(name='Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    end = new(g, 'NodeGroupOutput', 'out')
    if kind == 'hide':
        nothing = new(g, 'ShaderNodeBsdfTransparent', 'nothing')
        g.links.new(nothing.outputs[0], end.inputs[0])
        return g
    geo = new(g, 'ShaderNodeNewGeometry', 'geometry')
    wire = new(g, 'ShaderNodeWireframe', 'wire', use_pixel_size=True)
    wire.inputs['Size'].default_value = width
    # how far from the nearest edge, as a share of the triangle: 0 on an edge, 1/3 in the middle. A line is drawn
    # where the Wireframe node says so (a width in pixels) and fades out over `dense` of this share: a triangle that
    # is large in the frame keeps its whole line, one of a few pixels a thinner one, and a mesh below the pixel
    # becomes an even tone instead of a solid mass of line colour.
    uv = new(g, 'ShaderNodeSeparateXYZ', 'parametric')
    g.links.new(geo.outputs['Parametric'], uv.inputs[0])
    u, v = uv.outputs['X'], uv.outputs['Y']
    edge = math(g, 'MINIMUM', math(g, 'MINIMUM', u, v), math(g, 'SUBTRACT', math(g, 'SUBTRACT', 1.0, u), v))
    mesh = math(g, 'MULTIPLY', wire.outputs['Fac'], ramp(g, edge, 0.0, spec['dense'], 1.0, 0.0))
    # hair: a strand has no edges. A third of the strands are drawn, darker towards the root.
    hair = new(g, 'ShaderNodeHairInfo', 'hair')
    strand = math(g, 'MULTIPLY', math(g, 'LESS_THAN', hair.outputs['Random'], 0.34),
                  math(g, 'MULTIPLY', ramp(g, hair.outputs['Intercept'], 0.0, 1.0, 0.3, 1.0), st['hair']))
    fac = math(g, 'ADD', mesh, math(g, 'MULTIPLY', hair.outputs['Is Strand'], math(g, 'SUBTRACT', strand, mesh)))
    # far things fade into the ground
    cam = new(g, 'ShaderNodeCameraData', 'camera')
    fade = math(g, 'ADD', math(g, 'MULTIPLY', math(g, 'POWER', ramp(g, cam.outputs['View Distance'], near, far, 1.0, 0.0), FALL),
                               1.0 - spec['floor']), spec['floor'])
    fac = math(g, 'MULTIPLY', math(g, 'MULTIPLY', fac, fade), st['strength'] * (CLEAR if kind == 'clear' else 1.0), clamp=True)
    accent = new(g, 'ShaderNodeAttribute', 'accent', attribute_type='OBJECT', attribute_name=PROP)
    line = colour(g, accent.outputs['Fac'], st['line'], st['accent'])
    if kind == 'clear':                             # lines, and a faint veil so that a pane still reads as a pane
        see = new(g, 'ShaderNodeBsdfTransparent', 'through')
        glow = new(g, 'ShaderNodeEmission', 'line')
        g.links.new(line, glow.inputs['Color'])
        both = new(g, 'ShaderNodeMixShader', 'lines only')
        g.links.new(math(g, 'MAXIMUM', fac, st['veil']), both.inputs['Fac'])
        g.links.new(see.outputs[0], both.inputs[1])
        g.links.new(glow.outputs[0], both.inputs[2])
        g.links.new(both.outputs[0], end.inputs[0])
        return g
    facing = new(g, 'ShaderNodeLayerWeight', 'facing')
    facing.inputs['Blend'].default_value = 0.5
    face = colour(g, facing.outputs['Facing'], st['face_lit'], st['face_dark'])
    face = colour(g, fade, st['ground'], face)                  # a far surface is ground
    face = colour(g, math(g, 'MULTIPLY', accent.outputs['Fac'], 0.12), face, st['accent'])
    glow = new(g, 'ShaderNodeEmission', 'surface')
    g.links.new(colour(g, fac, face, line), glow.inputs['Color'])
    g.links.new(glow.outputs[0], end.inputs[0])
    return g


def convert(mat, g):
    """Put the group in front of every output of a material; the displacement stays, a volume goes."""
    mat.use_nodes = True
    nt = mat.node_tree
    outs = outputs(mat)
    if not outs:
        outs = [nt.nodes.new('ShaderNodeOutputMaterial')]
    node = new(nt, 'ShaderNodeGroup', PREFIX + 'view')
    node.node_tree = g
    for out in outs:
        for link in list(out.inputs['Volume'].links):
            nt.links.remove(link)
        nt.links.new(node.outputs[0], out.inputs['Surface'])
    for n in nt.nodes:                              # an output for another renderer must not become the active one
        if n.type == 'OUTPUT_MATERIAL' and n not in outs:
            n.is_active_output = False
    mat.displacement_method = mat.displacement_method   # (kept as it is: true displacement is geometry)
    mat[PREFIX + 'kind'] = g.name


def converted(mat):
    """Is every output of this material fed by a group of this file?"""
    if mat is None or not mat.use_nodes or mat.node_tree is None:
        return False
    outs = outputs(mat)
    return bool(outs) and all(o.inputs['Surface'].is_linked and o.inputs['Surface'].links[0].from_node.type == 'GROUP'
                              and o.inputs['Surface'].links[0].from_node.node_tree.name.startswith(PREFIX)
                              and not o.inputs['Volume'].is_linked for o in outs)


def world(scene, st):
    """The ground colour, a little lighter towards the top: a frame of nothing but sky is not a flat field."""
    w = bpy.data.worlds.new(PREFIX + 'ground')
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    coord = new(nt, 'ShaderNodeTexCoord', 'direction')
    z = new(nt, 'ShaderNodeSeparateXYZ', 'up')
    nt.links.new(coord.outputs['Generated'], z.inputs[0])
    back = new(nt, 'ShaderNodeBackground', 'ground')
    nt.links.new(colour(nt, ramp(nt, z.outputs['Z'], -0.15, 0.6, 0.0, 1.0), st['ground'], st['top']), back.inputs['Color'])
    out = new(nt, 'ShaderNodeOutputWorld', 'out')
    nt.links.new(back.outputs[0], out.inputs['Surface'])
    scene.world = w


# ---------------------------------------------------------------- the scene
def to_view(scene, cam, point):
    """Where a world point lands in the picture: x and y from 0 to 1, z the distance in front of the camera. A camera
    with a bent lens (`camlike_lens` on it; camlike.py, where the kit has that module) has a projection of its own:
    the straight-lens formula puts a thing near the edge of such a picture somewhere else."""
    if cam.data.type == 'PANO' and cam.data.get('camlike_lens'):
        try:
            import camlike
        except ImportError:                         # a kit without the module: the straight formula, as before
            camlike = None
        if camlike is not None:
            return camlike.to_view(scene, cam, point)
    from bpy_extras.object_utils import world_to_camera_view
    return world_to_camera_view(scene, cam, point)


def in_frame(scene, most=200000):
    """Distances from the camera to the things in its frame (each object and each scattered copy, by the middle of
    its box), at the first, the middle and the last frame."""
    from mathutils import Vector
    cam, keep, out = scene.camera, scene.frame_current, []
    try:
        for f in sorted({scene.frame_start, (scene.frame_start + scene.frame_end) // 2, scene.frame_end}):
            scene.frame_set(f)
            graph = bpy.context.evaluated_depsgraph_get()
            eye = cam.evaluated_get(graph).matrix_world.translation.copy()
            step, i = 1, 0
            for inst in graph.object_instances:
                ob = inst.object
                if ob.type not in GEOMETRY or not inst.show_self:
                    continue
                i += 1
                if i % step:
                    continue
                box = ob.bound_box
                mid = inst.matrix_world @ (sum((Vector(c) for c in box), Vector()) / 8.0)
                x, y, z = to_view(scene, cam, mid)
                if z > 0 and -0.15 <= x <= 1.15 and -0.15 <= y <= 1.15:
                    out.append((mid - eye).length)
                if len(out) > most:                 # a scatter of millions: every second one from here on
                    out, step = out[::2], step * 2
    finally:
        scene.frame_set(keep)
    return sorted(out)


def fade_range(scene, spec):
    near, far = spec['near'], spec['far']
    if near is None or far is None:
        d = in_frame(scene)
        if d:
            lo, hi = d[int(0.05 * (len(d) - 1))], d[int(0.98 * (len(d) - 1))]
        else:
            lo, hi = 1.0, 100.0
        near = lo if near is None else near
        far = max(hi * 1.05, near * 2.0 + 1.0) if far is None else far
    if far <= near:
        far = near * 3.0 + 1.0
    return float(near), float(far)


def accents(names):
    """Mark what is to be drawn in the accent colour: by a property on the object, which the shader reads."""
    hit = set()
    for name in names:
        hit.update(ob for ob in bpy.data.objects if ob.name.startswith(name))
        for col in bpy.data.collections:
            if col.name.startswith(name):
                hit.update(col.all_objects)
    for ob in list(hit):
        hit.update(ob.children_recursive)
    for ob in hit:
        ob[PROP] = 1.0
    return sorted(ob.name for ob in hit)


def compositor(scene, how):
    """What the compositor still does. Returns a word for the report."""
    r = scene.render
    r.use_sequencer = False
    if how == 'keep':
        return 'kept'
    nt = scene.node_tree if scene.use_nodes else None
    outputs = [n for n in nt.nodes if n.bl_idname == 'CompositorNodeComposite' and not n.mute] if nt else []
    if len(outputs) > 1 and how == 'auto' and r.use_compositing:
        raise ValueError('the compositor has %d Composite outputs: which of them the film is cannot be told here '
                         '(ask for the view with --post off, or --post keep)' % len(outputs))
    out = outputs[0] if outputs else None
    # Only the connected image path matters. A spare lens node must not bend the shot.
    path, cur = [], out
    while cur and cur not in path:
        path.append(cur)
        socket = next((s for s in cur.inputs if s.is_linked and s.type == 'RGBA'), None)
        cur = socket.links[0].from_node if socket else None
    glass = [n for n in reversed(path) if n.bl_idname == 'CompositorNodeLensdist' and not n.mute] if how == 'auto' and r.use_compositing else []
    layers = next((n for n in path if n.bl_idname == 'CompositorNodeRLayers'), None)
    if not glass or out is None or layers is None:
        r.use_compositing = False
        return 'off'
    cur = layers.outputs['Image']
    for n in glass:                                 # the distortion of the lens, without its colour fringes
        d = n.inputs.get('Dispersion')
        if d is not None and not d.is_linked:
            d.default_value = 0.0
        nt.links.new(cur, n.inputs[0])
        cur = n.outputs[0]
    nt.links.new(cur, out.inputs[0])
    return 'lens distortion only'


def settings(scene, spec):
    """Render settings of the view: a picture without light."""
    r, c = scene.render, scene.cycles
    r.engine = 'CYCLES'
    w0, h0 = r.resolution_x, r.resolution_y
    if spec['res']:
        w, h = int(spec['res'][0]), int(spec['res'][1])
        if abs(w * h0 - h * w0) > 0.01 * w0 * h:
            raise ValueError('--res %d %d is another shape of picture than the shot (%d x %d)' % (w, h, w0, h0))
        r.resolution_x, r.resolution_y = w, h
    r.resolution_percentage = 100
    r.use_border = False
    r.film_transparent = False
    r.use_freestyle = False
    c.samples = int(spec['samples'])
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.time_limit = 0.0
    c.max_bounces = 0
    c.diffuse_bounces = c.glossy_bounces = c.transmission_bounces = c.volume_bounces = 0
    c.transparent_max_bounces = 64                  # many panes and many strands in a row
    v = scene.view_settings
    v.view_transform, v.look, v.exposure, v.gamma = 'Standard', 'None', 0.0, 1.0
    for layer in scene.view_layers:
        layer.material_override = None
        layer.samples = 0
    if spec['blur'] == 'off':
        r.use_motion_blur = False
    if spec['dof'] == 'off' and scene.camera:
        scene.camera.data.dof.use_dof = False
    return [r.resolution_x, r.resolution_y]


def drawable():
    """Every object of the file that has geometry, in the scene or not: what a collection instance or a node tree
    scatters need not be linked into the scene, and it is drawn all the same. (Walking the instances of the
    evaluated scene would find the same objects, at the price of every one of ten million copies.)"""
    return [ob for ob in bpy.data.objects if ob.type in GEOMETRY]


def fill_bare(plain):
    """Give every surface without a material the plain one: an empty slot, and an object with no slot at all, are
    drawn by the renderer's default surface, which is not a mesh view. Returns (how many were filled, what could
    not be changed because it is linked from another file)."""
    bare, fixed = 0, []
    for ob in drawable():
        if ob.type == 'VOLUME':
            continue
        data = ob.data
        if data is None or not hasattr(data, 'materials'):
            continue
        empty = len(data.materials) == 0 or any(slot.material is None for slot in ob.material_slots)
        if not empty:
            continue
        if ob.library is not None or data.library is not None:
            fixed.append(ob.name)
            continue
        if len(data.materials) == 0:
            data.materials.append(plain)
            bare += 1
        for slot in ob.material_slots:
            if slot.material is None:
                slot.material = plain
                bare += 1
    return bare, fixed


def flat(row):
    """Why a farm worker would refuse this picture (pworker.py: a black or an even frame is taken for a failed
    render and the worker gives up its GPU), or None."""
    if row['mean'] < MIN_MEAN:
        return 'black (mean %.5f)' % row['mean']
    if row['std'] < MIN_STD:
        return 'flat (deviation %.5f)' % row['std']
    return None


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def stats(path):
    import numpy as np
    im = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = im.size
        buf = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(buf)
    finally:
        bpy.data.images.remove(im)
    y = buf.reshape(h, w, 4)[:, :, :3] @ np.array([.2126, .7152, .0722], np.float32)
    return dict(mean=round(float(y.mean()), 5), std=round(float(y.std()), 5), size=[w, h])


def proofs(scene, folder, frames):
    """Render the check frames with the settings the farm will use; the second one is what a frame costs once the
    scene is loaded."""
    import cuda_setup
    devices = cuda_setup.enable_cuda(scene)
    r = scene.render
    r.use_persistent_data = True
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGB', '8'
    os.makedirs(folder, exist_ok=True)
    cam, out = scene.camera, []
    for f in frames:
        t = time.time()
        scene.frame_set(f)
        if scene.camera != cam:
            raise RuntimeError('camera changed at frame %d' % f)
        p = os.path.join(folder, 'mesh_f%03d.png' % f)
        r.filepath = p
        bpy.ops.render.render(write_still=True)
        out.append(dict(frame=f, file=os.path.basename(p), seconds=round(time.time() - t, 2), **stats(p)))
        print('MESHVIEW rendered', p, 'in %.1fs' % out[-1]['seconds'])
    return devices, out


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    dest = os.path.abspath(a[0])
    spec = dict(DEFAULTS, **(json.loads(a[1]) if len(a) > 1 else {}))
    if spec['style'] not in STYLES:
        raise SystemExit('meshview.py: no style %r (there are: %s)' % (spec['style'], ', '.join(STYLES)))
    for key, allowed in CHOICES.items():            # a word that is not one of them must not pass for the default
        if spec[key] not in allowed:
            raise SystemExit('meshview.py: %s is %s, not %r' % (key, ' or '.join(allowed), spec[key]))
    st, scene, src = STYLES[spec['style']], bpy.context.scene, bpy.data.filepath
    rep = dict(source=os.path.basename(src), source_sha256=digest(src), spec=spec, errors=[])
    groups = ['camera'] + (['shutter'] if spec['blur'] == 'keep' else []) + (['aperture', 'focus'] if spec['dof'] == 'keep' else [])
    before = samecam.read(scene, groups, frames=spec['frames'])
    size = settings(scene, spec)
    near, far = fade_range(scene, spec)
    width = float(spec['line']) * st['width'] * size[0] / 1920.0
    made = {k: group(k, k, st, spec, width, near, far) for k in ('solid', 'clear', 'hide')}
    count = dict(solid=0, clear=0, hide=0)
    for mat in list(bpy.data.materials):
        if mat.is_grease_pencil:
            continue
        kind = kind_of(mat, spec)
        convert(mat, made[kind])
        count[kind] += 1
    plain = bpy.data.materials.new(PREFIX + 'plain')    # for what had no material at all
    convert(plain, made['solid'])
    bare, linked = fill_bare(plain)
    world(scene, st)
    rep['accent'] = accents(spec['accent'])
    try:
        rep['compositor'] = compositor(scene, spec['post'])
    except ValueError as e:
        rep['compositor'] = 'not understood'
        rep['errors'].append(str(e))
    left = sorted({'%s: %s' % (ob.name, s.material.name if s.material else '(none)') for ob in drawable()
                   for s in ob.material_slots if not converted(s.material)}
                  | {'%s: no material, and it is linked from another file' % n for n in linked})
    after = samecam.read(scene, groups, frames=spec['frames'], times=before.get('times'))     # at the moments the film's exposure reads it
    diff = samecam.differ(before, after)
    rep.update(style=spec['style'], resolution=size, samples=scene.cycles.samples, line_px=round(width, 3), near=round(near, 3),
               far=round(far, 3), materials=count, without_material=bare,
               objects=sum(1 for ob in scene.objects if ob.type in GEOMETRY and not ob.hide_render), objects_in_file=len(drawable()), originals_left=left,
               camera=dict(same=not diff, groups=groups, frames=len(after['frames']), range=after['range'], problems=diff, how=after.get('how'),
                           exposure=len(next(iter(after['frames'].values())).get('exposure') or []) if after['frames'] else 0),
               motion_blur=bool(scene.render.use_motion_blur), dof=bool(scene.camera.data.dof.use_dof))
    if diff:
        rep['errors'].append('the camera of the view is not the camera of the shot: ' + '; '.join(diff[:3]))
    if left:
        rep['errors'].append('%d objects still have a material of the original: %s' % (len(left), ', '.join(left[:5])))
    if not rep['errors']:
        scene.frame_set(scene.frame_start)
        scene[PREFIX + 'view'] = json.dumps(dict(style=spec['style'], source_sha256=rep['source_sha256']))
        bpy.ops.wm.save_as_mainfile(filepath=dest, compress=True, copy=True)
        rep['blend_sha256'] = digest(dest)
        rep['saved_mb'] = round(os.path.getsize(dest) / 1e6, 1)
        frames = spec['check']
        if frames is None:
            mid = (scene.frame_start + scene.frame_end) // 2
            frames = [mid] + ([mid + 1] if mid + 1 <= scene.frame_end else [])
        try:
            if frames:
                rep['devices'], rep['check'] = proofs(scene, os.path.join(os.path.dirname(dest), 'check'), [int(f) for f in frames])
                rep['frame_s'] = rep['check'][-1]['seconds']
                for row in rep['check']:            # better said here than by a farm that loses a GPU to every such frame
                    if flat(row):
                        rep['errors'].append('check frame %d is %s: the farm takes such a picture for a failed render' % (row['frame'], flat(row)))
        except Exception as e:
            rep['errors'].append('check frames: %r' % (e,))
    with open(dest + '.json', 'w') as f:
        json.dump(rep, f, indent=1)
    print('MESHVIEW', 'saved ' + dest if not rep['errors'] else 'FAILED: ' + ' | '.join(rep['errors']))
    sys.exit(1 if rep['errors'] else 0)


main()
