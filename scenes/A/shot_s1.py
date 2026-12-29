"""S1 · The streamer. A level port-side rise along the drooped nose of 001.

Distances use the apron frame in base. All motion is stored at build time.
The source of the warm stripe is the hood at MAST, 7 m above the concrete.
"""
from math import asin, atan2, cos, pi, radians, sin, sqrt

import bpy
from mathutils import Vector
import numpy as np

import base
import filmlook
import look


LENS = 41.5
STOP = 3.35
SHUTTER = .40


def _sight(origin, coords, u, v):
    """Solve yaw and elevation for a point in the gate, with zero roll."""
    aim = (base.W(coords) - origin).normalized()
    x = (u - .5) * 36. / LENS
    y = (.5 - v) * 20.25 / LENS
    el = asin(aim.z * sqrt(1. + x*x / (1.+y*y))) - atan2(y, 1.)
    az = atan2(aim.y, aim.x) + atan2(x, cos(el) - y*sin(el))
    return Vector((cos(az)*cos(el), sin(az)*cos(el), sin(el)))


def _travel(f):
    # Integrate a smooth velocity pulse. Through the probe snap and the first
    # gust, ease back to a slow drift that continues into the following cut.
    def integral(a, b):
        t = max(0., min(1., (f-a)/(b-a)))
        return (b-a)*t*t*t*(1.-.5*t) + max(0., f-b)
    return integral(-1., 10.) - integral(21., 50.) + .033*f


def _curves(owner):
    anim = owner.animation_data
    return anim.action.layers[0].strips[0].channelbag(anim.action_slot).fcurves


def _camera(sc):
    cam = sc.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    d.type = 'PERSP'
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.shift_x = d.shift_y = 0.
    d.lens = LENS
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'medium', fstop=STOP)

    # Let the rise bring up a thread of runway under the red tails.
    # The probe slides from the left third to the margin without dipping into it.
    datum = (-1., 0., 3.67)
    for f in range(-1, 101):
        t = (_travel(f) - _travel(1)) / (_travel(98) - _travel(1))
        pos = (10.06 + 4.30*t, -9.60 - 1.89*t - .25*sin(t*pi), 2.17 + .47*t)
        cam.location = base.W(pos)
        view = _sight(cam.location, datum, .279 - .181*t, .712 + .055*t)
        cam.rotation_euler = view.to_track_quat('-Z', 'Y').to_euler()
        # Focus down the optical axis. By the downbeat the sharp zone
        # spans the near end of the word and the distant probe.
        d.dof.focus_distance = 13.93 - 2.10*t
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_euler', frame=f)
        d.keyframe_insert(data_path='dof.focus_distance', frame=f)

    drift = {0: (.00092, 27., 103.), 2: (.00071, 19., 73.)}
    for owner in (cam, d):
        for fc in _curves(owner):
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'
            if fc.data_path == 'rotation_euler' and fc.array_index in drift:
                # A little pressure on the geared head, no roll.
                sway = fc.modifiers.new('NOISE')
                sway.strength, sway.scale, sway.phase = drift[fc.array_index]
                sway.depth = 1
            fc.update()
    sc.frame_set(sc.frame_current)


