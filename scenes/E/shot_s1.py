"""E, bars 25.1 to 26.2. The needle in the Machmeter becomes a wing edge."""
from math import sin, tau

import bpy
import numpy as np
from mathutils import Vector

import base
import filmlook
import shared


def _mount(cam):
    """Lift off the lacquer just enough to carry the reflected gap outboard."""
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    d = cam.data
    d.animation_data_clear()
    d.type = 'PERSP'
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.lens = 65.
    d.clip_start = .012
    d.clip_end = 1200000.
    d.shift_x = d.shift_y = 0.

    dof = d.dof
    dof.focus_object = None
    filmlook.dof(cam, 'close', fstop=11.)
    # The sweep puts the joint some 14 cm farther away than the rub.
    # Allow for the extended focus of the close lens.
    dof.aperture_fstop = 42.
    dof.aperture_blades = 8

    # Aircraft metres. Let the camera travel through both cuts.
    p0 = Vector((31.509, -5.153, -.374))
    p1 = Vector((31.617, -5.140, -.300))
    rub = base.world(base.port(5.644, .228))
    joint = base.world(base.P1)
    for f in range(86):
        t = (f - 1) / 83.
        u = t - .23 * sin(tau * t) / tau
        cam.location = base.world(p0.lerp(p1, u))
        aft = 44.30 - 2.79 * u + .015 * sin(.106 * f)
        down = 16.20 + 3.18 * u + .012 * sin(.113 * f + 2)
        cam.rotation_euler = base.aim(aft, down)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)

        # Balance blur diameters using reciprocal distance. Include the
        # inboard end of the worn patch in the zone of critical focus.
        axis = -cam.rotation_euler.to_matrix().col[2]
        near = axis.dot(rub - cam.location)
        far = axis.dot(joint - cam.location)
        w = .255 + .24 * u * u
        dof.focus_distance = 1 / ((1 - w) / near + w / far)
        dof.keyframe_insert('focus_distance', frame=f)
    for block in (cam, d):
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _feather(obj, size):
    """Fade to zero in the local plane of the source to lose its outline."""
    obj.data.use_nodes = True
    tree = obj.data.node_tree
    emit = next(n for n in tree.nodes if n.type == 'EMISSION')

    def node(kind, x, y, operation=None):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        if operation:
            n.operation = operation
        return n

    xyz = node('NewGeometry', -1480, 100)
    local = node('VectorMath', -1260, 100, 'SUBTRACT')
    tree.links.new(xyz.outputs['Position'], local.inputs[0])
    local.inputs[1].default_value = obj.location
    uv = node('CombineXYZ', -810, 100)
    basis = obj.rotation_euler.to_matrix()
    for i, diameter in enumerate(size):
        dot = node('VectorMath', -1030, 100 - 245 * i, 'DOT_PRODUCT')
        tree.links.new(local.outputs[0], dot.inputs[0])
        dot.inputs[1].default_value = basis.col[i] * (2. / diameter)
        tree.links.new(dot.outputs['Value'], uv.inputs[i])
    radius = node('VectorMath', -610, 100, 'LENGTH')
    tree.links.new(uv.outputs[0], radius.inputs[0])
    fade = node('MapRange', -402, 100)
    fade.interpolation_type = 'SMOOTHSTEP'
    fade.inputs[3].default_value = 1.
    fade.inputs[4].default_value = 0.
    tree.links.new(radius.outputs['Value'], fade.inputs[0])
    tree.links.new(fade.outputs[0], emit.inputs['Strength'])


def _rim(name, az, el, size, color, power):
    """Glossy returns only, on the same bearings as the atmospheric bands."""
    direction = shared._bearing(az, el)
    data = bpy.data.lights.new('S1_' + name, 'AREA')
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = base.world(base.P1) + 100. * direction
    obj.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    obj.visible_diffuse = obj.visible_volume_scatter = False
    group = bpy.data.collections.get('LOOK_Airframe')
    if group:
        obj.light_linking.receiver_collection = group
    data.shape = 'ELLIPSE'
    data.size, data.size_y = size
    data.color = color
    data.energy = power
    _feather(obj, size)


def _light(scene):
    scene.view_settings.exposure -= .51
    # Trim the broad returns in stops, preserving all energy keys.
    for name, delta in (('E_LAMP_Sun', -1.46), ('LOOK_Eastern shoulder', -1.65),
                        ('LOOK_Pale east', -.35), ('LOOK_Blue shelf', -1.50),
                        ('LOOK_Western slit', -2.55)):
        lamp = bpy.data.lights.get(name)
        if lamp:
            lamp.exposure += delta
    # The camera moves past a fixed bright opening in the northwest.
    # Catch the rub on beat three, then cross the joint in bar 26.
    _rim('Blue shoulder', -44., 7.6, (36., 12.), (.35, .77, 1.), 760.)
    _rim('Upper air', -42.5, 3.0, (19., 2.9), (.52, .86, 1.), 98.)
    _rim('Cold air', -35.6, -3.07, (11., 1.2), (.33, .91, 1.), 408.)
    _rim('Cream', -33.56, -3.98, (7.35, .42), (1., .82, .61), 1590.)
    _rim('Red sand', -31.0, -4.6, (12., 1.05), (1., .24, .17), 345.)


