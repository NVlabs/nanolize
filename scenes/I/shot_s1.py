"""I / The last few metres. Carry the light from H down to the right truck.

The lens and all three reflections live in the moving frame in base.py.
Track f1..84 with an extra key at each end for the centred shutter.
"""
from math import asin, atan2, cos, hypot, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import filmlook

# World positions. Stay clear of the belly at the high end of the track.
HEAD = Vector((-3.505, -2.16, 4.415))
TAIL = Vector((-3.326, -2.57, 4.633))
STOP = 5.6
SHUTTER = .145
FRAMES = range(0, 86)


def compose(pos, anchor, u, v, roll, lens):
    """Solve the elevation and azimuth for an off-axis mark on a 36 x 20.25 gate."""
    direction = (anchor - pos).normalized()
    twist = Matrix.Rotation(roll, 3, 'Z')
    ray = twist @ Vector(((u-.5)*36., (.5-v)*20.25, -lens)).normalized()
    el = asin(direction.z/hypot(ray.y, ray.z)) - atan2(ray.y, -ray.z)
    az = atan2(direction.y, direction.x) + atan2(ray.x, -ray.z*cos(el)-ray.y*sin(el))
    side = Vector((sin(az), -cos(az), 0.))
    front = Vector((cos(el)*cos(az), cos(el)*sin(az), sin(el)))
    return Matrix((side, side.cross(front), -front)).transposed() @ twist


def normal(f, angle):
    """Outward normal of the ram, accounting for approach pitch."""
    pitch = base.pitch(f)
    return base.rw(cos(angle)*cos(pitch), sin(angle), -cos(angle)*sin(pitch))


def posture(f):
    t = (f-1)/83.
    # Ease up under the belly as the shadow comes into view. The change
    # in parallax opens a last sliver of runway along the aft shoulder.
    lift = base.smooth((f-27.)/59.)
    pos = HEAD.lerp(TAIL, .34*t+.66*lift)
    pos.z -= .203*sin(t*radians(180.))
    mark = base.piston(f, 'S', z=.52) + base.PISTON_R*normal(f, radians(-116))

    # Find the wheels after the comb, ease the tilt as the wingtip appears,
    # then stay with the convergence.
    tilt = .37*t + .415*base.smooth((f+2)/40.) + .215*base.smooth((f-47)/38.)
    # Open screen right for both digits as 23 goes by on the second beat.
    u = .424 - .037*base.smooth((f+2.)/18.) + .019*base.smooth((f-18.)/34.)
    v = .537 - .247*tilt + .037*lift
    # Hold wide through the fleck. Leave 23 room at screen right on f15.
    lens = 27.94 + 3.63*base.smooth((f-10)/61.) + 1.56*lift

    # A few pixels of angular drift on a sprung head.
    u += .00056*sin(f*.185) + .00027*sin(f*.42+.53)
    v += .0012*sin(f*.15+.8) + .00042*sin(f*.69+.36)
    roll = radians(-.85 + 1.85*base.smooth(t*1.6)) + .00074*sin(f*.141)
    m = compose(pos, mark, u, v, roll, lens)
    # At this oblique angle the rear hub sits more than two metres behind
    # the nearest tread. Keep their diameters of confusion under a pixel.
    focus = (mark-pos).dot(-m.col[2]) - .05
    return pos, m, focus, lens


def rectangle(scene, name, receivers, size, rgb, diffuse):
    """Use light linking to keep ground bounces local to the right gear."""
    name = 'S1_' + name
    if isinstance(receivers, tuple):
        group = bpy.data.collections.get(name) or bpy.data.collections.new(name)
        for o in base.part('Gear.S').children_recursive:
            if o.type == 'MESH' and o.name.startswith(receivers) and o.name not in group.objects:
                group.objects.link(o)
    else:
        group = receivers
    if not group or not group.objects:
        return None

    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        scene.collection.objects.link(ob)
    ob.light_linking.receiver_collection = group
    d = ob.data
    d.shape = 'RECTANGLE'
    d.size, d.size_y = size
    d.diffuse_factor = diffuse
    d.volume_factor = 0.
    d.color = rgb
    d.cycles.max_bounces = 1
    return ob


