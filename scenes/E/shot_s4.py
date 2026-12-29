"""S4 · To within a second. Track 001 through C2 without breaking the hold."""
from math import radians
import bpy
from mathutils import Vector
import filmlook

LENS = 38.
# World metres, bearing clockwise from true north, depression from level.
ENTRY = (-71.02, -42.46, 17.56, 40.06, 14.82)
HOLD = (-73.19, -43.08, 16.59, 40.59, 13.64)


def _track(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.lens = LENS
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.clip_end = max(1.2e6, data.clip_end)
    data.dof.focus_object = None
    data.dof.focus_distance = 56.
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', fstop=4.5)
    # Fall back very slightly. Let the blue clear the top of frame as
    # the gap to the aircraft opens. The nose and near wing hardly move.
    for frame in range(-4, 218, 2):
        t = (frame - 1) / 208.
        coast = 1. - (1. - min((frame - 1) / 167., 1.))**2.25
        q = .92*coast + .08*t
        x,y,z,az,down = (a + q*(b-a) for a,b in zip(ENTRY, HOLD))
        cam.location = x,y,z
        cam.rotation_euler = radians(90.-down), 0., radians(-az)
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
    for curve in cam.animation_data.action.fcurves:
        for pt in curve.keyframe_points:
            pt.interpolation = 'LINEAR'
        if curve.data_path == 'rotation_euler' and curve.array_index != 1:
            for scale, amplitude in ((41.,.0014),(10.,.00037)):
                m = curve.modifiers.new('NOISE')
                m.scale = scale
                m.strength = amplitude
                m.phase = 13.5 + curve.array_index*53 + scale
                m.depth = 1


# Scattered light in the dust follows the same bearing as the shared
# horizon. In this view the sightlines to the bright end fan out over
# the forward quadrant only. Keep the slit brilliant towards the nose.
AIRLIGHT = {
    'E_Air.rim': ((.11,.094,.126), (.85,.836,.789)),
    'LAND_EMIT_': ((.04,.146,.988), (1.12,1.115,1.09)),
    'LIFE_EMIT_': ((.53,.62,.9), (1.54,1.46,1.34)),
    'BANKS_EMIT_': ((.83,1.02,1.38), (2.48,2.21,1.864)),
}


def _passing_light(sock, curve):
    for f,x in curve:
        sock.default_value=x
        sock.keyframe_insert('default_value',frame=f)
    path=sock.path_from_id('default_value')
    for fc in sock.id_data.animation_data.action.fcurves:
        if fc.data_path==path:
            for k in fc.keyframe_points:
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


def _sky_light(mat, west, east):
    """Balance only the emitted airlight. Keep the unaltered sun filter,
    transfer through the dust, cloud shadows and albedos upstream.
    """
    tree = mat.node_tree
    lamps = [n for n in tree.nodes if n.type == 'EMISSION']
    if not lamps:
        return
    x,y = max(n.location.x for n in tree.nodes), max(n.location.y for n in tree.nodes)+1080
    def node(kind, name, i):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'S4_' + name
        n.location = x + 226*(i-6), y
        return n
    link = tree.links.new
    # Incoming points back to the viewer, hence negative X to the east.
    # The response is to world direction and holds in glossy rays too.
    ray = node('NewGeometry','Line of sight',0)
    sep = node('SeparateXYZ','East',1)
    link(ray.outputs['Incoming'],sep.inputs[0])
    mix = node('MapRange','Skylight direction',2)
    mix.interpolation_type = 'SMOOTHSTEP'
    link(sep.outputs['X'], mix.inputs[0])
    _passing_light(mix.inputs[1], ((-42,-.17),(1,-.22),(66,-.305),(125,-.41),
                                   (154,-.502),(178,-.54),(239,-.545)))
    _passing_light(mix.inputs[2], ((-42,-.86),(1,-.91),(60,-.97),(110,-1.),
                                   (163,-1.065),(235,-1.084)))
    tint = node('MixRGB','Light from the east',3)
    link(mix.outputs[0],tint.inputs[0])
    tint.inputs[1].default_value = (*west,1.)
    tint.inputs[2].default_value = (*east,1.)
    if mat.name.startswith('BANKS_EMIT_'):
        # Fold the cool tops back into the dusk, left before right.
        # Colour alone changes. Keep each bank's own baked optical depth.
        for slot, tint_rgb, keys in (
                (1, west, ((-12,1.46),(64,1.15),(124,.88),(166,.82),(226,.8))),
                (2, east, ((-12,1.84),(64,1.48),(124,1.16),(166,.89),(226,.84)))):
            _passing_light(tint.inputs[slot], [
                (f, (*(v*k for v in tint_rgb),1.)) for f,k in keys])
    for em in lamps:
        c = em.inputs['Color']
        if c.is_linked:
            adjust = node('VectorMath','Scatter',4)
            adjust.operation = 'MULTIPLY'
            link(c.links[0].from_socket,adjust.inputs[0])
            link(tint.outputs[0],adjust.inputs[1])
            link(adjust.outputs[0],c)
            y -= 350


def _light(scene):
    scene.view_settings.exposure -= .14
    trims = {'E_LAMP_Sun':.13, 'E_LAMP_Rim':-.38,
             'LOOK_Pale east':.88,
             'LOOK_Eastern shoulder':.34, 'LOOK_Forward rim':1.12}
    for name, ev in trims.items():
        lamp = bpy.data.lights.get(name)
        if lamp:
            lamp.exposure += ev
    for mat in bpy.data.materials:
        if mat.use_nodes:
            for prefix, balance in AIRLIGHT.items():
                if mat.name.startswith(prefix):
                    _sky_light(mat, *balance)


def _forward_scatter():
    # Separate diffuse and glossy energy of the existing eastern patch.
    # A single broad reflection used to run over the dark cheek lettering.
    # Keep the warm EV on enamel and feed both parts with the same action.
    east = bpy.data.objects.get('LOOK_Eastern shoulder')
    if not east or east.type != 'LIGHT' or east.data.type != 'AREA':
        return
    track = east.data.animation_data
    if not track or not track.action or not track.action_slot:
        return
    name = 'S4_Light in the haze'
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = east.data.size, east.data.size_y
    lamp.color = east.data.color
    lamp.cycles.max_bounces = 1
    lamp.animation_data_create()
    lamp.animation_data.action = track.action
    lamp.animation_data.action_slot = track.action_slot
    source = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(source)
    source.parent = east.parent
    source.location = east.location
    source.rotation_euler = east.rotation_euler
    source.light_linking.receiver_collection = east.light_linking.receiver_collection
    source.visible_volume_scatter = False
    source.visible_glossy = False
    lamp.exposure = east.data.exposure - .53
    east.data.exposure -= 1.70


def _ribbon(label, where, aim, dimensions, colour, receivers, curve,
            diffuse=False, drift=()):
    """Extended reflections of the bright air. Local aircraft coordinates."""
    things = [o for o in bpy.context.scene.objects if o.name.startswith(receivers)]
    jet = bpy.data.objects.get('E_001.F-WTSS')
    if not things or not jet:
        return
    name = 'S4_' + label
    group = bpy.data.collections.new(name+' receivers')
    for o in things:
        group.objects.link(o)
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = dimensions
    lamp.color = colour
    source = bpy.data.objects.new(name,lamp)
    bpy.context.scene.collection.objects.link(source)
    source.parent = jet
    for frame, pos in (drift or [(None, where)]):
        source.location = pos
        source.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat('-Z','Y').to_euler()
        if frame is not None:
            source.keyframe_insert('location', frame=frame)
            source.keyframe_insert('rotation_euler', frame=frame)
    source.light_linking.receiver_collection = group
    source.visible_volume_scatter = False
    source.visible_diffuse = diffuse
    lamp.cycles.max_bounces = 1
    for f, watts in curve:
        lamp.energy = watts
        lamp.keyframe_insert('energy',frame=f)
    for k in lamp.animation_data.action.fcurves[0].keyframe_points:
        k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


def _returns():
    # As light retreats east the centre of the blue reflection rolls in
    # over the starboard camber, out of the letters and up to the root.
    # The tip itself rides the existing flex cage.
    wing = ('E_001.Starboard.', 'TIP_Starboard_Cap', 'NEEDLE_Lid','NEEDLE_CowlLip')
    _ribbon('Blue shoulder', None, (35.,6.,-.5),
            (29.,1.38), (.57,.814,1.), wing,
            ((-24,856.),(12,794.),(100,553.),(157,348.),(178,302.),(240,259.)),
            drift=((-45,(32.5,-10.9,18.)), (0,(31.5,-11.2,18.)),
                   (70,(24.9,-17.8,18.)), (125,(16.5,-22.2,18.)),
                   (164,(10.9,-22.6,18.)), (240,(9.9,-22.6,18.))))
    aft = ('E_001.Starboard.OlympusPair','NEEDLE_Jetpipe','NEEDLE_Grille','NEEDLE_Discharge')
    _ribbon('Slit on the collars',(72.,24.,5.7),(46.,5.,-1.),
            (19.,1.65),(.52,.744,1.),aft,
            ((-36,8200.),(64,7940.),(149,6100.),(180,5600.),(233,5200.)), True)

    fin = ('E_001.Vertical.stabilizer','E_001.Fin.reg','NEEDLE_Fin','NEEDLE_Cap')
    _ribbon('Ice over the tail',(15.5,28.,3.9),(49.,0.,3.8),
            (26.,1.44),(.77,.84,1.),fin,
            ((-32,6400.),(51,5800.),(121,3980.),(170,2620.),(255,2540.)))

    flank = bpy.data.lights['S4_Ice over the tail']
    for frame, tint in ((-10,(1.,.68,.48)),(94,(1.,.715,.53)),(163,(.51,.77,1.)),(213,(.48,.73,1.))):
        flank.color = tint
        flank.keyframe_insert('color',frame=frame)


def _contact():
    # These five are tiny emissive reflections on the fittings. Lift
    # the narrowest ones to survive lens integration. Preserve every
    # builder key including the instant of extinction at each station.
    trims = {'Tail':1.32, 'Crown':1.35, 'Shoulder':1.62,
             'Visor':1.47, 'Probe':2.26}
    for mat in bpy.data.materials:
        if not mat.name.startswith('NEEDLE_EMIT_') or not mat.use_nodes:
            continue
        tree = mat.node_tree
        if not tree.animation_data or not tree.animation_data.action:
            continue
        for label, gain in trims.items():
            n = tree.nodes.get('Last light on '+label)
            if n is None:
                continue
            path = n.outputs[0].path_from_id('default_value')
            for fc in tree.animation_data.action.fcurves:
                if fc.data_path == path:
                    for point in fc.keyframe_points:
                        point.co.y *= gain
                    fc.update()


def _wing_end():
    """The last detachable outer panel catches light independently of the root.
    Preserve the original cap, optic, and the flex on both sides of the join.
    """
    import bmesh
    from math import sin, exp
    import base
    tip = bpy.data.objects.get('E_001.Starboard.Tip')
    if not tip or 'TIP_Film' not in tip.data.attributes:
        return
    # Separate on the physical joint. Keep the rolled tongue inboard on
    # the original anchor. Each face is used once, including the end wall.
    edge = 11.7246
    sheet = bpy.data.meshes.new('TIP_Starboard outer sheet')
    for m in tip.data.materials:
        sheet.materials.append(m)
    for mesh, outer in ((sheet, True), (tip.data, False)):
        bm = bmesh.new()
        bm.from_mesh(tip.data)
        discard = [p for p in bm.faces if (p.calc_center_median().y>edge) != outer]
        bmesh.ops.delete(bm, geom=discard, context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    panel = bpy.data.objects.new('TIP_Starboard_Cap', sheet)
    panel.parent = tip.parent
    bpy.data.collections['TIP'].objects.link(panel)
    if 'LOOK_Airframe' in bpy.data.collections:
        bpy.data.collections['LOOK_Airframe'].objects.link(panel)
    base.flex(panel)
    # A narrow strip of duller sealant around the removable cover, worn
    # streaks aft of the seat and a rubbed lip on the outboard radius.
    film = sheet.attributes['TIP_Film'].data
    polish = sheet.attributes['TIP_Clearcoat'].data
    for v in sheet.vertices:
        x, y, z = v.co
        u = x - base.LE(y)
        radius = max(0.,min(1.,(y-12.73)/.045))
        rear = min(1.,max(0.,u*4.))*exp(-u*.95)
        stain = exp(-((y-12.261-.018*u)/.107)**2) * rear
        stain *= .83+.26*sin(y*168.+.5*u)+.23*sin(y*53.)
        joint = exp(-((y-edge)/.016)**2)
        r,g,b,a = film[v.index].color
        gain = 1.-.195*joint-.255*stain
        film[v.index].color = (r*gain,g*gain,b*gain,a+.027*joint+.1*stain)
        polish[v.index].value *= 1.-.47*radius


def _weather():
    """Broken banks beyond the near drifting tufts, seen at grazing incidence."""
    import base
    from math import sin, cos
    # The S3 towers lie entirely west of the camera, including their
    # shadows. Skip the volume upload and the two distant storm meshes
    # in this north-east view. The low banks stay in the reflections.
    for name in ('TOWERS','DISTANT'):
        if name not in bpy.data.collections:
            continue
        for ob in bpy.data.collections[name].all_objects:
            ob.hide_render = True
    # Use the existing banks' baked optical columns, shear and erosion.
    # Entries give bearing, distance km, floor km, horizontal stretch and
    # vertical development. All drift and cast with the same moving land.
    runs = (
        (9, 19.8, 96., 3.68, 1.84, 1.62),
        (4, 27.9, 91., 3.84, 1.65, .83),
        (0, 33.5, 104., 3.60, 1.10, 1.20),
        (2, 30.1, 67., 3.20, 1.36, 1.36),
        (6, 27.5, 65., 3.23, .95, .96),
        (5, 46.4, 89., 3.61, 2.68, 1.03),
        (1, 50.3, 86., 3.12, 1.45, .90),
        (15, 65.3, 84., 3.24, 2.71, 1.65),
        (3, 67.8, 92., 3.07, 1.44, 1.0),
        (8, 51.6, 109., 3.24, 1.78, 1.18),
        (10, 19.6, 78., 3.34, 1.13, 1.02),
        (7, 14.0, 77., 3.26, 2.07, 1.22),
        (16, 25.6, 84., 3.43, .84, .75),
    )
    layers = bpy.data.collections.new('S4_Scattered banks')
    bpy.context.scene.collection.children.link(layers)
    for idx, az, distance, alt, stretch, lift in runs:
        src = bpy.data.objects.get('BANKS_%02d_Bank'%idx)
        if not src:
            continue
        ob = src.copy()
        layers.objects.link(ob)
        ob.name = 'S4_Bank_%02d'%idx
        a = radians(az)
        ob.location = base.geo(distance*1000*sin(a), distance*1000*cos(a), alt*1000)
        ob.scale = (stretch, 1., lift)
        # Only a small part of the distant cast survives through the dust.
        # The last casts disappear into the ambient low layer before C2.
        factor = min(1., 67./distance)**2
        for f, strength in ((0,.245),(81,.205),(130,.12),(166,.012),(214,.009)):
            ob.color[0] = factor*strength
            ob.keyframe_insert('color',index=0,frame=f)

    # Two high crests intrude on the copper strip. Keep clear sight through the cooler stripe above.
    for name, dz in [('Front_05',2660.), ('Front_07',2230.), ('Ice_06',1740.)]:
        ob = bpy.data.objects.get('RIM_'+name)
        if ob:
            ob.delta_location.z += dz
    if 'RIM_Transfer' in bpy.data.node_groups:
        stop = bpy.data.node_groups['RIM_Transfer'].nodes['Leave the cream open']
        stop.inputs[1].default_value = .016
        stop.inputs[2].default_value = .023
    # Return contrast to the sand and its broken haze in the distance.
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        if m.name.startswith('LAND_EMIT_'):
            for n in m.node_tree.nodes:
                if n.type != 'MAP_RANGE':
                    continue
                if n.label == 'Near reflection':
                    n.inputs[3].default_value = .72
                    n.inputs[4].default_value = .345
                if n.label == 'After the light':
                    n.inputs[3].default_value = .78
                if abs(n.inputs[3].default_value-.892)<.0001:
                    n.inputs[3].default_value = .709
                    n.inputs[4].default_value = 1.297
        if m.name.startswith('LIFE_EMIT_'):
            for n in m.node_tree.nodes:
                if n.label == 'Column scale':
                    n.outputs[0].default_value = 1.45
        if m.name == 'MOTION_EMIT_Ice':
            for n in m.node_tree.nodes:
                if n.label == 'Slant column':
                    n.inputs[3].default_value = .61
                    n.inputs[4].default_value = .116


def _hinge_paint():
    """Small leaks of lubricant from hinge knuckles, thinning downstream.
    Store their shape on the controls. Curvature, lighting and flex are live.
    """
    import numpy as np
    import surface
    mat = bpy.data.materials['E_001.white'].copy()
    mat.name = 'S4_Elevon enamel'
    rng = np.random.default_rng(376)
    # One map covers the three separate moving sheets. Texture coordinates
    # are in the local frame of the hinge pin, in metres.
    x = (np.arange(480,dtype='f')[None,:]+.5)*.005
    s = (np.arange(1800,dtype='f')[:,None]+.5)*.00675
    dirt = np.exp(-x/.104) * (.122+.068*np.sin(s*19.)+.048*np.cos(s*67.))
    satin = .075*np.exp(-x/.072) + .023*np.sin(s*5. + x*2.)
    nick = np.zeros_like(dirt)
    def smooth(t):
        a = np.clip(t,0.,1.)
        return a*a*(3.-2.*a)
    for k in (1.83, 2.42, 3.89, 7.22, 8.21, 9.43, 9.83, 11.337):
        for _ in range(5):
            v = k+rng.normal(0,.054) + x*rng.normal(.001,.003)
            width = rng.uniform(.006,.033)+x*.017
            length = rng.uniform(.125,1.06)
            streak = np.exp(-((s-v)/width)**2 - x/length)
            dirt += streak*rng.uniform(.08,.25)
            satin += streak*.047
    for k in (4.19, 7.01, 9.6, 11.705):
        d = np.abs(s-k)
        dirt += .082*np.exp(-d/.074)+.123*np.exp(-d/.021)
        nick += np.exp(-((d-.03)/.014)**2)*(.035+.013*np.cos(36.*x))
    # More heat on the inner edge next to each dark exhaust housing.
    for k in (4.17, 7.02):
        soot = np.exp(-np.abs(s-k)/.12) * smooth(x/1.95)
        dirt += .26*soot
        satin += .055*soot
    stain = np.clip(dirt,0.,.54)
    rgb = np.stack((.87-.74*stain+nick, .877-.81*stain+nick,
                    .878-.87*stain+nick, np.clip(satin+.089,0.,.4)),axis=2)
    img = bpy.data.images.new('S4_Hinge wear',width=480,height=1800,alpha=True)
    img.colorspace_settings.name = 'Non-Color'
    img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set(rgb.astype('f').ravel())
    img.update()
    img.pack()
    g = surface._Layer(mat, 'Elevon finish')
    coords = g.make('TexCoord',0).outputs['Object']
    uv = g.vec('MULTIPLY',1,coords,(1/2.4,1/12.15,0.))
    tex = g.make('TexImage',2,uv)
    tex.image = img
    tex.extension = 'EXTEND'
    g.put('Base Color',g.vec('MULTIPLY',3,g.coat('Base Color'),tex.outputs['Color']))
    g.put('Coat Roughness',g.mad(4,tex.outputs['Alpha'],.82,.011))
    g.put('Coat Weight',.47)
    g.commit()
    for i in range(1,4):
        ob = bpy.data.objects['E_001.Starboard.Elevon%d'%i]
        ob.data.materials[0] = mat


def _paint():
    """Bring existing sheet changes, air-flow streaks and polish through the lens."""
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith('NEEDLE_EMIT_'):
            continue
        for n in m.node_tree.nodes:
            if n.type == 'VALUE' and n.name == 'Sky wash':
                # Baked separately from the direct glints. This is the cool
                # rim of the air reflected in the linked petals and grilles.
                gain = 1.
                if 'Exhauststeel' in m.name: gain = 3.6
                if 'Exhaustscorch' in m.name: gain = 1.65
                if 'NickelReturns' in m.name: gain = 2.85
                if 'Cascade' in m.name: gain = 2.1
                if 'Ogive' in m.name: gain = 2.25
                if gain > 1:
                    path = n.outputs[0].path_from_id('default_value')
                    for fc in m.node_tree.animation_data.action.fcurves:
                        if fc.data_path == path:
                            for pt in fc.keyframe_points:
                                pt.co.y *= gain
                            fc.update()
            if not n.parent or not n.parent.name.startswith('Finish |'):
                continue
            if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD':
                a, b = n.inputs[1:3]
                if a.is_linked:
                    continue
                value = round(a.default_value,3)
                if value in (.79, .46, .26):
                    a.default_value *= { .79:1.8, .46:1.42, .26:1.8 }[value]
                if value == .2 and abs(b.default_value + .10039)<.001:
                    a.default_value *= 1.62
                    b.default_value *= 1.62
            if n.type == 'VECT_MATH' and n.operation == 'SCALE':
                scale = n.inputs[3]
                if not scale.is_linked and abs(scale.default_value-1./3.)<.0001:
                    scale.default_value = .56
            if n.type == 'MAP_RANGE' and abs(n.inputs[3].default_value-.945)<.001:
                n.inputs[3].default_value = .873
                n.inputs[4].default_value = 1.068
    # Let small changes of slope at the sheet joins interrupt the long
    # reflection. Sample the packed panel map already used for the tint.
    import surface
    m = bpy.data.materials.get('NEEDLE_EMIT_Ogive')
    if not m:
        return
    offset = next((n for n in m.node_tree.nodes if n.type == 'VECT_MATH' and n.parent and
                  n.operation == 'SUBTRACT' and n.inputs[0].is_linked and
                  n.inputs[0].links[0].from_node.type == 'TEX_IMAGE'), None)
    if not offset:
        return
    g = surface._Layer(m, 'Uneven polish')
    error = g.vec('MULTIPLY',1,offset.outputs[0],(.035,.043,0.))
    slant = g.vec('ADD',2,g.coat('Coat Normal'),error)
    g.put('Coat Normal',g.make('VectorMath',3,slant,op='NORMALIZE').outputs[0])
    g.commit()
    for i in range(1,4):
        ob = bpy.data.objects.get('E_001.Starboard.Elevon%d'%i)
        if ob:
            bevel = ob.modifiers.new('Rolled trailing sheet','BEVEL')
            bevel.width = .003
            bevel.segments = 3
            bevel.angle_limit = radians(38.)
            bevel.harden_normals = False
            ob.modifiers.move(len(ob.modifiers)-1, 0)


def _slit(scene):
    """Direct the existing western slit along the far shoulder of the aircraft."""
    o = bpy.data.objects.get('LOOK_Western slit')
    if not o:
        return
    group = bpy.data.collections.new('S4_Skylight on crown')
    for ob in scene.objects:
        if ob.name.startswith(('E_001.Monocoque', 'E_001.Vertical.stabilizer',
                               'NEEDLE_Fin', 'NEEDLE_Dorsal', 'NEEDLE_Cap')):
            group.objects.link(ob)
    o.light_linking.receiver_collection = group
    o.location = (20., -36., 7.35)
    o.rotation_euler = Vector((26.,36.,-6.35)).to_track_quat('-Z','Y').to_euler()
    for f, x in ((-5,20.),(87,14.),(145,5.),(179,-2.),(229,-3.)):
        o.location.x = x
        o.keyframe_insert('location',frame=f)
    lamp = o.data
    lamp.animation_data_clear()
    lamp.size, lamp.size_y = 39., 3.17
    lamp.color = (1.,.50,.225)
    for f,watts in ((-12,18400.),(52,14950.),(107,10200.),(149,3550.),(174,410.),(218,355.)):
        lamp.energy = watts
        lamp.keyframe_insert('energy',frame=f)
    # Modest recovery of detail in the blue fill after the key has left.
    b = bpy.data.lights['LOOK_Blue shelf']
    for f,ev in ((-15,-.47),(105,-.28),(145,.19),(172,.83),(225,.83)):
        b.exposure = ev
        b.keyframe_insert('exposure',frame=f)


def _position_lights(scene):
    # The brightest pinpoints carry a small soft shoulder on the emulsion.
    if not scene.use_nodes or 'FILM_lens_halation' not in scene.node_tree.nodes:
        return
    glow = scene.node_tree.nodes['FILM_lens_halation']
    glow.inputs['Threshold'].default_value = 2.15
    glow.inputs['Strength'].default_value = .52
    glow.inputs['Tint'].default_value = (1.,.77,.57,1.)
    glow.inputs['Size'].default_value = .31
    for suffix, gain in (('greenlight',3.9), ('whitelight',3.2)):
        lampmat = bpy.data.materials['E_001.'+suffix]
        p = next(n for n in lampmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        c = p.inputs['Emission Color']
        c.default_value = (*(gain*x for x in c.default_value[:3]),1.)
    # The coloured light scatters inside the pressed glass around the
    # green filament, keeping the same switch-on and rise as the core.
    if 'TIP_Starboard_PressedGlass' not in bpy.data.materials:
        return
    t = bpy.data.materials['TIP_Starboard_PressedGlass'].node_tree
    output = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
    glow = t.nodes.new('ShaderNodeEmission')
    glow.location = 380,-300
    glow.inputs[0].default_value = (.018,1.,.402,1.)
    _passing_light(glow.inputs[1], ((169,0.), (170,.092),(172,.49),(174,.79)))
    add = t.nodes.new('ShaderNodeAddShader')
    add.location = 650,0
    t.links.new(output.inputs[0].links[0].from_socket, add.inputs[0])
    t.links.new(glow.outputs[0],add.inputs[1])
    t.links.new(add.outputs[0],output.inputs[0])
    output.location.x = 880


def apply():
    scene = bpy.context.scene
    _track(scene)
    _wing_end()
    _weather()
    _paint()
    _hinge_paint()
    _light(scene)
    _forward_scatter()
    _returns()
    _contact()
    _slit(scene)
    _position_lights(scene)
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.022)
    scene.cycles.samples = cap
    scene.cycles.adaptive_min_samples = 24
    filmlook.motion_blur(scene)
    # The four exits burn at cruise, and the air moves the camera
    # ship and 001 on separate courses (delta transforms; the keyed track,
    # the lens, the focus and the shutter above stay as delivered).
    import shot_s4_flame, shot_s4_air
    shot_s4_flame.build(scene)
    shot_s4_air.apply(scene)
    scene.frame_set(scene.frame_current)
