"""Afterimage | C, bars 19 and 20.  The last light on the upper screen."""
from math import sin, pi, radians

import bpy
from mathutils import Matrix, Vector
import base
import filmlook
import shot_s4_air
import shot_s4_stencil
from camera_s4 import _follow
from look import _nodes


LENS = 39.
STOP = 11.
HEAD = (-1.618, 3.802, 2.015)
TAIL = (-1.137, 3.942, 1.782)


def _pose(frame):
    t = (frame - 1.) / 110.
    # Carry a little of the move through the splice at each end.
    u = .82*t + .18*t*t*(3. - 2.*t)
    eye = Vector(HEAD).lerp(Vector(TAIL), u)
    # Come in behind the last curl. Let the change in angle advance
    # the secondary reflection long after the actual cloud has gone.
    eye.z += .063*sin(pi*t)
    v = .86*t + .14*t*t*(3. - 2.*t)
    mark = (.410 + .009*v, .481 - .025*v)
    angle = 11.1 - 1.2*u
    # Very small, slow residual movement of the stabilized mount.
    drift = sin(pi*3.12*t-.82)
    mark = (mark[0]+.00050*drift, mark[1]+.00085*sin(pi*4.17*t+.47))
    aim = _follow(eye, base.HERO_POINT, LENS, mark, angle)
    return eye, aim


def _camera(cam):
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    lens = cam.data
    lens.animation_data_clear()
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width, lens.lens = 36., LENS
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', fstop=STOP)
    # The foremost pinholes and the back corner of the port gasket
    # define the depth range. Balance their discs of confusion.
    ends = (base.world(base.skin(*base.PIT_CENTRES[1])),
            base.world(base.high(-1, 1., .91)))
    for f in range(-1, 114):
        eye, aim = _pose(f)
        cam.location = eye
        cam.rotation_euler = aim.to_euler('XYZ', cam.rotation_euler)
        a, b = ((eye-p).dot(aim.col[2]) for p in ends)
        lens.dof.focus_distance = 2.*a*b/(a+b)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        lens.dof.keyframe_insert('focus_distance', frame=f)
    base.linear(cam)
    base.linear(lens)


def _sky_edge(sc, name, bearing, offset, size, roll, colour, radiance, distance):
    """A long break in the ice seen in specular reflection.

    Offset and size are tangents of angles on the sky. The normal of the
    pane and the angle of view carry the reflection across the laminate.
    """
    sky = Vector(bearing).normalized()
    across = sky.cross(Vector((0, 0, -1))).normalized()
    above = sky.cross(across)
    d = (sky + offset[0]*across + offset[1]*above).normalized()
    x = above.cross(d).normalized()
    basis = Matrix([x, d.cross(x), d]).transposed()
    orientation = basis @ Matrix.Rotation(radians(roll), 3, 'Z')
    lamp = bpy.data.lights.new('S4_' + name, 'AREA')
    ob = bpy.data.objects.new(lamp.name, lamp)
    sc.collection.objects.link(ob)
    ob.rotation_euler = orientation.to_euler()
    ob.location = base.HERO_POINT + distance*d
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = distance*size[0], distance*size[1]
    lamp.color = colour
    lamp.energy = radiance*lamp.size*lamp.size_y
    lamp.diffuse_factor = lamp.volume_factor = 0.
    ob.visible_diffuse = False
    lamp.cycles.max_bounces = 1
    _profile(lamp)
    return lamp