def _polish():
    group = bpy.data.node_groups.get('RIB_Rolled enamel')
    if not group:
        return
    # This is the common optical finish on the formed sheets and heads.
    # Keep the underlying wear masks, fine facets and the wiped arcs.
    out = next(n for n in group.nodes if n.type == 'GROUP_OUTPUT')
    rough = out.inputs['Coat Roughness'].links[0].from_node
    wear = rough.inputs[1].links[0].from_node
    wear.inputs[1].default_value = .405
    polish = group.nodes.new('ShaderNodeMath')
    polish.location = (rough.location.x - 180, rough.location.y + 155)
    polish.label = 'Polished shoulder'
    polish.operation = 'MULTIPLY'
    polish.inputs[1].default_value = .75
    group.links.new(rough.inputs[0].links[0].from_socket, polish.inputs[0])
    group.links.new(polish.outputs[0], rough.inputs[0])
    repl = next(n for n in group.nodes if n.label == 'Replacement paint')
    repl.inputs[2].default_value = (.749, .814, .748, 1.)
    # Deepen the residue retained by the rolled-in edge. Keep the centre
    # of each filled head close to the paint of the surrounding sheet.
    for ob in bpy.data.collections['RIB'].objects:
        if not ob.name.startswith(('RIB_Under paint', 'RIB_Worn recess')):
            continue
        pigment = ob.data.color_attributes['RIB_Colour'].data
        colour = np.empty((len(pigment),4),dtype='f')
        pigment.foreach_get('color',colour.ravel())
        dirt = np.clip((.788-colour[:,0])*2.9,0.,1.)
        colour[:,:3] *= (1.-.44*dirt[:,None])
        pigment.foreach_set('color',colour.ravel())


def _outcrops(u, v):
    """Wind-cut gravel, pale deposits and three low steps above the flats.

    Orthogonal bed coordinates in km, with the origin at (-110, 54) at
    contact. The crumbling edge and the underlying relief share a contour.
    """
    from region_land import _noise, _smooth
    def n(x, y, seed):
        return _noise(x, y, seed + 328).astype('f')

    sweep = n(u/6, v/4, 1)
    wash = n(u/2.9, v/1.4, 2)
    rough = n((u+v)/.88, (v-u)/.86, 3)
    fine = n(u/.31, v/.23, 4)
    grit = n((u+v)/.17, (v-u)/.12, 5)
    x = u + .68*sweep + .23*rough + .074*fine
    y = v + .48*wash + .17*rough + .077*fine + .04*grit
    rock = np.zeros_like(u)
    for a,b,w,h,k in ((-3., 1.1, 4.1, 1.15, .29),
                      (2.4,-5.6, 2.4, 1.58, -.53),
                      (3.9,-14.1, 3.3, 1.62, .32)):
        p = (x-a)/w
        q = (y-b-k*(x-a))/h + .40*p*p
        rock = np.maximum(rock, 1.-p*p-q*q)
    ribs = n(x/1.04,(y-.6*x)/.39,12)
    exposed = _smooth(-7.,-13.,v)
    scour = n(x/1.5, (y+.39*x)/.71,13)
    contour = rock + (rough*.22 + fine*.159 + grit*.155 + ribs*.26
                      + exposed*(.46*scour-.29))*_smooth(.0,.32,rock)
    cap = _smooth(.22, .41, contour)
    lip = _smooth(.15,.27,contour) - _smooth(.33,.42,contour)
    bed = _smooth(.28,.025,abs(contour-.59))
    # The slip faces turn and peter out as they approach exposed stone.
    drift = n(u/4.4,v/1.8,8)
    leeward = v - .46*u + .42*sweep + .24*wash + .073*rough + .025*fine
    trains = n(x/3.6,leeward/.42,9)
    ridge = np.clip(trains,-1.25,1.25) + .37*n(x/1.5,leeward/.20,10)
    dunes = _smooth(-.42,.92,.74*drift-.42*sweep-.11*wash)*(1.-cap)
    # A salt-coloured wash in a wider dark bed, filled intermittently
    # with younger sand. The banks pull apart towards the alluvial fan.
    valley = x-4.55 + .27*y + 1.19*np.sin(.55*y) - .21*wash - 3.3*_smooth(.5,11.,v)
    width = .38 + .71*_smooth(7.,-7.,v)
    fan = _smooth(13.,2.,abs(v+2.))
    low = fan*_smooth(1.6,.32,abs(valley)/width)
    channel = fan*_smooth(.42,.09,abs(valley-.12*rough)/width)
    split = valley + .68 + .15*y - .58*drift
    channel = np.maximum(channel,.61*fan*_smooth(.27,.03,abs(split)))
    z = 34.*cap + 6.*bed + 4.2*ridge*dunes - 9.*low
    oxide = _smooth(-.1,1.05, .77*wash-.46*sweep+.22*rough)
    pale = _smooth(-.33,1.16,.54*sweep+.53*drift-.27*wash)
    tone = (.042*rough + .037*fine + .05*grit + .063*wash + .07*exposed*scour
            + (.201*ridge+.04*grit)*dunes - .36*cap - .11*lip
            + .18*bed - .22*low + .60*channel)
    rgb = np.empty((*u.shape,4),dtype='f')
    for j,(red,ash,lag) in enumerate(((.20,-.085,-.12),(-.09,.067,.016),
                                      (-.20,.19,.28))):
        rgb[...,j] = 1. + tone + .76*(red*oxide + ash*pale + lag*cap)
    fade = _smooth(.5,.419,np.maximum(abs(u/40.),abs(v/64.)))
    rgb[...,:3] = 1. + fade[...,None]*(rgb[...,:3]-1.)
    rgb[...,3] = 1.
    return rgb, z*fade


