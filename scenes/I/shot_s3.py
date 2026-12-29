"""All ten — film I, 75–76. One long lens moving with the port bow."""
from math import sin, cos, tau, exp
from random import Random
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import base
import filmlook
import sky
from camera_s3 import _bearing


LENS = 131.5
STOP = 5.6
HEIGHT = 4.02


def _ride(f):
    """Small differential between the camera vehicle and the tracking frame."""
    t = (f-1.) / (base.FRAMES['S3']-1.)
    lift = .25*t + .75*base.smooth((f+6)/90.)
    return Vector((-73.71+.19*t, -150.39-1.91*t, HEIGHT+.71*lift))


def _pose(f):
    """Let the nose fall most of the way while taking a little up on the head."""
    F = base.OFFSET['S3'] + f
    t = (f-1.) / (base.FRAMES['S3']-1.)
    eye = _ride(f)
    # Sight on the point where the bow *will* be once loaded.
    # Its height stays fixed, so pitch is visible against the trees.
    rest = base.NOSE_LOADED
    pt = base.air(rest, *base.TIP) + base.rw(base.drift(F)-base.drift(rest), 0., 0.)
    u = .257 - .027*(.62*t + .38*base.smooth((f+7)/103.))
    # Lead the pitch a little. Let the head take the first part of
    # the fall and settle over the last part of the strut stroke.
    v = .556 - .045*base.smooth((f+4)/37.) + .040*base.smooth((f-31)/34.)
    # The two small, asynchronous corrections of a very long, damped head.
    u += .00042*sin(.116*f) + .00019*sin(.202*f+.5)
    v += .00054*cos(.15*f+.64) + .00032*sin(.267*f+.3)
    rot = _bearing(eye, pt, (u,v), LENS)
    return eye, rot, base.air(F, 19., -.65, .0)


def apply():
    sc = bpy.context.scene
    cam = sc.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.sensor_fit, data.sensor_width, data.lens = 'HORIZONTAL', 36., LENS
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    for f in range(0, base.FRAMES['S3']+2):
        pos, angles, focus = _pose(f)
        cam.location = pos
        cam.rotation_euler = angles
        forward = cam.rotation_euler.to_matrix() @ Vector((0., 0., -1.))
        data.dof.focus_distance = (focus-pos).dot(forward)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
    for obj in (cam,data):
        for fc in obj.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    sc.frame_set(sc.frame_current)
    filmlook.dof(cam, 'wide', fstop=STOP)
    limit = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.036)
    sc.cycles.samples = limit
    sc.cycles.transparent_max_bounces = 28
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.cycles.max_bounces = 4
    sc.cycles.adaptive_min_samples = 24
    filmlook.motion_blur(sc, shutter=.325)
    _rolling_rubber()
    _contact()
    _finish_pods()
    _wash()
    _wake(sc)
    _light(sc)
    _air(sc)