def _profile(lamp):
    # A bright ragged edge over a broader, dimmer skirt of ice.
    lamp.use_nodes = True
    tree = lamp.node_tree
    tree.nodes.clear()
    node = _nodes(tree)

    def op(name, x, y, operator, *ports):
        return node(name, 'Math', x, y, *ports, operation=operator).outputs[0]

    def ramp(name, x, y, p, a, b, lo, hi):
        return node(name, 'MapRange', x, y, p, a, b, lo, hi,
                    interpolation_type='SMOOTHSTEP').outputs[0]

    uv = node('UV', 'TexCoord', -1590, 700).outputs['UV']
    u, v, _ = node('Fields', 'SeparateXYZ', -1350, 800, uv).outputs[:]
    scale = node('Stretch', 'VectorMath', -1390, 380, uv, (1., .216, 1.),
                 operation='MULTIPLY').outputs[0]

    def noise(name, y, frequency, detail, roughness):
        return node(name, 'TexNoise', -1150, y, scale, None,
                    frequency, detail, roughness).outputs[0]

    swell = noise('Swelling lip', 420, 5.1, 3.7, .542)
    gaps = noise('Torn edge', 90, 25.3, 4.3, .549)
    grain = noise('Powder', -250, 85., 2.9, .58)
    dx = op('Centre', -1080, 990, 'SUBTRACT', u, .5)
    side = op('Distance', -850, 1000, 'ABSOLUTE', dx)
    fade = ramp('Across', -630, 1020, side, .035, .468, 1., 0.)
    y0 = op('Fold', -870, 530, 'MULTIPLY_ADD', swell, .63, .045)
    edge = op('Height', -865, 145, 'MULTIPLY_ADD', gaps, .28, y0)
    ay = op('From edge', -670, 670, 'SUBTRACT', v, edge)
    q = op('Thickness', -490, 650, 'ABSOLUTE', ay)
    ridge = ramp('Crest', -285, 740, q, 0., .137, 1.1, 0.)
    toe = op('Offset', -485, 425, 'ADD', ay, .069)
    skirt = op('Skirt', -300, 420, 'ABSOLUTE', toe)
    field = ramp('Body', -130, 448, skirt, .06, .366, .4, 0.)
    mass = op('Bright face', 120, 815, 'ADD', field, ridge)
    body = op('Depth', 320, 980, 'MULTIPLY', mass, fade)
    detail = op('Crystal', -530, 165, 'MULTIPLY_ADD', grain, .54, gaps)
    spec = op('Highlights', -250, 152, 'MULTIPLY_ADD', swell, .94, detail)
    gain = ramp('Patchiness', -15, 160, spec, .97, 1.53, .135, 1.63)
    beam = op('Beam', 537, 686, 'MULTIPLY', gain, body)
    radiant = node('Light', 'Emission', 733, 710, beam, 1.)
    node('Light output', 'OutputLight', 923, 710, radiant.outputs[0])


def _transmission(lamp, keys):
    # Keep an independent lighting pass's control if it already has one.
    if lamp.animation_data and lamp.animation_data.action:
        return
    energy = lamp.energy
    for frame, factor in keys:
        lamp.energy = energy*factor
        lamp.keyframe_insert('energy', frame=frame)


def _recede(lamp, keys):
    """Sweep the light from a distant ice edge aft across the two plies."""
    ob = bpy.data.objects[lamp.name]
    start = ob.location.copy()
    for f, north, height in keys:
        ob.location = start + Vector((0, north, height))
        ob.keyframe_insert('location', frame=f)


def _light(sc):
    bank = bpy.data.objects.get('LOOK_White bank')
    if bank and bank.type == 'LIGHT':
        bank.data.energy *= .953
        bank.data.color = (1., .977, .846)
    sc.view_settings.exposure -= .13
    # The layer of ice above the close strands attenuates the beam over
    # the whole visor. The local moving shadow remains LIFE's own.
    sun = bpy.data.objects.get('LOOK_Partial')
    if sun and sun.type == 'LIGHT':
        _transmission(sun.data, [(-7, 1.), (4, .918), (14, .825),
                                 (23, .61), (30, .66), (39, .49),
                                 (44, .701), (54, 1.), (64, 1.02)])
    # No coincident double white reflection while the high ice passes.
    north = _sky_edge(sc, 'North ice', (-.28, .518, .808), (-.011, -.004),
                      (.52, .068), -15., (.397, .846, 1.), 2.95, 145.)
    _transmission(north, [(-5, .67), (14, .46), (37, .24),
                          (44, .315), (57, 1.09), (73, .67),
                          (84, .34), (98, .08), (115, 0.)])
    _recede(north, [(34, -1.8, .3), (56, 0., 0.), (70, 6., -.6),
                    (84, 16., -2.), (98, 31., -4.), (118, 55., -9.)])
    # A trace of the warmer eastern shelf on the grazing port light.
    lip = _sky_edge(sc, 'Far lip', (.84, .51, .19), (-.043, -.016),
                    (.40, .136), 39., (1., .822, .60), 1.69, 475.)
    _recede(lip, [(10, -43., 21.), (49, -16., 32.), (70, 8., 9.),
                  (84, 26., -14.), (98, 45., -39.), (120, 78., -71.)])
    _transmission(lip, [(1, .41), (44, .61), (60, 1.), (84, .81),
                        (98, .51), (116, .20)])
    world = sc.world.node_tree.nodes
    if world.get('NE light'):
        world['NE light'].inputs[2].default_value = (.186, .356, .647, 1.)
        world['NE sky'].inputs[1].default_value = Vector((.82,.61,.126)).normalized()
        world['NE fall'].inputs[1].default_value = 48.