def _source(name, kind, pos, target, watts, color):
    ld = bpy.data.lights.new('S1_' + name, kind)
    ld.energy, ld.color = watts, color
    ld.volume_factor = 0.
    ob = bpy.data.objects.new(ld.name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = base.W(pos)
    ob.rotation_euler = (base.W(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob


def _strip(name, pos, target, width, height, watts, color, roll=None, diffuse=1., receivers=()):
    ob = _source(name, 'AREA', pos, target, watts, color)
    ld = ob.data
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = width, height
    ld.diffuse_factor = diffuse
    if roll is not None:
        look._soft(ob, roll, broken=True)
    if receivers:
        look._receivers(ob, *receivers)


def _rake():
    # Core of the same 3000 K beam. Trim both lips across the long axis
    # to keep the label legible and the lower latches in blue shade.
    lamp = _source('Spill from hood', 'SPOT', base.MAST, (8.95, -1.16, 5.75),
                   141000., base.WORK_RGB)
    ld = lamp.data
    ld.spot_size = radians(2.29)
    ld.spot_blend = .95
    ld.shadow_soft_size = .46
    ld.specular_factor = .16
    emit = look._emission(ld)
    g = look._Graph(ld.node_tree)
    ray = g.node('NewGeometry').outputs['Incoming']
    z = g.dot(ray, base.W(-.0321, 0., 1.))
    fall = g.fade(g.m('ABSOLUTE', z), .021, .003, 0., 1.)
    g.tree.links.new(fall, emit.inputs['Strength'])
    g.layout()
    # The wind rocks the hood a degree on the telescopic mast. Its bright
    # inner beam finds the C as the dolly eases, then settles on the name.
    # Leave the broad spill and the filament itself steady.
    for f,x,power in ((-5,6.33,13000.),(32,6.68,15000.),(42,7.61,63000.),
                      (50,8.88,187000.),(58,9.32,231000.),(71,9.72,252000.),
                      (84,9.59,221000.),(102,9.31,203000.)):
        lamp.rotation_euler = (base.W(x,-1.16,5.74)-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.keyframe_insert(data_path='rotation_euler',frame=f)
        ld.energy = power
        ld.keyframe_insert(data_path='energy',frame=f)


def _light(sc):
    sc.view_settings.exposure = -.083
    for name, gain in (('RAMP_LAMP_Crown', .68), ('LOOK_Dust return', 4.7),
                       ('LOOK_East break', 1.27), ('LOOK_Terminal', .55),
                       ('LOOK_North high', .92)):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain
    _rake()
    # Broken reflections of high sky, terminal and Atlantic. These travel
    # across the glass and the enamel as the viewpoint changes.
    _strip('Ocean opening', (-.63, -.94, 18.), (7.12, -1., 5.6),
           8.8, 3.7, 59., (.49, .76, 1.), roll=1.31929, diffuse=.20)
    _strip('Inland return', (-9., -3., 9.55), (3.6, -.4, 4.5),
           10., 1.68, 405., (.92, .86, 1.), roll=.28, diffuse=.55)
    _strip('Shoulder', (-.33, 17.4, 15.92), (9.55, -.55, 6.19),
           11.85, 2.78, 1130., (.58, .82, 1.), roll=.13, diffuse=.035)
    _strip('Atlantic line', (-7.8, 5.17, 7.83), (-.4, 0., 3.70),
           4.7, .56, 675., (.63, .85, 1.), roll=-.05, diffuse=.23,
           receivers=('JET_A.Probe', 'NOSE_Pitot', 'NOSE_Static_ports',
                      'FLAGS_Boot', 'FLAGS_Radome', 'FLAGS_Double', 'FLAGS_Aft'))
    # Low copper sky shining through the cotton. Leave the stitched edges dark.
    _strip('Cotton backing', (-5., 5., 4.29), (2.9, -.52, 3.24),
           4., 2., 1560., (1., .49, .24), receivers=('FLAGS_', 'LIFE_Under_sill'))
    tender = bpy.data.objects.get('MOTION_Turning tender')
    if tender:
        tender.data.energy *= 1.3
    if sc.node_tree and sc.node_tree.nodes.get('FILM_lens_grain'):
        sc.node_tree.nodes['FILM_lens_grain'].inputs[0].default_value = .68


def _salt(sc):
    """A few loose knots of salt carried over the apron on our side of the jet.

    The gust at the sill arrives a little earlier. The downstream fragments
    here move through the bottom of the frame as the camera finds the name.
    Their trajectories turn independently within five small, shared eddies.
    """
    name = 'S1_Suspended salt'
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    make, link = tree.nodes.new, tree.links.new
    output = next(k for k in tree.nodes if k.type == 'OUTPUT_MATERIAL')
    p = next(k for k in tree.nodes if k.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.57, .72, .72, 1.)
    p.inputs['Roughness'].default_value = .45
    mix = make('ShaderNodeMixShader')
    mix.inputs[0].default_value = .41
    clear = make('ShaderNodeBsdfTransparent')
    link(clear.outputs[0], mix.inputs[1])
    link(p.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs[0])
    clear.location, mix.location, output.location = (0, 375), (470, 170), (710, 170)

    n = 401
    rng = np.random.default_rng(517)
    group = rng.choice(5, n, p=[.32, .19, .14, .24, .11])
    u = rng.normal(size=n)
    axis = rng.normal(size=(n, 3))
    t0 = rng.random(n)*2.*pi
    a0 = group*2.71 + .44*u
    x0 = 9.91 + np.take([-.16, 1.39, -2.9, -1.72, 2.98], group) + .41*u + .15*axis[:, 0]
    y0 = -5.45 + .26*axis[:, 1] + .69*np.cos(a0)
    z0 = 3.327 + .062*axis[:, 2] + .109*np.sin(a0)
    speed = 5.6 + .28*u + .85*axis[:, 0] + .4*axis[:, 1]
    radius = .0036 + .0087*rng.random(n)**3
    shape = np.array([[-1.5, 0., 0.], [.1, -.41, -.1], [-.3, .06, .59],
                      [.16, .51, .1], [.2, 0., -.49], [1.51, 0., 0.]])
    tri = np.asarray([(i, j+1, (j+1)%4+1) if i == 0 else (i, (j+1)%4+1, j+1)
                      for i in (0, 5) for j in range(4)])

    def coords(frame):
        # Rest poses outside the gust are invisible and need no spatial extent.
        # Keep a fully dispersed but zero-radius pose at 33 and 81 for blur.
        if frame < 33 or frame > 81:
            return np.tile((9.6, -5.45, 3.327), (n*6, 1))
        t = (frame - 57.)/base.FPS
        a = t0 + 8.2*t
        b = a0 + 6.75*t
        x = x0 + speed*t + .16*np.sin(b) + .074*np.sin(a)
        y = y0 + .017*speed*t + .17*np.cos(b) + .108*np.cos(a)
        z = z0 + .06*np.sin(a) + .115*np.cos(b-1.) + .07*t
        # Stop each invisible grain at the edge of the illuminated air,
        # keeping the bounds on the apron even after the gust passes.
        pos = np.stack((np.clip(x, 4.6, 14.6), y, z), 1)
        weight = np.clip((5.-abs(x-9.6))*.35, 0., 1.) * np.clip(1.58-abs(1.6*t), 0., 1.)
        size = radius * weight * (.83 + .34*np.sin(2.*a))
        return (pos[:, None, :] + size[:, None, None]*shape[None, :, :]).reshape(-1, 3)

    me = bpy.data.meshes.new(name)
    faces = (6*np.arange(n)[:, None, None] + tri).reshape(-1, 3)
    me.from_pydata(coords(31).tolist(), [], faces.tolist())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.rotation_euler = base.ROT
    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
    lamp = bpy.data.objects.get('LOOK_Dust return')
    if lamp and lamp.type == 'LIGHT' and lamp.light_linking.receiver_collection:
        lamp.light_linking.receiver_collection.objects.link(ob)
    for f in range(31, 84, 2):
        pose = ob.shape_key_add(name=name+' %03d' % f, from_mix=False)
        pose.interpolation = 'KEY_LINEAR'
        pose.data.foreach_set('co', np.asarray(coords(f), dtype=np.float32).ravel())
    keys = me.shape_keys
    keys.name = name+' drift'
    keys.use_relative = False
    for f, k in ((31, keys.key_blocks[0]), (83, keys.key_blocks[-1])):
        keys.eval_time = k.frame
        keys.keyframe_insert(data_path='eval_time', frame=f)
    for fc in _curves(keys):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _wind_streaks(sc):
    """A sheared veil in the trades. Integrate the thread and tufts into a
    small optical-depth map, laid on the inversion at 1010 m. A real drift
    down the runway, so the pointed ends climb a little as they approach.
    """
    import surface
    rng = np.random.default_rng(13673)
    w, h = 2100, 1200
    # Sample more finely towards the observer. Coordinates are in degrees
    # measured from the apron axes. No camera parenting or screen texture.
    x = np.linspace(0., 50., w, dtype='f')[None,:]
    y = np.linspace(8., 34., h, dtype='f')[:,None]
    def noise(dx, dy):
        return surface.flecks(rng,w,h,dx*w/50.,dy*h/26.)
    def feather(x):
        return surface.satin(x)
    tall = noise(7.8,3.2)
    lobes = noise(2.65,1.13)
    curl = .34*tall + .15*lobes + .075*noise(.98,.49) + .03*noise(.36,.21)
    # Slightly divergent fall-streaks. A second length of filament breaks
    # away, far below the thicker band. Don't connect to the canopy.
    t = y - .127*x + .003*(x-20.)**2 + curl
    high = (np.exp(-((t-19.)/1.32)**2) + .46*np.exp(-((t-21.35)/.76)**2))
    low = np.exp(-((t-13.7-.045*x)/1.32)**2)
    haze = .23*np.exp(-((t-18.7)/5.2)**2)
    tufts = .74 + .24*tall + .30*lobes + .22*noise(.72,.31)
    # Advect fine structure with the large eddies. Use noise in the local
    # cross-wind coordinate so the torn fibres run together round a bend.
    def silk(dx,dy):
        p = noise(dx,dy)
        yy = (t-y[0,0])*((h-1)/26.)
        i = np.clip(yy,0.,h-2.).astype(np.int32)
        j = np.arange(w)
        return p[i,j]+(p[i+1,j]-p[i,j])*np.clip(yy-i,0.,1.)
    thin = .48*silk(4.7,.62)+.31*silk(2.4,.29)+.18*silk(1.14,.14)
    thin += .13*silk(.61,.081)+.07*silk(.25,.04)+.05*noise(.056,.034)
    loft = np.maximum(.0,tufts+.56*thin)
    light = np.maximum(.0,.79+.64*thin)
    veil = (high+.96*low+haze)*light*loft
    veil *= feather(x/7.)*feather((48.-x)/23.)*feather((y-8.)/3.)*feather((34.-y)/6.)
    # Tangent lengths grow towards the dawn.
    col = np.minimum(1.,veil*.44)*(1.25-.52*feather((y-12.)/10.))
    tex = surface.image_data('Trade filaments',(col,))
    na, ne, height = 65, 60, 1010.
    us, vs = np.meshgrid(np.linspace(0.,1.,na), np.linspace(0.,1.,ne))
    az = np.radians(163.-50.*us)
    r = height / np.tan(np.radians(8.+26.*vs))
    pts = np.stack((np.cos(az)*r,np.sin(az)*r,np.zeros_like(r)),axis=-1)
    ix = (np.arange(ne-1)[:,None]*na+np.arange(na-1)).ravel()
    faces = np.stack((ix,ix+1,ix+1+na,ix+na),axis=-1)
    name = 'S1_Atlantic shreds'
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.reshape(-1,3).tolist(),[],faces.tolist())
    uv = me.uv_layers.new(name='Inversion')
    st = np.stack((us,vs),axis=-1).astype('f').reshape(-1,2)
    uv.data.foreach_set('uv',st[faces].ravel())
    ob = bpy.data.objects.new(name,me)
    sc.collection.objects.link(ob)
    ob.rotation_euler = base.ROT
    ob.visible_diffuse = ob.visible_transmission = False
    ob.visible_shadow = ob.visible_volume_scatter = False
    for f in (-8, 223):
        drift = (f-1)*base.WIND_SPEED/base.FPS
        ob.location = base.W(drift*base.WIND[0],drift*base.WIND[1],height)
        ob.keyframe_insert(data_path='location',frame=f)
    for fc in _curves(ob):
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
    mat = bpy.data.materials.new(name)
    me.materials.append(mat)
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    tree.nodes.clear()
    g = look._Graph(tree)
    data = g.node('TexImage',image=tex,extension='EXTEND')
    density = g.node('SeparateColor',data.outputs[0]).outputs[0]
    beam = g.node('Emission',(.052,.036,.038,1.),density)
    through = g.node('BsdfTransparent')
    veil = g.node('AddShader',through.outputs[0],beam.outputs[0])
    out = g.node('OutputMaterial',veil.outputs[0])
    for n,xy in zip((data,density.node,beam,through,veil,out),
                    ((-930,0),(-610,0),(-360,0),(-360,185),(-116,125),(85,125))):
        n.location = xy


def _tapes():
    """Re-cut the free lengths of the five tapes, retaining the builder's
    eyelets, loaded seam, independent wind clocks and little frayed ends."""
    import region_flags as flags
    for j, tag in enumerate(flags.LABELS):
        ob = bpy.data.objects.get('FLAGS_'+tag)
        if not ob:
            continue
        keys = ob.data.shape_keys
        f = np.arange(flags.FIRST_POSE,flags.LAST_POSE+1,dtype=float)[:,None]
        u = np.linspace(0.,1.,flags.ROWS[j]+1)[None,:]
        grid, _, d, v, b = flags.cut_tape(j,f,u)
        centre = grid[:,:,10,:].copy()
        # Keep the first inch under the binding. New cloth fans out from
        # the web. Integrate the longer free section at a constant length.
        free = flags.ease((u-.034)/.13)
        width = 1.+(.42,.23,.19,.19,.25)[j]*free
        length = 1.+(.285,.156,.157,.157,.15)[j]*free
        delta = np.diff(centre,axis=1)*length[:,1:,None]
        # A turn in the gust takes a few frames to travel from clip to tip.
        # Rotate tangents, not positions, so the weave cannot stretch.
        p = f-4.2*u-2.82*j
        angle = free*(.126*np.sin(.283*p+j*1.57)+.083*np.sin(.631*p-3.82*u+j))
        if j == 0:
            angle -= .14*flags.pulse(f,29.,2.5)*free
        else:
            angle += .042*free
        def turn(a,r):
            cs,sn = np.cos(r),np.sin(r)
            return np.stack((cs*a[...,0]+sn*a[...,2],a[...,1],
                             cs*a[...,2]-sn*a[...,0]),axis=-1)
        path = centre.copy()
        path[:,1:] = centre[:,:1]+np.cumsum(turn(delta,angle[:,1:]),axis=1)
        grid = path[:,:,None,:]+turn((grid-centre[:,:,None,:])*width[...,None,None],
                                     angle[...,None])
        d,v,b = [turn(unit,angle) for unit in (d,v,b)]
        pieces = [grid.reshape(len(f),-1,3)]
        for _, thread in flags.loose_threads(j,grid,d,v,b,f):
            pieces.append(thread.reshape(len(f),-1,3))
        samples = np.concatenate(pieces,axis=1).astype('f')
        for key,pose in zip(keys.key_blocks,samples):
            key.data.foreach_set('co',pose.ravel())
        ob.data.vertices.foreach_set('co',samples[0].ravel())
        ob.data.update()
        mat = ob.data.materials[0]
        tree = mat.node_tree
        bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        color = bs.inputs['Base Color']
        amount = 1.25 if j==0 else 1.12
        mult = look._Graph(tree).mix('MULTIPLY',1.,color.links[0].from_socket,
                                     (amount,1.04,1.,1.))
        mult.node.location = (-160,870)
        tree.links.new(mult,color)


def _dispersal(sc):
    """The far edge of the military hardstand continues north, beyond the
    strip. Use the same corrugated shed, silver transport and barrel vault
    seen from much farther aft in S2. Small hoods are self-lit only.
    """
    def repeat(which, label, pos, yaw=0., scale=(1.,1.,1.)):
        src = bpy.data.objects.get('FIELD_'+which)
        if not src:
            return
        ob = bpy.data.objects.new('S1_'+label,src.data)
        ob.parent = src.parent
        sc.collection.objects.link(ob)
        ob.location = pos
        ob.rotation_euler.z = radians(yaw)
        ob.scale = scale
        return ob

    if not bpy.data.objects.get('FIELD_Hangar'):
        return
    repeat('Hangar','North dispersal',(-216.,485.,-.22),-2.8,(.88,.90,.91))
    repeat('Tin','Workshops',(-277.,457.,-.16),2.,(1.04,1.,.97))
    repeat('Tin','Stores',(-442.,398.,-.07),18.,(.91,.82,.78))
    repeat('Piston0','In reserve',(-122.,392.,-.19),-14.)
    repeat('Piston1','Behind stores',(-362.,370.,-.14),121.)
    repeat('FlightSteps','Ladder',(-132.,388.,.02),-67.)
    repeat('Tractor','Yard tractor',(-145.,390.,.02),23.)
    repeat('RunwayEdge','North runway bulbs',(-720.,0.,0.))
    # A radio mast, a few field luminaires and low scrub beyond the runway.
    import region_field as field
    root = bpy.data.objects['FIELD_Apron']
    mats = {k:bpy.data.materials['FIELD_'+k] for k in
            ('Truss','Zinc','Pole','Saltbush','Stem','Broom')}
    for label,col,power in [('Tungsten',(1.,.315,.064,1.),19.),
                            ('Mercury',(.29,1.,.86,1.),12.),
                            ('Red',(1.,.025,.008,1.),6.)]:
        mat = bpy.data.materials.new('S1_'+label)
        mat.use_nodes = True
        mat.cycles.emission_sampling = 'NONE'
        bs = mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Emission Color'].default_value = col
        bs.inputs['Emission Strength'].default_value = power
        mats[label] = mat
    batch = field.Batch((sc.collection,root,mats),'S1_North verge')
    for x,y,h,glass in ((-222.,388.,8.4,'Tungsten'),(-545.,368.,6.36,'Tungsten'),
                        (-113.,429.,8.45,'Mercury'),(-315.,399.,4.55,'Tungsten')):
        batch.rod((x,y,-.22),(x,y,h),.285,'Pole',.115,8)
        batch.rod((x,y,h),(x+.66,y-.76,h+.22),.117,'Zinc',n=6)
        batch.box((x+.66,y-.76,h+.27),(.76,.61,.19),'Truss')
        batch.box((x+.66,y-.76,h+.054),(.64,.512,.236),glass)
    x,y = -301.,431.
    batch.rod((x,y,-.42),(x,y,10.86),.29,'Pole',.14,n=8)
    batch.rod((x,y,10.86),(x,y,14.4),.106,'Zinc',n=7)
    batch.rod((x,y,10.86),(x,y,11.24),.291,'Red',n=8)
    for z in (7.36,9.94,12.1):
        batch.rod((x-1.99,y,z),(x+1.99,y,z),.09,'Truss',n=6)
    # Short stretches of irregular low scrub beyond the runway verge.
    rng = np.random.default_rng(921)
    for x,y,s,n in [(-530,354,12,41),(-422,375,9,29),(-313,341,28,75),
                    (-251,337,8,25),(-62,334,17,44),(-60,350,8,21)]:
        for i in range(n):
            p,q = x+rng.normal()*s,y+rng.normal()*6
            r = rng.uniform(.23,1.04)
            batch.rod((p,q,-.43),(p+rng.uniform(-.6,.6),q,.09+r*rng.uniform(.28,1.24)),
                      r*2.,rng.choice(('Saltbush','Stem','Broom')),r*rng.uniform(.17,.72),6)
    batch.build().name = 'S1_Outside the strip'


def _enamel():
    """Resolve the rubbed sheet texture at S1 distances. Use the packed
    spray and rain atlas. Bypass the subpixel roof and cloth contact maps
    for this shot. The nearest point of enamel is over eight metres away.
    """
    import shared
    ob = bpy.data.objects.get('JET_A.Monocoque')
    if not ob:
        return
    m = ob.data.materials[0]
    tree = m.node_tree
    data = next((n for n in tree.nodes if n.label=='Finish · Pressure skin'),None)
    if not data:
        return
    bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    g = look._Graph(tree)
    previous = set(tree.nodes)
    tone,wear,profile = g.node('SeparateColor',data.outputs[0]).outputs[:3]
    # Emphasise the mottling and slight variation in enamel tone at each
    # frame. A little of the green-grey concrete in the reflection below.
    value = g.m('MULTIPLY_ADD',tone,1.03,.485)
    normal = g.node('NewGeometry').outputs['Normal']
    low = g.fade(g.dot(normal,(0.,0.,1.)),-.43,-.85)
    base_tint = g.mix('MIX',low,shared._linear(shared.ENAMEL),(.719,.87,.823,1.))
    color = g.mix('MULTIPLY',1.,base_tint,value)
    rough = g.m('MAXIMUM',.282,g.m('MULTIPLY_ADD',wear,.236,.181))
    coat = g.m('MAXIMUM',.111,g.m('MULTIPLY_ADD',wear,.313,.018))
    link = tree.links.new
    sheet = next((n for n in tree.nodes if n.label=='Sheet' and n.type=='BUMP'),None)
    bump = g.node('Bump',1.,.0016)
    link(profile,bump.inputs['Height'])
    if sheet:
        link(sheet.outputs[0],bump.inputs['Normal'])
    for name,source in [('Base Color',color),('Roughness',rough),('Coat Roughness',coat),
                        ('Normal',bump.outputs[0]),('Coat Normal',bump.outputs[0])]:
        link(source,bs.inputs[name])
    frame = tree.nodes.new('NodeFrame')
    frame.label = 'S1 · Pressure skin in the long reflection'
    frame.location = (-1810,12100)
    for n, xy in zip((n for n in tree.nodes if n not in previous and n!=frame),
                     ((0,0),(220,0),(0,510),(220,510),(450,510),(680,510),
                      (920,510),(450,0),(680,0),(450,-350),(680,-350),(930,-180))):
        n.parent = frame
        n.location = xy


def _air_and_blur(sc):
    # Deep, homogeneous salt towards the water. In this shot the distant
    # slab lies beyond the last work lights. Integrate the steady diffuse
    # sky term as absorption plus in-scattered radiance per metre.
    slab = bpy.data.objects.get('LOOK_Salt')
    if slab:
        mat = slab.data.materials[0]
        g = look._Graph(mat.node_tree)
        out = next(n for n in g.tree.nodes if n.type=='OUTPUT_MATERIAL')
        absorb = g.node('VolumeAbsorption',(.11,.096,.04,1.),.00216)
        fill = g.node('Emission',(.084,.077,.102,1.),.00202)
        pair = g.node('AddShader',absorb.outputs[0],fill.outputs[0])
        g.tree.links.new(pair.outputs[0],out.inputs['Volume'])
        mat.cycles.emission_sampling = 'NONE'
        absorb.location,fill.location,pair.location = (-615,240),(-615,-30),(-318,184)
    for ob in sc.objects:
        if ob.type=='MESH' and ob.name.startswith(('TOUCH_', 'CREW_', 'GEAR_', 'GLASS_')):
            # Outside the gate for this whole move. Keep animation and
            # reflections, but skip subframe deformation for the shutter.
            ob.cycles.use_deform_motion = False


def _paving():
    """At a depression of only three degrees, integrate out the small
    aggregate. Let the scoured sides of the real joints reflect the east.
    Two tyre passes have crossed the service road's faded edge line."""
    import region_apron as apron
    ob = bpy.data.objects.get('APRON_West hardstand')
    if not ob or not ob.data.attributes.get('APRON_Batch'):
        return
    q = apron.Shader('S1 distant concrete',(.256,.243,.218))
    x,y,_ = q.node('SeparateXYZ',q.xyz).outputs
    stone = q.photo('concrete_floor_worn_001','color',q.attr('Stone',True))
    batch = q.attr('Batch',True)
    fines = q.vec('MULTIPLY',stone,(2.64,2.39,2.34))
    tint = q.vec('MULTIPLY',batch,batch)
    col = q.vec('MULTIPLY',tint,q.mix(.50,fines,(.27,.26,.23,1.)))
    rubbed = q.noise(.86,2.4)
    # Tyres curve off the lane toward a stand, traversing several pours.
    across = q.add(y,-27.7)
    track = q.mad(q.mul(across,across),.028,q.add(x,21.47))
    dist = q.math('ABSOLUTE',q.add(q.math('ABSOLUTE',track),-1.086))
    tyres = q.mad(dist,-1.66,1.13,True)
    edge = q.attr('Edge')
    chalk = q.mad(q.math('ABSOLUTE',q.add(y,-44.63)),-14.,1.82,True)
    chalk = q.mul(chalk,q.mad(rubbed,3.45,-1.04,True))
    col = q.mix(chalk,col,(.85,.78,.59,1.))
    tone = q.mad(tyres,-.34,q.mad(rubbed,.52,.758))
    q.set('Base Color',q.vec('MULTIPLY',col,tone))
    r = q.mad(rubbed,.48,q.mad(batch,.67,-.288))
    r = q.mad(edge,-.226,q.mad(tyres,-.14,r))
    q.set('Roughness',q.math('MAXIMUM',.276,r))
    q.set('Specular IOR Level',q.mad(edge,.17,q.mad(chalk,.28,.432)))
    q.set('Sheen Weight',q.mul(chalk,.45))
    ob.data.materials[0] = q.finish()


def _catch():
    # Warm fringe of the opening overhead. Keep only the specular term,
    # seen moving in the old lettering and on the adjacent white lacquer.
    ob = _source('Edge in the lacquer', 'AREA', (1.,-1.,16.), base.NAME,
                 42., (1.,.685,.412))
    ld = ob.data
    ld.shape = 'ELLIPSE'
    ld.size, ld.size_y = 1.7,.78
    ld.diffuse_factor = 0.
    ld.volume_factor = 0.
    ld.cycles.max_bounces = 0
    look._receivers(ob,'JET_A.Monocoque','JET_A.Concorde','NOSE_Ink_joins')
    for f,x,y,power in ((31,-2.,.18,0.),(43,.28,-1.25,12.),(55,2.56,-3.15,28.),
                        (64,4.65,-4.22,25.),(75,6.53,-5.43,14.),(85,8.08,-6.31,0.)):
        ob.location = base.W(x,y,16.)
        ob.rotation_euler = (base.W(base.NAME)-ob.location).to_track_quat('-Z','Y').to_euler()
        ob.rotation_euler.rotate_axis('Z',.82)
        ob.keyframe_insert(data_path='location',frame=f)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
        ld.energy = power
        ld.keyframe_insert(data_path='energy',frame=f)


def apply():
    sc = bpy.context.scene
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.023)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, shutter=SHUTTER)
    _camera(sc)
    _light(sc)
    _salt(sc)
    _wind_streaks(sc)
    _tapes()
    _dispersal(sc)
    _enamel()
    _air_and_blur(sc)
    _paving()
    _catch()