def _flats():
    """Resolve the sliver below the wing once at 50 m per texel. Retain the
    land builder's substrate, moving shadow receiver and air column.
    """
    obj = bpy.data.objects.get('LAND_Mauritania')
    if obj is None:
        return
    mesh = obj.data
    tree = obj.active_material.node_tree
    nodes = tree.nodes
    w,h = 800,1280
    u,v = np.meshgrid((np.arange(w,dtype='f')+.5-w*.5)*.05,
                      (np.arange(h,dtype='f')+.5-h*.5)*.05)
    rgb, z = _outcrops(u,v)
    img = bpy.data.images.new('S1_Gravel and sand',width=w,height=h,alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.clip(rgb*(127./255.),.07,1.).ravel())
    img.update()
    img.pack()
    xyz = np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    x,y = xyz[:,0]*.001+110., xyz[:,1]*.001-54.
    uv = np.zeros_like(xyz)
    uv[:,0] = (.8*x+.6*y)/40. + .5
    uv[:,1] = (.8*y-.6*x)/64. + .5
    # Erode back to the existing sheet outside this reach.
    i = np.clip((uv[:,0]*w).astype(int),0,w-1)
    j = np.clip((uv[:,1]*h).astype(int),0,h-1)
    xyz[:,2] += z[j,i]
    mesh.vertices.foreach_set('co',xyz.ravel())
    attr = mesh.attributes.new('S1_Reach','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',uv.ravel())
    mesh.update()

    # Use the baked relief colours in place of the wide shot's much finer
    # procedural deposits. Feed the same mineral adjustment and dust.
    original = next(n for n in nodes if n.type=='VECT_MATH' and
                    n.operation=='MAXIMUM' and abs(n.inputs[1].default_value[0]-.03)<.0001)
    coord = nodes.new('ShaderNodeAttribute')
    coord.attribute_name = attr.name
    tex = nodes.new('ShaderNodeTexImage')
    tex.image, tex.extension = img, 'EXTEND'
    gain = nodes.new('ShaderNodeVectorMath')
    gain.operation = 'SCALE'
    gain.inputs[3].default_value = 255./127.
    ore = nodes.new('ShaderNodeVectorMath')
    ore.operation = 'MULTIPLY'
    for idx,n in enumerate((coord,tex,gain,ore)):
        n.location = (3900+idx*320, -4800)
    tree.links.new(coord.outputs['Vector'],tex.inputs[0])
    tree.links.new(tex.outputs[0],gain.inputs[0])
    tree.links.new(gain.outputs[0],ore.inputs[0])
    tree.links.new(nodes['LAND_Ochres'].outputs['Vector'],ore.inputs[1])
    tree.links.new(ore.outputs[0],original.inputs[0])
    nodes['Near reflection'].inputs[3].default_value = .61
    nodes['Near reflection'].inputs[4].default_value = .29
    nodes['Unresolved flats'].inputs[2].default_value = (.159,.116,.127,1.)
    if 'LOOK_Suspended mineral' in nodes:
        nodes['LOOK_Suspended mineral'].inputs[2].default_value = (.232,.13,.106,1.)


def _ice():
    # Draw the upper fork 15% nearer along the middle sightline, at 11 km
    # ASL. Keep the baked wind, shear and full aircraft speed. The faster
    # parallax pulls it away from the lower fork and the cumulus.
    high = bpy.data.objects.get('MOTION_Fallstreak.00')
    if high:
        high.delta_location = (1750., -2550., 915.)
        high.scale = (.96, .88, .87)
        column = next(n for n in high.active_material.node_tree.nodes if n.label=='Slant column')
        column.inputs[3].default_value = .52


def apply():
    scene = bpy.context.scene
    _mount(scene.camera)
    _light(scene)
    _polish()
    _flats()
    _ice()
    scene.render.filter_size = 1.25
    scene.render.dither_intensity = .55
    if scene.use_nodes and 'FILM_lens_grain' in scene.node_tree.nodes:
        scene.node_tree.nodes['FILM_lens_grain'].inputs[0].default_value = .76
    cap = scene.cycles.samples
    filmlook.quality(scene, 'close', threshold=.019)
    scene.cycles.samples = cap
    # No interiors in these rays. Keep the exterior path depths of the look.
    scene.cycles.max_bounces = 5
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    filmlook.motion_blur(scene, .25)
    scene.frame_set(1)
