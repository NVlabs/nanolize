"""The empty ring | S4, E264–422 | Fixed aft bracket, 40 fps negative.

Watch the enclosing wall turn into an arch and then a complete circle.
All measurements in the camera and bounce rigs refer to S-II stations.
"""
import math
import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector
import craft
import filmlook
import tremble
import sky
import base as b
import cams_c1
import shared

# Fixed offsets. The circle clears the lower edge on bar 26.
STATION = (-4.405, .49, 46.925)
MM = 28.25
GATE = (-.108, -.079)
LAST = (.569, .481)
FOCUS = 5.55
STOP = 11.
EXPOSURE = .75


def _bracket(cam):
    d = cam.data
    d.type = 'PERSP'
    d.lens = MM
    d.shift_x, d.shift_y = GATE
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width, d.sensor_height = 36., 20.25
    d.clip_start, d.clip_end = .032, 1.e9
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    d.dof.aperture_blades = 7
    print('S4 CHECK optics', filmlook.dof(cam, 'close', fstop=STOP))

    seat = b.attitude(b.RELEASE)
    line = b.subject('S4') - seat @ Vector(STATION)
    x = (LAST[0]-.5+d.shift_x) * 36./MM
    y = ((.5-LAST[1])*20.25+d.shift_y*36.)/MM
    mount = seat.transposed() @ cams_c1._pointing(line, x, y)
    cam.rotation_mode = 'QUATERNION'
    for frame in (-8, 0, 1, b.N, b.N+1, b.N+9):
        cams_c1._pose(cam, frame, STATION, mount)
    print('S4 CHECK fixed bracket', tuple(seat @ Vector(STATION)))


def _bounce(sc, name, pos, target, rgb, power, width, height, reach):
    """Return from the hydrogen or shield. The jackets have their own fill."""
    name = 'S4_' + name
    d = bpy.data.lights.new(name, 'AREA')
    d.shape = 'ELLIPSE'
    d.size, d.size_y = width, height
    d.energy = power
    d.color = rgb
    d.use_custom_distance = True
    d.cutoff_distance = reach
    d.cycles.max_bounces = 1
    o = bpy.data.objects.new(name, d)
    sc.collection.objects.link(o)
    o.parent = b.anchor('SII')
    o.location = pos
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (Vector(target)-Vector(pos)).to_track_quat('-Z', 'Y')
    o.light_linking.receiver_collection = b.collection('RING')


def _light(sc):
    sc.view_settings.exposure = EXPOSURE
    for i in (1, 2):
        ob = bpy.data.objects.get('HYDRO_LAMP_Return'+str(i))
        if ob and ob.type == 'LIGHT':
            ob.data.exposure -= .08
            ob.data.color = (.64, .81, 1.)
    # One near shoulder of the flow grazes the raceway before release.
    # The pair across the opening fills the liner as it slides clear.
    _bounce(sc, 'Hydrogen return', (-3.24, -1.29, 42.05), (-4.88, .4, 44.63),
            (.87, .83, .78), 16., 2.08, 1.41, 6.4)
    _bounce(sc, 'Mouths', (-.65, 1.90, 42.03), (-1.95, -4.25, 34.2),
            (.69, .776, .91), 184., 4.62, 1.68, 27.)
    # Narrow return off the edge of the heat shield into the pockets
    # between the stiffeners. The liner quickly passes out of its reach.
    _bounce(sc, 'Apron', (-3.78, .16, 45.31), (-4.92, .08, 44.95),
            (1., .735, .55), 3.9, 2.65, .28, 4.5)

    # The shoulder of the nearly transparent blue exhaust is at the
    # mouths, in front of the passing drum. Keep the emission close in.
    for i in (1, 2):
        mat = bpy.data.materials.get('HYDRO_EMIT_Hydrogen' + str(i))
        if mat:
            mat.node_tree.nodes['Balance'].inputs[1].default_value *= .38

    # Trim the existing engineering print. Keep the solar reflection
    # on the rolled lip as the one highlight over the bloom threshold.
    if not sc.node_tree:
        return
    veil = sc.node_tree.nodes.get('LOOK.Veil')
    if veil:
        veil.inputs['Strength'].default_value = .395
        veil.inputs['Tint'].default_value = (1., .716, .361, 1.)
        veil.inputs['Size'].default_value = .303
    fall = sc.node_tree.nodes.get('LOOK.FILM_lens_fall')
    if fall and fall.operation == 'MULTIPLY_ADD':
        fall.inputs[1].default_value = -.184
    # A steeper, shorter toe. Resolve the deep flutes without veiling
    # the blue shadows on the surface. Retain a fine luminance grain.
    for name, slot, value in [('LOOK_Toe', 1, 2190.), ('LOOK_Open', 0, 18.2),
                              ('LOOK.FILM_lens_grain', 0, .68),
                              ('LOOK.FILM_lens_glass', 'Dispersion', .00145)]:
        n = sc.node_tree.nodes.get(name)
        if n:
            n.inputs[slot].default_value = value