def _sections(src, nose):
    """Separate the rigid dish from a worn, deforming WHEELS casing.

    Use the same section, dust coordinates and flex weights as in the
    close view. At this distance the crown is just 100 pixels across.
    Sample it more often in time and less often around its circumference.
    """
    hub = src.copy()
    hub.name = 'WHEELS_Dish.' + ('N' if nose else 'M')
    bm = bmesh.new()
    bm.from_mesh(hub)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 0],
                     context='FACES')
    bm.to_mesh(hub)
    bm.free()
    hub.update()

    # Turn a run-in profile. The scuffed corners have rolled over into
    # the four channels, the crown radius and the bead are untouched.
    n, rings = 112, 73
    stride = src.polygons[0].vertices[1]
    section = [src.vertices[k*stride].co.xy for k in range(rings)]
    radius = section[36].x
    worn = {2:.001, 3:.0062, 4:.0063, 5:.0015,
            9:.006, 10:.013, 11:.0135, 12:.0085}
    points, faces = [], []
    for i, (r, y) in enumerate(section):
        k = abs(i-36)
        if k in worn:
            r = radius*(1-worn[k])
        for j in range(n):
            a = tau*j/n
            # Slight runout along the wear bands, fading before the sidewall.
            wander = radius*(.0067*sin(2*a+.23)+.0024*sin(5*a)) * base.smooth((16-k)/4.)
            points.append((r*cos(a), y+wander, r*sin(a)))
            lo, hi = i*n, (i+1)%rings*n
            nxt = (j+1)%n
            faces.append((lo+j,hi+j,hi+nxt,lo+nxt))
    tyre = bpy.data.meshes.new('WHEELS_Rolling section.' + ('N' if nose else 'M'))
    tyre.from_pydata(points, [], faces)
    tyre.update()
    tyre.polygons.foreach_set('use_smooth', np.ones(len(faces),dtype=bool))
    tyre.materials.append(src.materials[0])
    uv_name = 'WHEELS_TyreUV'
    v = np.array([src.uv_layers[uv_name].data[i*stride*4].uv.y for i in range(rings)])
    uv = np.empty((rings,n,4,2),np.float32)
    uv[:,:,:,0] = (np.arange(n)[:,None]+[0,0,1,1])/n
    uv[:,:,0,1] = uv[:,:,3,1] = v[:,None]
    uv[:,:,1,1] = uv[:,:,2,1] = np.roll(v,-1)[:,None]
    tyre.uv_layers.new(name=uv_name).data.foreach_set('uv',uv.ravel())
    for attr in src.attributes:
        if attr.name.startswith('WHEELS_') and attr.domain=='POINT' and attr.data_type=='FLOAT':
            val = np.array([attr.data[i*stride].value for i in range(rings)],np.float32)
            tyre.attributes.new(attr.name,'FLOAT','POINT').data.foreach_set('value',np.repeat(val,n))
    return hub, tyre


def _rolling_rubber():
    coll = bpy.data.collections.get('WHEELS')
    if not coll:
        return
    sections = {}
    for src in list(bpy.context.scene.objects):
        if not src.name.startswith('I001.Tyre.'):
            continue
        kind = src.data.name
        # The starboard inboard pair already have separate machined hubs.
        if kind not in ('WHEELS_Main.Section','WHEELS_Twin.Section'):
            continue
        nose = kind == 'WHEELS_Twin.Section'
        if kind not in sections:
            sections[kind] = _sections(src.data, nose)
        hub, rubber = sections[kind]
        obj = src.copy()
        obj.name = 'WHEELS_' + src.parent.name.split('Wheel.')[-1] + '.Casing'
        coll.objects.link(obj)
        for c in src.users_collection:
            if c.name.startswith('LOOK_'):
                c.objects.link(obj)
        obj.data = rubber
        obj.material_slots[0].link = 'OBJECT'
        obj.material_slots[0].material = src.material_slots[0].material
        obj.cycles.motion_steps = 4
        src.data = hub
        # No elastic modifiers on the metal centre. Both parts inherit
        # the same axle speed, including the 5.3 frame spin-up of the twins.
        for mod in list(src.modifiers):
            if mod.name in ('I001.Footprint','WHEELS_Carcass'):
                src.modifiers.remove(mod)