def _ice():
    # Separate the very last loose fibre from the fork that crosses at 43.
    # Keep the 350 m/s travel on BASE_AIR and carry the shear with it.
    ob = bpy.data.objects.get('LIFE_Thread')
    if ob:
        delay = 13.
        ob.location += Vector((.135, 0., .041)) - delay*base.DRIFT
        anim = ob.data.shape_keys.animation_data
        for curve in base.action_curves(anim.action,anim.action_slot):
            for k in curve.keyframe_points:
                k.co_ui.x += delay
            curve.update()
        anim.action.update_tag()
    _rag()
    # One last sun-thinned lock much deeper down the port shoulder.
    # The lower layer moves more slowly in projection than the loose crest.
    tail = bpy.data.objects.get('SHELF_Cirrus 6.0')
    if tail:
        tail.location += Vector((264., -1568., -242.))
        for n in tail.active_material.node_tree.nodes:
            if n.label == 'Ice radiance':
                n.inputs['Strength'].default_value *= 2.28


def _rag():
    """One detached, low fringe of the same ice peeling away over the sea."""
    import region_life as life
    col = bpy.data.collections.get('LIFE')
    field = bpy.data.images.get('LIFE_Sheared ice')
    if not (col and field):
        return
    # Use the existing integrated column through LIFE's shear layer.
    # r crosses the drift, t runs north. A second, stretched column of
    # broken threads fills the low density shoulder of the fold.
    s = life.Scatter('Fallstreak')
    # Slant-path shear through the thickness of the ice. Break up any
    # uninterrupted stretch parallel to travel.
    along = s.node('SeparateXYZ',s.ray).outputs['Y']
    y = s.add(s.mul(s.t,.00074),s.mul(s.add(along,.48),-1.04))
    key = s.vec(s.r,y,s.mul(s.t,.0076))
    warp = s.warp(key,2.3,(.62,.37,.21))
    x,dy,_ = s.node('SeparateXYZ',warp).outputs
    uv = s.vec(s.add(.51,s.mul(x,.57)),s.add(.575,dy),0.)
    ice = s.node('TexImage',uv,image=field,extension='EXTEND').outputs[0]
    depth,light,fibre = s.node('SeparateXYZ',ice).outputs
    age = s.smooth(s.t,-512.,-110.,.28,1.)
    veil = s.mul(fibre,s.smooth(s.r,-.41,.12,.01,.18))
    holes = s.smooth(s.noise(warp,6.2,3.1),.31,.66,.04,1.4)
    alpha = s.mul(s.cover,s.mul(holes,s.mul(age,s.add(depth,veil))))
    gain = s.smooth(light,.29,.83,.183,.66)
    mat = s.finish(alpha,s.tint(s.smooth(light,.28,.77,.06,.87)),gain)
    def fold(u,y):
        x = 109.+34.*u+3.6*sin(.013*y)+2.2*sin(.032*y+.8*u)
        z = -76.-.046*(y+110.)+3.8*sin(.022*y+2.*u)+4.2*u
        cover = life.pulse(y,-649.,-522.,10.,384.)*life.ramp(1.,.3,abs(u))
        return (x,y,z),u,.151*cover
    life._layer(col,'Fallstreak',mat,fold,156,32,-649.,384.,'veil')