def _source(socket):
    return socket.links[0].from_socket


def _atlantic():
    """Separate the water that catches the sun from the air above it."""
    mat = bpy.data.materials.get('OCEAN_Blue water')
    if not mat:
        return
    nt = mat.node_tree
    t = sky._T(nt, 'S4_Shelf ')
    earth = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    coast = _source(earth.inputs['Base Color']).node
    if coast.label != 'Ocean, lagoons and blue land':
        return

    # Bring up the direct component rather than the scattered blue.
    # Keep the colour break at the Gulf Stream and the shallow inlets.
    for port, gain in ((6, (1.64, 1.69, 1.54)), (7, (1.34, 1.21, .94))):
        socket = coast.inputs[port]
        t.link(t.vmath('MULTIPLY', _source(socket), gain), socket)
    # The finer ripples and the last few octaves of the forest are
    # much smaller than the footprint of one pixel at this slant range.
    for n in nt.nodes:
        if n.type == 'TEX_NOISE':
            s = n.inputs['Scale'].default_value
            detail = n.inputs['Detail']
            detail.default_value = min(detail.default_value, max(1., math.log2(5./s)))
            if s > 1.:
                n.inputs['Roughness'].default_value *= .80
    # Keep the shared extinction curve at the horizon. Reduce only
    # the short-path veil where the shadow is projected onto water.
    air = bpy.data.materials.get('OCEAN_EMIT_Atmosphere')
    if air:
        nt = air.node_tree
        t = sky._T(nt, 'S4_Ray ')
        scatter = next(n for n in nt.nodes if n.label == 'Single scattering')
        coord = _source(scatter.inputs[0]).node.inputs[0]
        path = t.ramp(_source(coord), .435, .623, .67, 1.)
        em = next(n for n in nt.nodes if n.type == 'EMISSION')
        t.link(t.math('MULTIPLY', _source(em.inputs[1]), path), em.inputs[1])


def _cells(ob, rng):
    """Adjust the existing updraughts, keeping the 730 m cloud base.

    Each cloud has a separate grid of quads. Vary loft with span and
    age within a bank. The higher tops throw longer shadows and show
    a shaded side below the sunlit crown.
    """
    mesh = ob.data
    p = np.empty(3 * len(mesh.vertices), np.float32)
    mesh.vertices.foreach_get('co', p)
    p = p.reshape(-1, 3).astype(float)
    faces = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get('vertex_index', faces)
    faces = faces.reshape(-1, 4)
    # A boundary between grids is never spanned by an edge.
    starts = np.zeros(len(p), np.int32)
    np.maximum.at(starts, faces.min(axis=1), faces.max(axis=1))
    ends = np.flatnonzero(np.maximum.accumulate(starts) == np.arange(len(p)))
    cells = np.r_[0, ends[:-1]+1]
    counts = ends - cells + 1
    xy = p[:, :2]
    z0 = b.EARTH_R + ob['base_m']
    h = np.linalg.norm(p, axis=1) - z0
    center = np.add.reduceat(xy, cells, axis=0) / counts[:, None]
    delta = xy - np.repeat(center, counts, axis=0)
    size = np.maximum.reduceat(np.linalg.norm(delta, axis=1), cells)
    maturity = np.clip(size/1200., .18, 1.) * rng.uniform(.4, 1.3, len(cells))
    scale = .79 + .81*maturity
    xy += delta * (np.repeat(scale, counts)-1.)[:, None]
    h *= np.repeat(1.03 + 1.17*maturity, counts)
    p[:, 2] = np.sqrt((z0+h)**2 - (xy**2).sum(axis=1))
    mesh.vertices.foreach_set('co', p.astype('f').ravel())
    mesh.update()
    print('S4 loft', ob.name, len(cells), 'cells, tallest', round(ob['base_m'] + h.max()))


