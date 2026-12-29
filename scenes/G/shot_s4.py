"""Two kilometres. The lettering holds while the ground runs away under it."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import craft
import filmlook
import shared

# Aircraft metres. The eye is rigid to the fin, the head can pan and tilt.
EYE = (50.72, .96, 6.89)
LENS = 54.
ROLL = 4.
CENTRE = (.344, .552)
FOCUS, STOP = 14.70, 8.
EXPOSURE = .2
SCATTER = 1.31
BLUE = (.725,.91,1.14)
BOUNCE = 15.75


def _pose(eye, uv, roll, focal):
    """Place the middle of the stencil at uv, measured from the upper left."""
    x, y, width, _ = base.REG
    axis = base.rider_rot(eye, base.wing_point(x, y + width/2))
    gate = Vector(((uv[0]-.5)*36/focal, (.5-uv[1])*20.25/focal, -1))
    angle = Matrix.Rotation(math.radians(roll), 3, 'Z')
    tip = gate.normalized().rotation_difference(Vector((0,0,-1))).to_matrix()
    return axis @ angle @ tip


def _camera(cam):
    cam.animation_data_clear()
    cam.parent = base.jet()
    cam.matrix_parent_inverse.identity()
    cam.rotation_mode = 'XYZ'
    cam.location = EYE
    d = cam.data
    d.animation_data_clear()
    d.sensor_fit = 'HORIZONTAL'
    d.lens, d.sensor_width = LENS, 36.
    d.shift_x = d.shift_y = 0.
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    filmlook.dof(cam, 'medium', fstop=STOP)
    # Just the give of the bracket. Hold the registration over the passing rock.
    for f in (-12, 99):
        t = .30*(f - 42.5)/83.
        u, v = CENTRE
        rot = _pose(EYE, (u + .013*t, v - .014*t), ROLL - .74*t, LENS)
        cam.rotation_euler = rot.to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    craft.sway(cam, 'rotation_euler', 0, amplitude=.00032, frames_per_swing=23., seed=376, frame=99)
    craft.sway(cam, 'rotation_euler', 2, amplitude=.00036, frames_per_swing=32., seed=73, frame=99)


def _skylight(mesh, points, elevation):
    """Integrate the portion of the low, bright southern sky visible from
    the gullies. Do this once on the ground mesh, in metres, before flight."""
    x,y = points[:,:2].T
    south = math.radians(201.)
    a,b = math.sin(south),math.cos(south)
    u,v = a*x+b*y, b*x-a*y
    # 100 m cells parallel to the opening. Splat each height with a
    # tent filter to account for the staggered radial sampling.
    i0 = np.where((np.abs(u)<60000.) & (np.abs(v)<60000.))[0]
    s,t = u[i0]/100.+610.,v[i0]/100.+610.
    h = elevation[i0].astype('f')
    # Leave 4 km past the sampled window along the direction of the light.
    grid = np.zeros((1260,1220),np.float32)
    weight = np.zeros_like(grid)
    i,j = np.rint(s).astype('i'),np.rint(t).astype('i')
    for di in range(-2,3):
        for dj in range(-2,3):
            w = np.maximum(0.,1.-np.abs(i+di-s)*.63)*np.maximum(0.,1.-np.abs(j+dj-t)*.66)
            np.add.at(grid,(i+di,j+dj),w*h)
            np.add.at(weight,(i+di,j+dj),w)
    grid /= np.maximum(.0001,weight)
    i,j = s.astype('i'),t.astype('i')
    f,g = s-i,t-j
    def height(k):
        lo = (1.-g)*grid[i+k,j]+g*grid[i+k,j+1]
        hi = (1.-g)*grid[i+k+1,j]+g*grid[i+k+1,j+1]
        return lo+f*(hi-lo)
    angle = np.zeros_like(f)
    for k in (2,3,4,5,7,9,12,16,21,27,36):
        angle = np.maximum(angle,(height(k)-h)/(100.*k))
    shadow = np.clip((angle-.032)/.235,0.,1.)
    sky = np.ones(len(points),np.float32)
    sky[i0] -= .66*shadow**2*(3.-2.*shadow)
    attr = mesh.attributes.new('S4_Southern sky','FLOAT','POINT')
    attr.data.foreach_set('value',sky)
    tree = mesh.materials[0].node_tree
    mask = tree.nodes.new('ShaderNodeAttribute')
    mask.attribute_name = attr.name
    n = tree.nodes['Horizon fill']
    mask.location = (n.location.x,n.location.y-1460.)
    light = tree.nodes.new('ShaderNodeMath')
    light.operation = 'MULTIPLY'
    light.location = (mask.location.x+250.,mask.location.y)
    light.label = 'Open sky at the foot of each ridge'
    dest = n.outputs[0].links[0].to_socket
    tree.links.new(n.outputs[0],light.inputs[0])
    tree.links.new(mask.outputs['Fac'],light.inputs[1])
    tree.links.new(light.outputs[0],dest)


def _rock():
    """Shape the surveyed relief about local MSL, retaining the spherical dip.
    Keep both the erosion masks and the loose deposits on the moving cap."""
    land = bpy.data.objects.get('LAND_Adrar')
    if not land:
        return
    mesh = land.data
    points = np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    x,y,z = points.astype(np.float64).T
    r = np.hypot(x,y)
    earth = base.EARTH_R
    h = np.hypot(r,z+earth+base.ALT)-earth-base.ROCK_MSL
    # The folded belt falls closer in the oblique view. Ease back to
    # the unchanged near plain and distant desert, including the fade.
    def smooth(q):
        q = np.clip(q,0.,1.)
        return q*q*(3.-2.*q)
    belt = smooth((r-12500.)/25000.)*smooth((85000.-r)/27000.)
    near = smooth((r-14000.)/7000.)*smooth((36000.-r)/11700.)
    scale = 1.-.126*belt+.105*near
    a = np.radians(-1.50*belt-1.55*near)
    points[:,0] = scale*(np.cos(a)*x+np.sin(a)*y)
    points[:,1] = scale*(np.cos(a)*y-np.sin(a)*x)
    relief = 1.+.6*smooth((r-18000.)/5000.)*smooth((85000.-r)/27000.)
    points[:,2] = np.sqrt((earth+base.ROCK_MSL+h*relief)**2-(scale*r)**2)-earth-base.ALT
    mesh.vertices.foreach_set('co',points.ravel())
    mesh.update()
    _skylight(mesh, points, h*relief)

    tree = land.active_material.node_tree
    nodes = tree.nodes
    def ramp(name, *vals):
        for i,v in enumerate(vals,1):
            nodes[name].inputs[i].default_value = v
    def colour(name,i,r,g,b):
        s = nodes[name].inputs[i]
        if s.is_linked:  # Preserve the surface pass's windblown dust.
            dust = s.links[0].from_node
            dust.inputs[0].default_value = .105
            s = dust.inputs[1]
        s.default_value = (r,g,b,1.)

    colour('Ferric plain',1,.017,.014,.0175)
    colour('Ferric plain',2,.037,.016,.009)
    colour('Sand on gravel',2,.048,.030,.015)
    colour('Outcrop',2,.013,.0135,.021)
    colour('Flood silt',2,.090,.069,.047)
    ramp('Old sand sheets',.516,.698,0.,.67)
    ramp('Fractured stone',.28,.73,.59,1.01)
    ramp('Split reg',.36,.642,.90,1.10)
    # Fines are palest in the deeper channels. Preserve the narrow, broken
    # branching pattern while lowering contrast in the surrounding gravel.
    bed = nodes['Flood silt'].inputs[0]
    core = nodes.new('ShaderNodeMath')
    core.operation = 'POWER'
    core.label = 'Concentrated silt'
    core.location = nodes['Flood silt'].location+Vector((-275.,-670.))
    core.inputs[1].default_value = 1.42
    tree.links.new(bed.links[0].from_socket,core.inputs[0])
    tree.links.new(core.outputs[0],bed)
    # Low light reaches south-facing shelves. Over distance a dusty
    # blue-grey return gradually replaces the reflected light from the rock.
    ramp('Horizon on broken faces',.205,.805,.27,1.93)
    ramp('Horizon fill',-.24,.24,.5,1.65)
    ramp('Diffuse sky',0.,1.,.82,1.32)
    ramp('Suspension',24500.,53000.,.225,.91)
    ramp('Cool veil',27000.,48000.,0.,1.)
    ramp('Dust depth',.24,.72,-6600.,7500.)
    colour('Cold light in dust',2,.037,.033,.042)
    colour('Warm air in low passes',2,.058,.036,.025)
    ramp('Low dust threads',.512,.703,0.,.427)
    wind = nodes['Air over the flats']
    wind.inputs['Scale'].default_value = .000781
    wind.inputs['Detail'].default_value = 3.5
    axes = wind.inputs[0].links[0].from_node
    along = axes.inputs[0].links[0].from_node
    along.inputs[1].default_value = (.141,.106,0.)
    # In the umbra use the integrated sky return above, avoiding a
    # second noisy diffuse sky sample on the gravel.
    tree.links.new(nodes['Scattered radiance'].outputs[0],nodes['Blue return'].inputs[1])


def _correction():
    # Pressure peaks on bar 58. Match the flexible side seals to the
    # actual hinge angle throughout the brief correction and recovery.
    cue = ((1,0.),(14,0.),(23,.22),(29,1.60),(35,.39),
           (42,.31),(54,.078),(63,-.027),(68,0.),(216,0.))
    def replace(fc, scale):
        pts = fc.keyframe_points
        pts.clear()
        for f,k in cue:
            p = pts.insert(f,k*scale,options={'FAST'})
            p.handle_left_type = p.handle_right_type = 'AUTO_CLAMPED'
        fc.update()
    for side in ('Starboard','Port'):
        ctrl = bpy.data.objects[base.JET+'.'+side+'.Elevon3']
        replace(ctrl.animation_data.action.fcurves.find('rotation_euler',index=1),-math.pi/180.)
    for keys in bpy.data.shape_keys:
        if not keys.name.startswith('TRIM_') or 'TRIM_Elevon3' not in keys.key_blocks:
            continue
        block = keys.key_blocks['TRIM_Elevon3']
        block.slider_max = 3.
        replace(keys.animation_data.action.fcurves.find(block.path_from_id('value')),1./.584)


def _daylight(scene):
    scene.view_settings.exposure = EXPOSURE
    blade = bpy.data.objects.get('BLADE_LAMP_Southern band')
    if blade and blade.type == 'LIGHT':
        blade.data.energy *= .51
    # Relight only the high southeast reflection, clear of the rim controls.
    sky = base.air_mat()
    if sky and sky.use_nodes:
        blue = sky.node_tree.nodes.get('LOOK_SE skylight')
        if blue:
            for stop in blue.color_ramp.elements:
                r,g,b,a = stop.color
                stop.color = (BLUE[0]*r, BLUE[1]*g, BLUE[2]*b, a)
    for m in bpy.data.materials:
        if m.name.startswith('LAND_EMIT_') and m.use_nodes:
            scatter = m.node_tree.nodes.get('Scatter gain')
            if scatter and scatter.type == 'VALUE':
                scatter.outputs[0].default_value *= SCATTER
    # Broad return from the daylight side of the shadow, above the
    # southern horizon. Let the existing AIR reflections play across it.
    src = base.world((42.2,13.61,2.68))
    dst = base.world((42.04,9.16,-.9))
    lamp = bpy.data.lights.new('S4_LAMP_South', 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = 4.25, 1.88
    lamp.energy = BOUNCE
    lamp.color = (.927,.967,1.)
    lamp.spread = math.radians(43.)
    lamp.cycles.max_bounces = 1
    ob = bpy.data.objects.new(lamp.name, lamp)
    base.collection('S4').objects.link(ob)
    ob.rotation_euler = (dst-src).to_track_quat('-Z','Y').to_euler()
    ob.visible_glossy = False
    for frame,offset in ((-18,-1.13),(19,-.57),(57,.30),(104,.92)):
        ob.location = src+base.world((offset,.70*offset,0.))
        ob.keyframe_insert('location',frame=frame)


def _strip_colour(data):
    """The opening in the high scattered light has indistinct ends."""
    data.use_nodes = True
    tree = data.node_tree
    tex = tree.nodes.new('ShaderNodeTexCoord')
    uv = tree.nodes.new('ShaderNodeSeparateXYZ')
    tex.location = (-1170, 80)
    uv.location = (-970, 80)
    tree.links.new(tex.outputs['UV'], uv.inputs[0])

    def ramp(axis, label, stops):
        node = tree.nodes.new('ShaderNodeValToRGB')
        node.location = (-750, 145-360*axis)
        node.label = label
        node.color_ramp.interpolation = 'B_SPLINE'
        elements = node.color_ramp.elements
        for i, (u, c) in enumerate(stops):
            e = elements[i] if i < 2 else elements.new(u)
            e.position = u
            e.color = (*(c if isinstance(c,tuple) else (c,)*3), 1.)
        tree.links.new(uv.outputs[axis], node.inputs[0])
        return node.outputs[0]

    x = ramp(0, 'Opening to the south', (
        (0.,0.), (.24,.012), (.39,.38), (.47,1.), (.59,.57), (.88,.02), (1.,0.)))
    y = ramp(1, 'Scattered light', (
        (0.,0.), (.21,(.01,.025,.052)), (.36,(.07,.127,.26)), (.47,(.73,.948,1.)),
        (.54,(1.,.94,.69)), (.67,(.067,.133,.167)), (.94,.005), (1.,0.)))
    m = tree.nodes.new('ShaderNodeMixRGB')
    m.location = (-380, 10)
    m.blend_type = 'MULTIPLY'
    m.inputs[0].default_value = 1.
    tree.links.new(x, m.inputs[1])
    tree.links.new(y, m.inputs[2])
    em = tree.nodes['Emission']
    tree.links.new(m.outputs[0], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.


def _return(name, position, bearing, elevation, size, energy, tint, on):
    """Long, level sky opening used only by the polished parts in its receiver set."""
    receivers = [o for o in bpy.context.scene.objects if o.name.startswith(on)]
    if not receivers:
        return
    ray = shared._bearing(bearing, elevation)
    data = bpy.data.lights.new('S4_LAMP_'+name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy, data.color = energy, tint
    data.diffuse_factor = data.transmission_factor = data.volume_factor = 0.
    data.cycles.max_bounces = 0
    _strip_colour(data)
    ob = bpy.data.objects.new(data.name, data)
    base.collection('S4').objects.link(ob)
    ob.location = base.world(position) + ray*55.
    ob.rotation_euler = (-ray).to_track_quat('-Z','Y').to_euler()
    ob.visible_diffuse = ob.visible_transmission = ob.visible_volume_scatter = False
    group = bpy.data.collections.new('S4_'+name)
    for part in receivers:
        group.objects.link(part)
    ob.light_linking.receiver_collection = group


def _catch():
    # Sky above the southern rim, then a much narrower and lower break
    # reflected in the rolled rear edge. Only the surfaces move.
    _return('Ice', (45.7,10.8,-1.), 168.8, 23.34, (16.2,5.65), 1100., (.76,.92,1.),
            ('TRIM_Starboard.', base.JET+'.Starboard.Elevon', base.JET+'.Starboard.Tip',
             base.JET+'.Starboard.HingeSeal'))
    _return('Hem', (46.68,11.1,-1.10), 152.45, -3.85, (4.2,.98), 5300., (1.,.865,.663),
            ('TRIM_Starboard.Folded_edges.3',))


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _rock()
    _correction()
    _daylight(sc)
    _catch()
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.032)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc)
    sc.frame_set(1)