def _glass():
    # The port pane sees the lower, paler part of the blue sky.
    mat = bpy.data.materials.get('VISOR_EMIT_P_Triplex')
    if mat:
        for n in mat.node_tree.nodes:
            if n.label == 'Altitude':
                for el, col in zip(n.color_ramp.elements,
                        ((.016,.044,.105),(.009,.022,.044),(.013,.04,.086))):
                    el.color = (*col,1.)
            if n.label == 'Inner sky':
                for el, col in zip(n.color_ramp.elements,
                        ((.006,.014,.031),(.009,.026,.068))):
                    el.color = (*col,1.)
    # A smooth blue shoulder stays in the second ply under the moving ice.
    mat = bpy.data.materials.get('VISOR_EMIT_S_Triplex')
    if mat:
        for n in mat.node_tree.nodes:
            if n.label == 'Inner sky':
                cr = n.color_ramp
                cr.interpolation = 'B_SPLINE'
                for el, col in zip(list(cr.elements)[3:7],
                        ((.085,.23,.481),(.089,.258,.511),
                         (.089,.254,.504),(.048,.146,.309))):
                    el.color = (*col,1.)
            if n.type == 'MIX_RGB' and n.blend_type == 'ADD':
                c = n.inputs[2]
                if not c.is_linked and tuple(round(v,3) for v in c.default_value[:3]) in (
                        (.115,.261,.368),(.057,.141,.19)):
                    c.default_value = (*(v*.21 for v in c.default_value[:3]),1.)
    for side in ('S','P'):
        mat = bpy.data.materials.get('VISOR_EMIT_'+side+'_Triplex')
        if mat:
            _ply(mat.node_tree)


def _ply(t):
    """Light catches the lifted face of the pits, leaving the bruise dark."""
    # Match the two small directional accents in the abrasion layer.
    for n in list(t.nodes):
        if n.type == 'MIX_RGB' and n.blend_type == 'ADD':
            c = n.inputs[2]
            if c.is_linked:
                continue
            col = tuple(round(v,3) for v in c.default_value[:3])
            if col == (.220,.240,.228):
                c.default_value = (.57,.563,.515,1.)
                # A narrow broken crescent, softer on its outer edge.
                f = n.inputs[0]
                node = _nodes(t)
                x,y = n.location
                power = node('Grit','Math',x-480,y+220,
                             f.links[0].from_socket,.79,operation='POWER')
                # The small chips catch the high sky in succession.
                reflection = next(a for a in t.nodes if a.type=='TEX_COORD').outputs['Reflection']
                height = node('Specular height','SeparateXYZ',x-980,y+570,reflection).outputs[2]
                glint = node('High return','MapRange',x-710,y+570,height,.54,.844,.46,.85,
                             interpolation_type='SMOOTHSTEP').outputs[0]
                mask = node('Strike','Math',x-220,y+180,power.outputs[0],glint,operation='MULTIPLY')
                t.links.new(mask.outputs[0],f)
            elif col == (.082,.1,.109):
                c.default_value = (.118,.151,.168,1.)
            elif col == (.165,.144,.108):
                c.default_value = (.237,.159,.084,1.)
    # Integrate the angular return with two symmetric shutter samples.
    # Preserve the mean and second moment of the three original taps.
    step = mix = None
    for n in t.nodes:
        if (n.type == 'MAP_RANGE' and n.inputs[0].is_linked and
                n.inputs[0].links[0].from_node.label == 'Ice phase, C frames'):
            step = n
        if (n.type == 'MATH' and n.operation == 'MULTIPLY_ADD' and
                not n.inputs[1].is_linked and abs(n.inputs[1].default_value-.24)<1e-6 and
                n.inputs[2].is_linked and
                getattr(n.inputs[2].links[0].from_node,'operation',None) == 'MULTIPLY'):
            mid = n.inputs[2].links[0].from_node
            if abs(mid.inputs[1].default_value-.52)<1e-6:
                mix = n
    if mix and step:
        t.links.remove(mix.inputs[2].links[0])
        mix.inputs[2].default_value = 0.
        mix.inputs[1].default_value = .5
        for i in (3,4):
            step.inputs[i].default_value *= .48**.5