def _weather():
    rng = np.random.default_rng(506)
    # The synoptic trade sheet is seen through the whole lower air
    # column. Keep the photographic crests and opacity but average
    # the unresolved relief. The nearer cumulus have physical loft.
    trade = bpy.data.materials.get('LIFE_Trade clouds')
    if trade:
        nt = trade.node_tree
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        for link in list(bs.inputs['Normal'].links):
            nt.links.remove(link)
    for ob in b.owned('LIFE'):
        if ob.type != 'MESH' or 'LIFE_condensation' not in ob.data.attributes:
            continue
        low = ob.get('base_m') == b.CLOUD_LOW
        if low:
            _cells(ob, rng)
        nt = ob.data.materials[0].node_tree
        t = sky._T(nt, 'S4_Cloud ')
        mix = next(n for n in nt.nodes if n.type == 'MIX_SHADER')
        opacity = _source(mix.inputs[0])
        # Integrate extra optical depth in the column toward the Sun.
        # Weak fringes cast a soft penumbra, wet cores close up to unity.
        shadow = t.new('ShaderNodeLightPath').outputs['Is Shadow Ray']
        gain = t.math('MULTIPLY_ADD', shadow, 1.04, .94)
        t.link(t.math('MULTIPLY', gain, opacity, clamp=True), mix.inputs[0])
        # Keep broad light and shade from the curved cap, not the
        # scratchy subpixel relief. Thin cloud still picks up blue air.
        bump = next(n for n in nt.nodes if n.type == 'BUMP')
        bump.inputs['Strength'].default_value = .27 if low else .36
        bs = next(n for n in nt.nodes if n.type == 'BSDF_DIFFUSE')
        col = bs.inputs[0]
        edge = t.ramp(opacity, .08, .95)
        t.link(t.vmath('MULTIPLY', _source(col),
                       t.mix(edge, (.58,.72,.89), (.94,.97,1.))), col)


def _liner():
    """Vary the bonded sheets and the pressed flanges between them."""
    for ob in b.owned('RING'):
        if ob.type != 'MESH' or 'RING_panel' not in ob.data.attributes:
            continue
        mesh = ob.data
        panels = mesh.attributes['RING_panel']
        heat = mesh.attributes['RING_heat']
        # Use the original panel boundaries. Repeated sheets from one
        # lot have the same varnish. Leave all hidden overlaps intact.
        rng = np.random.default_rng(19690716)
        tint = np.empty((len(panels.data), 4), 'f')
        panels.data.foreach_get('color', tint.ravel())
        lots, ids = np.unique(tint[:,:3], axis=0, return_inverse=True)
        finish = rng.uniform(-1., 1., len(lots))
        age = rng.uniform(-1., 1., len(lots))
        tone = (1. - .26*finish[:, None]) * (
            (1.24, 1.12, 1.02) + age[:,None]*np.array((.18, .035, -.19)))
        tone[lots[:,0] > .25] = 1.
        tint[:, :3] *= tone[ids]
        panels.data.foreach_set('color', tint.ravel())
        # Reinforce local heat paths left by the existing rib feet.
        char = np.empty(len(heat.data), 'f')
        heat.data.foreach_get('value', char)
        char[:] = np.clip(1.18*char - .057, .035, .97)
        heat.data.foreach_set('value', char)
        sheen = mesh.attributes.new('S4_Cure', 'FLOAT', 'FACE')
        sheen.data.foreach_set('value', (1.+.15*finish[ids]).astype('f'))
        mat = next(m for m in mesh.materials if 'phenolic' in m.name)
        nt = mat.node_tree
        t = sky._T(nt, 'S4_Resin ')
        cure = t.new('ShaderNodeAttribute', attribute_name='S4_Cure')
        rough = nt.nodes['Principled BSDF'].inputs['Roughness']
        t.link(t.math('MULTIPLY', _source(rough), cure.outputs['Fac'], clamp=True), rough)
        print('S4 liner', ob.name, len(lots), 'lay-ups')
    # The conversion film has seen varying heat. Darken only islands of
    # oxidation beside the folded corners. Keep the worn shoulders clear.
    for suffix in ('crown', 'back'):
        mat = bpy.data.materials.get('RING_Pressing | ' + suffix)
        if not mat:
            continue
        nt = mat.node_tree
        t = sky._T(nt, 'S4_Fold ')
        oxide = next(n for n in nt.nodes if n.label == 'Oxide blooms')
        lot = next(n for n in nt.nodes if n.type == 'OBJECT_INFO')
        patch = t.math('MULTIPLY', t.ramp(oxide.outputs[0], .42, .68),
                       t.ramp(lot.outputs['Random'], .67, .21))
        p = nt.nodes['Principled BSDF']
        col, gloss = p.inputs['Base Color'], p.inputs['Roughness']
        t.link(t.vmath('MULTIPLY', _source(col),
                       t.mix(patch, (1.18, 1.13, 1.07), (.79,.48,.24))), col)
        t.link(t.math('MULTIPLY_ADD', patch, .105, _source(gloss)), gloss)