def aim(ob, target):
    ob.rotation_euler = (target-ob.location).to_track_quat('-Z', 'Y').to_euler()


def reflected_runway(scene):
    # The painted threshold passes underneath, followed by older asphalt.
    ob = rectangle(scene, 'Brake bounce', ('BOGIE_', base.PREFIX+'.Tyre.', 'WHEELS_', 'LINES_'),
                   (2.63, .51), (1., .92, .79), .57)
    if ob:
        ob.location = base.rw(1.39, 1.18, -.57)
        aim(ob, base.rw(-.36, 3.55, .81))
        for f, power in ((-3,12.), (8,10.8), (18,8.1), (34,8.9), (56,8.), (76,6.8), (88,6.3)):
            ob.data.energy = power
            ob.data.keyframe_insert(data_path='energy', frame=f)

    # A slit of sky seen through the two front tyres, just on the disc edges.
    ob = rectangle(scene, 'Brake gap', ('BOGIE_Beam', 'BOGIE_Brake.', 'BOGIE_Feed'),
                   (1.2, .71), (.73, .858, 1.), .8)
    if ob:
        ob.location = base.rw(-2.9, 3.5, 1.09)
        aim(ob, base.rw(-.85, 3.84, .70))
        ob.data.energy = 7.6


def travel(patch, f, pos):
    # Put the bright part of the reflection on a clear sector between the
    # torque links. Trace the sightline back off the actual cylinder normal.
    phase = base.smooth((f+3.)/32.)
    tail = base.smooth((f-26.)/61.)
    n = normal(f, radians(-116. + 12.*phase + 4.*tail))
    a = base.piston(f, 'S', z=.487-.114*phase+.100*tail) + base.PISTON_R*n
    patch.location = a - .82*(pos-a).normalized().reflect(n)
    aim(patch, a)
    patch.keyframe_insert(data_path='location', frame=f)
    patch.keyframe_insert(data_path='rotation_euler', frame=f)
    # Let BASE_LAMP_Fleck take over as the angle opens near the cut.
    fade = base.smooth((f-46.)/36.)
    flash = 1.-base.smooth((f-1.)/12.)
    patch.data.energy = (5.6*flash + 1.48*(1.-phase) + .26)*(1.-.23*fade)
    patch.data.keyframe_insert(data_path='energy', frame=f)


def light(scene):
    for name, ev, rgb in (
        ('LOOK_Sky slot', .24, (.533,.756,1.)),
        ('LOOK_Sunlit edge', .84, (1.,.788,.58)),
        ('LOOK_Underwing', .05, None),
        ('LOOK_Paving', .24, None),
        ('LOOK_Sun', -.12, (1.,.89,.788))):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure = ev
            if name == 'LOOK_Sun':
                # Thin scatter in the gap. Keep the centre at 296 / 61.
                lamp.data.angle = radians(.82)
            if rgb:
                lamp.data.color = rgb
    # Keep the shadow cool, returning some light from the lower wing
    # where the dark rubber would otherwise blend into the wing shadow.
    fill = bpy.data.objects.get('LOOK_Underwing')
    if fill:
        fill.location = (.25,4.85,2.71)
        aim(fill,Vector((1.1,2.7,-2.5)))
        fill.data.size,fill.data.size_y = 5.6,3.8
        fill.data.energy = 182.
        fill.data.color = (.69,.83,1.)
    scene.view_settings.exposure = 1.04
    reflected_runway(scene)
    return rectangle(scene, 'Threshold', bpy.data.collections.get(base.CATCH),
                     (.48, .055), (.385, .856, 1.), 0.)


def linear(owner):
    # In 4.5 the object and its data can share a multi-slot action.
    for layer in owner.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation = 'LINEAR'