def _patina():
    """Bring up the ochre in used areas. Keep clean paint off the mask."""
    for name,rgb in (
            ('Seal',(1.32,1.02,.78)), ('Thumbed bedding',(1.34,1.,.75)),
            ('Rubbed ridge',(1.22,.98,.79)), ('Interlayer',(1.25,.98,.72)),
            ('Proud bead',(1.23,.95,.74)), ('Old cadmium',(1.15,.98,.77)),
            ('Bore',(1.24,.94,.76)), ('Slot',(1.18,.93,.71)),
            ('Satin aluminium',(1.09,.995,.90))):
        mat = bpy.data.materials.get('VISOR_'+name)
        if not mat:
            continue
        t = mat.node_tree
        c = t.nodes['Principled BSDF'].inputs['Base Color']
        if c.is_linked:
            mix = _nodes(t)('Straw','MixRGB',140,320,1.,c.links[0].from_socket,
                            (*rgb,1.),blend_type='MULTIPLY')
            t.links.new(mix.outputs[0],c)
        else:
            c.default_value = (*(v*g for v,g in zip(c.default_value,rgb)),1.)
    flange = bpy.data.materials.get('VISOR_Flange.white')
    if flange:
        for n in flange.node_tree.nodes:
            if n.type != 'MIX_RGB':
                continue
            pigment = n.inputs[2]
            if not pigment.is_linked and abs(pigment.default_value[0]-.079)<1e-5:
                pigment.default_value = (.13,.068,.035,1.)
                slip = n.inputs[0].links[0].from_node
                slip.inputs[1].default_value *= 1.39
    # Keep a trace of the old oxide stencils readable in the lee.
    for name in ('CHEEK_Faded','CHEEK_Oxide'):
        ink = bpy.data.materials.get(name)
        if ink:
            for n in ink.node_tree.nodes:
                if n.type == 'MAP_RANGE' and abs(n.inputs[1].default_value-.386)<.001:
                    n.inputs[1].default_value -= .033
                    n.inputs[4].default_value = .965
    mat = bpy.data.materials.get('BASE_SLIDER_white')
    if mat:
        for n in list(mat.node_tree.nodes):
            if n.label == 'Powder in the edges':
                n.inputs[2].default_value = (.18,.119,.074,1.)
                f = n.inputs[0]
                mix = _nodes(mat.node_tree)('Embedded dirt','Math',-590,370,
                      f.links[0].from_socket,1.45,operation='MULTIPLY')
                mat.node_tree.links.new(mix.outputs[0],f)
            if n.label == 'Break up the polish':
                n.inputs[1].default_value = .53
            if n.label == 'Film thickness':
                n.inputs[1].default_value = .088
        _weathering()


def _weathering():
    """Use the existing cylindrical soil, gloss and relief channels.

    Short runback from the port tap. Only two exposed flecks at the
    transverse joint. Let the droplets change the gloss most of all.
    """
    import numpy as np
    import region_slider_enamel as enamel
    im = bpy.data.images.get(enamel.DATA_NAME)
    if not im:
        return
    w,h = im.size
    pixels = np.empty((h,w,4),dtype='f')
    im.pixels.foreach_get(pixels.ravel())
    rng = np.random.default_rng(376071)
    def mark(station,arc,rx,ry,slant,amount):
        p = base.skin(station,arc)
        t = np.arctan2(p.y,p.z-enamel.AXIS)
        i = (station-enamel.LEFT)*w/enamel.WIDTH-.5
        j = (t/enamel.ANGLE+1.)*h*.5-.5
        a = max(0,int(i-2.6*rx))
        b = min(w,int(i+2.6*rx)+1)
        q = 2.6*(ry+abs(slant)*rx)
        c,d = max(0,int(j-q)),min(h,int(j+q)+1)
        x = np.arange(a,b,dtype='f')[None,:]-i
        y = np.arange(c,d,dtype='f')[:,None]-j-slant*x
        under = pixels[c:d,a:b,:3]
        fleck = np.exp(-(x/rx)**2-(y/ry)**2)
        fleck *= rng.uniform(.47,1.53,fleck.shape)
        under += fleck[...,None]*np.asarray(amount,'f')
    for x,t,rx,ry in ((5.029,-.324,1.15,2.88),(5.025,-.317,.97,1.16)):
        mark(x,t,rx*1.18,ry,.28,(.83,.47,-.32))
        mark(x+.004,t,5.3,.82,.01,(.179,.16,.05))
    for _ in range(9):
        mark(rng.uniform(4.843,4.942),rng.normal(-.636,.006),
             rng.uniform(11,52),rng.uniform(.55,2.45),rng.normal(-.009,.011),
             (.125,.136,-.033))
    for _ in range(47):
        x,t = rng.uniform(4.65,5.01),rng.uniform(-.54,.25)
        r = rng.uniform(.56,1.39)
        mark(x,t,r*1.58,r,.2,(.264,.29,-.144))
        mark(x+.014,t,17.,.93,.006,(.046,.092,.014))
    np.clip(pixels,0.,1.,out=pixels)
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()