def _jackets():
    """Expose temper colours already baked on each cooling tube."""
    for mesh in {ob.data for ob in b.owned('BELLS') if ob.type == 'MESH'
                 and 'BELLS_Temper' in ob.data.attributes}:
        coat = mesh.attributes['BELLS_Temper']
        wear = mesh.attributes['BELLS_Overbraze']
        colour = np.empty((len(coat.data), 4), 'f')
        coat.data.foreach_get('color', colour.ravel())
        rgb = colour[:,:3]
        grey = rgb.mean(axis=1, keepdims=True)
        rgb[:] = np.clip((grey + 1.44*(rgb-grey)) * (1.52,1.37,1.26), .008, .92)
        coat.data.foreach_set('color', colour.ravel())
        rough = np.empty(len(wear.data), 'f')
        wear.data.foreach_get('value', rough)
        wear.data.foreach_set('value', np.clip(rough*1.21, -.18, .3))
        mesh.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = .73


def _hem():
    """Retaining rail at the outer edge of the S-II thrust shield.

    The bevel already belongs to the heat shield. Its separate retaining
    strips and fastenings are reconstructed. Follow the shield
    radius, with a joint over each of its 24 webs.
    """
    if not bpy.data.objects.get('STACK_Heat shield') or 'BELLS_Turned nickel' not in bpy.data.materials:
        return
    kit = shared._Kit('S4_Shield')
    parent = b.anchor('SII')
    nut = bpy.data.materials['BELLS_Turned nickel']
    plate = bpy.data.materials['BELLS_Passivated washer']
    rail = kit.mat('Retainer', 'B6B1AC', .77, .375, noise=48., bump=.0005)
    roll = kit.mat('Fold', 'CDCAC1', .84, .286, noise=106., bump=.00024)
    pitch = math.tau/24
    rng = np.random.default_rng(4593)
    def at(r,a,z):
        return (r*math.cos(a),r*math.sin(a),z)
    # Only the five segments at the mount are visible even with flex.
    for j in range(9,14):
        a = pitch*j
        profile = ((3.728,45.247),(3.736,45.247),(3.740,45.251),
                   (3.740,45.257),(3.736,45.260),(3.736,45.327),
                   (3.741,45.33),(3.741,45.336),(3.728,45.338))
        verts = [at(r, u, z) for u in np.linspace(a+.00045,a+pitch-.00045,49)
                 for r,z in profile]
        k = len(profile)
        faces = [(i,i+k,i+k+1,i+1) for i in range(48*k) if i%k < k-1]
        o = kit.mesh('Rail', verts, faces, rail, parent, smooth=True)
        o.data.materials.append(roll)
        for p in o.data.polygons:
            if p.index%(k-1) in (1,2,5,6):
                p.material_index = 1
        for u in (a+pitch*x for x in (.047,.224,.407,.594,.777,.953)):
            z = 45.294+rng.uniform(-.0014,.0014)
            rot = (0, math.pi/2, u)
            kit.cyl('Seat', at(3.737,u,z), .0215, .004, plate, parent, rot, 24, .0006)
            swivel = Quaternion((0.,0.,1.), rng.uniform(0., math.pi/3))
            kit.cyl('Bolt', at(3.744,u,z), .0145, .011, nut, parent,
                    Euler(rot).to_quaternion() @ swivel, 6, .0017)