def _contact():
    """Occlusion of the last sliver of reflected sky beneath the twins."""
    mat = bpy.data.materials.new('S3_Nose contact')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    t = sky._T(nt,'S3_Contact_')
    p = t.new('ShaderNodeTexCoord').outputs['Object']
    x,y,z = t.sep(p)
    d = t.math('SUBTRACT',t.math('ABSOLUTE',y),.195)
    q = t.xyz(t.math('MULTIPLY',x,.94),t.math('MULTIPLY',d,2.08),0.)
    rr = t.vmath('DOT_PRODUCT',q,q)
    load = t.new('ShaderNodeObjectInfo').outputs['Alpha']
    mask = t.math('DIVIDE',t.ramp(rr,2.,12.,1.,0.),t.math('ADD',1.,rr))
    depth = t.math('MULTIPLY',load,mask)
    gain = t.math('MULTIPLY_ADD',depth,-.84,1.)
    trans = t.new('ShaderNodeBsdfTransparent')
    t.link(gain,trans.inputs[0])
    t.link(trans.outputs[0],t.new('ShaderNodeOutputMaterial').inputs['Surface'])
    mesh = bpy.data.meshes.new('S3_Contact')
    mesh.from_pydata([(-4,-2,0),(4,-2,0),(4,2,0),(-4,2,0)],[],[(0,1,2,3)])
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(mesh.name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
    ob.visible_volume_scatter = ob.visible_transmission = False
    ob.parent = base.level()
    ob.location.z = base.RUBBER_Z+.0012
    path, weight = [], []
    for f in range(base.FRAMES['S3']+2):
        F = f+base.OFFSET['S3']
        e = base.nose_extension(F)
        axle = base.air(F,base.NOSE_X,0.,-.9363-3.82-e)
        path.append((f,axle.dot(base.rw(1,0,0))))
        height = max(0.,axle.z-base.RN)
        weight.append((f,(.81+.19*(1-e/base.TRAVEL))/(1+(height/.19)**2)))
    base._keys(ob,'location',0,path,absolute=False)
    base._keys(ob,'color',3,weight,absolute=False)


def _wake(sc):
    """Thin, sunlit streaks of pavement dust entrained behind the trucks.

    The slip smoke itself is already two hundred metres aft of the camera.
    Share the wind pass's silt, but let this low sheet lag the wheel, then
    rise in the hot wake. No fresh burst on the last bar.
    """
    mesh = bpy.data.meshes.get('MOTION_Suspended silt')
    if not mesh:
        return
    # Stretch the fine strata with the flow. Leave the older, slower
    # plumes on the verge on their own scales and time base.
    mesh = mesh.copy()
    mesh.name = 'S3_Swept fines'
    air = mesh.materials[0].copy()
    air.name = 'S3_Loose dust'
    mesh.materials[0] = air
    for nd in air.node_tree.nodes:
        if nd.type == 'TEX_NOISE':
            warp = nd.inputs['Vector'].links[0].from_node
            warp.inputs[1].default_value = (2.28,2.31,3.67)
    rng = Random(2376)
    for side in (-1,1):
        birth = -18.+.9*side
        while birth < base.FRAMES['S3']:
            birth += rng.uniform(2.35,3.71)
            F0 = base.OFFSET['S3'] + birth
            x0 = -base.travel(F0)+.97
            y0 = side*base.HALF_TRACK+rng.uniform(-.24,.24)
            ob = bpy.data.objects.new('S3_Lifted dust',mesh)
            sc.collection.objects.link(ob)
            ob.parent = base.field()
            ob.display_type = 'WIRE'
            ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
            ob.visible_volume_scatter = False
            ob.rotation_euler.z = rng.uniform(-.055,.055)
            ob.rotation_euler.y = rng.uniform(-.139,-.051)
            ob.color = (.542,.438,.348,0.)
            height = rng.uniform(.90,1.68)
            strength = rng.uniform(.67,.95) * (1.-.36*base.smooth((birth-4)/58))
            phase = .91+.09*cos(.178*birth)
            keys = []
            for age in range(0,16):
                t = age/base.FPS
                drag = .128*(1.-exp(-t/.128))
                down = base.WIND[0]*t-44.*drag
                lift = height*phase*base.smooth(t/.42)
                origin = (x0+down, y0+base.WIND[1]*t+side*1.83*drag, .08+.91*lift)
                radii = (.67+45.*drag+9.5*t, .42+1.62*t, .24+lift*1.16+t*.425)
                fade = base.smooth(age/2.5)*base.smooth((14-age)/10.)
                keys.append((birth+age,origin,radii,strength*phase*fade))
            for k, prop in enumerate(('location','scale'),1):
                for axis in range(3):
                    base._keys(ob,prop,axis,[(a[0],a[k][axis]) for a in keys],absolute=False)
            base._keys(ob,'color',3,[(a[0],a[3]) for a in keys],absolute=False)
            for age,hidden in ((-2,True),(-1,False),(15,False),(16,True)):
                ob.hide_render = hidden
                ob.keyframe_insert(data_path='hide_render',frame=birth+age)


def _cowling(steel):
    """Heat-blued removable skins, burnished lower fold and joint line."""
    mat = bpy.data.materials.new('S3_' + ('Annealed' if steel else 'Hot skin'))
    mat.use_nodes = True
    nt = mat.node_tree
    p = nt.nodes['Principled BSDF']
    t = sky._T(nt,'S3_Cowl_')
    pos = t.new('ShaderNodeTexCoord').outputs['Object']
    x,y,z = t.sep(pos)
    flow = t.noise(t.vmath('MULTIPLY',pos,(.74,5.,9.)),1.,detail=3.5,rough=.61).outputs[0]
    fade = t.ramp(x,39.42,46.81,1.,.42)
    lower = t.ramp(z,-1.42,-2.11,.39,1.25)
    gain = t.math('MULTIPLY',t.math('MULTIPLY',lower,fade),t.ramp(flow,.26,.73,.64,1.35))
    # The cover returns along a narrow joint above the removable fairing.
    edge = t.math('ABSOLUTE',t.math('ADD',z,1.282))
    joint = t.ramp(edge,.003,.017,.07,1.)
    gain = t.math('MULTIPLY',gain,joint)
    cold = (.255,.268,.286) if steel else (.162,.149,.126)
    hot = (.105,.101,.122) if steel else (.068,.058,.066)
    colour = t.mix(t.ramp(x,42.5,46.86),cold,hot)
    t.link(t.vmath('SCALE',colour,scale=gain),p.inputs['Base Color'])
    t.link(t.ramp(flow,.32,.71,.51,.332),p.inputs['Roughness'])
    p.inputs['Metallic'].default_value = .66
    return mat


def _finish_pods():
    # The real inlets are rectangular with a blunt radius where the
    # cheek meets the sill. Keep the existing stepped steel rails.
    hot, cold = _cowling(False), _cowling(True)
    for side in ('Port','Starboard'):
        ob = base.part(side+'.OlympusPair')
        mesh = ob.data
        start = len(mesh.materials)
        mesh.materials.append(hot)
        mesh.materials.append(cold)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bevel = []
        for face in bm.faces:
            mid = face.calc_center_median()
            if 39.44 < mid.x < 46.87 and face.smooth:
                # Keep the original narrow dark gaps between panels.
                key = mesh.materials[face.material_index].name
                if key in ('I001.steel','I001.scorch'):
                    face.material_index = start+int(key=='I001.steel')
        for edge in bm.edges:
            if (edge.is_manifold and 35.03 <= edge.verts[0].co.x < 39.54
                    and edge.calc_length() > .42 and edge.calc_face_angle() > .8
                    and min(e.calc_length() for v in edge.verts for e in v.link_edges) > .035):
                bevel.append(edge)
        if bevel:
            bmesh.ops.bevel(bm,geom=bevel,offset=.014,segments=3,
                            profile=.5,clamp_overlap=True)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    # Let the light run across the pressed ramp faces and lose it in
    # the depth of the duct. The photographic wear maps remain in place.
    for name in ('ramp','clean_ramp','duct','lining','diffuser'):
        mat = bpy.data.materials.get('BAY_'+name)
        if not mat:
            continue
        nt = mat.node_tree
        p = nt.nodes.get('Principled BSDF')
        t = sky._T(nt,'S3_Ramp_')
        pos = t.new('ShaderNodeTexCoord').outputs['Object']
        x,y,z = t.sep(pos)
        flake = t.noise(t.vmath('MULTIPLY',pos,(1.5,7.,3.5)),1.,detail=3.).outputs[0]
        rough = p.inputs['Roughness']
        old = rough.links[0].from_socket
        t.link(t.math('ADD',old,t.ramp(flake,.29,.68,-.06,.06)),rough)
        col = p.inputs['Base Color']
        gain = t.math('MULTIPLY',t.ramp(x,35.55,37.65,1.28,.32),t.ramp(flake,.29,.73,.79,1.11))
        t.link(t.vmath('SCALE',col.links[0].from_socket,scale=gain),col)


def _wash():
    """A faint aft trail in the slipstream under the painted stripe.
    The cheek and the clean crown never pick up the belly colour."""
    body = base.part('Monocoque')
    mat = body.material_slots[0].material.copy()
    mat.name = 'S3_Flank'
    body.material_slots[0].link = 'OBJECT'
    body.material_slots[0].material = mat
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    t = sky._T(nt,'S3_Wash_')
    pos = t.new('ShaderNodeTexCoord').outputs['Object']
    x,y,z = t.sep(pos)
    joints = t.math('PINGPONG',t.math('SUBTRACT',x,12.38),1.6)
    stain = t.ramp(joints,.008,.127,1.,0.)
    n = t.noise(t.vmath('MULTIPLY',pos,(.49,6.,15.)),1.,detail=3.1,rough=.57).outputs[0]
    streaks = t.ramp(n,.29,.74,.018,.19)
    film = t.math('MULTIPLY_ADD',stain,.101,streaks)
    below = t.ramp(z,.196,-.46)
    tail = t.ramp(x,40.,49.,0.,.57)
    extent = t.math('MAXIMUM',below,t.math('MULTIPLY',tail,t.ramp(z,.9,.25)))
    extent = t.math('MULTIPLY',extent,t.ramp(x,12.3,15.8))
    blend = t.math('MULTIPLY',extent,film)
    colour = bsdf.inputs['Base Color']
    t.link(t.mix(blend,tuple(colour.default_value),(.134,.092,.065)),colour)
    rough = bsdf.inputs['Roughness']
    t.link(t.math('MULTIPLY_ADD',blend,.52,rough.links[0].from_socket),rough)


def _patch(sc, label, prefixes, pos, centre, dims, rgb, watts, diffuse):
    """Light link a patch of brighter sky to the surfaces catching it."""
    name = 'S3_' + label
    group = bpy.data.collections.new(name+'_receivers')
    for ob in sc.objects:
        if ob.type in ('MESH','CURVE') and ob.name.startswith(prefixes):
            group.objects.link(ob)
    if not group.objects:
        return
    data = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    ob.light_linking.receiver_collection = group
    ob.parent = base.level()
    ob.location = pos
    ob.rotation_euler = (Vector(centre)-ob.location).to_track_quat('-Z','Y').to_euler()
    data.shape = 'ELLIPSE'
    data.size, data.size_y = dims
    data.color, data.energy = rgb, watts
    data.diffuse_factor = diffuse
    data.volume_factor = data.transmission_factor = 0.
    data.cycles.max_bounces = 1
    return ob


def _light(sc):
    # Keep daylight at the selected bearing. Print the bright strip a
    # little denser, letting the silver carry the line of the aircraft.
    sc.view_settings.exposure -= .435
    for name, gain in (('Sun',1.46), ('Silver edge',4.85), ('Sky slot',1.14),
                       ('Underwing',.65), ('Port bounce',1.75), ('Cloud streak',2.08)):
        lamp = bpy.data.objects.get('LOOK_'+name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain

    # Near edge of the cloud break, high on the port side.
    _patch(sc, 'Cloud edge', ('I001.', 'NOSE_', 'BOGIE_', 'WHEELS_', 'BAY_'),
           (-51.,-29.,28.),(-24.,0.,5.),(31.,15.),(.69,.84,1.),1570.,1.)
    # A cold streak on the port sliding light as the machine pitches over.
    _patch(sc, 'Cloud in laminate', ('NOSE_SlidingLight', 'NOSE_AftLight', 'I001.Windows'),
           (31.,-35.,45.),(-32.,-1.,6.),(24.,4.5),(.66,.888,1.),174.,0.)
    # The leading edge catches the light through the gap. A glancing
    # reflection from farther up the strip keeps the tip clear of the trees.
    skin = ('I001.Port.Ogive','I001.Starboard.Ogive','I001.Port.Tip',
            'I001.Starboard.Tip','I001.Port.Elevon','I001.Starboard.Elevon')
    _patch(sc, 'Far silver', skin, (75.,24.,21.),(1.,-5.,4.),
           (43.,5.7),(1.,.94,.84),8300.,0.)
    # The bright runway ahead of the shadow returns light into the
    # intake ramps. Keep that patch at the same distance from the mains
    # as the camera vehicle falls behind. The throat remains dark.
    ducts = ('I001.Port.OlympusPair', 'I001.Starboard.OlympusPair') + tuple(
        'BAY_'+side+'_'+part for side in ('P','S')
        for part in ('Inlet','Throat','Ramp','Boundary','Cheek','ExtraAir','Fairing'))
    bounce = _patch(sc, 'Runway return', ducts, (-15.,-10.5,.66),(.5,-.7,3.33),
                    (17.,1.8),(1.,.863,.757),770.,1.)
    if bounce:
        for f in range(0, base.FRAMES['S3']+5, 4):
            bounce.location.x = -15. + base.drift(base.OFFSET['S3']+f)
            bounce.keyframe_insert('location', index=0, frame=f)
    # The high patch slides up the nested shield, glances off the
    # windscreen on the third beat and leaves the cheek title clear.
    _patch(sc, 'Enamel', ('I001.Monocoque','I001.Cheatline','NOSE_','I001.Nose.'),
           (-3.,6.,53.),(-33.,0.,5.),(11.8,2.8),(1.,.918,.819),3900.,0.)
    # The worn flakes on the centre stripe are only a few pixels deep.
    _patch(sc, 'Chalk', ('PAINT_Dash',), (-27.,4.,41.),(-26.,0.,.0),
           (66.,13.),(1.,.91,.8),5800.,1.)


def _air(sc):
    # Bright dust on the sunward side of the horizon. Keep the high
    # cloud on the shared track, but print more of its illuminated edges.
    n = sc.world.node_tree.nodes
    if n.get('LOOK_Air_049'):
        def air(i):
            return n['LOOK_Air_%03d'%i].inputs
        air(5)[6].default_value = (.082,.109,.154,1.)
        air(5)[7].default_value = (.95,.77,.55,1.)
        air(6)[6].default_value = (.030,.053,.119,1.)
        air(36)[6].default_value = (.453,.433,.409,1.)
        air(37)[6].default_value = (.047,.077,.129,1.)
        air(40)[1].default_value = .012
        air(40)[2].default_value = .105
        air(40)[4].default_value = .34
        air(44)[1].default_value = -.016
        air(44)[2].default_value = .092
        air(46)[1].default_value = (11.8,11.8,19.3)
        air(47)['Detail'].default_value = 4.2
        air(47)['Roughness'].default_value = .59
        air(48)[1].default_value = .301
        air(48)[2].default_value = .562
        air(48)[3].default_value = .212
        air(49)[7].default_value = (.527,.479,.412,1.)
        air(51)[7].default_value = (.56,.737,.887,1.)
    haze = bpy.data.materials.get('FILM_haze_0')
    if haze and haze.use_nodes:
        for nd in haze.node_tree.nodes:
            if nd.type == 'EMISSION':
                nd.inputs[0].default_value = (.132,.163,.204,1.)
    # Retain the original grain size and time-varying pattern.
    grain = sc.node_tree.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .65