def casings():
    """Work in the existing unwrapped maps. R is pigment, G is roughness.
    Retain the valve registration, sidewall moulding, stamped sizes and cuts.
    The aft casing shows the chalk, the forward one is more recently fitted.
    """
    from region_wheels_rubber import Casing, bell, rise
    for i, (wheel, age) in enumerate((('S.A.I', 1.23), ('S.F.I', .77),
                                      ('S.F.O', .91), ('S.A.O', 1.09))):
        mat = bpy.data.materials.get('WHEELS_'+wheel+'.Vulcanised')
        if mat is None:
            continue
        node = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE')
        w,h = node.image.size
        pixels = np.empty((h,w,4),'f')
        node.image.pixels.foreach_get(pixels.ravel())
        stock = Casing(wheel, 22684+89*i, (w,h))
        # Work in mm along the real cross-section, including groove walls.
        p = abs(stock.p)
        tone, rough = pixels[:,:,0], pixels[:,:,1]
        tread = rise(p,205.,175.)
        wall = rise(p,190.,230.)*rise(p,460.,387.)
        broad = stock.grain(212.,47.)
        sand = stock.grain(16.,6.)
        lines = stock.grain(123.,2.6)
        grooves = rise(p,29.,37.)*rise(p,57.,47.)+rise(p,119.,127.)*rise(p,149.,139.)
        dust = np.clip(.61+.25*broad+.24*sand+.18*lines,0.,1.)
        # Dust collects at the bottom of the cuts. The land between the cuts
        # takes a polished edge and a couple of broken longitudinal wipes.
        rib = (bell(p-101.,19.) + bell(p-170.,27.))*(1.-grooves)
        high = rib*np.clip(.66+.27*lines+.19*sand+.33*broad,0.,1.)
        tone += .29*(tone-.38) + wall*(.25*(age-1.) + .035*broad)
        tone += .116*dust*grooves - .041*high + .012*tread*lines
        rough += .29*(rough-.64) - .136*high
        # A shoulder brushed by a loaded turn. The scuff fades in pieces
        # round the tyre, just outside the black rolling band.
        shoulder = bell(p-246.-6.*sand-9.*broad,42.)
        wiped = shoulder*np.clip(.16+.58*broad+.31*lines+.29*sand,0.,1.)
        tone += wiped*.205*age
        rough -= wiped*.131
        rough[:] = np.clip(rough,.315,.93)
        np.clip(tone,.025,1.,out=tone)
        im = bpy.data.images.new('S1_'+wheel+'.Scuff',width=w,height=h,alpha=False)
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(pixels.ravel())
        im.update()
        im.pack()
        node.image = im
    # Return pigment to the brake-dust end of the existing casting ramps.
    for idx, loss in enumerate((.135, .19)):
        mat = bpy.data.materials.get('WHEELS_Enamel.Dish.'+str(idx))
        if mat:
            ramp = next(n for n in mat.node_tree.nodes if n.type == 'VALTORGB')
            for stop in ramp.color_ramp.elements:
                dim = 1.-loss*(1.-stop.position**2)
                stop.color = tuple(c*dim for c in stop.color[:3])+(1.,)