def _ocean():
    """Integrate the short crests. Open the deeper water into muted jade."""
    m = bpy.data.materials.get('SEA_EMIT_Atlantic and lower air')
    if not m:
        return
    t = m.node_tree
    water = t.nodes['SEA_Atlantic']
    t.nodes['SEA_Torn whitecaps'].inputs[2].default_value = (.094,.16,.21,1.)
    t.nodes['SEA_Broken skylight'].inputs[2].default_value = (.065,.137,.208,1.)
    t.nodes['SEA_Slivers on wind sea'].inputs[4].default_value = .53
    t.nodes['SEA_Chop limit'].inputs[3].default_value = .23
    t.nodes['SEA_Wind sea limit'].inputs[3].default_value = .77
    # The steeper view looks out from under the shadow of the high shelf.
    node = _nodes(t)
    inc = t.nodes['LOOK_Inclination'].outputs['Z']
    d = node('Steep view','MapRange',-880,770,inc,.41,.72,0.,1.,
             interpolation_type='SMOOTHERSTEP').outputs[0]
    col = water.inputs['Base Color']
    body = col.links[0].from_socket
    tint = node('Marine slope','MixRGB',-660,770,d,(.74,.80,.92,1.),
                (1.43,1.37,1.2,1.)).outputs[0]
    deep = node('Water column','MixRGB',-445,770,1.,body,tint,
                blend_type='MULTIPLY').outputs[0]
    t.links.new(deep,col)


def _last_return():
    """Let the starboard inner reflection follow the departing shelf.

    A little extra time across the last two beats puts the fine trailing
    edge at the bar line. Leave the physical shelf, port glass and both
    parts of the sky reflection on their original clock.
    """
    glass = bpy.data.materials.get('VISOR_EMIT_S_Triplex')
    if not glass or not glass.use_nodes:
        return
    tree = glass.node_tree
    anim = tree.animation_data
    phase = next((n for n in tree.nodes if n.label == 'Ice phase, C frames'), None)
    if not phase or not anim or not anim.action:
        return
    path = phase.outputs[0].path_from_id('default_value')
    lag = {43: .31, 49: 1.68, 53: 2.55, 57: 2.55, 70: .38}
    for curve in base.action_curves(anim.action, anim.action_slot):
        if curve.data_path != path:
            continue
        # Only retime the original VISOR cue if it is still present.
        keys = {k.co.x: k for k in curve.keyframe_points}
        if not lag.keys() <= keys.keys():
            return
        for frame, delay in lag.items():
            k = keys[frame]
            left, right = k.handle_left.copy(), k.handle_right.copy()
            k.co.x += delay
            k.handle_left = (left.x + delay, left.y)
            k.handle_right = (right.x + delay, right.y)
        curve.update()
        anim.action.update_tag()
        return


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _light(sc)
    _last_return()
    _ice()
    _glass()
    _patina()
    shot_s4_stencil.apply()
    _ocean()
    samples = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = samples
    # Both screens are opaque. Two specular returns are enough to see
    # the dark inner rail in the trim. Keep all the transparent ice paths.
    sc.cycles.glossy_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.max_bounces = 4
    sc.node_tree.nodes['FILM_lens_grain'].inputs[0].default_value = .74
    filmlook.motion_blur(sc)
    # The last of the rough air: arm, airframe and one bump, keyed from
    # seeded noise. Zero from frame 84, so the cut is the delivered one.
    shot_s4_air.apply(sc)
    sc.frame_set(sc.frame_current)