def _air_paths():
    # The high veil is a very small fraction of the direct illumination.
    # Resolve its streaks on the sightline only. The substantial cloud
    # layers still light and shadow each other, the ground and the metal.
    for o in b.owned('LIFE'):
        if o.name == 'LIFE_Cirrostratus':
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
            for n in o.data.materials[0].node_tree.nodes:
                if n.type == 'TEX_NOISE':
                    n.inputs['Detail'].default_value = min(n.inputs['Detail'].default_value, 2.3)
    for o in b.owned('OCEAN'):
        if 'Atmosphere' in o.name:
            o.visible_diffuse = False


def _release(sc):
    # Only a slight flex of the housing when the seam lets go. Generate
    # on the 40 fps negative's clock, with no added roll or translation.
    cam = sc.camera
    if any(fc.data_path.startswith('delta_') for o in (cam, cam.parent)
           for fc in craft.curves(o)):
        return

    def damp(f):
        t = b.T(f) - b.RELEASE
        kick = math.exp(-t/.143)*(1.-math.exp(-t/.006)) if t > 0. else 0.
        return .14 + .86*kick

    rate = sc.render.fps
    tremble.PRESETS['S4'] = dict(tremble.PRESETS['shiver'],
                                 roll=(0., 0., 0.), fast_hz=(4., 10.5))
    try:
        sc.render.fps = int(b.PINS['S4'][2])
        check = tremble.bake(cam, frames=b.N+16, first_frame=-7, preset='S4',
                             seed=422, strength=3.5, location=False, envelope=damp)
        print('S4 CHECK', check['say'])
    finally:
        sc.render.fps = rate
        del tremble.PRESETS['S4']


def _handles():
    # Shared motion is keyed through 0..160. Continue the actual separation
    # law and the great-circle track through both cut handles. No retiming.
    rig = b.anchor()
    sea = b.fx('Sea')
    for f in (*range(-8, 0), *range(b.N+2, b.N+10)):
        t = b.T(f)
        shared.set_stack(rig, t, f, flight=True)
        shared.set_atlantic(sea, t, f)
    # Constant velocities on the independent high and low trade layers.
    sheets = b.owned('LIFE')
    currents = [m.node_tree for m in bpy.data.materials
                if m.name.startswith(('OCEAN_', 'LIFE_')) and m.use_nodes]
    for ob in (*sheets, *currents):
        for curve in craft.curves(ob):
            pts = curve.keyframe_points
            if (len(pts) == 2 and pts[0].co.x == 0 and pts[1].co.x == b.N+1
                    and pts[0].interpolation == 'LINEAR'):
                curve.extrapolation = 'LINEAR'

    # The small free flakes already have tail keys. Continue their spin
    # and ballistic drift through the head handle, leaving births alone.
    for o in bpy.context.scene.objects:
        if o.name.startswith('MO_Flake.'):
            for curve in craft.curves(o):
                if curve.data_path in ('location', 'rotation_euler'):
                    curve.extrapolation = 'LINEAR'
        if o.name.startswith('MO_Company.'):
            # The motion pass sampled the ring before it had a tail
            # handle, so its final six-frame interval lost half its speed.
            for curve in craft.curves(o):
                if curve.data_path != 'location':
                    continue
                pts = curve.keyframe_points
                i = next((j for j, p in enumerate(pts) if p.co.x > b.N + 1), None)
                if i is None or i < 3:
                    continue
                # Preserve the measured second difference (constant
                # relative acceleration) and each fragment's own drift.
                x, y, z = [p.co.y for p in (pts[i-3],pts[i-2],pts[i-1])]
                step = pts[i-1].co.x - pts[i-2].co.x
                for j in range(i, len(pts)):
                    dt = (pts[j].co.x - pts[i-1].co.x) / step
                    pts[j].co.y = z + dt*(z-y) + .5*dt*(dt+1.)*(z-2.*y+x)
                curve.update()


def apply():
    scene = bpy.context.scene
    _bracket(scene.camera)
    _light(scene)
    _atlantic()
    _weather()
    _liner()
    _jackets()
    _hem()
    _air_paths()
    _handles()
    _release(scene)
    n = scene.cycles.samples
    # Maintain close-up sampling on the moving high-contrast lip. Let
    # smoother ocean pixels converge earlier under the fine-grain print.
    filmlook.quality(scene, 'close', threshold=.018)
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.samples = n
    filmlook.motion_blur(scene)
    scene.frame_set(1)