def approach_lane():
    """Older arrivals and remnants of the old paint in the starboard lane.
    Bake into one lookup under the current chalk and the RUBBER transfers.
    Use the same strip coordinates, tread widths and profile as RUBBER.
    """
    mat = bpy.data.materials.get('TARMAC_Sunworn mineral mix')
    if mat is None:
        return
    import region_rubber as carbon
    rng = np.random.default_rng(197306301)
    w,h = 3072,1536
    step = carbon._step
    wave = carbon._wave
    class Lane(carbon.Pavement):
        def __init__(self):
            self.x = carbon._axis([(74.,0),(330.,w)])
            self.y = carbon._axis([(-3.,0),(17.,h)])
            self.map = np.zeros((h,w,4),'f')

    lane = Lane()
    # Old paths fan out either side of the main rubber. Each pair shares
    # its yaw, but contact, pressure and the end of the skid differ.
    for x0,y0,length,slip,strength in (
        (306,4.33,48,-.78,.88), (283,6.34,29,-.51,1.44),
        (274,8.10,33,-.48,.86), (268,3.25,53,.32,1.05),
        (249,5.26,31,.28,.81), (243,7.39,48,-.49,.96),
        (213,4.02,29,-.59,1.2), (198,8.32,51,-.72,.92),
        (170,5.94,44,-.67,1.25), (142,7.47,44,-.63,.98),
        (121,6.31,37,-1.17,.92), (114,4.94,28,-.42,.87)):
        for k in range(2):
            carbon._wheel(lane,rng,x0-rng.uniform(0,2.1),y0+k*.62,
                          length*rng.uniform(.89,1.),slip,rng.uniform(.27,.41),
                          strength*rng.uniform(.73,1.18),bend=-.085,lazy=.023,
                          gaps=k,feather=.17,ribs=4 if k else 0,take=.89)
    # More faded deposits of previous seasons, built up towards touchdown.
    for k in range(48):
        x0 = rng.uniform(107,303)
        y0 = rng.uniform(2.8,8.95)
        carbon._wheel(lane,rng,x0,y0,rng.uniform(18,77),rng.uniform(-1.,.45),
                      rng.uniform(.23,.48),rng.uniform(.12,.54),bend=.14,
                      lazy=.06,gaps=2,feather=.38)
    # Exposed islands and coarse outside lips of the previous two blocks.
    # Keep the new 150 and 300 m blocks, centre dashes and numbers intact.
    for x0, length, y0, width in ((266.,25.,11.68,2.3),(111.,23.,9.92,2.65)):
        x,y,px = lane.crop(x0-length*.6,x0+length*.6,y0-2.,y0+2.)
        edge = np.minimum(length*.5-abs(x-x0)+.36*wave(y,.19,rng),
                          width*.5-abs(y-y0)+.044*wave(x,.33,rng))
        lip = step((.143-edge)/.14)
        patches = (.49 + .25*wave(y,.18,rng)+.24*wave(x,2.6,rng)
                   + .35*wave(x,.9,rng)*wave(y,.45,rng)
                   + .21*wave(y,.038,rng)+.17*wave(x,.5,rng)
                   + rng.normal(0,.155,edge.shape))
        px[:,:,1] = step((edge+.024)/.072)*step(patches+.33*lip)*.94
    x = lane.x[None,:]
    # Chalk reflects over the grain while carbon darkens it. The real
    # photographed aggregate, relief and all sealants still run underneath.
    deposit = lane.map[:,:,0]
    deposit *= step((x-75.)/14.)
    chalk = lane.map[:,:,1]
    tone = (1.+1.09*chalk) * (.19+.81*np.exp(-deposit))
    lane.map[:,:,0] = tone
    lane.map[:,:,1] = tone
    lane.map[:,:,2] = tone
    lane.map[:,:,:3] *= 128./255.
    lane.map[:,:,3] = 1.
    im = bpy.data.images.new('S1_Approach', width=w,height=h,alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(lane.map.ravel())
    im.update()
    im.pack()

    nt = mat.node_tree
    co = next(n for n in nt.nodes if n.type=='TEX_COORD')
    bs = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    # Keep the relief of photographed stones but skip subpixel chips
    # and tar flakes in the bump derivatives. They ride in albedo.
    bump = next(n for n in nt.nodes if n.type=='BUMP')
    mineral = next(n for n in nt.nodes if n.label=='Fines to worn crowns')
    nt.links.new(mineral.outputs[0],bump.inputs['Height'])
    albedo = bs.inputs['Base Color']
    uv = nt.nodes.new('ShaderNodeVectorMath')
    uv.operation = 'MULTIPLY_ADD'
    uv.inputs[1].default_value = (1./256.,1./20.,0.)
    uv.inputs[2].default_value = (-74./256.,3./20.,0.)
    nt.links.new(co.outputs['Object'],uv.inputs[0])
    pic = nt.nodes.new('ShaderNodeTexImage')
    pic.image = im
    pic.extension = 'EXTEND'
    nt.links.new(uv.outputs[0],pic.inputs['Vector'])
    gain = nt.nodes.new('ShaderNodeVectorMath')
    gain.operation = 'SCALE'
    gain.inputs['Scale'].default_value = 255./128.
    nt.links.new(pic.outputs[0],gain.inputs[0])
    tint = nt.nodes.new('ShaderNodeVectorMath')
    tint.operation = 'MULTIPLY'
    nt.links.new(albedo.links[0].from_socket,tint.inputs[0])
    nt.links.new(gain.outputs[0],tint.inputs[1])
    nt.links.new(tint.outputs[0],albedo)
    for i,n in enumerate((uv,pic,gain,tint)):
        n.location = (-1480+300*i,680)



def overrun():
    """Keep the same grains of laterite on both sides of the opening join."""
    for name in ('VERGE_Airfield_S','HORIZON_Scoured end'):
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        mesh = obj.data
        nt = mesh.materials[0].node_tree
        # Both surfaces already carry this field-mapped rolled gravel.
        rolled = next((n for n in nt.nodes if n.type == 'TEX_NOISE'
                       and abs(n.inputs['Detail'].default_value-4.6)<.001
                       and (name.startswith('HORIZON') or n.label=='End clearing')),None)
        if rolled is None:
            continue
        pos = np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',pos.ravel())
        x,y = pos[:,0],pos[:,1]
        spread = 6.+1.67*np.sin(y*.39)+.68*np.sin(y*1.31)
        def soften(t):
            q = np.clip(t,0.,1.)
            return q*q*(3.-2.*q)
        feather = soften((y-base.EDGE)*.5)*soften((90.-y)/24.)
        weight = feather*soften(1.18-np.abs(x-base.THRESHOLD)/spread)
        attr = mesh.attributes.new('S1_Rolled', 'FLOAT', 'POINT')
        attr.data.foreach_set('value',weight)
        mask = nt.nodes.new('ShaderNodeAttribute')
        mask.attribute_name = attr.name
        tint = nt.nodes.new('ShaderNodeMixRGB')
        tint.inputs[1].default_value = (.094,.032,.014,1.)
        tint.inputs[2].default_value = (.643,.343,.142,1.)
        nt.links.new(rolled.outputs['Fac'],tint.inputs[0])
        bs = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        albedo = bs.inputs['Base Color']
        color = nt.nodes.new('ShaderNodeMixRGB')
        nt.links.new(mask.outputs['Fac'],color.inputs[0])
        nt.links.new(albedo.links[0].from_socket,color.inputs[1])
        nt.links.new(tint.outputs[0],color.inputs[2])
        nt.links.new(color.outputs[0],albedo)
        mask.location, tint.location, color.location = (-665,1150),(-665,825),(-390,977)


def apply():
    overrun()
    approach_lane()
    casings()
    # At this height the shutter integrates half a metre of stone.
    # Keep the long streaks and broad variations, drop the last octaves
    # of the high frequency noise under them.
    for material,limit in (('TARMAC_Sunworn mineral mix', 2.), ('RUBBER_Weathered', 1.)):
        mat = bpy.data.materials.get(material)
        if mat:
            for n in mat.node_tree.nodes:
                if n.type == 'TEX_NOISE':
                    detail = n.inputs['Detail']
                    detail.default_value = min(detail.default_value, limit)
    s = bpy.context.scene
    cam = s.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36.
    cam.data.dof.focus_object = None
    patch = light(s)

    last = None
    for f in FRAMES:
        pos, m, focus, lens = posture(f)
        cam.data.lens = lens
        cam.data.keyframe_insert(data_path='lens', frame=f)
        cam.location = pos
        last = m.to_euler('XYZ', last) if last else m.to_euler('XYZ')
        cam.rotation_euler = last
        cam.data.dof.focus_distance = focus
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_euler', frame=f)
        cam.data.dof.keyframe_insert(data_path='focus_distance', frame=f)
        if patch:
            travel(patch, f, pos)
    linear(cam)
    linear(cam.data)
    if patch:
        linear(patch)
        linear(patch.data)

    s.frame_set(1)
    filmlook.dof(cam, 'medium', STOP)
    filmlook.motion_blur(s, SHUTTER)
    # Keep the farm's cap. The scene already has the common lens layer.
    samples = s.cycles.samples
    filmlook.quality(s, 'medium', threshold=.036)
    s.cycles.samples = samples
